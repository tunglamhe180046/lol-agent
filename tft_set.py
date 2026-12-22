"""Dữ kiện mùa TFT hiện tại mà Data Dragon chưa có: tộc hệ của từng tướng, mốc, tỉ lệ cửa hàng.

Tên, giá, ảnh lấy từ Data Dragon của Riot (build_db.py). Phần dưới đây chép tay ngày 23/12/2026,
đối chiếu hai trang: noxutft.com (tft-champions, tft-traits, tft-shop-odds) và blitz.gg (bài về
mùa 19). Sang mùa mới phải thay cả file này; test_tft.py sẽ báo nếu lệch với dữ liệu của Riot.
"""
SET = 19
NAME = "Prismatic Tour"

# tên tiếng Anh: tộc hệ. Dấu * là tướng phải mở khóa mới có trong cửa hàng.
UNITS = """
Elise: Ionic Spark, Frontman
Gnar: Pentakill, Trickshot
Katarina: Classical, Slayer
Kayn: Heartsteel, Slayer
Kennen: True Damage, Bodyguard
Kobuko*: Hyperpop, Frontman
Lillia: K/DA, Bodyguard
Neeko: K/DA, Encore, Prodigy
Olaf: Pentakill, Rock, Juggernaut
Sett: Heartsteel, Frontman
Taric: Beach Pop, Juggernaut
Varus: Rock, Encore
Yunara: Ionic Spark, Swiftstriker
Ziggs: Hyperpop, Arcanist, Swiftstriker
Zoe: Beach Pop, Arcanist
Annie: Ionic Spark, Arcanist, Juggernaut
Ashe*: Beach Pop, Swiftstriker
Camille: Rock, Slayer
Ezreal: Heartsteel, Encore
Gragas: K/DA, Juggernaut
Illaoi: Illbeats, Frontman
Jax: EDM, Bodyguard, Swiftstriker
Karthus: Pentakill, Arcanist
Lucian: Jazz, Hitmaker, Encore
Lulu*: Hyperpop, Choreographer
Lux: Ionic Spark, Prodigy
Nasus: Classical, Bodyguard
Qiyana: True Damage, Renegade
Renata Glasc: Classical, Choreographer
Renekton: Beach Pop, Frontman
Samira*: Classical, Renegade, Trickshot
Seraphine*: Indie
Tristana*: Hyperpop, Hitmaker
Amumu: Emo
Bard: Jazz, Swiftstriker
Braum: Illbeats, Juggernaut
Briar: Ionic Spark, Slayer
Draven: Illbeats, Trickshot
Ekko: True Damage, Juggernaut, Prodigy
Evelynn*: K/DA, Renegade
Galio: Jazz, Frontman
K'Sante: Heartsteel, Bodyguard
Kai'Sa: K/DA, Trickshot
Malzahar: Composer, Prodigy
Senna: True Damage, Hitmaker
Swain: Rock, Arcanist, Frontman
Syndra: Beach Pop, Choreographer
Tibbers*: Ionic Spark, Bodyguard
Viego: Pentakill, Choreographer, Slayer
Ahri: K/DA, Choreographer
Alistar*: Country
Alune*: Heartsteel, Manager, Prodigy
Aurora: Ionic Spark, Renegade
Garen: Synthwave, Choreographer
Graves: Beach Pop, Renegade
Jhin: Classical, Encore
Jinx*: Ionic Spark, Hitmaker
Kayle*: Pentakill, Swiftstriker
Leona: K/DA, Bodyguard, Manager
Locke: Rock, Swiftstriker
Mel: R&B, Arcanist
Shyvana: Ionic Spark, Frontman
Thresh*: Classical, Frontman
Vayne*: Rock, Trickshot
Wukong*: Gu Feng
Xayah: Gu Feng, Hitmaker
Yasuo*: True Damage, Slayer
Yone: Heartsteel, Slayer
Yorick: Pentakill, Juggernaut
Yuumi: Illbeats, Encore
Zac*: Beach Pop, Juggernaut
Akali (K/DA)*: K/DA
Akali (True Damage)*: True Damage, Freestyle
Aphelios*: Heartsteel
Dr. Mundo: Record Mogul, Manager
Gwen*: Ionic Spark, Melodic Heart
Janna*: Windblessed, Gu Feng, Prodigy
Lee Sin*: Gu Feng
Miss Fortune: 8-Bit, Hitmaker
Mordekaiser*: Pentakill
Nidalee: Mariachi, Choreographer
Nunu & Willump: Disco, Frontman
Pyke*: Rock, Renegade
Rell: R&B, Beat Master
Taliyah*: Beach Pop, Encore
Teemo*: Hyperpop, Hype Man
Twisted Fate: Tango, Trickshot
Vi: EDM, Juggernaut
Vladimir*: Classical, Arcanist
Zeri: Goth, Swiftstriker
Baron Nashor*: One Monster Band
Rakan*: Boy Band, Choreographer
Smeech*: Jazz, Slayer
Sona*: Producer, Collab
"""

# Mốc kích hoạt. Bỏ các mốc Kim Cương (Prismatic) vì phải làm nhiệm vụ riêng mới có.
# K/DA đếm tổng SAO chứ không đếm số tướng.
BREAKPOINTS = {
    "Ionic Spark": (3, 5, 7), "K/DA": (3, 5, 7, 10, 13, 15), "Beach Pop": (3, 5, 7),
    "Heartsteel": (1, 3, 5, 7), "Pentakill": (3, 5, 7), "Classical": (2, 4, 6), "Rock": (3, 4, 5, 7),
    "True Damage": (3, 5), "Hyperpop": (2, 3, 4, 5), "Gu Feng": (2, 3, 4), "Illbeats": (2, 3, 4),
    "Jazz": (2, 3, 4), "EDM": (2,), "R&B": (1, 2),
    "Arcanist": (2, 4, 6), "Bodyguard": (2, 4, 6), "Choreographer": (2, 3, 4, 5), "Encore": (2, 4),
    "Frontman": (2, 4, 6), "Hitmaker": (2, 4), "Juggernaut": (2, 4, 6), "Manager": (2, 3, 4),
    "Prodigy": (2, 3, 4, 5), "Renegade": (2, 3, 4, 5), "Slayer": (2, 4, 6),
    "Swiftstriker": (2, 3, 4, 5), "Trickshot": (2, 3, 4),
}

UNLOCKS = {
    "Kobuko": "Ziggs 2 sao cầm 1 trang bị",
    "Ashe": "một tướng Beach Pop cầm 2 trang bị",
    "Lulu": "tướng Hyperpop tung chiêu 10 lần khi tộc đang kích hoạt",
    "Samira": "2 trang bị trên một tướng Cổ Điển, Ngoại Đạo hoặc Xạ Thuật Sư",
    "Seraphine": "đổi cửa hàng 4 lần trước vòng đi chợ giai đoạn 2",
    "Tristana": "hạ 5 mạng khi Hyperpop đang kích hoạt",
    "Evelynn": "ra sân 3 tướng K/DA hoặc Ngoại Đạo khác nhau",
    "Tibbers": "Annie 2 sao cầm 1 trang bị",
    "Alistar": "cấp 7, đặt Giáp Lưới lên một pháp sư hoặc xạ thủ",
    "Alune": "cấp 7, 4 tướng Heartsteel hoặc Phi Thường khác nhau",
    "Jinx": "cấp 7, 3 trang bị trên một tướng Ionic Spark hoặc Hitmaker",
    "Kayle": "cấp 7, 4 tướng Pentakill hoặc Tốc Kích khác nhau",
    "Vayne": "cấp 7, ra sân Rock trong 3 giao tranh",
    "Yasuo": "cấp 7, tổng 6 sao từ các tướng True Damage hoặc Đồ Tể khác nhau",
    "Zac": "cấp 7, 5 tướng Beach Pop hoặc Dũng Sĩ khác nhau",
    "Thresh": "kẻ địch bị Cổ Điển mê hoặc tổng 275 giây",
    "Wukong": "đồng minh gây 25.000 sát thương khi có Xayah trên sân",
    "Akali (K/DA)": "tổng 12 sao K/DA, chưa mở Akali kia",
    "Akali (True Damage)": "kiếm 350 Bling của True Damage, chưa mở Akali kia",
    "Aphelios": "Alune hoặc Yone 2 sao",
    "Gwen": "fan Ionic Spark cổ vũ 250 lần",
    "Janna": "nhận 25 vàng tiền lãi khi có Xayah trên sân",
    "Lee Sin": "gây 40 sát thương lên người chơi khi có Xayah trên sân",
    "Mordekaiser": "tổng 10 sao Pentakill từ các tướng khác nhau",
    "Pyke": "cấp 7, kết thúc giao tranh với ít nhất 85 vàng",
    "Taliyah": "mỗi mức giá có một tướng đứng ở ô Beach Pop",
    "Teemo": "gom 900 Hype của Hyperpop",
    "Vladimir": "cấp 8, chỉ có một tướng ở hai hàng trước",
}

# Tỉ lệ mỗi ô cửa hàng ra tướng 1-5 vàng, theo cấp (%).
ODDS = {3: (75, 25, 0, 0, 0), 4: (55, 30, 15, 0, 0), 5: (45, 33, 20, 2, 0), 6: (30, 40, 25, 5, 0),
        7: (16, 30, 43, 10, 1), 8: (15, 20, 32, 30, 3), 9: (10, 17, 25, 33, 15),
        10: (5, 10, 20, 40, 25)}
COPIES = {1: 30, 2: 25, 3: 18, 4: 10, 5: 9}  # số bản của mỗi tướng trong bể chung
XP = {4: 6, 5: 10, 6: 20, 7: 36, 8: 60, 9: 68, 10: 68}  # kinh nghiệm để LÊN cấp này

TANK_TRAITS = {"Bodyguard", "Frontman", "Juggernaut"}
TANKS = {"Amumu", "Alistar", "Garen", "Dr. Mundo", "Rell", "Wukong", "Baron Nashor"}
NOT_TANKS = {"Annie", "Swain", "Ekko", "Jax"}  # có hệ đỡ đòn nhưng thường được dùng để gây sát thương
# Không có số liệu chiêu mùa này, nên kiểu sát thương suy từ lối chơi quen thuộc của tướng.
MAGIC = {"Neeko", "Ziggs", "Zoe", "Annie", "Karthus", "Lulu", "Lux", "Renata Glasc", "Seraphine",
         "Malzahar", "Swain", "Syndra", "Evelynn", "Ahri", "Alune", "Aurora", "Mel", "Yuumi", "Ekko",
         "Akali (K/DA)", "Gwen", "Janna", "Nidalee", "Taliyah", "Teemo", "Twisted Fate", "Vladimir",
         "Sona", "Elise", "Lillia", "Kennen", "Mordekaiser", "Bard"}
