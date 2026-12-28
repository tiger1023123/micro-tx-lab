# 確認資料來源更新了沒。用法：python3 wait.py 項目
# morning＝官方夜盤收盤＋美股收盤，bars＝夜盤逐分鐘資料到清晨 05:00，day＝台指期日盤＋台股收盤，chip＝當天個股三大法人
# 每 90 秒看一次，最多等 9 分鐘；印出「到了」就能往下做，印出「還沒」可以再執行一次。
import sys, time, io, json, datetime as dt, urllib.request, pandas as pd
from zoneinfo import ZoneInfo
R = "https://raw.githubusercontent.com/"; now = lambda: dt.datetime.now(ZoneInfo("Asia/Taipei"))
def get(u): return urllib.request.urlopen(u+f"?t={int(time.time())}", timeout=90).read()
def night():
    d = pd.read_parquet(io.BytesIO(get(R+"Acacer22100/taifex/HEAD/lab-v3/data/curated/futures-contracts.parquet")), columns=["date","product","session"]); d = d[d["product"]=="MTX"]
    a, b = (str(d[d.session==s].date.max())[:10] for s in ("盤後","一般")); return a > b, f"夜盤 {a}、日盤 {b}"
def morning():
    ok, s = night(); u = json.loads(get(R+"maxhse/tw-stock-data/HEAD/data/us/latest.json"))["days"][-1]; y = str(now().date()-dt.timedelta(1)); return ok and u >= y, f"{s}、美股到 {u}"
def bars():
    x = pd.read_csv(io.BytesIO(get(R+"xswcde12345-byte/tw-kline-data/main/data/shioaji/MXFR1/MXFR1_1m.csv.gz")), compression="gzip", usecols=["datetime"]).datetime.iloc[-1]; return x >= f"{now().date()} 04:55", f"台指期逐分鐘到 {x}"
def chip():
    t = now().date()
    if t.weekday() > 4: return True, "今天沒有開盤"
    try: get(R+f"maxhse/tw-stock-data/HEAD/data/insti/{t:%Y}/{t}.json.gz"); return True, "今天的個股三大法人有了"
    except Exception: return False, "今天的個股三大法人還沒有"
def day():
    t = now().date()
    if t.weekday() > 4: return True, "今天沒有日盤"
    last = pd.read_csv(io.BytesIO(get(R+"xswcde12345-byte/tw-kline-data/main/data/shioaji/MXFR1/MXFR1_day_1m.csv.gz")), compression="gzip", usecols=["datetime"]).datetime.iloc[-1]
    try: get(R+f"maxhse/tw-stock-data/HEAD/data/ohlcv/{t:%Y}/{t}.json.gz"); tw = True
    except Exception: tw = False
    return last >= f"{t} 13:40" and tw, f"台指期到 {last}、台股今天{'有了' if tw else '還沒有'}"
if __name__ == "__main__":
    f = dict(morning=morning, bars=bars, day=day, chip=chip)[sys.argv[1]]; end = time.time()+(0 if "now" in sys.argv else 540)
    while True:
        try: ok, s = f()
        except Exception as e: ok, s = False, f"連線失敗 {type(e).__name__}"
        if ok or time.time() > end: print(f"{now():%H:%M}", "到了" if ok else "還沒", s); break
        time.sleep(90)
