{
  const D = window.WORKDAY;
  const KEY = "mrp-workday";
  const $ = (id) => document.getElementById(id);

  /* ------------------------------------------------------------ words: [English, 繁體中文, Tiếng Việt] */
  const LANGS = ["en", "zh", "vi"];
  const T = {
    title: ["A planner's day", "物控的一天", "Ngày của planner"],
    overview: ["Whole factory", "全廠總覽", "Toàn nhà máy"],
    prev: ["Back", "上一步", "Lùi"], next: ["Next", "下一步", "Tiếp"],
    dark: ["Dark", "深色", "Tối"], light: ["Light", "淺色", "Sáng"],
    own: ["Your own task for this station", "新增這一站的個人事項", "Việc riêng của bạn ở trạm này"],
    add: ["Add", "新增", "Thêm"], remove: ["Remove", "移除", "Xóa"],
    doneTitle: ["All clear", "今日完成", "Xong hết rồi"],
    doneText: ["Every light is green. The truck is leaving.", "全部亮綠燈，貨車出發。", "Mọi đèn đã xanh. Xe hàng đang rời bến."],
    note: ["Ticks are saved in this browser and start fresh each day. Factory numbers come from the modelled plant.",
      "勾選紀錄只存在此瀏覽器，每天重新開始。工廠數字來自模擬廠。",
      "Dấu tick lưu trong trình duyệt này và làm mới mỗi ngày. Số liệu là của nhà máy mô phỏng."],
    tower: ["Open the Control Tower", "開啟控制塔", "Mở Control Tower"],
    sheet: ["Excel or SQL", "Excel 或 SQL", "Excel hoặc SQL"], sap: ["In SAP", "SAP 代碼", "Trong SAP"],
  };
  const say = (v) => (Array.isArray(v) ? v[LANGS.indexOf(S.lang)] : v);
  const ui = {
    count: (i) => [`Station ${i} of 8`, `第 ${i} 站，共 8 站`, `Trạm ${i} trên 8`],
    score: (a, b) => [`${a} of ${b} done`, `完成 ${a}/${b}`, `Xong ${a}/${b}`],
    streak: (n) => [`Full days in a row: ${n}. Last 14 days:`, `連續完成 ${n} 天，最近 14 天：`, `Hoàn thành liên tiếp: ${n} ngày. 14 ngày gần đây:`],
  };

  const STEPS = [
    { name: ["Check the data", "主檔檢查", "Kiểm tra dữ liệu gốc"], short: ["Data", "主檔", "Dữ liệu"],
      why: ["MRP trusts the BOM and lead times. One wrong number spreads to every order.", "MRP 完全依賴 BOM 與交期，一個錯誤會影響所有訂單。", "MRP tin tuyệt đối vào BOM và lead time. Sai một số là sai mọi đơn."],
      tasks: [["New and changed BOMs are loaded", "新增與變更的 BOM 已匯入", "BOM mới và BOM đổi đã được nạp"],
        ["Lead times match what suppliers quote now", "交期與供應商目前報價一致", "Lead time khớp với báo giá hiện tại của NCC"],
        ["Phase-out parts are marked", "停產料已標示", "Mã sắp ngừng đã được đánh dấu"]],
      fact: D.bom_lines, text: ["BOM lines behind the plan", "筆 BOM 支撐整個計畫", "dòng BOM đứng sau kế hoạch"], sheet: "Items, BOM", sap: "MM03, CS03" },
    { name: ["Check stock and open POs", "庫存與在途", "Kiểm tra tồn và PO đang mở"], short: ["Stock", "庫存", "Tồn kho"],
      why: ["You can only plan with what is really on the shelf and really on the way.", "計畫只能依據真正在庫與在途的料。", "Chỉ lập kế hoạch được với hàng thật trên kệ và hàng thật đang về."],
      tasks: [["Count differences are fixed in the system", "盤點差異已調整入帳", "Chênh lệch kiểm kê đã sửa trên hệ thống"],
        ["Late receipts are chased", "逾期未到貨已追料", "Đã hối các lô về trễ"],
        ["Suppliers confirmed their open PO dates", "供應商已確認在途交期", "NCC đã xác nhận ngày giao PO"]],
      fact: D.open_pos, text: ["purchase orders on the way", "張採購單在途", "PO đang trên đường về"], sheet: "Stock_Lots, Open_PO", sap: "MB52, ME2M" },
    { name: ["Run MRP", "執行 MRP", "Chạy MRP"], short: ["MRP", "MRP", "MRP"],
      why: ["The machine compares demand with supply, week by week, for every part.", "系統逐料、逐週比對需求與供給。", "Máy so nhu cầu với nguồn cung, từng tuần, cho từng mã."],
      tasks: [["The planning date is right", "計畫日期正確", "Ngày kế hoạch đúng"],
        ["The run finished without errors", "執行完成且無錯誤", "Chạy xong, không báo lỗi"],
        ["Results are saved with today's date", "結果已依日期存檔", "Đã lưu kết quả kèm ngày"]],
      fact: D.parts, text: [`parts planned over ${D.weeks} weeks`, `個料號，規劃 ${D.weeks} 週`, `mã được tính cho ${D.weeks} tuần`], sheet: "Control: Run MRP", sap: "MD01N, MD02" },
    { name: ["Read the shortages", "看缺料表", "Đọc bảng thiếu hàng"], short: ["Shortages", "缺料", "Thiếu hàng"],
      why: ["Red bars are weeks when the part runs out. Look at the first red week, then the deepest one.", "紅色代表缺料週。先看第一個紅週，再看缺口最大的一週。", "Cột đỏ là tuần hết hàng. Xem tuần đỏ đầu tiên trước, rồi tới tuần thiếu nặng nhất."],
      tasks: [["Sorted by first short week", "已依首次缺料週排序", "Đã xếp theo tuần thiếu đầu tiên"],
        ["Next 4 weeks checked part by part", "未來 4 週逐料檢查", "Đã xem từng mã trong 4 tuần tới"],
        ["Production knows which lines are at risk", "已通知生產有風險的產線", "Đã báo sản xuất chuyền nào có nguy cơ"]],
      fact: D.short_parts, text: ["parts run out if nothing changes", "個料號若不處理將會缺料", "mã sẽ hết nếu không làm gì"], sheet: "Shortage", sap: "MD04" },
    { name: ["Act on purchase orders", "採購行動", "Xử lý đơn mua"], short: ["PO actions", "採購", "Đơn mua"],
      why: ["Three lanes: pull in what is late, push out what is early, cancel what nobody needs.", "三條線：缺的提前，太早的延後，不需要的取消。", "Ba làn: kéo sớm hàng đang thiếu, đẩy lùi hàng về sớm quá, hủy hàng không ai cần."],
      tasks: [["Late items are ordered, with a faster delivery asked", "逾期未開單已下單並要求加急", "Đã đặt các mã trễ và xin giao nhanh"],
        ["Suppliers were asked to pull in", "已請供應商提前交貨", "Đã xin NCC giao sớm"],
        ["Extra orders are pushed out or cancelled", "多餘訂單已延後或取消", "Đơn dư đã đẩy lùi hoặc hủy"]],
      fact: D.actions, text: [`actions: ${D.new_po} new, ${D.pull_in} pull in, ${D.push_out} push out, ${D.cancel} cancel`, `項行動：新單 ${D.new_po}、提前 ${D.pull_in}、延後 ${D.push_out}、取消 ${D.cancel}`, `việc: ${D.new_po} đặt mới, ${D.pull_in} kéo sớm, ${D.push_out} đẩy lùi, ${D.cancel} hủy`], sheet: "PO_Actions", sap: "MD04, ME21N, ME22N" },
    { name: ["Clear work orders to build", "工單齊料", "Duyệt lệnh sản xuất đủ liệu"], short: ["Work orders", "工單", "Lệnh SX"],
      why: ["A product missing one chip cannot ship. Boards with a red gap have to wait.", "少一顆 IC 就不能出貨，有紅色缺口的板子必須等料。", "Thiếu một con chip là không xuất được. Bo có ô đỏ phải chờ."],
      tasks: [["This week's orders have all their parts", "本週工單料已備齊", "Lệnh tuần này đã đủ linh kiện"],
        ["Scarce chips go where they earn the most", "稀缺 IC 優先給產值最高的工單", "Chip khan hiếm dành cho đơn lời nhất"],
        ["Orders that cannot finish are on hold", "無法完工的工單已暫緩", "Lệnh không thể xong đã tạm giữ"]],
      fact: `${Math.round(D.full_ctb_pct)}%`, text: ["of work orders have every part", "的工單料件齊全", "số lệnh có đủ mọi linh kiện"], sheet: "sql/03_ctb_shortage.sql", sap: "CO24" },
    { name: ["Clean up slow stock", "清理呆滯料", "Dọn hàng tồn chậm"], short: ["Slow stock", "呆滯", "Tồn chậm"],
      why: ["Dust on a box is money asleep. Use it, return it or sell it before you buy more.", "積灰的箱子就是沉睡的資金。先用掉、退回或轉賣，再談採購。", "Thùng phủ bụi là tiền đang ngủ. Dùng, trả hoặc bán trước khi mua thêm."],
      tasks: [["Parts over 180 days are reviewed", "超過 180 天的料已檢視", "Đã xem các mã trên 180 ngày"],
        ["New POs for them are stopped", "已停止這些料的新採購", "Đã chặn PO mới cho các mã đó"],
        ["Each one has an owner and a next step", "每項都有負責人與下一步", "Mỗi mã có người phụ trách và bước tiếp"]],
      fact: `${Math.round(D.slow_pct)}%`, text: ["of stock value is over 180 days old", "的庫存金額超過 180 天", "giá trị tồn đã trên 180 ngày"], sheet: "Slow_Moving", sap: "MC46, MC50" },
    { name: ["Report and ship", "回報與出貨", "Báo cáo và xuất hàng"], short: ["Report", "回報", "Báo cáo"],
      why: ["Tell people what changed and what you need from them. Then let the truck go.", "說明今天的變化與需要的協助，然後讓貨車出發。", "Báo mọi người điều gì đã đổi và bạn cần gì. Rồi cho xe chạy."],
      tasks: [["Summary sent: shortages, actions, risks", "已寄出摘要：缺料、行動、風險", "Đã gửi tóm tắt: thiếu hàng, việc đã làm, rủi ro"],
        ["Supplier promises are written down with dates", "供應商承諾與日期已記錄", "Đã ghi lời hứa của NCC kèm ngày"],
        ["Tomorrow's first task is set", "已排定明天的第一件事", "Đã chọn việc đầu tiên cho ngày mai"]],
      fact: `${Math.round(D.otd_pct)}%`, text: ["of past deliveries came on time, so write promises down", "的歷史交貨準時，所以承諾要記下來", "lô hàng cũ về đúng hẹn, nên lời hứa phải ghi lại"], sheet: "sql/04_supplier_otd.sql", sap: "ME61" },
  ];

  /* ------------------------------------------------------------ saved state */
  const S = { lang: "en", theme: "", days: {}, own: {} };
  try {
    const old = JSON.parse(localStorage.getItem(KEY) || "{}");
    for (const k of Object.keys(S)) if (old && typeof old[k] === typeof S[k] && old[k] !== null) S[k] = old[k];
  } catch (e) { /* private mode or damaged data: start fresh */ }
  if (!LANGS.includes(S.lang)) S.lang = "en";
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) { /* still works, just not saved */ } };
  const dayKey = (back = 0) => {
    const d = new Date(); d.setDate(d.getDate() - back);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  };
  let today = dayKey();
  let at = 0;                                   // station in focus
  let zoom = true;

  const tasksOf = (i) => [
    ...STEPS[i].tasks.map((t, n) => ({ id: `${i}.${n}`, text: say(t) })),
    ...(S.own[i] || []).map((t) => ({ ...t, own: true })),
  ];
  const ticked = () => S.days[today]?.done || [];
  const stateOf = (i) => {
    const all = tasksOf(i), n = all.filter((t) => ticked().includes(t.id)).length;
    return n === all.length ? "done" : n ? "some" : "";
  };
  const totals = () => {
    const all = STEPS.flatMap((_, i) => tasksOf(i));
    return [all.filter((t) => ticked().includes(t.id)).length, all.length];
  };
  const record = (done) => {
    S.days[today] = { done, share: 0 };
    const [a, b] = totals();
    S.days[today].share = a / b;                // kept per day, so later changes to the list do not rewrite history
    for (const k of Object.keys(S.days).sort().slice(0, -60)) delete S.days[k];
    save();
  };

  /* ------------------------------------------------------------ isometric drawing */
  const C = 0.866;
  const P = (x, y, z = 0) => [(x - y) * C, (x + y) / 2 - z];
  const pts = (...a) => "M" + a.map((p) => p.map((n) => n.toFixed(1)).join(" ")).join("L") + "Z";
  const shade = (hex, k) => "#" + [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k).toString(16).padStart(2, "0")).join("");
  const path = (d, fill, cls = "") => `<path d="${d}" fill="${fill}"${cls && ` class="${cls}"`}/>`;
  const flat = (x, y, w, d, fill, z = 0, cls = "") => path(pts(P(x, y, z), P(x + w, y, z), P(x + w, y + d, z), P(x, y + d, z)), fill, cls);
  const box = (x, y, z, w, d, h, c, cls = "") => {
    const t = z + h;
    return `<g${cls && ` class="${cls}"`}>` +
      path(pts(P(x, y + d, t), P(x + w, y + d, t), P(x + w, y + d, z), P(x, y + d, z)), shade(c, 0.84)) +
      path(pts(P(x + w, y, t), P(x + w, y + d, t), P(x + w, y + d, z), P(x + w, y, z)), shade(c, 0.68)) +
      flat(x, y, w, d, c, t) + "</g>";
  };
  const line = (a, b, color = "var(--edge)") => `<path class="thin" d="M${a.join(" ")}L${b.join(" ")}" style="stroke:${color}"/>`;
  const g = (cls, style, ...kids) => `<g class="${cls}" style="${style}">${kids.join("")}</g>`;
  const moveX = (n) => `--x:${n * C}px;--y:${n / 2}px;`;
  // text lying on the front face (runs along x), the side face (along y) or the floor
  const face = (x, y, z, size, s, fill = "#fff") => { const [a, b] = P(x, y, z); return `<text transform="matrix(${C} .5 0 1 ${a} ${b})" font-size="${size}" fill="${fill}">${s}</text>`; };
  const floorText = (x, y, size, s, fill) => { const [a, b] = P(x, y, 0); return `<text transform="matrix(${C} .5 ${-C} .5 ${a} ${b})" font-size="${size}" fill="${fill}">${s}</text>`; };

  const NAVY = "#2f6db5", TEAL = "#1fa08f", GOLD = "#f5b335", RED = "#e2574c", CARD = "#d9a066", GREY = "#9aa7b5", WHITE = "#eef3f8", DARK = "#3d4f66", GREEN = "#35b37e";
  const tape = (x, y, z, w, d, h, c = CARD, cls = "") => `<g class="${cls}">` + box(x, y, z, w, d, h, c) + flat(x + w * 0.42, y, w * 0.16, d, shade(c, 0.92), z + h, "flat") + "</g>";

  const ART = [
    // 1 BOM tree: product, sub-assemblies, parts
    () => {
      const top = [100, 60, 122], mid = [[60, 60, 68], [140, 60, 68]], low = [[25, 95], [70, 95], [115, 95], [160, 95]];
      let s = flat(15, 80, 180, 50, "var(--lane)");
      low.forEach(([x, y], i) => { s += line(P(x + 11, y + 11, 20), P(mid[i >> 1][0] + 14, mid[i >> 1][1] + 14, 68)); });
      mid.forEach((m) => { s += line(P(m[0] + 14, m[1] + 14, 90), P(top[0] + 16, top[1] + 16, 122)); });
      s += g("bob", "", box(...top, 34, 34, 28, GOLD));
      mid.forEach((m, i) => { s += g("bob", `--d:-${0.8 + i}s`, box(...m, 28, 28, 22, TEAL)); });
      low.forEach(([x, y], i) => { s += g("bob", `--d:-${i * 0.6}s`, box(x, y, 6, 22, 22, 15, i === 2 ? RED : NAVY)); });
      return s;
    },
    // 2 racks, with a box arriving
    () => {
      let s = "";
      for (const y of [25, 85]) {
        for (const z of [0, 42, 84]) {
          s += box(20, y, z, 160, 34, 5, DARK);
          if (z < 84) for (let i = 0; i < 4; i++) if ((i + z / 42 + y) % 5 !== 1) s += tape(26 + i * 38, y + 5, z + 5, 28, 24, 22 + ((i * 7 + z) % 11), [CARD, NAVY, CARD, TEAL][(i + z / 42) % 4 | 0]);
        }
        for (const x of [20, 176]) s += box(x, y + 30, 0, 4, 4, 89, DARK);
      }
      return s + g("slide", `${moveX(130)}--t:5s`, tape(10, 150, 4, 32, 32, 26, GOLD));
    },
    // 3 the MRP machine
    () => {
      let s = box(40, 40, 0, 120, 80, 96, NAVY) + box(52, 52, 96, 96, 56, 8, DARK);
      s += `<g transform="matrix(${C} .5 0 1 ${P(40, 120, 96).join(" ")})"><rect x="10" y="10" width="62" height="40" rx="3" fill="#10243c"/>`;
      s += [0, 1, 2, 3, 4].map((i) => `<rect class="blink" style="--d:-${i * 0.27}s" x="16" y="${16 + i * 6.4}" width="${[44, 30, 50, 22, 38][i]}" height="3" fill="#5eead4"/>`).join("");
      s += `<g class="spin" fill="${GOLD}"><circle cx="96" cy="32" r="13"/>${[0, 45, 90, 135].map((a) => `<rect x="93" y="14" width="6" height="36" transform="rotate(${a} 96 32)"/>`).join("")}<circle cx="96" cy="32" r="5" fill="#10243c"/></g>`;
      s += `<text x="12" y="76" font-size="17" fill="#fff">MRP</text>${[0, 1, 2].map((i) => `<circle class="blink" style="--d:-${i * 0.4}s" cx="${84 + i * 12}" cy="70" r="3.5" fill="${[GREEN, GOLD, RED][i]}"/>`).join("")}</g>`;
      s += box(60, 120, 0, 60, 60, 14, DARK);
      return s + g("slide", `--x:${-46 * C}px;--y:23px;--t:3s`, flat(70, 122, 40, 28, "#ffffff", 16), [0, 1, 2].map((i) => flat(75, 127 + i * 7, 28, 2.5, GREY, 16, "flat")).join(""));
    },
    // 4 weekly balance of one real row from the shortage list
    () => {
      const max = Math.max(...D.balance.map(Math.abs));
      let s = floorText(12, 178, 13, D.balance_part, "var(--ink)") + floorText(12, 156, 11, "W1", "var(--soft)") + floorText(174, 156, 11, `W${D.weeks}`, "var(--soft)");
      D.balance.forEach((v, i) => { s += g("grow", `--d:${i * 0.05}s`, box(12 + i * 11.6, 90, 0, 9, 40, 5 + Math.abs(v) / max * 95, v < 0 ? RED : NAVY)); });
      return s;
    },
    // 5 three lanes: pull in, push out, cancel
    () => {
      let s = "";
      [[18, GREEN, D.pull_in, 95, 20], [78, GOLD, D.push_out, -95, 130], [138, RED, D.cancel, 0, 78]].forEach(([y, c, n, dx, x0], i) => {
        s += box(10, y, 0, 185, 42, 12, DARK);
        for (let k = 0; k < 6; k++) { const a = 22 + k * 28, t = dx < 0 ? -9 : 9; if (dx) s += path(pts(P(a, y + 10, 12.5), P(a + t, y + 21, 12.5), P(a, y + 32, 12.5)), c, "flat"); }
        s += g(dx ? "slide" : "bob", dx ? `${moveX(dx)}--t:3.6s;--d:-${i}s` : "", tape(x0, y + 6, 12, 30, 30, 24, dx ? CARD : GREY),
          dx ? "" : line(P(x0, y + 6, 36.5), P(x0 + 30, y + 36, 36.5), RED) + line(P(x0 + 30, y + 6, 36.5), P(x0, y + 36, 36.5), RED), face(x0 + 5, y + 36, 18, 14, n));
      });
      return s;
    },
    // 6 boards on the line, some with a missing chip
    () => {
      let s = box(8, 80, 0, 190, 56, 18, DARK) + box(20, 22, 0, 26, 26, 100, GOLD);
      const board = (x, ok) => box(x, 88, 18, 38, 40, 5, GREEN) + box(x + 5, 94, 23, 11, 11, 6, DARK) + box(x + 22, 94, 23, 10, 10, 5, DARK) +
        (ok ? box(x + 11, 111, 23, 13, 12, 6, NAVY) : g("blink", "", flat(x + 11, 111, 13, 12, RED, 23.4)));
      [12, 58, 104, 150].forEach((x, i) => { s += board(x, i % 2 === 0); });
      return s + g("arm", "", box(20, 22, 100, 90, 18, 14, GOLD), box(94, 22, 100, 16, 84, 12, GOLD), box(97, 90, 62, 10, 10, 38, GREY), box(94, 87, 54, 16, 16, 8, NAVY));
    },
    // 7 dusty shelf
    () => {
      const old = "#a89f91";
      let s = box(25, 40, 0, 150, 70, 8, "#6b6256");
      [[32, 46, 44], [80, 46, 56], [128, 46, 38]].forEach(([x, y, h]) => { s += tape(x, y, 8, 40, 40, h, old); });
      s += tape(52, 50, 64, 36, 32, 30, old);
      s += face(134, 86, 22, 11, "180+", "#2b2620");
      for (let i = 0; i < 9; i++) { const [x, y] = P(35 + i * 15, 60 + (i * 37) % 50, 60); s += `<circle class="dust" style="--d:-${i * 0.9}s" cx="${x}" cy="${y}" r="${2 + i % 3}" fill="${old}"/>`; }
      return s + g("bob", "", tape(120, 140, 0, 36, 36, 28, TEAL));
    },
    // 8 dock and truck; the truck leaves when every light is green
    () => {
      let s = box(20, 12, 0, 160, 30, 84, WHITE) + `<g transform="matrix(${C} .5 0 1 ${P(20, 42, 84).join(" ")})"><rect x="46" y="22" width="68" height="62" fill="#3d4f66"/>${[0, 1, 2, 3].map((i) => `<rect x="46" y="${22 + i * 9}" width="68" height="2" fill="#6b7f97"/>`).join("")}</g>`;
      let t = "";
      for (const y of [66, 146]) t += box(62, y, 0, 80, 18, 12, "#2a3442");
      t += box(66, 52, 12, 72, 92, 66, TEAL) + box(66, 148, 12, 72, 34, 48, GOLD);
      t += `<g transform="matrix(${C} .5 0 1 ${P(66, 182, 60).join(" ")})"><rect x="8" y="7" width="56" height="18" rx="2" fill="#cfe6f5"/><circle cx="11" cy="37" r="4" fill="#fff"/><circle cx="61" cy="37" r="4" fill="#fff"/></g>`;
      return s + `<g id="truck">${t}</g>`;
    },
  ];

  const CELL = 262, ROW2 = 330;
  const spot = (i) => (i < 4 ? [i * CELL, 0] : [(7 - i) * CELL, ROW2]);     // out along the back row, home along the front
  const cartAt = (i) => { const [x] = spot(i); return P(x + 206, 0).map((n) => `${n}px`).join(","); };

  const drawWorld = () => {
    const floor = box(-34, -34, -24, 4 * CELL + 20, 610, 24, "#000000")
      .replace(/fill="#000000"(?=.*fill="#000000")/g, 'fill="var(--floor-side)"').replace('fill="#000000"', 'fill="var(--floor)"');
    let s = floor + flat(-34, 236, 4 * CELL + 20, 68, "var(--lane)", 0.2, "flat");
    for (let x = -20; x < 1000; x += 52) s += flat(x, 268, 26, 4, "#ffffff", 0.4, "flat");
    const station = (i) => {
      const [x, y] = spot(i), [dx, dy] = P(x, y);
      const lamp = box(204, 6, 0, 5, 5, 62, GREY) + ["g", "a", "r"].map((k, n) => box(200, 2, 62 + n * 13, 13, 13, 12, { r: RED, a: GOLD, g: GREEN }[k], `lamp ${k}`)).join("");
      return `<g class="st" id="st${i}" data-i="${i}" transform="translate(${dx} ${dy})">${box(-4, -4, 0, 222, 212, 0.1, WHITE)}${flat(-4, -4, 222, 212, "", 0.2, "pad")}<g class="art">${ART[i]()}</g>${lamp}</g>`;
    };
    s += [0, 1, 2, 3].map(station).join("");
    s += `<g id="cart">${box(0, 252, 6, 54, 38, 12, GOLD)}${box(4, 250, 0, 10, 42, 8, "#2a3442")}${box(40, 250, 0, 10, 42, 8, "#2a3442")}${tape(10, 256, 18, 32, 28, 24)}</g>`;
    s += [7, 6, 5, 4].map(station).join("");
    s += STEPS.map((_, i) => { const [x, y] = spot(i), [a, b] = P(x + 105, y + 105, 172); return `<g transform="translate(${a} ${b})"><g class="tag" id="tag${i}"><rect rx="13" height="26" y="-18"/><text></text></g></g>`; }).join("");
    $("world").innerHTML = s;
    for (let i = 0; i < 8; i++) $(`st${i}`).addEventListener("click", () => go(i));
  };

  /* ------------------------------------------------------------ camera */
  const aim = () => {
    const { clientWidth: w, clientHeight: h } = $("stage");
    if (!w || !h) return;
    $("scene").setAttribute("viewBox", `0 0 ${w} ${h}`);
    let k, cx, cy;
    if (zoom) {
      const [x, y] = spot(at);
      [cx, cy] = P(x + 105, y + 105, 34);
      k = Math.min(w / 430, h / 350, 2.4);
    } else {
      [cx, cy] = [P(500, 271)[0], 365];
      k = Math.min(w / 1500, h / 1010);
    }
    $("world").style.transform = `translate(${w / 2 - cx * k}px,${h / 2 - cy * k}px) scale(${k})`;
    const small = w < 900;
    STEPS.forEach((st, i) => {
      const tag = $(`tag${i}`), text = tag.querySelector("text"), rect = tag.querySelector("rect");
      text.textContent = small ? i + 1 : `${i + 1}  ${say(st.short)}`;
      const len = text.getComputedTextLength() + 22;
      rect.setAttribute("width", len); rect.setAttribute("x", -len / 2);
      tag.setAttribute("transform", `scale(${Math.min(1 / k, 2.6)})`);
    });
  };

  /* ------------------------------------------------------------ page */
  const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };

  const render = () => {
    const st = STEPS[at];
    document.documentElement.lang = { en: "en", zh: "zh-Hant", vi: "vi" }[S.lang];
    document.title = say(T.title);
    document.querySelectorAll("[data-t]").forEach((e) => { e.textContent = say(T[e.dataset.t]); });
    document.querySelectorAll("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", b.dataset.lang === S.lang));
    $("today").textContent = new Date().toLocaleDateString({ en: "en-GB", zh: "zh-TW", vi: "vi-VN" }[S.lang], { weekday: "long", day: "numeric", month: "long" });
    $("theme").textContent = say(isDark() ? T.light : T.dark);
    $("overview").textContent = say(T.overview);
    $("overview").hidden = !zoom;
    $("prev").textContent = say(T.prev); $("next").textContent = say(T.next);
    $("prev").disabled = at === 0; $("next").disabled = at === 7;
    $("count").textContent = say(ui.count(at + 1));
    $("name").textContent = $("scene-title").textContent = say(st.name);
    $("why").textContent = say(st.why);
    $("fact").textContent = st.fact; $("fact-text").textContent = say(st.text);
    $("where").replaceChildren(el("dt", { textContent: say(T.sheet) }), el("dd", { textContent: st.sheet }), el("dt", { textContent: say(T.sap) }), el("dd", { textContent: st.sap }));

    $("tasks").replaceChildren(...tasksOf(at).map((t) => {
      const input = el("input", { type: "checkbox", id: `t-${t.id}`, checked: ticked().includes(t.id) });
      input.addEventListener("change", () => tick(t.id, input.checked));
      const li = el("li", {}, el("label", {}, input, el("span", { textContent: t.text })));
      if (t.own) {
        const b = el("button", { type: "button", textContent: say(T.remove) });
        b.addEventListener("click", () => { S.own[at] = S.own[at].filter((o) => o.id !== t.id); record(ticked().filter((id) => id !== t.id)); render(); });
        li.append(b);
      }
      return li;
    }));

    $("steps").replaceChildren(...STEPS.map((x, i) => {
      const b = el("button", { type: "button", className: stateOf(i) }, `${i + 1}`, el("span", { textContent: ` ${say(x.short)}` }));
      b.setAttribute("aria-label", `${i + 1} ${say(x.name)}`);
      if (i === at) b.setAttribute("aria-current", "step");
      b.addEventListener("click", () => go(i));
      return el("li", {}, b);
    }));
    lights();
    aim();
  };

  const lights = () => {
    const [a, b] = totals(), all = a === b;
    $("bar").style.width = `${a / b * 100}%`;
    $("score").textContent = say(ui.score(a, b));
    STEPS.forEach((_, i) => {
      const s = $(`st${i}`), state = stateOf(i);
      s.setAttribute("class", `st ${state} ${i === at ? "on" : ""}`);
      const b2 = $("steps").children[i]?.firstChild;
      if (b2) b2.className = state;
    });
    $("cart").style.transform = `translate(${cartAt(at)})`;
    $("scene").setAttribute("class", `${zoom ? "zoom" : ""} ${all ? "leave" : ""}`);
    $("party").hidden = !all;
    let run = S.days[today]?.share === 1 ? 1 : 0;
    for (let i = 1; S.days[dayKey(i)]?.share === 1; i++) run++;
    $("streak").textContent = say(ui.streak(run));
    $("days").replaceChildren(...Array.from({ length: 14 }, (_, i) => {
      const k = dayKey(13 - i), share = Math.round((S.days[k]?.share || 0) * 100), d = el("i", { title: `${k}: ${share}%` });
      d.style.setProperty("--p", `${share}%`);
      return d;
    }));
  };

  const tick = (id, on) => {
    const before = stateOf(at);
    record(on ? [...new Set([...ticked(), id])] : ticked().filter((x) => x !== id));
    lights();
    const art = $(`st${at}`).querySelector(".art");
    art.classList.remove("pop"); void art.getBoundingClientRect(); if (on) art.classList.add("pop");
    const [a, b] = totals();
    if (on && a === b) go(7);
    else if (on && before !== "done" && stateOf(at) === "done") $("next").focus({ preventScroll: true });
  };
  const go = (i) => { at = Math.max(0, Math.min(7, i)); zoom = true; render(); $("panel").scrollTop = 0; scrollTo(0, 0); };
  const isDark = () => (document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")) === "dark";

  document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => { S.lang = b.dataset.lang; save(); render(); }));
  $("theme").addEventListener("click", () => { S.theme = isDark() ? "light" : "dark"; document.documentElement.dataset.theme = S.theme; save(); render(); });
  $("overview").addEventListener("click", () => { zoom = false; render(); });
  $("prev").addEventListener("click", () => go(at - 1));
  $("next").addEventListener("click", () => go(at + 1));
  $("add").addEventListener("submit", (e) => {
    e.preventDefault();
    const text = $("own").value.trim();
    if (!text) return;
    (S.own[at] ||= []).push({ id: `own${Date.now()}`, text });
    $("own").value = "";
    record(ticked()); render();
  });
  document.addEventListener("keydown", (e) => {
    if (e.target.matches("input:not([type=checkbox])") || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.key === "ArrowRight") go(at + 1);
    if (e.key === "ArrowLeft") go(at - 1);
  });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && today !== dayKey()) { today = dayKey(); at = 0; render(); } });

  drawWorld();
  const firstOpen = STEPS.findIndex((_, i) => stateOf(i) !== "done");
  at = firstOpen < 0 ? 7 : firstOpen;
  zoom = innerWidth <= 760;                     // wide screens open on the whole factory
  render();
  const watch = new ResizeObserver(aim);
  watch.observe($("stage"));
}
