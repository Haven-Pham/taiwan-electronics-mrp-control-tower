-- 02_mrp_explosion.sql
-- Multi-level BOM explosion via one Recursive CTE (vw_bom_paths), reused by:
--   vw_bom_exploded          : FG -> RM effective qty-per (scrap-adjusted), summed across BOM paths
--   vw_mrp_weekly_gross_req  : 16-week RM gross requirements, offset by sub-assembly lead times per path

CREATE OR REPLACE VIEW vw_bom_paths AS
WITH RECURSIVE bom_paths AS (
    -- Anchor: direct children of each finished good
    SELECT
        bom.parent_item_id                                      AS fg_item_id,
        bom.child_item_id                                       AS current_item_id,
        child.item_type                                         AS current_item_type,
        CAST(bom.qty_per * (1.0 + bom.scrap_factor) AS DOUBLE)  AS effective_qty_per_fg,
        CASE WHEN child.item_type = 'SA' THEN child.std_lt_weeks ELSE 0 END AS offset_weeks,
        1                                                       AS bom_depth
    FROM erp_bom AS bom
    JOIN erp_items AS parent ON parent.item_id = bom.parent_item_id
    JOIN erp_items AS child  ON child.item_id  = bom.child_item_id
    WHERE parent.item_type = 'FG'

    UNION ALL

    -- Recursive step: walk down through sub-assemblies until purchased components (RM)
    SELECT
        path.fg_item_id,
        bom.child_item_id,
        child.item_type,
        path.effective_qty_per_fg * bom.qty_per * (1.0 + bom.scrap_factor),
        path.offset_weeks + CASE WHEN child.item_type = 'SA' THEN child.std_lt_weeks ELSE 0 END,
        path.bom_depth + 1
    FROM bom_paths AS path
    JOIN erp_bom   AS bom   ON bom.parent_item_id = path.current_item_id
    JOIN erp_items AS child ON child.item_id      = bom.child_item_id
    WHERE path.current_item_type <> 'RM'
      AND path.bom_depth < 10          -- cycle guard (BOM DAG is also validated in Python)
)
SELECT
    fg_item_id,
    current_item_id AS rm_item_id,
    effective_qty_per_fg,
    offset_weeks,
    bom_depth
FROM bom_paths
WHERE current_item_type = 'RM';

CREATE OR REPLACE VIEW vw_bom_exploded AS
SELECT
    fg_item_id,
    rm_item_id,
    SUM(effective_qty_per_fg) AS effective_qty_per_fg,
    MAX(offset_weeks)         AS max_offset_weeks
FROM vw_bom_paths
GROUP BY fg_item_id, rm_item_id;

CREATE OR REPLACE VIEW vw_mrp_weekly_gross_req AS
WITH wo_rm_requirements AS (
    SELECT
        path.rm_item_id,
        GREATEST(1, wo.horizon_week - path.offset_weeks) AS req_week,
        wo.order_qty * path.effective_qty_per_fg         AS gross_req_qty
    FROM erp_work_orders AS wo
    JOIN vw_bom_paths    AS path ON path.fg_item_id = wo.fg_item_id
)
SELECT
    rm_item_id,
    req_week,
    ROUND(SUM(gross_req_qty), 4) AS gross_req_qty
FROM wo_rm_requirements
GROUP BY rm_item_id, req_week;
