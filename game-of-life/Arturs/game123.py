import colorsys
import math
import random
from dataclasses import dataclass

import arcade

WIDTH, HEIGHT, CELL, PANEL = 800, 640, 4, 80
COLS, ROWS = WIDTH // CELL, (HEIGHT - PANEL) // CELL
BOARD_HEIGHT = ROWS * CELL
SPACE, TEXT, MUTED = (7, 9, 24), (235, 241, 250), (160, 177, 197)
MINT = (87, 225, 190)

PATTERNS = {
    1: ("Bloks", ((0, 0), (0, 1), (1, 0), (1, 1))),
    2: ("Blinker", ((0, 0), (0, 1), (0, 2))),
    3: ("Planieris", ((0, 1), (1, 2), (2, 0), (2, 1), (2, 2))),
    4: ("Bāka", ((0, 0), (0, 1), (1, 0), (1, 1), (2, 2), (2, 3), (3, 2), (3, 3))),
    5: ("LWSS", ((0, 1), (0, 4), (1, 0), (2, 0), (2, 4), (3, 0), (3, 1), (3, 2), (3, 3), (3, 4))),
}
FACTIONS = (
    ("SARKANĀ", (235, 65, 75)),
    ("DZELTENĀ", (245, 210, 65)),
    ("ZILĀ", (70, 135, 235)),
    ("ZAĻĀ", (70, 195, 120)),
    ("VIOLETĀ", (185, 85, 220)),
)


@dataclass(slots=True)
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    life: float
    duration: float
    size: float


@dataclass(slots=True)
class Effect:
    x: float
    y: float
    color: tuple[int, int, int]
    life: float
    duration: float


def mix(colors: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    if not colors:
        return MINT
    hsv = [colorsys.rgb_to_hsv(*(c / 255 for c in color)) for color in colors]
    x = sum(math.cos(h * math.tau) * s for h, s, _ in hsv)
    y = sum(math.sin(h * math.tau) * s for h, s, _ in hsv)
    hue = hsv[0][0] if math.isclose(x, y, abs_tol=1e-9) else math.atan2(y, x) / math.tau % 1
    saturation = sum(c[1] for c in hsv) / len(hsv)
    value = sum(c[2] for c in hsv) / len(hsv)
    return tuple(round(c * 255) for c in colorsys.hsv_to_rgb(hue, saturation, value))


def reflect(index: int, length: int) -> int:
    if length <= 1:
        return 0
    if index < 0:
        return -index
    if index >= length:
        return 2 * length - 2 - index
    return index


def neighbors(row: int, col: int, rows: int = ROWS, cols: int = COLS):
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr or dc:
                pos = (reflect(row + dr, rows), reflect(col + dc, cols))
                if pos != (row, col):
                    yield pos


def advance(cells: list[list[bool]]) -> list[list[bool]]:
    rows = len(cells)
    if not rows:
        return []
    cols = len(cells[0])
    result = [[False] * cols for _ in range(rows)]
    for r in range(rows):
        for c in range(cols):
            count = sum(
                cells[reflect(r + dr, rows)][reflect(c + dc, cols)]
                for dr in (-1, 0, 1)
                for dc in (-1, 0, 1)
                if dr or dc
            )
            result[r][c] = count == 3 or (cells[r][c] and count == 2)
    return result


def defeats(attacker: int, defender: int) -> bool:
    """Five-way rock-paper-scissors: every faction has two wins and losses."""
    return (attacker - defender) % len(FACTIONS) in (1, 2)


class GameOfLife(arcade.Window):
    def __init__(self) -> None:
        super().__init__(WIDTH, HEIGHT, "LIFE // SYNTH — cellular dream")
        arcade.set_background_color(SPACE)
        self.cells = [[False] * COLS for _ in range(ROWS)]
        self.colors = [[None] * COLS for _ in range(ROWS)]
        self.factions = [[-1] * COLS for _ in range(ROWS)]
        self.generation = self.population = self.battles = 0
        self.speed, self.clock, self.elapsed = 6, 0.0, 0.0
        self.running, self.selected = False, None
        self.last_cell = None
        self.particles: list[Particle] = []
        self.rings: list[Effect] = []
        self.trails: list[Effect] = []
        self.stars = [
            (random.randrange(WIDTH), random.randrange(HEIGHT), random.uniform(.6, 1.6), random.random() * math.tau)
            for _ in range(110)
        ]
        self.seed()

    def burst(self, x: float, y: float, color: tuple[int, int, int], count: int = 18) -> None:
        self.rings.append(Effect(x, y, color, .65, .65))
        for _ in range(count):
            angle, speed = random.random() * math.tau, random.uniform(18, 105)
            life = random.uniform(.35, .9)
            self.particles.append(Particle(x, y, math.cos(angle) * speed, math.sin(angle) * speed, color, life, life, random.uniform(1, 2.5)))
        self.particles, self.rings = self.particles[-260:], self.rings[-32:]

    def seed(self) -> None:
        for i, key in enumerate((3, 5, 1, 4, 2, 3, 5, 4, 1, 2, 5, 3, 4, 2)):
            angle = i * math.tau / 14
            self.selected = key
            self.place(round(ROWS / 2 + math.sin(angle) * ROWS * .29),
                       round(COLS / 2 + math.cos(angle) * COLS * .29), effects=False)
        self.selected = None
        self.population = sum(map(sum, self.cells))
        self.running = True

    def place(self, row: int, col: int, effects: bool = True) -> None:
        if self.selected is None:
            return
        shape = PATTERNS[self.selected][1]
        color = FACTIONS[self.selected - 1][1]
        top, left = row - max(r for r, _ in shape) // 2, col - max(c for _, c in shape) // 2
        for dr, dc in shape:
            r, c = top + dr, left + dc
            if 0 <= r < ROWS and 0 <= c < COLS:
                old = self.colors[r][c]
                if not self.cells[r][c]:
                    self.population += 1
                self.cells[r][c] = True
                self.colors[r][c] = mix([old, color]) if old else color
                self.factions[r][c] = self.selected - 1
        self.mix_contacts()
        if effects:
            self.burst(col * CELL + CELL / 2, row * CELL + CELL / 2, color, 12)

    def mix_contacts(self) -> None:
        old = [line[:] for line in self.colors]
        for r in range(ROWS):
            for c in range(COLS):
                if self.cells[r][c] and old[r][c]:
                    touching = [old[nr][nc] for nr, nc in neighbors(r, c) if self.cells[nr][nc] and old[nr][nc] and old[nr][nc] != old[r][c]]
                    if touching:
                        self.colors[r][c] = mix([old[r][c], *touching])

    def step(self) -> None:
        previous, colors, factions = self.cells, self.colors, self.factions
        alive = advance(previous)
        new_colors = [[None] * COLS for _ in range(ROWS)]
        new_factions = [[-1] * COLS for _ in range(ROWS)]
        births, deaths = [], []

        for r in range(ROWS):
            for c in range(COLS):
                if previous[r][c] and not alive[r][c]:
                    deaths.append((r, c, colors[r][c] or MINT))
                    continue
                if not alive[r][c]:
                    continue
                nearby = [(nr, nc) for nr, nc in neighbors(r, c) if previous[nr][nc]]
                sources = [factions[nr][nc] for nr, nc in nearby if factions[nr][nc] >= 0]
                faction = factions[r][c] if previous[r][c] else (max(set(sources), key=sources.count) if sources else -1)
                pigment = colors[r][c] if previous[r][c] else mix([colors[nr][nc] for nr, nc in nearby if colors[nr][nc]])
                new_factions[r][c], new_colors[r][c] = faction, pigment or MINT
                if not previous[r][c]:
                    births.append((r, c, pigment or MINT))

        # Snapshot-based invasion: every faction beats two others in a balanced cycle.
        original_factions = [line[:] for line in new_factions]
        conflicts = []
        for r in range(ROWS):
            for c in range(COLS):
                defender = original_factions[r][c]
                if not alive[r][c] or defender < 0:
                    continue
                pressure: dict[int, int] = {}
                for nr, nc in neighbors(r, c):
                    attacker = original_factions[nr][nc]
                    if alive[nr][nc] and attacker >= 0 and defeats(attacker, defender):
                        pressure[attacker] = pressure.get(attacker, 0) + 1
                if pressure and random.random() < min(.68, .14 + .14 * max(pressure.values())):
                    attacker = max(pressure, key=pressure.get)
                    new_factions[r][c] = attacker
                    new_colors[r][c] = mix([new_colors[r][c] or MINT, FACTIONS[attacker][1]])
                    conflicts.append((r, c, new_colors[r][c]))

        self.cells, self.colors, self.factions = alive, new_colors, new_factions
        self.generation += 1
        self.population = sum(map(sum, alive))
        self.battles += len(conflicts)
        for r, c, color in random.sample(births, min(5, len(births))):
            self.burst(c * CELL + CELL / 2, r * CELL + CELL / 2, color, 4)
        self.trails.extend(Effect(c * CELL + 2, r * CELL + 2, color, .8, .8) for r, c, color in random.sample(deaths, min(120, len(deaths))))
        self.trails = self.trails[-500:]
        for r, c, color in random.sample(conflicts, min(3, len(conflicts))):
            self.burst(c * CELL + 2, r * CELL + 2, color, 7)

    def cell_at(self, x: float, y: float):
        return (int(y // CELL), int(x // CELL)) if 0 <= x < WIDTH and 0 <= y < BOARD_HEIGHT else None

    def draw_line(self, start: tuple[int, int], end: tuple[int, int]) -> None:
        r, c = start
        er, ec = end
        dx, sx, dy, sy = abs(ec - c), (1 if c < ec else -1), -abs(er - r), (1 if r < er else -1)
        error = dx + dy
        while True:
            if not self.cells[r][c]:
                self.population += 1
            self.cells[r][c], self.colors[r][c], self.factions[r][c] = True, MINT, -1
            if (r, c) == end:
                break
            twice = 2 * error
            if twice >= dy:
                error, c = error + dy, c + sx
            if twice <= dx:
                error, r = error + dx, r + sy

    def on_draw(self) -> None:
        self.clear()
        for radius, color in ((BOARD_HEIGHT * .54, (35, 18, 68, 34)), (BOARD_HEIGHT * .32, (10, 74, 107, 22))):
            arcade.draw_circle_filled(WIDTH / 2, BOARD_HEIGHT / 2, radius, color, 64)
        for radius, color in ((BOARD_HEIGHT * .34, (86, 48, 150, 25)), (BOARD_HEIGHT * .48, (38, 111, 145, 22)), (BOARD_HEIGHT * .64, (103, 45, 122, 18))):
            arcade.draw_circle_outline(WIDTH / 2, BOARD_HEIGHT / 2, radius, color, 1)
        for x, y, size, phase in self.stars:
            pulse = .5 + .5 * math.sin(self.elapsed * 1.8 + phase)
            arcade.draw_circle_filled(x, y, size * (.8 + pulse * .5), (142, 190, 255, int(35 + pulse * 125)))
        for effect in self.trails:
            arcade.draw_rect_filled(arcade.XYWH(effect.x, effect.y, CELL - 1, CELL - 1), (*effect.color, int(100 * effect.life / effect.duration)))
        for r, line in enumerate(self.cells):
            for c, alive in enumerate(line):
                if alive:
                    color = self.colors[r][c] or MINT
                    pulse = .5 + .5 * math.sin(self.elapsed * 2.5 + r * .071 + c * .043)
                    bright = tuple(min(255, int(channel * (.78 + pulse * .22))) for channel in color)
                    arcade.draw_rect_filled(arcade.XYWH(c * CELL + 2, r * CELL + 2, CELL - 1, CELL - 1), bright)
        for ring in self.rings:
            arcade.draw_circle_outline(ring.x, ring.y, (1 - ring.life / ring.duration) * 48 + 2, (*ring.color, int(180 * ring.life / ring.duration)), 1.5)
        for p in self.particles:
            arcade.draw_circle_filled(p.x, p.y, p.size * (.45 + p.life / p.duration), (*p.color, int(255 * p.life / p.duration)))
        for x in range(0, WIDTH + 1, CELL):
            arcade.draw_line(x, 0, x, BOARD_HEIGHT, (25, 34, 55, 100), 1)
        for y in range(0, BOARD_HEIGHT + 1, CELL):
            arcade.draw_line(0, y, WIDTH, y, (25, 34, 55, 100), 1)
        arcade.draw_rect_filled(arcade.XYWH(WIDTH / 2, BOARD_HEIGHT + PANEL / 2, WIDTH, PANEL), (13, 17, 34, 242))
        arcade.draw_text(f"L I F E  //  S Y N T H     GEN {self.generation:05d}", 16, HEIGHT - 25, TEXT, 17)
        arcade.draw_text(f"{'KARŠANA' if self.running else 'PAUZE'} | {self.population:,} šūnas | {self.speed} paaudz./s | {self.battles} sadursmes", 16, HEIGHT - 46, MINT if self.running else MUTED, 12)
        name = f"{PATTERNS[self.selected][0]} — {FACTIONS[self.selected - 1][0]}" if self.selected else "ZĪMĒŠANA — neitrāla"
        arcade.draw_text(name, 16, HEIGHT - 63, FACTIONS[self.selected - 1][1] if self.selected else MUTED, 10)
        arcade.draw_text("1–5 FIGŪRAS | 0 ZĪMĒ | KATRAI 2 UZVARAS / 2 ZAUDĒJUMI | SPACE PAUZE | N SOLIS | R HAOSS | C TĪRĪT | ↑/↓", 16, HEIGHT - 77, MUTED, 8)

    def on_update(self, delta_time: float) -> None:
        dt = min(delta_time, .05)
        self.elapsed += dt
        for p in self.particles:
            p.x, p.y, p.vx, p.vy, p.life = p.x + p.vx * dt, p.y + p.vy * dt, p.vx * .985, p.vy * .985, p.life - dt
        self.particles = [p for p in self.particles if p.life > 0]
        for effect in self.rings + self.trails:
            effect.life -= dt
        self.rings = [e for e in self.rings if e.life > 0]
        self.trails = [e for e in self.trails if e.life > 0]
        if self.running:
            self.clock += dt
            if self.clock >= 1 / self.speed:
                self.step()
                self.clock %= 1 / self.speed

    def on_mouse_press(self, x: float, y: float, button: int, _modifiers: int) -> None:
        if button != arcade.MOUSE_BUTTON_LEFT:
            return
        cell = self.cell_at(x, y)
        self.last_cell = cell
        if cell is None:
            return
        r, c = cell
        if self.selected:
            self.place(r, c)
        else:
            self.cells[r][c] = not self.cells[r][c]
            self.population += 1 if self.cells[r][c] else -1
            self.colors[r][c], self.factions[r][c] = (MINT, -1) if self.cells[r][c] else (None, -1)

    def on_mouse_drag(self, x: float, y: float, _dx: float, _dy: float, buttons: int, _modifiers: int) -> None:
        if not buttons & arcade.MOUSE_BUTTON_LEFT or self.selected:
            return
        cell = self.cell_at(x, y)
        if cell is None:
            self.last_cell = None
        elif self.last_cell is None:
            self.draw_line(cell, cell)
            self.last_cell = cell
        else:
            self.draw_line(self.last_cell, cell)
            self.last_cell = cell

    def on_mouse_release(self, _x: float, _y: float, button: int, _modifiers: int) -> None:
        if button == arcade.MOUSE_BUTTON_LEFT:
            self.last_cell = None

    def on_key_press(self, key: int, _modifiers: int) -> None:
        if key in (arcade.key.KEY_0, arcade.key.NUM_0):
            self.selected = None
        elif key in (arcade.key.KEY_1, arcade.key.NUM_1, arcade.key.KEY_2, arcade.key.NUM_2,
                     arcade.key.KEY_3, arcade.key.NUM_3, arcade.key.KEY_4, arcade.key.NUM_4,
                     arcade.key.KEY_5, arcade.key.NUM_5):
            self.selected = (key - arcade.key.KEY_0) if arcade.key.KEY_1 <= key <= arcade.key.KEY_5 else key - arcade.key.NUM_0
        elif key == arcade.key.SPACE:
            self.running = not self.running
        elif key == arcade.key.N:
            self.step()
        elif key == arcade.key.R:
            self.cells = [[random.random() < .2 for _ in range(COLS)] for _ in range(ROWS)]
            self.factions = [[random.randrange(5) if alive else -1 for alive in row] for row in self.cells]
            self.colors = [[FACTIONS[self.factions[r][c]][1] if self.cells[r][c] else None for c in range(COLS)] for r in range(ROWS)]
            self.population, self.generation, self.battles = sum(map(sum, self.cells)), 0, 0
        elif key == arcade.key.C:
            self.cells, self.colors, self.factions = [[False] * COLS for _ in range(ROWS)], [[None] * COLS for _ in range(ROWS)], [[-1] * COLS for _ in range(ROWS)]
            self.population = self.generation = self.battles = 0
            self.running = False
        elif key == arcade.key.UP:
            self.speed = min(30, self.speed + 1)
        elif key == arcade.key.DOWN:
            self.speed = max(1, self.speed - 1)


def main() -> None:
    GameOfLife()
    arcade.run()


