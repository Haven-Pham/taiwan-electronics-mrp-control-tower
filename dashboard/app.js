/* Taiwan Electronics MRP, Clear-to-Build (齊料率) & E&O (呆滯料) Control Tower
   Zero external CDN dependencies — pure responsive SVG charts + live filters + EN/繁中 i18n. */
(function () {
  "use strict";

  const I18N = {
    en: {
      eyebrow: "Taiwan Electronics Supply Chain · Interactive Control Tower",
      title: "MRP, Clear-to-Build (齊料率) & E&O (呆滯料) Control Tower",
      lede: "Official MOEA Taiwan electronics export-order and inventory-ratio cycles (2019–2026) paired with a seeded Northern Taiwan industrial electronics ERP plant (6 FGs, 12 SAs, 60 RMs, 18 suppliers, snapshot 2026-09-28).",
      themeBtn: "Dark mode",
      themeBtnLight: "Light mode",
      navMacro: "1. MOEA Cycle",
      navCtb: "2. CTB & Gating ICs",
      navMrp: "3. PO Action Queue",
      navSup: "4. Supplier & Safety Stock",
      navEo: "5. E&O Aging",
      navSim: "6. Policy & 20-Seed Stress",
      navDay: "Daily checklist",
      hMacro: "1. Real Taiwan MOEA Electronics Cycle (2019–2026)",
      cMacroOrders: "MOEA Monthly Export Orders (US$ Billion)",
      cMacroInv: "MOEA Manufacturing Inventory Ratio / 存貨率 (%)",
      hCtb: "2. Clear-to-Build (工單齊料率) & Bottleneck Allocation",
      lblCtbPolicy: "Allocation policy:",
      lblWoStatus: "WO status:",
      cCtbCompare: "Allocation Rule Comparison (Zero Extra Spend)",
      cGating: "Top 4 Primary Gating ICs (100% of Primary Blocked Revenue)",
      hMrp: "3. 16-Week MRP Action Queue & MOQ Rounding Overhead",
      cActionCounts: "102 ERP Action Messages by Type",
      cMoqSpend: "16-Week Planned Spend vs. MOQ Rounding Excess (NT$M)",
      lblActionType: "Action:",
      lblCommodity: "Commodity:",
      hSup: "4. Supplier OTD Scorecard & Safety-Stock Unreliability Penalty",
      cSupScatter: "18 Suppliers: Lead-Time Drift (Weeks) vs. Empirical OTD (%)",
      cSsDecomp: "95%-Service Safety Stock: Demand vs. Supplier Penalty (NT$M)",
      cSupTable: "Supplier Performance Scorecard (2,193 Closed POs)",
      hEo: "5. Excess & Obsolete Inventory (呆滯料 E&O) & Cash Recovery",
      cEoAging: "Inventory Value & E&O Reserve by Aging Bucket (NT$M)",
      cEoRoot: "SLOB (>180d) Root-Cause Attribution (NT$M)",
      cEoTable: "Top Slow-Moving & Obsolete Items (SLOB > 180 Days)",
      hSim: "6. 156-Week Policy Trade-Off & 20-Seed Stress-Test Robustness",
      lblScenario: "Stress scenario:",
      scBase: "Baseline MOEA Cycle",
      scSurge: "+25% Demand Surge",
      scShock: "+3w IC Lead-Time Shock",
      cRobust: "20-Seed Paired CRN Robustness (P4 − P3, 95% CI)",
      hAssump: "Model Assumptions & Limitations (Explicit Disclosure)",
      footText: "Data sources: MOEA Department of Statistics (data.gov.tw IDs 16361, 16362, 16367, 16368) + seeded Northern Taiwan ERP plant model. Reconciled in Python & DuckDB SQL.",
      assumptions: [
        "Free expediting in dynamic policies: P3 (109 POs) and P4 (69 POs) trim 1 week off deliveries >3 weeks late with no air-freight premium charged; P3's fill advantage over P1/P2 is an upper bound.",
        "Lost-sales demand model (no backlog): unfilled weekly orders count as lost revenue; in industrial B2B electronics this represents an upper bound (revenue at risk / delayed).",
        "Priority-blind baseline sequencing: 156-week simulator P1/P2 sequences by FG item-ID order, whereas 16-week CTB snapshot uses chronological booking-order FIFO.",
        "Uncosted MOQ & supplier programme: P4's 45% MOQ cut (PAS MOQ >= 1,000) and 35% LT drift/sigma reduction on 3 US/EU IC suppliers exclude PO admin and supplier-development costs.",
        "Single plant, material-only CTB: sub-assembly/final-assembly machine and labour capacities are unconstrained."
      ]
    },
    zh: {
      eyebrow: "台灣電子製造供應鏈 · 互動式生管物控戰情室",
      title: "台灣電子業 MRP、工單齊料率 (CTB) 與呆滯料 (E&O) 戰情室",
      lede: "結合經濟部統計處真實官方數據（2019–2026 外銷訂單與製造業存貨率）與北台灣工業電子廠可重現 ERP 模型（6項成品、12組半成品、60項料件、18家供應商，快照基準日 2026-09-28）。",
      themeBtn: "深色模式",
      themeBtnLight: "淺色模式",
      navMacro: "1. 經濟部景氣循環",
      navCtb: "2. 齊料率與瓶頸料",
      navMrp: "3. 採購行動清單",
      navSup: "4. 供應商交期與安全庫存",
      navEo: "5. 呆滯料帳齡",
      navSim: "6. 策略模擬與20組壓力測試",
      navDay: "每日工作清單",
      hMacro: "1. 台灣電子業真實景氣循環（經濟部統計處 2019–2026）",
      cMacroOrders: "每月外銷訂單金額（十億美元）",
      cMacroInv: "製造業存貨率（%）— 26電子零組件 vs. 27電腦電子光學",
      hCtb: "2. 工單齊料率 (CTB) 與缺料分貨策略比較",
      lblCtbPolicy: "分貨策略：",
      lblWoStatus: "工單狀態：",
      cCtbCompare: "三種分貨規則比較（不增加採購預算）",
      cGating: "前四大關鍵瓶頸 IC（佔主要卡關營收 100%）",
      hMrp: "3. 16 週 MRP 採購行動清單 (Action Messages) 與 MOQ 溢買分析",
      cActionCounts: "102 筆 ERP 採購異常與行動建議分佈",
      cMoqSpend: "16 週計畫採購金額 vs. MOQ 最小訂購量溢買（百萬新台幣）",
      lblActionType: "行動類型：",
      lblCommodity: "料件類別：",
      hSup: "4. 供應商準交率 (OTD) 評分卡與安全庫存交期懲罰",
      cSupScatter: "18 家供應商：交期偏移（週）vs. 實際準交率 OTD（%）",
      cSsDecomp: "95% 服務水準安全庫存拆解：需求波動 vs. 供應商交期不穩（百萬新台幣）",
      cSupTable: "供應商績效評分表（2,193 筆歷史結案 PO）",
      hEo: "5. 呆滯料 (E&O / SLOB) 帳齡結構與現金回收槓桿",
      cEoAging: "各帳齡區間庫存金額與呆滯料提列準備（百萬新台幣）",
      cEoRoot: "呆滯料（>180天）成因歸屬（百萬新台幣）",
      cEoTable: "前 25 大呆滯與慢動料明細（>180天）",
      hSim: "6. 156 週策略權衡與 20 組隨機情境壓力測試",
      lblScenario: "壓力測試情境：",
      scBase: "基準 MOEA 景氣循環",
      scSurge: "需求暴增 +25%",
      scShock: "IC 全體交期拉長 +3 週",
      cRobust: "20 組配對 CRN 穩健度檢定（P4 − P3，95% 信賴區間）",
      hAssump: "模型假設與研究限制（透明揭露）",
      footText: "資料來源：經濟部統計處開放資料（data.gov.tw 編號 16361、16362、16367、16368）＋ 北台灣電子廠可重現 ERP 模型，Python 與 DuckDB SQL 雙重勾稽驗證。",
      assumptions: [
        "動態策略未計入急單空運費：P3（109筆）與 P4（69筆）對延遲超過 3 週之 PO 縮短 1 週交期，但未扣除加急運費，因此 P3 對 P1/P2 之缺料改善幅度為上界估計。",
        "缺貨流失假設（無積欠遞延）：單週未滿足需求以營收損失計算；實務上工業 B2B 多為延遲交貨（backlog），故「損失營收」應解讀為「風險/遞延營收上界」。",
        "基準線排程差異：156 週動態模擬中 P1/P2 採料號順序（priority-blind），16 週靜態 CTB 快照則採真實接單時序 FIFO。",
        "MOQ 與供應商改善專案未計專案成本：P4 對高 MOQ 被動元件降幅 45% 與 3 家歐美 IC 廠交期變異降幅 35%，未扣除額外下單作業費或供應商輔導成本。",
        "單廠區純物料齊料：未納入 SMT/組裝產線產能限制，CTB 僅評估物料可用性。"
      ]
    }
  };

  let state = {
    lang: "en",
    theme: "light",
    ctbPolicy: "bottleneck_throughput",
    woStatus: "ALL",
    actionType: "ALL",
    actionComm: "ALL",
    scenario: "Baseline_MOEA_Cycle",
    data: null
  };

  const fmtM = (v) => "NT$" + (v / 1e6).toFixed(2) + "M";
  const fmtK = (v) => "NT$" + Math.round(v / 1e3).toLocaleString() + "K";
  const fmtInt = (v) => Math.round(v).toLocaleString();
  const cssVar = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

  function applyI18n() {
    const dict = I18N[state.lang];
    document.documentElement.lang = state.lang === "zh" ? "zh-Hant" : "en";
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.textContent = dict[k];
    });
    document.getElementById("btn-theme").textContent =
      state.theme === "dark" ? dict.themeBtnLight : dict.themeBtn;
    document.getElementById("btn-en").setAttribute("aria-pressed", String(state.lang === "en"));
    document.getElementById("btn-zh").setAttribute("aria-pressed", String(state.lang === "zh"));

    const ul = document.getElementById("assumptions-list");
    ul.innerHTML = dict.assumptions.map((t) => `<li>${t}</li>`).join("");
  }

  function renderKpis() {
    const k = state.data.kpis;
    const zh = state.lang === "zh";
    const cards = [
      {
        label: zh ? "經濟部電子產品外銷訂單 (2026-10)" : "MOEA Electronic Orders (Oct 2026)",
        value: `US$${(k.moea.latest_eo_elec_usd_m / 1000).toFixed(1)}B`,
        sub: zh ? `27類存貨率 9月回升至 ${k.moea.inv_ratio_27_latest_month_pct.toFixed(1)}%（觀察訊號）` : `Ind.27 Inv. ticked to ${k.moea.inv_ratio_27_latest_month_pct.toFixed(1)}% in Sep (watch)`,
        cls: ""
      },
      {
        label: zh ? "TOC 齊料率 unlocked 營收 (16週)" : "TOC Unlocked Revenue (16-Week Book)",
        value: `${k.ctb_toc_throughput.revenue_ctb_rate_pct.toFixed(2)}%`,
        sub: zh ? `較 FIFO 多釋放 +${fmtM(k.ctb_toc_revenue_lift_ntd)}（零額外採購）` : `+${fmtM(k.ctb_toc_revenue_lift_ntd)} vs FIFO (zero extra spend)`,
        cls: "good"
      },
      {
        label: zh ? "ERP 採購異常行動訊息 (16週)" : "ERP Action Messages (16-Week Horizon)",
        value: `${k.mrp.total_action_messages}`,
        sub: zh ? `52 逾期新單 · 16 提前催料 · 2 取消ECO單` : `52 past-due · 16 pull-in · 2 cancel ECO`,
        cls: "alert"
      },
      {
        label: zh ? "供應商不穩造成之安全庫存成本" : "Safety Stock Driven by Supplier LT Risk",
        value: `${k.supplier_and_ss.ss_supplier_penalty_share_pct.toFixed(1)}%`,
        sub: zh ? `${fmtM(k.supplier_and_ss.ss_supplier_penalty_ntd)} / ${fmtM(k.supplier_and_ss.ss_full_empirical_ntd)} · 整體 OTD ${k.supplier_and_ss.overall_otd_pct.toFixed(1)}%` : `${fmtM(k.supplier_and_ss.ss_supplier_penalty_ntd)} of ${fmtM(k.supplier_and_ss.ss_full_empirical_ntd)} · OTD ${k.supplier_and_ss.overall_otd_pct.toFixed(1)}%`,
        cls: "alert"
      },
      {
        label: zh ? "呆滯料 SLOB (>180天) 佔比" : "SLOB Inventory (>180 Days) Share",
        value: `${k.eo.slob_180d_share_pct.toFixed(1)}%`,
        sub: zh ? `${fmtM(k.eo.slob_180d_value_ntd)} · 需提列準備 ${fmtM(k.eo.eo_reserve_ntd)}` : `${fmtM(k.eo.slob_180d_value_ntd)} · Reserve ${fmtM(k.eo.eo_reserve_ntd)}`,
        cls: "alert"
      },
      {
        label: zh ? "20組隨機模擬：P4 vs P3 權衡" : "20-Seed Frontier: P4 vs. P3 Trade-Off",
        value: `${k.seed_robustness_p3_vs_p4.Baseline_MOEA_Cycle.p4_minus_p3_dio_mean.toFixed(2)} DIO`,
        sub: zh ? `週轉天數更精實，代價為滿足率 ${k.seed_robustness_p3_vs_p4.Baseline_MOEA_Cycle.p4_minus_p3_fill_pp_mean.toFixed(2)} pp` : `Leaner DIO at ${k.seed_robustness_p3_vs_p4.Baseline_MOEA_Cycle.p4_minus_p3_fill_pp_mean.toFixed(2)} pp fill trade-off`,
        cls: "good"
      }
    ];
    document.getElementById("kpi-strip").innerHTML = cards
      .map((c) => `<div class="kpi ${c.cls}"><span class="label">${c.label}</span><span class="value">${c.value}</span><span class="sub">${c.sub}</span></div>`)
      .join("");

    document.getElementById("real-vs-assumed-note").textContent = zh
      ? `透明邊界聲明：MOEA 外銷訂單（截至 ${k.moea_latest_orders_ym}）與製造業存貨率（截至 ${k.moea_latest_inventory_ym}）為政府真實統計；廠內 BOM/工單/PO/庫存為可重現 ERP 模擬廠區（seed=2026，快照日 ${k.as_of_date}）。`
      : `Real vs. Modelled boundary: MOEA export orders (through ${k.moea_latest_orders_ym}) and inventory ratios (through ${k.moea_latest_inventory_ym}) are real official statistics; factory BOM/WO/PO/lots are a reproducible seeded ERP model (seed=2026, snapshot ${k.as_of_date}).`;
  }

  function renderTakeaways() {
    const k = state.data.kpis;
    const zh = state.lang === "zh";
    document.getElementById("takeaway-macro").textContent = zh
      ? `2023 年台灣電子零組件存貨率平均衝上 ${k.moea.inv_ratio_26_avg_2023_pct}%，隨後 2024–2026 AI 浪潮將 27 類生產推升 3.4 倍、存貨率壓低至 ${k.moea.inv_ratio_27_avg_2026ytd_pct}%。值得警戒：2026 年 9 月 27 類生產單月大跌 −22.6%、存貨率自 ${k.moea.inv_ratio_27_prev_month_pct.toFixed(1)}% 回升至 ${k.moea.inv_ratio_27_latest_month_pct.toFixed(1)}%（單月觀察訊號，非已確認反轉）。`
      : `Taiwan's real electronics cycle swung from a 2023 inventory glut (Ind. 26 avg ${k.moea.inv_ratio_26_avg_2023_pct}%) to a 2024–2026 AI surge (Ind. 27 production 3.4×, inventory ratio down to ${k.moea.inv_ratio_27_avg_2026ytd_pct}%). Watch signal: in Sep 2026, Ind. 27 production fell −22.6% MoM while its inventory ratio ticked up from ${k.moea.inv_ratio_27_prev_month_pct.toFixed(1)}% to ${k.moea.inv_ratio_27_latest_month_pct.toFixed(1)}% even as Oct orders hit a record.`;

    const pol = state.data.ctb_policy_comparison.find((r) => r.policy === state.ctbPolicy);
    document.getElementById("takeaway-ctb").textContent = zh
      ? `在完全相同庫存與在途 PO 下，TOC 瓶頸產出分貨可釋放 ${fmtM(k.ctb_toc_throughput.revenue_unlocked_ntd)}（較 FIFO 多 +${fmtM(k.ctb_toc_revenue_lift_ntd)}），僅 4 顆關鍵 IC 卡住 100% 主要缺料營收（每加急 1 元撬動 11.39–18.66 元營收）。目前檢視：${pol.policy}（齊料率 ${pol.revenue_ctb_rate_pct.toFixed(2)}%，Tier-1 ${pol.tier1_revenue_ctb_pct.toFixed(2)}%）。`
      : `On the exact same supply pool, Theory-of-Constraints (TOC) allocation unlocks ${fmtM(k.ctb_toc_throughput.revenue_unlocked_ntd)} (+${fmtM(k.ctb_toc_revenue_lift_ntd)} vs. FIFO) with zero extra spend. Just 4 primary gating ICs drive 100% of primary blocked revenue (11.39×–18.66× leverage per NT$1 expedited). Viewing: ${pol.policy} (${pol.revenue_ctb_rate_pct.toFixed(2)}% revenue CTB, ${pol.tier1_revenue_ctb_pct.toFixed(2)}% Tier-1).`;

    document.getElementById("takeaway-mrp").textContent = zh
      ? `景氣急升後廠內 34/60 項料件在 16 週內將出現淨缺料，系統產生 ${k.mrp.total_action_messages} 筆行動訊息（含 2 筆應立即取消的舊世代 ECO PO 與 20 筆可展延 Push-out 釋放現金）。此外，MOQ 最小訂購量取整佔去 16 週計畫採購金額的 ${k.mrp.moq_excess_share_pct.toFixed(1)}%（${fmtM(k.mrp.moq_excess_spend_ntd)}）。`
      : `Post-surge demand triggers projected shortages on 34 of 60 components within 16 weeks, generating ${k.mrp.total_action_messages} ERP action messages (including 2 immediate ECO cancellations and 20 cash-saving push-outs). MOQ and order-multiple rounding alone account for ${k.mrp.moq_excess_share_pct.toFixed(1)}% (${fmtM(k.mrp.moq_excess_spend_ntd)}) of planned spend.`;

    document.getElementById("takeaway-sup").textContent = zh
      ? `2,193 筆歷史結案 PO 顯示整體準交率為 ${k.supplier_and_ss.overall_otd_pct.toFixed(2)}%，5 家歐美韓長交期 IC 供應商屬高風險（Critical）。將 95% 服務水準安全庫存（${fmtM(k.supplier_and_ss.ss_full_empirical_ntd)}）拆解後，高達 ${k.supplier_and_ss.ss_supplier_penalty_share_pct.toFixed(1)}%（${fmtM(k.supplier_and_ss.ss_supplier_penalty_ntd)}）純粹用來吸收供應商交期偏移與波動。`
      : `Across 2,193 historical closed POs, overall OTD is ${k.supplier_and_ss.overall_otd_pct.toFixed(2)}% with 5 Critical long-lead-time IC suppliers. Decomposing the 95%-service safety stock (${fmtM(k.supplier_and_ss.ss_full_empirical_ntd)}) proves ${k.supplier_and_ss.ss_supplier_penalty_share_pct.toFixed(1)}% (${fmtM(k.supplier_and_ss.ss_supplier_penalty_ntd)}) exists purely to absorb supplier lead-time unreliability rather than demand volatility.`;

    document.getElementById("takeaway-eo").textContent = zh
      ? `總庫存 ${fmtM(k.eo.total_inventory_value_ntd)} 中有 ${k.eo.slob_180d_share_pct.toFixed(1)}%（${fmtM(k.eo.slob_180d_value_ntd)}）帳齡超過 180 天，需提列 ${fmtM(k.eo.eo_reserve_ntd)} 呆滯料準備。立即執行三項槓桿（取消 ECO PO、跨 BOM 替代、高 MOQ 被動元件議價）可立即避損與回收超過 NT$1.51M。`
      : `${k.eo.slob_180d_share_pct.toFixed(1)}% (${fmtM(k.eo.slob_180d_value_ntd)}) of on-hand inventory is aged over 180 days, requiring ${fmtM(k.eo.eo_reserve_ntd)} in E&O reserve. Three concrete levers — cancelling 2 stale ECO POs, cross-BOM substitution (RM-ECO-003 → RM-IC-011), and renegotiating high-MOQ passives — unlock over NT$1.51M immediately.`;

    document.getElementById("takeaway-sim").textContent = zh
      ? `跨 20 組配對隨機情境檢定顯示明確的「服務水準 vs. 週轉天數」前緣權衡：P3（動態 MRP + TOC 齊料）最大化營收滿足率（基準均值 96.71%）；P4（縮減 IC 交期與 MOQ）在所有情境下均穩定省下 2.7–2.8 天 DIO，代價為平均低 0.39–0.65 pp 滿足率（P4 並非在兩軸同時支配 P3）。`
      : `Across 20 paired CRN supply scenarios, P3 and P4 sit on distinct points of the service-vs.-working-capital frontier: P3 maximises revenue fill rate (96.71% baseline mean), while P4 consistently runs 2.7–2.8 fewer DIO days across every stress scenario at a 0.39–0.65 pp fill trade-off (P4 does not dominate P3 on both axes).`;
  }

  function svgLineChart(elId, rows, series, yLabel, yMin, yMax) {
    const W = 540, H = 250, pad = { t: 18, r: 16, b: 32, l: 46 };
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const valid = rows.filter((r) => series.some((s) => r[s.key] != null));
    const n = valid.length;
    const xPos = (i) => pad.l + (i / Math.max(n - 1, 1)) * iw;
    const yPos = (v) => pad.t + ih - ((v - yMin) / (yMax - yMin)) * ih;

    let grid = "";
    for (let g = 0; g <= 4; g++) {
      const val = yMin + (g / 4) * (yMax - yMin);
      const y = yPos(val);
      grid += `<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="${cssVar("--line")}" stroke-width="1"/>`;
      grid += `<text x="${pad.l - 6}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="${cssVar("--soft")}">${val.toFixed(0)}</text>`;
    }
    let xticks = "";
    valid.forEach((r, i) => {
      if (r.ym.endsWith("-01")) {
        const x = xPos(i);
        xticks += `<text x="${x}" y="${H - 10}" text-anchor="middle" font-size="10.5" fill="${cssVar("--soft")}">${r.ym.slice(0, 4)}</text>`;
      }
    });

    // 2023 destocking highlight band
    const i23s = valid.findIndex((r) => r.ym === "2023-01");
    const i23e = valid.findIndex((r) => r.ym === "2023-12");
    let band = "";
    if (i23s >= 0 && i23e > i23s) {
      band = `<rect x="${xPos(i23s)}" y="${pad.t}" width="${xPos(i23e) - xPos(i23s)}" height="${ih}" fill="rgba(192,57,43,0.08)"/>`;
    }

    let paths = "";
    series.forEach((s) => {
      let d = "";
      valid.forEach((r, i) => {
        if (r[s.key] == null) return;
        const v = s.scale ? r[s.key] * s.scale : r[s.key];
        d += (d ? " L" : "M") + `${xPos(i).toFixed(1)},${yPos(v).toFixed(1)}`;
      });
      paths += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width || 2.2}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ""}/>`;
    });

    document.getElementById(elId).innerHTML = `
      <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${yLabel}">
        ${band}${grid}${xticks}${paths}
        <text x="${pad.l}" y="12" font-size="10.5" fill="${cssVar("--soft")}">${yLabel}</text>
      </svg>`;
  }

  function svgHBar(elId, items, valFmt) {
    const W = 540, rowH = 34, pad = { t: 10, r: 132, b: 14, l: 155 };
    const H = pad.t + pad.b + items.length * rowH;
    const iw = W - pad.l - pad.r;
    const maxV = Math.max(...items.map((d) => d.value), 1);
    let body = "";
    items.forEach((d, i) => {
      const y = pad.t + i * rowH;
      const bw = (d.value / maxV) * iw;
      body += `<text x="${pad.l - 8}" y="${y + 18}" text-anchor="end" font-size="11.5" fill="${cssVar("--ink")}">${d.label}</text>`;
      body += `<rect x="${pad.l}" y="${y + 4}" width="${Math.max(bw, 2)}" height="20" rx="4" fill="${d.color}"/>`;
      body += `<text x="${pad.l + bw + 6}" y="${y + 18}" font-size="11" font-weight="700" fill="${cssVar("--ink")}">${valFmt(d)}</text>`;
    });
    document.getElementById(elId).innerHTML = `<svg viewBox="0 0 ${W} ${H}">${body}</svg>`;
  }

  function svgStackedVBar(elId, items, s1Key, s2Key, c1, c2, l1, l2, scale) {
    const W = 540, H = 240, pad = { t: 22, r: 16, b: 36, l: 48 };
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const maxV = Math.max(...items.map((d) => (d[s1Key] + d[s2Key]) * scale), 1) * 1.18;
    const yPos = (v) => pad.t + ih - (v / maxV) * ih;
    const slot = iw / Math.max(items.length, 1);
    const bw = Math.min(48, slot * 0.56);

    let grid = "";
    for (let g = 0; g <= 4; g++) {
      const v = (g / 4) * maxV;
      const y = yPos(v);
      grid += `<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="${cssVar("--line")}"/>`;
      grid += `<text x="${pad.l - 6}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="${cssVar("--soft")}">${v.toFixed(1)}</text>`;
    }

    let bars = "";
    items.forEach((d, i) => {
      const cx = pad.l + (i + 0.5) * slot;
      const v1 = d[s1Key] * scale;
      const v2 = d[s2Key] * scale;
      const y1 = yPos(v1), h1 = yPos(0) - y1;
      const y2 = yPos(v1 + v2), h2 = y1 - y2;
      bars += `<rect x="${cx - bw / 2}" y="${y1}" width="${bw}" height="${Math.max(h1, 0)}" fill="${c1}"/>`;
      bars += `<rect x="${cx - bw / 2}" y="${y2}" width="${bw}" height="${Math.max(h2, 0)}" fill="${c2}"/>`;
      bars += `<text x="${cx}" y="${y2 - 5}" text-anchor="middle" font-size="10.5" font-weight="700" fill="${cssVar("--ink")}">${(v1 + v2).toFixed(1)}M</text>`;
      bars += `<text x="${cx}" y="${H - 14}" text-anchor="middle" font-size="11" fill="${cssVar("--ink")}">${d.label}</text>`;
    });

    const leg = `<g font-size="10.5" fill="${cssVar("--soft")}">
      <rect x="${pad.l}" y="4" width="10" height="10" fill="${c1}"/><text x="${pad.l + 14}" y="13">${l1}</text>
      <rect x="${pad.l + 150}" y="4" width="10" height="10" fill="${c2}"/><text x="${pad.l + 164}" y="13">${l2}</text>
    </g>`;
    document.getElementById(elId).innerHTML = `<svg viewBox="0 0 ${W} ${H}">${grid}${bars}${leg}</svg>`;
  }

  function renderMacro() {
    const rows = state.data.moea_monthly;
    const navy = cssVar("--accent"), teal = cssVar("--teal"), red = cssVar("--red"), amber = cssVar("--amber"), muted = cssVar("--muted");
    svgLineChart("chart-moea-orders", rows, [
      { key: "eo_elec_usd_m", color: navy, scale: 1 / 1000, width: 2.4 },
      { key: "eo_ict_usd_m", color: teal, scale: 1 / 1000, width: 2.0, dash: "5,3" }
    ], "US$ Billion", 0, 60);
    document.getElementById("legend-moea-orders").innerHTML =
      `<span><i class="swatch" style="background:${navy}"></i>${state.lang === "zh" ? "電子產品外銷訂單" : "Electronic Products"}</span>
       <span><i class="swatch" style="background:${teal}"></i>${state.lang === "zh" ? "資通信產品外銷訂單" : "ICT Products"}</span>
       <span><i class="swatch" style="background:rgba(192,57,43,0.2)"></i>${state.lang === "zh" ? "2023 去庫存期" : "2023 Destocking"}</span>`;

    svgLineChart("chart-moea-inv", rows.filter((r) => r.inv_ratio_26 != null), [
      { key: "inv_ratio_26", color: red, width: 2.3 },
      { key: "inv_ratio_27", color: amber, width: 2.3 },
      { key: "inv_ratio_c", color: muted, width: 1.4, dash: "3,3" }
    ], "Inventory Ratio (%)", 35, 110);
    document.getElementById("legend-moea-inv").innerHTML =
      `<span><i class="swatch" style="background:${red}"></i>26 ${state.lang === "zh" ? "電子零組件" : "Elec. Components"}</span>
       <span><i class="swatch" style="background:${amber}"></i>27 ${state.lang === "zh" ? "電腦電子光學" : "Comp/Elec/Optical"}</span>
       <span><i class="swatch" style="background:${muted}"></i>C ${state.lang === "zh" ? "整體製造業" : "Total Mfg."}</span>`;
  }

  function renderCtb() {
    document.querySelectorAll("[data-ctb]").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-ctb") === state.ctbPolicy));
    });
    const comp = state.data.ctb_policy_comparison;
    const navy = cssVar("--accent"), teal = cssVar("--teal"), red = cssVar("--red");

    // Grouped vertical bars: Total Revenue CTB % vs Tier-1 CTB %
    const W = 540, H = 235, pad = { t: 24, r: 16, b: 36, l: 44 };
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const yMin = 35, yMax = 58;
    const yPos = (v) => pad.t + ih - ((v - yMin) / (yMax - yMin)) * ih;
    let grid = "";
    for (let v = 40; v <= 55; v += 5) {
      const y = yPos(v);
      grid += `<line x1="${pad.l}" y1="${y}" x2="${W - pad.r}" y2="${y}" stroke="${cssVar("--line")}"/>`;
      grid += `<text x="${pad.l - 6}" y="${y + 4}" text-anchor="end" font-size="10.5" fill="${cssVar("--soft")}">${v}%</text>`;
    }
    const labels = { fifo: "FIFO", tier1_priority: "Tier-1 Priority", bottleneck_throughput: "TOC Throughput" };
    const slot = iw / comp.length, bw = 38;
    let bars = "";
    comp.forEach((r, i) => {
      const cx = pad.l + (i + 0.5) * slot;
      const hi = r.policy === state.ctbPolicy ? 1 : 0.55;
      const y1 = yPos(r.revenue_ctb_rate_pct), y2 = yPos(r.tier1_revenue_ctb_pct);
      bars += `<rect x="${cx - bw - 3}" y="${y1}" width="${bw}" height="${yPos(yMin) - y1}" rx="3" fill="${navy}" opacity="${hi}"/>`;
      bars += `<text x="${cx - bw / 2 - 3}" y="${y1 - 5}" text-anchor="middle" font-size="10.5" font-weight="700" fill="${cssVar("--ink")}">${r.revenue_ctb_rate_pct.toFixed(1)}%</text>`;
      bars += `<rect x="${cx + 3}" y="${y2}" width="${bw}" height="${yPos(yMin) - y2}" rx="3" fill="${teal}" opacity="${hi}"/>`;
      bars += `<text x="${cx + bw / 2 + 3}" y="${y2 - 5}" text-anchor="middle" font-size="10.5" font-weight="700" fill="${cssVar("--ink")}">${r.tier1_revenue_ctb_pct.toFixed(1)}%</text>`;
      bars += `<text x="${cx}" y="${H - 12}" text-anchor="middle" font-size="11.5" font-weight="${r.policy === state.ctbPolicy ? "700" : "500"}" fill="${cssVar("--ink")}">${labels[r.policy]}</text>`;
    });
    const leg = `<g font-size="10.5" fill="${cssVar("--soft")}">
      <rect x="${pad.l}" y="5" width="10" height="10" fill="${navy}"/><text x="${pad.l + 14}" y="14">${state.lang === "zh" ? "總營收齊料率" : "Total Revenue CTB %"}</text>
      <rect x="${pad.l + 150}" y="5" width="10" height="10" fill="${teal}"/><text x="${pad.l + 164}" y="14">Tier-1 ${state.lang === "zh" ? "大客戶齊料率" : "Customer CTB %"}</text>
    </g>`;
    document.getElementById("chart-ctb-compare").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${grid}${bars}${leg}</svg>`;

    // Primary Gating ICs
    const gating = state.data.ctb_gating[state.ctbPolicy] || [];
    svgHBar(
      "chart-gating",
      gating.map((g) => ({
        label: `${g.rm_item_id} (${g.supplier_id})`,
        value: g.primary_blocked_revenue_ntd / 1e6,
        roi: g.revenue_per_ntd_expedite,
        color: red
      })),
      (d) => `NT$${d.value.toFixed(1)}M (${d.roi.toFixed(1)}×)`
    );

    // Work orders table
    let wos = state.data.ctb_work_orders[state.ctbPolicy] || [];
    if (state.woStatus !== "ALL") wos = wos.filter((w) => w.ctb_status === state.woStatus);
    document.getElementById("wo-table-title").textContent =
      (state.lang === "zh" ? "工單齊料明細 — " : "Work-Order CTB Queue — ") +
      `${labels[state.ctbPolicy]} (${wos.length} WOs` +
      (wos.length > 80 ? (state.lang === "zh" ? "，顯示前 80 筆)" : ", showing first 80)") : ")");

    const badge = (st) =>
      st === "Full_CTB" ? '<span class="badge ok">Full</span>' : st === "Partial_CTB" ? '<span class="badge warn">Partial</span>' : '<span class="badge crit">Blocked</span>';
    document.getElementById("table-wo").innerHTML = `
      <table>
        <thead><tr>
          <th class="left">WO ID</th><th>W</th><th class="left">FG</th><th class="left">Customer</th><th>Tier</th>
          <th>Order</th><th>Build</th><th>CTB %</th><th>Status</th><th class="left">Gating IC</th><th>Blocked NT$</th>
        </tr></thead>
        <tbody>${wos.slice(0, 80).map((w) => `<tr>
          <td class="left">${w.wo_id}</td><td>W${w.horizon_week}</td><td class="left">${w.fg_item_id}</td>
          <td class="left">${w.customer_name}</td><td>${w.customer_tier}</td>
          <td>${w.order_qty}</td><td>${w.buildable_qty}</td><td>${w.ctb_pct.toFixed(1)}%</td>
          <td>${badge(w.ctb_status)}</td><td class="left">${w.primary_gating_item || "—"}</td>
          <td>${fmtInt(w.revenue_blocked_ntd)}</td>
        </tr>`).join("")}</tbody>
      </table>`;
  }

  function renderMrp() {
    const acts = state.data.po_actions;
    const red = cssVar("--red"), amber = cssVar("--amber"), navy = cssVar("--accent"), teal = cssVar("--teal"), muted = cssVar("--muted");
    const types = [
      ["PAST_DUE_NEW_PO", red],
      ["PULL_IN_EXPEDITE", amber],
      ["NEW_PO_RELEASE", navy],
      ["PUSH_OUT", teal],
      ["CANCEL_PO", muted]
    ];
    svgHBar(
      "chart-actions",
      types.map(([t, col]) => {
        const sub = acts.filter((a) => a.action_type === t);
        return { label: t, value: sub.length, valM: sub.reduce((s, x) => s + x.value_ntd, 0) / 1e6, color: col };
      }),
      (d) => `${d.value} (NT$${d.valM.toFixed(1)}M)`
    );

    const moq = state.data.moq_by_commodity.map((r) => ({ ...r, label: r.commodity }));
    svgStackedVBar(
      "chart-moq",
      moq,
      "net_spend_ntd",
      "moq_excess_value_ntd",
      navy,
      amber,
      state.lang === "zh" ? "淨需求採購" : "Net Req Spend",
      state.lang === "zh" ? "MOQ 溢買" : "MOQ Excess",
      1 / 1e6
    );

    let filt = acts;
    if (state.actionType !== "ALL") filt = filt.filter((a) => a.action_type === state.actionType);
    if (state.actionComm !== "ALL") filt = filt.filter((a) => a.commodity === state.actionComm);
    const sumVal = filt.reduce((s, x) => s + x.value_ntd, 0);
    document.getElementById("action-filter-summary").textContent =
      state.lang === "zh" ? `顯示 ${filt.length} 筆 · 總金額 ${fmtM(sumVal)}` : `Showing ${filt.length} messages · Value ${fmtM(sumVal)}`;

    const uBadge = (u) => u === "Critical" ? '<span class="badge crit">Critical</span>' : u === "High" ? '<span class="badge warn">High</span>' : '<span class="badge info">Medium</span>';
    document.getElementById("table-actions").innerHTML = `
      <table>
        <thead><tr>
          <th class="left">Action</th><th>Urgency</th><th class="left">Item</th><th>Comm.</th><th class="left">Supplier</th>
          <th class="left">PO</th><th>Qty</th><th>Value NT$</th><th class="left">Planner Reason</th>
        </tr></thead>
        <tbody>${filt.map((a) => `<tr>
          <td class="left"><strong>${a.action_type}</strong></td><td>${uBadge(a.urgency)}</td>
          <td class="left">${a.item_id}</td><td>${a.commodity}</td><td class="left">${a.supplier_id}</td>
          <td class="left">${a.po_id}</td><td>${fmtInt(a.qty)}</td><td>${fmtInt(a.value_ntd)}</td>
          <td class="left wrap reason">${a.reason}</td>
        </tr>`).join("")}</tbody>
      </table>`;
  }

  function renderSuppliers() {
    const sups = state.data.suppliers;
    const red = cssVar("--red"), amber = cssVar("--amber"), teal = cssVar("--teal"), navy = cssVar("--accent");
    const W = 540, H = 250, pad = { t: 18, r: 22, b: 36, l: 44 };
    const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
    const xMin = -0.3, xMax = Math.max(...sups.map((s) => s.lt_drift_wk), 3.6) + 0.4;
    const yMin = 30, yMax = 100;
    const xPos = (v) => pad.l + ((v - xMin) / (xMax - xMin)) * iw;
    const yPos = (v) => pad.t + ih - ((v - yMin) / (yMax - yMin)) * ih;

    let grid = "";
    for (let yv = 40; yv <= 100; yv += 20) {
      grid += `<line x1="${pad.l}" y1="${yPos(yv)}" x2="${W - pad.r}" y2="${yPos(yv)}" stroke="${cssVar("--line")}"/>`;
      grid += `<text x="${pad.l - 6}" y="${yPos(yv) + 4}" text-anchor="end" font-size="10.5" fill="${cssVar("--soft")}">${yv}%</text>`;
    }
    for (let xv = 0; xv <= 4; xv += 1) {
      grid += `<text x="${xPos(xv)}" y="${H - 12}" text-anchor="middle" font-size="10.5" fill="${cssVar("--soft")}">+${xv}w</text>`;
    }
    grid += `<line x1="${pad.l}" y1="${yPos(82)}" x2="${W - pad.r}" y2="${yPos(82)}" stroke="${cssVar("--muted")}" stroke-dasharray="4,3"/>`;
    grid += `<line x1="${xPos(0.8)}" y1="${pad.t}" x2="${xPos(0.8)}" y2="${H - pad.b}" stroke="${cssVar("--muted")}" stroke-dasharray="4,3"/>`;

    const cMap = { Critical: red, Watch: amber, Reliable: teal };
    let pts = "";
    sups.forEach((s) => {
      const cx = xPos(s.lt_drift_wk), cy = yPos(s.otd_rate_pct);
      const r = Math.max(5.5, Math.min(13, Math.sqrt(s.total_spend_ntd / 1e6) * 0.95));
      pts += `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r.toFixed(1)}" fill="${cMap[s.risk_tier]}" opacity="0.84" stroke="white" stroke-width="1"><title>${s.supplier_id} ${s.supplier_name}: OTD ${s.otd_rate_pct}%, Drift +${s.lt_drift_wk}w, Spend ${fmtM(s.total_spend_ntd)}</title></circle>`;
      if (s.risk_tier === "Critical") {
        pts += `<text x="${cx}" y="${cy - r - 3}" text-anchor="middle" font-size="9.5" font-weight="700" fill="${red}">${s.supplier_id}</text>`;
      }
    });
    document.getElementById("chart-sup-scatter").innerHTML = `<svg viewBox="0 0 ${W} ${H}">${grid}${pts}</svg>`;

    const ss = state.data.ss_by_commodity.map((r) => ({ ...r, label: r.commodity }));
    svgStackedVBar(
      "chart-ss-decomp",
      ss,
      "ss_demand_only_ntd",
      "ss_supplier_penalty_ntd",
      navy,
      red,
      state.lang === "zh" ? "需求波動安全庫存" : "Demand Buffer",
      state.lang === "zh" ? "供應商交期不穩懲罰" : "Supplier LT Penalty",
      1 / 1e6
    );

    const rBadge = (t) => t === "Critical" ? '<span class="badge crit">Critical</span>' : t === "Watch" ? '<span class="badge warn">Watch</span>' : '<span class="badge ok">Reliable</span>';
    document.getElementById("table-suppliers").innerHTML = `
      <table>
        <thead><tr>
          <th class="left">ID</th><th class="left">Supplier</th><th class="left">Region</th><th>Comm.</th>
          <th>Promised LT</th><th>Actual LT</th><th>Drift</th><th>OTD %</th><th>P90 Delay</th><th>3yr Spend</th><th>Risk</th>
        </tr></thead>
        <tbody>${sups.map((s) => `<tr>
          <td class="left"><strong>${s.supplier_id}</strong></td><td class="left">${s.supplier_name}</td>
          <td class="left">${s.region}</td><td>${s.commodity_focus}</td>
          <td>${s.promised_lt_weeks}w</td><td>${s.mean_actual_lt_wk.toFixed(1)}w</td><td>+${s.lt_drift_wk.toFixed(2)}w</td>
          <td>${s.otd_rate_pct.toFixed(1)}%</td><td>${s.p90_delay_days.toFixed(0)}d</td>
          <td>${fmtM(s.total_spend_ntd)}</td><td>${rBadge(s.risk_tier)}</td>
        </tr>`).join("")}</tbody>
      </table>`;
  }

  function renderEo() {
    const eo = state.data.kpis.eo;
    const zh = state.lang === "zh";
    document.getElementById("eo-levers").innerHTML = `
      <div class="lever-card"><strong>${fmtK(eo.avoided_eco_po_ntd)}</strong><span>${zh ? "立即取消 2 筆舊世代 ECO 在途採購單（避免新增呆滯料）" : "Cancel 2 stale ECO open POs (avoided incoming E&O)"}</span></div>
      <div class="lever-card"><strong>${fmtK(eo.cross_bom_sub_recovery_ntd)}</strong><span>${zh ? "工程跨 BOM 料件替代（RM-ECO-003 → RM-IC-011 導入量產）" : "Cross-BOM substitution (RM-ECO-003 → RM-IC-011 active use)"}</span></div>
      <div class="lever-card"><strong>${fmtK(eo.moq_renegotiation_recovery_ntd)}</strong><span>${zh ? "高 MOQ 被動元件議價降幅 50% 釋放之常態庫存" : "50% MOQ reduction on top high-MOQ passive reels"}</span></div>`;

    const navy = cssVar("--accent"), red = cssVar("--red"), amber = cssVar("--amber");
    const ag = state.data.eo_aging;
    const agItems = ag.map((a) => ({
      label: a.aging_bucket.split(" ")[0],
      on_hand: a.inventory_value_ntd - a.eo_reserve_ntd,
      reserve: a.eo_reserve_ntd
    }));
    svgStackedVBar(
      "chart-eo-aging",
      agItems,
      "on_hand",
      "reserve",
      navy,
      red,
      state.lang === "zh" ? "帳面淨值" : "Net Carrying Value",
      state.lang === "zh" ? "呆滯料提列準備" : "E&O Reserve",
      1 / 1e6
    );

    const rc = state.data.eo_root_cause;
    const rcCols = [red, amber, navy];
    svgHBar(
      "chart-eo-root",
      rc.map((r, i) => ({
        label: r.excess_driver,
        value: r.slob_over_180d_value_ntd / 1e6,
        share: r.slob_share_pct,
        color: rcCols[i % rcCols.length]
      })),
      (d) => `NT$${d.value.toFixed(2)}M (${d.share.toFixed(1)}%)`
    );

    document.getElementById("table-eo").innerHTML = `
      <table>
        <thead><tr>
          <th class="left">Item ID</th><th class="left">Name</th><th>Comm.</th><th>ABC-XYZ</th>
          <th>On-Hand</th><th>SLOB &gt;180d NT$</th><th>E&amp;O Reserve</th><th>DOS</th><th class="left">Driver</th>
        </tr></thead>
        <tbody>${state.data.eo_top_items.map((r) => `<tr>
          <td class="left"><strong>${r.item_id}</strong></td><td class="left">${r.item_name}</td>
          <td>${r.commodity}</td><td>${r.abc_xyz}</td><td>${fmtInt(r.on_hand_qty)}</td>
          <td>${fmtInt(r.slob_180d_value_ntd)}</td><td>${fmtInt(r.eo_reserve_ntd)}</td>
          <td>${r.days_of_supply >= 999 ? ">999d" : r.days_of_supply.toFixed(0) + "d"}</td>
          <td class="left">${r.primary_excess_driver}</td>
        </tr>`).join("")}</tbody>
      </table>`;
  }

  function renderSim() {
    document.querySelectorAll("[data-sc]").forEach((b) => {
      b.setAttribute("aria-pressed", String(b.getAttribute("data-sc") === state.scenario));
    });
    const rows = state.data.stress_test.filter((r) => r.scenario === state.scenario);
    const red = cssVar("--red"), navy = cssVar("--accent"), teal = cssVar("--teal");
    const mapLbl = {
      P1_Static_Textbook_MRP: "P1: Static MRP",
      P3_Dynamic_MRP_TOC_CTB: "P3: Dynamic + TOC",
      P4_Supplier_LT_MOQ_Program: "P4: LT & MOQ Prog."
    };
    const mapCol = {
      P1_Static_Textbook_MRP: red,
      P3_Dynamic_MRP_TOC_CTB: navy,
      P4_Supplier_LT_MOQ_Program: teal
    };

    svgHBar(
      "chart-stress",
      rows.map((r) => ({
        label: mapLbl[r.policy] || r.policy,
        value: r.revenue_fill_rate_pct,
        dio: r.dio_days,
        color: mapCol[r.policy] || navy
      })),
      (d) => `${d.value.toFixed(2)}% | ${d.dio.toFixed(1)} DIO`
    );

    const rob = state.data.seed_robustness;
    document.getElementById("table-robust").innerHTML = `
      <table class="compact wrap-head">
        <thead><tr>
          <th class="left">Scenario (n=20)</th><th>P3 Fill</th><th>P4 Fill</th><th>P4−P3 Fill [95% CI]</th>
          <th>P3 DIO</th><th>P4 DIO</th><th>P4−P3 DIO [95% CI]</th>
        </tr></thead>
        <tbody>${rob.map((r) => `<tr style="${r.scenario === state.scenario ? "background:var(--takeaway);font-weight:700;" : ""}">
          <td class="left wrap">${r.scenario.replace(/_/g, " ")}</td>
          <td>${r.p3_fill_mean_pct.toFixed(2)}%</td><td>${r.p4_fill_mean_pct.toFixed(2)}%</td>
          <td>${r.p4_minus_p3_fill_pp_mean.toFixed(2)} pp<br><span class="ci">[${r.p4_minus_p3_fill_pp_ci95_low.toFixed(2)}, ${r.p4_minus_p3_fill_pp_ci95_high.toFixed(2)}]</span></td>
          <td>${r.p3_dio_mean.toFixed(1)}d</td><td>${r.p4_dio_mean.toFixed(1)}d</td>
          <td>${r.p4_minus_p3_dio_mean.toFixed(2)}d<br><span class="ci">[${r.p4_minus_p3_dio_ci95_low.toFixed(2)}, ${r.p4_minus_p3_dio_ci95_high.toFixed(2)}]</span></td>
        </tr>`).join("")}</tbody>
      </table>`;

    const cur = rob.find((r) => r.scenario === state.scenario);
    document.getElementById("robust-note").textContent = state.lang === "zh"
      ? `目前情境（20 組配對測試）：P4 在 ${cur.p4_beats_p3_fill_share_pct.toFixed(0)}% 種子中滿足率勝過 P3，但在 100% 情境均值上穩定降低 ${Math.abs(cur.p4_minus_p3_dio_mean).toFixed(2)} 天 DIO。`
      : `Selected scenario (20 paired seeds): P4 beats P3 on fill in ${cur.p4_beats_p3_fill_share_pct.toFixed(0)}% of seeds, while consistently cutting ${Math.abs(cur.p4_minus_p3_dio_mean).toFixed(2)} DIO days on average.`;
  }

  function renderAll() {
    applyI18n();
    renderKpis();
    renderTakeaways();
    renderMacro();
    renderCtb();
    renderMrp();
    renderSuppliers();
    renderEo();
    renderSim();
  }

  function bindEvents() {
    document.getElementById("btn-en").addEventListener("click", () => { state.lang = "en"; renderAll(); });
    document.getElementById("btn-zh").addEventListener("click", () => { state.lang = "zh"; renderAll(); });
    document.getElementById("btn-theme").addEventListener("click", () => {
      state.theme = state.theme === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", state.theme);
      renderAll();
    });
    document.querySelectorAll("[data-ctb]").forEach((b) => {
      b.addEventListener("click", () => { state.ctbPolicy = b.getAttribute("data-ctb"); renderTakeaways(); renderCtb(); });
    });
    document.getElementById("filter-wo-status").addEventListener("change", (e) => { state.woStatus = e.target.value; renderCtb(); });
    document.getElementById("filter-action-type").addEventListener("change", (e) => { state.actionType = e.target.value; renderMrp(); });
    document.getElementById("filter-action-comm").addEventListener("change", (e) => { state.actionComm = e.target.value; renderMrp(); });
    document.querySelectorAll("[data-sc]").forEach((b) => {
      b.addEventListener("click", () => { state.scenario = b.getAttribute("data-sc"); renderSim(); });
    });
  }

  fetch("data.json")
    .then((r) => r.json())
    .then((data) => {
      state.data = data;
      bindEvents();
      renderAll();
    })
    .catch((err) => {
      document.getElementById("kpi-strip").innerHTML = `<div class="kpi alert"><span class="label">Load error</span><span class="sub">${err}</span></div>`;
    });
})();
