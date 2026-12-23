"""Kiểm tra bộ đọc bảng điểm (Tab) trên bảng GIẢ LẬP, dựng theo số đo từ bảng thật."""
import random
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import advisor as adv
import scoreboard as B
import vision

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("HỎNG:", what)


def board(a, left, right, height=986, width=1905, seed=0, dead=()):
    """left, right: [(id tướng, [id lõi])] từ trên xuống. Vẽ ở cỡ gốc rồi mới thu phóng, giống game."""
    rng = np.random.default_rng(seed)
    champions = list(a.champions.values())
    back = vision.load_image(vision.ICONS / champions[seed % len(champions)]["icon"])
    scale, middle = height / B.BASE, width / 2
    image = cv2.GaussianBlur(cv2.resize(back, (width, height)), (0, 0), 5)
    top0 = B.GRID_TOP
    at = lambda x, y: (round(middle + x * scale), round(y * scale))
    cv2.rectangle(image, at(-640, top0 - 60), at(640, top0 + 5 * B.ROW + 30), (28, 22, 16), -1)
    for side, team in (("left", left), ("right", right)):
        for number, (champion, augments) in enumerate(team):
            top = top0 + number * B.ROW
            size = round(B.FACE * scale)
            face = cv2.resize(vision.load_image(vision.ICONS / a.champions[champion]["icon"]), (size, size),
                              interpolation=cv2.INTER_AREA)
            if champion in dead:  # tướng địch đang khuất: bảng hiện dấu hỏi thay cho mặt
                face[:] = (30, 24, 18)
                cv2.putText(face, "?", (size // 3, 2 * size // 3), cv2.FONT_HERSHEY_SIMPLEX, .8 * scale, (60, 170, 220), 2)
            mask = np.zeros((size, size), np.uint8)
            cv2.circle(mask, (size // 2, size // 2), size // 2 - 1, 255, -1)
            x, y = at(B.FACES[side], top + 29)
            place = image[y - size // 2:y - size // 2 + size, x - size // 2:x - size // 2 + size]
            place[mask > 0] = face[mask > 0]
            cv2.putText(image, "18", at(B.FACES[side] + 12, top + 52), cv2.FONT_HERSHEY_SIMPLEX, .45 * scale, (230, 230, 230), 1)
            for row, dy in enumerate(B.GRID_ROWS):
                for column in range(3):
                    x0, y0 = at(B.LINES[side][column], top + dy)
                    x1, y1 = at(B.LINES[side][column + 1], top + dy + 26)
                    cv2.rectangle(image, (x0, y0), (x1, y1), (14, 10, 6), -1)
                    slot = row * 3 + column
                    if slot < len(augments):
                        s = round(24 * scale)
                        icon = cv2.resize(vision.load_image(vision.ICONS / a.shown[augments[slot]]["icon"]), (s, s),
                                          interpolation=cv2.INTER_AREA)
                        spot = image[y0 + 1:y0 + 1 + s, x0 + 1:x0 + 1 + s]
                        spot[:] = np.maximum(spot, icon[:spot.shape[0], :spot.shape[1]])
                    cv2.rectangle(image, (x0, y0), (x1, y1), (62, 66, 68), max(1, round(scale)))
    return np.clip(image + rng.normal(0, 2, image.shape), 0, 255).astype(np.uint8)


def tooltip(image, name, half=320, tall=150):
    """Khung mô tả của game: ở giữa phía dưới màn hình, rộng và cao tùy lượng chữ."""
    picture, scale = Image.fromarray(image[:, :, ::-1]), image.shape[0] / B.BASE
    draw, middle, low = ImageDraw.Draw(picture), image.shape[1] / 2, 853 * scale
    left, top = middle - half * scale, low - tall * scale
    font = lambda file, size: ImageFont.truetype(file, round(size * scale))
    draw.rectangle((left, top, middle + half * scale, low), fill=(8, 12, 18), outline=(90, 80, 50))
    draw.text((left + 71 * scale, top + 12 * scale), name, font=font("segoeui.ttf", 20), fill=(235, 230, 215))
    draw.text((left + 8 * scale, top + 90 * scale), "Mô tả tác dụng của lõi này trong trận đấu.",
              font=font("segoeui.ttf", 16), fill=(170, 170, 170))
    return np.array(picture)[:, :, ::-1].copy()


def match(a, rng):
    ids, augments = rng.sample(list(a.champions), 10), [i for i, x in a.augments.items() if x["icon"]]
    boosts = lambda c: rng.sample([i for i, x in a.boosts.items() if x["champion"] == c], rng.randint(0, 2))
    return [[(c, boosts(c) + rng.sample(augments, rng.randint(1, 4))) for c in part] for part in (ids[:5], ids[5:])]


def test_reading(a, reader):
    rng = random.Random(11)
    right = total = extra = named = 0
    spent = []
    for n in range(9):
        ours, theirs = match(a, rng)
        width, height = ((1905, 986), (1920, 1080), (2560, 1440))[n % 3]
        flip = n % 4 == 3  # có khi đội địch nằm bên trái
        order = theirs
        hidden = [c for c, _ in rng.sample(theirs, n % 5)]
        image = board(a, *((order, ours) if flip else (ours, order)), height, width, n, dead=hidden)
        start = time.perf_counter()
        found = reader.read(image, [c for c, _ in ours], [c for c, _ in theirs])
        spent.append(time.perf_counter() - start)
        check(found is not None and len(found) == 5, f"{width}x{height}: phải thấy đủ 5 tướng địch: {found and list(found)}")
        for champion, augments in theirs:
            slots = (found or {}).get(champion, [])
            total += len(augments)
            extra += max(0, len(slots) - len(augments))
            if len(slots) == len(augments):
                right += sum(x in s for x, s in zip(augments, slots))
                named += sum(s == [x] for x, s in zip(augments, slots))
    print(f"bảng điểm: đúng {right}/{total} lõi, biết chắc tên {named}, thừa {extra}, {np.median(spent):.2f} giây, "
          f"lâu nhất {max(spent):.2f}")
    check(right >= .93 * total and extra == 0, "đọc lõi trên bảng điểm")
    champions = list(a.champions.values())
    quick = []
    for n in range(40):  # cảnh trong trận, không có bảng
        scene = cv2.resize(vision.load_image(vision.ICONS / champions[n * 4]["icon"]), (1905, 986)) // (1 + n % 4)
        start = time.perf_counter()
        check(reader.rows(scene) == [], "không có bảng điểm thì không được nhận nhầm")
        quick.append(time.perf_counter() - start)
    print(f"kiểm tra có bảng hay không: {1000 * np.median(quick):.1f} ms")


def test_merge():
    check(B.merge([], [["1"], ["2", "3"]]) == [["1"], ["2", "3"]], "lần đầu")
    check(B.merge([["1"], ["2"]], [["1"], ["2", "3"], ["4"]]) == [["1"], ["2"], ["4"]], "giữ lõi đã xác nhận, thêm lõi mới")
    check(B.merge([["1"], ["2"]], [["1"]]) == [["1"], ["2"]], "đọc sót thì giữ kết quả cũ")
    check(B.merge([["1"], []], [[], ["2"]]) == [["1"], ["2"]], "ô chưa nhận ra thì giữ chỗ, không làm lệch ô khác")
    check(B.merge([["1"]], [["9"]]) == [["9"]], "lõi đổi hẳn thì lấy cái mới")


def test_settle():
    check(B.settle([["1", "2"], ["1", "2"], []], {0: "1"}) == [["1"], ["2"], []], "lõi đã biết chắc thì loại khỏi ô khác")


def test_real(a):
    """Ảnh bảng thật đã bỏ tên người chơi; chỉ có trên máy này (data/ không nằm trong git)."""
    path = vision.ICONS.parent / "board_real.png"
    if not path.exists():
        return print("bỏ qua: chưa có ảnh bảng thật")
    reader = B.BoardReader(a.champions, a.augments, vision.TextReader(), a.boosts.values())
    found = reader.read(vision.load_image(path), ["Caitlyn", "Gragas", "Zed", "Swain", "Lux"],
                        ["Kaisa", "Velkoz", "Ekko", "DrMundo", "Sejuani"])
    check(found is not None, "phải nhận ra bảng thật")
    names = {c: [[a.shown[i]["name"] for i in slot] for slot in slots] for c, slots in (found or {}).items()}
    known = {"Kaisa": ("Nhịp Điệu Chí Mạng", "Vũ Khí Siêu Nhiên"), "Velkoz": ("Vũ Khí Định Mệnh", "Xe Chỉ Luồn Kim"),
             "Ekko": (None, "Tiên Răng"), "DrMundo": (None, None), "Sejuani": ("Va Chạm Thiết Giáp", None)}  # đọc từ khung tên
    for champion, right in known.items():
        check(len(names.get(champion, [])) == len(right) and all(n is None or n in slot for n, slot in zip(right, names[champion])),
              f"bảng thật, {champion}: {names.get(champion)}")
    if found:
        spot = reader.pointed(vision.load_image(path), (1512, 306), found)
        check(spot is not None and a.shown[spot[2]]["name"] == "Nhịp Điệu Chí Mạng", f"trỏ chuột trên ảnh thật: {spot}")


def test_advice(a):
    """Biết lõi của địch thì đồ gợi ý phải đổi theo."""
    items = adv.itemization.ItemAdvisor(a)
    heal = [i for i in a.augments if items.effects([i]) == {"heal"}][:2]
    plain = ["Annie", "Lux", "Garen", "Jinx", "Ashe"]
    enemies = lambda known: [{"champion": a.champions[c], "level": 9, "kda": (1, 1, 1), "items": [],
                              "augments": [[i] for i in known]} for c in plain]
    me = {"items": [], "gold": 0, "level": 9, "time": 300}
    before, after = (items.advise(a.champions["Malzahar"], me, enemies(k)) for k in ([], heal))
    check("3165" not in [b["id"] for b in before["buys"]] and "3165" in [b["id"] for b in after["buys"]][:3],
          f"địch có lõi hồi máu thì cần Vết Thương Sâu: {[b['name'] for b in after['buys']]}")


def test_flow(a):
    """Cả vòng: mở Tab giữa trận là đồ được tính lại, đóng Tab thì vẫn nhớ, hết trận thì quên."""
    from test_advisor import FakeGame
    items = adv.itemization.ItemAdvisor(a)
    heal = [i for i in a.augments if items.effects([i]) == {"heal"} and a.augments[i]["icon"]][:2]
    plain = ["Annie", "Lux", "Garen", "Jinx", "Ashe"]
    twin = next(i for i, x in a.augments.items() if x["name"] == "Ngày Tập Chân")  # chung hình với lõi khác
    tab = board(a, [(c, []) for c in ("Malzahar", "Zed", "Ornn", "Teemo", "Sona")],
                [(c, heal + [twin] * (c == "Garen")) for c in plain], seed=3)
    game = np.full_like(tab, 90)
    screens = {"now": game}
    original, cursor = vision.grab, vision.screen.cursor_in
    vision.grab, vision.screen.cursor_in = lambda *_, **k: screens["now"], lambda *_: None
    try:
        with FakeGame("KIWI", "Malzahar", time=300, enemies=[(c, "", (0, 0, 0)) for c in plain]) as url:
            watcher = adv.Watcher(a, api=url)
            first = dict(watcher.step())["advice"]
            screens["now"] = tab
            events = dict(watcher.step())
            check("board" in events and events["board"]["count"] == 11, f"mở Tab thì đọc lõi: {events.get('board')}")
            check("advice" in events and "3165" in [b["id"] for b in events["advice"]["buys"]]
                  and "3165" not in [b["id"] for b in first["buys"]], "mở Tab là tính lại đồ ngay trong lượt đó")
            check(watcher.step() == [], "giữ Tab mà không có gì mới thì không báo lại")
            spot = next(((c, n) for c, s in watcher.known.items() for n, x in enumerate(s) if len(x) > 1), None)
            check(spot is not None, "bài thử cần một lõi còn phân vân")
            if spot:
                pick = watcher.known[spot[0]][spot[1]][-1]
                box = next(c[2] for c in watcher.board_reader.cells if c[:2] == spot)
                vision.screen.cursor_in = lambda *_: (box[0] + 8, box[1] + 8)
                screens["now"] = tooltip(tab, a.augments[pick]["name"])
                events = dict(watcher.step())
                check(watcher.known[spot[0]][spot[1]] == [pick] and events.get("board", {}).get("count") == 11,
                      f"trỏ chuột vào lõi thì biết chắc tên: {a.augments[pick]['name']}")
                vision.screen.cursor_in = lambda *_: None
                screens["now"] = tab
                watcher.step()
                check(watcher.known[spot[0]][spot[1]] == [pick], "bỏ chuột ra vẫn giữ tên đã xác nhận")
            screens["now"] = game
            watcher.step()
            check(len(watcher.known) == 5, "đóng Tab vẫn nhớ")
            unsure = next(((c, n) for c, s in watcher.known.items() for n, x in enumerate(s) if len(x) > 1), None)
            if unsure:
                pick = watcher.known[unsure[0]][unsure[1]][0]
                watcher.confirm(*unsure, pick)
                check("advice" in dict(watcher.step()) and watcher.known[unsure[0]][unsure[1]] == [pick], "người chơi tự chọn lõi")
        watcher.game = None
        watcher.api, watcher._waiting = "http://127.0.0.1:9", lambda: ("no_game", "hết trận")
        watcher.step()
        check(watcher.known == {}, "hết trận thì quên lõi cũ")
    finally:
        vision.grab, vision.screen.cursor_in = original, cursor


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    adv.lower_priority()
    advisor = adv.Advisor()
    test_merge()
    test_settle()
    test_real(advisor)
    test_advice(advisor)
    test_reading(advisor, B.BoardReader(advisor.champions, advisor.augments, skills=advisor.boosts.values()))
    test_flow(advisor)
    print(f"{len(failed)} chỗ hỏng" if failed else "Tất cả đều đạt")
    sys.exit(bool(failed))
