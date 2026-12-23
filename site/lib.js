// 純邏輯：貨號解析、搜尋、價差。瀏覽器與 node --test 共用。

const toHalfWidth = (s) => s.normalize("NFKC");

/** 從任意輸入（貨號、E475296-000、吊牌文字、官網網址）抽出 6 碼貨號 */
export function extractCodes(text) {
  return [...new Set(toHalfWidth(text).match(/(?<!\d)\d{6}(?!\d)/g) ?? [])];
}

export function search(items, query) {
  const q = toHalfWidth(query).trim().toLowerCase();
  if (!q) return items;
  const productCode = q.match(/u\d{13}/)?.[0]; // 台灣官網網址的 productCode
  if (productCode) return items.filter((it) => it.tw?.url.includes(productCode));
  const codes = extractCodes(q);
  if (codes.length) return items.filter((it) => codes.some((c) => it.codes.includes(c)));
  if (/^\d{3,5}$/.test(q)) return items.filter((it) => it.codes.some((c) => c.includes(q)));
  const words = q.split(/\s+/);
  return items.filter((it) => {
    const hay = toHalfWidth(`${it.n} ${it.jn ?? ""} ${it.g}`).toLowerCase();
    return words.every((w) => hay.includes(w));
  });
}

/** 日圓定價換成實付台幣 */
export function jpToTwd(yen, rate, { taxRefund = false, cardFee = false } = {}) {
  return yen * (taxRefund ? 1 / 1.1 : 1) * rate * (cardFee ? 1.015 : 1);
}

/** 正數 = 日本比較便宜（元） */
export function saving(item, rate, opts) {
  if (!item.tw || !item.jp || !rate) return null;
  return Math.round(item.tw.p - jpToTwd(item.jp.p, rate, opts));
}
