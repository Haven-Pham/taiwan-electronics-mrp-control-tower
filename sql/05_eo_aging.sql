-- 05_eo_aging.sql
-- Lot-level E&O (呆滯料) aging buckets, reserve valuation, and root-cause attribution.

CREATE OR REPLACE VIEW vw_eo_lot_valuation AS
SELECT
    l.lot_id,
    l.item_id,
    i.item_name,
    i.commodity,
    i.supplier_id,
    i.lifecycle_status,
    l.warehouse,
    l.receipt_date,
    l.age_days,
    l.qty_on_hand,
    l.unit_cost_ntd,
    l.inventory_value_ntd,
    l.excess_driver,
    CASE
        WHEN l.age_days <= 90 THEN '0-90d (Fresh)'
        WHEN l.age_days <= 180 THEN '91-180d (Watch)'
        WHEN l.age_days <= 365 THEN '181-365d (Slow-Moving)'
        ELSE '>365d (Obsolete Risk)'
    END AS aging_bucket,
    CASE
        WHEN i.lifecycle_status = 'ECO_PhaseOut' AND l.age_days > 365 THEN 1.00
        WHEN i.lifecycle_status = 'ECO_PhaseOut' AND l.age_days > 180 THEN 0.85
        WHEN l.age_days > 365 THEN 1.00
        WHEN l.age_days > 180 THEN 0.50
        WHEN l.age_days > 90 THEN 0.10
        ELSE 0.00
    END AS eo_reserve_rate,
    ROUND(
        l.inventory_value_ntd * CASE
            WHEN i.lifecycle_status = 'ECO_PhaseOut' AND l.age_days > 365 THEN 1.00
            WHEN i.lifecycle_status = 'ECO_PhaseOut' AND l.age_days > 180 THEN 0.85
            WHEN l.age_days > 365 THEN 1.00
            WHEN l.age_days > 180 THEN 0.50
            WHEN l.age_days > 90 THEN 0.10
            ELSE 0.00
        END,
        2
    ) AS eo_reserve_ntd
FROM erp_inventory_lots l
JOIN erp_items i ON i.item_id = l.item_id;

CREATE OR REPLACE VIEW vw_eo_aging_summary AS
SELECT
    aging_bucket,
    COUNT(*) AS lot_count,
    ROUND(SUM(inventory_value_ntd), 2) AS inventory_value_ntd,
    ROUND(SUM(eo_reserve_ntd), 2) AS eo_reserve_ntd,
    ROUND(SUM(inventory_value_ntd) * 100.0 / SUM(SUM(inventory_value_ntd)) OVER (), 2) AS value_share_pct
FROM vw_eo_lot_valuation
GROUP BY aging_bucket
ORDER BY CASE aging_bucket
    WHEN '0-90d (Fresh)' THEN 1
    WHEN '91-180d (Watch)' THEN 2
    WHEN '181-365d (Slow-Moving)' THEN 3
    ELSE 4
END;

CREATE OR REPLACE VIEW vw_eo_root_cause AS
SELECT
    excess_driver,
    COUNT(*) AS lot_count,
    COUNT(DISTINCT item_id) AS items_affected,
    ROUND(SUM(inventory_value_ntd), 2) AS aged_over_90d_value_ntd,
    ROUND(SUM(CASE WHEN age_days > 180 THEN inventory_value_ntd ELSE 0 END), 2) AS slob_over_180d_value_ntd,
    ROUND(SUM(eo_reserve_ntd), 2) AS eo_reserve_ntd
FROM vw_eo_lot_valuation
WHERE age_days > 90
GROUP BY excess_driver
ORDER BY slob_over_180d_value_ntd DESC;
