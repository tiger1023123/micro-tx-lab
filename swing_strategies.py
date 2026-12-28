# 波段策略清單（45分K、60分K 各自設計；日盤＋夜盤，可留倉）。
# 每個策略是 f(d)：d 有 o h l c atr 五個 Series（atr=前20根平均真實波幅），一列一根K棒。
# 回傳 dict：le/se=做多/做空進場訊號，lx/sx=多單/空單出場訊號（可省略），
#   sl=停損點數，tp=停利點數（可省略），trail=移動停損點數（可省略，從進場後最有利的收盤價算）。
# 訊號在K棒收盤判斷，下一根開盤成交；只能用當根與以前的資料。
import pandas as pd, numpy as np
sma = lambda s,n: s.rolling(n).mean()
ema = lambda s,n: s.ewm(span=n, adjust=False, min_periods=n).mean()
def rsi(c,n):
    g = c.diff(); u = g.clip(lower=0).ewm(alpha=1/n,adjust=False,min_periods=n).mean(); v = (-g).clip(lower=0).ewm(alpha=1/n,adjust=False,min_periods=n).mean()
    return 100*u/(u+v)

def s14(d):  # 45分K
    return dict(le=d.c > d.h.rolling(55).max().shift(1), se=d.c < d.l.rolling(55).min().shift(1),
                lx=d.c < d.l.rolling(20).min().shift(1), sx=d.c > d.h.rolling(20).max().shift(1), sl=2*d.atr)

def s15(d):  # 45分K
    a,b,z = ema(d.c,20), ema(d.c,50), ema(d.c,200)
    return dict(le=(a>b)&(b>z)&(d.l<=a)&(d.c>a), se=(a<b)&(b<z)&(d.h>=a)&(d.c<a), sl=2*d.atr, tp=3*d.atr)

def s16(d):  # 45分K
    m, sd = sma(d.c,20), d.c.rolling(20).std()
    sq = 2*sd < 1.5*d.atr
    fire = ~sq & (sq.astype(int).rolling(6).sum().shift(1) == 6)
    return dict(le=fire&(d.c>m), se=fire&(d.c<m), lx=d.c<ema(d.c,20), sx=d.c>ema(d.c,20), sl=2*d.atr)

def s17(d):  # 45分K
    n = len(d); L,H,C,A = d.l.to_numpy(),d.h.to_numpy(),d.c.to_numpy(),d.atr.to_numpy()
    pl, ph = d.l.rolling(40).min().shift(1).to_numpy(), d.h.rolling(40).max().shift(1).to_numpy()
    le, se, sl = np.zeros(n,bool), np.zeros(n,bool), np.full(n,np.nan); lo = hi = None
    for i in range(45,n):
        if L[i] < pl[i]: lo = (i, max(H[i-3:i+1]), L[i])
        elif lo and i-lo[0] <= 8 and C[i] > lo[1]: le[i] = True; sl[i] = C[i]-lo[2]+0.5*A[i]; lo = None
        if H[i] > ph[i]: hi = (i, min(L[i-3:i+1]), H[i])
        elif hi and i-hi[0] <= 8 and C[i] < hi[1]: se[i] = True; sl[i] = hi[2]-C[i]+0.5*A[i]; hi = None
    sl = pd.Series(sl)
    return dict(le=pd.Series(le), se=pd.Series(se), sl=sl, tp=2*sl)

def s18(d):  # 60分K
    x = sma(d.c,5) > sma(d.c,20); ok = sma(d.c,20).shift(1).notna()
    return dict(le=x&~x.shift(1,fill_value=False)&ok, se=~x&x.shift(1,fill_value=False)&ok, sl=2*d.atr, tp=6*d.atr)

def s19(d):  # 60分K
    m = sma(d.c,100)
    ph = d.h.where(d.h == d.h.rolling(11,center=True).max()).shift(5).ffill()
    pl = d.l.where(d.l == d.l.rolling(11,center=True).min()).shift(5).ffill()
    return dict(le=(d.c>m)&(d.c>ph)&(d.c.shift(1)<=ph), se=(d.c<m)&(d.c<pl)&(d.c.shift(1)>=pl), lx=d.c<m, sx=d.c>m, sl=2*d.atr, trail=4*d.atr)

def s20(d):  # 60分K
    up = (d.c>d.o)&(d.c>d.c.shift(1)); dn = (d.c<d.o)&(d.c<d.c.shift(1)); m = ema(d.c,100)
    u = up.astype(int).rolling(3).sum()==3; v = dn.astype(int).rolling(3).sum()==3
    return dict(le=u&(d.c>m), se=v&(d.c<m), sl=2*d.atr, trail=3*d.atr)

def s21(d):  # 60分K
    m, r = sma(d.c,200), rsi(d.c,3)
    return dict(le=(d.c>m)&(r<10), se=(d.c<m)&(r>90), lx=d.c>sma(d.c,10), sx=d.c<sma(d.c,10), sl=3*d.atr)

def bar_min(d):
    """這份資料是幾分K（最常出現的間隔）"""
    return int(d.t.diff().dt.total_seconds().div(60).mode().iloc[0])

def day_box(d):
    """每根K棒所屬盤別：回傳 (是否日盤, 盤別編號, 日盤最高, 日盤最低)；後兩者只在夜盤及之後使用。"""
    hm = d.t.dt.hour*60 + d.t.dt.minute; day = (hm > 525) & (hm <= 825)
    key = (d.t - pd.Timedelta(hours=6)).dt.strftime("%Y%m%d") + day.astype(str)
    seg = (key != key.shift()).cumsum()
    hi = d.h.groupby(seg).transform("max").where(day).ffill()
    lo = d.l.groupby(seg).transform("min").where(day).ffill()
    return day, seg, hi, lo

def s23(d):  # 45分K
    day, seg, hi, lo = day_box(d); hm = d.t.dt.hour*60 + d.t.dt.minute
    up, dn = ~day & (d.c > hi), ~day & (d.c < lo)
    first = (up|dn) & ((up|dn).astype(int).groupby(seg).cumsum() == 1)
    out = day & (hm > 795-bar_min(d)) & (hm <= 795)           # 13:15 前最後收完的那根K棒，下一根開盤出場
    return dict(le=first&up, se=first&dn, lx=out, sx=out, sl=2*d.atr)

def s24(d):  # 45分K，只看日盤、只做多。沒有固定停損，靠翻空出場
    c = d.c; pc = c.shift(1).fillna(c)
    atr = pd.concat([d.h-d.l,(d.h-pc).abs(),(d.l-pc).abs()],axis=1).max(axis=1).ewm(alpha=0.1,adjust=False).mean()
    up = ((d.h+d.l)/2-3*atr).tolist(); dn = ((d.h+d.l)/2+3*atr).tolist(); x = c.tolist(); T = [1]*len(x); t = 1
    for i in range(1,len(x)):
        if x[i-1] > up[i-1]: up[i] = max(up[i],up[i-1])
        if x[i-1] < dn[i-1]: dn[i] = min(dn[i],dn[i-1])
        if t == -1 and x[i] > dn[i-1]: t = 1
        elif t == 1 and x[i] < up[i-1]: t = -1
        T[i] = t
    T = pd.Series(T); no = pd.Series(False, index=d.index)
    s24.line = pd.Series(np.where(T==1, up, dn)); s24.trend = T
    return dict(le=(T==1)&(T.shift(1)==-1), se=no, lx=T==-1, sl=pd.Series(1e9, index=d.index))
s24.day_only = True   # 只用日盤K棒

def day_ref(d):
    """每根K棒對應的：是否日盤、昨天日盤收盤、月線（前20個日盤收盤平均）、前20天日盤振幅平均、今天日盤到目前為止的最高與最低"""
    hm = d.t.dt.hour*60 + d.t.dt.minute; day = (hm > 525) & (hm <= 825); k = d.t.dt.date
    g = d[day].groupby(k[day]); c = g.c.last(); r = g.h.max()-g.l.min()
    q = lambda s: k.map(s).where(day)
    hi = d.h.where(day).groupby(k).cummax(); lo = d.l.where(day).groupby(k).cummin()
    return day, q(c.shift(1)), q(c.rolling(20).mean().shift(1)), q(r.rolling(20).mean().shift(1)), hi, lo

def s27(d):  # 60分K，只做多，抱過夜
    day, pc, ma, rng, hi, lo = day_ref(d); hm = d.t.dt.hour*60 + d.t.dt.minute; n = bar_min(d)
    settle = (d.t.dt.weekday == 2) & d.t.dt.day.between(15, 21)                 # 結算日（第三個週三）
    at = day & (hm > 765-n) & (hm <= 765)                                      # 12:45 前最後收完的那根
    le = at & ~settle & (d.c > ma) & (d.c-pc >= 0.5*rng) & (d.c >= lo+0.75*(hi-lo))
    return dict(le=le, se=pd.Series(False, index=d.index), lx=day & (hm > 585-n) & (hm <= 585), sl=rng.fillna(0))

TV="https://www.tradingview.com/"
# 編號只給程式內部用，畫面和程式碼都只顯示名稱。名稱＝用到的指標或技術分析＋做法，不可放 S 編號
# (編號, 名稱, 週期分鐘, 函式, 為什麼可能有效, 做多進場, 做空進場, 停損, 停利／出場, 規則來源)
SWING = [
 ("S14","唐奇安通道突破 55-20",45,s14,"創近 55 根新高代表趨勢可能剛開始。靠少數大波段，彌補多次小賠。","收盤高於前 55 根最高點","收盤低於前 55 根最低點","進場價反向 2 倍 ATR","多單：收盤低於前 20 根最低點；空單：收盤高於前 20 根最高點","https://in.tradingview.com/script/fVg6KT1K"),
 ("S15","EMA 三均線拉回",45,s15,"大方向明確時，價格常回到短期均線附近再繼續走。在回檔時進場，比追高的風險小。","EMA20 高於 EMA50，EMA50 高於 EMA200；K棒最低點碰到 EMA20，但收盤站回上方","三條均線順序相反；K棒最高點碰到 EMA20，但收盤跌回下方","進場價反向 2 倍 ATR","賺 3 倍 ATR 停利","https://www.tradingview.com/script/LofwH6lh-3-EMA-Pullback-Strategy-with-ATR/"),
 ("S16","布林-肯特納 壓縮突破",45,s16,"行情會在平靜和劇烈之間輪流。波動縮到很小後再放大，常是新一段行情的起點。","布林通道縮在肯特納通道內至少 6 根，之後往外擴張，且收盤高於 20 根均線","同樣先壓縮再擴張，且收盤低於 20 根均線","進場價反向 2 倍 ATR","多單：收盤跌破 EMA20；空單：收盤站上 EMA20","TradingView 常見的 Squeeze 規則（自訂參數）"),
 ("S17","SMC 掃停損 CHoCH 反轉",45,s17,"很多人把停損放在前低下方。價格掃過前低後又快速站回，代表賣壓被吃掉，可能反轉。","先跌破前 40 根最低點（掃停損），8 根內收盤站上掃停損當時 4 根K棒的最高點（CHoCH，結構轉變）","先突破前 40 根最高點，8 根內收盤跌破當時 4 根K棒的最低點","掃停損的最低點（空單為最高點）再外加 0.5 倍 ATR","賺到停損距離的 2 倍就停利","SMC 概念（自訂量化規則）"),
 ("S18","均線交叉 5-20 ATR停利",60,s18,"短期均線穿過長期均線，代表短期方向改變。用小停損換大停利。","5 根均線由下往上穿過 20 根均線","5 根均線由上往下穿過 20 根均線","進場價反向 2 倍 ATR","賺 6 倍 ATR 停利；出現反向訊號就反手","https://github.com/iatinleong/TMF_trading"),
 ("S19","樞軸突破 ATR移動停損",60,s19,"只順著大方向做，等價格突破前一個明顯轉折點才進場，再用移動停損讓獲利延續。","收盤高於 100 根均線，並突破最近一個轉折高點（左右各 5 根都比它低）","收盤低於 100 根均線，並跌破最近一個轉折低點","進場價反向 2 倍 ATR","從最有利的收盤價回吐 4 倍 ATR，或收盤穿回 100 根均線就出場","https://vocus.cc/article/6af1c9b6fd897800016ab3e6"),
 ("S20","連三K動能 EMA100",60,s20,"連續三根同方向K棒，代表買方或賣方持續出手，順著大方向跟進。","連續 3 根上漲K棒，收盤一根比一根高，且高於 EMA100","連續 3 根下跌K棒，收盤一根比一根低，且低於 EMA100","進場價反向 2 倍 ATR","從最有利的收盤價回吐 3 倍 ATR 就出場","https://vocus.cc/article/6af1ca84fd897800016ad4dc"),
 ("S21","RSI3 順勢拉回 200均線",60,s21,"大方向向上時的短線急跌，常是恐慌賣壓，容易反彈。目標小，所以勝率通常較高。","收盤高於 200 根均線，且 RSI(3) 低於 10","收盤低於 200 根均線，且 RSI(3) 高於 90","進場價反向 3 倍 ATR","多單：收盤回到 10 根均線以上；空單：收盤回到 10 根均線以下","RSI 均值回歸常見規則（自訂參數）"),
 ("S23","夜盤突破日盤高低點",45,s23,"日盤的高低點常是夜盤的活動範圍。夜盤（歐美時段）收盤跑出這個範圍，代表可能有新的國際訊息，隔天日盤的資金可能還會繼續反應。","夜盤（15:00～05:00）第一次有 45分K 收盤高於當天日盤最高點就買進。每晚只看第一次突破（不論方向）","夜盤第一次有 45分K 收盤低於當天日盤最低點就放空。每晚只看第一次突破（不論方向）","進場價反向 2 倍 ATR","抱到下一個日盤，13:15 出場（不留到下一個夜盤）","https://pmc.ncbi.nlm.nih.gov/articles/PMC10927114/"),
 ("S24","SuperTrend 順勢做多",45,s24,"SuperTrend 用平均波動畫出一條跟著價格走的線。翻多後抱住，讓大波段的獲利盡量延續，翻空就離場。","只看日盤。45分K 收盤，SuperTrend（10, 3）由空翻多，下一根開盤買進","不做空","沒有固定停損。SuperTrend 線就是出場線","45分K 收盤，SuperTrend 由多翻空，下一根開盤賣出。可以留倉","TradingView 內建的 SuperTrend 指標（預設 10, 3），只做多"),
 ("S27","尾盤強勢隔夜多 月線",60,s27,"研究發現股價指數的長期漲幅，很多出現在收盤到隔天開盤這段時間（隔夜效應）。中午過後仍然收在全天高檔，代表買盤沒有退，隔天早上較可能延續。抱過夜要承擔跳空風險，市場通常會給一點補償。",
  "12:45（第 4 根 60分K 收完）同時符合：比昨天日盤收盤漲至少 0.5 倍平均波動（前20天）、收在當天高低區間最上面四分之一、高於月線（前20個日盤收盤平均）。下一根開盤（12:45）買進。結算日不做","不做空",
  "進場價反向 1 倍平均波動（前20天日盤振幅），夜盤也有效，要掛停損單","隔天 09:45（第一根 60分K 收完）賣出","https://quantmemo.com/concepts/overnight-drift-in-index-futures"),
]
