"""Supplier OTD scorecard, lead-time safety-stock penalty, and E&O (呆滯料) aging analytics."""
from __future__ import annotations

import math
import numpy as np
import pandas as pd

from mrp_tower.erp_generator import AS_OF_DATE, ERPDataset, explode_bom_flat

Z_95 = 1.6448536269514722  # 95% cycle service level


def compute_supplier_scorecard(erp: ERPDataset) -> pd.DataFrame:
    """Evaluate empirical OTD, lead-time drift, variability, and quality across 18 suppliers."""
    gr = erp.goods_receipts.copy()
    po = erp.purchase_orders[["po_id", "po_value_ntd"]].copy()
    merged = gr.merge(po, on="po_id", how="left")

    agg = (
        merged.groupby("supplier_id", as_index=False)
        .agg(
            closed_pos=("po_id", "count"),
            total_spend_ntd=("po_value_ntd", "sum"),
            otd_rate_pct=("on_time_flag", lambda s: float(s.mean() * 100.0)),
            mean_delay_days=("delay_days", "mean"),
            p90_delay_days=("delay_days", lambda s: float(np.percentile(s, 90))),
            mean_actual_lt_wk=("actual_lt_weeks", "mean"),
            std_actual_lt_wk=("actual_lt_weeks", "std"),
            total_received_qty=("received_qty", "sum"),
            total_rejected_qty=("rejected_qty", "sum"),
        )
    )
    agg["std_actual_lt_wk"] = agg["std_actual_lt_wk"].fillna(0.0)
    agg["observed_defect_ppm"] = (
        agg["total_rejected_qty"] / agg["total_received_qty"].clip(lower=1) * 1_000_000.0
    ).round(1)

    card = erp.suppliers[
        ["supplier_id", "supplier_name", "region", "commodity_focus", "tier", "promised_lt_weeks"]
    ].merge(agg, on="supplier_id", how="left")

    card["lt_drift_wk"] = (card["mean_actual_lt_wk"] - card["promised_lt_weeks"]).round(2)
    card["otd_rate_pct"] = card["otd_rate_pct"].round(2)
    card["mean_delay_days"] = card["mean_delay_days"].round(2)
    card["p90_delay_days"] = card["p90_delay_days"].round(1)
    card["mean_actual_lt_wk"] = card["mean_actual_lt_wk"].round(2)
    card["std_actual_lt_wk"] = card["std_actual_lt_wk"].round(2)
    card["total_spend_ntd"] = card["total_spend_ntd"].round(2)

    def _risk(row: pd.Series) -> str:
        if row["otd_rate_pct"] < 65.0 or row["lt_drift_wk"] >= 1.8:
            return "Critical"
        if row["otd_rate_pct"] < 82.0 or row["lt_drift_wk"] >= 0.8:
            return "Watch"
        return "Reliable"

    card["risk_tier"] = card.apply(_risk, axis=1)
    return card.sort_values(["otd_rate_pct", "total_spend_ntd"], ascending=[True, False]).reset_index(drop=True)


def decompose_safety_stock_cost(erp: ERPDataset, z_score: float = Z_95) -> pd.DataFrame:
    """Separate safety stock required by demand volatility vs. supplier lead-time unreliability."""
    flat_bom = explode_bom_flat(erp.bom, erp.items)
    cutoff_52w = AS_OF_DATE - pd.Timedelta(weeks=52)
    rm_wk = (
        erp.weekly_demand_history[erp.weekly_demand_history["week_start"] >= cutoff_52w]
        .merge(flat_bom, on="fg_item_id", how="inner")
        .assign(rm_qty=lambda d: d["demand_qty"] * d["effective_qty_per_fg"])
        .groupby(["week_start", "rm_item_id"], as_index=False)["rm_qty"]
        .sum()
    )
    demand_stats = (
        rm_wk.groupby("rm_item_id", as_index=False)["rm_qty"]
        .agg(mean_wk_demand="mean", std_wk_demand="std")
        .rename(columns={"rm_item_id": "item_id"})
    )
    demand_stats["std_wk_demand"] = demand_stats["std_wk_demand"].fillna(0.0)

    lt_stats = (
        erp.goods_receipts.groupby("item_id", as_index=False)["actual_lt_weeks"]
        .agg(actual_lt_mean="mean", actual_lt_std="std")
    )
    lt_stats["actual_lt_std"] = lt_stats["actual_lt_std"].fillna(0.0)

    rms = erp.items[(erp.items["item_type"] == "RM") & (erp.items["lifecycle_status"] == "Active")].copy()
    df = rms.merge(demand_stats, on="item_id", how="left").merge(lt_stats, on="item_id", how="left")
    df["mean_wk_demand"] = df["mean_wk_demand"].fillna(0.0)
    df["std_wk_demand"] = df["std_wk_demand"].fillna(0.0)
    df["actual_lt_mean"] = df["actual_lt_mean"].fillna(df["std_lt_weeks"])
    df["actual_lt_std"] = df["actual_lt_std"].fillna(0.0)

    # 1. Demand-only safety stock (if supplier always hit promised LT exactly)
    df["ss_demand_only_qty"] = z_score * df["std_wk_demand"] * np.sqrt(df["std_lt_weeks"])
    # 2. Full empirical safety stock (actual LT mean + supplier LT variance)
    df["ss_full_empirical_qty"] = z_score * np.sqrt(
        df["actual_lt_mean"] * (df["std_wk_demand"] ** 2)
        + (df["mean_wk_demand"] ** 2) * (df["actual_lt_std"] ** 2)
    )
    # 3. Extra cycle stock due to mean lead-time drift (pipe stock + buffer)
    df["ss_supplier_penalty_qty"] = (df["ss_full_empirical_qty"] - df["ss_demand_only_qty"]).clip(lower=0.0)

    df["ss_demand_only_ntd"] = (df["ss_demand_only_qty"] * df["unit_cost_ntd"]).round(2)
    df["ss_full_empirical_ntd"] = (df["ss_full_empirical_qty"] * df["unit_cost_ntd"]).round(2)
    df["ss_supplier_penalty_ntd"] = (df["ss_supplier_penalty_qty"] * df["unit_cost_ntd"]).round(2)
    df["supplier_penalty_share_pct"] = (
        df["ss_supplier_penalty_ntd"] / df["ss_full_empirical_ntd"].clip(lower=1.0) * 100.0
    ).round(2)

    cols = [
        "item_id",
        "item_name",
        "commodity",
        "supplier_id",
        "unit_cost_ntd",
        "std_lt_weeks",
        "actual_lt_mean",
        "actual_lt_std",
        "mean_wk_demand",
        "std_wk_demand",
        "ss_demand_only_qty",
        "ss_full_empirical_qty",
        "ss_supplier_penalty_qty",
        "ss_demand_only_ntd",
        "ss_full_empirical_ntd",
        "ss_supplier_penalty_ntd",
        "supplier_penalty_share_pct",
    ]
    return df[cols].sort_values("ss_supplier_penalty_ntd", ascending=False).reset_index(drop=True)


def analyze_eo_inventory(erp: ERPDataset) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, dict[str, float]]:
    """Classify inventory aging, ABC-XYZ, E&O (呆滯料) exposure, root causes, and recovery levers."""
    flat_bom = explode_bom_flat(erp.bom, erp.items)
    cutoff_52w = AS_OF_DATE - pd.Timedelta(weeks=52)
    rm_wk = (
        erp.weekly_demand_history[erp.weekly_demand_history["week_start"] >= cutoff_52w]
        .merge(flat_bom, on="fg_item_id", how="inner")
        .assign(rm_qty=lambda d: d["demand_qty"] * d["effective_qty_per_fg"])
        .groupby(["week_start", "rm_item_id"], as_index=False)["rm_qty"]
        .sum()
    )
    usage = (
        rm_wk.groupby("rm_item_id", as_index=False)["rm_qty"]
        .agg(annual_usage_qty="sum", mean_wk_usage="mean", std_wk_usage="std")
        .rename(columns={"rm_item_id": "item_id"})
    )
    usage["cv"] = (usage["std_wk_usage"].fillna(0.0) / usage["mean_wk_usage"].clip(lower=1e-6)).round(3)

    # Forward 16-week gross requirement from open work orders
    fwd_rm = (
        erp.work_orders.merge(flat_bom, on="fg_item_id", how="inner")
        .assign(req=lambda d: d["order_qty"] * d["effective_qty_per_fg"])
        .groupby("rm_item_id", as_index=False)["req"]
        .sum()
        .rename(columns={"rm_item_id": "item_id", "req": "fwd_16w_req_qty"})
    )

    rms = erp.items[erp.items["item_type"] == "RM"].copy()
    item_meta = rms.merge(usage, on="item_id", how="left").merge(fwd_rm, on="item_id", how="left")
    item_meta["annual_usage_qty"] = item_meta["annual_usage_qty"].fillna(0.0)
    item_meta["mean_wk_usage"] = item_meta["mean_wk_usage"].fillna(0.0)
    item_meta["fwd_16w_req_qty"] = item_meta["fwd_16w_req_qty"].fillna(0.0)
    item_meta["annual_usage_value_ntd"] = item_meta["annual_usage_qty"] * item_meta["unit_cost_ntd"]

    # ABC classification (80 / 15 / 5% of annual usage value)
    item_meta = item_meta.sort_values("annual_usage_value_ntd", ascending=False).reset_index(drop=True)
    tot_val = max(float(item_meta["annual_usage_value_ntd"].sum()), 1.0)
    cum_share = item_meta["annual_usage_value_ntd"].cumsum() / tot_val
    item_meta["abc_class"] = np.where(cum_share <= 0.80, "A", np.where(cum_share <= 0.95, "B", "C"))
    item_meta["xyz_class"] = np.where(
        item_meta["cv"].fillna(9.0) < 0.25, "X", np.where(item_meta["cv"].fillna(9.0) <= 0.55, "Y", "Z")
    )
    item_meta["abc_xyz"] = item_meta["abc_class"] + item_meta["xyz_class"]

    # Lot-level aging buckets
    lots = erp.inventory_lots.merge(
        item_meta[
            [
                "item_id",
                "item_name",
                "commodity",
                "supplier_id",
                "lifecycle_status",
                "moq",
                "abc_class",
                "xyz_class",
                "abc_xyz",
                "mean_wk_usage",
                "fwd_16w_req_qty",
            ]
        ],
        on="item_id",
        how="left",
    )

    def _bucket(days: int) -> str:
        if days <= 90:
            return "0-90d (Fresh)"
        if days <= 180:
            return "91-180d (Watch)"
        if days <= 365:
            return "181-365d (Slow-Moving)"
        return ">365d (Obsolete Risk)"

    lots["aging_bucket"] = lots["age_days"].map(_bucket)
    # Standard Taiwan electronics E&O reserve policy (呆滯料提列): 0% (<=90d), 10% (91-180d), 50% (181-365d), 100% (>365d); ECO phase-out 85% (181-365d)
    def _reserve_rate(row: pd.Series) -> float:
        if row["lifecycle_status"] == "ECO_PhaseOut" and row["age_days"] > 180:
            return 0.85 if row["age_days"] <= 365 else 1.00
        if row["age_days"] > 365:
            return 1.00
        if row["age_days"] > 180:
            return 0.50
        if row["age_days"] > 90:
            return 0.10
        return 0.00

    lots["eo_reserve_rate"] = lots.apply(_reserve_rate, axis=1)
    lots["eo_reserve_ntd"] = (lots["inventory_value_ntd"] * lots["eo_reserve_rate"]).round(2)
    lots["is_slob"] = (lots["age_days"] > 180).astype(int)

    # Item-level E&O & DOS summary
    item_oh = (
        lots.groupby("item_id", as_index=False)
        .agg(
            on_hand_qty=("qty_on_hand", "sum"),
            on_hand_value_ntd=("inventory_value_ntd", "sum"),
            slob_180d_value_ntd=("inventory_value_ntd", lambda s: float(s[lots.loc[s.index, "age_days"] > 180].sum())),
            obsolete_365d_value_ntd=("inventory_value_ntd", lambda s: float(s[lots.loc[s.index, "age_days"] > 365].sum())),
            eo_reserve_ntd=("eo_reserve_ntd", "sum"),
            max_age_days=("age_days", "max"),
            weighted_age_days=(
                "age_days",
                lambda s: float(np.average(s, weights=lots.loc[s.index, "inventory_value_ntd"].clip(lower=1e-6))),
            ),
            primary_excess_driver=(
                "excess_driver",
                lambda s: lots.loc[s.index].sort_values("age_days", ascending=False)["excess_driver"].iloc[0],
            ),
        )
    )
    item_eo = item_meta.merge(item_oh, on="item_id", how="left")
    item_eo["daily_usage"] = item_eo["mean_wk_usage"] / 7.0
    item_eo["days_of_supply"] = np.where(
        item_eo["daily_usage"] > 0.01,
        (item_eo["on_hand_qty"] / item_eo["daily_usage"]).clip(upper=999.0),
        999.0,
    ).round(1)
    # Excess above 120 days of forward supply (or above residual 16-week req for ECO_PhaseOut)
    safe_cap_qty = np.where(
        item_eo["lifecycle_status"] == "ECO_PhaseOut",
        item_eo["fwd_16w_req_qty"],
        item_eo["daily_usage"] * 120.0,
    )
    item_eo["excess_qty"] = np.maximum(0.0, item_eo["on_hand_qty"] - safe_cap_qty).round(1)
    item_eo["excess_value_ntd"] = (item_eo["excess_qty"] * item_eo["unit_cost_ntd"]).round(2)
    item_eo["weighted_age_days"] = item_eo["weighted_age_days"].round(1)

    # Root-cause summary table
    root_cause = (
        lots[lots["age_days"] > 90]
        .groupby("excess_driver", as_index=False)
        .agg(
            lot_count=("lot_id", "count"),
            items_affected=("item_id", "nunique"),
            aged_over_90d_value_ntd=("inventory_value_ntd", "sum"),
            slob_over_180d_value_ntd=("inventory_value_ntd", lambda s: float(s[lots.loc[s.index, "age_days"] > 180].sum())),
            eo_reserve_ntd=("eo_reserve_ntd", "sum"),
        )
        .sort_values("slob_over_180d_value_ntd", ascending=False)
        .reset_index(drop=True)
    )
    tot_slob = max(float(root_cause["slob_over_180d_value_ntd"].sum()), 1.0)
    root_cause["slob_share_pct"] = (root_cause["slob_over_180d_value_ntd"] / tot_slob * 100.0).round(2)

    # Aging summary
    bucket_order = ["0-90d (Fresh)", "91-180d (Watch)", "181-365d (Slow-Moving)", ">365d (Obsolete Risk)"]
    aging_summary = (
        lots.groupby("aging_bucket", as_index=False)
        .agg(
            lot_count=("lot_id", "count"),
            inventory_value_ntd=("inventory_value_ntd", "sum"),
            eo_reserve_ntd=("eo_reserve_ntd", "sum"),
        )
    )
    aging_summary["order"] = aging_summary["aging_bucket"].map({b: i for i, b in enumerate(bucket_order)})
    aging_summary = aging_summary.sort_values("order").drop(columns="order").reset_index(drop=True)
    tot_inv = max(float(lots["inventory_value_ntd"].sum()), 1.0)
    aging_summary["value_share_pct"] = (aging_summary["inventory_value_ntd"] / tot_inv * 100.0).round(2)

    # Recovery levers quantification
    # 1. Cancel stale ECO open POs (avoided future E&O)
    eco_ids = set(rms.loc[rms["lifecycle_status"] == "ECO_PhaseOut", "item_id"])
    avoided_eco_po_ntd = float(
        erp.purchase_orders[
            (erp.purchase_orders["status"] == "Open") & (erp.purchase_orders["item_id"].isin(eco_ids))
        ]["po_value_ntd"].sum()
    )
    # 2. Cross-BOM substitution for RM-ECO-003 -> RM-IC-011 (100% of RM-ECO-003 on-hand can substitute into active usage)
    sub_value_ntd = float(lots.loc[lots["item_id"] == "RM-ECO-003", "inventory_value_ntd"].sum())
    # 3. 50% MOQ reduction on MOQ-overbuy lots reduces steady-state MOQ overhang by ~45%
    moq_overbuy_ntd = float(lots.loc[lots["excess_driver"] == "MOQ_Overbuy", "inventory_value_ntd"].sum())
    moq_recovery_ntd = round(moq_overbuy_ntd * 0.45, 2)

    kpis = {
        "total_inventory_value_ntd": round(tot_inv, 2),
        "slob_180d_value_ntd": round(float(lots.loc[lots["age_days"] > 180, "inventory_value_ntd"].sum()), 2),
        "slob_180d_share_pct": round(float(lots.loc[lots["age_days"] > 180, "inventory_value_ntd"].sum() / tot_inv * 100.0), 2),
        "obsolete_365d_value_ntd": round(float(lots.loc[lots["age_days"] > 365, "inventory_value_ntd"].sum()), 2),
        "eo_reserve_ntd": round(float(lots["eo_reserve_ntd"].sum()), 2),
        "excess_over_120_dos_ntd": round(float(item_eo["excess_value_ntd"].sum()), 2),
        "avoided_eco_po_ntd": round(avoided_eco_po_ntd, 2),
        "cross_bom_sub_recovery_ntd": round(sub_value_ntd, 2),
        "moq_renegotiation_recovery_ntd": moq_recovery_ntd,
    }
    return item_eo.sort_values("slob_180d_value_ntd", ascending=False).reset_index(drop=True), aging_summary, root_cause, kpis
