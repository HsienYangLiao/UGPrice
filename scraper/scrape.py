"""抓台灣 / 日本 UNIQLO、GU 官網價格，輸出 site/data/<品牌>.json。只用標準函式庫。

    python scraper/scrape.py          兩個品牌
    python scraper/scrape.py gu       只跑 GU
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "site" / "data"
CACHE_DIR = ROOT / "scraper" / "cache"
TW_TZ = timezone(timedelta(hours=8))
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
BRANDS = {
    "uniqlo": {"site": "https://www.uniqlo.com", "tw_api": "https://d.uniqlo.com"},
    "gu": {"site": "https://www.gu-global.com", "tw_api": "https://d.gu-global.com"},
}
CODE_RE = re.compile(r"(?<!\d)\d{6}(?!\d)")
JP_GENDER = {"WOMEN": "女裝", "MEN": "男裝", "KIDS": "童裝", "BABY": "嬰幼兒",
             "UNISEX": "男女適穿", "男女兼用": "男女適穿", "ユニセックス": "男女適穿"}
# 日本官網 priceFlags 代碼 → 顯示文字（順序即優先權）
JP_SALE = [("limitedOffer", "期間限定"), ("appmemberLimited", "App會員價"),
           ("discount", "降價"), ("colorSizeLimitedPrice", "部分色/尺寸特價")]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def http(url, data=None, origin=None, retries=3):
    headers = {"User-Agent": UA, "Accept": "application/json"}
    body = None
    if data is not None:
        body = json.dumps(data).encode()
        headers["Content-Type"] = "application/json"
    if origin:
        headers["Origin"] = origin
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, data=body, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except (OSError, ValueError) as e:
            if attempt == retries - 1:
                raise
            log(f"  retry {url}: {e}")
            time.sleep(3 * (attempt + 1))


# ---------- 台灣 ----------

def fetch_tw(brand):
    cfg, items, page = BRANDS[brand], [], 1
    while True:
        block = http(cfg["tw_api"] + "/tw/p/search/products/by-description",
                     {"description": "", "pageInfo": {"page": page, "pageSize": 200},
                      "rank": "overall", "belongTo": "pc"}, origin=cfg["site"])["resp"][0]
        batch = block.get("productList") or []
        items += batch
        total = block.get("productSum", 0)
        log(f"[{brand}] TW {len(items)}/{total}")
        if not batch or len(items) >= total:
            break
        page += 1
        time.sleep(0.5)
    if len(items) < total:
        raise RuntimeError(f"台灣資料不完整 {len(items)}/{total}")
    return items


def tw_codes(p):
    """一件台灣商品常列出多個 6 碼貨號，主貨號排第一。"""
    found = [p.get("code") or ""]
    for text in [*(p.get("styleText") or []), p.get("productName") or "", p.get("name") or ""]:
        found += CODE_RE.findall(str(text))
    return list(dict.fromkeys(c for c in found if c))


def tw_sale(p, now):
    if not (p.get("originPrice") and p.get("minPrice") and p["originPrice"] > p["minPrice"]):
        return None
    if "time_doptimal" not in {*(p.get("identity") or []), p.get("label")}:
        return {"t": "降價", "u": None}
    end = p.get("timeLimitedEnd")
    until = None
    if end and end / 1000 > now:
        d = datetime.fromtimestamp(end / 1000 - 1, TW_TZ)
        until = f"{d.month}/{d.day}"
    return {"t": "期間限定", "u": until}


def tw_entry(p, brand, now):
    site = BRANDS[brand]["site"]
    return {
        "p": int(p.get("minPrice") or 0),
        "max": int(p.get("maxPrice") or 0),
        "o": int(p.get("originPrice") or 0),
        "sale": tw_sale(p, now),
        "stock": p.get("stock") != "N",
        "url": f"{site}/tw/zh_TW/product-detail.html?productCode={p.get('productCode')}",
    }


# ---------- 日本 ----------

def jp_api(brand):
    return BRANDS[brand]["site"] + "/jp/api/commerce/v5/ja/products"


def fetch_jp_list(brand):
    items, offset = [], 0
    while True:
        res = http(f"{jp_api(brand)}?path=%2C%2C%2C&offset={offset}&limit=100&httpFailure=true")["result"]
        batch = res.get("items") or []
        items += batch
        total = res["pagination"]["total"]
        if not batch or len(items) >= total:
            break
        offset += 100
        time.sleep(0.3)
    log(f"[{brand}] JP {len(items)}/{total}")
    if len(items) < total * 0.95:
        raise RuntimeError(f"日本資料不完整 {len(items)}/{total}")
    return items


def fetch_l1ids(brand, items):
    """商品詳情的 l1Ids = 同一商品在各地區使用的貨號。結果快取，每天只抓新品。"""
    cache_file = CACHE_DIR / f"{brand}_l1ids.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    todo = [it for it in items if it["productId"] not in cache]
    log(f"[{brand}] JP details to fetch: {len(todo)}")

    def one(it):
        url = (f"{jp_api(brand)}/{it['productId']}/price-groups/{it['priceGroup']}"
               "/details?includeModelSize=false&httpFailure=true")
        try:
            return it["productId"], http(url)["result"].get("l1Ids") or []
        except Exception as e:  # 單件失敗下次再抓
            log(f"  detail failed {it['productId']}: {e}")
            return it["productId"], None

    with ThreadPoolExecutor(max_workers=5) as ex:
        for pid, ids in ex.map(one, todo):
            if ids is not None:
                cache[pid] = ids
    live = {it["productId"] for it in items}
    cache = {k: v for k, v in sorted(cache.items()) if k in live}
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(cache, separators=(",", ":")), encoding="utf-8")
    return cache


def jp_price(it):
    prices = it.get("prices") or {}
    return int((prices.get("promo") or prices.get("base"))["value"])


def jp_sale(it):
    flags = ((it.get("representative") or {}).get("flags") or {}).get("priceFlags") or []
    by_code = {f.get("code"): f for f in flags}
    for code, label in JP_SALE:
        if code in by_code:
            m = re.match(r"(\d{1,2}/\d{1,2})まで", by_code[code].get("name") or "")
            return {"t": label, "u": m.group(1) if m else None}
    return None


def jp_image(it):
    main = (it.get("images") or {}).get("main") or {}
    pick = main.get(it.get("representativeColorDisplayCode")) or next(iter(main.values()), {})
    return pick.get("image", "")


def jp_entry(group, brand):
    """group：同一貨號的日本商品（不同 price group 價格可能不同），第一個是代表。"""
    first, values = group[0], [jp_price(it) for it in group]
    cheapest = min(group, key=jp_price)
    return {
        "p": min(values),
        "max": max(values),
        "sale": jp_sale(cheapest),
        "url": f"{BRANDS[brand]['site']}/jp/ja/products/{first['productId']}/{first.get('priceGroup', '00')}",
    }


# ---------- 配對 ----------

def merge(brand, tw, jp, l1ids, now):
    groups = {}
    for it in sorted(jp, key=lambda x: x["productId"]):
        groups.setdefault(it["l1Id"], []).append(it)
    alias = {code: code for code in groups}  # 任一地區貨號 → 日本貨號；日本自家貨號優先
    for code, group in groups.items():
        for it in group:
            for other in l1ids.get(it["productId"], []):
                alias.setdefault(other, code)

    items, used = [], set()
    for p in tw:
        codes = tw_codes(p)
        if not codes:
            continue
        jp_code = next((alias[c] for c in codes if c in alias), None)
        group = groups.get(jp_code)
        entry = {
            "c": codes[0],
            "codes": codes,
            "n": p.get("name") or p.get("shortName") or "",
            "g": p.get("gender") or "",
            "img": BRANDS[brand]["site"] + "/tw" + p["mainPic"] if p.get("mainPic") else "",
            "tw": tw_entry(p, brand, now),
            "jp": None,
        }
        if group:
            used.add(jp_code)
            entry["jp"] = jp_entry(group, brand)
            entry["jn"] = group[0].get("name", "")
            extra = [jp_code] + [c for it in group for c in l1ids.get(it["productId"], [])]
            entry["codes"] = list(dict.fromkeys(codes + extra))
        items.append(entry)

    for code, group in groups.items():
        if code in used:
            continue
        first = group[0]
        gender = first.get("genderName") or ""
        extra = [c for it in group for c in l1ids.get(it["productId"], [])]
        items.append({
            "c": code,
            "codes": list(dict.fromkeys([code] + extra)),
            "n": first.get("name", ""),
            "g": JP_GENDER.get(gender, gender),
            "img": jp_image(first),
            "tw": None,
            "jp": jp_entry(group, brand),
        })
    return items


def scrape(brand):
    tw = fetch_tw(brand)
    jp = fetch_jp_list(brand)
    items = merge(brand, tw, jp, fetch_l1ids(brand, jp), time.time())
    matched = sum(1 for x in items if x["tw"] and x["jp"])

    out_file = DATA_DIR / f"{brand}.json"
    if out_file.exists():
        previous = json.loads(out_file.read_text(encoding="utf-8"))["stats"]["matched"]
        if matched < previous * 0.6:
            raise RuntimeError(f"配對數從 {previous} 掉到 {matched}，保留舊資料")
    out = {
        "brand": brand,
        "updatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "stats": {"tw": len(tw), "jp": len(jp), "matched": matched},
        "items": items,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    log(f"[{brand}] matched {matched} → {out_file}")


def main():
    keys = sys.argv[1:] or list(BRANDS)
    failed = []
    for key in keys:  # 一個品牌失敗不影響另一個
        try:
            scrape(key)
        except Exception as e:
            log(f"[{key}] FAILED: {e}")
            failed.append(key)
    if failed:
        sys.exit("失敗：" + ", ".join(failed))


if __name__ == "__main__":
    main()
