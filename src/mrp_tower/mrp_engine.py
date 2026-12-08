"""Multi-level BOM validation, time-phased MRP netting, and ERP action messages."""
from __future__ import annotations

from collections import defaultdict, deque
import math
import numpy as np
import pandas as pd

from mrp_tower.erp_generator import AS_OF_DATE, ERPDataset, HORIZON_WEEKS


def validate_bom_dag(bom_df: pd.DataFrame, items_df: pd.DataFrame) -> dict[str, int]:
    """Validate referential integrity, positive quantities, and acyclicity (DAG) of BOM."""
    valid_ids = set(items_df["item_id"])
    missing_parents = set(bom_df["parent_item_id"]) - valid_ids
    missing_children = set(bom_df["child_item_id"]) - valid_ids
    if missing_parents or missing_children:
        raise ValueError(f"Unknown BOM item IDs: parents={missing_parents}, children={missing_children}")
    if (bom_df["qty_per"] <= 0).any():
        raise ValueError("BOM contains non-positive qty_per")
    if (bom_df["scrap_factor"] < 0).any():
        raise ValueError("BOM contains negative scrap_factor")

    # Kahn's topological sort to prove zero cycles
    adj: dict[str, list[str]] = defaultdict(list)
    indeg: dict[str, int] = {iid: 0 for iid in valid_ids}
    for _, row in bom_df.iterrows():
        adj[row["parent_item_id"]].append(row["child_item_id"])
        indeg[row["child_item_id"]] += 1

    queue = deque([n for n, d in indeg.items() if d == 0])
    visited = 0
    while queue:
        node = queue.popleft()
        visited += 1
        for nxt in adj[node]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)

    if visited != len(valid_ids):
        raise ValueError("BOM graph contains a cycle")

    return {"nodes": len(valid_ids), "edges": len(bom_df)}


def explode_work_orders_to_rm(
    work_orders: pd.DataFrame,
    bom_df: pd.DataFrame,
    items_df: pd.DataFrame,
) -> pd.DataFrame:
    """Explode FG work orders through multi-level BOM with 1-week SA lead-time offsetting."""
    item_types = dict(zip(items_df["item_id"], items_df["item_type"]))
    item_lt = dict(zip(items_df["item_id"], items_df["std_lt_weeks"]))
    children_map: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for _, row in bom_df.iterrows():
        eff = float(row["qty_per"]) * (1.0 + float(row["scrap_factor"]))
        children_map[row["parent_item_id"]].append((row["child_item_id"], eff))

    # Precompute FG -> (RM, eff_qty_per_fg, offset_weeks)
    fg_to_rm: dict[str, list[tuple[str, float, int]]] = defaultdict(list)

    def _walk(fg_id: str, parent: str, mult: float, offset_wk: int) -> None:
        for child, eff in children_map.get(parent, []):
            next_mult = mult * eff
            if item_types[child] == "RM":
                fg_to_rm[fg_id].append((child, next_mult, offset_wk))
            else:
                _walk(fg_id, child, next_mult, offset_wk + int(item_lt[child]))

    for fg_id in items_df.loc[items_df["item_type"] == "FG", "item_id"]:
        _walk(fg_id, fg_id, 1.0, 0)

    records = []
    for _, wo in work_orders.iterrows():
        fg_id = wo["fg_item_id"]
        wo_qty = float(wo["order_qty"])
        h_wk = int(wo["horizon_week"])
        for rm_id, eff_qty, offset_wk in fg_to_rm.get(fg_id, []):
            req_week = max(1, h_wk - offset_wk)
            records.append(
                {
                    "wo_id": wo["wo_id"],
                    "fg_item_id": fg_id,
                    "rm_item_id": rm_id,
                    "req_week": req_week,
                    "wo_due_week": h_wk,
                    "gross_req_qty": wo_qty * eff_qty,
                }
            )

    exploded = (
        pd.DataFrame(records)
        .groupby(["wo_id", "fg_item_id", "rm_item_id", "req_week", "wo_due_week"], as_index=False)["gross_req_qty"]
        .sum()
    )
    exploded["gross_req_qty"] = exploded["gross_req_qty"].round(4)
    return exploded


def _lot_for_lot_planned_qty(
    gross: list[float],
    sched: list[float],
    beg_oh: float,
    ss_qty: float,
    phase_out: bool,
) -> float:
    """Total planned-receipt qty if the same netting logic ordered exactly the net requirement (no MOQ/multiple)."""
    running = beg_oh
    total = 0.0
    for g, sr in zip(gross, sched):
        pab_before = running + sr - g
        net_req = max(0.0, ss_qty - pab_before) if (g > 0 or pab_before < 0) else 0.0
        if phase_out:
            net_req = max(0.0, -pab_before)
        planned = float(math.ceil(net_req - 1e-9)) if net_req > 1e-6 else 0.0
        total += planned
        running = pab_before + planned
    return total


def run_time_phased_mrp(
    erp: ERPDataset,
    horizon_weeks: int = HORIZON_WEEKS,
    safety_stock_qty_override: dict[str, float] | None = None,
    moq_scale: float = 1.0,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Run 16-week time-phased MRP for all RM items and generate ERP action messages.

    Returns:
      - mrp_grid: weekly time-phased MRP table (item_id x week 1..horizon_weeks)
      - po_actions: actionable ERP messages (EXPEDITE/PULL-IN, PUSH-OUT, CANCEL, NEW_PO_RELEASE)
      - item_mrp_summary: per-RM rollup including MOQ structural excess cost
    """
    validate_bom_dag(erp.bom, erp.items)
    exploded = explode_work_orders_to_rm(erp.work_orders, erp.bom, erp.items)
    weekly_gross = (
        exploded.groupby(["rm_item_id", "req_week"], as_index=False)["gross_req_qty"]
        .sum()
        .set_index(["rm_item_id", "req_week"])["gross_req_qty"]
        .to_dict()
    )

    on_hand_map = erp.inventory_lots.groupby("item_id")["qty_on_hand"].sum().to_dict()
    open_pos = erp.purchase_orders[erp.purchase_orders["status"] == "Open"].copy()
    open_pos["due_week"] = (
        ((pd.to_datetime(open_pos["promised_date"]) - AS_OF_DATE).dt.days / 7.0)
        .apply(lambda x: max(1, int(math.ceil(x))))
    )
    sched_map = (
        open_pos[open_pos["due_week"] <= horizon_weeks]
        .groupby(["item_id", "due_week"])["order_qty"]
        .sum()
        .to_dict()
    )

    rms = erp.items[erp.items["item_type"] == "RM"].copy()
    grid_rows = []
    action_rows = []
    summary_rows = []

    for _, rm in rms.iterrows():
        rm_id = rm["item_id"]
        unit_cost = float(rm["unit_cost_ntd"])
        std_lt = int(rm["std_lt_weeks"])
        moq = max(1, int(round(int(rm["moq"]) * moq_scale)))
        mult = max(1, int(round(int(rm["order_multiple"]) * moq_scale)))
        lifecycle = rm["lifecycle_status"]

        total_gross_h = sum(weekly_gross.get((rm_id, w), 0.0) for w in range(1, horizon_weeks + 1))
        avg_wk_req = total_gross_h / horizon_weeks
        if safety_stock_qty_override and rm_id in safety_stock_qty_override:
            ss_qty = float(safety_stock_qty_override[rm_id])
        else:
            ss_qty = 0.0 if lifecycle == "ECO_PhaseOut" else round(avg_wk_req * float(rm["safety_stock_weeks"]), 2)

        beg_oh_real = float(on_hand_map.get(rm_id, 0.0))
        # First pass: projected available WITHOUT planned orders (for PO pull-in/push-out detection)
        pab_no_plan = []
        running_no_plan = beg_oh_real
        first_shortage_week = None
        for w in range(1, horizon_weeks + 1):
            g = float(weekly_gross.get((rm_id, w), 0.0))
            sr = float(sched_map.get((rm_id, w), 0.0))
            running_no_plan = running_no_plan + sr - g
            pab_no_plan.append(running_no_plan)
            if running_no_plan < 0 and first_shortage_week is None:
                first_shortage_week = w

        # Second pass: full MRP netting with planned order receipts (respecting MOQ & order_multiple)
        running_oh = beg_oh_real
        total_net_req = 0.0
        total_planned_qty = 0.0
        total_rounding_qty = 0.0
        shortage_weeks_before_plan = 0

        for w in range(1, horizon_weeks + 1):
            g = float(weekly_gross.get((rm_id, w), 0.0))
            sr = float(sched_map.get((rm_id, w), 0.0))
            pab_before = running_oh + sr - g
            if pab_before < 0:
                shortage_weeks_before_plan += 1

            net_req = max(0.0, ss_qty - pab_before) if (g > 0 or pab_before < 0) else 0.0
            if lifecycle == "ECO_PhaseOut":
                # Only cover hard negative balance, never replenish safety stock for phase-out parts
                net_req = max(0.0, -pab_before)

            if net_req > 1e-6:
                raw_order = max(float(moq), net_req)
                planned_rcpt = float(math.ceil(raw_order / mult) * mult)
                moq_excess = max(0.0, planned_rcpt - net_req)  # order-level rounding (partly consumed by later weeks)
                release_wk = w - std_lt
                total_net_req += net_req
                total_planned_qty += planned_rcpt
                total_rounding_qty += moq_excess

                if release_wk <= 4:
                    action_type = "PAST_DUE_NEW_PO" if release_wk < 1 else "NEW_PO_RELEASE"
                    urgency = "Critical" if release_wk < 1 else "High"
                    action_rows.append(
                        {
                            "action_type": action_type,
                            "urgency": urgency,
                            "item_id": rm_id,
                            "item_name": rm["item_name"],
                            "commodity": rm["commodity"],
                            "supplier_id": rm["supplier_id"],
                            "po_id": "PLANNED",
                            "qty": round(planned_rcpt, 1),
                            "value_ntd": round(planned_rcpt * unit_cost, 2),
                            "current_week": release_wk,
                            "recommended_week": w,
                            "reason": (
                                f"Need {net_req:.0f} in W{w} (LT={std_lt}w -> release W{release_wk}); "
                                f"{'expedite/air-freight needed' if release_wk < 1 else 'release PO inside 4-week fence'}"
                            ),
                        }
                    )
            else:
                planned_rcpt = 0.0
                moq_excess = 0.0
                release_wk = None

            end_oh = running_oh + sr + planned_rcpt - g
            grid_rows.append(
                {
                    "item_id": rm_id,
                    "commodity": rm["commodity"],
                    "supplier_id": rm["supplier_id"],
                    "week": w,
                    "beginning_oh": round(running_oh, 4),
                    "gross_req": round(g, 4),
                    "scheduled_receipts": round(sr, 4),
                    "pab_before_planned": round(pab_before, 4),
                    "safety_stock": round(ss_qty, 4),
                    "net_req": round(net_req, 4),
                    "planned_order_receipt": round(planned_rcpt, 4),
                    "planned_release_week": release_wk,
                    "order_rounding_qty": round(moq_excess, 4),
                    "ending_oh": round(end_oh, 4),
                }
            )
            running_oh = end_oh

        # True MOQ-driven excess = extra planned qty vs. ordering exactly the net requirement (lot-for-lot).
        # Summing per-order rounding would double count overhang that later weeks' demand consumes.
        gross_list = [float(weekly_gross.get((rm_id, w), 0.0)) for w in range(1, horizon_weeks + 1)]
        sched_list = [float(sched_map.get((rm_id, w), 0.0)) for w in range(1, horizon_weeks + 1)]
        l4l_qty = _lot_for_lot_planned_qty(gross_list, sched_list, beg_oh_real, ss_qty, lifecycle == "ECO_PhaseOut")
        total_moq_excess_qty = max(0.0, total_planned_qty - l4l_qty)

        # Open PO rescheduling / cancellation messages
        item_open_pos = open_pos[open_pos["item_id"] == rm_id].sort_values("due_week")
        # Projected balance with no planned orders, updated as POs are pulled in, so that only POs
        # actually needed to cover a stockout before their due week get a pull-in message.
        pab_live = list(pab_no_plan)
        for _, po in item_open_pos.iterrows():
            dw = int(po["due_week"])
            q = float(po["order_qty"])
            val = float(po["po_value_ntd"])
            if lifecycle == "ECO_PhaseOut" and beg_oh_real >= total_gross_h:
                action_rows.append(
                    {
                        "action_type": "CANCEL_PO",
                        "urgency": "High",
                        "item_id": rm_id,
                        "item_name": rm["item_name"],
                        "commodity": rm["commodity"],
                        "supplier_id": rm["supplier_id"],
                        "po_id": po["po_id"],
                        "qty": q,
                        "value_ntd": round(val, 2),
                        "current_week": dw,
                        "recommended_week": None,
                        "reason": f"ECO Phase-Out item already covered by on-hand ({beg_oh_real:.0f} >= {total_gross_h:.0f})",
                    }
                )
            elif first_shortage_week is not None and dw > first_shortage_week and any(
                pab_live[w - 1] < 0 for w in range(1, min(dw, horizon_weeks + 1))
            ):
                need_wk = next(w for w in range(1, min(dw, horizon_weeks + 1)) if pab_live[w - 1] < 0)
                for w in range(need_wk, min(dw, horizon_weeks + 1)):
                    pab_live[w - 1] += q
                action_rows.append(
                    {
                        "action_type": "PULL_IN_EXPEDITE",
                        "urgency": "Critical" if need_wk <= 4 else "High",
                        "item_id": rm_id,
                        "item_name": rm["item_name"],
                        "commodity": rm["commodity"],
                        "supplier_id": rm["supplier_id"],
                        "po_id": po["po_id"],
                        "qty": q,
                        "value_ntd": round(val, 2),
                        "current_week": dw,
                        "recommended_week": need_wk,
                        "reason": f"Projected stockout in W{need_wk}; pull in PO by {dw - need_wk} week(s)",
                    }
                )
            elif dw <= horizon_weeks:
                # Check if stock without this PO already covers > safety_stock + 4 weeks demand
                pab_without_po = pab_no_plan[dw - 1] - q
                if avg_wk_req > 0 and pab_without_po > ss_qty + 4.0 * avg_wk_req:
                    # Find earliest week where pab_without_po drops below ss_qty + 2 weeks
                    target_w = horizon_weeks
                    for w_scan in range(dw, horizon_weeks + 1):
                        if pab_no_plan[w_scan - 1] - q <= ss_qty + 2.0 * avg_wk_req:
                            target_w = w_scan
                            break
                    if target_w > dw:
                        action_rows.append(
                            {
                                "action_type": "PUSH_OUT",
                                "urgency": "Medium",
                                "item_id": rm_id,
                                "item_name": rm["item_name"],
                                "commodity": rm["commodity"],
                                "supplier_id": rm["supplier_id"],
                                "po_id": po["po_id"],
                                "qty": q,
                                "value_ntd": round(val, 2),
                                "current_week": dw,
                                "recommended_week": target_w,
                                "reason": f"Inventory before PO covers >4w excess; defer from W{dw} to W{target_w} to save cash",
                            }
                        )

        summary_rows.append(
            {
                "item_id": rm_id,
                "item_name": rm["item_name"],
                "commodity": rm["commodity"],
                "supplier_id": rm["supplier_id"],
                "lifecycle_status": lifecycle,
                "unit_cost_ntd": unit_cost,
                "std_lt_weeks": std_lt,
                "moq": moq,
                "on_hand_qty": beg_oh_real,
                "open_po_qty": float(item_open_pos["order_qty"].sum()),
                "gross_req_16w": round(total_gross_h, 2),
                "safety_stock_qty": round(ss_qty, 2),
                "first_shortage_week": first_shortage_week,
                "shortage_weeks_no_plan": shortage_weeks_before_plan,
                "total_net_req_qty": round(total_net_req, 2),
                "total_planned_order_qty": round(total_planned_qty, 2),
                "order_rounding_qty": round(total_rounding_qty, 2),
                "lot_for_lot_planned_qty": round(l4l_qty, 2),
                "moq_excess_qty": round(total_moq_excess_qty, 2),
                "moq_excess_value_ntd": round(total_moq_excess_qty * unit_cost, 2),
                "planned_spend_ntd": round(total_planned_qty * unit_cost, 2),
            }
        )

    mrp_grid = pd.DataFrame(grid_rows)
    po_actions = pd.DataFrame(action_rows)
    if not po_actions.empty:
        urg_order = {"Critical": 0, "High": 1, "Medium": 2}
        po_actions["_u"] = po_actions["urgency"].map(urg_order).fillna(3)
        po_actions = po_actions.sort_values(["_u", "value_ntd"], ascending=[True, False]).drop(columns="_u").reset_index(drop=True)
    item_summary = pd.DataFrame(summary_rows)
    return mrp_grid, po_actions, item_summary
