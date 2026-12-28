# 個股判斷（universe.py 使用）。規則用 2014–2021 台股全市場（含已下市）挑出來，再用 2022–2026 沒看過的資料驗收，不要為了好看而改。
# 台股 6 個理由：加分＝離一年高點 5% 內、投信 5 日買超占成交量 2% 以上、5 天內放量（20 日均量 2 倍）創一年新高
#               扣分＝離高點 30% 以上、月線季線都跌破、離高點 20% 以上而且外資賣、投信沒買
#   ≥2 偏多、1 略偏多、0 中性、≤−1 偏弱。ETF 和 20 日均成交值不到 3,000 萬的不評。
# 美股：同類理由測了 20 種，2014–2021 就沒有一種過關，所以只說趨勢現況，不判斷多空。
# 大盤：加權指數 31 種訊號，沒有一種在兩段時間都有效（費半昨夜漲跌在期貨 08:45 開盤就反映完了）。
import numpy as np, pandas as pd
CAL = {  # 2022–2026 驗收：之後 20 個交易日（隔天開盤買）比全部股票平均多賺多少、贏過一半股票的比例、5 年裡有幾年贏
    "tw": {"2":(.0155,.559,5), "1":(.0076,.552,4), "0":(.0025,.494,5), "-1":(-.0058,.484,0)}, "below": (.0105,.562,-.0022)}  # below＝大盤在季線下時的偏多股：贏多少、贏一半比例、實際平均報酬
Q = dict(tw=(-1.2,1.41), us=(-1.22,1.50))   # 20 日報酬 ÷（日波動×√20）的 10%、90% 分位，用 2014–2021 算；2022–2026 是 −1.19～1.39、−1.24～1.49
def bad(c, lo=-.6, hi=.8):
    """美股單日漲超過 80% 或跌超過 60%：分不出是真的還是資料錯，不拿來用"""
    j = pd.Series(c).pct_change(); return bool((j > hi).any() or (j < lo).any())
def facts(d):
    """d: o h l c v（還原價），最後一列是最新。回傳共用的事實"""
    c,h,v = d.c,d.h,d.v; hh = h.rolling(240,min_periods=min(120,len(d)-6)).max(); m20,m60 = c.rolling(20).mean(), c.rolling(60).mean(); v20 = v.rolling(20).mean()
    hi = c/hh-1; nh = c >= hh.shift(1); brk = bool(((nh&(v>2*v20)).iloc[-5:]).any() and hi.iloc[-1] > -.05); sd = float(c.pct_change().iloc[-20:].std()*20**.5); L = float(c.iloc[-1])
    return dict(L=L, chg=float(L/c.iloc[-2]-1), hi=float(hi.iloc[-1]), hh=float(hh.iloc[-1]), m20=float(m20.iloc[-1]), m60=float(m60.iloc[-1]), vr=float(v.iloc[-1]/v20.iloc[-1]) if v20.iloc[-1] else 0, brk=brk, sd=sd)
def tw(f, i5, f5):
    """回傳 (分數, 判斷失效的價位)"""
    lo = min(f["m20"], f["m60"]); neg = []
    if f["hi"] < -.3: neg.append(.7*f["hh"])
    if f["L"] < lo: neg.append(lo)
    if f["hi"] < -.2 and f5 < 0 and i5 <= 0: neg.append(.8*f["hh"])
    s = (f["hi"] > -.05)+(i5 > .02)+f["brk"]-len(neg)
    inv = None if s == 0 else (.95*f["hh"] if f["hi"] > -.05 else lo) if s > 0 else sorted(neg)[-s-1]
    return int(s), inv
def us(f): return 1 if f["L"] > max(f["m20"],f["m60"]) else -1 if f["L"] < min(f["m20"],f["m60"]) else 0
