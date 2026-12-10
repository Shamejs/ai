"""Tests for the Game of Life engine. Run them with: python -m unittest"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from engine import (
    PATTERNS,
    RULE_PRESETS,
    LifeEngine,
    Rule,
    cells_size,
    flip_cells,
    normalize_cells,
    rotate_cells,
)

HERE = os.path.dirname(os.path.abspath(__file__))


def make_engine(cells, width=20, height=20, **options):
    """Make an engine with the given live cells."""
    engine = LifeEngine(width, height, **options)
    for x, y in cells:
        engine.set_cell(x, y)
    return engine


def run(engine, steps):
    for _ in range(steps):
        engine.step()


def shifted(cells, dx, dy):
    return {(x + dx, y + dy) for x, y in cells}


class RuleTest(unittest.TestCase):
    def test_parse_conway(self):
        rule = Rule.parse("B3/S23")
        self.assertEqual(rule.birth, frozenset({3}))
        self.assertEqual(rule.survive, frozenset({2, 3}))

    def test_parse_accepts_lower_case_spaces_and_other_order(self):
        self.assertEqual(Rule.parse(" b63 / s32 "), Rule.parse("B36/S23"))
        self.assertEqual(Rule.parse("S23/B3"), Rule.parse("B3/S23"))

    def test_parse_empty_survival_part(self):
        rule = Rule.parse("B2/S")
        self.assertEqual(rule.birth, frozenset({2}))
        self.assertEqual(rule.survive, frozenset())

    def test_text_is_sorted(self):
        self.assertEqual(str(Rule.parse("b63/s32")), "B36/S23")
        self.assertEqual(str(Rule.parse("B2/S")), "B2/S")

    def test_bad_rules_give_value_error(self):
        for text in ("", "B3", "B3S23", "B9/S23", "B3/S2x", "B3/B2",
                     "S2/S3", "3/23", "B3/S23/S1", None, 323):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    Rule.parse(text)

    def test_all_presets_parse(self):
        for name, text in RULE_PRESETS:
            with self.subTest(name=name):
                self.assertEqual(str(Rule.parse(text)), text)


class ConwayPatternTest(unittest.TestCase):
    def test_blinker_has_period_two(self):
        engine = make_engine([(4, 5), (5, 5), (6, 5)])
        engine.step()
        self.assertEqual(engine.live_cells(), {(5, 4), (5, 5), (5, 6)})
        engine.step()
        self.assertEqual(engine.live_cells(), {(4, 5), (5, 5), (6, 5)})
        self.assertEqual(engine.generation, 2)

    def test_block_does_not_change(self):
        block = {(3, 3), (4, 3), (3, 4), (4, 4)}
        engine = make_engine(block)
        born, died = engine.step()
        self.assertEqual(engine.live_cells(), block)
        self.assertEqual((born, died), ([], []))

    def test_single_cell_dies(self):
        engine = make_engine([(5, 5)])
        born, died = engine.step()
        self.assertEqual(engine.population, 0)
        self.assertEqual((born, died), ([], [(5, 5)]))

    def test_step_returns_born_and_died_cells(self):
        engine = make_engine([(4, 5), (5, 5), (6, 5)])
        born, died = engine.step()
        self.assertEqual(set(born), {(5, 4), (5, 6)})
        self.assertEqual(set(died), {(4, 5), (6, 5)})

    def test_glider_moves_one_cell_each_four_generations(self):
        start = shifted(PATTERNS["glider"].cells(), 2, 2)
        engine = make_engine(start, 30, 30)
        run(engine, 4)
        self.assertEqual(engine.live_cells(), shifted(start, 1, 1))
        run(engine, 16)
        self.assertEqual(engine.live_cells(), shifted(start, 5, 5))

    def test_spaceships_move_two_cells_each_four_generations(self):
        for key in ("lwss", "mwss", "hwss"):
            with self.subTest(pattern=key):
                start = shifted(PATTERNS[key].cells(), 20, 10)
                engine = make_engine(start, 60, 30)
                run(engine, 4)
                # The patterns in the library point to the left.
                self.assertEqual(engine.live_cells(), shifted(start, -2, 0))

    def test_oscillators_have_the_known_period(self):
        periods = {"blinker": 2, "toad": 2, "beacon": 2,
                   "pulsar": 3, "pentadecathlon": 15}
        for key, period in periods.items():
            with self.subTest(pattern=key):
                start = shifted(PATTERNS[key].cells(), 15, 15)
                engine = make_engine(start, 45, 45, wrap=False)
                seen = []
                for _ in range(period):
                    engine.step()
                    seen.append(engine.live_cells())
                self.assertEqual(seen[-1], start)
                self.assertNotIn(start, seen[:-1])

    def test_still_lifes_do_not_change(self):
        for key in ("block", "beehive"):
            with self.subTest(pattern=key):
                start = shifted(PATTERNS[key].cells(), 5, 5)
                engine = make_engine(start)
                run(engine, 3)
                self.assertEqual(engine.live_cells(), start)

    def test_gosper_gun_makes_one_glider_each_thirty_generations(self):
        start = shifted(PATTERNS["gosper_gun"].cells(), 2, 2)
        engine = make_engine(start, 80, 60, wrap=False)
        self.assertEqual(engine.population, 36)
        run(engine, 30)
        self.assertEqual(engine.population, 36 + 5)
        self.assertTrue(start <= engine.live_cells())
        run(engine, 30)
        self.assertEqual(engine.population, 36 + 10)

    def test_diehard_dies_after_130_generations(self):
        start = shifted(PATTERNS["diehard"].cells(), 40, 40)
        engine = make_engine(start, 90, 90, wrap=False)
        run(engine, 129)
        self.assertGreater(engine.population, 0)
        engine.step()
        self.assertEqual(engine.population, 0)

    def test_r_pentomino_has_116_cells_after_1103_generations(self):
        # The grid must be large so that no glider reaches an edge.
        with mock.patch("engine.MAX_SIZE", 700):
            engine = LifeEngine(700, 700, wrap=False)
        engine.stamp(PATTERNS["r_pentomino"].cells(), 350, 350)
        run(engine, 1103)
        self.assertEqual(engine.population, 116)


class OtherRuleTest(unittest.TestCase):
    def test_seeds_rule(self):
        engine = make_engine([(5, 5), (6, 5)], rule="B2/S")
        engine.step()
        self.assertEqual(
            engine.live_cells(), {(5, 4), (6, 4), (5, 6), (6, 6)}
        )

    def test_highlife_gives_birth_with_six_neighbors(self):
        six = [(4, 4), (5, 4), (6, 4), (4, 6), (5, 6), (6, 6)]
        conway = make_engine(six, rule="B3/S23")
        highlife = make_engine(six, rule="B36/S23")
        conway.step()
        highlife.step()
        self.assertFalse(conway.is_alive(5, 5))
        self.assertTrue(highlife.is_alive(5, 5))

    def test_maze_lets_a_cell_with_one_neighbor_live(self):
        pair = {(5, 5), (6, 5)}
        conway = make_engine(pair, rule="B3/S23")
        maze = make_engine(pair, rule="B3/S12345")
        conway.step()
        maze.step()
        self.assertEqual(conway.population, 0)
        self.assertEqual(maze.live_cells(), pair)

    def test_day_and_night_lets_a_cell_with_four_neighbors_live(self):
        plus = [(5, 5), (4, 5), (6, 5), (5, 4), (5, 6)]
        conway = make_engine(plus, rule="B3/S23")
        day_night = make_engine(plus, rule="B3678/S34678")
        conway.step()
        day_night.step()
        self.assertFalse(conway.is_alive(5, 5))
        self.assertTrue(day_night.is_alive(5, 5))

    def test_rule_with_b0_gives_life_to_lonely_cells(self):
        engine = LifeEngine(3, 3, rule="B0/S")
        engine.step()
        self.assertEqual(engine.population, 9)
        engine.step()
        self.assertEqual(engine.population, 0)

    def test_rule_can_change_between_steps(self):
        engine = make_engine([(5, 5), (6, 5)])
        engine.rule = "b2/s"
        self.assertEqual(str(engine.rule), "B2/S")
        engine.step()
        self.assertEqual(engine.population, 4)
        with self.assertRaises(ValueError):
            engine.rule = "bad"
        self.assertEqual(str(engine.rule), "B2/S")


class WrapTest(unittest.TestCase):
    def test_blinker_across_the_edge_lives_with_wrap(self):
        cells = [(9, 5), (0, 5), (1, 5)]
        engine = make_engine(cells, 10, 10, wrap=True)
        engine.step()
        self.assertEqual(engine.live_cells(), {(0, 4), (0, 5), (0, 6)})
        engine.step()
        self.assertEqual(engine.live_cells(), set(cells))

    def test_blinker_across_the_edge_dies_without_wrap(self):
        engine = make_engine([(9, 5), (0, 5), (1, 5)], 10, 10, wrap=False)
        engine.step()
        self.assertEqual(engine.population, 0)

    def test_glider_returns_to_the_start_on_a_wrapped_grid(self):
        start = shifted(PATTERNS["glider"].cells(), 1, 1)
        engine = make_engine(start, 8, 8, wrap=True)
        run(engine, 4 * 8)
        self.assertEqual(engine.live_cells(), start)

    def test_glider_stops_at_the_corner_without_wrap(self):
        start = shifted(PATTERNS["glider"].cells(), 1, 1)
        engine = make_engine(start, 8, 8, wrap=False)
        run(engine, 4 * 8)
        # The glider becomes a block in the bottom-right corner.
        self.assertEqual(engine.live_cells(), {(6, 6), (7, 6), (6, 7), (7, 7)})

    def test_wrap_can_change_after_creation(self):
        engine = make_engine([(9, 5), (0, 5), (1, 5)], 10, 10, wrap=True)
        engine.wrap = False
        self.assertFalse(engine.wrap)
        engine.step()
        self.assertEqual(engine.population, 0)

    def test_corner_cell_has_eight_neighbors_only_with_wrap(self):
        others = [(x, y) for x in (9, 0, 1) for y in (9, 0, 1)
                  if (x, y) != (0, 0)]
        wrapped = make_engine(others, 10, 10, wrap=True, rule="B8/S")
        flat = make_engine(others, 10, 10, wrap=False, rule="B8/S")
        wrapped.step()
        flat.step()
        self.assertEqual(wrapped.live_cells(), {(0, 0)})
        self.assertEqual(flat.population, 0)


class CellEditTest(unittest.TestCase):
    def test_set_cell_reports_a_change(self):
        engine = LifeEngine(10, 10)
        self.assertTrue(engine.set_cell(2, 3))
        self.assertFalse(engine.set_cell(2, 3))
        self.assertTrue(engine.is_alive(2, 3))
        self.assertTrue(engine.set_cell(2, 3, False))
        self.assertFalse(engine.set_cell(2, 3, False))
        self.assertEqual(engine.population, 0)

    def test_set_cell_ignores_positions_outside_the_grid(self):
        engine = LifeEngine(10, 10)
        for x, y in ((-1, 0), (0, -1), (10, 0), (0, 10)):
            self.assertFalse(engine.set_cell(x, y))
        self.assertEqual(engine.population, 0)

    def test_age_grows_while_a_cell_lives(self):
        engine = make_engine([(3, 3), (4, 3), (3, 4), (4, 4)])
        self.assertEqual(engine.age(3, 3), 1)
        run(engine, 5)
        self.assertEqual(engine.age(3, 3), 6)
        self.assertEqual(engine.age(0, 0), 0)

    def test_new_cell_has_age_one(self):
        engine = make_engine([(4, 5), (5, 5), (6, 5)])
        engine.step()
        self.assertEqual(engine.age(5, 4), 1)
        self.assertEqual(engine.age(5, 5), 2)

    def test_clear_removes_cells_and_resets_the_generation(self):
        engine = make_engine([(4, 5), (5, 5), (6, 5)])
        engine.step()
        engine.clear()
        self.assertEqual((engine.population, engine.generation), (0, 0))

    def test_randomize_is_repeatable_with_a_seed(self):
        first = LifeEngine(40, 30)
        second = LifeEngine(40, 30)
        first.randomize(0.3, seed=7)
        second.randomize(0.3, seed=7)
        self.assertEqual(first.cells, second.cells)
        self.assertTrue(200 < first.population < 520)

    def test_randomize_density_limits(self):
        engine = LifeEngine(10, 10)
        engine.randomize(0.0)
        self.assertEqual(engine.population, 0)
        engine.randomize(1.0)
        self.assertEqual(engine.population, 100)

    def test_bad_grid_size_gives_value_error(self):
        for width, height in ((0, 10), (10, 2), (501, 10), (10.5, 10)):
            with self.subTest(size=(width, height)):
                with self.assertRaises(ValueError):
                    LifeEngine(width, height)


class PatternTest(unittest.TestCase):
    def test_library_has_the_main_patterns(self):
        for key in ("glider", "lwss", "pulsar", "gosper_gun", "r_pentomino"):
            self.assertIn(key, PATTERNS)
        self.assertGreaterEqual(len(PATTERNS), 10)

    def test_each_pattern_is_a_full_rectangle_with_a_name(self):
        for key, pattern in PATTERNS.items():
            with self.subTest(pattern=key):
                self.assertTrue(pattern.name)
                self.assertEqual(len({len(row) for row in pattern.rows}), 1)
                self.assertTrue(set("".join(pattern.rows)) <= {"O", "."})
                cells = pattern.cells()
                self.assertEqual(cells_size(cells),
                                 (len(pattern.rows[0]), len(pattern.rows)))

    def test_stamp_puts_a_pattern_on_the_grid(self):
        engine = LifeEngine(20, 20)
        changed = engine.stamp(PATTERNS["glider"].cells(), 5, 7)
        expected = {(6, 7), (7, 8), (5, 9), (6, 9), (7, 9)}
        self.assertEqual(engine.live_cells(), expected)
        self.assertEqual(set(changed), expected)
        self.assertEqual(engine.stamp(PATTERNS["glider"].cells(), 5, 7), [])

    def test_stamp_at_the_edge_with_and_without_wrap(self):
        block = PATTERNS["block"].cells()
        wrapped = LifeEngine(10, 10, wrap=True)
        wrapped.stamp(block, 9, 9)
        self.assertEqual(wrapped.live_cells(), {(9, 9), (0, 9), (9, 0), (0, 0)})
        flat = LifeEngine(10, 10, wrap=False)
        flat.stamp(block, 9, 9)
        self.assertEqual(flat.live_cells(), {(9, 9)})

    def test_rotate_turns_clockwise(self):
        row = [(0, 0), (1, 0), (2, 0)]
        self.assertEqual(rotate_cells(row), [(0, 0), (0, 1), (0, 2)])
        corner = [(0, 0), (1, 0), (0, 1)]
        self.assertEqual(rotate_cells(corner), [(0, 0), (1, 0), (1, 1)])

    def test_four_rotations_give_the_start_pattern(self):
        for key in ("glider", "gosper_gun", "r_pentomino"):
            cells = normalize_cells(PATTERNS[key].cells())
            self.assertEqual(rotate_cells(cells, 4), cells)
            turned = cells
            for _ in range(4):
                turned = rotate_cells(turned)
            self.assertEqual(turned, cells)
        self.assertEqual(cells_size(rotate_cells(PATTERNS["lwss"].cells())),
                         (4, 5))

    def test_rotated_glider_moves_in_a_new_direction(self):
        start = shifted(rotate_cells(PATTERNS["glider"].cells()), 10, 10)
        engine = make_engine(start, 30, 30)
        run(engine, 4)
        self.assertEqual(engine.live_cells(), shifted(start, -1, 1))

    def test_flip_mirrors_and_two_flips_give_the_start_pattern(self):
        cells = normalize_cells(PATTERNS["r_pentomino"].cells())
        self.assertEqual(flip_cells([(0, 0), (1, 0), (0, 1)]),
                         [(0, 0), (1, 0), (1, 1)])
        self.assertNotEqual(flip_cells(cells), cells)
        self.assertEqual(flip_cells(flip_cells(cells)), cells)


class SaveLoadTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = os.path.join(self.folder.name, "grid.json")

    def test_round_trip_keeps_the_full_state(self):
        engine = LifeEngine(30, 20, wrap=False, rule="B36/S23")
        engine.stamp(PATTERNS["glider"].cells(), 3, 3)
        engine.stamp(PATTERNS["block"].cells(), 20, 10)
        run(engine, 7)
        engine.save(self.path)
        loaded = LifeEngine.load(self.path)
        self.assertEqual((loaded.width, loaded.height), (30, 20))
        self.assertFalse(loaded.wrap)
        self.assertEqual(str(loaded.rule), "B36/S23")
        self.assertEqual(loaded.generation, 7)
        self.assertEqual(loaded.cells, engine.cells)
        self.assertEqual(loaded.age(20, 10), 8)

    def test_loaded_grid_continues_like_the_original(self):
        engine = LifeEngine(30, 20)
        engine.randomize(0.3, seed=3)
        run(engine, 5)
        engine.save(self.path)
        loaded = LifeEngine.load(self.path)
        run(engine, 10)
        run(loaded, 10)
        self.assertEqual(loaded.cells, engine.cells)

    def test_file_is_plain_json(self):
        engine = make_engine([(1, 2)], 10, 10)
        engine.save(self.path)
        with open(self.path, encoding="utf-8") as file:
            data = json.load(file)
        self.assertEqual(data["format"], "game-of-life")
        self.assertEqual(data["cells"], [[1, 2, 1]])
        self.assertEqual(data["rule"], "B3/S23")

    def test_cells_without_age_load_with_age_one(self):
        data = {"format": "game-of-life", "width": 10, "height": 10,
                "cells": [[1, 2]]}
        engine = LifeEngine.from_dict(data)
        self.assertEqual(engine.age(1, 2), 1)
        self.assertTrue(engine.wrap)

    def test_bad_files_give_value_error(self):
        good = make_engine([(1, 2)], 10, 10).to_dict()
        bad_cases = {
            "not json": "this is not json",
            "wrong type": json.dumps([1, 2, 3]),
            "wrong format": json.dumps(dict(good, format="other")),
            "no cells": json.dumps({k: v for k, v in good.items()
                                    if k != "cells"}),
            "cell outside": json.dumps(dict(good, cells=[[10, 0, 1]])),
            "bad cell": json.dumps(dict(good, cells=[["a", 0]])),
            "bad rule": json.dumps(dict(good, rule="B9/S")),
            "bad size": json.dumps(dict(good, width=100000)),
            "bad age": json.dumps(dict(good, cells=[[1, 1, 0]])),
        }
        for name, text in bad_cases.items():
            with self.subTest(case=name):
                with open(self.path, "w", encoding="utf-8") as file:
                    file.write(text)
                with self.assertRaises(ValueError):
                    LifeEngine.load(self.path)

    def test_missing_file_gives_os_error(self):
        with self.assertRaises(OSError):
            LifeEngine.load(os.path.join(self.folder.name, "missing.json"))


class EngineModuleTest(unittest.TestCase):
    def test_engine_does_not_load_tkinter(self):
        code = "import sys, engine; sys.exit(1 if 'tkinter' in sys.modules else 0)"
        result = subprocess.run([sys.executable, "-B", "-c", code], cwd=HERE)
        self.assertEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
