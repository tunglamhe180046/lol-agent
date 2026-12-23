"""Đọc lõi của mọi người trên bảng điểm (phím Tab) của ARAM Hỗn Loạn.

API của game cho biết đồ của từng người nhưng không cho biết lõi, nên phải nhìn bảng điểm. App chỉ thấy đúng
những gì người chơi đang mở ra xem, và không đọc bàn phím: bảng hiện trên ảnh thì mới đọc.

Vị trí đo từ bảng điểm thật ở cửa sổ cao 986 điểm ảnh. Mọi số đo tính theo chiều cao cửa sổ, x tính từ giữa.
"""
import numpy as np
import cv2
from rapidfuzz import fuzz

import vision

BASE = 986
# Các đường kẻ dọc của lưới lõi 3x2, đội trái và đội phải.
LINES = {"left": (-615, -589.5, -563.5, -538.5), "right": (535, 561.5, 588.5, 614.5)}
FACES = {"left": -409, "right": 87}      # tâm ảnh tướng
FACE = 50                                 # đường kính ảnh tướng
GRID_TOP, GRID_ROWS = 290, (0, 29)        # đỉnh lưới của hàng đầu, và đỉnh hai hàng ô bên trong
ROW = 68.5                                 # khoảng cách giữa hai người chơi
CELL = 27                                 # một ô kể cả đường kẻ
GRID_LINE = 30                            # đường kẻ phải sáng hơn lòng ô ít nhất chừng này
FILLED = 130                              # ô có điểm sáng hơn mức này là đã có lõi
SURE, SAME = .78, .02                     # độ giống tối thiểu; các lõi kém nhau ít hơn thế thì coi như không phân biệt được
FACE_MATCH, FACE_SURE = .45, .62          # giống tối thiểu để nhận, và mức đủ chắc để cãi thứ tự của game
SKILL_MATCH = .5                          # lõi cường hóa kỹ năng: ô hiện chính hình kỹ năng của tướng
TITLE = (-268, -90, 440, 870)             # khung mô tả ở giữa phía dưới, rộng hẹp cao thấp tùy chữ: nơi dòng tên có thể nằm
NAME_ALONE = 82
NAME_MATCH, NAME_LEAD = 72, 15             # độ giống của tên đọc được trong khung mô tả


def brightness(image):
    return image.max(axis=2)


def merge(old, new):
    """Ghép lần đọc mới vào lần trước: giữ lõi đã xác nhận, và không bỏ lõi chỉ vì lần này đọc sót.

    Ô rỗng [] nghĩa là có lõi nhưng chưa nhận ra được là lõi nào.
    """
    if len(new) < len(old):
        return old
    return [was if was and (not now or set(was) <= set(now)) else now
            for was, now in zip(old + [None] * (len(new) - len(old)), new)]


def settle(slots, sure):
    """Điền các lõi đã xác nhận {số ô: lõi}, rồi loại chúng khỏi ô khác: một người không có hai lõi giống hệt."""
    slots = [[sure[n]] if n in sure else slot for n, slot in enumerate(slots)]
    single = {slot[0] for slot in slots if len(slot) == 1}
    return [slot if len(slot) < 2 else [i for i in slot if i not in single] or slot for slot in slots]


class BoardReader:
    def __init__(self, champions, augments, reader=None, skills=()):
        """champions, augments: của advisor.Advisor. reader: vision.TextReader, để đọc tên khi trỏ chuột.
        skills: các lõi cường hóa kỹ năng [{id, champion, name, icon}]."""
        self.champions, self.reader = champions, reader
        self.names = {i: augment["name"] for i, augment in augments.items()}
        pictures = {}
        for augment in augments.values():
            if augment["icon"]:
                path = vision.ICONS / augment["icon"]
                if path.exists():
                    pictures.setdefault(path.read_bytes(), []).append(augment["id"])
        self.ids = list(pictures.values())   # nhiều lõi dùng chung một hình
        colored = [cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) for data in pictures]
        # Màu lấy từ chính hình, không lấy bậc trong dữ liệu: vài lõi kim cương được vẽ bằng màu bạc.
        self.tones = np.array([self._tone(cv2.resize(p, (24, 24), interpolation=cv2.INTER_AREA)) for p in colored])
        self.pictures = [brightness(p) for p in colored]
        self.skills = {}
        for skill in skills:
            self.names[skill["id"]] = skill["name"]
            self.skills.setdefault(skill["champion"], []).append(skill)
        self.arts = {}
        self.sizes, self.faces, self.cells = {}, {}, []
        self.votes, self.sides = {}, 0.      # (hàng, tướng) -> điểm giống cao nhất trong trận; đội địch bên nào
        self.guess = None                    # tên đọc được ở lần trỏ trước, cho ô chưa nhận ra
        self.seen = {}                       # hình ô đã đọc -> kết quả, để giữ Tab không phải đọc lại

    # ---- Bảng có đang mở không ----

    def rows(self, image):
        """[y đỉnh lưới] của từng người chơi, rỗng nếu bảng điểm không mở."""
        height, width = image.shape[:2]
        scale, middle = height / BASE, width / 2
        found = []
        if middle + 625 * scale >= width:
            return found
        for number in range(5):
            top = GRID_TOP + number * ROW
            if self._grid(image, scale, middle, top):
                found.append(top)
            elif found:
                break
        return found if 2 <= len(found) <= 5 else []

    def _grid(self, image, scale, middle, top):
        """Hai lưới lõi trái và phải có nằm đúng chỗ ở dòng này không."""
        for side in ("left", "right"):
            hits = 0
            for y in GRID_ROWS:
                first, last = round((top + y + 6) * scale), round((top + y + 20) * scale)
                for x in LINES[side]:
                    center = round(middle + x * scale)
                    reach = max(2, round(3 * scale))
                    strip = image[first:last, center - reach - 3:center + reach + 4]
                    if strip.shape[0] < 4 or strip.shape[1] < 7:
                        return False
                    # Đường kẻ thẳng đứng: sáng đều từ trên xuống; hai bên là lòng ô tối.
                    column = np.percentile(brightness(strip), 20, axis=0)
                    hits += column.max() - np.percentile(column, 25) >= GRID_LINE and np.percentile(column, 25) < 60
            if hits < 6:
                return False
        return True

    # ---- Đọc ----

    def read(self, image, allies, enemies):
        """{id tướng địch: [[các lõi có thể] cho từng ô]}; None nếu bảng điểm không mở."""
        rows = self.rows(image)
        if not rows:
            return None
        height, width = image.shape[:2]
        scale, middle = height / BASE, width / 2
        side = self._enemy_side(image, rows, scale, middle, allies, enemies)
        owners = self._owners(image, rows, scale, middle, side, enemies)
        found = {}
        self.cells = []                      # (tướng, số ô, khung) để biết chuột đang trỏ vào đâu
        for top, champion in zip(rows, owners):
            if champion is None:
                continue
            slots = []
            for y in GRID_ROWS:
                for x in LINES[side][:3]:
                    left, upper = round(middle + x * scale), round((top + y) * scale)
                    w = h = round(CELL * scale)
                    cell = image[upper:upper + h, left:left + w]
                    key = champion, (brightness(cell) >> 5).tobytes()
                    if key not in self.seen:
                        if len(self.seen) > 500:
                            self.seen.clear()
                        self.seen[key] = self.identify(cell, scale)
                        if self.seen[key] == []:
                            self.seen[key] = self.skill(cell, scale, champion)
                    names = self.seen[key]
                    if names is not None:    # có lõi, dù chưa nhận ra vẫn giữ chỗ để ô sau không bị lệch
                        self.cells.append((champion, len(slots), (left, upper, left + w, upper + h)))
                        slots.append(list(names))
            found[champion] = slots
        return found

    def _face(self, image, scale, middle, side, top):
        size = round(FACE * scale)
        x, y = round(middle + FACES[side] * scale - size / 2), round((top + 29) * scale - size / 2)
        pad = max(2, round(3 * scale))
        return image[max(0, y - pad):y + size + pad, max(0, x - pad):x + size + pad]

    def _alike(self, place, champion, scale):
        """Ảnh tướng trên bảng giống tướng này tới đâu. Bỏ nửa dưới vì có cấp độ và chấm trạng thái đè lên."""
        best = -1.
        for factor in (1, 1.1, 1.2):
            size = round(FACE * scale * factor)
            key = champion, size
            if key not in self.faces:
                icon = vision.load_image(vision.ICONS / self.champions[champion]["icon"])
                icon = cv2.resize(icon, (size, size), interpolation=cv2.INTER_AREA)
                self.faces[key] = icon[int(size * .16):int(size * .62), int(size * .2):int(size * .8)]
            face = self.faces[key]
            if face.shape[0] <= place.shape[0] and face.shape[1] <= place.shape[1]:
                best = max(best, float(cv2.matchTemplate(place, face, cv2.TM_CCOEFF_NORMED).max()))
        return best

    def _enemy_side(self, image, rows, scale, middle, allies, enemies):
        """Đội địch nằm bên nào: so ảnh tướng hai bên với danh sách tướng đã biết từ game."""
        if {c for _, c in self.votes} != set(enemies):   # trận mới
            self.votes, self.sides = {(top, c): -1. for top in rows for c in enemies}, 0.
        if abs(self.sides) < 5:
            for top in rows:
                for side, sign in (("right", 1), ("left", -1)):
                    place = self._face(image, scale, middle, side, top)
                    self.sides += sign * (max((self._alike(place, c, scale) for c in enemies), default=0)
                                          - max((self._alike(place, c, scale) for c in allies), default=0))
        return "right" if self.sides >= 0 else "left"

    def _owners(self, image, rows, scale, middle, side, enemies):
        """Chủ của từng hàng. Bảng xếp đúng thứ tự game báo; mặt tướng chỉ để kiểm tra, vì tướng đang khuất hiện dấu ?."""
        for top in rows:
            place = self._face(image, scale, middle, side, top)
            for c in enemies:
                self.votes[top, c] = max(self.votes.get((top, c), -1.), self._alike(place, c, scale))
        scores = np.array([[self.votes[top, c] for c in enemies] for top in rows])
        if len(rows) == len(enemies) and all(
                row.max() < FACE_SURE or row.argmax() == number for number, row in enumerate(scores)):
            return list(enemies)
        owners = [None] * len(rows)
        for _ in range(min(scores.shape)):
            row, column = np.unravel_index(scores.argmax(), scores.shape)
            if scores[row, column] < FACE_MATCH:
                break
            owners[row] = enemies[column]
            scores[row], scores[:, column] = -2, -2
        left = [c for c in enemies if c not in owners]
        if len(left) == 1 and owners.count(None) == 1:   # chỉ còn một người thì suy ra được
            owners[owners.index(None)] = left[0]
        return owners

    def skill(self, cell, scale, champion):
        """[lõi cường hóa kỹ năng] nếu ô là hình một kỹ năng của tướng này, không thì []."""
        size, scores = round(21 * scale), []
        for skill in self.skills.get(champion, []):
            key = skill["id"], size
            if key not in self.arts:
                art = cv2.resize(vision.load_image(vision.ICONS / skill["icon"]), (size, size), interpolation=cv2.INTER_AREA)
                self.arts[key] = art
            scores.append((float(cv2.matchTemplate(cell, self.arts[key], cv2.TM_CCOEFF_NORMED).max()), skill["id"]))
        scores.sort(reverse=True)
        clear = scores and scores[0][0] >= SKILL_MATCH and (len(scores) < 2 or scores[0][0] - scores[1][0] >= .08)
        return [scores[0][1]] if clear else []

    def identify(self, cell, scale=1.):
        """Các lõi có hình giống ô này nhất; None nếu ô trống, [] nếu có lõi mà không nhận ra."""
        cell = cell.copy()
        edge = max(1, round(1.5 * scale))         # xóa đường kẻ quanh ô
        cell[:edge] = cell[-edge:] = 0
        cell[:, :edge] = cell[:, -edge:] = 0
        light = brightness(cell)
        if (light > FILLED).sum() < 20 * scale * scale:
            return None
        tone = self._tone(cell)
        best = np.full(len(self.ids), -1.)
        shape = (light.astype(np.float32) / 255) ** .7
        for size in {round(s * scale) for s in (23, 24, 25)}:
            if size > min(shape.shape):
                continue
            for bank in self._bank(size):
                for y in range(shape.shape[0] - size + 1):
                    for x in range(shape.shape[1] - size + 1):
                        part = shape[y:y + size, x:x + size].ravel()
                        part = part - part.mean()
                        best = np.maximum(best, bank @ (part / (np.linalg.norm(part) + 1e-6)))
        best[self.tones != tone] = -1
        self.last = best                          # để chỉnh ngưỡng khi cần
        if best.max() < SURE:
            return []
        order = [i for i in np.argsort(-best) if best[i] >= best.max() - SAME][:4]
        return [name for i in order for name in self.ids[i]]

    @staticmethod
    def _tone(cell):
        pixels = cell.reshape(-1, 3).astype(int)
        light = pixels.max(axis=1)
        blue, green, red = pixels[light >= min(FILLED, light.max())].mean(axis=0)
        return "prismatic" if red - green > 12 and blue - green > 12 else "gold" if red - blue > 15 else "silver"

    def _bank(self, size):
        """Mọi hình lõi ở cỡ này, đã chuẩn hóa. Hai kiểu thu nhỏ vì game vẽ sắc nét hơn phép trung bình."""
        if size not in self.sizes:
            self.sizes[size] = []
            for way in (cv2.INTER_AREA, cv2.INTER_NEAREST):
                rows = np.stack([cv2.resize(p, (size, size), interpolation=way).ravel() for p in self.pictures])
                rows = (rows.astype(np.float32) / 255) ** .7
                rows -= rows.mean(axis=1, keepdims=True)
                self.sizes[size].append(rows / (np.linalg.norm(rows, axis=1, keepdims=True) + 1e-6))
        return self.sizes[size]

    def snapshot(self, image):
        """Ảnh lưới lõi và ảnh tướng của hai đội để chỉnh bộ đọc về sau; bỏ phần giữa vì có tên người chơi."""
        height, width = image.shape[:2]
        scale, middle = height / BASE, width / 2
        parts = []
        for side in ("left", "right"):
            for center, half in ((sum(LINES[side]) / 4, 45), (FACES[side], 32)):
                parts.append(image[round((GRID_TOP - 5) * scale):round((GRID_TOP + 5 * ROW) * scale),
                                   round(middle + (center - half) * scale):round(middle + (center + half) * scale)])
        return np.hstack(parts)

    def pointed(self, image, point, known):
        """(tướng, số ô, lõi) khi chuột trỏ vào một ô và khung mô tả hiện tên của nó; None nếu không."""
        if point is None or self.reader is None:
            return None
        x, y = point
        cell = next((c for c in self.cells if c[2][0] <= x < c[2][2] and c[2][1] <= y < c[2][3]), None)
        slots = known.get(cell[0], []) if cell else []
        if not cell or cell[1] >= len(slots):
            return None
        height, width = image.shape[:2]
        scale, middle = height / BASE, width / 2
        left, top, bottom = round(middle - 340 * scale), round(TITLE[2] * scale), round(TITLE[3] * scale)
        near = image[top:bottom, left:round(middle + 340 * scale)]
        first, last = (middle + x * scale - left for x in TITLE[:2])
        titles = sorted((box for box in self.reader.boxes(near) if first <= box[0] <= last), key=lambda box: -box[3])
        lines = [vision.normalize(line[0]) for line in self.reader.recognize(near, titles[:8])]   # tên là chữ to nhất
        choices = slots[cell[1]]
        scores = sorted(((max((fuzz.ratio(vision.normalize(name), line) for line in lines), default=0), i)
                         for i, name in self.names.items()), reverse=True)
        # Trong các lõi hình đã cho phép thì chấp nhận đọc sai vài chữ, miễn là hơn hẳn các tên còn lại.
        near = [s for s in scores if s[1] in choices]
        if near and near[0][0] >= NAME_MATCH and (len(near) < 2 or near[0][0] - near[1][0] >= NAME_LEAD):
            return cell[0], cell[1], near[0][1]
        # Hình đoán sai hoặc chưa nhận ra: tin tên, nhưng phải rất giống và đọc được hai lần như nhau.
        found, before = (cell[0], cell[1], scores[0][1]), self.guess
        self.guess = found if scores[0][0] >= NAME_ALONE and scores[0][0] - scores[1][0] >= 5 else None
        return found if self.guess and before == found else None
