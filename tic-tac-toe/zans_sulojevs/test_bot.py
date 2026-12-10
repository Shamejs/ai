"""Tests for the bot in this folder.

Run the tests from this folder:
    python -m unittest test_bot -v
"""

import contextlib
import copy
import io
import os
import random
import subprocess
import sys
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bot  # noqa: E402

SIZE = 15
EMPTY = "_"
TIME_LIMIT = 1.0
# The tests use a stricter limit than the tournament.
SAFE_LIMIT = 0.9
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def empty_board():
    return [[EMPTY] * SIZE for _ in range(SIZE)]


def board_from(stones):
    """Build a board from a list of (row, column, mark)."""
    board = empty_board()
    for r, c, mark in stones:
        board[r][c] = mark
    return board


def other(player):
    return "O" if player == "X" else "X"


def wins_at(board, r, c, player):
    """Return True when a stone of the player on (r, c) makes five or more."""
    for dr, dc in DIRECTIONS:
        count = 1
        for sign in (1, -1):
            rr, cc = r + dr * sign, c + dc * sign
            while 0 <= rr < SIZE and 0 <= cc < SIZE and board[rr][cc] == player:
                count += 1
                rr += dr * sign
                cc += dc * sign
        if count >= 5:
            return True
    return False


def winning_cells(board, player):
    """Return all empty cells where the player wins at once."""
    return [
        (r, c)
        for r in range(SIZE)
        for c in range(SIZE)
        if board[r][c] == EMPTY and wins_at(board, r, c, player)
    ]


def has_winner(board):
    for r in range(SIZE):
        for c in range(SIZE):
            if board[r][c] != EMPTY and wins_at(board, r, c, board[r][c]):
                return True
    return False


def can_make_open_four(board, player):
    """Return True when one move gives the player two or more winning cells."""
    for r in range(SIZE):
        for c in range(SIZE):
            if board[r][c] != EMPTY:
                continue
            board[r][c] = player
            count = len(winning_cells(board, player))
            board[r][c] = EMPTY
            if count >= 2:
                return True
    return False


def full_board():
    """Return a full board where no player has five in a row."""
    return [
        ["X" if ((r // 2) + c) % 2 == 0 else "O" for c in range(SIZE)]
        for r in range(SIZE)
    ]


def random_board(rng, stones):
    """Return a random board with no winner."""
    while True:
        board = empty_board()
        cells = [(r, c) for r in range(SIZE) for c in range(SIZE)]
        rng.shuffle(cells)
        for index, (r, c) in enumerate(cells[:stones]):
            board[r][c] = "X" if index % 2 == 0 else "O"
        if not has_winner(board):
            return board


def timed(function, *args):
    started = time.perf_counter()
    result = function(*args)
    return result, time.perf_counter() - started


class MoveLegalityTests(unittest.TestCase):
    def assert_legal(self, board, move):
        self.assertIsInstance(move, tuple)
        self.assertEqual(len(move), 2)
        r, c = move
        self.assertIsInstance(r, int)
        self.assertIsInstance(c, int)
        self.assertTrue(0 <= r < SIZE and 0 <= c < SIZE, move)
        self.assertEqual(board[r][c], EMPTY, move)

    def test_first_move_on_empty_board(self):
        for player in ("X", "O"):
            board = empty_board()
            self.assert_legal(board, bot.get_move(board, player))

    def test_legal_move_on_random_positions(self):
        rng = random.Random(2026)
        worst = 0.0
        for index in range(40):
            stones = rng.choice((1, 2, 3, 5, 8, 12, 20, 30, 45, 60, 80))
            board = random_board(rng, stones)
            player = "X" if index % 2 == 0 else "O"
            before = copy.deepcopy(board)
            move, elapsed = timed(bot.get_move, board, player)
            worst = max(worst, elapsed)
            self.assert_legal(board, move)
            self.assertEqual(board, before, "the bot changed the input board")
            self.assertLess(elapsed, SAFE_LIMIT)
        self.assertLess(worst, TIME_LIMIT)

    def test_legal_move_on_almost_full_board(self):
        board = full_board()
        self.assertFalse(has_winner(board))
        for r, c in ((0, 0), (7, 9), (14, 3)):
            board[r][c] = EMPTY
        for player in ("X", "O"):
            self.assert_legal(board, bot.get_move(board, player))

    def test_last_free_cell(self):
        board = full_board()
        board[9][4] = EMPTY
        self.assertEqual(bot.get_move(board, "O"), (9, 4))


class TacticsTests(unittest.TestCase):
    def test_takes_win_in_each_direction(self):
        for dr, dc in DIRECTIONS:
            for player in ("X", "O"):
                stones = [(5 + dr * k, 7 + dc * k, player) for k in range(4)]
                stones.append((5 - dr, 7 - dc, other(player)))
                stones.append((12, 1, other(player)))
                stones.append((13, 3, other(player)))
                board = board_from(stones)
                move = bot.get_move(board, player)
                self.assertEqual(move, (5 + dr * 4, 7 + dc * 4))

    def test_takes_win_in_a_gap(self):
        board = board_from([
            (7, 3, "X"), (7, 4, "X"), (7, 6, "X"), (7, 7, "X"),
            (8, 3, "O"), (8, 4, "O"), (8, 6, "O"), (9, 9, "O"),
        ])
        self.assertEqual(bot.get_move(board, "X"), (7, 5))

    def test_blocks_four_in_each_direction(self):
        for dr, dc in DIRECTIONS:
            for player in ("X", "O"):
                enemy = other(player)
                stones = [(5 + dr * k, 7 + dc * k, enemy) for k in range(4)]
                stones.append((5 - dr, 7 - dc, player))
                stones.append((12, 1, player))
                stones.append((13, 3, player))
                board = board_from(stones)
                move = bot.get_move(board, player)
                self.assertEqual(move, (5 + dr * 4, 7 + dc * 4))

    def test_blocks_four_with_a_gap(self):
        board = board_from([
            (4, 4, "O"), (5, 5, "O"), (7, 7, "O"), (8, 8, "O"),
            (4, 5, "X"), (5, 6, "X"), (9, 3, "X"),
        ])
        self.assertEqual(bot.get_move(board, "X"), (6, 6))

    def test_win_is_better_than_block(self):
        board = board_from([
            (3, 3, "X"), (3, 4, "X"), (3, 5, "X"), (3, 6, "X"),
            (10, 3, "O"), (10, 4, "O"), (10, 5, "O"), (10, 6, "O"),
        ])
        move = bot.get_move(board, "X")
        self.assertIn(move, [(3, 2), (3, 7)])

    def test_stops_open_three(self):
        # The opponent has an open three. The bot has no four of its own.
        for dr, dc in DIRECTIONS:
            stones = [(6 + dr * k, 7 + dc * k, "X") for k in range(3)]
            stones += [(2, 2, "O"), (12, 12, "O")]
            board = board_from(stones)
            self.assertTrue(can_make_open_four(board, "X"))
            r, c = bot.get_move(board, "O")
            board[r][c] = "O"
            self.assertFalse(
                can_make_open_four(board, "X"),
                f"move {(r, c)} does not stop the open three",
            )

    def test_stops_broken_three(self):
        board = board_from([
            (7, 5, "O"), (7, 6, "O"), (7, 8, "O"),
            (3, 3, "X"), (11, 11, "X"),
        ])
        self.assertTrue(can_make_open_four(board, "O"))
        r, c = bot.get_move(board, "X")
        board[r][c] = "X"
        self.assertFalse(can_make_open_four(board, "O"))

    def test_makes_open_four_from_open_three(self):
        board = board_from([
            (7, 6, "X"), (7, 7, "X"), (7, 8, "X"),
            (2, 2, "O"), (12, 12, "O"), (2, 12, "O"),
        ])
        r, c = bot.get_move(board, "X")
        board[r][c] = "X"
        self.assertGreaterEqual(len(winning_cells(board, "X")), 2)

    def test_makes_four_to_win_with_a_fork(self):
        # A four on row 7 and an open three on column 8 share the cell (7, 8).
        board = board_from([
            (7, 5, "X"), (7, 6, "X"), (7, 7, "X"), (7, 4, "O"),
            (5, 8, "X"), (6, 8, "X"),
            (12, 2, "O"), (12, 4, "O"), (13, 13, "O"),
        ])
        r, c = bot.get_move(board, "X")
        board[r][c] = "X"
        self.assertEqual(len(winning_cells(board, "X")), 1, (r, c))
        reply = winning_cells(board, "X")[0]
        board[reply[0]][reply[1]] = "O"
        r, c = bot.get_move(board, "X")
        board[r][c] = "X"
        self.assertGreaterEqual(len(winning_cells(board, "X")), 2)

    def test_answers_four_before_own_three(self):
        board = board_from([
            (7, 6, "X"), (7, 7, "X"), (7, 8, "X"),
            (10, 3, "O"), (10, 4, "O"), (10, 5, "O"), (10, 6, "O"),
            (10, 2, "X"),
        ])
        self.assertEqual(bot.get_move(board, "X"), (10, 7))


class ContractTests(unittest.TestCase):
    def test_bot_name(self):
        self.assertIsInstance(bot.BOT_NAME, str)
        self.assertTrue(bot.BOT_NAME)
        self.assertTrue(bot.BOT_NAME.isascii())

    def test_required_functions_exist(self):
        for name in ("get_move", "swap2_propose", "swap2_respond",
                     "swap2_final_choice"):
            self.assertTrue(callable(getattr(bot, name)))

    def test_import_prints_nothing(self):
        result = subprocess.run(
            [sys.executable, "-c", "import bot"],
            cwd=HERE, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertEqual(result.stderr, "")

    def test_calls_print_nothing(self):
        board = board_from([(7, 7, "X"), (7, 8, "O"), (9, 6, "X")])
        stream = io.StringIO()
        with contextlib.redirect_stdout(stream):
            bot.get_move(board, "O")
            bot.swap2_propose(empty_board())
            bot.swap2_respond(board)
            bot.swap2_final_choice(board)
        self.assertEqual(stream.getvalue(), "")

    def test_input_board_stays_the_same(self):
        board = board_from([
            (7, 7, "X"), (7, 8, "O"), (9, 6, "X"), (8, 8, "O"), (6, 6, "X"),
        ])
        before = copy.deepcopy(board)
        bot.get_move(board, "O")
        self.assertEqual(board, before)
        bot.get_move(board, "X")
        self.assertEqual(board, before)
        bot.swap2_respond(board)
        self.assertEqual(board, before)
        bot.swap2_final_choice(board)
        self.assertEqual(board, before)
        blank = empty_board()
        bot.swap2_propose(blank)
        self.assertEqual(blank, empty_board())


class Swap2Tests(unittest.TestCase):
    def check_stones(self, board, stones, marks):
        self.assertIsInstance(stones, (list, tuple))
        self.assertEqual(len(stones), len(marks))
        seen = set()
        for item in stones:
            self.assertIsInstance(item, (list, tuple))
            self.assertEqual(len(item), 3)
            r, c, mark = item
            self.assertIsInstance(r, int)
            self.assertIsInstance(c, int)
            self.assertTrue(0 <= r < SIZE and 0 <= c < SIZE)
            self.assertEqual(board[r][c], EMPTY)
            self.assertNotIn((r, c), seen)
            seen.add((r, c))
        self.assertEqual(sorted(item[2] for item in stones), sorted(marks))

    def check_response(self, board, response):
        self.assertIsInstance(response, dict)
        self.assertIn(response.get("action"), ("TAKE_X", "TAKE_O", "PLACE_TWO"))
        if response["action"] == "PLACE_TWO":
            self.check_stones(board, response.get("moves"), ["X", "O"])

    def test_propose_format(self):
        for _ in range(30):
            board = empty_board()
            stones, elapsed = timed(bot.swap2_propose, board)
            self.check_stones(board, stones, ["X", "X", "O"])
            self.assertLess(elapsed, SAFE_LIMIT)

    def test_respond_format_on_own_openings(self):
        for _ in range(4):
            board = empty_board()
            for r, c, mark in bot.swap2_propose(board):
                board[r][c] = mark
            response, elapsed = timed(bot.swap2_respond, board)
            self.check_response(board, response)
            self.assertLess(elapsed, SAFE_LIMIT)

    def test_respond_format_on_random_openings(self):
        rng = random.Random(11)
        for _ in range(8):
            cells = rng.sample(
                [(r, c) for r in range(SIZE) for c in range(SIZE)], 3)
            board = board_from([
                (cells[0][0], cells[0][1], "X"),
                (cells[1][0], cells[1][1], "X"),
                (cells[2][0], cells[2][1], "O"),
            ])
            response, elapsed = timed(bot.swap2_respond, board)
            self.check_response(board, response)
            self.assertLess(elapsed, SAFE_LIMIT)

    def test_final_choice_format(self):
        rng = random.Random(12)
        for _ in range(8):
            cells = rng.sample(
                [(r, c) for r in range(3, 12) for c in range(3, 12)], 5)
            marks = ["X", "X", "O", "X", "O"]
            board = board_from([
                (r, c, mark) for (r, c), mark in zip(cells, marks)
            ])
            choice, elapsed = timed(bot.swap2_final_choice, board)
            self.assertIn(choice, ("X", "O"))
            self.assertLess(elapsed, SAFE_LIMIT)

    def test_respond_takes_x_with_a_strong_x_shape(self):
        # Two X stones side by side in the center are strong for X.
        board = board_from([(7, 7, "X"), (7, 8, "X"), (2, 2, "O")])
        self.assertEqual(bot.swap2_respond(board), {"action": "TAKE_X"})

    def test_respond_takes_o_with_weak_x_stones(self):
        # The X stones are in two corners and the O stone is in the center.
        board = board_from([(0, 0, "X"), (14, 14, "X"), (7, 7, "O")])
        self.assertEqual(bot.swap2_respond(board), {"action": "TAKE_O"})


class TimeTests(unittest.TestCase):
    def test_time_of_each_call_in_a_full_game(self):
        """Play one game of the bot against itself and time each call."""
        board = empty_board()
        worst = 0.0
        stones, elapsed = timed(bot.swap2_propose, board)
        worst = max(worst, elapsed)
        for r, c, mark in stones:
            board[r][c] = mark
        _, elapsed = timed(bot.swap2_respond, board)
        worst = max(worst, elapsed)
        _, elapsed = timed(bot.swap2_final_choice, board)
        worst = max(worst, elapsed)
        player = "O"
        for _ in range(30):
            (r, c), elapsed = timed(bot.get_move, board, player)
            worst = max(worst, elapsed)
            self.assertEqual(board[r][c], EMPTY)
            board[r][c] = player
            if wins_at(board, r, c, player):
                break
            player = other(player)
        self.assertLess(worst, SAFE_LIMIT, f"slowest call: {worst:.3f} s")

    def test_time_with_many_threats(self):
        # Both players have many threes. This position is hard for the search.
        board = board_from([
            (6, 6, "X"), (6, 7, "X"), (6, 8, "X"), (8, 6, "X"), (9, 7, "X"),
            (10, 8, "X"), (4, 9, "X"), (5, 10, "X"),
            (7, 6, "O"), (7, 7, "O"), (7, 8, "O"), (9, 5, "O"), (10, 6, "O"),
            (11, 7, "O"), (5, 4, "O"), (4, 5, "O"),
        ])
        for player in ("X", "O"):
            move, elapsed = timed(bot.get_move, board, player)
            self.assertEqual(board[move[0]][move[1]], EMPTY)
            self.assertLess(elapsed, SAFE_LIMIT)


if __name__ == "__main__":
    unittest.main()
