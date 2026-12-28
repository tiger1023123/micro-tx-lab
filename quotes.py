# 當下報價：跑馬燈和全部個股。engine.py 每次最後才抓，只給人看，不拿來算趨勢、判斷和回測（那些一律用收盤價）。
# 來源：微台＝期交所，加權、櫃買和成交最多的台股＝證交所，美股和其餘台股＝Yahoo（部分會晚約 15～20 分鐘，所以每個報價都標時間）。
# 網站要能連到 mis.taifex.com.tw、mis.twse.com.tw、query1.finance.yahoo.com；抓不到的就維持收盤價。
import json, gzip, time, urllib.request, urllib.parse, datetime as dt
from zoneinfo import ZoneInfo
from concurrent.futures import ThreadPoolExecutor
import stock_data as SD
TZ, NY = ZoneInfo("Asia/Taipei"), ZoneInfo("America/New_York"); now = lambda: dt.datetime.now(TZ)
US = [("標普500","^GSPC"),("那斯達克","^IXIC"),("道瓊","^DJI"),("費城半導體","^SOX"),("VIX 恐慌指數","^VIX")]
def get(u, body=None):
    h = {"User-Agent":"Mozilla/5.0"}
    if body: h["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(u, data=json.dumps(body).encode() if body else None, headers=h), timeout=20) as r: return json.loads(r.read())
def tag(t, live, tz=TZ, end="收盤"): return f"{t.astimezone(TZ):%m/%d %H:%M}" if live else f"{t.astimezone(tz):%m/%d} {end}"
num = lambda s: float(s) if s not in (None,"","-") else 0.0

def fut(cid, sess=(0,1)):
    """期交所：cid 是 TMF（微台）或 TXF（台指期大台），sess 0＝日盤、1＝夜盤，取最新的一筆。只看近月（成交量最大的月份）。漲跌是和期交所的參考價（前一個結算價）比"""
    best = None
    for night in sess:
        try: L = get("https://mis.taifex.com.tw/futures/api/getQuoteList", dict(MarketType=str(night),SymbolType="F",KindID="1",CID=cid,ExpireMonth="",RowSize="全部",PageNo="",SortColumn="",AscDesc="A"))["RtData"]["QuoteList"]
        except Exception: continue
        L = [q for q in L if q["SymbolID"][-2:] == ("-M" if night else "-F") and num(q["CLastPrice"]) and num(q["CRefPrice"]) and q["CTime"]]
        if not L: continue
        q = max(L, key=lambda q: num(q["CTotalVolume"])); t = dt.datetime.strptime(q["CDate"]+q["CTime"].zfill(6), "%Y%m%d%H%M%S").replace(tzinfo=TZ)
        if night and t.hour < 12: t += dt.timedelta(1)                    # 夜盤過了半夜，日期還是寫開盤那天
        if best is None or t > best[0]: best = (t, num(q["CLastPrice"]), num(q["CRefPrice"]), night)
    if not best: raise ValueError("期交所沒有報價")
    t, p, r, night = best; return t, p, r, tag(t, now()-t < dt.timedelta(minutes=20), end="夜盤收盤" if night else "收盤")

def twse(codes):
    """證交所：一次最多 50 檔，間隔 1.8 秒才不會被擋；偶爾會失敗，再試一次。codes 例如 tse_2330.tw"""
    out = {}; B = [codes[i:i+50] for i in range(0,len(codes),50)]; miss = 0
    for b in B:
        for k in range(3):
            try: R = get("https://mis.twse.com.tw/stock/api/getStockInfo.jsp?json=1&delay=0&ex_ch="+"%7C".join(b)).get("msgArray") or []; break
            except Exception: R = None; time.sleep(1.8)
        if R is None: miss += 1; R = []
        for q in R:
            p, y = num(q.get("z")) or num(q.get("pz")), num(q.get("y"))
            if not (p and y and q.get("d") and q.get("t")): continue
            t = dt.datetime.strptime(q["d"]+q["t"], "%Y%m%d%H:%M:%S").replace(tzinfo=TZ); n = now(); out[q["c"]] = (t, p, y, tag(t, t.date()==n.date() and "09:00" <= f"{n:%H:%M}" < "13:31"))
        time.sleep(1.8)
    if miss: print(f"⚠️ 證交所報價有 {miss}／{len(B)} 批沒抓到，改用其他來源")
    return out

def yahoo(syms, tz):
    """Yahoo：一次最多 20 檔"""
    B = [syms[i:i+20] for i in range(0,len(syms),20)]
    def one(b):
        for k in range(3):
            try: return get("https://query1.finance.yahoo.com/v7/finance/spark?range=1d&interval=1d&symbols="+urllib.parse.quote(",".join(b)))["spark"]["result"]
            except Exception: time.sleep(1+k)
        return None
    with ThreadPoolExecutor(6) as e: R = list(e.map(one, B))
    if None in R: print(f"⚠️ Yahoo 報價有 {R.count(None)}／{len(B)} 批沒抓到")
    out = {}; n = time.time()
    for x in (z for r in R if r for z in r):
        try:
            m = x["response"][0]["meta"]; p, y, t = m["regularMarketPrice"], m["chartPreviousClose"], m["regularMarketTime"]; g = m["currentTradingPeriod"]["regular"]
            if p and y: d = dt.datetime.fromtimestamp(t, TZ); out[x["symbol"]] = (d, float(p), float(y), tag(d, g["start"] <= n < g["end"] and t >= g["start"], tz))
        except (KeyError, IndexError, TypeError): pass
    return out

ALL = ["台指期夜盤","微台近月","加權指數","櫃買指數",*[n for n,_ in US]]
def keep(live, old, idx):
    """這次沒抓到的，沿用上一次的報價（除非收盤資料已經比它新）。回傳 (合併後, 首頁要顯示的說明)"""
    miss = [n for n in ALL if n not in live]; day = {x[1]: x[5] for x in idx}; out = dict(live)
    for n in miss:
        o = (old or {}).get(n)
        if o and len(o) > 4 and o[4][:10] > day.get(n, "0") and now()-dt.datetime.fromisoformat(o[4]) < dt.timedelta(4): out[n] = o
    if len(miss) == len(ALL): return out, "這次沒抓到當下報價，跑馬燈是上一次的報價或收盤價"
    return out, f"報價抓到 {now():%m/%d %H:%M}"+(f"，這幾項沒抓到：{'、'.join(miss)}" if miss else "")
def keep_q(uni, old):
    """個股：這次沒抓到的沿用上一次的報價，除非收盤資料已經追上那一天。時間文字開頭是 MM/DD，用離今天最近的那一年判斷"""
    if not old: return
    q = uni["q"]; I = {l:i for i,l in enumerate(q["L"])}; n = now().replace(tzinfo=None)
    def day(l): return max((d for y in (n.year,n.year-1) if (d := dt.datetime.strptime(f"{y}/{l[:5]}", "%Y/%m/%d")) <= n), default=n)
    D = [day(l) for l in old["L"]]
    for mk in ("tw","us"):
        for r in uni[mk]:
            z = old[mk].get(r[0])
            if r[0] in q[mk] or not z or n-D[z[2]] > dt.timedelta(5) or f"{D[z[2]]:%Y-%m-%d}" <= r[16]: continue
            l = old["L"][z[2]]
            if l not in I: I[l] = len(q["L"]); q["L"].append(l)
            q[mk][r[0]] = [z[0], z[1], I[l]]
def run(uni):
    """回傳 (跑馬燈 {名稱: [價, 漲跌, 漲跌幅, 時間]}, 個股 {L: 時間清單, tw/us: {代號: [價, 漲跌%, 時間編號]}})"""
    d = uni["tw"][0][16]; tw = [r[0] for r in uni["tw"]]; us = [r[0] for r in uni["us"]]
    try: T = set(json.loads(gzip.decompress(SD.get(f"{SD.G}maxhse/tw-stock-data/HEAD/data/ohlcv/{d[:4]}/{d}.json.gz")))["twse"])
    except Exception: T = None; print("⚠️ 分不出上市和上櫃，台股個股這次用收盤價")
    hot = [("tse_" if c in T else "otc_")+c+".tw" for c in dict.fromkeys(["0050","0056",*tw[:300]])] if T else []; ys = [c+(".TW" if c in T else ".TWO") for c in tw] if T else []
    def safe(f, *a):
        try: return f(*a)
        except Exception as e: print("⚠️ 報價沒抓到：", f.__name__, type(e).__name__, e); return {}
    with ThreadPoolExecutor(5) as e:
        a = e.submit(safe, twse, ["tse_t00.tw","otc_o00.tw",*hot]); b = e.submit(safe, yahoo, ["^TWII","^TWOII",*ys], TZ); c = e.submit(safe, yahoo, [s for _,s in US]+us, NY); f = e.submit(safe, fut, "TMF"); g = e.submit(safe, fut, "TXF", (1,)); A, Y, U, F, N = (z.result() for z in (a,b,c,f,g))
    live = {}; put = lambda n,t,p,y,l: live.__setitem__(n, [p, p-y, p/y-1, l, t.isoformat()])
    if N: put("台指期夜盤", *N)
    if F: put("微台近月", *F)
    for n,k,s in (("加權指數","t00","^TWII"),("櫃買指數","o00","^TWOII")):
        if z := A.get(k) or Y.get(s): put(n, *z)                       # 證交所沒回應就用 Yahoo
    for n,s in US:
        if s in U: put(n, *U[s])
    L, q = [], {"tw":{}, "us":{}}; I = {}
    for mk in q:
        for r in uni[mk]:
            C = [z for z in ((A.get(r[0]), Y.get(r[0]+".TW") or Y.get(r[0]+".TWO")) if mk == "tw" else (U.get(r[0]),)) if z]
            if not C: continue
            t,p,y,l = max(C, key=lambda z: z[0])
            if str(t.astimezone(TZ if mk == "tw" else NY).date()) < r[16] or not .4 < p/r[2] < 2.5: continue         # 比收盤資料還舊，或差太多可能是抓錯檔
            if l not in I: I[l] = len(L); L.append(l)
            q[mk][r[0]] = [float(f"{p:.6g}"), round((p/y-1)*100,2), I[l]]
    print("報價", live, "台股", len(q["tw"]), "／", len(tw), "美股", len(q["us"]), "／", len(us)); return live, dict(L=L, **q)
if __name__ == "__main__":
    s = time.time(); a, q = run(json.load(open("all.json"))); print(round(time.time()-s,1), "秒", {k: q[k].get(c) for k,c in (("tw","2330"),("us","ANT"))}, q["L"][:8], len(q["L"]))
