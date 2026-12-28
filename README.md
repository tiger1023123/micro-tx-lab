# 微台策略實驗室（測試與修改用）

台指期、台股、美股的策略驗證網站。

- 正式網站：https://claude.ai/artifact/RczN8k7MxmkTJCD7p1T81o （目前只有擁有者打得開）
- 這個專案是用來測試和修改的副本，改這裡**不會**自動改到正式網站。

## 執行

```
pip install -r requirements.txt
python3 engine.py            # 抓最新行情、重算、產生 index.html 和 json
python3 -m http.server 8000  # 在瀏覽器開 http://localhost:8000 預覽
```

## 檔案

| 檔案 | 用途 |
|---|---|
| `engine.py` | 主程式，也負責日K回測 |
| `strategies.py`、`day_strategies.py`、`swing_strategies.py` | 日K、當沖、波段策略 |
| `day_engine.py`、`swing_engine.py` | 當沖、波段回測引擎 |
| `stocks.py`、`universe.py`、`stock_data.py`、`judge.py` | 股票驗證、全市場判斷、資料來源、判斷規則 |
| `market.py` | 台指期今日現況 |
| `quotes.py` | 跑馬燈和個股的當下報價（期交所、證交所、Yahoo），只給人看，不進回測 |
| `news.py` | 首頁新聞標題（鉅亨網、經濟日報、MoneyDJ 的 RSS） |
| `web.py`、`style.css`、`app.js` | 網頁內容、外觀、互動 |
| `pine.py`、`codes.py`、`check_pine.*` | TradingView 程式碼的產生和比對 |
| `index.html` 和大部分 `*.json` | 程式產生的，不要手改（`settings.json` 除外） |
