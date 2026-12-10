"""Smoke tests for the Tkinter interface.

The tests open one window for a short time and close it again.
They call the handlers directly. They do not start the main loop.
The tests do not run on a computer that has no display.
"""

import os
import re
import tempfile
import time
import tkinter as tk
import unittest

import game_of_life as gol
from engine import PATTERNS, LifeEngine


class FakeEvent:
    """A small stand-in for a Tkinter event."""

    def __init__(self, **values):
        self.__dict__.update(values)


class UiSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest(f"Tkinter has no display: {error}")
        cls.errors = []
        cls.root.report_callback_exception = lambda *args: cls.errors.append(args)
        cls.app = gol.LifeApp(cls.root)
        cls.pump()

    @classmethod
    def tearDownClass(cls):
        cls.app.close()

    @classmethod
    def pump(cls, count=4):
        for _ in range(count):
            cls.root.update()

    def setUp(self):
        app = self.app
        size = (gol.DEFAULT_WIDTH, gol.DEFAULT_HEIGHT)
        if (app.engine.width, app.engine.height) != size:
            app.engine = LifeEngine(*size)
        app.clear()
        app.reset_defaults()
        if app.theme.name != "dark":
            app.toggle_theme()
        self.pump()

    def tearDown(self):
        self.app.pause()
        self.pump()
        self.assertEqual(self.errors, [])

    # -- helpers

    def shown_cells(self):
        """Read the stage image and return the cells that look live."""
        app = self.app
        app._flush()
        size, gap, engine = app._cell_size, app._gap, app.engine
        dead = tuple(gol.rgb_bytes(app.theme["stage"]))
        shown = set()
        for y in range(engine.height):
            for x in range(engine.width):
                pixel = tuple(app._image.get(x * size + gap, y * size + gap))
                if pixel != dead:
                    shown.add((x, y))
        return shown

    def mouse(self, x, y):
        """Make a mouse event at the center of cell (x, y)."""
        app = self.app
        size = app._cell_size
        return FakeEvent(x=app._origin[0] + x * size + size // 2,
                         y=app._origin[1] + y * size + size // 2)

    def key(self, name, state=0, widget=None):
        self.app._on_key(FakeEvent(keysym=name, state=state,
                                   widget=widget or self.app.stage))

    # -- tests

    def test_window_starts_with_dark_theme_and_demo_patterns(self):
        self.assertEqual(self.app.theme.name, "dark")
        self.assertEqual(self.app.stage.cget("bg"), gol.TOKENS["dark"]["stage"])
        self.app._seed_demo()
        self.pump()
        self.assertGreater(self.app.engine.population, 50)
        self.assertEqual(self.shown_cells(), self.app.engine.live_cells())

    def test_step_draws_the_new_generation(self):
        app = self.app
        app.select_pattern("glider")
        app.stamp_at(10, 10)
        before = app.engine.live_cells()
        for _ in range(4):
            app.step_once()
        self.pump()
        self.assertEqual(app.engine.generation, 4)
        self.assertEqual(app.engine.live_cells(),
                         {(x + 1, y + 1) for x, y in before})
        self.assertEqual(self.shown_cells(), app.engine.live_cells())
        self.assertEqual(app._stats["generation"].cget("text"), "4")
        self.assertEqual(app._stats["population"].cget("text"), "5")
        self.assertEqual(list(app.history), [5, 5, 5, 5, 5])

    def test_mouse_draws_and_erases_with_drag(self):
        app = self.app
        app.set_tool(gol.TOOL_DRAW)
        app._on_press(self.mouse(5, 5), True)
        app._on_drag(self.mouse(9, 5), True)
        app._on_release(self.mouse(9, 5))
        self.assertEqual(app.engine.live_cells(), {(x, 5) for x in range(5, 10)})
        app._on_press(self.mouse(5, 5), False)
        app._on_drag(self.mouse(7, 5), False)
        app._on_release(self.mouse(7, 5))
        self.assertEqual(app.engine.live_cells(), {(8, 5), (9, 5)})
        app.set_tool(gol.TOOL_ERASE)
        app._on_press(self.mouse(8, 5), True)
        self.assertEqual(app.engine.live_cells(), {(9, 5)})
        self.assertEqual(self.shown_cells(), {(9, 5)})

    def test_pattern_tool_shows_a_preview_and_stamps(self):
        app = self.app
        for key in PATTERNS:
            app.select_pattern(key)
        self.assertEqual(app.tool, gol.TOOL_PATTERN)
        app.select_pattern("gosper_gun")
        app._on_hover(self.mouse(40, 30))
        self.assertEqual(len(app.stage.find_withtag("ghost")), 36)
        app.rotate_pattern()
        self.assertEqual(gol.cells_size(app.pattern_cells), (9, 36))
        self.assertEqual(len(app.stage.find_withtag("ghost")), 36)
        app.flip_pattern()
        app._on_press(self.mouse(40, 30), True)
        self.pump()
        self.assertEqual(app.engine.population, 36)
        self.assertEqual(self.shown_cells(), app.engine.live_cells())
        app.set_tool(gol.TOOL_DRAW)
        self.assertEqual(len(app.stage.find_withtag("ghost")), 0)

    def test_rule_presets_and_custom_rule(self):
        app = self.app
        self.assertTrue(app.apply_rule("b36/s23"))
        self.assertEqual(str(app.engine.rule), "B36/S23")
        self.assertEqual(app.rule_field.get(), "B36/S23")
        self.assertFalse(app.apply_rule("nonsense"))
        self.assertEqual(str(app.engine.rule), "B36/S23")
        self.assertTrue(app._rule_bad)
        self.assertTrue(app.apply_rule("B1357/S02468"))
        self.assertFalse(app._rule_bad)
        self.assertEqual(app.rule_select.get(), "B1357/S02468")
        app.paint_cells([(5, 5), (6, 5)], True)
        for _, rule in gol.RULE_PRESETS:
            app.rule_select.choose(rule)
            self.assertEqual(str(app.engine.rule), rule)
            app.step_once()
        self.pump()

    def test_settings_change_the_engine_and_the_view(self):
        app = self.app
        app.set_speed(999)
        self.assertEqual(app.speed, gol.SPEED_MAX)
        app.set_density(40)
        app.random_fill()
        self.assertTrue(3000 < app.engine.population < 4700)
        app.set_wrap(False)
        self.assertFalse(app.engine.wrap)
        for value in (False, True):
            app.set_age_colors(value)
            app.set_show_grid(value)
            self.pump()
            self.assertEqual(self.shown_cells(), app.engine.live_cells())
        for section in (app.simulation_section, app.draw_section,
                        app.rule_section, app.look_section):
            section.toggle()
            self.pump()
        app.reset_defaults()
        self.assertTrue(app.engine.wrap)
        self.assertEqual(app.speed, gol.SPEED_DEFAULT)

    def test_theme_toggle_recolors_the_window(self):
        app = self.app
        app.select_pattern("pulsar")
        app.stamp_at(30, 30)
        app.toggle_theme()
        self.pump()
        self.assertEqual(app.theme.name, "light")
        self.assertEqual(app.stage.cget("bg"), gol.TOKENS["light"]["stage"])
        self.assertEqual(app.root.cget("bg"), gol.TOKENS["light"]["bg"])
        self.assertEqual(self.shown_cells(), app.engine.live_cells())
        app.step_once()
        app.toggle_theme()
        self.pump()
        self.assertEqual(app.theme.name, "dark")
        self.assertEqual(self.shown_cells(), app.engine.live_cells())

    def test_save_and_load_round_trip(self):
        app = self.app
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "laukums_ā.json")
            app.select_pattern("pulsar")
            app.stamp_at(30, 30)
            app.apply_rule("B36/S23")
            app.set_wrap(False)
            for _ in range(4):
                app.step_once()
            cells, generation = dict(app.engine.cells), app.engine.generation
            app.save_to(path)
            self.assertEqual(app.file_label.cget("text"), "laukums_ā.json")

            app.clear()
            app.apply_rule("B3/S23")
            app.set_wrap(True)
            app.load_from(path)
            self.pump()
            self.assertEqual(app.engine.cells, cells)
            self.assertEqual(app.engine.generation, generation)
            self.assertEqual(str(app.engine.rule), "B36/S23")
            self.assertFalse(app.engine.wrap)
            self.assertFalse(app.wrap_switch.get())
            self.assertEqual(app.rule_field.get(), "B36/S23")
            self.assertEqual(self.shown_cells(), app.engine.live_cells())

            # A file with a different grid size must also load.
            small = LifeEngine(40, 30)
            small.stamp(PATTERNS["glider"].cells(), 5, 5)
            small.save(path)
            app.load_from(path)
            self.pump()
            self.assertEqual((app.engine.width, app.engine.height), (40, 30))
            self.assertEqual(self.shown_cells(), app.engine.live_cells())

            # A bad file must not replace the grid.
            with open(path, "w", encoding="utf-8") as file:
                file.write("{}")
            with self.assertRaises(ValueError):
                app.load_from(path)
            self.assertEqual((app.engine.width, app.engine.height), (40, 30))


    def test_timer_runs_the_simulation_and_stops_on_an_empty_grid(self):
        app = self.app
        app.random_fill()
        app.set_speed(gol.SPEED_MAX)
        app.start()
        end = time.perf_counter() + 0.5
        while time.perf_counter() < end:
            self.root.update()
        self.assertTrue(app.running)
        app.pause()
        self.assertGreater(app.engine.generation, 3)
        self.assertEqual(self.shown_cells(), app.engine.live_cells())

        app.clear()
        app.paint_cells([(3, 3)], True)
        app.start()
        end = time.perf_counter() + 2
        while app.running and time.perf_counter() < end:
            self.root.update()
        self.assertFalse(app.running)
        self.assertEqual(app.engine.population, 0)

    def test_keyboard_shortcuts(self):
        app = self.app
        self.key("space")
        self.assertTrue(app.running)
        self.key("space")
        self.assertFalse(app.running)
        generation = app.engine.generation
        self.key("n")
        self.assertEqual(app.engine.generation, generation + 1)
        self.key("3")
        self.assertEqual(app.tool, gol.TOOL_PATTERN)
        self.key("1")
        self.assertEqual(app.tool, gol.TOOL_DRAW)
        self.key("t")
        self.assertEqual(app.theme.name, "light")
        self.key("t")
        self.key("plus")
        self.assertEqual(app.speed, gol.SPEED_DEFAULT + 1)
        for name in ("minus", "r", "m", "f", "c"):
            self.key(name)
        self.assertEqual(app.engine.population, 0)
        # A key in the rule field must not start an action.
        self.key("f", widget=app.rule_field.entry)
        self.assertEqual(app.engine.population, 0)

    def test_window_resize_keeps_the_cells(self):
        app = self.app
        app.select_pattern("pulsar")
        app.stamp_at(30, 30)
        start = self.root.geometry().split("+")[0]
        self.root.geometry("900x600")
        self.pump(8)
        self.assertEqual(self.shown_cells(), app.engine.live_cells())
        self.root.geometry(start)
        self.pump(8)
        self.assertEqual(self.shown_cells(), app.engine.live_cells())


class ColorTokenTest(unittest.TestCase):
    def test_all_colors_are_in_the_token_dictionary(self):
        with open(gol.__file__, encoding="utf-8") as file:
            source = file.read()
        start = source.index("TOKENS = {")
        end = source.index("FONT_UI =")
        outside = [
            match.group(0)
            for match in re.finditer(r"#[0-9a-fA-F]{3,8}\b", source)
            if not start <= match.start() < end
        ]
        self.assertEqual(outside, [])

    def test_both_themes_have_the_same_tokens(self):
        self.assertEqual(set(gol.TOKENS["dark"]), set(gol.TOKENS["light"]))

    def test_mix_blends_two_colors(self):
        black, white = "#000000", "#ffffff"
        self.assertEqual(gol.mix(white, black, 1.0), white)
        self.assertEqual(gol.mix(white, black, 0.0), black)
        self.assertEqual(gol.mix(white, black, 0.5), "#808080")

    def test_age_color_index_grows_with_age(self):
        indexes = [gol.age_color_index(age) for age in (1, 2, 3, 4, 5, 8, 9, 16, 17, 500)]
        self.assertEqual(indexes, [0, 1, 2, 2, 3, 3, 4, 4, 5, 5])

    def test_line_cells_has_no_gaps(self):
        self.assertEqual(gol.line_cells((2, 2), (2, 2)), [(2, 2)])
        cells = gol.line_cells((0, 0), (7, 3))
        self.assertEqual(cells[0], (0, 0))
        self.assertEqual(cells[-1], (7, 3))
        for (x1, y1), (x2, y2) in zip(cells, cells[1:]):
            self.assertLessEqual(max(abs(x2 - x1), abs(y2 - y1)), 1)


if __name__ == "__main__":
    unittest.main()
