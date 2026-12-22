"""Đọc ảnh màn hình và đối chiếu với kho data/game.db. Chạy hoàn toàn trên máy.

    python vision.py read                        đọc màn hình đang dùng, in JSON
    python vision.py read --window "League"      chỉ đọc cửa sổ game
    python vision.py read --image anh.png        đọc một ảnh có sẵn
    python vision.py watch --mode tft            theo dõi liên tục, chỉ in khi có thay đổi
    python vision.py icon o_trang_bi.png --kind item    nhận diện một icon đã cắt sẵn

Hai cách nhận diện:
- Chữ: OCR rồi so gần đúng với tên trong kho. Dùng cho lõi và tên tướng, không cần biết
  trước vị trí trên màn hình.
- Icon: so ảnh nhỏ với mọi icon trong kho. Dùng cho ô chỉ có hình, không có chữ.
"""
import argparse
import json
import sqlite3
import sys
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path

import cv2
import numpy as np
from rapidfuzz import fuzz, process

import screen
from build_db import DB, ICONS

MODES = {"aram": ("augment", "champion"), "tft": ("tft_augment", "tft_champion"), "tft_trait": ("tft_trait",)}
MIN_TEXT_SCORE = 86   # độ giống tối thiểu (0-100) giữa chữ đọc được và tên trong kho
MIN_FUZZY_LENGTH = 6  # tên ngắn hơn phải khớp tuyệt đối, tránh nhận nhầm
MAX_LINE_RATIO = 16   # dòng dài hơn 16 lần chiều cao là câu mô tả, không phải tên
# Bảng chọn lõi, tính theo khung 16:9 ở giữa cửa sổ. Đo trên ảnh game thật 900p, 1080p, 1440p:
# tâm tên lõi ở y 0.399-0.412, tâm hàng nhãn (Sát thương, Tốc độ...) ngay dưới ở 0.421-0.437.
OFFER_BAND = (.10, .365, .90, .435)  # trái, trên, phải, dưới
TITLE_Y = (.385, .418)
MIN_TITLE_HEIGHT = .017
OCR_THREADS = 4       # chừa CPU cho game
ICON_SIZE = 24


@contextmanager
def open_db():
    """Mở kho rồi đóng hẳn khi xong, để build_db.py thay được file lúc app đang chạy."""
    if not DB.exists():
        raise SystemExit("Chưa có kho dữ liệu. Chạy: python build_db.py")
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def normalize(text, readable=None):
    """'Diệt Khổng Lồ' -> 'dietkhonglo'; với bảng chữ của OCR -> 'ditkhngl'.

    Mô hình OCR không có các chữ hai dấu (ệ, ổ, ồ, ư...) và bỏ hẳn chúng khi đọc, nên tên
    trong kho cũng phải bỏ đúng những chữ đó thì mới khớp.
    """
    text = unicodedata.normalize("NFC", text)
    if readable:
        text = "".join(c for c in text if c in readable or c in "đĐ")
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in text if c.isalnum() or c == "+")  # TFT có lõi "X" và "X+"


class TextReader:
    def __init__(self, mode="aram", engine=None):
        self.engine = engine or self._load()
        self._read_names(mode)

    @staticmethod
    def _load():
        from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR
        engine = RapidOCR(params={
            "Global.use_cls": False, "Global.log_level": "error",
            "EngineConfig.onnxruntime.intra_op_num_threads": OCR_THREADS,
            "Det.limit_type": "max", "Det.limit_side_len": 960,
            "Rec.lang_type": LangRec.LATIN, "Rec.ocr_version": OCRVersion.PPOCRV5,
            "Rec.model_type": ModelType.MOBILE})
        # Mô hình chỉ được nạp ở lần đọc đầu tiên; phải nạp rồi mới xem được bảng chữ.
        engine(np.zeros((32, 96, 3), np.uint8), use_det=False, use_cls=False, use_rec=True)
        return engine

    def _read_names(self, mode):
        readable = set(self.engine.text_rec.session.get_character_list())
        kinds = MODES[mode]
        self.names = {}  # tên đã chuẩn hóa -> các mục mang tên đó
        with open_db() as db:
            for row in db.execute(
                    f"SELECT * FROM entity WHERE kind IN ({','.join('?' * len(kinds))})", kinds):
                names = {normalize(n, r) for n in (row["name_vi"], row["name_en"])
                         for r in (None, readable)}
                for name in names - {""}:
                    self.names.setdefault(name, []).append(row)
        self.long_names = [n for n in self.names if len(n) >= MIN_FUZZY_LENGTH]

    def boxes(self, image):
        """Vị trí các dòng chữ [(x, y, rộng, cao)], chưa đọc nội dung nên khá nhẹ."""
        found = self.engine(image, use_det=True, use_cls=False, use_rec=False).boxes
        out = []
        for box in found if found is not None else []:
            x, y = np.maximum(box.min(axis=0), 0).astype(int)
            right, bottom = box.max(axis=0).astype(int)
            if bottom - y >= 8 and right - x <= MAX_LINE_RATIO * (bottom - y):
                out.append((int(x), int(y), int(right - x), int(bottom - y)))
        return out

    def recognize(self, image, boxes):
        """[(chữ, x, y, rộng, cao)] cho từng vị trí."""
        out = []
        for x, y, w, h in boxes:
            result = self.engine(image[y:y + h, x:x + w], use_det=False, use_cls=False, use_rec=True)
            if result.txts and result.txts[0].strip():
                out.append((result.txts[0], x, y, w, h))
        return out

    def lookup(self, text):
        key = normalize(text)
        if key in self.names:
            return key, 100.0
        if len(key) >= MIN_FUZZY_LENGTH:
            hit = process.extractOne(key, self.long_names, scorer=fuzz.ratio,
                                     score_cutoff=MIN_TEXT_SCORE)
            if hit:
                return hit[0], hit[1]
        return None

    def read(self, image):
        """Mọi mục nhận ra được trên cả ảnh, xếp theo loại rồi từ trái sang phải."""
        return self.match(self.recognize(image, self.boxes(image)))

    def read_offer(self, image):
        """Đọc bảng chọn lõi. Trả về (các lõi nhận ra, số thẻ thấy, chữ đọc được, ảnh dải tên).

        Chỉ nhận dạng chữ khi thấy ít nhất ba dòng nằm đúng hàng tên lõi, nên lúc đánh nhau
        bình thường chỉ tốn bước tìm vị trí chữ.
        """
        band, height = offer_band(image), image.shape[0]
        row = []
        for box in self.boxes(band):
            center = (box[1] + box[3] / 2) / height + OFFER_BAND[1]
            if TITLE_Y[0] <= center <= TITLE_Y[1] and box[3] >= height * MIN_TITLE_HEIGHT:
                row.append(box)
        if not 3 <= len(row) <= 8:  # ba hoặc bốn thẻ, một tên có thể bị tách thành hai mảnh
            return [], 0, [], band
        row.sort()
        joined = [row[0]]
        for x, y, w, h in row[1:]:  # nối các mảnh của cùng một tên; hai thẻ cách nhau rất xa
            px, py, pw, ph = joined[-1]
            if x - (px + pw) < height * .04:
                top, bottom = min(y, py), max(y + h, py + ph)
                joined[-1] = (px, top, max(x + w, px + pw) - px, bottom - top)
            else:
                joined.append((x, y, w, h))
        if not 3 <= len(joined) <= 4:
            return [], 0, [], band
        lines = self.recognize(band, joined)
        found = [f for f in self.match(lines) if f["kind"] == "augment"]
        return found, len(joined), [line[0] for line in lines], band

    def match(self, lines):
        candidates = [(text, (x, y, w, h)) for text, x, y, w, h in lines]
        for text, x, y, w, h in lines:  # tên dài bị ngắt thành hai dòng
            for text2, x2, y2, w2, h2 in lines:
                centered = abs((x + w / 2) - (x2 + w2 / 2)) < h or abs(x - x2) < h
                if centered and 0 < y2 - y < 2 * h:
                    left, right = min(x, x2), max(x + w, x2 + w2)
                    candidates.append((f"{text} {text2}", (left, y, right - left, y2 + h2 - y)))
        found = {}
        for text, box in candidates:
            hit = self.lookup(text)
            if not hit:
                continue
            name, score = hit
            for row in self.names[name]:
                key = (row["kind"], row["id"])
                if key not in found or score > found[key]["score"]:
                    found[key] = {
                        "kind": row["kind"], "id": row["id"], "name": row["name_vi"],
                        "name_en": row["name_en"], "rarity": row["rarity"], "text": row["text"],
                        "read_as": text, "score": round(score, 1), "box": box}
        return sorted(found.values(), key=lambda f: (f["kind"], f["box"][0]))


def offer_band(image):
    """Cắt dải chứa tên các lõi. Màn hình siêu rộng: giao diện nằm trong khung 16:9 ở giữa."""
    height, width = image.shape[:2]
    inner = min(width, round(height * 16 / 9))
    start = (width - inner) // 2
    left, top, right, bottom = OFFER_BAND
    return image[int(height * top):int(height * bottom),
                 start + int(inner * left):start + int(inner * right)]


def card_darkness(image):
    """Tỉ lệ điểm ảnh gần đen ở hàng ngay trên tên lõi. Rất nhẹ (dưới 1 ms).

    Nền trong của thẻ lõi gần như đen, còn cảnh đánh nhau thì sáng hơn nhiều.
    """
    band = offer_band(image)
    strip = band[2:max(4, band.shape[0] // 5), ::4]
    return float((strip.max(axis=2) < 48).mean())


class IconMatcher:
    """So một ô icon đã cắt với mọi icon cùng loại, trả về các ứng viên giống nhất."""

    def __init__(self, kind):
        with open_db() as db:
            rows = db.execute("SELECT id, name_vi, icon FROM entity WHERE kind = ? "
                              "AND icon IS NOT NULL", (kind,)).fetchall()
        self.by_icon = {}  # nhiều mục có thể dùng chung một ảnh
        for row in rows:
            self.by_icon.setdefault(row["icon"], []).append(
                {"id": row["id"], "name": row["name_vi"]})
        self.icons = list(self.by_icon)
        self.vectors = np.stack([self.vector(load_image(ICONS / icon)) for icon in self.icons])

    @staticmethod
    def vector(image):
        h, w = image.shape[:2]  # bỏ viền 8%: khung và góc bo khác nhau giữa các màn hình
        image = image[int(h * .08):h - int(h * .08), int(w * .08):w - int(w * .08)]
        small = cv2.resize(image, (ICON_SIZE, ICON_SIZE), interpolation=cv2.INTER_AREA)
        flat = small.astype(np.float32).reshape(-1, 3)
        flat = (flat - flat.mean(axis=0)).ravel()  # bớt ảnh hưởng của độ sáng
        return flat / (np.linalg.norm(flat) + 1e-6)

    def match(self, image, top=3):
        scores = self.vectors @ self.vector(image)
        return [{"score": round(float(scores[i]), 3), "matches": self.by_icon[self.icons[i]]}
                for i in np.argsort(-scores)[:top]]


def load_image(path):
    """Đọc ảnh BGR. cv2.imread không mở được đường dẫn có dấu tiếng Việt."""
    image = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise ValueError(f"Không đọc được ảnh {path}")
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:  # nền trong suốt -> đen
        alpha = image[:, :, 3:].astype(np.float32) / 255
        return (image[:, :, :3] * alpha).astype(np.uint8)
    return image


def grab(monitor=None, window=None):
    image, _ = screen.capture(monitor, window)
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


def watch(reader, monitor, window, interval):
    previous_frame = previous_keys = None
    while True:
        try:
            frame = grab(monitor, window)
        except screen.ScreenError as error:
            print(error, file=sys.stderr)
            time.sleep(3)
            continue
        small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA).astype(np.int16)
        # Màn hình đứng yên thì khỏi chạy OCR, đỡ tranh CPU với game.
        if previous_frame is None or np.abs(small - previous_frame).max() > 12:
            previous_frame = small
            found = reader.read(frame)
            keys = [(f["kind"], f["id"]) for f in found]
            if keys != previous_keys:
                previous_keys = keys
                print(json.dumps({"time": time.strftime("%H:%M:%S"), "found": found},
                                 ensure_ascii=False), flush=True)
        time.sleep(interval)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Đọc màn hình và nhận diện tướng, lõi, trang bị.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("read", "watch"):
        command = commands.add_parser(name)
        command.add_argument("--mode", choices=MODES, default="aram")
        source = command.add_mutually_exclusive_group()
        source.add_argument("--monitor", type=int)
        source.add_argument("--window")
        if name == "read":
            source.add_argument("--image", type=Path)
        else:
            command.add_argument("--interval", type=float, default=1.0, help="giây giữa hai lần xem")
    icon = commands.add_parser("icon")
    icon.add_argument("image", type=Path)
    icon.add_argument("--kind", default="champion")
    args = parser.parse_args()

    if args.command == "icon":
        print(json.dumps(IconMatcher(args.kind).match(load_image(args.image)),
                         ensure_ascii=False, indent=2))
        return
    reader = TextReader(args.mode)
    if args.command == "watch":
        try:
            watch(reader, args.monitor, args.window, args.interval)
        except KeyboardInterrupt:
            pass
        return
    try:
        image = load_image(args.image) if args.image else grab(args.monitor, args.window)
    except screen.ScreenError as error:
        parser.exit(1, f"Lỗi: {error}\n")
    print(json.dumps(reader.read(image), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
