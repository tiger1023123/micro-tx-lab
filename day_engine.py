# 當沖回測引擎。訊號在 5/15 分K 收盤判斷，下一分鐘開盤成交；停損停利用 1 分K 檢查。
import pandas as pd, numpy as np, datetime as dt
from types import SimpleNamespace as NS
CAP, FEE, TAX, SLIP, PV = 300000, 30, 0.00002, 2, 10
MIN1 = "https://raw.githubusercontent.com/xswcde12345-byte/tw-kline-data/main/data/shioaji/MXFR1/MXFR1_day_1m.csv.gz"
PARTS = [("2020–2022", 2020, 2022), ("2023–2024", 2023, 2024), ("2025–2026", 2025, 2100)]

def load_days(src=MIN1):
    m = pd.read_csv(src); t = pd.to_datetime(m.datetime)
    ok = ~((t.dt.weekday >= 5) & (t.dt.year >= 2024)); m, t = m[ok].reset_index(drop=True), t[ok].reset_index(drop=True)   # 2024起週末沒有日盤，濾掉測試報價
    m["d"] = t.dt.date; m["k"] = t.dt.hour*60 + t.dt.minute - 525      # 收棒分鐘 1..300
    if m.k.iloc[-1] < 295: m = m[m.d < m.d.iloc[-1]]                     # 今天日盤還沒走完，先不算
    alld = sorted(m.d.unique()); settle = set()
    for y, mo in sorted({(d.year, d.month) for d in alld}):              # 結算日=第三個週三，遇假日順延
        f = dt.date(y, mo, 1); w = f + dt.timedelta((2 - f.weekday()) % 7 + 14)
        n = [d for d in alld if d >= w]
        if n: settle.add(n[0])
    days, prev, tr, rg, moves, cl = [], None, [], [], [], []
    for d, g in m.groupby("d", sort=True):
        full = g; s = d in settle
        if s: g = g[g.k <= 285]                                          # 13:30 後是下個月合約
        if len(g) < 30: continue
        a = {c: g[c].to_numpy(float) for c in ["open","high","low","close","volume"]}; k = g.k.to_numpy()
        H, L, C = a["high"].max(), a["low"].min(), a["close"][-1]
        mv = np.full(301, np.nan); mv[k] = np.abs(a["close"]/a["open"][0]-1); mv = pd.Series(mv).ffill().to_numpy()
        if prev and len(rg) >= 20:
            days.append(NS(d=d, k=k, **a, pc=prev[0], ph=prev[1], pl=prev[2], atr14=np.mean(tr[-14:]),
                           rng20=np.mean(rg[-20:]), ma20=np.mean(cl[-20:]), noise=np.nan_to_num(pd.DataFrame(moves[-14:]).mean().to_numpy())))
        tr.append(max(H-L, abs(H-prev[0]), abs(L-prev[0])) if prev else H-L); rg.append(H-L); moves.append(mv)
        roll = 0.0
        if s and (full.k > 285).any(): roll = float(full[full.k > 285].open.iloc[0]) - C
        cl = [z+roll for z in cl[-60:]] + [float(full.close.iloc[-1])]      # 收盤價，換月價差往前調整
        prev = (float(full.close.iloc[-1]), H+roll, L+roll)
    return days

def run_day(D, tf, fn):
    """回傳當天每筆：(損益, 進場時間, 出場時間, 方向, 進場價, 出場價, 成本邊數, 出場原因, 停損價)"""
    T0 = dt.datetime.combine(D.d, dt.time(8,45)); at = lambda q: T0 + dt.timedelta(minutes=int(q)); te = None
    x = NS(o=[], h=[], l=[], c=[], pos=0, n=0, mem={}, vwap=None, noise=None, pc=D.pc, ph=D.ph, pl=D.pl, atr14=D.atr14, rng20=D.rng20, ma20=D.ma20, end=int(D.k[-1]), t=0)
    out, order, bar, pv, vol = [], None, None, 0.0, 0.0; e = sl = tp = 0
    cost = lambda p: FEE + p*PV*TAX + SLIP*PV
    def close(px, q, why): out.append(((x.pos*(px-e))*PV - cost(e) - cost(px), te, at(q), x.pos, e, px, 2, why, sl)); x.pos = 0
    N = len(D.k)
    for i in range(N):
        o,h,l,c,v,k = D.open[i],D.high[i],D.low[i],D.close[i],D.volume[i],int(D.k[i])
        if order == "exit" and x.pos: close(o, k-1, "訊號")
        elif isinstance(order, dict) and not x.pos and i < N-1:
            s = order["side"]; e = o
            sl = order["sl_px"] if "sl_px" in order else e - s*order["sl"]
            tp = order["tp_px"] if "tp_px" in order else e + s*order["tp"] if order.get("tp") else None
            if (e-sl)*s > 0 and (tp is None or (tp-e)*s > 0): x.pos = s; x.n += 1; te = at(k-1)
        order = None
        if x.pos:
            s = x.pos
            if (l <= sl if s > 0 else h >= sl): close(min(o,sl) if s > 0 else max(o,sl), k, "停損")
            elif tp is not None and (h > tp if s > 0 else l < tp): close(tp, k, "停利")      # 要穿過才算成交
        pv += (h+l+c)/3*v; vol += v; x.vwap = pv/vol if vol else c
        b = (k-1)//tf
        if b != bar: bar = b; x.o.append(o); x.h.append(h); x.l.append(l); x.c.append(c)
        else: x.h[-1] = max(x.h[-1],h); x.l[-1] = min(x.l[-1],l); x.c[-1] = c
        if i == N-1:
            if x.pos: close(c, k, "收盤")
        elif (D.k[i+1]-1)//tf != b:
            x.t = (b+1)*tf; x.noise = D.noise[min(x.t,300)]; order = fn(x)
    return out

def dd_dates(eq, dates):
    """最大回撤（金額）時段：高點日、低點日、回到高點日（還沒回來則為 None）"""
    v = np.concatenate([[CAP], np.asarray(eq, float)]); D = [dates[0]] + list(dates)
    pk = np.maximum.accumulate(v); lo = int(np.argmax(pk - v)); hi = int(np.flatnonzero(v[:lo+1] == pk[lo])[-1])
    back = np.flatnonzero(v[lo:] >= pk[lo]); f = lambda i: str(D[i])[:10]
    return dict(hi=f(hi), lo=f(lo), back=f(lo + int(back[0])) if len(back) else None)

def stats(days, tf, fn):
    log = [q for D in days for q in run_day(D, tf, fn)]
    if not log: return dict(log=[], sig=None, net=0, n=0, win=0, pf=0, dd=0, ddp=0, start=str(days[0].d), end=str(days[-1].d))   # 這個週期沒有交易
    T = [(q[1].date(), q[0]) for q in log]
    p = np.array([a[1] for a in T]); yr = np.array([a[0].year for a in T])
    def seg(q):
        w, l = q[q>0], q[q<=0]
        return dict(net=round(float(q.sum())), n=len(q), win=float(len(w)/len(q)) if len(q) else 0, pf=round(float(w.sum()/-l.sum()),2) if len(l) and l.sum() else 0)
    r = seg(p); eq = CAP + np.cumsum(p); pk = np.maximum(np.maximum.accumulate(eq), CAP); w, l = p[p>0], p[p<=0]
    step = max(1, len(eq)//150)
    r.update(log=log, sig=None, ddt=dd_dates(eq, [a[0] for a in T]), dd=round(float((pk-eq).max())), ddp=float(((pk-eq)/pk).max()), aw=round(float(w.mean())) if len(w) else 0, al=round(float(l.mean())) if len(l) else 0, avg=round(float(p.mean())),
             t=round(float(p.mean()/p.std(ddof=1)*len(p)**.5),2), min=round(float(eq.min())),
             parts=[dict(name=a, **seg(p[(yr>=b)&(yr<=c)])) for a,b,c in PARTS],
             years={int(y): round(float(p[yr==y].sum())) for y in sorted(set(yr))},
             curve=[CAP]+[round(float(z)) for z in eq[::step]]+[round(float(eq[-1]))], start=str(days[0].d), end=str(days[-1].d))
    return r

if __name__ == "__main__":
    import sys
    from day_strategies import DAY
    days = load_days(*sys.argv[1:2]); print(len(days), days[0].d, days[-1].d)
    for s in DAY:
        r = stats(days, s[2], s[3])
        print(s[0], s[1], f'{s[2]}分', r["net"], "n",r["n"], f'win {r["win"]:.1%}', "pf",r["pf"], f'dd {r["dd"]} {r["ddp"]:.0%}', "avg",r["avg"], "t",r["t"])
        print("   ", [(q["net"], q["n"], round(q["win"],2), q["pf"]) for q in r["parts"]], r["years"])
