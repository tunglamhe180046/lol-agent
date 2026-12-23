"""Tab Chọn tướng: gợi ý tướng dễ và tướng đội đang cần, từ những tướng đang có ở phòng chọn."""
import tkinter as tk
from tkinter import ttk

import champion_pick as pick
import vision

LEVELS = {"Dễ": "Rất hợp", "Vừa": "Tạm", "Khó": "Không hợp"}
ROLE_NOTES = {"assassin": "Nhóm khó nhất với người mới"}


class PickScreen:
    def __init__(self, app, tab):
        self.app, self.tab = app, tab
        self.guide = pick.ChampionGuide(app.advisor.champions, app.advisor.profile)
        self.reset()
        self.show()

    def reset(self):
        self.seen = {"bench": [], "team": [], "cards": [], "mine": None, "sure": False}  # app đọc được
        self.manual, self.mates = [], []    # người chơi tự thêm: tướng chọn được, tướng đồng đội
        self.removed = set()                # tướng app đọc nhầm, người chơi đã bỏ
        self.me = None                      # người chơi tự chỉ tướng của mình
        self.chosen = None

    def receive(self, seen):
        """App vừa đọc được phòng chọn."""
        before, self.seen = self.mine(), seen
        if self.me and self.me not in self.team():
            self.me = None  # đã đổi tướng, để app nhận lại
        if self.mine() != before:
            self.app.guide.preview = None  # cầm tướng khác thì hướng dẫn theo tướng mới
        self.show()

    def clear(self):
        self.reset()
        self.app.guide.preview = None
        self.show()

    # ---- Ai đang cầm gì ----

    def team(self):
        return [i for i in dict.fromkeys(self.seen["team"] + self.mates) if i not in self.removed]

    def mine(self):
        mine = self.me or self.seen["mine"]
        return mine if mine not in self.removed else None

    def options(self):
        """Tướng người chơi lấy được: thẻ của mình, tướng đang cầm, hàng chờ, và tướng tự thêm."""
        held = [self.mine()] if self.mine() else []
        every = self.seen["cards"] + held + self.seen["bench"] + self.manual
        return [i for i in dict.fromkeys(every) if i not in self.removed]

    def others(self):
        return [i for i in self.team() if i != self.mine()]

    def add(self, champion_id, mate=False):
        self.removed.discard(champion_id)
        group = self.mates if mate else self.manual
        if champion_id not in group:
            group.append(champion_id)
        self.chosen = champion_id
        self.show()

    def remove(self, champion_id):
        for group in (self.manual, self.mates):
            if champion_id in group:
                group.remove(champion_id)
        self.removed.add(champion_id)
        self.show()

    def claim(self, champion_id):
        """Người chơi bấm vào ảnh trong hàng đội: đây là tướng của mình."""
        self.me = self.chosen = champion_id
        self.show()

    def choose(self, champion_id):
        self.chosen = champion_id
        self.show()

    def use(self, champion_id):
        """Mở hướng dẫn lên đồ và lõi của tướng này ở tab Trong trận."""
        self.app.choice.set(self.guide.cards[champion_id]["name"])
        self.app.pick()
        self.app.tabs.select(self.app.main_tab)

    def teach(self, champion_id):
        """Mở tab Hướng dẫn chơi cho tướng này, không đổi tướng đang chọn của app."""
        self.app.guide.preview = champion_id
        self.app.guide.show()
        self.app.tabs.select(self.app.guide_tab)

    def color(self, card):
        return self.app.level_color[LEVELS[card["level"]]]

    # ---- Vẽ ----

    def show(self):
        app, colors = self.app, self.app.colors
        app.guide.show()
        for child in self.tab.winfo_children():
            child.destroy()
        self.draw_lobby()
        body = tk.Frame(self.tab, bg=colors["bg"])
        body.pack(fill="both", expand=True, pady=(8, 0))
        body.rowconfigure(0, weight=1)
        for column, (weight, draw) in enumerate(((3, self.draw_roles), (1, self.draw_detail))):
            body.columnconfigure(column, weight=weight, uniform="pick")
            box = tk.Frame(body, bg=colors["card"], padx=12, pady=8)
            box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 8, 0))
            box.pack_propagate(False)
            draw(box)

    def draw_lobby(self):
        app, colors = self.app, self.app.colors
        box = tk.Frame(self.tab, bg=colors["card"], padx=12, pady=8)
        box.pack(fill="x", pady=(10, 0))
        options, team, mine = self.options(), self.team(), self.mine()
        top = tk.Frame(box, bg=colors["card"])
        top.pack(fill="x")
        app.label(top, "Phòng chọn tướng", 14, bold=True).pack(side="left")
        if options or team:
            clear = app.label(top, "Xóa hết", 10, colors["muted"])
            clear.pack(side="right", padx=(12, 0))
            app.tft.clickable(clear, self.clear)
        self.entry(top, "Thêm đồng đội", True)
        self.entry(top, "Thêm tướng chọn được", False)
        if not options and not team:
            app.wrapped(box, "Bật app rồi vào phòng chọn tướng ARAM. App đọc thẻ tướng, tướng bạn đang cầm, đội mình và "
                             "hàng chờ, rồi gợi ý tướng dễ và tướng đội đang cần. App đọc sót thì gõ tên vào hai ô trên.",
                        11, colors["muted"])
            return
        fits, lacking = self.guide.for_team(options, self.others())
        self.draw_team(box, team, mine, lacking)
        easy, note = self.guide.suggest(options, self.others())
        if not options:
            return
        columns = tk.Frame(box, bg=colors["card"])
        columns.pack(fill="x", pady=(6, 0))
        for column in range(2):
            columns.columnconfigure(column, weight=1, uniform="suggest")
        both = {c["id"] for c in easy if c["level"] == "Dễ"} & {c["id"] for c in fits}
        easy.sort(key=lambda c: c["id"] not in both)  # vừa dễ vừa hợp đội thì đứng đầu
        left, right = (tk.Frame(columns, bg=colors["card"]) for _ in range(2))
        left.grid(row=0, column=0, sticky="new")
        right.grid(row=0, column=1, sticky="new", padx=(12, 0))
        app.label(left, "1. Hợp người mới", 12, "#5aa9f0", bold=True, anchor="w").pack(fill="x")
        for card in easy:
            why = ("vừa dễ vừa hợp đội" if card["id"] in both else "dễ bấm nhưng phải dựa vào đồng đội" if card["helper"]
                   else (card["good"] or card["bad"] or [""])[0])
            self.draw_pick(left, card, why, card["id"] in both)
        if easy[0]["level"] != "Dễ" or any(c["helper"] for c in easy):
            app.wrapped(left, note, 10, app.level_color["Tạm"])
        app.label(right, "2. Đội đang cần, kể cả khó", 12, "#5aa9f0", bold=True, anchor="w").pack(fill="x")
        for card in fits:
            self.draw_pick(right, card, ", ".join(card["why"][:2]), card["id"] in both)
        if not fits:
            others = len(self.others())
            app.wrapped(right, "Chưa đọc được đội mình nên chưa biết thiếu gì." if not others else
                        "Đội không thiếu gì rõ rệt, cứ chọn tướng dễ." if not lacking else
                        "Chưa có tướng nào bù được phần đội thiếu.", 11, colors["muted"])
        shown = {c["id"] for c in easy + fits}
        rest = [c for c in self.guide.rank(options) if c["id"] not in shown]
        if rest:
            row = tk.Frame(box, bg=colors["card"])
            row.pack(fill="x", pady=(6, 0))
            app.label(row, "Còn lại", 10, colors["muted"]).pack(side="left", padx=(0, 6))
            for card in rest[:10]:
                face = tk.Label(row, image=app.icon(card["icon"], 28), bg=colors["card"])
                face.pack(side="left", padx=(0, 4))
                app.tft.clickable(face, lambda i=card["id"]: self.choose(i))

    def entry(self, top, title, mate):
        app = self.app
        typed = tk.StringVar()
        entry = ttk.Combobox(top, textvariable=typed, values=app.names, width=13, font=(app.font, 11))
        entry.pack(side="right")
        entry.bind("<KeyRelease>", lambda e: e.keysym in ("Return", "Up", "Down", "Escape", "Tab") or entry.config(
            values=[n for n in app.names if vision.normalize(typed.get()) in vision.normalize(n)]))
        for event in ("<Return>", "<<ComboboxSelected>>"):
            entry.bind(event, lambda _: self.typed_champion(typed.get(), mate))
        app.label(top, title, 10, app.colors["muted"]).pack(side="right", padx=(12, 6))

    def typed_champion(self, text, mate=False):
        try:
            self.add(self.app.advisor.champion(text)["id"], mate)
        except LookupError as error:
            self.app.status.config(text=str(error))

    def draw_team(self, box, team, mine, lacking):
        app, colors = self.app, self.app.colors
        row = tk.Frame(box, bg=colors["card"])
        row.pack(fill="x", pady=(4, 0))
        app.label(row, "Đội mình", 11, colors["muted"]).pack(side="left", padx=(0, 8))
        for i in team:
            card = self.guide.cards[i]
            cell = tk.Frame(row, bg=colors["card"], highlightthickness=2,
                            highlightbackground="#e8b94a" if i == mine else colors["card"])
            cell.pack(side="left", padx=(0, 4))
            tk.Label(cell, image=app.icon(card["icon"], 36), bg=colors["card"]).pack()
            app.tft.clickable(cell, lambda i=i: self.claim(i))
        words = tk.Frame(row, bg=colors["card"], padx=8)
        words.pack(side="left", fill="x", expand=True)
        if mine:
            sure = self.me or self.seen["sure"]
            text = f"Bạn đang cầm {self.guide.cards[mine]['name']}" + (
                "" if sure else " (app đoán, sai thì bấm vào đúng ảnh)")
        elif self.seen["cards"]:
            text = "Bạn đang chọn giữa " + " và ".join(self.guide.cards[i]["name"] for i in self.seen["cards"])
        elif team:
            text = "Bấm vào ảnh tướng của bạn"
        else:
            text = "Chưa đọc được đội mình"
        app.label(words, text, 11, "#e8b94a", anchor="w", pady=0).pack(fill="x")
        if self.others():
            known = f"Đội đang thiếu: {', '.join(lacking[:3])}" if lacking else "Đội khá đủ, không thiếu gì rõ rệt"
            if len(self.others()) < 3:
                known += f" (mới biết {len(self.others())} đồng đội)"
            app.label(words, known, 11, anchor="w", pady=0).pack(fill="x")

    def draw_pick(self, box, card, why, best):
        app, colors = self.app, self.app.colors
        shade = colors["line"] if card["id"] == self.chosen else colors["card"]
        line = tk.Frame(box, bg=shade, highlightthickness=2, padx=4, pady=2,
                        highlightbackground=app.level_color["Rất hợp"] if best else shade)
        line.pack(fill="x", pady=1)
        tk.Label(line, image=app.icon(card["icon"], 38), bg=shade).pack(side="left")
        words = tk.Frame(line, bg=shade, padx=8)
        words.pack(side="left", fill="x", expand=True)
        name = tk.Frame(words, bg=shade)
        name.pack(fill="x")
        app.label(name, card["name"], 12, bold=True, pady=0).pack(side="left")
        app.label(name, card["level"], 10, self.color(card), pady=0).pack(side="left", padx=6)
        place = ("đang cầm" if card["id"] == self.mine() else "thẻ của bạn" if card["id"] in self.seen["cards"] else "")
        if place:
            app.label(name, place, 9, "#e8b94a", pady=0).pack(side="left")
        app.label(words, why, 9, colors["muted"], anchor="w", pady=0).pack(fill="x")
        app.tft.clickable(line, lambda: self.choose(card["id"]))

    def draw_roles(self, box):
        app, colors = self.app, self.app.colors
        app.heading(box, "Tướng dễ cho người mới, theo vai trò")
        grid = tk.Frame(box, bg=colors["card"])
        grid.pack(fill="both", expand=True)
        for column, (role, cards) in enumerate(self.guide.by_role(4 if self.options() or self.team() else 7).items()):
            grid.columnconfigure(column, weight=1, uniform="role")
            cell = tk.Frame(grid, bg=colors["card"])
            cell.grid(row=0, column=column, sticky="new")
            app.label(cell, pick.ROLES[role], 12, "#5aa9f0", bold=True, anchor="w").pack(fill="x")
            for card in cards:
                if card["level"] == "Khó":
                    continue
                on = card["id"] == self.chosen
                shade = colors["line"] if on or card["id"] in self.options() else colors["card"]
                line = tk.Frame(cell, bg=shade, pady=3)
                line.pack(fill="x", padx=(0, 4), pady=1)
                tk.Label(line, image=app.icon(card["icon"], 34), bg=shade).pack(side="left")
                words = tk.Frame(line, bg=shade, padx=5)
                words.pack(side="left", fill="x", expand=True)
                app.label(words, card["name"], 10, bold=on, anchor="w", pady=0).pack(fill="x")
                app.label(words, card["level"] + (", dựa vào đội" if card["helper"] else ""), 9, self.color(card),
                          anchor="w", pady=0).pack(fill="x")
                app.tft.clickable(line, lambda i=card["id"]: self.choose(i))
            if role in ROLE_NOTES:
                app.wrapped(cell, ROLE_NOTES[role], 9, colors["muted"])

    def draw_detail(self, box):
        app, colors = self.app, self.app.colors
        if not self.chosen:
            app.heading(box, "Vì sao dễ hay khó")
            app.wrapped(box, "Bấm vào một tướng để xem lý do và cách chơi. Muốn tra tướng bất kỳ, gõ tên ở ô "
                             "Thêm tướng chọn được.", 11, colors["muted"])
        else:
            card = self.guide.cards[self.chosen]
            top = tk.Frame(box, bg=colors["card"])
            top.pack(fill="x")
            tk.Label(top, image=app.icon(card["icon"], 44), bg=colors["card"]).pack(side="left")
            words = tk.Frame(top, bg=colors["card"], padx=10)
            words.pack(side="left", fill="x", expand=True)
            app.label(words, card["name"], 16, bold=True, anchor="w", pady=0).pack(fill="x")
            app.label(words, f"{pick.ROLES[card['role']]}, {card['level'].lower()}" + (", dựa vào đội" if card["helper"] else ""), 11, self.color(card), bold=True,
                      anchor="w", pady=0).pack(fill="x")
            if self.chosen in self.options() + self.team():
                drop = app.label(box, "Không có trong phòng, bỏ ra", 9, colors["muted"])
                drop.pack(side="bottom")
                app.tft.clickable(drop, lambda: self.remove(card["id"]))
            buttons = tk.Frame(box, bg=colors["card"])
            buttons.pack(side="bottom", fill="x", pady=(6, 0))  # đặt trước để không bị đẩy ra ngoài
            for text, command in (("Hướng dẫn", lambda: self.teach(card["id"])), ("Đồ và lõi", lambda: self.use(card["id"]))):
                tk.Button(buttons, text=text, command=command, relief="flat", cursor="hand2",
                          font=(app.font, 11, "bold"), bg="#2b6cb0", fg="white", activebackground="#2b6cb0",
                          activeforeground="white", pady=4).pack(side="left", fill="x", expand=True, padx=1)
            if card["play"]:
                app.wrapped(box, card["play"]["kind"], 11, "#5aa9f0", bold=True)
                app.guide.draw_steps(box, self.chosen, card["play"]["steps"], 24)
            if card["shift"]:
                app.wrapped(box, card["shift"], 11, app.level_color["Tạm"], bold=True)
            for text in card["bad"]:
                app.wrapped(box, "− " + text, 11, app.level_color["Không hợp"])
            for text in card["good"]:
                app.wrapped(box, "+ " + text, 11, app.level_color["Rất hợp"], pady=0)
            if not card["good"] and not card["bad"]:
                app.wrapped(box, "Mức trung bình, không có điểm nào quá khó hay quá dễ.", 11, colors["muted"])
            if card["tip"]:
                app.wrapped(box, card["tip"], 11)
        note = "Dễ là dễ chơi, không phải mạnh hơn." + (
            "" if self.guide.complete else " Kho dữ liệu cũ, chạy lại build_db.py để chấm chính xác hơn.")
        app.label(box, note, 9, colors["muted"], wraplength=240, justify="left").pack(side="bottom", anchor="w")
