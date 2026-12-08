-- 03_ctb_shortage.sql
-- SQL view quantifying 4-week and 16-week component net coverage and shortage exposure.

CREATE OR REPLACE VIEW vw_component_supply_coverage AS
WITH oh AS (
    SELECT
        item_id,
        SUM(qty_on_hand) AS on_hand_qty,
        ROUND(SUM(inventory_value_ntd), 2) AS on_hand_value_ntd
    FROM erp_inventory_lots
    GROUP BY item_id
),
open_po AS (
    SELECT
        item_id,
        SUM(order_qty) AS open_po_qty,
        SUM(CASE WHEN DATEDIFF('day', DATE '2026-09-28', promised_date) <= 28 THEN order_qty ELSE 0 END) AS open_po_4w_qty,
        ROUND(SUM(po_value_ntd), 2) AS open_po_value_ntd
    FROM erp_purchase_orders
    WHERE status = 'Open'
    GROUP BY item_id
),
req AS (
    SELECT
        rm_item_id AS item_id,
        ROUND(SUM(CASE WHEN req_week <= 4 THEN gross_req_qty ELSE 0 END), 2) AS gross_req_4w,
        ROUND(SUM(gross_req_qty), 2) AS gross_req_16w
    FROM vw_mrp_weekly_gross_req
    GROUP BY rm_item_id
),
shared_fg AS (
    SELECT
        rm_item_id AS item_id,
        COUNT(DISTINCT fg_item_id) AS fg_where_used_count
    FROM vw_bom_exploded
    GROUP BY rm_item_id
)
SELECT
    i.item_id,
    i.item_name,
    i.commodity,
    i.supplier_id,
    i.lifecycle_status,
    i.unit_cost_ntd,
    i.std_lt_weeks,
    COALESCE(sf.fg_where_used_count, 0) AS fg_where_used_count,
    COALESCE(oh.on_hand_qty, 0) AS on_hand_qty,
    COALESCE(op.open_po_4w_qty, 0) AS open_po_4w_qty,
    COALESCE(op.open_po_qty, 0) AS open_po_16w_qty,
    COALESCE(r.gross_req_4w, 0) AS gross_req_4w,
    COALESCE(r.gross_req_16w, 0) AS gross_req_16w,
    ROUND(COALESCE(oh.on_hand_qty, 0) + COALESCE(op.open_po_4w_qty, 0) - COALESCE(r.gross_req_4w, 0), 2) AS net_balance_4w,
    ROUND(COALESCE(oh.on_hand_qty, 0) + COALESCE(op.open_po_qty, 0) - COALESCE(r.gross_req_16w, 0), 2) AS net_balance_16w,
    CASE
        WHEN COALESCE(oh.on_hand_qty, 0) + COALESCE(op.open_po_4w_qty, 0) < COALESCE(r.gross_req_4w, 0) THEN 'Shortage_4W_Critical'
        WHEN COALESCE(oh.on_hand_qty, 0) + COALESCE(op.open_po_qty, 0) < COALESCE(r.gross_req_16w, 0) THEN 'Shortage_16W_Watch'
        ELSE 'Covered'
    END AS coverage_status
FROM erp_items i
LEFT JOIN oh ON oh.item_id = i.item_id
LEFT JOIN open_po op ON op.item_id = i.item_id
LEFT JOIN req r ON r.item_id = i.item_id
LEFT JOIN shared_fg sf ON sf.item_id = i.item_id
WHERE i.item_type = 'RM'
ORDER BY net_balance_4w ASC, gross_req_16w DESC;
