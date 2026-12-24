# バートル服のグラフ用：表に載せた9店の商品ページURLを探す（本番には入れない）
import json, os, urllib.parse, urllib.request, time
RK="https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
YH="https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
SITE="https://www.stockmedia.biz/"
T={"AC2111":"U2GLOBAL","AC2091":"U2GLOBAL","AC2091HB":"いしまる","AC2101":"作業着本舗","AC1151":"ハンズコテラ","AC1191":"ミチオショップ","AC2121":"U2GLOBAL","AC2041":"WORCLO","AC7141":"B-SIDE"}
def get(u,h=None):
    r=urllib.request.Request(u,headers=h or {}); return json.load(urllib.request.urlopen(r,timeout=30))
out={}
for md in T:
    kw="バートル "+md
    res={"rakuten":[],"yahoo":[]}
    try:
        p={"applicationId":os.environ["RAKUTEN_APP_ID"],"accessKey":os.environ["RAKUTEN_ACCESS_KEY"],"keyword":kw,"sort":"+itemPrice","hits":30,"formatVersion":2,"minPrice":2500,"maxPrice":7000}
        d=get(RK+"?"+urllib.parse.urlencode(p),{"Referer":SITE,"Origin":SITE.rstrip("/")})
        for it in d.get("Items") or d.get("items") or []:
            it=it.get("Item",it); res["rakuten"].append({"shop":it.get("shopName"),"price":it.get("itemPrice"),"url":it.get("itemUrl"),"name":it.get("itemName","")[:90],"avail":it.get("availability")})
    except Exception as e: res["rakuten_err"]=str(e)
    time.sleep(1.2)
    try:
        p={"appid":os.environ["YAHOO_CLIENT_ID"],"query":kw,"sort":"+price","results":50,"condition":"new","price_from":2500,"price_to":7000}
        d=get(YH+"?"+urllib.parse.urlencode(p))
        for it in d.get("hits",[]):
            res["yahoo"].append({"shop":(it.get("seller") or {}).get("name"),"price":it.get("price"),"url":it.get("url"),"name":it.get("name","")[:90],"stock":it.get("inStock")})
    except Exception as e: res["yahoo_err"]=str(e)
    time.sleep(1.2)
    out[md]=res
json.dump(out,open("probe/burtle_links.json","w"),ensure_ascii=False,indent=1)
