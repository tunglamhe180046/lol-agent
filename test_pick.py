"""Kiểm tra phần chọn tướng cho người mới, trên phòng chọn GIẢ LẬP (chưa phải client thật)."""
import random
import re
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import advisor as adv
import basics
import champion_pick as P
import vision

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("HỎNG:", what)


def write(image, lines):
    """Viết chữ có dấu lên ảnh BGR: [(chữ, x, y, cỡ, màu RGB)], x là giữa dòng nếu âm lề."""
    picture = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(picture)
    for text, x, y, size, color, anchor in lines:
        draw.text((x, y), text, font=ImageFont.truetype("segoeuib.ttf", size), fill=color, anchor=anchor)
    return cv2.cvtColor(np.asarray(picture), cv2.COLOR_RGB2BGR)


def lobby(a, ids, seed=0, size=(1280, 720), icon=46, team=(), mine=None, cards=(), title=None, round_icon=62):
    """Cửa sổ client giả: hàng chờ ở trên, cột đội bên trái (ảnh tròn, tên người chơi), thẻ hoặc tên tướng ở giữa."""
    rng = random.Random(seed)
    champions = list(a.champions.values())
    back = vision.load_image(vision.ICONS / rng.choice(champions)["icon"])
    image = cv2.GaussianBlur(cv2.resize(back, (1280, 720)), (0, 0), 7) // 2
    step = icon + rng.randint(6, 14)
    left, top = 640 - step * len(ids) // 2, rng.randint(14, 40)
    for n, i in enumerate(ids):
        tile = cv2.resize(vision.load_image(vision.ICONS / a.champions[i]["icon"]), (icon, icon),
                          interpolation=cv2.INTER_AREA)
        mask = np.zeros((icon, icon), np.uint8)
        cv2.rectangle(mask, (4, 0), (icon - 5, icon - 1), 255, -1)
        cv2.rectangle(mask, (0, 4), (icon - 1, icon - 5), 255, -1)
        place = image[top:top + icon, left + n * step:left + n * step + icon]
        place[mask > 0] = np.clip(tile[mask > 0] * rng.uniform(.75, 1.05), 0, 255)
        cv2.rectangle(place, (0, 0), (icon - 1, icon - 1), (70, 120, 150), 1)
    words = []
    for n, i in enumerate(team):
        tile = cv2.resize(vision.load_image(vision.ICONS / a.champions[i]["icon"]), (round_icon, round_icon),
                          interpolation=cv2.INTER_AREA)
        mask = np.zeros((round_icon, round_icon), np.uint8)
        cv2.circle(mask, (round_icon // 2, round_icon // 2), round_icon // 2 - 1, 255, -1)
        y = 104 + n * 92
        place = image[y:y + round_icon, 34:34 + round_icon]
        place[mask > 0] = tile[mask > 0]
        cv2.circle(image, (34 + round_icon // 2, y + round_icon // 2), round_icon // 2, (90, 140, 170), 2)
        # Tên người chơi cố tình trùng tên tướng: bộ đọc không được nhầm.
        color = (240, 200, 90) if i == mine else (205, 210, 215)
        words.append((("Garen", "Ahri Pro", "Teemo", "Người Lạ", "abc123")[n], 112, y + 30, 17, color, "lm"))
    for n, i in enumerate(cards):
        x = 640 + round((n - (len(cards) - 1) / 2) * 230)
        art = vision.load_image(vision.ICONS / a.champions[i]["icon"])
        image[200:480, x - 95:x + 95] = cv2.resize(art, (190, 280)) // 2
        words.append((a.champions[i]["name"], x, 455, 22, (240, 230, 210), "mm"))
    if title:
        words.append((title, 640, 560, 26, (240, 230, 210), "mm"))
    if words:
        image = write(image, words)
    noise = np.random.default_rng(seed).normal(0, 3, image.shape)
    image = np.clip(image + noise, 0, 255).astype(np.uint8)
    return cv2.resize(image, size, interpolation=cv2.INTER_AREA if size[0] <= 1280 else cv2.INTER_CUBIC)


def test_rating(a, guide):
    check(guide.complete, "kho dữ liệu có độ khó của Riot")
    level = lambda n: guide.cards[a.champion(n)["id"]]["level"]
    for name in ("Garen", "Miss Fortune", "Ashe", "Annie", "Lux", "Malphite", "Amumu", "Leona", "Soraka", "Brand", "Heimerdinger"):
        check(level(name) == "Dễ", f"{name} phải dễ, đang là {level(name)}")
    for name in ("Vayne", "Yasuo", "Zed", "Lee Sin", "Azir", "Draven", "Katarina", "Riven", "Akali"):
        check(level(name) == "Khó", f"{name} phải khó, đang là {level(name)}")
    check("Ít nút bấm" in guide.cards["Vayne"]["bad"][0], "giải thích vì sao Vayne khó")
    for table in (P.AFTER, P.TIPS, P.TRAPS):
        check(set(table) <= set(a.champions), f"id tướng sai: {set(table) - set(a.champions)}")
    for name in ("Warwick", "Nocturne", "Trundle", "Briar", "Master Yi", "Yorick"):  # dễ ở đánh thường, khó hơn ở ARAM
        card = guide.cards[a.champion(name)["id"]]
        check(card["level"] != "Dễ" and card["bad"], f"{name} ở ARAM không được xếp Dễ: {card['ease']}")
    check(guide.cards["Heimerdinger"]["shift"] and not guide.cards["Heimerdinger"]["harder"]
          and guide.cards["Nocturne"]["harder"], "nói rõ khi ARAM khác đánh thường")
    check(not set(P.EASIER) & set(P.HARDER), "một tướng không thể vừa dễ hơn vừa khó hơn")
    for role, cards in guide.by_role(3).items():
        # Sát thủ cần địch đứng lẻ nên ở ARAM gần như con nào cũng khó.
        check(len(cards) == 3 and (role == "assassin" or all(c["level"] != "Khó" for c in cards)), f"{role} phải có 3 tướng không khó")
    for card in guide.cards.values():
        check(card["role"] in P.ROLES, f"vai trò của {card['name']}")
    for name in P.TRAPS:
        check(guide.cards[name]["level"] != "Dễ", f"{name} hay gây khổ cho người mới nên không được xếp Dễ")
    old = {i: {k: v for k, v in c.items() if k != "play"} for i, c in a.champions.items()}
    check(not P.ChampionGuide(old).complete and P.ChampionGuide(old).cards["Garen"]["role"], "kho cũ vẫn chạy được")


def test_suggest(guide):
    best, _ = guide.suggest(["Vayne", "Garen", "Yasuo", "Lux", "Ashe", "Amumu"])
    check(len(best) == 3 and not {"Vayne", "Yasuo"} & {c["id"] for c in best}, "gợi ý ba tướng dễ, bỏ tướng khó")
    best, note = guide.suggest(["Vayne", "Yasuo", "Azir"])
    check(len(best) == 1 and "đổi" in note, "toàn tướng khó thì nói thật và nhắc đổi")
    check(guide.suggest([]) == ([], ""), "phòng trống")
    # Tướng dễ bấm nhưng ít sát thương, không đỡ được đòn.
    names = lambda found: [c["id"] for c in found[0]]
    pool = ["Soraka", "Janna", "Vex", "Zed"]
    check(names(guide.suggest(pool)) == ["Vex", "Soraka", "Janna"], f"tướng dựa vào đội đứng sau: {names(guide.suggest(pool))}")
    check(names(guide.suggest(["Soraka", "Ahri", "Zed"])) == ["Ahri", "Soraka"], "tướng vừa sức tự lo được đứng trước")
    check(names(guide.suggest(["Soraka", "Zed"])) == ["Soraka"], "không có ai khác thì vẫn gợi ý, không đưa tướng khó")
    full = ["Malphite", "Jinx", "Lux", "Darius"]
    check(guide.covered(full) and names(guide.suggest(["Soraka", "Ahri"], full)) == ["Soraka"], "đội đủ người thì tướng hỗ trợ dễ là hợp")
    check(not guide.covered(["Soraka", "Lux", "Jinx"]) and not guide.covered(full[:3]), "đội chưa đủ, hoặc chưa thấy đủ đội")


def test_basics(a, guide):
    check(set(basics.PLAYS) == set(a.champions), "mỗi tướng một cách chơi")
    check(set(basics.HELPERS) <= set(a.champions), "id tướng dựa vào đội")
    for i, (kind, poke, fight, peel, tip) in basics.PLAYS.items():
        check(kind in basics.KINDS, f"{i}: kiểu chơi lạ {kind}")
        check(3 <= len(fight.split()) <= 7 and len(poke.split()) <= 4 and len(peel.split()) <= 3, f"{i}: combo quá ngắn hoặc quá dài")
        for steps in (poke, fight, peel):
            keys = steps.split()
            check(all(re.fullmatch("A|[QWER][1-3]?", s) for s in keys), f"{i}: bước lạ {steps}")
            check(not keys or set(keys) != {"A"}, f"{i}: combo phải có chiêu")
            for n, key in enumerate(keys):  # bấm lần hai thì phải có lần một ở trước
                check(key[1:] in ("", "1") or key[0] + str(int(key[1]) - 1) in keys[:n], f"{i}: {key} chưa có lần trước")
        check((tip is None) == (i in P.TIPS), f"{i}: cần đúng một lời dặn")
        check(guide.cards[i]["tip"], f"{i}: thẻ chưa có lời dặn")
    fight = basics.PLAYS["Garen"][2].split()
    check(basics.learned(fight, "Garen", dict(Q=1, W=0, E=1, R=0)) == [s for s in fight if s not in "WR"], "bỏ chiêu chưa học")
    check(basics.learned(fight, "Garen", None) == fight, "chưa vào trận thì hiện đủ combo")
    check("R" in basics.learned(["Q", "R", "W"], "Nidalee", dict(Q=1, W=1, E=0, R=0)), "đổi dạng thì có sẵn từ đầu")


def test_reading(a):
    rng, reader = random.Random(7), P.LobbyReader(a.champions)
    right = total = extra = 0
    spent = []
    for n in range(28):
        ids = rng.sample(list(a.champions), rng.randint(2, 10))
        size = ((1280, 720), (1600, 900), (1024, 576), (1920, 1080))[n % 4]
        image = lobby(a, ids, n, size, rng.randint(36, 60))
        reader.bench.size = None
        start = time.perf_counter()
        found = [f[0] for f in reader.bench.read(P.cut(image, P.BENCH), image.shape[0] / 720)]
        spent.append(time.perf_counter() - start)
        right, total, extra = right + len(set(found) & set(ids)), total + len(ids), extra + len(set(found) - set(ids))
        check([i for i in ids if i in found] == found, f"{size}: đúng thứ tự, không đọc thừa")
    print(f"phòng chọn: đúng {right}/{total}, thừa {extra}, {np.median(spent):.2f} giây, lâu nhất {max(spent):.2f}")
    check(right >= .93 * total and extra == 0, "đọc hàng tướng chờ")
    for n in range(6):
        seen = reader.read(lobby(a, [], n))
        check(not seen["bench"] and not seen["team"], "không có hàng tướng chờ thì không bịa")


def test_team(guide):
    def lacking(*others):
        return guide.for_team([], others)[1]
    check(lacking("Lux", "Ashe", "Brand", "Soraka")[0] == "người đỡ đòn", "đội mỏng thì thiếu người đỡ đòn")
    check(lacking("Jinx", "Zed", "Yasuo", "Garen")[0] == "sát thương phép", "đội toàn vật lý thì thiếu phép")
    check(lacking("Amumu", "Malphite", "Garen", "Leona")[0] == "người gây sát thương chính", "đội toàn tướng trâu")
    check("người đỡ đòn" not in lacking("Amumu", "Lux", "Jinx", "Darius"), "đội cân bằng")
    best, _ = guide.for_team(["Lux", "Annie", "KSante", "Yasuo"], ["Ziggs", "Ashe", "Brand", "Soraka"])
    check(best[0]["id"] == "KSante" and best[0]["level"] == "Khó", "đội thiếu đỡ đòn thì gợi ý cả tướng khó")
    check(not {"Lux", "Annie"} & {c["id"] for c in best}, "không gợi ý pháp sư khi đội cần đỡ đòn")
    check(guide.for_team(["Lux"], []) == ([], []), "chưa biết đội thì không đoán")


def test_names(a, reader):
    for text, want in (("Lux", "Lux"), ("Ngộ Không", "MonkeyKing"), ("Yasuo Ma Kiếm", "Yasuo"), ("Vi Phạm Nội Quy", None), ("Miss Fortune", "MissFortune"),
                       ("vị trí", None), ("Khóa Tướng", None), ("Tìm Trận", None), ("Đang chọn tướng", None)):
        check(reader.champion_in(text) == want, f"đọc tên '{text}' ra {reader.champion_in(text)}")


def test_lobby(a, text):
    """Cả phòng chọn: đội, thẻ, tướng đang cầm."""
    rng, reader = random.Random(3), P.LobbyReader(a.champions, text)
    test_names(a, reader)
    right = total = 0
    spent = []
    for n in range(8):
        ids = rng.sample(list(a.champions), 11)
        team, bench, mine = ids[:5], ids[5:8], ids[rng.randrange(5)]
        size = ((1280, 720), (1600, 900), (1024, 576), (1920, 1080))[n % 4]
        titled = n % 2 == 0
        image = lobby(a, bench, n, size, team=team, mine=mine, round_icon=rng.randint(48, 72),
                      title=a.champions[mine]["name"] if titled else None)
        reader.reset()
        start = time.perf_counter()
        seen = reader.read(image)
        spent.append(time.perf_counter() - start)
        right, total = right + len(set(seen["team"]) & set(team)), total + 5
        check([i for i in team if i in seen["team"]] == seen["team"], f"{size}: đội đúng thứ tự, không đọc thừa")
        if mine in seen["team"]:
            check(seen["mine"] == mine, f"{size}: tướng đang cầm phải là {mine}, đọc ra {seen['mine']}")
            check(titled or not seen["sure"], "chỉ dựa vào màu chữ thì phải nói là đoán")
        small = reader.layout(image)
        left = [r[0] for r in reader.reader.recognize(small, reader.reader.boxes(small)[:9])]
        check(small.shape[1] == 480 and all(sum(c.isalpha() for c in text) < 3 for text in left),
              "ảnh bố cục không được còn chữ đọc được")
    print(f"cả phòng: đội đúng {right}/{total}, {np.median(spent):.2f} giây, lâu nhất {max(spent):.2f}")
    check(right >= .93 * total, "đọc cột đội mình")
    for cards in (["Garen", "Lux"], ["Vayne", "MonkeyKing", "Annie"]):
        reader.reset()
        seen = reader.read(lobby(a, [], 5, cards=cards))
        check(seen["cards"] == cards and seen["mine"] is None, f"thẻ tướng {cards}, đọc ra {seen}")


def test_flow(a):
    watcher = adv.Watcher(a, api="http://127.0.0.1:9")
    bench, team = ["Garen", "Vayne", "Lux", "Amumu"], ["Jinx", "Zed", "Brand", "Ahri", "Sona"]
    screens = {"now": lobby(a, bench, team=team, mine="Brand")}
    original = vision.grab
    vision.grab = lambda *_, **k: screens["now"]
    watcher._waiting = lambda: ("client", "đang mở")
    try:
        seen = dict(watcher.step()).get("lobby")
        check(seen and seen["bench"] == bench and seen["team"] == team and seen["mine"] == "Brand", f"phòng chọn: {seen}")
        check(watcher.step() == [], "không đổi thì không báo lại")
        team[2], bench[3] = "Amumu", "Brand"
        screens["now"] = lobby(a, bench, team=team, mine="Amumu")
        seen = dict(watcher.step()).get("lobby")
        check(seen and seen["mine"] == "Amumu" and seen["bench"] == bench, f"đổi tướng thì cập nhật: {seen}")
        watcher.reset()
        watcher.expected = "tft"
        check("lobby" not in dict(watcher.step()), "TFT thì không đọc phòng chọn")
    finally:
        vision.grab = original


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    advisor = adv.Advisor()
    adv.lower_priority()
    champion_guide = P.ChampionGuide(advisor.champions, advisor.profile)
    test_rating(advisor, champion_guide)
    test_suggest(champion_guide)
    test_basics(advisor, champion_guide)
    test_team(champion_guide)
    parts = {"hàng": lambda: test_reading(advisor), "phòng": lambda: test_lobby(advisor, vision.TextReader("aram")),
             "luồng": lambda: test_flow(advisor)}
    for name in sys.argv[1:] or parts:  # chạy riêng từng phần: python test_pick.py phòng
        parts[name]()
    print(f"{len(failed)} chỗ hỏng" if failed else "Tất cả đều đạt")
    sys.exit(bool(failed))
