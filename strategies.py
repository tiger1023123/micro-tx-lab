# 策略清單。新增策略：寫一個 sNN(d, hold) 函式，再加一筆到 STRATEGIES。
# d 欄位：o h l c day（日K的價格已做換月調整）。回傳每根K收盤後的目標部位 1/-1/0。
# hold(多進, 多出, 空進, 空出) 會維持部位；分鐘K每天自動歸零（當沖）。
import pandas as pd

def s01(d, hold):
    C,H,L = d.c,d.h,d.l
    return hold(C > H.rolling(20).max().shift(1), C < L.rolling(10).min().shift(1),
                C < L.rolling(20).min().shift(1), C > H.rolling(10).max().shift(1))

def s02(d, hold):
    a,b = d.c.rolling(20).mean(), d.c.rolling(60).mean()
    return hold(a > b, a < b, a < b, a > b)

def s03(d, hold):
    C = d.c; m, sd = C.rolling(20).mean(), C.rolling(20).std()
    return hold(C < m-2*sd, C >= m, C > m+2*sd, C <= m)

def s04(d, hold):
    C = d.c; ch = C.diff()
    up = ch.clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    dn = (-ch).clip(lower=0).ewm(alpha=0.5, adjust=False).mean()
    rsi = 100*up/(up+dn); m200, m5 = C.rolling(200).mean(), C.rolling(5).mean()
    return hold((C > m200) & (rsi < 10), C > m5, (C < m200) & (rsi > 90), C < m5)

def s05(d, hold):
    C,H,L = d.c,d.h,d.l; pc = C.shift(1)
    atr = pd.concat([H-L,(H-pc).abs(),(L-pc).abs()],axis=1).max(axis=1).ewm(alpha=0.1,adjust=False).mean()
    up = ((H+L)/2+3*atr).to_numpy(copy=True); lo = ((H+L)/2-3*atr).to_numpy(copy=True)
    c = C.to_numpy(); trend = [0]*len(c); t = 1
    for i in range(1,len(c)):
        if c[i-1] <= up[i-1]: up[i] = min(up[i],up[i-1])
        if c[i-1] >= lo[i-1]: lo[i] = max(lo[i],lo[i-1])
        if c[i] > up[i-1]: t = 1
        elif c[i] < lo[i-1]: t = -1
        trend[i] = t if i >= 10 else 0
    t = pd.Series(trend)
    return hold(t == 1, t != 1, t == -1, t != -1)

def s06(d, hold):
    C = d.c
    dif = C.ewm(span=12,adjust=False).mean() - C.ewm(span=26,adjust=False).mean()
    hist = dif - dif.ewm(span=9,adjust=False).mean(); m = C.rolling(100).mean()
    return hold((hist > 0) & (C > m), hist < 0, (hist < 0) & (C < m), hist > 0)

def s07(d, hold):
    C,H,L = d.c,d.h,d.l; pc = C.shift(1)
    wilder = lambda x: x.ewm(alpha=1/14, adjust=False, min_periods=14).mean()
    atr = wilder(pd.concat([H-L,(H-pc).abs(),(L-pc).abs()],axis=1).max(axis=1))
    up, dn = H.diff(), -L.diff()
    pdi = 100*wilder(up.where((up > dn) & (up > 0), 0.0))/atr
    mdi = 100*wilder(dn.where((dn > up) & (dn > 0), 0.0))/atr
    adx = wilder(100*(pdi-mdi).abs()/(pdi+mdi))
    return hold((pdi > mdi) & (adx > 25), pdi < mdi, (mdi > pdi) & (adx > 25), mdi < pdi)

# 編號只給程式內部用，畫面和程式碼都只顯示名稱。名稱＝用到的指標或技術分析＋做法，不可放 S 編號
# (編號, 名稱, 函式, 做多進場, 多單出場, 做空進場, 空單回補)　「N根」= N 根K棒
STRATEGIES = [
 ("S01","唐奇安通道突破 20-10",s01,"收盤高於前 20 根最高點","收盤低於前 10 根最低點","收盤低於前 20 根最低點","收盤高於前 10 根最高點"),
 ("S02","雙均線交叉 20-60",s02,"20 根均線高於 60 根均線","20 根均線跌到 60 根均線下","20 根均線低於 60 根均線","20 根均線漲到 60 根均線上"),
 ("S03","布林通道逆勢回中線",s03,"收盤低於布林下軌（20 根均線減 2 倍標準差）","收盤回到 20 根均線以上","收盤高於布林上軌","收盤回到 20 根均線以下"),
 ("S04","RSI2 超賣拉回 200均線",s04,"收盤高於 200 根均線，且 RSI(2) 低於 10","收盤高於 5 根均線","收盤低於 200 根均線，且 RSI(2) 高於 90","收盤低於 5 根均線"),
 ("S05","SuperTrend 多空反手",s05,"SuperTrend 方向為多","方向翻空","SuperTrend 方向為空","方向翻多"),
 ("S06","MACD 柱狀體順勢 100均線",s06,"MACD 柱狀體大於 0，且收盤高於 100 根均線","柱狀體小於 0","MACD 柱狀體小於 0，且收盤低於 100 根均線","柱狀體大於 0"),
 ("S07","DMI-ADX 趨勢強度",s07,"+DI(14)（上漲力道）高於 −DI(14)（下跌力道），且 ADX(14)（趨勢強度）大於 25","+DI 低於 −DI","−DI(14) 高於 +DI(14)，且 ADX(14) 大於 25","−DI 低於 +DI"),
]
