# Agent Handoff & Architecture Spec — `taiwan-electronics-mrp-control-tower`

> **Purpose:** Shared single-source-of-truth handoff between **Antigravity** and **Claude** so both agents can audit, extend, and complete Phases 3–4 without drifting on definitions, file paths, or verified numbers.
>
> **Last revised:** 2026-12-09 (Claude, post-release audit of README, notebook and Excel, §8). Repo is pushed and the dashboard is live (§1, §7). Earlier audit changes on the same date: fixed gating-IC leverage range and gating-IC count; corrected the `+3w IC Lead-Time Shock` (it previously only scaled late-delivery tails); added 20-seed paired robustness for P3 vs P4; added `moea`, `stress_test` and `seed_robustness_p3_vs_p4` blocks to `summary_kpis.json`; added §4 *Model Assumptions & Limitations*.

---

## 1. Current Status (Phase 1–4 Complete — Released)

- **Repo path:** `c:\Users\haven\OneDrive\Documents\GitHub\taiwan-electronics-mrp-control-tower`
- **Python venv (local):** `.venv\Scripts\python.exe` (Python 3.15 + `pytest 9.2.0` + `duckdb 2.0.0` + `pandas 3.1.0` + `openpyxl 3.1.5` + `matplotlib 3.11.2`)
- **Verification status:**
  - `.venv\Scripts\python.exe scripts\download_data.py` — **4/4 official MOEA CSVs downloaded** with SHA-256 manifest in `data/raw/manifest.json`.
  - `.venv\Scripts\python.exe scripts\build_pipeline.py` — **Passed cleanly**, generates `data/processed/erp_mrp.duckdb`, 8 ERP CSVs, **22** analytical tables in `reports/tables/` (incl. `22_seed_robustness_p3_vs_p4.csv`), and `data/processed/summary_kpis.json`.
  - `.venv\Scripts\python.exe -m pytest -v` — **10/10 tests PASSED**.
  - Phase 3 & 4 deliverables built and cross-QA verified: 7 figures (300 DPI), executed `notebooks/taiwan_mrp_control_tower.ipynb`, 11-tab `reports/Taiwan_MRP_Control_Tower_Workbench.xlsx` with 362 live formulas (15 cross-sheet KPIs on `Executive_Summary`, the rest in-sheet checks), zero-CDN bilingual EN/繁體中文 `dashboard/`, `README.md`, `requirements.lock`, `.github/workflows/ci.yml`, and `.github/workflows/pages.yml`.
- **Released:**
  - Repo: `https://github.com/Haven-Pham/taiwan-electronics-mrp-control-tower` (branch `main`, latest commit `e2940fb`).
  - Live dashboard: `https://haven-pham.github.io/taiwan-electronics-mrp-control-tower/` (GitHub Pages, `Source: GitHub Actions`).
  - Both workflows green on `e2940fb`: `Reproducibility check` (`ci.yml`) and `Deploy Control Tower Dashboard` (`pages.yml`).

---

## 2. What Is Real vs. What Is Modelled (Strict Transparency Rule)

Never blur this boundary in Notebook, Excel, Dashboard, or README:

1. **Real Official Taiwan Data (`data/raw/`, MOEA Department of Statistics / 經濟部統計處)** — all figures below are in `summary_kpis.json → moea`:
   - `16361` (`export_orders_ict.csv`): Monthly ICT export orders (`1984-01` → `2026-10`, latest Oct 2026 = US$46,768M).
   - `16362` (`export_orders_electronics.csv`): Monthly Electronic products export orders (`1984-01` → `2026-10`, latest Oct 2026 = US$53,913M).
   - `16367` (`mfg_prod_index.csv`): Monthly SA manufacturing production index by industry (`26` Electronic Components, `27` Computers/Electronics/Optical, `29` Machinery, `C` Total Manufacturing; `1982-01` → `2026-09`).
   - `16368` (`mfg_inventory_ratio.csv`): Monthly manufacturing inventory ratio / 存貨率 by industry (`1982-01` → `2026-09`).
   - **Real Taiwan macro turning points anchored into the plant** (calendar-year means; 2026 = YTD mean of available months):
     - `2023 Destocking & E&O Crunch`: Industry `26` inventory ratio averaged **86.7%** (vs. 58.7% in 2021); Industry `27` averaged **85.5%**.
     - `2024–2026 AI & Electronics Surge`: Electronics export orders rose from US$15.8B/mo (2023 avg) → **US$39.8B/mo** (2026 Jan–Oct avg); Industry `27` production rose **3.4×** (`108.4` 2023 avg → `373.3` 2026 Jan–Sep avg); Industry `27` inventory ratio tightened from **85.5% → 45.6%** (2023 avg → 2026 Jan–Sep avg).
     - **Possible inflection to watch (Sep 2026):** Industry `27` production fell **−22.6% MoM** (`384.3` → `297.4`) while its inventory ratio rose to **53.7%** (from 47.9%), even as export orders hit a record in Oct 2026. Phase 3–4 narrative should flag this as a *leading signal to monitor*, not a confirmed downturn (one month of data).

2. **Modelled ERP Operational Plant (`seed=2026`, snapshot `as_of_date = 2026-09-28`):**
   - Representative Northern Taiwan (Taoyuan–Hsinchu corridor) industrial electronics & semiconductor-equipment sub-assembly manufacturer.
   - **6 Finished Goods (L0)** (`FG-IPC-800`, `FG-PWR-400`, `FG-CTL-300`, `FG-IO-200`, `FG-SEN-150`, and ECO phase-out `FG-LEG-100`), **12 Sub-Assemblies (L1)**, **60 Purchased Components (L2)**, **115 BOM edges**, **18 Suppliers** (Taiwan, Japan, South Korea, US/EU, ASEAN, China).
   - Weekly customer demand (`2022-W01` → `2026-W40`) is modulated by a weekly demand index **interpolated from MOEA's monthly** Electronics/ICT export orders (MOEA publishes no weekly series).

---

## 3. Single Source of Truth — Verified Headline KPIs (`data/processed/summary_kpis.json`)

Every number quoted in Phase 3–4 deliverables **must** read programmatically from `data/processed/summary_kpis.json` and `reports/tables/*.csv`. No hand-typed numbers.

- **ERP Scope:** `164` open work orders over 16-week horizon (`NT$203.02M` order book), `2,193` historical closed POs (3 years), `86` open POs, `84` inventory lots (`NT$33.94M` total on-hand).
- **MRP & Action Queue:**
  - `34/60` components hit projected stockout within 16 weeks without new/expedited orders.
  - **`102` ERP Action Messages:** `52 PAST_DUE_NEW_PO`, `20 PUSH_OUT`, `16 PULL_IN_EXPEDITE`, `12 NEW_PO_RELEASE`, `2 CANCEL_PO` (stale ECO phase-out POs).
  - Planned 16-week spend = `NT$31.94M`, of which **MOQ / order-multiple overbuy = `NT$3.78M` (`11.85%`)**, measured as planned spend minus a lot-for-lot shadow plan. *(Corrected 2026-12-08: the earlier `43.32%` / `NT$13.83M` summed per-order rounding and double-counted overhang consumed by later weeks.)* The `52 PAST_DUE_NEW_PO` messages span 19 parts (one per planned order).
- **Clear-to-Build (CTB / 齊料率 — 3 Allocation Rules, Zero Extra Spend):**
  - `fifo` (booking-arrival order — `wo_id` is a random permutation within each due week, independent of priority): `51.22%` full-CTB WOs · `51.60%` revenue CTB · `43.66%` Tier-1 CTB · `NT$104.75M` unlocked.
  - `tier1_priority` (sales priority): `51.83%` full-CTB · `52.55%` revenue CTB · **`52.22%` Tier-1 CTB (+8.56 pp)** · `NT$106.69M` (`+NT$1.94M`).
  - `bottleneck_throughput` (Theory of Constraints — revenue per gating IC): **`52.44%` full-CTB · `53.22%` revenue CTB · `51.57%` Tier-1 CTB · `NT$108.04M` (`+NT$3.29M` unlocked with zero extra spend)**.
  - Under TOC allocation, **4 gating ICs** (`RM-IC-002`, `RM-IC-005`, `RM-IC-001`, `RM-IC-006`) account for **100%** of primary-blocked revenue (`RM-IC-002` alone = 50.6%), with **`11.39×–18.66×` primary-blocked revenue per NT$1 of expediting that part on the WOs it primarily gates** (`12_ctb_gating_parts_toc.csv`, `primary_expedite_cost_ntd`). Upper bound: WOs short on several parts also need secondary parts expedited. *(Corrected 2026-12-08: previous `5.25×–12.77×` divided primary-only revenue by all-WO expedite cost.)* `RM-IC-007` is short but is never the *primary* gate (0 WOs), so do not list it as a gating IC.
- **Supplier OTD & Safety Stock Decomposition:**
  - Overall empirical OTD = **`76.97%`**, with **5 Critical suppliers** (US/EU/KR long-LT IC vendors).
  - Total 95%-service empirical safety stock = `NT$9.89M`: demand-only SS is `NT$2.92M` (**29.6%**), while **supplier lead-time unreliability alone imposes `NT$6.96M` (`70.42%`) of the safety-stock burden**.
- **E&O / Slow-Moving Inventory (呆滯料):**
  - Total inventory = `NT$33.94M`; aged `>180d` (SLOB) = **`NT$13.26M` (`39.08%`)**; aged `>365d` = `NT$5.53M`; required E&O reserve = **`NT$9.83M`**.
  - Recovery levers: **`NT$510K`** avoided future E&O by cancelling 2 stale ECO open POs + **`NT$403K`** via cross-BOM substitution (`RM-ECO-003` → `RM-IC-011`) + **`NT$602K`** steady-state MOQ reduction.

### 3.1 156-Week Dynamic Cycle Simulation (Common Random Numbers, seed 2026)

Source: `summary_kpis.json → simulation_comparison` / `18_policy_simulation_summary.csv`.

| Policy | Revenue fill | DIO | Lost revenue (3 yr) |
|---|---|---|---|
| `P1_Static_Textbook_MRP` | 92.86% | 31.9 | NT$96.77M |
| `P2_Empirical_LT_SafetyStock` | 95.44% | 34.6 | NT$61.82M |
| `P3_Dynamic_MRP_TOC_CTB` | **98.37%** | 34.1 | **NT$22.03M** (NT$74.74M less than P1) |
| `P4_Supplier_LT_MOQ_Program` | 96.62% | 32.6 | NT$45.84M (NT$50.92M less than P1) |

**P3 vs P4 — the honest trade-off (must be stated explicitly in Notebook/Excel/Dashboard/README):** P4 holds NT$1.04M *less average inventory* than P3 (−1.5 DIO) but loses **NT$23.81M *more* revenue** over 3 years (−1.75 pp fill). P4 is therefore **not** "P3 plus improvements"; it is a *leaner* point on the fill-vs-inventory frontier. The mechanism: P4's supplier programme shrinks the empirical lead-time mean/σ the planner uses, so the safety-stock formula buffers less, while actual deliveries still carry residual variability.

### 3.2 Stress Tests (seed 2026) — `summary_kpis.json → stress_test` / `20_stress_test_scenarios.csv`

| Scenario | P1 fill / DIO | P3 fill / DIO | P4 fill / DIO |
|---|---|---|---|
| Baseline MOEA cycle | 92.86% / 31.9 | **98.37%** / 34.1 | 96.62% / 32.6 |
| `+25% Demand Surge` | 92.21% / 29.3 | 96.49% / 33.5 | **96.93%** / 29.9 |
| `+3w IC Lead-Time Shock` | 83.26% / 31.7 | **88.78%** / 33.0 | 88.45% / 30.3 |

- `+3w IC LT Shock` = **every** IC purchase order (on-time or late, all policies) arrives 3 weeks after its supplier-driven lead time; not expeditable; the planner is not told. Under it, P3 recovers **NT$74.89M** and P4 **NT$70.34M** of revenue vs P1.
- ⚠️ *Changed vs. previous handoff:* the old shock only enlarged late-delivery tails (and P4 cut late probability), so it mechanically favoured P4 and yielded "P4 dominates P3 on both fill and DIO". With the corrected shock, **P3 wins on fill, P4 wins on DIO**.

### 3.3 Seed Robustness (20 paired CRN seeds 2026–2045) — `summary_kpis.json → seed_robustness_p3_vs_p4` / `22_seed_robustness_p3_vs_p4.csv`

| Scenario | P4 − P3 fill (pp), mean [95% CI] | P4 beats P3 on fill | P4 − P3 DIO, mean [95% CI] |
|---|---|---|---|
| Baseline | −0.45 [−0.81, −0.10] | 25% of seeds | −2.83 [−3.20, −2.46] |
| `+25% Demand Surge` | −0.39 [−0.77, −0.02] | 20% of seeds | −2.72 [−3.15, −2.28] |
| `+3w IC LT Shock` | −0.65 [−0.91, −0.38] | 10% of seeds | −2.74 [−3.11, −2.37] |

**Allowed claim:** *"Across 20 random supply scenarios, P4 consistently runs ~2.7–2.8 fewer inventory days than P3 at the cost of ~0.4–0.7 pp revenue fill; P3 maximises service, P4 minimises working capital."*
**Forbidden claim:** "P4 dominates P3 under stress". Seed 2026's surge result (P4 +0.44 pp) is a minority outcome (20% of seeds).

---

## 4. Model Assumptions & Limitations (disclose in README + Notebook)

1. **Free expediting for dynamic policies.** P3/P4 trim 1 week off any delivery >3 weeks late (`simulator.py`); no expedite premium is charged. Counted only for disclosure: P3 = **109**, P4 = **69** expedited POs (baseline). This inflates P3's advantage over P1/P2.
2. **Lost-sales, no backlog.** Unfilled weekly demand is lost. Industrial B2B customers usually backlog, so "lost revenue" is an **upper bound** on true revenue impact (closer to "revenue at risk / delayed").
3. **P1/P2 build sequence is FG item-ID order**, not booking-date FIFO (unlike `ctb_allocator.py`'s `fifo`). It is deterministic and priority-blind; describe it as "priority-blind sequencing".
4. **MOQ programme scope.** P4's 45% MOQ cut applies only to PAS items with MOQ ≥ 1,000; ordering/admin cost of the extra POs (P4 places 2,482 vs P3 2,347) is not costed.
5. **Supplier programme is assumed, not costed.** P4's 35% lead-time drift/σ reduction for 3 US/EU IC suppliers has no programme cost attached.
6. **Single plant, single echelon**, no capacity constraints on SA/FG assembly; CTB is material-only.

---

## 5. Recommended Audit Checklist (status after 2026-12-08 audit)

1. **Domain realism review (Taiwan 生管 / 物控 / Operational Planner lens):**
   - Terminology: `齊套率` is mainland-China usage; Taiwan 生管 typically says **`齊料率`** (or `備料齊料`). ✅ This doc, the `ctb_allocator.py` docstring (`工單齊料率`) and the dashboard zh-Hant labels all use 齊料率 (no `齊套` left in the repo). Optional: confirm with a Taiwan practitioner. Others (`生管`, `物控`, `缺料預警`, `呆滯料`, `提前交貨 Pull-in`, `展延交期 Push-out`, `存貨率`) are fine.
2. **Edge-case & methodology review:**
   - ✅ `simulator.py` stress shock corrected; P3/P4 trade-off and seed robustness documented (§3.1–3.3); assumptions disclosed (§4).
   - ✅ `mrp_engine.py`: lot-for-lot + MOQ/order-multiple sizing is correct and balance invariants hold. **Fixed** MOQ-excess metric (now incremental vs. lot-for-lot shadow plan, §3) and pull-in logic (only POs needed to cover a projected negative balance get a message; recommended week = first week that PO is actually needed, e.g. `RM-IC-002`'s 2nd PO → W4 not W1). Known simplification: safety stock is only restored in weeks with gross demand.
   - ✅ `ctb_allocator.py` TOC: tie-breaks are deterministic (score → priority rank → price → `wo_id`). The score `price / Σ qty_per of scarce parts` mixes units across parts; a units-consistent alternative (`price / max(qty_per / scarce pool)`) was tested and unlocked **less** revenue (NT$107.03M vs NT$108.04M), so the current heuristic is kept and should be described as a greedy within-week heuristic, not an optimum. Gating leverage denominator fixed (see §3).
   - ✅ Generator realism: 52 of 102 action messages are `PAST_DUE_NEW_PO` and 34/60 parts stock out within 16 weeks. The README now explains that the `2026-09-28` snapshot sits at the tail of a steep order surge.
3. **SQL review (`sql/01_schema_erp.sql` → `05_eo_aging.sql`):**
   - ✅ Refactored: one recursive CTE (`vw_bom_paths`) feeds `vw_bom_exploded` and `vw_mrp_weekly_gross_req` (was duplicated); no `ORDER BY` inside views (consumers sort in `warehouse.py`); dates/horizon come from `erp_run_params` (no hard-coded `2026-09-28`); explicit table aliases and column lists (no `gr.*`); E&O reserve CASE computed once. **Fixed** `open_po_16w_qty`, which previously summed all open POs including those due beyond the 16-week horizon (affects `21_sql_supply_coverage.csv`). SQL ↔ Python reconciliation tests still pass exactly.

---

## 6. Phase 3 & Phase 4 Deliverables (✅ all built and released; kept as the spec)

### Phase 3: Analysis Notebook, Figures & Excel Planner Workbench
- `notebooks/taiwan_mrp_control_tower.ipynb` + `scripts/run_notebook.py`
- `reports/figures/` (7–8 clean 300-DPI charts matching Haven's portfolio visual style):
  1. `01_moea_electronics_cycle.png` (Real MOEA Export Orders vs. Industry 26/27 Inventory Ratio; annotate the Sep-2026 Industry 27 drop as "watch")
  2. `02_mrp_action_queue_and_moq.png` (Action messages breakdown + MOQ excess spend by commodity)
  3. `03_ctb_gating_pareto.png` (Top-4 gating ICs Pareto + FIFO vs. Tier-1 vs. TOC allocation comparison)
  4. `04_supplier_otd_and_ss_penalty.png` (Supplier OTD vs. LT drift scatter + Demand vs. Supplier SS cost decomposition)
  5. `05_eo_aging_and_root_cause.png` (E&O aging waterfall + root-cause breakdown & recovery levers)
  6. `06_policy_simulation_tradeoff.png` (4-policy Fill Rate vs. DIO frontier — show P3 and P4 as distinct frontier points, with 20-seed CI whiskers from table 22 — + weekly revenue fill trajectory)
  7. `07_stress_test_resilience.png` (Baseline vs. +25% Surge vs. +3w IC LT Shock comparison, using the corrected shock)
- `scripts/build_excel_report.py` → `reports/Taiwan_MRP_Control_Tower_Workbench.xlsx`:
  - Executive Summary sheet + live-formula Planner Workbench tabs (`MRP_Action_Queue`, `CTB_Work_Orders`, `Gating_Parts`, `Supplier_Scorecard`, `EO_Aging_Matrix`, `Policy_Simulation`, `Seed_Robustness`, `MOEA_Macro_Cycle`), plus an `Assumptions` tab mirroring §4.

### Phase 4: Bilingual Control Tower Dashboard, README & CI/Pages
- ✅ `git init` + remote, dependencies pinned in `requirements.lock`.
- `scripts/build_dashboard.py` → `dashboard/data.json` + static `dashboard/{index.html,style.css,app.js}` (English / 繁體中文 toggle, interactive CTB policy switch, PO Action Queue filter, E&O Aging drill-down, Policy Stress-Test explorer).
- `.github/workflows/pages.yml` for GitHub Pages deployment.
- `README.md` (concise, evidence-first narrative matching `taiwan-trade-supply-chain-analysis` and `taiwan-distribution-network-optimization`), including the §4 limitations.
- Final cross-QA verifying every single figure matches across `summary_kpis.json` ↔ DuckDB SQL ↔ Notebook ↔ Excel ↔ Dashboard ↔ `README.md`.

---

## 7. Release & Live Dashboard Verification (2026-12-08)

- **Commits on `main`:** `b451664` initial build → `0a4d99a` MOQ-excess, pull-in and gating-leverage fixes + SQL view refactor → `6e071d3` GitHub Actions upgraded to `checkout@v7`, `setup-python@v7`, `configure-pages@v6`, `upload-pages-artifact@v5`, `deploy-pages@v5` (Node 24 runtime) → `e2940fb` dashboard UI fixes.
- **Dashboard UI fixes (`e2940fb`):**
  - Horizontal bar charts (`svgHBar`): right padding 92 → 132 px so value labels are no longer clipped.
  - Seed-robustness table: `compact wrap-head` layout, scenario names without underscores, CIs on a smaller sub-line (`.ci`), so the DIO columns fit on desktop.
  - Planner reason column wraps (`td.wrap.reason`, min-width 260 px) instead of being cut off.
  - Work-order table title says "showing first 80" (zh: 顯示前 80 筆) when more than 80 rows match. `Full_CTB = 80` in the filter is this display cap; the true count is 86.
  - Inline SVG data-URI favicon (removes the `/favicon.ico` 404).
- **Deploy note:** the first `pages.yml` run on `e2940fb` failed in `deploy-pages` with "No artifacts named github-pages were found / Fetching artifact metadata failed" although the upload step passed. This is a transient GitHub-side error; **Re-run all jobs** fixed it (attempt 2). `0a4d99a` needed the same treatment. Do not change the workflow for this.
- **Live checks (headless Chrome via CDP):**
  - `dashboard/app.js`, `style.css` and `index.html` served by Pages are byte-identical to `git show HEAD:dashboard/<file>` (compare against `HEAD`, not the CRLF working copy on Windows).
  - Desktop 1440 px EN/light and zh-Hant/dark, mobile 390 px: `0` JS/console/network errors, `0` page overflow, no `undefined`/`NaN`, no doubled parentheses, no clipped tables on desktop. On mobile, wide tables scroll inside their own `.table-wrap`.
  - Interactions: all 3 CTB rules and all 3 stress scenarios redraw their charts; WO status filter (Blocked 66, Partial 12), action-type and commodity filters sum to the `102` messages (`NT$48.77M`).
- **Data policy:** `data/raw/` and `data/processed/` are committed so CI and the notebook run without network access.

---

## 8. Post-Release Audit of README, Notebook & Excel (2026-12-09)

- **Commits:** `72a6831` this handoff updated for the release → `6ef61e7` README corrections → `42fd5f9` Excel formula fixes. CI is green on each. Pages did not redeploy, because none of them touched `dashboard/**`.
- **README (`6ef61e7`):** test count corrected from 9 to 10 (repo tree and Reproducing block); `COUNTA` added to the Excel formula list. Every other figure, table count (22), figure count (7), SQL file count (5) and link was checked against `summary_kpis.json` and the CSV tables and matches.
- **Notebook:** all 7 code cells executed, `0` errors, `0` stderr output, `7` figures embedded; the markdown narrative matches `summary_kpis.json`.
- **Excel (`42fd5f9`, `scripts/build_excel_report.py`).** The audit opened the workbook in Microsoft Excel 16 and ran a full recalculation, because openpyxl stores no cached results. Three problems were fixed:
  1. `Gating_Parts!O` (`formula_rev_per_ntd_expedite`) divided primary blocked revenue by `expedite_material_cost_ntd` (all-WO cost). That reproduced the superseded `5.25×–12.77×` next to the correct `11.39×–18.66×` column. It now divides by `primary_expedite_cost_ntd` (col I) and matches exactly.
  2. `Seed_Robustness!N:O` recomputed P4 − P3 from the rounded means (e.g. `−2.90` vs the reported paired mean `−2.83`). These are now `check_fill_delta_vs_means` / `check_dio_delta_vs_means` PASS/FAIL cells, with a tolerance equal to the rounding of the stored means (fill `0.011 pp`, DIO `0.101 d`). All 3 scenarios PASS.
  3. `EO_Aging_Matrix` TOTAL row showed `####` in columns C–D; widened to 17.
- **After the fix:** the Excel recalculation gives `0` error cells in all 11 tabs. The `CTB_Work_Orders` revenue-conservation check is `0` on all 164 WOs, and `pytest` → `10 passed`.
- **How to re-run the Excel check:** copy the workbook to a temp folder, open it via the `Excel.Application` COM object, call `CalculateFullRebuild()`, and scan every formula cell's `.Text` for values starting with `#`. Excel 16 is installed on this machine; LibreOffice is not.
