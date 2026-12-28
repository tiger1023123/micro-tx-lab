# 今日：台指期現況。每次執行 engine.py 都會重算，不用手改。
# 方向不做預測：測過 31 種訊號，沒有一種在 2015–2021 和 2022–2026 都有效（judge.py 有說明）。標題只描述趨勢：在月線季線之上／之下／中間。
# 能預測的是晃動幅度：（近5日＋近20日平均高低差）÷2，再乘 0.92＝一般、1.27＝8 成的日子不超過。倍數用 2014–2021 算出，2022–2026 驗收 77%。
import pandas as pd, numpy as np, datetime as dt
from zoneinfo import ZoneInfo
from swing_strategies import s24, SWING
from day_strategies import DAY
from swing_engine import bars
NM = {s[0]: s[1] for s in DAY+SWING}
WD = "一二三四五六日"
f0 = lambda v: f"{v:,.0f}"
def sgn(v): return f'{"漲" if v>0 else "跌"} {f0(abs(v))} 點'

# 訊號, 2015–2021 差多少, 2022–2026 差多少（隔天 08:45 開盤買、收盤賣，和平常日子比，單位 %）
TEST = [("美股費半前一晚漲 1.5% 以上",-.04,-.03),("美股費半前一晚跌 1.5% 以上",.02,-.10),("外資大買（前 20%）",.02,-.06),("外資大賣（前 20%）",-.01,-.06),("投信 5 天大買",-.01,-.08),("成交量放大（前 20%）",.07,.08),("站上季線",-.03,.04),("跌破季線",.07,-.09),("選擇權賣買權比偏高",.03,.12)]
def table(m):
    """每個日盤一列：當天收盤後的狀態，以及之後夜盤的漲跌"""
    d = m[m.day]; g = d.groupby(d.t.dt.date)
    x = pd.DataFrame(dict(o=g.open.first(), h=g.high.max(), l=g.low.min(), c=g.close.last())); r = x.h-x.l
    x["rng"] = (r.rolling(5).mean()+r.rolling(20).mean())/2; x["ma20"] = x.c.rolling(20).mean(); x["ma60"] = x.c.rolling(60).mean()
    b = bars(d.reset_index(drop=True), 45); s24(b); k = b.t.dt.date; x["line"] = s24.line.groupby(k).last()
    n = m[~m.day]; e = n.groupby("sess").agg(t=("t","first"), c=("close","last"), z=("t","last")); days = np.array(x.index)
    i = np.searchsorted(days, e.t.dt.date.to_numpy(), side="right")-1; ok = i >= 0
    x["nc"] = pd.Series(e.c.to_numpy()[ok], index=days[i[ok]]).groupby(level=0).last(); x["nt"] = pd.Series(e.z.to_numpy()[ok], index=days[i[ok]]).groupby(level=0).last()
    x["night"] = x.nc-x.c; return x

def compute(m, dres, B, N=None):
    x = table(m); q = x.iloc[-1].copy(); last = x.index[-1]; late = ""
    end = pd.Timestamp(last)+pd.Timedelta(hours=29)                                   # 這個日盤之後的夜盤，隔天 05:00 收
    if N and N[0] > last and (pd.isna(q.nt) or q.nt < end-pd.Timedelta(minutes=10)):  # 1 分K 還沒到齊，夜盤收盤改用期交所官方資料
        late = "日盤收盤" if pd.isna(q.nt) else f"{q.nt:%m/%d %H:%M}"; q["nc"], q["nt"] = N[1], end; q["night"] = q.nc-q.c
    now = dt.datetime.now(ZoneInfo("Asia/Taipei")); nd = max(last+dt.timedelta(1), now.date())
    while nd.weekday() > 4: nd += dt.timedelta(1)
    v = 1 if q.c > max(q.ma20,q.ma60) else -1 if q.c < min(q.ma20,q.ma60) else 0
    word = {1:"趨勢偏多",-1:"趨勢偏空",0:"盤整"}[v]; cls = {1:"up",-1:"dn",0:"mid"}[v]
    usual, big = q.rng*.92, q.rng*1.27; yi = lambda a: f"{abs(a):,.0f} 億"; md = lambda s: s[5:].replace("-","/")
    side = lambda a: "買超" if a > 0 else "賣超"; pm = lambda a: 1 if a > 0 else -1; vr = B["v"]/B["v20"]
    R = [(v, {1:"偏多",-1:"偏空",0:"中性"}[v], "趨勢", f'收盤 {f0(q.c)}。月線 {f0(q.ma20)}，季線 {f0(q.ma60)}'),
         (pm(B["f1"]), side(B["f1"]), "外資", f'{md(B["iday"])} {side(B["f1"])} {yi(B["f1"])}，5 天合計{side(B["f5"])} {yi(B["f5"])}。台指期未平倉淨{"多" if B["oi"]>0 else "空"}單 {f0(abs(B["oi"]))} 口'),
         (pm(B["t1"]), side(B["t1"]), "投信", f'{md(B["iday"])} {side(B["t1"])} {yi(B["t1"])}，5 天合計{side(B["t5"])} {yi(B["t5"])}'),
         (pm(B["d1"]), side(B["d1"]), "自營商", f'{md(B["iday"])} {side(B["d1"])} {yi(B["d1"])}，5 天合計{side(B["d5"])} {yi(B["d5"])}'),
         (0, "量增" if vr > 1.2 else "量縮" if vr < .8 else "正常", "成交量", f'{md(B["vday"])} 大盤成交 {f0(B["v"])} 億，是 20 天平均的 {vr:.0%}'),
         (0 if pd.isna(q.night) or abs(q.night) < .15*q.rng else pm(q.night), "未開" if pd.isna(q.night) else "持平" if abs(q.night) < .15*q.rng else "上漲" if q.night > 0 else "下跌", "夜盤", "還沒有夜盤資料" if pd.isna(q.night) else f'比日盤收盤{sgn(q.night)}，收在 {f0(q.nc)}')]
    s4 = dres["S24"]["sig"]; below = q.c < q.ma20; hold = s4["pos"] > 0
    st4 = ("on","續抱多單") if hold and not s4["leave"] else ("on","開盤賣出") if s4["leave"] else ("on","準備買進") if s4["next"]>0 else ("","先等，不進場")
    tx4 = f'45分K 收盤跌破約 {f0(q.line)}，下一根開盤賣出。' if hold and not s4["leave"] else "已經翻空，日盤開盤賣出。" if s4["leave"] else "出現買進訊號，先算口數，日盤開盤買進。" if s4["next"]>0 else f'45分K 收盤站上約 {f0(q.line)}，下一根開盤才買。'
    if late: tx4 += f' 這個訊號只算到{late}；夜盤收在 {f0(q.nc)}，在線的{"上" if q.nc > q.line else "下"}面，開盤前請用 TradingView 再確認。'
    st5 = ("on","今天可以做") if below else ("","今天不做")
    tx5 = "記下 08:45～09:15 的最低點。09:20～12:30 第一次有 5分K 收盤跌破就放空，停損放在這段的最高點，13:40 前平倉。" if below else f'收盤在月線 {f0(q.ma20)} 之上，不放空。'
    do = "".join(f'<article class="act {c}"><p class="st">{w}</p><h3>{n}</h3><p>{t}</p><button class="lk" data-open="{i}">看完整規則和成績</button></article>' for i,n,(c,w),t in [("S24",NM["S24"],st4,tx4),("S25",NM["S25"],st5,tx5)])
    data = f'日盤算到 {last:%Y/%m/%d}'+("" if pd.isna(q.nt) else f'，夜盤算到 {q.nt:%m/%d %H:%M}')
    title = f"{nd:%Y/%m/%d} 星期{WD[nd.weekday()]}"
    li = "".join(f'<li class="{"up" if a>0 else "dn" if a<0 else "mid"}"><span>{w}</span><div><b>{n}</b><p>{t}</p></div></li>' for a,w,n,t in R)
    att = " ".join(f'data-{k}="{z:.1f}"' for k,z in dict(c=q.c, ma20=q.ma20, ma60=q.ma60).items())
    tb = "".join(f'<tr><td>{n}</td><td>{a:+.2f}%</td><td>{b:+.2f}%</td></tr>' for n,a,b in TEST).replace("-","−")
    # 首頁＝今日。@@K線@@ 由 web.py 換成K線圖。更新按鈕會叫「更新按鈕（含即時報價與新聞）」排程執行一次 engine.py
    page = f'''<section id="pW"><div class="hero"><div class="wrap"><p class="when" id="vt">{title}</p><h1 id="vw" class="{cls}">{word}</h1><p class="lead" id="vs">在月線、季線{"之上" if v>0 else "之下" if v<0 else "之間"}。這是現況，不是預測</p>
<div class="ctl"><button class="pri" data-upd>更新</button><label id="try" {att}><span>現在價格</span><input type="number" id="now" inputmode="numeric" min="1000" step="1" placeholder="例如 @@現價@@"></label></div><p class="hint">按「更新」會抓一次當下報價，約 2～4 分鐘。趨勢用收盤價判斷；填入現在的微台價格，可以馬上重新判斷。</p>
<p class="upd" data-built="{now.timestamp():.0f}"><b data-msg role="status">最後更新 {now:%m/%d %H:%M}</b><span>{data}</span><span>@@報價@@</span></p></div>@@K線@@</div>
<div class="wrap"><h2>今天會晃多大</h2><div class="rngs"><div><span>一般</span><b class="num">{f0(usual)} 點</b><small>1 口約 {f0(usual*10)} 元</small></div><div><span>晃比較大的日子</span><b class="num">{f0(big)} 點</b><small>1 口約 {f0(big*10)} 元</small></div></div><p class="note">日盤最高到最低的差距。過去 5 年，77% 的日子沒有超過「{f0(big)} 點」。停損設得比平常的晃動還小，很容易被掃掉。</p>
<h2>今天怎麼做</h2><div class="acts">{do}</div>
@@新聞@@<h2>大盤現況</h2><ul class="why" id="vy">{li}</ul>
<details class="in"><summary>這些能拿來猜漲跌嗎？不能</summary><p>我們測了 31 種大盤訊號，沒有一種夠可靠。下面是看到訊號後，隔天 08:45 開盤買台指期、收盤賣，比平常日子多賺或少賺多少：</p><table class="cm"><thead><tr><th>訊號</th><th>2015～2021</th><th>2022～2026</th></tr></thead><tbody>{tb}</tbody></table><p class="note">最常被當成依據的是美股。前一晚費半大跌，隔天台指期確實大多下跌，但 08:45 開盤時就已經跌完了，開盤後才進場賺不到。成交量放大兩段都是正的，但差距很小，分不出是不是運氣。</p></details></div></section>'''
    print("今日", title, word, "晃動", round(usual), round(big), [(n,w) for _,w,n,_ in R], "|", data)
    return page
