"""Tests for the map loader and the search algorithms of Zans_maze.py.

Run from this folder: python -m unittest -v test_Zans_maze
The tests do not open a window.
"""

import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import Zans_maze as zm  # noqa: E402

SIMPLE = "\n".join([
    "#######",
    "#A    #",
    "# ### #",
    "#    B#",
    "#######",
])

# This map has a loop. The short way and the long way go around a block.
LOOP = "\n".join([
    "#########",
    "#A      #",
    "# ##### #",
    "# ##### #",
    "#   B   #",
    "#########",
])

CLOSED = "\n".join([
    "#####",
    "#A#B#",
    "#####",
])

OWN_MAP = zm.MAZE_DIR / "maze_Zans_41x61.txt"
COURSE_MAPS = [
    "Ances labirints.txt",
    "mana_maze.txt",
    "maze_15x25.txt",
    "maze_201x301.txt",
    "maze_25x41.txt",
    "maze_Klavs_101x151.txt",
    "zanes_labirints.txt",
]


def check_path(test, maze, result):
    """Check that a path starts at A, ends at B and has only legal steps."""
    test.assertTrue(result.found)
    test.assertEqual(result.path[0], maze.start)
    test.assertEqual(result.path[-1], maze.goal)
    test.assertEqual(len(set(result.path)), len(result.path))
    for (row, col), (next_row, next_col) in zip(result.path, result.path[1:]):
        test.assertEqual(abs(row - next_row) + abs(col - next_col), 1)
    for row, col in result.path:
        test.assertFalse(maze.is_wall(row, col))


class LoaderTest(unittest.TestCase):
    def test_common_format(self):
        maze = zm.parse_maze(SIMPLE, "simple")
        self.assertEqual((maze.rows, maze.cols), (5, 7))
        self.assertEqual(maze.start, (1, 1))
        self.assertEqual(maze.goal, (3, 5))
        self.assertTrue(maze.is_wall(0, 0))
        self.assertFalse(maze.is_wall(1, 2))
        self.assertEqual(maze.notes, [])
        self.assertEqual(maze.to_text(), SIMPLE + "\n")

    def test_cell_outside_map_is_wall(self):
        maze = zm.parse_maze(SIMPLE)
        self.assertTrue(maze.is_wall(-1, 0))
        self.assertTrue(maze.is_wall(0, 99))

    def test_other_marks(self):
        text = "XXXXXXX\nXS....X\nX.111.X\nX0000EX\nXXXXXXX"
        maze = zm.parse_maze(text)
        self.assertEqual(maze.to_text(), SIMPLE + "\n")
        goal_g = zm.parse_maze(text.replace("E", "G"))
        self.assertEqual(goal_g.goal, (3, 5))

    def test_lower_case_marks(self):
        maze = zm.parse_maze("xxxxx\nxa bx\nxxxxx")
        self.assertEqual(maze.start, (1, 1))
        self.assertEqual(maze.goal, (1, 3))

    def test_windows_line_ends_and_empty_end_lines(self):
        maze = zm.parse_maze(SIMPLE.replace("\n", "\r\n") + "\r\n\r\n")
        self.assertEqual((maze.rows, maze.cols), (5, 7))

    def test_short_rows_get_walls(self):
        maze = zm.parse_maze("#######\n#A   B\n####")
        self.assertEqual(maze.cols, 7)
        self.assertEqual(maze.grid[1], "#A   B#")
        self.assertEqual(maze.grid[2], "#######")
        self.assertEqual(len(maze.notes), 1)
        self.assertIn("2", maze.notes[0])

    def test_empty_text(self):
        with self.assertRaises(zm.MazeError):
            zm.parse_maze("")
        with self.assertRaises(zm.MazeError):
            zm.parse_maze("\n\n")

    def test_start_count(self):
        with self.assertRaisesRegex(zm.MazeError, "nav sākuma"):
            zm.parse_maze("#####\n#  B#\n#####")
        with self.assertRaisesRegex(zm.MazeError, "sākumu"):
            zm.parse_maze("#####\n#ASB#\n#####")

    def test_goal_count(self):
        with self.assertRaisesRegex(zm.MazeError, "nav mērķa"):
            zm.parse_maze("#####\n#A  #\n#####")
        with self.assertRaisesRegex(zm.MazeError, "mērķu"):
            zm.parse_maze("#####\n#ABE#\n#####")

    def test_unknown_mark(self):
        with self.assertRaisesRegex(zm.MazeError, r'"\?" \(2\. rinda, 3\. kolonna\)'):
            zm.parse_maze("#####\n#A?B#\n#####")
        with self.assertRaisesRegex(zm.MazeError, "U\\+0009"):
            zm.parse_maze("#####\n#A\tB#\n#####")

    def test_requirements_text_is_not_a_map(self):
        with self.assertRaises(zm.MazeError):
            zm.parse_maze("pygame-ce>=2.5.3\n\narcade==3.3.3\n")


class FindMapsTest(unittest.TestCase):
    def test_folder_scan(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "b_good.txt").write_text(SIMPLE, encoding="utf-8")
            (folder / "A_marks.TXT").write_text("XXXXX\nXS.EX\nXXXXX", encoding="utf-8")
            (folder / "with_bom.txt").write_bytes(b"\xef\xbb\xbf" + SIMPLE.encode("utf-8"))
            (folder / "requirements.txt").write_text("numpy>=2.0\n", encoding="utf-8")
            (folder / "two_goals.txt").write_text("#####\n#ABB#\n#####", encoding="utf-8")
            (folder / "notes.md").write_text(SIMPLE, encoding="utf-8")
            (folder / "sub.txt").mkdir()
            maps, skipped = zm.find_maps(folder)
        self.assertEqual([maze.name for maze in maps],
                         ["A_marks.TXT", "b_good.txt", "with_bom.txt"])
        self.assertEqual([name for name, _ in skipped],
                         ["requirements.txt", "two_goals.txt"])
        for _, reason in skipped:
            self.assertTrue(reason)

    def test_missing_folder(self):
        maps, skipped = zm.find_maps(HERE / "no_such_folder")
        self.assertEqual(maps, [])
        self.assertEqual(len(skipped), 1)

    def test_default_folder_is_parent_of_program_folder(self):
        self.assertEqual(zm.MAZE_DIR, HERE.parent)

    def test_course_maps_are_found(self):
        maps, skipped = zm.find_maps()
        names = {maze.name for maze in maps}
        for name in COURSE_MAPS + [OWN_MAP.name]:
            if (zm.MAZE_DIR / name).is_file():
                self.assertIn(name, names)
        if (zm.MAZE_DIR / "requirements.txt").is_file():
            self.assertIn("requirements.txt", {name for name, _ in skipped})


class AlgorithmTest(unittest.TestCase):
    def test_all_algorithms_find_a_legal_path(self):
        for text in (SIMPLE, LOOP):
            maze = zm.parse_maze(text)
            for key in zm.ALGORITHMS:
                with self.subTest(key=key, rows=maze.rows):
                    result = zm.solve(maze, key, max_runs=1)
                    check_path(self, maze, result)
                    self.assertEqual(result.visited[0], maze.start)
                    self.assertEqual(result.visited[-1], maze.goal)
                    self.assertEqual(len(set(result.visited)), result.visited_count)
                    self.assertLessEqual(result.visited_count, maze.open_count)
                    self.assertTrue(set(result.path) <= set(result.visited))

    def test_shortest_path_length(self):
        simple = zm.parse_maze(SIMPLE)
        loop = zm.parse_maze(LOOP)
        for key in ("bfs", "astar"):
            self.assertEqual(zm.solve(simple, key, max_runs=1).steps, 6)
            self.assertEqual(zm.solve(loop, key, max_runs=1).steps, 6)

    def test_dfs_can_take_the_long_way(self):
        # DFS tries "up" and "right" first, so it goes around the block.
        loop = zm.parse_maze(LOOP)
        self.assertEqual(zm.solve(loop, "dfs", max_runs=1).steps, 12)

    def test_astar_visits_no_more_cells_than_bfs_on_open_field(self):
        rows = ["#" * 12] + ["#" + " " * 10 + "#" for _ in range(10)] + ["#" * 12]
        rows[1] = "#A" + " " * 9 + "#"
        rows[10] = "#" + " " * 9 + "B#"
        maze = zm.parse_maze("\n".join(rows))
        bfs = zm.solve(maze, "bfs", max_runs=1)
        astar = zm.solve(maze, "astar", max_runs=1)
        greedy = zm.solve(maze, "greedy", max_runs=1)
        self.assertEqual(bfs.steps, 18)
        self.assertEqual(astar.steps, 18)
        self.assertLess(astar.visited_count, bfs.visited_count)
        self.assertLessEqual(greedy.visited_count, astar.visited_count)

    def test_no_path(self):
        maze = zm.parse_maze(CLOSED)
        for key in zm.ALGORITHMS:
            with self.subTest(key=key):
                result = zm.solve(maze, key, max_runs=1)
                self.assertFalse(result.found)
                self.assertEqual(result.path, [])
                self.assertIsNone(result.steps)
                self.assertEqual(result.visited, [maze.start])

    def test_start_next_to_goal(self):
        maze = zm.parse_maze("####\n#AB#\n####")
        for key in zm.ALGORITHMS:
            with self.subTest(key=key):
                self.assertEqual(zm.solve(maze, key, max_runs=1).steps, 1)

    def test_map_without_wall_border(self):
        maze = zm.parse_maze("A  \n # \n  B")
        for key in zm.ALGORITHMS:
            with self.subTest(key=key):
                result = zm.solve(maze, key, max_runs=1)
                check_path(self, maze, result)
                self.assertEqual(result.steps, 4)

    def test_time_measurement(self):
        maze = zm.parse_maze(LOOP)
        one = zm.solve(maze, "bfs", max_runs=1)
        many = zm.solve(maze, "bfs", max_runs=5, budget_s=10.0)
        self.assertEqual(one.runs, 1)
        self.assertEqual(many.runs, 5)
        self.assertGreater(one.time_ms, 0.0)
        self.assertGreater(many.time_ms, 0.0)
        self.assertEqual(one.path, many.path)

    def test_compare_and_report(self):
        maps = [zm.parse_maze(SIMPLE, "simple.txt"), zm.parse_maze(LOOP, "loop.txt")]
        all_results = [zm.compare(maze, max_runs=1) for maze in maps]
        self.assertEqual(list(all_results[0]), list(zm.ALGORITHMS))
        summary = zm.totals(all_results)
        self.assertEqual(summary["bfs"][0], 2)
        self.assertEqual(summary["bfs"][1], 12)
        self.assertEqual(summary["dfs"][0], 1)
        report = zm.format_report(maps, [("bad.txt", "nav sākuma (A vai S)")], all_results)
        for word in ("simple.txt", "loop.txt", "BFS", "DFS", "A*", "Greedy", "bad.txt"):
            self.assertIn(word, report)


class CourseMapTest(unittest.TestCase):
    def test_bfs_and_astar_agree_on_each_map(self):
        maps, _ = zm.find_maps()
        self.assertTrue(maps)
        for maze in maps:
            with self.subTest(map=maze.name):
                results = zm.compare(maze, max_runs=1)
                if not results["bfs"].found:
                    # A map of a course mate can have no path from A to B.
                    for key in zm.ALGORITHMS:
                        self.assertFalse(results[key].found)
                    continue
                check_path(self, maze, results["bfs"])
                check_path(self, maze, results["astar"])
                self.assertEqual(results["bfs"].steps, results["astar"].steps)
                for key in ("dfs", "greedy"):
                    check_path(self, maze, results[key])
                    self.assertGreaterEqual(results[key].steps, results["bfs"].steps)

    def test_own_map_uses_the_common_format(self):
        lines = OWN_MAP.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 41)
        self.assertEqual({len(line) for line in lines}, {61})
        text = "".join(lines)
        self.assertEqual(set(text), set("# AB"))
        self.assertEqual(text.count("A"), 1)
        self.assertEqual(text.count("B"), 1)

    def test_own_map_has_loops_and_far_points(self):
        maze = zm.load_maze(OWN_MAP)
        self.assertEqual((maze.rows, maze.cols), (41, 61))
        self.assertEqual(maze.notes, [])
        results = zm.compare(maze, max_runs=1)
        self.assertGreaterEqual(results["bfs"].steps, 98)
        # In a map with no loops all algorithms find the same path.
        self.assertGreater(results["dfs"].steps, results["bfs"].steps)
        self.assertGreater(results["greedy"].steps, results["astar"].steps)


class WindowCodeTest(unittest.TestCase):
    def test_import_opens_no_window(self):
        if zm.tk is not None:
            self.assertIsNone(getattr(zm.tk, "_default_root", None))

    def test_blend(self):
        self.assertEqual(zm.blend("#ffffff", "#000000", 1.0), "#ffffff")
        self.assertEqual(zm.blend("#ffffff", "#000000", 0.0), "#000000")
        self.assertEqual(zm.blend("#ff0000", "#000000", 0.5), "#800000")

    def test_themes_have_the_same_tokens(self):
        self.assertEqual(set(zm.THEMES["dark"]), set(zm.THEMES["light"]))
        for tokens in zm.THEMES.values():
            palette = zm.stage_palette(tokens)
            self.assertEqual(len(palette), 6)
            self.assertEqual(len(set(palette)), 6)

    def test_speed_makes_animation_shorter(self):
        times = [zm.animation_seconds(speed)
                 for speed in range(zm.SPEED_MIN, zm.SPEED_MAX + 1)]
        self.assertEqual(times, sorted(times, reverse=True))


if __name__ == "__main__":
    unittest.main()
