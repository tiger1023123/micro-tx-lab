# 每個策略的 TradingView（Pine v6）程式碼。新增策略：在 PINE 加一筆，規則要和 Python 版一致。
# code(編號) 會加上共用的開頭、時間處理、下單和提醒文字。
# 不限制圖表週期：時間條件用 tfm（這張圖是幾分K）寫，不要寫死某一根的時間。
#  日K（D）：body 要算出 le lx se sx（多進、多出、空進、空出）。
#  當沖（5、15分K）：body 要算出 goL goS（bool），以及停損停利；可用變數見 DAYVARS。
#  波段（45、60分K）：body 要算出 le se（可加 lx sx），以及 sl（停損點數），可加 tp、tr（移動停損點數）。
import json, re
from strategies import STRATEGIES
from day_strategies import DAY
from swing_strategies import SWING
from stocks import SKIP
META = {s[0]:(s[1],"D") for s in STRATEGIES} | {s[0]:(s[1],s[2]) for s in DAY+SWING}

HEAD = '''//@version=6
// @@SID@@ @@NAME@@（原本設計給 @@TFN@@）
// @@BEST@@
// 圖表：TAIFEX:TMF1!，@@ANY@@都能跑。訊號在 K 棒收盤判斷，下一根開盤成交。@@NOTE@@
strategy("@@SID@@ @@NAME@@", overlay=true, initial_capital=300000, default_qty_type=strategy.fixed, default_qty_value=1, pyramiding=0, commission_type=strategy.commission.cash_per_contract, commission_value=38, slippage=2, margin_long=0, margin_short=0, backtest_fill_limits_assumption=1, calc_on_every_tick=false, process_orders_on_close=false)
'''
TIME = '''
// ===== 時間（台北）=====
string TZ = "Asia/Taipei"
int hm = hour(time, TZ) * 60 + minute(time, TZ)          // K棒開始時間，換算成分鐘
int tfm = int(timeframe.in_seconds() / 60)              // 這張圖是幾分K
int dkey = year(time, TZ) * 10000 + month(time, TZ) * 100 + dayofmonth(time, TZ)
bool settle = dayofweek(time, TZ) == dayofweek.wednesday and dayofmonth(time, TZ) >= 15 and dayofmonth(time, TZ) <= 21   // 第三個週三結算
bool isDay = hm >= 525 and hm < 825                      // 日盤 08:45～13:45
'''
# 每天的資料：昨收 pc、昨高 ph、昨低 pl、前20天平均波動 rng20、月線 ma20、今天開盤 dO、今天高低 dH dL
DAYS = '''
// ===== 日盤資料（只用已經走完的日子）=====
bool valid = isDay@@VALID@@
var array<float> rgs = array.new<float>()
var array<float> cls = array.new<float>()
var int curDay = 0
var int nToday = 0
var float dO = na
var float dH = na
var float dL = na
var float dC = na
var float pc = na
var float ph = na
var float pl = na
var float rng20 = na
var float ma20 = na
bool newDay = isDay and dkey != curDay
if newDay
    if not na(dH)
        array.push(rgs, dH - dL)
        array.push(cls, dC)
        if array.size(rgs) > 20
            array.shift(rgs)
            array.shift(cls)
        pc := dC
        ph := dH
        pl := dL
    rng20 := array.size(rgs) == 20 ? array.avg(rgs) : na
    ma20 := array.size(cls) == 20 ? array.avg(cls) : na
    curDay := dkey
    nToday := 0
    dO := open
    dH := na
    dL := na
if valid
    dH := na(dH) ? high : math.max(dH, high)
    dL := na(dL) ? low : math.min(dL, low)
if isDay
    dC := close
'''
INTRA = '''int t = hm + tfm - 525                                // 這根收完時，開盤後過了幾分鐘
int tEnd = settle ? 285 : 300
bool lastBar = t >= tEnd - tfm                             // 收盤前最後一次能下單的時間
bool ok = valid and not na(rng20) and not lastBar
bool flat = strategy.position_size == 0
'''
VWAP = '''
// ===== VWAP（當天成交均價）=====
var float pv = 0.0
var float vv = 0.0
if newDay
    pv := 0.0
    vv := 0.0
if valid
    pv += hlc3 * volume
    vv += volume
float vw = vv > 0 ? pv / vv : close
'''
TICK = "f_ticks(float x) => math.round(x / syminfo.mintick)\n"
def msg(sid, act): return f'"{sid} {act} 1 口，參考價 " + str.tostring(close, "#")'

def orders_day(sid, sl, tp, exit_=""):
    """sl/tp：('t', 算式)＝離進場價的點數；('p', 多單價, 空單價)＝固定價格；None＝沒有"""
    out = "\n// ===== 下單與提醒 =====\n"+(TICK if "t" in (sl[0], tp and tp[0]) else "")
    for go,name,side,k,a,z in (("goL","多","long",1,"買進","賣出"),("goS","空","short",2,"放空","買回")):
        arg = [f'loss=f_ticks({sl[1]})' if sl[0]=="t" else f'stop={sl[k]}'] + ([] if not tp else [f'profit=f_ticks({tp[1]})' if tp[0]=="t" else f'limit={tp[k]}'])
        out += f'''if {go}
    nToday += 1
    strategy.entry("{name}", strategy.{side}, alert_message={msg(sid,a)})
    strategy.exit("{name}單出場", from_entry="{name}", {", ".join(arg)}, comment_loss="停損"{', comment_profit="停利"' if tp else ""}, alert_loss="{sid} {name}單停損，{z} 1 口"{f', alert_profit="{sid} {name}單停利，{z} 1 口"' if tp else ""})
'''
    return out+exit_+f'''if strategy.position_size != 0 and isDay and lastBar
    strategy.close_all(comment="收盤前出場", alert_message="{sid} 收盤前出場，平倉 1 口", immediately=true)
'''

def orders_swing(sid, L=True, S=True, lx=True, sx=True, sl=True, tp=False, tr=False):
    out = "\n// ===== 下單與提醒 =====\n"+(TICK if sl else "")
    g = " and not na(sl)" if sl else ""
    if L: out += f"bool goL = le{' and not se' if S else ''} and strategy.position_size <= 0{g}\n"
    if S: out += f"bool goS = se{' and not le' if L else ''} and strategy.position_size >= 0{g}\n"
    if tr: out += "var float trD = na\nvar float best = na\nvar float stp = na\n"
    for on,go,x,has,name,side,sign,a,z,rev in ((L,"goL","lx",lx,"多","long",">","買進","賣出",S and "goS"),(S,"goS","sx",sx,"空","short","<","放空","買回",L and "goL")):
        if not on: continue
        if has: out += f'if strategy.position_size {sign} 0 and {x}{f" and not {rev}" if rev else ""}\n    strategy.close("{name}", comment="訊號出場", alert_message={msg(sid,name+"單出場，"+z)})\n'
        out += f'if {go}\n    strategy.entry("{name}", strategy.{side}, alert_message={msg(sid,a)})\n'
        if tr: out += "    trD := tr\n    best := na\n    stp := na\n"
        if sl: out += f'    strategy.exit("{name}單出場", from_entry="{name}", loss=f_ticks(sl){", profit=f_ticks(tp)" if tp else ""}, comment_loss="停損"{", comment_profit=" + chr(34)+"停利"+chr(34) if tp else ""}, alert_loss="{sid} {name}單停損，{z} 1 口"{f", alert_profit=" + chr(34) + f"{sid} {name}單停利，{z} 1 口" + chr(34) if tp else ""})\n'
        if tr:
            mx, op = ("max","-") if name=="多" else ("min","+")
            out += f'''if strategy.position_size {sign} 0{f" and not {rev}" if rev else ""}{f" and not {x}" if has else ""}
    best := math.{mx}(na(best) ? strategy.position_avg_price : best, close)      // 進場後最有利的收盤價
    stp := math.{mx}(na(stp) ? strategy.position_avg_price {op} slD : stp, best {op} trD)
    strategy.exit("{name}單出場", from_entry="{name}", stop=stp, comment_loss="停損", alert_loss="{sid} {name}單停損，{z} 1 口")
'''
    if tr: out = out.replace("var float trD = na\n","var float trD = na\nvar float slD = na\n").replace("    trD := tr\n","    trD := tr\n    slD := sl\n")
    return out

ORD_D = '''
// ===== 目標部位：先看要不要出場，空手才看進場 =====
var int p = 0
int q = p
if (p == 1 and lx) or (p == -1 and sx)
    p := 0
if p == 0
    p := le ? 1 : se ? -1 : 0
if p != q
    if p == 1
        strategy.entry("多", strategy.long, alert_message="@@SID@@ 買進 1 口（手上有空單就先買回）")
    else if p == -1
        strategy.entry("空", strategy.short, alert_message="@@SID@@ 放空 1 口（手上有多單就先賣出）")
    else
        strategy.close_all(comment="訊號出場", alert_message="@@SID@@ 出場，平倉 1 口")
'''
R30 = '''
// ===== 前 30 分鐘（08:45～09:15）高低點 =====
var float hi = na
var float lo = na
if newDay
    hi := na
    lo := na
var bool set = false                                     // 高低點是否已經定下來
bool now30 = false                                       // 剛好在這根定下來
if newDay
    set := false
if valid and not set
    hi := dH
    lo := dL
    if t >= 30
        set := true
        now30 := true
'''
ATR = "float atr = ta.sma(ta.tr(true), 20)\n"
PL = lambda *a: "\n// ===== 畫面 =====\n"+"".join(f'plot({x}, "{n}", color=color.{c}, style=plot.style_linebr)\n' for x,n,c in a)
N_D = "日K 是長線策略，隔天開盤下單"
# 編號：(種類額外選項, 規則, 下單, 畫線)
PINE = {
"S01":('''float h20 = ta.highest(high, 20)[1]
float l20 = ta.lowest(low, 20)[1]
float h10 = ta.highest(high, 10)[1]
float l10 = ta.lowest(low, 10)[1]
bool le = close > h20
bool lx = close < l10
bool se = close < l20
bool sx = close > h10
''', None, PL(("h20","前20根高點","green"),("l20","前20根低點","red"))),
"S02":('''float a = ta.sma(close, 20)
float b = ta.sma(close, 60)
bool le = a > b
bool lx = a < b
bool se = a < b
bool sx = a > b
''', None, PL(("a","20均線","blue"),("b","60均線","orange"))),
"S03":('''float m = ta.sma(close, 20)
float sd = ta.stdev(close, 20, false)
float up = m + 2 * sd
float dn = m - 2 * sd
bool le = close < dn
bool lx = close >= m
bool se = close > up
bool sx = close <= m
''', None, PL(("m","20均線","blue"),("up","上軌","gray"),("dn","下軌","gray"))),
"S04":('''float r = ta.rsi(close, 2)
float m200 = ta.sma(close, 200)
float m5 = ta.sma(close, 5)
bool le = close > m200 and r < 10
bool lx = close > m5
bool se = close < m200 and r > 90
bool sx = close < m5
''', None, PL(("m200","200均線","orange"),("m5","5均線","blue"))),
"S05":('''[line_, dir] = ta.supertrend(3, 10)                      // dir：-1 是多，1 是空
bool le = dir < 0
bool lx = dir > 0
bool se = dir > 0
bool sx = dir < 0
''', None, PL(("dir < 0 ? line_ : na","多方線","green"),("dir > 0 ? line_ : na","空方線","red"))),
"S06":('''[macdLine, sigLine, hist] = ta.macd(close, 12, 26, 9)
float m = ta.sma(close, 100)
bool le = hist > 0 and close > m
bool lx = hist < 0
bool se = hist < 0 and close < m
bool sx = hist > 0
''', None, PL(("m","100均線","orange"))),
"S07":('''[pdi, mdi, adx] = ta.dmi(14, 14)
bool le = pdi > mdi and adx > 25
bool lx = pdi < mdi
bool se = mdi > pdi and adx > 25
bool sx = mdi < pdi
''', None, ""),
"S08":('''
// ===== 前 14 天的平均波動（真實波幅）=====
var array<float> trs = array.new<float>()
var float ppc = na
if newDay and not na(pc)
    array.push(trs, na(ppc) ? ph - pl : math.max(ph - pl, math.max(math.abs(ph - ppc), math.abs(pl - ppc))))
    if array.size(trs) > 14
        array.shift(trs)
    ppc := pc
float atr = array.size(trs) == 14 ? array.avg(trs) : na

// ===== 08:45～09:45 的區間，之後只看第一次突破 =====
var float hi = na
var float lo = na
var bool set = false
var bool done = false
if newDay
    hi := na
    lo := na
    set := false
    done := false
float width = (hi - lo) / atr
bool can = ok and flat and set and not done and t <= 255
bool up = can and close > hi
bool dn = can and close < lo
bool goL = up and width >= 0.5 and width <= 0.8
bool goS = dn and width >= 0.3
if up or dn
    done := true
if valid and not set
    hi := dH
    lo := dL
    set := t >= 60
''', (("t","atr"),("t","atr")), PL(("valid and set ? hi : na","區間高點","green"),("valid and set ? lo : na","區間低點","red"))),
"S09":(R30+'''
// ===== 09:15 先分類：1＝盤整日（逆勢）　2＝趨勢日（順勢）　0＝不做 =====
var int plan = 0
if newDay
    plan := 0
if ok and now30
    float gap = dO - pc
    bool filled = gap > 0 ? lo <= pc : hi >= pc
    plan := filled or (hi - lo) / rng20 <= 0.34 ? 1 : gap > 0 ? 2 : 0
bool can = ok and flat and set and not now30 and t <= 225
bool goL = can and (plan == 2 ? close > hi and close[1] <= hi : plan == 1 and not (high >= hi and close[1] < hi) and low <= lo and close[1] > lo)
bool goS = can and (plan == 2 ? close < lo and close[1] >= lo : plan == 1 and high >= hi and close[1] < hi)
''', (("t","0.3 * rng20"),("t","0.6 * rng20")), PL(("valid and t >= 30 ? hi : na","前30分高點","green"),("valid and t >= 30 ? lo : na","前30分低點","red"))),
"S10":('''
// ===== 09:00 判斷跳空有沒有開始回補 =====
float gap = dO - pc
float remain = close - pc
bool sizeOk = math.abs(gap) / rng20 >= 0.15 and math.abs(gap) / rng20 <= 0.6
bool back = remain * gap > 0 and math.abs(close - dO) < math.abs(gap) and (close - dO) * gap < 0
var bool seen = false
if newDay
    seen := false
bool first = valid and t >= 15 and not seen               // 09:00 後第一根收完
if first
    seen := true
bool sig = ok and flat and first and sizeOk and back
bool goL = sig and gap < 0
bool goS = sig and gap > 0
''', (("t","math.abs(dO - pc)"),("p","pc","pc")), PL(("valid ? pc : na","昨天收盤","orange"))),
"S11":(VWAP+'''
// ===== 正常晃動範圍：過去 14 天，同一時間離開盤價平均多遠 =====
int ns = int(math.ceil(300 / tfm))                       // 一個日盤有幾根K棒
var array<float> hist = array.new<float>()                // 過去 14 天，每根K棒一格
var array<float> today = array.new<float>(ns, 0.0)
if newDay
    if array.size(cls) > 0
        array.concat(hist, today)
        while array.size(hist) > 14 * ns
            array.shift(hist)
    array.fill(today, 0.0)
int slot = int(math.max(0, math.min(ns - 1, t / tfm - 1)))
if valid
    for i = slot to ns - 1
        array.set(today, i, math.abs(close / dO - 1))
float noise = 0.0
if array.size(hist) == 14 * ns
    for d = 0 to 13
        noise += array.get(hist, d * ns + slot) / 14
float up = math.max(dO, pc) * (1 + noise)
float dn = math.min(dO, pc) * (1 - noise)
bool can = ok and flat and array.size(hist) == 14 * ns and nToday < 2 and t >= 30 and t <= 240
bool goL = can and close > up and close > vw
bool goS = can and close < dn and close < vw
''', (("t","0.5 * rng20"),None,'''if strategy.position_size > 0 and valid and close < math.max(up, vw)
    strategy.close("多", comment="訊號出場", alert_message="S11 多單出場，賣出 1 口")
if strategy.position_size < 0 and valid and close > math.min(dn, vw)
    strategy.close("空", comment="訊號出場", alert_message="S11 空單出場，買回 1 口")
'''), PL(("valid ? up : na","範圍上緣","green"),("valid ? dn : na","範圍下緣","red"),("valid ? vw : na","VWAP","orange"))),
"S12":('''
// ===== 掃過昨高昨低後縮回來 =====
float b = 0.1 * rng20
var float c1 = na                                        // 今天第一根15分K的收盤
if newDay
    c1 := close
bool can = ok and flat and nToday == 0 and t <= 225
bool goS = can and dH > ph and close < ph - b and c1 <= ph + 5 * b
bool goL = can and not goS and dL < pl and close > pl + b and c1 >= pl - 5 * b
''', (("p","dL - b","dH + b"),("t","0.5 * rng20")), PL(("valid ? ph : na","昨高","green"),("valid ? pl : na","昨低","red"))),
"S13":('''
// ===== 09:15 記下早盤方向，13:15 跟著做 =====
var float r = na
if newDay
    r := na
if valid and t >= 30 and na(r)
    r := close - pc
bool can = valid and not settle and not na(rng20) and flat and nToday == 0 and t >= 270 and t < 300 and math.abs(r) > 0.2 * rng20
bool goL = can and r > 0
bool goS = can and r < 0
''', (("t","0.3 * rng20"),None), PL(("valid ? pc : na","昨天收盤","orange"))),
"S22":(VWAP+'''
// ===== 先離開 VWAP，再等第一次回踩 =====
var int s = 0
var int len = 0
var float far = 0.0
var bool done = false
if newDay
    s := 0
    len := 0
    far := 0.0
    done := false
bool can = ok and flat and nToday == 0 and not done and t <= 225
bool touch = can and len >= 6 and far >= 0.3 * rng20 and (s > 0 ? low <= vw : high >= vw)
bool good = touch and (close - vw) * s > 0 and (close - open) * s > 0
bool goL = good and s > 0
bool goS = good and s < 0
if touch
    done := true
else if can
    int now = close > vw ? 1 : close < vw ? -1 : 0
    if now != s
        s := now
        len := 0
        far := 0.0
    if now != 0
        len += 1
        far := math.max(far, now > 0 ? high - vw : vw - low)
''', (("t","0.25 * rng20"),("t","0.5 * rng20")), PL(("valid ? vw : na","VWAP","orange"))),
"S25":(R30+'''
// ===== 昨天收在月線之下，才做跌破 =====
bool goL = false
bool goS = ok and flat and nToday == 0 and pc < ma20 and set and not now30 and t <= 225 and close < lo
''', (("p","na","hi"),None), PL(("valid and t >= 30 ? hi : na","停損線","green"),("valid and t >= 30 ? lo : na","跌破線","red"),("valid ? ma20 : na","月線","orange"))),
"S28":('''
// ===== 10:45 看早盤走得直不直（效率比）=====
var float path = 0.0                                     // 一路走過的總距離
var float lastC = na
var bool seen = false
if newDay
    path := 0.0
    lastC := na
    seen := false
if valid
    path += math.abs(close - (na(lastC) ? dO : lastC))
    lastC := close
bool first = valid and t >= 120 and not seen             // 10:45 後第一根收完，一天只判斷一次
if first
    seen := true
float move = close - dO
float er = path > 0 ? math.abs(move) / path : 0.0        // 效率比：1＝完全直線
bool sig = ok and flat and first and nToday == 0 and math.abs(move) >= 0.3 * rng20 and er >= 0.35
bool goL = sig and move > 0
bool goS = sig and move < 0 and pc < ma20
''', (("t","0.35 * rng20"),None), PL(("valid ? dO : na","今天開盤價","orange"),("valid ? ma20 : na","月線","blue"))),
"S26":('''
// ===== 昨天振幅特別小，今天突破昨高昨低 =====
bool can = ok and flat and nToday == 0 and t <= 195 and ph - pl <= 0.6 * rng20 and dO >= pl and dO <= ph
bool goL = can and close > ph
bool goS = can and close < pl and pc < ma20
''', (("t","0.5 * rng20"),None), PL(("valid ? ph : na","昨高","green"),("valid ? pl : na","昨低","red"))),
"S14":(ATR+'''float h55 = ta.highest(high, 55)[1]
float l55 = ta.lowest(low, 55)[1]
float h20 = ta.highest(high, 20)[1]
float l20 = ta.lowest(low, 20)[1]
bool le = close > h55
bool se = close < l55
bool lx = close < l20
bool sx = close > h20
float sl = 2 * atr
''', {}, PL(("h55","前55根高點","green"),("l55","前55根低點","red"))),
"S15":(ATR+'''float a = ta.ema(close, 20)
float b = ta.ema(close, 50)
float z = ta.ema(close, 200)
bool le = a > b and b > z and low <= a and close > a
bool se = a < b and b < z and high >= a and close < a
float sl = 2 * atr
float tp = 3 * atr
''', dict(lx=False,sx=False,tp=True), PL(("a","EMA20","blue"),("b","EMA50","orange"),("z","EMA200","gray"))),
"S16":(ATR+'''float m = ta.sma(close, 20)
float e = ta.ema(close, 20)
bool sq = 2 * ta.stdev(close, 20, false) < 1.5 * atr      // 布林通道縮進肯特納通道
float cnt = math.sum(sq ? 1 : 0, 6)
bool fire = not sq and cnt[1] == 6
bool le = fire and close > m
bool se = fire and close < m
bool lx = close < e
bool sx = close > e
float sl = 2 * atr
''', {}, PL(("m","20均線","blue"),("e","EMA20","orange"))),
"S17":(ATR+'''float pl40 = ta.lowest(low, 40)[1]
float ph40 = ta.highest(high, 40)[1]
float h4 = ta.highest(high, 4)
float l4 = ta.lowest(low, 4)
var int loBar = na                                       // 掃低點那根
var float loLv = na
var float loPx = na
var int hiBar = na                                       // 掃高點那根
var float hiLv = na
var float hiPx = na
bool le = false
bool se = false
float slL = na
float slS = na
if bar_index >= 45
    if low < pl40
        loBar := bar_index
        loLv := h4
        loPx := low
    else if not na(loBar) and bar_index - loBar <= 8 and close > loLv
        le := true
        slL := close - loPx + 0.5 * atr
        loBar := na
    if high > ph40
        hiBar := bar_index
        hiLv := l4
        hiPx := high
    else if not na(hiBar) and bar_index - hiBar <= 8 and close < hiLv
        se := true
        slS := hiPx - close + 0.5 * atr
        hiBar := na
float sl = se ? slS : slL
float tp = 2 * sl
''', dict(lx=False,sx=False,tp=True), PL(("ph40","前40根高點","green"),("pl40","前40根低點","red"))),
"S18":(ATR+'''float a = ta.sma(close, 5)
float b = ta.sma(close, 20)
bool up = a > b
bool le = up and not up[1] and not na(b[1])
bool se = not up and up[1] and not na(b[1])
float sl = 2 * atr
float tp = 6 * atr
''', dict(lx=False,sx=False,tp=True), PL(("a","5均線","blue"),("b","20均線","orange"))),
"S19":(ATR+'''float m = ta.sma(close, 100)
float hh = ta.highest(high, 11)
float ll = ta.lowest(low, 11)
var float pvH = na                                       // 最近一個轉折高點
var float pvL = na                                       // 最近一個轉折低點
if high[5] == hh
    pvH := high[5]
if low[5] == ll
    pvL := low[5]
bool le = close > m and close > pvH and close[1] <= pvH
bool se = close < m and close < pvL and close[1] >= pvL
bool lx = close < m
bool sx = close > m
float sl = 2 * atr
float tr = 4 * atr
''', dict(tr=True), PL(("m","100均線","orange"),("pvH","轉折高點","green"),("pvL","轉折低點","red"))),
"S20":(ATR+'''float m = ta.ema(close, 100)
float u = math.sum(close > open and close > close[1] ? 1 : 0, 3)
float v = math.sum(close < open and close < close[1] ? 1 : 0, 3)
bool le = u == 3 and close > m
bool se = v == 3 and close < m
float sl = 2 * atr
float tr = 3 * atr
''', dict(lx=False,sx=False,tr=True), PL(("m","EMA100","orange"))),
"S21":(ATR+'''float m = ta.sma(close, 200)
float r = ta.rsi(close, 3)
float x10 = ta.sma(close, 10)
bool le = close > m and r < 10
bool se = close < m and r > 90
bool lx = close > x10
bool sx = close < x10
float sl = 3 * atr
''', {}, PL(("m","200均線","orange"),("x10","10均線","blue"))),
"S23":(ATR+'''
// ===== 記下日盤高低點，夜盤看第一次突破 =====
var float bH = na
var float bL = na
var int boxDay = 0
var bool used = false
if isDay
    if dkey != boxDay
        boxDay := dkey
        bH := high
        bL := low
        used := false
    bH := math.max(bH, high)
    bL := math.min(bL, low)
bool brk = not isDay and not used and (close > bH or close < bL)
bool le = brk and close > bH
bool se = brk and close < bL
if brk
    used := true
bool lx = isDay and hm + tfm > 795 - tfm and hm + tfm <= 795   // 13:15 前最後收完的那根，下一根出場
bool sx = lx
float sl = 2 * atr
''', {}, PL(("isDay ? na : bH","日盤高點","green"),("isDay ? na : bL","日盤低點","red"))),
"S24":('''
// ===== 只用日盤K棒算 SuperTrend（10, 3），夜盤跳過 =====
var float pcl = na
var float at = na
var float up = na                                        // 多方線
var float dn = na                                        // 空方線
var int tr = 1
int old = tr
if isDay
    float rg = na(pcl) ? high - low : math.max(high - low, math.max(math.abs(high - pcl), math.abs(low - pcl)))
    at := na(at) ? rg : at * 0.9 + rg * 0.1
    float u = hl2 - 3 * at
    float d = hl2 + 3 * at
    float u0 = up
    float d0 = dn
    up := not na(pcl) and pcl > u0 ? math.max(u, u0) : u
    dn := not na(pcl) and pcl < d0 ? math.min(d, d0) : d
    if tr == -1 and close > d0
        tr := 1
    else if tr == 1 and close < u0
        tr := -1
    pcl := close
bool le = isDay and tr == 1 and old == -1
bool lx = isDay and tr == -1
''', dict(S=False,sl=False), PL(("isDay and tr == 1 ? up : na","多方線（跌破就賣）","green"),("isDay and tr == -1 ? dn : na","空方線（站上才買）","red"))),
"S27":('''
// ===== 12:45 判斷：漲得夠多、收在高檔、在月線之上 =====
bool le = isDay and hm + tfm > 765 - tfm and hm + tfm <= 765 and not settle and close > ma20 and close - pc >= 0.5 * rng20 and close >= dL + 0.75 * (dH - dL)
bool lx = isDay and hm + tfm > 585 - tfm and hm + tfm <= 585   // 隔天 09:45 前最後收完的那根，下一根賣出
float sl = rng20
''', dict(S=False), PL(("isDay ? ma20 : na","月線","orange"))),
}
# 和網站回測不一樣的地方（每個策略一句話，說給使用者聽）
DIFF = {"D":"TradingView 的日K可能把夜盤也算進去，網站只用日盤，所以訊號可能不同。TMF1! 的歷史只從 2024 年 7 月開始，想看更久可改用 TAIFEX:TXF1!。",
 5:"網站抱到 13:45 收盤，這裡提早到 13:40 出場，因為收盤後就不能下單了。", 15:"網站抱到 13:45 收盤，這裡提早到 13:30 出場，因為收盤後就不能下單了。",
 45:"換月會讓價格跳一段。請在圖表設定打開「調整合約換月」，比較接近網站的算法。", 60:"換月會讓價格跳一段。請在圖表設定打開「調整合約換月」，比較接近網站的算法。",
 "S24":"最後一根日盤K棒翻多或翻空時，這裡會在 15:00 夜盤開盤成交，網站是等隔天 08:45。換月請在圖表設定打開「調整合約換月」。",
 "S25":"規則和網站相同，13:40 出場。", "S28":"規則和網站相同，13:40 出場。", "S26":"規則和網站相同，13:30 出場。", "S13":"網站抱到 13:45，這裡 13:30 就要出場，持有時間剩一半，成績會不同。結算日不做。",
 "S11":"VWAP 用 15分K 估算，會和網站差一點。提早到 13:30 出場。", "S22":"VWAP 用 5分K 估算，會和網站差一點。提早到 13:40 出場。"}

def best(sid):
    """表現比較好的K線，資料來自 tf_table.json（tf_test.py 產生）"""
    try: x = json.load(open("tf_table.json"))[sid]
    except Exception: return "還沒有測過其他K線"
    nm = lambda k: "日K" if k=="D" else k+"分K"
    return ("六種K線都賠錢" if "D" in x["tf"] else "測過的K線都賠錢") if not x["best"] and all(v["net"]<=0 for v in x["tf"].values()) else "沒有哪一種K線表現穩定" if not x["best"] else f"回測表現比較好的K線：{nm(x['best'])}"

def code(sid):
    if sid not in META: return None
    name, tf = META[sid]
    if sid not in PINE: return None
    body, o, draw = PINE[sid]
    if tf == "D": s = HEAD+"\n// ===== 規則 =====\n"+body+ORD_D+draw; note = ""
    elif tf in (5,15):
        rule = o[2] if len(o) > 2 else ""; w = orders_day(sid, o[0], o[1], rule)
        if sid == "S25": w = w[:w.index("if goL")]+w[w.index("if goS"):]; body = body.replace("bool goL = false\n","")
        s = HEAD+TIME+DAYS.replace("@@VALID@@"," and not (settle and hm >= 810)        // 結算日只看到 13:30")+INTRA+body+w+draw; note = "只做日盤，不留倉。"
        if sid == "S13": s = s.replace("lastBar\n    strategy.close_all","(lastBar and t >= 270 + tfm)\n    strategy.close_all")
    else:
        t = TIME if sid in ("S23","S24") else TIME+DAYS.replace("@@VALID@@","").replace("var int nToday = 0\n","").replace("    nToday := 0\n","") if sid == "S27" else "\n"
        if sid in ("S23","S24"): t = "\n".join(l for l in t.split("\n") if not l.startswith("bool settle") and (sid=="S23" or not l.startswith(("int dkey","int tfm"))))
        s = HEAD+t+"\n// ===== 規則 =====\n"+body.lstrip("\n")+orders_swing(sid, **o)+draw; note = "日盤和夜盤都算，可留倉。" if sid not in ("S24",) else "只看日盤，可留倉。"
    for a,b in {"@@SID@@":sid,"@@NAME@@":name,"@@TFN@@":"日K" if tf=="D" else f"{tf} 分K","@@BEST@@":best(sid),"@@ANY@@":"任何分鐘K" if tf in (5,15) or sid in ("S23","S27") else "任何週期","@@NOTE@@":note}.items(): s = s.replace(a,b)
    s = s.replace(f"{sid} {name}", name).replace(sid, name)          # 內部編號換成名稱
    return s
def diff(sid): return DIFF.get(sid) or DIFF.get(META[sid][1], "")

# ===== 股票版（台股、美股）：只做多、每次用全部資金、手續費用百分比 =====
STOCK = {"tw":("台股","TWSE:2330 這類代號",0.34), "us":("美股","NASDAQ:AAPL 這類代號",0.12)}
STOCK_IDS = [s[0] for s in STRATEGIES]+[s[0] for s in SWING if s[0] not in SKIP]
def stock_code(sid, mk):
    """mk：tw／us。看盤中時間的策略沒有股票版，回傳 None"""
    if sid not in STOCK_IDS or sid not in PINE: return None
    name, tf = META[sid]; body, o, draw = PINE[sid]; mn, ex, fee = STOCK[mk]
    head = f'''//@version=6
// {name}（{mn}版，只做多）
// 圖表：{ex}，日K。訊號在 K 棒收盤判斷，下一根開盤成交。每次用全部資金買進，賺賠滾入下一筆。
// 手續費用百分比：已含{"券商手續費、證交稅" if mk=="tw" else "券商手續費"}和滑價，想改就改 commission_value。
strategy("{name}（{mn}）", overlay=true, initial_capital=300000, default_qty_type=strategy.percent_of_equity, default_qty_value=100, pyramiding=0, commission_type=strategy.commission.percent, commission_value={fee}, margin_long=0, margin_short=0, backtest_fill_limits_assumption=1, calc_on_every_tick=false, process_orders_on_close=false)

'''
    if tf == "D":
        ords = ORD_D.replace("if (p == 1 and lx) or (p == -1 and sx)","if p == 1 and lx").replace("p := le ? 1 : se ? -1 : 0","p := le ? 1 : 0").replace('''    else if p == -1
        strategy.entry("空", strategy.short, alert_message="@@SID@@ 放空 1 口（手上有多單就先賣出）")
''',"").replace("買進 1 口（手上有空單就先買回）","買進").replace("出場，平倉 1 口","賣出")
        body = "\n".join(l for l in body.split("\n") if not re.match(r"bool (se|sx) =", l))
    else:
        has = o.get("lx", True); body = body.replace("isDay and ","").replace("if isDay\n","if true\n") if sid=="S24" else body
        body = "\n".join(l for l in body.split("\n") if not re.match(r"bool sx =", l)).rstrip("\n")+"\n"
        if sid == "S24": body = body.replace("// ===== 只用日盤K棒算 SuperTrend（10, 3），夜盤跳過 =====","// ===== SuperTrend（10, 3）=====")
        cond = "lx" if sid=="S24" else "lx or se" if has else "se"
        body += f"bool ex = {cond}                                       // 出場訊號\n"
        ords = orders_swing(sid, **{**o, "S":False, "lx":True}).replace("> 0 and lx","> 0 and ex").replace("and not lx","and not ex").replace("bool goL = le and","bool goL = le and not ex and").replace(" 1 口","")
        draw = draw.replace("isDay and ","")
    out = head+"// ===== 規則 =====\n"+body.lstrip("\n")+ords+draw
    return out.replace("@@SID@@",sid).replace(f"{sid} {name}",name).replace(sid,name)
