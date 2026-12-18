"""Cars the radar sweeps. One radar page per entry.

Fields
  slug    page id (radar.html?car=slug), also the data file name
  name    shown on the picker and the radar header
  maker   picker grouping
  short   chassis label used for the "<short> specific" tag and filter
  years, engine, us   picker card facts (us = US 25-year rule as of Dec 2026)
  q       Japanese search prefix for body / chassis / interior searches
  eq      search prefix for engine searches (defaults to q)
  na      True for non-turbo cars: search headers instead of turbos
  rel     regex on the normalised title (NFKC, lowercase): a listing must match
  bad     regex that throws a listing out (other cars sharing a code)
  spec    regex for the "<short> specific" tag (defaults to rel)
  model   regex on Yahoo's cars-for-sale model section (e.g. シルビア) for whole-car listings
  vq      search words for whole cars (defaults to q)
Titles are matched after NFKC + lowercase, so write patterns in lowercase.
"""

D = r"(?<![0-9])"   # code must not follow a digit
E = r"(?![0-9])"    # ... or run into one


def codes(*c):
    return D + "(?:" + "|".join(c) + ")" + E


CARS = [
    # ---- Nissan ----
    dict(slug="s15", model=r"シルビア",  name="Silvia S15", maker="Nissan", short="S15", years="1999–2002", engine="SR20DET",
         us="Legal if built by Dec 2001", q="S15", eq="SR20DET", hourly=True, sprites=True,
         rel=r"s15|シルビア|silvia|sr20|ｓ１５", spec=r"s15"),
    dict(slug="s14", model=r"シルビア",  name="Silvia S14", maker="Nissan", short="S14", years="1993–98", engine="SR20DET",
         us="Legal", q="S14", eq="SR20DET", rel=codes("s14", "cs14") + "|sr20", spec=codes("s14", "cs14")),
    dict(slug="s13", model=r"シルビア",  name="Silvia S13", maker="Nissan", short="S13", years="1988–93", engine="SR20DET / CA18DET",
         us="Legal", q="S13", eq="SR20DET", rel=r"(?<![0-9a-z])(?:ps13|s13)" + E + "|sr20|ca18",
         spec=r"(?<![0-9a-z])(?:ps13|s13)" + E),
    dict(slug="180sx", model=r"180sx|シルビア",  name="180SX", maker="Nissan", short="180SX", years="1989–98", engine="SR20DET / CA18DET",
         us="Legal", q="180SX", eq="SR20DET", rel=r"180sx|rps13|rs13|ワンエイティ|sr20|ca18", spec=r"180sx|rps13|ワンエイティ"),
    dict(slug="r32", model=r"スカイライン",  name="Skyline R32", maker="Nissan", short="R32", years="1989–94", engine="RB26DETT / RB20DET",
         us="Legal", q="スカイライン R32", eq="RB26", rel=codes("r32") + "|rb26|rb20", spec=codes("r32"),
         bad=r"golf|ゴルフ|フォルクスワーゲン|(?<![a-z])vw(?![a-z])|アウディ|audi"),
    dict(slug="r33", model=r"スカイライン",  name="Skyline R33", maker="Nissan", short="R33", years="1993–98", engine="RB26DETT / RB25DET",
         us="Legal", q="スカイライン R33", eq="RB25", rel=codes("r33") + "|rb26|rb25", spec=codes("r33")),
    dict(slug="r34", model=r"スカイライン",  name="Skyline R34", maker="Nissan", short="R34", years="1998–2002", engine="RB26DETT / RB25DET",
         us="Legal if built by Dec 2001", q="スカイライン R34", eq="RB26", rel=codes("r34") + "|rb26|rb25", spec=codes("r34")),
    dict(slug="laurel", model=r"ローレル",  name="Laurel C33 / C34 / C35", maker="Nissan", short="Laurel", years="1989–2002",
         engine="RB20DET / RB25DET", us="Mostly legal", q="ローレル", eq="RB25",
         rel=r"ローレル|laurel|(?<![0-9a-z])(?:hc33|gc34|gcc34|gnc34|gc35|gnc35|c33|c34|c35)" + E,
         spec=r"ローレル|laurel|(?<![0-9a-z])(?:hc33|gc34|gcc34|gc35|c33|c34|c35)" + E),
    dict(slug="cefiro", model=r"セフィーロ",  name="Cefiro A31", maker="Nissan", short="A31", years="1988–94", engine="RB20DET",
         us="Legal", q="セフィーロ", eq="RB20", rel=r"セフィーロ|cefiro|(?<![0-9a-z])(?:ca31|a31)" + E + "|rb20",
         spec=r"セフィーロ|cefiro|(?<![0-9a-z])(?:ca31|a31)" + E, bad=r"galaxy|ギャラクシー|スマホ|iphone"),
    dict(slug="stagea", model=r"ステージア",  name="Stagea WC34", maker="Nissan", short="WC34", years="1996–2001", engine="RB25DET / RB26DETT",
         us="Legal", q="ステージア", eq="RB25", rel=r"ステージア|stagea|wgnc34|wgc34|wc34|rb25|rb26",
         spec=r"ステージア|stagea|wgnc34|wgc34|wc34"),
    dict(slug="z32", model=r"フェアレディ",  name="Fairlady Z Z32", maker="Nissan", short="Z32", years="1989–2000", engine="VG30DETT",
         us="Legal", q="Z32", eq="VG30", rel=codes("z32") + "|300zx|vg30", spec=codes("z32") + "|300zx"),
    dict(slug="gtir", model=r"パルサー",  name="Pulsar GTI-R", maker="Nissan", short="GTI-R", years="1990–94", engine="SR20DET",
         us="Legal", q="GTI-R", eq="SR20DET", rel=r"rnn14|gti-?r(?![a-z])|パルサー", spec=r"rnn14|gti-?r(?![a-z])",
         bad=r"golf|ゴルフ|vw|フォルクスワーゲン"),
    # ---- Toyota ----
    dict(slug="ae86", model=r"レビン|トレノ|カローラ|スプリンター",  name="Corolla Levin / Trueno AE86", maker="Toyota", short="AE86", years="1983–87", engine="4A-GE",
         us="Legal", q="AE86", eq="4A-G", na=True, rel=r"ae8[56]|ae-86|ハチロク|4a-?g", spec=r"ae8[56]|ae-86|ハチロク",
         bad=r"zn6|zn8|gr86|brz|zc6"),
    dict(slug="jza70", model=r"スープラ",  name="Supra A70", maker="Toyota", short="A70", years="1986–93", engine="1JZ-GTE / 7M-GTE",
         us="Legal", q="スープラ 70", eq="1JZ", rel=r"(?<![0-9a-z])(?:jza70|ma70|ga70|ja70)" + E + "|7m-?g|1jz|70スープラ",
         spec=r"(?<![0-9a-z])(?:jza70|ma70|ga70|ja70)" + E + "|70スープラ"),
    dict(slug="jza80", model=r"スープラ",  name="Supra A80", maker="Toyota", short="A80", years="1993–2002", engine="2JZ-GTE",
         us="Mostly legal (check build month on late cars)", q="JZA80", eq="2JZ",
         rel=r"jza80|ja80|80スープラ|2jz", spec=r"jza80|ja80|80スープラ"),
    dict(slug="jzx90", model=r"チェイサー|マーク|クレスタ",  name="Chaser / Mark II / Cresta JZX90", maker="Toyota", short="JZX90", years="1992–96",
         engine="1JZ-GTE", us="Legal", q="JZX90", eq="1JZ", rel=r"jzx9[0-4]|gx90|1jz", spec=r"jzx9[0-4]|gx90"),
    dict(slug="jzx100", model=r"チェイサー|マーク|クレスタ",  name="Chaser / Mark II / Cresta JZX100", maker="Toyota", short="JZX100", years="1996–2001",
         engine="1JZ-GTE", us="Legal", q="JZX100", eq="1JZ", rel=r"jzx10[0-5]|gx100|1jz", spec=r"jzx10[0-5]|gx100"),
    dict(slug="soarer", model=r"ソアラ",  name="Soarer JZZ30", maker="Toyota", short="JZZ30", years="1991–2000", engine="1JZ-GTE / 2JZ-GE",
         us="Legal", q="ソアラ", eq="1JZ", rel=r"ソアラ|soarer|jzz3[01]|uzz3[0-2]|1jz", spec=r"jzz3[01]|uzz3[0-2]|ソアラ",
         bad=r"uzz40|z40"),
    dict(slug="aristo", model=r"アリスト",  name="Aristo JZS147 / JZS161", maker="Toyota", short="Aristo", years="1991–2004",
         engine="2JZ-GTE", us="147 legal, 161 partly", q="アリスト", eq="2JZ",
         rel=r"アリスト|aristo|jzs14[37]|jzs16[01]|2jz", spec=r"アリスト|aristo|jzs14[37]|jzs16[01]"),
    dict(slug="sw20", model=r"mr-?2",  name="MR2 SW20", maker="Toyota", short="SW20", years="1989–99", engine="3S-GTE",
         us="Legal", q="SW20", eq="3S-GTE", rel=r"sw20|mr2|mr-2|3s-?gte", spec=r"sw20", bad=r"mr-s|zzw30|aw11"),
    dict(slug="celica", model=r"セリカ",  name="Celica GT-Four", maker="Toyota", short="GT-Four", years="1986–99", engine="3S-GTE",
         us="Legal", q="セリカ GT-FOUR", eq="3S-GTE", rel=r"st16[25]|st185|st205|gt-?four|3s-?gte",
         spec=r"st16[25]|st185|st205|gt-?four"),
    dict(slug="altezza", model=r"アルテッツァ",  name="Altezza SXE10", maker="Toyota", short="SXE10", years="1998–2005", engine="3S-GE BEAMS",
         us="Partly (built by Dec 2001)", q="アルテッツァ", eq="3S-GE", na=True,
         rel=r"アルテッツァ|altezza|sxe10|gxe10|3s-?ge(?!te)", spec=r"アルテッツァ|altezza|sxe10|gxe10"),
    dict(slug="gt86", model=r"86|ハチロク", vq="86 ZN6",  name="86 / GT86 ZN6", maker="Toyota", short="ZN6", years="2012–21", engine="FA20",
         us="Not importable yet (sold in the US as the Scion FR-S / Toyota 86)", q="ZN6", eq="FA20", na=True,
         rel=r"zn6|zc6|fa20", spec=r"zn6"),
    dict(slug="gr86", model=r"86", vq="GR86",  name="GR86 ZN8", maker="Toyota", short="ZN8", years="2021–", engine="FA24",
         us="Not importable yet (sold in the US as the GR86)", q="ZN8", eq="FA24", na=True,
         rel=r"zn8|zd8|gr86|gr 86|fa24", spec=r"zn8|gr86|gr 86"),
    # ---- Honda ----
    dict(slug="ef9", model=r"シビック",  name="Civic SiR EF9", maker="Honda", short="EF9", years="1989–91", engine="B16A",
         us="Legal", q="EF9", eq="B16A", na=True, rel=codes("ef9", "ef8") + "|b16a", spec=codes("ef9")),
    dict(slug="eg6", model=r"シビック",  name="Civic SiR EG6", maker="Honda", short="EG6", years="1991–95", engine="B16A",
         us="Legal", q="EG6", eq="B16A", na=True, rel=codes("eg6", "eg4") + "|b16a", spec=codes("eg6")),
    dict(slug="ek9", model=r"シビック",  name="Civic Type R EK9", maker="Honda", short="EK9", years="1997–2000", engine="B16B",
         us="Legal", q="EK9", eq="B16", na=True, rel=codes("ek9", "ek4") + "|b16b", spec=codes("ek9")),
    dict(slug="ep3", model=r"シビック",  name="Civic Type R EP3", maker="Honda", short="EP3", years="2001–05", engine="K20A",
         us="Mostly not yet", q="EP3", eq="K20A", na=True, rel=codes("ep3") + "|k20a", spec=codes("ep3")),
    dict(slug="fd2", model=r"シビック",  name="Civic Type R FD2", maker="Honda", short="FD2", years="2007–10", engine="K20A",
         us="Not importable yet", q="FD2", eq="K20A", na=True, rel=codes("fd2") + "|k20a", spec=codes("fd2")),
    dict(slug="fk2", model=r"シビック",  name="Civic Type R FK2", maker="Honda", short="FK2", years="2015–17", engine="K20C turbo",
         us="Not importable yet (never sold in the US)", q="FK2", eq="K20C", rel=codes("fk2") + "|k20c", spec=codes("fk2")),
    dict(slug="fk8", model=r"シビック",  name="Civic Type R FK8", maker="Honda", short="FK8", years="2017–21", engine="K20C turbo",
         us="Sold in the US as the Civic Type R", q="FK8", eq="K20C", rel=codes("fk8") + "|k20c", spec=codes("fk8")),
    dict(slug="fl5", model=r"シビック",  name="Civic Type R FL5", maker="Honda", short="FL5", years="2022–", engine="K20C turbo",
         us="Sold in the US as the Civic Type R", q="FL5", eq="K20C", rel=codes("fl5") + "|k20c", spec=codes("fl5")),
    dict(slug="dc2", model=r"インテグラ",  name="Integra Type R DC2", maker="Honda", short="DC2", years="1995–2001", engine="B18C",
         us="Legal", q="DC2", eq="B18C", na=True, rel=r"(?<![0-9a-z])(?:dc2|db8)" + E + "|b18c",
         spec=r"(?<![0-9a-z])(?:dc2|db8)" + E),
    dict(slug="dc5", model=r"インテグラ",  name="Integra Type R DC5", maker="Honda", short="DC5", years="2001–06", engine="K20A",
         us="Mostly not yet", q="DC5", eq="K20A", na=True, rel=r"(?<![0-9a-z])dc5" + E + "|k20a",
         spec=r"(?<![0-9a-z])dc5" + E),
    dict(slug="nsx", model=r"nsx",  name="NSX NA1 / NA2", maker="Honda", short="NSX", years="1990–2005", engine="C30A / C32B",
         us="Legal (also sold in the US as the Acura NSX)", q="NSX", eq="NSX", na=True,
         rel=r"nsx|(?<![0-9a-z])na[12]" + E + "|c30a|c32b", spec=r"nsx|(?<![0-9a-z])na[12]" + E, bad=r"nc1"),
    dict(slug="beat", model=r"ビート",  name="Beat PP1", maker="Honda", short="Beat", years="1991–96", engine="E07A (kei)",
         us="Legal", q="ホンダ ビート", eq="ホンダ ビート", na=True, rel=r"ビート|pp1|e07a", spec=r"ビート|pp1",
         bad=r"ビートソニック|beat-?sonic|ビートル|beetle"),
    # ---- Mazda ----
    dict(slug="fd3s", model=r"rx-?7|サバンナ|アンフィニ",  name="RX-7 FD3S", maker="Mazda", short="FD3S", years="1991–2002", engine="13B-REW",
         us="Mostly legal (check build month on late cars)", q="FD3S", eq="13B",
         rel=r"fd3s|13b-?rew|rx-?7.{0,8}fd", spec=r"fd3s|rx-?7.{0,8}fd"),
    dict(slug="fc3s", model=r"rx-?7|サバンナ|アンフィニ",  name="RX-7 FC3S", maker="Mazda", short="FC3S", years="1985–92", engine="13B-T",
         us="Legal", q="FC3S", eq="13B", rel=r"fc3[sc]|13b-?t(?![a-z0-9])|rx-?7.{0,8}fc", spec=r"fc3[sc]|rx-?7.{0,8}fc"),
    dict(slug="cosmo", model=r"コスモ",  name="Eunos Cosmo JC", maker="Mazda", short="Cosmo", years="1990–96", engine="20B-REW (3-rotor)",
         us="Legal", q="ユーノスコスモ", eq="20B", rel=r"ユーノス ?コスモ|eunos cosmo|jcesc|jc3se|20b",
         spec=r"ユーノス ?コスモ|eunos cosmo|jcesc|jc3se"),
    dict(slug="roadster", model=r"ロードスター|ユーノス",  name="Roadster NA / NB", maker="Mazda", short="NA/NB", years="1989–2005",
         engine="B6 / BP", us="Same car as the US Miata", q="ロードスター", eq="ロードスター", na=True,
         rel=r"(?<![0-9a-z])n[ab][68]c?(?:e)?" + E + "|ユーノス ?ロードスター",
         spec=r"(?<![0-9a-z])n[ab][68]c?(?:e)?" + E + "|ユーノス ?ロードスター"),
    # ---- Mitsubishi ----
    dict(slug="evo13", model=r"ランサー",  name="Lancer Evolution I–III", maker="Mitsubishi", short="Evo I–III", years="1992–95",
         engine="4G63T", us="Legal", q="CE9A", eq="4G63", rel=r"ce9a|cd9a|(?:evo|エボ) ?[1-3](?![0-9])|4g63",
         spec=r"ce9a|cd9a|(?:evo|エボ) ?[1-3](?![0-9])"),
    dict(slug="evo46", model=r"ランサー",  name="Lancer Evolution IV–VI", maker="Mitsubishi", short="Evo IV–VI", years="1996–2001",
         engine="4G63T", us="Legal", q="CP9A", eq="4G63", rel=r"cn9a|cp9a|(?:evo|エボ) ?[4-6](?![0-9])|4g63",
         spec=r"cn9a|cp9a|(?:evo|エボ) ?[4-6](?![0-9])"),
    dict(slug="evo79", model=r"ランサー",  name="Lancer Evolution VII–IX", maker="Mitsubishi", short="CT9A", years="2001–07",
         engine="4G63T", us="VII mostly not yet (VIII and IX were sold in the US)", q="CT9A", eq="4G63",
         rel=r"ct9a|(?:evo|エボ) ?[7-9](?![0-9])|4g63", spec=r"ct9a|(?:evo|エボ) ?[7-9](?![0-9])"),
    dict(slug="gto", model=r"gto",  name="GTO Z16A", maker="Mitsubishi", short="GTO", years="1990–2000", engine="6G72TT",
         us="Legal (sold in the US as the 3000GT)", q="三菱 GTO", eq="6G72",
         rel=r"z1[56]a|6g72|(?<![a-z])gto(?![a-z])", spec=r"z1[56]a|(?<![a-z])gto(?![a-z])",
         bad=r"pontiac|ポンティアック|鬼塚|グレートティーチャー|漫画|dvd"),
    # ---- Subaru ----
    dict(slug="gc8", model=r"インプレッサ",  name="Impreza WRX STI GC8", maker="Subaru", short="GC8", years="1994–2000", engine="EJ20",
         us="Legal", q="GC8", eq="EJ20", rel=r"gc8|gf8|ej20", spec=r"gc8|gf8"),
    dict(slug="gdb", model=r"インプレッサ",  name="Impreza WRX STI GDB", maker="Subaru", short="GDB", years="2000–07", engine="EJ20",
         us="Partly (built by Dec 2001)", q="GDB", eq="EJ20", rel=r"(?<![a-z])gd[ab](?![a-z])|ej20",
         spec=r"(?<![a-z])gd[ab](?![a-z])"),
    dict(slug="legacy", model=r"レガシ",  name="Legacy RS / B4", maker="Subaru", short="Legacy", years="1993–2003", engine="EJ20 twin turbo",
         us="Mostly legal", q="レガシィ", eq="EJ20",
         rel=r"(?<![0-9a-z])(?:bg5|bd5|be5|bh5|be9|bh9|bes)" + E + "|ej20",
         spec=r"(?<![0-9a-z])(?:bg5|bd5|be5|bh5|be9|bh9|bes)" + E),
    # ---- Suzuki ----
    dict(slug="cappuccino", model=r"カプチーノ",  name="Cappuccino", maker="Suzuki", short="Cappuccino", years="1991–97",
         engine="F6A / K6A turbo (kei)", us="Legal", q="カプチーノ", eq="カプチーノ",
         rel=r"カプチーノ|cappuccino|ea[12]1r", spec=r"カプチーノ|cappuccino|ea[12]1r", bad=r"コーヒー|coffee|マシン"),
]

# Chassis codes that earn a "<code> fit" tag when they show up in a title (other cars only)
FITS = [("s13", "S13"), ("s14", "S14"), ("s15", "S15"), ("180sx", "180SX"), ("r32", "R32"), ("r33", "R33"),
        ("r34", "R34"), ("a31", "A31"), ("c33", "C33"), ("c34", "C34"), ("c35", "C35"), ("jzx90", "JZX90"),
        ("jzx100", "JZX100"), ("jzx110", "JZX110"), ("jza70", "A70"), ("jza80", "A80"), ("jzs147", "JZS147"),
        ("jzs161", "JZS161"), ("ae86", "AE86"), ("fd3s", "FD3S"), ("fc3s", "FC3S"), ("ek9", "EK9"), ("dc2", "DC2"),
        ("dc5", "DC5"), ("gc8", "GC8"), ("gdb", "GDB"), ("ce9a", "CE9A"), ("cp9a", "CP9A"), ("ct9a", "CT9A"),
        ("sw20", "SW20"), ("z32", "Z32"), ("zn6", "ZN6"), ("zn8", "ZN8"),
        ("ef9", "EF9"), ("eg6", "EG6"), ("ep3", "EP3"), ("fd2", "FD2"), ("fk2", "FK2"), ("fk8", "FK8"), ("fl5", "FL5")]


def queries(car):
    """(query, default group) list for a car. Every car gets the same set; the S15 adds its 326POWER searches."""
    q, eq = car["q"], car.get("eq") or car["q"]
    aero = [f"{q} {w}" for w in ("エアロ", "バンパー", "サイドステップ", "ボンネット", "ウイング", "ヘッドライト")]
    eng = [f"{eq} {'エキマニ' if car.get('na') else 'タービン'}", f"{q} マフラー", f"{eq} エンジン"]
    return ([(x, "aero") for x in aero] + [(x, "engine") for x in eng]
            + [(f"{q} 車高調", "chassis"), (f"{q} アーム", "chassis"), (f"{q} メーター", "interior")]
            + ([("S15 326POWER", "aero"), ("S15 326パワー", "aero")] if car["slug"] == "s15" else []))
