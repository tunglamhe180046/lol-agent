"""App LoL Agent: chọn ARAM hoặc TFT rồi bật. ARAM: xếp hạng lõi, gợi ý đồ theo đội địch.
TFT: kế hoạch đội hình lập trước trận và sổ lõi (tft_view.py).

    python viewer.py            (hoặc nhấp đúp xem-man-hinh.bat)

Tự mở ở màn hình phụ nếu có. Cửa sổ này tự ẩn khỏi mọi ảnh chụp màn hình, để không
che game và không tự đọc lại chính nó; thêm --visible nếu muốn chụp được nó.
"""
import argparse
import queue
import sys
import threading
import time
import traceback
import tkinter as tk
from ctypes import wintypes
from tkinter import ttk

from PIL import Image, ImageTk

import advisor as adv
import basics
import champion_pick
import champion_pick_view
import guide_view
import itemization
import runlog
import screen
import tft_review_view
import tft_view
import vision

BG, CARD, LINE = "#12161f", "#1c2230", "#2c3547"
TEXT, MUTED = "#eef1f6", "#9aa5b8"
RARITY_COLOR = {"silver": "#c3ccd8", "gold": "#e8b94a", "prismatic": "#c79bff"}
LEVEL_COLOR = {"Chưa chấm": MUTED, "Rất hợp": "#4fd08a", "Hợp": "#9bd45f", "Tạm": "#e6c35a", "Không hợp": "#ef7d72"}
FONT = "Segoe UI"

AUTO = "Tự nhận từ game"
GAME = "Cửa sổ game"
ACTIVE = "Màn hình đang dùng"
WDA_EXCLUDEFROMCAPTURE = 0x11
REDRAW_SECONDS = 3
ZOOM_MIN, ZOOM_MAX, ZOOM_STEP = .75, 1.5, .05   # cỡ chữ trang trong trận, tự chọn cho vừa cửa sổ
WIDE = 1500  # cửa sổ rộng từ chừng này thì có thêm cột mô tả chiêu
OFF_TEXT = "App đang tắt, không xem màn hình. Vào game rồi bấm nút Đang tắt để bật."
CHOOSE_TEXT = "Chọn game trước khi bật: ARAM hoặc TFT."
GAMES = {"aram": "ARAM", "tft": "TFT"}


screen.user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
screen.user32.GetAncestor.restype = wintypes.HWND


class App:
    colors = {"bg": BG, "card": CARD, "line": LINE, "text": TEXT, "muted": MUTED}
    level_color, font = LEVEL_COLOR, FONT

    def __init__(self, root, visible=False):
        self.root = root
        self.game = None        # "aram" hoặc "tft", người dùng chọn trước khi bật
        self.tft = tft_view.TftScreen(self)
        self.review = tft_review_view.ReviewScreen(self)
        self.advisor = adv.Advisor()
        self.items = itemization.ItemAdvisor(self.advisor)
        self.advice = None      # gợi ý đồ mới nhất từ trận đang chơi
        self.no_boots_flag = False
        self.no_boots = tk.BooleanVar(value=False)
        self.manual_me_items = None
        self.manual_enemies = None
        self.events = queue.Queue()
        self.closing = threading.Event()
        self.power = threading.Event()  # công tắc, mặc định tắt
        self.state_text = None
        self.offer_open = False
        self.zoom = 1           # hệ số cỡ chữ và hình lúc đang vẽ trang trong trận
        self.fitted = {}        # hệ số vừa khít đã tìm được cho từng kiểu trang
        self.page, self.parts = None, {}  # khung trang đang vẽ; từng phần của trang và dữ liệu đã vẽ
        self.stale, self.drawn = False, 0  # có gợi ý mới chưa vẽ; lần vẽ gần nhất
        self.best = {}          # lõi hợp nhất theo tướng, tính một lần
        self.again = threading.Event()  # người dùng bấm Đọc lại
        self.wake = threading.Event()   # đánh thức luồng đọc ngay, khỏi chờ hết nhịp
        self.log = runlog.RunLog()
        root.report_callback_exception = lambda *error: self.log.event(
            "error", where="giao diện", detail="".join(traceback.format_exception(*error))[-1500:])
        self.offer = None       # (các lõi đang chào, giờ đọc được)
        self.detected = None    # tướng nhận từ game
        self.images = {}
        self.resizing, self.size = None, None

        root.title("LoL Agent")
        root.configure(bg=BG)
        root.minsize(1120, 700)
        self.place_window()
        self.style()
        self.build_toolbar()
        self.status = tk.Label(root, bg=BG, fg=MUTED, font=(FONT, 11), anchor="w", padx=16, pady=8,
                               text=CHOOSE_TEXT)
        self.status.pack(side="bottom", fill="x")
        self.tabs = ttk.Notebook(root, style="Bare.TNotebook")  # ARAM chỉ có một trang, không cần hàng tab
        self.tabs.pack(fill="both", expand=True, padx=12)
        self.pick_tab, self.main_tab, self.screen_tab, self.review_tab = (
            tk.Frame(self.tabs, bg=BG) for _ in range(4))
        self.tabs.add(self.main_tab, text="Trong trận")
        self.tabs.add(self.screen_tab, text="Xem màn hình")
        self.build_screen_tab()
        self.review.build(self.review_tab)
        self.picks = None
        self.guide = guide_view.GuideScreen(self)
        self.picks = champion_pick_view.PickScreen(self, self.pick_tab)

        self.show()
        root.update()
        root.deiconify()  # có trình khởi chạy mở cửa sổ ở dạng thu nhỏ
        self.fill_screen()
        self.tabs.bind("<<NotebookTabChanged>>", lambda _: self.paint_pages())
        self.tabs.bind("<Configure>", self.resized)
        root.bind("<F11>", lambda _: self.full_screen())
        root.bind("<Escape>", lambda _: self.full_screen(False))
        if not visible:
            self.hide_from_capture()
        root.protocol("WM_DELETE_WINDOW", self.close)
        threading.Thread(target=self.work, daemon=True).start()
        self.poll()
        self.preview_tick()

    # ---- Khung chung ----

    def place_window(self):
        monitors = screen.list_monitors()
        # Không đè lên game: chọn màn hình không có game; chưa mở game thì ưu tiên màn hình phụ.
        busy = {w["monitor"] for w in screen.list_windows(monitors) if w["process"] == adv.GAME_PROCESS}
        target = min(monitors, key=lambda m: (m["id"] in busy, m["primary"]))
        width, height = min(1280, target["width"] - 80), min(940, target["height"] - 110)
        left = target["left"] + (target["width"] - width) // 2
        top = target["top"] + (target["height"] - height) // 5
        # Màn hình bên trái có tọa độ âm. Tk cần "+-1600"; "-1600" lại là tính từ mép phải.
        self.root.geometry(f"{width}x{height}+{left}+{top}")
        self.monitors, self.spare = monitors, target["id"] not in busy and len(monitors) > 1

    def fill_screen(self):
        """Có màn hình trống riêng thì phóng to hết cỡ, để mọi thứ nằm trên một trang."""
        if self.spare:
            self.root.state("zoomed")

    def full_screen(self, on=None):
        on = not self.root.attributes("-fullscreen") if on is None else on
        if on == bool(self.root.attributes("-fullscreen")):
            return
        x, y = self.root.winfo_rootx() + self.root.winfo_width() // 2, self.root.winfo_rooty() + 40
        self.root.attributes("-fullscreen", on)
        if on:  # Tk luôn phóng ra màn hình chính, tức là đè lên game, nên đưa về đúng màn hình đang đứng
            here = next((m for m in screen.list_monitors() if 0 <= x - m["left"] < m["width"] and 0 <= y - m["top"] < m["height"]), None)
            if here:
                self.root.update_idletasks()
                screen.user32.SetWindowPos(wintypes.HWND(screen.user32.GetAncestor(self.root.winfo_id(), 2)), None, here["left"],
                                           here["top"], here["width"], here["height"], 0x14)  # giữ thứ tự cửa sổ
        self.full_button.config(text="Thu nhỏ" if on else "Toàn màn hình")

    def resized(self, _):
        """Đổi cỡ cửa sổ xong thì vẽ lại cho vừa; đang kéo thì chờ kéo xong."""
        if self.resizing:
            self.root.after_cancel(self.resizing)
        self.resizing = self.root.after(200, self.after_resize)

    def after_resize(self):
        self.resizing = None
        size = (self.tabs.winfo_width(), self.tabs.winfo_height())
        if size != self.size:
            self.size = size
            self.show()

    def style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", bordercolor=LINE, lightcolor=BG, darkcolor=BG, focuscolor=BG)
        style.configure("TNotebook", background=BG, borderwidth=0, bordercolor=BG,
                        tabmargins=(0, 0, 0, 0))
        style.configure("TNotebook.Tab", background=BG, foreground=MUTED, font=(FONT, 12),
                        padding=(16, 8), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", TEXT)],
                  padding=[("selected", (16, 8))], expand=[("selected", (0, 0, 0, 0))],
                  lightcolor=[("selected", CARD)])
        style.layout("Bare.TNotebook.Tab", [])  # không vẽ hàng tab
        style.configure("Bare.TNotebook", background=BG, borderwidth=0, bordercolor=BG, tabmargins=0)
        style.configure("TCombobox", fieldbackground=CARD, background=LINE, foreground=TEXT,
                        arrowcolor=TEXT, bordercolor=LINE, insertcolor=TEXT, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", CARD)], foreground=[("readonly", TEXT)])
        for option, value in (("background", CARD), ("foreground", TEXT), ("font", (FONT, 11))):
            self.root.option_add(f"*TCombobox*Listbox.{option}", value)

    def build_toolbar(self):
        bar = tk.Frame(self.root, bg=BG, padx=16, pady=12)
        bar.pack(fill="x")
        self.switch = tk.Button(bar, command=self.toggle, font=(FONT, 13, "bold"), width=10,
                                relief="flat", cursor="hand2", pady=4)
        self.switch.pack(side="right")
        self.reset_button = tk.Button(bar, text="Đọc lại", command=self.reset, relief="flat",
                                      font=(FONT, 13, "bold"), width=8, cursor="hand2", pady=4,
                                      bg="#2b6cb0", fg="white", activebackground="#2b6cb0",
                                      activeforeground="white", disabledforeground=MUTED)
        self.reset_button.pack(side="right", padx=10)
        self.full_button = tk.Button(bar, text="Toàn màn hình", command=self.full_screen, relief="flat", bg=CARD, fg=TEXT,
                                     activebackground=LINE, activeforeground=TEXT, font=(FONT, 11), cursor="hand2", pady=6)
        self.full_button.pack(side="right")
        self.game_buttons = {}
        for key, name in GAMES.items():
            button = tk.Button(bar, text=name, command=lambda k=key: self.choose_game(k), relief="flat",
                               font=(FONT, 13, "bold"), width=6, cursor="hand2", pady=4)
            button.pack(side="left", padx=(0, 6))
            self.game_buttons[key] = button
        self.bars = {key: tk.Frame(bar, bg=BG) for key in GAMES}
        self.tft.build_toolbar(self.bars["tft"])
        self.paint_switch()
        bar = self.bars["aram"]
        self.page_button, self.watch_button = (
            tk.Button(bar, command=command, relief="flat", bg=CARD, fg=TEXT, activebackground=LINE, activeforeground=TEXT,
                      font=(FONT, 11), cursor="hand2", pady=6) for command in (self.turn_page, self.watch_screen))
        self.page_button.pack(side="left", padx=(0, 16))
        self.label(bar, "Tướng", 11, MUTED).pack(side="left")
        self.names = sorted(c["name"] for c in self.advisor.champions.values())
        self.choice = tk.StringVar(value=AUTO)
        self.picker = ttk.Combobox(bar, textvariable=self.choice, values=[AUTO, *self.names],
                                   width=17, font=(FONT, 12))
        self.picker.pack(side="left", padx=(8, 16))
        self.picker.bind("<KeyRelease>", self.filter_names)
        self.picker.bind("<Return>", self.pick)
        self.picker.bind("<<ComboboxSelected>>", self.pick)
        self.picker.bind("<FocusIn>", lambda _: self.picker.selection_range(0, "end"))

        self.label(bar, "Đọc từ", 11, MUTED).pack(side="left")
        self.sources = {GAME: {"window": adv.GAME_PROCESS}, ACTIVE: {}}
        for m in self.monitors:
            name = f"Màn hình {m['id']}{' (chính)' if m['primary'] else ''}"
            self.sources[name] = {"monitor": m["id"]}
        self.source = tk.StringVar(value=GAME)
        ttk.Combobox(bar, textvariable=self.source, values=list(self.sources), state="readonly",
                     width=17, font=(FONT, 12)).pack(side="left", padx=8)
        self.watch_button.pack(side="left")
        # Luồng đọc màn hình không được chạm vào biến của Tk, nên giữ bản sao thường.
        self.fixed, self.where = None, self.sources[GAME]
        self.source.trace_add("write", lambda *_: setattr(
            self, "where", self.sources[self.source.get()]))

    # ---- Đổi trang ARAM: chọn tướng trước trận, còn trong trận thì mọi thứ ở một trang ----

    def open_match(self):
        self.tabs.select(self.main_tab)
        self.show()

    def turn_page(self):
        if self.tabs.select() == str(self.main_tab):
            self.tabs.select(self.pick_tab)
        else:
            self.open_match()

    def watch_screen(self):
        if self.tabs.select() == str(self.screen_tab):
            self.open_match()
        else:
            self.tabs.select(self.screen_tab)

    def paint_pages(self):
        now = self.tabs.select()
        self.page_button.config(text="Chọn tướng" if now == str(self.main_tab) else "Trang trong trận")
        self.watch_button.config(text="Đóng" if now == str(self.screen_tab) else "Xem thử")

    def face(self, size, bold=False):
        return FONT, round(size * self.zoom), "bold" if bold else "normal"

    def label(self, parent, text, size, color=TEXT, bold=False, **options):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color, font=self.face(size, bold), **options)

    def icon(self, path, size, bright=False):
        size = round(size * self.zoom)
        key = (path, size, bright)
        if key not in self.images:
            try:
                image = Image.open(vision.ICONS / path).convert("RGBA").resize((size, size))
                if bright:  # hình lõi là nét mảnh trên nền trong, thu nhỏ thì tối đi
                    image = Image.alpha_composite(Image.new("RGBA", image.size, "#000000"), image)
                    image = image.point(lambda v: min(255, int((v / 255) ** .55 * 255 * 1.15)))
            except (OSError, TypeError):
                image = Image.new("RGBA", (size, size), LINE)
            self.images[key] = ImageTk.PhotoImage(image)
        return self.images[key]

    def hide_from_capture(self):
        user32 = screen.user32
        user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.SetWindowDisplayAffinity(
            user32.GetAncestor(self.root.winfo_id(), 2), WDA_EXCLUDEFROMCAPTURE)

    def paint_switch(self):
        on = self.power.is_set()
        for key, button in self.game_buttons.items():
            shade = "#2b6cb0" if key == self.game else CARD
            button.config(bg=shade, fg="white", activebackground=shade, activeforeground="white")
        self.switch.config(state="normal" if self.game else "disabled", disabledforeground=MUTED)
        reading = on and self.game == "aram"  # TFT không đọc màn hình nên không có gì để đọc lại
        color = "#2f9e63" if on else "#4a556b"
        self.switch.config(text="Đang bật" if on else "Đang tắt", bg=color, fg="white",
                           activebackground=color, activeforeground="white")
        self.reset_button.config(state="normal" if reading else "disabled",
                                 bg="#2b6cb0" if reading else BG)

    def choose_game(self, game):
        """Bước đầu tiên: chọn game, mỗi game có thanh chọn và cách xử lý riêng."""
        if game == self.game:
            return
        for bar in self.bars.values():
            bar.pack_forget()
        self.game = game
        self.bars[game].pack(side="left", padx=(12, 0))
        self.tabs.config(style="TNotebook" if game == "tft" else "Bare.TNotebook")
        if game == "tft":
            self.tabs.add(self.review_tab, text="Sau trận")
        elif str(self.review_tab) in self.tabs.tabs():
            self.tabs.hide(self.review_tab)
        if game == "aram":  # bước đầu của ARAM là chọn tướng, nên tab này đứng trước
            self.tabs.insert(0, self.pick_tab, text="Chọn tướng")
            self.tabs.select(self.main_tab if self.fixed else self.pick_tab)
        elif str(self.pick_tab) in self.tabs.tabs():
            self.tabs.hide(self.pick_tab)
            self.tabs.select(self.main_tab)
        self.detected = self.offer = self.advice = None
        self.manual_me_items = self.manual_enemies = None
        self.offer_open = False
        self.state_text = "Đang bật..." if self.power.is_set() else None
        self.status.config(text=self.state_text or OFF_TEXT)
        if game == "tft" and self.tft.plans is None:
            self.tft.compute()
        self.log.event("game", choice=game)
        self.again.set()
        self.wake.set()
        self.paint_switch()
        self.show()

    def reset(self):
        """Bỏ mọi kết quả cũ và đọc lại từ đầu, ngay lập tức."""
        self.detected = self.offer = self.advice = None
        self.manual_me_items = self.manual_enemies = None
        self.offer_open = False
        self.state_text = "Đang đọc lại..."
        self.status.config(text=self.state_text)
        self.log.event("reset")
        self.again.set()
        self.wake.set()
        self.show()

    def toggle(self):
        if self.power.is_set():
            self.power.clear()
            self.detected = self.offer = self.advice = None
            self.offer_open = False
            self.status.config(text=OFF_TEXT)
        else:
            self.power.set()
            self.state_text = "Đang bật..."
            self.status.config(text="Đang bật...")
        self.wake.set()
        self.log.event("power", on=self.power.is_set())
        self.paint_switch()
        self.show()

    def close(self):
        self.closing.set()
        self.wake.set()
        self.log.event("power", on=False, closed=True)
        self.log.state(running=False, power="off")
        self.root.destroy()

    # ---- Chọn tướng ----

    def champion(self):
        return self.fixed or self.detected

    def filter_names(self, event):
        if event.keysym in ("Return", "Up", "Down", "Escape", "Tab"):
            return
        typed = vision.normalize(self.choice.get())
        self.picker["values"] = [AUTO, *(n for n in self.names if typed in vision.normalize(n))]

    def pick(self, _=None):
        text = self.choice.get().strip()
        if text in ("", AUTO):
            self.fixed = None
        else:
            try:
                self.fixed = self.advisor.champion(text)
            except LookupError as error:
                self.status.config(text=str(error))
                return
        self.choice.set(self.fixed["name"] if self.fixed else AUTO)
        self.picker["values"] = [AUTO, *self.names]
        self.root.focus_set()
        self.show()

    # ---- Luồng nền: đọc màn hình ----

    def work(self):
        watcher, was_on = None, False
        self.watcher = None
        while not self.closing.is_set():
            if not self.power.is_set():
                was_on = False
                self.log.state(power="off", state="off", text=OFF_TEXT, champion=None)
                self.wake.wait(3)
                self.wake.clear()
                continue
            try:
                if watcher is None:
                    adv.lower_priority()
                    watcher = self.watcher = adv.Watcher(self.advisor, self.log)
                if not was_on:
                    watcher.reset()
                    was_on = True
                watcher.expected = self.game
                watcher.no_boots = self.no_boots_flag
                force = self.again.is_set()
                if force:
                    self.again.clear()
                    watcher.reset()
                events = watcher.step(self.fixed if self.game == "aram" else None,
                                      **self.where, force=force)
                key, text = watcher.notice or (None, None)
                self.log.state(power="on", state=key, text=text, read_ms=watcher.read_ms,
                               champion=watcher.champion_id)
            except Exception as error:  # vd. rút màn hình, khóa máy: báo rồi thử lại
                self.log.event("error", where="đọc màn hình", detail=traceback.format_exc()[-1500:])
                self.log.state(power="on", state="error", text=str(error))
                events = [("state", {"key": "error", "text": f"Có lỗi, đang thử lại: {error}"})]
            if self.power.is_set() and not self.again.is_set():  # vừa tắt hoặc đọc lại thì bỏ
                for event in events:
                    self.events.put(event)
            busy = watcher and watcher.busy
            idle = watcher and watcher.notice and watcher.notice[0] in ("no_game", "client", "loading")
            picking = idle and watcher.in_lobby  # phòng chọn đổi nhanh nên xem dày hơn
            self.wake.wait(.4 if busy else 1 if picking else 3 if idle else .2)
            self.wake.clear()

    def poll(self):
        """Nhịp cập nhật giao diện. Một lỗi vẽ chỉ được ghi lại, không được làm dừng nhịp này."""
        try:
            self.take_events()
        except Exception:
            self.root.report_callback_exception(*sys.exc_info())
        finally:
            self.root.after(150, self.poll)

    def take_events(self):
        while not self.events.empty():
            kind, value = self.events.get()
            if kind == "review":  # đọc ảnh sau trận, chạy được cả khi công tắc tắt
                self.review.receive(value)
                continue
            if kind == "plans":  # tính xong kế hoạch TFT, không phụ thuộc công tắc
                self.tft.receive(value)
                if self.game == "tft":
                    self.show()
                continue
            if not self.power.is_set():
                continue
            if kind == "state":
                self.status.config(text=value["text"])
                self.state_text = value["text"]
                if not self.offer and self.game == "aram":
                    self.show()
                if value["key"] == "tft":
                    self.tft.in_match = True
                elif value["key"] in ("no_game", "client") and self.tft.in_match:  # hết trận: sổ lõi mới
                    self.tft.in_match = False
                    self.tft.clear()
                if value["key"] in ("no_game", "client", "loading") and (
                        self.detected or self.offer):
                    self.detected = self.offer = self.advice = None
                    self.manual_me_items = self.manual_enemies = None
                    self.offer_open = False  # hết trận
                    self.show()
                if self.game == "aram" and value["key"] in ("loading", "loading_match") and self.guide.champion():
                    self.tabs.select(self.main_tab)  # đang chờ vào trận: xem trước cách chơi, đồ và lõi
            elif kind == "lobby":  # đang ở phòng chọn tướng
                if not self.picks.options():
                    self.tabs.select(self.pick_tab)
                self.picks.receive(value)
            elif kind == "champion":  # trận mới hoặc đổi tướng: bỏ các lõi cũ
                self.offer = self.advice = None
                self.manual_me_items = self.manual_enemies = None
                self.offer_open = False
                if not self.fixed:
                    self.detected = value
                self.picks.clear()  # đã vào trận, phòng chọn vừa rồi không còn dùng
                self.tabs.select(self.main_tab)
                self.show()
            elif kind == "offer":
                self.offer, self.offer_open = (value, time.strftime("%H:%M:%S")), True
                self.show()
                self.tabs.select(self.main_tab)
            elif kind == "closed":  # chọn xong lõi: chuyển sang hướng dẫn lên đồ
                self.offer_open = False
                self.show()
            elif kind == "board":  # vừa đọc bảng điểm: vẽ ngay, không chờ nhịp
                self.state_text = (f"{time.strftime('%H:%M:%S')}: đã đọc bảng Tab, biết {value['count']} lõi của địch"
                                   + (f", {value['unsure']} lõi còn phân vân (trỏ chuột vào lõi đó khi mở Tab)"
                                      if value["unsure"] else "") + ". Đồ đã tính lại.")
                self.status.config(text=self.state_text)
                self.drawn = 0
            elif kind == "advice":
                first = self.advice is None
                self.advice, self.stale = value, True
                if first:
                    self.show()
            elif kind == "nothing":
                self.state_text = "Đã đọc lại: hiện không có bảng chọn lõi nào. App vẫn đang theo dõi."
                self.status.config(text=self.state_text)
                self.show()
        # KDA và tiền đổi từng giây; vẽ lại thưa thôi để màn hình không nháy.
        if self.stale and not self.offer_open and time.monotonic() - self.drawn > REDRAW_SECONDS:
            self.show()

    # ---- Trang trong trận: lõi, đồ, mẹo chơi, nâng chiêu và đội địch cùng nằm trên một trang ----

    def show(self):
        self.stale, self.drawn = False, time.monotonic()
        champion = self.guide.champion() if self.game == "aram" else None
        if champion:
            return self.show_match(champion)
        self.page, self.parts = None, {}
        for child in self.main_tab.winfo_children():
            child.destroy()
        if self.game is None:
            return self.show_choice()
        if self.game == "tft":
            return self.tft.show(self.main_tab)
        message = (OFF_TEXT if not self.power.is_set() else self.state_text or "Vào trận để app tự nhận tướng, hoặc chọn tướng ở ô phía trên.")
        self.label(self.main_tab, message, 15, MUTED, wraplength=900).pack(expand=True)

    def show_match(self, champion):
        """Vẽ trang trong trận. Chỉ phần nào có dữ liệu mới thì vẽ lại, để màn hình không nháy và nhẹ máy."""
        width, height = max(self.tabs.winfo_width(), 1000), max(self.tabs.winfo_height(), 500)
        advice, guide = self.current_advice(champion), self.guide.advise(champion)
        manual = self.manual_me_items is not None or self.manual_enemies is not None
        offer = self.offer if self.offer_open else None
        if manual:
            note = "Đồ đã chỉnh tay, đã tính lại theo lựa chọn của bạn"
        elif advice["team"]:
            note = "Cuối trận: ưu tiên đồ khắc chế đội địch" if advice["late"] else "Đồ gợi ý theo đội địch hiện tại"
        else:
            note = "Chưa vào trận: đồ thường dùng của tướng"
        if not self.champion():
            note = "Xem trước lúc chờ vào trận"
        strip = "offer" if offer else None if advice["late"] else "best"  # cuối trận đã chọn hết lõi, nhường chỗ cho đồ
        owned = bool(advice["team"] or advice["bag"])
        shape = (width, height, strip, owned, bool(guide and guide["ranks"]))
        self.zoom = self.fitted.setdefault(shape, max(ZOOM_MIN, min(ZOOM_MAX, width / 1650, height / 850)))
        page = (champion["id"], shape, self.zoom, note)
        columns = {"play": 9, "buys": 8, "enemies": 8, **({"skills": 7} if width >= WIDE else {})}
        inner = width * columns["play"] / sum(columns.values()) - 40
        try:
            if page != self.page:
                self.page, self.parts = page, {}
                self.build_page(champion, note, manual, strip, owned, columns)
            for name, data, draw in (
                    ("offer", offer, lambda box: self.show_offer(box, champion)),
                    ("best", champion["id"], lambda box: self.show_best_augments(box, champion)),
                    ("owned", advice["bag"], lambda box: self.draw_owned(box, advice)),
                    ("play", guide, lambda box: self.guide.draw_play(box, champion, guide, inner)),
                    ("buys", [advice[k] for k in ("buys", "sells", "extra", "owned")], lambda box: self.draw_buys(box, advice)),
                    ("enemies", (advice["team"], advice["summary"]), lambda box: self.draw_enemies(box, advice)),
                    ("skills", champion["id"], lambda box: self.guide.draw_skills(box, champion))):
                part = self.parts.get(name)
                if part and part["data"] != (data := repr(data)):
                    part["data"] = data
                    for child in part["box"].winfo_children():
                        child.destroy()
                    draw(part["box"])
        finally:
            self.zoom = 1
        self.root.after(60, self.fit, page)

    def build_page(self, champion, note, manual, strip, owned, columns):
        """Dựng các khung trống của trang; nội dung từng khung do show_match vẽ vào."""
        for child in self.main_tab.winfo_children():
            child.destroy()
        header = tk.Frame(self.main_tab, bg=BG, pady=2)
        header.pack(fill="x", pady=(0, 6))
        tk.Label(header, image=self.icon(champion["icon"], 44), bg=BG).pack(side="left")
        words = tk.Frame(header, bg=BG, padx=10)
        words.pack(side="left")
        self.label(words, champion["name"], 17, bold=True, anchor="w", pady=0).pack(fill="x")
        play = basics.play(champion["id"], champion_pick.TIPS)
        if play:
            self.label(words, f"{play['kind']}. {play['note']}", 10, MUTED, anchor="w", pady=0).pack(fill="x")
        if manual:
            tk.Button(header, text="Theo trận thật", command=self.clear_manual, relief="flat",
                      bg=LINE, fg=TEXT, activebackground=CARD, activeforeground=TEXT,
                      cursor="hand2", font=(FONT, 10), padx=8, pady=2).pack(side="right", padx=(8, 0))
        self.label(header, note, 11, LEVEL_COLOR["Tạm"] if manual or not self.champion() else MUTED).pack(side="right")

        def part(name, box):
            self.parts[name] = {"box": box, "data": None}
            return box
        if strip:
            part(strip, tk.Frame(self.main_tab, bg=BG)).pack(fill="x", pady=(0, 8))
        if owned:
            part("owned", tk.Frame(self.main_tab, bg=CARD, padx=12, pady=5)).pack(fill="x", pady=(0, 8))
        body = tk.Frame(self.main_tab, bg=BG)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        for column, (name, weight) in enumerate(columns.items()):
            body.columnconfigure(column, weight=weight, uniform="page")
            box = part(name, tk.Frame(body, bg=CARD, padx=12, pady=8))
            box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
            box.pack_propagate(False)

    def overflow(self):
        """Cột dài nhất cần gấp mấy lần chỗ đang có; trên 1 là đang có chữ bị cắt."""
        worst = 0
        for name in ("play", "buys", "enemies", "skills"):
            if name in self.parts:
                box = self.parts[name]["box"]
                need = 16
                for child in box.winfo_children():
                    pad = child.pack_info()["pady"]
                    need += child.winfo_reqheight() + (sum(pad) if isinstance(pad, tuple) else 2 * pad)
                worst = max(worst, need / max(box.winfo_height(), 1))
        return worst

    def fit(self, page, again=2):
        """Chữ bị cắt thì thu nhỏ cả trang rồi vẽ lại, tới khi vừa. Cỡ tìm được thì nhớ lại cho lần sau."""
        if page != self.page or not self.main_tab.winfo_ismapped():
            return
        if self.parts["play"]["box"].winfo_height() < 50:  # khung chưa được xếp chỗ, đo lúc này là sai
            self.root.after(100, self.fit, page, again)
            return
        shape, zoom = page[1], page[2]
        over = self.overflow()
        if zoom > ZOOM_MIN and over > 1:
            self.fitted[shape] = max(ZOOM_MIN, min(zoom - ZOOM_STEP, zoom / over ** .8))
            self.show()
        elif again:  # máy bận thì chữ còn đang xuống dòng, nên xem lại hai lần nữa
            self.root.after(300 if again == 2 else 1000, self.fit, page, again - 1)

    def show_choice(self):
        box = tk.Frame(self.main_tab, bg=BG)
        box.pack(expand=True)
        self.label(box, "Bạn sắp chơi gì?", 22, bold=True).pack(pady=(0, 20))
        for key, text in (("aram", "ARAM Hỗn Loạn\nXếp hạng lõi, gợi ý đồ theo đội địch"),
                          ("tft", "TFT, Đấu Trường Chân Lý\nHướng đội hình, lộ trình từng giai đoạn, sổ lõi")):
            tk.Button(box, text=text, command=lambda k=key: self.choose_game(k), relief="flat", width=44, pady=16,
                      bg=CARD, fg=TEXT, activebackground=LINE, activeforeground=TEXT, cursor="hand2",
                      font=(FONT, 14)).pack(pady=6)

    def show_offer(self, box, champion):
        """Các lõi đang chào, xếp từ hợp nhất, nằm ở hàng trên cùng của trang."""
        offer, seen = self.offer
        augments, cards = offer["augments"], offer["cards"]
        missing = len(augments) < cards
        note = (f"Chỉ đọc được {len(augments)}/{cards} thẻ, đọc lúc {seen}. " if missing else f"Đọc lúc {seen}. ") + (
            "Điểm là độ hợp với lối chơi của tướng, không phải tỉ lệ thắng.")
        row = tk.Frame(box, bg=BG)
        row.pack(fill="x")
        for column, result in enumerate(self.advisor.rank(champion, augments)):
            row.columnconfigure(column, weight=1, uniform="card")
            self.card(row, column, result)
        self.label(box, note, 10, LEVEL_COLOR["Tạm"] if missing else MUTED, anchor="w", pady=0).pack(fill="x")

    def _enemies_from_advice(self, advice):
        if not advice or not advice.get("team"):
            return ()
        return [{"champion": self.advisor.champions[e["id"]], "level": e["level"],
                 "kda": e["kda"], "items": list(e["items"]), "augments": e.get("augments", [])}
                for e in advice["team"]["enemies"] if e["id"] in self.advisor.champions]

    def current_advice(self, champion):
        if self.manual_me_items is None and self.manual_enemies is None and self.advice:
            if self.advice.get("no_boots") == self.no_boots_flag:
                return self.advice
            me = {"items": self.advice["owned"], "gold": None, "level": 18, "late": self.advice["late"]}
            return self.items.advise(champion, me, self._enemies_from_advice(self.advice),
                                     no_boots=self.no_boots_flag)
        me_items = (self.manual_me_items if self.manual_me_items is not None
                    else (self.advice["owned"] if self.advice else []))
        me = {"items": me_items, "gold": None, "level": 18,
              "late": bool(self.advice and self.advice["late"])} if me_items else None
        enemies = (self.manual_enemies if self.manual_enemies is not None
                   else self._enemies_from_advice(self.advice))
        return self.items.advise(champion, me, enemies, no_boots=self.no_boots_flag)

    def toggle_no_boots(self):
        self.no_boots_flag = bool(self.no_boots.get())
        self.wake.set()
        self.show()

    def clear_manual(self):
        self.manual_me_items = None
        self.manual_enemies = None
        self.show()

    def _searchable_items(self):
        items = [(i["name"], iid) for iid, i in self.items.items.items()
                 if i["gold"]["purchasable"] and i["gold"]["total"] >= 300
                 and "Consumable" not in i["tags"] and "Trinket" not in i["tags"]]
        items.sort(key=lambda pair: (not self.items.is_finished(pair[1]), pair[0]))
        return items

    def _find_item_id(self, text, item_map):
        key = vision.normalize(text)
        if key in item_map:
            return item_map[key]
        for k, iid in item_map.items():
            if key and key in k:
                return iid
        return None

    def open_my_items_dialog(self, advice):
        dialog = tk.Toplevel(self.root)
        dialog.title("Sửa đồ đang có")
        dialog.configure(bg=BG)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.geometry("520x420")

        current = list(self.manual_me_items if self.manual_me_items is not None else advice["owned"])
        catalog = self._searchable_items()
        names = [name for name, _ in catalog]
        by_norm = {vision.normalize(name): iid for name, iid in catalog}

        self.label(dialog, "Đồ bạn đang cầm (tối đa 6 ô):", 12, bold=True, anchor="w").pack(fill="x", padx=14, pady=(12, 6))
        bag_frame = tk.Frame(dialog, bg=CARD, padx=10, pady=8)
        bag_frame.pack(fill="both", expand=True, padx=14)

        def render_bag():
            for w in bag_frame.winfo_children():
                w.destroy()
            if not current:
                self.label(bag_frame, "Chưa có món nào.", 11, MUTED, anchor="w").pack(anchor="w")
            for idx, iid in enumerate(current):
                row = tk.Frame(bag_frame, bg=CARD)
                row.pack(fill="x", pady=2)
                tk.Label(row, image=self.icon(self.items.items[iid]["icon"], 24), bg=CARD).pack(side="left")
                self.label(row, self.items.items[iid]["name"], 11, anchor="w", padx=8).pack(side="left", fill="x", expand=True)
                tk.Button(row, text="Xóa", command=lambda i=idx: (current.pop(i), render_bag()),
                          relief="flat", bg=LINE, fg=TEXT, font=(FONT, 9), cursor="hand2").pack(side="right")

        render_bag()
        add_row = tk.Frame(dialog, bg=BG)
        add_row.pack(fill="x", padx=14, pady=10)
        pick_var = tk.StringVar()
        combo = ttk.Combobox(add_row, textvariable=pick_var, values=names, font=(FONT, 11))
        combo.pack(side="left", fill="x", expand=True)
        combo.bind("<KeyRelease>", lambda e: None if e.keysym in ("Return", "Up", "Down", "Escape", "Tab") else
                   combo.config(values=[n for n in names if vision.normalize(pick_var.get()) in vision.normalize(n)]))

        def add_item(_=None):
            iid = self._find_item_id(pick_var.get(), by_norm)
            if iid and len(current) < itemization.FULL_SLOTS:
                current.append(iid)
                pick_var.set("")
                combo.config(values=names)
                render_bag()

        combo.bind("<Return>", add_item)
        tk.Button(add_row, text="+ Thêm", command=add_item, relief="flat", bg="#2b6cb0", fg="white",
                  font=(FONT, 10, "bold"), cursor="hand2", padx=10).pack(side="left", padx=(8, 0))

        actions = tk.Frame(dialog, bg=BG)
        actions.pack(fill="x", padx=14, pady=(0, 12))
        tk.Button(actions, text="Tính lại đồ", command=lambda: (
            setattr(self, "manual_me_items", list(current)), dialog.destroy(), self.show()),
            relief="flat", bg="#2f9e63", fg="white", font=(FONT, 11, "bold"),
            cursor="hand2", padx=12, pady=4).pack(side="right")
        tk.Button(actions, text="Theo trận thật", command=lambda: (
            setattr(self, "manual_me_items", None), dialog.destroy(), self.show()),
            relief="flat", bg=LINE, fg=TEXT, font=(FONT, 10),
            cursor="hand2", padx=10, pady=4).pack(side="right", padx=(0, 8))

    def open_enemies_dialog(self, advice):
        dialog = tk.Toplevel(self.root)
        dialog.title("Sửa đội địch & đồ đang lên")
        dialog.configure(bg=BG)
        dialog.transient(self.root)
        dialog.grab_set()
        dialog.geometry("760x540")

        base = (self.manual_enemies if self.manual_enemies is not None
                else self._enemies_from_advice(advice))
        slots = [{"champ": e["champion"]["name"], "items": list(e["items"])} for e in base[:5]]
        while len(slots) < 5:
            slots.append({"champ": "", "items": []})

        catalog = self._searchable_items()
        item_names = [name for name, _ in catalog]
        by_norm = {vision.normalize(name): iid for name, iid in catalog}
        champ_names = ["", *self.names]

        self.label(dialog, "Chọn tướng địch và các món đối phương đã/đang lên để tính lại hướng lên đồ:",
                   11, MUTED, anchor="w").pack(fill="x", padx=14, pady=(10, 6))
        body = tk.Frame(dialog, bg=BG)
        body.pack(fill="both", expand=True, padx=14)

        row_vars = []
        for idx, slot in enumerate(slots):
            card = tk.Frame(body, bg=CARD, padx=10, pady=6)
            card.pack(fill="x", pady=4)
            cvar = tk.StringVar(value=slot["champ"])
            cbox = ttk.Combobox(card, textvariable=cvar, values=champ_names, width=18, font=(FONT, 10))
            cbox.pack(side="left", anchor="n", pady=2)
            cbox.bind("<KeyRelease>", lambda e, cb=cbox, v=cvar: None if e.keysym in ("Return", "Up", "Down", "Escape", "Tab") else
                      cb.config(values=["", *(n for n in self.names if vision.normalize(v.get()) in vision.normalize(n))]))

            right = tk.Frame(card, bg=CARD)
            right.pack(side="left", fill="x", expand=True, padx=(10, 0))
            chips = tk.Frame(right, bg=CARD)
            chips.pack(fill="x")

            def render_chips(frame=chips, items=slot["items"]):
                for w in frame.winfo_children():
                    w.destroy()
                if not items:
                    self.label(frame, "Chưa có đồ", 9, MUTED).pack(side="left")
                for i, iid in enumerate(items):
                    pill = tk.Frame(frame, bg=LINE, padx=4, pady=1)
                    pill.pack(side="left", padx=(0, 4), pady=1)
                    tk.Label(pill, image=self.icon(self.items.items[iid]["icon"], 18), bg=LINE).pack(side="left")
                    tk.Label(pill, text=self.items.items[iid]["name"], bg=LINE, fg=TEXT,
                             font=(FONT, 9)).pack(side="left", padx=(3, 2))
                    tk.Button(pill, text="×", command=lambda j=i: (items.pop(j), render_chips()),
                              relief="flat", bg=LINE, fg=MUTED, font=(FONT, 9, "bold"),
                              cursor="hand2", padx=2, pady=0).pack(side="left")

            render_chips()
            add_line = tk.Frame(right, bg=CARD)
            add_line.pack(fill="x", pady=(4, 0))
            ivar = tk.StringVar()
            ibox = ttk.Combobox(add_line, textvariable=ivar, values=item_names, width=28, font=(FONT, 9))
            ibox.pack(side="left")
            ibox.bind("<KeyRelease>", lambda e, cb=ibox, v=ivar: None if e.keysym in ("Return", "Up", "Down", "Escape", "Tab") else
                      cb.config(values=[n for n in item_names if vision.normalize(v.get()) in vision.normalize(n)]))

            def add_enemy_item(_=None, v=ivar, cb=ibox, items=slot["items"], rc=render_chips):
                iid = self._find_item_id(v.get(), by_norm)
                if iid and len(items) < itemization.FULL_SLOTS:
                    items.append(iid)
                    v.set("")
                    cb.config(values=item_names)
                    rc()

            ibox.bind("<Return>", add_enemy_item)
            tk.Button(add_line, text="+ Thêm đồ", command=add_enemy_item, relief="flat",
                      bg="#2b6cb0", fg="white", font=(FONT, 9), cursor="hand2", padx=6).pack(side="left", padx=(6, 0))
            row_vars.append((cvar, slot["items"]))

        def apply_enemies():
            built = []
            for cvar, items in row_vars:
                name = cvar.get().strip()
                if not name:
                    continue
                try:
                    champ = self.advisor.champion(name)
                except LookupError:
                    continue
                built.append({"champion": champ, "level": 18, "kda": (0, 0, 0), "items": list(items)})
            self.manual_enemies = built
            dialog.destroy()
            self.show()

        actions = tk.Frame(dialog, bg=BG)
        actions.pack(fill="x", padx=14, pady=12)
        tk.Button(actions, text="Tính lại đồ", command=apply_enemies, relief="flat", bg="#2f9e63",
                  fg="white", font=(FONT, 11, "bold"), cursor="hand2", padx=12, pady=4).pack(side="right")
        tk.Button(actions, text="Theo trận thật", command=lambda: (
            setattr(self, "manual_enemies", None), dialog.destroy(), self.show()),
            relief="flat", bg=LINE, fg=TEXT, font=(FONT, 10), cursor="hand2", padx=10, pady=4).pack(side="right", padx=(0, 8))

    def draw_owned(self, row, advice):
        """Hàng đồ người chơi đang mang, mỗi món kèm nhận xét có hợp với trận này không."""
        bag = advice["bag"]
        title = tk.Frame(row, bg=CARD)
        title.grid(row=0, column=0, sticky="w", padx=(0, 12))
        self.label(title, "Đồ của bạn", 13, bold=True, anchor="w", pady=0).pack(fill="x")
        self.label(title, f"{len(bag)}/{itemization.FULL_SLOTS} ô", 9, MUTED, anchor="w", pady=0).pack(fill="x")
        if not bag:
            self.label(row, "Chưa mua món nào", 11, MUTED).grid(row=0, column=1, sticky="w")
        colors = {"Hợp": LEVEL_COLOR["Rất hợp"], "Tạm": LEVEL_COLOR["Tạm"], "Không hợp": LEVEL_COLOR["Không hợp"]}
        for column in range(1, max(len(bag), itemization.FULL_SLOTS) + 1):
            row.columnconfigure(column, weight=1, uniform="owned")
        for column, item in enumerate(bag, 1):
            cell = tk.Frame(row, bg=CARD)
            cell.grid(row=0, column=column, sticky="ew", padx=(0, 6))
            tk.Label(cell, image=self.icon(self.items.items[item["id"]]["icon"], 34), bg=CARD).pack(side="left")
            words = tk.Frame(cell, bg=CARD, padx=5)
            words.pack(side="left", fill="x", expand=True)
            name = item["name"] if len(item["name"]) <= 17 else item["name"][:16].rstrip() + "…"
            verdict = {"Hợp": "Hợp", "Tạm": "Tạm được", "Không hợp": "Không hợp"}[item["level"]]
            if item["sell"]:
                verdict = "Mua nhầm, nên đổi" if item["level"] == "Không hợp" else "Nên đổi"
            self.label(words, name, 9, anchor="w", pady=0).pack(fill="x")
            self.label(words, verdict, 9, colors["Không hợp"] if item["sell"] else colors[item["level"]],
                       bold=item["sell"], anchor="w", pady=0).pack(fill="x")
            text = f"{item['name']}: {item['why']}"
            for widget in (cell, *cell.winfo_children(), *words.winfo_children()):  # rê chuột để xem lý do
                widget.bind("<Enter>", lambda _, text=text: self.status.config(text=text))
                widget.bind("<Leave>", lambda _: self.status.config(text=self.state_text or OFF_TEXT))

    def heading(self, box, text):
        self.label(box, text, 14, bold=True, anchor="w").pack(fill="x", pady=(0, 4))

    def wrapped(self, box, text, size, color=TEXT, margin=0, **options):
        """Nhãn tự xuống dòng theo bề rộng của ô chứa."""
        item = self.label(box, text, size, color, justify="left", anchor="w", **options)
        item.pack(fill="x")
        item.bind("<Configure>", lambda e: item.config(wraplength=max(e.width - margin - 6, 60)))
        return item

    def draw_buys(self, box, advice):
        top = tk.Frame(box, bg=CARD)
        top.pack(fill="x", pady=(0, 4))
        self.label(top, "Mua lần lượt", 14, bold=True, anchor="w").pack(side="left")
        tk.Button(top, text="Sửa đồ", command=lambda: self.open_my_items_dialog(advice),
                  relief="flat", bg=LINE, fg=TEXT, activebackground=BG, activeforeground=TEXT,
                  cursor="hand2", font=(FONT, 9), padx=6, pady=1).pack(side="right")
        tk.Checkbutton(top, text="Không lên giày", variable=self.no_boots,
                       command=self.toggle_no_boots, bg=CARD, fg=TEXT, selectcolor=BG,
                       activebackground=CARD, activeforeground=TEXT, cursor="hand2",
                       font=(FONT, 9)).pack(side="right", padx=(0, 6))
        if not advice["buys"]:
            self.wrapped(box, "Hết ô trống, giờ chỉ còn đổi món bên dưới." if advice["sells"] else
                         "Đã đủ đồ, không cần đổi gì.", 12, MUTED)
        for number, buy in enumerate(advice["buys"], 1):
            line = tk.Frame(box, bg=CARD)
            line.pack(fill="x", pady=1)
            size = 34 if number == 1 else 28
            tk.Label(line, image=self.icon(self.items.items[buy["id"]]["icon"], size),
                     bg=CARD).pack(side="left", anchor="n", pady=2)
            cost = f"{buy['cost']}" if buy["cost"] == buy["total"] else f"còn {buy['cost']}"
            self.label(line, cost, 11, "#e8b94a").pack(side="right", anchor="n")
            words = tk.Frame(line, bg=CARD, padx=8)
            words.pack(side="left", fill="x", expand=True)
            self.label(words, f"{number}. {buy['name']}", 13 if number == 1 else 11,
                       bold=number == 1, anchor="w", pady=0).pack(fill="x")
            if buy["note"]:
                self.wrapped(words, buy["note"], 10, LEVEL_COLOR["Rất hợp"], pady=0)
            if buy["reasons"]:
                self.wrapped(words, buy["reasons"][0], 9, MUTED, pady=0)
        if advice.get("extra"):
            extra = advice["extra"]
            tk.Frame(box, bg=LINE, height=1).pack(fill="x", pady=(4, 2))
            self.label(box, "Nếu không lên giày (+1 đồ):", 9, "#e8b94a", anchor="w").pack(fill="x")
            line = tk.Frame(box, bg=CARD)
            line.pack(fill="x", pady=1)
            tk.Label(line, image=self.icon(self.items.items[extra["id"]]["icon"], 26),
                     bg=CARD).pack(side="left", anchor="n", pady=2)
            cost = f"{extra['cost']}" if extra["cost"] == extra["total"] else f"còn {extra['cost']}"
            self.label(line, cost, 10, "#e8b94a").pack(side="right", anchor="n")
            words = tk.Frame(line, bg=CARD, padx=8)
            words.pack(side="left", fill="x", expand=True)
            self.label(words, f"+ {extra['name']}", 10, anchor="w", pady=0).pack(fill="x")
            if extra["reasons"]:
                self.wrapped(words, extra["reasons"][0], 9, MUTED, pady=0)
        if advice["sells"]:
            self.heading(box, "Bán, đổi")
        for sell in advice["sells"]:
            now = sell["now"]
            when = ("Đổi ngay" if sell["to"] else "Bán ngay") if now else (
                f"Thêm {sell['short']} vàng" if sell.get("short") else "Khi hết ô")
            target = f" → {sell['to_name']}" if sell["to"] else ""
            self.wrapped(box, f"{when}: {sell['name']}{target} (được {sell['gain']} vàng)", 11,
                         LEVEL_COLOR["Không hợp"] if now else LEVEL_COLOR["Tạm"])
            self.wrapped(box, sell["reason"], 9, MUTED, pady=0)

    def draw_enemies(self, box, advice):
        top = tk.Frame(box, bg=CARD)
        top.pack(fill="x", pady=(0, 4))
        self.label(top, "Đội địch", 14, bold=True, anchor="w").pack(side="left")
        tk.Button(top, text="Sửa đồ địch", command=lambda: self.open_enemies_dialog(advice),
                  relief="flat", bg=LINE, fg=TEXT, activebackground=BG, activeforeground=TEXT,
                  cursor="hand2", font=(FONT, 9), padx=6, pady=1).pack(side="right")
        if not advice["team"]:
            self.wrapped(box, "Vào trận là app tự lấy tướng, KDA và đồ của đội địch, "
                              "hoặc bấm 'Sửa đồ địch' để nhập tay và tính lại hướng lên đồ.", 12, MUTED)
            return
        facts = advice["summary"]
        for text in [*facts[:2], " · ".join(facts[2:])] if len(facts) > 2 else facts:
            self.wrapped(box, text, 10, pady=0)
        if not any(e.get("augments") for e in advice["team"]["enemies"]):
            self.wrapped(box, "Mở bảng Tab nửa giây để app đọc lõi của địch.", 10, LEVEL_COLOR["Tạm"], pady=0)
        tk.Frame(box, bg=LINE, height=1).pack(fill="x", pady=6)
        for number, enemy in enumerate(advice["team"]["enemies"]):
            line = tk.Frame(box, bg=CARD)
            line.pack(fill="x", pady=2)
            tk.Label(line, image=self.icon(enemy["icon"], 36), bg=CARD).pack(side="left", anchor="n")
            words = tk.Frame(line, bg=CARD, padx=8)
            words.pack(side="left", fill="x", expand=True)
            traits = ["phép" if enemy["magic"] >= .6 else "vật lý" if enemy["magic"] <= .4 else "lẫn"]
            traits += ["trâu"] * enemy["tank"]  # hồi máu, lá chắn, chí mạng đã có ở phần tóm tắt phía trên
            kda = "/".join(map(str, enemy["kda"]))
            top = tk.Frame(words, bg=CARD)
            top.pack(fill="x")
            for item_id in reversed(enemy["items"][:6]):
                tk.Label(top, image=self.icon(self.items.items[item_id]["icon"], 20),
                         bg=CARD).pack(side="right", padx=(2, 0))
            self.label(top, f"{enemy['name']} {enemy['level']} · {kda}", 10, anchor="w", pady=0,
                       bold=number == 0).pack(side="left")
            low = tk.Frame(words, bg=CARD)
            low.pack(fill="x")
            for slot in reversed(range(len(enemy.get("augments", [])))):
                self.enemy_augment(low, enemy, slot)
            self.wrapped(low, ("Nguy hiểm nhất: " if number == 0 else "") + ", ".join(traits), 9,
                         LEVEL_COLOR["Không hợp"] if number == 0 else MUTED, pady=0)

    def enemy_augment(self, row, enemy, slot):
        """Icon một lõi của địch; viền vàng là còn phân vân giữa vài lõi trông giống nhau, bấm vào để chọn."""
        choices = [self.advisor.shown[i] for i in enemy["augments"][slot]]
        if not choices:
            icon = self.label(row, "?", 9, "#e8b94a", bold=True, pady=0)
            icon.pack(side="right", padx=(2, 0), anchor="n")
            text = f"{enemy['name']}: có một lõi app chưa nhận ra. Mở Tab rồi trỏ chuột vào lõi đó."
            icon.bind("<Enter>", lambda _: self.status.config(text=text))
            icon.bind("<Leave>", lambda _: self.status.config(text=self.state_text or OFF_TEXT))
            return
        unsure = len(choices) > 1
        icon = tk.Label(row, image=self.icon(choices[0]["icon"], 20, bright="champion" not in choices[0]), bg=BG, highlightthickness=1,
                        highlightbackground="#e8b94a" if unsure else CARD)
        icon.pack(side="right", padx=(2, 0), anchor="n")
        text = f"{enemy['name']}: " + " hoặc ".join(c["name"] for c in choices) + (
            ". Bấm để chọn đúng lõi." if unsure else "")
        icon.bind("<Enter>", lambda _: self.status.config(text=text))
        icon.bind("<Leave>", lambda _: self.status.config(text=self.state_text or OFF_TEXT))
        if unsure:
            icon.config(cursor="hand2")
            menu = tk.Menu(icon, tearoff=0, bg=CARD, fg=TEXT, font=(FONT, 11))
            for choice in choices:
                menu.add_command(label=choice["name"], command=lambda i=choice["id"]: self.confirm_augment(
                    enemy["id"], slot, i))
            icon.bind("<Button-1>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    def confirm_augment(self, champion_id, slot, augment_id):
        if self.watcher:
            self.watcher.confirm(champion_id, slot, augment_id)
            self.drawn = 0
            self.wake.set()

    def show_best_augments(self, strip, champion):
        for column, (rarity, title) in enumerate(adv.RARITIES.items()):
            strip.columnconfigure(column, weight=1, uniform="tier")
            box = tk.Frame(strip, bg=CARD, padx=12, pady=6)
            box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
            self.label(box, f"Lõi {title} hợp nhất", 11, RARITY_COLOR[rarity], bold=True,
                       anchor="w").pack(fill="x")
            key = (champion["id"], rarity)
            if key not in self.best:
                self.best[key] = self.advisor.rank(champion, [
                    a for a in self.advisor.augments.values() if a["rarity"] == rarity])[:3]
            for result in self.best[key]:
                line = tk.Frame(box, bg=CARD)
                line.pack(fill="x")
                tk.Label(line, image=self.icon(self.advisor.augments[result["id"]]["icon"], 20),
                         bg=CARD).pack(side="left")
                self.label(line, str(result["score"]), 10, LEVEL_COLOR[adv.label(result["score"])],
                           bold=True, width=3).pack(side="left")
                self.label(line, result["name"], 10, anchor="w").pack(side="left")

    def card(self, row, column, result):
        level = adv.label(result["score"])
        card = tk.Frame(row, bg=CARD, padx=12, pady=6, highlightthickness=2,
                        highlightbackground=LEVEL_COLOR[level] if column == 0 else LINE)
        card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, image=self.icon(self.advisor.augments[result["id"]]["icon"], 44), bg=CARD).pack(side="left")
        self.label(top, "?" if result["score"] is None else str(result["score"]), 24, LEVEL_COLOR[level], bold=True,
                   pady=0).pack(side="right")
        words = tk.Frame(top, bg=CARD, padx=8)
        words.pack(side="left", fill="x", expand=True)
        self.wrapped(words, result["name"], 14, RARITY_COLOR.get(result["rarity"], TEXT), bold=True, pady=0)
        self.label(words, f"{level} · Lõi {adv.RARITIES.get(result['rarity'], '')}", 11, LEVEL_COLOR[level], anchor="w",
                   pady=0).pack(fill="x")
        for reason in result["reasons"][:3]:
            self.wrapped(card, reason, 11, pady=0)
        text = result["text"].replace("(?)", "…")
        self.wrapped(card, text if len(text) <= 150 else text[:150].rsplit(" ", 1)[0] + "…", 10, MUTED, pady=0)

    # ---- Tab xem màn hình ----

    def build_screen_tab(self):
        self.windows = tk.Listbox(self.screen_tab, height=5, activestyle="none", bg=CARD, fg=TEXT,
                                  font=(FONT, 10), borderwidth=0, highlightthickness=0)
        self.windows.pack(side="bottom", fill="x", pady=(8, 0))
        self.screen_note = self.label(self.screen_tab, "", 11, MUTED, anchor="w", pady=6)
        self.screen_note.pack(side="bottom", fill="x")
        self.preview = tk.Label(self.screen_tab, bg="black")
        self.preview.pack(fill="both", expand=True, pady=(12, 0))

    def preview_tick(self):
        if self.tabs.select() == str(self.screen_tab) and self.root.state() != "iconic":
            try:
                self.refresh_preview()
            except Exception as error:
                self.preview.config(image="")
                self.screen_note.config(text=f"Chưa chụp được: {error}")
        self.root.after(1000, self.preview_tick)

    def refresh_preview(self):
        if not self.power.is_set():
            self.preview.config(image="")
            self.windows.delete(0, "end")
            self.screen_note.config(text=OFF_TEXT)
            return
        image, info = screen.capture(**self.where)
        image.thumbnail((max(self.preview.winfo_width() - 4, 50),
                         max(self.preview.winfo_height() - 4, 50)), Image.Resampling.BILINEAR)
        self.photo = ImageTk.PhotoImage(image)
        self.preview.config(image=self.photo)
        self.windows.delete(0, "end")
        for w in info["windows"]:
            self.windows.insert("end", f"{'▶ ' if w['active'] else '   '}{w['title']}"
                                       f"  [{w['process'] or '?'}]")
        self.screen_note.config(text=info.get("warning") or
                                f"Màn hình {info['monitor']}, cập nhật {info['time'][11:]}. "
                                "Các cửa sổ đang mở:")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--visible", action="store_true",
                        help="cho phép ảnh chụp màn hình thấy cửa sổ này")
    args = parser.parse_args()
    root = tk.Tk()
    try:
        App(root, args.visible)
    except SystemExit as error:  # chưa dựng kho dữ liệu
        from tkinter import messagebox
        root.withdraw()
        messagebox.showerror("LoL Agent", str(error))
        return
    root.mainloop()


if __name__ == "__main__":
    main()
