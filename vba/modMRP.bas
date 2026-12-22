Attribute VB_Name = "modMRP"
Option Explicit

' MRP planner macro. Reads the input sheets, explodes the BOM, nets each purchased
' part week by week and writes three lists: Shortage, PO_Actions and Slow_Moving.
' The rules match src/mrp_tower/mrp_engine.py; tests/test_vba_workbook.py compares the results.

Private Const FIRST_ROW As Long = 5      ' first data row on the output sheets
Private Const MAX_WEEKS As Long = 16
Private Const MAX_BOM_LEVELS As Long = 10

Private mPlanDate As Date
Private mWeeks As Long
Private mFence As Long

Private mItems As Variant                ' Items sheet as an array
Private mItemCol As Object               ' header name -> column
Private mItemRow As Object               ' item_id -> row in mItems
Private mBom As Variant
Private mBomCol As Object
Private mChildren As Object              ' parent item_id -> Collection of BOM rows
Private mGross() As Double               ' (item row, week)
Private mSched() As Double               ' (item row, week)
Private mOnHand() As Double              ' (item row)
Private mPO As Variant
Private mPOCol As Object
Private mPOWeek() As Long
Private mPOByItem As Object              ' item_id -> Collection of PO rows, by due week

Private mAct() As Variant
Private mActCount As Long
Private mShort() As Variant
Private mShortCount As Long
Private mSpend As Double

' ---------------------------------------------------------------- buttons

Public Sub RunMRP()
    Dim started As Single
    started = Timer
    On Error GoTo Failed
    Application.ScreenUpdating = False
    SetStatus "Running..."

    LoadParameters
    LoadItems
    LoadBom
    LoadOnHand
    LoadPurchaseOrders
    ExplodeWorkOrders
    PlanAllItems

    ClearOutput
    WriteShortage
    WriteActions
    WriteSlowMoving
    ThisWorkbook.Names("s_PlannedSpend").RefersToRange.Value = Round(mSpend, 2)
    ThisWorkbook.Names("s_RunAt").RefersToRange.Value = Now
    SetStatus "Done in " & Format(Timer - started, "0.0") & " s: " & mShortCount & _
              " short parts, " & mActCount & " PO actions"
    Application.ScreenUpdating = True
    Exit Sub
Failed:
    Application.ScreenUpdating = True
    SetStatus "Stopped: " & Err.Description & " The lists are from the last good run."
    ThisWorkbook.Names("s_RunAt").RefersToRange.Value = Empty    ' checks go back to "Not run"
End Sub

Public Sub ClearResults()
    On Error GoTo Failed
    ClearOutput
    ThisWorkbook.Names("s_PlannedSpend").RefersToRange.Value = Empty
    ThisWorkbook.Names("s_RunAt").RefersToRange.Value = Empty
    SetStatus "Results cleared. Click Run MRP."
    Exit Sub
Failed:
    SetStatus "Stopped: " & Err.Description
End Sub

' ---------------------------------------------------------------- inputs

Private Sub LoadParameters()
    Dim d As Variant, w As Variant, f As Variant
    d = ParamValue("p_PlanDate")
    w = ParamValue("p_Weeks")
    f = ParamValue("p_Fence")
    If Not IsDate(d) Then Fail "Planning date is not a date."
    If Not IsNumeric(w) Or IsEmpty(w) Then Fail "Planning weeks must be a number."
    If w < 4 Or w > MAX_WEEKS Or w <> Int(w) Then Fail "Planning weeks must be a whole number from 4 to " & MAX_WEEKS & "."
    If Not IsNumeric(f) Or IsEmpty(f) Then Fail "Release window must be a number."
    If f < 1 Or f > w Or f <> Int(f) Then Fail "Release window must be a whole number from 1 to the planning weeks."
    mPlanDate = CDate(d)
    mWeeks = CLng(w)
    mFence = CLng(f)
End Sub

Private Sub LoadItems()
    Dim r As Long, id As String
    ReadTable "Items", mItems, mItemCol
    Set mItemRow = NewDict()
    For r = 2 To UBound(mItems, 1)
        id = CStr(mItems(r, mItemCol("item_id")))
        If mItemRow.Exists(id) Then Fail "Items: duplicate item " & id
        mItemRow.Add id, r
    Next r
    ReDim mGross(1 To UBound(mItems, 1), 1 To mWeeks)
    ReDim mSched(1 To UBound(mItems, 1), 1 To mWeeks)
    ReDim mOnHand(1 To UBound(mItems, 1))
End Sub

Private Sub LoadBom()
    Dim r As Long, parent As String
    ReadTable "BOM", mBom, mBomCol
    Set mChildren = NewDict()
    For r = 2 To UBound(mBom, 1)
        parent = CStr(mBom(r, mBomCol("parent_item_id")))
        RowOf parent, "BOM"
        RowOf CStr(mBom(r, mBomCol("child_item_id"))), "BOM"
        If mBom(r, mBomCol("qty_per")) <= 0 Then Fail "BOM row " & r & ": qty_per must be above zero."
        If Not mChildren.Exists(parent) Then mChildren.Add parent, New Collection
        mChildren(parent).Add r
    Next r
End Sub

Private Sub LoadOnHand()
    Dim lots As Variant, c As Object, r As Long, i As Long
    ReadTable "Stock_Lots", lots, c
    For r = 2 To UBound(lots, 1)
        i = RowOf(CStr(lots(r, c("item_id"))), "Stock_Lots")
        mOnHand(i) = mOnHand(i) + lots(r, c("qty_on_hand"))
    Next r
End Sub

Private Sub LoadPurchaseOrders()
    Dim r As Long, i As Long, k As Long, id As String, rowsOfItem As Collection, placed As Boolean
    ReadTable "Open_PO", mPO, mPOCol
    ReDim mPOWeek(1 To UBound(mPO, 1))
    Set mPOByItem = NewDict()
    For r = 2 To UBound(mPO, 1)
        id = CStr(mPO(r, mPOCol("item_id")))
        i = RowOf(id, "Open_PO")
        mPOWeek(r) = WeekOf(mPO(r, mPOCol("promised_date")))
        If mPOWeek(r) <= mWeeks Then
            mSched(i, mPOWeek(r)) = mSched(i, mPOWeek(r)) + mPO(r, mPOCol("order_qty"))
        End If
        ' keep the POs of each item in due-week order
        If Not mPOByItem.Exists(id) Then mPOByItem.Add id, New Collection
        Set rowsOfItem = mPOByItem(id)
        placed = False
        For k = 1 To rowsOfItem.Count
            If mPOWeek(r) < mPOWeek(rowsOfItem(k)) Then
                rowsOfItem.Add r, Before:=k
                placed = True
                Exit For
            End If
        Next k
        If Not placed Then rowsOfItem.Add r
    Next r
End Sub

' ---------------------------------------------------------------- BOM explosion

Private Sub ExplodeWorkOrders()
    Dim wo As Variant, c As Object, r As Long, need As Object, slot As Variant, parts() As String
    ReadTable "Work_Orders", wo, c
    For r = 2 To UBound(wo, 1)
        Set need = NewDict()
        RowOf CStr(wo(r, c("fg_item_id"))), "Work_Orders"
        Explode CStr(wo(r, c("fg_item_id"))), CDbl(wo(r, c("order_qty"))), _
                WeekOf(wo(r, c("due_date"))), need, 1
        For Each slot In need.Keys
            parts = Split(slot, "|")
            mGross(CLng(parts(0)), CLng(parts(1))) = mGross(CLng(parts(0)), CLng(parts(1))) + Round(need(slot), 4)
        Next slot
    Next r
End Sub

Private Sub Explode(ByVal parent As String, ByVal qty As Double, ByVal needWeek As Long, _
                    ByVal need As Object, ByVal level As Long)
    Dim b As Variant, child As String, i As Long, childQty As Double, wk As Long, slot As String
    If level > MAX_BOM_LEVELS Then Fail "BOM loops back on itself near " & parent & "."
    If Not mChildren.Exists(parent) Then Exit Sub
    For Each b In mChildren(parent)
        child = CStr(mBom(b, mBomCol("child_item_id")))
        i = mItemRow(child)
        childQty = qty * mBom(b, mBomCol("qty_per")) * (1 + mBom(b, mBomCol("scrap_factor")))
        If mItems(i, mItemCol("item_type")) = "RM" Then
            wk = needWeek
            If wk < 1 Then wk = 1
            If wk <= mWeeks Then
                slot = i & "|" & wk
                need(slot) = need(slot) + childQty
            End If
        Else
            ' a sub-assembly must start earlier by its own lead time
            Explode child, childQty, needWeek - CLng(mItems(i, mItemCol("std_lt_weeks"))), need, level + 1
        End If
    Next b
End Sub

' ---------------------------------------------------------------- netting

Private Sub PlanAllItems()
    Dim i As Long
    ReDim mAct(1 To 5000, 1 To 13)
    ReDim mShort(1 To UBound(mItems, 1), 1 To 12 + MAX_WEEKS)
    mActCount = 0
    mShortCount = 0
    mSpend = 0
    For i = 2 To UBound(mItems, 1)
        If mItems(i, mItemCol("item_type")) = "RM" Then PlanItem i
    Next i
End Sub

Private Sub PlanItem(ByVal i As Long)
    Dim w As Long, total As Double, avgWeek As Double, safety As Double, phaseOut As Boolean
    Dim balance() As Double, running As Double, projected As Double, net As Double, planned As Double
    Dim firstShort As Long, worst As Double, cost As Double, lt As Long, moq As Double, mult As Double
    Dim release As Long, note As String

    phaseOut = (mItems(i, mItemCol("lifecycle_status")) = "ECO_PhaseOut")
    cost = mItems(i, mItemCol("unit_cost_ntd"))
    lt = mItems(i, mItemCol("std_lt_weeks"))
    moq = mItems(i, mItemCol("moq"))
    mult = mItems(i, mItemCol("order_multiple"))
    If moq < 1 Then moq = 1
    If mult < 1 Then mult = 1

    For w = 1 To mWeeks
        total = total + mGross(i, w)
    Next w
    avgWeek = total / mWeeks
    If Not phaseOut Then safety = Round(avgWeek * mItems(i, mItemCol("safety_stock_weeks")), 2)

    ' 1) balance with open POs only: shows the shortage before any new order
    ReDim balance(1 To mWeeks)
    running = mOnHand(i)
    For w = 1 To mWeeks
        running = running + mSched(i, w) - mGross(i, w)
        balance(w) = running
        If running < 0 And firstShort = 0 Then firstShort = w
        If running < worst Then worst = running
    Next w
    If firstShort > 0 Then AddShortage i, total, safety, firstShort, worst, balance

    ' 2) net requirement and planned orders, rounded to MOQ and order multiple
    running = mOnHand(i)
    For w = 1 To mWeeks
        projected = running + mSched(i, w) - mGross(i, w)
        net = 0
        If phaseOut Then
            If projected < 0 Then net = -projected          ' never rebuild safety stock on a phase-out part
        ElseIf mGross(i, w) > 0 Or projected < 0 Then
            If safety > projected Then net = safety - projected
        End If
        planned = 0
        If net > 0.000001 Then
            planned = net
            If planned < moq Then planned = moq
            planned = RoundUp(planned / mult) * mult
            mSpend = mSpend + planned * cost
            release = w - lt
            If release <= mFence Then
                note = "Need " & Format(net, "0") & " in W" & w & " (LT " & lt & "w, release W" & release & "); "
                If release < 1 Then
                    AddAction "Critical", "PAST_DUE_NEW_PO", "Opening date in the past", i, "PLANNED", _
                              planned, planned * cost, release, w, note & "expedite needed"
                Else
                    AddAction "High", "NEW_PO_RELEASE", "None (planned order due)", i, "PLANNED", _
                              planned, planned * cost, release, w, note & "release inside the window"
                End If
            End If
        End If
        running = projected + planned
    Next w

    RescheduleOpenPOs i, total, avgWeek, safety, phaseOut, firstShort, balance
End Sub

Private Sub RescheduleOpenPOs(ByVal i As Long, ByVal total As Double, ByVal avgWeek As Double, _
                              ByVal safety As Double, ByVal phaseOut As Boolean, _
                              ByVal firstShort As Long, ByRef balance() As Double)
    Dim id As String, r As Variant, live() As Double, due As Long, qty As Double, amount As Double
    Dim w As Long, lastWeek As Long, needWeek As Long, target As Long
    id = CStr(mItems(i, mItemCol("item_id")))
    If Not mPOByItem.Exists(id) Then Exit Sub
    live = balance
    For Each r In mPOByItem(id)
        due = mPOWeek(r)
        qty = mPO(r, mPOCol("order_qty"))
        amount = mPO(r, mPOCol("po_value_ntd"))

        ' first week, before this PO arrives, that is still short after earlier pull-ins
        needWeek = 0
        lastWeek = due - 1
        If lastWeek > mWeeks Then lastWeek = mWeeks
        If firstShort > 0 Then
            For w = 1 To lastWeek
                If live(w) < 0 Then needWeek = w: Exit For
            Next w
        End If

        If phaseOut And mOnHand(i) >= total Then
            AddAction "High", "CANCEL_PO", "Cancel process", i, CStr(mPO(r, mPOCol("po_id"))), qty, amount, due, Empty, _
                      "Phase-out part already covered by stock (" & Format(mOnHand(i), "0") & " >= " & Format(total, "0") & ")"
        ElseIf needWeek > 0 Then
            For w = needWeek To lastWeek
                live(w) = live(w) + qty
            Next w
            AddAction IIf(needWeek <= mFence, "Critical", "High"), "PULL_IN_EXPEDITE", "Bring process forward", i, _
                      CStr(mPO(r, mPOCol("po_id"))), qty, amount, due, needWeek, _
                      "Projected stockout in W" & needWeek & "; pull in by " & (due - needWeek) & " week(s)"
        ElseIf due <= mWeeks Then
            If avgWeek > 0 And balance(due) - qty > safety + 4 * avgWeek Then
                target = mWeeks
                For w = due To mWeeks
                    If balance(w) - qty <= safety + 2 * avgWeek Then target = w: Exit For
                Next w
                If target > due Then
                    AddAction "Medium", "PUSH_OUT", "Postpone process", i, CStr(mPO(r, mPOCol("po_id"))), qty, amount, _
                              due, target, "Covered for 4+ weeks without this PO; defer W" & due & " to W" & target
                End If
            End If
        End If
    Next r
End Sub

Private Sub AddAction(ByVal urgency As String, ByVal action As String, ByVal sapText As String, ByVal i As Long, _
                      ByVal poId As String, ByVal qty As Double, ByVal amount As Double, _
                      ByVal currentWeek As Variant, ByVal newWeek As Variant, ByVal reason As String)
    mActCount = mActCount + 1
    If mActCount > UBound(mAct, 1) Then Fail "Too many PO actions; check the inputs."
    mAct(mActCount, 1) = urgency
    mAct(mActCount, 2) = action
    mAct(mActCount, 3) = sapText
    mAct(mActCount, 4) = mItems(i, mItemCol("item_id"))
    mAct(mActCount, 5) = mItems(i, mItemCol("item_name"))
    mAct(mActCount, 6) = mItems(i, mItemCol("commodity"))
    mAct(mActCount, 7) = mItems(i, mItemCol("supplier_id"))
    mAct(mActCount, 8) = poId
    mAct(mActCount, 9) = qty
    mAct(mActCount, 10) = Round(amount, 2)
    mAct(mActCount, 11) = currentWeek
    mAct(mActCount, 12) = newWeek
    mAct(mActCount, 13) = reason
End Sub

Private Sub AddShortage(ByVal i As Long, ByVal total As Double, ByVal safety As Double, ByVal firstShort As Long, _
                        ByVal worst As Double, ByRef balance() As Double)
    Dim w As Long, openQty As Double, r As Variant, id As String
    id = CStr(mItems(i, mItemCol("item_id")))
    If mPOByItem.Exists(id) Then
        For Each r In mPOByItem(id)
            openQty = openQty + mPO(r, mPOCol("order_qty"))
        Next r
    End If
    mShortCount = mShortCount + 1
    mShort(mShortCount, 1) = id
    mShort(mShortCount, 2) = mItems(i, mItemCol("item_name"))
    mShort(mShortCount, 3) = mItems(i, mItemCol("commodity"))
    mShort(mShortCount, 4) = mItems(i, mItemCol("supplier_id"))
    mShort(mShortCount, 5) = mItems(i, mItemCol("std_lt_weeks"))
    mShort(mShortCount, 6) = mOnHand(i)
    mShort(mShortCount, 7) = openQty
    mShort(mShortCount, 8) = Round(total, 2)
    mShort(mShortCount, 9) = safety
    mShort(mShortCount, 10) = firstShort
    mShort(mShortCount, 11) = Round(-worst, 2)
    mShort(mShortCount, 12) = Round(-worst * mItems(i, mItemCol("unit_cost_ntd")), 0)
    For w = 1 To mWeeks
        mShort(mShortCount, 12 + w) = Round(balance(w), 1)
    Next w
End Sub

' ---------------------------------------------------------------- outputs

Private Sub WriteShortage()
    Dim sortKeys() As Double, i As Long
    If mShortCount = 0 Then Exit Sub
    ReDim sortKeys(1 To mShortCount)
    For i = 1 To mShortCount                 ' earliest shortage first, then largest amount
        sortKeys(i) = mShort(i, 10) * 1000000000000# - mShort(i, 12)
    Next i
    WriteSorted "Shortage", mShort, mShortCount, sortKeys
End Sub

Private Sub WriteActions()
    Dim sortKeys() As Double, i As Long, rank As Double
    If mActCount = 0 Then Exit Sub
    ReDim sortKeys(1 To mActCount)
    For i = 1 To mActCount                   ' most urgent first, then largest amount
        Select Case mAct(i, 1)
            Case "Critical": rank = 0
            Case "High": rank = 1
            Case Else: rank = 2
        End Select
        sortKeys(i) = rank * 1000000000000# - mAct(i, 10)
    Next i
    WriteSorted "PO_Actions", mAct, mActCount, sortKeys
End Sub

Private Sub WriteSlowMoving()
    Dim lots As Variant, c As Object, r As Long, i As Long, k As Long, w As Long, n As Long
    Dim age As Long, amount As Double, rate As Double, demand As Double, left_ As Double, phaseOut As Boolean
    Dim val180() As Double, val365() As Double, reserve() As Double, onHandVal() As Double, oldest() As Long
    Dim out() As Variant, sortKeys() As Double, advice As String
    k = UBound(mItems, 1)
    ReDim val180(1 To k): ReDim val365(1 To k): ReDim reserve(1 To k): ReDim onHandVal(1 To k): ReDim oldest(1 To k)
    ReadTable "Stock_Lots", lots, c
    For r = 2 To UBound(lots, 1)
        i = RowOf(CStr(lots(r, c("item_id"))), "Stock_Lots")
        phaseOut = (mItems(i, mItemCol("lifecycle_status")) = "ECO_PhaseOut")
        age = CLng(mPlanDate - CDate(lots(r, c("receipt_date"))))
        amount = lots(r, c("qty_on_hand")) * lots(r, c("unit_cost_ntd"))
        rate = 0
        If age > 365 Then
            rate = ParamValue("r_Over365")
        ElseIf age > 180 Then
            rate = IIf(phaseOut, ParamValue("r_PhaseOut"), ParamValue("r_Over180"))
        ElseIf age > 90 Then
            rate = ParamValue("r_Over90")
        End If
        onHandVal(i) = onHandVal(i) + amount
        reserve(i) = reserve(i) + Round(amount * rate, 2)
        If age > 180 Then val180(i) = val180(i) + amount
        If age > 365 Then val365(i) = val365(i) + amount
        If age > oldest(i) Then oldest(i) = age
    Next r

    ReDim out(1 To k, 1 To 14)
    ReDim sortKeys(1 To k)
    For i = 2 To k
        If oldest(i) > 90 Then
            demand = 0
            For w = 1 To mWeeks
                demand = demand + mGross(i, w)
            Next w
            left_ = mOnHand(i) - demand
            If left_ < 0 Then left_ = 0
            If demand = 0 Then
                advice = "No demand in the plan: return, resell or scrap review"
            ElseIf left_ = 0 Then
                advice = "Plan will use it up: issue oldest lots first"
            ElseIf mItems(i, mItemCol("lifecycle_status")) = "ECO_PhaseOut" Then
                advice = "Phase-out: stop buying, look for a substitute use"
            Else
                advice = "Stop new POs until stock is used; issue oldest lots first"
            End If
            n = n + 1
            out(n, 1) = mItems(i, mItemCol("item_id"))
            out(n, 2) = mItems(i, mItemCol("item_name"))
            out(n, 3) = mItems(i, mItemCol("supplier_id"))
            out(n, 4) = mItems(i, mItemCol("lifecycle_status"))
            out(n, 5) = mOnHand(i)
            out(n, 6) = Round(onHandVal(i), 0)
            out(n, 7) = oldest(i)
            out(n, 8) = Round(val180(i), 0)
            out(n, 9) = Round(val365(i), 0)
            out(n, 10) = Round(reserve(i), 2)
            out(n, 11) = Round(demand, 1)
            out(n, 12) = Round(left_, 1)
            out(n, 13) = Round(left_ * mItems(i, mItemCol("unit_cost_ntd")), 0)
            out(n, 14) = advice
            sortKeys(n) = -out(n, 8)
        End If
    Next i
    If n > 0 Then WriteSorted "Slow_Moving", out, n, sortKeys
End Sub

Private Sub WriteSorted(ByVal sheetName As String, ByRef data As Variant, ByVal n As Long, ByRef sortKeys() As Double)
    Dim order() As Long, out() As Variant, i As Long, j As Long, hold As Long, c As Long
    ReDim order(1 To n)
    For i = 1 To n                           ' insertion sort keeps ties in their original order
        hold = i
        j = i - 1
        Do While j >= 1
            If sortKeys(order(j)) <= sortKeys(hold) Then Exit Do
            order(j + 1) = order(j)
            j = j - 1
        Loop
        order(j + 1) = hold
    Next i
    ReDim out(1 To n, 1 To UBound(data, 2))
    For i = 1 To n
        For c = 1 To UBound(data, 2)
            out(i, c) = data(order(i), c)
        Next c
    Next i
    ThisWorkbook.Worksheets(sheetName).Cells(FIRST_ROW, 1).Resize(n, UBound(data, 2)).Value = out
End Sub

Private Sub ClearOutput()
    Dim s As Variant, ws As Worksheet
    For Each s In Array("Shortage", "PO_Actions", "Slow_Moving")
        Set ws = ThisWorkbook.Worksheets(s)
        If ws.FilterMode Then ws.ShowAllData
        ws.Range(ws.Cells(FIRST_ROW, 1), ws.Cells(ws.Rows.Count, 40)).ClearContents
    Next s
End Sub

' ---------------------------------------------------------------- helpers

Private Sub ReadTable(ByVal sheetName As String, ByRef data As Variant, ByRef cols As Object)
    Dim c As Long
    data = ThisWorkbook.Worksheets(sheetName).Range("A1").CurrentRegion.Value
    If Not IsArray(data) Then Fail "Sheet " & sheetName & " is empty."
    If UBound(data, 1) < 2 Then Fail "Sheet " & sheetName & " has no rows."
    Set cols = NewDict()
    For c = 1 To UBound(data, 2)
        cols(CStr(data(1, c))) = c
    Next c
End Sub

Private Function RowOf(ByVal id As String, ByVal sheetName As String) As Long
    If Not mItemRow.Exists(id) Then Fail sheetName & ": item " & id & " is not on the Items sheet."
    RowOf = mItemRow(id)
End Function

Private Function WeekOf(ByVal d As Variant) As Long
    If Not IsDate(d) Then Fail "Found a date that Excel cannot read: " & d
    WeekOf = RoundUp((CDate(d) - mPlanDate) / 7)
    If WeekOf < 1 Then WeekOf = 1
End Function

Private Function RoundUp(ByVal x As Double) As Long
    RoundUp = -Int(-x)
End Function

Private Function NewDict() As Object
    Set NewDict = CreateObject("Scripting.Dictionary")
End Function

Private Function ParamValue(ByVal nm As String) As Variant
    ParamValue = ThisWorkbook.Names(nm).RefersToRange.Value
End Function

Private Sub SetStatus(ByVal msg As String)
    ThisWorkbook.Names("s_Status").RefersToRange.Value = msg
End Sub

Private Sub Fail(ByVal msg As String)
    Err.Raise vbObjectError + 513, "modMRP", msg
End Sub
