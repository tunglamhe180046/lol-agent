"""Dựng kho dữ liệu local: data/game.db (SQLite) + data/icons/ (ảnh gốc).

    python build_db.py            tải phiên bản mới nhất; ảnh đã có thì không tải lại

Nguồn: Data Dragon (Riot) và CommunityDragon (bản trích file game, do cộng đồng duy trì).
Chạy lại sau mỗi bản cập nhật của game.
"""
import html
import json
import re
import sqlite3
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
DB = DATA / "game.db"
ICONS = DATA / "icons"
DDRAGON = "https://ddragon.leagueoflegends.com"
CDRAGON = "https://raw.communitydragon.org/latest"
LCU = CDRAGON + "/plugins/rcp-be-lol-game-data/global"

SCHEMA = """
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE entity (
    kind    TEXT NOT NULL,   -- champion, spell, item, augment, tft_champion, tft_item, tft_augment, tft_trait
    id      TEXT NOT NULL,
    name_vi TEXT NOT NULL,
    name_en TEXT NOT NULL,
    rarity  TEXT,            -- lõi: silver / gold / prismatic / event
    parent  TEXT,            -- chiêu thức: id của tướng
    text    TEXT,            -- mô tả tiếng Việt đã làm sạch
    icon    TEXT,            -- đường dẫn trong data/icons, NULL nếu không tải được
    data    TEXT,            -- chi tiết còn lại (JSON)
    PRIMARY KEY (kind, id)
);
CREATE INDEX entity_parent ON entity (parent);
"""


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return response.read()
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == 2:
                raise
        except OSError:
            if attempt == 2:
                raise
        time.sleep(1 + attempt)


def fetch_json(url):
    return json.loads(fetch(url))


def formula(calculation, values):
    """Công thức sát thương trong file game -> '100-400 (theo cấp) + 40% SMPT'; None nếu lạ."""
    parts = calculation.get("mFormulaParts") or []
    if calculation.get("__type") != "GameCalculation" or "mMultiplier" in calculation or not parts:
        return None
    percent = calculation.get("mDisplayAsPercent")

    def show(value):
        return f"{round(value * (100 if percent else 1), 2):g}{'%' if percent else ''}"

    out = []
    for part in parts:
        kind = part.get("__type", "").removesuffix("CalculationPart")
        named = values.get(part.get("mDataValue"))
        if kind == "Number":
            out.append(show(part.get("mNumber", 0)))
        elif kind == "NamedDataValue" and named is not None:
            out.append(show(named))
        elif kind == "ByCharLevelInterpolation":
            out.append(f"{show(part.get('mStartValue', 0))}-{show(part.get('mEndValue', 0))} (theo cấp)")
        elif kind in ("StatByCoefficient", "StatByNamedDataValue"):
            stat = {0: "SMPT", 2: "SMCK"}.get(part.get("mStat", 0))
            ratio = part.get("mCoefficient") if kind == "StatByCoefficient" else named
            if stat is None or ratio is None or percent:
                return None
            bonus = " cộng thêm" if 2 in (part.get("mStatFormula"), part.get("OutputType")) else ""
            out.append(f"{round(ratio * 100, 2):g}% {stat}{bonus}")
        else:
            return None
    return " + ".join(out)


def clean(text, values=None, strings=None):
    """Bỏ thẻ định dạng, thay @Biến*100@ bằng số thật; biến không tra được thành (?)."""
    values = {k.lower(): v for k, v in (values or {}).items()}
    for _ in range(3):  # {{ khóa }} có thể trỏ tới chuỗi khác
        text = re.sub(r"\{\{\s*([^}]+?)\s*\}\}",
                      lambda m: (strings or {}).get(m[1].lower(), ""), text or "")

    def number(match):
        value = values.get(match[1].lower())
        if isinstance(value, str) and not match[2]:
            return value
        if not isinstance(value, (int, float)):
            return "(?)"
        return f"{round(value * float(match[2] or 1), 2):g}"

    text = re.sub(r"@([\w.:]+)(?:\*(-?[\d.]+))?@", number, text)
    text = re.sub(r"%i:\w+%", "", text)
    text = re.sub(r"<br\s*/?>|</?(?:li|p|row)>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]*>", "", text)).replace("\xa0", " ")
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


def game_icon(path):
    """Đường dẫn .tex/.dds trong file game -> ảnh .png trên CommunityDragon."""
    return f"{CDRAGON}/game/{re.sub(r'[.](tex|dds)$', '.png', path.lower())}" if path else None


# Cơ chế trong chiêu thức, dò trên mô tả tiếng Anh vì cách dùng từ nhất quán hơn.
MECHANICS = {
    "dash": r"\b(dash|leap|blink|jump|teleport|lunge|vault|hop)(s|es|ing)?\b",
    "cc": r"\b(stun|root|snar|knock|airborne|suppress|charm|fear|flee|taunt|sleep|immobiliz|"
          r"polymorph|pull|berserk)\w*",
    "slow": r"\bslow",
    "shield": r"\bshield",
    "selfheal": r"\bheal(?!th)|\b(restor\w+ (?:\w+ ){0,3}health|life ?steal|omnivamp)",
}
ALLY = r"\b(ally|allies|allied)\b"
ALLY_EFFECT = r"\bheal(?!th)|\b(shield|restor\w+ (?:\w+ ){0,3}health)"


def mechanics(champion):
    """Tỉ lệ 0-1 cho mỗi cơ chế: có ở một chiêu là 0.7, từ hai chiêu trở lên là 1."""
    texts = [clean(a["description"]).lower() for a in [champion["passive"], *champion["spells"]]]
    counts = {name: sum(bool(re.search(p, t)) for t in texts) for name, p in MECHANICS.items()}
    counts["ally"] = sum(any(re.search(ALLY, s) and re.search(ALLY_EFFECT, s)
                             for s in re.split(r"[.\n]", t)) for t in texts)
    return {name: {0: 0, 1: .7}.get(n, 1) for name, n in counts.items()}


def recommended_items(champion_id, items):
    """Trang bị Riot khuyên dùng, ưu tiên bộ ARAM. Trả về (nguồn, [[trang bị], ...])."""
    name = champion_id.lower()
    game = fetch_json(f"{CDRAGON}/game/data/characters/{name}/{name}.bin.json")
    found = {}
    for entry in game.values():
        overrides = entry.get("mOverrides") if isinstance(entry, dict) else None
        for override in overrides if isinstance(overrides, list) else []:
            groups = [[i.split("/")[-1] for i in g.get("items", [])]
                      for g in override.get("mRecItemRanges", [])]
            groups = [[{"id": i, "name": clean(items[i]["name"]), "tags": items[i]["tags"]}
                       for i in g if i in items] for g in groups]
            groups = [g for g in groups if g]
            for context in override.get("mOverrideContexts", []) if groups else []:
                key = (context.get("mMapID"), context.get("mModeNameStringId"))
                found.setdefault(key, groups)
    for source, key in (("ARAM", (12, "ARAM")), ("ARAM (bộ cũ)", (12, "{ad33a648}")),
                        ("Summoner's Rift", (11, "CLASSIC"))):
        if key in found:
            return source, found[key]
    return None, []


def play_style(key):
    """Độ khó (1-3), vai trò và lối chơi Riot ghi cho tướng trong client."""
    try:
        x = fetch_json(f"{CDRAGON}/plugins/rcp-be-lol-game-data/global/default/v1/champions/{key}.json")
    except OSError:
        return None  # tướng quá mới: phần chọn tướng tự dùng số của Data Dragon
    return {"difficulty": x["tacticalInfo"]["difficulty"], "roles": x["roles"], "style": x["playstyleInfo"]}


def league(version):
    base = f"{DDRAGON}/cdn/{version}"
    vi = fetch_json(f"{base}/data/vi_VN/championFull.json")["data"]
    en = fetch_json(f"{base}/data/en_US/championFull.json")["data"]
    items = fetch_json(f"{base}/data/vi_VN/item.json")["data"]
    with ThreadPoolExecutor(12) as pool:
        builds = dict(zip(vi, pool.map(lambda key: recommended_items(key, items), vi)))
        play = dict(zip(vi, pool.map(lambda key: play_style(vi[key]["key"]), vi)))
    for key, c in vi.items():
        yield dict(kind="champion", id=key, name_vi=c["name"], name_en=en[key]["name"],
                   text=clean(c["lore"]), url=f"{base}/img/champion/{c['image']['full']}",
                   data={"mechanics": mechanics(en[key]), "build_source": builds[key][0],
                         "build": builds[key][1],
                         "partype_en": en[key]["partype"], "play": play[key],
                         **{k: c[k] for k in ("key", "title", "tags", "info", "stats", "partype",
                                              "allytips", "enemytips")}})
        abilities = [("P", c["passive"], en[key]["passive"], "passive")]
        abilities += [(slot, s, e, "spell")
                      for slot, s, e in zip("QWER", c["spells"], en[key]["spells"])]
        for slot, s, e, folder in abilities:
            yield dict(kind="spell", id=f"{key}.{slot}", parent=key, name_vi=s["name"],
                       name_en=e["name"], text=clean(s["description"]),
                       url=f"{base}/img/{folder}/{s['image']['full']}",
                       data={**{k: s[k] for k in ("cooldownBurn", "costBurn", "rangeBurn", "maxrank") if k in s},
                             "grows": [clean(x) for x in (s.get("leveltip") or {}).get("label", []) if "@" not in x]})

    en = fetch_json(f"{base}/data/en_US/item.json")["data"]
    for key, i in items.items():
        if i["maps"].get("12") and i.get("name"):  # 12 = Vực Gió Hú (ARAM)
            yield dict(kind="item", id=key, name_vi=clean(i["name"]), name_en=clean(en[key]["name"]),
                       text=clean(i["description"]), url=f"{base}/img/item/{i['image']['full']}",
                       data={k: i[k] for k in ("gold", "tags", "stats", "from", "into") if k in i})


def aram_augments():
    vi = {a["id"]: a for a in fetch_json(f"{LCU}/vi_vn/v1/cherry-augments.json")}
    en = {a["id"]: a for a in fetch_json(f"{LCU}/default/v1/cherry-augments.json")}
    strings = fetch_json(f"{CDRAGON}/game/vi_vn/data/menu/en_us/lol.stringtable.json")["entries"]
    game = fetch_json(f"{CDRAGON}/game/maps/modespecificdata/kiwi.bin.json")
    for entry in game.values():
        if not isinstance(entry, dict) or entry.get("__type") != "AugmentData":
            continue
        listed = vi.get(entry.get("AugmentPlatformId"))
        if not listed or not listed["nameTRA"].strip():
            continue
        spell = (game.get(entry.get("RootSpell")) or {}).get("mSpell") or {}
        values = {}
        for v in spell.get("DataValues") or spell.get("mDataValues") or []:
            name, ranks = v.get("mName") or v.get("name"), v.get("mValues") or v.get("values")
            if name and ranks:
                values[name] = ranks[min(1, len(ranks) - 1)]
        formulas = {name: formula(calculation, values) for name, calculation
                    in (spell.get("mSpellCalculations") or {}).items()}
        raw = next((strings[k.lower()] for k in (entry.get("AugmentTooltipTra"),
                    entry.get("DescriptionTra")) if k and strings.get(k.lower())), "")
        yield dict(kind="augment", id=str(listed["id"]), name_vi=clean(listed["nameTRA"]),
                   name_en=clean(en[listed["id"]]["nameTRA"]),
                   rarity=listed["rarity"].removeprefix("k").removesuffix("Choice").lower(),
                   text=clean(raw, {**formulas, **values}, strings), url=game_icon(entry.get("AugmentLargeIconPath")),
                   data={"key": listed["augmentNameId"], "tags": [
                       t.removeprefix("k") for t in listed.get("augmentDisplayTags", [])],
                       "values": values})


def tft_current(version):
    """Tướng, tộc hệ và lõi mùa mới nhất từ Data Dragon (CommunityDragon thường ra chậm hơn)."""
    files = {(lang, kind): fetch_json(f"{DDRAGON}/cdn/{version}/data/{lang}/{kind}.json")["data"]
             for lang in ("vi_VN", "en_US") for kind in ("tft-champion", "tft-trait", "tft-augments")}
    number = max(int(n) for i in files["vi_VN", "tft-champion"] for n in re.findall(r"\d+", i))
    for kind, name in (("tft_champion", "tft-champion"), ("tft_trait", "tft-trait")):
        for key, x in files["vi_VN", name].items():
            english, shown = files["en_US", name][key]["name"], x["name"]
            if english == "Akali":  # hai Akali khác nhau trong cùng một mùa
                suffix = " (K/DA)" if "KDA" in key else " (True Damage)"
                english, shown = english + suffix, shown + suffix
            image = x["image"]
            yield dict(kind=kind, id=key, name_vi=shown, name_en=english, text=None,
                       url=f"{DDRAGON}/cdn/{version}/img/{name}/{image.get('icon') or image['full']}",
                       data={"set": number, "cost": x.get("cost"), "traits": [], "stats": {}})
    for key, x in files["vi_VN", "tft-augments"].items():
        yield dict(kind="tft_augment", id=key, name_vi=clean(x["name"]),
                   name_en=clean(files["en_US", "tft-augments"][key]["name"]), text=clean(x["description"]),
                   url=f"{DDRAGON}/cdn/{version}/img/tft-augment/{x['image']['full']}", data={"set": number})


def tft():
    vi = fetch_json(f"{CDRAGON}/cdragon/tft/vi_vn.json")
    en = fetch_json(f"{CDRAGON}/cdragon/tft/en_us.json")
    number = max(s["number"] for s in vi["setData"])

    def current(source):
        return next(s for s in source["setData"] if s["mutator"] == f"TFTSet{number}")

    now = current(vi)
    names = {x["apiName"]: x["name"] for x in en["items"]}
    items = {x["apiName"]: x for x in vi["items"]}

    def entity(kind, x, text, icon, data):
        return dict(kind=kind, id=x["apiName"], name_vi=clean(x["name"]),
                    name_en=clean(names.get(x["apiName"]) or x["name"]),
                    text=text, url=game_icon(icon), data={"set": number, **data})

    def usable(x):
        return x and x.get("name") and "@" not in x["name"] and not x["name"].startswith("TFT")

    for kind, listing in (("tft_item", now["items"]),):
        for api_name in listing:
            x = items.get(api_name)
            if usable(x):
                yield entity(kind, x, clean(x.get("desc"), x.get("effects")), x["icon"],
                             {"composition": x.get("composition"),
                              "traits": x.get("associatedTraits")})


def download_icons(entities):
    """Tải ảnh song song. Nhiều mục dùng chung một ảnh thì chỉ lưu một file."""
    def path_for(url):
        source = "lol" if url.startswith(DDRAGON) else "game"  # đường dẫn không chứa số bản vá
        tail = url.split("/img/" if source == "lol" else "/game/", 1)[1]
        return f"{source}/{tail}"

    def download(url):
        target = ICONS / path_for(url)
        if target.exists():
            return url, True
        try:
            content = fetch(url)
        except OSError:
            return url, False
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        return url, True

    urls = {e["url"] for e in entities if e["url"]}
    with ThreadPoolExecutor(12) as pool:
        done = dict(pool.map(download, urls))
    for e in entities:
        e["icon"] = path_for(e["url"]) if done.get(e["url"]) else None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    version = fetch_json(f"{DDRAGON}/api/versions.json")[0]
    global CDRAGON, LCU
    pinned = f"https://raw.communitydragon.org/{'.'.join(version.split('.')[:2])}"
    try:  # hai nguồn phải cùng bản vá, nếu không tên và ID sẽ lệch nhau
        fetch(f"{pinned}/content-metadata.json")
        CDRAGON, LCU = pinned, LCU.replace(CDRAGON, pinned)
    except OSError:
        print(f"CommunityDragon chưa có bản {version}, tạm dùng bản mới nhất.")
    entities = {}
    print("Đang lấy dữ liệu tướng, trang bị, lõi ARAM và TFT...", flush=True)
    with ThreadPoolExecutor(3) as pool:
        for source in pool.map(list, (league(version), aram_augments(), tft(), tft_current(version))):
            for e in source:
                entities.setdefault((e["kind"], e["id"]), e)
    entities = list(entities.values())
    print(f"Đang tải ảnh cho {len(entities)} mục...", flush=True)
    download_icons(entities)

    # Ghi ra file tạm rồi thay thế, để lỗi giữa chừng không làm hỏng kho đang dùng.
    DATA.mkdir(exist_ok=True)
    temporary = DB.with_suffix(".new")
    temporary.unlink(missing_ok=True)
    db = sqlite3.connect(temporary)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO meta VALUES (?, ?)",
                   [("version", version), ("cdragon", CDRAGON), ("built", time.strftime("%Y-%m-%d %H:%M"))])
    db.executemany(
        "INSERT INTO entity VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [(e["kind"], e["id"], e["name_vi"], e["name_en"], e.get("rarity"), e.get("parent"),
          e["text"], e["icon"], json.dumps(e["data"], ensure_ascii=False)) for e in entities])
    db.commit()
    print(f"\nPhiên bản {version}")
    for row in db.execute("SELECT kind, COUNT(*), SUM(icon IS NULL) FROM entity GROUP BY kind"):
        print(f"  {row[0]:<13} {row[1]:>5} mục, thiếu ảnh {row[2]}")
    db.close()
    temporary.replace(DB)


if __name__ == "__main__":
    main()
