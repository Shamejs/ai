"""Čūska mācās tiešraidē.

    python snake/test_not_bad/live.py

Logā redzams:
  * laukums: čūska, ābols, sienas, pēc izvēles Q bultas pie galvas un siltumkarte;
  * lēmums: pazīmes (stāvoklis), Q vērtības trim darbībām un pēdējā Q atjaunošana ar skaitļiem;
  * mācīšanās līkne: āboli katrā spēlē, slīdošais vidējais un ε;
  * nāves iemesli pa 50 spēļu blokiem;
  * vadība: karte, pazīmes, α, γ, ε samazināšana, ātrums, pārbaude ar ε = 0.

Taustiņi: atstarpe — pauze, → — viens solis, T — pārbaude, R — no jauna, Q — Q bultas, H — siltumkarte,
1–5 — ātrums.
"""
import time
import tkinter as tk
from collections import Counter, deque
from tkinter import messagebox, ttk

from eduards_core import (ACTION_NAMES, FEATURES, OWN_MAP, Q_PATH, TRAIN_SEED0, VALID_SEEDS, Game,
                  QAgent, all_maps, next_cell)
from snake_env import DIRECTIONS

ALL_TRAIN = "visas 3 pēc kārtas"
TRAIN_MAPS = ("karte_1", "karte_2", "karte_3")

BG, PANEL, GRID, TEXT, MUTED = "#15181d", "#1d2128", "#2a2f38", "#e6e8eb", "#8b93a1"
WALL, FOOD, HEAD, BODY_A, BODY_B = "#4a5262", "#e5484d", "#5ad18a", "#2f9e63", "#1d5e3e"
BLUE, ORANGE, GREEN, RED, VIOLET, YELLOW = ("#4c9be8", "#f0a03c", "#46c37b", "#e5484d",
                                            "#9b7be0", "#e8c547")
CAUSE_COLORS = {"siena": ORANGE, "ķermenis": RED, "riņķošana": VIOLET, "uzvara": GREEN}
FONT = ("Segoe UI", 10)
FONT_S = ("Segoe UI", 9)
FONT_B = ("Segoe UI Semibold", 11)
FONT_BIG = ("Segoe UI Semibold", 18)
MONO = ("Consolas", 10)

# (nosaukums, pauze starp tikšķiem ms, soļi tikšķī; None — cik paspēj 40 ms laikā)
SPEEDS = (("Ļoti lēni", 400, 1), ("Lēni", 110, 1), ("Vidēji", 30, 1), ("Ātri", 15, 12),
          ("Turbo", 1, None))
AVG_WINDOW = 50
BLOCK = 50
BOARD_PX = 470
FEATURE_GROUPS = (("Briesmas", RED, ("taisni", "pa labi", "pa kreisi")),
                  ("Virziens", BLUE, ("augšup", "pa labi", "lejup", "pa kreisi")),
                  ("Ābols", FOOD, ("augšā", "pa labi", "lejā", "pa kreisi")),
                  ("Strupceļš", VIOLET, ("taisni", "pa labi", "pa kreisi")))


def mix(c1, c2, t):
    """Krāsa starp c1 un c2 (t no 0 līdz 1)."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def q_color(value, lo, hi):
    if hi - lo < 1e-9:
        return MUTED
    t = (value - lo) / (hi - lo)
    return mix(RED, YELLOW, t * 2) if t < 0.5 else mix(YELLOW, GREEN, (t - 0.5) * 2)


class LiveApp:
    def __init__(self, root):
        self.root = root
        root.title("Čūska mācās — Q-learning tiešraidē")
        root.configure(bg=BG)
        root.minsize(1280, 800)
        self._style()

        self.map_var = tk.StringVar(value="karte_1")
        self.feat_var = tk.StringVar(value="extended")
        self.alpha_var = tk.DoubleVar(value=0.1)
        self.gamma_var = tk.DoubleVar(value=0.9)
        self.decay_var = tk.DoubleVar(value=0.995)
        self.speed_var = tk.IntVar(value=2)
        self.arrows_var = tk.BooleanVar(value=True)
        self.heat_var = tk.StringVar(value="nav")
        self.shaping_var = tk.BooleanVar(value=False)

        self._build()
        self._bind_keys()
        self.reset_agent()
        self.running = True
        self._last_chart = 0.0
        self.root.after(50, self.tick)

    # ---------- izkārtojums ----------

    def _style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", background=PANEL, foreground=TEXT, font=FONT, fieldbackground=GRID)
        style.configure("TFrame", background=PANEL)
        style.configure("Bg.TFrame", background=BG)
        style.configure("TLabel", background=PANEL, foreground=TEXT)
        style.configure("Muted.TLabel", foreground=MUTED, font=FONT_S)
        style.configure("Head.TLabel", font=FONT_B)
        style.configure("TButton", background=GRID, foreground=TEXT, borderwidth=0, padding=(10, 5))
        style.map("TButton", background=[("active", "#3a414d")])
        style.configure("Accent.TButton", background="#2563a8")
        style.map("Accent.TButton", background=[("active", "#2f74c0")])
        style.configure("TCheckbutton", background=PANEL, foreground=TEXT)
        style.map("TCheckbutton", background=[("active", PANEL)])
        style.configure("TCombobox", fieldbackground=GRID, background=GRID, foreground=TEXT,
                        arrowcolor=TEXT)
        style.map("TCombobox", fieldbackground=[("readonly", GRID)],
                  foreground=[("readonly", TEXT)])
        self.root.option_add("*TCombobox*Listbox.background", GRID)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        style.configure("Horizontal.TScale", background=PANEL, troughcolor=GRID)

    def _build(self):
        outer = ttk.Frame(self.root, style="Bg.TFrame", padding=10)
        outer.pack(fill="both", expand=True)
        outer.columnconfigure(1, weight=1)
        outer.rowconfigure(1, weight=1)

        # vadības josla
        bar = ttk.Frame(outer, padding=(10, 8))
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.btn_pause = ttk.Button(bar, text="⏸ Pauze", style="Accent.TButton",
                                    command=self.toggle_pause, width=11)
        self.btn_pause.pack(side="left")
        ttk.Button(bar, text="Solis →", command=self.single_step).pack(side="left", padx=(6, 0))
        self.btn_test = ttk.Button(bar, text="Pārbaude (ε = 0)", command=self.toggle_test)
        self.btn_test.pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="No jauna", command=self.ask_reset).pack(side="left", padx=(6, 0))
        ttk.Button(bar, text="Ielādēt q_table.json", command=self.load_q).pack(side="left",
                                                                               padx=(6, 18))

        def labeled(parent, text):
            ttk.Label(parent, text=text, style="Muted.TLabel").pack(side="left", padx=(10, 4))

        labeled(bar, "Karte")
        cb = ttk.Combobox(bar, textvariable=self.map_var, values=all_maps() + [ALL_TRAIN],
                          state="readonly", width=17)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda _: self.change_map())
        labeled(bar, "Pazīmes")
        cb = ttk.Combobox(bar, textvariable=self.feat_var, values=list(FEATURES),
                          state="readonly", width=9)
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda _: self.ask_reset())
        labeled(bar, "Ātrums")
        ttk.Scale(bar, from_=0, to=len(SPEEDS) - 1, variable=self.speed_var, length=120,
                  command=lambda _: self.speed_var.set(round(self.speed_var.get()))).pack(side="left")
        self.speed_label = ttk.Label(bar, width=9)
        self.speed_label.pack(side="left", padx=(6, 0))

        # kreisā puse: laukums + lēmums
        left = ttk.Frame(outer, padding=10)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 10))
        top = ttk.Frame(left)
        top.pack(fill="x")
        self.board_title = ttk.Label(top, text="", style="Head.TLabel")
        self.board_title.pack(side="left")
        ttk.Checkbutton(top, text="Q bultas", variable=self.arrows_var,
                        command=self.draw_board).pack(side="right")
        cb = ttk.Combobox(top, textvariable=self.heat_var, state="readonly", width=12,
                          values=("nav", "nāves vietas", "apmeklējumi"))
        cb.pack(side="right", padx=(0, 8))
        cb.bind("<<ComboboxSelected>>", lambda _: self.draw_board())
        ttk.Label(top, text="Siltumkarte", style="Muted.TLabel").pack(side="right", padx=(0, 4))
        self.board = tk.Canvas(left, width=BOARD_PX, height=BOARD_PX, bg=BG, highlightthickness=0)
        self.board.pack(pady=(8, 8))
        ttk.Label(left, text="Lēmums: ko čūska redz un ko tā par to domā",
                  style="Head.TLabel").pack(anchor="w")
        self.decision = tk.Canvas(left, width=BOARD_PX, height=262, bg=PANEL, highlightthickness=0)
        self.decision.pack(pady=(6, 0))

        # labā puse
        right = ttk.Frame(outer, style="Bg.TFrame")
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=3)
        right.rowconfigure(2, weight=2)

        stats = ttk.Frame(right, padding=(10, 8))
        stats.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        self.stat = {}
        for i, (key, title) in enumerate((("game", "Spēle"), ("apples", "Āboli tagad"),
                                          ("best", "Rekords"), ("avg", f"Vidēji (pēd. {AVG_WINDOW})"),
                                          ("eps", "ε (izpēte)"), ("states", "Stāvokļi Q tabulā"),
                                          ("explore", "Nejauši gājieni"))):
            stats.columnconfigure(i, weight=1)
            ttk.Label(stats, text=title, style="Muted.TLabel").grid(row=0, column=i, sticky="w")
            lbl = ttk.Label(stats, text="–", font=FONT_BIG)
            lbl.grid(row=1, column=i, sticky="w")
            self.stat[key] = lbl

        curve_box = ttk.Frame(right, padding=10)
        curve_box.grid(row=1, column=0, sticky="nsew", pady=(0, 10))
        head = ttk.Frame(curve_box)
        head.pack(fill="x")
        ttk.Label(head, text="1. Mācīšanās līkne", style="Head.TLabel").pack(side="left")
        self.curve_legend = tk.Canvas(head, height=18, width=430, bg=PANEL, highlightthickness=0)
        self.curve_legend.pack(side="right")
        self.curve = tk.Canvas(curve_box, bg=PANEL, highlightthickness=0, height=260)
        self.curve.pack(fill="both", expand=True, pady=(6, 0))
        self.curve.bind("<Configure>", lambda _: self.draw_charts(force=True))

        bottom = ttk.Frame(right, style="Bg.TFrame")
        bottom.grid(row=2, column=0, sticky="nsew")
        bottom.columnconfigure(0, weight=3)
        bottom.columnconfigure(1, weight=2)
        bottom.rowconfigure(0, weight=1)

        deaths_box = ttk.Frame(bottom, padding=10)
        deaths_box.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        ttk.Label(deaths_box, text=f"2. Kā spēle beidzas (pa {BLOCK} spēlēm)",
                  style="Head.TLabel").pack(anchor="w")
        self.deaths = tk.Canvas(deaths_box, bg=PANEL, highlightthickness=0, height=150)
        self.deaths.pack(fill="both", expand=True, pady=(6, 0))

        params = ttk.Frame(bottom, padding=10)
        params.grid(row=0, column=1, sticky="nsew")
        ttk.Label(params, text="Mācīšanās parametri", style="Head.TLabel").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        for row, (name, var, lo, hi, fmt, hint) in enumerate((
                ("α", self.alpha_var, 0.01, 0.5, "{:.2f}", "cik stipri labo Q"),
                ("γ", self.gamma_var, 0.5, 0.99, "{:.2f}", "cik svarīga nākotne"),
                ("ε ×", self.decay_var, 0.98, 0.9995, "{:.4f}", "ε samazinājums pēc spēles")),
                start=1):
            ttk.Label(params, text=name, font=FONT_B, width=3).grid(row=row, column=0, sticky="w")
            value = ttk.Label(params, width=7)
            value.grid(row=row, column=2, sticky="e")

            def changed(_=None, v=var, lbl=value, f=fmt):
                lbl.configure(text=f.format(v.get()))
                self.apply_params()
            ttk.Scale(params, from_=lo, to=hi, variable=var, length=150,
                      command=changed).grid(row=row, column=1, sticky="ew", padx=4)
            ttk.Label(params, text=hint, style="Muted.TLabel").grid(
                row=row, column=3, sticky="w", padx=(6, 0))
            changed()
        ttk.Checkbutton(params, text="Treniņā +0,1 par soli tuvāk ābolam, −0,1 par soli tālāk",
                        variable=self.shaping_var).grid(row=4, column=0, columnspan=4, sticky="w",
                                                        pady=(8, 0))
        self.log = tk.Text(params, height=6, bg=PANEL, fg=MUTED, font=FONT_S, relief="flat",
                           highlightthickness=0, wrap="word")
        self.log.grid(row=5, column=0, columnspan=4, sticky="nsew", pady=(8, 0))
        params.rowconfigure(5, weight=1)

    def _bind_keys(self):
        r = self.root
        r.bind("<space>", lambda _: self.toggle_pause())
        r.bind("<Right>", lambda _: self.single_step())
        r.bind("<Key-t>", lambda _: self.toggle_test())
        r.bind("<Key-r>", lambda _: self.ask_reset())
        r.bind("<Key-q>", lambda _: (self.arrows_var.set(not self.arrows_var.get()),
                                     self.draw_board()))
        r.bind("<Key-h>", lambda _: self.cycle_heat())
        for i in range(len(SPEEDS)):
            r.bind(str(i + 1), lambda _, i=i: self.speed_var.set(i))

    # ---------- stāvoklis ----------

    def reset_agent(self, agent=None):
        self.agent = agent or QAgent(self.feat_var.get(), self.alpha_var.get(), self.gamma_var.get(),
                                     eps_decay=self.decay_var.get())
        self.feat_var.set(self.agent.features)
        self.games = []              # {"apples", "eps", "cause", "test", "map"}
        self.map_marks = [(0, self._map_label())]
        self.heat_death = {}         # karte -> Counter šūnām
        self.heat_visit = {}
        self.train_count = 0
        self.test_mode = False
        self.test_index = 0
        self.best = 0
        self.explore_window = deque(maxlen=500)
        self.btn_test.configure(text="Pārbaude (ε = 0)")
        self.log.delete("1.0", "end")
        self.write_log(f"Jauns aģents: pazīmes '{self.agent.features}', Q tabula tukša, ε = 1 "
                       "(visi gājieni nejauši).")
        self.new_game()
        self.draw_charts(force=True)

    def _map_label(self):
        return self.map_var.get()

    def current_map(self):
        chosen = self.map_var.get()
        if chosen == ALL_TRAIN:
            return TRAIN_MAPS[self.train_count % len(TRAIN_MAPS)]
        return chosen

    def new_game(self):
        if self.test_mode:
            seed = VALID_SEEDS[self.test_index % len(VALID_SEEDS)]
            self.test_index += 1
            self.game = Game(self.agent, self.current_map(), seed, learn=False, greedy=True)
        else:
            self.game = Game(self.agent, self.current_map(), TRAIN_SEED0 + self.train_count,
                             shaping=self.shaping_var.get())
        self.draw_board()
        self.draw_decision()

    def apply_params(self):
        if hasattr(self, "agent"):
            self.agent.alpha = self.alpha_var.get()
            self.agent.gamma = self.gamma_var.get()
            self.agent.eps_decay = self.decay_var.get()

    def write_log(self, text):
        self.log.insert("1.0", text + "\n")
        self.log.delete("40.0", "end")

    # ---------- darbības ----------

    def toggle_pause(self):
        self.running = not self.running
        self.btn_pause.configure(text="⏸ Pauze" if self.running else "▶ Turpināt")

    def single_step(self):
        if self.running:
            self.toggle_pause()
        self.do_step()
        self.draw_board()
        self.draw_decision()
        self.draw_charts(force=True)

    def toggle_test(self):
        self.test_mode = not self.test_mode
        self.btn_test.configure(text="Atpakaļ uz treniņu" if self.test_mode else "Pārbaude (ε = 0)")
        self.write_log("Pārbaude: ε = 0, Q tabula netiek mainīta, sēklas 500–519." if self.test_mode
                       else "Atpakaļ uz treniņu.")
        self.new_game()

    def ask_reset(self):
        if self.games and not messagebox.askyesno(
                "No jauna", "Sākt ar tukšu Q tabulu? Līdzšinējā mācīšanās tiks zaudēta."):
            self.feat_var.set(self.agent.features)
            return
        self.reset_agent()

    def change_map(self):
        if self.map_marks[-1][0] == len(self.games):
            self.map_marks.pop()
        self.map_marks.append((len(self.games), self._map_label()))
        self.write_log(f"Karte: {self._map_label()}. Q tabula paliek tā pati.")
        self.new_game()
        self.draw_charts(force=True)

    def load_q(self):
        if not Q_PATH.exists():
            messagebox.showinfo("Nav faila", "q_table.json vēl nav. Palaid train.py.")
            return
        self.reset_agent(QAgent.load())
        self.write_log(f"Ielādēta iemācītā tabula: {len(self.agent.q)} stāvokļi, ε = 0. "
                       "Ieslēdz pārbaudi vai turpini mācīt.")

    def cycle_heat(self):
        options = ("nav", "nāves vietas", "apmeklējumi")
        self.heat_var.set(options[(options.index(self.heat_var.get()) + 1) % len(options)])
        self.draw_board()

    # ---------- mācīšanās cikls ----------

    def do_step(self):
        game = self.game
        game.step()
        head = game.view.snake[0]
        self.heat_visit.setdefault(game.map_name, Counter())[head] += 1
        if game.learn:
            self.explore_window.append(game.last["explored"])
        if game.done or game.steps > 20000:
            self.finish_game()
            return True
        return False

    def finish_game(self):
        game = self.game
        apples = game.env.score
        if game.death_cell:
            self.heat_death.setdefault(game.map_name, Counter())[game.death_cell] += 1
        record = {"apples": apples, "eps": self.agent.eps, "cause": game.cause or "riņķošana",
                  "test": not game.learn, "map": game.map_name}
        self.games.append(record)
        if game.learn:
            self.train_count += 1
            self.agent.end_game()
        if apples > self.best:
            self.best = apples
            self.write_log(f"Spēle {len(self.games)}: jauns rekords — {apples} āboli "
                           f"({game.map_name}, ε = {record['eps']:.2f}).")
        elif self.speed_var.get() <= 1:
            self.write_log(f"Spēle {len(self.games)}: {apples} āboli, beigas — {record['cause']}.")
        self.new_game()

    def tick(self):
        level = self.speed_var.get()
        name, delay, steps = SPEEDS[level]
        self.speed_label.configure(text=name)
        if self.running:
            if steps is None:
                end = time.perf_counter() + 0.04
                while time.perf_counter() < end:
                    self.do_step()
            else:
                for _ in range(steps):
                    self.do_step()
            if steps is None:
                now = time.perf_counter()
                if now - getattr(self, "_last_board", 0) > 0.2:
                    self._last_board = now
                    self.draw_board()
                    self.draw_decision()
            else:
                self.draw_board()
                self.draw_decision()
            self.draw_charts()
        self.root.after(delay, self.tick)

    # ---------- zīmēšana: laukums ----------

    def draw_board(self):
        game, c = self.game, self.board
        view = game.view
        c.delete("all")
        cell = min(BOARD_PX // view.width, BOARD_PX // view.height)
        ox = (BOARD_PX - cell * view.width) // 2
        oy = (BOARD_PX - cell * view.height) // 2
        self._cell, self._ox, self._oy = cell, ox, oy

        def box(rc, pad=0):
            r, col = rc
            x, y = ox + col * cell, oy + r * cell
            return x + pad, y + pad, x + cell - pad, y + cell - pad

        heat = None
        mode = self.heat_var.get()
        if mode == "nāves vietas":
            heat = self.heat_death.get(game.map_name)
        elif mode == "apmeklējumi":
            heat = self.heat_visit.get(game.map_name)
        top = max(heat.values()) if heat else 0

        for r in range(view.height):
            for col in range(view.width):
                if (r, col) in view.walls:
                    c.create_rectangle(*box((r, col)), fill=WALL, outline=BG)
                else:
                    fill = "#1a1e24"
                    if heat and heat.get((r, col)):
                        t = (heat[(r, col)] / top) ** 0.5
                        hot = RED if mode == "nāves vietas" else BLUE
                        fill = mix("#1a1e24", hot, 0.15 + 0.85 * t)
                    c.create_rectangle(*box((r, col)), fill=fill, outline="#20252c")
        if heat and mode == "nāves vietas":
            for rc, n in heat.items():
                if rc in view.walls or not (0 <= rc[0] < view.height and 0 <= rc[1] < view.width):
                    c.create_text(*self._center(rc), text=str(n), fill=TEXT, font=("Segoe UI", 7))

        if view.food:
            c.create_oval(*box(view.food, cell * 0.15), fill=FOOD, outline="")
        n = len(view.snake)
        for i, part in reversed(list(enumerate(view.snake))):
            color = HEAD if i == 0 else mix(BODY_A, BODY_B, i / max(n - 1, 1))
            c.create_rectangle(*box(part, 1 if i else 0), fill=color, outline="")
        if not game.done:
            self._draw_eyes(view, cell)
            if self.arrows_var.get() and game.s is not None:
                self._draw_arrows(view, game.s)
        mode_text = "pārbaude" if not game.learn else "treniņš"
        self.board_title.configure(text=f"{game.map_name} · {mode_text} · soļi {game.steps}",
                                   foreground=GREEN if not game.learn else TEXT)

    def _center(self, rc):
        r, col = rc
        return (self._ox + col * self._cell + self._cell / 2,
                self._oy + r * self._cell + self._cell / 2)

    def _draw_eyes(self, view, cell):
        dr, dc = DIRECTIONS[view.direction]
        x, y = self._center(view.snake[0])
        side = (-dc, dr)
        for s in (-1, 1):
            ex = x + dc * cell * 0.2 + side[0] * s * cell * 0.2
            ey = y + dr * cell * 0.2 + side[1] * s * cell * 0.2
            rad = max(cell * 0.09, 1.5)
            self.board.create_oval(ex - rad, ey - rad, ex + rad, ey + rad, fill=BG, outline="")

    def _draw_arrows(self, view, s):
        q = self.agent.values(s)
        lo, hi = min(q), max(q)
        best = max(range(3), key=lambda a: q[a])
        x0, y0 = self._center(view.snake[0])
        for a in range(3):
            x1, y1 = self._center(next_cell(view, a))
            xm, ym = x0 + (x1 - x0) * 0.95, y0 + (y1 - y0) * 0.95
            color = q_color(q[a], lo, hi)
            self.board.create_line(x0, y0, xm, ym, fill=color, arrow="last",
                                   width=5 if a == best and hi > lo else 2,
                                   arrowshape=(10, 12, 5))
            tx, ty = x0 + (x1 - x0) * 1.55, y0 + (y1 - y0) * 1.55
            self.board.create_text(tx + 1, ty + 1, text=f"{q[a]:.1f}", fill=BG,
                                   font=("Segoe UI Semibold", 9))
            self.board.create_text(tx, ty, text=f"{q[a]:.1f}", fill=color,
                                   font=("Segoe UI Semibold", 9))

    # ---------- zīmēšana: lēmums ----------

    def draw_decision(self):
        c, game = self.decision, self.game
        c.delete("all")
        w = BOARD_PX
        labels = FEATURES[self.agent.features][1]
        s = game.s
        bits = s if s is not None else "0" * len(labels)
        c.create_text(10, 12, anchor="w", fill=MUTED, font=FONT_S,
                      text=f"Stāvoklis (pazīmes): {bits}" + ("   — Q tabulā vēl nav" if s and
                                                             s not in self.agent.q else ""))
        cw = (w - 90) / 4
        i, y = 0, 26
        for title, color, names in FEATURE_GROUPS:
            if i >= len(labels):
                break
            c.create_text(10, y + 8, anchor="w", text=title, font=FONT_S, fill=MUTED)
            for k, name in enumerate(names):
                on = bits[i] == "1"
                x = 84 + k * cw
                c.create_rectangle(x, y, x + cw - 6, y + 16, outline=GRID,
                                   fill=mix(PANEL, color, 0.6) if on else PANEL)
                c.create_text(x + 6, y + 8, anchor="w", text=name, font=FONT_S,
                              fill=TEXT if on else "#5b6270")
                i += 1
            y += 20
        y += 8
        q = self.agent.values(s) if s is not None else [0.0, 0.0, 0.0]
        lo, hi = min(q + [0.0]), max(q + [0.0])
        span = max(hi - lo, 1e-9)
        zero_x = 110 + (0 - lo) / span * (w - 190)
        best = max(range(3), key=lambda a: q[a])
        for a in range(3):
            yy = y + a * 20
            c.create_text(10, yy + 8, anchor="w", text=f"Q({ACTION_NAMES[a]})", font=FONT_S,
                          fill=TEXT if a == best else MUTED)
            x = 110 + (q[a] - lo) / span * (w - 190)
            c.create_rectangle(min(zero_x, x), yy + 2, max(zero_x, x) + 1, yy + 14, outline="",
                               fill=q_color(q[a], lo, hi))
            c.create_text(w - 10, yy + 8, anchor="e", text=f"{q[a]:+.3f}", font=MONO,
                          fill=TEXT if a == best else MUTED)
        c.create_line(zero_x, y, zero_x, y + 58, fill=MUTED, dash=(2, 2))

        last = game.last
        y += 66
        if last is None:
            c.create_text(10, y, anchor="w", fill=MUTED, font=FONT_S,
                          text="Pēdējais gājiens: spēle tikko sākās.")
            return
        how = (f"nejauši (izpēte, ε = {self.agent.eps:.2f})" if last["explored"]
               else "labākais pēc Q tabulas")
        c.create_text(10, y, anchor="w", font=FONT_S, fill=ORANGE if last["explored"] else GREEN,
                      text=f"Pēdējais gājiens: {ACTION_NAMES[last['action']]} — {how}, "
                           f"atalgojums {last['reward']:+g}")
        upd = last["update"]
        if upd:
            old, new, target = upd
            c.create_text(10, y + 18, anchor="w", font=MONO, fill=TEXT,
                          text=f"Q ← {old:+.3f} + {self.agent.alpha:.2f}·({target:+.3f} − {old:+.3f})"
                               f" = {new:+.3f}")
        else:
            c.create_text(10, y + 18, anchor="w", font=FONT_S, fill=MUTED,
                          text="Pārbaudes režīms: Q tabula netiek mainīta.")

    # ---------- zīmēšana: grafiki ----------

    def draw_charts(self, force=False):
        now = time.perf_counter()
        level = self.speed_var.get()
        if not force and now - self._last_chart < (0.1 if level <= 2 else 0.35):
            return
        self._last_chart = now
        self._update_stats()
        self._draw_curve()
        self._draw_deaths()

    def _update_stats(self):
        g = self.games
        recent = [x["apples"] for x in g[-AVG_WINDOW:] if not x["test"]]
        self.stat["game"].configure(text=str(len(g) + 1))
        self.stat["apples"].configure(text=str(self.game.env.score))
        self.stat["best"].configure(text=str(self.best))
        self.stat["avg"].configure(text=f"{sum(recent) / len(recent):.1f}" if recent else "–")
        self.stat["eps"].configure(text=f"{self.agent.eps:.3f}")
        self.stat["states"].configure(text=str(len(self.agent.q)))
        ex = self.explore_window
        self.stat["explore"].configure(text=f"{100 * sum(ex) / len(ex):.0f} %" if ex else "–")

    def _draw_curve(self):
        c = self.curve
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50:
            return
        left, right, top, bottom = 40, w - 40, 10, h - 26
        games = self.games
        n = max(len(games), 10)
        ymax = max([x["apples"] for x in games] + [5])
        ymax = (int(ymax / 5) + 1) * 5

        def px(i):
            return left + (right - left) * i / n

        def py(v):
            return bottom - (bottom - top) * v / ymax

        for k in range(6):
            v = ymax * k / 5
            c.create_line(left, py(v), right, py(v), fill=GRID)
            c.create_text(left - 6, py(v), anchor="e", text=f"{v:.0f}", fill=MUTED, font=FONT_S)
            c.create_text(right + 6, py(v), anchor="w", text=f"{k / 5:.1f}", fill=BLUE, font=FONT_S)
        c.create_text(left, h - 6, anchor="w", text="spēle", fill=MUTED, font=FONT_S)
        for k in range(1, 6):
            i = int(n * k / 5)
            c.create_text(px(i), bottom + 10, text=str(i), fill=MUTED, font=FONT_S)

        for i, label in self.map_marks:
            if 0 < i < n or (i == 0 and len(self.map_marks) > 1):
                c.create_line(px(i), top, px(i), bottom, fill="#475060", dash=(3, 3))
            c.create_text(px(i) + 4, top + 2, anchor="nw", text=label, fill=MUTED, font=FONT_S)

        # punkti: ja spēļu ir vairāk nekā pikseļu, ņem katras kolonnas maksimumu un minimumu
        width_px = int(right - left)
        step = max(1, len(games) // width_px)
        for i in range(0, len(games), step):
            chunk = games[i:i + step]
            for x in (max(chunk, key=lambda g: g["apples"]), min(chunk, key=lambda g: g["apples"])):
                col = GREEN if x["test"] else "#6f7d92"
                xx, yy = px(i), py(x["apples"])
                c.create_rectangle(xx - 1, yy - 1, xx + 1, yy + 1, outline="", fill=col)

        # slīdošais vidējais (tikai treniņa spēles) un ε
        avg, eps, window, total = [], [], deque(), 0
        for i, x in enumerate(games):
            if not x["test"]:
                window.append(x["apples"])
                total += x["apples"]
                if len(window) > AVG_WINDOW:
                    total -= window.popleft()
                if i % step == 0:
                    avg.extend((px(i), py(total / len(window))))
                    eps.extend((px(i), bottom - (bottom - top) * x["eps"]))
        if len(eps) >= 4:
            c.create_line(*eps, fill=BLUE, width=1.5, dash=(4, 2))
        if len(avg) >= 4:
            c.create_line(*avg, fill=ORANGE, width=2.5)

        lg = self.curve_legend
        lg.delete("all")
        x = 0
        for color, text, kind in (("#6f7d92", "āboli spēlē", "dot"), (GREEN, "pārbaude", "dot"),
                                  (ORANGE, f"vidēji {AVG_WINDOW}", "line"),
                                  (BLUE, "ε (labā ass)", "dash")):
            if kind == "dot":
                lg.create_rectangle(x, 7, x + 5, 12, fill=color, outline="")
            else:
                lg.create_line(x, 9, x + 16, 9, fill=color, width=2,
                               dash=(4, 2) if kind == "dash" else None)
            lg.create_text(x + 20, 9, anchor="w", text=text, fill=MUTED, font=FONT_S)
            x += 30 + len(text) * 6

    def _draw_deaths(self):
        c = self.deaths
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50:
            return
        left, right, top, bottom = 34, w - 110, 8, h - 22
        train = [x for x in self.games if not x["test"]]
        blocks = [train[i:i + BLOCK] for i in range(0, len(train), BLOCK)]
        shown = blocks[-30:]
        first = len(blocks) - len(shown)
        for k in range(5):
            y = bottom - (bottom - top) * k / 4
            c.create_line(left, y, right, y, fill=GRID)
            c.create_text(left - 6, y, anchor="e", text=f"{25 * k}%", fill=MUTED, font=FONT_S)
        if not shown:
            c.create_text((left + right) / 2, (top + bottom) / 2, fill=MUTED, font=FONT_S,
                          text=f"Parādīsies pēc pirmajām {BLOCK} treniņa spēlēm")
        bw = (right - left) / max(len(shown), 10)
        for j, block in enumerate(shown):
            counts = Counter(x["cause"] for x in block)
            y = bottom
            x0 = left + j * bw + 1
            for cause in ("siena", "ķermenis", "riņķošana", "uzvara"):
                part = counts.get(cause, 0) / len(block)
                if part:
                    y1 = y - (bottom - top) * part
                    c.create_rectangle(x0, y1, x0 + bw - 2, y, fill=CAUSE_COLORS[cause], outline="")
                    y = y1
            if len(shown) <= 12 or j % max(1, len(shown) // 6) == 0:
                c.create_text(x0 + bw / 2, bottom + 10, text=str((first + j + 1) * BLOCK),
                              fill=MUTED, font=FONT_S)
        for i, cause in enumerate(("siena", "ķermenis", "riņķošana", "uzvara")):
            y = top + 6 + i * 20
            c.create_rectangle(right + 14, y - 5, right + 24, y + 5, fill=CAUSE_COLORS[cause],
                               outline="")
            c.create_text(right + 30, y, anchor="w", text=cause, fill=TEXT, font=FONT_S)


def main():
    root = tk.Tk()
    LiveApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
