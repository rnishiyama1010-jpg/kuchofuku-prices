"""探索用その2：セットの候補ごとに、型番で一致する出品の安い順を見る（本番では使わない）。"""
import json, os, re, time, unicodedata, urllib.parse, urllib.request
SITE = "https://stockmedia.biz/"; UA = "kuchofuku-prices/1.0 (+https://stockmedia.biz/)"
RAKUTEN_URL = "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
YAHOO_URL = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
here = os.path.dirname(os.path.abspath(__file__))
C = json.load(open(os.path.join(here, "cands.json"), encoding="utf-8"))
CLOTH = ["ブルゾン", "ベスト", "半袖", "長袖", "パーカー", "ジャケット", "つなぎ", "ツナギ", "ウェア1点", "服+", "服＋", "ポロ", "シャツ"]
BAD = ["中古", "USED", "訳あり", "ケース", "ポーチ", "ホルダー単品"]
def norm(s): return re.sub(r"[\s\-_‐－]", "", unicodedata.normalize("NFKC", s or "").upper())
def ok(name, c):
    n = norm(name)
    if not all(norm(t) in n for t in c["must"]): return False
    ng = c.get("ng", []) + BAD + (CLOTH if c["type"] == "fb" else [])
    # 「ファン付きベスト用」などの用途の説明は服とみなさない
    n2 = re.sub(r"ファン付き?(ベスト|ウェア|作業服|ジャケット)用?", "", unicodedata.normalize("NFKC", name or ""))
    return not any(norm(t) in norm(n2) for t in ng)
def get(url, h=None):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA, **(h or {})}), timeout=30) as r: return json.load(r)
out = {}
for c in C:
    lo, hi = c["range"]; res = {"rakuten": [], "yahoo": [], "rak_count": None, "ya_count": None}
    try:
        d = get(RAKUTEN_URL + "?" + urllib.parse.urlencode({"applicationId": os.environ["RAKUTEN_APP_ID"], "accessKey": os.environ["RAKUTEN_ACCESS_KEY"],
            "keyword": c["kw"], "hits": 30, "availability": 1, "formatVersion": 2, "usedExcludeFlag": 1, "minPrice": lo, "maxPrice": hi, "sort": "+itemPrice"}),
            {"Referer": SITE, "Origin": SITE.rstrip("/")})
        its = d.get("Items") or []; res["rak_count"] = d.get("count")
        res["rakuten"] = [{"p": i["itemPrice"], "min": i.get("itemPriceMin1"), "max": i.get("itemPriceMax1"), "shop": i["shopName"], "ship0": i.get("postageFlag") == 0,
                           "name": i["itemName"][:140], "url": i["itemUrl"]} for i in its if ok(i["itemName"], c)][:6]
        res["rak_nomatch"] = [i["itemName"][:90] for i in its if not ok(i["itemName"], c)][:5]
    except Exception as e: res["rak_err"] = str(e)
    time.sleep(1.2)
    try:
        d = get(YAHOO_URL + "?" + urllib.parse.urlencode({"appid": os.environ["YAHOO_CLIENT_ID"], "query": c["kw"], "sort": "+price", "results": 50,
            "in_stock": "true", "condition": "new", "price_from": lo, "price_to": hi}))
        hs = d.get("hits", []); res["ya_count"] = d.get("totalResultsAvailable")
        res["yahoo"] = [{"p": h["price"], "shop": (h.get("seller") or {}).get("name"), "ship": (h.get("shipping") or {}).get("name"),
                         "name": h["name"][:140], "url": h["url"]} for h in hs if ok(h["name"], c)][:6]
    except Exception as e: res["ya_err"] = str(e)
    time.sleep(1.2)
    out[c["id"]] = res
    print(c["id"], len(res["rakuten"]), len(res["yahoo"]), res["rakuten"][0]["p"] if res["rakuten"] else "-", res["yahoo"][0]["p"] if res["yahoo"] else "-")
json.dump(out, open(os.path.join(here, "out2.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
