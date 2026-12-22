"""Kiểm tra phần xem lại sau trận, trên bảng tộc hệ GIẢ LẬP (chưa phải ảnh game thật)."""
import random
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import tft
import tft_review as R
import tft_set as S
import vision

failed = []


def check(ok, what):
    if not ok:
        failed.append(what)
        print("HỎNG:", what)


def counts(p, team, stars=2):
    out = {}
    for n in team:
        for t in p.units[n]["traits"]:
            out[t] = out.get(t, 0) + (stars if t == "K/DA" else 1)
    return out


def picture(p, traits, turn="4-2", level=8, gold=34, seed=1, size=(1920, 1080)):
    """Màn hình TFT giả: bảng tộc hệ bên trái, vòng ở trên, cấp và vàng ở dưới."""
    rng = random.Random(seed)
    icon = vision.load_image(vision.ICONS / rng.choice([u["icon"] for u in p.units.values()]))
    back = cv2.GaussianBlur(cv2.resize(icon, (1920, 1080)), (0, 0), 9) // 2
    image = Image.fromarray(cv2.cvtColor(back, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    font = lambda s: ImageFont.truetype("segoeuib.ttf", s)
    rows = sorted(traits.items(), key=lambda x: -x[1])[:9]
    for i, (t, n) in enumerate(rows):
        y, steps = 270 + i * 56, S.BREAKPOINTS.get(t, (1,))
        draw.rectangle((20, y, 230, y + 46), fill=(18, 22, 30))
        draw.ellipse((26, y + 5, 62, y + 41), fill=(150, 110, 50))
        if n >= steps[0]:
            draw.text((82, y + 23), str(n), (255, 255, 255), font=font(22), anchor="mm")
            draw.text((104, y + 3), p.traits[t], (235, 235, 235), font=font(17))
            draw.text((104, y + 25), " > ".join(map(str, steps)), (170, 170, 170), font=font(13))
        else:
            draw.text((104, y + 3), p.traits[t], (170, 170, 170), font=font(17))
            draw.text((104, y + 25), f"{n} / {steps[0]}", (150, 150, 150), font=font(14))
    draw.text((811, 22), turn, (240, 240, 240), font=font(20), anchor="mm")
    draw.text((270, 880), f"Cấp {level}", (240, 240, 240), font=font(22))
    draw.text((895, 896), str(gold), (250, 220, 120), font=font(24), anchor="mm")
    image = image.resize(size)
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def test_reading(p):
    reader = R.BoardReader(p)
    total = right = extra = 0
    plans = p.directions()
    for i, plan in enumerate(plans + p.directions("Rock")[:2] + p.directions("Jazz")[:1]):
        traits = counts(p, plan["team"])
        size = ((1920, 1080), (2560, 1440), (1600, 900))[i % 3]
        start = time.perf_counter()
        got = reader.read(picture(p, traits, "4-2", plan["size"], 34, i, size))
        spent = time.perf_counter() - start
        shown = dict(sorted(traits.items(), key=lambda x: -x[1])[:9])
        total += len(shown)
        right += sum(got["traits"].get(t) == n for t, n in shown.items())
        extra += len(set(got["traits"]) - set(shown))
        check((got["round"], got["level"], got["gold"]) == ("4-2", plan["size"], 34), f"vòng, cấp, vàng {size}: {got}")
        check(not got["gap"] or set(shown) - set(got["traits"]), "không báo sót dòng khi đã đọc đủ")
        check(got["gap"] or not set(shown) - set(got["traits"]), "đọc sót dòng thì phải tự biết")
        wrong = {t: (n, got["traits"].get(t, "không thấy")) for t, n in shown.items() if got["traits"].get(t) != n}
        if wrong:
            print("  đọc lệch", size, wrong)
    print(f"tộc hệ: đúng {right}/{total}, thừa {extra}, {spent:.1f} giây/ảnh")
    check(right >= .9 * total and not extra, "đọc bảng tộc hệ")
    blank = reader.read(np.full((1080, 1920, 3), 90, np.uint8))
    check(not blank["traits"], "ảnh không có bảng thì không bịa")


def test_solving(p):
    rng, certain, names = random.Random(4), 0, 0
    for i in range(40):
        plan = rng.choice(p.directions(rng.choice(list(S.BREAKPOINTS))))
        team = set(plan["team"])
        traits = counts(p, team)
        sure, maybe, fit = R.solve(p, traits, size=len(team))
        check(fit and set(sure) <= team, f"tướng chắc chắn phải đúng: {set(sure) - team}")
        certain, names = certain + len(sure), names + len(team)
        more, _, _ = R.solve(p, traits, sure=list(team)[:4], size=len(team))
        check(set(more) <= team and len(more) >= 4, "xác nhận thêm thì không được sai")
    print(f"suy ra chắc chắn {certain}/{names} tướng từ số đếm, không sai tướng nào" if not failed else "")
    for i in range(60):  # một dòng bị đọc hụt: vẫn không được khẳng định sai
        plan = rng.choice(p.directions())
        traits = counts(p, plan["team"])
        traits.pop(rng.choice(list(traits)))
        sure, _, _ = R.solve(p, traits, size=plan["size"], gap=True)
        check(set(sure) <= set(plan["team"]), f"sót dòng mà vẫn khẳng định sai: {set(sure) - set(plan['team'])}")
    sure, _, fit = R.solve(p, {"Rock": 9, "Jazz": 1})
    check(not fit and not sure, "số vô lý thì nói không khớp")
    check(R.solve(p, {})[:2] == ([], []), "không có tộc hệ thì không đoán tướng")


def test_review(p):
    rock = p.directions("Rock")[0]["team"]
    board = lambda side, team, turn=None, level=None, gold=None: {
        "side": side, "traits": counts(p, team), "units": list(team), "round": turn, "level": level, "gold": gold}
    kinds = lambda result, word: [k for k, t in result if word in t]
    check(R.review(p, [board("enemy", rock)])[0][0] == "info", "thiếu bàn của mình thì nhắc")
    same = R.review(p, [board("mine", rock, "4-5", 5, 80), board("enemy", rock)])
    check(kinds(same, "cũng đi") == ["bad"] and kinds(same, "bị tranh:") == ["warn"], "bị tranh hướng")
    check(kinds(same, "nhịp thường") == ["warn"] and kinds(same, "80 vàng") == ["warn"], "chậm cấp, thừa vàng")
    clear = R.review(p, [board("mine", rock, "4-5", 8, 20), board("enemy", p.directions("Jazz")[0]["team"])])
    check(kinds(clear, "Không đối thủ nào") == ["good"], "không bị tranh")
    thin = R.review(p, [board("mine", ["Ahri", "Jhin", "Xayah", "Mel", "Zeri", "Leona"])])
    check(kinds(thin, "Tuyến trước mỏng") == ["bad"], "tuyến trước mỏng")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    planner = tft.Planner()
    for test in (test_reading, test_solving, test_review):
        test(planner)
    print(f"{len(failed)} chỗ hỏng" if failed else "Tất cả đều đạt")
    sys.exit(bool(failed))
