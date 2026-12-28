# 每個策略在不同K線的成績，寫進 tf_table.json。用法：python3 tf_test.py S28　（不加編號＝全部重算，約 10 分鐘）
# 全部從 2020/3 起算、固定 1 口、同樣成本。best＝扣掉最賺的一年後還賺，而且「賺的 ÷ 最大回撤」最高、交易至少 30 次的K線。
import sys, json, os, pandas as pd
import engine as G, day_engine as E, swing_engine as W
from strategies import STRATEGIES
from day_strategies import DAY
from swing_strategies import SWING
TFS = ["5","15","30","45","60","D"]
def pick(c, T, own):
    if not c: return None
    f = lambda k: T[k]["ex"]/T[k]["dd"]; b = max(c, key=f)
    return own if own in c and f(own) >= .95*f(b) else b                       # 差不多時以原本設計的週期為準
def table(ids, log=None, save=None):
    m = W.load_minutes(); md = m[m.day].reset_index(drop=True); days = E.load_days(); out = {}; cache = {}
    def bars(tf):
        if tf not in cache: b = W.bars(md,300) if tf=="D" else W.bars(m,int(tf)); b["day"] = b.t.dt.date; cache[tf] = b
        return cache[tf]
    for s in STRATEGIES+DAY+SWING:
        if ids and s[0] not in ids: continue
        T = {}
        for tf in TFS:
            if tf == "D" and (s in DAY or s[0] in ("S23","S27")): continue            # 要看盤中時間，日K 不適用
            if s in STRATEGIES: b = bars(tf); r = G.backtest(b, s[2](b, G.make_hold(b,False)), False)
            elif s in DAY: r = E.stats(days, int(tf), s[3])
            else: r = W.stats(md if tf=="D" else m, 300 if tf=="D" else int(tf), s[3], {})
            y = {}
            for q in r["log"]: y[q[2].year] = y.get(q[2].year,0)+q[0]
            T[tf] = dict(net=int(r["net"]), n=r["n"], pf=r["pf"], dd=int(r["dd"]), ex=round(r["net"]-max([0,*y.values()])))
            if log is not None: log[s[0]+"_"+tf] = [[str(q[1]), int(q[3]), float(q[0])] for q in r["log"]]
        c = [k for k,v in T.items() if v["ex"]>0 and v["n"]>=30 and v["dd"]>0]
        out[s[0]] = dict(tf=T, best=pick(c, T, "D" if s in STRATEGIES else str(s[2])), end=str(md.t.iat[-1].date()))
        print(s[0], s[1], out[s[0]]["best"], {k:(v["net"],v["n"],v["pf"]) for k,v in T.items()}, flush=True)
        if save: save(out)
    return out
if __name__ == "__main__":
    old = json.load(open("tf_table.json")) if os.path.exists("tf_table.json") else {}
    table(sys.argv[1:], save=lambda o: json.dump(old|o, open("tf_table.json","w"), ensure_ascii=False))
