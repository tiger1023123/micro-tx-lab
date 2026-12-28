# 台股、美股日K。全部是公開的真實行情（第三方整理）。每次執行都抓最新的。
import pandas as pd, json, io, urllib.request
G = "https://raw.githubusercontent.com/"; L = "https://media.githubusercontent.com/media/"
TW = [("0050","元大台灣50"),("2330","台積電"),("2317","鴻海"),("2454","聯發科"),("2382","廣達"),("0056","元大高股息")]
US = [("AAPL","蘋果"),("NVDA","輝達"),("MSFT","微軟"),("GOOG","谷歌"),("META","臉書"),("TSLA","特斯拉")]
START = "2010-01-01"
def get(u):
    with urllib.request.urlopen(u, timeout=90) as r: return r.read()
def clean(d):
    d = d[["o","h","l","c"]].astype(float).join(d["day"]) if "day" in d else d
    d = d.dropna(); d = d[(d.l > 0) & (d.h >= d.l)].drop_duplicates("day").sort_values("day").reset_index(drop=True)
    d["h"] = d[["o","h","c"]].max(axis=1); d["l"] = d[["o","l","c"]].min(axis=1); return d
def tw(code):
    """2010 年起的還原股價；最近幾天用另一個每日更新的來源接上（用重疊日的比例對齊）"""
    a = pd.read_parquet(io.BytesIO(get(f"{G}a10036337-ux/htestbackup/HEAD/data/prices/{code}_adjusted.parquet"))).reset_index(drop=True)
    a = clean(a.rename(columns=dict(open="o",high="h",low="l",close="c")).assign(day=pd.to_datetime(a.date).dt.date))
    b = pd.read_csv(io.BytesIO(get(f"{G}chenyicheng2008/TWSTOCK/HEAD/daily/{code}.csv")))
    b = clean(b.rename(columns=dict(open="o",high="h",low="l",close="c")).assign(day=pd.to_datetime(b.date).dt.date))
    k = sorted(set(a.day) & set(b.day))[-1]; q = float(b[b.day==k].c.iloc[0]/a[a.day==k].c.iloc[0])
    a[["o","h","l","c"]] *= q                                              # 對齊到最新價格，畫面上的價位才是現在的價位
    return pd.concat([a[a.day<=k], b[b.day>k]], ignore_index=True)
def us(code):
    """股票分割已調整，沒有加回配息"""
    a = pd.read_csv(io.BytesIO(get(f"{L}Pubmarks/datasets/main/data/stocks/{code}/ohlcv.csv")))
    a = clean(a.rename(columns=dict(open="o",high="h",low="l",close="c")).assign(day=pd.to_datetime(a.date).dt.date))
    return a[a.day >= pd.Timestamp(START).date()].reset_index(drop=True)

def indices():
    """首頁跑馬燈：台股、美股大盤最近一個交易日的收盤。[市場, 名稱, 收盤, 漲跌, 漲跌幅, 日期]"""
    M = f"{G}maxhse/tw-stock-data/HEAD/data/"; out = []
    for n,p in (("加權指數","public/twii.csv"),("櫃買指數","market/tpex_ohlc.csv")):
        d = pd.read_csv(io.BytesIO(get(M+p))).dropna(subset=["close"]); a,b = d.close.iloc[-2:]; out.append(["台股",n,float(b),float(b-a),float(b/a-1),str(d.date.iloc[-1])])
    u = json.loads(get(M+"us/latest.json"))
    for x in u["index"]:
        i = max(k for k,v in enumerate(x["c"]) if v is not None); a = [v for v in x["c"][:i] if v is not None][-1]; b = x["c"][i]
        out.append(["美股",x["n"],float(b),float(b-a),float(b/a-1),u["days"][i]])
    return out

def big():
    """大盤現況：加權指數與均線、三大法人（億元，正＝買超）、外資台指期未平倉、成交值"""
    M = f"{G}maxhse/tw-stock-data/HEAD/data/"; rd = lambda p: pd.read_csv(io.BytesIO(get(M+p)), na_values=["NA"])
    t = rd("public/twii.csv").dropna(subset=["close"]); c = t.close; h = rd("market/chip_hist.csv").dropna(subset=["twse_foreign"]); m = rd("public/market.csv").dropna(subset=["turnover"]); v = m.turnover
    s = lambda a, n: float((h["twse_"+a]+h["tpex_"+a].fillna(0)).iloc[-n:].sum()/1e8); o = h.dropna(subset=["tx_foreign_oi"])
    return dict(day=str(t.date.iloc[-1]), c=float(c.iloc[-1]), m20=float(c.rolling(20).mean().iloc[-1]), m60=float(c.rolling(60).mean().iloc[-1]), iday=str(h.date.iloc[-1]), f1=s("foreign",1), f5=s("foreign",5), t1=s("trust",1), t5=s("trust",5), d1=s("dealer",1), d5=s("dealer",5),
        oi=float(o.tx_foreign_oi.iloc[-1]), oiday=str(o.date.iloc[-1]), vday=str(m.date.iloc[-1]), v=float(v.iloc[-1]), v20=float(v.iloc[-20:].mean()))
