# 波段回測引擎：日盤＋夜盤、可留倉。訊號用 45/60 分K 收盤，下一根開盤成交；停損停利用 1 分K 檢查。
import pandas as pd, numpy as np, datetime as dt
from day_engine import CAP, FEE, TAX, SLIP, PV, PARTS, dd_dates
FULL = "https://raw.githubusercontent.com/xswcde12345-byte/tw-kline-data/main/data/shioaji/MXFR1/MXFR1_1m.csv.gz"

def load_minutes(src=FULL):
    m = pd.read_csv(src); t = pd.to_datetime(m.datetime); k = t.dt.hour*60 + t.dt.minute
    day = (k > 525) & (k <= 825); night = (k > 900) | (k <= 300)
    bad = day & (t.dt.weekday >= 5) & (t.dt.year >= 2024)                 # 週末測試報價
    ok = (day | night) & ~bad; m, t, k, day = [z[ok].reset_index(drop=True) for z in (m, t, k, day)]
    m["t"] = t; m["day"] = day
    base = t.dt.normalize() - pd.to_timedelta((k <= 300).astype(int), unit="D")
    m["sess"] = base.dt.strftime("%Y%m%d") + np.where(day, "D", "N")
    m["k"] = np.where(day, k-525, np.where(k > 900, k-900, k+540))
    if day.iloc[-1] and m.k.iloc[-1] < 295: q = m.sess != m.sess.iloc[-1]; m, t, day = m[q], t[q], day[q]      # 今天日盤還沒走完，先不算
    dates = sorted(t[day].dt.date.unique()); off = np.zeros(len(m)); roll = np.zeros(len(m), bool)
    for y, mo in sorted({(d.year, d.month) for d in dates}):               # 結算日 13:30 換月，價差往前調整
        f = dt.date(y, mo, 1); w = f + dt.timedelta((2-f.weekday()) % 7 + 14); n = [d for d in dates if d >= w]
        if not n: continue
        i = m.index[m.day & (m.t.dt.date == n[0]) & (m.k > 285)]
        if not len(i): i = m.index[m.t > pd.Timestamp(n[0]) + pd.Timedelta(minutes=810)]      # 當天 13:30 後沒資料：用下一盤第一根換月
        if len(i) and i[0] > 0: off[:i[0]] += m.open[i[0]] - m.close[i[0]-1]; roll[i[0]] = True
    m["px"] = m.open; m["roll"] = roll
    for c in ["open","high","low","close"]: m[c] = m[c] + off
    return m

def bars(m, tf):
    g = m.groupby((m.sess != m.sess.shift()).cumsum()*1000 + (m.k-1)//tf, sort=True)
    d = g.agg(o=("open","first"), h=("high","max"), l=("low","min"), c=("close","last"), px=("px","first"), roll=("roll","any"), t=("t","last"), t0=("t","first")).reset_index(drop=True)
    z = m.k.iloc[-1]; cut = z % tf and z < (295 if m.day.iloc[-1] else 835)      # 最後一根還沒收盤就先不用
    size = g.size().to_numpy(); d["e"] = np.cumsum(size); d["s"] = d.e - size
    pc = d.c.shift(1); d["atr"] = pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1).rolling(20).mean()
    return d.iloc[:-1].reset_index(drop=True) if cut else d

def run(m, d, sig):
    """回傳 (每筆紀錄, 資金曲線, 目前部位)。每筆：(出場K時間, 損益, 方向, 進場時間, 出場時間, 進場價, 出場價, 成本邊數, 出場原因, 進場時停損價)；價格是當時真實價格"""
    n = len(d); B = lambda q: np.zeros(n,bool) if q is None else q.fillna(False).to_numpy(bool)
    F = lambda q: None if q is None else q.to_numpy(float)
    le,se,lx,sx = (B(sig.get(q)) for q in ("le","se","lx","sx")); SL,TP,TR = (F(sig.get(q)) for q in ("sl","tp","trail"))
    o,h,l,c,px,roll,s0,e0 = (d[q].to_numpy() for q in ("o","h","l","c","px","roll","s","e"))
    MT = m.t; adj = px - o; one = pd.Timedelta(minutes=1); sides = 2; stop0 = 0.0; now = None
    MO,MH,ML = (m[q].to_numpy() for q in ("open","high","low")); cost = lambda p: FEE + p*PV*TAX + SLIP*PV
    pos = 0; ent = stop = best = trail = extra = 0.0; tgt = None; out = []; eq = CAP; curve = np.empty(n); ti = 0
    def close(p, i, why, when):
        nonlocal pos, eq
        v = pos*(p-ent)*PV - cost(px[ti]) - cost(px[i]) - extra; out.append((d.t.iat[i], v, pos, MT.iat[s0[ti]]-one, when, ent+adj[ti], p+adj[i], sides, why, stop0+adj[ti] if stop0 > -1e8 else None)); eq += v; pos = 0
    for i in range(1, n):
        j = i-1
        if pos:                                                            # 上一根收盤的出場訊號
            if (lx[j] or se[j]) if pos > 0 else (sx[j] or le[j]): close(o[i], i, "訊號", MT.iat[s0[i]]-one)
        if not pos and le[j] != se[j] and SL[j] > 0:
            pos = 1 if le[j] else -1; ent = best = o[i]; ti = i; extra = 0.0; stop = stop0 = ent-pos*SL[j]; sides = 2
            tgt = ent+pos*TP[j] if TP is not None else None; trail = TR[j] if TR is not None else 0
        if pos:
            if roll[i]: extra += 2*cost(px[i]); sides += 2
            if (l[i] <= stop if pos > 0 else h[i] >= stop) or (tgt is not None and (h[i] > tgt if pos > 0 else l[i] < tgt)):
                for q in range(s0[i], e0[i]):
                    if ML[q] <= stop if pos > 0 else MH[q] >= stop: close(min(MO[q],stop) if pos > 0 else max(MO[q],stop), i, "停損" if stop == stop0 else "移動停損", MT.iat[q]); break
                    if tgt is not None and (MH[q] > tgt if pos > 0 else ML[q] < tgt): close(tgt, i, "停利", MT.iat[q]); break
        if pos:
            best = max(best,c[i]) if pos > 0 else min(best,c[i])
            if trail: stop = max(stop,best-trail) if pos > 0 else min(stop,best+trail)
        curve[i] = eq + (pos*(c[i]-ent)*PV - extra if pos else 0)
    L = n-1; nx = 0 if le[L] == se[L] else 1 if le[L] else -1
    now = dict(pos=pos, leave=bool(pos and ((lx[L] or se[L]) if pos > 0 else (sx[L] or le[L]))), next=nx, asof=str(MT.iat[-1])[:16], last=float(m.close.iat[-1]))
    if pos:
        now.update(ent=ent+adj[ti], since=str(MT.iat[s0[ti]]-one)[:16], stop=float(stop+adj[L]) if stop > -1e8 else None, tgt=None if tgt is None else float(tgt+adj[L]))
        close(c[-1], n-1, "未平倉", MT.iat[-1]); curve[-1] = eq; now["v"] = float(out[-1][1])
    curve[0] = CAP
    return out, curve, now

def stats(m, tf, fn, cache={}):
    only = getattr(fn, "day_only", False); key = (tf, only)
    if only:
        if "mday" not in cache: cache["mday"] = m[m.day].reset_index(drop=True)
        m = cache["mday"]
    if key not in cache: cache[key] = bars(m, tf)
    d = cache[key]; T, cv, now = run(m, d, fn(d)); p = np.array([a[1] for a in T]); yr = np.array([a[0].year for a in T]); sd = np.array([a[2] for a in T])
    def seg(q):
        w, x = q[q>0], q[q<=0]
        return dict(net=round(float(q.sum())), n=len(q), win=float(len(w)/len(q)) if len(q) else 0, pf=round(float(w.sum()/-x.sum()),2) if len(x) and x.sum() else 0)
    r = seg(p); pk = np.maximum(np.maximum.accumulate(cv), CAP); w, x = p[p>0], p[p<=0]
    r.update(log=[(q[1],q[3],q[4],q[2],q[5],q[6],q[7],q[8],q[9]) for q in T], sig=now, ddt=dd_dates(cv, d.t.dt.date.tolist()), dd=round(float((pk-cv).max())), ddp=float(((pk-cv)/pk).max()), aw=round(float(w.mean())), al=round(float(x.mean())), avg=round(float(p.mean())),
             t=round(float(p.mean()/p.std(ddof=1)*len(p)**.5),2), min=round(float(cv.min())), long=round(float(p[sd>0].sum())), short=round(float(p[sd<0].sum())),
             top5=round(float(np.sort(p)[-5:].sum())), parts=[dict(name=a, **seg(p[(yr>=b)&(yr<=c)])) for a,b,c in PARTS],
             years={int(y): round(float(p[yr==y].sum())) for y in sorted(set(yr))},
             curve=[round(float(z)) for z in cv[::max(1,len(cv)//150)]]+[round(float(cv[-1]))], start=str(d.t.iat[0].date()), end=str(d.t.iat[-1].date()))
    return r

if __name__ == "__main__":
    import sys
    from swing_strategies import SWING
    m = load_minutes(*sys.argv[1:2]); b = bars(m,60); print(len(m), int(m.roll.sum()), "rolls; hold 1 lot", round((b.c.iat[-1]-b.o.iat[0])*PV), "raw", round((m.px.iat[-1]-m.px.iat[0])*PV))
    for s in SWING:
        r = stats(m, s[2], s[3])
        print(s[0], s[1], s[2], r["net"], "n",r["n"], f'win {r["win"]:.1%}', "pf",r["pf"], f'dd {r["dd"]} {r["ddp"]:.0%}', "t",r["t"], "L/S",r["long"],r["short"],"top5",r["top5"],"min",r["min"])
        print("   ", [(q["net"],q["n"],q["pf"]) for q in r["parts"]], r["years"])
