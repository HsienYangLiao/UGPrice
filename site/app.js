import { extractCodes, search, jpToTwd, saving, priceRank, MIN_DAYS } from "./lib.js";

const BRAND = { uniqlo: "UNIQLO", gu: "GU" };
const PAGE = 30;
const $ = (id) => document.getElementById(id);
const state = { items: [], brand: "", rate: null, shown: PAGE };

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const num = (n) => Math.round(n).toLocaleString("en-US");
const opts = () => ({ taxRefund: $("taxRefund").checked, cardFee: $("cardFee").checked });
const clock = (d) => new Date(d).toLocaleString("zh-TW", { month: "numeric", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false });

// ---------- 匯率：Coinbase 即時中間價，失敗改用 open.er-api（每日），再失敗用上次存的 ----------

const RATE_SOURCES = [
  ["Coinbase", "https://api.coinbase.com/v2/exchange-rates?currency=JPY", (j) => j.data.rates.TWD],
  ["ER-API", "https://open.er-api.com/v6/latest/JPY", (j) => j.rates.TWD],
];

async function loadRate() {
  for (const [source, url, pick] of RATE_SOURCES) {
    try {
      const res = await fetch(url, { cache: "no-store", signal: AbortSignal.timeout(8000) });
      const value = Number(pick(await res.json()));
      if (!(value > 0)) continue;
      state.rate = { value, source, at: Date.now() };
      localStorage.setItem("rate", JSON.stringify(state.rate));
      break;
    } catch { /* 換下一個來源 */ }
  }
  state.rate ??= JSON.parse(localStorage.getItem("rate"));
  $("rate").innerHTML = state.rate
    ? `<b>¥100 = NT$${(state.rate.value * 100).toFixed(2)}</b><span>${esc(state.rate.source)} ${clock(state.rate.at)}</span>`
    : "匯率讀取失敗，點此重試";
  render();
}

// ---------- 清單 ----------

function visible() {
  const q = $("q").value.trim();
  let list = state.items;
  if (state.brand) list = list.filter((it) => it.brand === state.brand);
  list = search(list, q);
  const gender = $("gender").value;
  if (gender) list = list.filter((it) => it.g.includes(gender) || (/男|女/.test(gender) && it.g.includes("男女")));
  const sale = $("sale").value;
  if (sale === "tw" || sale === "jp") list = list.filter((it) => it[sale]?.sale);
  if (sale === "low") list = list.filter((it) => priceRank(it.tw)?.low || priceRank(it.jp)?.low);
  if (sale === "jpOnly") list = list.filter((it) => it.jpOnly);
  // 搜尋或看日本限定時，要看得到單邊才有的商品
  if ($("both").checked && !q && sale !== "jpOnly") list = list.filter((it) => it.tw && it.jp);

  const rate = state.rate?.value;
  const price = (it) => it.tw?.p ?? (rate ? jpToTwd(it.jp.p, rate, opts()) : it.jp.p);
  const sort = $("sort").value;
  const key = sort === "low" ? price : (it) => {
    const s = saving(it, rate, opts());
    return s === null ? Infinity : sort === "saving" ? -s : s;
  };
  return list.map((it) => [key(it), it]).sort((a, b) => (a[0] === b[0] ? 0 : a[0] - b[0])).map((x) => x[1]);
}

const AVG = { below: "低於均價", above: "高於均價", equal: "等於均價" };

function rankLine(side) {
  const r = priceRank(side);
  if (!r) return "";
  if (r.state === "collecting") return `<i class="rank">紀錄累積中 ${r.days}/${MIN_DAYS} 天</i>`;
  if (r.state === "flat") return `<i class="rank">${r.days} 天價格未變</i>`;
  return `<i class="rank ${r.vsAvg}">${r.low ? "<strong>歷史低點</strong>" : ""}${AVG[r.vsAvg]}・PR ${r.pr}</i>`;
}

/** 日本同款有多種價格時，說明這個價格適用哪些 */
function partial(jp) {
  const only = jp.only ?? [];
  const which = only.length ? `限 ${only.slice(0, 3).join("、")}${only.length > 3 ? ` 等 ${only.length} 色` : ""}` : "限部分尺寸/版型";
  return `<strong class="partial">${esc(which)}</strong>，其他 ¥${num(jp.max)}`;
}

function priceBox(label, side, main, sub) {
  if (!side) return `<div class="price none"><span>${label}</span><b>官網查無</b></div>`;
  const tag = side.sale ? `<em>${esc(side.sale.t)}${side.sale.u ? ` ~${esc(side.sale.u)}` : ""}</em>` : "";
  return `<a class="price" href="${esc(side.url)}" target="_blank" rel="noopener">
    <span>${label} ›</span><b>${main}</b><small>${sub}</small>${tag}${rankLine(side)}</a>`;
}

function card(it) {
  const rate = state.rate?.value;
  const { tw, jp } = it;
  const from = (side) => (side.max > side.p ? " 起" : "");
  const twBox = priceBox("台灣", tw, tw && `NT$${num(tw.p)}${from(tw)}`,
    tw && (tw.o > tw.p ? `<s>NT$${num(tw.o)}</s>` : tw.stock ? "" : "缺貨"));
  const jpBox = priceBox("日本", jp,
    jp && (rate ? `NT$${num(jpToTwd(jp.p, rate, opts()))}` : `¥${num(jp.p)}`),
    jp && `¥${num(jp.p)}${jp.max > jp.p ? `<br>${partial(jp)}` : ""}`);

  const diff = saving(it, rate, opts());
  let verdict = "";
  if (diff !== null) {
    const pct = Math.round((Math.abs(diff) / tw.p) * 100);
    verdict = diff > 0 ? `<p class="verdict jp">日本便宜 NT$${num(diff)}（${pct}%）</p>`
      : diff < 0 ? `<p class="verdict tw">台灣便宜 NT$${num(-diff)}（${pct}%）</p>`
      : `<p class="verdict">兩地同價</p>`;
  }
  // UQ 搜尋（第三方）有台灣 UNIQLO 較早的歷史價
  const tail = it.brand === "uniqlo" && tw?.url.split("productCode=")[1];
  const history = tail
    ? `<a class="ext" href="https://uq.goodjack.tw/hmall-products/${esc(tail)}" target="_blank" rel="noopener">UQ 搜尋看更早的台灣價格 ›</a>` : "";
  const others = it.codes.filter((c) => c !== it.c);
  return `<li>
    <div class="head">
      ${it.img ? `<img src="${esc(it.img)}" alt="" loading="lazy" width="80" height="80">` : "<i></i>"}
      <div>
        <h2>${it.jpOnly ? '<em class="jponly">日本限定</em>' : ""}${esc(it.n)}</h2>
        <p>${BRAND[it.brand]}｜${esc(it.g)}｜貨號 <button type="button" class="code" data-code="${esc(it.c)}" title="複製貨號">${esc(it.c)}</button></p>
        ${others.length ? `<p class="alt">同款貨號 ${esc(others.slice(0, 4).join("、"))}</p>` : ""}
      </div>
    </div>
    <div class="prices">${twBox}${jpBox}</div>
    ${verdict}
    ${history}
  </li>`;
}

function render() {
  if (!state.items.length) return;
  const list = visible();
  $("list").innerHTML = list.slice(0, state.shown).map(card).join("");
  $("more").hidden = list.length <= state.shown;
  const q = $("q").value.trim();
  if (list.length) {
    $("status").textContent = `${num(list.length)} 件商品`;
  } else {
    const code = extractCodes(q)[0] ?? q;
    const u = encodeURIComponent(code);
    $("status").innerHTML = q
      ? `找不到「${esc(q)}」。可能已下架或僅限門市，可直接查官網：
         <a href="https://www.uniqlo.com/jp/ja/search?q=${u}" target="_blank" rel="noopener">UNIQLO 日本</a>・
         <a href="https://www.gu-global.com/jp/ja/search?q=${u}" target="_blank" rel="noopener">GU 日本</a>`
      : "沒有符合條件的商品";
  }
}

function refresh() {
  state.shown = PAGE;
  const q = $("q").value.trim();
  history.replaceState(null, "", q ? `?q=${encodeURIComponent(q)}` : location.pathname);
  render();
}

// ---------- 拍吊牌辨識貨號（Tesseract.js，第一次使用才下載） ----------

const loadScript = (src) => new Promise((resolve, reject) => {
  const s = Object.assign(document.createElement("script"), { src, onload: resolve });
  s.onerror = () => { s.remove(); reject(new Error("載入辨識元件失敗")); };
  document.head.append(s);
});

/** 手機原圖太大，縮到長邊 1600px 辨識較快 */
async function shrink(file) {
  const bmp = await createImageBitmap(file);
  const k = Math.min(1, 1600 / Math.max(bmp.width, bmp.height));
  const canvas = Object.assign(document.createElement("canvas"), { width: bmp.width * k, height: bmp.height * k });
  canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
  return canvas;
}

async function scan(file) {
  $("status").textContent = "辨識中…第一次使用需下載辨識元件";
  try {
    if (!window.Tesseract) await loadScript("https://cdn.jsdelivr.net/npm/tesseract.js@5/dist/tesseract.min.js");
    const worker = await window.Tesseract.createWorker("eng");
    const { data } = await worker.recognize(await shrink(file));
    await worker.terminate();
    const found = extractCodes(data.text);
    const known = found.filter((c) => state.items.some((it) => it.codes.includes(c)));
    const code = known[0] ?? found[0];
    if (!code) {
      $("status").textContent = "照片裡沒讀到 6 碼貨號，請靠近吊牌、對正再拍一次，或直接輸入。";
      return;
    }
    $("q").value = code;
    refresh();
  } catch (e) {
    $("status").textContent = `辨識失敗：${e.message}。請直接輸入貨號。`;
  }
}

// ---------- 啟動 ----------

async function loadData() {
  const results = await Promise.allSettled(Object.keys(BRAND).map(async (brand) => {
    const res = await fetch(`data/${brand}.json`, { cache: "no-cache" });
    if (!res.ok) throw new Error(res.status);
    const data = await res.json();
    return { ...data, items: data.items.map((it) => ({ ...it, brand })) };
  }));
  const loaded = results.filter((r) => r.status === "fulfilled").map((r) => r.value);
  if (!loaded.length) {
    $("status").textContent = "價格資料讀取失敗，請重新整理。";
    return;
  }
  state.items = loaded.flatMap((d) => d.items);
  const stale = loaded.some((d) => Date.now() - new Date(d.updatedAt) > 36 * 3600e3);
  $("updated").textContent = loaded.map((d) => `${BRAND[d.brand]} 價格更新於 ${clock(d.updatedAt)}`).join("｜")
    + (stale ? "（超過 36 小時沒更新，請以官網為準）" : "");
  $("updated").classList.toggle("stale", stale);
  render();
}

$("searchForm").addEventListener("submit", (e) => { e.preventDefault(); $("q").blur(); refresh(); });
let timer;
$("q").addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(refresh, 200); });
$("photo").addEventListener("change", (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (file) scan(file);
});
$("brands").addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  state.brand = button.dataset.brand;
  for (const b of $("brands").children) b.setAttribute("aria-pressed", b === button);
  refresh();
});
for (const id of ["gender", "sale", "sort", "taxRefund", "cardFee", "both"]) $(id).addEventListener("change", refresh);
$("more").addEventListener("click", () => { state.shown += PAGE; render(); });
$("list").addEventListener("click", (e) => {
  const code = e.target.closest(".code")?.dataset.code;
  if (code) navigator.clipboard?.writeText(code).then(() => { $("status").textContent = `已複製 ${code}`; });
});
$("rate").addEventListener("click", loadRate);
document.addEventListener("visibilitychange", () => { if (!document.hidden) loadRate(); });
setInterval(loadRate, 5 * 60e3);

$("q").value = new URLSearchParams(location.search).get("q") ?? "";
loadData();
loadRate();
