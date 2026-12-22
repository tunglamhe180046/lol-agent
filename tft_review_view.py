"""Tab Sau trận: người dùng đưa bộ ảnh TFT vào, app đọc từng bàn và đánh giá lối chơi."""
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

import cv2
import numpy as np
from PIL import Image, ImageGrab, ImageTk

import tft
import tft_review
import vision

SIDES = {"mine": "Bàn của tôi", "enemy": "Đối thủ"}
TONE = {"good": "Rất hợp", "warn": "Tạm", "bad": "Không hợp"}
LOCKED = ("Đang có trận TFT nên phần này tạm khóa, vì Riot không cho xem đội hình đối thủ bằng app trong trận. "
          "Ảnh bạn thêm vẫn được giữ và sẽ được đọc khi hết trận.")
IMAGES = [("Ảnh", "*.png *.jpg *.jpeg *.webp *.bmp"), ("Mọi file", "*.*")]


class ReviewScreen:
    def __init__(self, app):
        self.app = app
        self.shots = []         # {side, image, name, board, units, picked, removed, error}
        self.reader = self.planner = None
        self.wake = threading.Event()
        self.locked = False
        self.verdict = []

    def build(self, tab):
        app, colors = self.app, self.app.colors
        bar = tk.Frame(tab, bg=colors["bg"], pady=10)
        bar.pack(fill="x")
        for text, action in (("Thêm ảnh bàn của tôi", lambda: self.browse("mine")),
                             ("Thêm ảnh bàn đối thủ", lambda: self.browse("enemy")),
                             ("Dán ảnh (Ctrl+V)", self.paste), ("Xóa hết", self.clear)):
            tk.Button(bar, text=text, command=action, relief="flat", cursor="hand2", padx=12, pady=4,
                      font=(app.font, 11), bg=colors["line"], fg=colors["text"],
                      activebackground=colors["line"], activeforeground=colors["text"]).pack(side="left", padx=(0, 8))
        self.note = app.label(bar, "", 10, colors["muted"])
        self.note.pack(side="left")
        body = tk.Frame(tab, bg=colors["bg"])
        body.pack(fill="both", expand=True)
        body.rowconfigure(0, weight=1)
        for column, weight in ((0, 3), (1, 2)):
            body.columnconfigure(column, weight=weight, uniform="review")
        left = tk.Frame(body, bg=colors["bg"])
        left.grid(row=0, column=0, sticky="nsew")
        self.canvas = tk.Canvas(left, bg=colors["bg"], highlightthickness=0)
        scroll = ttk.Scrollbar(left, command=self.canvas.yview)
        self.canvas.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.list = tk.Frame(self.canvas, bg=colors["bg"])
        inside = self.canvas.create_window(0, 0, window=self.list, anchor="nw")
        self.list.bind("<Configure>", lambda _: self.canvas.config(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfig(inside, width=e.width))
        self.right = tk.Frame(body, bg=colors["card"], padx=14, pady=10)
        self.right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self.right.pack_propagate(False)
        app.root.bind("<Control-v>", self.shortcut)
        app.root.bind("<MouseWheel>", self.wheel)
        self.show()

    def open_now(self):
        return self.app.tabs.select() == str(self.app.review_tab)

    def wheel(self, event):
        if self.open_now() and self.list.winfo_height() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-event.delta // 120, "units")

    def shortcut(self, _):
        if self.open_now():
            self.paste()

    # ---- Thêm ảnh ----

    def browse(self, side):
        self.add_files(side, filedialog.askopenfilenames(parent=self.app.root, filetypes=IMAGES,
                                                         title=f"Chọn ảnh: {SIDES[side]}"))

    def paste(self):
        """Ảnh vừa chụp, hoặc các file ảnh vừa chép trong Explorer. Bấm nhãn trên ảnh để đổi bên."""
        content = ImageGrab.grabclipboard()
        if isinstance(content, Image.Image):
            image = cv2.cvtColor(np.asarray(content.convert("RGB")), cv2.COLOR_RGB2BGR)
            self.add("mine", image, "ảnh dán")
        elif content:
            self.add_files("mine", content)
        else:
            self.note.config(text="Trong bộ nhớ tạm không có ảnh nào")

    def add_files(self, side, paths):
        bad = []
        for path in paths:
            try:
                self.add(side, vision.load_image(path), Path(path).name)
            except (OSError, ValueError, cv2.error):
                bad.append(Path(path).name)
        if bad:
            self.note.config(text="Không mở được: " + ", ".join(bad[:3]))

    def add(self, side, image, name):
        self.shots.append({"side": side, "image": image, "name": name, "board": None, "units": [], "maybe": [],
                           "picked": set(), "removed": set(), "error": None, "thumb": None})
        self.note.config(text="")
        self.show()
        if not self.wake.is_set():
            self.wake.set()
            threading.Thread(target=self.work, daemon=True).start()

    def clear(self):
        self.shots = []
        self.show()

    # ---- Luồng đọc ảnh ----

    def work(self):
        """Đọc lần lượt các ảnh chưa đọc. Đang có trận TFT thì chờ, 5 giây hỏi lại một lần."""
        send = lambda *value: self.app.events.put(("review", value))
        try:
            while not self.app.closing.is_set():
                shot = next((s for s in list(self.shots) if s["board"] is None and not s["error"]), None)
                if shot is None:
                    return
                if tft_review.in_tft_match(self.app.advisor):
                    send("locked", None, None)
                    self.app.closing.wait(5)
                    continue
                send("open", None, None)
                try:
                    if self.reader is None:
                        self.planner = self.app.tft.planner or tft.Planner()
                        self.reader = tft_review.BoardReader(self.planner)
                    shot["board"] = self.reader.read(shot["image"])
                except Exception as error:  # một ảnh hỏng không được chặn các ảnh sau
                    shot["error"] = str(error) or type(error).__name__
                    self.app.log.event("error", where="đọc ảnh sau trận", detail=shot["error"][:500])
                send("read", shot, None)
        finally:
            self.wake.clear()

    def receive(self, value):
        kind, shot, _ = value
        if kind in ("locked", "open"):
            if self.locked != (kind == "locked"):
                self.locked = kind == "locked"
                self.show()
            return
        if shot["board"]:
            self.app.log.event("tft_review", side=shot["side"], round=shot["board"]["round"],
                               traits=shot["board"]["traits"])
        self.solve(shot)
        if any(s["board"] is None and not s["error"] for s in self.shots) and not self.wake.is_set():
            self.wake.set()  # ảnh được thêm đúng lúc luồng cũ vừa xong
            threading.Thread(target=self.work, daemon=True).start()

    def solve(self, shot):
        """Tính lại tướng của một ảnh, rồi đánh giá lại cả trận."""
        board = shot["board"]
        if board:
            sure, maybe, shot["fit"] = tft_review.solve(
                self.planner, board["traits"], shot["picked"],
                board["level"] if shot["side"] == "mine" else None, board["gap"])
            shot["units"] = [n for n in self.planner.units if n in set(sure) - shot["removed"]]
            shot["maybe"] = [n for n in maybe if n not in shot["units"] and n not in shot["removed"]]
        boards = [{**s["board"], "side": s["side"], "units": s["units"]} for s in self.shots
                  if s["board"] and (s["board"]["traits"] or s["units"])]
        self.verdict = tft_review.review(self.planner, boards) if self.planner and boards else []
        self.show()

    # ---- Vẽ ----

    def show(self):
        app, colors = self.app, self.app.colors
        for box in (self.list, self.right):
            for child in box.winfo_children():
                child.destroy()
        for shot in self.shots:
            self.draw_shot(shot)
        if not self.shots:
            app.wrapped(self.list, "Chơi xong, đưa các ảnh chụp bàn cờ vào đây: bàn của bạn ở vài vòng khác nhau, và "
                                   "bàn của từng đối thủ. Ảnh cả màn hình là tốt nhất, vì app đọc bảng tộc hệ bên "
                                   "trái.", 13, colors["muted"], pady=20)
        self.list.update_idletasks()
        app.heading(self.right, "Đánh giá lối chơi")
        waiting = sum(s["board"] is None and not s["error"] for s in self.shots)
        if self.locked:
            app.wrapped(self.right, LOCKED, 11, app.level_color["Tạm"])
            return
        if waiting:
            app.wrapped(self.right, f"Đang đọc {waiting} ảnh...", 11, colors["muted"])
        if not self.shots:
            app.wrapped(self.right, "Có ảnh là app chỉ ra: hướng chơi của bạn, chỗ chậm nhịp, mốc tộc hệ còn thiếu, "
                                    "ai tranh tướng với bạn và hướng nào còn trống.", 11, colors["muted"])
        for kind, text in self.verdict:
            line = tk.Frame(self.right, bg=colors["card"])
            line.pack(fill="x", pady=4)
            tk.Frame(line, bg=app.level_color[TONE[kind]] if kind in TONE else colors["line"],
                     width=4).pack(side="left", fill="y", padx=(0, 10))
            words = tk.Frame(line, bg=colors["card"])
            words.pack(side="left", fill="x", expand=True)
            app.wrapped(words, text, 11, pady=0)
        if self.verdict:
            app.wrapped(self.right, "Đánh giá theo luật chung và những gì đọc được từ ảnh, không phải tỉ lệ thắng.", 9,
                        colors["muted"])

    def draw_shot(self, shot):
        app, colors = self.app, self.app.colors
        card = colors["card"]
        box = tk.Frame(self.list, bg=card, padx=10, pady=8)
        box.pack(fill="x", pady=(0, 6))
        if shot["thumb"] is None:
            small = Image.fromarray(cv2.cvtColor(shot["image"], cv2.COLOR_BGR2RGB))
            small.thumbnail((170, 120))
            shot["thumb"] = ImageTk.PhotoImage(small)
        tk.Label(box, image=shot["thumb"], bg=card).pack(side="left", anchor="n")
        words = tk.Frame(box, bg=card, padx=10)
        words.pack(side="left", fill="x", expand=True)
        top = tk.Frame(words, bg=card)
        top.pack(fill="x")
        side = app.label(top, f"{SIDES[shot['side']]} ⇄", 12, "#5aa9f0" if shot["side"] == "mine" else "#ef7d72", bold=True)
        side.pack(side="left")
        app.tft.clickable(side, lambda: self.swap(shot))
        drop = app.label(top, "Bỏ ảnh", 9, colors["muted"])
        drop.pack(side="right")
        app.tft.clickable(drop, lambda: self.drop(shot))
        board = shot["board"]
        if board is None:
            app.wrapped(words, f"Không đọc được: {shot['error']}" if shot["error"] else "Đang chờ đọc...", 10,
                        colors["muted"])
            return
        facts = [f"vòng {board['round']}" if board["round"] else None]
        if shot["side"] == "mine":  # xem bàn người khác thì cấp và vàng trên màn hình vẫn là của mình
            facts += [f"cấp {board['level']}" if board["level"] else None,
                      f"{board['gold']} vàng" if board["gold"] is not None else None]
        app.label(top, "  " + ", ".join(f for f in facts if f), 10, colors["muted"]).pack(side="left")
        if not board["traits"]:
            app.wrapped(words, "Không thấy bảng tộc hệ. Hãy dùng ảnh cả màn hình, hoặc thêm tướng bằng tay.", 10,
                        app.level_color["Tạm"])
        else:
            app.wrapped(words, ", ".join(f"{self.planner.traits[t]} {'?' if n is None else n}"
                                         for t, n in board["traits"].items())
                        + (". Có dòng đọc hụt." if board["gap"] else ""), 10, app.level_color["Rất hợp"])
        if shot["units"]:
            self.unit_row(words, "Có trên bàn (bấm để bỏ)", shot["units"], lambda n: self.toggle(shot, n, False), 32)
        if shot["maybe"]:
            self.unit_row(words, "Có thể có (bấm nếu đúng)", shot["maybe"], lambda n: self.toggle(shot, n, True), 24)
        line = tk.Frame(words, bg=card)
        line.pack(fill="x", pady=(4, 0))
        app.label(line, "Thêm tướng", 9, colors["muted"]).pack(side="left")
        shown = {u["show"]: n for n, u in self.planner.units.items()}
        choice = ttk.Combobox(line, values=sorted(shown), state="readonly", width=16, font=(app.font, 9))
        choice.pack(side="left", padx=6)
        choice.bind("<<ComboboxSelected>>", lambda _: self.toggle(shot, shown[choice.get()], True))

    def unit_row(self, parent, title, names, action, size):
        app, card = self.app, self.app.colors["card"]
        app.label(parent, title, 9, app.colors["muted"], anchor="w", pady=0).pack(fill="x")
        line = tk.Frame(parent, bg=card)
        line.pack(fill="x")
        for name in names[:11]:
            cell = tk.Frame(line, bg=card)
            cell.pack(side="left", padx=(0, 3))
            tk.Label(cell, image=app.icon(self.planner.units[name]["icon"], size), bg=card, borderwidth=0).pack()
            short = self.planner.units[name]["show"].split(" (")[0]
            app.label(cell, short if len(short) < 8 else short[:6] + "…", 7, app.colors["muted"], pady=0).pack()
            app.tft.clickable(cell, lambda n=name: action(n))

    def swap(self, shot):
        shot["side"] = "enemy" if shot["side"] == "mine" else "mine"
        self.solve(shot)

    def drop(self, shot):
        self.shots.remove(shot)
        self.solve({"board": None})

    def toggle(self, shot, name, present):
        (shot["picked"] if present else shot["removed"]).add(name)
        (shot["removed"] if present else shot["picked"]).discard(name)
        self.solve(shot)
