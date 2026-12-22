"""Xem lại trận TFT SAU khi chơi: đọc bộ ảnh người dùng đưa vào, đánh giá lối chơi.

    python tft_review.py --mine anh1.png anh2.png --enemy anh3.png

Tướng trên bàn là mô hình 3D nên không nhận ra bằng hình. App đọc chữ ở bảng tộc hệ bên trái
(tên và số đếm), rồi tìm các bộ tướng cho ra đúng những số đó. Tướng có mặt trong mọi bộ là chắc
chắn; còn lại là "có thể", chờ người dùng xác nhận.

Không chạy khi đang có trận TFT: Riot cho xem lại sau trận, không cho theo dõi đối thủ trong trận.
"""
import argparse
import re
import sys
import time
from collections import Counter

import cv2
from rapidfuzz import fuzz, process

import advisor
import tft
import tft_set as S
import vision

PANEL = (0, .15, .23, .82)      # bảng tộc hệ: trái, trên, phải, dưới, theo tỉ lệ ảnh
ROUND = (.36, 0, .50, .05)
LEVEL = (.12, .79, .25, .86)
GOLD = (.44, .80, .50, .86)
FULL_PANEL = 8                  # từ chừng này dòng thì bảng có thể còn dòng bị ẩn
MAX_TEAM, MAX_ANSWERS, SOLVE_SECONDS = 11, 4000, 1.5
# Cấp thường thấy ở đầu các vòng này; thấp hơn 1 là chậm nhịp.
PACE = {"2-1": 4, "2-5": 5, "3-2": 6, "4-1": 7, "4-2": 7, "5-1": 8, "6-1": 8}


def in_tft_match(champions):
    game = advisor.live_game(champions)
    return bool(game and game["mode"] == "TFT")


def cut(image, area):
    h, w = image.shape[:2]
    left, top, right, bottom = area
    return image[int(h * top):int(h * bottom), int(w * left):int(w * right)]


class BoardReader:
    def __init__(self, planner):
        self.planner = planner
        self.reader = vision.TextReader("tft_trait")
        self.english = {}
        for name, shown in planner.traits.items():
            self.english[shown] = name

    def text(self, image):
        big = cv2.resize(image, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        result = self.reader.engine(big, use_det=False, use_cls=False, use_rec=True)
        return result.txts[0].strip() if result.txts else ""

    def trait(self, text):
        """Chỉ có 50 tên và chỉ tìm trong bảng, nên cho phép sai chữ nhiều hơn chỗ khác."""
        key = vision.normalize(text.replace("①", "i").replace("1", "i"))
        if len(key) > 3 and key not in self.reader.names:
            best = process.extract(key, list(self.reader.names), scorer=fuzz.ratio, score_cutoff=74, limit=1)
            key = best[0][0] if best else ""
        rows = self.reader.names.get(key)
        return rows and self.english[rows[0]["name_vi"]]

    def level(self, image):
        for text, *_ in self.reader.recognize(image, self.reader.boxes(image)):
            found = re.search(r"\D(\d{1,2})\s*$", text)
            if found and 1 <= int(found[1]) <= 11:
                return int(found[1])
        return None

    def panel(self, image):
        """({tộc hệ: số đếm hoặc None nếu không đọc được số}, có dòng nào đọc hụt tên không)."""
        scale = max(1, min(2.5, 900 / max(image.shape[:2])))
        image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        lines = self.reader.recognize(image, self.reader.boxes(image))
        out, named = {}, []
        for text, x, y, w, h in lines:
            lead = re.match(r"\s*(\d{1,2})\s+(?=\D)", text)  # số và tên bị đọc liền một dòng
            trait = self.trait(text[lead.end():] if lead else text)
            if not trait:
                continue
            named.append((x, y, h))
            number = int(lead[1]) if lead else None
            for other, ox, oy, ow, oh in lines:
                below = 0 < oy - y < 2.4 * h and ox < x + w and ox + ow > x - h
                beside = abs((oy + oh / 2) - (y + h / 2)) < 1.4 * h and 0 <= x - (ox + ow) + h * .5 < 4 * h
                pair = re.fullmatch(r"\s*(\d{1,2})\s*/\s*(\d{1,2})\s*", other)
                if below and pair:
                    number = int(pair[1])
                elif beside and number is None and re.fullmatch(r"\s*\d{1,2}\s*", other):
                    number = int(other)
            if number is None:  # một chữ số đứng riêng hay bị bỏ sót: đọc thẳng ô bên trái tên
                spot = image[max(0, y - h // 2):y + h + h // 2, max(0, x - int(2.4 * h)):max(1, x - h // 5)]
                found = re.fullmatch(r"\d{1,2}", self.text(spot)) if spot.size else None
                number = int(found[0]) if found else None
            if trait not in out or out[trait] is None:
                out[trait] = number
        # Dưới mỗi tên luôn có hàng mốc ("3 > 5 > 7" hoặc "1 / 3"); có hàng mốc mà không có tên là đọc hụt.
        steps = [(x, y) for text, x, y, w, h in lines if re.fullmatch(r"[\d\s>/›»]*\d\s*[>/›»][\d\s>/›»]*", text)]
        gap = any(not any(0 < sy - y < 2.4 * h and abs(sx - x) < 2 * h for x, y, h in named) for sx, sy in steps)
        return out, gap

    def read(self, image):
        traits, gap = self.panel(cut(image, PANEL))
        whole = not traits  # ảnh đã cắt sẵn, không phải cả màn hình
        if whole:
            traits, gap = self.panel(image)

        def value(area, pattern):
            found = None if whole else re.search(pattern, self.text(cut(image, area)))
            return found and found[1].replace(" ", "")
        gold = value(GOLD, r"^\D*(\d{1,3})\D*$")
        return {"traits": traits, "gap": gap, "round": value(ROUND, r"(\d ?- ?\d)"),
                "level": None if whole else self.level(cut(image, LEVEL)),
                "gold": int(gold) if gold else None}


# ---- Từ số đếm tộc hệ ra tướng ----

def solve(planner, traits, sure=(), size=None, gap=False):
    """(tướng chắc chắn, [tướng có thể, khả năng cao trước], có lời giải khớp không).

    sure: tướng người dùng đã xác nhận. size: số tướng trên bàn nếu biết (cấp của mình).
    gap: bảng có dòng đọc hụt, nên không được loại tướng chỉ vì thiếu tộc hệ của họ.
    """
    need = {t: n for t, n in traits.items() if n is not None}
    vague = {t for t, n in traits.items() if n is None}
    hidden = gap or len(traits) >= FULL_PANEL
    alone = {t: [u["name"] for u in planner.units.values() if t in u["traits"]]
             for t in traits if t not in S.BREAKPOINTS}
    sure = set(sure) | {names[0] for names in alone.values() if len(names) == 1}
    pool = [u for u in planner.units.values()
            if hidden or all(t in traits for t in u["traits"])]
    pool = {u["name"]: u["traits"] for u in pool}
    order = sorted((t for t in need if t in S.BREAKPOINTS and t != "K/DA"),
                   key=lambda t: sum(t in v for v in pool.values()))
    left = Counter({t: need[t] for t in order})
    for name in sure:
        for t in planner.units[name]["traits"]:
            left[t] -= t in order
    # Tướng mà số đếm không nói gì (vd. chỉ có K/DA, hoặc chỉ có tộc hệ bị đọc hụt): có thể có thêm.
    free = [n for n, own in pool.items() if n not in sure and not set(own) & set(order)]
    answers, deadline, complete = [], time.monotonic() + SOLVE_SECONDS, True

    def fits(name):
        return all(t not in order or left[t] > 0 for t in pool[name])

    def step(team, banned):
        nonlocal complete
        if len(answers) >= MAX_ANSWERS or time.monotonic() > deadline:
            complete = False
            return
        trait = next((t for t in order if left[t] > 0), None)
        if trait is None:
            answers.append(frozenset(team))
            return
        if len(team) >= MAX_TEAM:
            return
        tried = set()
        for name in pool:
            if trait in pool[name] and name not in team and name not in banned and fits(name):
                for t in pool[name]:
                    left[t] -= t in order
                step(team | {name}, banned | tried)
                for t in pool[name]:
                    left[t] += t in order
                tried.add(name)

    if order and min(left[t] for t in order) >= 0:
        step(frozenset(sure), frozenset())
    if "K/DA" in need:  # đếm tổng sao: mỗi tướng 1-3 sao (Akali tối đa 4)
        members = {n for n in planner.units if "K/DA" in planner.units[n]["traits"]}
        stars = need["K/DA"]
        kept = [a for a in answers if len(a & members) <= stars <= 4 * len((a | set(free)) & members)]
        answers = kept or answers
    exact = [a for a in answers if size and (len(a) == size or len(a) < size <= len(a) + len(free))]
    answers = exact or answers
    if not answers:  # có Ấn, hoặc đọc sai một số: chỉ giữ phần chắc
        guess = Counter({n: sum(t in traits for t in v) for n, v in pool.items() if n not in sure
                         and all(t in traits or t in vague for t in v)})
        return sorted(sure), [n for n, _ in guess.most_common(10)], False
    share = Counter(n for a in answers for n in a)
    certain = {n for n, c in share.items() if c == len(answers)} if complete else set(sure)
    maybe = [n for n, _ in share.most_common() if n not in certain] + free
    return sorted(certain | sure), maybe[:10], True


# ---- Đánh giá ----

def turn(board):
    return tuple(map(int, board["round"].split("-"))) if board.get("round") else (9, 9)


def main_trait(board):
    """Tộc hệ mạnh nhất đang kích hoạt trên bàn."""
    best = None
    for trait, number in board["traits"].items():
        steps = S.BREAKPOINTS.get(trait)
        if steps and number and number >= steps[0]:
            weight = number / (2 if trait == "K/DA" else 1)
            best = max(best or (0, ""), (weight, trait))
    return best and best[1]


def review(planner, boards):
    """[(loại, câu)] với loại good, warn, bad, info. boards: [{side, traits, units, round, level, gold}]."""
    mine = sorted((b for b in boards if b["side"] == "mine"), key=turn)
    foes = [b for b in boards if b["side"] == "enemy"]
    show, name = lambda n: planner.units[n]["show"], lambda t: planner.traits[t]
    out = []
    if not mine:
        return [("info", "Thêm ít nhất một ảnh bàn của bạn để có đánh giá.")]
    last = mine[-1]
    lead = main_trait(last)
    if lead:
        out.append(("info", f"Lối chơi cuối của bạn: {name(lead)} {last['traits'][lead]}"
                    + (f", ở vòng {last['round']}" if last["round"] else "") + "."))
    else:
        out.append(("bad", "Bàn cuối chưa có tộc hệ nào đạt mốc. Đội rời rạc thì yếu dù tướng đắt."))
    leads = [main_trait(b) for b in mine if main_trait(b)]
    changes = sum(a != b for a, b in zip(leads, leads[1:]))
    if changes >= 2:
        out.append(("warn", f"Bạn đổi hướng chính {changes} lần ({' → '.join(name(t) for t in leads)}). "
                            "Mỗi lần đổi mất vàng và đồ, nên chốt hướng quanh giai đoạn 3."))
    elif len(leads) >= 3 and not changes:
        out.append(("good", f"Bạn giữ một hướng {name(leads[0])} suốt các ảnh, không phí vàng để đổi."))

    for board in mine:
        when = f"Vòng {board['round']}: " if board["round"] else ""
        pace = max((v for k, v in PACE.items() if tuple(map(int, k.split("-"))) <= turn(board)),
                   default=0) if board["round"] else 0
        if board["level"] and pace and board["level"] <= pace - 2:
            out.append(("warn", f"{when}bạn cấp {board['level']}, nhịp thường thấy là cấp {pace}."))
        if board["gold"] and board["gold"] >= 60 and turn(board) >= (4, 2):
            out.append(("warn", f"{when}còn {board['gold']} vàng. Trên 50 vàng không thêm lãi, nên đổi thành sức mạnh."))

    near = []
    for trait, number in last["traits"].items():
        steps = S.BREAKPOINTS.get(trait)
        later = steps and number and trait != "K/DA" and next((s for s in steps if s > number), None)
        if later and later - number == 1 and number >= 2:
            options = sorted((u for u in planner.pool if trait in u["traits"] and u["name"] not in last["units"]
                              and not u["locked"]), key=lambda u: u["cost"])
            if options:
                near.append((later, f"{name(trait)} thiếu 1 để lên mốc {later} (có thể thêm "
                                    + " hoặc ".join(show(u["name"]) for u in options[:2]) + ")"))
    if near:
        near.sort(reverse=True)
        out.append(("warn", "Bàn cuối: " + "; ".join(text for _, text in near[:2]) + "."))
    known = [n for n in last["units"] if n in planner.index]
    if len(known) >= 5:
        tanks = sum(planner.units[n]["tank"] for n in known)
        if tanks < .3 * len(known):
            out.append(("bad", f"Tuyến trước mỏng: {tanks} tướng đỡ đòn trên {len(known)} tướng nhận ra. "
                               "Đánh đau mà vẫn thua thường do chỗ này."))
        elif tanks > .65 * len(known):
            out.append(("warn", f"{tanks} trên {len(known)} tướng là đỡ đòn, thiếu người gây sát thương."))
        else:
            out.append(("good", f"Đỡ đòn và sát thương cân bằng: {tanks} trên {len(known)} tướng là đỡ đòn."))

    if not foes:
        out.append(("info", "Chưa có ảnh đối thủ nên chưa biết bạn có bị tranh tướng không."))
        return out
    rivals = Counter(main_trait(b) for b in foes)
    rivals.pop(None, None)
    if lead and rivals[lead]:
        out.append(("bad", f"{rivals[lead]} đối thủ cũng đi {name(lead)}, nên tướng của hướng này bị chia nhỏ."))
    elif lead:
        out.append(("good", f"Không đối thủ nào trong ảnh đi {name(lead)}, bạn không bị tranh hướng chính."))
    held = Counter(n for b in foes for n in set(b["units"]))
    shared = sorted((n for n in known if held[n]), key=lambda n: (-held[n], -planner.units[n]["cost"]))
    if shared:
        out.append(("warn", "Tướng bị tranh: " + ", ".join(f"{show(n)} ({held[n]} người)" for n in shared[:4]) + "."))
    if rivals:
        out.append(("info", "Đối thủ đi: " + ", ".join(f"{name(t)} ({n})" for t, n in rivals.most_common(6)) + "."))
    free = [p for p in planner.directions() if not rivals[p["main"]] and not held[p["carry"]]]
    if free:
        out.append(("info", "Hướng còn trống trong trận đó: " + ", ".join(
            f"{name(p['main'])} với {show(p['carry'])}" for p in free[:3])
            + ". Gặp sảnh tương tự thì cân nhắc sớm."))
    if len(foes) < 7:
        out.append(("info", f"Mới có {len(foes)} ảnh đối thủ. Đủ 7 người thì phần tranh tướng mới chắc."))
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Xem lại trận TFT từ ảnh chụp, sau khi chơi xong.")
    parser.add_argument("--mine", nargs="*", default=[])
    parser.add_argument("--enemy", nargs="*", default=[])
    args = parser.parse_args()
    if in_tft_match(advisor.Advisor()):
        parser.exit(1, "Đang trong trận TFT. Chạy lại sau khi hết trận.\n")
    planner = tft.Planner()
    reader, boards = BoardReader(planner), []
    for side, paths in (("mine", args.mine), ("enemy", args.enemy)):
        for path in paths:
            board = {"side": side, **reader.read(vision.load_image(path))}
            sure, maybe, _ = solve(planner, board["traits"], size=board["level"] if side == "mine" else None,
                                   gap=board["gap"])
            boards.append({**board, "units": sure})
            print(path, board, "chắc:", sure, "có thể:", maybe)
    for kind, text in review(planner, boards):
        print(f"[{kind}] {text}")


if __name__ == "__main__":
    main()
