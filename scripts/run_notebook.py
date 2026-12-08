"""Programmatically create and execute notebooks/taiwan_mrp_control_tower.ipynb."""
from __future__ import annotations

from pathlib import Path
import nbformat as nbf
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NB_PATH = ROOT / "notebooks" / "taiwan_mrp_control_tower.ipynb"


def build_notebook() -> Path:
    nb = nbf.v4.new_notebook()
    cells = []

    def md(text: str):
        cells.append(nbf.v4.new_markdown_cell(text.strip()))

    def code(src: str):
        cells.append(nbf.v4.new_code_cell(src.strip()))

    md(
        """
# Taiwan Electronics Manufacturing MRP, Clear-to-Build (齊料率) & E&O (呆滯料) Control Tower

**Objective:** Answer six operational planning questions faced daily by Taiwan semiconductor-equipment and industrial-electronics planners (`生管 / 物控 / 資材 / Operational Planner`):

1. What does Taiwan's real MOEA electronics order and inventory cycle (2019–2026) demand from a plant planner?
2. Which components trigger net shortages across a 3-level BOM over a 16-week horizon, and how much planned spend comes from MOQ rounding?
3. Which gating parts block work-order revenue, and how much revenue does **Theory-of-Constraints allocation** unlock without buying extra stock?
4. How much of the factory's safety-stock budget exists purely to absorb **supplier lead-time unreliability** vs. demand volatility?
5. Where is working capital trapped in **E&O / slow-moving inventory (呆滯料)**, and what are the concrete cash-recovery levers?
6. How do four planning policies trade off **revenue fill rate vs. DIO** across Taiwan's 2023–2026 cycle and under demand/lead-time stress tests (verified across 20 paired seeds)?

> **Real vs. Modelled Boundary:** Monthly export orders (`16361`, `16362`), seasonally adjusted production (`16367`), and manufacturing inventory ratios (`16368`) are **real official MOEA statistics**. The Northern Taiwan industrial-electronics plant (6 FGs, 12 SAs, 60 RMs, 18 suppliers, snapshot `2026-09-28`) is a **seeded, deterministic ERP model** modulated by the real MOEA cycle. All tables are reconciled between Python and DuckDB SQL (`data/processed/erp_mrp.duckdb`).
        """
    )

    code(
        """
import json
from pathlib import Path
import duckdb
import pandas as pd
from IPython.display import Image, display

ROOT = Path.cwd() if (Path.cwd() / "reports").exists() else Path.cwd().parent
TABLES = ROOT / "reports" / "tables"
FIGURES = ROOT / "reports" / "figures"
PROC = ROOT / "data" / "processed"

kpis = json.loads((PROC / "summary_kpis.json").read_text(encoding="utf-8"))
print(f"Snapshot as of: {kpis['as_of_date']} | MOEA orders through: {kpis['moea_latest_orders_ym']} | MOEA inventory ratio through: {kpis['moea_latest_inventory_ym']}")
pd.Series(kpis["erp_counts"]).to_frame("Count")
        """
    )

    md(
        """
## 1. Real Taiwan MOEA Electronics Cycle (2019–2026)

Official MOEA statistics show why static planning breaks in Taiwan electronics: **2023** brought an inventory overhang (`Ind. 26` Electronic Components inventory ratio averaged **86.7%**, `Ind. 27` averaged **85.5%**), followed by the **2024–2026 AI & electronics surge** where `Ind. 27` production jumped **3.4×** and its inventory ratio tightened to **45.6%**.

**Leading signal to watch (Sep 2026):** `Ind. 27` production fell **−22.6% MoM** (`384.33 → 297.42`) while its inventory ratio ticked up from **47.86% → 53.67%**, even as October 2026 export orders hit a record. One month is a watch signal, not a confirmed downturn — exactly the regime transition where dynamic MRP and active PO push-out/pull-in discipline pay off.
        """
    )

    code(
        """
regimes = pd.read_csv(TABLES / "02_moea_regime_summary.csv")
display(regimes)
display(Image(filename=str(FIGURES / "01_moea_electronics_cycle.png")))
        """
    )

    md(
        """
## 2. Multi-Level BOM Explosion, Time-Phased MRP & ERP Action Queue

Using both Python (`mrp_engine.py`) and DuckDB Recursive CTE SQL (`sql/02_mrp_explosion.sql`), all 164 open work orders (`NT$203.02M` over 16 weeks) are exploded across the 3-level BOM with 1-week sub-assembly lead-time offsetting.

Because the snapshot captures a post-surge plant (after 2025–2026 order acceleration), **34 of 60 components** project a stockout within 16 weeks without expediting or releasing new POs, generating **102 ERP action messages** (including **2 `CANCEL_PO`** orders on ECO phase-out parts and **20 `PUSH_OUT`** deferrals). MOQ and order-multiple overbuy (extra spend vs. a lot-for-lot plan) accounts for **11.85%** (`NT$3.78M`) of planned 16-week spend.
        """
    )

    code(
        """
con = duckdb.connect(str(PROC / "erp_mrp.duckdb"), read_only=True)
sql_cov = con.execute(\"\"\"
    SELECT coverage_status, COUNT(*) AS items, ROUND(SUM(gross_req_16w * unit_cost_ntd)/1e6, 2) AS gross_req_ntd_m
    FROM vw_component_supply_coverage
    GROUP BY coverage_status
    ORDER BY items DESC
\"\"\").df()
con.close()
display(sql_cov)

actions = pd.read_csv(TABLES / "06_po_action_messages.csv")
display(actions.groupby(["action_type", "urgency"], as_index=False).agg(messages=("po_id", "count"), value_ntd_m=("value_ntd", lambda s: round(s.sum()/1e6, 2))))
display(Image(filename=str(FIGURES / "02_mrp_action_queue_and_moq.png")))
        """
    )

    md(
        """
## 3. Clear-to-Build (工單齊料率 CTB) & Theory-of-Constraints Allocation

Before spending NT$1 on air-freight expediting, planners control **how scarce shared ICs are allocated across competing work orders**. Comparing three allocation rules on the exact same supply pool:
- **FIFO (chronological booking):** `51.60%` revenue CTB (`NT$104.75M` unlocked), `43.66%` Tier-1 CTB.
- **Tier-1 Sales Priority:** lifts Tier-1 CTB to **`52.22%` (+8.56 pp)** and unlocks `+NT$1.94M`.
- **TOC Bottleneck Throughput (revenue per constrained IC):** lifts total unlocked revenue by **`+NT$3.29M`** (`53.22%` revenue CTB, `51.57%` Tier-1 CTB) with **zero extra spend**.

Under TOC allocation, **4 primary gating ICs** (`RM-IC-002`, `RM-IC-005`, `RM-IC-001`, `RM-IC-006`) drive **100%** of primary blocked revenue, offering **`11.39×–18.66×`** primary-blocked revenue per NT$1 of expediting each part on the WOs it primarily gates (an upper bound, since multi-short WOs also need secondary parts).
        """
    )

    code(
        """
ctb_comp = pd.read_csv(TABLES / "10_ctb_policy_comparison.csv")
gating = pd.read_csv(TABLES / "12_ctb_gating_parts_toc.csv")
display(ctb_comp[["policy", "full_ctb_wo_rate_pct", "revenue_ctb_rate_pct", "tier1_revenue_ctb_pct", "revenue_unlocked_ntd", "revenue_blocked_ntd"]])
display(gating[gating["primary_gating_wos"] > 0][["rm_item_id", "item_name", "supplier_id", "primary_gating_wos", "earliest_short_week", "primary_blocked_revenue_ntd", "expedite_material_cost_ntd", "revenue_per_ntd_expedite", "cum_primary_rev_share_pct"]])
display(Image(filename=str(FIGURES / "03_ctb_gating_pareto.png")))
        """
    )

    md(
        """
## 4. Supplier OTD Scorecard & Safety-Stock Unreliability Penalty

Across **2,193 historical closed POs**, overall OTD is **76.97%**, with **5 Critical long-lead-time IC suppliers** (US/EU/KR) exhibiting systematic lead-time drift. Decomposing the 95%-service analytical safety stock (`NT$9.89M` total) reveals that **70.42% (`NT$6.96M`)** is held purely to absorb **supplier lead-time drift and variance**, compared to `29.58%` (`NT$2.92M`) for demand volatility.
        """
    )

    code(
        """
sup = pd.read_csv(TABLES / "13_supplier_scorecard.csv")
ss = pd.read_csv(TABLES / "14_safety_stock_decomposition.csv")
display(sup.head(8)[["supplier_id", "supplier_name", "region", "promised_lt_weeks", "mean_actual_lt_wk", "lt_drift_wk", "otd_rate_pct", "p90_delay_days", "risk_tier"]])
display(ss.head(8)[["item_id", "commodity", "supplier_id", "ss_demand_only_ntd", "ss_supplier_penalty_ntd", "ss_full_empirical_ntd", "supplier_penalty_share_pct"]])
display(Image(filename=str(FIGURES / "04_supplier_otd_and_ss_penalty.png")))
        """
    )

    md(
        """
## 5. Excess & Obsolete / Slow-Moving Inventory (呆滯料 E&O) & Recovery Levers

Of `NT$33.94M` total on-hand inventory, **39.08% (`NT$13.26M`)** is aged over 180 days (`SLOB`) and **NT$5.53M** exceeds 365 days, requiring **NT$9.83M** in E&O reserve. Attributing aging to its operational root causes isolates three immediate recovery levers:
1. **Cancel 2 stale ECO open POs (`RM-ECO-001`, `RM-ECO-005`):** avoids **`NT$510K`** of incoming E&O immediately.
2. **Engineering cross-BOM substitution (`RM-ECO-003` → `RM-IC-011`):** recovers **`NT$403K`** into active production.
3. **Renegotiate MOQ (−50%) on top high-MOQ passives:** reduces steady-state MOQ overhang by **`NT$602K`**.
        """
    )

    code(
        """
display(pd.read_csv(TABLES / "16_eo_aging_summary.csv"))
display(pd.read_csv(TABLES / "17_eo_root_cause.csv"))
display(Image(filename=str(FIGURES / "05_eo_aging_and_root_cause.png")))
        """
    )

    md(
        """
## 6. 156-Week Policy Simulation, Stress Tests & 20-Seed Robustness

Simulating four policies across Taiwan's 2023–2026 MOEA cycle with Common Random Numbers (CRN) and validating `P3` vs. `P4` across **20 paired seeds (`2026–2045`)** establishes an honest **service-vs.-working-capital frontier**:

- **P3 (`Dynamic MRP + TOC CTB`) maximises service:** raises baseline fill rate from `92.86%` (P1) → **`98.37%`** (saving `NT$74.74M` of 3-year revenue at risk in seed 2026) at `34.1 DIO`.
- **P4 (`Supplier LT + MOQ Program`) minimises working capital:** across 20 paired seeds, P4 consistently runs **2.72–2.83 fewer inventory days** than P3 across every scenario (baseline, `+25% surge`, `+3w IC shock`), at an average trade-off of **0.39–0.65 pp lower revenue fill** (because shrinking empirical lead-time variance reduces the safety-stock buffer while residual delivery tails persist). P4 does **not** dominate P3 on both axes — planners choose P3 when protecting fab/customer SLAs dominates, or P4 when cash/DIO discipline dominates.
        """
    )

    code(
        """
display(pd.read_csv(TABLES / "18_policy_simulation_summary.csv"))
display(pd.read_csv(TABLES / "20_stress_test_scenarios.csv"))
rob_summary = pd.DataFrame.from_dict(kpis["seed_robustness_p3_vs_p4"], orient="index")
display(rob_summary[["n_seeds", "p3_fill_mean_pct", "p4_fill_mean_pct", "p4_minus_p3_fill_pp_mean", "p4_beats_p3_fill_share_pct", "p3_dio_mean", "p4_dio_mean", "p4_minus_p3_dio_mean"]])
display(Image(filename=str(FIGURES / "06_policy_simulation_tradeoff.png")))
display(Image(filename=str(FIGURES / "07_stress_test_resilience.png")))
        """
    )

    md(
        """
## 7. Model Assumptions & Limitations (Explicit Disclosure)

1. **Free expediting in dynamic policies:** P3/P4 trim 1 week from deliveries >3 weeks late (`109` POs in P3, `69` in P4 in baseline) without charging air-freight expedite fees; this makes P3's fill-rate advantage over P1/P2 an upper bound.
2. **Lost-sales demand model (no backlog):** Unfilled weekly orders are counted as lost revenue rather than backlogged; in industrial B2B electronics, this represents an upper bound ("revenue at risk / delayed").
3. **Priority-blind baseline sequencing:** P1/P2 in the 156-week simulator sequence builds by FG item-ID order (priority-blind), whereas the 16-week snapshot `ctb_allocator.py` uses chronological booking-order FIFO.
4. **Uncosted programme changes:** P4's 45% MOQ reduction on high-MOQ passives (`MOQ >= 1,000`) and 35% lead-time drift/variance reduction on 3 US/EU IC suppliers do not include administrative PO-processing or supplier-development programme costs.
5. **Material-only CTB, single plant:** Sub-assembly/final-assembly machine and labour capacity are not constrained; CTB evaluates material availability only.
        """
    )

    nb["cells"] = cells
    nb["metadata"]["kernelspec"] = {"display_name": "Python 3", "language": "python", "name": "python3"}
    NB_PATH.parent.mkdir(parents=True, exist_ok=True)
    nbf.write(nb, str(NB_PATH))
    return NB_PATH


def execute_notebook(path: Path) -> None:
    nb = nbf.read(str(path), as_version=4)
    client = NotebookClient(nb, timeout=180, kernel_name="python3", resources={"metadata": {"path": str(ROOT)}})
    client.execute()
    nbf.write(nb, str(path))


if __name__ == "__main__":
    p = build_notebook()
    execute_notebook(p)
    print(f"Built and executed {p.relative_to(ROOT)}")
