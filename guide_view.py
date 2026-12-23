"""Tab Hướng dẫn chơi: nội tại của tướng, nên nâng chiêu nào, và cách đi tiếp từ cấp chiêu đang có."""
import tkinter as tk

import skill_order


class GuideScreen:
    def __init__(self, app, tab):
        self.app, self.tab = app, tab
        self.drawn = None   # những gì đã vẽ, để không vẽ lại khi chưa có gì đổi

    # ---- Dữ liệu ----

    def advise(self, champion):
        """Thứ tự nâng và bước kế tiếp cho tướng này; None nếu chưa có thứ tự."""
        app, orders = self.app, skill_order.orders(champion["id"])
        if not orders:
            return None
        live = app.advice if app.advice and app.advice.get("champion") == champion["id"] else {}
        owned = live.get("owned", [])
        done = [app.items.items[i]["tags"] for i in owned if app.items.is_finished(i)]
        build = skill_order.direction(app.items.style(champion, owned), done)
        if build not in orders:
            build = next(iter(orders))
        tops = {s["key"]: s["maxrank"] for s in app.items.skills.get(champion["id"], []) if s.get("maxrank")}
        # Aphelios nâng chỉ số chứ không nâng chiêu, nên không so được với cấp chiêu trong game.
        ranks = live.get("ranks") if champion["id"] != "Aphelios" else None
        level = live.get("level") or 1
        return {"build": build, "orders": orders, "level": level, "tops": {**dict(Q=5, W=5, E=5, R=3), **tops},
                "why": skill_order.WHY_BUILD.get((champion["id"], build)) or skill_order.WHY[champion["id"]],
                **skill_order.plan(champion["id"], orders[build], level, ranks, tops)}

    @staticmethod
    def step(guide):
        """Một dòng ngắn: bấm gì bây giờ, hoặc điểm kế tiếp dành cho chiêu nào."""
        if guide["now"]:
            keys = guide["next"][:guide["points"]]
            return f"Nâng {', '.join(keys)} ngay" + (f" ({len(keys)} điểm)" if len(keys) > 1 else "")
        if guide["ranks"] is None:
            return "Nâng trước: " + " → ".join(guide["orders"][guide["build"]])
        if guide["next"]:
            return f"Lên cấp {guide['level'] + 1} thì nâng {guide['next'][0]}"
        return "Đã nâng hết các chiêu"

    # ---- Vẽ ----

    def show(self):
        app = self.app
        champion = app.champion() if app.game == "aram" else None
        guide = self.advise(champion) if champion else None
        state = (champion and champion["id"], repr(guide))
        if state == self.drawn:
            return
        self.drawn = state
        for child in self.tab.winfo_children():
            child.destroy()
        bg, muted = app.colors["bg"], app.colors["muted"]
        if not champion:
            app.label(self.tab, "Vào trận để app tự nhận tướng, hoặc chọn tướng ở ô phía trên.", 15, muted,
                      wraplength=900).pack(expand=True)
            return
        header = tk.Frame(self.tab, bg=bg, pady=10)
        header.pack(fill="x")
        tk.Label(header, image=app.icon(champion["icon"], 48), bg=bg).pack(side="left")
        app.label(header, f"Cách chơi {champion['name']}", 20, bold=True, padx=12).pack(side="left")
        app.label(header, "Thứ tự nâng là cách quen dùng, app tự soạn, không phải tỉ lệ thắng", 11,
                  muted).pack(side="right")
        body = tk.Frame(self.tab, bg=bg)
        body.pack(fill="both", expand=True, pady=(0, 8))
        body.rowconfigure(0, weight=1)
        for column, draw in enumerate((self.draw_order, self.draw_skills)):
            body.columnconfigure(column, weight=1, uniform="guide")
            box = tk.Frame(body, bg=app.colors["card"], padx=16, pady=10)
            box.grid(row=0, column=column, sticky="nsew", padx=(8 * column, 0))
            box.pack_propagate(False)
            draw(box, champion, guide)

    def draw_order(self, box, champion, guide):
        app = self.app
        card, line, text, muted = (app.colors[k] for k in ("card", "line", "text", "muted"))
        good, warn = app.level_color["Rất hợp"], app.level_color["Tạm"]
        app.heading(box, "Nên nâng chiêu nào")
        if not guide:
            app.wrapped(box, "Tướng này quá mới, app chưa có thứ tự nâng chiêu.", 12, muted)
            return
        order, skills = guide["orders"][guide["build"]], {s["key"]: s for s in app.items.skills.get(champion["id"], [])}
        top = tk.Frame(box, bg=card)
        top.pack(fill="x", pady=(2, 6))
        key = guide["now"] or (guide["next"] or [order[0]])[0]
        tk.Label(top, image=app.icon(skills[key]["icon"], 44), bg=card).pack(side="left")
        words = tk.Frame(top, bg=card, padx=10)
        words.pack(side="left", fill="x", expand=True)
        app.wrapped(words, self.step(guide), 17, good if guide["now"] else text, bold=True)
        app.wrapped(words, f"Dồn vào {order[0]} trước vì {guide['why']}.", 11)
        for note in guide["notes"]:
            app.wrapped(box, note, 11, warn)

        if guide["ranks"]:
            row = tk.Frame(box, bg=card)
            row.pack(fill="x", pady=(8, 2))
            app.label(row, "Đang có", 11, muted, width=8, anchor="w").pack(side="left")
            for k in "QWER":
                tk.Label(row, image=app.icon(skills[k]["icon"], 24), bg=card).pack(side="left", padx=(6, 3))
                app.label(row, f"{k} {guide['ranks'][k]}/{guide['tops'][k]}", 11,
                          good if k == key and guide["now"] else text).pack(side="left", padx=(0, 6))
        if guide["next"]:
            row = tk.Frame(box, bg=card)
            row.pack(fill="x", pady=(8, 2))
            first = guide["level"] - guide["points"] + 1 if guide["ranks"] else 1
            app.label(row, "Cấp", 10, muted, width=5, anchor="w").grid(row=0, column=0)
            app.label(row, "Nâng", 10, muted, width=5, anchor="w").grid(row=1, column=0)
            for n, k in enumerate(guide["next"][:18]):
                row.columnconfigure(n + 1, weight=1, uniform="level")
                app.label(row, str(first + n), 9, muted, pady=0).grid(row=0, column=n + 1)
                now = n < guide["points"]
                tk.Label(row, text=k, bg=good if now else line if k in (order[0], "R") else card, fg=card if now else text,
                         font=(app.font, 11, "bold")).grid(row=1, column=n + 1, sticky="ew", padx=1)

        app.label(box, "Theo hướng lên đồ", 12, bold=True, anchor="w").pack(fill="x", pady=(10, 2))
        if None in guide["orders"]:
            app.wrapped(box, f"Lên đồ trâu, AD hay AP thì tướng này vẫn nâng {' → '.join(order)}.", 11)
        else:
            seen = None
            for build, keys in guide["orders"].items():
                mine = build == guide["build"]
                app.wrapped(box, f"{skill_order.BUILDS[build]}: {' → '.join(keys)}" + (" (đang theo hướng này)" if mine else ""),
                            11, good if mine else text, bold=mine)
                why = skill_order.WHY_BUILD.get((champion["id"], build)) or skill_order.WHY[champion["id"]]
                if why != seen:
                    app.wrapped(box, why[0].upper() + why[1:] + ".", 10, muted)
                seen = why
        app.label(box, "Quy tắc chung", 12, bold=True, anchor="w").pack(fill="x", pady=(10, 2))
        if champion["id"] != "Udyr":
            app.wrapped(box, "R nâng ngay khi được, ở cấp 6, 11 và 16.", 11)
        app.wrapped(box, "Đầu trận có 3 điểm: học Q, W, E mỗi chiêu một điểm rồi mới dồn.", 11)
        app.wrapped(box, "Lỡ nâng nhầm thì app tính lại từ chỗ bạn đang có.", 11)

    def draw_skills(self, box, champion, guide):
        app = self.app
        muted, card = app.colors["muted"], app.colors["card"]
        app.heading(box, "Nội tại và các chiêu")
        order = guide["orders"][guide["build"]] if guide else ""
        for skill in app.items.skills.get(champion["id"], []):
            passive = skill["key"] == "P"
            row = tk.Frame(box, bg=card)
            row.pack(fill="x", pady=(4, 0))
            tk.Label(row, image=app.icon(skill["icon"], 32), bg=card).pack(side="left", anchor="n", pady=2)
            words = tk.Frame(row, bg=card, padx=8)
            words.pack(side="left", fill="x", expand=True)
            place = f" · nâng thứ {order.index(skill['key']) + 1}" if skill["key"] in order else ""
            app.wrapped(words, f"{'Nội tại' if passive else skill['key']}: {skill['name']}{place}", 11, bold=True, pady=0)
            text, limit = " ".join(skill["text"].split()), 215 if passive else 125
            if len(text) > limit:
                text = text[:limit].rsplit(" ", 1)[0] + "…"
            app.wrapped(words, text, 10, pady=0)
            grows = list(dict.fromkeys(g.strip().capitalize() for g in skill.get("grows", []) if g.strip()))
            if grows:
                app.wrapped(words, "Mỗi cấp tăng: " + ", ".join(grows[:4]), 10, muted, pady=0)
