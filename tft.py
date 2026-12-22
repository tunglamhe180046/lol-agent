"""Lập kế hoạch đội hình TFT TRƯỚC trận: nhiều hướng đi, độ dễ của từng hướng, đồ và lộ trình.

    python tft.py                         vài hướng đi khác nhau
    python tft.py --trait Pentakill       hướng xoay quanh một tộc hệ
    python tft.py --carry Jinx            hướng xoay quanh một chủ lực

Cố ý KHÔNG đọc bàn cờ, cửa hàng hay đội hình đối thủ trong trận: quy định TFT của Riot cấm app
theo dõi tướng của đối thủ và cấm gợi ý dựa trên trạng thái trận đang chơi. Gợi ý cố định có từ
trước trận thì được phép, kể cả khi để mở suốt trận.
https://support-developer.riotgames.com/hc/en-us/articles/22698732381587-Teamfight-Tactics
"""
import argparse
import json
import sys
from collections import Counter
from functools import lru_cache

import numpy as np

import tft_set as S
import vision

STYLES = {"any": "Mọi lối chơi", "reroll": "Gom tướng rẻ lên 3 sao", "four": "Lên cấp 8, chủ lực 4 vàng",
          "five": "Lên cấp 9, chủ lực 5 vàng"}
BEAM = 90

ITEMS = {
    "tank": ["Warmog's Armor", "Gargoyle Stoneplate", "Sunfire Cape"],
    "ap": ["Spear of Shojin", "Jeweled Gauntlet", "Rabadon's Deathcap"],
    "ad": ["Infinity Edge", "Last Whisper", "Giant Slayer"],
    "attack": ["Guinsoo's Rageblade", "Kraken's Fury", "Giant Slayer"],
    "melee": ["Bloodthirster", "Titan's Resolve", "Sterak's Gage"],
}
ATTACKERS = {"Yunara", "Ashe", "Bard", "Kayle", "Locke", "Zeri", "Jinx", "Vayne", "Aphelios"}
# Tướng hỗ trợ: đứng trong đội thì tốt, dồn đồ làm chủ lực thì không.
SUPPORTS = {"Renata Glasc", "Neeko", "Lulu", "Seraphine", "Bard", "Ekko", "Janna", "Alune", "Lux", "Jax"}
MELEE = {"Katarina", "Kayn", "Camille", "Briar", "Viego", "Yasuo", "Yone", "Qiyana", "Evelynn", "Jax",
         "Akali (K/DA)", "Akali (True Damage)", "Gwen", "Lee Sin", "Pyke", "Ekko", "Smeech", "Mordekaiser"}


def star_goal(cost):
    return 3 if cost <= 3 else 2


def roll_level(cost):
    """Cấp mà ở đó nên dừng lại đổi cửa hàng để tìm tướng giá này."""
    return {1: 5, 2: 6, 3: 7, 4: 8, 5: 9}[cost]


class Planner:
    def __init__(self):
        self.units = {}
        for line in S.UNITS.strip().splitlines():
            name, traits = line.split(": ")
            self.units[name.rstrip("*")] = {"name": name.rstrip("*"), "locked": name.endswith("*"),
                                            "traits": traits.split(", ")}
        with vision.open_db() as db:
            rows = db.execute("SELECT * FROM entity WHERE kind IN "
                              "('tft_champion', 'tft_trait', 'tft_item')").fetchall()
        official = {}
        for r in rows:
            data = json.loads(r["data"])
            if r["kind"] == "tft_champion" and data["set"] == S.SET:
                official[r["name_en"]] = {"cost": data["cost"], "icon": r["icon"], "show": r["name_vi"]}
        self.missing = sorted(set(self.units) ^ set(official))  # khác rỗng: dữ liệu đã lệch mùa
        self.units = {n: {**u, **official[n]} for n, u in self.units.items() if n in official}
        self.traits = {r["name_en"]: r["name_vi"] for r in rows if r["kind"] == "tft_trait"}
        self.items, component = {}, {}
        for r in rows:
            if r["kind"] == "tft_item" and r["id"].startswith("DA_"):
                component[r["id"]] = r
                parts = json.loads(r["data"]).get("composition") or []
                if len(parts) == 2 and "Emblem" not in r["id"]:
                    self.items[r["name_en"]] = {"name": r["name_vi"], "icon": r["icon"], "parts": parts}
        self.components = {i: {"name": r["name_vi"], "icon": r["icon"]} for i, r in component.items()}
        # Tướng còn khóa chưa nằm trong bể, nên không làm loãng cửa hàng.
        self.open = Counter(u["cost"] for u in self.units.values() if not u["locked"])
        # 7 vàng phải làm nhiệm vụ rất dài: không đưa vào kế hoạch.
        self.pool = [u for u in self.units.values() if u["cost"] <= 5]
        for u in self.pool:
            name = u["name"]
            u["tank"] = (name in S.TANKS or bool(S.TANK_TRAITS & set(u["traits"]))) and name not in S.NOT_TANKS
        self.build_tables()

    # ---- Đội hình ----

    def active(self, names, stars=2):
        """{tộc hệ: (số đếm, mốc đạt được, mốc kế tiếp)} với các tộc hệ có mốc."""
        count = Counter()
        for name in names:
            for trait in self.units[name]["traits"]:
                count[trait] += stars if trait == "K/DA" else 1
        out = {}
        for trait, number in count.items():
            steps = S.BREAKPOINTS.get(trait)
            if steps:
                reached = max((s for s in steps if s <= number), default=0)
                out[trait] = (number, reached, next((s for s in steps if s > number), None))
        return out

    def build_tables(self):
        """Bảng số để chấm hàng nghìn đội một lượt."""
        names = [u["name"] for u in self.pool]
        self.index = {n: i for i, n in enumerate(names)}
        self.names = np.array(names)
        self.has = np.array([[t in u["traits"] for t in S.BREAKPOINTS] for u in self.pool], int)
        self.costs = np.array([u["cost"] for u in self.pool])
        self.tanks = np.array([u["tank"] for u in self.pool], int)
        self.extra = np.array([.5 * sum(t not in S.BREAKPOINTS for t in u["traits"]) - .9 * u["locked"]
                               for u in self.pool])
        self.akali = np.array([n.startswith("Akali") for n in names])
        self.keys = np.random.default_rng(1).integers(1, 2 ** 62, len(names))
        self.tables = {}
        for stars in (1, 2):
            table = np.zeros((len(S.BREAKPOINTS), 40))
            for row, (trait, steps) in enumerate(S.BREAKPOINTS.items()):
                for number in range(40):
                    reached = [s for s in steps if s <= number * (stars if trait == "K/DA" else 1)]
                    if reached:
                        units = reached[-1] / (stars if trait == "K/DA" else 1)
                        table[row, number] = units ** 1.32 * (.85 + .15 * len(reached) / len(steps))
            self.tables[stars] = table

    def grade(self, counts, value, tanks, size, stars):
        low, high = size * .375, size * .55
        return (self.tables[stars][np.arange(counts.shape[-1]), counts].sum(-1) + value
                - 4 * (np.maximum(low - tanks, 0) + np.maximum(tanks - high, 0)))

    def worth(self, names, stars=2, cost_weight=.55):
        """Điểm sức mạnh lý thuyết: mốc tộc hệ, giá tướng, cân bằng đỡ đòn và sát thương."""
        rows = [self.index[n] for n in names]
        return float(self.grade(self.has[rows].sum(0), (cost_weight * self.costs + self.extra)[rows].sum(),
                                self.tanks[rows].sum(), len(rows), stars))

    def search(self, size, start, allowed, bonus=None, cost_weight=.55, stars=2, width=BEAM):
        """Tìm chùm: mỗi bước thêm một tướng, giữ lại các đội điểm cao nhất."""
        value = cost_weight * self.costs + self.extra
        for name, plus in (bonus or {}).items():
            value[self.index[name]] += plus
        usable = np.zeros(len(self.pool), bool)
        usable[[self.index[u["name"]] for u in allowed]] = True
        teams = np.zeros((1, len(self.pool)), bool)
        teams[0, [self.index[n] for n in start]] = True
        for number in range(len(start) + 1, size + 1):
            free = usable & ~teams & ~(self.akali & teams[:, self.akali].any(1)[:, None])
            team, unit = np.nonzero(free)
            _, first = np.unique((teams @ self.keys)[team] + self.keys[unit], return_index=True)
            team, unit = team[first], unit[first]
            counts = (teams @ self.has)[team] + self.has[unit]
            score = self.grade(counts, (teams @ value)[team] + value[unit],
                               (teams @ self.tanks)[team] + self.tanks[unit], number, stars)
            best = np.argsort(-score, kind="stable")[:width]
            teams = teams[team[best]]
            teams[np.arange(len(best)), unit[best]] = True
        return [frozenset(self.names[row].tolist()) for row in teams]

    # ---- Độ dễ ----

    @lru_cache(None)
    def gold_to_find(self, name, copies, level, taken=0):
        """Vàng đổi cửa hàng trung bình để gom đủ số bản, khi người khác đã giữ `taken` bản."""
        cost, locked = self.units[name]["cost"], self.units[name]["locked"]
        left = S.COPIES[cost] - taken
        rest = (self.open[cost] - (not locked)) * S.COPIES[cost]
        if left < copies or not S.ODDS[level][cost - 1]:
            return None
        rolls = 0
        for got in range(copies):
            chance = S.ODDS[level][cost - 1] / 100 * (left - got) / (left - got + rest)
            rolls += 1 / (5 * chance)
        return round(2 * rolls)

    def ease(self, carry):
        """(0-100, vàng cần khi không ai tranh, khi một người khác cũng đi hướng này)."""
        cost = self.units[carry]["cost"]
        copies, level = 3 ** (star_goal(cost) - 1), roll_level(cost)
        # Trước lúc dừng lại tìm, thường đã nhặt được vài bản tướng rẻ trên đường đi.
        need = copies - {1: 4, 2: 3, 3: 3, 4: 0, 5: 0}[cost]
        alone = self.gold_to_find(carry, need, level)
        crowded = self.gold_to_find(carry, need, level, taken={1: 6, 2: 6, 3: 5, 4: 3, 5: 2}[cost])
        climb = sum(S.XP[n] for n in range(4, level + 1))
        total = alone + .6 * climb + (15 if self.units[carry]["locked"] else 0)
        return round(max(5, min(95, 125 - total * .62))), alone, crowded

    # ---- Kế hoạch ----

    def role(self, name):
        if self.units[name]["tank"]:
            return "tank"
        if name in S.MAGIC:
            return "ap"
        return "attack" if name in ATTACKERS else "melee" if name in MELEE else "ad"

    def pick_carry(self, team, style):
        """Chủ lực: tướng gây sát thương dùng được nhiều tộc hệ đang bật nhất, đúng mức giá của lối chơi."""
        wanted = {"reroll": (1, 2, 3), "four": (4,), "five": (5,), "any": (1, 2, 3, 4, 5)}[style]
        active = self.active(team)
        choices = [n for n in team if not self.units[n]["tank"] and n not in SUPPORTS and self.units[n]["cost"] in wanted]
        return max(choices, key=lambda n: (
            sum(active[t][1] for t in self.units[n]["traits"] if t in active)
            + 1.5 * self.units[n]["cost"] * (style in ("any", "four")), n), default=None)

    def plan(self, team, style, carry=None):
        carry = carry or self.pick_carry(team, style)
        if carry is None:
            return None
        cost = self.units[carry]["cost"]
        final_size = len(team)
        team = frozenset(team)
        near = {n: 1.6 for n in team}
        cheap = [u for u in self.pool if not u["locked"]]
        early = self.search(4, (), [u for u in cheap if u["cost"] <= 2], near, .2, 1, 30)[0]
        middle = self.search(6, (), [u for u in cheap if u["cost"] <= 3 or u["name"] in team and u["cost"] == 4],
                             near, .35, 2, 30)[0]
        active = self.active(team)
        tank = max((n for n in team if self.units[n]["tank"]), default=None, key=lambda n: (
            self.units[n]["cost"] + sum(active[t][1] for t in self.units[n]["traits"] if t in active), n))
        holders = [(carry, ITEMS[self.role(carry)])] + ([(tank, ITEMS["tank"])] if tank else [])
        parts = Counter(p for _, names in holders for i in names for p in self.items[i]["parts"])
        ease, alone, crowded = self.ease(carry)
        main = max((t for t in active if active[t][1]), key=lambda t: (
            active[t][1] / (2 if t == "K/DA" else 1), t in self.units[carry]["traits"], t))
        return {"carry": carry, "tank": tank, "team": self.order(team), "size": final_size,
                "early": self.order(early), "middle": self.order(middle), "main": main,
                "active": sorted(((t, *v) for t, v in active.items() if v[1]), key=lambda x: (-x[2], x[0])),
                "items": holders, "parts": parts.most_common(5),
                "carousel": {"tank": self.wanted(ITEMS["tank"]), "damage": self.wanted(ITEMS[self.role(carry)])}, "ease": ease, "gold": (alone, crowded),
                "level": roll_level(cost), "stars": star_goal(cost), "cost": cost,
                "locked": [n for n in self.order(team) if self.units[n]["locked"]],
                "worth": round(self.worth(team), 1), "roadmap": self.roadmap(carry, style)}

    def wanted(self, items):
        """Đồ lẻ nên lấy để ghép các món này, món cần nhiều lần đứng trước."""
        return [part for part, _ in Counter(p for i in items for p in self.items[i]["parts"]).most_common(4)]

    def roadmap(self, carry, style):
        """Việc cần làm ở đầu mỗi giai đoạn: [(vòng, cấp, việc)]. Đây là nhịp chơi phổ biến, cố định từ
        trước trận chứ không đổi theo trận đang chơi."""
        cost, name = self.units[carry]["cost"], self.units[carry]["show"]
        steps = {
            1: [(4, "Giữ mọi bản của {0}, ghép đồ sớm để giữ máu."),
                (5, "Ở lại cấp 5. Giữ 50 vàng, chỉ đổi cửa hàng bằng phần dư."),
                (6, "{0} đã 3 sao thì lên cấp 6 rồi 7, chưa thì đổi thêm."),
                (8, "Lên cấp 8, thêm tướng 4 và 5 vàng ở tuyến sau.")],
            2: [(4, "Giữ mọi bản của {0}, ghép đồ sớm để giữ máu."),
                (5, "Lên cấp 6 ở vòng 3-2, rồi đổi bằng phần dư trên 50 vàng."),
                (6, "{0} đã 3 sao thì lên cấp 7, chưa thì đổi thêm."),
                (8, "Lên cấp 8, hoàn thiện đội hình cuối.")],
            3: [(4, "Dùng tướng rẻ cùng tộc hệ giữ máu, gom tiền lãi."),
                (5, "Lên cấp 6 ở vòng 3-2, giữ các bản {0} gặp được."),
                (7, "Ở lại cấp 7, đổi bằng phần dư trên 50 vàng để tìm {0}."),
                (8, "{0} đã 3 sao thì lên cấp 8, thêm tướng 4 và 5 vàng.")],
            4: [(4, "Dùng đội đầu trận, để dành đồ cho {0}."),
                (5, "Lên cấp 6 ở vòng 3-2, giữ 50 vàng ăn lãi."),
                (7, "Lên cấp 8 ở vòng 4-2 đến 4-5, rồi dồn vàng tìm {0}."),
                (8, "{0} đã 2 sao thì gom tiền lên cấp 9.")],
            5: [(4, "Dùng đội đầu trận, ưu tiên thắng chuỗi hoặc thua chuỗi để có tiền."),
                (5, "Lên cấp 6 ở vòng 3-2, giữ 50 vàng ăn lãi."),
                (7, "Lên cấp 8 ở vòng 4-2 đến 4-5, đổi ít thôi để giữ máu."),
                (8, "Lên cấp 9 sớm nhất có thể, rồi dồn vàng tìm {0}.")]}[cost]
        return [(when, level, text.format(name)) for when, (level, text) in
                zip(("2-1", "3-1", "4-1", "5-1"), steps)]

    def order(self, team):
        return sorted(team, key=lambda n: (self.units[n]["cost"], n))

    @lru_cache(None)
    def directions(self, trait=None, carry=None, style="any", count=5):
        """Các hướng khác nhau rõ rệt, dễ và mạnh đứng trước."""
        styles = [style] if style != "any" else ["reroll", "four", "five"]
        if carry:
            cost = self.units[carry]["cost"]
            styles = ["reroll" if cost <= 3 else "four" if cost == 4 else "five"]
        plans = []
        for chosen in styles:
            size, weight = {"reroll": (7, .3), "four": (8, .55), "five": (9, .7)}[chosen]
            limit = {"reroll": 4, "four": 5, "five": 5}[chosen]
            allowed = [u for u in self.pool if u["cost"] <= limit]
            if trait:
                seeds = [(u["name"],) for u in allowed if trait in u["traits"]]
                bonus = {s[0]: 1.2 for s in seeds}  # nghiêng về tộc hệ đã chọn
            else:
                wanted = {"reroll": (2, 3), "four": (4,), "five": (5,)}[chosen]
                seeds, bonus = [(u["name"],) for u in allowed if u["cost"] in wanted and not u["tank"]
                                and u["name"] not in SUPPORTS], {}
            if carry:
                if self.units[carry]["tank"]:
                    raise ValueError(f"{carry} là tướng đỡ đòn, hãy chọn một chủ lực gây sát thương.")
                seeds, bonus = [(carry,)], {t["name"]: .8 for t in allowed
                                            if set(t["traits"]) & set(self.units[carry]["traits"])}
            for seed in seeds:
                width = BEAM if len(seeds) == 1 else 12
                kin = bonus or {u["name"]: .6 for u in allowed
                                if set(u["traits"]) & set(self.units[seed[0]]["traits"])}
                for team in self.search(size, seed, allowed, kin, weight, 2, width)[:25 if carry else 2]:
                    if trait and not self.active(team).get(trait, (0, 0))[1]:
                        continue
                    if not .3 * size <= sum(self.units[n]["tank"] for n in team) <= .7 * size:
                        continue  # tuyến trước quá mỏng, hoặc không có ai gây sát thương
                    plans.append((team, chosen))
        ready = [p for p in (self.plan_quick(t, s, carry) for t, s in plans) if p]
        ready.sort(key=lambda p: -p[0])
        out, seen = [], []
        for loose in (False, True):  # lượt hai nới điều kiện khác nhau nếu chưa đủ hướng
            for _, team, chosen, main in ready:
                if len(out) >= count:
                    break
                if any(len(team & other) > (len(team) - 2 if loose else len(team) // 2)
                       or not loose and not carry and main == lead for other, lead in seen):
                    continue
                seen.append((team, main))
                out.append(self.plan(team, chosen, carry or main))
        out.sort(key=lambda p: -p["ease"])
        for p in out:  # hướng dễ chuyển sang nhất khi thấy nhiều người cùng tìm chủ lực này
            others = [o for o in out if o["carry"] != p["carry"]]
            p["backup"] = max(others, default=None, key=lambda o: (
                len(set(p["early"] + p["middle"] + p["team"]) & set(o["early"] + o["middle"] + o["team"])),
                o["ease"]))
            p["backup"] = p["backup"] and p["backup"]["carry"]
        return out

    def plan_quick(self, team, style, carry):
        carry = carry or self.pick_carry(team, style)
        if carry is None:
            return None
        active = self.active(team)
        own = sum(active[t][1] / (2 if t == "K/DA" else 1) for t in self.units[carry]["traits"] if t in active)
        return (self.worth(team) / len(team) * 12 + .3 * self.ease(carry)[0] + 2 * min(own, 6)), frozenset(team), style, carry


def ease_label(ease):
    return "Dễ" if ease >= 60 else "Vừa" if ease >= 38 else "Khó"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Kế hoạch đội hình TFT trước trận.")
    parser.add_argument("--trait")
    parser.add_argument("--carry")
    parser.add_argument("--style", choices=STYLES, default="any")
    args = parser.parse_args()
    planner = Planner()
    for p in planner.directions(args.trait, args.carry, args.style):
        print(f"\n{p['main']} {p['carry']} | độ dễ {p['ease']} ({ease_label(p['ease'])}) | sức mạnh {p['worth']}")
        print(f"  tìm {p['carry']} {p['stars']} sao ở cấp {p['level']}: ~{p['gold'][0]} vàng, có người tranh ~{p['gold'][1]}")
        for title, key in (("cấp 4", "early"), ("cấp 6", "middle"), (f"cấp {p['size']}", "team")):
            print(f"  {title}: {', '.join(p[key])}")
        print("  tộc hệ:", ", ".join(f"{t} {n}" for t, _, n, _ in p["active"]))
        for name, items in p["items"]:
            print(f"  đồ {name}: {', '.join(items)}")
        for when, level, text in p["roadmap"]:
            print(f"  {when} (cấp {level}): {text}")
        print(f"  dự phòng: {p['backup']}")


if __name__ == "__main__":
    main()
