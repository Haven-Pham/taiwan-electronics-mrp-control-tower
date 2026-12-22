# Taiwan Electronics MRP, Clear-to-Build (齊料率) & E&O (呆滯料) Control Tower

![Animated illustration: Bill of materials, MRP run, shipment](https://raw.githubusercontent.com/Haven-Pham/Haven-Pham/main/assets/scenes/taiwan-electronics-mrp-control-tower.svg)

[![Reproducibility check](https://github.com/Haven-Pham/taiwan-electronics-mrp-control-tower/actions/workflows/ci.yml/badge.svg)](https://github.com/Haven-Pham/taiwan-electronics-mrp-control-tower/actions/workflows/ci.yml)
[![Dashboard](https://github.com/Haven-Pham/taiwan-electronics-mrp-control-tower/actions/workflows/pages.yml/badge.svg)](https://haven-pham.github.io/taiwan-electronics-mrp-control-tower/)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB)
![DuckDB SQL](https://img.shields.io/badge/DuckDB-SQL-FFF000?logoColor=black)
![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)

**[Open the interactive Control Tower](https://haven-pham.github.io/taiwan-electronics-mrp-control-tower/)** (English / 繁體中文, zero external CDN dependencies) · [繁體中文摘要](#繁體中文摘要)

## Overview

In Taiwan's electronics and semiconductor-equipment supply chain, a single planning team (`生管 / 物控 / Operational Planner`) often faces two opposite problems at the same time: **line-stopping IC shortages** blocking customer shipments, and **slow-moving or obsolete inventory (`呆滯料 E&O`)** trapping working capital in the warehouse. This project builds an end-to-end ERP Control Tower in **Python and DuckDB SQL** covering multi-level BOM explosion, time-phased MRP action messages, Clear-to-Build (`工單齊料率`) allocation, supplier OTD and safety-stock decomposition, E&O aging, and a 156-week dynamic policy simulation across Taiwan's real 2023–2026 electronics cycle.

**What is real and what is assumed.** Monthly Taiwan export orders for electronic (`16362`) and ICT (`16361`) products through October 2026, and seasonally adjusted manufacturing production (`16367`) and inventory ratios (`16368`, `存貨率`) through September 2026, are **real official MOEA statistics**. The factory — a representative Northern Taiwan (Taoyuan–Hsinchu corridor) industrial-electronics sub-assembly plant with 6 finished goods, 12 sub-assemblies, 60 purchased components, 115 BOM edges, and 18 suppliers as of `2026-09-28` — is a **seeded, deterministic ERP model** whose demand is modulated by the real MOEA cycle. Results are therefore operational comparisons and sensitivities, not a specific company's ledger.

**Summary of results.** On a 16-week order book of `NT$203.02M`, switching scarce-chip allocation from chronological FIFO to **Theory-of-Constraints (TOC) throughput per gating IC** unlocks **`+NT$3.29M`** in additional revenue (`51.60%` → `53.22%`, Tier-1 `+7.91 pp`) with zero extra spend. Just **4 primary gating ICs** drive 100% of primary blocked revenue (`11.39×–18.66×` revenue unlocked per NT$1 expedited). Across 2,193 historical POs (`76.97%` overall OTD), **supplier lead-time unreliability accounts for `70.42%` (`NT$6.96M`) of the `NT$9.89M` empirical safety-stock requirement**. Meanwhile, **`39.08%` (`NT$13.26M`)** of on-hand inventory is aged over 180 days (`NT$9.83M` reserve). Across 20 paired supply scenarios over 156 weeks, **Dynamic MRP + TOC (`P3`) maximises service** (`96.71%` baseline mean fill at `35.8 DIO`), whereas adding a **Supplier LT & MOQ programme (`P4`) consistently runs `2.72–2.83` fewer DIO days** across every stress scenario at a `0.39–0.65 pp` fill-rate trade-off.

![Taiwan real MOEA electronics cycle](reports/figures/01_moea_electronics_cycle.png)

## Business Questions

1. **Macro cycle:** What operational pressure does Taiwan's real 2019–2026 MOEA electronics order and inventory-ratio cycle put on plant planners?
2. **MRP & MOQ:** Across a 3-level BOM and 16-week horizon, which parts trigger net shortages, what ERP action messages (`Pull-in / Push-out / Cancel / New PO`) are generated, and how much spend is pure MOQ rounding?
3. **Clear-to-Build (`工單齊料率`):** Which gating ICs block the most revenue, and how much revenue does changing the allocation rule (`FIFO` vs. `Tier-1 Priority` vs. `TOC Throughput`) unlock before expediting?
4. **Supplier risk:** How much of the factory's safety-stock budget exists purely because of supplier lead-time drift and variance rather than demand volatility?
5. **E&O (`呆滯料`):** Where is working capital trapped by aging bucket and root cause (`2023 cycle overhang`, `ECO phase-out`, `MOQ overbuying`), and how much cash can immediate levers recover?
6. **Policy frontier:** How do four planning policies trade off **revenue fill rate vs. DIO** across the 2023–2026 cycle and under `+25%` demand-surge and `+3w` IC lead-time shocks?

## Approach

- **Dual Python & DuckDB SQL reconciliation.** All ERP master and transaction tables load into `data/processed/erp_mrp.duckdb`. Five SQL files (`sql/01_schema_erp.sql` → `05_eo_aging.sql`) implement **Recursive CTE multi-level BOM explosion**, weekly gross requirements, supply coverage, supplier OTD scorecards, and E&O reserve valuation. Automated `pytest` checks verify exact reconciliation between DuckDB SQL and Python outputs.
- **Strict accounting invariants.** Every cell in the 960-row (`60 RM × 16 weeks`) MRP grid is tested for `ending_oh = beginning_oh + scheduled_receipts + planned_order_receipt - gross_req`, MOQ/order-multiple compliance, and DAG acyclicity.
- **Zero-spend CTB triage before expediting.** Three allocation rules (`fifo`, `tier1_priority`, `bottleneck_throughput`) compete on the exact same supply pool (`on-hand + open PO receipts`, never unplaced planned orders).
- **Common Random Numbers (CRN) & 20-seed robustness.** All four dynamic policies face identical weekly supplier-delay draws across 156 weeks, and `P3` vs. `P4` is validated across **20 paired seeds (`2026–2045`)** under baseline, `+25% Demand Surge`, and `+3w IC Lead-Time Shock` (hitting every IC PO, on-time or late, with no expediting escape).

## Key Findings

**Taiwan's real electronics cycle swings sharply between E&O gluts and shortage crunches.** In 2023, Industry 26 (Electronic Components) inventory ratio averaged **86.7%** (vs. 58.7% in 2021) and Industry 27 averaged **85.5%**. In the 2024–2026 surge, electronics export orders more than doubled (US$15.8B/mo in 2023 → US$39.8B/mo in 2026 Jan–Oct, hitting a record **US$53.9B** in Oct 2026), Industry 27 production rose **3.4×** (`108.4` → `373.3`), and its inventory ratio dropped to **45.6%**. *Watch signal:* in September 2026, Industry 27 production fell **−22.6% MoM** (`384.33` → `297.42`) while its inventory ratio ticked up from **47.86% → 53.67%** — one month is not a confirmed downturn, but it is the exact inflection signal planners track to avoid getting caught over-ordered again.

**Post-surge MRP triggers 102 action messages, and MOQ overbuy adds 11.85% to planned spend.** Because the `2026-09-28` snapshot sits at the tail of a steep order surge, `34/60` components project a stockout within 16 weeks without new/expedited orders (`52 PAST_DUE_NEW_PO`, `16 PULL_IN_EXPEDITE`, `12 NEW_PO_RELEASE`), alongside `20 PUSH_OUT` deferrals and `2 CANCEL_PO` orders on ECO phase-out items. Of `NT$31.94M` in planned 16-week spend, **`NT$3.78M` (`11.85%`)** is pure MOQ / order-multiple overbuy — the extra spend versus ordering exactly the net requirement (lot-for-lot); 19 parts carry the `52` past-due planned orders.

**Changing allocation alone unlocks `+NT$3.29M`; 4 gating ICs control 100% of primary blocked revenue.**

| CTB Allocation Policy | Full-CTB WOs | Revenue CTB % | Tier-1 Revenue CTB % | Unlocked Revenue | vs. FIFO |
|---|---:|---:|---:|---:|---:|
| `fifo` (chronological booking) | 51.22% | 51.60% | 43.66% | NT$104.75M | — |
| `tier1_priority` (sales rule) | 51.83% | 52.55% | **52.22%** | NT$106.69M | +NT$1.94M |
| `bottleneck_throughput` (TOC) | **52.44%** | **53.22%** | 51.57% | **NT$108.04M** | **+NT$3.29M** |

Under TOC allocation, **4 primary gating ICs** (`RM-IC-002` 50.6%, `RM-IC-005`, `RM-IC-001`, `RM-IC-006`) drive 100% of primary blocked revenue (`11.39×–18.66×` blocked revenue per NT$1 of expediting each part on the WOs it primarily gates — an upper bound, since multi-short WOs also need their secondary parts).

![CTB gating parts and allocation comparison](reports/figures/03_ctb_gating_pareto.png)

**Supplier unreliability drives 70.4% of required safety stock.** Overall empirical OTD across 2,193 closed POs is **76.97%**, dragged down by **5 Critical US/EU/KR IC suppliers**. Of the `NT$9.89M` required for a 95% cycle service level, demand volatility alone requires `NT$2.92M` (`29.6%`); **supplier lead-time drift and variance add `NT$6.96M` (`70.42%`)**.

![Supplier OTD and safety stock decomposition](reports/figures/04_supplier_otd_and_ss_penalty.png)

**39.1% of inventory is aged >180 days, requiring NT$9.83M in E&O reserve.** Total inventory is `NT$33.94M`, with `NT$13.26M` (`39.08%`) aged >180 days and `NT$5.53M` >365 days. Three concrete recovery levers are quantified: cancelling 2 stale ECO open POs (**`NT$510K`** avoided future E&O), engineering cross-BOM substitution `RM-ECO-003 → RM-IC-011` (**`NT$403K`**), and cutting MOQs by 50% on high-MOQ passives (**`NT$602K`** steady-state reduction).

![E&O aging and root cause](reports/figures/05_eo_aging_and_root_cause.png)

**Policy simulation establishes a clear service-vs.-DIO frontier (20-seed paired CRN).**

| Scenario (n = 20 paired seeds) | P3 Mean Fill | P4 Mean Fill | P4 − P3 Fill [95% CI] | P3 Mean DIO | P4 Mean DIO | P4 − P3 DIO [95% CI] |
|---|---:|---:|---:|---:|---:|---:|
| Baseline MOEA Cycle | **96.71%** | 96.25% | −0.45 pp [−0.81, −0.10] | 35.8 d | **32.9 d** | **−2.83 d** [−3.20, −2.46] |
| `+25% Demand Surge` | **96.70%** | 96.31% | −0.39 pp [−0.77, −0.02] | 33.4 d | **30.6 d** | **−2.72 d** [−3.15, −2.28] |
| `+3w IC Lead-Time Shock` | **88.25%** | 87.60% | −0.65 pp [−0.91, −0.38] | 34.3 d | **31.6 d** | **−2.74 d** [−3.11, −2.37] |

In single-seed `2026` baseline, `P3` lifts fill from `92.86%` (`P1`) → `98.37%` (`NT$74.74M` less lost revenue over 3 years) while `P4` achieves `96.62%` at `32.6 DIO` (`NT$1.04M` lower average inventory than `P3`). Across 20 random supply scenarios, **`P3` maximises service and `P4` minimises working capital** — `P4` does *not* dominate `P3` on both axes because shrinking empirical lead-time parameters reduces safety-stock buffers while residual delivery tails remain.

![Policy simulation frontier and weekly fill rate](reports/figures/06_policy_simulation_tradeoff.png)

## Recommendations

| Finding | Decision it informs |
|---|---|
| 4 gating ICs drive 100% of primary blocked revenue (`11.39×–18.66×` leverage) | Escalate and expedite `RM-IC-002`, `RM-IC-005`, `RM-IC-001`, `RM-IC-006` first rather than blanket expediting |
| TOC allocation unlocks `+NT$3.29M` with zero extra spend | Replace chronological FIFO with throughput-per-bottleneck-IC allocation when shared ICs tighten |
| 70.4% of safety stock (`NT$6.96M`) is supplier LT penalty | Target lead-time variance reduction and VMI/consignment on the 5 Critical IC suppliers before adding warehouse space |
| 2 stale ECO POs + cross-BOM sub + MOQ overhang = `NT$1.51M+` | Freeze/cancel `RM-ECO-001` & `RM-ECO-005` open POs immediately; qualify `RM-ECO-003 → RM-IC-011`; renegotiate passive MOQs |
| `P3` wins fill; `P4` consistently cuts `2.7–2.8` DIO days | Run `P3` when customer SLA / fab penalties dominate; run `P4` (or keep a small floor buffer on top ICs) when working-capital targets dominate |
| Sep 2026 MOEA Ind. 27 prod −22.6% MoM & inv ratio 47.9% → 53.7% | Monitor Q4 2026 MOEA releases closely and act promptly on the 20 `PUSH_OUT` messages if orders soften |

## Model Assumptions & Limitations

1. **Free expediting in dynamic policies:** `P3` (`109` POs) and `P4` (`69` POs) trim 1 week off deliveries >3 weeks late in baseline without charging air-freight fees; `P3`'s advantage over `P1`/`P2` is therefore an upper bound.
2. **Lost-sales demand (no backlog):** Unfilled weekly orders are counted as lost revenue; in industrial B2B electronics, orders typically backlog, so "lost revenue" is an upper bound on revenue at risk / delayed.
3. **Baseline sequencing difference:** The 156-week simulator's `P1`/`P2` use priority-blind FG item-ID order, whereas the 16-week CTB snapshot uses chronological booking-order FIFO.
4. **Uncosted programme changes:** `P4`'s 45% MOQ cut (passives with `MOQ >= 1,000`) and 35% lead-time drift/σ cut on 3 US/EU IC suppliers exclude PO-admin and supplier-development costs.
5. **Single plant, material-only CTB:** Machine/SMT and labour capacities are unconstrained; CTB evaluates material availability only.

## Deliverables

- **[Interactive Control Tower Dashboard](https://haven-pham.github.io/taiwan-electronics-mrp-control-tower/):** Bilingual EN / 繁體中文 dashboard with live CTB policy switch, filterable PO Action Queue, Supplier OTD scatter, E&O aging & recovery levers, and 20-seed stress-test explorer.
- **[A planner's day](https://haven-pham.github.io/taiwan-electronics-mrp-control-tower/workday.html):** the daily MRP routine as an animated factory with eight stations. Tick the tasks, add your own, and the lights turn green (EN / 繁體中文 / Tiếng Việt).
- **[Executed Analysis Notebook](notebooks/taiwan_mrp_control_tower.ipynb):** Full reasoning, DuckDB SQL queries, tables, and embedded charts.
- **[Excel Planner Workbench](reports/Taiwan_MRP_Control_Tower_Workbench.xlsx):** 11 tabs with live cross-sheet Excel formulas (`COUNTA`, `COUNTIF`, `SUMIF`, `SUM`, `IF`), embedded hero chart, and explicit `Assumptions` tab.
- **[Excel Macro Planner](reports/MRP_Planner_Macro.xlsm):** one button reruns the 16-week MRP in VBA ([source](vba/modMRP.bas)) and lists shortages (`缺料表`), PO actions and slow-moving stock (`呆滯料`). Change the inputs and run it again. Tests check that its results equal the Python pipeline. If Windows blocks the macro, open the file's Properties and tick **Unblock**.
- **[SAP mapping](docs/SAP_MAPPING.md):** which SAP transaction, exception message and field matches each step (study notes, not hands-on SAP experience).
- **[DuckDB SQL Layer](sql/):** 5 ERP SQL scripts (`01_schema_erp.sql` → `05_eo_aging.sql`), including Recursive CTE BOM explosion.
- **[Figures](reports/figures/) and [22 Result Tables](reports/tables/).**

## Repository Structure

```text
├── .github/workflows/    CI tests (ci.yml) and GitHub Pages deployment (pages.yml)
├── dashboard/            Zero-CDN bilingual EN/繁體中文 Control Tower (index.html, style.css, app.js, data.json) and daily checklist (workday.*)
├── data/
│   ├── raw/              4 official MOEA CSV snapshots + SHA-256 manifest.json
│   └── processed/        ERP CSVs, DuckDB database (erp_mrp.duckdb), and summary_kpis.json
├── docs/                 SAP mapping (SAP_MAPPING.md) and agent handoff (AGENT_HANDOFF.md)
├── notebooks/            Executed analysis notebook (taiwan_mrp_control_tower.ipynb)
├── reports/              Excel Planner Workbench, Excel macro planner (.xlsm), 7 figures (300 DPI), and 22 CSV tables
├── scripts/              Download, pipeline, figures, notebook, Excel workbench, and dashboard builders
├── sql/                  5 DuckDB ERP SQL scripts (schema, Recursive BOM, CTB, Supplier OTD, E&O)
├── src/mrp_tower/        Modular Python package (sources, macro_cycle, erp_generator, mrp_engine, ctb_allocator, supplier_eo, simulator, warehouse)
├── tests/                18 pytest tests, including SQL-to-Python and VBA-to-Python reconciliation
└── vba/                  VBA source of the Excel macro (modMRP.bas)
```

## Reproducing

```bash
pip install -r requirements.txt
python -m pytest -q                     # 18 unit, DuckDB SQL and VBA reconciliation tests (~50 s)

python scripts/download_data.py         # optional: refresh the 4 official MOEA CSVs
python scripts/build_pipeline.py        # full ERP + DuckDB + 20-seed robustness (~3 min)
python scripts/generate_figures.py      # 7 figures (300 DPI)
python scripts/run_notebook.py          # rebuild & execute notebook
python scripts/build_excel_report.py    # rebuild Excel Planner Workbench
python scripts/build_vba_workbook.py --run   # rebuild the macro workbook and run it (Windows + Excel)
python scripts/build_dashboard.py       # rebuild dashboard/data.json and workday-data.js
```

## 繁體中文摘要

本專案以 Python 與 DuckDB SQL 建構台灣電子／半導體設備次組裝工廠的控制塔：多階 BOM 展開、分期 MRP 行動訊息、工單齊料率分配、供應商準交率與安全庫存拆解、呆滯料帳齡，以及 156 週策略模擬。經濟部統計處的外銷訂單、生產指數與存貨率為真實資料；工廠本身為依真實景氣循環驅動的確定性模型，因此結果屬方案比較，而非特定公司的實績。

- **齊料分配：** 在相同供給下改以瓶頸 IC 的單位產出分配，比先到先分多釋放新台幣 329 萬元營收（51.60% → 53.22%），無需額外支出；4 顆主要卡料 IC 造成全部主要受阻營收。
- **供應商風險：** 2,193 筆歷史採購的準交率為 76.97%；95% 服務水準所需的新台幣 989 萬元安全庫存中，70.4%（696 萬元）來自供應商交期不穩，而非需求波動。
- **呆滯料：** 39.1%（新台幣 1,326 萬元）庫存帳齡超過 180 天，需提列 983 萬元呆滯料準備。
- **策略模擬（20 組配對隨機情境）：** P3 的訂單滿足率最高（基準平均 96.71%）；P4 在各壓力情境下少 2.72–2.83 天庫存，滿足率低 0.39–0.65 個百分點，沒有一方能兩者兼得。
- **Excel VBA 工具：** 按一個按鈕即可重算 16 週 MRP，產出缺料表、採購行動清單與呆滯料清單，結果與 Python 版本一致；另附 [SAP 交易代碼對照](docs/SAP_MAPPING.md)（學習整理，非 SAP 實務經驗）。
