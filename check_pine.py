# 逐筆比對 Pine 和網站回測。用法：npm i pinets（只要一次），再執行 python3 check_pine.py S28 S29
# 會更新 pine_check.json。當沖策略的損益差來自提早出場，屬正常；進場一致率應在 95% 以上，太低代表 Pine 寫錯。
import sys, json, subprocess, os
import pandas as pd, pine, engine, swing_engine as W, day_engine as E
from strategies import STRATEGIES
from day_strategies import DAY
from swing_strategies import SWING
def dump(d, name):
    T = (d.t-pd.Timestamp("1970-01-01"))//pd.Timedelta("1ms")-8*3600000
    json.dump([[int(a),*map(float,b)] for a,b in zip(T, d[["o","h","l","c","v"]].to_numpy())], open(name,"w"))
def bars(m, tf):
    g = m.groupby((m.sess!=m.sess.shift()).cumsum()*1000+(m.k-1)//tf, sort=True)
    d = g.agg(o=("open","first"),h=("high","max"),l=("low","min"),c=("close","last"),v=("volume","sum"),t=("t","first"),k=("k","first"))
    d["t"] = d.t-pd.to_timedelta((d.k-1)%tf+1, unit="m"); return d
chk = json.load(open("pine_check.json")) if os.path.exists("pine_check.json") else {}
m = days = None
for sid in sys.argv[1:]:
    tf = pine.META[sid][1]
    if tf == "D":
        d = engine.load()["D"]; f = next(s[2] for s in STRATEGIES if s[0]==sid); x = d.copy(); x["t"] = pd.to_datetime(x.day)+pd.Timedelta(minutes=525); x["v"] = 1
        log = engine.backtest(d, f(d, engine.make_hold(d,False)), False)["log"]
    else:
        m = W.load_minutes() if m is None else m; x = bars(m[m.day] if tf < 45 else m, tf); f = next(s[3] for s in DAY+SWING if s[0]==sid)
        if tf < 45: days = days or E.load_days(); log = E.stats(days, tf, f)["log"]
        else: log = W.stats(m, tf, f)["log"]
    dump(x, "_bars.json"); json.dump(dict(tf=tf, code=pine.code(sid), ref=[[str(q[1])[:16], int(q[3]), float(q[0])] for q in log]), open("_case.json","w"))
    o = subprocess.run(["node","check_pine.mjs"], capture_output=True, text=True); print(sid, o.stdout.strip() or o.stderr[-600:])
    if o.returncode == 0: chk[sid] = json.loads(o.stdout); json.dump(chk, open("pine_check.json","w"))
