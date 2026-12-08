-- 01_schema_erp.sql
-- Relational ERP schema (Oracle/SAP style) + MOEA macro reference table for DuckDB.

CREATE OR REPLACE TABLE erp_suppliers (
    supplier_id VARCHAR PRIMARY KEY,
    supplier_name VARCHAR NOT NULL,
    region VARCHAR NOT NULL,
    commodity_focus VARCHAR NOT NULL,
    tier VARCHAR NOT NULL,
    promised_lt_weeks INTEGER NOT NULL,
    lt_drift_weeks DOUBLE NOT NULL,
    lt_std_weeks DOUBLE NOT NULL,
    late_prob DOUBLE NOT NULL,
    defect_ppm INTEGER NOT NULL
);

CREATE OR REPLACE TABLE erp_items (
    item_id VARCHAR PRIMARY KEY,
    item_name VARCHAR NOT NULL,
    item_type VARCHAR NOT NULL,       -- FG, SA, RM
    bom_level INTEGER NOT NULL,       -- 0, 1, 2
    commodity VARCHAR NOT NULL,
    supplier_id VARCHAR NOT NULL,
    unit_cost_ntd DOUBLE NOT NULL,
    selling_price_ntd DOUBLE NOT NULL,
    std_lt_weeks INTEGER NOT NULL,
    moq INTEGER NOT NULL,
    order_multiple INTEGER NOT NULL,
    safety_stock_weeks DOUBLE NOT NULL,
    lifecycle_status VARCHAR NOT NULL,
    base_weekly_demand INTEGER NOT NULL,
    demand_driver VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE erp_bom (
    parent_item_id VARCHAR NOT NULL,
    child_item_id VARCHAR NOT NULL,
    qty_per DOUBLE NOT NULL,
    scrap_factor DOUBLE NOT NULL,
    alternate_item_id VARCHAR
);

CREATE OR REPLACE TABLE erp_work_orders (
    wo_id VARCHAR PRIMARY KEY,
    fg_item_id VARCHAR NOT NULL,
    customer_id VARCHAR NOT NULL,
    customer_name VARCHAR NOT NULL,
    customer_tier VARCHAR NOT NULL,
    priority_rank INTEGER NOT NULL,
    horizon_week INTEGER NOT NULL,
    start_date DATE NOT NULL,
    due_date DATE NOT NULL,
    order_qty INTEGER NOT NULL,
    unit_price_ntd DOUBLE NOT NULL,
    order_revenue_ntd DOUBLE NOT NULL,
    status VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE erp_purchase_orders (
    po_id VARCHAR PRIMARY KEY,
    item_id VARCHAR NOT NULL,
    supplier_id VARCHAR NOT NULL,
    order_date DATE NOT NULL,
    promised_date DATE NOT NULL,
    order_qty INTEGER NOT NULL,
    unit_cost_ntd DOUBLE NOT NULL,
    po_value_ntd DOUBLE NOT NULL,
    status VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE erp_goods_receipts (
    gr_id VARCHAR PRIMARY KEY,
    po_id VARCHAR NOT NULL,
    item_id VARCHAR NOT NULL,
    supplier_id VARCHAR NOT NULL,
    receipt_date DATE NOT NULL,
    promised_date DATE NOT NULL,
    received_qty INTEGER NOT NULL,
    accepted_qty INTEGER NOT NULL,
    rejected_qty INTEGER NOT NULL,
    delay_days INTEGER NOT NULL,
    actual_lt_weeks DOUBLE NOT NULL,
    on_time_flag INTEGER NOT NULL
);

CREATE OR REPLACE TABLE erp_inventory_lots (
    lot_id VARCHAR PRIMARY KEY,
    item_id VARCHAR NOT NULL,
    warehouse VARCHAR NOT NULL,
    receipt_date DATE NOT NULL,
    age_days INTEGER NOT NULL,
    qty_on_hand INTEGER NOT NULL,
    unit_cost_ntd DOUBLE NOT NULL,
    inventory_value_ntd DOUBLE NOT NULL,
    excess_driver VARCHAR NOT NULL
);

CREATE OR REPLACE TABLE erp_weekly_demand_history (
    week_start DATE NOT NULL,
    week_id VARCHAR NOT NULL,
    fg_item_id VARCHAR NOT NULL,
    demand_qty INTEGER NOT NULL,
    revenue_ntd DOUBLE NOT NULL,
    moea_multiplier DOUBLE NOT NULL
);

CREATE OR REPLACE TABLE moea_macro_monthly (
    month DATE NOT NULL,
    ym VARCHAR NOT NULL,
    eo_elec_usd_m DOUBLE,
    eo_ict_usd_m DOUBLE,
    eo_tech_usd_m DOUBLE,
    prod_26 DOUBLE,
    prod_27 DOUBLE,
    prod_29 DOUBLE,
    prod_c DOUBLE,
    inv_ratio_26 DOUBLE,
    inv_ratio_27 DOUBLE,
    inv_ratio_29 DOUBLE,
    inv_ratio_c DOUBLE
);

-- Single-row run parameters (planning snapshot date and MRP horizon) so views never hard-code dates.
CREATE OR REPLACE TABLE erp_run_params (
    as_of_date DATE NOT NULL,
    horizon_weeks INTEGER NOT NULL
);
