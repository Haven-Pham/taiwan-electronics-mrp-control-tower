"""Generate all 7 publication-grade figures (300 DPI) directly from reports/tables and summary_kpis.json."""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables"
FIGURES = ROOT / "reports" / "figures"
KPIS_PATH = ROOT / "data" / "processed" / "summary_kpis.json"

# Consistent portfolio visual theme
NAVY = "#1D4E89"
BLUE = "#2B7BBA"
TEAL = "#0F766E"
AMBER = "#D97706"
RED = "#C0392B"
SLATE = "#64748B"
LIGHT_BG = "#F8FAFC"
GRID = "#E2E8F0"


def _style():
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CBD5E1",
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linestyle": "-",
            "grid.linewidth": 0.7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.family": ["DejaVu Sans", "Segoe UI", "Arial", "sans-serif"],
            "font.size": 10,
            "axes.titlesize": 11.5,
            "axes.titleweight": "bold",
            "axes.labelsize": 10,
            "legend.frameon": True,
            "legend.facecolor": "white",
            "legend.edgecolor": "#E2E8F0",
        }
    )


def fig_01_moea_cycle(kpis: dict) -> Path:
    df = pd.read_csv(TABLES / "01_moea_monthly_panel.csv", parse_dates=["month"])
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11.5, 7.2), sharex=True, gridspec_kw={"height_ratios": [1.05, 1.0]})

    # Regime shading
    for ax in (ax1, ax2):
        ax.axvspan(pd.Timestamp("2021-01-01"), pd.Timestamp("2022-12-31"), color="#EFF6FF", alpha=0.8, zorder=0)
        ax.axvspan(pd.Timestamp("2023-01-01"), pd.Timestamp("2023-12-31"), color="#FEF2F2", alpha=0.85, zorder=0)
        ax.axvspan(pd.Timestamp("2024-01-01"), pd.Timestamp("2026-10-31"), color="#ECFDF5", alpha=0.65, zorder=0)

    ax1.plot(df["month"], df["eo_elec_usd_m"] / 1000.0, color=NAVY, lw=2.3, label="Electronic Products Orders (US$B)")
    ax1.plot(df["month"], df["eo_ict_usd_m"] / 1000.0, color=TEAL, lw=2.0, ls="--", label="ICT Products Orders (US$B)")
    ax1.set_ylabel("Monthly Export Orders (US$ Billion)")
    ax1.set_title("Taiwan Real Electronics Cycle (MOEA 2019–Oct 2026): Export Orders vs. Industry Inventory Ratio")
    ax1.legend(loc="upper left")
    ax1.text(pd.Timestamp("2021-09-01"), 50, "2021–22\nBuild-up", fontsize=9, color=NAVY, ha="center", weight="bold")
    ax1.text(pd.Timestamp("2023-07-01"), 50, "2023\nDestocking", fontsize=9, color=RED, ha="center", weight="bold")
    ax1.text(pd.Timestamp("2025-05-01"), 50, "2024–26\nAI & Electronics Surge", fontsize=9, color=TEAL, ha="center", weight="bold")

    latest_eo = df.dropna(subset=["eo_elec_usd_m"]).iloc[-1]
    ax1.annotate(
        f"Oct 2026 record:\nElec US${latest_eo['eo_elec_usd_m']/1000:.1f}B",
        xy=(latest_eo["month"], latest_eo["eo_elec_usd_m"] / 1000.0),
        xytext=(pd.Timestamp("2025-04-01"), 38.5),
        arrowprops={"arrowstyle": "->", "color": NAVY, "lw": 1.2},
        fontsize=8.8,
        weight="bold",
        color=NAVY,
        bbox={"boxstyle": "round,pad=0.3", "fc": "white", "ec": NAVY, "alpha": 0.92},
    )

    inv_df = df.dropna(subset=["inv_ratio_26", "inv_ratio_27"])
    ax2.plot(inv_df["month"], inv_df["inv_ratio_26"], color=RED, lw=2.2, label="Ind. 26: Electronic Components Inv. Ratio (%)")
    ax2.plot(inv_df["month"], inv_df["inv_ratio_27"], color=AMBER, lw=2.2, label="Ind. 27: Computers, Electronics & Optical (%)")
    ax2.plot(inv_df["month"], inv_df["inv_ratio_c"], color=SLATE, lw=1.4, ls=":", label="Total Manufacturing (C)")
    ax2.set_ylabel("MOEA Inventory Ratio (%)")
    ax2.set_xlabel("Month (Official MOEA Department of Statistics)")
    ax2.legend(loc="lower left", ncol=2)

    # Annotate 2023 peak and Sep 2026 Industry 27 watch signal
    peak26 = inv_df.loc[inv_df["inv_ratio_26"].idxmax()]
    ax2.annotate(
        f"2023 E&O Peak\nInd. 26: {peak26['inv_ratio_26']:.1f}%",
        xy=(peak26["month"], peak26["inv_ratio_26"]),
        xytext=(pd.Timestamp("2021-10-01"), 96),
        arrowprops={"arrowstyle": "->", "color": RED, "lw": 1.1},
        fontsize=8.5,
        color=RED,
        weight="bold",
    )
    last_inv = inv_df.iloc[-1]
    moea = kpis["moea"]
    ax2.annotate(
        f"Sep 2026 Watch Signal:\nInd. 27 Inv. {moea['inv_ratio_27_prev_month_pct']:.1f}%→{moea['inv_ratio_27_latest_month_pct']:.1f}%\n(Prod {(moea['prod_27_latest_month'] / moea['prod_27_prev_month'] - 1) * 100:+.1f}% MoM)",
        xy=(last_inv["month"], last_inv["inv_ratio_27"]),
        xytext=(pd.Timestamp("2024-09-01"), 100),
        arrowprops={"arrowstyle": "->", "color": AMBER, "lw": 1.2},
        fontsize=8.3,
        color="#92400E",
        weight="bold",
        bbox={"boxstyle": "round,pad=0.3", "fc": "#FFFBEB", "ec": AMBER, "alpha": 0.95},
    )

    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    fig.tight_layout()
    out = FIGURES / "01_moea_electronics_cycle.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_02_mrp_actions_moq(kpis: dict) -> Path:
    actions = pd.read_csv(TABLES / "06_po_action_messages.csv")
    item_sum = pd.read_csv(TABLES / "05_mrp_item_summary.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.0, 4.9))

    # Left: Action queue count & NT$M value
    order = ["PAST_DUE_NEW_PO", "PULL_IN_EXPEDITE", "NEW_PO_RELEASE", "PUSH_OUT", "CANCEL_PO"]
    labels = ["Past-Due New PO\n(Inside LT)", "Pull-In / Expedite\nOpen PO", "Release New PO\n(W1–W4 Fence)", "Push-Out Open PO\n(Save Cash)", "Cancel Stale\nECO PO"]
    colors = [RED, AMBER, BLUE, TEAL, SLATE]
    agg = actions.groupby("action_type").agg(cnt=("po_id", "count"), val=("value_ntd", "sum")).reindex(order).fillna(0)

    y = np.arange(len(order))
    bars = ax1.barh(y, agg["cnt"], color=colors, height=0.62)
    ax1.set_yticks(y)
    ax1.set_yticklabels(labels)
    ax1.invert_yaxis()
    ax1.set_xlabel("Number of Action Messages")
    ax1.set_title(f"16-Week MRP Action Queue ({int(agg['cnt'].sum())} Messages)")
    for b, val in zip(bars, agg["val"]):
        w = b.get_width()
        ax1.text(w + 0.8, b.get_y() + b.get_height() / 2, f"{int(w)}  (NT${val/1e6:.2f}M)", va="center", fontsize=8.8, weight="bold")
    ax1.set_xlim(0, agg["cnt"].max() * 1.42)

    # Right: Planned spend decomposition (Net req spend vs MOQ excess) by commodity
    comm = (
        item_sum[item_sum["planned_spend_ntd"] > 0]
        .groupby("commodity", as_index=False)
        .agg(planned=("planned_spend_ntd", "sum"), moq_exc=("moq_excess_value_ntd", "sum"))
    )
    comm["net_spend"] = comm["planned"] - comm["moq_exc"]
    comm = comm.sort_values("planned", ascending=False)
    x = np.arange(len(comm))
    ax2.bar(x, comm["net_spend"] / 1e6, color=NAVY, width=0.58, label="Net Requirement Spend")
    ax2.bar(x, comm["moq_exc"] / 1e6, bottom=comm["net_spend"] / 1e6, color=AMBER, width=0.58, label="MOQ / Lot-Multiple Excess")
    ax2.set_xticks(x)
    ax2.set_xticklabels(comm["commodity"])
    ax2.set_ylabel("16-Week Planned Spend (NT$ Million)")
    ax2.set_title(f"MOQ Rounding Drives {kpis['mrp']['moq_excess_share_pct']:.1f}% of Planned Spend")
    ax2.legend(loc="upper right")
    for idx, row in enumerate(comm.itertuples(index=False)):
        pct = row.moq_exc / max(row.planned, 1.0) * 100.0
        ax2.text(idx, row.planned / 1e6 + 0.35, f"{pct:.0f}%\nMOQ", ha="center", va="bottom", fontsize=8.3, color="#92400E", weight="bold")
    ax2.set_ylim(0, comm["planned"].max() / 1e6 * 1.24)

    fig.tight_layout()
    out = FIGURES / "02_mrp_action_queue_and_moq.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_03_ctb_gating_pareto(kpis: dict) -> Path:
    gating = pd.read_csv(TABLES / "12_ctb_gating_parts_toc.csv")
    gating = gating[gating["primary_gating_wos"] > 0].copy()
    comp = pd.read_csv(TABLES / "10_ctb_policy_comparison.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), gridspec_kw={"width_ratios": [1.15, 1.0]})

    # Left: Top 4 Primary Gating ICs Pareto
    x = np.arange(len(gating))
    bars = ax1.bar(x, gating["primary_blocked_revenue_ntd"] / 1e6, color=RED, alpha=0.88, width=0.55, label="Primary Blocked Revenue (NT$M)")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{r.rm_item_id}\n({r.supplier_id})" for r in gating.itertuples()], fontsize=8.8)
    ax1.set_ylabel("Blocked Work-Order Revenue (NT$ Million)")
    ax1.set_title("Only 4 Gating ICs Account for 100% of Primary Blocked Revenue")

    ax1b = ax1.twinx()
    ax1b.spines["top"].set_visible(False)
    ax1b.plot(x, gating["cum_primary_rev_share_pct"], color=NAVY, marker="o", lw=2.2, label="Cumulative Share (%)")
    ax1b.set_ylabel("Cumulative Share (%)", color=NAVY)
    ax1b.set_ylim(0, 112)
    ax1b.grid(False)

    for b, row in zip(bars, gating.itertuples()):
        h = b.get_height()
        ax1.text(
            b.get_x() + b.get_width() / 2,
            h + 1.0,
            f"NT${h:.1f}M\n({row.revenue_per_ntd_expedite:.1f}× ROI)",
            ha="center",
            va="bottom",
            fontsize=8.3,
            weight="bold",
            color="#7F1D1D",
        )
    ax1.set_ylim(0, gating["primary_blocked_revenue_ntd"].max() / 1e6 * 1.28)

    # Right: 3-policy CTB comparison (Total Revenue CTB % & Tier-1 CTB %)
    p_labels = ["FIFO\n(ERP Default)", "Tier-1 Priority\n(Sales Rule)", "TOC Throughput\n(Rev / Gating IC)"]
    px = np.arange(len(comp))
    w = 0.34
    b1 = ax2.bar(px - w / 2, comp["revenue_ctb_rate_pct"], width=w, color=NAVY, label="Total Revenue CTB (%)")
    b2 = ax2.bar(px + w / 2, comp["tier1_revenue_ctb_pct"], width=w, color=TEAL, label="Tier-1 Customer CTB (%)")
    ax2.set_xticks(px)
    ax2.set_xticklabels(p_labels)
    ax2.set_ylabel("Clear-to-Build Rate (%)")
    ax2.set_ylim(38, 59)
    ax2.set_title(f"Allocation Only (Zero Spend): TOC Unlocks +NT${kpis['ctb_toc_revenue_lift_ntd']/1e6:.2f}M")
    ax2.legend(loc="upper left")
    for bars_grp in (b1, b2):
        for b in bars_grp:
            h = b.get_height()
            ax2.text(b.get_x() + b.get_width() / 2, h + 0.35, f"{h:.1f}%", ha="center", va="bottom", fontsize=8.4, weight="bold")

    fig.tight_layout()
    out = FIGURES / "03_ctb_gating_pareto.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_04_supplier_ss(kpis: dict) -> Path:
    sup = pd.read_csv(TABLES / "13_supplier_scorecard.csv")
    ss = pd.read_csv(TABLES / "14_safety_stock_decomposition.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 5.0))

    tier_colors = {"Critical": RED, "Watch": AMBER, "Reliable": TEAL}
    for tier in ("Critical", "Watch", "Reliable"):
        sub = sup[sup["risk_tier"] == tier]
        sizes = np.clip(sub["total_spend_ntd"] / 1e6 * 2.2, 45, 360)
        ax1.scatter(sub["lt_drift_wk"], sub["otd_rate_pct"], s=sizes, c=tier_colors[tier], alpha=0.82, edgecolors="white", lw=0.8, label=f"{tier} ({len(sub)})")

    ax1.axhline(82, color=SLATE, ls="--", lw=1.0, alpha=0.7)
    ax1.axvline(0.8, color=SLATE, ls="--", lw=1.0, alpha=0.7)
    offsets = {
        "SUP-JP-01": (-0.18, 4.5),
        "SUP-KR-01": (-0.06, 6.2),
        "SUP-EU-01": (0.14, 6.2),
        "SUP-US-02": (-0.14, -7.2),
        "SUP-US-01": (-0.02, 6.2),
    }
    for r in sup[sup["risk_tier"] == "Critical"].itertuples():
        dx, dy = offsets.get(r.supplier_id, (0.0, 5.5))
        ax1.annotate(
            f"{r.supplier_id}\n({r.region})",
            xy=(r.lt_drift_wk, r.otd_rate_pct),
            xytext=(r.lt_drift_wk + dx, r.otd_rate_pct + dy),
            arrowprops={"arrowstyle": "-", "color": "#991B1B", "lw": 0.7, "alpha": 0.7},
            fontsize=7.7,
            weight="bold",
            color="#7F1D1D",
            ha="center",
        )
    ax1.set_xlabel("Empirical Lead-Time Drift vs. Promised (Weeks)")
    ax1.set_ylabel("Empirical On-Time Delivery (%)")
    ax1.set_title(f"18-Supplier OTD vs. Lead-Time Drift (Overall OTD: {kpis['supplier_and_ss']['overall_otd_pct']:.1f}%)")
    ax1.legend(loc="lower left", title="Risk Tier (size = 3yr spend)")
    ax1.set_ylim(25, 102)

    # Right: Safety stock decomposition by commodity
    c_ss = (
        ss.groupby("commodity", as_index=False)
        .agg(dem=("ss_demand_only_ntd", "sum"), pen=("ss_supplier_penalty_ntd", "sum"), full=("ss_full_empirical_ntd", "sum"))
        .sort_values("full", ascending=False)
    )
    x = np.arange(len(c_ss))
    ax2.bar(x, c_ss["dem"] / 1e6, color=BLUE, width=0.58, label="Demand Volatility Buffer")
    ax2.bar(x, c_ss["pen"] / 1e6, bottom=c_ss["dem"] / 1e6, color=RED, alpha=0.88, width=0.58, label="Supplier LT Unreliability Penalty")
    ax2.set_xticks(x)
    ax2.set_xticklabels(c_ss["commodity"])
    ax2.set_ylabel("95%-Service Safety Stock (NT$ Million)")
    ax2.set_title(f"Supplier Unreliability Drives {kpis['supplier_and_ss']['ss_supplier_penalty_share_pct']:.1f}% of Safety Stock Cost")
    ax2.legend(loc="upper right")
    for idx, r in enumerate(c_ss.itertuples()):
        pen_pct = r.pen / max(r.full, 1.0) * 100.0
        ax2.text(idx, r.full / 1e6 + 0.18, f"NT${r.full/1e6:.2f}M\n({pen_pct:.0f}% sup.)", ha="center", va="bottom", fontsize=8.1, weight="bold")
    ax2.set_ylim(0, c_ss["full"].max() / 1e6 * 1.24)

    fig.tight_layout()
    out = FIGURES / "04_supplier_otd_and_ss_penalty.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_05_eo_aging(kpis: dict) -> Path:
    aging = pd.read_csv(TABLES / "16_eo_aging_summary.csv")
    rc = pd.read_csv(TABLES / "17_eo_root_cause.csv")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9))

    # Left: Inventory Aging & Reserve
    x = np.arange(len(aging))
    w = 0.36
    b1 = ax1.bar(x - w / 2, aging["inventory_value_ntd"] / 1e6, width=w, color=NAVY, label="On-Hand Value (NT$M)")
    b2 = ax1.bar(x + w / 2, aging["eo_reserve_ntd"] / 1e6, width=w, color=RED, alpha=0.88, label="E&O Reserve (NT$M)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(["0–90d\nFresh", "91–180d\nWatch", "181–365d\nSlow-Moving", ">365d\nObsolete Risk"])
    ax1.set_ylabel("Inventory & Reserve Value (NT$ Million)")
    ax1.set_title(f"E&O Aging: {kpis['eo']['slob_180d_share_pct']:.1f}% (>180d) Needs NT${kpis['eo']['eo_reserve_ntd']/1e6:.2f}M Reserve")
    ax1.legend(loc="upper right")
    for b in b1:
        h = b.get_height()
        ax1.text(b.get_x() + b.get_width() / 2, h + 0.35, f"{h:.2f}M", ha="center", va="bottom", fontsize=8.2, weight="bold")
    for b in b2:
        h = b.get_height()
        if h > 0.05:
            ax1.text(b.get_x() + b.get_width() / 2, h + 0.35, f"{h:.2f}M", ha="center", va="bottom", fontsize=8.0, color=RED, weight="bold")
    ax1.set_ylim(0, aging["inventory_value_ntd"].max() / 1e6 * 1.2)

    # Right: Root cause breakdown + recovery levers inset
    rc_labels = {
        "Cycle_2023_Overhang": "2023 Cycle\nOverhang",
        "ECO_PhaseOut": "ECO Gen-2\nPhase-Out",
        "MOQ_Overbuy": "High-MOQ\nOverbuying",
    }
    y = np.arange(len(rc))
    bars = ax2.barh(y, rc["slob_over_180d_value_ntd"] / 1e6, color=[RED, AMBER, BLUE], height=0.52)
    ax2.set_yticks(y)
    ax2.set_yticklabels([rc_labels.get(d, d) for d in rc["excess_driver"]])
    ax2.invert_yaxis()
    ax2.set_xlabel("SLOB (>180d) Inventory Value (NT$ Million)")
    ax2.set_title("SLOB Root Causes & Immediate Recovery Levers")
    for b, r in zip(bars, rc.itertuples()):
        w_val = b.get_width()
        ax2.text(w_val + 0.2, b.get_y() + b.get_height() / 2, f"NT${w_val:.2f}M ({r.slob_share_pct:.1f}%)", va="center", fontsize=8.8, weight="bold")
    ax2.set_xlim(0, rc["slob_over_180d_value_ntd"].max() / 1e6 * 1.48)

    eo = kpis["eo"]
    levers_txt = (
        "Immediate Cash & E&O Recovery Levers:\n"
        f"• Cancel 2 stale ECO POs: NT${eo['avoided_eco_po_ntd']/1e3:.0f}K avoided\n"
        f"• Cross-BOM sub (RM-ECO-003→IC-011): NT${eo['cross_bom_sub_recovery_ntd']/1e3:.0f}K\n"
        f"• 50% MOQ cut on high-MOQ passives: NT${eo['moq_renegotiation_recovery_ntd']/1e3:.0f}K"
    )
    ax2.text(
        0.97,
        0.08,
        levers_txt,
        transform=ax2.transAxes,
        ha="right",
        va="bottom",
        fontsize=8.2,
        bbox={"boxstyle": "round,pad=0.45", "fc": "#F0FDF4", "ec": TEAL, "alpha": 0.95},
    )

    fig.tight_layout()
    out = FIGURES / "05_eo_aging_and_root_cause.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_06_policy_frontier(kpis: dict) -> Path:
    pol = pd.read_csv(TABLES / "18_policy_simulation_summary.csv")
    wk = pd.read_csv(TABLES / "19_policy_simulation_weekly.csv", parse_dates=["week_start"])
    rob = pd.read_csv(TABLES / "22_seed_robustness_p3_vs_p4.csv")
    rob_base = rob[rob["scenario"] == "Baseline_MOEA_Cycle"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.4, 5.0), gridspec_kw={"width_ratios": [1.0, 1.25]})

    # Left: Fill rate vs DIO frontier (seed 2026 + 20-seed mean/CI whiskers for P3 & P4)
    short = {
        "P1_Static_Textbook_MRP": ("P1: Static MRP", SLATE),
        "P2_Empirical_LT_SafetyStock": ("P2: Empirical LT SS", BLUE),
        "P3_Dynamic_MRP_TOC_CTB": ("P3: Dynamic + TOC", NAVY),
        "P4_Supplier_LT_MOQ_Program": ("P4: LT & MOQ Prog.", TEAL),
    }
    label_pos = {
        "P1_Static_Textbook_MRP": (0.12, 0.35),
        "P2_Empirical_LT_SafetyStock": (0.12, -0.55),
        "P3_Dynamic_MRP_TOC_CTB": (0.18, 0.22),
        "P4_Supplier_LT_MOQ_Program": (-0.95, 0.35),
    }
    for r in pol.itertuples():
        lbl, col = short[r.policy]
        ax1.scatter(r.dio_days, r.revenue_fill_rate_pct, s=130, color=col, edgecolors="white", lw=1.2, zorder=4, label=f"{lbl} (seed 2026)")
        dx, dy = label_pos[r.policy]
        ax1.annotate(f"{lbl}\n{r.revenue_fill_rate_pct:.1f}% | {r.dio_days:.1f}d", xy=(r.dio_days, r.revenue_fill_rate_pct), xytext=(r.dio_days + dx, r.revenue_fill_rate_pct + dy), fontsize=8.0, weight="bold", color=col)

    # Overlay 20-seed paired CRN mean for P3 and P4, plus annotated 95% CI delta
    rb = rob_base.iloc[0]
    p3_m_fill, p3_m_dio = float(rb["p3_fill_mean_pct"]), float(rb["p3_dio_mean"])
    p4_m_fill, p4_m_dio = float(rb["p4_fill_mean_pct"]), float(rb["p4_dio_mean"])
    ax1.scatter(p3_m_dio, p3_m_fill, s=110, marker="D", color=NAVY, edgecolors="white", lw=1.0, zorder=5, label="P3 20-seed mean")
    ax1.scatter(p4_m_dio, p4_m_fill, s=110, marker="D", color=TEAL, edgecolors="white", lw=1.0, zorder=5, label="P4 20-seed mean")
    ax1.annotate(
        "",
        xy=(p4_m_dio, p4_m_fill),
        xytext=(p3_m_dio, p3_m_fill),
        arrowprops={"arrowstyle": "->", "color": "#0F766E", "lw": 1.6, "ls": "--"},
        zorder=4,
    )
    ax1.text(
        0.03,
        0.04,
        f"20-seed paired P4 − P3 (95% CI):\n"
        f"• DIO: {rb['p4_minus_p3_dio_mean']:+.2f}d [{rb['p4_minus_p3_dio_ci95_low']:+.2f}, {rb['p4_minus_p3_dio_ci95_high']:+.2f}]\n"
        f"• Fill: {rb['p4_minus_p3_fill_pp_mean']:+.2f}pp [{rb['p4_minus_p3_fill_pp_ci95_low']:+.2f}, {rb['p4_minus_p3_fill_pp_ci95_high']:+.2f}]",
        transform=ax1.transAxes,
        fontsize=7.9,
        va="bottom",
        ha="left",
        bbox={"boxstyle": "round,pad=0.35", "fc": "#F0FDF4", "ec": TEAL, "alpha": 0.94},
    )

    ax1.set_xlabel("Average Inventory (DIO Days — Lower Is Leaner)")
    ax1.set_ylabel("3-Year Revenue Fill Rate (%)")
    ax1.set_title("Service vs. Working-Capital Frontier (P3 = Max Fill, P4 = Lean DIO)")
    ax1.set_xlim(30.8, 37.2)
    ax1.set_ylim(91.5, 99.6)
    ax1.legend(loc="lower right", fontsize=7.6)

    # Right: 156-week 4-week rolling fill rate trajectory
    for p_name, col, lbl, lw in [
        ("P1_Static_Textbook_MRP", RED, "P1: Static Textbook MRP", 1.7),
        ("P3_Dynamic_MRP_TOC_CTB", NAVY, "P3: Dynamic MRP + TOC CTB", 2.1),
        ("P4_Supplier_LT_MOQ_Program", TEAL, "P4: Supplier LT + MOQ Program", 1.8),
    ]:
        sub = wk[wk["policy"] == p_name].sort_values("week_start")
        roll = sub["revenue_fill_rate_pct"].rolling(4, min_periods=1).mean()
        ax2.plot(sub["week_start"], roll, color=col, lw=lw, label=lbl, alpha=0.92)
    ax2.set_ylabel("4-Week Rolling Revenue Fill Rate (%)")
    ax2.set_xlabel("Simulation Week (Anchored to MOEA 2023–2026 Cycle)")
    ax2.set_title("Weekly Fill Rate Through Downturn → 2025–26 Surge (Seed 2026)")
    ax2.set_ylim(68, 102)
    ax2.legend(loc="lower left", fontsize=8.5)
    ax2.xaxis.set_major_locator(mdates.MonthLocator(bymonth=[1, 7]))
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))

    fig.tight_layout()
    out = FIGURES / "06_policy_simulation_tradeoff.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def fig_07_stress_resilience(kpis: dict) -> Path:
    stress = pd.read_csv(TABLES / "20_stress_test_scenarios.csv")
    rob = kpis["seed_robustness_p3_vs_p4"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9))
    scenarios = ["Baseline_MOEA_Cycle", "Demand_Surge_Plus25pct", "IC_LeadTime_Shock_Plus3w"]
    sc_labels = ["Baseline\nMOEA Cycle", "+25% Demand\nSurge", "+3w IC Lead-Time\nShock (All POs)"]
    x = np.arange(len(scenarios))
    w = 0.25

    for idx, (pol, lbl, col) in enumerate([
        ("P1_Static_Textbook_MRP", "P1: Static MRP", RED),
        ("P3_Dynamic_MRP_TOC_CTB", "P3: Dynamic + TOC", NAVY),
        ("P4_Supplier_LT_MOQ_Program", "P4: LT & MOQ Prog.", TEAL),
    ]):
        vals_fill = [stress[(stress["scenario"] == sc) & (stress["policy"] == pol)]["revenue_fill_rate_pct"].iloc[0] for sc in scenarios]
        vals_dio = [stress[(stress["scenario"] == sc) & (stress["policy"] == pol)]["dio_days"].iloc[0] for sc in scenarios]
        b1 = ax1.bar(x + (idx - 1) * w, vals_fill, width=w, color=col, alpha=0.9, label=lbl)
        b2 = ax2.bar(x + (idx - 1) * w, vals_dio, width=w, color=col, alpha=0.9, label=lbl)
        for b in b1:
            ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.35, f"{b.get_height():.1f}%", ha="center", va="bottom", fontsize=7.9, weight="bold")
        for b in b2:
            ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 0.35, f"{b.get_height():.1f}d", ha="center", va="bottom", fontsize=7.9, weight="bold")

    ax1.set_xticks(x)
    ax1.set_xticklabels(sc_labels)
    ax1.set_ylabel("3-Year Revenue Fill Rate (%)")
    ax1.set_ylim(0, 118)  # bars start at zero so gaps are not visually exaggerated
    ax1.set_title("Stress-Test Revenue Fill Rate (Seed 2026)")
    ax1.legend(loc="upper center", ncol=3, fontsize=8.4)

    ax2.set_xticks(x)
    ax2.set_xticklabels(sc_labels)
    ax2.set_ylabel("Average Inventory (DIO Days)")
    ax2.set_ylim(0, 46)  # bars start at zero
    ax2.set_title("Stress-Test DIO & 20-Seed Paired Robustness (P4 − P3)")
    ax2.legend(loc="upper right", fontsize=8.4)

    note = (
        "20-Seed Paired CRN Mean (P4 − P3):\n"
        f"• Baseline: {rob['Baseline_MOEA_Cycle']['p4_minus_p3_fill_pp_mean']:+.2f} pp fill | {rob['Baseline_MOEA_Cycle']['p4_minus_p3_dio_mean']:+.2f} DIO\n"
        f"• +25% Surge: {rob['Demand_Surge_Plus25pct']['p4_minus_p3_fill_pp_mean']:+.2f} pp fill | {rob['Demand_Surge_Plus25pct']['p4_minus_p3_dio_mean']:+.2f} DIO\n"
        f"• +3w IC Shock: {rob['IC_LeadTime_Shock_Plus3w']['p4_minus_p3_fill_pp_mean']:+.2f} pp fill | {rob['IC_LeadTime_Shock_Plus3w']['p4_minus_p3_dio_mean']:+.2f} DIO"
    )
    ax2.text(
        0.02,
        0.97,
        note,
        transform=ax2.transAxes,
        ha="left",
        va="top",
        fontsize=7.8,
        bbox={"boxstyle": "round,pad=0.38", "fc": "#F8FAFC", "ec": "#94A3B8", "alpha": 0.96},
    )

    fig.tight_layout()
    out = FIGURES / "07_stress_test_resilience.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    return out


def generate_all_figures() -> list[Path]:
    _style()
    FIGURES.mkdir(parents=True, exist_ok=True)
    kpis = json.loads(KPIS_PATH.read_text(encoding="utf-8"))
    paths = [
        fig_01_moea_cycle(kpis),
        fig_02_mrp_actions_moq(kpis),
        fig_03_ctb_gating_pareto(kpis),
        fig_04_supplier_ss(kpis),
        fig_05_eo_aging(kpis),
        fig_06_policy_frontier(kpis),
        fig_07_stress_resilience(kpis),
    ]
    for p in paths:
        print(f"Saved {p.relative_to(ROOT)} ({p.stat().st_size:,} bytes)")
    return paths


if __name__ == "__main__":
    generate_all_figures()
