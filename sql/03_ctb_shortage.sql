-- 03_ctb_shortage.sql
-- Component net coverage over the 4-week frozen fence and the 16-week MRP horizon.
-- Open-PO due weeks use the same rule as Python: week = max(1, ceil(days_to_promise / 7)).

CREATE OR REPLACE VIEW vw_component_supply_coverage AS
WITH params AS (
    SELECT as_of_date, horizon_weeks FROM erp_run_params
),
on_hand AS (
    SELECT
        item_id,
        SUM(qty_on_hand)                  AS on_hand_qty,
        ROUND(SUM(inventory_value_ntd), 2) AS on_hand_value_ntd
    FROM erp_inventory_lots
    GROUP BY item_id
),
open_po_weeks AS (
    SELECT
        po.item_id,
        po.order_qty,
        po.po_value_ntd,
        GREATEST(1, CAST(CEIL(DATEDIFF('day', params.as_of_date, po.promised_date) / 7.0) AS INTEGER)) AS due_week,
        params.horizon_weeks
    FROM erp_purchase_orders AS po
    CROSS JOIN params
    WHERE po.status = 'Open'
),
open_po AS (
    SELECT
        item_id,
        SUM(CASE WHEN due_week <= 4             THEN order_qty ELSE 0 END)    AS open_po_4w_qty,
        SUM(CASE WHEN due_week <= horizon_weeks THEN order_qty ELSE 0 END)    AS open_po_16w_qty,
        ROUND(SUM(po_value_ntd), 2)                                           AS open_po_value_ntd
    FROM open_po_weeks
    GROUP BY item_id
),
gross_req AS (
    SELECT
        rm_item_id AS item_id,
        ROUND(SUM(CASE WHEN req_week <= 4 THEN gross_req_qty ELSE 0 END), 2) AS gross_req_4w,
        ROUND(SUM(gross_req_qty), 2)                                          AS gross_req_16w
    FROM vw_mrp_weekly_gross_req
    GROUP BY rm_item_id
),
where_used AS (
    SELECT
        rm_item_id               AS item_id,
        COUNT(DISTINCT fg_item_id) AS fg_where_used_count
    FROM vw_bom_exploded
    GROUP BY rm_item_id
),
coverage AS (
    SELECT
        item.item_id,
        item.item_name,
        item.commodity,
        item.supplier_id,
        item.lifecycle_status,
        item.unit_cost_ntd,
        item.std_lt_weeks,
        COALESCE(wu.fg_where_used_count, 0) AS fg_where_used_count,
        COALESCE(oh.on_hand_qty, 0)         AS on_hand_qty,
        COALESCE(po.open_po_4w_qty, 0)      AS open_po_4w_qty,
        COALESCE(po.open_po_16w_qty, 0)     AS open_po_16w_qty,
        COALESCE(req.gross_req_4w, 0)       AS gross_req_4w,
        COALESCE(req.gross_req_16w, 0)      AS gross_req_16w
    FROM erp_items AS item
    LEFT JOIN on_hand    AS oh  ON oh.item_id  = item.item_id
    LEFT JOIN open_po    AS po  ON po.item_id  = item.item_id
    LEFT JOIN gross_req  AS req ON req.item_id = item.item_id
    LEFT JOIN where_used AS wu  ON wu.item_id  = item.item_id
    WHERE item.item_type = 'RM'
)
SELECT
    coverage.*,
    ROUND(on_hand_qty + open_po_4w_qty  - gross_req_4w,  2) AS net_balance_4w,
    ROUND(on_hand_qty + open_po_16w_qty - gross_req_16w, 2) AS net_balance_16w,
    CASE
        WHEN on_hand_qty + open_po_4w_qty  < gross_req_4w  THEN 'Shortage_4W_Critical'
        WHEN on_hand_qty + open_po_16w_qty < gross_req_16w THEN 'Shortage_16W_Watch'
        ELSE 'Covered'
    END AS coverage_status
FROM coverage;
