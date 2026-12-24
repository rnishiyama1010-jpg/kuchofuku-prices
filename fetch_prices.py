"""Amazon・楽天市場・Yahoo!ショッピングの最安値を取得して prices.json に書き出す。

キーは環境変数（GitHub Secrets）から読む。リポジトリには書かない。
  RAKUTEN_APP_ID / RAKUTEN_ACCESS_KEY / YAHOO_CLIENT_ID
  AMAZON_CREDENTIAL_ID / AMAZON_CREDENTIAL_SECRET / AMAZON_CREDENTIAL_VERSION（Creators API）
楽天市場・Yahoo!ショッピングとも商品URLは素のまま保存し、
ページ側（table.html / shindan.html など）でアフィリエイトリンクに包む（楽天＝もしも、Yahoo!＝バリューコマース）。
Amazonは Creators API が返す商品URL（stockmedia-22 入り）を手を加えずに保存する（規約で改変禁止）。

Amazonの規約（Product Advertising API ライセンス契約 4(n)(o)）に合わせて：
- 価格には取得時刻（amazon.at）を付け、ページ側で「〇月〇日 〇:〇〇時点」と注意書きを出す
- 画像以外のデータも24時間を超えて使わない。取得に失敗したときは前回の値を残さず空にする
"""
import json
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

JST = timezone(timedelta(hours=9))
SITE = "https://stockmedia.biz/"
UA = "kuchofuku-prices/1.0 (+https://stockmedia.biz/)"
RAKUTEN_URL = "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701"
YAHOO_URL = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
AMZ_API = "https://creatorsapi.amazon/catalog/v1/searchItems"
AMZ_TAG = "stockmedia-22"
AMZ_MARKET = "www.amazon.co.jp"
# 在庫切れと予約（PREORDER）は対象外。AVAILABLE_DATE は注文できるカート価格にも付くので対象に含める（2026-12-22 AC10黒で確認）
AMZ_NOT_IN_STOCK = ("OUT_OF_STOCK", "UNAVAILABLE", "PREORDER")
# Creators API の認証サーバーは Version ごとに違う（日本は 3.3 = FE）
AMZ_TOKEN_URLS = {"3.1": "https://api.amazon.com/auth/o2/token", "3.2": "https://api.amazon.co.uk/auth/o2/token", "3.3": "https://api.amazon.co.jp/auth/o2/token"}
# 参考価格からこの範囲を外れる結果は、付属品やウェア込みセットとみなして除外する
FLOOR, CEIL = 0.6, 1.6


def lo(p):
    """製品ごとに下限を上げられる（セットはバッテリー単品の値段を拾わないよう、lo を大きくする）。"""
    return p["ref"] * p.get("lo", FLOOR)


def hi(p):
    return p["ref"] * p.get("hi", CEIL)
COMMON_NG = ["中古", "新古", "未使用品", "【未使用】", "USED", "箱無し", "フルセット", "ブルゾン", "ジャケット", "ベスト付", "訳あり", "ジャンク", "互換", "保護フィルム", "交換用ケーブルのみ"]
# ファン単体（id が F- の製品）は、バッテリーや服とのセット品を除く
FAN_NG = ["バッテリーセット", "ファンバッテリー", "バッテリーファン", "ファンなし", "バッテリー付", "バッテリー+", "+バッテリー", "スターターキット", "フルセット", "ウェア付", "服付"]
# ファン＋バッテリーのセット（id が S- の製品）は、服つきの一式セットとバッテリー・ファンの単品を除く
SET_NG = ["ブルゾン", "ベスト", "半袖", "長袖", "パーカー", "ジャケット", "つなぎ", "ツナギ", "ポロ", "ウェア1点", "ウェアセット", "服+", "服＋", "ウェア付", "服付",
          "3点セット", "三点セット", "ファン別売", "ファンは別売", "バッテリー別売", "バッテリーは別売", "ファンのみ対応", "ファンなし", "バッテリーなし", "バッテリーのみ", "ファンのみ", "単品", "単体", "未使用", "2個セット"]
# S- の製品では「フルセット」は「ファン・バッテリーフルセット」の意味でも使われるので、共通の除外語から外す
SET_OK = ["フルセット"]
# 電熱パッド単体（id が P- の製品）は、バッテリーや服とのセット品を除く
PAD_NG = ["バッテリーセット", "バッテリー付", "バッテリー+", "+バッテリー", "フルセット", "ウェア付", "服付", "ベスト付", "セット販売", "3274", "サーモベスト", "防寒ベスト"]
# 中古品を主に扱う店は除外する
NG_SHOPS = ["質屋", "質店", "セカンドストリート", "2nd STREET", "ボーダレス", "BORDERLESS", "ブックオフ", "ハードオフ", "トレジャーファクトリー"]


def ng_shop(name):
    n = norm(name)
    return any(norm(s) in n for s in NG_SHOPS)


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").upper()
    return re.sub(r"[\s\-_‐－]", "", s)


def exact_model(name, model):
    """型番が「AC10-1」「AC10-2」のような枝番つきの別品番ではなく、型番そのものとして出ているか。
    norm() はハイフンを消すので、ここではハイフンを残したまま調べる。"""
    s = unicodedata.normalize("NFKC", name or "").upper()
    m = re.escape(unicodedata.normalize("NFKC", model).upper())
    return re.search(rf"(?<![A-Z0-9]){m}(?![\-‐－‑–—ー]?[0-9])", s) is not None


def set_title(name):
    """「ファン付きベスト用」「空調ウェア対応」のような用途の説明は服とみなさないよう、先に消す。"""
    return re.sub(r"(ベスト|ウェア|ウエア|作業服|作業着|ジャケット|ブルゾン)(用|対応)", "", unicodedata.normalize("NFKC", name or ""))


def matches(name, p):
    if p["id"].startswith("S-"):
        name = set_title(name)
    n = norm(name)
    # compat_ok: 純正品の「2024年モデルのバッテリー互換性あり」という説明は、互換品（COMMON_NG）とみなさない
    if p.get("compat_ok"):
        n = n.replace(norm("互換性あり"), "")
    if not all(norm(t) in n for t in p["must"]):
        return False
    # exact: 型番のあとに枝番（-1, -2 など）が続くものだけの商品は別品番として外す
    if p.get("exact") and not all(exact_model(name, t) for t in p["must"]):
        return False
    if p["any"] and not any(norm(t) in n for t in p["any"]):
        return False
    common = [t for t in COMMON_NG if t not in SET_OK] + SET_NG if p["id"].startswith("S-") else COMMON_NG
    for t in p["ng"] + common + (FAN_NG if p["id"].startswith("F-") else []) + (PAD_NG if p["id"].startswith("P-") else []):
        nt = norm(t)
        # 型番のNGは「型番そのもの」が別型番の一部として出るのを防ぐ
        if nt and nt in n and not any(nt == norm(m) for m in p["must"]):
            return False
    return True


RAW = {}


def get_json(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def post_json(url, body, headers=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"User-Agent": UA, "Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        # エラーの理由（AssociateNotEligible など）をログに出す。キーは出さない
        detail = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {e.code} {detail}") from None


AMZ_TOKEN = {}


def amazon_token():
    """1時間有効のトークンを1回の実行で使い回す（毎回取ると認証サーバーに制限される）。"""
    if AMZ_TOKEN.get("exp", 0) > time.time() + 60:
        return AMZ_TOKEN["v"]
    ver = os.environ.get("AMAZON_CREDENTIAL_VERSION", "3.3").strip()
    data = post_json(AMZ_TOKEN_URLS.get(ver, AMZ_TOKEN_URLS["3.3"]), {
        "grant_type": "client_credentials",
        "client_id": os.environ["AMAZON_CREDENTIAL_ID"].strip(),
        "client_secret": os.environ["AMAZON_CREDENTIAL_SECRET"].strip(),
        "scope": "creatorsapi::default",
    })
    AMZ_TOKEN.update(v=data["access_token"], exp=time.time() + int(data.get("expires_in", 3600)))
    return AMZ_TOKEN["v"]


# ファン込みのセットが正しい製品（比較表の kind が「ファン付きセット」）。電熱ベスト（HV-）と電熱パッド（P-）はファンと無関係、ファン単体（F-）はファンそのもの
AMZ_FAN_SETS = ("SK25012K90", "16108", "SV900")


def amz_fan_set(title, p):
    """バッテリー単体の製品に、ファンとのセット品が紛れているか。
    「ファン付き作業服用」「ファン取付可能な」などの用途の説明は除いてから、ファンの語が残るかで見る。"""
    if p["id"] in AMZ_FAN_SETS or p["id"].startswith(("HV-", "F-", "P-", "S-")):
        return False
    t = re.sub(r"ファン(付|取付|取り付|対応)", "", unicodedata.normalize("NFKC", title or ""))
    return "ファン" in t


def amazon(p):
    """Creators API の SearchItems で型番を検索し、新品・在庫ありのカート価格の最安を返す。
    Creators API が返すのはカート（おすすめ出品）の価格だけで、全出品者の最安値ではない。"""
    found = [b for b in (amazon_page(p, 1), amazon_page(p, 2)) if b]
    return min(found, key=lambda b: b["price"]) if found else None


def amazon_page(p, page):
    """検索結果の1ページ（10件）分。安い出品が2ページ目に出ることがあるので2ページ見る。"""
    if page > 1:
        if len(RAW.get((p["id"], "amazon"), [])) < 10 * (page - 1):
            return None  # 前のページが10件に満たなければ続きはない
        time.sleep(1.1)
    body = {
        "keywords": p.get("amz_keyword") or p["keyword"],
        "searchIndex": "All",
        "itemCount": 10,
        "itemPage": page,
        "partnerTag": AMZ_TAG,
        "marketplace": AMZ_MARKET,
        "condition": "New",
        # 日本でも円の100分の1の単位で渡す（円のまま渡すと範囲が1/100になり0件になる。2026-12-22 実測）
        "minPrice": int(lo(p)) * 100,
        "maxPrice": int(hi(p)) * 100,
        "resources": [
            "itemInfo.title",
            "offersV2.listings.price",
            "offersV2.listings.availability",
            "offersV2.listings.condition",
            "offersV2.listings.isBuyBoxWinner",
            "offersV2.listings.merchantInfo",
        ],
    }
    data = post_json(AMZ_API, body, {"Authorization": "Bearer " + amazon_token(), "x-marketplace": AMZ_MARKET})
    # 0件などの理由は HTTP 200 の本文に入ってくるので、ログに残す
    for e in data.get("errors") or []:
        print(f"amazon {p['id']}: {e.get('code')} {str(e.get('message'))[:120]}", file=sys.stderr)
    res = data.get("searchResult") or data.get("itemsResult") or data.get("itemResults") or {}
    items = res.get("items") or []
    RAW[(p["id"], "amazon")] = RAW.get((p["id"], "amazon"), []) + [(((i.get("itemInfo") or {}).get("title") or {}).get("displayValue", "")[:80],
                                 [((l.get("price") or {}).get("money") or {}).get("amount") for l in ((i.get("offersV2") or {}).get("listings") or [])])
                                for i in items]
    best = None
    for it in items:
        title = ((it.get("itemInfo") or {}).get("title") or {}).get("displayValue", "")
        if not matches(title, p) or amz_fan_set(title, p):
            continue
        for l in ((it.get("offersV2") or {}).get("listings") or []):
            money = (l.get("price") or {}).get("money") or {}
            price = int(round(float(money.get("amount") or 0)))
            cond = (l.get("condition") or {}).get("value", "New")
            avail = (l.get("availability") or {}).get("type", "IN_STOCK")
            if not price or cond != "New" or avail in AMZ_NOT_IN_STOCK:
                continue
            if not (lo(p) <= price <= hi(p)):
                continue
            if best is None or price < best["price"]:
                best = {
                    "price": price,
                    "url": it.get("detailPageURL"),  # タグ入りURLをそのまま使う（改変しない）
                    "shop": (l.get("merchantInfo") or {}).get("name"),
                    "freeShipping": True,  # Creators API は送料を返さないため表示上は区別しない
                    "name": title,
                    "asin": it.get("asin"),
                    "at": datetime.now(JST).strftime("%Y-%m-%dT%H:%M:%S+09:00"),
                }
    return best


def rakuten(p):
    params = {
        "applicationId": os.environ["RAKUTEN_APP_ID"],
        "accessKey": os.environ["RAKUTEN_ACCESS_KEY"],
        "keyword": p["keyword"],
        "sort": "+itemPrice",
        "hits": 30,
        "availability": 1,
        "formatVersion": 2,
        "usedExcludeFlag": 1,
        # 付属品（ケーブル・アダプター等）で上位が埋まらないよう、価格帯をAPI側で絞る
        "minPrice": int(lo(p)),
        "maxPrice": int(hi(p)),
        # 製品ごとの除外語（api_ng）も足す。安い別商品で上位30件が埋まり、本体が圏外になるのを防ぐ
        "NGKeyword": " ".join(["変換", "ケース", "ポーチ"] + p.get("api_ng", [])),
    }
    url = RAKUTEN_URL + "?" + urllib.parse.urlencode(params)
    data = get_json(url, {"Referer": SITE, "Origin": SITE.rstrip("/")})
    items = data.get("Items") or data.get("items") or []
    RAW[(p["id"], "rakuten")] = [((i.get("Item", i)).get("itemName", "")[:80], (i.get("Item", i)).get("itemPrice")) for i in items[:12]]
    best = None
    for it in items:
        it = it.get("Item", it)
        price = int(it.get("itemPrice") or 0)
        if not price or not matches(it.get("itemName"), p) or ng_shop(it.get("shopName")):
            continue
        if not (lo(p) <= price <= hi(p)):
            continue
        if best is None or price < best["price"]:
            best = {
                "price": price,
                "url": it.get("itemUrl"),  # もしもリンクはページ側で付ける
                "shop": it.get("shopName"),
                "freeShipping": it.get("postageFlag") == 0,
                "name": it.get("itemName"),
            }
    return best


def yahoo(p):
    params = {
        "appid": os.environ["YAHOO_CLIENT_ID"],
        "query": p["keyword"],
        "sort": "+price",
        "results": 50,
        "in_stock": "true",
        "condition": "new",
        "price_from": int(lo(p)),
        "price_to": int(hi(p)),
    }
    # アフィリエイトはバリューコマース経由。素の商品URLを保存し、ページ側で包む
    data = get_json(YAHOO_URL + "?" + urllib.parse.urlencode(params))
    RAW[(p["id"], "yahoo")] = [(h.get("name", "")[:80], h.get("price")) for h in data.get("hits", [])[:12]]
    best = None
    for it in data.get("hits", []):
        price = int(it.get("price") or 0)
        if not price or not matches(it.get("name"), p) or ng_shop((it.get("seller") or {}).get("name")):
            continue
        if not (lo(p) <= price <= hi(p)):
            continue
        if best is None or price < best["price"]:
            ship = it.get("shipping") or {}
            best = {
                "price": price,
                "url": it.get("url"),  # バリューコマースのリンクはページ側で付ける
                "shop": (it.get("seller") or {}).get("name"),
                # 「条件付き送料無料」（いくら以上で無料）は、1つだけ買うと送料がかかるので無料とみなさない
                "freeShipping": "無料" in str(ship.get("name", "")) and "条件" not in str(ship.get("name", "")),
                "name": it.get("name"),
            }
    return best


def add_all_color_pages(items, products):
    """色ごとの行に、商品名に色が書かれていない「全色同じ値段」のページの値段も入れる。
    色なしの行（from）が拾ったページのうち、全色を選べると目で確かめたURL（pages）だけを使う。"""
    for p in products:
        rule = p.get("all_color")
        if not rule:
            continue
        row = items[p["id"]]
        for site in ("rakuten", "yahoo"):
            hit = (items.get(rule["from"]) or {}).get(site)
            if not hit or not any(u in (hit.get("url") or "") for u in rule["pages"]):
                continue
            if not row.get(site) or hit["price"] < row[site]["price"]:
                row[site] = dict(hit)
        row["lowest"] = lowest(row)


def lowest(row):
    cands = [(v["price"], k) for k, v in row.items() if k != "lowest" and v]
    return {"site": min(cands)[1], "price": min(cands)[0]} if cands else None


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    products = json.load(open(os.path.join(here, "products.json"), encoding="utf-8"))
    out_path = os.path.join(here, "prices.json")
    try:
        prev = json.load(open(out_path, encoding="utf-8")).get("items", {})
    except Exception:
        prev = {}

    use_amazon = bool(os.environ.get("AMAZON_CREDENTIAL_ID") and os.environ.get("AMAZON_CREDENTIAL_SECRET"))
    sites = (("amazon", amazon),) if use_amazon else ()
    sites += (("rakuten", rakuten), ("yahoo", yahoo))
    amz_dead = None  # 資格なし・認証エラーなら残りの製品では呼ばない

    items, errors = {}, []
    for p in products:
        row = {}
        for site, fn in sites:
            if site == "amazon" and amz_dead:
                row[site] = None
                continue
            try:
                row[site] = fn(p)
            except Exception as e:  # 1サイトの失敗で全体を止めない
                errors.append(f"{p['id']} {site}: {e}")
                if site == "amazon":
                    # Amazonは24時間を超えて古い値を出せないので、前回の値は残さない
                    row[site] = None
                    if any(k in str(e) for k in ("HTTP 401", "HTTP 403", "AssociateNotEligible", "invalid_client")):
                        amz_dead = str(e)
                else:
                    row[site] = (prev.get(p["id"]) or {}).get(site)
            time.sleep(1.1)  # 各APIの1秒1回の制限を守る
        row["lowest"] = lowest(row)
        items[p["id"]] = row
    add_all_color_pages(items, products)

    out = {
        "updated": datetime.now(JST).strftime("%Y-%m-%dT%H:%M:%S+09:00"),
        "note": "Amazon（カート価格・取得時刻 amazon.at）・楽天市場・Yahoo!ショッピングの税込価格（楽天・Yahoo!は送料別の場合あり）。",
        "amazon": "ok" if use_amazon and not amz_dead else ("error" if use_amazon else "off"),
        "items": items,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    # 最安値が取れなかった製品の検索結果を残し、条件調整に使う
    diag = {f"{k[0]} {k[1]}": v for k, v in RAW.items() if not items.get(k[0], {}).get(k[1])}
    with open(os.path.join(here, "diagnostics.json"), "w", encoding="utf-8") as f:
        json.dump(diag, f, ensure_ascii=False, indent=1)
    found = sum(1 for v in items.values() if v["lowest"])
    print(f"updated {found}/{len(items)} items")
    if use_amazon:
        print(f"amazon {sum(1 for v in items.values() if v.get('amazon'))}/{len(items)} items" + (f" (stopped: {amz_dead[:200]})" if amz_dead else ""))
    for e in errors:
        print("ERROR", e, file=sys.stderr)
    # 全件失敗（キー誤りなど）のときはジョブを失敗させて気づけるようにする
    if found == 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
