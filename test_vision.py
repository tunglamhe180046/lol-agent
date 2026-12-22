"""Đo độ chính xác trên ảnh GIẢ LẬP (chưa phải ảnh chụp từ game thật).

    python test_vision.py icons
    python test_vision.py text --screens 20
"""
import argparse
import random
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import vision


def distort(image, rng):
    """Giống ô icon cắt từ màn hình: thu nhỏ, lệch vài pixel, đổi sáng, viền, nhiễu."""
    size = rng.randint(28, 64)
    image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
    shift = np.float32([[1, 0, rng.uniform(-.05, .05) * size], [0, 1, rng.uniform(-.05, .05) * size]])
    image = cv2.warpAffine(image, shift, (size, size), borderMode=cv2.BORDER_REPLICATE)
    image = np.clip(image * rng.uniform(.6, 1.15) + rng.uniform(-10, 15), 0, 255)
    image += np.random.default_rng(rng.randint(0, 9**9)).normal(0, 4, image.shape)
    image = np.clip(image, 0, 255).astype(np.uint8)
    cv2.rectangle(image, (0, 0), (size - 1, size - 1), (60, 150, 190), max(1, size // 24))
    return image


def test_icons():
    rng = random.Random(1)
    for kind in ("champion", "item", "augment", "tft_champion", "tft_item"):
        matcher = vision.IconMatcher(kind)
        right, spent, wrong = 0, 0, []
        for icon in matcher.icons:
            crop = distort(vision.load_image(vision.ICONS / icon), rng)
            start = time.perf_counter()
            best = matcher.match(crop, top=1)[0]["matches"]
            spent += time.perf_counter() - start
            if best == matcher.by_icon[icon]:
                right += 1
            else:
                wrong.append((matcher.by_icon[icon][0]["name"], best[0]["name"]))
        total = len(matcher.icons)
        print(f"{kind:<13} đúng {right}/{total} ({right / total:.1%}), "
              f"{spent / total * 1000:.2f} ms/icon", wrong[:4], flush=True)


def augment_screen(rows, backgrounds, rng):
    """Ba thẻ lõi với tên, mô tả trên nền ảnh rối, 1920x1080."""
    noise = vision.load_image(vision.ICONS / rng.choice(backgrounds))
    noise = cv2.GaussianBlur(cv2.resize(noise, (1920, 1080)), (0, 0), 6)
    picture = Image.fromarray(cv2.cvtColor(noise, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(picture, "RGBA")
    title = ImageFont.truetype("georgiab.ttf", rng.randint(20, 26))
    body = ImageFont.truetype("segoeui.ttf", 16)
    for column, row in enumerate(rows):
        left = 420 + column * 370
        draw.rectangle((left, 250, left + 340, 760), fill=(12, 16, 28, 215))
        icon = Image.open(vision.ICONS / row["icon"]).convert("RGBA").resize((128, 128))
        picture.paste(icon, (left + 106, 280), icon)
        lines, line = [], ""
        for word in row["name_vi"].split():
            if line and title.getlength(f"{line} {word}") > 310:
                lines, line = lines + [line], word
            else:
                line = f"{line} {word}".strip()
        for i, line in enumerate(lines + [line]):
            draw.text((left + 170, 440 + i * 32), line, (240, 230, 210), font=title, anchor="mm")
        for i in range(0, min(len(row["text"]), 200), 40):
            draw.text((left + 16, 530 + i // 2), row["text"][i:i + 40].replace("\n", " "),
                      (170, 175, 185), font=body)
    return cv2.cvtColor(np.asarray(picture), cv2.COLOR_RGB2BGR)


def test_text(screens):
    rng = random.Random(2)
    with vision.open_db() as db:
        rows = db.execute("SELECT * FROM entity WHERE kind = 'augment'").fetchall()
        backgrounds = [r[0] for r in db.execute("SELECT icon FROM entity WHERE kind = 'champion'")]
    rng.shuffle(rows)
    reader = vision.TextReader("aram")
    right = total = extra = 0
    spent, missed = [], []
    for i in range(0, min(screens * 3, len(rows) // 3 * 3), 3):
        expected = rows[i:i + 3]
        image = augment_screen(expected, backgrounds, rng)
        start = time.perf_counter()
        found = [f for f in reader.read(image) if f["kind"] == "augment"]
        spent.append(time.perf_counter() - start)
        ids = {f["id"] for f in found}
        total += 3
        right += sum(r["id"] in ids for r in expected)
        extra += len(ids - {r["id"] for r in expected})
        missed += [r["name_vi"] for r in expected if r["id"] not in ids]
    print(f"lõi: nhận đúng {right}/{total} ({right / total:.1%}), nhận thừa {extra}, "
          f"{np.median(spent):.2f} giây/màn hình 1920x1080", missed[:10])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("what", choices=("icons", "text"))
    parser.add_argument("--screens", type=int, default=20)
    args = parser.parse_args()
    test_icons() if args.what == "icons" else test_text(args.screens)
