"""App LoL Agent: chọn ARAM hoặc TFT rồi bật. ARAM: xếp hạng lõi, gợi ý đồ theo đội địch.
TFT: kế hoạch đội hình lập trước trận và sổ lõi (tft_view.py).

    python viewer.py            (hoặc nhấp đúp xem-man-hinh.bat)

Tự mở ở màn hình phụ nếu có. Cửa sổ này tự ẩn khỏi mọi ảnh chụp màn hình, để không
che game và không tự đọc lại chính nó; thêm --visible nếu muốn chụp được nó.
"""
import argparse
import queue
import threading
import time
import traceback
import tkinter as tk
from ctypes import wintypes
from tkinter import ttk

from PIL import Image, ImageTk

import advisor as adv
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
OFF_TEXT = "App đang tắt, không xem màn hình. Vào game rồi bấm nút Đang tắt để bật."
CHOOSE_TEXT = "Chọn game trước khi bật: ARAM hoặc TFT."
GAMES = {"aram": "ARAM", "tft": "TFT"}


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
        self.events = queue.Queue()
        self.closing = threading.Event()
        self.power = threading.Event()  # công tắc, mặc định tắt
        self.state_text = None
        self.offer_open = False
        self.stale, self.drawn = False, 0  # có gợi ý mới chưa vẽ; lần vẽ gần nhất
        self.best = {}          # lõi hợp nhất theo tướng, tính một lần
        self.again = threading.Event()  # người dùng bấm Đọc lại
        self.wake = threading.Event()   # đánh thức luồng đọc ngay, khỏi chờ hết nhịp
        self.log = runlog.RunLog()
        root.report_callback_exception = lambda *error: self.log.event(
            "error", where="giao diện", detail="".join(traceback.format_exception(*error))[-1500:])
        None
        self.offer = None       # (các lõi đang chào, giờ đọc được)
        self.detected = None    # tướng nhận từ game
        self.images = {}

        root.title("LoL Agent")
        root.configure(bg=BG)
        root.minsize(1120, 700)
        self.place_window()
        self.style()
        self.build_toolbar()
        self.status = tk.Label(root, bg=BG, fg=MUTED, font=(FONT, 11), anchor="w", padx=16, pady=8,
                               text=CHOOSE_TEXT)
        self.status.pack(side="bottom", fill="x")
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=12)
        self.main_tab, self.screen_tab, self.review_tab = (tk.Frame(self.tabs, bg=BG) for _ in range(3))
        self.tabs.add(self.main_tab, text="Trong trận")
        self.tabs.add(self.screen_tab, text="Xem màn hình")
        self.build_screen_tab()
        self.review.build(self.review_tab)

        self.show()
        root.update()
        root.deiconify()  # có trình khởi chạy mở cửa sổ ở dạng thu nhỏ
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
        self.monitors = monitors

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
        self.label(bar, "Tướng", 11, MUTED).pack(side="left")
        self.names = sorted(c["name"] for c in self.advisor.champions.values())
        self.choice = tk.StringVar(value=AUTO)
        self.picker = ttk.Combobox(bar, textvariable=self.choice, values=[AUTO, *self.names],
                                   width=24, font=(FONT, 12))
        self.picker.pack(side="left", padx=(8, 24))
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
                     width=20, font=(FONT, 12)).pack(side="left", padx=8)
        # Luồng đọc màn hình không được chạm vào biến của Tk, nên giữ bản sao thường.
        self.fixed, self.where = None, self.sources[GAME]
        self.source.trace_add("write", lambda *_: setattr(
            self, "where", self.sources[self.source.get()]))

    def label(self, parent, text, size, color=TEXT, bold=False, **options):
        return tk.Label(parent, text=text, bg=parent["bg"], fg=color,
                        font=(FONT, size, "bold" if bold else "normal"), **options)

    def icon(self, path, size):
        key = (path, size)
        if key not in self.images:
            try:
                image = Image.open(vision.ICONS / path).convert("RGBA").resize((size, size))
            except (OSError, TypeError):
                image = Image.new("RGBA", (size, size), LINE)
            self.images[key] = ImageTk.PhotoImage(image)
        return self.images[key]

    def hide_from_capture(self):
        user32 = screen.user32
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.GetAncestor.restype = wintypes.HWND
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
        if game == "tft":
            self.tabs.add(self.review_tab, text="Sau trận")
        elif str(self.review_tab) in self.tabs.tabs():
            self.tabs.hide(self.review_tab)
        self.detected = self.offer = self.advice = None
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
                    watcher = adv.Watcher(self.advisor, self.log)
                if not was_on:
                    watcher.reset()
                    was_on = True
                watcher.expected = self.game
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
            self.wake.wait(.4 if busy else 3 if idle else .3)
            self.wake.clear()

    def poll(self):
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
                    self.offer_open = False  # hết trận
                    self.show()
            elif kind == "champion":  # trận mới hoặc đổi tướng: bỏ các lõi cũ
                self.offer = self.advice = None
                self.offer_open = False
                if not self.fixed:
                    self.detected = value
                self.show()
            elif kind == "offer":
                self.offer, self.offer_open = (value, time.strftime("%H:%M:%S")), True
                self.show()
                self.tabs.select(self.main_tab)
            elif kind == "closed":  # chọn xong lõi: chuyển sang hướng dẫn lên đồ
                self.offer_open = False
                self.show()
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
        self.root.after(150, self.poll)

    # ---- Tab trong trận: bảng chọn lõi, chọn xong thì tới hướng dẫn lên đồ ----

    def show(self):
        self.stale, self.drawn = False, time.monotonic()
        for child in self.main_tab.winfo_children():
            child.destroy()
        if self.game is None:
            return self.show_choice()
        if self.game == "tft":
            return self.tft.show(self.main_tab)
        champion = self.champion()
        if not champion:
            message = (OFF_TEXT if not self.power.is_set() else self.state_text or "Vào trận để app tự nhận tướng, hoặc chọn tướng ở ô phía trên.")
            self.label(self.main_tab, message, 15, MUTED, wraplength=900).pack(expand=True)
            return
        header = tk.Frame(self.main_tab, bg=BG, pady=10)
        header.pack(fill="x")
        tk.Label(header, image=self.icon(champion["icon"], 48), bg=BG).pack(side="left")
        self.label(header, champion["name"], 20, bold=True, padx=12).pack(side="left")
        if self.offer and self.offer_open:
            self.show_offer(header, champion)
        else:
            self.show_guide(header, champion)

    def show_choice(self):
        box = tk.Frame(self.main_tab, bg=BG)
        box.pack(expand=True)
        self.label(box, "Bạn sắp chơi gì?", 22, bold=True).pack(pady=(0, 20))
        for key, text in (("aram", "ARAM Hỗn Loạn\nXếp hạng lõi, gợi ý đồ theo đội địch"),
                          ("tft", "TFT, Đấu Trường Chân Lý\nHướng đội hình, lộ trình từng giai đoạn, sổ lõi")):
            tk.Button(box, text=text, command=lambda k=key: self.choose_game(k), relief="flat", width=44, pady=16,
                      bg=CARD, fg=TEXT, activebackground=LINE, activeforeground=TEXT, cursor="hand2",
                      font=(FONT, 14)).pack(pady=6)

    def show_offer(self, header, champion):
        offer, seen = self.offer
        augments, cards = offer["augments"], offer["cards"]
        missing = len(augments) < cards
        note = f"Chỉ đọc được {len(augments)}/{cards} thẻ, đọc lúc {seen}" if missing else f"đọc lúc {seen}"
        self.label(header, note, 13 if missing else 11,
                   LEVEL_COLOR["Tạm"] if missing else MUTED).pack(side="right")
        row = tk.Frame(self.main_tab, bg=BG)
        row.pack(fill="both", expand=True)
        row.rowconfigure(0, weight=1)
        for column, result in enumerate(self.advisor.rank(champion, augments)):
            row.columnconfigure(column, weight=1, uniform="card")
            self.card(row, column, result)
        self.label(self.main_tab, "Điểm là độ hợp với lối chơi của tướng, không phải tỉ lệ thắng.",
                   11, MUTED).pack(anchor="w", pady=(10, 4))

    def show_guide(self, header, champion):
        advice = self.advice or self.items.advise(champion)
        self.label(header, "Đồ gợi ý theo đội địch hiện tại" if advice["team"] else
                   "Chưa vào trận: đồ thường dùng của tướng", 11, MUTED).pack(side="right")
        self.show_best_augments(champion)  # đặt trước để luôn giữ được chỗ ở đáy
        body = tk.Frame(self.main_tab, bg=BG)
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        for column, (weight, draw) in enumerate((
                (5, lambda box: self.draw_buys(box, advice)),
                (4, lambda box: self.draw_enemies(box, advice)),
                (3, lambda box: self.draw_skills(box, champion)))):
            body.columnconfigure(column, weight=weight, uniform="guide")
            box = tk.Frame(body, bg=CARD, padx=12, pady=8)
            box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
            box.pack_propagate(False)
            draw(box)

    def heading(self, box, text):
        self.label(box, text, 14, bold=True, anchor="w").pack(fill="x", pady=(0, 4))

    def wrapped(self, box, text, size, color=TEXT, margin=0, **options):
        """Nhãn tự xuống dòng theo bề rộng của ô chứa."""
        item = self.label(box, text, size, color, justify="left", anchor="w", **options)
        item.pack(fill="x")
        item.bind("<Configure>", lambda e: item.config(wraplength=max(e.width - margin, 60)))
        return item

    def draw_buys(self, box, advice):
        self.heading(box, "Mua lần lượt")
        if not advice["buys"]:
            self.wrapped(box, "Đã đủ đồ.", 12, MUTED)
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
            self.wrapped(words, buy["reasons"][0], 9, MUTED, pady=0)
        if advice["sells"]:
            self.heading(box, "Bán, đổi")
        for sell in advice["sells"]:
            now = sell["now"]
            when = "Bán ngay" if now else "Khi hết ô"
            target = f" → {sell['to_name']}" if sell["to"] else ""
            self.wrapped(box, f"{when}: {sell['name']}{target} (được {sell['gain']} vàng)", 11,
                         LEVEL_COLOR["Không hợp"] if now else LEVEL_COLOR["Tạm"])
            self.wrapped(box, sell["reason"], 9, MUTED, pady=0)

    def draw_enemies(self, box, advice):
        self.heading(box, "Đội địch")
        if not advice["team"]:
            self.wrapped(box, "Vào trận là app tự lấy tướng, KDA và đồ của đội địch. "
                              "Bạn không cần mở bảng điểm.", 12, MUTED)
            return
        for text in advice["summary"]:
            self.wrapped(box, text, 10, pady=0)
        tk.Frame(box, bg=LINE, height=1).pack(fill="x", pady=6)
        for number, enemy in enumerate(advice["team"]["enemies"]):
            line = tk.Frame(box, bg=CARD)
            line.pack(fill="x", pady=2)
            tk.Label(line, image=self.icon(enemy["icon"], 36), bg=CARD).pack(side="left", anchor="n")
            words = tk.Frame(line, bg=CARD, padx=8)
            words.pack(side="left", fill="x", expand=True)
            traits = ["phép" if enemy["magic"] >= .6 else "vật lý" if enemy["magic"] <= .4 else "lẫn"]
            traits += [name for key, name in (("tank", "trâu"), ("healer", "hồi máu"),
                                              ("shielder", "lá chắn"), ("crit", "chí mạng"),
                                              ("cc", "khống chế")) if enemy[key]]
            kda = "/".join(map(str, enemy["kda"]))
            top = tk.Frame(words, bg=CARD)
            top.pack(fill="x")
            for item_id in reversed(enemy["items"][:6]):
                tk.Label(top, image=self.icon(self.items.items[item_id]["icon"], 20),
                         bg=CARD).pack(side="right", padx=(2, 0))
            self.label(top, f"{enemy['name']} {enemy['level']} · {kda}", 10, anchor="w", pady=0,
                       bold=number == 0).pack(side="left")
            self.wrapped(words, ("Nguy hiểm nhất: " if number == 0 else "") + ", ".join(traits), 9,
                         LEVEL_COLOR["Không hợp"] if number == 0 else MUTED, pady=0)

    def draw_skills(self, box, champion):
        self.heading(box, "Nội tại và kỹ năng")
        for skill in self.items.skills.get(champion["id"], []):
            passive = skill["key"] == "P"
            line = tk.Frame(box, bg=CARD)
            line.pack(fill="x", pady=(2, 0))
            tk.Label(line, image=self.icon(skill["icon"], 26), bg=CARD).pack(side="left")
            words = tk.Frame(line, bg=CARD, padx=6)
            words.pack(side="left", fill="x", expand=True)
            self.wrapped(words, f"{'Nội tại' if passive else skill['key']}: {skill['name']}",
                         11 if passive else 10, bold=passive)
            limit = 230 if passive else 65
            text = " ".join(skill["text"].split())
            if len(text) > limit:
                text = text[:limit].rsplit(" ", 1)[0] + "…"
            self.wrapped(box, text, 10, TEXT if passive else MUTED)

    def show_best_augments(self, champion):
        strip = tk.Frame(self.main_tab, bg=BG)
        strip.pack(side="bottom", fill="x", pady=(8, 0))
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
        card = tk.Frame(row, bg=CARD, padx=18, pady=16, highlightthickness=2,
                        highlightbackground=LEVEL_COLOR[level] if column == 0 else LINE)
        card.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 12, 0))
        top = tk.Frame(card, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, image=self.icon(self.advisor.augments[result["id"]]["icon"], 72),
                 bg=CARD).pack(side="left")
        self.label(top, "?" if result["score"] is None else str(result["score"]), 34, LEVEL_COLOR[level], bold=True).pack(side="right")
        name = self.label(card, result["name"], 18, RARITY_COLOR.get(result["rarity"], TEXT),
                          bold=True, justify="left", anchor="w")
        name.pack(fill="x", pady=(12, 0))
        self.label(card, f"{level} · Lõi {adv.RARITIES.get(result['rarity'], '')}", 13,
                   LEVEL_COLOR[level], anchor="w").pack(fill="x", pady=(2, 10))
        wrapped = [name]
        for reason in result["reasons"]:
            wrapped.append(self.label(card, reason, 14, justify="left", anchor="w"))
            wrapped[-1].pack(fill="x", pady=1)
        wrapped.append(self.label(card, result["text"].replace("(?)", "…"), 11, MUTED,
                                  justify="left", anchor="nw"))
        wrapped[-1].pack(fill="both", expand=True, pady=(12, 0))

        def wrap(event):
            for item in wrapped:
                item.config(wraplength=max(event.width - 44, 80))
        card.bind("<Configure>", wrap)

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
