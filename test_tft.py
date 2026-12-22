"""Kiểm tra bộ lập kế hoạch và sổ lõi TFT. Chạy: python test_tft.py"""
import math
import random
import sys

import tft
import tft_augments
import tft_set as S

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("HỎNG:", what)


def test_data(p):
    check(not p.missing, f"tộc hệ chép tay lệch với tướng của Riot: {p.missing}")
    check(len(p.units) == 94, "đủ 94 tướng")
    for level, odds in S.ODDS.items():
        check(sum(odds) == 100, f"tỉ lệ cấp {level} cộng lại phải đủ 100")
    locked = {n for n, u in p.units.items() if u["locked"] and u["cost"] <= 5}
    check(locked == set(S.UNLOCKS), f"điều kiện mở khóa: {locked ^ set(S.UNLOCKS)}")
    for trait, steps in S.BREAKPOINTS.items():
        number = sum(trait in u["traits"] for u in p.units.values())
        check(trait == "K/DA" or trait == "Collab" or number >= steps[0], f"{trait} có {number} tướng, mốc {steps}")
    check(all(i in p.items for items in tft.ITEMS.values() for i in items), "mọi món đồ gợi ý đều ghép được")


def simulate(p, name, copies, level, taken, games=1500):
    """Đổi cửa hàng thật bằng số ngẫu nhiên, để đối chiếu với công thức."""
    rng, cost = random.Random(3), p.units[name]["cost"]
    others = (p.open[cost] - (not p.units[name]["locked"])) * S.COPIES[cost]
    total = 0
    for _ in range(games):
        left, got = S.COPIES[cost] - taken, 0
        while got < copies:
            total += 2
            for _ in range(5):
                if got < copies and rng.random() < S.ODDS[level][cost - 1] / 100 * left / (left + others):
                    left, got = left - 1, got + 1
    return total / games


def test_odds(p):
    for name, copies, level, taken in (("Ahri", 3, 8, 0), ("Ahri", 3, 8, 3), ("Annie", 6, 6, 0), ("Zeri", 3, 9, 0)):
        formula, real = p.gold_to_find(name, copies, level, taken), simulate(p, name, copies, level, taken)
        check(math.isclose(formula, real, rel_tol=.08), f"{name}: công thức {formula}, mô phỏng {real:.1f}")
    check(p.gold_to_find("Ahri", 3, 8, 8) is None, "hết bản trong bể thì không tìm được")
    check(p.gold_to_find("Zeri", 1, 5) is None, "cấp 5 không ra tướng 5 vàng")


def valid(p, plan, label):
    for key, size in (("early", 4), ("middle", 6), ("team", plan["size"])):
        check(len(set(plan[key])) == size, f"{label}: {key} phải có {size} tướng khác nhau")
        check(sum(n.startswith("Akali") for n in plan[key]) <= 1, f"{label}: chỉ một Akali")
    check(plan["carry"] in plan["team"] and not p.units[plan["carry"]]["tank"], f"{label}: chủ lực trong đội")
    check(plan["size"] * .3 <= sum(p.units[n]["tank"] for n in plan["team"]) <= plan["size"] * .7,
          f"{label}: cân bằng đỡ đòn")
    check(not any(p.units[n]["locked"] for n in plan["early"]), f"{label}: đầu trận không dùng tướng khóa")
    check([r[0] for r in plan["roadmap"]] == ["2-1", "3-1", "4-1", "5-1"], f"{label}: đủ mốc")
    check(all(1 <= len(v) <= 4 for v in plan["carousel"].values()), f"{label}: đồ đi chợ")


def test_plans(p):
    plans = p.directions()
    check(len(plans) == 5 and len({x["carry"] for x in plans}) == 5, "năm hướng, năm chủ lực khác nhau")
    check(len({x["cost"] for x in plans}) >= 2, "có cả hướng rẻ và hướng đắt")
    check([x["ease"] for x in plans] == sorted((x["ease"] for x in plans), reverse=True), "hướng dễ đứng trước")
    check(plans == tft.Planner().directions(), "kế hoạch cố định, chạy lại vẫn vậy")
    for x in plans:
        valid(p, x, x["carry"])
        check(x["backup"] and x["backup"] != x["carry"], f"{x['carry']}: có hướng dự phòng")
    for trait in S.BREAKPOINTS:
        found = p.directions(trait)
        check(found, f"{trait}: phải có hướng đi")
        for x in found:
            valid(p, x, f"{trait}/{x['carry']}")
            check(any(t == trait for t, *_ in x["active"]), f"{trait}: tộc hệ phải kích hoạt")
    for unit in p.pool:
        if not unit["tank"] and unit["name"] not in tft.SUPPORTS:
            found = p.directions(carry=unit["name"])
            check(found and all(x["carry"] == unit["name"] for x in found), f"chủ lực {unit['name']}")
            for x in found:
                valid(p, x, f"chủ lực {unit['name']}")
    for style, costs in (("reroll", {1, 2, 3}), ("four", {4}), ("five", {5})):
        found = p.directions(style=style)
        check(found and {x["cost"] for x in found} <= costs, f"lối chơi {style}")


def test_book(p):
    book = tft_augments.Handbook(p)
    check(len(book.augments) > 330, "đủ lõi")
    for a in book.augments.values():
        check(1 <= len(a["tips"]) <= 3 and len(set(a["tips"])) == len(a["tips"]), f"lời nhắc của {a['name']}")
        check(a["text"] and "<" not in a["text"], f"mô tả của {a['name']}")
    first = lambda q: book.augments[book.find(q)[0]]
    check(first("Rock Crown")["traits"] == ["Rock"] and first("Rock Crown")["bound"], "Vương Miện Rock gắn với Rock")
    check(not first("Hold the Line")["bound"], "Giữ Vững Hàng Ngũ dùng cho mọi đội")
    check(first("vuong mien rock")["english"] == "Rock Crown", "tìm không dấu")
    check("50 vàng" in first("Sống Vội")["tips"][0], "Sống Vội nhắc bỏ tiền lãi")
    check(book.find("khong co loi nay") == [] and book.find("") == [], "tên lạ thì không ra gì")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    planner = tft.Planner()
    for test in (test_data, test_odds, test_plans, test_book):
        test(planner)
    print(f"{len(failed)} chỗ hỏng" if failed else "Tất cả đều đạt")
    sys.exit(bool(failed))
