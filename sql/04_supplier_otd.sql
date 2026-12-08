-- 04_supplier_otd.sql
-- Empirical Supplier OTD, Lead-Time Drift, P90 Delay, and Quality PPM Scorecard.

CREATE OR REPLACE VIEW vw_supplier_scorecard AS
WITH receipts AS (
    SELECT
        gr.supplier_id,
        gr.on_time_flag,
        gr.delay_days,
        gr.actual_lt_weeks,
        gr.received_qty,
        gr.rejected_qty,
        po.po_value_ntd
    FROM erp_goods_receipts AS gr
    LEFT JOIN erp_purchase_orders AS po ON po.po_id = gr.po_id
),
supplier_stats AS (
    SELECT
        supplier_id,
        COUNT(*)                                                   AS closed_pos,
        ROUND(SUM(po_value_ntd), 2)                                AS total_spend_ntd,
        ROUND(AVG(on_time_flag) * 100.0, 2)                        AS otd_rate_pct,
        ROUND(AVG(delay_days), 2)                                  AS mean_delay_days,
        ROUND(QUANTILE_CONT(delay_days, 0.90), 1)                  AS p90_delay_days,
        ROUND(AVG(actual_lt_weeks), 2)                             AS mean_actual_lt_wk,
        ROUND(COALESCE(STDDEV_SAMP(actual_lt_weeks), 0.0), 2)      AS std_actual_lt_wk,
        SUM(received_qty)                                          AS total_received_qty,
        SUM(rejected_qty)                                          AS total_rejected_qty,
        ROUND(SUM(rejected_qty) * 1000000.0 / GREATEST(SUM(received_qty), 1), 1) AS observed_defect_ppm
    FROM receipts
    GROUP BY supplier_id
)
SELECT
    sup.supplier_id,
    sup.supplier_name,
    sup.region,
    sup.commodity_focus,
    sup.tier,
    sup.promised_lt_weeks,
    stats.closed_pos,
    stats.total_spend_ntd,
    stats.otd_rate_pct,
    stats.mean_delay_days,
    stats.p90_delay_days,
    stats.mean_actual_lt_wk,
    ROUND(stats.mean_actual_lt_wk - sup.promised_lt_weeks, 2) AS lt_drift_wk,
    stats.std_actual_lt_wk,
    stats.observed_defect_ppm,
    CASE
        WHEN stats.otd_rate_pct < 65.0 OR stats.mean_actual_lt_wk - sup.promised_lt_weeks >= 1.8 THEN 'Critical'
        WHEN stats.otd_rate_pct < 82.0 OR stats.mean_actual_lt_wk - sup.promised_lt_weeks >= 0.8 THEN 'Watch'
        ELSE 'Reliable'
    END AS risk_tier
FROM erp_suppliers AS sup
LEFT JOIN supplier_stats AS stats ON stats.supplier_id = sup.supplier_id;
