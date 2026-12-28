# 回測主程式。網頁版面在 web.py（內容）、style.css（外觀）、app.js（互動）。用法：python3 engine.py　(需要 pandas pyarrow)
# 每次執行都用最新資料重算全部策略；固定規格不要改。當沖策略在 day_strategies.py／day_engine.py，45/60分波段在 swing_strategies.py／swing_engine.py。
import pandas as pd, numpy as np, json, html, os, datetime as dt
from strategies import STRATEGIES
from day_strategies import DAY
from swing_strategies import SWING
import day_engine, swing_engine, charts, web, market, codes, stocks, universe, stock_data, news, quotes
CAP, FEE, TAX, SLIP, PV = 300000, 30, 0.00002, 2, 10
TF = {"5":"5分K","15":"15分K","D":"日K","45":"45分K","60":"60分K"}
DAILY = "https://raw.githubusercontent.com/Acacer22100/taifex/HEAD/lab-v3/data/curated/"
MIN1 = "https://raw.githubusercontent.com/xswcde12345-byte/tw-kline-data/main/data/shioaji/MXFR1/MXFR1_day_1m.csv.gz"

def load():
    raw = pd.read_parquet(DAILY+"futures-contracts.parquet")
    raw = raw[(raw["product"]=="MTX")&(raw.session=="一般")]
    x = pd.read_parquet(DAILY+"MTX-continuous-research.parquet").merge(
        raw[["date","contract","open","high","low","close"]], on=["date","contract"], how="left")
    x = x.dropna(subset=["open","high","low","close"]).reset_index(drop=True)
    off = x.diff_adjusted - x.unadjusted
    D = pd.DataFrame(dict(o=x.open+off,h=x.high+off,l=x.low+off,c=x.close+off,px=x.open,
        day=pd.to_datetime(x.date).dt.date, roll=x.contract!=x.contract.shift(1)))
    D.loc[0,"roll"] = False
    out = {"D":D}
    m = pd.read_csv(MIN1); t = pd.to_datetime(m.datetime); ok = ~((t.dt.weekday>=5)&(t.dt.year>=2024)); m, t = m[ok], t[ok]   # 1分K時間戳記=收棒時間
    if t.iloc[-1].hour*60+t.iloc[-1].minute < 820: q = t.dt.date < t.iloc[-1].date(); m, t = m[q], t[q]             # 今天日盤還沒走完，先不算
    m["day"] = t.dt.date; mins = t.dt.hour*60+t.dt.minute-525
    for k in ["5","15","45","60"]:
        g = m.assign(b=(mins-1)//int(k)).groupby(["day","b"],sort=True)
        a = g.agg(o=("open","first"),h=("high","max"),l=("low","min"),c=("close","last")).reset_index()
        a["px"] = a.o; a["roll"] = False; out[k] = a
    return out

def official_night():
    """期交所官方夜盤（早上約 06:40 就有，比 1 分K 早 3 小時）：(交易日, 收盤價)"""
    d = pd.read_parquet(DAILY+"futures-contracts.parquet"); d = d[(d["product"]=="MTX")&(d.session=="盤後")&(d.close>0)]; d = d[d.date==d.date.max()].sort_values("volume")
    return pd.to_datetime(d.date.iloc[-1]).date(), float(d.close.iloc[-1])

def make_hold(d, intraday):
    days = d.day.to_numpy()
    def hold(li, lo, si, so):
        pos, out, prev = 0, [], None
        for a,b,c,e,day in zip(np.asarray(li),np.asarray(lo),np.asarray(si),np.asarray(so),days):
            if intraday and day != prev: pos, prev = 0, day
            if (pos==1 and b) or (pos==-1 and e): pos = 0
            if pos==0: pos = 1 if a else -1 if c else 0
            out.append(pos)
        return pd.Series(out)
    return hold

def backtest(d, sig, intraday):
    o,c,px,roll,days = (d[k].to_numpy() for k in ["o","c","px","roll","day"])
    s = sig.to_numpy(); n = len(d)
    cost = lambda p: FEE + p*PV*TAX + SLIP*PV
    pos, eq, tr, curve, trades = 0, CAP, 0.0, np.empty(n), []; log, b0, sides = [], 0, 2
    tt = (d.t0-pd.Timedelta(minutes=1)).tolist() if "t0" in d else None      # 分鐘K：這根開始的時間
    at = lambda i, h=8, mi=45: tt[i].to_pydatetime() if tt else dt.datetime.combine(days[i], dt.time(h, mi)); held = 0
    for i in range(n):
        new_day = intraday and (i==0 or days[i]!=days[i-1])
        last = intraday and (i==n-1 or days[i+1]!=days[i])
        if pos and i:
            g = pos*(o[i]-c[i-1])*PV; eq += g; tr += g
            if roll[i]: k = 2*cost(px[i]); eq -= k; tr -= k; sides += 2
        t = 0 if (i==0 or new_day) else int(s[i-1])
        if t != pos:
            if pos: k = cost(px[i]); eq -= k; trades.append(tr-k); log.append((tr-k, at(b0), at(i), pos, px[b0], px[i], sides, "訊號", None)); tr = 0.0
            if t: k = cost(px[i]); eq -= k; tr = -k; b0 = i; sides = 2
            pos = t
        if pos:
            g = pos*(c[i]-o[i])*PV; eq += g; tr += g
            if last or i==n-1:                      # 當沖收盤平倉 / 期末結算
                k = cost(px[i]); eq -= k; trades.append(tr-k); log.append((tr-k, at(b0), at(i,13), pos, px[b0], c[i]-o[i]+px[i], sides, "收盤" if last else "未平倉", None)); held = pos; tr = 0.0; pos = 0
        curve[i] = eq
    p = pd.Series(trades, dtype=float); w,l = p[p>0], p[p<=0]
    cv = pd.Series(curve); peak = cv.cummax().clip(lower=CAP)
    split = dt.date(2024,1,1) if intraday else dt.date(2019,1,1)
    k = int((d.day < split).sum()); mid = curve[k-1]
    step = max(1,n//150)
    now = dict(pos=held, next=int(s[-1]), leave=bool(held and s[-1] != held), asof=str(days[-1])+" 13:45", last=float(c[-1]-o[-1]+px[-1]))
    if held: now.update(ent=float(px[b0]), since=str(days[b0]), v=float(trades[-1]), stop=None, tgt=None)
    return dict(log=log, sig=now, ddt=day_engine.dd_dates(curve, d.day.tolist()), net=round(eq-CAP), n=len(p), win=len(w)/len(p) if len(p) else 0,
        pf=round(float(w.sum()/-l.sum()),2) if l.sum() else 0, dd=round(float((peak-cv).max())),
        ddp=float(((peak-cv)/peak).max()), aw=round(float(w.mean())) if len(w) else 0,
        al=round(float(l.mean())) if len(l) else 0, a=round(float(mid-CAP)), b=round(float(eq-mid)),
        min=round(float(cv.min())), curve=[round(float(v)) for v in curve[::step]]+[round(float(eq))],
        start=str(d.day.iat[0]), end=str(d.day.iat[-1]))

if __name__ == "__main__":
    data = load(); res = {}
    for s in STRATEGIES:
        res[s[0]] = {k: backtest(d, s[2](d, make_hold(d, k!="D")), k!="D") for k,d in data.items()}
    r = res[STRATEGIES[-1][0]]["D"]; print("最新日K策略", STRATEGIES[-1][0], r["net"], r["n"], r["pf"], f'{r["ddp"]:.0%}')
    days = day_engine.load_days(); mins = swing_engine.load_minutes(); dres = {}
    b = swing_engine.bars(mins, 60); eq = CAP+(b.c-b.o.iloc[0])*PV; pk = eq.cummax()
    dres["_hold"] = dict(net=round(float(eq.iloc[-1]-CAP)), ddp=float(((pk-eq)/pk).max()), dd=round(float((pk-eq).max())))
    print("抱1口多單", dres["_hold"])
    for s in DAY+SWING:
        r = dres[s[0]] = day_engine.stats(days, s[2], s[3]) if s in DAY else swing_engine.stats(mins, s[2], s[3])
        print(s[0], s[1], f"{s[2]}分K", "淨損益", r["net"], "次數", r["n"], f'勝率 {r["win"]:.1%}', "獲利因子", r["pf"], f'回撤 {r["dd"]}（{r["ddp"]:.0%}）', "t", r["t"], web.grade(r)[0], [(p["name"], p["net"]) for p in r["parts"]], "多空", r.get("long"), r.get("short"), "前5筆", r.get("top5"))
    swing_engine.M = mins; charts.write(STRATEGIES, res, dres, data["D"], days, swing_engine)
    if os.path.exists("stocks.json"): os.replace("stocks.json", "stocks.json.prev")
    try: stk = stocks.run_all(); json.dump(stk, open("stocks.json","w"), ensure_ascii=False)
    except Exception as e: stk = json.load(open("stocks.json.prev")); print("⚠️ 股票資料這次沒抓到，沿用上一次的：", type(e).__name__, e)
    old = json.load(open("stocks.json.prev")) if os.path.exists("stocks.json.prev") else {}
    oldq = json.load(open("all.json")).get("q") if os.path.exists("all.json") else None      # 上一次的個股報價
    try:                                                                     # 全市場今日判斷；美股有新資料才重跑全部股票的策略驗證
        new = old.get("wide_end") != stk["us"]["end"] or set(old.get("wide",{})) != {s[0] for s in stocks.LIST}|{"_start","_bad"}
        uni, wide = universe.run(new); json.dump(uni, open("all.json","w"), ensure_ascii=False, separators=(",",":"))
        stk["wide"] = wide or old["wide"]; stk["wide_end"] = stk["us"]["end"]
    except Exception as e:
        uni = json.load(open("all.json")); uni.pop("q",None); stk["wide"], stk["wide_end"] = old["wide"], old["wide_end"]; print("⚠️ 全市場資料這次沒抓到，沿用上一次的：", type(e).__name__, e)
    stk["us"]["six"] = stk["us"]["sum"]; stk["us"]["sum"] = {k:v for k,v in stk["wide"].items() if k[0] != "_"}; stk["us"]["wstart"] = stk["wide"]["_start"]
    for mk,nm in (("tw","台股"),("us","美股")): v = [r[4] for r in uni[mk]]; print(nm, "資料到", max(r[16] for r in uni[mk]), len(v), "檔，分數", {k: v.count(k) for k in sorted({z for z in v if z is not None})}, "不評", v.count(None))
    try: nt = official_night()
    except Exception as e: nt = None; print("⚠️ 官方夜盤沒抓到：", type(e).__name__)
    big = stock_data.big()                                                     # 大盤：季線、三大法人、成交值
    dc = mins[mins.day]; dc = dc.groupby(dc.t.dt.date).close.last(); a,b = dc.iloc[-2:]                      # 微台日盤收盤（換月已調整）
    stk["idx"] = [["台指期","微台近月",float(b),float(b-a),float(b/a-1),str(dc.index[-1])]]+[q for q in stk.get("idx",[]) if q[0]!="台指期"]
    live = {}
    try: live, uni["q"] = quotes.run(uni)                                      # 當下報價，只給人看
    except Exception as e: uni["q"] = {"L":[],"tw":{},"us":{}}; print("⚠️ 當下報價沒抓到，先顯示收盤價：", type(e).__name__, e)
    quotes.keep_q(uni, oldq); json.dump(uni, open("all.json","w"), ensure_ascii=False, separators=(",",":"))
    stk["live"], stk["live_msg"] = quotes.keep(live, old.get("live"), stk["idx"])
    stk["news"] = news.run(old.get("news"))                                  # 首頁新聞標題
    json.dump(stk, open("stocks.json","w"), ensure_ascii=False)
    web.build(res, dres, data["D"], market.compute(mins, dres, big, nt), stk, uni, big)
    for r in list(dres.values())+[z for q in res.values() for z in q.values()]: r.pop("log",None); r.pop("sig",None)
    json.dump(res, open("results.json","w")); json.dump(dres, open("day_results.json","w"))
    codes.write()                                       # 每個策略的 TradingView 與 Python 程式碼
    print("OK index.html", len(res), len(dres)-1)
    print("每次要更新到網站的檔案：index.html results.json day_results.json trades.json charts.json stocks.json all.json codes.json")
