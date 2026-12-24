"""探索用その3：写真のないセットの商品画像を楽天・Yahoo!から何枚か取って見比べる（本番では使わない）。"""
import json, os, re, time, urllib.parse, urllib.request
SITE = "https://stockmedia.biz/"; UA = "kuchofuku-prices/1.0 (+https://stockmedia.biz/)"
RAKUTEN_URL = "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
YAHOO_URL = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
here = os.path.dirname(os.path.abspath(__file__)); od = os.path.join(here, "img"); os.makedirs(od, exist_ok=True)
Q = {"KS-60": ("クロダルマ KS-60 フルセット", "KS60"), "KS-100": ("クロダルマ KS-100 フルセット", "KS100"),
     "KS-300": ("クロダルマ KS-300 フルセット", "KS300"), "KS-300-1": ("クロダルマ KS-300-1", "KS3001"),
     "KBTM30V": ("山真 KBTM30V-SET HP30V-SET", "KBTM30V"), "90023": ("アイズフロンティア 90023 バッテリー", "90023")}
def get(url, h=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **(h or {})}), timeout=30) as r: return r.read()
log = {}
for k, (kw, must) in Q.items():
    urls = []
    try:
        d = json.loads(get(RAKUTEN_URL + "?" + urllib.parse.urlencode({"applicationId": os.environ["RAKUTEN_APP_ID"], "accessKey": os.environ["RAKUTEN_ACCESS_KEY"],
            "keyword": kw, "hits": 10, "formatVersion": 2}), {"Referer": SITE, "Origin": SITE.rstrip("/")}))
        for i in d.get("Items") or []:
            if must in re.sub(r"[\s\-‐－_]", "", i["itemName"].upper()):
                for u in (i.get("mediumImageUrls") or [])[:3]: urls.append(("r", re.sub(r"\?_ex=.*", "?_ex=600x600", u), i["itemName"][:80]))
    except Exception as e: log[k + "_rerr"] = str(e)
    time.sleep(1.2)
    try:
        d = json.loads(get(YAHOO_URL + "?" + urllib.parse.urlencode({"appid": os.environ["YAHOO_CLIENT_ID"], "query": kw, "results": 10})))
        for h in d.get("hits", []):
            if must in re.sub(r"[\s\-‐－_]", "", h["name"].upper()):
                u = (h.get("image") or {}).get("medium")
                if u: urls.append(("y", u, h["name"][:80]))
    except Exception as e: log[k + "_yerr"] = str(e)
    time.sleep(1.2)
    log[k] = []
    for n, (s, u, nm) in enumerate(urls[:12]):
        try:
            b = get(u); fn = f"{k}_{n:02d}{s}.jpg"; open(os.path.join(od, fn), "wb").write(b); log[k].append([fn, nm, u])
        except Exception as e: log[k].append(["ERR", str(e), u])
        time.sleep(0.5)
json.dump(log, open(os.path.join(here, "img_log.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
