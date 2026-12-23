"""Chọn tướng cho người mới: chấm độ dễ, xem đội đang thiếu gì, và đọc phòng chọn tướng.

    python champion_pick.py                  tướng dễ nhất theo từng vai trò
    python champion_pick.py Vayne Garen Lux  so sánh các tướng này

Độ dễ (0-100) KHÔNG phải độ mạnh, và chấm riêng cho ARAM: cùng một tướng có thể dễ ở đánh thường mà khó ở
ARAM, hoặc ngược lại. Các tướng đã xem lại từng con nằm trong aram_ease.py. Ít nút bấm chưa chắc là dễ.
"""
import sys
import time

import cv2
import numpy as np
from rapidfuzz import fuzz, process

import basics
import vision
from aram_ease import AFTER, EASIER, HARDER

ROLES = {"marksman": "Xạ thủ", "mage": "Pháp sư", "assassin": "Sát thủ", "fighter": "Đấu sĩ",
         "tank": "Đỡ đòn", "support": "Hỗ trợ"}
EASY, MEDIUM = 62, 42
SUGGESTED = 3
FAIR = 50      # tướng "vừa" từ mức này thì đáng chọn hơn tướng dễ mà phải dựa vào đội

# Thứ đội cần: (mức quan trọng, câu nói khi đội thiếu, câu nói khi tướng này bù được)
NEEDS = {
    "front": (3, "người đỡ đòn", "đỡ đòn cho đội"),
    "carry": (2.5, "người gây sát thương chính", "gây sát thương chính"),
    "melee": (1.5, "đấu sĩ", "thêm người đánh gần"),
    "magic": (2, "sát thương phép", "thêm sát thương phép"),
    "physical": (2, "sát thương vật lý", "thêm sát thương vật lý"),
    "control": (1.5, "khống chế", "thêm khống chế"),
    "marksman": (1, "xạ thủ", "thêm xạ thủ"),
    "heal": (.6, "hồi máu, lá chắn", "hồi máu hoặc che cho đội"),
}
NEEDED = .3     # thiếu từ mức này mới nói ra
FIT = .35       # bù được từ mức này mới gợi ý

# Cách chơi một câu cho người mới.
TIPS = dict(
    MissFortune="Đứng sau đồng đội, chờ địch tụm lại rồi dùng R. Đừng di chuyển khi đang bắn R vì chiêu sẽ ngắt.",
    Ashe="Cứ bắn thường là địch bị chậm. Thấy địch lẻ thì bắn R để làm choáng từ xa.",
    Sivir="Bật W rồi bắn vào chỗ đông người, đạn tự nảy. Bấm E khi thấy chiêu lớn bay tới.",
    Jinx="Địch tụm lại thì đổi sang súng phóng bằng Q. Luôn đứng sau người đỡ đòn vì Jinx không có chiêu chạy.",
    Caitlyn="Tầm bắn rất xa, cứ đứng xa mà bắn. E để lùi lại khi bị áp sát.",
    Tristana="Giữ W để nhảy ra khi nguy hiểm, đừng nhảy vào giữa đám đông.",
    Jhin="Đứng xa, phát bắn thứ tư rất đau. Dùng R khi địch đang bỏ chạy.",
    Annie="Cứ 4 lần dùng chiêu thì chiêu sau gây choáng. Chờ có choáng rồi dùng R vào đám đông.",
    Lux="Trúng Q trói rồi thì thả E và R theo. Đứng xa, trượt Q thì lùi lại.",
    Morgana="Ném Q trói, đặt W dưới chân địch bị trói. E che cho đồng đội sắp bị khống chế.",
    Brand="Thả W và E vào đám đông. Dùng R khi địch đứng gần nhau để chiêu nảy qua lại.",
    Veigar="Đặt lồng E để nhốt địch rồi thả W. Càng dùng chiêu trúng càng mạnh dần.",
    Malzahar="Đặt E lên lính hoặc tướng cho lan ra. R giữ chặt một người, đứng yên khi đang dùng.",
    Ziggs="Ném Q từ rất xa, không cần lại gần. R ném vào chỗ hai đội đang đánh nhau.",
    Zyra="Rải hạt W rồi dùng Q, E lên hạt để mọc cây tự đánh. E còn trói được địch.",
    Swain="Đứng giữa giao tranh bật R để hút máu. Hợp người hay đứng sai chỗ vì khá trâu.",
    Seraphine="Đứng sau dùng Q, bật W khi cả đội mất máu. R xuyên qua cả hàng địch.",
    Velkoz="Đứng thật xa bắn chiêu. R là tia dài, đứng yên khi bắn nên cần có người che.",
    Heimerdinger="Đặt trụ Q thành cụm rồi đánh quanh trụ. Trụ tự bắn thay bạn.",
    Garen="Không tốn năng lượng, đứng yên không bị đánh thì tự hồi máu. Q chạy vào, E xoay, địch ít máu thì R.",
    Darius="Kéo địch bằng E rồi đánh cho chảy máu đủ 5 lần. Địch ít máu thì R kết liễu.",
    Sett="Cứ lao vào chịu đòn, rồi bấm W trả lại sát thương. R ôm tướng trâu ném vào đám đông.",
    Warwick="Đánh và cắn Q đều hồi máu. R lao xa để giữ một người, nhắm cho thẳng.",
    Mordekaiser="Đánh lâu là mạnh. R kéo một địch ra đấu riêng, chọn người gây sát thương chính.",
    MonkeyKing="E lao vào, bật R xoay để hất tung cả nhóm, rồi W để thoát ra.",
    XinZhao="E lao vào mục tiêu, Q đánh ba cái để hất tung. R đẩy những người khác ra.",
    Volibear="Chạy vào bằng Q, đánh liên tục để hồi máu. Khá trâu nên sai một chút vẫn sống.",
    Trundle="Đánh tướng trâu rất tốt. R hút máu, giáp của tướng trâu nhất bên địch.",
    Nasus="Dùng Q kết liễu lính để mạnh dần. W làm chậm nặng một xạ thủ địch.",
    Renekton="Đánh cho đầy nộ rồi dùng W để choáng lâu hơn. R cho thêm máu khi giao tranh.",
    Olaf="Càng ít máu đánh càng nhanh. R giúp không bị khống chế khi lao vào.",
    Diana="Trúng Q rồi mới lao E vào người đó, W cho lá chắn. R kéo mọi địch xung quanh lại, nên chờ đồng đội cùng vào.",
    Vi="Giữ Q để lao vào, R khóa một người. Chọn xạ thủ hoặc pháp sư địch.",
    Malphite="Chờ địch tụm lại rồi R lao vào hất tung cả nhóm. Chỉ cần đúng một chiêu này là đã có ích.",
    Amumu="Ném Q để bay vào, rồi R giữ chân cả nhóm. Đi cùng đồng đội, đừng vào một mình.",
    Leona="E lao vào, Q choáng, W cho cứng cáp. R choáng nhóm địch từ xa.",
    Alistar="W húc rồi Q hất tung. R giảm rất nhiều sát thương khi bị vây.",
    Nautilus="Ném Q kéo mình tới địch, đánh thường để giữ chân. R đuổi theo một mục tiêu nên khó trượt.",
    Maokai="W bám theo địch để giữ chân, Q đẩy ra. R trói cả một hàng dài.",
    Sion="Giữ Q lâu để hất tung khi địch bị kẹt. Chết rồi vẫn đánh thêm được một lúc.",
    DrMundo="Ném Q từ xa để làm chậm, R khi gần nửa máu để hồi lại. Đứng trước chịu đòn cho đội.",
    Zac="Nhặt các cục rơi ra để hồi máu. E nhảy từ xa vào nhóm địch.",
    Blitzcrank="Ném Q kéo một người yếu máu về phía đội mình. R câm lặng cả nhóm.",
    Chogath="Q hất tung, W câm lặng. Địch hay lính ít máu thì R nuốt để trâu vĩnh viễn.",
    Shen="E khiêu khích để địch phải đánh mình. R che cho đồng đội sắp chết.",
    Rammus="Q lăn vào rồi E bắt một xạ thủ đánh mình. Càng bị đánh thường càng phản sát thương.",
    Sona="Cứ bấm Q, W, E đều tay khi đứng gần đồng đội. R choáng cả hàng địch.",
    Soraka="Đứng sau hồi máu bằng W, ném Q trúng địch để tự hồi. R hồi cả đội lúc nguy cấp.",
    Janna="E che cho xạ thủ, Q hất tung người lao vào. R đẩy địch ra và hồi máu.",
    Milio="W và E đặt lên đồng đội là đủ có ích. R gỡ khống chế cho cả nhóm.",
    Lulu="E che đồng đội, W biến địch thành thú nhỏ. R lên người trâu đang đứng giữa địch.",
    Karma="Q ném vào đám đông, E che và tăng tốc đồng đội. R làm chiêu kế tiếp mạnh hơn.",
    Yuumi="Bám lên một đồng đội khỏe rồi hồi máu. Nhớ đổi người khi họ sắp chết.",
    Nocturne="E gây sợ, Q để đuổi theo. R bay tới xạ thủ địch khi giao tranh đã bắt đầu.",
    Naafiri="Ném Q hai lần, lần sau đau hơn vì địch đang chảy máu. Chờ địch mất máu rồi mới R lao vào, W để né chiêu.")

# Tướng trông dễ hoặc rất nổi tiếng nhưng người mới thường khổ.
TRAPS = dict(
    Vayne="Ít nút bấm nhưng khó sống: tầm bắn ngắn, máu giấy, phải áp sát mới gây sát thương. Vị trí sai một bước là "
          "chết, nên cần kinh nghiệm chứ không cần nhớ chiêu.",
    MasterYi="Chỉ cần đánh thường, nhưng dính một khống chế là chết. ARAM thì năm người địch luôn đứng cùng nhau.",
    Tryndamere="R giúp không chết 5 giây, nhưng bấm sớm hay muộn đều phí. Dễ bị thả diều vì phải chạy bộ tới.",
    Yasuo="Phải lướt qua lính liên tục, canh tường gió và nối chiêu với đồng đội.",
    Yone="Phải nhắm Q, R thẳng hàng và tính lúc quay về của E.",
    Ezreal="Gần như mọi sát thương đều phải nhắm trúng. Trượt Q là không có gì.",
    LeeSin="Nhiều chiêu bấm hai lần, muốn có ích phải nối chiêu nhanh.",
    Zed="Phải nhớ vị trí các bóng và canh năng lượng, vào sai là không ra được.",
    Katarina="Phải nhặt dao, đổi vị trí liên tục và chờ đúng lúc địch hết khống chế.",
    Draven="Vừa bắn vừa phải chạy đi nhặt rìu, dễ đứng sai chỗ.",
    Xerath="Đứng rất xa nên an toàn, nhưng mọi chiêu đều phải đoán hướng chạy của địch.",
    Akali="Canh năng lượng, vòng khói và hai lần R cùng lúc.",
    Nunu="Mạnh nhờ lăn cầu tuyết từ xa, đường ARAM hẹp nên khó dùng.",
    Teemo="Nấm và mù chỉ có ích khi đặt đúng chỗ. Máu giấy, bị chạm là chết.",
    Evelynn="Sống nhờ tàng hình rồi đánh lẻ, còn ARAM thì ai cũng đứng chung một đường.",
    Smolder="Yếu lúc đầu, phải dùng Q kết liễu đều đặn mới mạnh về sau.")


def level(ease):
    return "Dễ" if ease >= EASY else "Vừa" if ease >= MEDIUM else "Khó"


class ChampionGuide:
    def __init__(self, champions, profile=None):
        """champions, profile: của advisor.Advisor. Thiếu profile thì ước lượng phép/vật lý từ số của Riot."""
        self.champions, self.profile = champions, profile
        self.complete = all("play" in c for c in champions.values())
        self.cards = {i: self.rate(c) for i, c in champions.items()}

    def rate(self, champion):
        play = champion.get("play") or {}
        style = play.get("style") or {}
        info, name = champion["info"], champion["id"]
        riot = play.get("difficulty") or (1 if info["difficulty"] <= 4 else 2 if info["difficulty"] <= 7 else 3)
        reach, tough = champion["stats"]["attackrange"], style.get("durability") or 1 + (info["defense"] >= 5)
        ranged = reach >= 300
        role = (play.get("roles") or [{"Marksman": "marksman", "Mage": "mage", "Assassin": "assassin", "Tank": "tank",
                                       "Fighter": "fighter", "Support": "support"}[champion["tags"][0]]])[0]
        good, bad = [], []
        # Chiêu khó hay dễ thì ở đâu cũng vậy, nên vẫn lấy mức của Riot làm nền; phần còn lại tính theo ARAM.
        ease = {1: 66, 2: 50, 3: 24}[riot] + 2 * (5 - (info["difficulty"] or 5))
        if riot == 1:
            good.append("chiêu đơn giản")
        elif riot == 3:
            bad.append("chiêu khó dùng, cần tập nhiều")
        if tough >= 3:
            ease += 8
            good.append("trâu, đứng sai chỗ một chút vẫn sống")
        if ranged:
            ease += 6 if reach >= 575 else 3
            if reach >= 575:
                good.append("đánh được từ xa, hợp với đường hẹp của ARAM")
        elif tough == 1:
            ease -= 12
            bad.append("máu giấy mà phải lao vào chỗ có cả năm người địch")
        elif tough == 2:
            ease -= 4
            bad.append("phải lại gần trong khi địch luôn đứng chung")
        if role == "assassin":
            ease -= 4
        if style.get("crowdControl", 0) >= 3 or champion["mechanics"].get("cc", 0) >= 1:
            ease += 4
            good.append("có khống chế, luôn có ích cho đội")
        if champion["mechanics"].get("selfheal", 0) >= 1 and tough >= 2:
            ease += 2
            good.append("tự hồi máu được, ARAM không về nhà hồi máu")
        if champion.get("partype_en") in ("None", ""):
            good.append("không tốn năng lượng")
        ease = round(max(3, min(97, ease)))
        if name in AFTER:
            ease, why = AFTER[name]
            if why:
                (good if name in EASIER else bad).insert(0, why)
        if name in TRAPS:  # đã có lời giải thích riêng thì bỏ các lý do chung chung
            ease = min(ease, EASY - 1)
            bad = [TRAPS[name]]
        if name in basics.HELPERS:
            bad.insert(0, basics.HELPERS[name])
        play = basics.play(name, TIPS)
        rift = {1: "Dễ", 2: "Vừa", 3: "Khó"}[riot]
        order = ("Khó", "Vừa", "Dễ")
        change = order.index(level(ease)) - order.index(rift)
        shift = f"Đánh thường là {rift.lower()}, còn ở ARAM là {level(ease).lower()}" if change else ""
        return {"id": name, "name": champion["name"], "icon": champion["icon"], "role": role, "ease": ease,
                "level": level(ease), "riot": riot, "good": good, "bad": bad, "tip": play and play["tip"], "play": play,
                "helper": name in basics.HELPERS,
                "shift": shift, "harder": change < 0}

    def rank(self, ids):
        """Dễ đứng trước; bằng điểm thì xếp theo tên."""
        return sorted((self.cards[i] for i in dict.fromkeys(ids)), key=lambda c: (-c["ease"], c["name"]))

    def by_role(self, limit=7):
        """Tướng dễ của từng vai trò; tướng phải dựa vào đội đứng sau tướng tự lo được."""
        return {role: sorted(self.rank(i for i, c in self.cards.items() if c["role"] == role),
                             key=lambda c: (c["level"] == "Khó", c["helper"]))[:limit] for role in ROLES}

    def covered(self, others):
        """Đội đã có người đỡ đòn và người gây sát thương chính chưa. Chưa thấy đủ bốn đồng đội thì coi như chưa."""
        return len(set(others)) >= 4 and not {"front", "carry"} & set(self.needs(others))

    def suggest(self, ids, others=()):
        """(vài tướng nên chọn, lời nhận xét). Luôn đưa nhiều lựa chọn, người chơi tự quyết.

        Tướng dễ bấm mà ít sát thương, không đỡ được đòn (basics.HELPERS) chỉ được đưa lên trước khi đội đã đủ người
        đỡ và người đánh; chưa đủ thì tướng vừa sức mà tự lo được đứng trước.
        """
        ranking = self.rank(ids)
        if not ranking:
            return [], ""
        easy = [c for c in ranking if c["level"] == "Dễ"][:SUGGESTED]
        if any(c["helper"] for c in easy) and not self.covered(others):
            alone = [c for c in ranking if not c["helper"] and (c["level"] == "Dễ" or c["ease"] >= FAIR)]
            helpers = [c for c in ranking if c["helper"] and c["level"] == "Dễ"]
            return (alone + helpers)[:SUGGESTED], ("Tướng hỗ trợ dễ bấm nhưng phải dựa vào đồng đội, nên tướng tự đánh "
                                                   "hoặc đỡ đòn được xếp trước.")
        if easy:
            return easy, ("Các tướng dễ nhất đang có. Chọn con nào bạn thấy thích." if len(easy) > 1 else
                          "Chỉ có một tướng dễ trong số này.")
        best = [c for c in ranking if c["level"] == "Vừa"][:SUGGESTED]
        if best:
            return best, "Không có tướng dễ, đây là các tướng vừa sức nhất. Có lượt đổi thì nên đổi."
        return ranking[:1], "Toàn tướng khó. Có lượt đổi thì đổi, không thì đây là con đỡ khó nhất."

    # ---- Đội đang thiếu gì ----

    def gives(self, champion_id):
        """Tướng này mang lại gì cho đội, mỗi thứ 0-1."""
        champion, card = self.champions[champion_id], self.cards[champion_id]
        style = (champion.get("play") or {}).get("style") or {}
        info, role = champion["info"], card["role"]
        tough = style.get("durability") or 1 + (info["defense"] >= 5) + (info["defense"] >= 8)
        control = style.get("crowdControl") or 1 + (champion["mechanics"].get("cc", 0) >= .7)
        damage = (style.get("damage") or 2) / 3
        shape = self.profile(champion) if self.profile else {"ap": info["magic"], "ad": info["attack"]}
        magic = shape["ap"] / max(shape["ap"] + shape["ad"], .01)
        if role == "tank":  # tướng đỡ đòn lên đồ thủ, chiêu gây sát thương theo loại Riot ghi
            magic = info["magic"] / max(info["magic"] + info["attack"], 1)
        return {"front": 1 if role == "tank" or tough >= 3 else .4 if tough == 2 else 0,
                "carry": {"tank": 0, "support": .2, "fighter": .5}.get(role, 1),
                "melee": {"fighter": 1, "tank": .8}.get(role, 0),
                "magic": magic * damage, "physical": (1 - magic) * damage,
                "control": (control - 1) / 2, "marksman": float(role == "marksman"),
                "heal": float(role == "support" and champion["mechanics"].get("ally", 0) >= .7)}

    def needs(self, others):
        """{thứ đội thiếu: mức thiếu 0-1}, xét các đồng đội, KHÔNG tính tướng của người chơi."""
        if not others:
            return {}
        total = {key: sum(self.gives(i)[key] for i in others) for key in NEEDS}
        power = max(total["magic"] + total["physical"], .01)
        share = total["magic"] / power
        lack = {"front": 1 - total["front"], "carry": (1.5 - total["carry"]) / 1.5, "melee": (1.6 - total["melee"]) / 1.6,
                "magic": (.4 - share) / .3, "physical": (share - .6) / .3,
                "control": (1.6 - total["control"]) / 1.6, "marksman": .6 * (total["marksman"] < 1),
                "heal": .5 * (total["heal"] < 1)}
        return {key: round(min(1, value), 2) for key, value in lack.items() if value >= NEEDED}

    def for_team(self, ids, others):
        """(tướng bù phần đội thiếu, các thứ đội thiếu nặng nhất trước). Không xét dễ hay khó."""
        needs = self.needs(others)
        order = sorted(needs, key=lambda key: -NEEDS[key][0] * needs[key])
        whole = sum(NEEDS[key][0] * needs[key] for key in order)
        found = []
        for i in dict.fromkeys(ids):
            gives = self.gives(i)
            fit = sum(NEEDS[key][0] * needs[key] * gives[key] for key in order) / whole if order else 0
            why = [NEEDS[key][2] for key in order if gives[key] >= .5]
            if fit >= FIT and why:
                found.append({**self.cards[i], "fit": round(100 * fit), "why": why})
        found.sort(key=lambda c: (-c["fit"], -c["ease"]))
        return found[:SUGGESTED], [NEEDS[key][1] for key in order]


# ---- Đọc phòng chọn tướng ----

BENCH = (.12, 0, .88, .17)      # hàng tướng chờ ở mép trên cửa sổ client: trái, trên, phải, dưới
TEAM = (0, .08, .25, .88)       # cột đội mình ở mép trái, mỗi người một ảnh tướng tròn
NAMES = (.2, .1, .8, .9)        # giữa màn hình: tên trên thẻ tướng, hoặc tên tướng đang cầm
MATCH, CLEAR = .80, .08         # độ giống tối thiểu, và khoảng cách với tướng giống thứ nhì
CONTRAST = 14                   # nền mờ có thể na ná một icon, nhưng nhạt hơn hẳn
LIKELY = 45                     # dò thô giữ lại chừng này tướng rồi mới so kỹ
MIN_FOUND, MIN_TEAM = 2, 3      # vài icon lẻ có thể chỉ là ảnh đại diện
NAME_SECONDS = 2.5              # đọc chữ tốn hơn so icon nên làm thưa
MIN_PREFIX = 4                  # "Vi", "Zac" quá ngắn để nhận trong tên trang phục


def cut(image, box):
    height, width = image.shape[:2]
    left, top, right, bottom = box
    return image[int(height * top):int(height * bottom), int(width * left):int(width * right)]


class IconLine:
    """Tìm icon tướng xếp thành một hàng ngang hoặc một cột dọc, chưa biết trước cỡ."""

    def __init__(self, ids, images, sizes, side, margin, coarse, column=False, limit=12, least=MIN_FOUND):
        small = lambda image, side: cv2.resize(image, (side, side), interpolation=cv2.INTER_AREA)
        self.ids, self.sizes, self.side, self.coarse = ids, sizes, side, coarse
        self.column, self.limit, self.least = column, limit, least
        # Bỏ viền: client vẽ khung, bo góc, hoặc cắt tròn.
        self.icons = [small(image, side)[margin:-margin, margin:-margin] for image in images]
        self.margin, self.rough_margin = margin, max(1, margin * coarse // side)
        edge = self.rough_margin
        rough = np.stack([small(image, coarse)[edge:-edge, edge:-edge].ravel() for image in images]).astype(np.float32)
        rough -= rough.mean(axis=1, keepdims=True)
        self.rough = (rough / np.linalg.norm(rough, axis=1, keepdims=True)).T
        self.size = None                         # cỡ icon lần trước, thử trước cho nhanh
        self.seen, self.answer = None, []        # ảnh thu nhỏ lần trước: không đổi thì khỏi đọc lại

    def read(self, strip, zoom):
        """[(id, x giữa, y giữa, cạnh)] theo thứ tự trái sang phải hoặc trên xuống dưới."""
        if strip.size == 0 or strip.std() < 4:
            return []
        shape = (24, 56) if self.column else (96, 12)
        glance = cv2.resize(strip, shape, interpolation=cv2.INTER_AREA).astype(np.int16)
        if self.seen is None or np.abs(glance - self.seen).max() > 5:
            self.seen, self.answer = glance, self._read(strip, zoom)
        return self.answer

    def _read(self, strip, zoom):
        if self.size:
            found = self._scan(strip, self.size * zoom, self._guess(strip, self.size * zoom)[1])[1]
            if len(found) >= max(self.least, len(self.answer) - 1):
                return found
        guesses = sorted(((*self._guess(strip, s * zoom), s) for s in self.sizes), key=lambda g: -g[0])[:3]
        likely = np.unique(np.concatenate([g[1] for g in guesses]))
        best = max((self._scan(strip, s * zoom, who) + (s,) for _, who, s in guesses), key=lambda r: r[0])
        if len(best[1]) >= 2:  # chỉnh cho sát cỡ thật, lệch vài phần trăm là sót tướng
            for step in (.07, .035):
                near = [self._scan(strip, best[2] * f * zoom, likely) + (best[2] * f,) for f in (1 - step, 1 + step)]
                best = max([best, *near], key=lambda r: r[0])
        _, found, self.size = best
        if len(found) < self.least:
            self.size, found = None, []
        return found

    def _guess(self, strip, size):
        """Dò thô một cỡ: (giống hàng icon tới đâu, số thứ tự các tướng có khả năng)."""
        scale, inner = self.coarse / size, self.coarse - 2 * self.rough_margin
        small = cv2.resize(strip, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        nobody = np.zeros(0, int)
        if min(small.shape[:2]) < inner:
            return 0, nobody
        windows = np.lib.stride_tricks.sliding_window_view(small, (inner, inner, 3))[:, :, 0]
        shape = windows.shape[:2]
        flat = windows.reshape(shape[0] * shape[1], -1).astype(np.float32)
        flat -= flat.mean(axis=1, keepdims=True)
        length = np.linalg.norm(flat, axis=1)
        keep = length > CONTRAST * flat.shape[1] ** .5
        if not keep.any():
            return 0, nobody
        top = np.zeros(len(flat), np.float32)
        alike = (flat[keep] @ self.rough) / length[keep][:, None]
        top[keep] = alike.max(axis=1)
        peaks = np.sort(top.reshape(shape).max(axis=1 if self.column else 0))[::-1]
        return (float(np.clip(peaks[:20] - .5, 0, None).sum()),
                np.sort(np.argsort(-alike.max(axis=0))[:LIKELY]))

    def _scan(self, strip, size, who):
        """(tổng độ giống, các icon tìm được) với một cỡ icon."""
        scale = self.side / size
        small = cv2.resize(strip, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        inner = self.icons[0].shape[0]
        if min(small.shape[:2]) < inner or len(who) < 2:
            return 0, []
        maps = np.stack([cv2.matchTemplate(small, icon, cv2.TM_CCOEFF_NORMED) for icon in (self.icons[i] for i in who)])
        maps = np.nan_to_num(maps, nan=0, posinf=0, neginf=0)
        top, found = maps.max(axis=0), []
        for _ in range(3 * self.limit):
            y, x = np.unravel_index(top.argmax(), top.shape)
            if top[y, x] < MATCH or len(found) == self.limit:
                break
            near = inner // 2
            scores = maps[:, max(0, y - near):y + near + 1, max(0, x - near):x + near + 1].max(axis=(1, 2))
            first, second = np.argsort(-scores)[:2]
            name = self.ids[who[first]]
            contrast = small[y:y + inner, x:x + inner].std(axis=(0, 1)).mean()
            if scores[first] - scores[second] >= CLEAR and contrast >= CONTRAST and name not in (f[2] for f in found):
                found.append((int(x), int(y), name, float(scores[first])))
            top[max(0, y - inner + 1):y + inner, max(0, x - inner + 1):x + inner] = 0
        across = 0 if self.column else 1
        if found:  # cả hàng (cột) phải thẳng nhau
            line = np.median([f[across] for f in found])
            found = [f for f in found if abs(f[across] - line) <= inner / 2]
        found.sort(key=lambda f: f[1 - across])
        return sum(f[3] for f in found), [(i, (x + inner / 2) / scale, (y + inner / 2) / scale, size)
                                          for x, y, i, _ in found]


class LobbyReader:
    """Đọc phòng chọn từ ảnh cửa sổ client: hàng chờ, cột đội mình, thẻ tướng, tướng đang cầm.

    Không dùng API riêng của client. Chữ đọc được chỉ để so với tên tướng; tên người chơi không giữ lại.
    """

    def __init__(self, champions, reader=None):
        ids = list(champions)
        images = [vision.load_image(vision.ICONS / champions[i]["icon"]) for i in ids]
        self.bench = IconLine(ids, images, [round(26 * 1.09 ** n) for n in range(14)], 20, 3, 10)
        self.team = IconLine(ids, images, [round(36 * 1.09 ** n) for n in range(13)], 24, 4, 12, column=True, limit=5,
                             least=MIN_TEAM)
        self.reader = reader                     # vision.TextReader; không có thì bỏ qua phần đọc chữ
        self.names = {vision.normalize(n): i for i in ids for n in (champions[i]["name"], champions[i]["name_en"])}
        self.long = [n for n in self.names if len(n) >= vision.MIN_FUZZY_LENGTH]
        self.reset()

    def reset(self):
        self.said, self.read_time, self.glance = [], 0, None
        self.mine = None
        self.rows = []                           # dấu hiệu từng dòng của đội, để dò đâu là người chơi
        for line in (self.bench, self.team):
            line.seen, line.answer = None, []

    def read(self, image):
        """{"bench", "team", "cards": [id], "mine": id hoặc None, "sure": chắc chắn hay chỉ đoán}"""
        zoom = image.shape[0] / 720
        bench = [f[0] for f in self.bench.read(cut(image, BENCH), zoom)]
        column = cut(image, TEAM)
        spots = self.team.read(column, zoom)
        team = [f[0] for f in spots]
        self.rows = [self._gold(column, spot) for spot in spots]
        said = self._say(image, bool(bench or team))
        cards = said if 2 <= len(said) <= 3 else []
        sure = True
        if len(said) == 1 and (said[0] in team or not team and bench):
            self.mine = said[0]
        elif self.mine not in team:
            self.mine = None
        mine = self.mine
        if mine is None and len(self.rows) >= 2:  # tên của chính mình được client tô vàng
            order = np.argsort(self.rows)[::-1]
            if self.rows[order[0]] > .01 and self.rows[order[0]] > 3 * self.rows[order[1]]:
                mine, sure = team[order[0]], False
        return {"bench": bench, "team": team, "cards": cards, "mine": mine, "sure": sure and mine is not None}

    @staticmethod
    def _gold(column, spot):
        """Tỉ lệ điểm ảnh vàng ở phần chữ bên phải ảnh tướng."""
        _, x, y, size = spot
        text = column[int(max(0, y - size * .5)):int(y + size * .5), int(x + size * .6):int(x + size * 2.6)]
        if text.size == 0:
            return 0.0
        hue, strength, light = cv2.split(cv2.cvtColor(text, cv2.COLOR_BGR2HSV))
        return round(float(((hue >= 14) & (hue <= 32) & (strength > 70) & (light > 130)).mean()), 4)

    def _say(self, image, in_lobby):
        """Tên tướng viết ở giữa màn hình, từ trái sang phải."""
        middle, now = cut(image, NAMES), time.monotonic()
        if self.reader is None or now - self.read_time < NAME_SECONDS * (1 if in_lobby else 2):
            return self.said
        glance = cv2.resize(middle, (48, 27), interpolation=cv2.INTER_AREA).astype(np.int16)
        if self.glance is not None and np.abs(glance - self.glance).max() <= 5:
            return self.said
        self.glance = glance
        lines = self.reader.recognize(middle, self.reader.boxes(middle)[:40])
        found = {}
        for text, x, y, w, h in lines:
            hit = self.champion_in(text)
            if hit and hit not in found:
                found[hit] = (x + w / 2, y + h / 2, h)
        if len(found) > 1:  # thẻ tướng nằm cạnh nhau; tên nằm rải rác là trang khác của client
            heights = [f[1] for f in found.values()]
            if max(heights) - min(heights) > 2 * max(f[2] for f in found.values()) or len(found) > 3:
                found = {}
        self.said, self.read_time = sorted(found, key=lambda i: found[i][0]), time.monotonic()
        return self.said

    def champion_in(self, text):
        """Id tướng nếu dòng chữ là tên tướng, hoặc tên trang phục có tên tướng ở đầu hay cuối."""
        key = vision.normalize(text)
        if key in self.names:
            return self.names[key]
        if len(key) >= vision.MIN_FUZZY_LENGTH:
            hit = process.extractOne(key, self.long, scorer=fuzz.ratio, score_cutoff=90)
            if hit:
                return self.names[hit[0]]
        words = [vision.normalize(w) for w in text.split()]
        if 2 <= len(words) <= 6:
            for n in (3, 2, 1):
                for part in ("".join(words[:n]), "".join(words[-n:])):
                    if len(part) >= MIN_PREFIX and part in self.names:
                        return self.names[part]
        return None

    def layout(self, image):
        """Ảnh bố cục để chỉnh bộ đọc: thu rất nhỏ và bôi đen mọi dòng chữ nên không đọc được tên ai."""
        image = image.copy()
        if self.reader is None:
            return None
        found = self.reader.engine(image, use_det=True, use_cls=False, use_rec=False).boxes
        for box in found if found is not None else []:
            left, top = np.maximum(box.min(axis=0), 0).astype(int)
            right, bottom = box.max(axis=0).astype(int)
            image[top:bottom, left:right] = 0
        return cv2.resize(image, (480, round(480 * image.shape[0] / image.shape[1])), interpolation=cv2.INTER_AREA)


def main():
    import advisor
    sys.stdout.reconfigure(encoding="utf-8")
    a = advisor.Advisor()
    guide = ChampionGuide(a.champions, a.profile)
    if len(sys.argv) > 1:
        ids = [a.champion(name)["id"] for name in sys.argv[1:]]
        print(guide.suggest(ids)[1])
        groups = {"So sánh": guide.rank(ids)}
    else:
        groups = {ROLES[r]: cards for r, cards in guide.by_role().items()}
    for title, cards in groups.items():
        print(f"\n{title}")
        for c in cards:
            print(f"  {c['ease']:>3} {c['level']:<4} {c['name']}: {'; '.join(c['good'])}"
                  + (f" | {'; '.join(c['bad'])}" if c["bad"] else ""))
            if c["tip"]:
                print(f"           {c['tip']}")


if __name__ == "__main__":
    main()
