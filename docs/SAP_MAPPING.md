# Where Each Step Sits in SAP (SAP 對照)

This page shows where a planner would do the same work in SAP. The project itself runs in Python, DuckDB and an [Excel macro workbook](../reports/MRP_Planner_Macro.xlsm).

> **These are study notes.** I have worked with Oracle ERP, not SAP. The transaction codes come from public references listed at the end, and menus or message texts can differ between companies and SAP versions.

## Steps and transactions

<!-- map:start -->
| Planner's step 工作步驟 | In this project | In SAP | What is different |
|---|---|---|---|
| Check the BOM 查看 BOM | `BOM` sheet, `sql/02_mrp_explosion.sql` | `CS03` display, `CS12` multilevel | SAP BOMs also carry validity dates and engineering change numbers. |
| Check part settings 料號主檔 | `Items` sheet | `MM03`, MRP views | SAP holds these per plant and has many more lot-size rules than MOQ plus multiple. |
| Run MRP 執行 MRP | `Run MRP` button | `MD02` one part, `MD01N` MRP Live in S/4HANA | SAP plans in days and saves planned orders or requisitions. The macro plans in weeks and only writes lists. |
| Read supply and demand for a part 供需狀況 | `Shortage` sheet, W1-W16 | `MD04` stock/requirements list | `MD04` shows every order line live. The sheet shows weekly totals from the last run. |
| Review exceptions 例外訊息 | `PO_Actions` sheet | `MD04` for one part, `MD06` for many | SAP numbers its messages. The closest matches here are 05, 10, 15 and 20. |
| Find parts blocking work orders 工單缺料 | `sql/03_ctb_shortage.sql` | `CO24` missing parts | `CO24` lists shortages after an availability check. It does not rank orders by revenue per scarce part. |
| Release a new PO 開立採購單 | `NEW_PO_RELEASE`, `PAST_DUE_NEW_PO` | `MD14` planned order to requisition, `ME21N` create PO | Companies usually add an approval step between the two. |
| Change a PO date 改交期 | `PULL_IN_EXPEDITE`, `PUSH_OUT` | `ME22N` change PO | The supplier has to confirm the new date first. |
| Check open POs 在途採購單 | `Open_PO` sheet | `ME2M` by material | `ME2M` can also show received and closed lines. |
| Check stock 庫存查詢 | `Stock_Lots` sheet | `MB52` warehouse stock | `MB52` separates free stock from blocked and quality-inspection stock. The model has free stock only. |
| Review slow stock 呆滯料 | `Slow_Moving` sheet | `MC46` slow-moving, `MC50` dead stock | SAP looks at time since last movement. This project uses the age of each lot and a reserve rate. |
| Rate suppliers 供應商評鑑 | `sql/04_supplier_otd.sql` | `ME61` vendor evaluation | SAP combines weighted scores for price, quality and delivery. This project measures on-time delivery and lead-time spread. |
<!-- map:end -->

## Exception messages

SAP marks each order that needs attention with a numbered message. These are the closest matches to the action list.

| Action in this project | Closest SAP message | What the planner does |
|---|---|---|
| `PAST_DUE_NEW_PO` | 05 Opening date in the past | Order now and ask for a faster delivery |
| `NEW_PO_RELEASE` | None needed; a planned order is due for release | Convert it and create the PO |
| `PULL_IN_EXPEDITE` | 10 Bring process forward | Ask the supplier for an earlier date |
| `PUSH_OUT` | 15 Postpone process | Ask the supplier for a later date |
| `CANCEL_PO` | 20 Cancel process | Cancel, or agree on a return |

The rules behind them are not identical. For example, this project only sends a push-out when stock already covers safety stock plus four weeks of demand. SAP compares order dates and uses tolerance settings.

## Data fields

| Data | In this project | SAP table and field |
|---|---|---|
| Part number | `item_id` | `MARA-MATNR` |
| Lead time | `std_lt_weeks` | `MARC-PLIFZ`, in calendar days |
| Minimum order | `moq` | `MARC-BSTMI` |
| Order multiple | `order_multiple` | `MARC-BSTRF` |
| Safety stock | `safety_stock_weeks` × weekly demand | `MARC-EISBE`, a fixed quantity |
| BOM quantity and scrap | `qty_per`, `scrap_factor` | `STPO-MENGE`, `STPO-AUSCH` |
| PO header, line, delivery date | `erp_purchase_orders` | `EKKO`, `EKPO`, `EKET` |
| Stock | `qty_on_hand` | `MARD-LABST`; batches in `MCHB` |

## 繁體中文摘要

本頁說明專案中的每個物控步驟在 SAP 對應的交易代碼，例如：缺料表對應 `MD04`，採購行動清單對應 `MD04`／`MD06` 的例外訊息，開立採購單對應 `ME21N`，呆滯料分析對應 `MC46`。

**說明：** 本人的實務經驗為 Oracle ERP，並未實際操作過 SAP；以上為學習整理，實際畫面與訊息文字依公司設定與版本而異。

## Sources

- SAP Knowledge Base: [MD01N compared with MD01/MD02/MD03](https://userapps.support.sap.com/sap/support/knowledge/en/2640393)
- SAP Help: [Creation of exception messages](https://help.sap.com/saphelp_46c/helpdata/en/f4/7d2c8a44af11d182b40000e829fbfe/content.htm), [Creating a purchase order](https://help.sap.com/saphelp_46c/helpdata/EN/fd/45b9ef9d6411d189b60000e829fbbd/content.htm)
- SAP Community: [Messages 10, 15, 20 and 30](https://answers.sap.com/questions/11090028/mrp-exception-message---difference-between-30--10.html)
- Transaction lists: [MC46](https://www.sap-tcodes.org/tcode/mc46.html), [MM transactions](https://www.tutorialspoint.com/sap_mm/sap_mm_transaction_codes.htm)
