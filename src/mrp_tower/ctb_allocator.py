"""Clear-to-Build (CTB / 工單齊料率) engine comparing FIFO, Tier-1 Priority, and TOC Bottleneck Throughput."""
from __future__ import annotations

import math
from collections import defaultdict
import pandas as pd

from mrp_tower.erp_generator import AS_OF_DATE, ERPDataset, HORIZON_WEEKS, explode_bom_flat

SUPPORTED_POLICIES = ("fifo", "tier1_priority", "bottleneck_throughput")


def run_ctb_allocation(
    erp: ERPDataset,
    policy: str = "fifo",
    horizon_weeks: int = HORIZON_WEEKS,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, float]]:
    """Evaluate Clear-to-Build (CTB) for all work orders under real available supply.

    Uses on-hand inventory plus scheduled open PO receipts arriving on or before each
    work order's material-need week (no imaginary unplaced planned orders).

    Supported policies:
      - 'fifo': allocate strictly by (horizon_week, wo_id)
      - 'tier1_priority': allocate within each due-week by (priority_rank, -order_revenue_ntd, -unit_price_ntd)
      - 'bottleneck_throughput': Theory of Constraints rule — allocate within each due-week by
        revenue per unit of constrained component required (maximises total unlocked revenue)
    """
    if policy not in SUPPORTED_POLICIES:
        raise ValueError(f"Unsupported CTB policy: {policy}. Choose from {SUPPORTED_POLICIES}")

    flat_bom = explode_bom_flat(erp.bom, erp.items)
    fg_reqs: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for _, row in flat_bom.iterrows():
        fg_reqs[row["fg_item_id"]].append((row["rm_item_id"], float(row["effective_qty_per_fg"])))

    item_names = dict(zip(erp.items["item_id"], erp.items["item_name"]))
    item_comm = dict(zip(erp.items["item_id"], erp.items["commodity"]))
    item_cost = dict(zip(erp.items["item_id"], erp.items["unit_cost_ntd"]))
    item_sup = dict(zip(erp.items["item_id"], erp.items["supplier_id"]))

    # Initial supply bucketed by arrival week (week 0 = on-hand)
    supply_pool: dict[str, float] = erp.inventory_lots.groupby("item_id")["qty_on_hand"].sum().to_dict()
    open_pos = erp.purchase_orders[erp.purchase_orders["status"] == "Open"].copy()
    open_pos["due_week"] = (
        ((pd.to_datetime(open_pos["promised_date"]) - AS_OF_DATE).dt.days / 7.0)
        .apply(lambda x: max(1, int(math.ceil(x))))
    )
    receipts_by_week: dict[int, list[tuple[str, float]]] = defaultdict(list)
    for _, po in open_pos[open_pos["due_week"] <= horizon_weeks].iterrows():
        receipts_by_week[int(po["due_week"])].append((po["item_id"], float(po["order_qty"])))

    wos = erp.work_orders[erp.work_orders["horizon_week"] <= horizon_weeks].copy()
    wo_results = []
    gating_records = []

    for w in range(1, horizon_weeks + 1):
        for rm_id, q in receipts_by_week.get(w, []):
            supply_pool[rm_id] = supply_pool.get(rm_id, 0.0) + q

        week_wos = wos[wos["horizon_week"] == w].copy()
        if policy == "fifo":
            week_wos = week_wos.sort_values(["wo_id"], ascending=[True])
        elif policy == "tier1_priority":
            week_wos = week_wos.sort_values(
                ["priority_rank", "order_revenue_ntd", "unit_price_ntd", "wo_id"],
                ascending=[True, False, False, True],
            )
        else:
            # Identify components constrained in week w (week total demand > current supply_pool)
            wk_rm_dem: dict[str, float] = defaultdict(float)
            for _, wo in week_wos.iterrows():
                for rm_id, per in fg_reqs[wo["fg_item_id"]]:
                    wk_rm_dem[rm_id] += int(wo["order_qty"]) * per
            scarce_rms = {rm_id for rm_id, dem in wk_rm_dem.items() if dem > supply_pool.get(rm_id, 0.0) + 1e-6}

            def _toc_score(wo_row: pd.Series) -> tuple[float, int, float]:
                fg_id = wo_row["fg_item_id"]
                price = float(wo_row["unit_price_ntd"])
                scarce_load = sum(per for rm_id, per in fg_reqs[fg_id] if rm_id in scarce_rms)
                if scarce_load <= 0:
                    # Uses zero scarce components -> build freely first (infinite throughput per bottleneck unit)
                    return (1e12, -int(wo_row["priority_rank"]), price)
                return (price / scarce_load, -int(wo_row["priority_rank"]), price)

            week_wos["_toc"] = week_wos.apply(_toc_score, axis=1)
            week_wos = week_wos.sort_values(["_toc", "wo_id"], ascending=[False, True]).drop(columns="_toc")

        for _, wo in week_wos.iterrows():
            fg_id = wo["fg_item_id"]
            order_qty = int(wo["order_qty"])
            unit_price = float(wo["unit_price_ntd"])
            reqs = fg_reqs[fg_id]

            max_buildable = order_qty
            limiting_parts: list[tuple[str, float, float]] = []
            for rm_id, qty_per in reqs:
                avail = max(0.0, supply_pool.get(rm_id, 0.0))
                can_build = int(math.floor((avail + 1e-9) / qty_per))
                if can_build < order_qty:
                    short_rm = max(0.0, order_qty * qty_per - avail)
                    limiting_parts.append((rm_id, can_build, short_rm))
                if can_build < max_buildable:
                    max_buildable = can_build

            max_buildable = max(0, min(order_qty, max_buildable))
            if max_buildable > 0:
                for rm_id, qty_per in reqs:
                    supply_pool[rm_id] = max(0.0, supply_pool.get(rm_id, 0.0) - max_buildable * qty_per)

            short_units = order_qty - max_buildable
            rev_unlocked = max_buildable * unit_price
            rev_blocked = short_units * unit_price

            if short_units == 0:
                ctb_status = "Full_CTB"
                primary_gating = None
            elif max_buildable > 0:
                ctb_status = "Partial_CTB"
                limiting_parts.sort(key=lambda x: (x[1], -x[2]))
                primary_gating = limiting_parts[0][0]
            else:
                ctb_status = "Blocked"
                limiting_parts.sort(key=lambda x: (x[1], -x[2]))
                primary_gating = limiting_parts[0][0]

            if short_units > 0:
                for rank_idx, (rm_id, _, short_rm) in enumerate(limiting_parts):
                    gating_records.append(
                        {
                            "wo_id": wo["wo_id"],
                            "horizon_week": w,
                            "fg_item_id": fg_id,
                            "rm_item_id": rm_id,
                            "is_primary_gating": int(rank_idx == 0),
                            "short_rm_qty": round(short_rm, 2),
                            "short_wo_units": short_units,
                            "blocked_revenue_ntd": round(rev_blocked, 2),
                            "expedite_material_cost_ntd": round(short_rm * item_cost[rm_id], 2),
                            "primary_expedite_cost_ntd": round(short_rm * item_cost[rm_id], 2) if rank_idx == 0 else 0.0,
                        }
                    )

            wo_results.append(
                {
                    "policy": policy,
                    "wo_id": wo["wo_id"],
                    "horizon_week": w,
                    "due_date": wo["due_date"],
                    "fg_item_id": fg_id,
                    "customer_name": wo["customer_name"],
                    "customer_tier": wo["customer_tier"],
                    "priority_rank": int(wo["priority_rank"]),
                    "order_qty": order_qty,
                    "buildable_qty": max_buildable,
                    "short_qty": short_units,
                    "ctb_pct": round(max_buildable / order_qty * 100.0, 2),
                    "ctb_status": ctb_status,
                    "primary_gating_item": primary_gating,
                    "order_revenue_ntd": round(order_qty * unit_price, 2),
                    "revenue_unlocked_ntd": round(rev_unlocked, 2),
                    "revenue_blocked_ntd": round(rev_blocked, 2),
                }
            )

    wo_ctb = pd.DataFrame(wo_results)

    if gating_records:
        g_df = pd.DataFrame(gating_records)
        gating_pareto = (
            g_df.groupby("rm_item_id", as_index=False)
            .agg(
                affected_wos=("wo_id", "nunique"),
                primary_gating_wos=("is_primary_gating", "sum"),
                earliest_short_week=("horizon_week", "min"),
                total_short_rm_qty=("short_rm_qty", "sum"),
                total_blocked_revenue_ntd=("blocked_revenue_ntd", "sum"),
                primary_blocked_revenue_ntd=(
                    "blocked_revenue_ntd",
                    lambda s: float(s[g_df.loc[s.index, "is_primary_gating"] == 1].sum()),
                ),
                expedite_material_cost_ntd=("expedite_material_cost_ntd", "sum"),
                primary_expedite_cost_ntd=("primary_expedite_cost_ntd", "sum"),
            )
            .sort_values("primary_blocked_revenue_ntd", ascending=False)
            .reset_index(drop=True)
        )
        gating_pareto["item_name"] = gating_pareto["rm_item_id"].map(item_names)
        gating_pareto["commodity"] = gating_pareto["rm_item_id"].map(item_comm)
        gating_pareto["supplier_id"] = gating_pareto["rm_item_id"].map(item_sup)
        # Like-for-like: primary-blocked revenue per NT$ of expediting this part on the WOs it primarily gates.
        # Upper bound: a WO short on several parts also needs its secondary parts expedited.
        gating_pareto["revenue_per_ntd_expedite"] = (
            gating_pareto["primary_blocked_revenue_ntd"]
            / gating_pareto["primary_expedite_cost_ntd"].clip(lower=1.0)
        ).round(2)
        total_prim = gating_pareto["primary_blocked_revenue_ntd"].sum()
        gating_pareto["cum_primary_rev_share_pct"] = (
            gating_pareto["primary_blocked_revenue_ntd"].cumsum() / max(total_prim, 1.0) * 100.0
        ).round(2)
    else:
        gating_pareto = pd.DataFrame(
            columns=[
                "rm_item_id",
                "item_name",
                "commodity",
                "supplier_id",
                "affected_wos",
                "primary_gating_wos",
                "earliest_short_week",
                "total_short_rm_qty",
                "total_blocked_revenue_ntd",
                "primary_blocked_revenue_ntd",
                "expedite_material_cost_ntd",
                "primary_expedite_cost_ntd",
                "revenue_per_ntd_expedite",
                "cum_primary_rev_share_pct",
            ]
        )

    tier1 = wo_ctb[wo_ctb["customer_tier"] == "Tier-1"]
    kpis = {
        "policy": policy,
        "total_wos": int(len(wo_ctb)),
        "full_ctb_wos": int((wo_ctb["ctb_status"] == "Full_CTB").sum()),
        "full_ctb_wo_rate_pct": round(float((wo_ctb["ctb_status"] == "Full_CTB").mean() * 100.0), 2),
        "unit_ctb_rate_pct": round(float(wo_ctb["buildable_qty"].sum() / wo_ctb["order_qty"].sum() * 100.0), 2),
        "total_order_revenue_ntd": round(float(wo_ctb["order_revenue_ntd"].sum()), 2),
        "revenue_unlocked_ntd": round(float(wo_ctb["revenue_unlocked_ntd"].sum()), 2),
        "revenue_blocked_ntd": round(float(wo_ctb["revenue_blocked_ntd"].sum()), 2),
        "revenue_ctb_rate_pct": round(
            float(wo_ctb["revenue_unlocked_ntd"].sum() / wo_ctb["order_revenue_ntd"].sum() * 100.0), 2
        ),
        "tier1_revenue_ctb_pct": round(
            float(tier1["revenue_unlocked_ntd"].sum() / max(tier1["order_revenue_ntd"].sum(), 1.0) * 100.0), 2
        ),
        "gating_parts_count": int(len(gating_pareto)),
    }
    return wo_ctb, gating_pareto, kpis
