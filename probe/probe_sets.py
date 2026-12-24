"""探索用：ファン付きウェアのセット商品が楽天・Yahoo!でどう出品されているかを集める（本番では使わない）。"""
import json, os, sys, time, urllib.parse, urllib.request
SITE = "https://stockmedia.biz/"
UA = "kuchofuku-prices/1.0 (+https://stockmedia.biz/)"
RAKUTEN_URL = "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
YAHOO_URL = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
here = os.path.dirname(os.path.abspath(__file__))
KW = json.load(open(os.path.join(here, "keywords.json"), encoding="utf-8"))

def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

out = {}
first_keys = {}
for kw in KW:
    row = {}
    for sort in ("standard", "+itemPrice"):
        try:
            p = {"applicationId": os.environ["RAKUTEN_APP_ID"], "accessKey": os.environ["RAKUTEN_ACCESS_KEY"],
                 "keyword": kw, "hits": 30, "availability": 1, "formatVersion": 2, "usedExcludeFlag": 1,
                 "minPrice": 8000, "sort": sort}
            d = get(RAKUTEN_URL + "?" + urllib.parse.urlencode(p), {"Referer": SITE, "Origin": SITE.rstrip("/")})
            items = d.get("Items") or d.get("items") or []
            if items and "r" not in first_keys:
                first_keys["r"] = items[0]
            row["rakuten_" + sort] = {"count": d.get("count"), "items": [
                {"name": i.get("itemName"), "price": i.get("itemPrice"), "shop": i.get("shopName"),
                 "url": i.get("itemUrl"), "postage": i.get("postageFlag"),
                 "min": [i.get("itemPriceMin1"), i.get("itemPriceMin2"), i.get("itemPriceMin3")],
                 "max": [i.get("itemPriceMax1"), i.get("itemPriceMax2"), i.get("itemPriceMax3")],
                 "review": i.get("reviewCount")} for i in items]}
        except Exception as e:
            row["rakuten_" + sort] = {"error": str(e)}
        time.sleep(1.2)
    for sort in ("-score", "+price"):
        try:
            p = {"appid": os.environ["YAHOO_CLIENT_ID"], "query": kw, "sort": sort, "results": 50,
                 "in_stock": "true", "condition": "new", "price_from": 8000}
            d = get(YAHOO_URL + "?" + urllib.parse.urlencode(p))
            hits = d.get("hits", [])
            if hits and "y" not in first_keys:
                first_keys["y"] = hits[0]
            row["yahoo_" + sort] = {"count": d.get("totalResultsAvailable"), "items": [
                {"name": h.get("name"), "price": h.get("price"), "shop": (h.get("seller") or {}).get("name"),
                 "url": h.get("url"), "ship": (h.get("shipping") or {}).get("name"),
                 "review": (h.get("review") or {}).get("count")} for h in hits]}
        except Exception as e:
            row["yahoo_" + sort] = {"error": str(e)}
        time.sleep(1.2)
    out[kw] = row
    print(kw, {k: (v.get("count"), len(v.get("items", []))) for k, v in row.items()})
json.dump({"results": out, "first_keys": first_keys}, open(os.path.join(here, "out.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
