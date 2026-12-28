# 網頁內容。外觀在 style.css，互動在 app.js。新增策略不用改這個檔。
import json, html, news
import judge as J
from strategies import STRATEGIES
from day_strategies import DAY
from swing_strategies import SWING
CAP = 300000
TF = {"5":"5分K","15":"15分K","45":"45分K","60":"60分K","D":"日K"}
SET = json.load(open("settings.json"))   # 保證金設定，排程會更新
f0 = lambda v: f"{v:,.0f}"
day_ = lambda x: x.replace("-","/")
def money(v): return f'<b class="{"g" if v>0 else "r"}">{"賺" if v>0 else "賠"} {f0(abs(v))}</b>'
def signed(v): return '<b class="num">0</b>' if round(v)==0 else f'<b class="num {"g" if v>0 else "r"}">{"+" if v>0 else "−"}{f0(abs(v))}</b>'
def period(r): return f'{day_(r["start"])}～{day_(r["end"])}'

def grade(r):
    """評級標準不要改。日K 沒有三段期間資料，只分觀察中與淘汰。"""
    if r["net"] > 0 and "parts" in r and all(p["net"] > 0 for p in r["parts"]) and r["t"] >= 2: return "✅ 通過初步檢驗", "三段期間都賺，而且不太像只靠運氣。仍要先用模擬單驗證。"
    if r["net"] > 0: return "👀 觀察中", "總計有賺，但不是每段期間都賺，或運氣成分還很大，不建議直接用真錢。"
    return "❌ 淘汰", "扣掉成本後賠錢。"
def pill(r):
    g = grade(r)[0]; return f'<span class="pill {"ok" if g[0]=="✅" else "watch" if g[0]=="👀" else "out"}">{g.split(" ",1)[1]}</span>'

def by_year(log):
    y = {}
    for q in log: y[q[2].year] = y.get(q[2].year,0)+q[0]
    return y
def ex_best(r): y = by_year(r["log"]); return r["net"]-max(0, *y.values()) if y else 0
# 待研究：台指期扣掉最賺的一年後沒有賺，而且沒有任何市場達到可行，就自動收進來（規則、成績、程式碼都保留）。
# PIN 是首頁每天會用到的策略，永遠留在主清單。
PIN = {"S24","S25"}
def shelved(sid, r, stk): return sid not in PIN and ex_best(r) <= 0 and "ok" not in marks(sid, r, stk).values()
WHY3 = [("cost","輸在成本","方向猜對的時候賺得到錢，但交易太多次，賺的都付給手續費和滑價。研究方向：減少交易次數。"),
        ("year","只靠一年賺","總共有賺，但拿掉最賺的那一年就變成賠，多半是運氣或剛好遇到大行情。研究方向：找出那一年有什麼不同。"),
        ("idea","想法本身就賠","做多和做空合起來，還沒算成本就已經賠錢，微調參數沒有用。研究方向：只留會賺的那一邊，沒有的話先不要花時間。")]
def study(sid, r, tf):
    """收起來的原因，和以後可以研究的線索"""
    c = sum(q[6]*(50+q[4]*.0002) for q in r["log"]); gross = r["net"]+c; L = sum(q[0] for q in r["log"] if q[3] > 0); S = r["net"]-L; out = []
    kind = "year" if r["net"] > 0 else "cost" if gross > 0 else "idea"
    if kind == "cost": out.append(f"不算成本賺 {f0(gross)}，成本就要 {f0(c)}")
    if L > 0 and S < 0: out.append(f"做多賺 {f0(L)}、做空賠 {f0(-S)}，可以試只做多")
    if S > 0 and L < 0: out.append(f"做空賺 {f0(S)}、做多賠 {f0(-L)}，可以試只做空")
    b = (TFT.get(sid) or {}).get("best")
    if b and b != tf: out.append(f"換成 {TF.get(b,b+'分K')} 表現比較好，值得重測")
    return kind, "；".join(out) if out else "目前沒有看到有希望的改法"

def years(log):
    y = by_year(log); m = max(map(abs,y.values()), default=1) or 1
    return '<div class="yr">'+"".join(f'<span>{k}</span><i class="{"up" if v>0 else "dn"}" style="--w:{abs(v)/m*50:.1f}%"></i><span class="{"g" if v>0 else "r"}">{"+" if v>0 else "−"}{f0(abs(v))}</span>' for k,v in sorted(y.items()))+"</div>"

def line(v, cls="big", w=600, h=120):
    lo,hi = min(v+[CAP]), max(v+[CAP]); y = lambda x: h-4-(x-lo)/(hi-lo or 1)*(h-8); n = len(v)-1
    pts = " ".join(f"{i*w/n:.0f},{y(x):.0f}" for i,x in enumerate(v))
    return f'<svg class="ln {cls}" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true"><polygon points="0,{y(CAP):.0f} {pts} {w},{y(CAP):.0f}"/><line x1="0" x2="{w}" y1="{y(CAP):.0f}" y2="{y(CAP):.0f}"/><polyline points="{pts}"/></svg>'

def time_text(r):
    t = r["ddt"]; return f'{day_(t["hi"])} 高點 → {day_(t["lo"])} 低點', (f'{day_(t["back"])} 回到原本高點' if t["back"] else "到資料最後一天還沒回到原本高點")

def rules(s, tf):
    if tf == "D": q = [("做多進場","up",s[3]),("做空進場","dn",s[5]),("多單出場","",s[4]),("空單回補","",s[6])]
    else: q = [("做多進場","up",s[5]),("做空進場","dn",s[6]),("停損","",s[7]),("停利／出場","",s[8])]
    return '<div class="rules">'+"".join(f'<div class="{c}"><h4>{a}</h4><p>{b}</p></div>' for a,c,b in q)+"</div>"

MK = [("tw","台股"),("us","美股")]
WORD = {"ok":"可行","watch":"觀察中","out":"不可行",None:"沒測"}
VCLS = {"ok":"ok","watch":"watch","out":"out",None:"na"}
pct = lambda v, n=1: f'{"+" if v>0 else "−" if v<0 else ""}{abs(v)*100:.{n}f}%'
def fut_g(r): return {"✅":"ok","👀":"watch","❌":"out"}[grade(r)[0][0]]
def chip(nm, g): return f'<span class="vd {VCLS[g]}">{nm} {WORD[g]}</span>'
def marks(sid, r, stk): return {"fut":fut_g(r), **{k: stk[k]["sum"].get(sid,{}).get("g") for k,_ in MK}}
def market_rows(sid, s, r, tf, stk):
    """策略在三個市場的驗證結果"""
    out = f'<li><div>{chip("台指期",fut_g(r))}</div><p>{TF[tf]}，固定 1 口：{signed(r["net"])} 元，最大回撤 {r["ddp"]:.0%}。{grade(r)[1]}</p></li>'
    for k,n in MK:
        q = stk[k]["sum"].get(sid)
        if not q: out += f'<li><div>{chip(n,None)}</div><p>這個策略要看盤中時間，股票目前只用日K 測，所以沒有成績。</p></li>'; continue
        rows = "".join(f'<tr><td><b>{nm}</b><small>{x["code"]}</small></td><td>{pct(x["ann"])}</td><td>{pct(x["hold"]["ann"])}</td><td>{x["dd"]:.0%}</td></tr>' for (_,nm),x in zip(stk[k]["syms"],stk[k]["res"][sid]))
        out += f'<li><div>{chip(n,q["g"])}</div><p>{q["n"]} 檔有 {q["win"]} 檔賺錢，{q["beat"]} 檔贏過買進抱著。平均每年 <b>{pct(q["ann"])}</b>；買進抱著是 {pct(q["hann"])}。最大回撤平均 {q["dd"]:.0%}，抱著 {q["hdd"]:.0%}。</p><details class="plain"><summary>看其中 6 檔熱門股</summary><table class="cm"><thead><tr><th>股票</th><th>策略每年</th><th>抱著每年</th><th>策略最大回撤</th></tr></thead><tbody>{rows}</tbody></table></details></li>'
    return f'<ul class="mks">{out}</ul>'

def ticker(idx, live):
    """首頁跑馬燈。內容放兩份，才能無縫循環。有當下報價就用當下的，沒有就用收盤價"""
    idx = [(n,*((live.get(n) or [])[:4] or (v,c,p,d[5:].replace("-","/")+" 收盤"))) for _,n,v,c,p,d in idx]
    if live.get("台指期夜盤"): idx.insert(0, ("台指期夜盤",*live["台指期夜盤"][:4]))
    one = "".join(f'<li><span>{n}</span><b class="num">{v:,.2f}</b><em class="{"g" if c>0 else "r" if c<0 else ""}">{"▲" if c>0 else "▼" if c<0 else ""} {abs(c):,.2f}（{pct(p,2)}）</em><small>{d}</small></li>' for n,v,c,p,d in idx)
    return f'<div id="tick" role="region" aria-label="微台、台股和美股大盤報價"><div class="run"><ul>{one}</ul><ul aria-hidden="true">{one}</ul></div></div>'

def verdict_tw(U, B):
    """台股個股判斷：現況、準不準、什麼時候失效"""
    n = {k: sum(t(x[4]) for x in U if x[4] is not None) for k,t in (("2",lambda s:s>=2),("1",lambda s:s==1),("0",lambda s:s==0),("-1",lambda s:s<0))}; tot = sum(n.values()); w_ = lambda k: f"{n[k]/tot*100:.1f}%"; C = J.CAL["tw"]; low = B["c"] < B["m60"]; e = J.CAL["below"]
    warn = f'<p class="callout"><b>大盤在季線之下，選股先保守。</b><br>過去這種時候，「偏多」的優勢不穩定。2022 年以來，這時買偏多的股票，20 天後平均小賠 {abs(e[2]):.1%}。加權指數 {f0(B["c"])}，季線 {f0(B["m60"])}。</p>' if low else f'<p class="callout"><b>大盤在季線之上，個股判斷比較有用。</b><br>加權指數 {f0(B["c"])}，季線 {f0(B["m60"])}。</p>'
    row = "".join(f'<tr><td><b>{t}</b></td><td><b class="{"g" if C[k][0]>0 else "r"}">{pct(C[k][0])}</b></td><td>{C[k][1]:.0%}</td><td>{C[k][2]} 年</td></tr>' for k,t in (("2","偏多"),("1","略偏多"),("0","中性"),("-1","偏弱")))
    how = f'''<details class="in"><summary>這個判斷有多準？</summary><p>規則用 2014～2021 年的台股全市場挑出來，再用 2022～2026 年沒看過的資料驗收。隔天開盤買、放 20 個交易日的結果：</p><table class="cm"><thead><tr><th>判斷</th><th>平均比全部股票多賺</th><th>贏過一半的股票</th><th>5 年裡贏幾年</th></tr></thead><tbody>{row}</tbody></table><p>贏 56% 代表還是有 44% 會輸，所以要分散，不能只押一檔。買賣一次的成本約 0.6%，會吃掉一部分。</p></details>
<details class="in"><summary>怎麼判斷的</summary><p>加 1 分：</p><ul><li>離一年最高價 5% 以內</li><li>投信 5 天買超，占成交量 2% 以上</li><li>最近 5 天內，放量 2 倍創一年新高</li></ul><p>扣 1 分：</p><ul><li>離一年最高價 30% 以上</li><li>月線、季線都跌破</li><li>離最高價 20% 以上，而且外資賣、投信也沒買</li></ul><p>2 分以上偏多，1 分略偏多，0 分中性，負分偏弱。</p><p class="note">外資單獨買賣超測出來沒有用：大買和大賣之後，股價差不多，所以只在弱勢股才算。投信買超在 2022 年後效果也變小了。ETF、每天成交不到 3,000 萬的股票不評。</p></details>'''
    lead = f'{tot:,} 檔成交夠大的股票裡，<b class="g">{n["2"]:,} 檔偏多</b>，{n["1"]:,} 檔略偏多，{n["0"]:,} 檔中性，<b class="r">{n["-1"]:,} 檔偏弱</b>。'
    bar = f'<div class="breadth" role="img" aria-label="偏多和略偏多 {n["2"]+n["1"]} 檔、中性 {n["0"]} 檔、偏弱 {n["-1"]} 檔"><i class="up" style="width:{(n["2"]+n["1"])/tot*100:.1f}%"></i><i class="mid" style="width:{w_("0")}"></i><i class="dn" style="width:{w_("-1")}"></i></div>'
    return lead, bar+warn, how, (("","全部"),("1","偏多"),("-1","偏弱"))
def verdict_us(U):
    n = {k: sum(x[4]==k for x in U) for k in (1,0,-1)}; tot = sum(n.values()); new = [x[1] for x in U if x[4] is None]
    lead = f'{tot:,} 檔裡，<b class="g">{n[1]:,} 檔趨勢向上</b>，{n[0]:,} 檔盤整，<b class="r">{n[-1]:,} 檔趨勢向下</b>。{"、".join(new)+" 剛上市，資料還不夠判斷。" if new else ""}'
    bar = "".join(f'<i class="{c}" style="width:{n[k]/tot*100:.1f}%"></i>' for k,c in ((1,"up"),(0,"mid"),(-1,"dn")))
    how = '<details class="in"><summary>為什麼美股不說偏多、偏空？</summary><p>台股有用的理由，搬到美股都沒用。我們用 2014～2021 年的 576 檔測了 20 種，包括接近新高、放量突破、跌破均線、強勢股、大漲大跌之後，沒有一種能穩定贏過其他股票。</p><p>所以這裡只寫趨勢現況。向上是在月線、季線之上，向下是都在之下。美股也沒有每天公布的三大法人買賣超。</p></details>'
    return lead, f'<div class="breadth" role="img" aria-label="向上 {n[1]} 檔、盤整 {n[0]} 檔、向下 {n[-1]} 檔">{bar}</div>', how, (("","全部"),("1","向上"),("-1","向下"))

def stock_page(pid, k, n, stk, names, uni, B):
    m = stk[k]; U = uni[k]; day = max(x[16] for x in U); lead, top, how, segs = verdict_tw(U,B) if k=="tw" else verdict_us(U)
    seg = "".join(f'<button data-v="{a}">{b}</button>' for a,b in segs)
    S = {i:q for i,q in m["sum"].items() if i in names}; order = sorted(S, key=lambda i:({"ok":0,"watch":1,"out":2}[S[i]["g"]], -S[i]["ann"]/max(S[i]["dd"],.01))); ok = sum(q["g"]=="ok" for q in S.values()); any_ = next(iter(S.values()))
    row = "".join(f'<tr><td><button class="lk" data-open="{i}">{names[i]}</button></td><td><span class="vd {VCLS[S[i]["g"]]}">{WORD[S[i]["g"]]}</span></td><td>{pct(S[i]["ann"])}</td><td>{S[i]["dd"]:.0%}</td><td>{S[i]["beat"]/S[i]["n"]:.0%}</td></tr>' for i in order)
    head = f'{len(S)} 個策略，各用 {any_["n"]:,} 檔股票測過，<b>{"沒有一個達到「可行」" if not ok else str(ok)+" 個達到「可行」"}</b>。{sum(q["g"]=="out" for q in S.values())} 個不可行。這些股票買進抱著，平均每年 {pct(any_["hann"])}，最大回撤平均 {any_["hdd"]:.0%}。'
    costs = "手續費 0.1425%、賣出證交稅 0.3%（ETF 0.1%）、滑價 0.05%。股價已還原除權息。" if k=="tw" else "每邊手續費 0.1%、滑價 0.02%。股價已調整分割，但沒有加回配息，所以抱著的報酬會再高一點。沒有計入匯率。"
    return f'''<section id="p{pid}" class="wrap" hidden><p class="when">收盤到 {day_(day)}</p><h1>{n}</h1><p class="lead">{lead}</p>{top}
<h2>我的關注</h2><div class="stks" data-watch="{k}"><p>載入中…</p></div>
<h2>找股票</h2><div class="find" data-find="{k}"><input type="search" placeholder="輸入代號或名稱，例如 {"2330 或 台積電" if k=="tw" else "NVDA 或 輝達"}" aria-label="搜尋{n}"><div class="rowx"><div class="seg">{seg}</div><select aria-label="排序"><option value="v">成交最多</option><option value="u">漲最多</option><option value="d">跌最多</option></select></div></div><p class="note" data-cnt="{k}" role="status"></p><div class="stks" data-list="{k}"></div>{how}
<h2>哪些策略在{n}有用？</h2><p>{head}</p><table class="cm tft wide"><thead><tr><th>策略</th><th>結果</th><th>平均每年</th><th>最大回撤</th><th>贏過抱著的股票</th></tr></thead><tbody>{row}</tbody></table>
<details class="in"><summary>怎樣才算可行</summary><p>測之前就先訂好，三項都要過：</p><ol><li>每 6 檔至少 5 檔賺錢。</li><li>2010～2015、2016～2020、2021～現在，三段平均都賺。</li><li>至少一半的股票，「每年報酬 ÷ 最大回撤」贏過買進抱著。</li></ol><p>平均有賺，而且每 6 檔至少 4 檔賺，是「觀察中」。其他是「不可行」。</p></details>
<details class="in"><summary>怎麼測的</summary><p>用日K，從 {"2010" if k=="tw" else "2014"} 年（或上市日）到 {day_(m["end"])}。只做多，不放空。收盤出現訊號，隔天開盤成交。每次用全部資金，賺賠滾入下一筆。{costs}</p><p>{"台股全部股票的還原股價只有一年多，不夠判斷策略好壞，所以先用 6 檔有 2010 年起資料的熱門股測：0050、0056、台積電、鴻海、聯發科、廣達。這些股票過去漲很多，有賺不稀奇，要贏過抱著才有意義。" if k=="tw" else f"用標普 500 和熱門股，上市滿 3 年的都測。{len(stk['wide']['_bad'])} 檔曾經單日漲超過 80% 或跌超過 60%，分不出是不是資料錯，先剔除。已經下市的公司不在裡面，所以成績會比實際好看一點。"}</p></details></section>'''

def now_(r, tf):
    """最近一次更新時手上的部位（當沖不留倉，所以沒有）"""
    g = r.get("sig")
    if not g: return ""
    opens = {1:"做多",-1:"放空"}
    nxt = "下一根開盤出場"+(f"，並反手{opens[g['next']]}" if g["next"] else "") if g["leave"] else f"下一根開盤{opens[g['next']]}" if not g["pos"] and g["next"] else "繼續持有" if g["pos"] else "等待訊號"
    a = f'{"多單" if g["pos"]>0 else "空單"}，{day_(g["since"][5:10])} 以 {f0(g["ent"])} 進場'+(f'，停損 {f0(g["stop"])}' if g["stop"] else "") if g["pos"] else "空手"
    return f'<p class="note">目前部位（算到 {day_(g["asof"])}）：<b>{a}</b>。下一步：{nxt}。</p>'

TFT = json.load(open("tf_table.json"))   # 不同K線的成績，tf_test.py 產生
def tf_block(sid, tf):
    x = TFT.get(sid)
    if not x: return ""
    T = x["tf"]; b = x["best"]
    head = f'表現比較好的是 <b>{TF.get(b,b+"分K")}</b>。' if b else "六種K線都賠錢。" if all(v["net"]<=0 for v in T.values()) and "D" in T else "每種K線都賠錢。" if all(v["net"]<=0 for v in T.values()) else "沒有哪一種K線表現穩定，有賺的也是靠單一年份或交易太少。"
    row = "".join(f'<tr class="{"sel" if k==b else ""}"><td><b>{TF.get(k,k+"分K")}</b>{"<small>原本設計</small>" if k==str(tf) else ""}</td><td>{signed(v["net"]) if v["n"] else "沒有交易"}</td><td>{v["pf"]:.2f}</td><td>{f0(v["dd"])}</td><td>{v["n"]:,}</td></tr>' for k,v in T.items())
    return f'<h3>哪種K線比較好？</h3><p>{head}</p><table class="cm tft"><thead><tr><th>K線</th><th>賺賠</th><th>獲利因子</th><th>最大回撤</th><th>次數</th></tr></thead><tbody>{row}</tbody></table><p class="note">全部從 2020/3 算到 {day_(x["end"])}。看的是扣掉最賺的一年後還賺，而且和最大回撤比起來賺最多的。換K線等於換一個策略，不保證以後也是它最好。</p>'

def card(s, r, tf, rank, new, stk, clue=None):
    sid, nm = s[0], s[1]; g = grade(r); swing = tf in ("45","60"); a,b = time_text(r)
    when = "K棒收盤判斷，隔天開盤成交。沒有另設停損，依出場條件離場。" if tf=="D" else f"訊號在 {tf}分K 收盤判斷，{'下一根 '+tf+'分K 開盤' if swing else '下一分鐘開盤'}成交。"
    seg = [(p["name"],p["net"]) for p in r["parts"]] if "parts" in r else [("2006–2018",r["a"]),("2019 起",r["b"])]
    extra = [("平均賺／賠", f'{f0(r["aw"])}／{f0(r["al"])}')]
    if swing: extra += [("做多合計", signed(r["long"])), ("做空合計", signed(r["short"]))]
    src = "" if tf=="D" else f'<p class="note">規則來源：'+(f'<a href="{s[9]}">參考範本</a>（依你的成本與規格改寫）' if s[9].startswith("http") else s[9])+"</p>"
    why = "" if tf=="D" else f'<h3>為什麼可能有效</h3><p>{s[4]}</p>'
    return f'''<details class="card" id="c-{sid}" data-tf="{tf}" data-rank="{rank}" data-no="{sid[1:]}" data-net="{r["net"]}" data-ex="{ex_best(r):.0f}" data-pf="{r["pf"]}" data-dd="{r["dd"]}"><summary>
<span class="who"><b>{nm}</b><small>{TF[tf]}{"，最新測試" if new else ""}</small></span>{line(r["curve"],"mini",120,40)}
<span class="pl">{signed(r["net"])}<small>台指期</small></span><span class="vds">{f"<small>線索：{clue}</small>" if clue else "".join(chip(n,marks(sid,r,stk)[k]) for k,n in [("fut","台指期"),*MK])}</span></summary>
<div class="body"><h3>在哪些市場可行？</h3>{market_rows(sid,s,r,tf,stk)}<h3>怎麼進出場</h3>{rules(s,tf)}<p class="note">{when}</p>{now_(r,tf)}<p><button class="pri" data-code="{sid}">複製程式碼</button></p>
<h3>台指期成績</h3><div class="stats"><div><span>交易次數</span><b>{r["n"]:,}</b></div><div><span>勝率</span><b>{r["win"]:.1%}</b></div><div><span>獲利因子</span><b>{r["pf"]:.2f}</b></div><div><span>最大回撤</span><b>{f0(r["dd"])}</b></div><div><span>扣掉最賺的一年</span>{signed(ex_best(r))}</div></div>
<p class="note">回測期間：{period(r)}。最大回撤時段：{a}，{b}。</p>
<h3>每年賺賠（元）</h3>{years(r["log"])}
{tf_block(sid,tf)}
<div class="more"><details class="in" data-lazy="chart" data-id="{sid}"><summary>進出場圖解</summary><div class="lz"></div></details><details class="in" data-lazy="trades" data-id="{sid}"><summary>逐筆交易紀錄</summary><div class="lz"></div></details><details class="in"><summary>更多說明和數字</summary>{why}<div class="stats">{"".join(f"<div><span>{x}</span><b>{y}</b></div>" for x,y in extra)}{"".join(f"<div><span>{x}</span>{signed(y)}</div>" for x,y in seg)}</div><h3>資金走勢</h3>{line(r["curve"])}<p class="note">虛線是本金 30 萬。最低 {f0(min(r["curve"]))}，最高 {f0(max(r["curve"]))}。</p>{src}</details></div></div></details>'''

def hero_candles(d, n=56):
    q = d.tail(n); z = (q.px-q.o).to_numpy(); q = q[["o","h","l","c"]].add(z, axis=0).to_numpy(); lo,hi = q[:,2].min(), q[:,1].max()
    W,H = 1200,300; cw = W/n; y = lambda v: 12+(hi-v)/(hi-lo)*(H-24); out = ""
    for i,(o,h,l,c) in enumerate(q):
        x = (i+.5)*cw; out += f'<g class="{"u" if c>=o else "d"}"><path d="M{x:.1f} {y(h):.1f}V{y(l):.1f}"/><rect x="{x-cw*.36:.1f}" y="{y(max(o,c)):.1f}" width="{cw*.72:.1f}" height="{max(2,abs(y(o)-y(c))):.1f}" rx="2"/></g>'
    return f'<svg class="candles" viewBox="0 0 {W} {H}" preserveAspectRatio="xMaxYMid slice" role="img" aria-label="最近 {n} 個交易日的台指期日K">{out}</svg>'

def build(res, dres, dd, today, stk, uni, B):
    al = [(s,res[s[0]]["D"],"D") for s in STRATEGIES]+[(s,dres[s[0]],str(s[2])) for s in DAY+SWING]
    al.sort(key=lambda x:-ex_best(x[1])/(x[1]["dd"] or 1) if x[1]["net"]>0 else 9e9-x[1]["net"])
    old = [(x,*study(x[0][0],x[1],x[2])) for x in al if shelved(x[0][0],x[1],stk)]; al = [x for x in al if not shelved(x[0][0],x[1],stk)]; n = len(al)
    pts = lambda x: sum({"ok":2,"watch":1}.get(g,0) for g in marks(x[0][0],x[1],stk).values())
    al.sort(key=lambda x:-pts(x)); names = {x[0][0]: x[0][1] for x in al}
    newest = max(int(x[0][0][1:]) for x in al+[o[0] for o in old])
    cards = "".join(card(s,r,tf,i,int(s[0][1:])==newest,stk) for i,(s,r,tf) in enumerate(al))
    shelf = "".join(f'<h2>{t}（{len(g)} 個）</h2><p>{d}</p><div class="shelf">'+"".join(card(s,r,tf,99,int(s[0][1:])==newest,stk,c) for (s,r,tf),_,c in g)+"</div>" for k,t,d in WHY3 if (g := [o for o in old if o[1]==k]))
    nav = "".join(f'<button data-k="{k}">{v}</button>' for k,v in [("W","台指期"),("T","台股"),("U","美股"),("S","策略"),("H","說明")])
    sub = "".join(f'<button data-t="{k}" data-g="{g}">{v}</button>' for g,k,v in [("W","W","今日"),("W","F","口數"),("W","M","組合"),("W","C","比較"),("S","S","策略清單"),("S","P","程式碼"),("S","R","待研究")])
    tfs = "".join(f'<option value="{k}">{v}</option>' for k,v in [("A","全部週期"),*TF.items()])
    opts = "".join(f'<option value="{s[0]}">{s[1]}（{TF[tf]}）</option>' for s,r,tf in sorted(al,key=lambda x:(list(TF).index(x[2]),x[0][1])))
    terms = [("三大法人","外資、投信、自營商。買超是買的比賣的多，賣超相反。"),("投信","國內的基金公司。"),("月線／季線","最近 20 天／60 天收盤價的平均。"),("量比","今天成交量 ÷ 最近 20 天平均成交量。"),("未平倉","還沒出場的期貨口數。"),("微台","跟著台股加權指數漲跌的小型期貨，每 1 點 10 元。"),("K棒","一段時間的開盤、最高、最低、收盤價。5分K就是每 5 分鐘一根。"),("回測","用過去行情假裝照規則買賣。不代表未來。"),("當沖","當天買賣、收盤前結清。"),("平均波動","最近 14 或 20 天，一天高低點大約差幾點。停損停利用它的倍數，行情大小改變時會跟著調整。"),("停損／停利","賠到或賺到設定的價位就自動出場。"),("跳空","今天開盤價和昨天收盤價之間的落差。"),("ATR","最近 20 根K棒平均每根的波動點數。2 倍 ATR 停損，就是賠到平均波動的 2 倍時出場。"),("EMA","比較重視最近價格的均線。"),("肯特納通道","均線上下加減 ATR 的範圍。布林通道縮進去，代表波動很小。"),("CHoCH","SMC 用語：原本的漲跌結構被打破，可能要轉向。"),("移動停損","獲利增加時，停損價跟著往有利方向移動。"),("VWAP","當天到目前為止，以成交量加權的平均成交價。"),("假突破","價格衝過重要高低點後又縮回來。"),("勝率","賺錢的次數占比。勝率高但每次賺少賠多，總計仍會賠。"),("做多／做空","看漲先買；看跌先賣。"),("獲利因子","賺錢交易總額 ÷ 賠錢交易總額，大於 1 才有賺。"),("最大回撤","資金從高點往下掉最多的一次。"),("回測期間","用哪一天到哪一天的歷史行情來測試。"),("最大回撤時段","資金掉最多的那一次，是從哪天的高點跌到哪天的低點。"),("原始保證金","買賣 1 口要先押的錢，出場後退回。"),("維持保證金","帳戶每口低於這個金額，就會被要求補錢，不補可能被強制平倉。"),("方向濾網","用另一個策略判斷大方向，方向不同就不進場。"),("滑價","實際成交價比預期差的部分。"),("均線","最近幾根收盤價的平均。"),("布林通道","均線上下加減波動幅度的區間。"),("RSI(2)","短期漲跌強弱，0～100。"),("SuperTrend","依波動幅度畫出的多空分界線。"),("MACD 柱狀體","兩條均線差距的變化，大於 0 代表動能偏多。"),("過度最佳化","策略只是剛好符合過去，未來失效。")]
    page = f'''<!doctype html><html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"><title>微台策略實驗室</title>
<meta name="claude:search" content="台指期、台股、美股的策略驗證網站。三個市場各有一頁，列出目前的趨勢、三大法人、成交量，台股個股附上判斷和過去準確度；策略獨立一區，每個策略標出在三個市場可不可行，附進出場條件、成績和 TradingView、Python 程式碼。天空藍主視覺，配上真實K線。">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700;900&family=Outfit:wght@500;600;700&display=swap"><link rel="stylesheet" href="style.css"></head><body>
<header class="top"><button class="logo" data-go="W" aria-label="回到首頁"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M8 4v24M16 8v20M24 3v22"/><rect x="5" y="9" width="6" height="12" rx="1.5"/><rect class="o" x="13" y="14" width="6" height="9" rx="1.5"/><rect x="21" y="6" width="6" height="13" rx="1.5"/></svg>微台策略實驗室</button><nav aria-label="選擇頁面">{nav}</nav></header><main>
{ticker(stk["idx"], stk.get("live") or {})}
<div id="sub" hidden><div class="wrap">{sub}</div></div>
{today.replace("@@現價@@", f'{(stk.get("live") or {}).get("微台近月",[dd.c.iloc[-1]])[0]:.0f}').replace("@@報價@@", stk.get("live_msg") or "").replace("@@K線@@", hero_candles(dd)).replace("@@新聞@@", news.block(stk.get("news")))}
{stock_page("T","tw","台股",stk,names,uni,B)}{stock_page("U","us","美股",stk,names,uni,B)}
<section id="pS" class="wrap" hidden><h1>策略</h1><p class="lead">同一個策略，在台指期、台股、美股都測一次，看它到底可不可行。</p><div class="seg" id="view"><button data-v="T">跨市場前 5 名</button><button data-v="A">全部 {n} 個</button></div><p class="note" id="count"></p><div class="filter" id="filter" hidden><select id="tf" aria-label="週期">{tfs}</select><select id="sort" aria-label="排序"><option value="rank">最值得研究</option><option value="net">賺最多</option><option value="dd">最大回撤最小</option><option value="no">最新測試</option></select></div><div id="list">{cards}</div><p class="note">另外 {len(old)} 個目前不能用的策略，收在 <button class="lk" data-go="R">待研究</button>。</p></section>
<section id="pR" class="wrap" hidden><h1>待研究</h1><p class="lead">{len(old)} 個目前不能用的策略。沒有刪掉，規則、成績、程式碼都在，有空再拿出來研究。</p><p class="note">收進來的標準：在台指期扣掉最賺的一年後沒有賺，而且在台股、美股也沒有達到可行。每次更新會自動重新檢查，變好就會回到策略清單。</p>{shelf}</section>
<section id="pP" class="wrap" hidden><h1>程式碼</h1><p class="lead">選策略，按複製，貼上就能用。</p><div class="pick"><select id="cs" aria-label="策略">{opts}</select><div class="seg" id="lang"><button data-l="tv">TradingView</button><button data-l="py">Python</button></div><div class="seg" id="mk"><button data-m="">台指期</button><button data-m="tw">台股</button><button data-m="us">美股</button></div></div><div id="codebox" aria-live="polite"><p>載入中…</p></div></section>
<section id="pF" class="wrap tool" hidden data-margin="{SET["margin"]}" data-maint="{SET["maint"]}"><h1>口數</h1><p class="lead">30 萬可以做幾口？拉一下就知道。</p><div class="panel"><div class="sl"><label for="lots">口數<b id="lotsv">1 口</b></label><input type="range" id="lots" min="1" max="10" step="1" value="1"></div><details class="plain"><summary>改手續費、滑價、保證金</summary><div class="sl"><label for="fee">手續費（每邊）<b id="feev">30 元</b></label><input type="range" id="fee" min="0" max="60" step="1" value="30"><label for="slip">滑價（每邊）<b id="slipv">2 點</b></label><input type="range" id="slip" min="0" max="6" step="0.5" value="2"><label for="margin">每口保證金（元）</label><input type="number" id="margin" inputmode="numeric" min="1000" step="50" value="{SET["margin"]}"></div><button id="reset">回到原本設定</button></details></div><p id="need" class="callout"></p><div id="cost"><p>載入中…</p></div><details class="in"><summary>這些數字怎麼來的</summary><p>建議最多幾口：本金 30 萬 ÷（每口保證金＋每口最大回撤）。意思是假設一開始就遇到歷史上最慘的回撤，保證金還夠。未來的回撤可能更大。</p><p>期交所公告：原始保證金 {f0(SET["margin"])} 元、維持保證金 {f0(SET["maint"])} 元，{SET["effective"]} 生效，{SET["checked"]} 查核（<a href="{html.escape(SET["source"])}">來源</a>）。保證金是押金，出場後會退回。</p><p>期交稅維持 0.002%，換月也算買賣成本。日K 從 2006 年起回測，其他從 2020 年 3 月起。</p></details></section>
<section id="pM" class="wrap tool" hidden><h1>組合</h1><p class="lead">選兩個策略，看合在一起做會不會更好。</p><div class="panel sl pair"><label for="ma">策略一</label><select id="ma"></select><label for="mb">策略二</label><select id="mb"></select></div><div id="mix"><p>載入中…</p></div><details class="in"><summary>不知道選哪兩個？看推薦組合</summary><div id="best"><p>計算中…</p></div></details><p class="note">最大回撤用每天日盤收盤價估算，有把持有中的帳面虧損算進去。盤中瞬間的虧損可能更大。</p></section>
<section id="pC" class="wrap tool" hidden><h1>比較</h1><p class="lead">選 2～3 個策略，並排看誰比較好。</p><div id="chips"></div><div id="cmp"><p>載入中…</p></div></section>
<section id="pH" class="wrap" hidden><h1>說明</h1><ol class="steps"><li><b>先選市場</b><span>台指期、台股、美股各自一頁，看趨勢、三大法人和成交量。</span></li><li><b>到「策略」看能不能用</b><span>每個策略都標出在三個市場是可行、觀察中，還是不可行。不能用的收在「待研究」。</span></li><li><b>複製程式碼</b><span>策略頁裡面的「程式碼」，貼到 TradingView 看進出場箭頭。</span></li><li><b>台指期再算口數</b><span>確認 30 萬的保證金夠不夠。</span></li></ol>
<p>綠色是漲、是賺；紅色是跌、是賠。這裡不會下單，也沒有連到券商。每天 15:00 和 20:00 各嘗試新增 1 個策略。</p>
<details class="in" open><summary>網站什麼時候自動更新</summary><table class="cm"><thead><tr><th>時間</th><th>會有的新資料</th></tr></thead><tbody><tr><td>08:10（週二～六）</td><td>台指期夜盤收盤、美股收盤</td></tr><tr><td>09:50（週二～六）</td><td>夜盤逐分鐘資料，策略訊號算到清晨 05:00</td></tr><tr><td>15:00（每天）</td><td>台指期日盤、台股收盤，新增 1 個策略</td></tr><tr><td>20:00（每天）</td><td>三大法人，新增 1 個策略</td></tr></tbody></table><p class="note">時間都排在資料公布之後，每次要跑幾分鐘。資料偶爾會晚到，那就會在下一次補上。假日沒有開盤，行情不會變。首頁的新聞每次更新都會重抓。</p></details>
<details class="in"><summary>按「更新」會發生什麼事</summary><p>會重抓最新行情，重算三個市場的判斷和全部策略，大約 2～4 分鐘，會用到你的 Claude 用量。跑馬燈和個股的報價，是按下更新後抓的那一刻，旁邊會寫時間；抓完就固定，不會自己跳動，要看新的就再按一次。少數報價會晚 15～20 分鐘。趨勢、判斷和策略一律用收盤價算，盤中不會變。</p></details>
<details class="in"><summary>策略怎麼排名、怎麼評級</summary><p>可行 2 分、觀察中 1 分、不可行 0 分，三個市場加起來排名。同分時，看台指期扣掉最賺的一年後，承受同樣的回撤能賺多少。</p><p>台指期的可行：總共有賺、三段時間都賺，而且不太像靠運氣。日K 策略沒有分三段計算，最高是觀察中。台股和美股的標準，寫在各自的頁面。</p><p>測得越多，排前面的越可能只是運氣好。</p></details>
<details class="in"><summary>看不懂的詞</summary><dl class="terms">{"".join(f"<div><dt>{a}</dt><dd>{b}</dd></div>" for a,b in terms)}</dl></details>
<details class="in"><summary>回測限制</summary><ul class="lim"><li>本金 30 萬、固定 1 口。手續費每邊 30 元、期交稅 0.002%、滑價每邊 2 點。</li><li>45分、60分波段的換月價差已調整，換月成本也有計入。</li><li>用小台價格代替微台。行情來自第三方整理的券商與期交所資料。</li><li>短線策略用 1 分K 檢查停損停利；同一分鐘都碰到時算停損。結算日 13:30 平倉。</li><li>對照：2020 年 3 月起抱 1 口多單不動，約賺 {f0(dres["_hold"]["net"])} 元，最大回撤 {dres["_hold"]["ddp"]:.0%}。</li></ul></details>
</section></main>
<footer><div class="wrap"><p>歷史回測，不代表未來獲利，也不是投資建議。</p></div></footer>
<script src="app.js"></script></body></html>'''
    # 外觀和互動直接寫進網頁，手機才不會拿舊的 style.css、app.js 配新網頁。要改外觀還是改 style.css，再跑 engine.py
    page = page.replace('<link rel="stylesheet" href="style.css">', "<style>"+open("style.css").read()+"</style>").replace('<script src="app.js"></script>', "<script>"+open("app.js").read()+"</script>")
    open("index.html","w").write(page)
