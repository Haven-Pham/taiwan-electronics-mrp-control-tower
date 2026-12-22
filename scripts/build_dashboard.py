"""Build dashboard/data.json and dashboard/workday-data.js from reports/tables and data/processed/summary_kpis.json."""
from __future__ import annotations

import json
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
PROC = ROOT / "data" / "processed"
OUT_JSON = ROOT / "dashboard" / "data.json"
OUT_WORKDAY = ROOT / "dashboard" / "workday-data.js"
WORKDAY_PART = "RM-PCB-001"  # has both covered and short weeks, so the bar chart shows both


def _records(df: pd.DataFrame) -> list[dict]:
    return json.loads(df.to_json(orient="records", date_format="iso"))


def build_dashboard_data() -> Path:
    kpis = json.loads((PROC / "summary_kpis.json").read_text(encoding="utf-8"))

    moea = pd.read_csv(TABLES / "01_moea_monthly_panel.csv")
    moea_slim = moea[["ym", "eo_elec_usd_m", "eo_ict_usd_m", "prod_26", "prod_27", "inv_ratio_26", "inv_ratio_27", "inv_ratio_c"]].copy()

    actions = pd.read_csv(TABLES / "06_po_action_messages.csv")
    mrp_sum = pd.read_csv(TABLES / "05_mrp_item_summary.csv")
    moq_by_comm = (
        mrp_sum[mrp_sum["planned_spend_ntd"] > 0]
        .groupby("commodity", as_index=False)
        .agg(planned_spend_ntd=("planned_spend_ntd", "sum"), moq_excess_value_ntd=("moq_excess_value_ntd", "sum"))
        .sort_values("planned_spend_ntd", ascending=False)
    )
    moq_by_comm["net_spend_ntd"] = (moq_by_comm["planned_spend_ntd"] - moq_by_comm["moq_excess_value_ntd"]).round(2)

    ctb_comp = pd.read_csv(TABLES / "10_ctb_policy_comparison.csv")
    wo_fifo = pd.read_csv(TABLES / "07_ctb_work_orders_fifo.csv")
    wo_tier1 = pd.read_csv(TABLES / "08_ctb_work_orders_tier1.csv")
    wo_toc = pd.read_csv(TABLES / "09_ctb_work_orders_toc.csv")
    gating_fifo = pd.read_csv(TABLES / "11_ctb_gating_parts_fifo.csv")
    gating_toc = pd.read_csv(TABLES / "12_ctb_gating_parts_toc.csv")

    suppliers = pd.read_csv(TABLES / "13_supplier_scorecard.csv")
    ss = pd.read_csv(TABLES / "14_safety_stock_decomposition.csv")
    ss_by_comm = (
        ss.groupby("commodity", as_index=False)
        .agg(
            ss_demand_only_ntd=("ss_demand_only_ntd", "sum"),
            ss_supplier_penalty_ntd=("ss_supplier_penalty_ntd", "sum"),
            ss_full_empirical_ntd=("ss_full_empirical_ntd", "sum"),
        )
        .sort_values("ss_full_empirical_ntd", ascending=False)
    )

    eo_aging = pd.read_csv(TABLES / "16_eo_aging_summary.csv")
    eo_rc = pd.read_csv(TABLES / "17_eo_root_cause.csv")
    eo_items = pd.read_csv(TABLES / "15_eo_item_detail.csv")
    eo_top = eo_items[eo_items["slob_180d_value_ntd"] > 0][
        [
            "item_id",
            "item_name",
            "commodity",
            "lifecycle_status",
            "abc_xyz",
            "on_hand_qty",
            "on_hand_value_ntd",
            "slob_180d_value_ntd",
            "eo_reserve_ntd",
            "days_of_supply",
            "primary_excess_driver",
        ]
    ].head(25)

    sim_sum = pd.read_csv(TABLES / "18_policy_simulation_summary.csv")
    stress = pd.read_csv(TABLES / "20_stress_test_scenarios.csv")
    robustness = pd.read_csv(TABLES / "22_seed_robustness_p3_vs_p4.csv")

    wo_cols = [
        "wo_id",
        "horizon_week",
        "fg_item_id",
        "customer_name",
        "customer_tier",
        "order_qty",
        "buildable_qty",
        "short_qty",
        "ctb_pct",
        "ctb_status",
        "primary_gating_item",
        "order_revenue_ntd",
        "revenue_unlocked_ntd",
        "revenue_blocked_ntd",
    ]

    payload = {
        "kpis": kpis,
        "moea_monthly": _records(moea_slim),
        "moq_by_commodity": _records(moq_by_comm),
        "po_actions": _records(actions),
        "ctb_policy_comparison": _records(ctb_comp),
        "ctb_work_orders": {
            "fifo": _records(wo_fifo[wo_cols]),
            "tier1_priority": _records(wo_tier1[wo_cols]),
            "bottleneck_throughput": _records(wo_toc[wo_cols]),
        },
        "ctb_gating": {
            "fifo": _records(gating_fifo[gating_fifo["primary_gating_wos"] > 0]),
            "tier1_priority": _records(gating_toc[gating_toc["primary_gating_wos"] > 0]),
            "bottleneck_throughput": _records(gating_toc[gating_toc["primary_gating_wos"] > 0]),
        },
        "suppliers": _records(suppliers),
        "ss_by_commodity": _records(ss_by_comm),
        "eo_aging": _records(eo_aging),
        "eo_root_cause": _records(eo_rc),
        "eo_top_items": _records(eo_top),
        "policy_simulation": _records(sim_sum),
        "stress_test": _records(stress),
        "seed_robustness": _records(robustness),
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"Saved {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size:,} bytes)")
    return OUT_JSON


def build_workday_data() -> Path:
    """Numbers shown on dashboard/workday.html. A script file, so the page also opens straight from disk."""
    k = json.loads((PROC / "summary_kpis.json").read_text(encoding="utf-8"))
    n = k["mrp"]["action_counts"]
    grid = pd.read_csv(TABLES / "04_mrp_weekly_grid.csv")
    part = grid[grid["item_id"] == WORKDAY_PART].sort_values("week")
    balance = part["beginning_oh"].iloc[0] + (part["scheduled_receipts"] - part["gross_req"]).cumsum()
    data = {
        "bom_lines": k["erp_counts"]["bom_edges"], "open_pos": k["erp_counts"]["open_pos"],
        "parts": k["erp_counts"]["purchased_components"], "weeks": len(part),
        "short_parts": k["mrp"]["items_with_shortage_no_plan"], "actions": k["mrp"]["total_action_messages"],
        "new_po": n["PAST_DUE_NEW_PO"] + n["NEW_PO_RELEASE"], "pull_in": n["PULL_IN_EXPEDITE"],
        "push_out": n["PUSH_OUT"], "cancel": n["CANCEL_PO"],
        "full_ctb_pct": k["ctb_toc_throughput"]["full_ctb_wo_rate_pct"], "slow_pct": k["eo"]["slob_180d_share_pct"],
        "otd_pct": k["supplier_and_ss"]["overall_otd_pct"],
        "balance_part": WORKDAY_PART, "balance": [round(v) for v in balance],
    }
    OUT_WORKDAY.write_text("window.WORKDAY = " + json.dumps(data) + ";\n", encoding="utf-8")
    print(f"Saved {OUT_WORKDAY.relative_to(ROOT)}")
    return OUT_WORKDAY


if __name__ == "__main__":
    build_dashboard_data()
    build_workday_data()
