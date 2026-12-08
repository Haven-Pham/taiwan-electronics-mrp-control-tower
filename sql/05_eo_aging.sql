-- 05_eo_aging.sql
-- Lot-level E&O (呆滯料) aging buckets, reserve valuation (呆滯料提列), and root-cause attribution.
-- Reserve policy: 0% (<=90d), 10% (91-180d), 50% (181-365d), 100% (>365d);
-- ECO phase-out parts: 85% (181-365d), 100% (>365d).

CREATE OR REPLACE VIEW vw_eo_lot_valuation AS
WITH lot_reserve AS (
    SELECT
        lot.lot_id,
        lot.item_id,
        item.item_name,
        item.commodity,
        item.supplier_id,
        item.lifecycle_status,
        lot.warehouse,
        lot.receipt_date,
        lot.age_days,
        lot.qty_on_hand,
        lot.unit_cost_ntd,
        lot.inventory_value_ntd,
        lot.excess_driver,
        CASE
            WHEN lot.age_days <= 90  THEN '0-90d (Fresh)'
            WHEN lot.age_days <= 180 THEN '91-180d (Watch)'
            WHEN lot.age_days <= 365 THEN '181-365d (Slow-Moving)'
            ELSE '>365d (Obsolete Risk)'
        END AS aging_bucket,
        CASE
            WHEN lot.age_days > 365 THEN 1.00
            WHEN lot.age_days > 180 AND item.lifecycle_status = 'ECO_PhaseOut' THEN 0.85
            WHEN lot.age_days > 180 THEN 0.50
            WHEN lot.age_days > 90  THEN 0.10
            ELSE 0.00
        END AS eo_reserve_rate
    FROM erp_inventory_lots AS lot
    JOIN erp_items AS item ON item.item_id = lot.item_id
)
SELECT
    lot_reserve.*,
    ROUND(inventory_value_ntd * eo_reserve_rate, 2) AS eo_reserve_ntd
FROM lot_reserve;

CREATE OR REPLACE VIEW vw_eo_aging_summary AS
SELECT
    aging_bucket,
    CASE aging_bucket
        WHEN '0-90d (Fresh)'          THEN 1
        WHEN '91-180d (Watch)'        THEN 2
        WHEN '181-365d (Slow-Moving)' THEN 3
        ELSE 4
    END                                   AS bucket_order,
    COUNT(*)                              AS lot_count,
    ROUND(SUM(inventory_value_ntd), 2)    AS inventory_value_ntd,
    ROUND(SUM(eo_reserve_ntd), 2)         AS eo_reserve_ntd,
    ROUND(SUM(inventory_value_ntd) * 100.0 / SUM(SUM(inventory_value_ntd)) OVER (), 2) AS value_share_pct
FROM vw_eo_lot_valuation
GROUP BY aging_bucket;

CREATE OR REPLACE VIEW vw_eo_root_cause AS
SELECT
    excess_driver,
    COUNT(*)                                                                  AS lot_count,
    COUNT(DISTINCT item_id)                                                   AS items_affected,
    ROUND(SUM(inventory_value_ntd), 2)                                        AS aged_over_90d_value_ntd,
    ROUND(SUM(CASE WHEN age_days > 180 THEN inventory_value_ntd ELSE 0 END), 2) AS slob_over_180d_value_ntd,
    ROUND(SUM(eo_reserve_ntd), 2)                                             AS eo_reserve_ntd
FROM vw_eo_lot_valuation
WHERE age_days > 90
GROUP BY excess_driver;
