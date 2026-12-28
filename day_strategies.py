# 當沖策略清單（5分K、15分K 各自設計）。
# 每個策略是 f(x)，在「每根K棒收完」時呼叫一次；只能用 x 裡已發生的資料：
#   x.t   開盤後幾分鐘（08:45=0，09:15=30，13:15=270）   x.o x.h x.l x.c  今天到目前為止的K棒（list）
#   x.pos 目前部位 1/-1/0   x.n 今天已進場次數   x.vwap 當天成交均價   x.mem 當天可自由使用的 dict
#   x.pc x.ph x.pl 昨收、昨高、昨低（換月已調整）   x.atr14 前14天真實波幅平均   x.rng20 前20天日盤振幅平均
#   x.ma20 前20天日盤收盤平均（月線，換月已調整）   x.end 今天最後一分鐘（平常300，結算日285）
#   x.noise 過去14天同一時間「離開盤價多遠」的平均比例（沒有則 None）
# 回傳 None=不動作；"exit"=下一分鐘開盤出場；
#   dict(side=1或-1, sl=停損點數 或 sl_px=停損價, tp=停利點數 或 tp_px=停利價；停利可省略)=下一分鐘開盤進場。
# 引擎用 1 分K 檢查停損停利；同一分鐘兩個都碰到算停損；收盤一律平倉。

def s08(x):  # 5分K
    if x.t < 60 or x.pos or x.n: return
    if "hi" not in x.mem: x.mem["hi"], x.mem["lo"] = max(x.h), min(x.l); return
    if x.t > 255 or x.mem.get("done"): return
    r = (x.mem["hi"] - x.mem["lo"]) / x.atr14
    if x.c[-1] > x.mem["hi"]:
        x.mem["done"] = 1
        if 0.5 <= r <= 0.8: return dict(side=1, sl=x.atr14, tp=x.atr14)
    elif x.c[-1] < x.mem["lo"]:
        x.mem["done"] = 1
        if r >= 0.3: return dict(side=-1, sl=x.atr14, tp=x.atr14)

def s09(x):  # 5分K
    if x.t < 30: return
    if "plan" not in x.mem:
        hi, lo = max(x.h), min(x.l); gap = x.o[0] - x.pc
        filled = lo <= x.pc if gap > 0 else hi >= x.pc
        x.mem.update(hi=hi, lo=lo, plan="MR" if filled or (hi-lo)/x.rng20 <= 0.34 else "BO" if gap > 0 else None)
        return
    if x.pos or x.t > 225 or not x.mem.get("plan"): return
    hi, lo, c, p = x.mem["hi"], x.mem["lo"], x.c[-1], x.c[-2]
    side = 0
    if x.mem["plan"] == "BO": side = 1 if c > hi >= p else -1 if c < lo <= p else 0
    else: side = -1 if x.h[-1] >= hi > p else 1 if x.l[-1] <= lo < p else 0
    if side: return dict(side=side, sl=0.3*x.rng20, tp=0.6*x.rng20)

def s10(x):  # 5分K
    if x.t < 15 or x.mem.get("seen"): return
    x.mem["seen"] = 1
    gap = x.o[0] - x.pc; c = x.c[-1]; left = c - x.pc
    if 0.15 <= abs(gap)/x.rng20 <= 0.6 and left*gap > 0 and abs(c - x.o[0]) < abs(gap):
        if (c - x.o[0])*gap < 0: return dict(side=-1 if gap > 0 else 1, sl=abs(gap), tp_px=x.pc)

def s11(x):  # 15分K
    if x.noise is None or x.t < 30: return
    up = max(x.o[0], x.pc)*(1+x.noise); lo = min(x.o[0], x.pc)*(1-x.noise); c = x.c[-1]
    if x.pos == 1 and c < max(up, x.vwap): return "exit"
    if x.pos == -1 and c > min(lo, x.vwap): return "exit"
    if x.pos or x.n >= 2 or x.t > 240: return
    if c > up and c > x.vwap: return dict(side=1, sl=0.5*x.rng20)
    if c < lo and c < x.vwap: return dict(side=-1, sl=0.5*x.rng20)

def s12(x):  # 15分K
    if x.pos or x.n or x.t > 225: return
    c = x.c[-1]; b = 0.1*x.rng20
    if max(x.h) > x.ph and c < x.ph - b and x.c[0] <= x.ph + 5*b:
        return dict(side=-1, sl_px=max(x.h)+b, tp=0.5*x.rng20)
    if min(x.l) < x.pl and c > x.pl + b and x.c[0] >= x.pl - 5*b:
        return dict(side=1, sl_px=min(x.l)-b, tp=0.5*x.rng20)

def s13(x):  # 15分K
    if x.t >= 30 and "r" not in x.mem: x.mem["r"] = x.c[-1] - x.pc
    if x.t >= 270 and not x.n and abs(x.mem.get("r", 0)) > 0.2*x.rng20:
        return dict(side=1 if x.mem["r"] > 0 else -1, sl=0.3*x.rng20)

def s22(x):  # 5分K
    v, m = x.vwap, x.mem; c = x.c[-1]
    if x.pos or x.n or m.get("done") or x.t > 225: return
    s = m.get("s", 0)
    if m.get("len", 0) >= 6 and m["far"] >= 0.3*x.rng20 and (x.l[-1] <= v if s > 0 else x.h[-1] >= v):
        m["done"] = 1
        if (c - v)*s > 0 and (c - x.o[-1])*s > 0: return dict(side=s, sl=0.25*x.rng20, tp=0.5*x.rng20)
        return
    now = 1 if c > v else -1 if c < v else 0
    if now != s: m.update(s=now, len=0, far=0.0)
    if now: m["len"] += 1; m["far"] = max(m["far"], (x.h[-1]-v) if now > 0 else (v-x.l[-1]))

def s25(x):  # 5分K，只做空
    if x.pos: return "exit" if x.t >= x.end-5 else None
    if x.pc >= x.ma20 or x.t < 30: return
    if "lo" not in x.mem: x.mem["hi"], x.mem["lo"] = max(x.h), min(x.l); return
    if x.n or x.t > 225: return
    if x.c[-1] < x.mem["lo"]: return dict(side=-1, sl_px=x.mem["hi"])

def s26(x):  # 15分K
    if x.pos: return "exit" if x.t >= x.end-15 else None
    if x.n or x.t > 195 or x.ph - x.pl > 0.6*x.rng20 or not (x.pl <= x.o[0] <= x.ph): return
    c = x.c[-1]
    if c > x.ph: return dict(side=1, sl=0.5*x.rng20)
    if c < x.pl and x.pc < x.ma20: return dict(side=-1, sl=0.5*x.rng20)

def s28(x):  # 5分K
    if x.pos: return "exit" if x.t >= x.end-5 else None
    if x.t < 120 or x.mem.get("seen"): return
    x.mem["seen"] = 1
    move = x.c[-1] - x.o[0]
    path = abs(x.c[0] - x.o[0]) + sum(abs(b - a) for a, b in zip(x.c, x.c[1:]))
    if not path or abs(move) < 0.3*x.rng20 or abs(move)/path < 0.35: return
    if move > 0: return dict(side=1, sl=0.35*x.rng20)
    if x.pc < x.ma20: return dict(side=-1, sl=0.35*x.rng20)

ATR = "近期一天平均波動"
# 編號只給程式內部用，畫面和程式碼都只顯示名稱。名稱＝用到的指標或技術分析＋做法，不可放 S 編號
# (編號, 名稱, 週期分鐘, 函式, 為什麼可能有效, 做多進場, 做空進場, 停損, 停利／出場, 規則來源)
DAY = [
 ("S08","60分鐘開盤區間突破 ATR",5,s08,"開盤第一小時決定當天多空範圍，突破代表一方勝出。範圍太小容易假突破，太大則已經漲完，所以加上寬度限制。",
  "09:45～13:00，5分K收盤突破 08:45～09:45 的最高點，且這段高低差是平均波動的 0.5～0.8 倍","同時段，5分K收盤跌破 08:45～09:45 的最低點，且高低差至少是平均波動的 0.3 倍",
  "進場價反向 1 倍平均波動（前14天）","賺 1 倍平均波動就停利，否則收盤平倉。每天最多 1 次","https://github.com/asinkk/Tardemonkey/pull/31"),
 ("S09","30分鐘開盤區間 順逆勢切換",5,s09,"先判斷今天像盤整還是趨勢，再決定用逆勢或順勢，不是每天都用同一招。",
  "09:15 先分類。盤整日（跳空已補，或前30分鐘高低差不到平均波動 0.34 倍）：碰到前30分鐘低點就買。趨勢日（開高且沒補跳空）：突破前30分鐘高點就買","盤整日：碰到前30分鐘高點就放空。趨勢日：跌破前30分鐘低點就放空。開低且沒補跳空：當天不做",
  "進場價反向 0.3 倍平均波動（前20天）","賺 0.6 倍平均波動就停利，否則收盤平倉。12:30 後不進新單","https://github.com/Jagon7/jagon-space-station/pull/220"),
 ("S10","跳空缺口回補",5,s10,"沒有大消息的中等跳空，常會回頭補到昨天收盤價。目標近，所以勝率通常較高。",
  "開低幅度是平均波動的 0.15～0.6 倍，且 09:00 時價格已往上回，但還沒補完","開高幅度是平均波動的 0.15～0.6 倍，且 09:00 時價格已往下回，但還沒補完",
  "進場價反向 1 個跳空幅度","碰到昨天收盤價就停利，否則收盤平倉。每天最多 1 次","常見交易規則（自訂參數）"),
 ("S11","VWAP 雜訊區突破",15,s11,"先算出每個時間點的「正常晃動範圍」，超出範圍才算真的有方向。",
  "09:15～12:45，15分K收盤高於正常晃動範圍上緣，也高於 VWAP","15分K收盤低於正常晃動範圍下緣，也低於 VWAP",
  "進場價反向 0.5 倍平均波動（前20天）","收盤跌回範圍上緣或 VWAP 以下就出場（空單相反），否則收盤平倉。每天最多 2 次","Zarattini 等人的日內動能論文（原用於美股 SPY）"),
 ("S12","昨高昨低假突破反轉",15,s12,"很多人把停損放在昨天高低點外。價格掃過又縮回來，代表突破失敗，常往反方向走。",
  "今天曾跌破昨天最低點，之後 15分K收盤站回昨低之上 0.1 倍平均波動","今天曾突破昨天最高點，之後 15分K收盤跌回昨高之下 0.1 倍平均波動",
  "今天最低點（空單為最高點）再外加 0.1 倍平均波動","賺 0.5 倍平均波動就停利，否則收盤平倉。每天最多 1 次","常見交易規則（自訂參數）"),
 ("S13","早盤動能尾盤跟單",15,s13,"研究發現早盤方向常在最後半小時再出現一次，因為大型機構集中在收盤前調整部位。",
  "09:15 比昨收高出 0.2 倍平均波動以上，13:15 買進","09:15 比昨收低 0.2 倍平均波動以上，13:15 放空",
  "進場價反向 0.3 倍平均波動","收盤平倉。每天最多 1 次","Gao 等人〈Market Intraday Momentum〉"),
 ("S22","VWAP 回踩順勢",5,s22,"VWAP（當天成交均價）是法人下大單常用的成交基準。趨勢明顯的日子，價格第一次回到均價時，還沒買完（或賣完）的大單容易在附近接手。",
  "12:30 前：先有至少 6 根 5分K連續收在 VWAP 上方，期間最高曾離 VWAP 達 0.3 倍平均波動（前20天）。之後第一次回踩到 VWAP，該根收漲且收盤站回 VWAP 上方就買進；沒站回當天放棄","鏡像：至少 6 根連續收在 VWAP 下方、最低曾離 VWAP 達 0.3 倍平均波動。第一次反彈碰到 VWAP，該根收跌且收盤仍在 VWAP 下方就放空",
  "進場價反向 0.25 倍平均波動（前20天）","賺 0.5 倍平均波動就停利，否則收盤平倉。每天最多 1 次","https://tw.tradingview.com/script/9dkGK2jB-VWAP-Reversal-Strategy-V1"),
 ("S25","月線下 開盤區間跌破空",5,s25,"跌破月線代表最近一個月買的人平均都在賠錢，反彈容易被賣。這時早盤又跌破低點，停損賣單常會讓跌勢延續。月線之上做同樣的事會賠錢，所以一定要先確認月線。",
  "不做多","昨天收盤低於月線（前20個日盤收盤平均）才做。09:20～12:30，5分K收盤第一次跌破 08:45～09:15 的最低點就放空，每天最多 1 次",
  "08:45～09:15 的最高點","13:40 出場（結算日 13:25）","開盤區間突破的常見規則，加上月線濾網（自訂）"),
 ("S26","窄幅日 昨高昨低突破",15,s26,"行情常是「安靜一天、接著放大」。昨天振幅特別小，代表多空都在觀望；今天一旦突破昨天高低點，停損單和追價單容易一起出現，走勢比較能延續。",
  "昨天日盤高低差不到平均波動（前20天）0.6 倍，且今天開盤在昨天高低點之間。12:00 前，15分K收盤突破昨天最高點就買進，每天最多 1 次","同樣的窄幅與開盤條件，且昨天收盤低於月線。12:00 前，15分K收盤跌破昨天最低點就放空，每天最多 1 次",
  "進場價反向 0.5 倍平均波動（前20天）","13:30 出場（結算日 13:15）","https://quantifiedstrategies.substack.com/p/nr7-trading-strategy-explained-for"),
 ("S28","效率比 單向盤順勢",5,s28,"效率比（價格淨移動 ÷ 一路上上下下走過的總距離）越高，代表走得越直、越少回頭。早盤走得又遠又直，常是大單分批朝同一方向成交還沒做完，下午容易延續。",
  "只在 10:45 判斷一次：現價比開盤價高至少 0.3 倍平均波動（前20天），且 08:45 到現在的效率比至少 0.35（用 5分K 收盤計算）就買進，每天最多 1 次",
  "10:45 判斷：現價比開盤價低至少 0.3 倍平均波動、效率比至少 0.35，且昨天收盤低於月線，就放空",
  "進場價反向 0.35 倍平均波動（前20天）","13:40 出場（結算日 13:25），不設停利","https://www.tradingview.com/script/eAcgh1QK/"),
]
