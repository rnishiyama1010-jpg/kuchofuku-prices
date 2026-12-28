import os,time,urllib.parse
import fetch_prices as f
def rk(kw,lo,hi,used=0):
    q={"applicationId":os.environ["RAKUTEN_APP_ID"],"accessKey":os.environ["RAKUTEN_ACCESS_KEY"],"keyword":kw,"sort":"+itemPrice","hits":30,"availability":used,"formatVersion":2,"minPrice":lo,"maxPrice":hi}
    d=f.get_json(f.RAKUTEN_URL+"?"+urllib.parse.urlencode(q),{"Referer":f.SITE,"Origin":f.SITE.rstrip("/")})
    return [(i.get("itemPrice"),i.get("availability"),i.get("shopName"),i.get("itemName")) for i in (x.get("Item",x) for x in (d.get("Items") or d.get("items") or []))]
def yh(kw,lo,hi,stock=False):
    q={"appid":os.environ["YAHOO_CLIENT_ID"],"query":kw,"sort":"+price","results":50,"price_from":lo,"price_to":hi}
    if stock: q["in_stock"]="true"
    d=f.get_json(f.YAHOO_URL+"?"+urllib.parse.urlencode(q))
    return [(h.get("price"),h.get("inStock"),(h.get("seller")or{}).get("name"),h.get("condition"),h.get("name")) for h in d.get("hits",[])]
def az(kw):
    d=f.post_json(f.AMZ_API,{"keywords":kw,"searchIndex":"All","itemCount":10,"partnerTag":f.AMZ_TAG,"marketplace":f.AMZ_MARKET,"resources":["itemInfo.title","offersV2.listings.price","offersV2.listings.availability"]},{"Authorization":"Bearer "+f.amazon_token(),"x-marketplace":f.AMZ_MARKET})
    o=[]
    for i in (d.get("searchResult")or{}).get("items")or[]:
        l=((i.get("offersV2")or{}).get("listings")or[{}])[0]
        o.append((((l.get("price")or{}).get("money")or{}).get("amount"),(l.get("availability")or{}).get("type"),i["asin"],i["itemInfo"]["title"]["displayValue"]))
    return o
def go(label,fn,must,*a,**k):
    for t in range(3):
        try: r=fn(*a,**k); break
        except Exception as e: r=[("EXC",str(e)[:150])]; time.sleep(3)
    hit=[x for x in r if any(m in f.norm(str(x[-1])) for m in map(f.norm,must)) or x[0]=="EXC"]
    print("##",label,a,"全",len(r),"該当",len(hit))
    for x in hit[:14]: print("   ",*[str(y)[:210] for y in x])
    time.sleep(1.5)
for kw in ("桑和 17019","SOWA 17019","17019 ヒートベスト","17019 電熱"):
    go("R在庫切れ含む",rk,["17019"],kw,2000,40000); go("Y在庫切れ含む",yh,["17019"],kw,2000,40000)
for kw in ("桑和 17019","SOWA 17019 ヒートベスト"): go("A",az,["17019"],kw)
for kw in ("AC11 オーロラ","バートル AC11 88","AC11 バッテリー オーロラ"):
    go("R",rk,["オーロラ","88"],kw,5000,25000); go("Y",yh,["オーロラ","88"],kw,5000,25000)
go("A",az,["オーロラ","AC11"],"バートル AC11 オーロラ"); go("A",az,["34V","AC11"],"BURTLE AC11 34V バッテリー")
for kw in ("村上被服 V1333","鳳皇 V1333","HOOH V1333"):
    go("R",rk,["V1333","スモールバッテリー"],kw,3000,8000,1); go("Y",yh,["V1333","スモールバッテリー"],kw,3000,8000,stock=True); go("A",az,["V1333","スモールバッテリー"],kw)
