#!/usr/bin/env python3
"""JDM Auction Radar scraper (one radar per car in cars.py).

Pulls part listings for each car from Yahoo! Auctions Japan (the marketplace that
Buyee, ZenMarket and JDirect all proxy), translates titles to English, converts
JPY to USD, tags each listing, and writes site/listings.json plus thumbnail
sprite sheets in site/thumbs/. Run hourly by GitHub Actions.

Each run sweeps every car, S15 first, then the cars whose data is oldest, so a
run that gets cut short catches up the next hour. Finished data per
car lives in cache/out/ (carried between runs); every run copies all of it into
site/data/ and writes site/cars.json for the picker.

  python scrape.py            S15 + the stalest cars
  python scrape.py --all      every car (first fill)
  python scrape.py --cars s15,r34
"""
import json, os, re, shutil, sys, time, unicodedata, urllib.parse, urllib.request
from cars import CARS, FITS, queries as car_queries
import history
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from io import BytesIO

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")
CACHE = os.path.join(ROOT, "cache")
IMGC = os.path.join(CACHE, "img")
OUT = os.path.join(CACHE, "out")
SEEN = os.path.join(CACHE, "seen")
RUN_BUDGET = 40 * 60  # seconds of updating per run; GitHub stops the job at 55 min
BATCH = 999  # every car, every hour; stalest data first
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"

# Search lists live in cars.py (queries): every car gets the same set.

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
    ("turbo", "Turbo", "engine", ["タービン", "ターボ", "turbo", "t517z", "t518z", "tdo6", "td06", "to4", "gt28", "gt2860", "gt2871", "gtx"]),
    ("ic", "Intercooler / piping", "engine", ["インタークーラー", "パイピング"]),
    ("exhaust", "Exhaust", "engine", ["マフラー", "フロントパイプ", "触媒", "キャタライザー", "センターパイプ", "マフラーアウトレット", "テールパイプ"]),
    ("manifold", "Manifolds", "engine", ["エキマニ", "エキゾーストマニホールド", "インマニ", "インテークマニホールド", "サージタンク"]),
    ("cams", "Cams / valvetrain", "engine", ["カムシャフト", "カム", "バルブスプリング", "ハイカム"]),
    ("fuel", "Injectors / fuel", "engine", ["インジェクター", "燃料ポンプ", "フューエルポンプ", "燃圧", "フューエル"]),
    ("ecu", "ECU / electronics", "engine", ["ecu", "コンピューター", "コンピュータ", "cpu", "rom", "ブーストコントローラー", "ブーコン", "パワーfc", "power fc", "f-con", "エアフロ"]),
    ("cooling", "Radiator / oil cooling", "engine", ["ラジエーター", "ラジエター", "オイルクーラー", "サーモ"]),
    ("actuator", "Actuator / wastegate", "engine", ["アクチュエーター", "アクチュエータ", "ウエストゲート", "ウェストゲート"]),
    ("intake", "Intake", "engine", ["サクション", "エアクリ", "エアクリーナー", "インテーク", "スロットル"]),
    ("engine", "Engine / internals", "engine", ["エンジン", "シリンダーヘッド", "ヘッド", "ブロック", "ピストン", "コンロッド", "クランク"]),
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
    ("TRD", ["trd"]), ("Mugen", ["mugen", "無限"]), ("Spoon", ["spoon", "スプーン"]), ("J's Racing", ["j's racing", "jsレーシング", "ジェイズ"]),
    ("RE Amemiya", ["re雨宮", "雨宮", "amemiya"]), ("Mazdaspeed", ["mazdaspeed", "マツダスピード"]), ("Knight Sports", ["knight sports", "ナイトスポーツ"]),
    ("Ralliart", ["ralliart", "ラリーアート"]), ("STI", ["sti"]), ("Zero Sports", ["zero sports", "ゼロスポーツ"]),
    ("Top Secret", ["top secret", "トップシークレット"]), ("Varis", ["varis", "バリス"]), ("Voltex", ["voltex", "ボルテックス"]),
    ("Feed", ["feed", "フィード"]), ("Toda", ["toda", "戸田"]), ("Rays", ["rays", "レイズ"]), ("Work", ["work wheels", "ワークホイール"]),
    ("Genuine (OEM)", ["日産純正", "トヨタ純正", "ホンダ純正", "マツダ純正", "三菱純正", "スバル純正", "スズキ純正", "純正品", "純正部品", "純正 "]),
]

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


PARTS_CAT, CARS_CAT = 26322, 26360   # Yahoo sections: 自動車、オートバイ > パーツ / 中古車・新車


def search(q, b=1, cat=PARTS_CAT):
    # abatch=2: private sellers only (Yahoo drops store listings before paging, so every result counts)
    url = "https://auctions.yahoo.co.jp/search/search?" + urllib.parse.urlencode({"p": q, "n": 100, "b": b, "auccat": cat, "abatch": 2})
    html = get(url)
    if not html:
        return []
    m = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    return find_listing(json.loads(m.group(1))) or []


TRANSLATE_CAP = 1500   # new titles per run; the rest show in Japanese until a later run
_tstate = {"left": TRANSLATE_CAP, "fails": 0}


def translate(titles, cache):
    todo = [t for t in dict.fromkeys(titles) if t not in cache]
    if _tstate["fails"] >= 2:
        return  # translator is refusing us this run; try again next hour
    todo = todo[:max(0, _tstate["left"])]
    _tstate["left"] -= len(todo)
    chunk = []
    def flush(chunk):
        if _tstate["fails"] >= 2:
            return
        body = urllib.parse.urlencode({"q": "\n".join(chunk)}).encode()
        raw = get("https://translate.googleapis.com/translate_a/single?client=gtx&sl=ja&tl=en&dt=t", data=body, tries=2)
        if not raw:
            _tstate["fails"] += 1
            return
        try:
            out = "".join(seg[0] for seg in json.loads(raw)[0] if seg[0])
        except Exception:
            return
        lines = out.split("\n")
        if len(lines) == len(chunk):
            for jp, en in zip(chunk, lines):
                cache[jp] = en.strip()
        _tstate["fails"] = 0
        time.sleep(1.0)
    size = 0
    for t in todo:
        if chunk and (size + len(t) > 3500 or len(chunk) >= 40):
            flush(chunk); chunk, size = [], 0
        chunk.append(t.replace("\n", " ")); size += len(t)
    if chunk:
        flush(chunk)


def fx_rate():
    """Yen to dollar from open.er-api (checked every run; the source itself refreshes about once a day),
    else the last saved rate."""
    fx = load("fx.json", {"usd": 0.0067, "at": None})
    try:
        d = json.loads(get("https://open.er-api.com/v6/latest/JPY"))
        fx = {"usd": d["rates"]["USD"], "at": datetime.fromtimestamp(d["time_last_update_unix"], timezone.utc)
              .isoformat(timespec="seconds"), "src": "open.er-api"}
        save("fx.json", fx)
    except Exception:
        print("  FX fetch failed, using cached rate", file=sys.stderr)
    return fx


def tag(it, group_hint, car, kind="part"):
    t = norm(it["title"])
    cats = norm(" ".join(c["name"] for c in it.get("categoryPath", [])))
    best = None  # longest matching keyword wins, then earliest position
    for p in PARTS:
        for k in p[3]:
            m = re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) if k.isascii() else (re.search(re.escape(k), t))
            if m and (best is None or (len(k), -m.start()) > best[0]):
                best = ((len(k), -m.start()), p)
    part = best[1] if best and kind == "part" else None
    group = "car" if kind == "car" else (part[2] if part else group_hint)
    brands = []
    for name, keys in BRANDS:
        if name not in brands and any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) if k.isascii() else k in t for k in keys):
            brands.append(name)
    tags = []
    if car["_spec"].search(t): tags.append(car["short"] + " specific")
    for code, label in FITS:
        if label != car["short"] and re.search(r"(?<![0-9])" + code + r"(?![0-9])", t): tags.append(label + " fit")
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
    return (part[0] if part else ("car" if kind == "car" else "other")), group, brands, tags


PHOTO_PREFIX = "https://auc-pctr.c.yimg.jp/i/auctions.c.yimg.jp/images.auctions.yahoo.co.jp/image/"


def photo_url(u):
    """Link to a 480px copy of the listing photo, shortened; the page rebuilds it."""
    if not u:
        return None
    u = re.sub(r"([?&])w=\d+&h=\d+", r"\1w=480&h=480", u.split("&nf_")[0])
    return u[len(PHOTO_PREFIX):] if u.startswith(PHOTO_PREFIX) else u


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


def build_sprites(ids, slug):
    from PIL import Image, ImageOps
    out = os.path.join(SITE, "thumbs", slug)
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


# Engines or gearboxes that sellers file under cars for sale
NOT_A_CAR = re.compile(r"エンジンセット|エンジンのみ|エンジン単体|エンジン本体|ミッションのみ|ミッション単体|タービン|載せ替え用")


def vehicle_owner(it):
    """The car a whole-car listing belongs to: Yahoo's model section must fit, and of the cars that fit,
    the one whose chassis code shows up first in the title wins (an S14 with S15 parts stays an S14)."""
    path = it.get("categoryPath") or []
    model = norm(path[-1]["name"]) if path else ""
    t = norm(it.get("title"))
    best = None
    for c in CARS:
        if not c.get("_model") or not c["_model"].search(model):
            continue
        m = c["_spec"].search(t)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), c)
    return best[1] if best else None


def sweep_car(car, tcache, fx, qcache):
    """Sweep one car. Returns its output dict, or None to keep the previous data."""
    slug = car["slug"]
    rel, bad = car["_rel"], car.get("_bad")
    seen_path = os.path.join(SEEN, slug + ".json")
    try:
        with open(seen_path, encoding="utf-8") as f: seen = json.load(f)
    except Exception:
        seen = {}
    now = time.time()
    items, qhits = {}, {}
    dropped = {"retail": 0, "bulk": 0}
    for q, g in car_queries(car):
        if q in qcache:
            res = qcache[q]
        else:
            res = []
            res = search(q)
            qcache[q] = res
            time.sleep(1.5)
        kept = 0
        for it in res:
            aid = it.get("auctionId")
            if not aid or aid in items:
                continue
            t = norm(it.get("title"))
            cats = " ".join(c["name"] for c in it.get("categoryPath", []))
            if not rel.search(t) or (bad and bad.search(t)) or JUNK.search(t) or JUNK_CATS.search(cats):
                continue
            if (it.get("seller") or {}).get("isStore") or it.get("isShoppingItem") or RETAIL.search(t):
                dropped["retail"] += 1; continue
            if (it.get("startQuantity") or 1) > 1 or BULK.search(t):
                dropped["bulk"] += 1; continue
            items[aid] = dict(it, _group=g, _kind="part")
            kept += 1
        qhits[q] = kept
        print(f"  [{slug}] {q}: {len(res)} found, {kept} kept")
    # whole cars for sale: one search in Yahoo's cars section, private sellers only
    vq = car.get("vq") or car["q"]
    vres = search(vq, cat=CARS_CAT); time.sleep(1.5)
    kept = 0
    for it in vres:
        aid = it.get("auctionId")
        if not aid or aid in items or (it.get("seller") or {}).get("isStore") or it.get("isShoppingItem"):
            continue
        path = it.get("categoryPath") or []
        if not any(c.get("id") == CARS_CAT for c in path) or vehicle_owner(it) is not car or NOT_A_CAR.search(norm(it.get("title"))):
            continue
        items[aid] = dict(it, _group="car", _kind="car")
        kept += 1
    qhits["cars: " + vq] = kept
    print(f"  [{slug}] cars for sale ({vq}): {len(vres)} found, {kept} kept")
    if not items:
        print(f"  [{slug}] no listings fetched; keeping the previous data.", file=sys.stderr)
        return None

    translate([i["title"] for i in sorted(items.values(), key=lambda i: -(i.get("watchCount") or 0))], tcache)
    ids = sorted(items, key=lambda a: items[a].get("endTime", ""))
    pos = {}
    if car.get("sprites"):
        with ThreadPoolExecutor(8) as ex:
            list(ex.map(fetch_img, [(a, i.get("imageUrl")) for a, i in items.items()]))
        pos = build_sprites(ids, slug)

    out = []
    for aid in ids:
        it = items[aid]
        part, group, brands, tags = tag(it, it["_group"], car, it["_kind"])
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
            "img": pos.get(aid), "photo": photo_url(it.get("imageUrl")), "first": seen[aid], "kind": it["_kind"],
        })
    # forget this car's listings not seen for 10 days (and the S15's cached photos)
    for a in list(seen):
        if a not in items and now - seen[a] > 10 * 86400:
            seen.pop(a, None)
            if car.get("sprites"):
                try: os.remove(os.path.join(IMGC, a + ".jpg"))
                except OSError: pass
    with open(seen_path, "w", encoding="utf-8") as f: json.dump(seen, f)

    meta = {"car": slug, "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fx": fx["usd"], "fxAt": fx["at"],
            "count": len(out), "queries": qhits, "dropped": dropped,
            "parts": [{"key": p[0], "label": p[1], "group": p[2]} for p in PARTS] + [{"key": "other", "label": "Other", "group": "other"},
                                                                                {"key": "car", "label": "Car for sale", "group": "car"}]}
    data = {"meta": meta, "items": out}
    with open(os.path.join(OUT, slug + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return data


def updated_at(slug):
    try:
        with open(os.path.join(OUT, slug + ".json"), encoding="utf-8") as f:
            return json.load(f)["meta"]["updated"]
    except Exception:
        return ""


try:  # chosen photo per car (site/covers/<slug>.jpg) with its author, licence and source page
    with open(os.path.join(SITE, "covers", "credits.json"), encoding="utf-8") as f:
        COVERS = json.load(f)
except Exception:
    COVERS = {}


def publish():
    """Copy every car's latest data into site/ and write the picker index."""
    dd = os.path.join(SITE, "data")
    os.makedirs(dd, exist_ok=True)
    index = []
    for car in CARS:
        slug, src = car["slug"], os.path.join(OUT, car["slug"] + ".json")
        entry = {k: car.get(k) for k in ("slug", "name", "maker", "short", "years", "engine", "us")}
        entry.update(count=0, live=0, updated=None, cover=None, hourly=True)
        credit = COVERS.get(slug)
        if os.path.exists(src):
            shutil.copyfile(src, os.path.join(dd, slug + ".json"))
            with open(src, encoding="utf-8") as f: d = json.load(f)
            nowiso = datetime.now(timezone.utc).isoformat()
            live = [i for i in d["items"] if (i.get("end") or "") and datetime.fromisoformat(i["end"]) > datetime.now(timezone.utc)]
            top = max(live or d["items"], key=lambda i: (bool(i.get("photo")), i.get("part") in ("fullkit", "front", "rear", "side", "hood", "wing"), i.get("watch", 0)), default=None)
            entry.update(count=d["meta"]["count"], live=len(live), updated=d["meta"]["updated"],
                         cover=top.get("photo") if top else None)
        if credit and os.path.exists(os.path.join(SITE, "covers", slug + ".jpg")):
            entry.update(cover="covers/" + slug + ".jpg", credit=credit)
        index.append(entry)
    with open(os.path.join(SITE, "cars.json"), "w", encoding="utf-8") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "fx": load("fx.json", {"usd": 0.0067, "at": None}), "cars": index}, f,
                  ensure_ascii=False, separators=(",", ":"))


def main():
    os.makedirs(IMGC, exist_ok=True); os.makedirs(OUT, exist_ok=True); os.makedirs(SEEN, exist_ok=True)
    # one-time move of the old single-car files
    if os.path.exists(os.path.join(CACHE, "seen.json")) and not os.path.exists(os.path.join(SEEN, "s15.json")):
        shutil.move(os.path.join(CACHE, "seen.json"), os.path.join(SEEN, "s15.json"))
    for car in CARS:
        car["_rel"] = re.compile(car["rel"]); car["_spec"] = re.compile(car.get("spec") or car["rel"])
        car["_bad"] = re.compile(car["bad"]) if car.get("bad") else None
        car["_model"] = re.compile(car["model"]) if car.get("model") else None
    args = sys.argv[1:]
    if "--all" in args:
        todo = list(CARS)
    elif "--cars" in args:
        want = args[args.index("--cars") + 1].split(",")
        todo = [c for c in CARS if c["slug"] in want]
    else:
        rest = sorted((c for c in CARS if not c.get("hourly")), key=lambda c: updated_at(c["slug"]))
        todo = [c for c in CARS if c.get("hourly")] + rest[:BATCH]
    print("Sweeping:", ", ".join(c["slug"] for c in todo))

    tcache = load("translations.json", {})
    fx = fx_rate()
    qcache, ok, start = {}, 0, time.time()
    for n, car in enumerate(todo):
        if time.time() - start > RUN_BUDGET:  # leave time to publish; the rest go first next hour
            print(f"Time budget used: {len(todo) - n} cars wait for the next run")
            break
        t0 = time.time()
        try:
            d = sweep_car(car, tcache, fx, qcache)
        except Exception as e:  # one bad car must not sink the run
            print(f"  [{car['slug']}] failed: {e}", file=sys.stderr); d = None
        save("translations.json", tcache)
        if d:
            ok += 1
            print(f"[{car['slug']}] {d['meta']['count']} listings in {time.time() - t0:.0f}s")
    publish()
    if time.time() - start < RUN_BUDGET:  # a slow run skips this; the cars stay due for the next one
        history.hourly(CARS, until=start + 46 * 60)  # GitHub stops the job at 55 min
    if not any(os.path.exists(os.path.join(OUT, c["slug"] + ".json")) for c in CARS):
        print("No data for any car.", file=sys.stderr); sys.exit(1)
    print(f"Done: {ok}/{len(todo)} cars updated, 1 JPY = {fx['usd']} USD")


if __name__ == "__main__":
    main()
