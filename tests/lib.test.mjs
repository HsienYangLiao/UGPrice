import { test } from "node:test";
import assert from "node:assert/strict";
import { extractCodes, search, saving } from "../site/lib.js";

const items = [
  { codes: ["489682", "469742"], n: "寬版牛仔褲", jn: "ワイドジーンズ", g: "男裝",
    tw: { p: 990, url: "x?productCode=u0000000052712" }, jp: { p: 2990 } },
  { codes: ["111111"], n: "圓領T恤", g: "女裝", tw: { p: 390, url: "" }, jp: null },
];

test("貨號的各種寫法", () => {
  assert.deepEqual(extractCodes("E469742-000"), ["469742"]);
  assert.deepEqual(extractCodes("品番 341-４６９７４２"), ["469742"]);
  assert.deepEqual(extractCodes("4900000000000"), []);
});

test("台日任一貨號、網址、部分貨號、品名都找得到", () => {
  for (const q of ["489682", "469742", "https://a/products/E469742-000/00", "u0000000052712", "8968", "ジーンズ", "男裝 牛仔"]) {
    assert.deepEqual(search(items, q), [items[0]], q);
  }
  assert.deepEqual(search(items, "999999"), []);
});

test("價差含退稅與手續費，缺一邊時為 null", () => {
  assert.equal(saving(items[0], 0.2, {}), 392);
  assert.equal(saving(items[0], 0.2, { taxRefund: true }), 446);
  assert.equal(saving(items[0], 0.2, { cardFee: true }), 383);
  assert.equal(saving(items[1], 0.2, {}), null);
});
