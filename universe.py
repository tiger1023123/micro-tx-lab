# 全市場：台股約 2,000 檔、美股約 600 檔的今日判斷（all.json，規則在 judge.py），以及美股全部股票的策略驗證。engine.py 會呼叫 run()。
import pandas as pd, numpy as np, json, io, gzip, datetime as dt
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import stock_data as SD, stocks as K, judge as J
M = f"{SD.G}maxhse/tw-stock-data/HEAD/data/"; day0 = np.datetime64("1970-01-01")
REPO = "https://github.com/chenyicheng2008/TWSTOCK/releases/download/latest/tw_all_daily_1yr.csv.gz"
# 和 stocks.py 同樣的比例標準：5/6 檔賺、3/6 檔贏過抱著、三段都賺＝可行；4/6 檔賺＝觀察中
NEW = {"ANT"}   # 剛上市、使用者指定要看的美股：資料不到 130 天先只列現況（不評），滿了自動照一般規則
def judge(R):
    n = len(R); win = sum(r[0] > 0 for r in R); beat = sum(r[1]/max(r[2],.01) > r[3]/max(r[4],.01) for r in R); ann = float(np.mean([r[1] for r in R]))
    sg = [float(np.mean([r[5][i] for r in R if r[5][i] is not None])) for i in range(3)]
    g = "ok" if win/n >= 5/6 and min(sg) > 0 and beat/n >= .5 else "watch" if ann > 0 and win/n >= 4/6 else "out"
    return dict(g=g, n=n, win=win, beat=beat, ann=ann, dd=float(np.mean([r[2] for r in R])), seg=sg, hann=float(np.mean([r[3] for r in R])), hdd=float(np.mean([r[4] for r in R])))

def pack(code, name, f, s, inv, i5, f5, val, day, mk, rs=None):
    """[代號, 名稱, 收盤, 漲跌%, 判斷分數（null＝不評）, 離一年高點%, 月線, 季線, 投信5日占量%, 外資5日占量%, 量比, 放量創高, 失效價, 20日低, 20日高, 成交值, 日期, 半年強度%]"""
    g = lambda v: None if v is None else float(f"{v:.5g}"); p = lambda v: None if v is None else round(v*100,1); a,b = J.Q[mk]
    return [code, name, g(f["L"]), round(f["chg"]*100,2), s, p(f["hi"]), g(f["m20"]), g(f["m60"]), p(i5), p(f5), round(f["vr"],1), int(f["brk"]), g(inv), p(a*f["sd"]), p(b*f["sd"]), round(float(val),2), day, rs]

def insti(days):
    """最近幾天每檔的外資、投信買賣超（股）"""
    def one(d):
        try: x = json.loads(gzip.decompress(SD.get(M+f"insti/{d:%Y}/{d}.json.gz"))); return {**(x.get("tpex") or {}), **(x.get("twse") or {})}
        except Exception: return None
    with ThreadPoolExecutor(8) as e: R = list(e.map(one, days))
    return R

def topup(d):
    """主要來源慢一兩天時，用每日全市場檔補上；遇到除權息就把舊價格往下調"""
    have = d.groupby("day").size(); last = max(k for k,n in have.items() if n > 500); new = []; t = last
    while (t := t+dt.timedelta(1)) <= dt.datetime.now(ZoneInfo("Asia/Taipei")).date():
        if t.weekday() > 4: continue
        try: x = json.loads(gzip.decompress(SD.get(M+f"ohlcv/{t:%Y}/{t}.json.gz")))
        except Exception: continue
        new += [(c, t, *q[:5]) for mk in ("tpex","twse") for c,q in (x.get(mk) or {}).items() if q[3]]
    if not new: return d
    d = d[d.day <= last]; e = pd.read_csv(io.BytesIO(SD.get(M+"market/exdiv.csv")), dtype=dict(code=str)); e["day"] = pd.to_datetime(e.date).dt.date
    e = e[(e.day > last)&(e.day <= new[-1][1])&(e.before > 0)&(e.ref > 0)]; k = d.symbol.map((e.ref/e.before).groupby(e.code).prod()).fillna(1.0)
    d = d.assign(**{c: d[c]*k for c in ("open","high","low","close")}); keep = set(d.symbol)
    return pd.concat([d, pd.DataFrame([z for z in new if z[0] in keep], columns=["symbol","day","open","high","low","close","volume"])], ignore_index=True)

def tw_rows():
    d = pd.read_csv(io.BytesIO(SD.get(REPO)), dtype=dict(symbol=str), compression="gzip"); nm = json.loads(SD.get(M+"ohlcv/names.json")); d["day"] = pd.to_datetime(d.date).dt.date
    d = topup(d); cnt = d.groupby("day").size(); last = max(k for k,n in cnt.items() if n > 500); D5 = sorted(k for k,n in cnt.items() if n > 500)[-5:]; I = insti(D5); has = [x is not None for x in I]
    if not all(has): print("⚠️ 三大法人少了", [str(a) for a,b in zip(D5,has) if not b], "，這幾天先不算")
    out = []
    for c,g in d.groupby("symbol"):
        g = g[(g.close>0)&(g.day<=last)].sort_values("day").drop_duplicates("day"); x = g.rename(columns=dict(open="o",high="h",low="l",close="c",volume="v")).reset_index(drop=True)
        if len(x) < 80 or (last-x.day.iloc[-1]).days > 5: continue
        f = J.facts(x); vd = dict(zip(x.day, x.v)); ok = [i for i in range(5) if has[i] and D5[i] in vd]; tv = sum(vd[D5[i]] for i in ok); i5 = f5 = None
        if tv > 0: i5 = sum((I[i].get(c) or [0,0])[1] or 0 for i in ok)/tv; f5 = sum((I[i].get(c) or [0,0])[0] or 0 for i in ok)/tv
        val = float((x.v*x.c).iloc[-20:].mean()); rated = c[0] != "0" and val > 3e7 and len(x) >= 125 and i5 is not None
        s, inv = J.tw(f, i5, f5) if rated else (None, None)
        out.append(pack(c, nm.get(c,c), f, s, inv, i5, f5, x.v.iloc[-1]*x.c.iloc[-1]/1e8, str(x.day.iloc[-1]), "tw"))          # 成交值：億元
    return out

def load_us():
    new = json.loads(SD.get(M+"us/k_new.json")); G = json.loads(SD.get(M+"us/groups.json")); lt = json.loads(SD.get(M+"us/latest.json")); etf = {x["s"] for x in lt["etf"]}|{x["s"] for x in lt["index"]}
    code = [c for c in new if not c.startswith("^")]
    def one(c):
        for k in range(3):                                                   # 偶爾會斷線，再試一次
            try: u = json.loads(SD.get(M+f"us/k/{c}.json")); break
            except Exception: u = None
        if u is None: return c, None
        a = np.array([u["t"],u["o"],u["h"],u["l"],u["c"],u["v"]],dtype=object).T.tolist(); L = a[-1][0]; a += [z for z in new[c] if z[0] > L]
        x = pd.DataFrame(a, columns=["t","o","h","l","c","v"]).astype(float); x["day"] = pd.to_datetime(x.t, unit="D").dt.date; return c, x
    with ThreadPoolExecutor(24) as e: R = dict(e.map(one, code))
    names = {**G.get("names",{}), **dict(SD.US)}; return {c:x for c,x in R.items() if x is not None and (len(x) > 80 or c in NEW and len(x) > 20)}, names, etf

def test(a):
    c, d = a; pc = d.c.shift(1); d["atr"] = pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1).rolling(20).mean(); d["t"] = pd.to_datetime(d.day); days = d.day.tolist()
    q = (d.c/d.o.iloc[0]).to_numpy(); h = K.rate(np.r_[1.0,q[1:]], days); out = {}
    for s in K.LIST:
        eq,log,_ = K.simulate(d, K.signals(s,d), *K.COST["us"]); r = K.rate(eq,days); out[s[0]] = (r["ret"],r["ann"],r["dd"],h["ann"],h["dd"],K.seg(eq,days))
    return out

def run(verify=True):
    tw = tw_rows(); D, names, etf = load_us(); us = []; HR = {}
    for c,x in D.items():
        if len(x) >= 130 and not J.bad(x.c.iloc[-260:]): HR[c] = float(x.c.iloc[-1]/x.c.iloc[-127]-1)
    order = sorted(v for c,v in HR.items() if c not in etf)
    for c in HR:
        x = D[c].reset_index(drop=True); f = J.facts(x); us.append(pack(c, names.get(c,"") or c, f, J.us(f), None, None, None, float(x.v.iloc[-1])*f["L"]/1e5, str(x.day.iloc[-1]), "us", round(100*np.searchsorted(order,HR[c])/len(order))))   # v 是千股 → 億美元
    for c in sorted((NEW & D.keys())-HR.keys()):                          # 新上市：沒有季線，也不估 20 天範圍和半年強弱
        x = D[c].reset_index(drop=True); f = J.facts(x); f["brk"] = False
        if len(x) < 60: f["m60"] = None
        r = pack(c, names.get(c,"") or c, f, None, None, None, None, float(x.v.iloc[-1])*f["L"]/1e5, str(x.day.iloc[-1]), "us"); r[13] = r[14] = None; us.append(r)
    out = dict(tw=sorted(tw,key=lambda r:-r[15]), us=sorted(us,key=lambda r:-r[15])); S = None
    if verify:
        A = [(c, SD.clean(x)) for c,x in D.items() if c not in etf and len(x) > 750 and not J.bad(x.c)]   # 至少 3 年資料，而且股價沒有異常跳動
        with ProcessPoolExecutor() as e: R = list(e.map(test, A, chunksize=8))
        S = {s[0]: judge([r[s[0]] for r in R]) for s in K.LIST}; S["_start"] = str(min(d.day.iloc[0] for _,d in A)); S["_bad"] = sorted(c for c,x in D.items() if c not in etf and len(x) > 750 and J.bad(x.c))
    return out, S
if __name__ == "__main__":
    import time; t = time.time(); a, S = run(False); print("今日判斷", len(a["tw"]), len(a["us"]), round(time.time()-t), "秒"); print(a["tw"][:3], a["us"][:3], len(json.dumps(a,ensure_ascii=False,separators=(",",":"))))
    a, S = run(); print("含驗證", round(time.time()-t), "秒", S["_start"])
    for s in K.LIST: q = S[s[0]]; print(f'{s[1]:<20}{q["g"]:<6} {q["win"]}/{q["n"]} 贏抱著 {q["beat"]} 年化 {q["ann"]:.1%} 回撤 {q["dd"]:.0%} 三段 {[round(v,2) for v in q["seg"]]} 抱著 {q["hann"]:.1%} {q["hdd"]:.0%}')
