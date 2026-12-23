"""Gợi ý mua, bán, đổi đồ theo đội địch đang có trong trận.

Đầu vào lấy từ Live Client Data API: đúng những gì bảng điểm (phím Tab) cho người chơi thấy.
Giáp và kháng phép của địch là ƯỚC TÍNH từ chỉ số gốc theo cấp cộng đồ, chưa tính ngọc, lõi, chiêu.
"""
import json
import re
from collections import Counter

import vision

# Món tự biến đổi khi cộng dồn xong: coi như món gốc.
TRANSFORMED = {"3042": "3004", "3040": "3003", "3121": "3119"}
FINISHED_GOLD = 2000
FULL_SLOTS = 6
SWAP_MARGIN = 14  # món mới phải hơn món cũ rõ rệt mới đáng bán đi mua lại
LATE_MARGIN = 10  # cuối trận nhiều tiền, ít thời gian: đổi món mạnh tay hơn
LATE_SECONDS = 15 * 60  # ARAM thường ngã ngũ quanh phút 15-20
LATE_LEVEL, LATE_ITEMS = 16, 4
NO_BOOTS = {"Cassiopeia"}
SNACKS = {"2052"}  # Bánh Quy Poro: kho không ghi nhãn cho món này
# Chỉ số mà mỗi lối chơi cần; món không có chỉ số nào trong đây coi như mua nhầm.
WANTED = {"mage": {"SpellDamage"}, "enchanter": {"SpellDamage", "ManaRegen"},
          "marksman": {"Damage", "AttackSpeed", "CriticalStrike"}, "assassin": {"Damage"},
          "fighter": {"Damage", "AttackSpeed", "Health"}, "tank": {"Health", "Armor", "SpellBlock"}}
WANTED_NAME = {"mage": "sức mạnh phép thuật", "enchanter": "sức mạnh phép thuật hoặc hồi máu",
               "marksman": "sát thương vật lý hoặc tốc độ đánh", "assassin": "sát thương vật lý",
               "fighter": "sát thương vật lý hoặc máu", "tank": "máu, giáp hoặc kháng phép"}
WRONG_VALUE, UNUSUAL_VALUE, GOOD_VALUE = 10, 42, 48
ENCHANTERS = set("Bard Ivern Janna Karma Lulu Milio Nami Rakan Renata Seraphine Sona Soraka "
                 "Yuumi".split())

# Trong game chỉ được mang một món mỗi nhóm (hoặc mang hai món là phí).
EXCLUSIVE = [
    {"3033", "3036", "6694", "3071", "3302"},          # xuyên giáp theo %
    {"3135", "3137", "8010"},                          # xuyên kháng phép theo %
    {"3003", "3004", "3119"},                          # Nước Mắt Nữ Thần
    {"3074", "3748", "6698"},                          # Mãng Xà
    {"3078", "3100", "6662", "2510"},                  # Kiếm Phép
    {"3068", "6664"},                                  # Thiêu Đốt
    {"3053", "3156", "6673", "2525"},                  # khiên cứu mạng
    {"3102", "3814"},                                  # khiên chặn phép
    {"3033", "3165", "6609", "3075"},                  # Vết Thương Sâu
]

# lối chơi -> {món: các nhu cầu mà món đó đáp ứng}
SITUATIONAL = {
    "mage": {"3165": ["heal"], "3135": ["mr"], "3137": ["mr"], "6653": ["hp"], "3157": ["physical"],
             "3102": ["magic"]},
    "enchanter": {"3165": ["heal"], "3222": ["cc"], "3190": ["magic"], "3107": []},
    "marksman": {"3033": ["heal", "armor"], "3036": ["armor", "hp"], "3153": ["hp"],
                 "3091": ["magic"], "3139": ["cc", "magic"], "6673": ["physical"]},
    "assassin": {"6694": ["armor"], "6695": ["shield"], "3814": ["magic", "cc"],
                 "3156": ["magic"], "6333": ["physical"], "6609": ["heal"]},
    "fighter": {"6609": ["heal"], "3071": ["armor"], "3156": ["magic"], "3091": ["magic"],
                "6333": ["physical"], "3153": ["hp"], "3053": ["cc"]},
    "tank": {"3075": ["heal", "attack", "physical"], "3110": ["attack", "physical"],
             "3143": ["crit", "physical"], "2502": ["physical"], "2504": ["magic"],
             "4401": ["magic"], "3065": ["magic"], "6665": []},
}
# Món nền để lấp đủ sáu ô khi danh sách của tướng quá ngắn.
FILLER = {
    "mage": ["3089", "4645", "6653", "3157"], "enchanter": ["6617", "3504", "3107", "2065", "6621"],
    "marksman": ["3031", "3036", "3072", "3094"], "assassin": ["3142", "6699", "6694", "3814"],
    "fighter": ["6610", "3053", "3161", "6333"], "tank": ["3084", "6665", "3068", "2504", "3143"],
}
BOOTS = {"mage": "3020", "enchanter": "3158", "marksman": "3006", "assassin": "3158",
         "fighter": "3047", "tank": "3047"}
STEELCAPS, MERCURY = "3047", "3111"
# Đồ địch lên có tạo lá chắn hoặc hồi máu/hút máu mạnh mà tag có thể chưa đủ.
SHIELD_ITEMS = {"3040", "3053", "3121", "3155", "3156", "3190", "6673", "6692",
                "6617", "3107", "3504", "6616", "6621", "3072"}
HEAL_ITEMS = {"4633", "3146", "2517", "6610", "2502", "3083", "6617", "3107", "6620", "6621"}

HEALERS = set("Aatrox Belveth Briar DrMundo Fiddlesticks Fiora Gwen Illaoi Kayn Maokai MasterYi Milio "
              "Nami Nasus Olaf Renekton Samira Senna Seraphine Sona Soraka Swain Sylas Taric Trundle "
              "Viego Vladimir Volibear Warwick Yuumi Zac".split())
SHIELDERS = set("Diana Ivern Janna Karma KSante Lulu Lux Milio Mordekaiser Nautilus Orianna Riven "
                "Rumble Seraphine Sett Shen Sion Skarner Sona TahmKench Udyr Yasuo Yone".split())
HARD_CC = .6

# Lõi của địch làm họ mạnh thêm ở đâu, dò từ mô tả tiếng Việt của lõi. Chỉ là ước lượng.
EFFECTS = {
    "heal": r"hồi( lại| cho bạn)?[^.]{0,25} máu|hồi máu|hút máu",
    "shield": r"lá chắn|giáp ảo",
    "crit": r"chí mạng",
    "attack": r"tốc độ đánh|khi đánh trúng|đòn đánh",
    "hp": r"\d+%? ?(\(\(\?\)\) )?máu\b(?! đã mất| hiện tại)|máu tối đa của bạn|máu cộng thêm",
    "armor": r"(nhận|tăng|thêm)[^.]{0,40}\bgiáp\b(?! ảo)",
    "mr": r"(nhận|tăng|thêm)[^.]{0,40}kháng phép",
    "magic": r"sát thương phép|sức mạnh phép thuật|smpt",
    "physical": r"sát thương vật lý|sức mạnh công kích|smck",
    "cc": r"choáng|hất tung|trói|khiêu khích|hoảng sợ|hóa đá|câm lặng",
}
EFFECT_NAMES = {"heal": "hồi máu", "shield": "lá chắn", "crit": "chí mạng", "attack": "đánh thường", "hp": "thêm máu",
                "armor": "thêm giáp", "mr": "thêm kháng phép", "magic": "sát thương phép",
                "physical": "sát thương vật lý", "cc": "khống chế"}

REASONS = {
    "heal": "giảm hồi máu của {healers}",
    "shield": "phá lá chắn của {shielders}",
    "armor": "xuyên giáp, địch có khoảng {armor} giáp",
    "mr": "xuyên kháng phép, địch có khoảng {mr} kháng phép",
    "hp": "địch nhiều máu, món này đánh theo % máu hoặc mạnh với mục tiêu trâu",
    "physical": "chống sát thương vật lý ({physical_share}% của địch)",
    "magic": "chống sát thương phép ({magic_share}% của địch)",
    "attack": "làm yếu các tướng đánh thường: {attackers}",
    "crit": "giảm sát thương chí mạng của {critters}",
    "cc": "địch có {cc_count} tướng khống chế cứng",
}
NOT_NEEDED = {
    "heal": "địch gần như không hồi máu", "shield": "địch ít lá chắn",
    "armor": "địch ít giáp", "mr": "địch ít kháng phép", "hp": "địch không trâu",
    "physical": "địch ít sát thương vật lý", "magic": "địch ít sát thương phép",
    "attack": "địch ít đánh thường", "crit": "địch không chí mạng", "cc": "địch ít khống chế",
}


def clip(value):
    return max(0., min(1., value))


class ItemAdvisor:
    def __init__(self, advisor):
        self.advisor = advisor
        with vision.open_db() as db:
            rows = db.execute("SELECT * FROM entity WHERE kind = 'item'").fetchall()
            spells = db.execute("SELECT * FROM entity WHERE kind = 'spell' ORDER BY id").fetchall()
        # Mã dài hơn bốn chữ số là bản sao dành cho chế độ khác.
        self.items = {r["id"]: {"id": r["id"], "name": r["name_vi"], "icon": r["icon"],
                                "text": r["text"] or "", **json.loads(r["data"])}
                      for r in rows if len(r["id"]) == 4}
        self.skills = {}
        for r in spells:
            self.skills.setdefault(r["parent"], []).append(
                {"key": r["id"].rsplit(".", 1)[-1], "name": r["name_vi"], "icon": r["icon"],
                 "text": r["text"] or "", **json.loads(r["data"] or "{}")})
        for skills in self.skills.values():
            skills.sort(key=lambda s: "PQWER".find(s["key"][0]))

    # ---- Lõi của địch ----

    def effects(self, candidates):
        """Tác dụng chung của các lõi có thể (nhiều lõi dùng chung một hình thì chỉ lấy phần giống nhau)."""
        found = None
        for augment_id in candidates:
            if augment_id not in self.advisor.augments:
                return set()  # lõi cường hóa kỹ năng: sức mạnh của kỹ năng đã tính theo tướng
            text = (self.advisor.augments[augment_id]["text"] or "").lower()
            mine = {name for name, pattern in EFFECTS.items() if re.search(pattern, text)}
            found = mine if found is None else found & mine
        return found or set()

    # ---- Phân loại ----

    def is_boots(self, item_id):
        return "Boots" in self.items[item_id]["tags"]

    def is_finished(self, item_id):
        item = self.items[item_id]
        return (item["gold"]["total"] >= FINISHED_GOLD
                and not any(i in self.items for i in item.get("into", [])))

    def is_starter(self, item_id):
        """Đồ khởi đầu: rẻ, không ghép lên được, có chỉ số (nên không phải bình máu hay mắt)."""
        item = self.items[item_id]
        return (300 < item["gold"]["total"] < 1000 and not self.is_boots(item_id)
                and bool(item["tags"]) and "Consumable" not in item["tags"]
                and not any(i in self.items for i in item.get("into", [])))

    def style(self, champion, owned=()):
        profile = self.advisor.profile(champion)
        # Người chơi đã rẽ hẳn sang phép thì đi theo đồ họ đang có.
        finished = [self.items[i]["tags"] for i in owned if self.is_finished(i)]
        magic = sum("SpellDamage" in t for t in finished)
        if len(finished) >= 2 and magic > len(finished) / 2 and profile["ap"] < .5:
            return "mage"
        if champion["id"] in ENCHANTERS:
            return "enchanter"
        if champion["id"] == "Thresh":
            return "tank"
        if profile["tank"] >= .75 and profile["ap"] < .5 and profile["ad"] < .5:
            return "tank"
        if profile["ap"] >= .5:
            return "mage"
        if profile["crit"] >= .5 or (profile["attack"] >= .5 and profile["melee"] == 0):
            return "marksman"
        if champion["tags"][0] == "Assassin":
            return "assassin"
        if "Tank" in champion["tags"] and profile["ad"] < .5:
            return "tank"
        return "fighter" if profile["tank"] >= .3 else "assassin"

    # ---- Đội địch ----

    def enemy(self, player):
        champion, level = player["champion"], player["level"]
        stats, profile = champion["stats"], self.advisor.profile(champion)
        items = [self.items[i] for i in player["items"] if i in self.items]
        bonus = Counter()
        for item in items:
            bonus.update(item["stats"])
        growth = (level - 1) * (.7025 + .0175 * (level - 1))
        tags = [t for i in items for t in i["tags"]]
        ap, ad = bonus["FlatMagicDamageMod"], bonus["FlatPhysicalDamageMod"]
        if ap or ad:  # đồ thật nói đúng hơn lối chơi thường thấy; 1 SMCK đáng giá hơn 1 SMPT
            magic = ap / (ap + 1.6 * ad)
        else:
            magic = profile["ap"] / max(profile["ap"] + profile["ad"], .01)
        if profile["tank"] >= .75 and not (ap or ad):
            magic = .7 if champion["info"]["magic"] >= champion["info"]["attack"] else .3
        worth = sum(i["gold"]["total"] for i in items)
        item_ids = {i["id"] for i in items}
        shield_count = len(item_ids & SHIELD_ITEMS)
        heal_count = len(item_ids & HEAL_ITEMS)
        # Lõi chỉ lộ ra trên bảng điểm (Tab) nên có thể chưa biết; chưa biết thì coi như không có.
        known = player.get("augments") or []
        boost = Counter(e for candidates in known for e in self.effects(candidates))
        magic = clip(magic + .08 * (boost["magic"] - boost["physical"]))
        lifesteal_count = len([t for t in tags if t in ("LifeSteal", "SpellVamp")])
        has_lifesteal = bool(lifesteal_count) or bonus.get("PercentLifeStealMod", 0) > 0
        return {
            "id": champion["id"], "name": champion["name"], "icon": champion["icon"], "level": level,
            "kda": player["kda"], "items": [i["id"] for i in items], "worth": worth, "magic": magic,
            "augments": known, "boost": sorted(boost),
            "armor": stats["armor"] + stats["armorperlevel"] * growth + bonus["FlatArmorMod"] + 20 * boost["armor"],
            "mr": stats["spellblock"] + stats["spellblockperlevel"] * growth + bonus["FlatSpellBlockMod"] + 20 * boost["mr"],
            "hp": stats["hp"] + stats["hpperlevel"] * growth + bonus["FlatHPPoolMod"] + 400 * boost["hp"],
            "bonus_hp": bonus["FlatHPPoolMod"] + 400 * boost["hp"],
            "healer": champion["id"] in HEALERS or has_lifesteal or heal_count > 0 or boost["heal"] > 0,
            "heal": (champion["id"] in HEALERS) + .4 * lifesteal_count + .35 * heal_count + .35 * boost["heal"],
            "shielder": champion["id"] in SHIELDERS or shield_count > 0 or boost["shield"] > 0,
            "shield": (champion["id"] in SHIELDERS) + .75 * shield_count + .5 * boost["shield"],
            "crit": tags.count("CriticalStrike") >= 1 or boost["crit"] > 0,
            "attack": "AttackSpeed" in tags or "CriticalStrike" in tags or profile["attack"] >= .6 or boost["attack"] >= 2,
            "cc": champion["mechanics"]["cc"] >= HARD_CC or boost["cc"] > 0,
            "tank": bonus["FlatHPPoolMod"] >= 1000 or profile["tank"] >= .75,
            # Ai nhiều mạng, nhiều đồ thì gây phần lớn sát thương.
            "threat": 1 + worth / 4000 + max(player["kda"][0] - player["kda"][1], -3) * .1,
        }

    def analyse(self, players):
        """Tóm tắt đội địch, kèm mức cần thiết (0-1) của từng kiểu khắc chế."""
        enemies = sorted((self.enemy(p) for p in players), key=lambda e: -e["threat"])
        if not enemies:
            return None
        count = len(enemies)
        total = sum(e["threat"] for e in enemies)
        magic = sum(e["magic"] * e["threat"] for e in enemies) / total
        armor, mr = (sum(e[k] for e in enemies) / count for k in ("armor", "mr"))

        def names(key):
            return ", ".join(e["name"] for e in enemies if e[key])[:60]
        cc = sum(e["cc"] for e in enemies)
        needs = {
            "heal": clip(sum(e["heal"] for e in enemies) / 2),
            "shield": clip(sum(e["shield"] for e in enemies) / 2.5),
            "armor": clip((armor - 55) / 65), "mr": clip((mr - 40) / 50),
            "hp": clip((sum(e["bonus_hp"] for e in enemies) / count - 250) / 900),
            "physical": clip((1 - magic - .35) / .4), "magic": clip((magic - .35) / .4),
            "attack": clip(sum(e["attack"] for e in enemies) / 3),
            "crit": clip(sum(e["crit"] for e in enemies) / 2), "cc": clip((cc - 1) / 3),
        }
        return {"enemies": enemies, "needs": needs, "facts": {
            "healers": names("healer"), "shielders": names("shielder"), "attackers": names("attack"),
            "critters": names("crit"), "armor": round(armor), "mr": round(mr), "cc_count": cc,
            "magic_share": round(100 * magic), "physical_share": 100 - round(100 * magic)}}

    def summary(self, team):
        """Vài dòng đọc nhanh về đội địch."""
        needs, facts = team["needs"], team["facts"]
        magic = facts["magic_share"]
        lines = [f"Sát thương: {facts['physical_share']}% vật lý, {magic}% phép (ước tính)"]
        lines.append(f"Độ cứng trung bình: {facts['armor']} giáp, {facts['mr']} kháng phép")
        if needs["heal"] >= .5:
            lines.append(f"Hồi máu nhiều: {facts['healers']}")
        if needs["shield"] >= .6:
            lines.append(f"Nhiều lá chắn: {facts['shielders']}")
        if needs["crit"] >= .5:
            lines.append(f"Chí mạng: {facts['critters']}")
        if facts["cc_count"] >= 3:
            lines.append(f"{facts['cc_count']} tướng có khống chế cứng")
        return lines

    # ---- Chọn đồ ----

    def scores(self, champion, style, team, late=False):
        """{món: (điểm, [lý do])} cho mọi món đáng cân nhắc. Cuối trận thì đồ khắc chế nặng điểm hơn."""
        weight = 50 if late else 38
        scores = {}
        groups, _ = self.advisor.shopping(champion)
        for position, group in enumerate(groups):
            for alternate, item in enumerate(group):
                if item["id"] in self.items and self.is_finished(item["id"]):
                    value = 70 - 5 * position - 9 * alternate
                    scores.setdefault(item["id"], [value, ["đồ cốt lõi của tướng"]
                                                   if position < 3 else ["hợp với tướng"]])
        for position, item_id in enumerate(FILLER[style]):
            scores.setdefault(item_id, [38 - 2 * position, ["hợp lối chơi"]])
        for item_id, roles in SITUATIONAL[style].items():
            entry = scores.setdefault(item_id, [26, []])
            if not team:
                continue
            for role in roles:
                need = team["needs"][role]
                if need >= .4:
                    entry[0] += weight * need / (1 if role == roles[0] else 2)
                    entry[1] = [REASONS[role].format(**team["facts"])] + [
                        r for r in entry[1] if r != "hợp lối chơi"]
            if roles and all(team["needs"][r] < .2 for r in roles):
                entry[0] -= 22
                entry[1] = [NOT_NEEDED[roles[0]]]
        return {i: s for i, s in scores.items()
                if i in self.items and self.items[i]["gold"]["purchasable"]}

    def boots(self, champion, style, team):
        groups, _ = self.advisor.shopping(champion)
        usual = next((i["id"] for g in groups for i in g if i["id"] in self.items
                      and self.is_boots(i["id"]) and i["id"] != "1001"), BOOTS[style])
        if team:
            needs, facts = team["needs"], team["facts"]
            # Pháp sư, xạ thủ cần giày tấn công, nên chỉ đổi khi địch lệch hẳn về một phía.
            bar = 1. if style in ("mage", "marksman") else .6
            if needs["physical"] >= bar and needs["attack"] >= .6:
                return STEELCAPS, [REASONS["attack"].format(**facts)]
            if needs["magic"] >= bar or needs["cc"] >= max(bar, .67):
                return MERCURY, [REASONS["magic" if needs["magic"] >= bar else "cc"].format(**facts)]
        return usual, ["giày thường dùng của tướng"]

    def missing(self, item_id, bag):
        """Tiền còn thiếu để ghép món này; bag là các mảnh đang có, dùng rồi thì trừ đi."""
        if bag[item_id] > 0:
            bag[item_id] -= 1
            return 0
        item = self.items[item_id]
        parts = [p for p in item.get("from", []) if p in self.items]
        if not parts:
            return item["gold"]["total"]
        return (item["gold"]["total"] - sum(self.items[p]["gold"]["total"] for p in parts)
                + sum(self.missing(p, bag) for p in parts))

    def next_part(self, item_id, bag, gold):
        """Mảnh đắt nhất mua được ngay để tiến tới món này."""
        best, queue, bag = None, list(self.items[item_id].get("from", [])), Counter(bag)
        while queue:
            part = queue.pop(0)
            if part not in self.items:
                continue
            if bag[part] > 0:
                bag[part] -= 1
                continue
            cost = self.missing(part, Counter(bag))
            if cost <= gold and (best is None or cost > best[1]):
                best = (part, cost)
            queue += self.items[part].get("from", [])
        return best

    def advise(self, champion, me=None, enemies=(), no_boots=False):
        """me = {items, gold, level} hoặc None khi chỉ tra cứu ngoài trận."""
        team = self.analyse(enemies)
        gold = me["gold"] if me else None
        owned = [TRANSFORMED.get(i, i) for i in (me["items"] if me else [])]
        owned = [i for i in owned if i in self.items and self.takes_slot(i)]
        style = self.style(champion, owned)
        finished = [i for i in owned if self.is_finished(i)]
        late = bool(me) and (me.get("late") or (me.get("time") or 0) >= LATE_SECONDS
                             or me.get("time") is not None and me["level"] >= LATE_LEVEL
                             and len(finished) >= LATE_ITEMS)
        scores = self.scores(champion, style, team, late)
        boots = next((i for i in owned if self.is_boots(i) and i != "1001"), None)
        parts = Counter(i for i in owned if i not in finished and i != boots)

        def clash(item_id, others):
            return any(item_id in g and g & (set(others) - {item_id}) for g in EXCLUSIVE)

        def order(item_id):  # món đang ghép dở được ưu tiên ghép nốt
            total = self.items[item_id]["gold"]["total"]
            return scores[item_id][0] + 25 * (1 - self.missing(item_id, Counter(parts)) / total)

        wants_boots = (not no_boots and not boots and champion["id"] not in NO_BOOTS
                       and not (late and len(finished) >= LATE_ITEMS))  # gần hết trận thì lấy món lớn
        room = FULL_SLOTS - len(finished) - bool(boots) - wants_boots
        ranked = sorted(scores, key=order, reverse=True)
        picked = []
        for item_id in ranked:
            if len(picked) >= room:
                break
            if item_id not in finished and not clash(item_id, finished + picked):
                picked.append(item_id)
        plan = [(i, scores[i][1]) for i in picked]
        if wants_boots:
            plan.insert(0 if finished or parts["1001"] else min(1, len(plan)),
                        self.boots(champion, style, team))

        def make_entry(item_id, reasons, bag, purse):
            before = Counter(bag)
            cost = self.missing(item_id, bag)
            entry = {"id": item_id, "name": self.items[item_id]["name"], "cost": cost,
                     "total": self.items[item_id]["gold"]["total"], "reasons": reasons[:2], "note": None}
            if purse is not None:
                if cost <= purse:
                    entry["note"] = "Đủ tiền mua ngay"
                    purse -= cost
                else:
                    part = self.next_part(item_id, before, purse) if purse >= 300 else None
                    if part:
                        entry["note"] = f"Mua trước: {self.items[part[0]]['name']} ({part[1]})"
                    purse = 0  # dồn tiền cho món đứng trước
            return entry, purse

        buys, bag, purse = [], Counter(parts), gold
        for item_id, reasons in plan:
            entry, purse = make_entry(item_id, reasons, bag, purse)
            buys.append(entry)

        extra = None
        if wants_boots:
            alt_id = next((i for i in ranked if i not in finished and i not in picked
                           and not clash(i, finished + picked)), None)
            if alt_id:
                extra, _ = make_entry(alt_id, scores[alt_id][1], Counter(parts), gold)

        sells = self.sells(champion, style, owned, finished, picked, scores, clash, team, boots, no_boots, late, gold)
        return {"style": style, "team": team, "late": late,
                "bag": self.grade(champion, style, owned, scores, team, boots, buys, sells), "summary": self.summary(team) if team else [],
                "buys": buys, "extra": extra, "no_boots": no_boots,
                "sells": sells,
                "owned": owned, "full": len(owned) >= FULL_SLOTS}

    def takes_slot(self, item_id):
        """Bánh Poro, mắt cắm và đồ dùng một lần không tính vào sáu ô đồ."""
        return item_id not in SNACKS and not {"Consumable", "Trinket"} & set(self.items[item_id]["tags"])

    def value(self, item_id, style, scores):
        """(điểm, lý do) của một món đang mang, kể cả món nằm ngoài danh sách gợi ý."""
        if item_id in scores:
            value, why = scores[item_id]
            return value, why[0] if why else "không có gì nổi bật trước đội địch này"
        if not WANTED[style] & set(self.items[item_id]["tags"]):
            return WRONG_VALUE, f"mua nhầm: không cho {WANTED_NAME[style]}, thứ tướng này cần"
        return UNUSUAL_VALUE, "dùng được, nhưng không nằm trong bộ đồ thường dùng"

    def grade(self, champion, style, owned, scores, team, boots, buys, sells):
        """Chấm từng món đang mang: [{id, name, level, why}], level là Hợp / Tạm / Không hợp."""
        selling, out = {s["id"]: s for s in sells}, []
        # Tướng ít dữ liệu đồ thì điểm nào cũng thấp, nên món nằm trong nhóm đầu của trận này cũng là hợp.
        top = sorted(scores, key=lambda i: -scores[i][0])[:5]
        for item_id in owned:
            level, why = "Tạm", ""
            if self.is_boots(item_id):
                best, reason = self.boots(champion, style, team)
                if item_id == "1001":
                    why = f"nâng thành {self.items[best]['name']}"
                elif item_id == best or not team or reason[0].startswith("giày thường"):
                    level, why = "Hợp", "giày hợp với trận này"
                else:
                    why = f"{self.items[best]['name']} hợp hơn: {reason[0]}"
            elif self.is_finished(item_id):
                value, why = self.value(item_id, style, scores)
                level = "Hợp" if value >= GOOD_VALUE or item_id in top else "Tạm" if value > WRONG_VALUE + 10 else "Không hợp"
            elif self.is_starter(item_id):
                why = "đồ khởi đầu, bán khi hết ô"
            else:
                target = next((b["name"] for b in buys if self.builds_into(item_id, b["id"])), None)
                level, why = ("Hợp", f"ghép vào {target}") if target else (
                    "Tạm", "chưa ghép vào món nào đang gợi ý")
            if item_id in selling:
                swap = selling[item_id]
                if level == "Hợp" and not self.is_boots(item_id):
                    level = "Tạm"
                if swap["to"]:
                    why = f"nên đổi sang {swap['to_name']}"
            out.append({"id": item_id, "name": self.items[item_id]["name"], "level": level, "why": why,
                        "sell": item_id in selling})
        return out

    def builds_into(self, part, item_id):
        parts = self.items[item_id].get("from", [])
        return part in parts or any(self.builds_into(part, p) for p in parts if p in self.items)

    def sells(self, champion, style, owned, finished, picked, scores, clash, team, boots=None, no_boots=False,
              late=False, gold=None):
        """Món nên bán: đồ khởi đầu, món mua nhầm, món hết tác dụng, và giày khi cuối trận đã đủ đồ."""
        out, full = [], len(owned) >= FULL_SLOTS
        for item_id in owned:
            if self.is_starter(item_id):
                out.append({"id": item_id, "name": self.items[item_id]["name"], "to": None,
                            "gain": self.items[item_id]["gold"]["sell"], "now": full,
                            "reason": "đồ khởi đầu, nhường ô cho món lớn"})
        spare = [i for i in sorted(scores, key=lambda i: -scores[i][0])
                 if i not in finished and i not in picked]  # món sắp mua thì không cần bán gì để đổi
        used = set()

        def swap(old, others, now, reason):
            """Thêm lời khuyên đổi món old lấy món còn trống tốt nhất."""
            new = next((i for i in spare if i not in used and not clash(i, others)), None)
            if new is None:
                return
            used.add(new)
            gain = self.items[old]["gold"]["sell"]
            cost = self.items[new]["gold"]["total"]
            out.append({"id": old, "name": self.items[old]["name"], "to": new, "to_name": self.items[new]["name"],
                        "now": now and (gold is None or not late or gold + gain >= cost), "gain": gain,
                        "short": max(0, cost - gain - gold) if gold is not None and now else 0,
                        "reason": reason(new)})

        wrong = [i for i in finished if self.value(i, style, scores)[0] <= WRONG_VALUE]
        for old in wrong[:2]:
            swap(old, [i for i in finished if i != old] + picked, full,
                 lambda new, old=old: self.value(old, style, scores)[1])
        if boots and (no_boots or late and len(finished) >= LATE_ITEMS and not self.needs_boots(boots, team)):
            enough = len(finished) >= FULL_SLOTS - 1
            swap(boots, finished + picked, enough or no_boots and full, lambda new: (
                f"không lên giày ở ARAM, đổi sang {self.items[new]['name']}" if no_boots else
                "cuối trận, đủ 5 món lớn rồi thì món thứ 6 mạnh hơn giày; đổi lại bạn chạy chậm hơn"))
        if not team or len(finished) < 3:
            return out
        swaps, margin = [], LATE_MARGIN if late else SWAP_MARGIN
        for old in finished:
            if old in wrong:
                continue
            value, why = self.value(old, style, scores)
            rest = [i for i in finished if i != old]
            new = next((i for i in spare if i not in used and not clash(i, rest + picked)), None)
            if new and scores[new][0] - value >= margin:
                swaps.append((scores[new][0] - value, old, why))
        ready = full and len(finished) >= (LATE_ITEMS if late else FULL_SLOTS - 1)
        for _, old, why in sorted(swaps, reverse=True)[:max(0, 2 - len(used))]:
            before = scores.get(old, (UNUSUAL_VALUE,))[0]
            rest = [i for i in finished if i != old] + picked
            new = next((i for i in spare if i not in used and not clash(i, rest)), None)
            if new and scores[new][0] - before >= margin:
                swap(old, rest, ready, lambda new, why=why: f"{why}; {scores[new][1][0]}")
        out.sort(key=lambda s: not s["now"])  # việc làm được ngay đứng trước
        return out

    def needs_boots(self, boots, team):
        """Giày Thủy Ngân, Giày Thép Gai đang khắc đúng đội địch thì giữ tới cuối."""
        if not team:
            return False
        needs = team["needs"]
        return (boots == MERCURY and max(needs["cc"], needs["magic"]) >= .8
                or boots == STEELCAPS and needs["physical"] >= .6 and needs["attack"] >= .6)
