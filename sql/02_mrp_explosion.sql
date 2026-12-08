-- 02_mrp_explosion.sql
-- Multi-level BOM explosion via Recursive CTE with lead-time offsetting and 16-week gross requirements.

CREATE OR REPLACE VIEW vw_bom_exploded AS
WITH RECURSIVE bom_tree AS (
    SELECT
        b.parent_item_id AS fg_item_id,
        b.child_item_id AS current_item_id,
        i.item_type AS current_type,
        CAST(b.qty_per * (1.0 + b.scrap_factor) AS DOUBLE) AS effective_qty_per_fg,
        CASE WHEN i.item_type = 'SA' THEN i.std_lt_weeks ELSE 0 END AS offset_weeks,
        1 AS depth
    FROM erp_bom b
    JOIN erp_items p ON p.item_id = b.parent_item_id
    JOIN erp_items i ON i.item_id = b.child_item_id
    WHERE p.item_type = 'FG'

    UNION ALL

    SELECT
        t.fg_item_id,
        b.child_item_id AS current_item_id,
        i.item_type AS current_type,
        t.effective_qty_per_fg * b.qty_per * (1.0 + b.scrap_factor) AS effective_qty_per_fg,
        t.offset_weeks + CASE WHEN i.item_type = 'SA' THEN i.std_lt_weeks ELSE 0 END AS offset_weeks,
        t.depth + 1 AS depth
    FROM bom_tree t
    JOIN erp_bom b ON b.parent_item_id = t.current_item_id
    JOIN erp_items i ON i.item_id = b.child_item_id
    WHERE t.current_type <> 'RM'
      AND t.depth < 10
)
SELECT
    fg_item_id,
    current_item_id AS rm_item_id,
    SUM(effective_qty_per_fg) AS effective_qty_per_fg,
    MAX(offset_weeks) AS max_offset_weeks
FROM bom_tree
WHERE current_type = 'RM'
GROUP BY fg_item_id, current_item_id;

CREATE OR REPLACE VIEW vw_mrp_weekly_gross_req AS
WITH RECURSIVE bom_paths AS (
    SELECT
        b.parent_item_id AS fg_item_id,
        b.child_item_id AS current_item_id,
        i.item_type AS current_type,
        CAST(b.qty_per * (1.0 + b.scrap_factor) AS DOUBLE) AS effective_qty,
        CASE WHEN i.item_type = 'SA' THEN i.std_lt_weeks ELSE 0 END AS offset_weeks,
        1 AS depth
    FROM erp_bom b
    JOIN erp_items p ON p.item_id = b.parent_item_id
    JOIN erp_items i ON i.item_id = b.child_item_id
    WHERE p.item_type = 'FG'

    UNION ALL

    SELECT
        t.fg_item_id,
        b.child_item_id,
        i.item_type,
        t.effective_qty * b.qty_per * (1.0 + b.scrap_factor),
        t.offset_weeks + CASE WHEN i.item_type = 'SA' THEN i.std_lt_weeks ELSE 0 END,
        t.depth + 1
    FROM bom_paths t
    JOIN erp_bom b ON b.parent_item_id = t.current_item_id
    JOIN erp_items i ON i.item_id = b.child_item_id
    WHERE t.current_type <> 'RM'
      AND t.depth < 10
)
SELECT
    bp.current_item_id AS rm_item_id,
    GREATEST(1, wo.horizon_week - bp.offset_weeks) AS req_week,
    ROUND(SUM(wo.order_qty * bp.effective_qty), 4) AS gross_req_qty
FROM erp_work_orders wo
JOIN bom_paths bp
  ON bp.fg_item_id = wo.fg_item_id
 AND bp.current_type = 'RM'
GROUP BY bp.current_item_id, GREATEST(1, wo.horizon_week - bp.offset_weeks)
ORDER BY rm_item_id, req_week;
