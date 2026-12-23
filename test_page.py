"""Trang trong trận: mọi phần cùng nằm trên một trang và không có chữ nào bị cắt.

    python test_page.py              vài tướng, ba cỡ cửa sổ
    python test_page.py 1920x1010 0/6    một cỡ, mỗi 6 tướng lấy 1

Cửa sổ thử nằm ngoài màn hình và trong suốt, không đọc màn hình và không ghi nhật ký của app.
"""
import sys
import tempfile
import time
import tkinter as tk

import runlog
import viewer

SIZES = ("1920x1010", "1600x900", "1280x940")
SOME = ("Sejuani", "Hwei", "Nasus", "Yone", "Zaahen")
ME = {"items": ["3118", "1052"], "level": 9, "gold": 700, "time": 500}
ENEMIES = (("Samira", ["6676", "3111"]), ("Thresh", ["3084"]), ("Chogath", ["3084", "3121"]), ("Zac", ["3065"]), ("Fizz", ["4645", "3020"]))


def check(ok, name):
    if not ok:
        raise SystemExit(f"SAI: {name}")


def open_app(size):
    runlog.RunLog.__init__.__defaults__ = (tempfile.mkdtemp(),)
    viewer.App.work = viewer.App.fill_screen = lambda self: None  # không đọc màn hình, không phóng to
    viewer.App.place_window = lambda self: (setattr(self, "monitors", []), setattr(self, "spare", False),
                                            self.root.geometry(f"{size}+9000+9000"))
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.attributes("-alpha", 0)
    app = viewer.App(root, visible=True)
    root.report_callback_exception = lambda *error: sys.excepthook(*error) or errors.append(error)
    app.choose_game("aram")
    app.power.set()
    return app


errors = []


def settle(app, seconds=15):
    """Chờ trang tự chọn xong cỡ chữ: hai lần đo liên tiếp giống nhau và không còn bị cắt."""
    end, last = time.time() + seconds, None
    while time.time() < end:
        stop = time.time() + .45
        while time.time() < stop:
            app.root.update()
            time.sleep(.005)
        now = (app.page, app.resizing)
        if now == last and app.overflow() <= 1:
            return True
        last = now
    return False


def texts(widget):
    for child in widget.winfo_children():
        if child.winfo_class() == "Label" and child.cget("text"):
            yield child
        yield from texts(child)


def send(app, *events):
    for event in events:
        app.events.put(event)
    app.take_events()


def test_one_page(app, champion_id):
    champion = app.advisor.champions[champion_id]
    enemies = [{"champion": app.advisor.champions[i], "team": "CHAOS", "level": 9, "kda": [3, 4, 5], "items": items} for i, items in ENEMIES]
    advice = app.items.advise(champion, ME, enemies)
    advice.update(champion=champion_id, level=9, ranks=dict(Q=2, W=3, E=1, R=1))
    send(app, ("champion", champion), ("advice", advice))
    check(app.tabs.select() == str(app.main_tab), "vào trận thì mở trang trong trận")
    parts = {"owned", "play", "buys", "enemies"} | ({"skills"} if app.tabs.winfo_width() >= viewer.WIDE else set())
    for state in ("best", "offer"):
        if state == "offer":
            gold = [a for a in app.advisor.augments.values() if a["rarity"] == "gold"][:3]
            send(app, ("offer", {"augments": gold, "cards": 3}))
        fits = settle(app)
        check(set(app.parts) == parts | {state}, f"{champion_id}: thiếu phần trên trang: {sorted(app.parts)}")
        check(fits, f"{champion_id} {state}: chữ bị cắt, cần {app.overflow():.2f} lần chỗ đang có, cỡ {app.page[2]:.2f}")
        cut = [t.cget("text")[:40] for t in texts(app.main_tab) if t.winfo_reqwidth() > t.winfo_width() + 2]
        check(not cut, f"{champion_id} {state}: chữ bị cắt ngang {cut[:3]}")
    boxes = {name: part["box"].winfo_children() for name, part in app.parts.items()}
    send(app, ("closed", None))
    app.show()
    check(app.parts["buys"]["box"].winfo_children() != [] and "best" in app.parts, "chọn lõi xong thì hiện lại lõi hợp nhất")
    kept = app.parts["play"]["box"].winfo_children()
    app.show()
    check(app.parts["play"]["box"].winfo_children() == kept and boxes, "không có gì mới thì không vẽ lại")


def test_before_match(app):
    """Chọn tướng hiện trước; trận đang tải thì tự sang trang trong trận của tướng đang cầm."""
    send(app, ("state", {"key": "client", "text": "Đang ở client"}))
    send(app, ("lobby", {"bench": ["Ahri"], "team": ["Gragas"], "cards": [], "mine": "Gragas", "sure": True}))
    check(app.tabs.select() == str(app.pick_tab), "đang chọn tướng thì mở trang chọn tướng")
    send(app, ("state", {"key": "loading", "text": "Đang tải"}))
    check(app.tabs.select() == str(app.main_tab) and app.page[0] == "Gragas", "chờ vào trận thì xem trước tướng đang cầm")
    check(settle(app) and {"best", "play", "buys"} <= set(app.parts), "xem trước cũng đủ lõi, đồ, cách chơi")
    app.picks.teach("Ahri")
    check(app.page[0] == "Ahri", "xem trước tướng khác")
    app.turn_page()
    check(app.tabs.select() == str(app.pick_tab), "nút đổi trang")


def main():
    size = sys.argv[1] if len(sys.argv) > 1 else None
    part, of = map(int, sys.argv[2].split("/")) if len(sys.argv) > 2 else (0, 0)
    app = open_app(size or SIZES[0])
    ids = list(app.advisor.champions)[part::of] if of else SOME
    for shape in [size] if size else SIZES:
        app.root.geometry(f"{shape}+9000+9000")
        settle(app, 1)
        for champion_id in ids:
            test_one_page(app, champion_id)
        print(f"{shape}: {len(ids)} tướng, cỡ chữ {min(app.fitted.values()):.2f} tới {max(app.fitted.values()):.2f}")
        app.fitted.clear()
    test_before_match(app)
    check(not errors, "có lỗi lúc vẽ")
    app.close()
    print("Tất cả đều đạt")


if __name__ == "__main__":
    main()
