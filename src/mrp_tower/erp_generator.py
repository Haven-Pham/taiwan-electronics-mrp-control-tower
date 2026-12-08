"""Deterministic ERP dataset generator anchored to Taiwan's real MOEA electronics cycle.

Clearly separates what is real (MOEA monthly export orders & inventory ratios) from
what is modelled (a representative Taoyuan-Hsinchu industrial electronics & semiconductor-
equipment sub-assembly plant with multi-level BOMs, supplier lead-time drift, open POs,
and lot-level inventory snapshots as of 2026-09-28).
"""
from __future__ import annotations

from dataclasses import dataclass
import numpy as np
import pandas as pd

AS_OF_DATE = pd.Timestamp("2026-09-28")  # Aligns with latest MOEA inventory ratio (2026-09)
HORIZON_WEEKS = 16
HISTORY_WEEKS = 156  # 3 full years of PO/receipt/demand history (2023-10 -> 2026-09)


@dataclass(frozen=True)
class ERPDataset:
    items: pd.DataFrame
    bom: pd.DataFrame
    suppliers: pd.DataFrame
    work_orders: pd.DataFrame
    purchase_orders: pd.DataFrame
    goods_receipts: pd.DataFrame
    inventory_lots: pd.DataFrame
    weekly_demand_history: pd.DataFrame


def _build_suppliers() -> pd.DataFrame:
    """18 realistic suppliers across Taiwan, Japan, Korea, US/EU, and ASEAN/China."""
    rows = [
        # supplier_id, name, region, commodity_focus, tier, promised_lt_wk, drift_wk, lt_std_wk, late_prob, defect_ppm
        ("SUP-TW-01", "Taoyuan Precision PCB Co. (桃園精工電路)", "Taiwan-North", "PCB", "Strategic", 4, 0.3, 0.6, 0.14, 180),
        ("SUP-TW-02", "Hsinchu HDI Circuits (新竹高密度板)", "Taiwan-North", "PCB", "Approved", 5, 0.9, 1.1, 0.30, 320),
        ("SUP-TW-03", "Zhongli CNC Metalworks (中壢精密機構)", "Taiwan-North", "MEC", "Strategic", 3, 0.1, 0.4, 0.08, 120),
        ("SUP-TW-04", "New Taipei Die-Cast Ltd. (新北壓鑄廠)", "Taiwan-North", "MEC", "Approved", 4, 0.4, 0.7, 0.16, 240),
        ("SUP-TW-05", "Taichung Thermal Tech (台中散熱科技)", "Taiwan-Central", "PWR", "Strategic", 4, 0.5, 0.8, 0.19, 210),
        ("SUP-TW-06", "Hsinchu Fabless Analog (新竹類比IC)", "Taiwan-North", "IC", "Strategic", 10, 1.2, 1.6, 0.34, 95),
        ("SUP-TW-07", "Taiwan Passive Dist. (台灣被動元件代理)", "Taiwan-North", "PAS", "Strategic", 3, 0.2, 0.5, 0.10, 80),
        ("SUP-TW-08", "Linkou Cable & Harness (林口線束系統)", "Taiwan-North", "PAS", "Approved", 3, 0.3, 0.5, 0.12, 150),
        ("SUP-JP-01", "Osaka Power Semi KK", "Japan", "IC", "Strategic", 11, 1.6, 1.8, 0.38, 60),
        ("SUP-JP-02", "Kyoto Precision MLCC KK", "Japan", "PAS", "Strategic", 6, 0.8, 1.0, 0.24, 55),
        ("SUP-JP-03", "Nagoya Motion Bearings KK", "Japan", "PWR", "Approved", 6, 0.7, 0.9, 0.22, 90),
        ("SUP-KR-01", "Seoul Memory & Flash Corp.", "South Korea", "IC", "Strategic", 9, 2.1, 2.3, 0.46, 110),
        ("SUP-US-01", "Silicon Valley FPGA Inc.", "US/EU", "IC", "Bottleneck", 14, 3.2, 3.1, 0.58, 70),
        ("SUP-US-02", "Texas Analog & Power Inc.", "US/EU", "IC", "Bottleneck", 12, 2.6, 2.5, 0.52, 85),
        ("SUP-EU-01", "Munich Industrial Sensor GmbH", "US/EU", "IC", "Bottleneck", 13, 2.4, 2.4, 0.49, 65),
        ("SUP-EU-02", "Stuttgart Connector Systems", "US/EU", "PAS", "Approved", 7, 1.3, 1.4, 0.35, 130),
        ("SUP-AS-01", "Penang Power Magnetics Sdn.", "ASEAN", "PWR", "Approved", 6, 1.4, 1.5, 0.36, 280),
        ("SUP-CN-01", "Suzhou Sheet Metal & Fan Co.", "China", "MEC", "Approved", 5, 1.5, 1.7, 0.39, 410),
    ]
    return pd.DataFrame(
        rows,
        columns=[
            "supplier_id",
            "supplier_name",
            "region",
            "commodity_focus",
            "tier",
            "promised_lt_weeks",
            "lt_drift_weeks",
            "lt_std_weeks",
            "late_prob",
            "defect_ppm",
        ],
    )


def _build_items_and_bom() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build 6 Finished Goods (L0), 12 Sub-Assemblies (L1), and 60 Purchased Components (L2)."""
    items: list[dict] = []

    # Level 0: Finished Goods (ASP in NTD; standard cost computed bottom-up later + conversion cost)
    fgs = [
        ("FG-IPC-800", "Edge AI Industrial PC (邊緣AI工業電腦)", "FG", "ICT", 68000, 1, 1, "Active", 28, "ict"),
        ("FG-PWR-400", "Semi-Equip Power Module (半導體電源模組)", "FG", "ELEC", 52000, 1, 1, "Active", 34, "elec"),
        ("FG-CTL-300", "Wafer Motion Controller (晶圓運動控制器)", "FG", "ELEC", 84000, 1, 1, "Active", 18, "elec"),
        ("FG-IO-200", "EtherCAT I/O Gateway (智慧工廠閘道器)", "FG", "ICT", 24000, 1, 1, "Active", 48, "ict"),
        ("FG-SEN-150", "Thermal-Vibration Sensor Hub (精密感測模組)", "FG", "ELEC", 19500, 1, 1, "Active", 42, "elec"),
        ("FG-LEG-100", "Legacy Gen-2 PLC Unit (舊世代PLC模組)", "FG", "LEGACY", 28000, 1, 1, "ECO_PhaseOut", 14, "legacy"),
    ]
    for iid, name, itype, comm, asp, moq, lts, life, base_wk, driver in fgs:
        items.append(
            {
                "item_id": iid,
                "item_name": name,
                "item_type": itype,
                "bom_level": 0,
                "commodity": comm,
                "supplier_id": "INTERNAL-TYN",
                "unit_cost_ntd": round(asp * 0.58, 2),
                "selling_price_ntd": float(asp),
                "std_lt_weeks": lts,
                "moq": moq,
                "order_multiple": 1,
                "safety_stock_weeks": 1.0,
                "lifecycle_status": life,
                "base_weekly_demand": base_wk,
                "demand_driver": driver,
            }
        )

    # Level 1: 12 Sub-Assemblies (built in-house, 1 week assembly LT)
    sas = [
        ("SA-CPU-MAIN", "AI Compute Mainboard PCBA (AI主機板)"),
        ("SA-PWR-STG", "High-Efficiency GaN Power Stage (電源功率板)"),
        ("SA-MOT-DRV", "6-Axis Motion Servo Board (六軸驅動板)"),
        ("SA-NET-IO", "Industrial EtherCAT IO Board (工業通訊板)"),
        ("SA-SEN-AFE", "Precision Analog Front-End Board (類比感測板)"),
        ("SA-THM-MOD", "Vapor-Chamber Thermal Module (均溫散熱模組)"),
        ("SA-ENC-ALU", "CNC Shielded Enclosure Kit (鋁合金機殼組)"),
        ("SA-ENC-DIN", "Compact DIN-Rail Housing Kit (導軌外殼組)"),
        ("SA-PSU-INT", "Internal 48V Isolated PSU (內建隔離電源)"),
        ("SA-HMI-FRT", "Front I/O & LED Display Panel (前面板模組)"),
        ("SA-CBL-KIT", "Shielded Internal Harness Kit (內部線束組)"),
        ("SA-LEG-PCB", "Legacy Gen-2 PLC Mainboard (舊世代主機板)"),
    ]
    for iid, name in sas:
        life = "ECO_PhaseOut" if iid == "SA-LEG-PCB" else "Active"
        items.append(
            {
                "item_id": iid,
                "item_name": name,
                "item_type": "SA",
                "bom_level": 1,
                "commodity": "PCBA" if "PCB" in iid or "MAIN" in iid or "STG" in iid or "DRV" in iid or "IO" in iid or "AFE" in iid else "MECH_SUB",
                "supplier_id": "INTERNAL-TYN",
                "unit_cost_ntd": 0.0,  # rolled up from L2 components below
                "selling_price_ntd": 0.0,
                "std_lt_weeks": 1,
                "moq": 10,
                "order_multiple": 5,
                "safety_stock_weeks": 1.0,
                "lifecycle_status": life,
                "base_weekly_demand": 0,
                "demand_driver": "derived",
            }
        )

    # Level 2: 60 Purchased Components (RM)
    # Format: (id, name, commodity, supplier_id, unit_cost_ntd, std_lt_wk, moq, mult, ss_wk, lifecycle)
    rms = [
        # 12 ICs (high cost, long LT, shared bottlenecks!)
        ("RM-IC-001", "Industrial FPGA SoC XQ-700 (關鍵FPGA晶片)", "IC", "SUP-US-01", 6400, 14, 100, 25, 3.0, "Active"),
        ("RM-IC-002", "Isolated Gate Driver IC (隔離閘極驅動IC)", "IC", "SUP-US-02", 1450, 12, 250, 50, 2.5, "Active"),
        ("RM-IC-003", "Real-Time Motion MCU 32-bit (運動控制MCU)", "IC", "SUP-US-02", 1980, 12, 200, 50, 2.5, "Active"),
        ("RM-IC-004", "Industrial DDR5 ECC Module (工業級記憶體)", "IC", "SUP-KR-01", 2850, 9, 150, 50, 2.0, "Active"),
        ("RM-IC-005", "650V GaN Power FET (氮化鎵功率電晶體)", "IC", "SUP-JP-01", 1120, 11, 300, 100, 2.5, "Active"),
        ("RM-IC-006", "24-bit Precision ADC Sensor IC (高精度ADC)", "IC", "SUP-EU-01", 1680, 13, 150, 50, 3.0, "Active"),
        ("RM-IC-007", "EtherCAT Slave Controller ASIC (通訊ASIC)", "IC", "SUP-EU-01", 1260, 13, 200, 50, 2.5, "Active"),
        ("RM-IC-008", "Industrial NVMe Flash 256GB (工業快閃記憶體)", "IC", "SUP-KR-01", 1540, 9, 200, 50, 2.0, "Active"),
        ("RM-IC-009", "Multi-Rail PMIC Power Mgmt (電源管理IC)", "IC", "SUP-TW-06", 480, 10, 500, 100, 2.0, "Active"),
        ("RM-IC-010", "SiC Schottky Diode Array (碳化矽二極體)", "IC", "SUP-JP-01", 720, 11, 300, 100, 2.0, "Active"),
        ("RM-IC-011", "CAN-FD & RS485 Transceiver (工業收發器)", "IC", "SUP-TW-06", 290, 10, 500, 100, 2.0, "Active"),
        ("RM-IC-012", "Precision MEMS Accelerometer (微機電感測器)", "IC", "SUP-EU-01", 940, 13, 200, 50, 2.5, "Active"),
        # 8 PCBs
        ("RM-PCB-001", "12-Layer HDI Compute PCB (12層高密度主機板)", "PCB", "SUP-TW-02", 1850, 5, 200, 50, 1.5, "Active"),
        ("RM-PCB-002", "6-Layer Heavy-Copper Power PCB (厚銅電源板)", "PCB", "SUP-TW-01", 1120, 4, 250, 50, 1.5, "Active"),
        ("RM-PCB-003", "8-Layer Motion Control PCB (8層驅動板)", "PCB", "SUP-TW-02", 1380, 5, 150, 50, 1.5, "Active"),
        ("RM-PCB-004", "6-Layer EtherCAT I/O PCB (6層通訊板)", "PCB", "SUP-TW-01", 620, 4, 300, 100, 1.5, "Active"),
        ("RM-PCB-005", "4-Layer Low-Noise Sensor PCB (4層感測板)", "PCB", "SUP-TW-01", 440, 4, 300, 100, 1.5, "Active"),
        ("RM-PCB-006", "4-Layer Front Panel HMI PCB (前面板電路板)", "PCB", "SUP-TW-01", 280, 4, 400, 100, 1.5, "Active"),
        ("RM-PCB-007", "2-Layer Isolated PSU PCB (隔離電源板)", "PCB", "SUP-TW-01", 310, 4, 400, 100, 1.5, "Active"),
        ("RM-PCB-008", "4-Layer Thermal Fan Control PCB (風扇控制板)", "PCB", "SUP-TW-02", 240, 5, 300, 100, 1.5, "Active"),
        # 14 Passives & Connectors (high MOQ / reel quantities -> classic MOQ overstock!)
        ("RM-PAS-001", "High-Cap Ceramic MLCC 22uF (高容積層電容)", "PAS", "SUP-JP-02", 14, 6, 8000, 2000, 2.0, "Active"),
        ("RM-PAS-002", "Automotive MLCC 10uF 50V (車規電容)", "PAS", "SUP-JP-02", 11, 6, 10000, 2000, 2.0, "Active"),
        ("RM-PAS-003", "Precision Thin-Film Resistor Pack (精密電阻包)", "PAS", "SUP-TW-07", 8, 3, 10000, 5000, 1.5, "Active"),
        ("RM-PAS-004", "High-Current Shielded Inductor (大電流電感)", "PAS", "SUP-JP-02", 78, 6, 2000, 500, 2.0, "Active"),
        ("RM-PAS-005", "TVS Surge Protection Array (突波保護器)", "PAS", "SUP-TW-07", 36, 3, 4000, 1000, 1.5, "Active"),
        ("RM-PAS-006", "Industrial RJ45 MagJack Dual (雙孔網路座)", "PAS", "SUP-EU-02", 165, 7, 1000, 250, 2.0, "Active"),
        ("RM-PAS-007", "High-Density Board-to-Board Conn (高密度連接器)", "PAS", "SUP-EU-02", 140, 7, 1500, 500, 2.0, "Active"),
        ("RM-PAS-008", "Terminal Block 12-Pin Pluggable (可插拔端子台)", "PAS", "SUP-EU-02", 115, 7, 1000, 250, 2.0, "Active"),
        ("RM-PAS-009", "Industrial Crystal Oscillator 25MHz (石英振盪器)", "PAS", "SUP-JP-02", 42, 6, 3000, 1000, 2.0, "Active"),
        ("RM-PAS-010", "EMI Common-Mode Choke (共模濾波電感)", "PAS", "SUP-TW-07", 54, 3, 2500, 500, 1.5, "Active"),
        ("RM-PAS-011", "Shielded Internal Ribbon Harness (遮蔽排線組)", "PAS", "SUP-TW-08", 195, 3, 500, 100, 1.5, "Active"),
        ("RM-PAS-012", "High-Flex Power Wire Harness (高耐彎電源線束)", "PAS", "SUP-TW-08", 230, 3, 500, 100, 1.5, "Active"),
        ("RM-PAS-013", "M12 Waterproof Industrial Connector (防水連接器)", "PAS", "SUP-EU-02", 260, 7, 600, 200, 2.0, "Active"),
        ("RM-PAS-014", "OLED Status Indicator Strip (狀態顯示條)", "PAS", "SUP-TW-07", 320, 3, 400, 100, 1.5, "Active"),
        # 10 Power & Thermal
        ("RM-PWR-001", "Planar High-Freq Transformer (平面高頻變壓器)", "PWR", "SUP-AS-01", 680, 6, 300, 100, 2.0, "Active"),
        ("RM-PWR-002", "Isolated DC-DC Brick 48V-12V (隔離電源磚)", "PWR", "SUP-AS-01", 920, 6, 250, 50, 2.0, "Active"),
        ("RM-PWR-003", "Copper Vapor-Chamber Heatsink (銅均溫板散熱片)", "PWR", "SUP-TW-05", 860, 4, 200, 50, 1.5, "Active"),
        ("RM-PWR-004", "Dual-Ball Industrial PWM Fan (工業長壽風扇)", "PWR", "SUP-CN-01", 290, 5, 500, 100, 1.5, "Active"),
        ("RM-PWR-005", "Long-Life Electrolytic Cap 450V (長壽電解電容)", "PWR", "SUP-JP-02", 145, 6, 1200, 300, 2.0, "Active"),
        ("RM-PWR-006", "High-Conductivity Thermal Pad (導熱矽膠片)", "PWR", "SUP-TW-05", 85, 4, 1500, 500, 1.5, "Active"),
        ("RM-PWR-007", "Precision Servo Encoder Coupling (編碼器聯軸器)", "PWR", "SUP-JP-03", 740, 6, 150, 50, 2.0, "Active"),
        ("RM-PWR-008", "Industrial Solid-State Relay (固態繼電器)", "PWR", "SUP-JP-03", 510, 6, 250, 50, 2.0, "Active"),
        ("RM-PWR-009", "Current-Sense Hall Module (霍爾電流感測器)", "PWR", "SUP-AS-01", 390, 6, 400, 100, 2.0, "Active"),
        ("RM-PWR-010", "EMC Line Filter Module 20A (電源濾波模組)", "PWR", "SUP-AS-01", 460, 6, 300, 100, 2.0, "Active"),
        # 10 Mechanical & Packaging
        ("RM-MEC-001", "CNC Extruded Aluminum Chassis (CNC鋁擠型機殼)", "MEC", "SUP-TW-03", 1240, 3, 150, 50, 1.5, "Active"),
        ("RM-MEC-002", "Die-Cast IP65 Sensor Housing (壓鑄防水外殼)", "MEC", "SUP-TW-04", 580, 4, 250, 50, 1.5, "Active"),
        ("RM-MEC-003", "Compact Sheet-Metal DIN Chassis (鋼板導軌機殼)", "MEC", "SUP-CN-01", 340, 5, 400, 100, 1.5, "Active"),
        ("RM-MEC-004", "Anodized Front Bezel Plate (陽極前面板)", "MEC", "SUP-TW-03", 260, 3, 300, 100, 1.5, "Active"),
        ("RM-MEC-005", "EMI Conductive Silicone Gasket (導電防塵墊圈)", "MEC", "SUP-TW-04", 65, 4, 2000, 500, 1.5, "Active"),
        ("RM-MEC-006", "Stainless Mounting Bracket Set (不鏽鋼固定架)", "MEC", "SUP-TW-03", 95, 3, 1000, 250, 1.5, "Active"),
        ("RM-MEC-007", "Laser-Etched Spec Label & ESD Bag (防靜電包材)", "MEC", "SUP-TW-04", 45, 4, 3000, 1000, 1.5, "Active"),
        ("RM-MEC-008", "Industrial Shock-Absorb Carton (防震出口紙箱)", "MEC", "SUP-TW-04", 110, 4, 1000, 250, 1.5, "Active"),
        ("RM-MEC-009", "Thermal Interface Mounting Clip (散熱扣具組)", "MEC", "SUP-TW-03", 75, 3, 1500, 500, 1.5, "Active"),
        ("RM-MEC-010", "Heavy-Duty Wall Mount Frame (重載壁掛架)", "MEC", "SUP-CN-01", 210, 5, 500, 100, 1.5, "Active"),
        # 6 Legacy / ECO-Impacted Parts (only used by FG-LEG-100 / SA-LEG-PCB -> real E&O!)
        ("RM-ECO-001", "Legacy Gen-2 16-bit MCU (舊世代控制晶片)", "ECO", "SUP-US-02", 1180, 12, 300, 100, 2.0, "ECO_PhaseOut"),
        ("RM-ECO-002", "Legacy 4-Layer PLC PCB Rev.B (舊版PLC電路板)", "ECO", "SUP-TW-02", 790, 5, 300, 100, 1.5, "ECO_PhaseOut"),
        ("RM-ECO-003", "Legacy Parallel Bus Transceiver (舊式匯流排IC)", "ECO", "SUP-TW-06", 340, 10, 500, 100, 2.0, "ECO_PhaseOut"),
        ("RM-ECO-004", "Legacy Stamped Steel Cover Rev.A (舊款鐵蓋)", "ECO", "SUP-CN-01", 295, 5, 500, 100, 1.5, "ECO_PhaseOut"),
        ("RM-ECO-005", "Legacy 24V Linear Transformer (舊款線性變壓器)", "ECO", "SUP-AS-01", 520, 6, 300, 100, 2.0, "ECO_PhaseOut"),
        ("RM-ECO-006", "Legacy DB25 Panel Connector (舊式並列連接器)", "ECO", "SUP-EU-02", 185, 7, 800, 200, 2.0, "ECO_PhaseOut"),
    ]
    for iid, name, comm, sup, cost, lts, moq, mult, ssw, life in rms:
        items.append(
            {
                "item_id": iid,
                "item_name": name,
                "item_type": "RM",
                "bom_level": 2,
                "commodity": comm,
                "supplier_id": sup,
                "unit_cost_ntd": float(cost),
                "selling_price_ntd": 0.0,
                "std_lt_weeks": lts,
                "moq": moq,
                "order_multiple": mult,
                "safety_stock_weeks": ssw,
                "lifecycle_status": life,
                "base_weekly_demand": 0,
                "demand_driver": "derived",
            }
        )

    items_df = pd.DataFrame(items)

    # Multi-level BOM edges: (parent, child, qty_per, scrap_pct, cross_bom_alt_item)
    bom_edges: list[tuple[str, str, float, float, str | None]] = [
        # L0 -> L1 (Finished Goods -> Sub-Assemblies) + direct packaging L0 -> L2
        ("FG-IPC-800", "SA-CPU-MAIN", 1, 0.01, None),
        ("FG-IPC-800", "SA-THM-MOD", 1, 0.00, None),
        ("FG-IPC-800", "SA-ENC-ALU", 1, 0.00, None),
        ("FG-IPC-800", "SA-PSU-INT", 1, 0.01, None),
        ("FG-IPC-800", "SA-HMI-FRT", 1, 0.00, None),
        ("FG-IPC-800", "SA-CBL-KIT", 1, 0.00, None),
        ("FG-IPC-800", "RM-MEC-007", 2, 0.00, None),
        ("FG-IPC-800", "RM-MEC-008", 1, 0.00, None),

        ("FG-PWR-400", "SA-PWR-STG", 1, 0.01, None),
        ("FG-PWR-400", "SA-THM-MOD", 1, 0.00, None),
        ("FG-PWR-400", "SA-ENC-ALU", 1, 0.00, None),
        ("FG-PWR-400", "SA-CBL-KIT", 1, 0.00, None),
        ("FG-PWR-400", "RM-MEC-007", 2, 0.00, None),
        ("FG-PWR-400", "RM-MEC-008", 1, 0.00, None),

        ("FG-CTL-300", "SA-MOT-DRV", 1, 0.01, None),
        ("FG-CTL-300", "SA-CPU-MAIN", 1, 0.01, None),
        ("FG-CTL-300", "SA-ENC-ALU", 1, 0.00, None),
        ("FG-CTL-300", "SA-PSU-INT", 1, 0.01, None),
        ("FG-CTL-300", "SA-HMI-FRT", 1, 0.00, None),
        ("FG-CTL-300", "RM-MEC-007", 2, 0.00, None),
        ("FG-CTL-300", "RM-MEC-008", 1, 0.00, None),

        ("FG-IO-200", "SA-NET-IO", 1, 0.01, None),
        ("FG-IO-200", "SA-ENC-DIN", 1, 0.00, None),
        ("FG-IO-200", "SA-PSU-INT", 1, 0.01, None),
        ("FG-IO-200", "RM-MEC-007", 1, 0.00, None),
        ("FG-IO-200", "RM-MEC-008", 1, 0.00, None),

        ("FG-SEN-150", "SA-SEN-AFE", 1, 0.01, None),
        ("FG-SEN-150", "SA-ENC-DIN", 1, 0.00, None),
        ("FG-SEN-150", "RM-MEC-002", 1, 0.00, None),
        ("RM-PAS-013_SKIP", "", 0, 0.0, None),  # removed immediately below
        ("FG-SEN-150", "RM-MEC-007", 1, 0.00, None),
        ("FG-SEN-150", "RM-MEC-008", 1, 0.00, None),

        ("FG-LEG-100", "SA-LEG-PCB", 1, 0.01, None),
        ("FG-LEG-100", "SA-ENC-DIN", 1, 0.00, None),
        ("FG-LEG-100", "RM-ECO-004", 1, 0.00, None),
        ("FG-LEG-100", "RM-ECO-005", 1, 0.00, None),
        ("FG-LEG-100", "RM-MEC-007", 1, 0.00, None),
        ("FG-LEG-100", "RM-MEC-008", 1, 0.00, None),

        # L1 -> L2 (Sub-Assemblies -> Purchased Components; shared ICs create real allocation tradeoffs!)
        ("SA-CPU-MAIN", "RM-PCB-001", 1, 0.02, None),
        ("SA-CPU-MAIN", "RM-IC-001", 1, 0.01, None),   # Shared FG-IPC-800 & FG-CTL-300 -> key bottleneck!
        ("SA-CPU-MAIN", "RM-IC-004", 2, 0.01, None),
        ("SA-CPU-MAIN", "RM-IC-008", 1, 0.01, None),
        ("SA-CPU-MAIN", "RM-IC-009", 2, 0.01, None),
        ("SA-CPU-MAIN", "RM-PAS-001", 18, 0.02, None),
        ("SA-CPU-MAIN", "RM-PAS-003", 24, 0.02, None),
        ("SA-CPU-MAIN", "RM-PAS-006", 1, 0.00, None),
        ("SA-CPU-MAIN", "RM-PAS-007", 2, 0.00, None),
        ("SA-CPU-MAIN", "RM-PAS-009", 2, 0.01, None),

        ("SA-PWR-STG", "RM-PCB-002", 1, 0.02, None),
        ("SA-PWR-STG", "RM-IC-002", 2, 0.01, None),    # Shared with SA-MOT-DRV & SA-PSU-INT!
        ("SA-PWR-STG", "RM-IC-005", 4, 0.01, None),
        ("SA-PWR-STG", "RM-IC-010", 2, 0.01, None),
        ("SA-PWR-STG", "RM-PWR-001", 1, 0.00, None),
        ("SA-PWR-STG", "RM-PWR-005", 4, 0.01, None),
        ("SA-PWR-STG", "RM-PWR-009", 2, 0.00, None),
        ("SA-PWR-STG", "RM-PWR-010", 1, 0.00, None),
        ("SA-PWR-STG", "RM-PAS-002", 14, 0.02, None),
        ("SA-PWR-STG", "RM-PAS-004", 4, 0.01, None),

        ("SA-MOT-DRV", "RM-PCB-003", 1, 0.02, None),
        ("SA-MOT-DRV", "RM-IC-002", 3, 0.01, None),    # Shared bottleneck!
        ("SA-MOT-DRV", "RM-IC-003", 2, 0.01, None),    # Shared with SA-NET-IO!
        ("SA-MOT-DRV", "RM-IC-005", 2, 0.01, None),
        ("SA-MOT-DRV", "RM-IC-007", 1, 0.01, None),    # Shared with SA-NET-IO!
        ("SA-MOT-DRV", "RM-PWR-007", 2, 0.00, None),
        ("SA-MOT-DRV", "RM-PWR-008", 2, 0.00, None),
        ("SA-MOT-DRV", "RM-PAS-002", 16, 0.02, None),
        ("SA-MOT-DRV", "RM-PAS-005", 6, 0.01, None),
        ("SA-MOT-DRV", "RM-PAS-008", 2, 0.00, None),

        ("SA-NET-IO", "RM-PCB-004", 1, 0.02, None),
        ("SA-NET-IO", "RM-IC-003", 1, 0.01, None),
        ("SA-NET-IO", "RM-IC-007", 1, 0.01, None),
        ("SA-NET-IO", "RM-IC-011", 2, 0.01, None),
        ("SA-NET-IO", "RM-PAS-001", 10, 0.02, None),
        ("SA-NET-IO", "RM-PAS-005", 4, 0.01, None),
        ("SA-NET-IO", "RM-PAS-006", 2, 0.00, None),
        ("SA-NET-IO", "RM-PAS-008", 2, 0.00, None),
        ("SA-NET-IO", "RM-PAS-010", 2, 0.01, None),

        ("SA-SEN-AFE", "RM-PCB-005", 1, 0.02, None),
        ("SA-SEN-AFE", "RM-IC-006", 1, 0.01, None),
        ("SA-SEN-AFE", "RM-IC-011", 1, 0.01, None),
        ("SA-SEN-AFE", "RM-IC-012", 2, 0.01, None),
        ("SA-SEN-AFE", "RM-PAS-001", 12, 0.02, None),
        ("SA-SEN-AFE", "RM-PAS-003", 16, 0.02, None),
        ("SA-SEN-AFE", "RM-PAS-009", 1, 0.01, None),
        ("SA-SEN-AFE", "RM-PAS-013", 2, 0.00, None),

        ("SA-THM-MOD", "RM-PCB-008", 1, 0.01, None),
        ("SA-THM-MOD", "RM-PWR-003", 1, 0.00, None),
        ("SA-THM-MOD", "RM-PWR-004", 2, 0.00, None),
        ("SA-THM-MOD", "RM-PWR-006", 3, 0.00, None),
        ("SA-THM-MOD", "RM-MEC-009", 2, 0.00, None),

        ("SA-ENC-ALU", "RM-MEC-001", 1, 0.00, None),
        ("SA-ENC-ALU", "RM-MEC-004", 1, 0.00, None),
        ("SA-ENC-ALU", "RM-MEC-005", 2, 0.00, None),
        ("SA-ENC-ALU", "RM-MEC-006", 2, 0.00, None),
        ("SA-ENC-ALU", "RM-MEC-010", 1, 0.00, None),

        ("SA-ENC-DIN", "RM-MEC-003", 1, 0.00, None),
        ("SA-ENC-DIN", "RM-MEC-005", 1, 0.00, None),
        ("SA-ENC-DIN", "RM-MEC-006", 1, 0.00, None),

        ("SA-PSU-INT", "RM-PCB-007", 1, 0.02, None),
        ("SA-PSU-INT", "RM-IC-002", 1, 0.01, None),
        ("SA-PSU-INT", "RM-IC-009", 1, 0.01, None),
        ("SA-PSU-INT", "RM-PWR-002", 1, 0.00, None),
        ("SA-PSU-INT", "RM-PWR-005", 2, 0.01, None),
        ("SA-PSU-INT", "RM-PAS-004", 2, 0.01, None),
        ("SA-PSU-INT", "RM-PAS-010", 1, 0.01, None),

        ("SA-HMI-FRT", "RM-PCB-006", 1, 0.01, None),
        ("SA-HMI-FRT", "RM-PAS-007", 1, 0.00, None),
        ("SA-HMI-FRT", "RM-PAS-014", 1, 0.00, None),

        ("SA-CBL-KIT", "RM-PAS-011", 2, 0.00, None),
        ("SA-CBL-KIT", "RM-PAS-012", 2, 0.00, None),

        ("SA-LEG-PCB", "RM-ECO-001", 1, 0.01, None),
        ("SA-LEG-PCB", "RM-ECO-002", 1, 0.02, None),
        ("SA-LEG-PCB", "RM-ECO-003", 2, 0.01, "RM-IC-011"),  # cross-BOM substitution candidate!
        ("SA-LEG-PCB", "RM-ECO-006", 1, 0.00, None),
        ("SA-LEG-PCB", "RM-PAS-003", 12, 0.02, None),
        ("SA-LEG-PCB", "RM-PWR-005", 2, 0.01, None),
    ]
    bom_edges = [e for e in bom_edges if e[0] != "RM-PAS-013_SKIP"]
    bom_df = pd.DataFrame(
        bom_edges,
        columns=["parent_item_id", "child_item_id", "qty_per", "scrap_factor", "alternate_item_id"],
    )

    # Bottom-up standard cost roll-up for SA (L1) and FG (L0)
    cost_map = dict(zip(items_df["item_id"], items_df["unit_cost_ntd"]))
    for sa_id in items_df.loc[items_df["bom_level"] == 1, "item_id"]:
        sub = bom_df[bom_df["parent_item_id"] == sa_id]
        mat_cost = sum(
            row["qty_per"] * (1.0 + row["scrap_factor"]) * cost_map[row["child_item_id"]]
            for _, row in sub.iterrows()
        )
        cost_map[sa_id] = round(mat_cost * 1.12, 2)  # +12% SMT/assembly conversion
    for fg_id in items_df.loc[items_df["bom_level"] == 0, "item_id"]:
        sub = bom_df[bom_df["parent_item_id"] == fg_id]
        mat_cost = sum(
            row["qty_per"] * (1.0 + row["scrap_factor"]) * cost_map[row["child_item_id"]]
            for _, row in sub.iterrows()
        )
        cost_map[fg_id] = round(mat_cost * 1.15, 2)  # +15% final test, burn-in & QA
    items_df["unit_cost_ntd"] = items_df["item_id"].map(cost_map)
    return items_df, bom_df


def explode_bom_flat(bom_df: pd.DataFrame, items_df: pd.DataFrame) -> pd.DataFrame:
    """Return flattened FG -> RM effective quantity per unit (including scrap at every level)."""
    item_types = dict(zip(items_df["item_id"], items_df["item_type"]))
    rows = []
    fg_ids = items_df.loc[items_df["item_type"] == "FG", "item_id"].tolist()

    def _walk(fg_id: str, parent_id: str, mult: float) -> None:
        children = bom_df[bom_df["parent_item_id"] == parent_id]
        for _, edge in children.iterrows():
            cid = edge["child_item_id"]
            eff = mult * float(edge["qty_per"]) * (1.0 + float(edge["scrap_factor"]))
            if item_types[cid] == "RM":
                rows.append({"fg_item_id": fg_id, "rm_item_id": cid, "effective_qty_per_fg": eff})
            else:
                _walk(fg_id, cid, eff)

    for fg in fg_ids:
        _walk(fg, fg, 1.0)

    flat = (
        pd.DataFrame(rows)
        .groupby(["fg_item_id", "rm_item_id"], as_index=False)["effective_qty_per_fg"]
        .sum()
    )
    return flat


def generate_erp_dataset(weekly_macro: pd.DataFrame, seed: int = 2026) -> ERPDataset:
    """Generate a reproducible ERP dataset anchored to MOEA's real weekly demand index."""
    rng = np.random.default_rng(seed)
    suppliers = _build_suppliers()
    items, bom = _build_items_and_bom()
    flat_bom = explode_bom_flat(bom, items)

    # 1. Weekly Finished-Goods Demand History (2022-01-03 -> 2026-09-28) driven by real MOEA cycle
    fgs = items[items["item_type"] == "FG"].copy()
    demand_rows = []
    for _, wk in weekly_macro.iterrows():
        wdate = pd.Timestamp(wk["week_start"])
        wid = wk["week_id"]
        elec_m = float(wk["elec_plant_mult"])
        ict_m = float(wk["ict_plant_mult"])
        # Mild seasonality (Q3-Q4 higher, Lunar New Year dip in Jan/Feb)
        month = wdate.month
        season = 0.86 if month == 2 else (1.07 if month in (9, 10, 11) else 1.00)

        for _, fg in fgs.iterrows():
            drv = fg["demand_driver"]
            if drv == "elec":
                mult = elec_m
            elif drv == "ict":
                mult = ict_m
            else:
                # Legacy product: strong in 2022, tapers through 2024, near-zero after ECO phase-out in 2025-Q3
                if wdate < pd.Timestamp("2024-01-01"):
                    mult = 1.15 * elec_m
                elif wdate < pd.Timestamp("2025-07-01"):
                    frac = (wdate - pd.Timestamp("2024-01-01")).days / 547.0
                    mult = max(0.18, 1.0 - 0.82 * frac)
                else:
                    mult = 0.06  # Residual service/spares only
            expected = fg["base_weekly_demand"] * mult * season
            qty = int(max(0, round(rng.normal(expected, max(1.0, expected * 0.11)))))
            demand_rows.append(
                {
                    "week_start": wdate,
                    "week_id": wid,
                    "fg_item_id": fg["item_id"],
                    "demand_qty": qty,
                    "revenue_ntd": float(qty * fg["selling_price_ntd"]),
                    "moea_multiplier": round(mult, 4),
                }
            )
    weekly_demand = pd.DataFrame(demand_rows)

    # 2. Historical Weekly RM Consumption (used to calibrate realistic PO volumes & inventory levels)
    rm_weekly = (
        weekly_demand.merge(flat_bom, on="fg_item_id", how="inner")
        .assign(rm_qty=lambda d: d["demand_qty"] * d["effective_qty_per_fg"])
        .groupby(["week_start", "rm_item_id"], as_index=False)["rm_qty"]
        .sum()
    )
    recent_26w_cutoff = AS_OF_DATE - pd.Timedelta(weeks=26)
    avg_recent_rm = (
        rm_weekly[rm_weekly["week_start"] >= recent_26w_cutoff]
        .groupby("rm_item_id")["rm_qty"]
        .mean()
        .to_dict()
    )
    # 2023-2024 average for legacy parts that still hold overhang
    avg_2023_rm = (
        rm_weekly[(rm_weekly["week_start"] >= "2023-01-01") & (rm_weekly["week_start"] <= "2023-12-31")]
        .groupby("rm_item_id")["rm_qty"]
        .mean()
        .to_dict()
    )

    # 3. Work Orders for the upcoming 16-week planning horizon (2026-09-28 -> 2027-01-11)
    # Use trailing 8-week average demand per FG + slight 4% AI/electronics momentum
    trailing_8w = (
        weekly_demand[weekly_demand["week_start"] > AS_OF_DATE - pd.Timedelta(weeks=8)]
        .groupby("fg_item_id")["demand_qty"]
        .mean()
        .to_dict()
    )
    customers = [
        ("CUST-TW-SEM1", "Hsinchu Wafer Fab Systems", "Tier-1"),
        ("CUST-TW-SEM2", "Taoyuan OSAT Automation", "Tier-1"),
        ("CUST-TW-IPC1", "Taipei Edge Server ODM", "Tier-1"),
        ("CUST-JP-OEM1", "Kyushu Precision Tools KK", "Tier-2"),
        ("CUST-US-OEM1", "San Jose Robotics Corp.", "Tier-2"),
        ("CUST-EU-IND1", "Dresden Fab Controls GmbH", "Tier-2"),
    ]
    wo_rows = []
    for w_idx in range(HORIZON_WEEKS):
        due_date = AS_OF_DATE + pd.Timedelta(weeks=w_idx + 1)
        start_date = due_date - pd.Timedelta(weeks=1)
        week_batch = []
        for _, fg in fgs.iterrows():
            fg_id = fg["item_id"]
            if fg["lifecycle_status"] == "ECO_PhaseOut" and w_idx >= 4:
                continue  # Only last 4 weeks of residual legacy service orders
            base_w = trailing_8w.get(fg_id, fg["base_weekly_demand"])
            if fg["lifecycle_status"] == "Active":
                n_orders = 2
                total_w = int(max(4, round(rng.normal(base_w * 1.04, max(1.5, base_w * 0.12)))))
                split1 = max(2, int(round(total_w * rng.uniform(0.42, 0.62))))
                qtys = [split1, max(1, total_w - split1)]
            else:
                n_orders = 1
                qtys = [max(1, int(round(base_w)))]

            for j in range(n_orders):
                cust_id, cust_name, cust_tier = customers[int(rng.integers(0, len(customers)))]
                q = qtys[j]
                priority = 1 if (cust_tier == "Tier-1" and fg["selling_price_ntd"] >= 50000) else (2 if cust_tier == "Tier-1" else 3)
                week_batch.append(
                    {
                        "fg_item_id": fg_id,
                        "customer_id": cust_id,
                        "customer_name": cust_name,
                        "customer_tier": cust_tier,
                        "priority_rank": priority,
                        "horizon_week": w_idx + 1,
                        "start_date": start_date,
                        "due_date": due_date,
                        "order_qty": q,
                        "unit_price_ntd": float(fg["selling_price_ntd"]),
                        "order_revenue_ntd": float(q * fg["selling_price_ntd"]),
                        "status": "Released" if w_idx < 4 else "Planned",
                    }
                )
        # Assign WO IDs in realistic customer booking arrival order (not grouped by FG master order)
        perm = rng.permutation(len(week_batch))
        for idx in perm:
            wo_rows.append(week_batch[int(idx)])

    for seq_i, rec in enumerate(wo_rows, start=1):
        rec["wo_id"] = f"WO-2026-{seq_i:04d}"
    col_order = [
        "wo_id", "fg_item_id", "customer_id", "customer_name", "customer_tier",
        "priority_rank", "horizon_week", "start_date", "due_date", "order_qty",
        "unit_price_ntd", "order_revenue_ntd", "status",
    ]
    work_orders = pd.DataFrame(wo_rows)[col_order]

    # 4. Historical Closed POs & Goods Receipts (3 years: 2023-10 -> 2026-09) + Open POs
    sup_map = suppliers.set_index("supplier_id").to_dict(orient="index")
    rms = items[items["item_type"] == "RM"].copy()
    po_rows = []
    gr_rows = []
    po_seq = 1
    gr_seq = 1
    hist_start = AS_OF_DATE - pd.Timedelta(weeks=HISTORY_WEEKS)

    for _, rm in rms.iterrows():
        rm_id = rm["item_id"]
        sup = sup_map[rm["supplier_id"]]
        wk_use = max(avg_recent_rm.get(rm_id, 0.0), avg_2023_rm.get(rm_id, 5.0))
        promised_lt = int(rm["std_lt_weeks"])
        moq = int(rm["moq"])
        mult = int(rm["order_multiple"])

        # Order cadence depends on commodity & MOQ coverage
        order_every_wk = int(np.clip(round(moq / max(wk_use, 1.0)), 3, 14))
        t_wk = int(rng.integers(0, order_every_wk))

        # Historical closed POs
        while t_wk < HISTORY_WEEKS - promised_lt:
            order_date = hist_start + pd.Timedelta(weeks=t_wk)
            if rm["lifecycle_status"] == "ECO_PhaseOut" and order_date > pd.Timestamp("2025-04-01"):
                break
            promised_date = order_date + pd.Timedelta(weeks=promised_lt)
            raw_qty = max(moq, wk_use * order_every_wk * rng.uniform(0.85, 1.25))
            order_qty = int(np.ceil(raw_qty / mult) * mult)

            # Actual delivery delay model (grounded in supplier profile + surge pressure in 2025-2026)
            surge_extra = 0.7 if (order_date >= pd.Timestamp("2025-06-01") and rm["commodity"] == "IC") else 0.0
            is_late = rng.random() < min(0.85, sup["late_prob"] + (0.08 if surge_extra > 0 else 0.0))
            if is_late:
                delay_days = int(max(2, round(rng.gamma(2.0, (sup["lt_drift_weeks"] + surge_extra) * 3.5))))
            else:
                delay_days = int(round(rng.normal(-1.0, 2.0)))
                delay_days = min(delay_days, 1)  # within 1-day tolerance = on-time
            actual_date = promised_date + pd.Timedelta(days=delay_days)
            if actual_date > AS_OF_DATE:
                actual_date = AS_OF_DATE - pd.Timedelta(days=int(rng.integers(1, 5)))

            actual_lt_wk = round((actual_date - order_date).days / 7.0, 2)
            reject_qty = int(rng.binomial(order_qty, min(0.05, sup["defect_ppm"] / 1_000_000.0 * 12)))
            accepted_qty = order_qty - reject_qty

            po_id = f"PO-{order_date.year}-{po_seq:05d}"
            po_rows.append(
                {
                    "po_id": po_id,
                    "item_id": rm_id,
                    "supplier_id": rm["supplier_id"],
                    "order_date": order_date,
                    "promised_date": promised_date,
                    "order_qty": order_qty,
                    "unit_cost_ntd": float(rm["unit_cost_ntd"]),
                    "po_value_ntd": float(order_qty * rm["unit_cost_ntd"]),
                    "status": "Closed",
                }
            )
            gr_rows.append(
                {
                    "gr_id": f"GR-{actual_date.year}-{gr_seq:05d}",
                    "po_id": po_id,
                    "item_id": rm_id,
                    "supplier_id": rm["supplier_id"],
                    "receipt_date": actual_date,
                    "promised_date": promised_date,
                    "received_qty": order_qty,
                    "accepted_qty": accepted_qty,
                    "rejected_qty": reject_qty,
                    "delay_days": int((actual_date - promised_date).days),
                    "actual_lt_weeks": actual_lt_wk,
                    "on_time_flag": int((actual_date - promised_date).days <= 2),
                }
            )
            po_seq += 1
            gr_seq += 1
            t_wk += order_every_wk

        # Open POs across the current 16-week horizon (some deliberately late/early to trigger real action messages!)
        if rm["lifecycle_status"] == "Active":
            n_open = 2 if rm["commodity"] in ("IC", "PCB", "PWR") else 1
            for k in range(n_open):
                # Bottleneck ICs have later open POs (weeks 5-13), creating near-term CTB gaps & Pull-in/Expedite actions
                if rm_id in ("RM-IC-001", "RM-IC-002", "RM-IC-003", "RM-IC-005", "RM-IC-006", "RM-IC-007"):
                    due_wk = 5 + k * 5 + int(rng.integers(0, 3))
                    qty_mult = 0.72  # slightly under-ordered vs 2026 surge!
                else:
                    due_wk = 2 + k * 6 + int(rng.integers(0, 3))
                    qty_mult = 1.10
                promised_date = AS_OF_DATE + pd.Timedelta(weeks=due_wk)
                order_date = promised_date - pd.Timedelta(weeks=promised_lt)
                raw_q = max(moq, avg_recent_rm.get(rm_id, 10.0) * 5.0 * qty_mult)
                order_qty = int(np.ceil(raw_q / mult) * mult)
                po_rows.append(
                    {
                        "po_id": f"PO-2026-{po_seq:05d}",
                        "item_id": rm_id,
                        "supplier_id": rm["supplier_id"],
                        "order_date": order_date,
                        "promised_date": promised_date,
                        "order_qty": order_qty,
                        "unit_cost_ntd": float(rm["unit_cost_ntd"]),
                        "po_value_ntd": float(order_qty * rm["unit_cost_ntd"]),
                        "status": "Open",
                    }
                )
                po_seq += 1
        elif rm_id in ("RM-ECO-001", "RM-ECO-005"):
            # Two stale open POs on phase-out parts -> should trigger CANCEL action messages!
            promised_date = AS_OF_DATE + pd.Timedelta(weeks=4)
            po_rows.append(
                {
                    "po_id": f"PO-2026-{po_seq:05d}",
                    "item_id": rm_id,
                    "supplier_id": rm["supplier_id"],
                    "order_date": promised_date - pd.Timedelta(weeks=promised_lt),
                    "promised_date": promised_date,
                    "order_qty": moq,
                    "unit_cost_ntd": float(rm["unit_cost_ntd"]),
                    "po_value_ntd": float(moq * rm["unit_cost_ntd"]),
                    "status": "Open",
                }
            )
            po_seq += 1

    purchase_orders = pd.DataFrame(po_rows)
    goods_receipts = pd.DataFrame(gr_rows)

    # 5. Lot-level On-Hand Inventory Snapshot as of AS_OF_DATE (2026-09-28)
    # Creates genuine shortage on bottleneck ICs AND genuine E&O (呆滯料) from 3 real root causes:
    # (a) ECO Phase-Out parts, (b) High-MOQ passives/connectors, (c) 2023 downturn hangover lots
    bottleneck_tight = {
        "RM-IC-001": 1.6,  # Only ~1.6 weeks of cover -> immediate CTB gating part!
        "RM-IC-002": 1.9,  # Shared across 3 SAs -> acute shortage!
        "RM-IC-003": 2.3,
        "RM-IC-005": 2.1,
        "RM-IC-006": 2.6,
        "RM-IC-007": 2.4,
        "RM-PCB-001": 2.8,
        "RM-PWR-001": 2.9,
    }
    lot_rows = []
    lot_seq = 1
    for _, rm in rms.iterrows():
        rm_id = rm["item_id"]
        wk_use = max(avg_recent_rm.get(rm_id, 0.0), 0.5)
        unit_cost = float(rm["unit_cost_ntd"])
        comm = rm["commodity"]
        wh = "WH-HSZ-VMI" if comm == "IC" else ("WH-TYN-A" if comm in ("PCB", "PWR", "PAS") else "WH-TYN-B")

        if rm["lifecycle_status"] == "ECO_PhaseOut":
            # Substantial legacy E&O lots aged 210-480 days (purchased before ECO cut-in)
            base_2023 = max(avg_2023_rm.get(rm_id, 15.0), 10.0)
            old_qty_1 = int(round(base_2023 * rng.uniform(16, 26)))
            old_qty_2 = int(round(base_2023 * rng.uniform(10, 18)))
            for q, age in [(old_qty_1, int(rng.integers(220, 340))), (old_qty_2, int(rng.integers(380, 520)))]:
                lot_rows.append(
                    {
                        "lot_id": f"LOT-{lot_seq:05d}",
                        "item_id": rm_id,
                        "warehouse": wh,
                        "receipt_date": AS_OF_DATE - pd.Timedelta(days=age),
                        "age_days": age,
                        "qty_on_hand": q,
                        "unit_cost_ntd": unit_cost,
                        "inventory_value_ntd": round(q * unit_cost, 2),
                        "excess_driver": "ECO_PhaseOut",
                    }
                )
                lot_seq += 1
        elif rm_id in bottleneck_tight:
            # Tight fresh stock -> low coverage, zero aging problem, triggers CTB shortages
            q = max(5, int(round(wk_use * bottleneck_tight[rm_id])))
            age = int(rng.integers(8, 35))
            lot_rows.append(
                {
                    "lot_id": f"LOT-{lot_seq:05d}",
                    "item_id": rm_id,
                    "warehouse": wh,
                    "receipt_date": AS_OF_DATE - pd.Timedelta(days=age),
                    "age_days": age,
                    "qty_on_hand": q,
                    "unit_cost_ntd": unit_cost,
                    "inventory_value_ntd": round(q * unit_cost, 2),
                    "excess_driver": "Normal_Working",
                }
            )
            lot_seq += 1
        else:
            # Fresh working stock + realistic excess/aging layer for high-MOQ or slow-moving parts
            cover_wk = rng.uniform(4.5, 8.0)
            fresh_q = max(10, int(round(wk_use * cover_wk)))
            fresh_age = int(rng.integers(14, 75))
            lot_rows.append(
                {
                    "lot_id": f"LOT-{lot_seq:05d}",
                    "item_id": rm_id,
                    "warehouse": wh,
                    "receipt_date": AS_OF_DATE - pd.Timedelta(days=fresh_age),
                    "age_days": fresh_age,
                    "qty_on_hand": fresh_q,
                    "unit_cost_ntd": unit_cost,
                    "inventory_value_ntd": round(fresh_q * unit_cost, 2),
                    "excess_driver": "Normal_Working",
                }
            )
            lot_seq += 1

            # High-MOQ passives/connectors carry MOQ overhang (120-260 days)
            if comm == "PAS" and int(rm["moq"]) >= 1000:
                moq_extra = int(round(int(rm["moq"]) * rng.uniform(0.65, 1.35)))
                age = int(rng.integers(125, 290))
                lot_rows.append(
                    {
                        "lot_id": f"LOT-{lot_seq:05d}",
                        "item_id": rm_id,
                        "warehouse": wh,
                        "receipt_date": AS_OF_DATE - pd.Timedelta(days=age),
                        "age_days": age,
                        "qty_on_hand": moq_extra,
                        "unit_cost_ntd": unit_cost,
                        "inventory_value_ntd": round(moq_extra * unit_cost, 2),
                        "excess_driver": "MOQ_Overbuy",
                    }
                )
                lot_seq += 1

            # Selected medium-cost parts carry 2023 bullwhip hangover lots (>240 days)
            if rm_id in ("RM-IC-008", "RM-IC-010", "RM-PCB-003", "RM-PCB-005", "RM-PWR-002", "RM-PWR-007", "RM-MEC-002", "RM-MEC-010"):
                over_q = int(round(wk_use * rng.uniform(14.0, 24.0)))
                age = int(rng.integers(240, 440))
                lot_rows.append(
                    {
                        "lot_id": f"LOT-{lot_seq:05d}",
                        "item_id": rm_id,
                        "warehouse": wh,
                        "receipt_date": AS_OF_DATE - pd.Timedelta(days=age),
                        "age_days": age,
                        "qty_on_hand": over_q,
                        "unit_cost_ntd": unit_cost,
                        "inventory_value_ntd": round(over_q * unit_cost, 2),
                        "excess_driver": "Cycle_2023_Overhang",
                    }
                )
                lot_seq += 1

    inventory_lots = pd.DataFrame(lot_rows)
    return ERPDataset(
        items=items,
        bom=bom,
        suppliers=suppliers,
        work_orders=work_orders,
        purchase_orders=purchase_orders,
        goods_receipts=goods_receipts,
        inventory_lots=inventory_lots,
        weekly_demand_history=weekly_demand,
    )
