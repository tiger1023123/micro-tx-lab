# 首頁新聞：抓財經媒體公開的 RSS，只放標題、來源、時間和原文連結，不改寫內容。engine.py 每次執行都會重抓。
# 網站要能連到 news.cnyes.com、money.udn.com、www.moneydj.com；連不到的來源跳過，整組都沒有就沿用上一次。
import re, html, urllib.request, datetime as dt, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
TZ = ZoneInfo("Asia/Taipei"); C = "https://news.cnyes.com/rss/v1/news/category/"; U = "https://money.udn.com/rssfeed/news/1001/"; M = "https://www.moneydj.com/KMDJ/RssCenter.aspx?svc=NR&fno=1&arg="
FEEDS = {"tw":[("鉅亨網",C+"tw_stock"),("經濟日報",U+"5590?ch=money"),("MoneyDJ",M+"MB010000")],
         "us":[("鉅亨網",C+"wd_stock"),("經濟日報",U+"5588?ch=money"),("MoneyDJ",M+"MB020000")]}
NAME = {"tw":"台股","us":"美股與國際"}; N = 6
SKIP = re.compile("速報|預估目標價|頭獎|今彩|大樂透|威力彩|特報")          # 機器自動發的單一個股快訊、彩券，不是新聞
def feed(a):
    src, u = a
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent":"Mozilla/5.0"}), timeout=20) as r: root = ET.fromstring(r.read())
        out = []
        for i in root.iter("item"):
            t = re.sub(r"\s+", " ", html.unescape(i.findtext("title") or "")).strip(); l = (i.findtext("link") or "").strip().split("&utm_")[0]; d = parsedate_to_datetime(i.findtext("pubDate")).astimezone(TZ)
            if t and l.startswith("https://") and not SKIP.search(t): out.append([t, l, src, d.strftime("%Y-%m-%d %H:%M")])
        return sorted(out, key=lambda x: x[3], reverse=True)
    except Exception as e: print("⚠️ 新聞來源沒抓到：", src, type(e).__name__); return []
def pick(L):
    """各來源輪流拿最新的一則，三天內的才算，標題重複的只留一則，最後照時間排"""
    lim = (dt.datetime.now(TZ)-dt.timedelta(3)).strftime("%Y-%m-%d %H:%M"); out, seen = [], set()
    for k in range(max(map(len, L), default=0)):
        for q in L:
            if k < len(q) and q[k][3] >= lim and (key := re.sub(r"\W", "", q[k][0])[:14]) not in seen and len(out) < N: seen.add(key); out.append(q[k])
    return sorted(out, key=lambda x: x[3], reverse=True)
def run(old=None):
    A = [(k,f) for k,v in FEEDS.items() for f in v]
    with ThreadPoolExecutor(6) as e: R = list(e.map(feed, [f for _,f in A]))
    out = {}
    for k in FEEDS:
        out[k] = pick([[x for x in r if k == "us" or not re.match("《[日韓美歐陸港]股", x[0])] for (g,_),r in zip(A,R) if g == k])
        if not out[k]: out[k] = (old or {}).get(k, []); print("⚠️", NAME[k], "新聞這次沒抓到，沿用上一次的")
    return out
def block(n):
    """首頁的新聞區塊；完全沒有資料就不顯示"""
    e = lambda s: html.escape(s, quote=True)
    col = "".join(f'<div class="nws"><h3>{NAME[k]}</h3><ul>'+"".join(f'<li><a href="{e(l)}" target="_blank" rel="noopener noreferrer">{e(t)}</a><small>{e(s)}　{d[5:].replace("-","/")}</small></li>' for t,l,s,d in n[k])+"</ul></div>" for k in FEEDS if (n or {}).get(k))
    return f'<h2>今日新聞</h2><div class="news">{col}</div><p class="note">標題來自各家媒體，點了會開原文。只供參考，不會影響網站的判斷和策略。</p>' if col else ""
if __name__ == "__main__":
    for k,v in run().items(): print(NAME[k], *v, sep="\n  ")
