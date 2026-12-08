"""DuckDB ERP warehouse builder and SQL-to-Python reconciliation checks."""
from __future__ import annotations

from pathlib import Path
import duckdb
import pandas as pd

from mrp_tower.erp_generator import AS_OF_DATE, ERPDataset, HORIZON_WEEKS

SQL_FILES = [
    "01_schema_erp.sql",
    "02_mrp_explosion.sql",
    "03_ctb_shortage.sql",
    "04_supplier_otd.sql",
    "05_eo_aging.sql",
]


def build_duckdb_warehouse(
    db_path: str | Path,
    sql_dir: str | Path,
    erp: ERPDataset,
    moea_panel: pd.DataFrame,
) -> dict[str, pd.DataFrame]:
    """Create the DuckDB ERP database, load all tables, execute SQL views, and return SQL outputs."""
    db_file = Path(db_path)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    if db_file.exists():
        db_file.unlink()

    sql_path = Path(sql_dir)
    con = duckdb.connect(str(db_file))
    try:
        # 1. Create schema tables
        con.execute((sql_path / "01_schema_erp.sql").read_text(encoding="utf-8"))

        # 2. Load ERP & MOEA tables cleanly via DuckDB relation registration
        moea_cols = [
            "month",
            "ym",
            "eo_elec_usd_m",
            "eo_ict_usd_m",
            "eo_tech_usd_m",
            "prod_26",
            "prod_27",
            "prod_29",
            "prod_c",
            "inv_ratio_26",
            "inv_ratio_27",
            "inv_ratio_29",
            "inv_ratio_c",
        ]
        table_map = {
            "erp_suppliers": erp.suppliers,
            "erp_items": erp.items,
            "erp_bom": erp.bom,
            "erp_work_orders": erp.work_orders,
            "erp_purchase_orders": erp.purchase_orders,
            "erp_goods_receipts": erp.goods_receipts,
            "erp_inventory_lots": erp.inventory_lots,
            "erp_weekly_demand_history": erp.weekly_demand_history,
            "moea_macro_monthly": moea_panel[moea_cols],
        }
        for tbl_name, df in table_map.items():
            con.register("_tmp_df", df)
            con.execute(f"INSERT INTO {tbl_name} SELECT * FROM _tmp_df")
            con.unregister("_tmp_df")

        con.execute("INSERT INTO erp_run_params VALUES (?, ?)", [AS_OF_DATE.date(), HORIZON_WEEKS])

        # 3. Create all analytical SQL views (views carry no ORDER BY; consumers sort explicitly)
        for sql_name in SQL_FILES[1:]:
            con.execute((sql_path / sql_name).read_text(encoding="utf-8"))

        outputs = {
            "sql_bom_exploded": con.execute("SELECT * FROM vw_bom_exploded ORDER BY fg_item_id, rm_item_id").df(),
            "sql_mrp_gross_req": con.execute("SELECT * FROM vw_mrp_weekly_gross_req ORDER BY rm_item_id, req_week").df(),
            "sql_supply_coverage": con.execute("SELECT * FROM vw_component_supply_coverage ORDER BY net_balance_4w ASC, gross_req_16w DESC, item_id").df(),
            "sql_supplier_scorecard": con.execute("SELECT * FROM vw_supplier_scorecard ORDER BY otd_rate_pct ASC, total_spend_ntd DESC").df(),
            "sql_eo_aging_summary": con.execute("SELECT * EXCLUDE (bucket_order) FROM vw_eo_aging_summary ORDER BY bucket_order").df(),
            "sql_eo_root_cause": con.execute("SELECT * FROM vw_eo_root_cause ORDER BY slob_over_180d_value_ntd DESC").df(),
        }
    finally:
        con.close()

    return outputs
