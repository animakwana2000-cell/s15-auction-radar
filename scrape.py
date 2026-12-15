#!/usr/bin/env python3
"""S15 Auction Radar scraper.

Pulls S15 / SR20 part listings from Yahoo! Auctions Japan (the marketplace that
Buyee, ZenMarket and JDirect all proxy), translates titles to English, converts
JPY to USD, tags each listing, and writes site/listings.json plus thumbnail
sprite sheets in site/thumbs/. Run hourly by launchd (see run.sh).
"""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")
CACHE = os.path.join(ROOT, "cache")
IMGC = os.path.join(CACHE, "img")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

# (search query, default group). Body kits and SR20 first: they're the priority.
QUERIES = [
    ("S15 326POWER", "aero"), ("S15 326パワー", "aero"),
    ("S15 エアロ", "aero"), ("S15 フルエアロ", "aero"),
    ("S15 フロントバンパー", "aero"), ("S15 サイドステップ", "aero"),
    ("S15 リアバンパー", "aero"), ("S15 ボンネット", "aero"),
    ("S15 オーバーフェンダー", "aero"), ("S15 フェンダー", "aero"),
    ("S15 GTウイング", "aero"), ("S15 リアウイング", "aero"),
    ("S15 ヘッドライト", "aero"), ("S15 テールランプ", "aero"),
    ("SR20DET タービン", "sr20"), ("SR20 インタークーラー", "sr20"),
    ("SR20 カムシャフト", "sr20"), ("SR20 インジェクター", "sr20"),
    ("SR20 エキマニ", "sr20"), ("SR20 アクチュエーター", "sr20"),
    ("SR20 ECU", "sr20"), ("S15 コンピューター", "sr20"),
    ("S15 マフラー", "sr20"), ("SR20 ラジエーター", "sr20"),
    ("SR20 オイルクーラー", "sr20"), ("SR20DET エンジン", "sr20"),
    ("SR20 燃料ポンプ", "sr20"), ("SR20 サクション", "sr20"),
    ("S15 車高調", "chassis"), ("S15 キャンバー", "chassis"),
    ("S15 アーム", "chassis"), ("S15 ドライブシャフト", "chassis"),
    ("S15 LSD", "chassis"), ("S15 クラッチ", "chassis"),
    ("S15 ブレーキ", "chassis"), ("S15 ナックル", "chassis"),
    ("S15 メーター", "interior"), ("S15 内装", "interior"),
]

# Part types: key, label, group, Japanese/English keywords (matched on NFKC, lowercased title)
PARTS = [
    ("fullkit", "Full aero kit", "aero", ["フルエアロ", "エアロセット", "3点セット", "エアロキット", "フルキット", "body kit", "スーパーシルエット"]),
    ("front", "Front bumper / lip", "aero", ["フロントバンパー", "フロント バンパー", "フロントスポイラー", "フロントリップ", "リップ", "ハーフスポイラー", "アンダースポイラー"]),
    ("side", "Side skirts", "aero", ["サイドステップ", "サイドスカート", "サイド ステップ"]),
    ("rear", "Rear bumper / diffuser", "aero", ["リアバンパー", "リヤバンパー", "リア バンパー", "ディフューザー", "リアアンダー", "リヤアンダー"]),
    ("hood", "Hood / bonnet", "aero", ["ボンネット", "フード"]),
    ("fender", "Fenders / widebody", "aero", ["フェンダー", "ワイドボディ", "ブリスター"]),
    ("wing", "Wing / spoiler", "aero", ["ウイング", "ウィング", "リアスポイラー", "リヤスポイラー", "トランクスポイラー", "gtウイング"]),
    ("canard", "Canards / splitter", "aero", ["カナード", "スプリッター"]),
    ("lights", "Lights", "aero", ["ヘッドライト", "ヘッドランプ", "テールランプ", "テールライト", "フォグ", "ウインカー", "テールレンズ"]),
    ("mirror", "Mirrors", "aero", ["ミラー"]),
    ("turbo", "Turbo", "sr20", ["タービン", "ターボ", "turbo", "t517z", "t518z", "tdo6", "td06", "to4", "gt28", "gt2860", "gt2871", "gtx"]),
    ("ic", "Intercooler / piping", "sr20", ["インタークーラー", "パイピング"]),
    ("exhaust", "Exhaust", "sr20", ["マフラー", "フロントパイプ", "触媒", "キャタライザー", "センターパイプ", "マフラーアウトレット", "テールパイプ"]),
    ("manifold", "Manifolds", "sr20", ["エキマニ", "エキゾーストマニホールド", "インマニ", "インテークマニホールド", "サージタンク"]),
    ("cams", "Cams / valvetrain", "sr20", ["カムシャフト", "カム", "バルブスプリング", "ハイカム"]),
    ("fuel", "Injectors / fuel", "sr20", ["インジェクター", "燃料ポンプ", "フューエルポンプ", "燃圧", "フューエル"]),
    ("ecu", "ECU / electronics", "sr20", ["ecu", "コンピューター", "コンピュータ", "cpu", "rom", "ブーストコントローラー", "ブーコン", "パワーfc", "power fc", "f-con", "エアフロ"]),
    ("cooling", "Radiator / oil cooling", "sr20", ["ラジエーター", "ラジエター", "オイルクーラー", "サーモ"]),
    ("actuator", "Actuator / wastegate", "sr20", ["アクチュエーター", "アクチュエータ", "ウエストゲート", "ウェストゲート"]),
    ("intake", "Intake", "sr20", ["サクション", "エアクリ", "エアクリーナー", "インテーク", "スロットル"]),
    ("engine", "Engine / internals", "sr20", ["エンジン", "シリンダーヘッド", "ヘッド", "ブロック", "ピストン", "コンロッド", "クランク"]),
    ("coilover", "Coilovers", "chassis", ["車高調", "サスペンション", "ショック", "ダンパー"]),
    ("arms", "Arms / camber", "chassis", ["アーム", "キャンバー", "テンションロッド", "トーコン", "ピロ"]),
    ("axle", "Axles / driveshafts", "chassis", ["ドライブシャフト", "ドラシャ", "プロペラシャフト"]),
    ("diff", "Diff / LSD", "chassis", ["lsd", "デフ"]),
    ("clutch", "Clutch / flywheel", "chassis", ["クラッチ", "フライホイール"]),
    ("brakes", "Brakes", "chassis", ["ブレーキ", "キャリパー", "ローター", "パッド"]),
    ("knuckle", "Knuckles / angle", "chassis", ["ナックル", "切れ角"]),
    ("gauges", "Gauges / meters", "interior", ["メーター", "ブースト計", "油温計", "油圧計"]),
    ("seat", "Seats", "interior", ["シート", "バケット"]),
    ("wheel", "Steering / shifter", "interior", ["ステアリング", "ハンドル", "シフトノブ", "ボス"]),
    ("trim", "Interior trim", "interior", ["内装", "パネル", "ダッシュ", "トリム"]),
]

BRANDS = [
    ("326POWER", ["326power", "326パワー", "326 power", "三二六"]),
    ("URAS", ["uras", "ユーラス"]), ("D-MAX", ["d-max", "dmax", "ディーマックス"]),
    ("Origin Labo", ["origin", "オリジン"]), ("BN Sports", ["bnスポーツ", "bn sports", "bn-sports", "bnsports"]),
    ("C-West", ["c-west", "cwest", "シーウエスト", "シーウェスト"]), ("Vertex", ["vertex", "ベルテックス"]),
    ("GP Sports", ["gpスポーツ", "gp sports", "g-sonic", "gsonic"]), ("Kazama", ["kazama", "風間", "カザマ"]),
    ("Nismo", ["nismo", "ニスモ"]), ("Impul", ["impul", "インパル"]), ("Do-Luck", ["do-luck", "doluck", "ドゥーラック"]),
    ("Garage Mak", ["garage mak", "ガレージマック", "mak"]), ("Rocket Bunny / Pandem", ["rocket bunny", "ロケットバニー", "pandem", "パンデム"]),
    ("Bomex", ["bomex", "ボメックス"]), ("Border", ["border", "ボーダー"]), ("ChargeSpeed", ["chargespeed", "チャージスピード"]),
    ("Car Modify Wonder", ["wonder", "ワンダー"]), ("Abflug", ["abflug", "アブフラグ"]), ("Liberty Walk", ["liberty walk", "リバティウォーク", "lbワークス"]),
    ("M Sports", ["m sports", "mスポーツ", "m-sports"]), ("INGS", ["ings", "イングス"]),
    ("HKS", ["hks"]), ("Tomei", ["tomei", "東名"]), ("GReddy / Trust", ["greddy", "グレッディ", "trust", "トラスト"]),
    ("A'PEXi", ["apexi", "apex", "アペックス"]), ("Blitz", ["blitz", "ブリッツ"]), ("Garrett", ["garrett", "ギャレット"]),
    ("JUN", ["jun auto", "ジュン"]), ("Kakimoto", ["kakimoto", "柿本"]), ("Fujitsubo", ["fujitsubo", "フジツボ"]),
    ("Cusco", ["cusco", "クスコ"]), ("Ikeya Formula", ["ikeya", "イケヤ"]), ("TEIN", ["tein", "テイン"]),
    ("BC Racing", ["bc racing", "bcレーシング"]), ("Öhlins", ["ohlins", "オーリンズ"]), ("Endless", ["endless", "エンドレス"]),
    ("Exedy", ["exedy", "エクセディ"]), ("OS Giken", ["os技研", "osgiken", "os giken"]), ("Koyo", ["koyo", "コーヨー"]),
    ("SARD", ["sard", "サード"]), ("Defi", ["defi", "デフィ"]), ("Tomei", ["tomei"]), ("Kansai Service", ["関西サービス", "kansai"]),
    ("Nissan genuine", ["日産純正", "純正品", "nissan純正", "純正部品", "純正 "]),
]

RELEVANT = re.compile(r"s15|シルビア|silvia|sr20|ｓ１５")
JUNK = re.compile(r"ミニカー|トミカ|プラモ|ラジコン|1/24|1/43|1/64|1/18|1/10|ホットウィール|カタログ|雑誌|キーホルダー|tシャツ|ステッカー|ポスター|dvd|トレカ|フィギュア|リヤカー|ヨコモ|タミヤ|ボディ\s*rc")
JUNK_CATS = re.compile(r"おもちゃ|ホビー|本、雑誌|車体|コミック|アンティーク")
# Retail: Yahoo stores, plus resellers posing as individuals (warranty, same-day shipping, in stock, generic new)
RETAIL = re.compile(r"業者出品|ストア出品|在庫あり|在庫有|即納|即日発送|当日発送|保証付|保証あり|1年保証|6ヶ月保証|新品\s*汎用|汎用品|社外新品|互換品|メーカー直送|全国送料無料|新品未使用多数")
# Bulk: mixed lots and multi-quantity stock (a matched set like "4 injectors" or "L+R pair" is fine)
BULK = re.compile(r"まとめ|大量|詰め合わせ|ロット|在庫処分|色々|いろいろ|セット売り|部品取り車|おまとめ|福袋")
COND = {"NEW": "New", "USED10": "Like new", "USED20": "Light use", "USED40": "Used", "USED60": "Scratched", "USED80": "Worn", "BAD": "Poor / junk"}


def norm(s):
    return unicodedata.normalize("NFKC", s or "").lower()


def get(url, data=None, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept-Language": "ja,en;q=0.8"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except Exception as e:
            if i == tries - 1:
                print("  fetch failed:", url[:90], e, file=sys.stderr)
                return None
            time.sleep(2 + i * 3)


def load(name, default):
    try:
        with open(os.path.join(CACHE, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def save(name, obj):
    with open(os.path.join(CACHE, name), "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False)


def find_listing(o):
    if isinstance(o, dict):
        l = o.get("listing")
        if isinstance(l, dict) and isinstance(l.get("items"), list):
            return l["items"]
        for v in o.values():
            r = find_listing(v)
            if r is not None:
                return r
    elif isinstance(o, list):
        for v in o:
            r = find_listing(v)
            if r is not None:
                return r
    return None


def search(q, b=1):
    url = "https://auctions.yahoo.co.jp/search/search?" + urllib.parse.urlencode({"p": q, "n": 100, "b": b})
    html = get(url)
    if not html:
        return []
    m = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    return find_listing(json.loads(m.group(1))) or []


def translate(titles, cache):
    todo = [t for t in dict.fromkeys(titles) if t not in cache]
    chunk = []
    def flush(chunk):
        body = urllib.parse.urlencode({"q": "\n".join(chunk)}).encode()
        raw = get("https://translate.googleapis.com/translate_a/single?client=gtx&sl=ja&tl=en&dt=t", data=body)
        if not raw:
            return
        try:
            out = "".join(seg[0] for seg in json.loads(raw)[0] if seg[0])
        except Exception:
            return
        lines = out.split("\n")
        if len(lines) == len(chunk):
            for jp, en in zip(chunk, lines):
                cache[jp] = en.strip()
        time.sleep(0.4)
    size = 0
    for t in todo:
        if chunk and (size + len(t) > 3500 or len(chunk) >= 40):
            flush(chunk); chunk, size = [], 0
        chunk.append(t.replace("\n", " ")); size += len(t)
    if chunk:
        flush(chunk)


def fx_rate():
    raw = get("https://open.er-api.com/v6/latest/JPY")
    fx = load("fx.json", {"usd": 0.0067, "at": None})
    try:
        d = json.loads(raw)
        fx = {"usd": d["rates"]["USD"], "at": d["time_last_update_utc"]}
        save("fx.json", fx)
    except Exception:
        print("  FX fetch failed, using cached rate", file=sys.stderr)
    return fx


def tag(it, group_hint):
    t = norm(it["title"])
    cats = norm(" ".join(c["name"] for c in it.get("categoryPath", [])))
    best = None  # longest matching keyword wins, then earliest position
    for p in PARTS:
        for k in p[3]:
            m = re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) if k.isascii() else (re.search(re.escape(k), t))
            if m and (best is None or (len(k), -m.start()) > best[0]):
                best = ((len(k), -m.start()), p)
    part = best[1] if best else None
    group = part[2] if part else group_hint
    brands = []
    for name, keys in BRANDS:
        if name not in brands and any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) if k.isascii() else k in t for k in keys):
            brands.append(name)
    tags = []
    if "s15" in t: tags.append("S15 specific")
    for chassis in ("s14", "s13", "180sx", "r34", "a31", "c34"):
        if chassis in t: tags.append(chassis.upper() + " fit")
    if "sr20" in t: tags.append("SR20")
    if "カーボン" in t or "carbon" in t or "cfrp" in t: tags.append("Carbon")
    if "frp" in t and "cfrp" not in t: tags.append("FRP")
    if "ウレタン" in t: tags.append("Urethane")
    if "未塗装" in t: tags.append("Unpainted")
    if "未使用" in t: tags.append("Unused")
    if "加工" in t: tags.append("Modified")
    if "補修" in t or "割れ" in t or "破損" in t: tags.append("Needs repair")
    if "ジャンク" in t: tags.append("Junk / for parts")
    if "左右" in t: tags.append("Pair (L+R)")
    if "ワイド" in t: tags.append("Wide")
    if "ドリフト" in t: tags.append("Drift")
    if "spec r" in t or "specr" in t or "スペックr" in t: tags.append("Spec-R")
    if "オートマ" in t or "at車" in t: tags.append("AT")
    if it.get("isFreeShipping"): tags.append("Free JP shipping")
    if it.get("isFleamarketItem"): tags.append("Flea market")
    if it.get("bidCount", 0) == 0: tags.append("No bids")
    return (part[0] if part else "other"), group, brands, tags


def thumb_url(u):
    return re.sub(r"([?&])w=\d+&h=\d+", r"\1w=160&h=160", u or "")


def fetch_img(job):
    aid, url = job
    path = os.path.join(IMGC, aid + ".jpg")
    if os.path.exists(path) or not url:
        return
    raw = get(thumb_url(url), tries=2)
    if raw:
        with open(path, "wb") as f:
            f.write(raw)


def build_sprites(ids):
    from PIL import Image, ImageOps
    out = os.path.join(SITE, "thumbs")
    os.makedirs(out, exist_ok=True)
    for f in os.listdir(out):
        os.remove(os.path.join(out, f))
    cell, cols = 120, 10
    pos = {}
    have = [a for a in ids if os.path.exists(os.path.join(IMGC, a + ".jpg"))]
    for s in range(0, len(have), cols * cols):
        group = have[s:s + cols * cols]
        rows = (len(group) + cols - 1) // cols
        sheet = Image.new("RGB", (cell * cols, cell * rows), (30, 30, 30))
        for i, a in enumerate(group):
            try:
                im = Image.open(os.path.join(IMGC, a + ".jpg")).convert("RGB")
                im = ImageOps.fit(im, (cell, cell))
                sheet.paste(im, ((i % cols) * cell, (i // cols) * cell))
                pos[a] = [s // (cols * cols), i, rows]
            except Exception:
                pass
        sheet.save(os.path.join(out, f"s{s // (cols * cols)}.jpg"), "JPEG", quality=72, optimize=True)
    return pos


def main():
    os.makedirs(IMGC, exist_ok=True); os.makedirs(SITE, exist_ok=True)
    now = time.time()
    seen = load("seen.json", {})
    tcache = load("translations.json", {})
    items, qhits = {}, {}
    dropped = {"retail": 0, "bulk": 0}
    for q, g in QUERIES:
        res = []
        for page in range(2 if g == "aero" else 1):  # body kits get a deeper look
            got = search(q, 1 + page * 100)
            res += got
            if len(got) < 100:
                break
            time.sleep(1.5)
        kept = 0
        for it in res:
            aid = it.get("auctionId")
            if not aid or aid in items:
                continue
            t = norm(it.get("title"))
            cats = " ".join(c["name"] for c in it.get("categoryPath", []))
            if not RELEVANT.search(t) or JUNK.search(t) or JUNK_CATS.search(cats):
                continue
            if (it.get("seller") or {}).get("isStore") or it.get("isShoppingItem") or RETAIL.search(t):
                dropped["retail"] += 1; continue
            if (it.get("startQuantity") or 1) > 1 or BULK.search(t):
                dropped["bulk"] += 1; continue
            it["_group"] = g
            items[aid] = it
            kept += 1
        qhits[q] = kept
        print(f"{q}: {len(res)} found, {kept} new kept")
        time.sleep(1.5)
    if not items:
        print("No listings fetched; keeping the previous data.", file=sys.stderr)
        sys.exit(1)

    translate([i["title"] for i in items.values()], tcache)
    save("translations.json", tcache)
    fx = fx_rate()

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(fetch_img, [(a, i.get("imageUrl")) for a, i in items.items()]))
    ids = sorted(items, key=lambda a: items[a].get("endTime", ""))
    pos = build_sprites(ids)

    out = []
    for aid in ids:
        it = items[aid]
        part, group, brands, tags = tag(it, it["_group"])
        seen.setdefault(aid, now)
        sel = it.get("seller") or {}
        out.append({
            "id": aid, "jp": it["title"], "en": tcache.get(it["title"], ""),
            "price": it.get("price"), "buy": it.get("buyNowPrice") or None, "start": it.get("initPriceNoTax"),
            "bids": it.get("bidCount", 0), "watch": it.get("watchCount", 0),
            "end": it.get("endTime"), "listed": it.get("startTime"), "fixed": bool(it.get("isFixedPrice")),
            "ship": it.get("currentPriceShippingFee") if it.get("hasShippingFee") else 0,
            "free": bool(it.get("isFreeShipping")), "cond": COND.get(it.get("itemCondition"), it.get("itemCondition") or ""),
            "store": bool(sel.get("isStore")), "rating": sel.get("goodRating"), "flea": bool(it.get("isFleamarketItem")),
            "cat": (it.get("category") or {}).get("name"), "part": part, "group": group, "brands": brands, "tags": tags,
            "img": pos.get(aid), "first": seen[aid],
        })
    # forget listings not seen for 10 days, and their thumbnails
    live = set(items)
    for a in list(seen):
        if a not in live and now - seen[a] > 10 * 86400:
            seen.pop(a, None)
            try: os.remove(os.path.join(IMGC, a + ".jpg"))
            except OSError: pass
    save("seen.json", seen)

    meta = {"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fx": fx["usd"], "fxAt": fx["at"],
            "count": len(out), "queries": qhits, "dropped": dropped,
            "parts": [{"key": p[0], "label": p[1], "group": p[2]} for p in PARTS] + [{"key": "other", "label": "Other", "group": "other"}]}
    with open(os.path.join(SITE, "listings.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "items": out}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Dropped {dropped['retail']} retail and {dropped['bulk']} bulk. Wrote {len(out)} listings, {len(pos)} thumbnails, 1 JPY = {fx['usd']} USD")


if __name__ == "__main__":
    main()
