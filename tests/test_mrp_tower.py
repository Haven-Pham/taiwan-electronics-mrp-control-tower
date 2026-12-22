"""Unit tests and mathematical invariant checks for taiwan-electronics-mrp-control-tower."""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

from mrp_tower.ctb_allocator import run_ctb_allocation
from mrp_tower.erp_generator import AS_OF_DATE, explode_bom_flat, generate_erp_dataset
from mrp_tower.macro_cycle import (
    build_weekly_demand_index,
    compute_order_inventory_lead_lag,
    load_moea_panel,
    parse_roc_ym,
    summarize_regimes,
)
from mrp_tower.mrp_engine import explode_work_orders_to_rm, run_time_phased_mrp, validate_bom_dag
from mrp_tower.simulator import run_policy_comparison
from mrp_tower.supplier_eo import (
    analyze_eo_inventory,
    compute_supplier_scorecard,
    decompose_safety_stock_cost,
)
from mrp_tower.warehouse import build_duckdb_warehouse

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"


@pytest.fixture(scope="module")
def moea_panel() -> pd.DataFrame:
    return load_moea_panel(RAW_DIR, start_year=2019)


@pytest.fixture(scope="module")
def erp(moea_panel: pd.DataFrame):
    weekly = build_weekly_demand_index(moea_panel, start_date="2022-01-03", end_date=str(AS_OF_DATE.date()))
    return generate_erp_dataset(weekly, seed=2026)


def test_parse_roc_ym():
    assert parse_roc_ym("11509") == pd.Timestamp("2026-09-01")
    assert parse_roc_ym("07301") == pd.Timestamp("1984-01-01")
    assert pd.isna(parse_roc_ym("11513"))
    assert pd.isna(parse_roc_ym("bad"))


def test_moea_real_cycle_facts(moea_panel: pd.DataFrame):
    regimes = summarize_regimes(moea_panel)
    assert len(regimes) == 4
    r_2023 = regimes.loc[regimes["regime"].str.contains("2023")].iloc[0]
    r_surge = regimes.loc[regimes["regime"].str.contains("2024-2026")].iloc[0]
    assert r_2023["avg_inv_ratio_26_pct"] > 80.0
    assert r_surge["avg_eo_elec_usd_m"] > r_2023["avg_eo_elec_usd_m"]

    ll = compute_order_inventory_lead_lag(moea_panel, max_lag=4)
    assert len(ll) == 9
    assert ll["corr_elec_orders_vs_inv26"].between(-1.0, 1.0).all()


def test_bom_dag_validation_and_cycle_rejection(erp):
    stats = validate_bom_dag(erp.bom, erp.items)
    assert stats["nodes"] == len(erp.items)
    assert stats["edges"] == len(erp.bom)

    # Inject a synthetic cycle SA-CPU-MAIN -> FG-IPC-800 and verify rejection
    cyclic = pd.concat(
        [
            erp.bom,
            pd.DataFrame(
                [{"parent_item_id": "SA-CPU-MAIN", "child_item_id": "FG-IPC-800", "qty_per": 1.0, "scrap_factor": 0.0, "alternate_item_id": None}]
            ),
        ],
        ignore_index=True,
    )
    with pytest.raises(ValueError, match="cycle"):
        validate_bom_dag(cyclic, erp.items)


def test_mrp_balance_and_lot_sizing_invariants(erp):
    grid, actions, summary = run_time_phased_mrp(erp)
    assert len(grid) == 60 * 16

    # Accounting identity on every single item-week cell
    calc_end = grid["beginning_oh"] + grid["scheduled_receipts"] + grid["planned_order_receipt"] - grid["gross_req"]
    assert np.allclose(grid["ending_oh"], calc_end, atol=1e-2)

    # Beginning inventory of week w == Ending inventory of week w-1
    for _, grp in grid.groupby("item_id"):
        g = grp.sort_values("week")
        assert np.allclose(g["beginning_oh"].iloc[1:].to_numpy(), g["ending_oh"].iloc[:-1].to_numpy(), atol=1e-2)

    # Planned order receipts obey MOQ and order_multiple
    rm_rules = erp.items[erp.items["item_type"] == "RM"].set_index("item_id")[["moq", "order_multiple"]]
    planned = grid[grid["planned_order_receipt"] > 0].merge(rm_rules, left_on="item_id", right_index=True)
    assert (planned["planned_order_receipt"] >= planned["moq"] - 1e-6).all()
    assert ((planned["planned_order_receipt"] % planned["order_multiple"]).abs() < 1e-6).all()

    # Action messages must include PULL_IN_EXPEDITE and CANCEL_PO (stale ECO POs)
    assert "PULL_IN_EXPEDITE" in set(actions["action_type"])
    assert "CANCEL_PO" in set(actions["action_type"])
    assert (summary["moq_excess_value_ntd"] >= 0).all()


def test_ctb_conservation_and_priority_allocation(erp):
    wo_fifo, gating_fifo, kpi_fifo = run_ctb_allocation(erp, policy="fifo")
    wo_t1, _, kpi_t1 = run_ctb_allocation(erp, policy="tier1_priority")
    wo_toc, _, kpi_toc = run_ctb_allocation(erp, policy="bottleneck_throughput")

    for df in (wo_fifo, wo_t1, wo_toc):
        assert (df["buildable_qty"] + df["short_qty"] == df["order_qty"]).all()
        assert (df["buildable_qty"] >= 0).all()
        assert np.allclose(df["revenue_unlocked_ntd"] + df["revenue_blocked_ntd"], df["order_revenue_ntd"], atol=1e-2)

    assert len(gating_fifo) > 0
    assert kpi_t1["tier1_revenue_ctb_pct"] >= kpi_fifo["tier1_revenue_ctb_pct"]
    assert kpi_toc["revenue_unlocked_ntd"] > kpi_fifo["revenue_unlocked_ntd"]


def test_supplier_ss_and_eo_invariants(erp):
    card = compute_supplier_scorecard(erp)
    assert len(card) == 18
    assert card["otd_rate_pct"].between(0.0, 100.0).all()

    ss = decompose_safety_stock_cost(erp)
    assert (ss["ss_full_empirical_ntd"] + 1e-6 >= ss["ss_demand_only_ntd"]).all()
    assert (ss["ss_supplier_penalty_ntd"] >= 0).all()

    item_eo, aging, root_cause, kpis = analyze_eo_inventory(erp)
    assert np.isclose(aging["inventory_value_ntd"].sum(), kpis["total_inventory_value_ntd"], atol=1.0)
    assert np.isclose(aging["value_share_pct"].sum(), 100.0, atol=0.1)
    assert "ECO_PhaseOut" in set(root_cause["excess_driver"])
    assert kpis["avoided_eco_po_ntd"] > 0


def test_duckdb_sql_reconciles_with_python(erp, moea_panel, tmp_path):
    sql_out = build_duckdb_warehouse(tmp_path / "test_erp.duckdb", SQL_DIR, erp, moea_panel)

    # 1. BOM explosion Recursive CTE == Python explode_bom_flat
    py_bom = explode_bom_flat(erp.bom, erp.items).sort_values(["fg_item_id", "rm_item_id"]).reset_index(drop=True)
    sql_bom = sql_out["sql_bom_exploded"].sort_values(["fg_item_id", "rm_item_id"]).reset_index(drop=True)
    assert len(py_bom) == len(sql_bom)
    assert np.allclose(py_bom["effective_qty_per_fg"], sql_bom["effective_qty_per_fg"], atol=1e-6)

    # 2. Weekly Gross Requirements SQL == Python
    py_gross = (
        explode_work_orders_to_rm(erp.work_orders, erp.bom, erp.items)
        .groupby(["rm_item_id", "req_week"], as_index=False)["gross_req_qty"]
        .sum()
        .sort_values(["rm_item_id", "req_week"])
        .reset_index(drop=True)
    )
    sql_gross = sql_out["sql_mrp_gross_req"].sort_values(["rm_item_id", "req_week"]).reset_index(drop=True)
    assert len(py_gross) == len(sql_gross)
    assert np.allclose(py_gross["gross_req_qty"], sql_gross["gross_req_qty"], atol=1e-2)

    # 3. Supplier Scorecard SQL == Python
    py_sup = compute_supplier_scorecard(erp).sort_values("supplier_id").reset_index(drop=True)
    sql_sup = sql_out["sql_supplier_scorecard"].sort_values("supplier_id").reset_index(drop=True)
    assert np.allclose(py_sup["otd_rate_pct"], sql_sup["otd_rate_pct"], atol=0.05)
    assert np.allclose(py_sup["total_spend_ntd"], sql_sup["total_spend_ntd"], atol=1.0)

    # 4. E&O Aging Summary SQL == Python
    _, py_aging, _, _ = analyze_eo_inventory(erp)
    sql_aging = sql_out["sql_eo_aging_summary"]
    assert list(py_aging["aging_bucket"]) == list(sql_aging["aging_bucket"])
    assert np.allclose(py_aging["inventory_value_ntd"], sql_aging["inventory_value_ntd"], atol=1.0)
    assert np.allclose(py_aging["eo_reserve_ntd"], sql_aging["eo_reserve_ntd"], atol=1.0)


def test_simulation_policy_ordering(erp):
    summary, weekly, stress = run_policy_comparison(erp, seed=2026)
    assert len(summary) == 4
    assert len(weekly) == 4 * 156
    assert len(stress) == 9
    assert summary["revenue_fill_rate_pct"].between(0.0, 100.0).all()

    p1 = summary.loc[summary["policy"] == "P1_Static_Textbook_MRP"].iloc[0]
    p4 = summary.loc[summary["policy"] == "P4_Supplier_LT_MOQ_Program"].iloc[0]
    assert p4["revenue_fill_rate_pct"] > p1["revenue_fill_rate_pct"]


def test_ic_lt_shock_hits_every_policy(erp):
    """+3w IC shock must delay all IC POs, so it can only lower every policy's fill vs. baseline."""
    _, _, stress = run_policy_comparison(erp, seed=2026)
    base = stress[stress["scenario"] == "Baseline_MOEA_Cycle"].set_index("policy")
    shock = stress[stress["scenario"] == "IC_LeadTime_Shock_Plus3w"].set_index("policy")
    assert (shock["revenue_fill_rate_pct"] < base["revenue_fill_rate_pct"] - 2.0).all()


def test_moq_excess_is_incremental_vs_lot_for_lot(erp):
    """MOQ excess = planned qty above lot-for-lot, never the double-counted sum of per-order rounding."""
    _, actions, summary = run_time_phased_mrp(erp)
    assert np.allclose(
        summary["moq_excess_qty"],
        (summary["total_planned_order_qty"] - summary["lot_for_lot_planned_qty"]).clip(lower=0.0),
        atol=0.05,
    )
    assert (summary["moq_excess_qty"] <= summary["order_rounding_qty"] + 1e-6).all()

    pulls = actions[actions["action_type"] == "PULL_IN_EXPEDITE"]
    assert (pulls["recommended_week"] < pulls["current_week"]).all()


def test_workday_page_numbers_match_sources():
    """dashboard/workday.html shows only numbers that the pipeline produced."""
    text = (ROOT / "dashboard" / "workday-data.js").read_text(encoding="utf-8")
    day = json.loads(text.removeprefix("window.WORKDAY = ").rstrip().rstrip(";"))
    kpis = json.loads((ROOT / "data" / "processed" / "summary_kpis.json").read_text(encoding="utf-8"))
    actions = pd.read_csv(ROOT / "reports" / "tables" / "06_po_action_messages.csv")
    summary = pd.read_csv(ROOT / "reports" / "tables" / "05_mrp_item_summary.csv").set_index("item_id")
    grid = pd.read_csv(ROOT / "reports" / "tables" / "04_mrp_weekly_grid.csv")

    assert day["new_po"] + day["pull_in"] + day["push_out"] + day["cancel"] == day["actions"] == len(actions)
    assert day["short_parts"] == kpis["mrp"]["items_with_shortage_no_plan"]
    assert day["otd_pct"] == kpis["supplier_and_ss"]["overall_otd_pct"]
    part = grid[grid["item_id"] == day["balance_part"]].sort_values("week")
    want = summary.loc[day["balance_part"], "on_hand_qty"] + (part["scheduled_receipts"] - part["gross_req"]).cumsum()
    assert day["balance"] == [round(v) for v in want]
