#!/usr/bin/env python3
"""RAKU price history: closing prices only, one row per sold auction (status 'sold').

  hourly run  -> record_closings()   each car's new sales, checked about once a day
  by hand     -> python3 history.py collect s15   180 days of sales for the collector brands

Running bids are never saved. Rows with status 'live' are leftovers from Dec 30, 2026 to Jan 1, 2027,
when the last seen bid was stored; reports ignore them, and a lot that sells is overwritten as 'sold'.

Nothing is filtered out when saving: stores, bulk lots and multi-car titles are flagged instead,
because a store sale still proves a part changed hands. Reports filter in SQL.
"""
import json, os, re, shutil, sqlite3, sys, time, urllib.parse
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(ROOT, "cache", "history.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS lots(
  id TEXT NOT NULL, car TEXT NOT NULL, title TEXT NOT NULL, status TEXT NOT NULL,
  price INTEGER, start_price INTEGER, buy_now INTEGER, bids INTEGER, watchers INTEGER, views INTEGER,
  end_time TEXT, cond TEXT, category TEXT, part TEXT, brands TEXT, photo TEXT,
  is_store INTEGER, retail INTEGER, bulk INTEGER, junk INTEGER, chassis INTEGER,
  first_seen TEXT, last_seen TEXT, PRIMARY KEY(id, car));
CREATE INDEX IF NOT EXISTS lots_car ON lots(car, status, part);
CREATE TABLE IF NOT EXISTS pages(
  car TEXT, query TEXT, b INTEGER, got INTEGER, total INTEGER, at TEXT, PRIMARY KEY(car, query, b));
CREATE TABLE IF NOT EXISTS closings(car TEXT PRIMARY KEY, newest TEXT, checked TEXT);
CREATE TABLE IF NOT EXISTS backfill(car TEXT PRIMARY KEY, next INTEGER, done INTEGER);
"""
COLS = ("id car title status price start_price buy_now bids watchers views end_time cond category part brands photo "
        "is_store retail bulk junk chassis first_seen last_seen").split()
# A sold row is final: a later live sighting must not turn it back.
UPSERT = (f"INSERT INTO lots({','.join(COLS)}) VALUES({','.join('?' * len(COLS))}) ON CONFLICT(id,car) DO UPDATE SET "
          + ",".join(f"{c}=excluded.{c}" for c in COLS if c not in ("id", "car", "first_seen", "watchers", "views"))
          + ",watchers=MAX(COALESCE(lots.watchers,0),COALESCE(excluded.watchers,0))"
          + ",views=MAX(COALESCE(lots.views,0),COALESCE(excluded.views,0))"
          + " WHERE NOT (lots.status='sold' AND excluded.status='live')")
CODES = re.compile(r"(?<![a-z0-9])(?:r?p?s1[345]|180sx|b?c?n?r3[2345]|[ac]3[1-6]|z3[2-4]|y3[34]|jzx\d+|ae86|fd3s|fc3s|wc34|er34|hcr32)(?![0-9])")


# Collector brands: spellings to search on Yahoo, and the pattern that proves the brand in a title.
# Kept apart from scrape.BRANDS, where some keys are everyday words (work, feed, trust, border).
COLLECTORS = {
    "Nismo": (["ニスモ", "NISMO"], r"nismo|ニスモ"),
    "Autech": (["オーテック", "AUTECH"], r"autech|オーテック"),
    "Vertex": (["VERTEX", "ベルテックス"], r"vertex|ベルテックス"),
    "BN Sports": (["BNスポーツ", "BN-SPORTS"], r"bn ?-?sports|bn ?スポーツ"),
    "C-West": (["C-WEST", "シーウエスト"], r"c-?west|シーウ[エェ]スト"),
    "URAS": (["URAS", "ユーラス"], r"(?<![a-z])uras|ユーラス"),
    "326POWER": (["326POWER", "326パワー"], r"326 ?(power|パワー)"),
    "D-MAX": (["D-MAX", "DMAX"], r"d-?max"),
    "Top Secret": (["トップシークレット", "TOP SECRET"], r"top ?secret|トップシークレット"),
    "Mine's": (["マインズ"], r"mine'?s(?![a-z])|マインズ"),
    "Tommykaira": (["トミーカイラ", "TOMMYKAIRA"], r"tommy ?kaira|トミーカイラ"),
    "Garage Mak": (["ガレージマック", "GARAGE MAK"], r"garage ?mak|ガレージマック"),
    "GP Sports": (["GPスポーツ", "G-SONIC"], r"gp ?-?sports|gp ?スポーツ|g-?sonic"),
    "Kazama": (["カザマ", "KAZAMA"], r"kazama|カザマ|風間"),
    "ChargeSpeed": (["チャージスピード", "CHARGESPEED"], r"charge ?speed|チャージスピード"),
    "INGS": (["イングス", "INGS"], r"(?<![a-z])ings(?![a-z])|イングス"),
    "Do-Luck": (["DO-LUCK", "ドゥーラック"], r"do-?luck|ドゥーラック"),
    "Impul": (["インパル", "IMPUL"], r"(?<![a-z])impul(?![a-z])|インパル"),
}
# Known-common searches: if the report calls these rare, the matching is broken, not the market.
CONTROLS = ["純正 テールランプ", "HKS マフラー"]
# Words sellers use for collector parts: discontinued, period-correct, rare. A seller's claim, not proof.
CLAIMS = ["絶版", "廃盤", "当時物", "希少", "製造廃止"]
# Documented discontinued or limited S15 parts, each checked on the linked page (2026-12-30).
# find: what a sold title must match. JUN's name is short, so it must stand alone.
CATALOG = {"s15": [
    dict(part="JUN front lip spoiler (FRP)", no="8001W-N003", why="Discontinued, says JUN's own catalog",
         url="https://junauto.co.jp/products/exterior/silvia_s15/index.en.html", find=r"(?<![a-z])jun(?![a-z]).*(リップ|スポイラー)|8001w-?n003", search=["JUN"]),
    dict(part="JUN aero hood (FRP)", no="8006W-N007", why="Discontinued, says JUN's own catalog",
         url="https://junauto.co.jp/products/exterior/silvia_s15/index.en.html", find=r"(?<![a-z])jun(?![a-z]).*ボンネット|8006w-?n007", search=[]),
    dict(part="JUN rear GT wing (FRP)", no="8004W-N005", why="Discontinued, says JUN's own catalog",
         url="https://junauto.co.jp/products/exterior/silvia_s15/index.en.html", find=r"(?<![a-z])jun(?![a-z]).*(ウイング|ウィング)|8004w-?n005", search=[]),
    dict(part="Factory rear valance set (Spec-R Aero)", no="", why="Discontinued, says a US Nissan parts dealer",
         url="https://nizmopartsplug.com/products/s15-silvia-oem-rear-valance-kit", find=r"^(?!.*(形状|純正(タイプ|風|ルック)|s ?14|s ?13|社外)).*(純正.*(リア|リヤ) ?(アンダー|バランス|スパッツ)|(リア|リヤ) ?(アンダー|スパッツ).*純正)", search=["純正 リアアンダー", "純正 リヤアンダー"]),
    dict(part="Nismo combination meter", no="24810-RNS51", why="Limited-run reissue announced in August 2022",
         url="https://kuruma-news.jp/post/548014", find=r"24810-?rns51|(nismo|ニスモ).*(フルスケール|コンビネーション|280 ?km|スピード) ?/?h? ?(メーター)?", search=[]),
]}


def connect(path=DB):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def row(it, car, status, now):
    import scrape as S
    t = S.norm(it.get("title"))
    etc = dict(p.split("=", 1) for p in (it.get("etc") or "").split(",") if "=" in p)
    num = lambda v: int(v) if str(v or "").isdigit() else None
    path = it.get("categoryPath") or []
    kind = "car" if any(c.get("id") == S.CARS_CAT for c in path) else "part"
    part = S.tag(it, "other", car, kind)[0]
    brands = [n for n, (_, rx) in COLLECTORS.items() if re.search(rx, t)]
    sel = it.get("seller") or {}
    return (it["auctionId"], car["slug"], it.get("title") or "", status, it.get("price"), it.get("initPriceNoTax"),
            it.get("buyNowPrice") or None, it.get("bidCount") or 0, it.get("watchCount") or num(etc.get("w")), num(etc.get("pv")),
            it.get("endTime"), it.get("itemCondition"), " > ".join(c["name"] for c in path[2:]), part, "|".join(brands),
            S.photo_url(it.get("imageUrl")), int(bool(sel.get("isStore") or it.get("isShoppingItem"))), int(bool(S.RETAIL.search(t))),
            int(bool(S.BULK.search(t)) or (it.get("startQuantity") or 1) > 1), int(bool(S.JUNK.search(t))),
            len(set(CODES.findall(t))), now, now)


def record(items, car, status, path=DB):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con = connect(path)
    try:
        with con:  # one transaction
            con.executemany(UPSERT, [row(i, car, status, now) for i in items if i.get("auctionId")])
    finally:
        con.close()


def sold_page(q, b):
    import scrape as S
    u = "https://auctions.yahoo.co.jp/closedsearch/closedsearch?" + urllib.parse.urlencode(
        {"p": q, "va": q, "b": b, "auccat": S.PARTS_CAT})
    html = S.get(u)
    m = re.search(rb'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html or b"", re.S)
    if not m:
        return None, None
    L = json.loads(m.group(1))["props"]["pageProps"]["initialState"]["search"]["items"]["listing"]
    return L.get("items") or [], L.get("totalResultsAvailable")


def new_sales(car, pages=8, delay=3.0, path=DB):
    """Save one car's sales since the last check. Yahoo lists sales newest first."""
    import scrape as S
    con = connect(path)
    last = (con.execute("SELECT newest FROM closings WHERE car=?", (car["slug"],)).fetchone() or [None])[0]
    con.close()
    # Look 6 hours further back than last time, in case a sale was listed late
    stop = datetime.fromisoformat(last) - timedelta(hours=6) if last else None
    rel, bad = re.compile(car["rel"]), re.compile(car["bad"]) if car.get("bad") else None
    newest, saved, caught_up = last, 0, False
    for n in range(pages):
        items, total = sold_page(car["q"], 1 + 50 * n)
        if items is None:
            raise RuntimeError("sold listings did not load")  # 'newest' stays put, so the next try covers the gap
        ends = [datetime.fromisoformat(i["endTime"]) for i in items if i.get("endTime")]
        keep = [i for i in items if rel.search(S.norm(i.get("title"))) and not (bad and bad.search(S.norm(i.get("title"))))]
        record(keep, car, "sold", path); saved += len(keep)
        if n == 0 and ends: newest = max(ends).isoformat()
        if not items or 50 * (n + 1) >= (total or 0) or (stop and ends and min(ends) < stop):
            caught_up = True; break
        time.sleep(delay)
    if last and not caught_up:
        print(f"  [{car['slug']}] more than {50 * pages} sales since the last check; some were missed", file=sys.stderr)
    con = connect(path)
    with con: con.execute("INSERT OR REPLACE INTO closings VALUES(?,?,?)", (car["slug"], newest, datetime.now(timezone.utc).isoformat(timespec="seconds")))
    con.close()
    return saved


DEEPEST = 15000  # Yahoo refuses pages past this many sales


def fill_back(cars, pages=40, until=None, delay=3.0, path=DB):
    """Older sales, a few pages an hour, until each car has everything Yahoo still shows (180 days).
    New sales push old ones deeper, so carrying on from the last page can repeat lots but never skip any."""
    con = connect(path)
    st = {c: (b, d) for c, b, d in con.execute("SELECT car, next, done FROM backfill")}
    con.close()
    touched = set()
    for car in cars:
        b, done = st.get(car["slug"], (1, 0))
        rel, bad = re.compile(car["rel"]), re.compile(car["bad"]) if car.get("bad") else None
        import scrape as S
        while not done:
            if pages <= 0 or (until and time.time() > until):
                return touched
            items, total = sold_page(car["q"], b)
            pages -= 1
            if items is None:
                print(f"  [{car['slug']}] older sales did not load; trying again next hour", file=sys.stderr); return touched
            record([i for i in items if rel.search(S.norm(i.get("title"))) and not (bad and bad.search(S.norm(i.get("title"))))], car, "sold", path)
            b += 50; done = int(not items or b > min(total or 0, DEEPEST)); touched.add(car["slug"])
            con = connect(path)
            with con: con.execute("INSERT OR REPLACE INTO backfill VALUES(?,?,?)", (car["slug"], b, done))
            con.close(); time.sleep(delay)
    return touched


def have_sales(path=DB):
    con = connect(path)
    try: return {r[0] for r in con.execute("SELECT DISTINCT car FROM lots WHERE status='sold'")}
    finally: con.close()


def hourly(cars, until=None, path=DB, out=None):
    """Everything the hourly run does with sales. A problem here must never stop the site updating."""
    touched = record_closings(cars, path=path)
    try:
        touched |= fill_back(cars, until=until, path=path)
    except Exception as e:
        print(f"Older sales not saved: {e}", file=sys.stderr)
    keep = os.path.join(os.path.dirname(path), "catalog")  # cache/ survives between GitHub runs; site/data/ does not
    for car in cars:
        if car["slug"] in touched or (car["slug"] in have_sales(path) and not os.path.exists(os.path.join(keep, "sales", car["slug"]))):
            try:
                write_catalog(car, path, keep)
            except Exception as e:
                print(f"  [{car['slug']}] catalog not updated: {e}", file=sys.stderr)
    if os.path.isdir(keep):
        shutil.copytree(keep, out or os.path.join(ROOT, "site", "data"), dirs_exist_ok=True)
    print(f"Catalog updated for {len(touched)} cars: {', '.join(sorted(touched))}")


# Part types the live radar files under "other". Only the catalog uses these; first match wins.
MORE_PARTS = [(n, re.compile(r)) for n, r in [
    ("Tie rods / rack ends", r"タイロッド|ラックエンド|ラック ?ブーツ"), ("Steering rack", r"ステアリングラック|ラック ?& ?ピニオン|ギアボックス|ギヤボックス"),
    ("Gearbox", r"ミッション(?!.*マウント)|トランスミッション"), ("Mounts / bushings", r"マウント|ブッシュ"),
    ("Subframe / crossmember", r"メンバー"), ("Hubs / bearings", r"ハブ|ベアリング"), ("Wheel spacers", r"スペーサー|ワイトレ|ワイドトレッド"),
    ("Springs", r"スプリング|ダウンサス|バネ"), ("Sway bars", r"スタビ"), ("Strut bars / bracing", r"タワーバー|補強|ロールケージ|ロールバー"),
    ("Roof spoiler", r"ルーフ"), ("Trunk", r"トランク"), ("Doors", r"ドア"), ("Grille", r"グリル"), ("Badges / emblems", r"エンブレム"),
    ("Bumper (front or rear not stated)", r"バンパー"), ("Aero kit", r"エアロ"), ("Glass / windows", r"ガラス|ウインドウ|ウィンドウ"),
    ("Wipers", r"ワイパー"), ("Wheels / tires", r"ホイール|タイヤ|ナット|ハブボルト"), ("Air conditioning", r"エアコン|コンプレッサー"),
    ("Alternator / starter", r"オルタネーター|セルモーター|スターター"), ("Ignition / plugs", r"イグニッション|コイル|プラグ|ディスビ"),
    ("Filters / fluids", r"フィルター|オイル|エレメント"), ("Belts / pulleys", r"ベルト|プーリー"), ("Gaskets / seals", r"ガスケット|パッキン|シール"),
    ("Hoses / lines", r"ホース|ライン"), ("Sensors", r"センサー"), ("Wiring / switches", r"ハーネス|配線|スイッチ|リレー"),
    ("Keys / locks", r"キー|ロック"), ("Audio / navigation", r"オーディオ|ナビ|スピーカー"), ("Floor mats", r"マット"), ("Weatherstrips / moldings", r"モール|ウェザー"),
]]
# Maker part numbers: Nissan, Toyota, Mitsubishi style 12345-AB123 (PARTNO) is enough to tell two parts apart


PHOTOS = "https://auc-pctr.c.yimg.jp/i/auctions.c.yimg.jp/images.auctions.yahoo.co.jp/image/"  # cut from file, put back by part.html


def brand_file(brand):  # part.html builds the same name
    return re.sub(r"[^a-z0-9]+", "-", brand.lower()).strip("-") or "none"


def write_catalog(car, path=DB, out=None):
    """Every kind of part sold for one car: how many, and the average closing price (catalog-<car>.json),
    plus the sales behind each row, one file per brand (sales/<car>/<brand>.json)."""
    import scrape as S
    label = {p[0]: (p[1], p[2]) for p in S.PARTS}
    keys = [(n, [re.compile(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])") if k.isascii() else re.compile(re.escape(k)) for k in ks]) for n, ks in S.BRANDS]
    spec = re.compile(car.get("spec") or car["rel"])
    con = connect(path)
    rows = con.execute("SELECT title, part, price, end_time, id, bids, cond, is_store, photo FROM lots WHERE car=? AND status='sold' AND junk=0 AND bulk=0 AND part<>'car' AND price>0", (car["slug"],)).fetchall()
    g, sales, english = [], {}, S.load("translations.json", {})  # titles the live radar already translated
    for title, part, price, end, aid, bids, cond, store, photo in rows:
        t = re.split(r"[\[({【『<(]? ?検索", S.norm(title))[0]  # words after "検索" (search) are bait
        if not spec.search(t):
            continue
        kind, group = label.get(part, (None, None))
        if not kind:
            kind, group = next((n for n, rx in MORE_PARTS if rx.search(t)), "Other parts"), "other"
        found = [n for n, rxs in keys if any(rx.search(t) for rx in rxs)]
        brand = next((b for b in found if b != "Genuine (OEM)"), found[0] if found else "")
        m = PARTNO.search(t)
        no, day = f"{m.group(1)}-{m.group(2).upper()}" if m else "", datetime.fromisoformat(end).astimezone(timezone.utc).isoformat()[:10]
        g.append((kind, group, brand, no, price, day))
        sales.setdefault(brand, []).append([kind, no, aid, title, english.get(title, ""), price, bids or 0, day, S.COND.get(cond, ""), store or 0, (photo or "").replace(PHOTOS, "")])
    con.execute("CREATE TEMP TABLE c(kind TEXT, grp TEXT, brand TEXT, no TEXT, price INT, day TEXT)")
    con.executemany("INSERT INTO c VALUES(?,?,?,?,?,?)", g)
    parts = con.execute("""SELECT kind, grp, brand, no, COUNT(*), CAST(ROUND(AVG(price)) AS INT), MIN(price), MAX(price), MAX(day)
                           FROM c GROUP BY kind, brand, no ORDER BY COUNT(*) DESC, AVG(price) DESC""").fetchall()
    first, last = con.execute("SELECT MIN(day), MAX(day) FROM c").fetchone()
    done = (con.execute("SELECT done FROM backfill WHERE car=?", (car["slug"],)).fetchone() or [0])[0]
    con.close()
    d = {"car": car["slug"], "sales": len(g), "from": first, "to": last, "complete": bool(done),
         "made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "parts": parts}
    out = out or os.path.join(ROOT, "site", "data")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, f"catalog-{car['slug']}.json"), "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
    folder = os.path.join(out, "sales", car["slug"])
    os.makedirs(folder, exist_ok=True)
    for brand, rows in sales.items():
        rows.sort(key=lambda r: r[7], reverse=True)
        with open(os.path.join(folder, brand_file(brand) + ".json"), "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
    return d


def record_closings(cars, most=4, path=DB):
    """Called at the end of the hourly run: the cars checked longest ago, if not checked in the last 20 hours.
    A problem here must never stop the site updating."""
    try:
        con = connect(path); seen = dict(con.execute("SELECT car, checked FROM closings")); con.close()
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=20)).isoformat(timespec="seconds")
        due = sorted((c for c in cars if seen.get(c["slug"], "") < cutoff), key=lambda c: seen.get(c["slug"], ""))[:most]
    except Exception as e:
        print(f"Closing prices not saved: {e}", file=sys.stderr); return set()
    touched = set()
    for car in due:
        try:
            print(f"[{car['slug']}] {new_sales(car, path=path)} closing prices checked")
            touched.add(car["slug"])
        except Exception as e:
            print(f"  [{car['slug']}] closing prices not saved: {e}", file=sys.stderr)
    try:
        con = connect(path)
        n, k = con.execute("SELECT COUNT(*), COUNT(DISTINCT car) FROM lots WHERE status='sold'").fetchone(); con.close()
        print(f"Price history: {n} closing prices across {k} cars")
    except Exception as e:
        print(f"Price history count failed: {e}", file=sys.stderr)
    return touched


def collect(car, queries, budget=3000, delay=3.0):
    """Sold listings, one page at a time. Pages already saved are skipped, so it can stop and resume."""
    start = time.time()
    for q in queries:
        b, total = 1, None
        while True:
            con = connect()
            old = con.execute("SELECT got,total FROM pages WHERE car=? AND query=? AND b=?", (car["slug"], q, b)).fetchone()
            con.close()
            if old:
                got, total = old
            else:
                if time.time() - start > budget:
                    print("time budget used; run again to resume"); return False
                items, total = sold_page(q, b)
                if items is None:
                    print(f"stopped at {q} b={b}: page did not load; run again to resume"); return False
                record(items, car, "sold")
                got = len(items)
                con = connect()
                with con: con.execute("INSERT OR REPLACE INTO pages VALUES(?,?,?,?,?,?)", (car["slug"], q, b, got, total, datetime.now(timezone.utc).isoformat(timespec="seconds")))
                con.close(); time.sleep(delay)
            b += 50
            if not total or b > total:
                break
        print(f"{q}: {total} sold on Yahoo", flush=True)
    return True


# Parts worth naming exactly. First match wins; anything else falls back to part number, then brand + part type.
NAMED = {"s15": [
    ("Factory door visors (G3800-85F00)", r"g3800-?85f00|純正.*(ドア|サイド) ?バイザー"),
    ("Nismo pedal set", r"(nismo|ニスモ).*ペダル ?(カバー|パッド|セット)"),
    ("Nismo 280 km/h meter (24810-RNS51)", r"24810-?rns51|(nismo|ニスモ).*(フルスケール|280 ?km|スピードメーター|コンビネーションメーター)"),
    ("Nismo reinforced 6-speed gearbox (32010-RRS50)", r"32010-?rrs50|(nismo|ニスモ).*強化ミッション(?!マウント)"),
    ("Nismo old-logo sports exhaust (B0100-90F25)", r"b0100-?90f25|(nismo|ニスモ).*旧ロゴ.*マフラー"),
    ("Nismo one-piece driveshaft", r"(?=.*(nismo|ニスモ))(?=.*プロペラシャフト)(?=.*1軸)(?!.*2軸)"),
    ("Nismo suspension kit", r"(nismo|ニスモ).*(サスキット|サスペンションキット|s-?tune|純正op)|純正op.*(nismo|ニスモ).*サス"),
    ("Autech SR20DE engine", r"(?=.*(autech|オーテック))(?=.*(エンジン本体|エンジン コンピューター/ハーネス))"),
    ("Autech FGK/Fujitsubo header", r"(?=.*(autech|オーテック))(?=.*(エキマニ|エキゾーストマニ|タコ足|蛸足))"),
    ("Autech gauge cluster", r"(?=.*(autech|オーテック))(?=.*メーター)"),
    ("Autech red-stitch seat", r"(?=.*(autech|オーテック))(?=.*シート)(?!.*カバー)"),
    ("Autech red-stitch steering wheel", r"(?=.*(autech|オーテック))(?=.*(ハンドル|ステアリング))"),
    ("Autech ECU", r"(?=.*(autech|オーテック))(?=.*(ecu|コンピュータ))"),
    ("C-West N1 front bumper", r"c-?west.*フロント ?バンパー"),
    ("326POWER Chakuriki damper set", r"チャクリキダンパー(?! ?用)"),
    ("GP Sports EXAS exhaust", r"(gp ?-?sports|gp ?スポーツ).*exas|exas.*(gp ?-?sports|gp ?スポーツ)"),
]}
PARTNO = re.compile(r"(?<![a-z0-9])(\d{5})-?((?=[a-z0-9]*[a-z])[a-z0-9]{5})(?![a-z0-9])")
# Checked by eye on 2026-12-30: mixed or uncertain items that should not be called rare
DOUBT = {"s15": {"INGS · Wing / spoiler", "GP Sports · Exhaust", "Nismo one-piece driveshaft"}}
THIS_CAR = {"s15": r"(?<![a-z0-9])s ?15(?![0-9])"}


def report(car, path=DB):
    """Rare-part ranking from sold listings only. Every group keeps the listings behind it."""
    import scrape as S
    slug = car["slug"]
    label = {p[0]: p[1] for p in S.PARTS}
    con = connect(path); con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("SELECT * FROM lots WHERE car=? AND status='sold' AND junk=0 AND part<>'car'", (slug,))]
    total = con.execute("SELECT COUNT(*) FROM lots WHERE car=? AND status='sold'", (slug,)).fetchone()[0]
    mine = re.compile(THIS_CAR[slug]); named = [(n, re.compile(r)) for n, r in NAMED.get(slug, [])]
    use = []
    for r in rows:
        # words after "検索" (search) are bait for other searches, not what is for sale
        r["t"] = re.split(r"[\[({【『<(]? ?検索", S.norm(r["title"]))[0] or S.norm(r["title"])
        if not mine.search(r["t"]):
            continue
        r["group"] = None
        if r["chassis"] <= 3 and not r["bulk"] and "汎用" not in r["t"]:   # longer code lists are fits-everything adverts
            brands = [b for b in r["brands"].split("|") if b and re.search(COLLECTORS[b][1], r["t"])]
            brands = [b for b in brands if b != "Autech"]
            r["brand"] = brands[0] if brands else ""
            m = PARTNO.search(r["t"])
            hit = next((n for n, rx in named if rx.search(r["t"])), None)
            if hit: r["group"] = hit
            elif brands and m: r["group"] = f"{brands[0]} {label.get(r['part'], 'part')} ({m.group(1)}-{m.group(2).upper()})"
            elif brands: r["group"] = f"{brands[0]} · {label.get(r['part'], 'other')}"
        use.append(r)
    con.execute("CREATE TEMP TABLE g(name TEXT, part TEXT, id TEXT, price INT, bids INT, watchers INT, is_store INT, is_new INT, end_time TEXT)")
    con.executemany("INSERT INTO g VALUES(?,?,?,?,?,?,?,?,?)", [(r["group"], r["part"], r["id"], r["price"], r["bids"], r["watchers"],
                    r["is_store"], int(r["cond"] == "NEW"), r["end_time"]) for r in use])
    # The usual price of each part type, from every S15 sale collected
    med = {r[0]: r[1] for r in con.execute("""SELECT part, AVG(price) FROM (SELECT part, price, ROW_NUMBER() OVER(PARTITION BY part ORDER BY price) n,
             COUNT(*) OVER(PARTITION BY part) c FROM g) WHERE n IN ((c+1)/2,(c+2)/2) GROUP BY part""")}
    groups = con.execute("""SELECT name, COUNT(*) sold, MIN(price) lo, MAX(price) hi, CAST(AVG(price) AS INT) avg, MAX(bids) bids,
             MAX(watchers) watchers, SUM(is_store AND is_new) shop_new, MAX(end_time) last, MIN(part) part
             FROM g WHERE name IS NOT NULL GROUP BY name""").fetchall()
    out = []
    by = {}
    for r in use: by.setdefault(r["group"], []).append(r)
    for g in groups:
        d = dict(g); usual = med.get(d["part"]) or d["avg"]
        d["vs_usual"] = round(d["avg"] / usual, 1) if usual else None
        v = d["vs_usual"] or 0
        wanted = v >= 2 or (v >= 1 and ((d["watchers"] or 0) >= 10 or d["bids"] >= 5))
        # Same brand and part type sold under other names: could be this very part without its number
        d["similar"] = sum(1 for r in use if r.get("brand") and r["brand"] == by[d["name"]][0].get("brand") and r["part"] == d["part"] and r["group"] != d["name"])
        vague = d["name"] in DOUBT.get(slug, ()) or d["name"].endswith("· other") or ("(" in d["name"] and d["name"] not in {n for n, _ in NAMED.get(slug, [])} and d["similar"] >= 3)
        if d["shop_new"]: d["tier"] = "new"                       # a shop still sells it new
        elif d["sold"] <= 3 and wanted: d["tier"] = "unsure" if vague else "rare"
        elif d["sold"] <= 3: d["tier"] = "quiet"                  # few sales, but nobody chased it
        elif (d["vs_usual"] or 0) >= 2 or d["avg"] >= 100000: d["tier"] = "collector"  # dear, but it turns up
        else: d["tier"] = "common"
        d["lots"] = [{k: r[k] for k in ("id", "title", "price", "bids", "watchers", "end_time", "cond", "photo", "is_store")}
                     for r in sorted(by[d["name"]], key=lambda r: r["end_time"], reverse=True)[:12]]
        out.append(d)
    out.sort(key=lambda d: (["rare", "unsure", "collector", "quiet", "new", "common"].index(d["tier"]), -(d["watchers"] or 0) - 3 * d["bids"]))
    ghosts = []
    for c in CATALOG.get(slug, []):
        rx = re.compile(c["find"])
        hits = sorted((r for r in use if rx.search(r["t"])), key=lambda r: r["end_time"], reverse=True)
        ghosts.append({**{k: c[k] for k in ("part", "no", "why", "url")}, "sold": len(hits),
                       "lots": [{k: r[k] for k in ("id", "title", "price", "end_time")} for r in hits[:5]]})
    # Sellers' own words: discontinued / period-correct, one car only, not already ranked above
    said = [r for r in use if re.search("絶版|廃盤|当時物|製造廃止", r["t"]) and r["chassis"] <= 2 and not r["bulk"] and not (r["is_store"] and r["cond"] == "NEW")]
    ranked = {r["id"] for g in out if g["tier"] in ("rare", "collector") for r in by[g["name"]]}
    said = sorted((r for r in said if r["id"] not in ranked), key=lambda r: -(3 * r["bids"] + (r["watchers"] or 0)))[:24]
    claims = [{**{k: r[k] for k in ("id", "title", "price", "bids", "watchers", "end_time", "photo")}, "part": label.get(r["part"], "Other")} for r in said]
    cnt = {}
    for r in use: cnt[r["part"]] = cnt.get(r["part"], 0) + 1
    types = sorted(({"part": label[k], "sold": n, "usual": round(med[k])} for k, n in cnt.items() if k in label and n >= 10), key=lambda x: -x["sold"])
    # English titles for what the page shows (kept in their own small cache)
    tr = S.load("rare_tr.json", {})
    show = [l for g in out if g["tier"] in ("rare", "collector", "unsure") for l in g["lots"]] + claims + [l for g in ghosts for l in g["lots"]]
    S.translate([l["title"] for l in show], tr); S.save("rare_tr.json", tr)
    for l in show: l["en"] = tr.get(l["title"], "")
    ends = [r["end_time"] for r in rows]
    con.close()
    return {"car": slug, "made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "collected": total, "used": len(use),
            "from": min(ends), "to": max(ends), "groups": out, "types": types, "claims": claims, "claims_all": sum(1 for r in use if re.search("絶版|廃盤|当時物|製造廃止", r["t"])), "catalog": ghosts}


def main():
    import cars
    slug = sys.argv[2] if len(sys.argv) > 2 else "s15"
    car = next(c for c in cars.CARS if c["slug"] == slug)
    car["_rel"] = re.compile(car["rel"]); car["_spec"] = re.compile(car.get("spec") or car["rel"])
    if sys.argv[1:2] == ["collect"]:
        qs = [f"{car['short']} {k}" for keys, _ in COLLECTORS.values() for k in keys] + [f"{car['short']} {k}" for k in CONTROLS + CLAIMS + [k for c in CATALOG.get(slug, []) for k in c["search"]]]
        sys.exit(0 if collect(car, qs) else 1)
    if sys.argv[1:2] == ["report"]:
        d = report(car)
        d["fx"] = (__import__("scrape").load("fx.json", {"usd": 0.0067}))["usd"]
        os.makedirs(os.path.join(ROOT, "site", "data"), exist_ok=True)
        with open(os.path.join(ROOT, "site", "data", f"rare-{slug}.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, separators=(",", ":"))
        print(f"{d['collected']} sold lots, {d['used']} used, {len(d['groups'])} parts"); return
    print("usage: history.py collect|report <car>")


if __name__ == "__main__":
    main()
