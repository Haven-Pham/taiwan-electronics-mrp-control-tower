"""4-policy dynamic MRP/CTB simulation across Taiwan's real 2023-2026 MOEA cycle using Common Random Numbers."""
from __future__ import annotations

from collections import defaultdict
import math
import numpy as np
import pandas as pd

from mrp_tower.erp_generator import ERPDataset, explode_bom_flat

Z_95 = 1.6448536269514722


def _precompute_crn_shocks(
    rm_ids: list[str],
    n_weeks: int,
    seed: int,
) -> tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict[str, np.ndarray]]:
    """Pre-draw Common Random Numbers (CRN) per (item, week) so all policies face identical shocks."""
    rng = np.random.default_rng(seed)
    u_late = {rid: rng.random(n_weeks) for rid in rm_ids}
    g_delay = {rid: rng.gamma(2.0, 1.0, size=n_weeks) for rid in rm_ids}
    z_ontime = {rid: rng.normal(0.0, 1.0, size=n_weeks) for rid in rm_ids}
    return u_late, g_delay, z_ontime


def _simulate_single_policy(
    erp: ERPDataset,
    policy_name: str,
    use_empirical_lt: bool,
    dynamic_demand_window: bool,
    toc_allocation: bool,
    lt_var_reduction: float = 0.0,
    moq_reduction: float = 0.0,
    demand_shock_mult: float = 1.0,
    ic_lt_shock_weeks: float = 0.0,
    crn_shocks: tuple[dict[str, np.ndarray], dict[str, np.ndarray], dict[str, np.ndarray]] | None = None,
    seed: int = 2026,
) -> tuple[dict[str, float], pd.DataFrame]:
    """Run a 156-week (3-year) closed-loop MRP + stochastic supplier delivery + CTB simulation."""
    flat_bom = explode_bom_flat(erp.bom, erp.items)
    fg_reqs: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for _, row in flat_bom.iterrows():
        fg_reqs[row["fg_item_id"]].append((row["rm_item_id"], float(row["effective_qty_per_fg"])))

    fg_meta = erp.items[erp.items["item_type"] == "FG"].set_index("item_id").to_dict(orient="index")
    rm_df = erp.items[erp.items["item_type"] == "RM"].copy()
    rm_ids = sorted(rm_df["item_id"].tolist())
    rm_meta = rm_df.set_index("item_id").to_dict(orient="index")
    sup_meta = erp.suppliers.set_index("supplier_id").to_dict(orient="index")

    emp_lt = (
        erp.goods_receipts.groupby("item_id")["actual_lt_weeks"]
        .agg(mean="mean", std="std")
        .fillna(0.0)
        .to_dict(orient="index")
    )

    all_weeks = sorted(erp.weekly_demand_history["week_start"].unique())
    sim_weeks = all_weeks[-156:]
    n_weeks = len(sim_weeks)
    if crn_shocks is None:
        crn_shocks = _precompute_crn_shocks(rm_ids, n_weeks, seed)
    u_late, g_delay, z_ontime = crn_shocks

    dem_sub = erp.weekly_demand_history[erp.weekly_demand_history["week_start"].isin(sim_weeks)].copy()
    wk_fg_demand: dict[pd.Timestamp, dict[str, int]] = defaultdict(dict)
    for _, r in dem_sub.iterrows():
        wk_fg_demand[r["week_start"]][r["fg_item_id"]] = int(round(r["demand_qty"] * demand_shock_mult))

    init_weeks = sim_weeks[:8]
    init_rm_rate: dict[str, float] = defaultdict(float)
    for w in init_weeks:
        for fg_id, q in wk_fg_demand[w].items():
            for rm_id, per in fg_reqs[fg_id]:
                init_rm_rate[rm_id] += q * per / len(init_weeks)

    oh: dict[str, float] = {}
    pipeline: dict[str, dict[int, float]] = {rm_id: defaultdict(float) for rm_id in rm_ids}
    rm_hist_cons: dict[str, list[float]] = {rm_id: [max(1.0, init_rm_rate[rm_id])] * 26 for rm_id in rm_ids}

    for rm_id in rm_ids:
        m = rm_meta[rm_id]
        rate = max(0.5, init_rm_rate[rm_id])
        oh[rm_id] = round(rate * (4.0 + float(m["safety_stock_weeks"])), 1)
        lt0 = int(m["std_lt_weeks"])
        for future_w in range(1, lt0 + 1):
            pipeline[rm_id][future_w] += rate

    top_ic_suppliers = {"SUP-US-01", "SUP-US-02", "SUP-EU-01"}

    weekly_records = []
    tot_demand_rev = 0.0
    tot_filled_rev = 0.0
    tot_demand_units = 0
    tot_filled_units = 0
    tot_inv_val_sum = 0.0
    tot_cogs_consumed = 0.0
    high_margin_demand_rev = 0.0
    high_margin_filled_rev = 0.0
    po_orders_placed = 0
    expedited_pos = 0

    for t, wdate in enumerate(sim_weeks):
        # 1. Receive arriving POs
        for rm_id in rm_ids:
            arrived = pipeline[rm_id].pop(t, 0.0)
            if arrived > 0:
                oh[rm_id] += arrived

        # 2. Allocate RM to FG demand (CTB fulfillment)
        fg_list = list(wk_fg_demand[wdate].items())
        wk_gross_by_rm: dict[str, float] = defaultdict(float)
        for fg_id, dem_q in fg_list:
            for rm_id, per in fg_reqs[fg_id]:
                wk_gross_by_rm[rm_id] += dem_q * per

        if toc_allocation:
            scarce = {rm_id for rm_id, dem in wk_gross_by_rm.items() if dem > oh[rm_id] + 1e-6}

            def _score(kv: tuple[str, int]) -> tuple[float, float]:
                fg_id = kv[0]
                price = float(fg_meta[fg_id]["selling_price_ntd"])
                load = sum(per for rm_id, per in fg_reqs[fg_id] if rm_id in scarce)
                return (1e12 if load <= 0 else price / load, price)

            fg_list.sort(key=_score, reverse=True)
        else:
            # Non-TOC policies build in fixed FG item-ID order (deterministic, priority-blind);
            # this is NOT the booking-date FIFO used in ctb_allocator.py.
            fg_list.sort(key=lambda kv: kv[0])

        wk_dem_rev = 0.0
        wk_fill_rev = 0.0

        for fg_id, dem_q in fg_list:
            if dem_q <= 0:
                continue
            price = float(fg_meta[fg_id]["selling_price_ntd"])
            reqs = fg_reqs[fg_id]

            buildable = dem_q
            for rm_id, per in reqs:
                can_b = int(math.floor((oh[rm_id] + 1e-9) / per))
                if can_b < buildable:
                    buildable = can_b
            buildable = max(0, buildable)

            if buildable > 0:
                for rm_id, per in reqs:
                    used = buildable * per
                    oh[rm_id] = max(0.0, oh[rm_id] - used)
                    tot_cogs_consumed += used * float(rm_meta[rm_id]["unit_cost_ntd"])

            wk_dem_rev += dem_q * price
            wk_fill_rev += buildable * price
            tot_demand_rev += dem_q * price
            tot_filled_rev += buildable * price
            tot_demand_units += dem_q
            tot_filled_units += buildable
            if price >= 50000:
                high_margin_demand_rev += dem_q * price
                high_margin_filled_rev += buildable * price

        # 3. Replenishment decision (MRP order-up-to)
        wk_inv_val = 0.0
        wk_excess_val = 0.0
        for rm_id in rm_ids:
            m = rm_meta[rm_id]
            rm_hist_cons[rm_id].append(wk_gross_by_rm.get(rm_id, 0.0))
            if dynamic_demand_window:
                # Responsive 6-week mean + trend-adjusted (4-week vs 12-week) momentum, detrended sigma
                w_short = rm_hist_cons[rm_id][-6:]
                w_med = rm_hist_cons[rm_id][-14:]
                mu_short = float(np.mean(w_short))
                mu_med = float(np.mean(w_med))
                momentum = np.clip((mu_short - mu_med) / max(mu_med, 1.0), -0.15, 0.20)
                mu_d = max(0.0, mu_short * (1.0 + 0.5 * momentum))
                # Detrended demand volatility from week-to-week differences
                diffs = np.diff(w_med)
                sigma_d = float(np.std(diffs) / math.sqrt(2.0)) if len(diffs) > 1 else float(np.std(w_short))
            else:
                # Static MRP: slow 26-week trailing average lags Taiwan's cycle inflection!
                w_long = rm_hist_cons[rm_id][-26:]
                mu_d = float(np.mean(w_long))
                diffs = np.diff(w_long)
                sigma_d = float(np.std(diffs) / math.sqrt(2.0)) if len(diffs) > 1 else float(np.std(w_long))

            sup = sup_meta[m["supplier_id"]]
            promised_lt = float(m["std_lt_weeks"])
            emp_mean = emp_lt.get(rm_id, {}).get("mean", promised_lt)
            emp_std = emp_lt.get(rm_id, {}).get("std", 0.5)

            eff_drift = float(sup["lt_drift_weeks"])
            eff_std = float(sup["lt_std_weeks"])
            is_target_ic = m["supplier_id"] in top_ic_suppliers
            if is_target_ic and lt_var_reduction > 0:
                eff_drift *= (1.0 - lt_var_reduction)
                eff_std *= (1.0 - lt_var_reduction)
                emp_mean = promised_lt + (emp_mean - promised_lt) * (1.0 - lt_var_reduction)
                emp_std *= (1.0 - lt_var_reduction)

            if use_empirical_lt:
                plan_lt = max(1.0, emp_mean)
                ss = Z_95 * math.sqrt(plan_lt * (sigma_d ** 2) + (mu_d ** 2) * (emp_std ** 2))
            else:
                plan_lt = promised_lt
                ss = mu_d * float(m["safety_stock_weeks"])

            if m["lifecycle_status"] == "ECO_PhaseOut" and mu_d < 2.0:
                ss = 0.0

            on_order = sum(pipeline[rm_id].values())
            inv_pos = oh[rm_id] + on_order
            target_pos = mu_d * (plan_lt + 1.0) + ss

            moq = int(m["moq"])
            mult = int(m["order_multiple"])
            if moq_reduction > 0 and m["commodity"] == "PAS" and moq >= 1000:
                moq = max(100, int(round(moq * (1.0 - moq_reduction))))
                mult = max(50, int(round(mult * (1.0 - moq_reduction))))

            if inv_pos < target_pos and mu_d > 0.2:
                need = target_pos - inv_pos
                order_q = float(math.ceil(max(moq, need) / mult) * mult)
                late_p = float(sup["late_prob"]) * (1.0 - 0.45 * lt_var_reduction if is_target_ic else 1.0)
                if u_late[rm_id][t] < late_p:
                    extra_wk = max(0.3, float(g_delay[rm_id][t]) * max(0.2, eff_drift * 0.55))
                else:
                    extra_wk = float(z_ontime[rm_id][t]) * max(0.15, eff_std * 0.2)
                realized_lt = max(1, int(round(promised_lt + extra_wk)))
                if dynamic_demand_window and realized_lt > promised_lt + 3:
                    # ASSUMPTION: active PO pull-in trims 1 week off tail delays. Expedite cost is NOT
                    # charged to revenue/inventory; it is only counted in `expedited_pos` for disclosure.
                    realized_lt -= 1
                    expedited_pos += 1
                if m["commodity"] == "IC" and ic_lt_shock_weeks > 0:
                    # Market-wide IC allocation shock: EVERY IC PO (on-time or late, every policy) arrives
                    # +N weeks after its supplier-driven realized LT. It is not expeditable and the planner
                    # is not told (plan_lt stays on historical lead times).
                    realized_lt += int(round(ic_lt_shock_weeks))
                pipeline[rm_id][t + realized_lt] += order_q
                po_orders_placed += 1

            val = oh[rm_id] * float(m["unit_cost_ntd"])
            wk_inv_val += val
            if oh[rm_id] > max(1.0, mu_d) * 16.0:
                wk_excess_val += (oh[rm_id] - max(1.0, mu_d) * 16.0) * float(m["unit_cost_ntd"])

        tot_inv_val_sum += wk_inv_val
        weekly_records.append(
            {
                "policy": policy_name,
                "week_idx": t + 1,
                "week_start": wdate,
                "demand_rev_ntd": round(wk_dem_rev, 2),
                "filled_rev_ntd": round(wk_fill_rev, 2),
                "revenue_fill_rate_pct": round(wk_fill_rev / max(wk_dem_rev, 1.0) * 100.0, 2),
                "inventory_value_ntd": round(wk_inv_val, 2),
                "excess_16w_value_ntd": round(wk_excess_val, 2),
            }
        )

    avg_inv_val = tot_inv_val_sum / n_weeks
    annualized_cogs = tot_cogs_consumed / (n_weeks / 52.0)
    dio_days = avg_inv_val / max(annualized_cogs, 1.0) * 365.0
    end_excess = weekly_records[-1]["excess_16w_value_ntd"]
    avg_excess = float(np.mean([r["excess_16w_value_ntd"] for r in weekly_records]))

    summary = {
        "policy": policy_name,
        "revenue_fill_rate_pct": round(tot_filled_rev / max(tot_demand_rev, 1.0) * 100.0, 2),
        "unit_fill_rate_pct": round(tot_filled_units / max(tot_demand_units, 1) * 100.0, 2),
        "high_margin_fill_rate_pct": round(high_margin_filled_rev / max(high_margin_demand_rev, 1.0) * 100.0, 2),
        "lost_revenue_3yr_ntd": round(tot_demand_rev - tot_filled_rev, 2),
        "avg_inventory_ntd": round(avg_inv_val, 2),
        "dio_days": round(dio_days, 1),
        "avg_excess_16w_ntd": round(avg_excess, 2),
        "ending_excess_16w_ntd": round(end_excess, 2),
        "po_orders_placed": po_orders_placed,
        "expedited_pos": expedited_pos,
    }
    return summary, pd.DataFrame(weekly_records)


def run_policy_comparison(erp: ERPDataset, seed: int = 2026) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compare 4 planning policies under identical CRN shocks + 2 stress-test scenarios."""
    rm_ids = sorted(erp.items.loc[erp.items["item_type"] == "RM", "item_id"].tolist())
    crn = _precompute_crn_shocks(rm_ids, 156, seed)

    configs = [
        ("P1_Static_Textbook_MRP", False, False, False, 0.0, 0.0),
        ("P2_Empirical_LT_SafetyStock", True, False, False, 0.0, 0.0),
        ("P3_Dynamic_MRP_TOC_CTB", True, True, True, 0.0, 0.0),
        ("P4_Supplier_LT_MOQ_Program", True, True, True, 0.35, 0.45),
    ]

    summaries = []
    weekly_frames = []
    for name, emp_lt, dyn, toc, lt_red, moq_red in configs:
        s, wf = _simulate_single_policy(
            erp,
            policy_name=name,
            use_empirical_lt=emp_lt,
            dynamic_demand_window=dyn,
            toc_allocation=toc,
            lt_var_reduction=lt_red,
            moq_reduction=moq_red,
            crn_shocks=crn,
            seed=seed,
        )
        summaries.append(s)
        weekly_frames.append(wf)

    policy_summary = pd.DataFrame(summaries)
    policy_weekly = pd.concat(weekly_frames, ignore_index=True)

    stress_rows = []
    scenarios = [
        ("Baseline_MOEA_Cycle", 1.00, 0.0),
        ("Demand_Surge_Plus25pct", 1.25, 0.0),
        ("IC_LeadTime_Shock_Plus3w", 1.00, 3.0),
    ]
    for sc_name, d_mult, lt_shock in scenarios:
        for name, emp_lt, dyn, toc, lt_red, moq_red in [configs[0], configs[2], configs[3]]:
            s, _ = _simulate_single_policy(
                erp,
                policy_name=name,
                use_empirical_lt=emp_lt,
                dynamic_demand_window=dyn,
                toc_allocation=toc,
                lt_var_reduction=lt_red,
                moq_reduction=moq_red,
                demand_shock_mult=d_mult,
                ic_lt_shock_weeks=lt_shock,
                crn_shocks=crn,
                seed=seed,
            )
            s["scenario"] = sc_name
            stress_rows.append(s)
    stress_df = pd.DataFrame(stress_rows)
    return policy_summary, policy_weekly, stress_df


def run_seed_robustness(
    erp: ERPDataset,
    seeds: list[int] | range = range(2026, 2046),
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Re-run P3 vs P4 across many CRN seeds and all 3 scenarios.

    A single seed cannot tell whether a <1pp fill-rate gap is real. For every seed both policies
    share that seed's CRN draws (paired design); we report the mean paired P4-P3 delta with a
    normal-approximation 95% CI and the share of seeds in which P4 beats P3.
    """
    rm_ids = sorted(erp.items.loc[erp.items["item_type"] == "RM", "item_id"].tolist())
    scenarios = [
        ("Baseline_MOEA_Cycle", 1.00, 0.0),
        ("Demand_Surge_Plus25pct", 1.25, 0.0),
        ("IC_LeadTime_Shock_Plus3w", 1.00, 3.0),
    ]
    policies = [
        ("P3_Dynamic_MRP_TOC_CTB", 0.0, 0.0),
        ("P4_Supplier_LT_MOQ_Program", 0.35, 0.45),
    ]
    rows = []
    for seed in seeds:
        crn = _precompute_crn_shocks(rm_ids, 156, int(seed))
        for sc_name, d_mult, lt_shock in scenarios:
            for name, lt_red, moq_red in policies:
                s, _ = _simulate_single_policy(
                    erp,
                    policy_name=name,
                    use_empirical_lt=True,
                    dynamic_demand_window=True,
                    toc_allocation=True,
                    lt_var_reduction=lt_red,
                    moq_reduction=moq_red,
                    demand_shock_mult=d_mult,
                    ic_lt_shock_weeks=lt_shock,
                    crn_shocks=crn,
                    seed=int(seed),
                )
                s["scenario"] = sc_name
                s["seed"] = int(seed)
                rows.append(s)
    per_seed = pd.DataFrame(rows)

    wide = per_seed.pivot_table(
        index=["scenario", "seed"], columns="policy", values=["revenue_fill_rate_pct", "dio_days"]
    )
    summary_rows = []
    for sc_name, _, _ in scenarios:
        w = wide.loc[sc_name]
        d_fill = w[("revenue_fill_rate_pct", "P4_Supplier_LT_MOQ_Program")] - w[("revenue_fill_rate_pct", "P3_Dynamic_MRP_TOC_CTB")]
        d_dio = w[("dio_days", "P4_Supplier_LT_MOQ_Program")] - w[("dio_days", "P3_Dynamic_MRP_TOC_CTB")]
        n = len(d_fill)
        se_fill = float(d_fill.std(ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
        se_dio = float(d_dio.std(ddof=1) / math.sqrt(n)) if n > 1 else float("nan")
        summary_rows.append(
            {
                "scenario": sc_name,
                "n_seeds": n,
                "p3_fill_mean_pct": round(float(w[("revenue_fill_rate_pct", "P3_Dynamic_MRP_TOC_CTB")].mean()), 2),
                "p4_fill_mean_pct": round(float(w[("revenue_fill_rate_pct", "P4_Supplier_LT_MOQ_Program")].mean()), 2),
                "p4_minus_p3_fill_pp_mean": round(float(d_fill.mean()), 2),
                "p4_minus_p3_fill_pp_ci95_low": round(float(d_fill.mean() - 1.96 * se_fill), 2),
                "p4_minus_p3_fill_pp_ci95_high": round(float(d_fill.mean() + 1.96 * se_fill), 2),
                "p4_beats_p3_fill_share_pct": round(float((d_fill > 0).mean() * 100.0), 1),
                "p3_dio_mean": round(float(w[("dio_days", "P3_Dynamic_MRP_TOC_CTB")].mean()), 1),
                "p4_dio_mean": round(float(w[("dio_days", "P4_Supplier_LT_MOQ_Program")].mean()), 1),
                "p4_minus_p3_dio_mean": round(float(d_dio.mean()), 2),
                "p4_minus_p3_dio_ci95_low": round(float(d_dio.mean() - 1.96 * se_dio), 2),
                "p4_minus_p3_dio_ci95_high": round(float(d_dio.mean() + 1.96 * se_dio), 2),
            }
        )
    return per_seed, pd.DataFrame(summary_rows)
