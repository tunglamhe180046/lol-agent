"""Sổ tay lõi TFT: lời nhắc cố định cho từng lõi, để người chơi khai thác hết lõi mình đã chọn.

Lời nhắc suy ra từ mô tả chính thức của lõi và không đổi theo trận đang chơi: cùng một lõi thì ai
mở, lúc nào mở cũng thấy như nhau. Người chơi tự ghi lõi vào sổ, app không đọc màn hình TFT.
"""
import json
import re
from collections import Counter

import tft_set as S
import vision

LIMIT = 4       # một trận thường có 3 lõi, đôi khi thêm 1
# (mẫu trong mô tả, lời nhắc). Xếp theo mức dễ quên: thứ hay bị bỏ lỡ đứng trước.
RULES = [
    (r"mạnh nhất của bạn", "Lõi này xoay quanh một tướng. Dồn trang bị và bản sao cho tướng đó, đừng bán."),
    (r"Nâng Cấp tiếp theo|[Nn]âng cấp tiếp theo", "Lõi sau sẽ đổi bậc. Tính trước điều này khi chọn lõi tiếp theo."),
    (r"Nhiệm Vụ Kim Cương", "Lõi này là nhiệm vụ dài. Đọc điều kiện ngay và dồn đội theo nó, làm nửa chừng thì gần như mất trắng."),
    (r"không còn lợi tức", "Không còn tiền lãi, nên đừng giữ 50 vàng. Có vàng là dùng để lên cấp hoặc đổi cửa hàng."),
    (r"[Ll]ợi tức tối đa|vàng lợi tức|lượng lợi tức|vượt hơn 50", "Lời nhiều nhất khi giữ nhiều vàng. Tránh tiêu hết tiền sớm."),
    (r"không thể nâng tướng lên 3 sao", "Không còn lên 3 sao được. Bỏ lối gom tướng rẻ, đi hướng lên cấp cao."),
    (r"nâng (?:một|1) tướng lên 3 sao|Các tướng 3 vàng của bạn", "Hợp lối gom tướng rẻ lên 3 sao. Giữ bản sao từ sớm."),
    (r"nếu bạn không mua tướng", "Vòng nào không cần tướng thì đừng mua, để giữ lượt đổi miễn phí."),
    (r"không có tướng trong hàng chờ", "Dọn trống hàng chờ trước khi giao tranh kết thúc."),
    (r"hàng chờ của bạn đầy", "Lấp đầy hàng chờ trước khi giao tranh kết thúc, kể cả bằng tướng 1 vàng."),
    (r"ngoài cùng bên phải hàng", "Kiểm tra mấy ô bên phải hàng chờ trước mỗi vòng, đừng để tướng cần giữ ở đó."),
    (r"trang bị trên hàng chờ", "Đồ lẻ trên hàng chờ đổi mỗi vòng. Thấy đúng món cần thì ghép ngay."),
    (r"[Tt]ướng không mang trang bị|[Cc]ác tướng không mang trang bị", "Dồn đồ vào 2-3 tướng, để các tướng còn lại không mang gì."),
    (r"[Tt]ướng có sở hữu trang bị", "Rải đồ cho nhiều tướng, mỗi tướng một món là đã được cộng."),
    (r"thua giao tranh", "Có lợi khi thua. Tính trước số máu, dừng trước khi quá thấp."),
    (r"[Kk]hi (?:bạn )?thắng giao tranh|[Ss]au khi thắng|bạn thắng giao tranh|chuỗi thắng", "Có lợi khi thắng. Dồn sức mạnh sớm: ghép đồ và lên cấp ngay."),
    (r"Máu người chơi đã mất|mất 20 Máu|gấp đôi sát thương lên Linh Thú|xuống dưới 35 Máu", "Lõi này đánh đổi bằng máu của bạn. Theo dõi máu, giữ đội đủ mạnh để không thua đậm."),
    (r"triển khai đúng 2 bản sao", "Giữ hai bản giống nhau trên sân, đừng vội ghép thành tướng sao cao hơn."),
    (r"tách biệt theo cặp", "Xếp từng cặp hai tướng đứng cạnh nhau, tách khỏi các cặp khác. Xếp lại mỗi khi thêm tướng."),
    (r"liền kề", "Xếp các tướng đứng sát nhau để được cộng nhiều nhất."),
    (r"[Đđ]úng 2 đồng minh ở hàng", "Đặt đúng hai tướng ở hàng đầu, thừa hay thiếu đều mất hiệu ứng."),
    (r"với mỗi đồng minh bắt đầu giao tranh ở hàng|đồng minh bắt đầu giao tranh ở 2 hàng đầu", "Càng nhiều tướng đứng hàng trước càng lời. Đếm lại trước mỗi trận."),
    (r"chính giữa hàng trên", "Đặt đúng một tướng khỏe ở ô chính giữa hàng đầu, kiểm tra sau mỗi lần xếp lại."),
    (r"bắt đầu giao tranh ở hàng sau|ở 2 hàng sau", "Đặt các tướng gây sát thương ở hàng sau thì mới được cộng."),
    (r"cùng hàng", "Xếp chủ lực cùng hàng với tướng mang món đồ này."),
    (r"góc dưới bên phải|ô Quản Lý", "Đặt chủ lực vào ô đặc biệt này mỗi vòng."),
    (r"2 Ban Nhạc đang kích hoạt", "Cần hai ban nhạc cùng kích hoạt. Hai ban ở mốc nhỏ thường dễ hơn một ban ở mốc lớn."),
    (r"mỗi Ấn", "Gắn Ấn lên người càng nhiều càng tốt, kể cả khi chưa lên thêm mốc tộc hệ."),
    (r"\d Ấn |Ấn ngẫu nhiên", "Chỉ xoay đội theo Ấn khi nó giúp lên thêm một mốc. Nếu không, gắn cho tướng còn trống ô đồ, đừng đổi cả đội vì một Ấn."),
    (r"[Kk]hi (?:bạn )?đạt [Cc]ấp|Ở Cấp \d|mỗi lần (?:bạn )?(?:lên|thăng) cấp|Mỗi lần thăng cấp", "Phần thưởng gắn với cấp. Tính tiền để tới mốc cấp sớm hơn thường lệ."),
    (r"khi bạn mua XP|\d+ XP", "Lên cấp nhanh hơn bình thường, hợp hướng cấp 8 hoặc 9."),
    (r"lượt đổi|lượt làm mới", "Dùng lượt đổi miễn phí ở cấp có tỉ lệ ra tướng bạn cần cao nhất, và dùng trước khi tiêu vàng."),
    (r"Sao Chép", "Để dành máy sao chép cho chủ lực, đừng dùng cho tướng sẽ bán."),
    (r"[Ss]au (?:khi các tướng của bạn|\d+ giao tranh|mỗi \d+ giao tranh|\d+ vòng)", "Phần thưởng đến muộn. Chừa sẵn chỗ và ô trang bị cho nó."),
    (r"[Kk]hi bắt đầu (?:mỗi|2) (?:[Gg]iai [Đđ]oạn|vòng)", "Nhận thưởng lặp lại. Đầu mỗi giai đoạn nhớ dùng, đừng để dồn lại."),
    (r"[Ss]au \d+ giây giao tranh|[Mm]ỗi \d+ giây|[Cc]ứ mỗi", "Mạnh dần khi trận kéo dài. Thêm tướng đỡ đòn và đồ chống chịu cho tuyến trước."),
    (r"khi đạt|vĩnh viễn", "Cộng dồn theo thời gian. Gắn cho tướng bạn giữ tới cuối trận và dùng từ sớm."),
    (r"Cung Gỗ|Kiếm B\.F|Nước Mắt|Gậy Quá Khổ|Đai Khổng Lồ|Giáp Lưới|Găng Đấu Tập|Áo Choàng|thành phần", "Ghép đồ lẻ thành món dùng được ngay, đừng chờ món hoàn hảo quá lâu."),
    (r"Tạo Tác|[Tt]rang [Bb]ị", "Chừa ô trang bị trên chủ lực hoặc tướng đỡ đòn chính."),
    (r"tướng (?:\d vàng|ngẫu nhiên)|tướng \d vàng", "Giữ tướng được cho nếu hợp đội. Không hợp thì bán lấy vàng, đừng xoay cả đội theo nó."),
    (r"\d+ [Vv]àng", "Dùng số vàng này để lên cấp sớm một vòng hoặc tìm chủ lực."),
    (r"[Đđ]ội của bạn|đồng minh", "Cả đội đều được cộng, không phải thay đổi đội hình."),
]


class Handbook:
    def __init__(self, planner):
        self.planner = planner
        with vision.open_db() as db:
            rows = db.execute("SELECT * FROM entity WHERE kind = 'tft_augment'").fetchall()
        shared = Counter(r["name_vi"] for r in rows)
        self.augments = {}
        for r in rows:
            name = r["name_vi"]
            if shared[name] > 1:  # trùng tên: thêm phần đầu mô tả để phân biệt
                name = f"{name} ({' '.join((r['text'] or '').split()[:6])}…)"
            self.augments[name] = {"name": name, "english": r["name_en"], "icon": r["icon"],
                                   "text": " ".join((r["text"] or "").split())}
        for augment in self.augments.values():
            augment.update(self.notes(augment))

    def notes(self, augment):
        text = f"{augment['name']}. {augment['text']}"
        traits = [t for t in S.BREAKPOINTS if re.search(
            rf"(?<!\w){re.escape(self.planner.traits[t])}(?!\w)", text)]
        units = [u["name"] for u in self.planner.units.values() if re.search(
            rf"(?<!\w){re.escape(u['show'].split(' (')[0])}(?!\w)", augment["text"])]
        tips = []
        for pattern, tip in RULES:
            if re.search(pattern, augment["text"]) and len(tips) < 3:
                tips.append(tip)
        if not tips:
            tips = ["Đọc kỹ điều kiện trong mô tả và kiểm tra lại ở đầu mỗi giai đoạn."]
        if traits:
            fit = "Chỉ đáng khi đội có " + " hoặc ".join(self.planner.traits[t] for t in traits[:2])
        elif units:
            fit = "Xoay quanh " + ", ".join(self.planner.units[n]["show"] for n in units[:3])
        else:
            fit = "Đội nào cũng dùng được, không cần đổi tộc hệ"
        return {"traits": traits, "units": units, "tips": tips, "fit": fit, "bound": bool(traits or units)}

    def members(self, trait):
        """Đường đi của một tộc hệ: các mốc và tướng từ rẻ tới đắt."""
        units = sorted((u for u in self.planner.pool if trait in u["traits"]),
                       key=lambda u: (u["cost"], u["name"]))
        return S.BREAKPOINTS[trait], units

    def find(self, typed, limit=8):
        """Tìm theo tên Việt hoặc Anh; tên bắt đầu bằng chữ đã gõ đứng trước."""
        typed = vision.normalize(typed)
        if not typed:
            return []
        hits = [(min(n.find(typed) if typed in n else 99 for n in
                     (vision.normalize(a["name"]), vision.normalize(a["english"]))), len(a["name"]), a["name"])
                for a in self.augments.values()]
        return [name for place, _, name in sorted(hits) if place < 99][:limit]
