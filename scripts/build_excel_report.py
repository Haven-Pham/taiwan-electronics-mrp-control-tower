"""Build Taiwan_MRP_Control_Tower_Workbench.xlsx with live Excel formulas, formatting, and embedded chart."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XLImage
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
FIGURES = ROOT / "reports" / "figures"
OUT_XLSX = ROOT / "reports" / "Taiwan_MRP_Control_Tower_Workbench.xlsx"
KPIS_PATH = ROOT / "data" / "processed" / "summary_kpis.json"

NAVY_FILL = PatternFill("solid", fgColor="1D4E89")
SUB_FILL = PatternFill("solid", fgColor="EAF1F9")
TOTAL_FILL = PatternFill("solid", fgColor="E2E8F0")
CRIT_FILL = PatternFill("solid", fgColor="FEE2E2")
WARN_FILL = PatternFill("solid", fgColor="FEF3C7")
OK_FILL = PatternFill("solid", fgColor="DCFCE7")

HEADER_FONT = Font(name="Segoe UI", bold=True, color="FFFFFF", size=10)
TITLE_FONT = Font(name="Segoe UI", bold=True, color="1D4E89", size=15)
SECTION_FONT = Font(name="Segoe UI", bold=True, color="1D4E89", size=11)
BODY_FONT = Font(name="Segoe UI", size=10, color="16202E")
BOLD_FONT = Font(name="Segoe UI", bold=True, size=10, color="16202E")
THIN_BORDER = Border(
    left=Side(style="thin", color="CBD5E1"),
    right=Side(style="thin", color="CBD5E1"),
    top=Side(style="thin", color="CBD5E1"),
    bottom=Side(style="thin", color="CBD5E1"),
)


def _fmt_for_col(col_name: str, series: pd.Series) -> str | None:
    if not pd.api.types.is_numeric_dtype(series):
        return None
    n = col_name.lower()
    if "pct" in n or "rate" in n or "share" in n or "ratio" in n:
        return '0.00"%"'
    if "ntd" in n or "spend" in n or "value" in n or "revenue" in n or "reserve" in n or "cost" in n:
        return '"NT$"#,##0'
    if "usd" in n:
        return '"US$"#,##0.0'
    if "qty" in n or "wos" in n or "count" in n or "moq" in n or "pos" in n or "days" in n or "week" in n or "seed" in n or "rank" in n:
        if series.dropna().empty or (series.dropna() % 1 == 0).all():
            return "#,##0"
        return "#,##0.0"
    if "dio" in n or "drift" in n or "lt" in n or "expedite" in n or "prod_" in n:
        return "0.00"
    return "#,##0.00"


def _write_table(ws, df: pd.DataFrame, start_row: int = 1, freeze_cell: str | None = "B2") -> tuple[int, int]:
    """Write a DataFrame with styled header and number formats; returns (header_row, last_data_row)."""
    for c_idx, col in enumerate(df.columns, start=1):
        cell = ws.cell(start_row, c_idx, str(col))
        cell.fill = NAVY_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER
    ws.row_dimensions[start_row].height = 30

    for r_offset, row in enumerate(df.itertuples(index=False), start=1):
        r_num = start_row + r_offset
        for c_idx, val in enumerate(row, start=1):
            v = None if pd.isna(val) else (val.item() if hasattr(val, "item") else val)
            cell = ws.cell(r_num, c_idx, v)
            cell.font = BODY_FONT
            cell.border = THIN_BORDER

    last_row = start_row + len(df)
    for c_idx, col in enumerate(df.columns, start=1):
        fmt = _fmt_for_col(col, df[col])
        letter = get_column_letter(c_idx)
        if fmt:
            for r_num in range(start_row + 1, last_row + 1):
                ws.cell(r_num, c_idx).number_format = fmt
        max_len = max([len(str(col))] + [len(str(v)) for v in df[col].head(120)])
        ws.column_dimensions[letter].width = min(max(max_len + 3, 13), 42)

    if freeze_cell:
        ws.freeze_panes = freeze_cell
    ws.auto_filter.ref = f"A{start_row}:{get_column_letter(len(df.columns))}{last_row}"
    return start_row, last_row


def build_workbook() -> Path:
    kpis = json.loads(KPIS_PATH.read_text(encoding="utf-8"))
    wb = Workbook()

    # 1. Create Executive_Summary first (populated after data sheets so formulas know exact row bounds)
    ws_exec = wb.active
    ws_exec.title = "Executive_Summary"
    ws_exec.views.sheetView[0].showGridLines = True

    # 2. MRP_Action_Queue
    actions = pd.read_csv(TABLES / "06_po_action_messages.csv")
    ws_act = wb.create_sheet("MRP_Action_Queue")
    _, act_last = _write_table(ws_act, actions, start_row=1)
    # Highlight urgency column (col B = urgency)
    for r in range(2, act_last + 1):
        urg = ws_act.cell(r, 2).value
        if urg == "Critical":
            ws_act.cell(r, 2).fill = CRIT_FILL
        elif urg == "High":
            ws_act.cell(r, 2).fill = WARN_FILL
        else:
            ws_act.cell(r, 2).fill = OK_FILL

    # 3. CTB_Work_Orders (TOC allocation + live formula audit columns)
    ctb_toc = pd.read_csv(TABLES / "09_ctb_work_orders_toc.csv")
    ws_ctb = wb.create_sheet("CTB_Work_Orders")
    _, ctb_last = _write_table(ws_ctb, ctb_toc, start_row=1)
    # Add 2 live Excel formula columns checking CTB % and Revenue Conservation
    c_chk1 = len(ctb_toc.columns) + 1
    c_chk2 = len(ctb_toc.columns) + 2
    ws_ctb.cell(1, c_chk1, "formula_ctb_pct").fill = NAVY_FILL
    ws_ctb.cell(1, c_chk1).font = HEADER_FONT
    ws_ctb.cell(1, c_chk2, "formula_rev_check_ntd").fill = NAVY_FILL
    ws_ctb.cell(1, c_chk2).font = HEADER_FONT
    # Columns in ctb_toc: I=order_qty(9), J=buildable_qty(10), O=order_revenue_ntd(15), P=revenue_unlocked_ntd(16), Q=revenue_blocked_ntd(17)
    for r in range(2, ctb_last + 1):
        c1 = ws_ctb.cell(r, c_chk1, f"=IF(I{r}>0, J{r}/I{r}*100, 0)")
        c1.number_format = '0.00"%"'
        c1.font = BODY_FONT
        c1.border = THIN_BORDER
        c2 = ws_ctb.cell(r, c_chk2, f"=P{r}+Q{r}-O{r}")
        c2.number_format = '"NT$"#,##0'
        c2.font = BODY_FONT
        c2.border = THIN_BORDER
    ws_ctb.column_dimensions[get_column_letter(c_chk1)].width = 18
    ws_ctb.column_dimensions[get_column_letter(c_chk2)].width = 20

    # 4. Gating_Parts (TOC + live ROI leverage formula)
    gating = pd.read_csv(TABLES / "12_ctb_gating_parts_toc.csv")
    ws_gate = wb.create_sheet("Gating_Parts")
    _, gate_last = _write_table(ws_gate, gating, start_row=1)
    c_roi = len(gating.columns) + 1
    ws_gate.cell(1, c_roi, "formula_rev_per_ntd_expedite").fill = NAVY_FILL
    ws_gate.cell(1, c_roi).font = HEADER_FONT
    # Col G (7) = primary_blocked_revenue_ntd, Col I (9) = primary_expedite_cost_ntd
    # (expediting the part on the WOs it primarily gates; same definition as revenue_per_ntd_expedite)
    for r in range(2, gate_last + 1):
        c = ws_gate.cell(r, c_roi, f"=IF(I{r}>0, G{r}/I{r}, 0)")
        c.number_format = '0.00"x"'
        c.font = BODY_FONT
        c.border = THIN_BORDER
    ws_gate.column_dimensions[get_column_letter(c_roi)].width = 24

    # 5. Supplier_Scorecard
    sup = pd.read_csv(TABLES / "13_supplier_scorecard.csv")
    ws_sup = wb.create_sheet("Supplier_Scorecard")
    _, sup_last = _write_table(ws_sup, sup, start_row=1)
    for r in range(2, sup_last + 1):
        tier = ws_sup.cell(r, len(sup.columns)).value
        if tier == "Critical":
            ws_sup.cell(r, len(sup.columns)).fill = CRIT_FILL
        elif tier == "Watch":
            ws_sup.cell(r, len(sup.columns)).fill = WARN_FILL
        else:
            ws_sup.cell(r, len(sup.columns)).fill = OK_FILL

    # 6. Safety_Stock_Decomp
    ss = pd.read_csv(TABLES / "14_safety_stock_decomposition.csv")
    ws_ss = wb.create_sheet("Safety_Stock_Decomp")
    _, ss_last = _write_table(ws_ss, ss, start_row=1)
    tot_r = ss_last + 1
    ws_ss.cell(tot_r, 1, "TOTAL").font = BOLD_FONT
    ws_ss.cell(tot_r, 1).fill = TOTAL_FILL
    # Cols N(14)=ss_demand_only_ntd, O(15)=ss_full_empirical_ntd, P(16)=ss_supplier_penalty_ntd, Q(17)=penalty_share_pct
    for col_i in (14, 15, 16):
        col_l = get_column_letter(col_i)
        cell = ws_ss.cell(tot_r, col_i, f"=SUM({col_l}2:{col_l}{ss_last})")
        cell.font = BOLD_FONT
        cell.fill = TOTAL_FILL
        cell.number_format = '"NT$"#,##0'
    pct_cell = ws_ss.cell(tot_r, 17, f"=P{tot_r}/O{tot_r}*100")
    pct_cell.font = BOLD_FONT
    pct_cell.fill = TOTAL_FILL
    pct_cell.number_format = '0.00"%"'

    # 7. EO_Aging_Matrix (Aging summary + Root cause + Item detail)
    eo_aging = pd.read_csv(TABLES / "16_eo_aging_summary.csv")
    eo_rc = pd.read_csv(TABLES / "17_eo_root_cause.csv")
    eo_items = pd.read_csv(TABLES / "15_eo_item_detail.csv")
    ws_eo = wb.create_sheet("EO_Aging_Matrix")
    ws_eo.cell(1, 1, "A. Inventory Aging & E&O Reserve Valuation (呆滯料帳齡分析)").font = SECTION_FONT
    _, eo_ag_last = _write_table(ws_eo, eo_aging, start_row=2, freeze_cell=None)
    tot_ag = eo_ag_last + 1
    ws_eo.cell(tot_ag, 1, "TOTAL").font = BOLD_FONT
    ws_eo.cell(tot_ag, 1).fill = TOTAL_FILL
    for ci, fmt in [(2, "#,##0"), (3, '"NT$"#,##0'), (4, '"NT$"#,##0'), (5, '0.00"%"')]:
        cl = get_column_letter(ci)
        c = ws_eo.cell(tot_ag, ci, f"=SUM({cl}3:{cl}{eo_ag_last})")
        c.font = BOLD_FONT
        c.fill = TOTAL_FILL
        c.number_format = fmt

    rc_start = tot_ag + 3
    ws_eo.cell(rc_start - 1, 1, "B. SLOB (>180d) Root-Cause Attribution").font = SECTION_FONT
    _, rc_last = _write_table(ws_eo, eo_rc, start_row=rc_start, freeze_cell=None)

    det_start = rc_last + 3
    ws_eo.cell(det_start - 1, 1, "C. Item-Level E&O, ABC-XYZ & Days of Supply (DOS)").font = SECTION_FONT
    _write_table(ws_eo, eo_items, start_row=det_start, freeze_cell=None)
    # TOTAL row holds NT$ sums wider than the per-bucket values; keep them from showing as ####
    for cl in ("C", "D"):
        ws_eo.column_dimensions[cl].width = max(ws_eo.column_dimensions[cl].width or 0, 17)

    # 8. Policy_Simulation (4-policy summary + 9-row stress test)
    pol = pd.read_csv(TABLES / "18_policy_simulation_summary.csv")
    stress = pd.read_csv(TABLES / "20_stress_test_scenarios.csv")
    ws_sim = wb.create_sheet("Policy_Simulation")
    ws_sim.cell(1, 1, "A. 156-Week Dynamic Policy Comparison (Baseline MOEA Cycle, Seed 2026)").font = SECTION_FONT
    _, pol_last = _write_table(ws_sim, pol, start_row=2, freeze_cell=None)
    st_start = pol_last + 3
    ws_sim.cell(st_start - 1, 1, "B. Stress-Test Scenarios (Baseline vs. +25% Surge vs. +3w IC Lead-Time Shock)").font = SECTION_FONT
    _write_table(ws_sim, stress, start_row=st_start, freeze_cell=None)

    # 9. Seed_Robustness (20 paired seeds summary table + live verification formulas)
    rob = pd.read_csv(TABLES / "22_seed_robustness_p3_vs_p4.csv")
    ws_rob = wb.create_sheet("Seed_Robustness")
    ws_rob.cell(1, 1, "20-Seed Paired CRN Robustness: P4 (LT & MOQ Program) vs. P3 (Dynamic MRP + TOC CTB)").font = SECTION_FONT
    _, rob_last = _write_table(ws_rob, rob, start_row=2, freeze_cell=None)
    # Add 2 live checks: the paired mean delta (E, K) must equal P4 mean - P3 mean.
    # The means are stored rounded (fill 2 dp, DIO 1 dp), so allow that rounding error.
    c_chk_f = len(rob.columns) + 1
    c_chk_d = len(rob.columns) + 2
    ws_rob.cell(2, c_chk_f, "check_fill_delta_vs_means").fill = NAVY_FILL
    ws_rob.cell(2, c_chk_f).font = HEADER_FONT
    ws_rob.cell(2, c_chk_d, "check_dio_delta_vs_means").fill = NAVY_FILL
    ws_rob.cell(2, c_chk_d).font = HEADER_FONT
    for r in range(3, rob_last + 1):
        cf = ws_rob.cell(r, c_chk_f, f'=IF(ABS((D{r}-C{r})-E{r})<=0.011, "PASS", "FAIL")')
        cf.font = BODY_FONT
        cf.border = THIN_BORDER
        cd = ws_rob.cell(r, c_chk_d, f'=IF(ABS((J{r}-I{r})-K{r})<=0.101, "PASS", "FAIL")')
        cd.font = BODY_FONT
        cd.border = THIN_BORDER
    ws_rob.column_dimensions[get_column_letter(c_chk_f)].width = 20
    ws_rob.column_dimensions[get_column_letter(c_chk_d)].width = 18

    # 10. MOEA_Macro_Cycle
    regimes = pd.read_csv(TABLES / "02_moea_regime_summary.csv")
    moea_m = pd.read_csv(TABLES / "01_moea_monthly_panel.csv")
    ws_moea = wb.create_sheet("MOEA_Macro_Cycle")
    ws_moea.cell(1, 1, "A. Official MOEA Taiwan Electronics Regimes (2019–2026)").font = SECTION_FONT
    _, reg_last = _write_table(ws_moea, regimes, start_row=2, freeze_cell=None)
    ws_moea.cell(reg_last + 2, 1, "B. Official Monthly Panel (Export Orders USD M, Production Index 2021=100, Inventory Ratio %)").font = SECTION_FONT
    _write_table(ws_moea, moea_m, start_row=reg_last + 3, freeze_cell=None)

    # 11. Assumptions (Explicit Real vs. Modelled & §4 Limitations)
    ws_assump = wb.create_sheet("Assumptions")
    assump_rows = [
        ("Category", "Item", "Specification / Disclosure"),
        ("Real Official Data", "MOEA Export Orders (16361, 16362)", "Official monthly Taiwan ICT & Electronic export orders (1984-01 through 2026-10), downloaded directly from MOEA Department of Statistics."),
        ("Real Official Data", "MOEA Production & Inventory Ratio (16367, 16368)", "Official monthly SA production index & inventory ratio (存貨率) for Industries 26, 27, 29, and C (1982-01 through 2026-09)."),
        ("Real Signal to Watch", "Sep 2026 Industry 27 Inflection", "Ind. 27 production fell -22.6% MoM (384.33 -> 297.42) while its inventory ratio ticked up 47.86% -> 53.67%. Flagged as a leading watch signal, not a confirmed downturn."),
        ("Modelled ERP Plant", "Representative Northern Taiwan Facility", "Seeded (seed=2026) Taoyuan-Hsinchu industrial electronics & semi-equipment sub-assembly plant: 6 FGs, 12 SAs, 60 RMs, 115 BOM edges, 18 suppliers, snapshot 2026-09-28."),
        ("Limitation 1", "Free Expediting in P3/P4", "Dynamic policies P3/P4 trim 1 week off deliveries >3 weeks late (109 POs in P3, 69 in P4 in baseline) without charging expedite fees; P3's fill advantage over P1/P2 is an upper bound."),
        ("Limitation 2", "Lost-Sales Demand Model", "Unfilled weekly demand is treated as lost revenue rather than backlogged; in industrial B2B electronics, lost revenue represents an upper bound (revenue at risk / delayed)."),
        ("Limitation 3", "Baseline Sequencing vs. Snapshot FIFO", "156-week simulator P1/P2 uses priority-blind FG item-ID order, whereas 16-week CTB snapshot uses chronological booking-order FIFO."),
        ("Limitation 4", "Uncosted MOQ & Supplier Programme", "P4's 45% MOQ cut (PAS MOQ>=1,000) and 35% LT drift/sigma reduction on 3 US/EU IC suppliers do not include administrative PO-processing or supplier-development costs."),
        ("Limitation 5", "Single Plant, Material-Only CTB", "No sub-assembly/final-assembly machine or labour capacity constraints; CTB evaluates material availability only."),
    ]
    for r_i, row in enumerate(assump_rows, start=1):
        for c_i, val in enumerate(row, start=1):
            c = ws_assump.cell(r_i, c_i, val)
            c.border = THIN_BORDER
            if r_i == 1:
                c.fill = NAVY_FILL
                c.font = HEADER_FONT
            else:
                c.font = BOLD_FONT if c_i <= 2 else BODY_FONT
                c.alignment = Alignment(wrap_text=True, vertical="top")
    ws_assump.column_dimensions["A"].width = 22
    ws_assump.column_dimensions["B"].width = 36
    ws_assump.column_dimensions["C"].width = 96

    # Populate Executive_Summary with LIVE cross-sheet formulas!
    ws_exec.cell(1, 1, "Taiwan Electronics MRP, Clear-to-Build (齊料率) & E&O (呆滯料) Control Tower").font = TITLE_FONT
    ws_exec.cell(2, 1, f"Snapshot as of {kpis['as_of_date']} | Anchored to Official MOEA Electronics/ICT Data through {kpis['moea_latest_orders_ym']}").font = Font(name="Segoe UI", italic=True, color="51606F", size=10)

    ws_exec.cell(4, 1, "Live Control Tower KPIs (Cross-Sheet Excel Formulas)").font = SECTION_FONT
    kpi_headers = ["Control Tower Pillar", "Metric", "Live Value", "Formula Source"]
    for ci, h in enumerate(kpi_headers, start=1):
        c = ws_exec.cell(5, ci, h)
        c.fill = NAVY_FILL
        c.font = HEADER_FONT

    exec_kpis = [
        ("MRP Action Queue", "Total Action Messages (16-Week Horizon)", f"=COUNTA(MRP_Action_Queue!A2:A{act_last})", "#,##0", "MRP_Action_Queue"),
        ("MRP Action Queue", "Critical / Past-Due Action Messages", f'=COUNTIF(MRP_Action_Queue!B2:B{act_last}, "Critical")', "#,##0", "MRP_Action_Queue"),
        ("MRP Action Queue", "Open PO Value Flagged for Pull-In / Expedite", f'=SUMIF(MRP_Action_Queue!A2:A{act_last}, "PULL_IN_EXPEDITE", MRP_Action_Queue!I2:I{act_last})', '"NT$"#,##0', "MRP_Action_Queue"),
        ("MRP Action Queue", "Stale ECO Open PO Value to Cancel Immediately", f'=SUMIF(MRP_Action_Queue!A2:A{act_last}, "CANCEL_PO", MRP_Action_Queue!I2:I{act_last})', '"NT$"#,##0', "MRP_Action_Queue"),
        ("Clear-to-Build (TOC)", "16-Week Order Book Revenue", f"=SUM(CTB_Work_Orders!O2:O{ctb_last})", '"NT$"#,##0', "CTB_Work_Orders"),
        ("Clear-to-Build (TOC)", "Revenue Unlocked under TOC Allocation", f"=SUM(CTB_Work_Orders!P2:P{ctb_last})", '"NT$"#,##0', "CTB_Work_Orders"),
        ("Clear-to-Build (TOC)", "TOC Revenue CTB Rate (%)", "=C11/C10*100", '0.00"%"', "Derived Formula"),
        ("Clear-to-Build (TOC)", "Primary Blocked Revenue Driven by Top 4 Gating ICs", f"=SUM(Gating_Parts!G2:G{gate_last})", '"NT$"#,##0', "Gating_Parts"),
        ("Supplier Risk & SS", "Critical-Risk Suppliers (OTD <65% or Drift >=1.8w)", f'=COUNTIF(Supplier_Scorecard!R2:R{sup_last}, "Critical")', "#,##0", "Supplier_Scorecard"),
        ("Supplier Risk & SS", "Total 95%-Service Empirical Safety Stock", f"=Safety_Stock_Decomp!O{tot_r}", '"NT$"#,##0', "Safety_Stock_Decomp"),
        ("Supplier Risk & SS", "Supplier Lead-Time Unreliability Penalty (%)", f"=Safety_Stock_Decomp!Q{tot_r}", '0.00"%"', "Safety_Stock_Decomp"),
        ("E&O (呆滯料)", "Total On-Hand Inventory Value", f"=EO_Aging_Matrix!C{tot_ag}", '"NT$"#,##0', "EO_Aging_Matrix"),
        ("E&O (呆滯料)", "Required E&O Reserve (呆滯料提列)", f"=EO_Aging_Matrix!D{tot_ag}", '"NT$"#,##0', "EO_Aging_Matrix"),
        ("20-Seed Robustness", "P4 vs. P3 Mean DIO Savings (Baseline, 20 Seeds)", "=Seed_Robustness!K3", '+0.00;-0.00;0.00', "Seed_Robustness"),
        ("20-Seed Robustness", "P4 vs. P3 Mean Fill Trade-off (Baseline, 20 Seeds)", "=Seed_Robustness!E3", '+0.00"pp";-0.00"pp";0.00"pp"', "Seed_Robustness"),
    ]
    for idx, (pillar, metric, formula, fmt, src) in enumerate(exec_kpis, start=6):
        ws_exec.cell(idx, 1, pillar).font = BOLD_FONT
        ws_exec.cell(idx, 2, metric).font = BODY_FONT
        val_c = ws_exec.cell(idx, 3, formula)
        val_c.font = BOLD_FONT
        val_c.fill = SUB_FILL
        val_c.number_format = fmt
        ws_exec.cell(idx, 4, src).font = Font(name="Segoe UI", size=9, color="64748B")
        for ci in range(1, 5):
            ws_exec.cell(idx, ci).border = THIN_BORDER

    ws_exec.column_dimensions["A"].width = 22
    ws_exec.column_dimensions["B"].width = 48
    ws_exec.column_dimensions["C"].width = 22
    ws_exec.column_dimensions["D"].width = 22

    # Embed hero chart if present
    hero = FIGURES / "06_policy_simulation_tradeoff.png"
    if hero.exists():
        img = XLImage(str(hero))
        img.width = 760
        img.height = 306
        ws_exec.add_image(img, "F4")

    OUT_XLSX.parent.mkdir(parents=True, exist_ok=True)
    wb.save(OUT_XLSX)
    print(f"Saved Excel Planner Workbench: {OUT_XLSX.relative_to(ROOT)} ({OUT_XLSX.stat().st_size:,} bytes)")
    return OUT_XLSX


if __name__ == "__main__":
    build_workbook()
