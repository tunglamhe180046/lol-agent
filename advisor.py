"""Chấm độ hợp của lõi ARAM với tướng, kèm lý do. Chạy trên máy, không gọi AI.

    python advisor.py champion Yasuo                        trang bị và lõi hợp nhất từng bậc
    python advisor.py rank Yasuo "Chí Mạng Đấy" "Siêu Trí Tuệ" "Đệ Quy"
    python advisor.py watch --window "League"               đọc màn hình, tự xếp hạng khi lõi hiện ra
    python advisor.py watch --champion Yasuo                như trên, tự khai tướng

Điểm 0-100 là ĐỘ HỢP với kiểu chơi của tướng, không phải tỉ lệ thắng hay độ mạnh.
"""
import argparse
import ctypes
import json
import re
import ssl
import sys
import time
import urllib.request

from rapidfuzz import process

import champion_pick
import itemization
import scoreboard
import vision
from augment_rules import RULES

LIVE_API = "https://127.0.0.1:2999/liveclientdata"
GAME_PROCESS = "League of Legends.exe"
CLIENT_PROCESS = "LeagueClientUx.exe"
# Tên chế độ trong Live Client Data API. KIWI là ARAM Hỗn Loạn.
ARAM_MODES = {"KIWI": "ARAM Hỗn Loạn", "ARAM": "ARAM", "MANUAL": "Tự khai tướng"}
RARITIES = {"silver": "Bạc", "gold": "Vàng", "prismatic": "Kim cương"}

# đặc điểm: (lý do khi tướng có, lý do khi tướng không có)
TRAITS = {
    "ap": ("lên đồ phép", "không lên đồ phép"),
    "ad": ("lên đồ vật lý", "không lên đồ vật lý"),
    "crit": ("lên đồ chí mạng", "không lên đồ chí mạng"),
    "attack": ("dựa nhiều vào đòn đánh", "ít dựa vào đòn đánh"),
    "spell": ("dựa nhiều vào kỹ năng", "ít dựa vào kỹ năng"),
    "tank": ("chống chịu, nhiều máu", "không chống chịu"),
    "squishy": ("thiên về sát thương, mỏng máu", "thiên về chống chịu"),
    "ally": ("hồi máu hoặc tạo lá chắn cho đồng đội", "không hồi máu hay tạo lá chắn cho đồng đội"),
    "selfheal": ("có hồi máu", "không có hồi máu"),
    "shield": ("có lá chắn", "không có lá chắn"),
    "dash": ("có kỹ năng lướt", "không có kỹ năng lướt"),
    "cc": ("có khống chế cứng", "không có khống chế cứng"),
    "slow": ("có làm chậm", "không có làm chậm"),
    "melee": ("cận chiến", "đánh xa"),
    "ranged": ("đánh xa", "cận chiến"),
    "mana": ("dùng năng lượng", "không dùng năng lượng"),
    "summon": ("có đơn vị triệu hồi", "không có đơn vị triệu hồi"),
    "spin": ("có kỹ năng xoay", "không có kỹ năng xoay"),
    "stack": ("có kỹ năng cộng dồn vĩnh viễn", "không có kỹ năng cộng dồn vĩnh viễn"),
    "any": ("tướng nào cũng dùng được", ""),
}
NEUTRAL = .5      # giá trị của "any"
REQUIRED_MIN = .3  # dưới mức này coi như không đáp ứng điều kiện bắt buộc
BLOCKED_SCORE = 5
# Đặc điểm quá phổ biến nói lên ít hơn: "cận chiến" không đáng giá bằng "chí mạng".
COMMON = {"melee", "ranged", "spell", "squishy", "mana", "slow"}
COMMON_FACTOR = .5
PRIOR = 1.0  # kéo điểm về giữa khi lõi có ít đặc điểm rõ ràng, để không dồn hết lên 100

# Riot không khai bộ đồ (hoặc bộ khai đã quá cũ): mượn của tướng cùng lối chơi.
BORROWED = dict(
    Aatrox="Renekton", Akshan="Ashe", Aphelios="Ashe", Caitlyn="Ashe", Camille="Jax",
    Darius="Renekton", Diana="Ekko", Draven="Ashe", Fiora="Jax", Graves="MissFortune",
    Illaoi="Renekton", Irelia="Jax", Ivern="Janna", Jayce="Pantheon", Jhin="MissFortune",
    Jinx="Ashe", Kalista="Ashe", Karma="Lulu", Kayn="Khazix", Kindred="Ashe", Kled="Renekton",
    Lissandra="Ahri", Lucian="Sivir", Milio="Lulu", Neeko="Ahri", Quinn="Ashe", Riven="Pantheon",
    Samira="Sivir", Sett="Renekton", Shyvana="Jax", Swain="Vladimir", Talon="Zed", Vi="Pantheon",
    Xayah="Sivir", XinZhao="Jax", Yorick="Renekton", Zoe="Lux", MasterYi="Yasuo",
    Tristana="Ashe", Vayne="Ashe", Twitch="Ashe", Tryndamere="Yasuo", Garen="Renekton",
    JarvanIV="Renekton", LeeSin="Pantheon", MonkeyKing="Pantheon")

# Cơ chế mà bộ dò chữ trong build_db.py bỏ sót.
EXTRA = {
    "dash": "Caitlyn Corki Gragas Hecarim Kindred Lillia Malphite Nautilus Nocturne Ornn Rell "
            "Riven Sejuani Sion Skarner Tristana Tryndamere Vayne XinZhao Zac",
    "cc": "Blitzcrank Chogath Lillia Lux Orianna Trundle TwistedFate Urgot",
    "summon": "Annie Azir Elise Heimerdinger Illaoi Ivern Malzahar Naafiri Shaco Yorick Zyra",
    "spin": "Darius Garen Hecarim Katarina MonkeyKing Samira Tryndamere",
    "ally": "Bard Ivern Janna Karma Lulu Milio Nami Rakan Renata Senna Seraphine Sona Soraka "
            "Taric Yuumi",
    "stack": "AurelionSol Bard Belveth Chogath Kindred Nasus Senna Sion Smolder Swain Syndra "
             "Thresh Veigar",
}
WRONG = {"dash": {"Lulu", "Zilean", "Neeko"}}  # bộ dò nhận nhầm
EXTRA = {name: set(champions.split()) for name, champions in EXTRA.items()}


def parse_rules():
    rules = {}
    for line in RULES.splitlines():
        if line and not line.startswith("#"):
            key, *terms = line.split()
            rules[key] = []
            for term in terms:
                required, name, weight = re.fullmatch(r"(!?)([a-z]+)(\d)", term).groups()
                if name not in TRAITS:
                    raise ValueError(f"augment_rules.py, lõi {key}: không có đặc điểm {name}")
                rules[key].append((name, int(weight), bool(required)))
    return rules


class Advisor:
    def __init__(self):
        with vision.open_db() as db:
            rows = db.execute("SELECT * FROM entity WHERE kind IN ('champion', 'augment')").fetchall()
            spells = db.execute("SELECT * FROM entity WHERE kind = 'spell' AND icon IS NOT NULL").fetchall()
            self.sold = {r["id"] for r in db.execute("SELECT id FROM entity WHERE kind = 'item'")}
        self.rules = parse_rules()
        self.champions = {r["id"]: {"id": r["id"], "name": r["name_vi"], "name_en": r["name_en"],
                                    "icon": r["icon"], **json.loads(r["data"])}
                          for r in rows if r["kind"] == "champion"}
        self.augments = {r["id"]: {"id": r["id"], "name": r["name_vi"], "name_en": r["name_en"],
                                   "rarity": r["rarity"], "text": r["text"], "icon": r["icon"],
                                   "key": json.loads(r["data"])["key"].removeprefix("ARAM_")}
                         for r in rows if r["kind"] == "augment"}
        # Trên bảng điểm, lõi cường hóa kỹ năng hiện bằng chính hình của kỹ năng.
        self.boosts = {r["id"]: {"id": r["id"], "champion": r["parent"], "icon": r["icon"], "text": r["text"],
                                 "name": f"Cường hóa {r['id'].split('.')[-1]}: {r['name_vi'].strip()}"} for r in spells}
        self.shown = {**self.augments, **self.boosts}
        for name, mechanics in ((c["id"], c["mechanics"]) for c in self.champions.values()):
            for trait, members in EXTRA.items():
                mechanics[trait] = max(mechanics.get(trait, 0), name in members)
            for trait, members in WRONG.items():
                if name in members:
                    mechanics[trait] = 0

    def _find(self, table, text):
        """Tìm theo tên Việt, tên Anh hoặc id; chấp nhận gõ thiếu dấu, sai nhẹ."""
        names = {}
        for entry in table.values():
            for name in (entry["name"], entry.get("name_en"), entry["id"]):
                if name:
                    names[vision.normalize(name)] = entry
        key = vision.normalize(text)
        hit = process.extractOne(key, list(names), score_cutoff=80) if key not in names else (key,)
        if not hit:
            raise LookupError(f'Không tìm thấy "{text}" trong kho.')
        return names[hit[0]]

    def champion(self, text):
        return self._find(self.champions, text)

    def augment(self, text):
        return self._find(self.augments, text)

    def build(self, champion):
        """(các nhóm trang bị, nguồn)."""
        lender = BORROWED.get(champion["id"])
        if lender:
            return self.champions[lender]["build"], f"mượn của {self.champions[lender]['name']}"
        return champion["build"], f"Riot khuyên dùng, {champion['build_source']}"

    def shopping(self, champion):
        """Như build() nhưng bỏ các món không bán trong ARAM (danh sách của Riot có món cũ)."""
        groups, origin = self.build(champion)
        groups = [[i for i in group if i["id"] in self.sold] for group in groups]
        return [group for group in groups if group], origin

    def profile(self, champion):
        """Hồ sơ lối chơi: mỗi đặc điểm từ 0 đến 1."""
        groups, _ = self.build(champion)
        items = [set(i["tags"]) for g in groups for i in g if "Boots" not in i["tags"]]

        def share(test):
            return sum(map(bool, map(test, items))) / max(len(items), 1)

        damage, defence = {"Damage", "SpellDamage"}, {"Armor", "SpellBlock", "Health"}
        reach = champion["stats"]["attackrange"]
        melee = float(reach <= 250)
        crit = share(lambda t: "CriticalStrike" in t)
        attack = min(1, 1.7 * max(crit, share(lambda t: t & {"AttackSpeed", "OnHit"})))
        tank = 1.3 * share(lambda t: t & defence and not t & damage)
        if melee:  # đấu sĩ: đồ vừa công vừa thủ. Pháp sư đánh xa có đồ kèm máu thì không tính.
            tank += .5 * share(lambda t: t & defence and t & damage)
        tank = min(1, tank)
        mechanics = champion["mechanics"]
        return {
            "ap": share(lambda t: "SpellDamage" in t), "ad": share(lambda t: "Damage" in t),
            "crit": min(1, 1.7 * crit), "attack": attack, "spell": 1 - .6 * attack,
            "tank": tank, "squishy": 1 - tank, "melee": melee,
            "ranged": 0. if melee else 1. if reach >= 450 else .5,
            "mana": .8 * (champion["partype_en"] == "Mana"),
            **{t: float(mechanics[t]) for t in ("selfheal", "shield", "dash", "cc", "slow",
                                                "summon", "spin", "stack")},
            "ally": mechanics["ally"] * (1 if "Support" in champion["tags"] else .5),
            "any": NEUTRAL,
        }

    def score(self, champion, augment, profile=None):
        profile = profile or self.profile(champion)
        rule = self.rules.get(augment["key"])
        result = {k: augment[k] for k in ("id", "name", "rarity", "text")}
        if rule is None:  # lõi mới sau bản cập nhật, chưa ai gắn đặc điểm
            return {**result, "score": None, "known": False,
                    "reasons": ["lõi mới, chưa có luật chấm điểm; hãy đọc mô tả"]}
        for name, _, required in rule:
            if required and profile[name] < REQUIRED_MIN:
                return {**result, "score": BLOCKED_SCORE, "known": True,
                        "reasons": [f"− {TRAITS[name][1]}, lõi gần như vô dụng"]}
        rule = [(name, weight * (COMMON_FACTOR if name in COMMON else 1)) for name, weight, _ in rule]
        value = ((sum(weight * profile[name] for name, weight in rule) + PRIOR * NEUTRAL)
                 / (sum(weight for _, weight in rule) + PRIOR))
        reasons = []
        for name, weight in sorted(rule, key=lambda r: -r[1] * abs(profile[r[0]] - NEUTRAL)):
            if name == "any":
                continue
            if profile[name] >= .6:
                reasons.append(f"+ {TRAITS[name][0]}")
            elif profile[name] <= .35:
                reasons.append(f"− {TRAITS[name][1]}")
        if not reasons:
            only_any = all(name == "any" for name, _ in rule)
            reasons = [TRAITS["any"][0] if only_any else "hợp ở mức vừa phải"]
        return {**result, "score": round(100 * value), "known": True, "reasons": reasons[:3]}

    def rank(self, champion, augments):
        profile = self.profile(champion)
        return sorted((self.score(champion, a, profile) for a in augments),
                      key=lambda r: -1 if r["score"] is None else r["score"], reverse=True)


def label(score):
    if score is None:
        return "Chưa chấm"
    return "Rất hợp" if score >= 75 else "Hợp" if score >= 58 else "Tạm" if score >= 40 else "Không hợp"


def show(champion, ranking):
    lines = [f"{champion['name']}:"]
    for i, r in enumerate(ranking, 1):
        lines.append(f"  {i}. {r['name']} [{RARITIES.get(r['rarity'], r['rarity'])}] "
                     f"{'?' if r['score'] is None else r['score']}/100 {label(r['score'])}")
        lines.append(f"       {'; '.join(r['reasons'])}")
    return "\n".join(lines)


def live_game(advisor, base=LIVE_API):
    """Trận đang chơi, lấy từ API chính thức của game trên máy; None nếu chưa vào trận."""
    # Game dùng chứng chỉ tự ký, và địa chỉ luôn là chính máy này.
    context = ssl._create_unverified_context() if base.startswith("https") else None
    try:
        with urllib.request.urlopen(f"{base}/allgamedata", timeout=2, context=context) as response:
            data = json.loads(response.read())
        game = data["gameData"]
        active = data.get("activePlayer") or {}
        me = {active.get("riotId"), active.get("summonerName")} - {None, ""}
        by_id = {c["id"].lower(): c for c in advisor.champions.values()}
        mine, players = None, []
        for player in data.get("allPlayers") or []:
            raw = player.get("rawChampionName", "").rsplit("_", 1)[-1].lower()
            scores = player.get("scores") or {}
            entry = {"champion": by_id.get(raw), "team": player.get("team"),
                     "level": player.get("level") or 1,
                     "kda": tuple(scores.get(k, 0) for k in ("kills", "deaths", "assists")),
                     "items": [str(i["itemID"]) for i in player.get("items") or []
                               for _ in range(1 if i.get("consumable") else i.get("count") or 1)]}
            players.append(entry)
            if me & {player.get("riotId"), player.get("summonerName")}:
                mine = entry
        champion = mine and mine["champion"]
        return {"mode": game.get("gameMode", "?"), "map": game.get("mapNumber"),
                "time": game.get("gameTime", 60),
                "champion": champion,
                "me": mine and {"items": mine["items"], "level": mine["level"],
                                "gold": int(active.get("currentGold") or 0),
                                "time": game.get("gameTime") or 0,
                                "ranks": {k: (active.get("abilities") or {}).get(k, {}).get("abilityLevel") or 0
                                          for k in "QWER"} if active.get("abilities") else None},
                "allies": [p["champion"]["id"] for p in players if mine and p["champion"]
                           and p["team"] == mine["team"]],
                "enemies": [p for p in players if mine and p["champion"]
                            and p["team"] != mine["team"]]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None  # API chưa sẵn sàng hoặc trả dữ liệu dở lúc đang tải trận


def lower_priority():
    """Nhường CPU cho game: 0x4000 = BELOW_NORMAL_PRIORITY_CLASS."""
    kernel32 = vision.screen.kernel32
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x4000)


DARK_ENOUGH = .4      # giữa màn hình tối cỡ này thì có thể là nền thẻ lõi
SCAN_SECONDS = 5      # dù không tối vẫn dò lại sau chừng này, phòng khi ước lượng sai
CLOSED_SECONDS = 1.5  # không thấy thẻ lâu cỡ này thì coi như bảng đã đóng
GAME_SECONDS = 1      # hỏi API của game thưa thôi, chế độ và tướng ít khi đổi
HOVER_SECONDS = 5     # sau khi thấy bảng điểm, còn để ý chuột trỏ vào lõi trong ngần này giây
LAYOUT_SECONDS = 15  # cách nhau tối thiểu giữa hai ảnh bố cục phòng chọn


class Watcher:
    """Mỗi lần gọi step() là một lượt xem; dùng chung cho dòng lệnh và app.

    Sự kiện trả về: ("state", {key, text}), ("champion", tướng), ("offer", {augments, cards}),
    ("closed", None) khi bảng chọn biến mất, ("nothing", None) khi đọc lại mà không thấy bảng,
    ("advice", {...}) khi gợi ý đồ thay đổi, ("lobby", {bench, team, cards, mine, sure}) khi phòng chọn tướng đổi,
    ("board", {players, count, unsure}) khi vừa đọc được lõi của địch trên bảng điểm (Tab).
    """

    def __init__(self, advisor, log=None, api=LIVE_API):
        self.advisor, self.log, self.api = advisor, log, api
        self.reader = vision.TextReader("aram")
        self.items = itemization.ItemAdvisor(advisor)
        self.expected = None  # "aram" hoặc "tft" nếu người dùng đã chọn game trong app
        self.no_boots = False
        self.lobby_reader = self.board_reader = None
        self.board_time, self.board_shot = -99, None
        self.sure = {}  # lõi đã biết chắc tên: {(id tướng, số ô): id lõi}
        self.known, self.known_time = {}, 0  # lõi của địch: {id tướng: [[lõi có thể] từng ô]}
        self.reset()

    def reset(self):
        self.notice = self.champion_id = None
        self.offer = self.pending = None
        self.last_miss = self.last_scan = self.last_seen = self.game_time = 0
        self.game = self.advice = self.plan = self.lobby = None
        self.in_lobby, self.layout_time = False, -LAYOUT_SECONDS
        if self.lobby_reader:
            self.lobby_reader.reset()
        self.busy = False   # đang có bảng chọn: nên xem lại sớm
        self.read_ms = None

    def step(self, fixed=None, monitor=None, window=None, force=False):
        """force: người dùng bấm Đọc lại, nên dò cả màn hình nếu chỗ quen thuộc không có gì."""
        self.busy = False
        now = time.monotonic()
        if self.game is None or force or now - self.game_time >= GAME_SECONDS:
            self.game, self.game_time = live_game(self.advisor, self.api), now
        game = self.game
        if game is None:
            self.offer = self.pending = self.champion_id = None
            waiting = self._waiting()
            if waiting[0] in ("no_game", "client"):  # hết trận hẳn, không phải game trả lời chậm một nhịp
                self.known, self.sure = {}, {}
            lobby = self._lobby() if waiting[0] == "client" and self.expected != "tft" else []
            if fixed is None or lobby:
                return lobby + self._state(*waiting)
            game = {"mode": "MANUAL", "champion": None}  # tự khai tướng: cho đọc cả video, ảnh
        mode = game["mode"]
        if mode == "TFT" and self.expected == "aram" or mode in ARAM_MODES and self.expected == "tft":
            real = "TFT" if mode == "TFT" else ARAM_MODES[mode]
            return self._state("wrong_game", f"Game đang chạy là {real}. Bấm nút {real.split()[0]} phía trên để đổi.")
        if mode == "TFT":  # cố ý không đọc màn hình: Riot cấm gợi ý theo trạng thái trận TFT
            return self._state("tft", "Đang trong trận TFT. Kế hoạch và sổ lõi được giữ nguyên, app không đọc bàn cờ.")
        if mode not in ARAM_MODES:
            return self._state("unsupported", f"Đang ở chế độ {mode}, app chưa hỗ trợ.")
        champion = fixed or game["champion"]
        if champion is None:
            return self._state("no_champion", f"{ARAM_MODES[mode]}: chưa nhận ra tướng, "
                                              "hãy chọn ở ô Tướng.")
        events = []
        if champion["id"] != self.champion_id:
            self.champion_id, self.offer, self.pending = champion["id"], None, None
            self.advice = None
            if self.lobby and champion["id"] in self.lobby["team"]:  # đối chiếu để biết dòng nào là của mình
                self._log("lobby_self", row=self.lobby["team"].index(champion["id"]), gold=self.lobby_reader.rows,
                          guessed=self.lobby["mine"] == champion["id"])
            self.lobby = None
            events.append(("champion", champion))
        if game.get("time", 0) < self.known_time - 5:
            self.known, self.sure = {}, {}  # đồng hồ chạy lùi: đã sang trận khác
        self.known_time = game.get("time", 0)
        self._advise(champion, game, events)
        if game.get("time", 60) < 1:  # màn hình tải cũng có hàng tên tướng, dễ nhầm với tên lõi
            return events + self._state("loading_match", f"Đã nhận ra {ARAM_MODES[mode]}, bạn chơi "
                                                         f"{champion['name']}. Trận đang tải.")
        frame = self._grab(monitor, window, events)
        if frame is None:
            return events
        events += self._state("aram", f"{ARAM_MODES[mode]}: đang theo dõi cho {champion['name']}.")
        if game.get("enemies") and self._board(frame, champion, game, events):
            return events  # bảng điểm đang che màn hình, không có bảng chọn lõi để đọc
        now = time.monotonic()
        if not (force or self.pending or self.offer or now - self.last_scan >= SCAN_SECONDS
                or vision.card_darkness(frame) >= DARK_ENOUGH):
            return events
        self.last_scan = now
        start = time.perf_counter()
        found, cards, lines, band = self.reader.read_offer(frame)
        if force and len(found) < 2:
            found = [f for f in self.reader.read(frame) if f["kind"] == "augment"]
            cards, lines, band = len(found), [f["read_as"] for f in found], frame
        self.read_ms = round(1000 * (time.perf_counter() - start))
        ids = frozenset(f["id"] for f in found)
        if len(ids) < 2:
            self.pending = None
            if cards and time.time() - self.last_miss > 5:
                self.last_miss = time.time()
                self._log("miss", cards=cards, lines=lines, frame=self._save(band, "miss"))
            if self.offer and now - self.last_seen > CLOSED_SECONDS:
                self.offer = None
                self._log("closed")
                events.append(("closed", None))
            return events + ([("nothing", None)] if force else [])
        self.last_seen = now
        self.busy = True
        if ids == self.offer:
            return events
        # Đọc đủ mọi thẻ thì báo ngay; còn thiếu thì chờ thấy giống nhau hai lần, vì có thể
        # thẻ đang lật.
        if len(ids) < max(cards, 3) and ids != self.pending and not force:
            self.pending = ids
            return events
        self.offer, self.pending = ids, None
        augments = [self.advisor.augments[f["id"]] for f in found]
        self._log("offer", cards=cards, champion=champion["name"], read_as=lines, read_ms=self.read_ms,
                  frame=self._save(band, "offer"),
                  ranking=[{"name": r["name"], "score": r["score"]}
                           for r in self.advisor.rank(champion, augments)])
        return events + [("offer", {"augments": augments, "cards": cards})]

    def _advise(self, champion, game, events):
        """Tính lại đồ nên mua, nên bán; chỉ báo khi có gì đổi."""
        if not game.get("me"):
            return
        enemies = [{**e, "augments": self.known.get(e["champion"]["id"], [])} for e in game["enemies"]]
        advice = self.items.advise(champion, game["me"], enemies, no_boots=self.no_boots)
        advice.update(champion=champion["id"], level=game["me"]["level"], ranks=game["me"].get("ranks"))
        if advice == self.advice:
            return
        self.advice = advice
        events.append(("advice", advice))
        plan = {"buy": [b["name"] for b in advice["buys"]],
                "sell": [[s["name"], s.get("to_name")] for s in advice["sells"]]}
        if plan != self.plan:  # KDA, tiền đổi liên tục; chỉ ghi khi lời khuyên đổi
            self.plan = plan
            self._log("advice", champion=champion["name"], team=advice["summary"], **plan)

    def _board(self, frame, champion, game, events):
        """Người chơi đang mở bảng điểm: đọc lõi của địch rồi tính lại đồ ngay. True nếu bảng đang mở."""
        if self.board_reader is None:
            self.board_reader = scoreboard.BoardReader(
                self.advisor.champions, self.advisor.augments, self.reader, self.advisor.boosts.values())
        reader, now, before = self.board_reader, time.monotonic(), json.dumps(self.known)
        # Đang trỏ vào một lõi còn phân vân: game hiện tên lõi ở khung giữa phía dưới.
        point = vision.screen.cursor_in(GAME_PROCESS) if now - self.board_time < HOVER_SECONDS else None
        spot = reader.pointed(frame, point, self.known)
        if spot:
            self.board_time, seen = now, self.known
            self.sure[spot[:2]] = spot[2]
        else:
            seen = reader.read(frame, game.get("allies", []), [e["champion"]["id"] for e in game["enemies"]])
            if seen is None:
                return False
            self.board_time = now
            for name, slots in seen.items():
                self.known[name] = scoreboard.merge(self.known.get(name, []), slots)
        self._settle()
        self.busy = True
        if json.dumps(self.known) != before:
            slots = [slot for name in self.known for slot in self.known[name]]
            if not spot:
                self.board_shot = self._save(reader.snapshot(frame), "board")
            self._log("board", pointed=bool(spot), frame=self.board_shot, augments={name: [[self.advisor.shown[i]["name"] for i in slot] for slot in found]
                                         for name, found in self.known.items()})
            events.append(("board", {"players": len(seen), "count": sum(len(slot) > 0 for slot in slots),
                                     "unsure": sum(len(slot) != 1 for slot in slots)}))
            self._advise(champion, game, events)
        return True

    def _settle(self):
        for name, slots in self.known.items():
            self.known[name] = scoreboard.settle(slots, {n: i for (who, n), i in self.sure.items() if who == name})

    def confirm(self, name, slot, augment_id):
        """Người chơi tự chỉ đúng lõi trong app."""
        if slot < len(self.known.get(name, [])):
            self.sure[name, slot] = augment_id
            self._settle()
            self.advice = None  # để lượt sau tính và báo lại

    def _waiting(self):
        if any((w["process"] or "").lower() == GAME_PROCESS.lower()
               for w in vision.screen.list_windows()):
            return "loading", "Đã thấy cửa sổ game, đang chờ trận bắt đầu."
        if vision.screen.process_has_window(CLIENT_PROCESS):
            return "client", "Đã thấy Liên Minh đang mở. Vào phòng chọn tướng là app lọc tướng dễ cho bạn."
        return "no_game", "Chưa thấy game. Vào trận là app tự nhận."

    def _lobby(self):
        """Đọc phòng chọn trên cửa sổ client.

        Chỉ lưu ảnh bố cục rất nhỏ, đã bôi đen chữ, khi còn chưa nhận ra tướng của người chơi hay đủ đội.
        """
        try:
            frame = vision.grab(window=CLIENT_PROCESS)
        except vision.screen.ScreenError:  # đang thu nhỏ hoặc bị che
            return []
        if self.lobby_reader is None:
            self.lobby_reader = champion_pick.LobbyReader(self.advisor.champions, self.reader)
        start = time.perf_counter()
        lobby = self.lobby_reader.read(frame)
        self.read_ms = round(1000 * (time.perf_counter() - start))
        self.in_lobby = bool(lobby["bench"] or lobby["team"] or lobby["cards"])
        if not self.in_lobby:
            return []
        now = time.monotonic()
        if (not lobby["sure"] or len(lobby["team"]) < 5) and now - self.layout_time > LAYOUT_SECONDS:
            self.layout_time = now
            small = self.lobby_reader.layout(frame)
            if small is not None:
                self._log("lobby_layout", frame=self._save(small, "lobby"), size=list(frame.shape[1::-1]))
        if lobby == self.lobby:
            return []
        self.lobby = lobby
        self._log("lobby", **lobby, gold=self.lobby_reader.rows, read_ms=self.read_ms)
        return [("lobby", lobby)]

    def _grab(self, monitor, window, events):
        try:
            frame = vision.grab(monitor, window)
        except vision.screen.ScreenError as error:
            events += self._state("no_window", str(error))
            return None
        if frame.max() < 8:
            events += self._state("black", "Ảnh chụp đen hoàn toàn. Đổi game sang chế độ Borderless.")
            return None
        return frame

    def _state(self, key, text):
        if (key, text) == self.notice:
            return []
        self.notice = (key, text)
        self._log("state", state=key, text=text)
        return [("state", {"key": key, "text": text})]

    def _log(self, kind, **data):
        if self.log:
            self.log.event(kind, **data)

    def _save(self, image, tag):
        return self.log.frame(image, tag) if self.log else None


def watch(advisor, fixed, monitor, window, interval):
    lower_priority()
    watcher, champion = Watcher(advisor), fixed
    print("Bấm Ctrl+C để dừng.", flush=True)
    while True:
        for kind, value in watcher.step(fixed, monitor, window):
            if kind == "champion":
                champion = value
            elif kind == "state":
                print(value["text"], flush=True)
            elif kind == "closed":
                print("Bảng chọn đã đóng.", flush=True)
            elif kind == "advice":
                print("Đồ nên mua: " + " > ".join(b["name"] for b in value["buys"]), flush=True)
            elif kind == "nothing":
                continue
            elif kind == "board":
                print(f"Đọc được {value['count']} lõi của địch.", flush=True)
            elif kind == "lobby":
                guide = champion_pick.ChampionGuide(advisor.champions, advisor.profile)
                mine = [value["mine"]] if value["mine"] else []
                options = value["cards"] + mine + value["bench"]
                fits, lacking = guide.for_team(options, [i for i in value["team"] if i not in mine])
                print("Dễ chơi: " + ", ".join(c["name"] for c in guide.suggest(options)[0]), flush=True)
                print(f"Đội thiếu {', '.join(lacking) or 'gì đó thì chưa rõ'}: "
                      + ", ".join(f"{c['name']} ({c['level'].lower()})" for c in fits), flush=True)
            else:
                ranking = advisor.rank(champion, value["augments"])
                print(f"\n[{time.strftime('%H:%M:%S')}] {show(champion, ranking)}", flush=True)
        time.sleep(.2 if watcher.busy else interval)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chấm độ hợp của lõi ARAM với tướng.")
    commands = parser.add_subparsers(dest="command", required=True)
    one = commands.add_parser("champion", help="trang bị và lõi hợp nhất của một tướng")
    one.add_argument("name")
    one.add_argument("--top", type=int, default=6)
    rank = commands.add_parser("rank", help="xếp hạng các lõi cho một tướng")
    rank.add_argument("name")
    rank.add_argument("augments", nargs="+")
    rank.add_argument("--json", action="store_true")
    live = commands.add_parser("watch", help="đọc màn hình và xếp hạng khi bảng chọn lõi hiện ra")
    live.add_argument("--champion")
    source = live.add_mutually_exclusive_group()
    source.add_argument("--monitor", type=int)
    source.add_argument("--window")
    live.add_argument("--interval", type=float, default=.3, help="giây nghỉ giữa hai lần đọc")
    args = parser.parse_args()
    try:
        run(args, Advisor())
    except LookupError as error:
        parser.exit(1, f"Lỗi: {error}\n")


def run(args, advisor):
    if args.command == "watch":
        champion = advisor.champion(args.champion) if args.champion else None
        try:
            watch(advisor, champion, args.monitor, args.window, args.interval)
        except KeyboardInterrupt:
            pass
        return
    champion = advisor.champion(args.name)
    if args.command == "rank":
        ranking = advisor.rank(champion, [advisor.augment(a) for a in args.augments])
        print(json.dumps({"champion": champion["name"], "ranking": ranking}, ensure_ascii=False,
                         indent=2) if args.json else show(champion, ranking))
        return
    groups, origin = advisor.shopping(champion)
    print(f"{champion['name']} - trang bị ({origin}):")
    for group in groups:
        print("  - " + " / ".join(dict.fromkeys(i["name"] for i in group)))
    for rarity, title in RARITIES.items():
        ranking = advisor.rank(champion, [a for a in advisor.augments.values()
                                          if a["rarity"] == rarity])
        print(f"\nLõi {title}:")
        for r in ranking[:args.top]:
            print(f"  {'?' if r['score'] is None else r['score']:>3}  {r['name']}: {'; '.join(r['reasons'])}")


if __name__ == "__main__":
    main()
