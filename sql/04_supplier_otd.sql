-- 04_supplier_otd.sql
-- Empirical Supplier OTD, Lead-Time Drift, P90 Delay, and Quality PPM Scorecard.

CREATE OR REPLACE VIEW vw_supplier_scorecard AS
WITH gr_joined AS (
    SELECT
        gr.*,
        po.po_value_ntd
    FROM erp_goods_receipts gr
    LEFT JOIN erp_purchase_orders po ON po.po_id = gr.po_id
),
agg AS (
    SELECT
        supplier_id,
        COUNT(*) AS closed_pos,
        ROUND(SUM(po_value_ntd), 2) AS total_spend_ntd,
        ROUND(AVG(on_time_flag) * 100.0, 2) AS otd_rate_pct,
        ROUND(AVG(delay_days), 2) AS mean_delay_days,
        ROUND(QUANTILE_CONT(delay_days, 0.90), 1) AS p90_delay_days,
        ROUND(AVG(actual_lt_weeks), 2) AS mean_actual_lt_wk,
        ROUND(COALESCE(STDDEV_SAMP(actual_lt_weeks), 0.0), 2) AS std_actual_lt_wk,
        SUM(received_qty) AS total_received_qty,
        SUM(rejected_qty) AS total_rejected_qty,
        ROUND(SUM(rejected_qty) * 1000000.0 / GREATEST(SUM(received_qty), 1), 1) AS observed_defect_ppm
    FROM gr_joined
    GROUP BY supplier_id
)
SELECT
    s.supplier_id,
    s.supplier_name,
    s.region,
    s.commodity_focus,
    s.tier,
    s.promised_lt_weeks,
    a.closed_pos,
    a.total_spend_ntd,
    a.otd_rate_pct,
    a.mean_delay_days,
    a.p90_delay_days,
    a.mean_actual_lt_wk,
    ROUND(a.mean_actual_lt_wk - s.promised_lt_weeks, 2) AS lt_drift_wk,
    a.std_actual_lt_wk,
    a.observed_defect_ppm,
    CASE
        WHEN a.otd_rate_pct < 65.0 OR (a.mean_actual_lt_wk - s.promised_lt_weeks) >= 1.8 THEN 'Critical'
        WHEN a.otd_rate_pct < 82.0 OR (a.mean_actual_lt_wk - s.promised_lt_weeks) >= 0.8 THEN 'Watch'
        ELSE 'Reliable'
    END AS risk_tier
FROM erp_suppliers s
LEFT JOIN agg a ON a.supplier_id = s.supplier_id
ORDER BY a.otd_rate_pct ASC, a.total_spend_ntd DESC;
