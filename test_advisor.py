"""Kiểm tra bộ chấm điểm. Chạy: python test_advisor.py

Các cặp "lõi hợp hơn" bên dưới là nhận định thông thường về lối chơi, dùng để bắt lỗi
luật chấm, không phải bằng chứng rằng lõi đó thắng nhiều hơn.
"""
import json
import random
import sys
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import numpy as np

import advisor as adv
import itemization
import skill_order
import runlog
import test_vision
import vision

BETTER = [  # tướng, lõi hợp hơn, lõi kém hợp hơn
    ("Yasuo", "It's Critical", "Big Brain"), ("Yasuo", "Dashing", "Witchful Thinking"),
    ("Jinx", "Dual Wield", "Archmage"), ("Jinx", "Critical Rhythm", "Celestial Body"),
    ("Vayne", "Deft", "Witchful Thinking"), ("Caitlyn", "Scopier Weapons", "Big Brain"),
    ("Lux", "Eureka", "Tap Dancer"), ("Lux", "Magic Missile", "It's Critical"),
    ("Veigar", "Stackosaurus Rex", "Deft"), ("Syndra", "Witchful Thinking", "Blunt Force"),
    ("Soraka", "All For You", "It's Critical"), ("Lulu", "Windspeaker's Blessing", "Tap Dancer"),
    ("Leona", "Courage of the Colossus", "Eureka"), ("Ornn", "Tank Engine", "It's Critical"),
    ("Dr. Mundo", "Goliath", "Glass Cannon"), ("Garen", "Spin To Win", "Witchful Thinking"),
    ("Zed", "Blunt Force", "Witchful Thinking"), ("Zed", "Dashing", "Group Hug"),
    ("Akali", "Dashing", "Draw Your Sword"), ("Heimerdinger", "Minionmancer", "It's Critical"),
]
BLOCKED = [("Garen", "Blue Barrier"), ("Lux", "Draw Your Sword", False), ("Lux", "Dashing"),
           ("Zed", "Group Hug"), ("Jinx", "Minionmancer"), ("Yasuo", "Draw Your Sword")]


def check(condition, message):
    global failures
    if not condition:
        failures += 1
        print("SAI:", message)


def test_rules(a):
    keys = {x["key"] for x in a.augments.values()}
    check(keys == set(a.rules), f"luật thiếu {keys - set(a.rules)}, thừa {set(a.rules) - keys}")
    for c in a.champions.values():
        profile = a.profile(c)
        check(a.shopping(c)[0], f"{c['name']} không có trang bị")
        check(set(profile) == set(adv.TRAITS), f"{c['name']} lệch danh sách đặc điểm")
        check(all(0 <= v <= 1 for v in profile.values()), f"{c['name']} có đặc điểm ngoài 0-1")
        for r in a.rank(c, a.augments.values()):
            check(0 <= r["score"] <= 100 and r["reasons"], f"{c['name']} / {r['name']}")


def test_opinions(a):
    for name, good, bad in BETTER:
        ranking = a.rank(a.champion(name), [a.augment(bad), a.augment(good)])
        check(ranking[0]["id"] == a.augment(good)["id"] and ranking[0]["score"] > ranking[1]["score"],
              f"{name}: {[(r['name'], r['score']) for r in ranking]}")
    for name, augment, *expected in BLOCKED:
        blocked = a.score(a.champion(name), a.augment(augment))["score"] == adv.BLOCKED_SCORE
        check(blocked == (expected[0] if expected else True), f"điều kiện bắt buộc: {name} / {augment}")


def test_new_augment(a):
    fake = {**next(iter(a.augments.values())), "key": "LoiMoi"}
    check(a.score(a.champion("Yasuo"), fake)["score"] is None, "lõi chưa có luật")
    ranking = a.rank(a.champion("Yasuo"), [fake, a.augment("Big Brain")])
    check(ranking[-1]["score"] is None, "lõi chưa chấm phải xếp cuối")


class FakeGame:
    """Đóng vai Live Client Data API của game với một chế độ cho trước."""

    def __init__(self, mode, champion="MonkeyKing", time=60, items=(), gold=0, enemies=(), ranks=None):
        def player(name, champion, team, items=(), kda=(0, 0, 0), level=11):
            return {"riotId": name, "rawChampionName": f"game_character_displayname_{champion}",
                    "team": team, "level": level, "scores": dict(zip(("kills", "deaths", "assists"), kda)),
                    "items": [{"itemID": int(i), "count": 1} for i in items]}
        body = json.dumps({
            "gameData": {"gameMode": mode, "mapNumber": 12, "gameTime": time}, "activePlayer": {
                "riotId": "Tôi#VN2", "currentGold": gold,
                **({"abilities": {k: {"abilityLevel": n} for k, n in zip("QWER", ranks)}} if ranks else {})},
            "allPlayers": [
                player("Bạn#VN2", "Lux", "ORDER"), player("Tôi#VN2", champion, "ORDER", items),
                *(player(f"Địch{n}#VN2", c, "CHAOS", i.split(), k)
                  for n, (c, i, k) in enumerate(enemies))],
        }).encode()

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_):
                pass
        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self.url

    def __exit__(self, *_):
        self.server.shutdown()


def fake_screen(a, names):
    with vision.open_db() as db:
        rows = [db.execute("SELECT * FROM entity WHERE kind = 'augment' AND id = ?",
                           (a.augment(n)["id"],)).fetchone() for n in names]
        backgrounds = [r[0] for r in db.execute("SELECT icon FROM entity WHERE kind = 'champion'")]
    return rows, test_vision.augment_screen(rows, backgrounds, random.Random(5))


def test_whole_flow(a):
    """API giả + màn hình giả, qua từng chế độ game."""
    rows, offer = fake_screen(a, ("Goliath", "Eureka", "Tap Dancer"))
    next_rows, next_offer = fake_screen(a, ("It's Critical", "Big Brain", "Recursion"))
    screens = {"now": offer}
    original, vision.grab = vision.grab, lambda *_, **__: screens["now"]
    with tempfile.TemporaryDirectory() as folder:
        watcher = adv.Watcher(a, runlog.RunLog(folder))
        with FakeGame("KIWI") as watcher.api:
            started = watcher.step()
            first = dict(started)
            check(first["champion"]["id"] == "MonkeyKing" and first["state"]["key"] == "aram",
                  f"nhận ARAM Hỗn Loạn và tướng: {list(first)}")
            second = first
            check("offer" in first, "đọc đủ ba thẻ thì báo ngay lần đầu")
            check([x["id"] for x in second["offer"]["augments"]] == [r["id"] for r in rows]
                  and second["offer"]["cards"] == 3, "lần hai báo đủ ba lõi")
            check(watcher.step() == [], "màn hình không đổi thì không báo lại")
            screens["now"] = np.full_like(offer, 90)
            watcher.last_seen = adv.time.monotonic()  # máy bận thì lần đọc trước có thể đã lâu
            check(watcher.step() == [] and not watcher.busy, "vừa mất bảng thì chưa vội báo đóng")
            watcher.last_seen -= 5
            check(watcher.step() == [("closed", None)], "mất bảng lâu thì báo đã đóng")
            check(watcher.step(force=True) == [("nothing", None)], "đọc lại mà không có bảng")
            screens["now"] = next_offer
            events = dict(watcher.step())
            check([x["id"] for x in events["offer"]["augments"]] == [r["id"] for r in next_rows],
                  "lần chọn thứ hai phải thay lần đầu")
            screens["now"] = np.roll(next_offer, 60, axis=0)  # bảng nằm lệch chỗ quen thuộc
            watcher.reset()
            check("offer" not in dict(watcher.step()), "lệch 60 px thì dải quen thuộc đọc hụt")
            watcher.reset()
            check("offer" in dict(watcher.step(force=True)), "Đọc lại phải dò được cả màn hình")
            watcher.reset()
            watcher.step()
            screens["now"] = np.zeros_like(offer)
            check(dict(watcher.step())["state"]["key"] == "black", "ảnh đen phải nhắc Borderless")
        screens["now"] = offer
        for mode, key in (("TFT", "tft"), ("CLASSIC", "unsupported"), ("CHERRY", "unsupported")):
            with FakeGame(mode) as watcher.api:
                watcher.game = None
                events = dict(watcher.step())
                check(events["state"]["key"] == key and "offer" not in events, f"chế độ {mode}")
        with FakeGame("KIWI", time=.04) as watcher.api:
            watcher.game = None
            events = watcher.step() + watcher.step()
            check([k for k, _ in events] == ["state"]
                  and events[0][1]["key"] == "loading_match", f"màn hình tải: {events}")
        watcher.api, watcher.game = "http://127.0.0.1:9", None
        check(dict(watcher.step())["state"]["key"] in ("no_game", "client", "loading"), "không có trận")
        for mode, chosen, key in (("TFT", "aram", "wrong_game"), ("KIWI", "tft", "wrong_game"), ("TFT", "tft", "tft")):
            with FakeGame(mode) as watcher.api:
                watcher.reset()
                watcher.expected = chosen
                events = dict(watcher.step())
                check(list(events) == ["state"] and events["state"]["key"] == key, f"chọn {chosen}, game là {mode}")
        watcher.expected = None
        lines = next(Path(folder).glob("*.jsonl")).read_text(encoding="utf-8")
        check('"kind": "offer"' in lines and "VN2" not in lines, "nhật ký có lõi, không có tên người chơi")
        check(len(list((Path(folder) / "frames").glob("*-offer.jpg"))) >= 1, "lưu ảnh lúc đọc được")
    vision.grab = original
    print(adv.show(a.champion("Wukong"), a.rank(a.champion("Wukong"), second["offer"]["augments"])))


HEALING = [("Soraka", "6617 3158", (1, 3, 15)), ("Vladimir", "4633 3020 3089", (9, 3, 4)),
           ("Aatrox", "6610 3047", (6, 4, 5)), ("Ashe", "3031 3006", (4, 6, 6)),
           ("Leona", "3068 3047", (1, 7, 12))]
MAGES = [("Lux", "6655 3020 4645", (9, 3, 9)), ("Syndra", "6655 3020 3089", (9, 3, 9)),
         ("Brand", "6653 3020 3116", (9, 3, 9)), ("Ahri", "6655 3020", (9, 3, 9)),
         ("Lulu", "3504", (0, 3, 9))]
SHOOTERS = [("Jinx", "3031 3006", (5, 3, 4)), ("Caitlyn", "3031 3006", (5, 3, 4)),
            ("Yasuo", "3046 3006", (5, 3, 4)), ("Zed", "3142", (5, 3, 4)), ("Ashe", "3085", (5, 3, 4))]
ARMORED = [("Ornn", "3084 3075 3047 6665", (2, 3, 9)), ("Malphite", "3068 3110 3047", (5, 3, 9)),
           ("Sion", "3084 3143 3047", (3, 5, 9)), ("Jinx", "3031 3006 3085", (12, 3, 4)),
           ("Zed", "3142 6699", (6, 6, 4))]


def test_items(a):
    """Gợi ý đồ phải đổi theo đội địch; dữ liệu đi qua API giả như trong trận thật."""
    advisor = itemization.ItemAdvisor(a)

    def advise(champion, enemies, items="", gold=0):
        with FakeGame("KIWI", champion, items=items.split(), gold=gold, enemies=enemies) as url:
            game = adv.live_game(a, url)
        check(len(game["enemies"]) == len(enemies), "chỉ lấy đội địch, không lấy đồng đội")
        result = advisor.advise(game["champion"], game["me"], game["enemies"])
        return result, [b["id"] for b in result["buys"]]
    result, buys = advise("Malzahar", HEALING, "1056", 1400)
    check(buys[0] == "3165", f"địch hồi máu thì ưu tiên Vết Thương Sâu: {buys}")
    check(result["buys"][0]["note"].startswith("Mua trước"), "thiếu tiền thì gợi ý mảnh ghép")
    check([(s["id"], s["now"]) for s in result["sells"]] == [("1056", False)], "Nhẫn Doran bán sau")
    check(result["team"]["enemies"][0]["id"] == "Vladimir", "mối đe dọa lớn nhất")
    check("3165" not in advise("Malzahar", MAGES)[1], "địch không hồi máu thì không cần")
    result, buys = advise("Malzahar", ARMORED, "6653 3020 3165 3116 3157 3089", 3200)
    check(not buys and result["sells"][0]["id"] == "3165" and result["sells"][0]["now"],
          f"đủ đồ thì khuyên đổi món hết tác dụng: {result['sells']}")
    result, buys = advise("Malzahar", ARMORED, "3165 6653 3157 3020", 0)
    check(not {s["to"] for s in result["sells"]} & set(buys), "không khuyên bán để đổi lấy món sắp mua")
    check("3111" in advise("Ornn", MAGES)[1] and "3047" in advise("Ornn", SHOOTERS)[1], "đổi giày theo địch")
    check("3036" in advise("Jinx", ARMORED)[1], "địch nhiều giáp thì cần xuyên giáp")
    no_boots_res = advisor.advise(a.champion("Malzahar"), None, (), no_boots=True)
    no_boots_ids = [b["id"] for b in no_boots_res["buys"]]
    check(len(no_boots_ids) == 6 and not any(advisor.is_boots(i) for i in no_boots_ids)
          and no_boots_res["extra"] is None, f"chế độ không lên giày phải cho 6 món không giày: {no_boots_ids}")
    with_boots_res = advisor.advise(a.champion("Malzahar"), None, (), no_boots=False)
    check(with_boots_res["extra"] is not None
          and with_boots_res["extra"]["id"] not in [b["id"] for b in with_boots_res["buys"]]
          and not advisor.is_boots(with_boots_res["extra"]["id"]),
          f"khi còn giày phải gợi ý thêm 1 món thay thế: {with_boots_res['extra']}")
    sell_boots_res = advisor.advise(a.champion("Malzahar"),
                                    {"items": ["3020", "6653", "3157", "3089", "4645"], "gold": 3200, "level": 18},
                                    (), no_boots=True)
    check(any(s["id"] == "3020" and s["to"] for s in sell_boots_res["sells"]),
          f"bật không lên giày khi đã có giày phải khuyên bán giày đổi món thứ 6: {sell_boots_res['sells']}")
    # Chấm đồ đang mang, kể cả khi mua nhầm hoặc app mở lại giữa trận.
    def bag(items, time, gold=0, level=18, champion="Brand", enemies=ARMORED):
        with FakeGame("KIWI", champion, time=time, items=items.split(), gold=gold, enemies=enemies) as url:
            game = adv.live_game(a, url)
        game["me"]["level"] = level
        found = advisor.advise(game["champion"], game["me"], game["enemies"])
        return found, {b["id"]: b for b in found["bag"]}, {s["id"]: s for s in found["sells"]}
    found, graded, selling = bag("3031 6653 1052 2052", 400, 500, 9)
    check(graded["3031"]["level"] == "Không hợp" and "mua nhầm" in selling["3031"]["reason"], f"Brand mua Vô Cực Kiếm: {graded}")
    check(graded["6653"]["level"] == "Hợp" and not found["late"], "món đúng thì chấm Hợp")
    check("2052" not in graded and len(found["owned"]) == 3, "Bánh Quy Poro không chiếm ô đồ")
    late = "6653 3116 3165 3135 3089 3020"
    found, graded, selling = bag(late, 1100, 9000)
    check(found["late"] and "3020" in selling and selling["3020"]["now"], f"cuối trận đủ 5 món thì bán giày: {selling}")
    check(not advisor.is_boots(selling["3020"]["to"]) and selling["3020"]["to"] not in late, "đổi giày lấy món lớn chưa có")
    check(not bag(late, 1100, 0)[2]["3020"]["now"], "chưa đủ tiền thì chưa bán giày")
    check("3020" not in bag(late, 500, 9000, 12)[2], "giữa trận thì giữ giày")
    check("3111" not in bag(late.replace("3020", "3111"), 1100, 9000, enemies=MAGES)[2],
          "Giày Thủy Ngân đang khắc đội địch thì giữ")
    for name in ("Garen", "Jinx", "Zed", "Soraka", "Ornn", "Brand"):  # đồ app tự gợi ý thì không được chê
        plan = [b["id"] for b in advisor.advise(a.champion(name), None, ())["buys"]]
        rated = advisor.advise(a.champion(name), {"items": plan, "gold": 0, "level": 10, "time": 300}, ())["bag"]
        check(all(b["level"] != "Không hợp" for b in rated), f"{name}: {[(b['name'], b['level']) for b in rated]}")
    shield_enemies = [
        {"champion": a.champion("Darius"), "level": 18, "kda": (5, 2, 3), "items": ["3053", "3156"]},
        {"champion": a.champion("Jinx"), "level": 18, "kda": (4, 3, 2), "items": ["6673", "3031"]},
        {"champion": a.champion("Syndra"), "level": 18, "kda": (3, 2, 4), "items": ["3040", "3089"]},
    ]
    zed_vs_shields = advisor.advise(a.champion("Zed"), None, shield_enemies)
    check(all(e["shielder"] for e in zed_vs_shields["team"]["enemies"])
          and "6695" in [b["id"] for b in zed_vs_shields["buys"]],
          f"địch lên đồ tạo lá chắn phải nhận diện và gợi ý Kiếm Ác Xà: {zed_vs_shields['buys']}")
    for champion in a.champions.values():  # mọi tướng đều có đủ gợi ý, không trùng nhóm
        for enemies in ((), [{"champion": a.champion(n), "level": 18, "kda": k, "items": i.split()}
                             for n, i, k in ARMORED]):
            ids = [b["id"] for b in advisor.advise(champion, None, enemies)["buys"]]
            check(len(ids) == len(set(ids)) == 6, f"{champion['id']}: đủ sáu món khác nhau {ids}")
            check(all(len(g & set(ids)) < 2 for g in itemization.EXCLUSIVE), f"{champion['id']}: trùng nhóm {ids}")


def test_skill_order(a):
    """Thứ tự nâng chiêu: tướng nào cũng có, tuân theo luật nâng của game, và tính lại khi lỡ nâng sai."""
    items = itemization.ItemAdvisor(a)
    check(set(a.champions) == set(skill_order.ORDERS) == set(skill_order.WHY), "thiếu hoặc thừa tướng")
    for cid in a.champions:
        tops = {s["key"]: s["maxrank"] for s in items.skills[cid] if s.get("maxrank")}
        for build, order in skill_order.orders(cid).items():
            check(sorted(order) == sorted("QWER" if cid == "Udyr" else "QWE"), f"{cid} thứ tự lạ: {order}")
            check(build is None or build in skill_order.BUILDS, f"{cid} hướng đồ lạ: {build}")
            steps = skill_order.plan(cid, order, 1, None, tops)["next"]
            check(len(steps) == 18, f"{cid} {build}: chỉ có {len(steps)} bước")
            if cid != "Udyr":
                check(set(steps[:3]) == set("QWE"), f"{cid}: ba điểm đầu phải đủ Q W E")
                check(all(steps[n - 1] == "R" for n in (6, 11, 16)) or cid == "Jayce", f"{cid}: R phải ở 6, 11, 16")
    check(not [k for k in skill_order.WHY_BUILD if k[1] not in skill_order.orders(k[0])], "lý do cho hướng không có")

    def plan(order, level, q, w, e, r):
        return skill_order.plan("Lux", order, level, dict(Q=q, W=w, E=e, R=r))
    lost = plan("EQW", 7, 1, 3, 1, 1)
    check(lost["now"] == "E" and "lỡ nâng W" in lost["notes"][0], f"lỡ nâng W: {lost}")
    check(plan("EQW", 6, 1, 1, 3, 0)["now"] == "R", "có R thì nâng R trước")
    check(plan("EQW", 9, 1, 4, 1, 1)["now"] == "E" or plan("EQW", 9, 1, 4, 1, 1)["now"] == "W", "gần đầy")
    check(plan("EQW", 7, 1, 1, 4, 1)["now"] is None, "hết điểm thì không bảo nâng ngay")
    check(plan("EQW", 18, 5, 5, 5, 3)["next"] == [], "đầy cả rồi")
    check(len(plan("EQW", 3, 0, 0, 0, 0)["next"]) == 18 and plan("EQW", 3, 0, 0, 0, 0)["points"] == 3, "đầu trận 3 điểm")
    check(skill_order.direction("mage", [["Health", "Armor"], ["Health", "SpellBlock"]]) == "tank", "đi đồ trâu")
    check(skill_order.direction("marksman", [["SpellDamage"], ["SpellDamage"]]) == "ap", "đi đồ phép")
    care, burst = ["SpellDamage", "ManaRegen"], ["SpellDamage"]
    check(skill_order.direction("enchanter", [care, care, burst]) == "support", "đồ hỗ trợ có phép vẫn là hỗ trợ")
    check(skill_order.direction("enchanter", [burst, burst, care]) == "ap", "tướng hỗ trợ lên đồ phép thật")
    with FakeGame("KIWI", "Lux", enemies=MAGES, ranks=(1, 1, 1, 0)) as url:
        check(adv.live_game(a, url)["me"]["ranks"] == dict(Q=1, W=1, E=1, R=0), "đọc cấp chiêu từ game")
    with FakeGame("KIWI", "Lux", enemies=MAGES) as url:
        check(adv.live_game(a, url)["me"]["ranks"] is None, "game không báo cấp chiêu thì để trống")


def test_cover(_):
    """Cửa sổ nằm trên game phải bị bôi đen, phần còn lại giữ nguyên."""
    image = vision.screen.Image.new("RGB", (100, 100), "white")
    region = {"left": -200, "top": 50}
    part = vision.screen.cover(image, region, [
        {"left": -250, "top": 0, "width": 100, "height": 100},
        {"left": 500, "top": 0, "width": 50, "height": 50}])
    check(part == .25 and image.getpixel((10, 10)) == (0, 0, 0)
          and image.getpixel((60, 60)) == (255, 255, 255), f"bôi đen phần bị che: {part}")


def test_mcp(_):
    """Chạy MCP server thật qua stdio, đúng như cấu hình trong .mcp.json."""
    import asyncio

    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    config = json.loads(Path(".mcp.json").read_text(encoding="utf-8"))["mcpServers"]["lol-agent"]

    async def talk():
        async with stdio_client(StdioServerParameters(**config)) as pipes, ClientSession(*pipes) as s:
            await s.initialize()
            names = {t.name for t in (await s.list_tools()).tools}
            check(names == {"app_status", "recent_events", "list_frames", "get_frame", "view_game"},
                  f"công cụ MCP: {names}")
            status = json.loads((await s.call_tool("app_status", {})).content[0].text)
            check("power" in status, "app_status")
            if status["power"] != "on":
                check((await s.call_tool("view_game", {})).isError, "app tắt thì không được chụp")
            check((await s.call_tool("get_frame", {"name": "../state.json"})).isError, "tên ảnh lạ")
    asyncio.run(talk())


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    failures = 0
    instance = adv.Advisor()
    for test in (test_rules, test_opinions, test_new_augment, test_whole_flow, test_items, test_skill_order, test_cover, test_mcp):
        test(instance)
    print("Có lỗi: " + str(failures) if failures else "Tất cả đều đạt.")
    sys.exit(bool(failures))
