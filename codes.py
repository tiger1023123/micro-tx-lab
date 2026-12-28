# 產生 codes.json：每個策略的 TradingView（Pine）與可以單獨執行的 Python 程式碼。engine.py 會呼叫 write()。
import inspect, json, os, re
import pine, day_engine, swing_engine, strategies, day_strategies, swing_strategies
RUN = '''
if __name__ == "__main__":
    import csv
@@CALC@@
    print("@@SID@@ @@NAME@@", "日K" if TF == "D" else f"{TF}分K", "回測", r["start"], "～", r["end"])
    print("淨損益", r["net"], "元｜次數", r["n"], f'｜勝率 {r["win"]:.1%}｜獲利因子 {r["pf"]}｜最大回撤 {r["dd"]} 元（{r["ddp"]:.0%}）')
    with open("@@SID@@_trades.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["進場時間","出場時間","方向","進場價","出場價","損益（元）","出場原因"])
        for q in r["log"]: w.writerow([q[1], q[2], "多" if q[3] > 0 else "空", round(q[4]), round(q[5]), round(q[0]), q[7]])
    print("逐筆交易已存成 @@SID@@_trades.csv")
'''
def strip(mod):
    s = open(mod.__file__).read().split('\nif __name__ == "__main__":')[0]
    return "\n".join(l for l in s.split("\n") if not re.match(r"(import|from) ", l) and not l.startswith("# ")).strip()+"\n"
def fn_src(f):
    s = inspect.getsource(f)
    return s+(f"{f.__name__}.day_only = True   # 只用日盤K棒\n" if getattr(f,"day_only",False) else "")
def helpers(src):
    M = swing_strategies; out = ""
    for n,pat in (("sma",r"^sma = .*$"),("ema",r"^ema = .*$")):
        if re.search(rf"\b{n}\(",src): out += re.search(pat,open(M.__file__).read(),re.M).group(0)+"\n"
    for n in ("rsi","bar_min","day_box","day_ref"):
        if re.search(rf"\b{n}\(",src): out += inspect.getsource(getattr(M,n))+"\n"
    return out
def python(sid):
    name, tf = pine.META[sid]; imp = "import pandas as pd, numpy as np, datetime as dt\n"
    head = f"# {sid} {name} 微台回測，可以單獨執行。原本設計給{'日K' if tf=='D' else str(tf)+'分K'}。\n# {pine.best(sid)}\n# 1. 安裝：pip install pandas pyarrow　2. 執行：python {sid}.py　（會自動下載真實行情）\n# 本金 30 萬、1 口、手續費每邊 30 元、期交稅 0.002%、滑價每邊 2 點。\n"
    pick = f'\nTF = {json.dumps(tf)}   # 要用幾分K：可以改成 5、15、30、45、60'+('，或 "D"（日K）' if tf=="D" or (tf>=45 and sid not in ("S23","S27")) else "")+"\n"
    line = pick+"\n# ===== 策略規則 =====\n"; eng = "\n# ===== 回測引擎（抓資料、模擬成交、算成績）=====\n"
    if tf == "D":
        import engine as E
        f = next(s[2] for s in strategies.STRATEGIES if s[0]==sid)
        ld = inspect.getsource(E.load).split('    m = pd.read_csv')[0].replace('    out = {"D":D}\n','    return D\n')
        body = imp+line+"# d 欄位：o h l c（日K，已做換月調整）。hold(多進, 多出, 空進, 空出) 會維持部位\n"+fn_src(f)+eng+f'CAP, FEE, TAX, SLIP, PV = 300000, 30, 0.00002, 2, 10\nDAILY = "{E.DAILY}"\n\n'+ld+"\n"+inspect.getsource(day_engine.dd_dates)+"\n"+inspect.getsource(E.make_hold)+"\n"+inspect.getsource(E.backtest).replace("day_engine.dd_dates","dd_dates")+"\n# 分鐘K 用的資料（日盤＋夜盤，2020 年起）\n"+strip(swing_engine).split("def run(")[0]
        calc = f'''    d = load() if TF == "D" else bars(load_minutes(), TF)
    if TF != "D": d["day"] = d.t.dt.date
    r = backtest(d, {f.__name__}(d, make_hold(d, False)), False)'''
    elif tf in (5,15):
        f = next(s[3] for s in day_strategies.DAY if s[0]==sid); doc = "\n".join(open(day_strategies.__file__).read().split("\n")[1:13])
        body = imp+"from types import SimpleNamespace as NS\n"+line+doc+"\n"+fn_src(f)+eng+strip(day_engine); calc = f"    r = stats(load_days(), TF, {f.__name__})"
    else:
        f = next(s[3] for s in swing_strategies.SWING if s[0]==sid); src = fn_src(f); doc = "\n".join(open(swing_strategies.__file__).read().split("\n")[1:5])
        const = "\n".join(l for l in open(day_engine.__file__).read().split("\n") if l.startswith(("CAP,","PARTS")))
        body = imp+line+doc+"\n"+helpers(src)+src+eng+const+"\n\n"+inspect.getsource(day_engine.dd_dates)+"\n"+strip(swing_engine); calc = f"    m = load_minutes()\n    if TF == 'D': m = m[m.day].reset_index(drop=True)      # 日K 只用日盤\n    r = stats(m, 300 if TF == 'D' else TF, {f.__name__})"
    out = head+body+RUN.replace("@@CALC@@",calc).replace("@@SID@@",sid).replace("@@NAME@@",name)
    return out.replace(f"{sid} {name}", name).replace(sid, name.replace(" ","_"))          # 內部編號換成名稱
def stock_python(sid, mk):
    import stocks, stock_data as SD
    if sid not in pine.STOCK_IDS: return None
    name, tf = pine.META[sid]; daily = tf == "D"; f = next((s[2] if daily else s[3]) for s in strategies.STRATEGIES+swing_strategies.SWING if s[0]==sid); src = fn_src(f).replace(f"{f.__name__}.day_only = True   # 只用日盤K棒\n","")
    head = f"# {name}（{'台股' if mk=='tw' else '美股'}版，日K、只做多）可以單獨執行。\n# 1. 安裝：pip install pandas pyarrow　2. 執行：python {name.replace(' ','_')}.py　（會自動下載真實行情）\n# 每次用全部資金買進，賺賠滾入下一筆。成本已含手續費、{'證交稅和' if mk=='tw' else ''}滑價。\nimport pandas as pd, numpy as np, io, urllib.request\n\nMARKET = \"{mk}\"       # tw＝台股，us＝美股\nSYMBOL = \"{'2330' if mk=='tw' else 'AAPL'}\"    # 台股可用 {'、'.join(c for c,_ in SD.TW)}；美股可用 {'、'.join(c for c,_ in SD.US)}\n"
    sig = f'''
def signals(d):
    got = {{}}
    {f.__name__}(d, lambda li,lo,si,so: got.update(le=li, lx=lo) or pd.Series(0, index=d.index))
    return got["le"], got["lx"], None, None, None
''' if daily else f'''
def signals(d):
    q = {f.__name__}(d); lx, se = q.get("lx"), q["se"].fillna(False).astype(bool)
    lx = se if lx is None else (lx.fillna(False).astype(bool) | se)
    return q["le"], lx, {"None" if sid=="S24" else 'q["sl"]'}, q.get("tp"), q.get("trail")
'''
    data = f'''
G = "{SD.G}"; L = "{SD.L}"; START = "{SD.START}"
'''+"\n".join(inspect.getsource(x) for x in (SD.get,SD.clean,SD.tw,SD.us))
    main = '''
if __name__ == "__main__":
    d = tw(SYMBOL) if MARKET == "tw" else us(SYMBOL); pc = d.c.shift(1)
    d["atr"] = pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1).rolling(20).mean(); d["t"] = pd.to_datetime(d.day)
    buy = 0.001925 if MARKET == "tw" else 0.0012; sell = buy + ((0.001 if SYMBOL in ("0050","0056") else 0.003) if MARKET == "tw" else 0)
    eq, log, now = simulate(d, signals(d), buy, sell); r = rate(eq, d.day.tolist()); h = rate((d.c/d.o.iloc[0]).to_numpy(), d.day.tolist())
    print(f"@@NAME@@　{SYMBOL}　{d.day.iloc[0]}～{d.day.iloc[-1]}")
    print(f"策略：總報酬 {r['ret']:.0%}，年化 {r['ann']:.1%}，最大回撤 {r['dd']:.0%}，交易 {len(log)} 次，勝率 {np.mean([x[0]>0 for x in log]):.0%}")
    print(f"抱著：總報酬 {h['ret']:.0%}，年化 {h['ann']:.1%}，最大回撤 {h['dd']:.0%}")
    print("目前", "持有" if now["pos"] else "空手", "，明天開盤賣出" if now["sell"] else "，明天開盤買進" if now["buy"] else "")
'''
    out = head+"\n# ===== 策略規則 =====\n"+helpers(src)+src+sig+"\n# ===== 抓資料 ====="+data+"\n# ===== 回測 =====\n"+inspect.getsource(stocks.simulate)+"\n"+inspect.getsource(stocks.rate)+main.replace("@@NAME@@",name)
    return out.replace(sid, name.replace(" ","_"))
def write():
    chk = json.load(open("pine_check.json")) if os.path.exists("pine_check.json") else {}
    json.dump({s:dict(tv=pine.code(s), py=python(s), diff=pine.diff(s), chk=chk.get(s), best=pine.best(s), **{f'{a}_{m}': g(s,m) for m in ('tw','us') for a,g in (('tv',pine.stock_code),('py',stock_python))}) for s in pine.META}, open("codes.json","w"), ensure_ascii=False)
