"""Phần cách chơi trên trang trong trận: mẹo và combo, nên nâng chiêu nào từ cấp chiêu đang có, nội tại và các chiêu."""
import tkinter as tk

import basics
import champion_pick
import skill_order


class GuideScreen:
    def __init__(self, app):
        self.app = app
        self.preview = None  # tướng người chơi bấm xem ở phòng chọn tướng

    # ---- Dữ liệu ----

    def champion(self):
        """Tướng đang chơi; chưa vào trận thì tướng vừa bấm xem, hoặc tướng đang cầm ở phòng chọn."""
        app = self.app
        waiting = self.preview or (app.picks and app.picks.mine())
        return app.champion() or (app.advisor.champions[waiting] if waiting else None)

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

    def draw_play(self, box, champion, guide, width):
        """Mẹo, combo cho từng tình huống, rồi tới nên nâng chiêu nào."""
        app, muted = self.app, self.app.colors["muted"]
        play = basics.play(champion["id"], champion_pick.TIPS)
        if play:
            again = next((s for _, steps in play["combos"] for s in steps if s[1:] == "2"), None)
            app.heading(box, "Mẹo chơi")
            app.wrapped(box, play["tip"], 12, pady=0)
            for name, steps in play["combos"]:
                steps = basics.learned(steps, champion["id"], guide and guide["ranks"])
                if set(steps) <= {"A"}:
                    continue  # chưa học chiêu nào của combo này
                row = tk.Frame(box, bg=box["bg"])
                row.pack(fill="x", pady=(4, 0))
                app.label(row, name, 11, muted, width=9, anchor="w", pady=0).pack(side="left", anchor="n")
                self.draw_steps(row, champion["id"], steps, 26, width - 90 * app.zoom)
            if again:
                app.label(box, f"{again} là bấm {again[0]} lần hai", 9, muted, anchor="w", pady=0).pack(fill="x")
            tk.Frame(box, bg=app.colors["line"], height=1).pack(fill="x", pady=8)
        self.draw_order(box, champion, guide)

    def draw_steps(self, box, champion_id, steps, size, width=0):
        """Thứ tự bấm chiêu: hình chiêu kèm phím, "Đánh" là một cái đánh thường. Hết bề rộng thì xuống dòng."""
        app, shade = self.app, box["bg"]
        icons = {s["key"]: s["icon"] for s in app.items.skills.get(champion_id, [])}
        rows = tk.Frame(box, bg=shade)
        rows.pack(fill="x")
        each = max(1, int(width / (74 * app.zoom))) if width else len(steps)
        for n, step in enumerate(steps):
            if n % each == 0:
                row = tk.Frame(rows, bg=shade)
                row.pack(fill="x")
            if n:
                app.label(row, "→" if size > 24 else "›", 9, app.colors["muted"], pady=0, padx=0).pack(side="left")
            if step == "A":
                tk.Label(row, text="Đánh", bg=app.colors["line"], fg=app.colors["text"], font=app.face(9, True),
                         padx=2, pady=2).pack(side="left", padx=2)
                continue
            if step[0] in icons and size > 24:
                tk.Label(row, image=app.icon(icons[step[0]], size), bg=shade).pack(side="left", padx=(2, 0))
            app.label(row, step.replace("1", ""), 10, bold=True, pady=0, padx=1).pack(side="left", padx=(0, 2))

    def draw_order(self, box, champion, guide):
        app = self.app
        card, line, text, muted = (app.colors[k] for k in ("card", "line", "text", "muted"))
        good, warn = app.level_color["Rất hợp"], app.level_color["Tạm"]
        app.heading(box, "Nâng chiêu")
        if not guide:
            app.wrapped(box, "Tướng này quá mới, app chưa có thứ tự nâng chiêu.", 12, muted)
            return
        order, skills = guide["orders"][guide["build"]], {s["key"]: s for s in app.items.skills.get(champion["id"], [])}
        top = tk.Frame(box, bg=card)
        top.pack(fill="x")
        key = guide["now"] or (guide["next"] or [order[0]])[0]
        tk.Label(top, image=app.icon(skills[key]["icon"], 40), bg=card).pack(side="left")
        words = tk.Frame(top, bg=card, padx=10)
        words.pack(side="left", fill="x", expand=True)
        app.wrapped(words, self.step(guide), 15, good if guide["now"] else text, bold=True, pady=0)
        app.wrapped(words, f"Dồn vào {order[0]} trước vì {guide['why']}.", 11, pady=0)
        for note in guide["notes"]:
            app.wrapped(box, note, 11, warn, pady=0)

        if guide["ranks"]:
            row = tk.Frame(box, bg=card)
            row.pack(fill="x", pady=(6, 0))
            app.label(row, "Đang có", 10, muted, width=7, anchor="w").pack(side="left")
            for k in "QWER":
                tk.Label(row, image=app.icon(skills[k]["icon"], 22), bg=card).pack(side="left", padx=(5, 2))
                app.label(row, f"{k} {guide['ranks'][k]}/{guide['tops'][k]}", 10,
                          good if k == key and guide["now"] else text).pack(side="left", padx=(0, 4))
        if guide["next"]:
            row = tk.Frame(box, bg=card)
            row.pack(fill="x", pady=(6, 0))
            first = guide["level"] - guide["points"] + 1 if guide["ranks"] else 1
            app.label(row, "Cấp", 10, muted, width=5, anchor="w", pady=0).grid(row=0, column=0)
            app.label(row, "Nâng", 10, muted, width=5, anchor="w", pady=0).grid(row=1, column=0)
            for n, k in enumerate(guide["next"][:12]):
                row.columnconfigure(n + 1, weight=1, uniform="level")
                app.label(row, str(first + n), 9, muted, pady=0).grid(row=0, column=n + 1)
                now = n < guide["points"]
                tk.Label(row, text=k, bg=good if now else line if k in (order[0], "R") else card, fg=card if now else text,
                         font=app.face(11, True)).grid(row=1, column=n + 1, sticky="ew", padx=1)
        if None not in guide["orders"]:  # thứ tự khác nhau theo đồ
            app.wrapped(box, "Theo đồ: " + " · ".join(f"{skill_order.BUILDS[b]} {' → '.join(keys)}" + (
                " (đang theo)" if b == guide["build"] else "") for b, keys in guide["orders"].items()), 10, muted)

    def draw_skills(self, box, champion):
        app, card = self.app, self.app.colors["card"]
        app.heading(box, "Nội tại và các chiêu")
        for skill in app.items.skills.get(champion["id"], []):
            passive = skill["key"] == "P"
            row = tk.Frame(box, bg=card)
            row.pack(fill="x", pady=(3, 0))
            tk.Label(row, image=app.icon(skill["icon"], 30), bg=card).pack(side="left", anchor="n", pady=2)
            words = tk.Frame(row, bg=card, padx=8)
            words.pack(side="left", fill="x", expand=True)
            app.wrapped(words, f"{'Nội tại' if passive else skill['key']}: {skill['name']}", 11, bold=True, pady=0)
            text, limit = " ".join(skill["text"].split()), 130 if passive else 95
            if len(text) > limit:
                text = text[:limit].rsplit(" ", 1)[0] + "…"
            app.wrapped(words, text, 10, pady=0)
