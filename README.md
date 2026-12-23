# 台日比價｜UNIQLO・GU

台灣與日本官網同款商品比價。純靜態網站，沒有後端、沒有 API 金鑰。

## 本機使用

    .\run.ps1              # 更新價格並開 http://localhost:8000
    .\run.ps1 -NoUpdate    # 只開站

## 串接的現成資源

| 用途 | 來源 |
|---|---|
| 台灣商品與價格 | `d.uniqlo.com/tw`、`d.gu-global.com/tw` 官網搜尋 API |
| 日本商品與價格 | `www.uniqlo.com/jp/api/commerce/v5`、`www.gu-global.com` 同路徑 |
| 即時匯率 | Coinbase 公開匯率 API，備援 open.er-api.com |
| 拍吊牌辨識貨號 | Tesseract.js（在手機上執行，照片不上傳） |
| 排程與主機 | GitHub Actions + GitHub Pages |

官網 API 並非公開文件化的介面，改版時 `scraper/scrape.py` 需要跟著調整。

## 更新時間

| 事件 | 台灣時間 |
|---|---|
| 日本期間限定價切換 | 週五 01:00 |
| 日本降價 | 多在週二 01:00 |
| 台灣期間限定價生效 | 週五 08:30 |
| 本站排程抓取 | 每天 09:17、12:17、17:17（GitHub 可能延遲數小時） |

日本時間由官網商品資料的生效時間欄位推得（2026/12 觀察值），非官方公告。

## 價格紀錄

`scraper/history/<品牌>.json` 記每個商品各價格出現的天數（2026/12/23 起），滿 7 天後網站顯示歷史低點、高於或低於均價、PR 值。這些檔案由雲端排程維護，刪掉就要重新累積。

## 部署到 GitHub Pages

1. 建立 repo 並推上 `main`。
2. Settings → Pages → Source 選 **GitHub Actions**。
3. Actions 頁手動執行一次 `Update prices and deploy`。

## 測試

    python -m unittest discover -s tests
    node --test tests/lib.test.mjs

## 限制

- 只比官網線上價；門市限定價、App 券、滿額折扣不含在內。
- 台灣官網沒列出的商品（含已售完下架）只會顯示日本價。
- 匯率是市場中間價，實際換匯或刷卡成本會略高。
