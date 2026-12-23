# 更新價格後在本機開站。加 -NoUpdate 只開站。
param([switch]$NoUpdate, [int]$Port = 8000)
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"
if (-not $NoUpdate) { python scraper/scrape.py }
Write-Host "開啟 http://localhost:$Port （Ctrl+C 結束）"
python -m http.server $Port -d site
