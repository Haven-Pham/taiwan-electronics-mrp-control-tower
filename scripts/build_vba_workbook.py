"""Build reports/MRP_Planner_Macro.xlsm: planner inputs, output sheets and the VBA macro in vba/modMRP.bas.

    python scripts/build_vba_workbook.py            # write the workbook (output sheets empty)
    python scripts/build_vba_workbook.py --run      # Windows + Excel: also click "Run MRP" and save the results
"""
from __future__ import annotations

import argparse
from io import BytesIO
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

import pandas as pd
import xlsxwriter

from vba_project import build_vba_project

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
TABLES = ROOT / "reports" / "tables"
OUT = ROOT / "reports" / "MRP_Planner_Macro.xlsm"
MACRO = ROOT / "vba" / "modMRP.bas"
SAP_PAGE = ROOT / "docs" / "SAP_MAPPING.md"
AS_OF = pd.Timestamp("2026-09-28")
WEEKS = 16
HEADER_ROW = 3          # zero-based; data starts on Excel row 5, as in modMRP.FIRST_ROW

SHEETS = ["Control", "Shortage", "PO_Actions", "Slow_Moving", "SAP_Map",
          "Items", "BOM", "Work_Orders", "Open_PO", "Stock_Lots"]

# header, column width, number format
SHORTAGE = [("Part\n料號", 12, None), ("Name\n品名", 50, None), ("Commodity\n類別", 11, None), ("Supplier\n供應商", 11, None),
            ("Lead time (wk)\n交期(週)", 10, "0"), ("On hand\n庫存", 10, "#,##0"), ("Open PO\n在途", 10, "#,##0"),
            ("16-wk need\n毛需求", 11, "#,##0"), ("Safety stock\n安全庫存", 11, "#,##0"), ("First short week\n首次缺料週", 11, '"W"0'),
            ("Max short qty\n最大缺量", 11, "#,##0"), ("Max short value\n缺料金額", 13, '"NT$"#,##0')]
ACTIONS = [("Urgency\n急迫性", 10, None), ("Action\n行動", 20, None), ("Closest SAP message\nSAP 例外訊息", 24, None),
           ("Part\n料號", 12, None), ("Name\n品名", 50, None), ("Commodity\n類別", 11, None), ("Supplier\n供應商", 11, None),
           ("PO\n採購單", 15, None), ("Qty\n數量", 10, "#,##0"), ("Value\n金額", 14, '"NT$"#,##0'),
           ("PO due or order-by week\n目前週", 17, "0"), ("Move to week\n建議週", 10, "0"), ("Reason\n原因", 62, None)]
SLOW = [("Part\n料號", 12, None), ("Name\n品名", 50, None), ("Supplier\n供應商", 11, None), ("Status\n狀態", 14, None),
        ("On hand\n庫存", 10, "#,##0"), ("Stock value\n庫存金額", 14, '"NT$"#,##0'), ("Oldest lot (days)\n最長庫齡", 11, "0"),
        ("Over 180 days\n>180天", 14, '"NT$"#,##0'), ("Over 365 days\n>365天", 14, '"NT$"#,##0'),
        ("Reserve\n呆滯提列", 14, '"NT$"#,##0'), ("16-wk need\n16週需求", 11, "#,##0"), ("Left after 16 wk\n16週後剩餘", 11, "#,##0"),
        ("Left value\n剩餘金額", 14, '"NT$"#,##0'), ("Suggested step\n建議處理", 56, None)]


def sap_table() -> list[list[str]]:
    """Read the main mapping table from docs/SAP_MAPPING.md, so the page and the sheet cannot drift apart."""
    block = SAP_PAGE.read_text(encoding="utf-8").split("<!-- map:start -->")[1].split("<!-- map:end -->")[0]
    rows = [[c.strip().replace("`", "") for c in line.strip().strip("|").split("|")]
            for line in block.strip().splitlines()]
    return [r for i, r in enumerate(rows) if i != 1]


def expected_results() -> list[tuple[str, str, float]]:
    """(label, live formula, value from the Python pipeline) for the check table on Control."""
    act = pd.read_csv(TABLES / "06_po_action_messages.csv")
    items = pd.read_csv(TABLES / "05_mrp_item_summary.csv")
    aging = pd.read_csv(TABLES / "16_eo_aging_summary.csv")
    counts = act["action_type"].value_counts()
    rows = [("Parts short within the plan 缺料料號", "=COUNTA(Shortage!A5:A2000)", int(items["first_shortage_week"].notna().sum()))]
    for code, label in [("PAST_DUE_NEW_PO", "New PO, already late 逾期未開單"), ("NEW_PO_RELEASE", "New PO to release 應開單"),
                        ("PULL_IN_EXPEDITE", "Open PO to pull in 提前"), ("PUSH_OUT", "Open PO to push out 延後"),
                        ("CANCEL_PO", "Open PO to cancel 取消")]:
        rows.append((label, f'=COUNTIF(PO_Actions!B5:B5004,"{code}")', int(counts[code])))
    old = aging[aging["aging_bucket"].str.startswith(("181", ">365"))]
    rows += [("Planned spend (NT$) 計畫採購金額", "=s_PlannedSpend", float(items["planned_spend_ntd"].sum())),
             ("Stock over 180 days (NT$) 呆滯庫存", "=SUM(Slow_Moving!H5:H2000)", float(old["inventory_value_ntd"].sum())),
             ("Slow-stock reserve (NT$) 呆滯提列", "=SUM(Slow_Moving!J5:J2000)", float(aging["eo_reserve_ntd"].sum()))]
    return rows


def write_input(wb, ws, df: pd.DataFrame, head, date) -> None:
    for c, col in enumerate(df.columns):
        is_date = "date" in col
        width = max(len(col), *(len(str(v)) for v in df[col].head(100))) + 2
        ws.set_column(c, c, min(max(width, 11), 44), date if is_date else None)
        ws.write(0, c, col, head)
        for r, v in enumerate(df[col], start=1):
            if pd.isna(v):
                continue
            if is_date:
                ws.write_datetime(r, c, pd.Timestamp(v).to_pydatetime(), date)
            else:
                ws.write(r, c, v.item() if hasattr(v, "item") else v)
    ws.freeze_panes(1, 1)
    ws.autofilter(0, 0, len(df), len(df.columns) - 1)
    ws.set_tab_color("#94A3B8")


def build(path: Path = OUT) -> Path:
    wb = xlsxwriter.Workbook(path)
    wb.set_properties({"title": "MRP planner macro workbook", "author": "Pham Hong Hieu (Haven)"})
    wb.set_calc_mode("auto")
    font = {"font_name": "Segoe UI", "font_size": 10, "font_color": "#16202E"}
    wb.formats[0].set_font_name("Segoe UI")
    wb.formats[0].set_font_size(10)

    def style(**kw):
        return wb.add_format({**font, **kw})

    title = style(bold=True, font_size=15, font_color="#1D4E89")
    section = style(bold=True, font_size=11, font_color="#1D4E89")
    plain_note = style(font_color="#475569")
    head = style(bold=True, font_color="#FFFFFF", bg_color="#1D4E89", align="center", valign="vcenter", text_wrap=True)
    line = {"bottom": 1, "bottom_color": "#CBD5E1"}
    label = style(**line)
    date = style(num_format="yyyy-mm-dd", align="left")
    red = wb.add_format({"font_color": "#991B1B", "bg_color": "#FEE2E2"})
    amber = wb.add_format({"font_color": "#92400E", "bg_color": "#FEF3C7"})
    green = wb.add_format({"font_color": "#166534", "bg_color": "#DCFCE7"})

    ws = {name: wb.add_worksheet(name) for name in SHEETS}
    wb.set_vba_name("ThisWorkbook")
    code_names = [f"sh{name.replace('_', '')}" for name in SHEETS]
    for name, code in zip(SHEETS, code_names):
        ws[name].set_vba_name(code)
    vba = build_vba_project({"modMRP": MACRO.read_text(encoding="ascii")}, code_names)
    wb.add_vba_project(BytesIO(vba), is_stream=True)

    # ---- Control
    c = ws["Control"]
    c.hide_gridlines(2)
    c.set_column("A:A", 2)
    c.set_column("B:B", 42)
    c.set_column("C:E", 17)
    c.set_column("F:F", 3)
    c.set_column("G:G", 105)
    c.set_row(0, 28)
    c.write("B1", "MRP planner 物料需求計畫", title)
    c.write("B2", "Change the blue cells or the input sheets, then click Run MRP. 修改藍字或輸入表後，按 Run MRP。", plain_note)
    c.insert_button("B4", {"macro": "RunMRP", "caption": "Run MRP", "width": 150, "height": 36})
    c.insert_button("C4", {"macro": "ClearResults", "caption": "Clear results", "width": 120, "height": 36})
    c.write("B7", "Status 狀態", label)
    c.merge_range("C7:G7", "Not run yet. Click Run MRP.", style(bold=True, **line))
    c.write("B8", "Last run 執行時間", label)
    c.merge_range("C8:E8", "", style(num_format="yyyy-mm-dd hh:mm", align="left", **line))
    c.write("B9", "Planned spend (NT$)", label)
    c.merge_range("C9:E9", "", style(num_format="#,##0", align="left", **line))

    c.write("B11", "Settings 參數", section)
    blue = {"font_color": "#1D4ED8", "bg_color": "#EFF6FF", "align": "right", **line}
    settings = [("p_PlanDate", "Planning date 計畫日", AS_OF.to_pydatetime(), "yyyy-mm-dd"),
                ("p_Weeks", "Weeks to plan (4-16) 計畫週數", WEEKS, "0"),
                ("p_Fence", "Release window (weeks) 開單範圍", 4, "0"),
                ("r_Over90", "Reserve, 91-180 days 提列率", 0.10, "0%"),
                ("r_Over180", "Reserve, 181-365 days", 0.50, "0%"),
                ("r_PhaseOut", "Reserve, 181-365 days, phase-out part 停產料", 0.85, "0%"),
                ("r_Over365", "Reserve, over 365 days", 1.00, "0%")]
    for i, (name, text, value, fmt) in enumerate(settings):
        c.write(11 + i, 1, text, label)
        c.write(11 + i, 2, value, style(num_format=fmt, **blue))
        wb.define_name(name, f"=Control!$C${12 + i}")
    c.data_validation("C13", {"validate": "integer", "criteria": "between", "minimum": 4, "maximum": 16,
                              "error_message": "Enter a whole number from 4 to 16."})
    c.data_validation("C15:C18", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1,
                                  "error_message": "Enter a rate from 0% to 100%."})
    for name, cell in [("s_Status", "C7"), ("s_RunAt", "C8"), ("s_PlannedSpend", "C9")]:
        wb.define_name(name, f"=Control!${cell[0]}${cell[1]}")

    c.write("B20", "Results and check 結果與核對", section)
    for col, text in enumerate(["Result", "This macro", "Python pipeline", "Check"], start=1):
        c.write(20, col, text, head)
    for i, (text, formula, value) in enumerate(expected_results()):
        r = 21 + i
        c.write(r, 1, text, label)
        c.write_formula(r, 2, formula, style(num_format="#,##0", **line), 0)
        c.write(r, 3, value, style(num_format="#,##0", **line))
        c.write_formula(r, 4, f'=IF(s_RunAt="","Not run",IF(ABS(C{r + 1}-D{r + 1})<1,"Match","Differs"))',
                        style(align="center", **line), "Not run")
    c.conditional_format("E22:E30", {"type": "cell", "criteria": "==", "value": '"Match"', "format": green})
    c.conditional_format("E22:E30", {"type": "cell", "criteria": "==", "value": '"Differs"', "format": amber})
    c.write("B31", "\"Differs\" is normal after you change a setting or an input.", plain_note)

    c.write("G11", "What each sheet shows", section)
    guide = ["Shortage 缺料表: parts that run out if nothing new is ordered, with the weekly balance.",
             "PO_Actions 採購行動: which POs to open, pull in, push out or cancel, most urgent first.",
             "Slow_Moving 呆滯料: parts with stock over 90 days old, the reserve and a suggested step.",
             "SAP_Map: where a planner would do the same step in SAP.",
             "Grey tabs: inputs. Keep the header row; add or edit rows below it."]
    for i, text in enumerate(guide):
        c.write(11 + i, 6, text, plain_note)
    c.write("G18", "Good to know", section)
    notes = ["The factory is modelled, not a real company. Its demand follows Taiwan's official export-order cycle.",
             "Capacity is not checked: the plan assumes the line can build whatever has material.",
             "Macros blocked? Close the file, right-click it, choose Properties, tick Unblock, then open it again.",
             "The macro needs Excel for Windows."]
    for i, text in enumerate(notes):
        c.write(18 + i, 6, text, plain_note)

    # ---- outputs
    weeks = [(f"W{w}", 8, "#,##0") for w in range(1, WEEKS + 1)]
    for name, heading, cols, sub in [
        ("Shortage", "Shortage list 缺料表", SHORTAGE + weeks,
         "W1-W16 = projected balance with stock and open POs only. Red = short. 紅字為缺料。"),
        ("PO_Actions", "PO actions 採購行動", ACTIONS, "Sorted by urgency, then value. Weeks count from the planning date; below 1 means already late."),
        ("Slow_Moving", "Slow-moving stock 呆滯料", SLOW, "Parts with any lot older than 90 days, sorted by value over 180 days."),
    ]:
        s = ws[name]
        s.write(0, 0, heading, title)
        s.write(1, 0, sub, plain_note)
        s.set_row(HEADER_ROW, 50)
        for i, (text, width, fmt) in enumerate(cols):
            s.set_column(i, i, width, style(num_format=fmt) if fmt else style())
            s.write(HEADER_ROW, i, text, head)
        s.freeze_panes(HEADER_ROW + 1, 4 if name == "PO_Actions" else 1)
        s.autofilter(HEADER_ROW, 0, 2000, len(cols) - 1)
        s.set_landscape()
        s.fit_to_pages(1, 0)
        s.repeat_rows(HEADER_ROW)
        s.set_tab_color("#1D4E89")
    ws["Shortage"].conditional_format("M5:AB2000", {"type": "cell", "criteria": "<", "value": 0, "format": red})
    for text, fmt in [("Critical", red), ("High", amber)]:
        ws["PO_Actions"].conditional_format("A5:A2000", {"type": "cell", "criteria": "==", "value": f'"{text}"', "format": fmt})

    # ---- SAP map
    s = ws["SAP_Map"]
    s.write(0, 0, "Where each step sits in SAP  SAP 對照", title)
    s.write(1, 0, "Study notes, not hands-on SAP experience. Details and sources: docs/SAP_MAPPING.md.", plain_note)
    wrap = style(text_wrap=True, valign="top", **line)
    for r, row in enumerate(sap_table()):
        for i, text in enumerate(row):
            s.write(HEADER_ROW + r, i, text, wrap if r else head)
    for i, width in enumerate([30, 34, 26, 62]):
        s.set_column(i, i, width)
    s.freeze_panes(HEADER_ROW + 1, 0)

    # ---- inputs
    def load(name: str) -> pd.DataFrame:
        return pd.read_csv(DATA / f"erp_{name}.csv")

    po = load("purchase_orders")
    lots = load("inventory_lots").drop(columns=["age_days", "inventory_value_ntd"])
    inputs = {
        "Items": load("items").drop(columns=["base_weekly_demand", "demand_driver"]),
        "BOM": load("bom"),
        "Work_Orders": load("work_orders").drop(columns=["horizon_week", "customer_id"]),
        "Open_PO": po[po["status"] == "Open"].reset_index(drop=True),
        "Stock_Lots": lots,
    }
    for name, df in inputs.items():
        write_input(wb, ws[name], df, head, date)

    c.activate()
    wb.close()
    return path


EXCEL_RUN = r"""
$ErrorActionPreference = 'Stop'
$excel = New-Object -ComObject Excel.Application
try {
  $excel.Visible = $false
  $excel.DisplayAlerts = $false
  $book = $excel.Workbooks.Open($env:MRP_BOOK)
  $excel.Run("'" + $book.Name + "'!RunMRP")
  $excel.CalculateFull()
  if (-not $book.Name) { throw 'Excel did not open the workbook.' }
  $status = $book.Names.Item('s_Status').RefersToRange.Text
  $book.RemovePersonalInformation = $true
  $book.Save()
  $book.Close($false)
  Write-Output $status
} finally {
  $excel.Quit()
  [void][Runtime.InteropServices.Marshal]::ReleaseComObject($excel)
}
"""


def run_in_excel(path: Path) -> str:
    """Run the macro in a separate hidden Excel, save, and drop the local folder path Excel stores in the file."""
    # Excel works on a temporary copy: a synced folder (OneDrive) can lock a file that was just written.
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder) / path.name
        shutil.copyfile(path, work)
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", EXCEL_RUN],
                              env={**os.environ, "MRP_BOOK": str(work)}, capture_output=True, text=True, timeout=120)
        if done.returncode:
            raise RuntimeError(done.stderr.strip())
        saved = work.read_bytes()
    with zipfile.ZipFile(BytesIO(saved)) as src, zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == "xl/workbook.xml":
                text = data.decode("utf-8")
                text = re.sub(r"<mc:AlternateContent[^>]*><mc:Choice Requires=\"x15\"><x15ac:absPath.*?</mc:AlternateContent>", "", text)
                data = text.encode("utf-8")
            dst.writestr(info, data)
    return done.stdout.strip()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true", help="run the macro in Excel and save the results")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()
    print("Wrote", build(args.out))
    if args.run:
        print("Excel:", run_in_excel(args.out))
