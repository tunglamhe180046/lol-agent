"""Màn hình TFT của app: kế hoạch đội hình chọn trước trận và sổ lõi do người chơi tự ghi."""
import threading
import tkinter as tk
from tkinter import ttk

import tft
import tft_augments
import tft_set

COST_COLOR = {1: "#9aa5b8", 2: "#4fd08a", 3: "#5aa9f0", 4: "#d57bf0", 5: "#e8b94a", 7: "#ef7d72"}
ANY_TRAIT, ANY_CARRY = "Mọi tộc hệ", "Mọi chủ lực"


class TftScreen:
    def __init__(self, app):
        self.app = app
        self.planner = self.book = None
        self.plans, self.chosen = None, 0   # None: đang tính
        self.error = None
        self.notes = []                     # tên các lõi đã ghi vào sổ
        self.in_match = False
        self.request = 0

    # ---- Thanh chọn ----

    def build_toolbar(self, bar):
        app = self.app
        self.trait, self.carry, self.style = (tk.StringVar(value=v) for v in (
            ANY_TRAIT, ANY_CARRY, tft.STYLES["any"]))
        self.boxes = {}
        for title, variable, width in (("Tộc hệ", self.trait, 13), ("Chủ lực", self.carry, 14),
                                       ("Lối chơi", self.style, 25)):
            app.label(bar, title, 11, app.colors["muted"]).pack(side="left")
            box = ttk.Combobox(bar, textvariable=variable, state="readonly", width=width, font=(app.font, 11))
            box.pack(side="left", padx=(6, 12))
            box.bind("<<ComboboxSelected>>", lambda _, v=variable: self.changed(v))
            self.boxes[title] = box
        self.boxes["Lối chơi"]["values"] = list(tft.STYLES.values())

    def changed(self, variable):
        # Chủ lực đã quyết định tộc hệ và lối chơi, nên hai bên loại trừ nhau.
        if variable is self.carry and self.carry.get() != ANY_CARRY:
            self.trait.set(ANY_TRAIT)
            self.style.set(tft.STYLES["any"])
        elif variable is not self.carry:
            self.carry.set(ANY_CARRY)
        self.app.root.focus_set()
        self.compute()

    def compute(self):
        """Tính ở luồng riêng để cửa sổ không đứng."""
        self.request += 1
        self.plans, self.chosen, self.error = None, 0, None
        request, trait, carry = self.request, self.trait.get(), self.carry.get()
        style = next(k for k, v in tft.STYLES.items() if v == self.style.get())

        def run():
            try:
                if self.planner is None:
                    planner = tft.Planner()
                    self.book = tft_augments.Handbook(planner)
                    self.planner = planner
                p = self.planner
                plans = p.directions(
                    next((k for k in tft_set.BREAKPOINTS if p.traits[k] == trait), None),
                    next((u["name"] for u in p.pool if u["show"] == carry), None), style)
                self.app.events.put(("plans", (request, plans, None)))
            except Exception as error:  # đưa lỗi ra màn hình thay vì đứng mãi ở "Đang tính"
                self.app.events.put(("plans", (request, [], str(error))))
        threading.Thread(target=run, daemon=True).start()

    def receive(self, value):
        request, plans, error = value
        if request != self.request:
            return  # người dùng đã đổi lựa chọn khác
        self.plans, self.error = plans, error
        if self.planner:
            p = self.planner
            self.boxes["Tộc hệ"]["values"] = [ANY_TRAIT, *sorted(p.traits[t] for t in tft_set.BREAKPOINTS)]
            self.boxes["Chủ lực"]["values"] = [ANY_CARRY, *sorted(
                u["show"] for u in p.pool if not u["tank"] and u["name"] not in tft.SUPPORTS)]
        if plans:
            self.log_plan()

    def log_plan(self):
        p = self.plans[self.chosen]
        self.app.log.event("tft_plan", carry=p["carry"], main=p["main"], team=p["team"])

    # ---- Vẽ ----

    def show(self, parent):
        app = self.app
        if not self.plans:
            text = (f"Chưa lập được kế hoạch: {self.error}" if self.error else "Đang tính các hướng đi..."
                    if self.plans is None else "Không có đội nào hợp lựa chọn này. Hãy đổi tộc hệ hoặc lối chơi.")
            app.label(parent, text, 15, app.colors["muted"], wraplength=900).pack(expand=True)
            return
        body = tk.Frame(parent, bg=app.colors["bg"])
        body.pack(fill="both", expand=True, pady=(10, 0))
        body.rowconfigure(0, weight=1)
        for column, (weight, draw) in enumerate(((5, self.draw_list), (11, self.draw_plan), (7, self.draw_notes))):
            body.columnconfigure(column, weight=weight, uniform="tft")
            box = tk.Frame(body, bg=app.colors["card"], padx=12, pady=8)
            box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
            box.pack_propagate(False)
            draw(box)

    def clickable(self, widget, action):
        widget.config(cursor="hand2")
        widget.bind("<Button-1>", lambda _: action())
        for child in widget.winfo_children():
            self.clickable(child, action)

    def pick(self, index):
        self.chosen = index
        self.log_plan()
        self.app.show()

    def ease_color(self, ease):
        return self.app.level_color[{"Dễ": "Rất hợp", "Vừa": "Tạm", "Khó": "Không hợp"}[tft.ease_label(ease)]]

    def draw_list(self, box):
        app, colors = self.app, self.app.colors
        app.heading(box, "Hướng đi")
        for index, p in enumerate(self.plans):
            on = index == self.chosen
            shade = colors["line"] if on else colors["card"]
            row = tk.Frame(box, bg=shade, padx=8, pady=7)
            row.pack(fill="x", pady=2)
            unit = self.planner.units[p["carry"]]
            tk.Label(row, image=app.icon(unit["icon"], 40), bg=shade).pack(side="left", anchor="n")
            words = tk.Frame(row, bg=shade, padx=8)
            words.pack(side="left", fill="x", expand=True)
            app.label(words, unit["show"], 12, bold=on, anchor="w", pady=0).pack(fill="x")
            app.label(words, f"{self.planner.traits[p['main']]}, {p['stars']} sao", 10, colors["muted"],
                      anchor="w", pady=0).pack(fill="x")
            app.label(words, f"{tft.ease_label(p['ease'])}, khoảng {p['gold'][0]} vàng", 10, self.ease_color(p["ease"]), bold=True,
                      anchor="w", pady=0).pack(fill="x")
            self.clickable(row, lambda i=index: self.pick(i))
        app.wrapped(box, "Độ dễ tính từ số vàng trung bình để tìm đủ chủ lực, không phải tỉ lệ thắng. "
                         "Kế hoạch lập trước trận và không tự đổi theo trận.", 9, colors["muted"])

    def units_row(self, box, title, names, carry):
        app, card = self.app, self.app.colors["card"]
        line = tk.Frame(box, bg=card)
        line.pack(fill="x", pady=(2, 0))
        app.label(line, title, 10, app.colors["muted"], width=6, anchor="w").pack(side="left")
        for name in names:
            unit = self.planner.units[name]
            cell = tk.Frame(line, bg=card)
            cell.pack(side="left", padx=2)
            tk.Label(cell, image=app.icon(unit["icon"], 38), bg=COST_COLOR[unit["cost"]],
                     borderwidth=2 if name != carry else 4).pack()
            short = unit["show"].split(" (")[0]
            app.label(cell, short if len(short) < 9 else short[:7] + "…", 8,
                      app.colors["text"] if name == carry else app.colors["muted"], pady=0).pack()

    def draw_plan(self, box):
        app, colors, p = self.app, self.app.colors, self.plans[self.chosen]
        units, show = self.planner.units, lambda n: self.planner.units[n]["show"]
        app.heading(box, f"{self.planner.traits[p['main']]}, chủ lực {show(p['carry'])}")
        self.units_row(box, "Cấp 4", p["early"], p["carry"])
        self.units_row(box, "Cấp 6", p["middle"], p["carry"])
        self.units_row(box, f"Cấp {p['size']}", p["team"], p["carry"])
        app.wrapped(box, ", ".join(f"{self.planner.traits[t]} {n}" for t, _, n, _ in p["active"][:7]), 10,
                    app.level_color["Rất hợp"])
        alone, crowded = p["gold"]
        app.wrapped(box, f"Tìm {show(p['carry'])} {p['stars']} sao ở cấp {p['level']}: khoảng {alone} vàng, "
                         f"có thêm người tranh thì {crowded or 'gần như không đủ bản'} vàng. "
                    + (f"Thấy nhiều người cùng tìm thì chuyển sang hướng {show(p['backup'])}."
                       if p["backup"] else ""), 10)
        if p["locked"]:
            app.wrapped(box, "Phải mở khóa: " + "; ".join(
                f"{show(n)} ({tft_set.UNLOCKS[n]})" for n in p["locked"][:3]), 9, app.level_color["Tạm"], pady=0)

        for name, items in p["items"]:
            line = tk.Frame(box, bg=colors["card"])
            line.pack(fill="x", pady=(3, 0))
            tk.Label(line, image=app.icon(units[name]["icon"], 26), bg=colors["card"]).pack(side="left")
            for item in items:
                item = self.planner.items[item]
                tk.Label(line, image=app.icon(item["icon"], 26), bg=colors["card"]).pack(side="left", padx=(8, 3))
                for part in item["parts"]:
                    tk.Label(line, image=app.icon(self.planner.components[part]["icon"], 16),
                             bg=colors["card"]).pack(side="left")
        app.heading(box, "Đầu mỗi giai đoạn")
        for when, level, text in p["roadmap"]:
            line = tk.Frame(box, bg=colors["card"])
            line.pack(fill="x")
            app.label(line, when, 11, "#e8b94a", bold=True, width=4, anchor="nw", pady=0).pack(side="left", anchor="n")
            words = tk.Frame(line, bg=colors["card"])
            words.pack(side="left", fill="x", expand=True)
            app.wrapped(words, f"Cấp {level}. {text}", 10, pady=0)
        app.heading(box, "Vòng đi chợ và lúc chọn đồ")
        columns = tk.Frame(box, bg=colors["card"])
        columns.pack(fill="x")
        for column, (title, group) in enumerate((
                ("Đánh đau mà vẫn thua, tuyến trước sập sớm", "tank"),
                ("Trụ được lâu mà không hạ nổi địch", "damage"))):
            columns.columnconfigure(column, weight=1, uniform="carousel")
            cell = tk.Frame(columns, bg=colors["card"])
            cell.grid(row=0, column=column, sticky="nsew")
            app.wrapped(cell, title, 10, colors["muted"], margin=6, pady=0)
            line = tk.Frame(cell, bg=colors["card"])
            line.pack(fill="x")
            for part in p["carousel"][group]:
                tk.Label(line, image=app.icon(self.planner.components[part]["icon"], 28),
                         bg=colors["card"]).pack(side="left", padx=(0, 4))
            app.wrapped(cell, ", ".join(self.planner.components[x]["name"] for x in p["carousel"][group]), 9,
                        margin=6, pady=0)

    # ---- Sổ lõi ----

    def draw_notes(self, box):
        app, colors = self.app, self.app.colors
        top = tk.Frame(box, bg=colors["card"])
        top.pack(fill="x")
        app.label(top, "Lõi đang có", 14, bold=True).pack(side="left")
        if self.notes:
            clear = app.label(top, "Trận mới, xóa sổ", 10, colors["muted"])
            clear.pack(side="right")
            self.clickable(clear, self.clear)
        if len(self.notes) < tft_augments.LIMIT:
            self.typed = tk.StringVar()
            entry = tk.Entry(box, textvariable=self.typed, bg=colors["line"], fg=colors["text"], relief="flat",
                             insertbackground=colors["text"], font=(app.font, 12))
            entry.pack(fill="x", ipady=5)
            hint = app.label(box, "Gõ vài chữ của tên lõi vừa chọn, Enter để thêm", 9, colors["muted"], anchor="w")
            hint.pack(fill="x")
            self.found = tk.Listbox(box, height=6, activestyle="none", bg=colors["line"], fg=colors["text"],
                                    font=(app.font, 11), borderwidth=0, highlightthickness=0)
            self.entry, self.hint = entry, hint
            self.typed.trace_add("write", lambda *_: self.suggest())
            entry.bind("<Return>", lambda _: self.add(self.found.get(0) if self.found.size() else None))
            self.found.bind("<<ListboxSelect>>", lambda _: self.found.curselection() and self.add(
                self.found.get(self.found.curselection()[0])))
        if not self.notes:
            app.wrapped(box, "Mỗi khi chọn xong một lõi, ghi vào đây. App giữ lại cho tới hết trận và nhắc cách "
                             "khai thác, để bạn không bỏ phí lõi nào.", 11, colors["muted"])
        size = 10 if len(self.notes) < 4 else 9
        for name in self.notes:
            self.draw_note(box, self.book.augments[name], size)

    def draw_note(self, box, augment, size):
        app, colors = self.app, self.app.colors
        tk.Frame(box, bg=colors["line"], height=1).pack(fill="x", pady=5)
        line = tk.Frame(box, bg=colors["card"])
        line.pack(fill="x")
        tk.Label(line, image=app.icon(augment["icon"], 28), bg=colors["card"]).pack(side="left", anchor="n")
        remove = app.label(line, "Bỏ", 9, colors["muted"])
        remove.pack(side="right", anchor="n")
        self.clickable(remove, lambda: self.remove(augment["name"]))
        words = tk.Frame(line, bg=colors["card"], padx=6)
        words.pack(side="left", fill="x", expand=True)
        app.wrapped(words, augment["name"].split(" (")[0], 11, bold=True, pady=0)
        app.wrapped(words, augment["fit"], 9, app.level_color["Tạm" if augment["bound"] else "Rất hợp"], pady=0)
        text, crowded = augment["text"], len(self.notes) >= 3
        if not crowded:  # đủ ba lõi thì nhường chỗ cho lời nhắc, thứ cần xem trong trận
            app.wrapped(box, text if len(text) < 150 else text[:148].rsplit(" ", 1)[0] + "…", 9, colors["muted"], pady=0)
        for tip in augment["tips"][:3 if len(self.notes) < 3 else 2]:
            app.wrapped(box, "• " + tip, size, pady=0)
        if augment["traits"] and len(self.notes) < tft_augments.LIMIT:
            steps, members = self.book.members(augment["traits"][0])
            app.wrapped(box, f"Mốc {'/'.join(map(str, steps))}: " + ", ".join(
                f"{u['show'].split(' (')[0]} {u['cost']}" + ("*" if u["locked"] else "") for u in members[:8])
                + ". Số là giá, * là phải mở khóa.", 9, "#5aa9f0", pady=0)

    def suggest(self):
        names = self.book.find(self.typed.get(), 6)
        self.found.delete(0, "end")
        for name in names:
            self.found.insert("end", name)
        if names:
            self.found.pack(fill="x", after=self.hint)
        else:
            self.found.pack_forget()
        self.hint.config(text="Không thấy lõi nào có tên này" if self.typed.get().strip() and not names else
                         "Gõ vài chữ của tên lõi vừa chọn, Enter để thêm")

    def add(self, name):
        if name and name not in self.notes and len(self.notes) < tft_augments.LIMIT:
            self.notes.append(name)
            self.app.log.event("tft_augment", name=name)
            self.app.show()

    def remove(self, name):
        self.notes.remove(name)
        self.app.show()

    def clear(self):
        self.notes = []
        self.app.show()
