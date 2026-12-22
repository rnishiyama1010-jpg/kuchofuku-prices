import json
import fetch_prices as f
calls=[]
o=f.post_json
def pj(u,b,h=None):
    d=o(u,b,h)
    if u==f.AMZ_API: calls.append(d)
    return d
f.post_json=pj
def show(p,items,best):
    seen=set()
    for i in items:
        a=i.get("asin")
        if a in seen: continue
        seen.add(a)
        t=((i.get("itemInfo") or {}).get("title") or {}).get("displayValue","")
        l=((i.get("offersV2") or {}).get("listings") or [{}])[0]
        pr=((l.get("price") or {}).get("money") or {}).get("amount")
        av=(l.get("availability") or {}).get("type")
        n=f.norm(t); must=all(f.norm(x) in n for x in p["must"])
        ok=f.matches(t,p); fs=f.amz_fan_set(t,p)
        if must and (best is None or a==best["asin"] or (pr and pr<=best["price"]) or (not ok and pr and pr<best["price"]*1.15)):
            why="採用" if best and a==best["asin"] else ("候補" if ok and not fs else ("ファンセット" if fs else "NG語:"+",".join(x for x in p["ng"]+f.COMMON_NG if f.norm(x) in n)))
            print("   ",why,pr,av,a,(l.get("merchantInfo") or {}).get("name"),"|",t[:130])
for p in json.load(open("products.json",encoding="utf-8")):
    calls.clear()
    try: b=f.amazon(p)
    except Exception as e: print("EXC",p["id"],str(e)[:150]); b=None
    its=[i for d in calls for i in ((d.get("searchResult") or {}).get("items") or [])]
    f.time.sleep(1.2)
    # 型番だけ・価格帯なしの検索でも見る
    for kw in (p["maker"]+" "+p["must"][0] if p.get("maker") else p["keyword"].split()[0]+" "+p["must"][0],):
        try:
            d=o(f.AMZ_API,{"keywords":kw,"searchIndex":"All","itemCount":10,"partnerTag":f.AMZ_TAG,"marketplace":f.AMZ_MARKET,"condition":"New","resources":["itemInfo.title"]+["offersV2.listings."+x for x in ("price","availability","condition","merchantInfo")]},{"Authorization":"Bearer "+f.amazon_token(),"x-marketplace":f.AMZ_MARKET})
            its+=(d.get("searchResult") or {}).get("items") or []
        except Exception as e: print("EXC2",p["id"],str(e)[:150])
        f.time.sleep(1.2)
    print("##",p["id"],"ref",p["ref"],"範囲",int(p["ref"]*f.FLOOR),int(p["ref"]*f.CEIL),"→",b and b["price"])
    show(p,its,b)
