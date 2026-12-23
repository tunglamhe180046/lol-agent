"""Nên nâng chiêu nào trước, theo hướng lên đồ của trận này.

Thứ tự ghi từ chiêu nâng đầy trước tới chiêu nâng sau cùng; R luôn nâng ngay khi mở được. Đây là cách nâng quen
thuộc mà người chơi hay dùng, chỉnh cho ARAM (ưu tiên chiêu đánh được cả nhóm, từ xa), không phải số liệu thắng thua.
Tướng có hai lối chơi thì mỗi hướng đồ một thứ tự: tank = đồ trâu, ad = sát thương vật lý, ap = sức mạnh phép,
support = hồi máu và che cho đội.
"""
ORDERS = dict(
    Aatrox="QEW", Ahri="QWE", Akali="QEW", Akshan="QEW", Alistar="QWE", Ambessa="QEW", Amumu="EQW", Anivia="EQW",
    Annie="QWE", Aphelios="QWE", Ashe="WQE", AurelionSol="QEW", Aurora="QEW", Azir="QWE", Bard="QWE", Belveth="QEW", Blitzcrank="QEW",
    Brand="WEQ", Braum="QEW", Briar="WQE", Caitlyn="QWE", Camille="QEW", Cassiopeia="EQW", Chogath={"ap": "QWE", "tank": "QEW"}, Corki="QEW",
    Darius="QEW", Diana="QWE", DrMundo="QEW", Draven="QWE", Ekko="QEW", Elise="QWE", Evelynn="QEW", Ezreal="QEW",
    Fiddlesticks="WEQ", Fiora="QEW", Fizz="EWQ", Galio={"ap": "QEW", "tank": "QWE"}, Gangplank="QEW", Garen="EQW",
    Gnar="QWE", Gragas={"ap": "QEW", "tank": "QWE"}, Graves="QEW", Gwen="QEW", Hecarim="QWE", Heimerdinger="QWE",
    Hwei="QEW", Illaoi="QEW", Irelia="QEW", Ivern="EQW", Janna={"support": "EWQ", "ap": "QWE"}, JarvanIV="QEW",
    Jax="WQE", Jayce="QWE", Jhin="QWE", Jinx="QWE", KSante="QWE", Kaisa={"ad": "QEW", "ap": "WQE"}, Kalista="EQW",
    Karma="QEW", Karthus="QEW", Kassadin="QEW", Katarina="QEW", Kayle="EQW", Kayn="QWE", Kennen="QWE", Khazix="QWE",
    Kindred="QWE", Kled="QWE", KogMaw={"ad": "WQE", "ap": "EQW"}, Leblanc="WQE", LeeSin="QWE", Leona="WEQ",
    Lillia="QWE", Lissandra="QWE", Locke="QEW", Lucian="QEW", Lulu={"support": "EWQ", "ap": "QEW"}, Lux="EQW",
    Malphite="QEW", Malzahar="EQW", Maokai={"tank": "QWE", "ap": "EQW"}, MasterYi="QEW", Mel="QEW", Milio="EWQ",
    MissFortune={"ad": "QWE", "ap": "EQW"}, MonkeyKing="EQW", Mordekaiser="QEW", Morgana="WQE", Naafiri="QWE",
    Nami={"support": "WEQ", "ap": "WQE"}, Nasus={"tank": "QWE", "ad": "QWE", "ap": "EQW"}, Nautilus="EWQ", Neeko="QEW",
    Nidalee="QEW", Nilah="QEW", Nocturne="QEW", Nunu={"tank": "QEW", "ap": "WEQ"}, Olaf="QEW", Orianna="QWE", Ornn="WQE",
    Pantheon="QEW", Poppy="QEW", Pyke="QEW", Qiyana="QWE", Quinn="QEW", Rakan={"support": "WEQ", "ap": "WQE"},
    Rammus={"tank": "WEQ", "ap": "QWE"}, RekSai="QWE", Rell="WQE", Renata="EWQ", Renekton="QEW", Rengar="QEW", Riven="QEW",
    Rumble="QEW", Ryze="QEW", Samira="QEW", Sejuani="WQE", Senna="QWE", Seraphine={"ap": "QEW", "support": "WQE"},
    Sett="QWE", Shaco={"ad": "EQW", "ap": "WEQ"}, Shen="QEW", Shyvana={"ap": "EWQ", "ad": "QWE", "tank": "WQE"},
    Singed="QEW", Sion={"tank": "QWE", "ad": "QEW"}, Sivir="QWE", Skarner="QWE", Smolder="QWE",
    Sona={"ap": "QWE", "support": "WQE"}, Soraka={"support": "WQE", "ap": "QEW"}, Swain="QEW", Sylas="WQE", Syndra="QWE",
    TahmKench="QWE", Taliyah="QEW", Talon="WQE", Taric="EQW", Teemo="EQW", Thresh="QEW", Tristana={"ad": "EQW", "ap": "WEQ"},
    Trundle="QWE", Tryndamere="QEW", TwistedFate={"ap": "QWE", "ad": "EQW"}, Twitch={"ad": "EQW", "ap": "EWQ"},
    Udyr={"tank": "RWEQ", "ap": "RWEQ", "ad": "QWER"}, Urgot="WQE", Varus={"ad": "QWE", "ap": "WQE"}, Vayne="QWE",
    Veigar="QWE", Velkoz="WQE", Vex="QEW", Vi="QEW", Viego="QEW", Viktor="EQW", Vladimir="QEW",
    Volibear={"tank": "WEQ", "ap": "EWQ"}, Warwick="QWE", Xayah="QEW", Xerath="QWE", XinZhao="WQE", Yasuo="QEW", Yone="QWE",
    Yorick="QEW", Yunara="QWE", Yuumi="QEW", Zaahen="QEW", Zac="WEQ", Zed="QEW", Zeri="QEW", Ziggs="QEW", Zilean="QEW",
    Zoe="QEW", Zyra="QEW")

# Vì sao nâng chiêu đầu tiên trước. Hướng đồ khác chiêu đầu thì có câu riêng.
WHY = dict(
    Aatrox="Q là sát thương chính và hất tung", Ahri="Q bay đi bay về, trúng được cả nhóm", Akali="Q dùng liên tục, vừa đánh vừa giữ khoảng cách",
    Akshan="Q bắn xa và xuyên qua nhiều người", Alistar="Q hất tung cả nhóm, nâng lên thì dùng được thường xuyên hơn",
    Ambessa="Q quét rộng, là sát thương chính", Amumu="E đánh quanh người và càng bị đánh hồi càng nhanh",
    Anivia="E gây gấp đôi sát thương lên người đang bị lạnh", Annie="Q bắn liên tục và giúp nhanh có choáng",
    Aphelios="tướng này không nâng chiêu mà nâng chỉ số: ô Q là sát thương, ô W là tốc độ đánh, ô E là xuyên giáp",
    Ashe="W bắn hình quạt trúng nhiều người từ xa", AurelionSol="Q là hơi thở lửa, sát thương chính", Aurora="Q đánh trúng hai lần, sát thương chính",
    Azir="Q điều lính cát đi đánh từ xa", Bard="Q choáng được hai người đứng thẳng hàng", Belveth="Q là chiêu lướt chính, dùng rất thường xuyên",
    Blitzcrank="Q kéo người là việc quan trọng nhất, nâng lên thì hồi nhanh hơn", Brand="W phủ cả nhóm từ xa",
    Braum="Q làm chậm và giúp cả đội gây choáng", Briar="W cho tốc độ đánh và hồi máu", Caitlyn="Q xuyên qua nhiều người từ rất xa",
    Camille="Q là đòn đánh mạnh nhất, dùng rất thường xuyên", Cassiopeia="E bắn liên tục lên người trúng độc, là sát thương chính",
    Chogath="Q hất tung và gây sát thương cả nhóm từ xa", Corki="Q nổ diện rộng, sát thương chính", Darius="Q quét quanh người và hồi máu",
    Diana="Q phải trúng thì E mới hồi lại, và là sát thương chính", DrMundo="Q ném từ xa theo phần trăm máu địch, tướng trâu cũng sợ",
    Draven="Q là rìu xoay, gần như toàn bộ sát thương", Ekko="Q bay đi bay về, trúng được cả nhóm", Elise="Q gây sát thương theo máu địch",
    Evelynn="Q là sát thương chính, dùng nhiều lần liên tiếp", Ezreal="Q bắn liên tục, trúng còn giảm hồi các chiêu khác",
    Fiddlesticks="W hút máu cả nhóm quanh mình", Fiora="Q lướt và đánh, hồi rất nhanh", Fizz="E vừa né chiêu vừa gây sát thương cả nhóm",
    Galio="Q ném từ xa, trúng cả nhóm", Gangplank="Q bắn từ xa, còn dùng để nổ thùng", Garen="E xoay trúng mọi người xung quanh, là sát thương chính",
    Gnar="Q ném từ xa, dùng được cả hai dạng", Gragas="Q ném thùng từ xa, trúng cả nhóm", Graves="Q nổ hai lần, sát thương chính",
    Gwen="Q cắt nhiều nhát, sát thương chính", Hecarim="Q chém quanh người, càng dùng càng nhanh", Heimerdinger="Q làm trụ mạnh hơn, trụ là sát thương chính",
    Hwei="nhóm chiêu Q là sát thương từ xa", Illaoi="Q quật xúc tu, là sát thương chính", Irelia="Q lướt liên tục, là lối đánh chính",
    Ivern="E là lá chắn cho đồng đội rồi nổ làm chậm", Janna="E che và tăng sát thương cho đồng đội", JarvanIV="Q đâm xuyên nhiều người, sát thương chính",
    Jax="W làm đòn đánh mạnh hơn, hồi rất nhanh", Jayce="Q bắn từ xa, mạnh nhất khi bắn qua cổng E", Jhin="Q nảy qua nhiều người đứng gần nhau",
    Jinx="Q cho súng phóng bắn xa hơn và súng nhỏ bắn nhanh hơn", KSante="Q dùng liên tục, lần thứ ba kéo địch lại",
    Kaisa="Q bắn nhiều đạn vào người đứng gần", Kalista="E rút giáo gây sát thương dồn, là chiêu kết liễu",
    Karma="Q ném từ xa vào đám đông, làm chậm", Karthus="Q rải liên tục từ xa", Kassadin="Q ném từ xa và có lá chắn chống phép",
    Katarina="Q ném dao nảy, tạo dao để nhặt", Kayle="E gây thêm sát thương theo máu địch đã mất", Kayn="Q xoay trúng cả nhóm, hồi nhanh",
    Kennen="Q ném từ xa, dễ gom đủ ba dấu để choáng", Khazix="Q là đòn đánh mạnh nhất, hồi nhanh", Kindred="Q nhảy và bắn, dùng liên tục",
    Kled="Q kéo địch lại, sát thương chính", KogMaw="W tăng tầm bắn và gây sát thương theo máu địch",
    Leblanc="W lao vào gây sát thương cả nhóm rồi quay về được", LeeSin="Q là sát thương chính và để lao vào",
    Leona="W cho giáp, kháng phép và nổ quanh người", Lillia="Q quét quanh người, giúp chạy nhanh dần", Lissandra="Q xuyên qua nhiều người từ xa",
    Locke="Q hồi nhanh hơn hẳn khi nâng, và là sát thương ném từ xa", Lucian="Q bắn xuyên hàng", Lulu="E che cho đồng đội",
    Lux="E nổ diện rộng và làm chậm từ xa", Malphite="Q ném từ xa và làm chậm, cho tướng này việc để làm lúc chờ R",
    Malzahar="E lan từ người này sang người khác", Maokai="Q đẩy lùi và làm chậm, hồi nhanh", MasterYi="Q lao vào nhiều người và né chiêu",
    Mel="Q bắn nhiều phát từ xa", Milio="E là lá chắn cho đồng đội, dùng được nhiều lần", MissFortune="Q nảy sang người phía sau",
    MonkeyKing="E lao vào nhiều người và tăng tốc độ đánh", Mordekaiser="Q đập xuống, là sát thương chính", Morgana="W phủ một vùng, gây sát thương liên tục",
    Naafiri="Q ném dao làm chảy máu, hồi nhanh", Nami="W nảy giữa đồng đội và địch, vừa hồi máu vừa gây sát thương",
    Nasus="Q mạnh dần theo số lần kết liễu, nâng lên thì dùng được nhiều hơn", Nautilus="E nổ quanh người, làm chậm cả nhóm",
    Neeko="Q nổ nhiều lần ở một chỗ từ xa", Nidalee="Q ném lao càng xa càng đau", Nilah="Q quất roi và tăng tầm đánh", Nocturne="Q ném từ xa và tăng tốc để đuổi",
    Nunu="Q cắn hồi máu", Olaf="Q ném rìu làm chậm, nhặt lại là ném tiếp", Orianna="Q ra lệnh cho bóng, dùng rất thường xuyên",
    Ornn="W phun lửa theo phần trăm máu địch", Pantheon="Q ném giáo từ xa hoặc đâm gần", Poppy="Q đập hai lần theo phần trăm máu địch",
    Pyke="Q kéo hoặc đâm, là chiêu dùng nhiều nhất", Qiyana="Q là sát thương chính, đổi theo nguyên tố", Quinn="Q bắn từ xa và làm địch mất tầm nhìn",
    Rakan="W lao vào hất tung cả nhóm", Rammus="W cho giáp và phản sát thương khi bị đánh", RekSai="Q là sát thương chính khi ở trên mặt đất",
    Rell="W hất tung khi nhảy xuống ngựa và cho giáp", Renata="E vừa che đồng đội vừa làm chậm địch", Renekton="Q quét quanh người và hồi máu",
    Rengar="Q là đòn đánh mạnh nhất", Riven="Q chém ba nhát, lần cuối hất tung", Rumble="Q phun lửa trước mặt, trúng cả nhóm", Ryze="Q bắn liên tục, là sát thương chính",
    Samira="Q dùng được cả gần lẫn xa, hồi nhanh", Sejuani="W quét rộng, sát thương tăng theo máu của bạn",
    Senna="Q bắn xuyên hàng, vừa gây sát thương vừa hồi máu", Seraphine="Q nổ diện rộng từ xa", Sett="Q tăng tốc chạy vào và gây sát thương theo máu địch",
    Shaco="E ném dao từ xa làm chậm", Shen="Q tăng đòn đánh theo phần trăm máu địch", Shyvana="Q đánh lan ra xung quanh",
    Singed="Q là khói độc, thả khi chạy là gây sát thương", Sion="Q giữ lâu thì hất tung cả nhóm", Sivir="Q bay đi bay về, xuyên cả nhóm",
    Skarner="Q ném đá và tăng đòn đánh", Smolder="Q mạnh dần theo số lần kết liễu", Sona="Q bắn hai người gần nhất, chỉ cần bấm",
    Soraka="W là chiêu hồi máu cho đồng đội", Swain="Q bắn hình quạt ở gần, hồi nhanh", Sylas="W gây sát thương và hồi máu", Syndra="Q thả bóng liên tục từ xa",
    TahmKench="Q quất lưỡi làm chậm và hồi máu", Taliyah="Q ném đá từ xa, là sát thương chính", Talon="W ném dao đi rồi về, trúng cả nhóm từ xa",
    Taric="E choáng, nâng lên thì hồi nhanh hơn và đau hơn", Teemo="E làm mỗi phát bắn gây độc", Thresh="Q kéo người, nâng lên thì hồi nhanh hơn",
    Tristana="E gắn bom vào mục tiêu rồi nổ lan", Trundle="Q cắn làm địch yếu đi, hồi rất nhanh", Tryndamere="Q cho thêm sát thương và hồi máu",
    TwistedFate="Q ném ba lá bài xuyên cả nhóm", Twitch="E nổ độc trên mọi người đã trúng", Udyr="R tạo bão làm chậm và gây sát thương quanh người",
    Urgot="W bắn tự động, nâng đầy thì bật tắt tùy ý", Varus="Q giữ rồi bắn từ rất xa", Vayne="Q lăn rồi bắn mạnh hơn, hồi nhanh",
    Veigar="Q kết liễu để mạnh dần, hồi nhanh", Velkoz="W nổ hai lần dọc đường hẹp", Vex="Q bắn xa, xuyên cả nhóm", Vi="Q lao vào, sát thương chính",
    Viego="Q đâm và hồi máu khi đánh thường", Viktor="E là tia dài quét cả nhóm từ xa", Vladimir="Q hút máu, hồi rất nhanh",
    Volibear="W cắn lần hai mạnh hơn và hồi máu", Warwick="Q cắn hồi máu theo phần trăm máu địch", Xayah="Q ném hai lông vũ từ xa",
    Xerath="Q bắn rất xa, xuyên cả nhóm", XinZhao="W đâm xa, làm chậm", Yasuo="Q dùng liên tục, lần thứ ba hất tung", Yone="Q dùng liên tục, lần thứ ba hất tung",
    Yorick="Q gây sát thương, hồi máu và gọi thêm ma", Yunara="Q cho tốc độ đánh và đạn lan sang người gần", Yuumi="Q bắn từ xa, là sát thương chính",
    Zaahen="Q chém hai lần và hồi máu", Zac="W nổ quanh người theo phần trăm máu địch, hồi nhanh", Zed="Q ném phi tiêu từ xa, bóng cũng ném theo",
    Zeri="Q chính là đòn bắn của tướng này", Ziggs="Q ném bom từ xa, hồi nhanh", Zilean="Q gắn bom, hai quả liên tiếp thì choáng",
    Zoe="Q bay càng xa càng đau", Zyra="Q gây sát thương từ xa và gọi cây bắn")
WHY_BUILD = {
    ("Kaisa", "ap"): "W bắn từ rất xa và ăn sức mạnh phép", ("KogMaw", "ap"): "E quét dài làm chậm cả nhóm, bắn từ xa",
    ("Lulu", "ap"): "Q bắn từ xa, làm chậm", ("Janna", "ap"): "Q hất tung và là sát thương chính", ("Maokai", "ap"): "E quăng chồi non từ xa",
    ("MissFortune", "ap"): "E phủ một vùng từ xa và làm chậm", ("Nasus", "ap"): "E phủ một vùng từ xa và giảm giáp",
    ("Nunu", "ap"): "W lăn cầu tuyết là sát thương lớn nhất", ("Rammus", "ap"): "Q lăn vào gây sát thương phép",
    ("Seraphine", "support"): "W che và hồi máu cho cả đội", ("Shaco", "ap"): "W là hộp hề, đặt nhiều thì địch khó vào",
    ("Shyvana", "ap"): "E là cầu lửa bắn từ xa", ("Shyvana", "tank"): "W cho lá chắn rồi nổ quanh người",
    ("Sona", "support"): "W hồi máu và che cho cả đội", ("Soraka", "ap"): "Q gây sát thương từ xa và tự hồi máu",
    ("Tristana", "ap"): "W nhảy vào gây sát thương phép cả nhóm", ("TwistedFate", "ad"): "E làm mỗi bốn phát bắn đau hơn và bắn nhanh hơn",
    ("Udyr", "ad"): "Q làm đòn đánh mạnh và nhanh hơn", ("Varus", "ap"): "W cộng sát thương phép theo phần trăm máu địch",
    ("Volibear", "ap"): "E gọi sét theo phần trăm máu địch từ xa"}

BUILDS = {"tank": "Đồ trâu (tank)", "ad": "Sát thương AD", "ap": "Phép AP", "support": "Hỗ trợ đồng đội"}
STYLE_BUILD = {"tank": "tank", "mage": "ap", "enchanter": "support", "support": "support"}
R_LEVELS = (6, 11, 16)
FREE_R = {"Elise", "Nidalee", "Karma", "Jayce"}   # có sẵn R cấp 1, không tốn điểm
LATE_FIX = 4    # chiêu lỡ nâng tới cấp này thì nâng nốt cho đầy rồi mới quay lại


def orders(champion_id):
    """{hướng đồ: thứ tự}; hướng None nghĩa là lên đồ nào cũng nâng như nhau."""
    order = ORDERS.get(champion_id)
    return order if isinstance(order, dict) else {None: order} if order else {}


def direction(style, tags):
    """Hướng đồ đang đi: theo các món đã mua (danh sách tags), chưa đủ hai món thì theo lối chơi thường của tướng."""
    count = {"ap": sum("SpellDamage" in t for t in tags),
             "ad": sum("SpellDamage" not in t and bool({"Damage", "CriticalStrike", "AttackSpeed"} & set(t)) for t in tags),
             "tank": sum(not {"SpellDamage", "Damage", "CriticalStrike"} & set(t) and
                         bool({"Health", "Armor", "SpellBlock"} & set(t)) for t in tags)}
    best = max(count, key=count.get)
    usual = STYLE_BUILD.get(style, "ad")
    if usual == "support" and best == "ap":  # đồ hỗ trợ cũng có sức mạnh phép, nhưng luôn kèm hồi năng lượng
        damage = sum("SpellDamage" in t and "ManaRegen" not in t for t in tags)
        return "ap" if damage >= 2 and damage > len(tags) / 2 else usual
    return best if count[best] >= 2 and count[best] > len(tags) / 2 else usual


def cap(champion_id, key, level, top):
    """Cấp cao nhất được phép nâng một chiêu ở cấp tướng này."""
    if key == "R" and champion_id != "Udyr":
        free = champion_id in FREE_R
        return min(top, free + sum(level >= need for need in R_LEVELS))
    return min(top, (level + 1) // 2 if level < 16 or top <= 5 else 6)


def choose(champion_id, order, level, ranks, tops):
    """Chiêu nên nâng khi có một điểm; None nếu không còn gì để nâng."""
    can = [k for k in "QWER" if ranks[k] < cap(champion_id, k, level, tops[k])]
    if "R" in can and champion_id != "Udyr":
        return "R"
    basics = [k for k in order if k in can]
    new = [k for k in basics if not ranks[k] and k in "QWE"]
    if new:
        return new[0]
    late = [k for k in basics if ranks[k] >= LATE_FIX and ranks[order[0]] <= 2]   # lỡ nâng gần đầy thì làm nốt
    return (late or basics or [None])[0]


def plan(champion_id, order, level, ranks=None, tops=None):
    """{now: chiêu nên bấm ngay (None nếu chưa có điểm), points, next: các chiêu kế tiếp, notes, off}."""
    tops = {**dict(Q=5, W=5, E=5, R=3), **(tops or {})}
    free = {k: int(k == "R" and champion_id in FREE_R) for k in "QWER"}

    def walk(ranks, points, start):
        """Nâng dần theo gợi ý, trả về (các chiêu đã chọn, cấp sau đó)."""
        ranks, picks = dict(ranks), []
        for level_now in ([start] * points if isinstance(start, int) else start):
            key = choose(champion_id, order, level_now, ranks, tops)
            if key is None:
                break
            ranks[key] += 1
            picks.append(key)
        return picks, ranks

    level = min(level, 18)
    if ranks is None:
        return {"now": None, "points": 0, "next": walk(free, 0, range(1, 19))[0], "notes": [], "ranks": None}
    ranks = {k: ranks.get(k) or 0 for k in "QWER"}
    used = sum(ranks.values()) - sum(free.values())
    points = max(0, level - used)
    ahead, after = walk(ranks, points, level)
    coming = walk(after, 0, range(level + 1, 19))[0]
    notes = []
    ideal = walk(free, 0, range(1, used + 1))[1]
    first = next((k for k in order if ranks[k] < tops[k]), None)
    wrong = [k for k in order if first and order.index(k) > order.index(first) and ranks[k] - ideal[k] >= 1 and ranks[k] > 1]
    if wrong:
        names = " và ".join(wrong)
        near = [k for k in wrong if LATE_FIX <= ranks[k] < tops[k] and ranks[first] <= 2]
        if near:
            notes.append(f"Bạn đã nâng {near[0]} gần đầy rồi thì cứ nâng nốt cho đầy, sau đó dồn vào {first}.")
        else:
            notes.append(f"Bạn đã lỡ nâng {names} sớm hơn cần. Điểm đã nâng không lấy lại được, nhưng không sao: "
                         f"từ giờ dồn vào {first} cho đầy rồi mới nâng chiêu khác.")
    missing = [k for k in "QWE" if not ranks[k]]
    if missing and level >= 3 and max(ranks.values()) > 1:
        notes.append(f"Chưa học {', '.join(missing)}. Nên có đủ ba chiêu trước rồi mới dồn điểm.")
    if points and ranks["R"] < cap(champion_id, "R", level, tops["R"]) and champion_id != "Udyr":
        notes.append("R đang nâng được. R luôn nâng trước các chiêu khác.")
    return {"now": ahead[0] if ahead else None, "points": len(ahead), "next": ahead + coming, "notes": notes, "ranks": ranks}
