"""Run the full Taiwan Electronics MRP, CTB, Supplier OTD & E&O Control Tower pipeline."""
from __future__ import annotations

import json
import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mrp_tower.ctb_allocator import run_ctb_allocation
from mrp_tower.erp_generator import AS_OF_DATE, generate_erp_dataset
from mrp_tower.macro_cycle import (
    build_weekly_demand_index,
    compute_order_inventory_lead_lag,
    load_moea_panel,
    summarize_regimes,
)
from mrp_tower.mrp_engine import run_time_phased_mrp
from mrp_tower.simulator import run_policy_comparison, run_seed_robustness
from mrp_tower.supplier_eo import (
    analyze_eo_inventory,
    compute_supplier_scorecard,
    decompose_safety_stock_cost,
)
from mrp_tower.warehouse import build_duckdb_warehouse


def main() -> int:
    raw_dir = ROOT / "data" / "raw"
    proc_dir = ROOT / "data" / "processed"
    tables_dir = ROOT / "reports" / "tables"
    sql_dir = ROOT / "sql"
    proc_dir.mkdir(parents=True, exist_ok=True)
    tables_dir.mkdir(parents=True, exist_ok=True)

    print("1/6 Loading official MOEA macro datasets...")
    moea_panel = load_moea_panel(raw_dir, start_year=2019)
    regimes = summarize_regimes(moea_panel)
    lead_lag = compute_order_inventory_lead_lag(moea_panel, max_lag=6)
    weekly_macro = build_weekly_demand_index(moea_panel, start_date="2022-01-03", end_date=str(AS_OF_DATE.date()))

    print("2/6 Generating deterministic ERP dataset anchored to MOEA cycle...")
    erp = generate_erp_dataset(weekly_macro, seed=2026)

    erp.items.to_csv(proc_dir / "erp_items.csv", index=False)
    erp.bom.to_csv(proc_dir / "erp_bom.csv", index=False)
    erp.suppliers.to_csv(proc_dir / "erp_suppliers.csv", index=False)
    erp.work_orders.to_csv(proc_dir / "erp_work_orders.csv", index=False)
    erp.purchase_orders.to_csv(proc_dir / "erp_purchase_orders.csv", index=False)
    erp.goods_receipts.to_csv(proc_dir / "erp_goods_receipts.csv", index=False)
    erp.inventory_lots.to_csv(proc_dir / "erp_inventory_lots.csv", index=False)
    erp.weekly_demand_history.to_csv(proc_dir / "erp_weekly_demand_history.csv", index=False)

    print("3/6 Building DuckDB ERP warehouse and running SQL views...")
    sql_out = build_duckdb_warehouse(proc_dir / "erp_mrp.duckdb", sql_dir, erp, moea_panel)

    print("4/6 Running Time-Phased MRP & 3-Policy CTB Allocation (FIFO vs. Tier-1 vs. TOC Throughput)...")
    mrp_grid, po_actions, mrp_item_summary = run_time_phased_mrp(erp)
    wo_ctb_fifo, gating_fifo, ctb_kpi_fifo = run_ctb_allocation(erp, policy="fifo")
    wo_ctb_tier1, gating_tier1, ctb_kpi_tier1 = run_ctb_allocation(erp, policy="tier1_priority")
    wo_ctb_toc, gating_toc, ctb_kpi_toc = run_ctb_allocation(erp, policy="bottleneck_throughput")
    ctb_policy_compare = pd.DataFrame([ctb_kpi_fifo, ctb_kpi_tier1, ctb_kpi_toc])

    print("5/6 Running Supplier OTD, Safety-Stock Decomposition & E&O Aging...")
    supplier_card = compute_supplier_scorecard(erp)
    ss_decomp = decompose_safety_stock_cost(erp)
    item_eo, eo_aging, eo_root_cause, eo_kpis = analyze_eo_inventory(erp)

    print("6/6 Running 4-Policy 156-Week Dynamic Cycle Simulation + Stress Tests...")
    policy_summary, policy_weekly, stress_df = run_policy_comparison(erp, seed=2026)
    print("    + P3 vs P4 paired robustness across 20 CRN seeds (2026-2045)...")
    _, seed_robust = run_seed_robustness(erp, seeds=range(2026, 2046))

    exports = {
        "01_moea_monthly_panel.csv": moea_panel,
        "02_moea_regime_summary.csv": regimes,
        "03_moea_lead_lag.csv": lead_lag,
        "04_mrp_weekly_grid.csv": mrp_grid,
        "05_mrp_item_summary.csv": mrp_item_summary,
        "06_po_action_messages.csv": po_actions,
        "07_ctb_work_orders_fifo.csv": wo_ctb_fifo,
        "08_ctb_work_orders_tier1.csv": wo_ctb_tier1,
        "09_ctb_work_orders_toc.csv": wo_ctb_toc,
        "10_ctb_policy_comparison.csv": ctb_policy_compare,
        "11_ctb_gating_parts_fifo.csv": gating_fifo,
        "12_ctb_gating_parts_toc.csv": gating_toc,
        "13_supplier_scorecard.csv": supplier_card,
        "14_safety_stock_decomposition.csv": ss_decomp,
        "15_eo_item_detail.csv": item_eo,
        "16_eo_aging_summary.csv": eo_aging,
        "17_eo_root_cause.csv": eo_root_cause,
        "18_policy_simulation_summary.csv": policy_summary,
        "19_policy_simulation_weekly.csv": policy_weekly,
        "20_stress_test_scenarios.csv": stress_df,
        "21_sql_supply_coverage.csv": sql_out["sql_supply_coverage"],
        "22_seed_robustness_p3_vs_p4.csv": seed_robust,
    }
    for fname, df in exports.items():
        df.to_csv(tables_dir / fname, index=False)

    toc_lift_ntd = round(ctb_kpi_toc["revenue_unlocked_ntd"] - ctb_kpi_fifo["revenue_unlocked_ntd"], 2)
    tier1_lift_ntd = round(ctb_kpi_tier1["revenue_unlocked_ntd"] - ctb_kpi_fifo["revenue_unlocked_ntd"], 2)
    ss_tot_ntd = round(float(ss_decomp["ss_full_empirical_ntd"].sum()), 2)
    ss_pen_ntd = round(float(ss_decomp["ss_supplier_penalty_ntd"].sum()), 2)
    p1 = policy_summary[policy_summary["policy"] == "P1_Static_Textbook_MRP"].iloc[0].to_dict()
    p3 = policy_summary[policy_summary["policy"] == "P3_Dynamic_MRP_TOC_CTB"].iloc[0].to_dict()
    p4 = policy_summary[policy_summary["policy"] == "P4_Supplier_LT_MOQ_Program"].iloc[0].to_dict()

    def _year_mean(col: str, year: int) -> float:
        # Calendar-year mean of available months (YTD for the current year)
        sub = moea_panel[moea_panel["month"].dt.year == year].dropna(subset=[col])
        return round(float(sub[col].mean()), 1)

    inv_last = moea_panel.dropna(subset=["inv_ratio_27"]).iloc[-2:]
    moea_kpis = {
        "latest_eo_elec_usd_m": float(moea_panel.dropna(subset=["eo_elec_usd_m"])["eo_elec_usd_m"].iloc[-1]),
        "latest_eo_ict_usd_m": float(moea_panel.dropna(subset=["eo_ict_usd_m"])["eo_ict_usd_m"].iloc[-1]),
        "inv_ratio_26_avg_2021_pct": _year_mean("inv_ratio_26", 2021),
        "inv_ratio_26_avg_2023_pct": _year_mean("inv_ratio_26", 2023),
        "inv_ratio_27_avg_2023_pct": _year_mean("inv_ratio_27", 2023),
        "inv_ratio_27_avg_2026ytd_pct": _year_mean("inv_ratio_27", 2026),
        "eo_elec_avg_2023_usd_m": _year_mean("eo_elec_usd_m", 2023),
        "eo_elec_avg_2026ytd_usd_m": _year_mean("eo_elec_usd_m", 2026),
        "prod_27_avg_2023": _year_mean("prod_27", 2023),
        "prod_27_avg_2026ytd": _year_mean("prod_27", 2026),
        "prod_27_prev_month": float(inv_last["prod_27"].iloc[0]),
        "prod_27_latest_month": float(inv_last["prod_27"].iloc[1]),
        "inv_ratio_27_prev_month_pct": float(inv_last["inv_ratio_27"].iloc[0]),
        "inv_ratio_27_latest_month_pct": float(inv_last["inv_ratio_27"].iloc[1]),
    }

    summary_kpis = {
        "as_of_date": str(AS_OF_DATE.date()),
        "moea": moea_kpis,
        "moea_latest_orders_ym": str(moea_panel.dropna(subset=["eo_elec_usd_m"])["ym"].iloc[-1]),
        "moea_latest_inventory_ym": str(moea_panel.dropna(subset=["inv_ratio_26"])["ym"].iloc[-1]),
        "erp_counts": {
            "finished_goods": int((erp.items["item_type"] == "FG").sum()),
            "sub_assemblies": int((erp.items["item_type"] == "SA").sum()),
            "purchased_components": int((erp.items["item_type"] == "RM").sum()),
            "bom_edges": int(len(erp.bom)),
            "suppliers": int(len(erp.suppliers)),
            "open_work_orders_16w": int(len(erp.work_orders)),
            "historical_closed_pos": int((erp.purchase_orders["status"] == "Closed").sum()),
            "open_pos": int((erp.purchase_orders["status"] == "Open").sum()),
            "inventory_lots": int(len(erp.inventory_lots)),
        },
        "mrp": {
            "items_with_shortage_no_plan": int((mrp_item_summary["first_shortage_week"].notna()).sum()),
            "total_action_messages": int(len(po_actions)),
            "action_counts": po_actions["action_type"].value_counts().to_dict() if not po_actions.empty else {},
            "total_planned_spend_ntd": round(float(mrp_item_summary["planned_spend_ntd"].sum()), 2),
            "moq_excess_spend_ntd": round(float(mrp_item_summary["moq_excess_value_ntd"].sum()), 2),
            "moq_excess_share_pct": round(
                float(mrp_item_summary["moq_excess_value_ntd"].sum() / max(mrp_item_summary["planned_spend_ntd"].sum(), 1.0) * 100.0),
                2,
            ),
        },
        "ctb_fifo": ctb_kpi_fifo,
        "ctb_tier1_priority": ctb_kpi_tier1,
        "ctb_toc_throughput": ctb_kpi_toc,
        "ctb_tier1_revenue_delta_ntd": tier1_lift_ntd,
        "ctb_toc_revenue_lift_ntd": toc_lift_ntd,
        "supplier_and_ss": {
            "overall_otd_pct": round(float(erp.goods_receipts["on_time_flag"].mean() * 100.0), 2),
            "critical_suppliers_count": int((supplier_card["risk_tier"] == "Critical").sum()),
            "ss_full_empirical_ntd": ss_tot_ntd,
            "ss_demand_only_ntd": round(float(ss_decomp["ss_demand_only_ntd"].sum()), 2),
            "ss_supplier_penalty_ntd": ss_pen_ntd,
            "ss_supplier_penalty_share_pct": round(ss_pen_ntd / max(ss_tot_ntd, 1.0) * 100.0, 2),
        },
        "eo": eo_kpis,
        "simulation_comparison": {
            "p1_revenue_fill_pct": p1["revenue_fill_rate_pct"],
            "p3_revenue_fill_pct": p3["revenue_fill_rate_pct"],
            "p4_revenue_fill_pct": p4["revenue_fill_rate_pct"],
            "p1_dio_days": p1["dio_days"],
            "p3_dio_days": p3["dio_days"],
            "p4_dio_days": p4["dio_days"],
            "p1_lost_revenue_3yr_ntd": p1["lost_revenue_3yr_ntd"],
            "p3_lost_revenue_3yr_ntd": p3["lost_revenue_3yr_ntd"],
            "p4_lost_revenue_3yr_ntd": p4["lost_revenue_3yr_ntd"],
            "p4_vs_p1_revenue_saved_3yr_ntd": round(p1["lost_revenue_3yr_ntd"] - p4["lost_revenue_3yr_ntd"], 2),
            "p3_vs_p1_revenue_saved_3yr_ntd": round(p1["lost_revenue_3yr_ntd"] - p3["lost_revenue_3yr_ntd"], 2),
            "p4_vs_p3_extra_lost_revenue_3yr_ntd": round(p4["lost_revenue_3yr_ntd"] - p3["lost_revenue_3yr_ntd"], 2),
            "p3_vs_p4_avg_inventory_delta_ntd": round(p3["avg_inventory_ntd"] - p4["avg_inventory_ntd"], 2),
            "p3_expedited_pos_free": int(p3["expedited_pos"]),
            "p4_expedited_pos_free": int(p4["expedited_pos"]),
        },
        "stress_test": {
            f"{r['scenario']}|{r['policy']}": {
                "revenue_fill_rate_pct": r["revenue_fill_rate_pct"],
                "dio_days": r["dio_days"],
                "lost_revenue_3yr_ntd": r["lost_revenue_3yr_ntd"],
            }
            for r in stress_df.to_dict(orient="records")
        },
        "seed_robustness_p3_vs_p4": seed_robust.set_index("scenario").to_dict(orient="index"),
    }
    (proc_dir / "summary_kpis.json").write_text(
        json.dumps(summary_kpis, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("\n=== CTB POLICY COMPARISON ===")
    print(ctb_policy_compare[["policy", "full_ctb_wo_rate_pct", "revenue_ctb_rate_pct", "tier1_revenue_ctb_pct", "revenue_unlocked_ntd"]].to_string(index=False))
    print("\n=== 4-POLICY SIMULATION SUMMARY ===")
    print(policy_summary[["policy", "revenue_fill_rate_pct", "high_margin_fill_rate_pct", "dio_days", "avg_inventory_ntd", "lost_revenue_3yr_ntd"]].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
