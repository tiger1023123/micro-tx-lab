# 產生網頁用的 trades.json（逐筆交易）與 charts.json（進出場圖解）。
# 新策略想在圖上顯示輔助線：在 DAY_LINES／SWING_LINES／D_LINES 加一筆（最多 3 條），不加也能正常顯示。
import json, numpy as np, pandas as pd, datetime as dt
sma = lambda s,n: s.rolling(n).mean()
ema = lambda s,n: s.ewm(span=n, adjust=False, min_periods=n).mean()
def rng(D, k): m = D.k <= k; return D.high[m].max(), D.low[m].min()
def noise(D, n, tf):
    q = np.array([D.noise[min((j+1)*tf,300)] for j in range(n)]); o = D.open[0]
    return {"正常晃動上緣": max(o,D.pc)*(1+q), "正常晃動下緣": min(o,D.pc)*(1-q)}
def pivot(d):
    return {"100根均線": sma(d.c,100), "最近轉折高點": d.h.where(d.h==d.h.rolling(11,center=True).max()).shift(5).ffill(), "最近轉折低點": d.l.where(d.l==d.l.rolling(11,center=True).min()).shift(5).ffill()}
def boll(d): m, s = sma(d.c,20), d.c.rolling(20).std(); return {"20根均線": m, "布林上軌": m+2*s, "布林下軌": m-2*s}
def vwap(D, n, tf):
    q = (D.high+D.low+D.close)/3; v = np.cumsum(q*D.volume)/np.maximum(np.cumsum(D.volume),1); g = (D.k-1)//tf
    return {"VWAP（當天成交均價）": [v[g==j][-1] for j in sorted(set(g))]}
DAY_LINES = {
 "S28": lambda D,n,tf: {"今天開盤價": D.open[0], "月線": D.ma20},
 "S26": lambda D,n,tf: {"昨天最高點": D.ph, "昨天最低點": D.pl},
 "S25": lambda D,n,tf: dict(zip(("前30分鐘高點","前30分鐘低點","月線"), (*rng(D,30), D.ma20))),
 "S22": vwap,
 "S08": lambda D,n,tf: dict(zip(("第一小時高點","第一小時低點"), rng(D,60))),
 "S09": lambda D,n,tf: dict(zip(("前30分鐘高點","前30分鐘低點"), rng(D,30))),
 "S10": lambda D,n,tf: {"昨天收盤價": D.pc}, "S11": noise,
 "S12": lambda D,n,tf: {"昨天最高點": D.ph, "昨天最低點": D.pl}, "S13": lambda D,n,tf: {"昨天收盤價": D.pc}}
def box(d):
    from swing_strategies import day_box
    day, _, hi, lo = day_box(d)
    return {"日盤最高點": hi.where(~day).ffill(), "日盤最低點": lo.where(~day).ffill()}
from swing_strategies import s24
def _st(d): s24(d); return {"SuperTrend 線": s24.line}
def _ref(d):
    from swing_strategies import day_ref
    _, pc, ma, _, _, _ = day_ref(d); return {"昨天日盤收盤": pc.ffill(), "月線": ma.ffill()}
SWING_LINES = {
 "S27": _ref,
 "S24": _st,
 "S14": lambda d: {"前55根最高": d.h.rolling(55).max().shift(1), "前55根最低": d.l.rolling(55).min().shift(1)},
 "S15": lambda d: {"EMA20": ema(d.c,20), "EMA50": ema(d.c,50), "EMA200": ema(d.c,200)}, "S16": boll,
 "S17": lambda d: {"前40根最高": d.h.rolling(40).max().shift(1), "前40根最低": d.l.rolling(40).min().shift(1)},
 "S18": lambda d: {"5根均線": sma(d.c,5), "20根均線": sma(d.c,20)}, "S19": pivot, "S20": lambda d: {"EMA100": ema(d.c,100)},
 "S23": box, "S21": lambda d: {"200根均線": sma(d.c,200), "10根均線": sma(d.c,10)}}
D_LINES = {
 "S01": lambda d: {"前20根最高": d.h.rolling(20).max().shift(1), "前20根最低": d.l.rolling(20).min().shift(1)},
 "S02": lambda d: {"20根均線": sma(d.c,20), "60根均線": sma(d.c,60)}, "S03": boll,
 "S04": lambda d: {"200根均線": sma(d.c,200), "5根均線": sma(d.c,5)}, "S06": lambda d: {"100根均線": sma(d.c,100)}}
T = lambda t: str(t)[:16].replace("-","/")
num = lambda v: None if v is None or not np.isfinite(v) else round(float(v),1)

def pick(log, ok):
    """不挑最好看的：在 2024 年後的交易中，選最接近平均賺、平均賠的一筆"""
    v = np.array([q[0] for q in log]); out = []
    for name, side in (("賺錢的例子", v > 0), ("賠錢的例子", v <= 0)):
        if not side.any(): continue
        avg = v[side].mean()
        for lo in (2024, 1900):
            c = [i for i in np.flatnonzero(side) if log[i][1].year >= lo and log[i][7] != "未平倉" and ok(log[i])]
            if c: out.append((name, log[min(c, key=lambda i: abs(v[i]-avg))])); break
    return out

def record(sid, name, q, B, a, b, lines):
    return dict(id=sid, k=name, v=round(q[0]), s=q[3], en=num(q[4]), ex=num(q[5]), why=q[7], sl=num(q[8]), a=a, b=b, t0=T(q[1]), t1=T(q[2]),
                bars=[[T(t)]+[num(z) for z in r] for t,*r in B], lines={k:[num(z) for z in v] for k,v in lines.items()})

def from_bars(sid, r, d, times, off, fn):
    """d: o h l c；off: 每根K的（真實價－調整價）；times: 每根開始時間"""
    tv = pd.DatetimeIndex(times); idx = lambda t: int(tv.searchsorted(pd.Timestamp(t), side="right"))-1
    L = fn(d) if fn else {}; out = []
    for name,q in pick(r["log"], lambda q: idx(q[2])-idx(q[1]) <= 55 and q[6] == 2):
        a, b = idx(q[1]), idx(q[2]); lo, hi = max(0,a-28), min(len(d), b+7); z = off[a]; w = slice(lo,hi)
        B = [(tv[i], *(d[c].iat[i]+z for c in ("o","h","l","c"))) for i in range(lo,hi)]
        out.append(record(sid, name, q, B, a-lo, b-lo, {k: v.to_numpy()[w]+z for k,v in L.items()}))
    return out

def write(S, res, dres, dd, days, swing):
    from day_strategies import DAY; from swing_strategies import SWING
    ch, tl = [], []; by = {D.d: D for D in days}
    for s in DAY:
        r, tf = dres[s[0]], s[2]
        for name,q in pick(r["log"], lambda q: True):
            D = by[q[1].date()]; t0 = dt.datetime.combine(D.d, dt.time(8,45)); g = (D.k-1)//tf; B = []
            for j in sorted(set(g)):
                m = g == j; B.append((t0+dt.timedelta(minutes=int(j)*tf), D.open[m][0], D.high[m].max(), D.low[m].min(), D.close[m][-1]))
            js = sorted(set(g)); pos = lambda t, e=0: js.index(min(js, key=lambda j: abs(j-int(((t-t0).total_seconds()/60-e)//tf))))
            L = DAY_LINES[s[0]](D, len(B), tf) if s[0] in DAY_LINES else {}
            ch.append(record(s[0], name, q, B, pos(q[1]), pos(q[2],1), {k: v if np.ndim(v) else [v]*len(B) for k,v in L.items()}))
    for s in SWING:
        cache = swing.stats.__defaults__[0]; only = getattr(s[3], "day_only", False); d = cache[(s[2], only)]; m = cache["mday"] if only else swing.M
        ch += from_bars(s[0], dres[s[0]], d, (m.t.iloc[d.s]-pd.Timedelta(minutes=1)).tolist(), (d.px-d.o).to_numpy(), SWING_LINES.get(s[0]))
    for s in S:
        ch += from_bars(s[0], res[s[0]]["D"], dd, [dt.datetime.combine(x, dt.time(8,45)) for x in dd.day], (dd.px-dd.o).to_numpy(), D_LINES.get(s[0]))
    for s,r,tf in [(s,res[s[0]]["D"],"日K") for s in S]+[(s,dres[s[0]],f"{s[2]}分K") for s in DAY+SWING]:
        rule = [["做多進場",s[3]],["多單出場",s[4]],["做空進場",s[5]],["空單回補",s[6]]] if tf=="日K" else [["做多進場",s[5]],["做空進場",s[6]],["停損",s[7]],["停利／出場",s[8]]]
        row = lambda q: [f"{q[1]:%Y%m%d%H%M}", f"{q[2]:%Y%m%d%H%M}", q[3], num(q[4]), num(q[5]), round(float(q[0]),1), q[6], q[7]]
        tl.append(dict(id=s[0], name=s[1], tf=tf, start=r["start"], end=r["end"], rule=rule, dd=r["dd"], t=[row(q) for q in r["log"]]))
    # 換月價差（換月後－換月前），網頁用來計算組合策略的損益。s=分鐘K，d=日K
    m = swing.M; off = (m.open-m.px).to_numpy(); j = np.flatnonzero(np.abs(np.diff(off)) > 1e-9)+1
    o = (dd.o-dd.px).to_numpy(); k = [i for i in np.flatnonzero(dd.roll.to_numpy()) if i]
    dm = m[m.day].groupby(m.t.dt.date); real = dm.close.last()-off[dm.tail(1).index]          # 每天日盤收盤真實價，網頁用來估持有中的損益
    tl.append(dict(id="_roll", cs=[[f"{a:%Y%m%d}", num(b)] for a,b in real.items()], cd=[[f"{a:%Y%m%d}", num(c)] for a,c in zip(dd.day, dd.c-(dd.o-dd.px))], s=[[f"{m.t.iat[i]-pd.Timedelta(minutes=1):%Y%m%d%H%M}", num(off[i-1]-off[i])] for i in j], d=[[f"{dd.day.iat[i]:%Y%m%d}0000", num(o[i-1]-o[i])] for i in k]))
    for f,x in (("charts.json",ch),("trades.json",tl)):
        open(f,"w").write("[\n"+",\n".join(json.dumps(z,ensure_ascii=False,separators=(",",":")) for z in x)+"\n]\n")
