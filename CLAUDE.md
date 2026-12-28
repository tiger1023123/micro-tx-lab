# 微台策略實驗室

用繁體中文回覆，說明要簡單好懂，使用者不一定會寫程式。

## 正式網站和這個專案的關係
- 正式網站是 Claude artifact，slug `c761b63b-19c0-4a01-b2df-2fa19d2e051a`。
- 排程每天直接從正式網站取檔、更新、發布，15:00 和 20:00 那個還會加新策略。排程不會讀寫這個 repo，所以正式網站常常比 repo 新。
- 開始修改前：先用 claude-artifacts 的 `list_files` / `read_file` 取回正式網站的最新檔案，和 repo 比對、同步。
- 只有使用者明確說要更新正式網站時才發布。發布前重新取得 `base_version`，只送有變動的檔案，不可用舊檔蓋掉排程加的策略。
- `README.md`、`CLAUDE.md`、`requirements.txt`、`.gitignore` 只屬於 repo，不要發布到網站。

## 規則（沿用排程的既有設定）
- `index.html` 和 json 由 `engine.py` 產生，不要手改；`settings.json`、`pine_check.json`、`tf_table.json` 例外，不是 `engine.py` 產生的。
- `style.css`、`app.js` 會被 `engine.py` 寫進 `index.html`（避免手機留著舊外觀），改完要重跑 `engine.py`，三個檔一起更新。
- 評級標準、`judge.py` 的判斷規則、回測規格（本金 30 萬、手續費每邊 30 元、期交稅 0.002%、滑價每邊 2 點、固定 1 口）不要改，除非使用者要求。
- 不可因為成績不好就調參數重跑，不可偷看未來資料，不可用假資料。
- 綠漲紅跌、綠賺紅賠。給人看的文字只用策略名稱，不寫 S 編號。

## 試跑
`pip install -r requirements.txt && python3 engine.py`。美股資料需要連到 `media.githubusercontent.com`；連不到時會印出 ⚠️ 並沿用舊資料。
