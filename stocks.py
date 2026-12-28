# 台股、美股的策略驗證（日K、只做多、每次用全部資金、賺賠滾入下一筆）。engine.py 會呼叫 run_all()，結果寫進 stocks.json。
# 評級標準在看到成績之前就定好，不要為了好看而改：
#   可行＝6 檔至少 5 檔賺、三段時間平均都賺、至少 3 檔的「年化報酬÷最大回撤」贏過買進抱著
#   觀察中＝平均有賺，而且至少 4 檔賺；其餘＝不可行
import pandas as pd, numpy as np, json, datetime as dt
import stock_data as SD
from strategies import STRATEGIES
from swing_strategies import SWING, s24
COST = dict(tw=(0.001925,0.001925), us=(0.0012,0.0012)); ETF = {"0050","0056"}      # 每邊手續費＋滑價；台股賣出另加證交稅
SEGS = [("2010–2015",2010,2015),("2016–2020",2016,2020),("2021–現在",2021,2100)]
SKIP = {"S23","S27"}                                                              # 要看盤中時間，日K 不能測。新的 45、60分K 策略如果有用到時間，要加進來
LIST = [s for s in STRATEGIES]+[s for s in SWING if s[0] not in SKIP]
def cost(mk, code): b, s = COST[mk]; return b, s+((0.001 if code in ETF else 0.003) if mk=="tw" else 0)

def signals(s, d):
    """回傳 (進場, 出場, 停損距離, 停利距離, 移動停損距離)，都是當根收盤才知道"""
    if s in STRATEGIES:
        got = {}
        s[2](d, lambda li,lo,si,so: got.update(le=li, lx=lo) or pd.Series(0, index=d.index)); return got["le"], got["lx"], None, None, None
    q = s[3](d); lx = q.get("lx"); se = q["se"]; lx = se if lx is None else (lx.fillna(False).astype(bool) | se.fillna(False).astype(bool))
    sl = q["sl"]; return q["le"], lx, None if s[0]=="S24" else sl, q.get("tp"), q.get("trail")

def simulate(d, sig, cb, cs):
    le, lx, SL, TP, TR = [None if z is None else pd.Series(z).fillna(0).to_numpy() for z in sig]; le, lx = le.astype(bool), lx.astype(bool)
    o,h,l,c = (d[k].to_numpy(float) for k in "ohlc"); n = len(d); cash, sh, log = 1.0, 0.0, []; eq = np.ones(n); ent = stop = tgt = best = trail = 0; i0 = 0; day = d.day.tolist()
    def out(p, i, why):
        nonlocal cash, sh
        v = sh*p*(1-cs); log.append((v/base-1, day[i0], day[i], ent, p, why)); cash, sh = v, 0.0
    base = 1.0
    for i in range(1, n):
        j = i-1
        if sh and lx[j]: out(o[i], i, "訊號")
        if not sh and le[j] and not lx[j] and (SL is None or SL[j] > 0):
            base = cash; ent = best = o[i]; sh = cash/(ent*(1+cb)); cash = 0.0; i0 = i; stop = ent-SL[j] if SL is not None else -1; tgt = ent+TP[j] if TP is not None else np.inf; trail = TR[j] if TR is not None else 0
        if sh:
            if l[i] <= stop: out(min(o[i],stop), i, "停損")
            elif h[i] > tgt: out(max(o[i],tgt) if o[i] > tgt else tgt, i, "停利")
        if sh:
            best = max(best, c[i])
            if trail: stop = max(stop, best-trail)
        eq[i] = cash+sh*c[i]*(1-cs)
    pos = bool(sh); now = dict(pos=pos, buy=bool(not pos and le[-1] and not lx[-1]), sell=bool(pos and lx[-1]), ent=float(ent) if pos else None, since=str(day[i0]) if pos else None, stop=float(stop) if pos and stop > 0 else None)
    if pos: out(c[-1], n-1, "未平倉")
    return eq, log, now

def rate(eq, day):
    y = (day[-1]-day[0]).days/365.25; pk = np.maximum.accumulate(eq); dd = float(((pk-eq)/pk).max()); return dict(ret=float(eq[-1]/eq[0]-1), ann=float((eq[-1]/eq[0])**(1/y)-1), dd=dd)
def seg(eq, day):
    out = []; Y = np.array([z.year for z in day])
    for _,a,b in SEGS:
        k = np.flatnonzero((Y>=a)&(Y<=b)); out.append(float(eq[k[-1]]/eq[max(0,k[0]-1)]-1) if len(k) > 100 else None)
    return out
def judge(R):
    win = sum(r["ret"] > 0 for r in R); beat = sum(r["ann"]/max(r["dd"],.01) > r["hold"]["ann"]/r["hold"]["dd"] for r in R); avg = np.mean([r["ann"] for r in R])
    sg = [np.mean([r["seg"][i] for r in R if r["seg"][i] is not None]) for i in range(3)]
    g = "ok" if win >= 5 and min(sg) > 0 and beat >= 3 else "watch" if avg > 0 and win >= 4 else "out"
    return dict(g=g, n=len(R), win=win, beat=beat, ann=float(avg), dd=float(np.mean([r["dd"] for r in R])), seg=[float(z) for z in sg], hann=float(np.mean([r["hold"]["ann"] for r in R])), hdd=float(np.mean([r["hold"]["dd"] for r in R])))

def run_all():
    out = {}
    for mk, syms, load in (("tw",SD.TW,SD.tw),("us",SD.US,SD.us)):
        D = {c: load(c) for c,_ in syms}; M = dict(syms=[(c,n) for c,n in syms], res={}, sum={}, start=str(min(d.day.iloc[0] for d in D.values())), end=str(max(d.day.iloc[-1] for d in D.values()))); H = {}
        for c,d in D.items():
            pc = d.c.shift(1); d["atr"] = pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1).rolling(20).mean(); d["t"] = pd.to_datetime(d.day)
            q = (d.c/d.o.iloc[0]).to_numpy(); H[c] = rate(np.r_[1.0,q[1:]], d.day.tolist())
        for s in LIST:
            R = []
            for c,d in D.items():
                cb,cs = cost(mk,c); eq,log,now = simulate(d, signals(s,d), cb, cs); p = np.array([x[0] for x in log]) if log else np.zeros(1); w,z = p[p>0],p[p<=0]
                R.append(dict(code=c, **rate(eq,d.day.tolist()), n=len(log), win=float((p>0).mean()), pf=round(float(w.sum()/-z.sum()),2) if len(z) and z.sum() else 0, seg=seg(eq,d.day.tolist()), hold=H[c], now=now, last=[[str(x[1]),str(x[2]),round(x[3],2),round(x[4],2),round(x[0],4),x[5]] for x in log[-5:]], curve=[round(float(v),3) for v in eq[::max(1,len(eq)//120)]]+[round(float(eq[-1]),3)]))
            M["res"][s[0]] = R; M["sum"][s[0]] = judge(R)
        out[mk] = M
    out["idx"] = SD.indices(); return out
if __name__ == "__main__":
    x = run_all(); json.dump(x, open("stocks.json","w"), ensure_ascii=False)
    for mk in ("tw","us"):
        print(mk, x[mk]["start"], x[mk]["end"])
        for s in LIST:
            q = x[mk]["sum"][s[0]]; print(f'{s[1]:<22} {q["g"]:<6} 賺{q["win"]}/6 贏抱著{q["beat"]}/6 年化{q["ann"]:.1%} 回撤{q["dd"]:.0%} 三段{[round(v,2) for v in q["seg"]]} | 抱著 {q["hann"]:.1%} {q["hdd"]:.0%} n{[r["n"] for r in x[mk]["res"][s[0]]]}')
