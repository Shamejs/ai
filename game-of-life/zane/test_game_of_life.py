"""Tests for the Game of Life rules, patterns, challenges, game modes and server.

Run with:  python -m unittest test_game_of_life.py
(No window opens: these test game_core.py and game_server.py directly.)
"""
import time
import unittest

import game_server as game  # Also re-exports everything from game_core.


def block_at(x, y):
    return [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1]]


def make_room(mode="1v1", generations=1, bots=False, **options):
    room = game.GameRoom(mode, generations, "123456", bot_enabled=bots, **options)
    tokens = []
    for index in range(1 if bots else room.player_count):
        joined = room.join(f"P{index}", "123456", game.PLAYER_COLORS[index])
        tokens.append(joined["token"])
    return room, tokens


class LifeRulesTest(unittest.TestCase):
    def test_lonely_cells_die(self):
        self.assertEqual(game.life_step({(0, 0), (1, 0)}), set())

    def test_block_is_still_life(self):
        block = set(game.PATTERNS["Block"])
        self.assertEqual(game.life_step(block), block)

    def test_blinker_oscillates_with_period_two(self):
        blinker = set(game.PATTERNS["Blinker"])
        self.assertNotEqual(game.life_step(blinker), blinker)
        self.assertEqual(game.simulate(blinker, 2), blinker)

    def test_glider_and_spaceship_move(self):
        self.assertTrue(game.is_spaceship(game.PATTERNS["Glider"]))
        self.assertTrue(game.is_spaceship(game.PATTERNS["Lightweight spaceship"]))
        self.assertFalse(game.is_spaceship(game.PATTERNS["Blinker"]))

    def test_pulsar_has_period_three(self):
        pulsar = set(game.PATTERNS["Pulsar"])
        self.assertTrue(game.is_oscillator(pulsar))
        self.assertEqual(game.simulate(pulsar, 3), pulsar)

    def test_gosper_gun_produces_gliders(self):
        gun = set(game.PATTERNS["Gosper glider gun"])
        self.assertEqual(len(gun), 36)
        # The gun has period 30 and adds one 5-cell glider each period.
        self.assertGreater(len(game.simulate(gun, 120)), len(gun) + 10)

    def test_rotation_keeps_shape_size(self):
        glider = game.PATTERNS["Glider"]
        for turns in range(4):
            rotated = game.rotate_pattern(glider, turns)
            self.assertEqual(len(rotated), len(glider))
            self.assertTrue(game.is_spaceship(rotated))
        self.assertEqual(
            game.normalize_pattern(game.rotate_pattern(glider, 4)),
            game.normalize_pattern(glider),
        )

    def test_highlife_differs_from_conway(self):
        birth, survive = game.LIFE_RULES["HighLife (B36/S23)"]
        # A cell with exactly 6 neighbours is born only in HighLife.
        cells = {(0, 0), (1, 0), (2, 0), (0, 2), (1, 2), (2, 2)}
        self.assertIn((1, 1), game.life_step(cells, birth, survive))
        self.assertNotIn((1, 1), game.life_step(cells))

    def test_allowed_limits_growth(self):
        blinker = {(0, 0), (1, 0), (2, 0)}
        result = game.life_step(blinker, allowed=lambda point: point[1] >= 0)
        self.assertEqual(result, {(1, 0), (1, 1)})


class ChallengeTest(unittest.TestCase):
    solutions = {
        "Still life": game.PATTERNS["Block"],
        "Survivor": game.PATTERNS["Block"],
        "Oscillator": game.PATTERNS["Blinker"],
        "Spaceship": game.PATTERNS["Glider"],
        "Explosion": game.PATTERNS["R-pentomino"],
    }

    def test_every_challenge_is_solvable(self):
        for name, _description, limit, check in game.CHALLENGES:
            with self.subTest(challenge=name):
                solution = set(self.solutions[name])
                self.assertLessEqual(len(solution), limit)
                passed, explanation = check(solution)
                self.assertTrue(passed, explanation)

    def test_wrong_answers_fail(self):
        checks = {name: check for name, _d, _l, check in game.CHALLENGES}
        self.assertFalse(checks["Spaceship"](set(game.PATTERNS["Block"]))[0])
        self.assertFalse(checks["Oscillator"](set(game.PATTERNS["Block"]))[0])
        self.assertFalse(checks["Survivor"]({(0, 0)})[0])


class GameRoomTest(unittest.TestCase):
    def test_attack_destroys_enemy_cells(self):
        room, (host, guest) = make_room()
        room.submit_stroke(host, [[2, 2], [3, 2], [2, 3], [3, 3]], 0)
        room.submit_stroke(guest, [[40, 2], [41, 2], [40, 3], [41, 3]], 0)
        room.start(host)
        room.submit_stroke(host, [[40, 2], [41, 2]], 1)
        room.submit_stroke(guest, [], 1)
        state = room.state()
        # Half of the guest's block was destroyed, so the rest died out.
        self.assertEqual(state["player_cells"]["1"], 0)
        self.assertEqual(state["stats"]["attack_hits"]["0"], 2)
        self.assertEqual(state["phase"], "finished")
        self.assertEqual(state["winner"], 0)
        self.assertIn("eliminated", state["event"]["text"])

    def test_cannot_attack_teammate(self):
        room, tokens = make_room("2v2")
        for index, token in enumerate(tokens):
            x = 5 if index % 2 == 0 else 40
            y = 5 if index < 2 else 40
            room.submit_stroke(token, [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1]], 0)
        room.start(tokens[0])
        with self.assertRaises(ValueError):
            room.submit_stroke(tokens[0], [[5, 40]], 1)  # Player 2 is a teammate.

    def test_frames_record_every_generation(self):
        room, (host, guest) = make_room(generations=5)
        room.submit_stroke(host, [[2, 2], [3, 2], [2, 3], [3, 3]], 0)
        room.submit_stroke(guest, [[40, 2], [41, 2], [40, 3], [41, 3]], 0)
        room.start(host)
        room.submit_stroke(host, [], 1)
        room.submit_stroke(guest, [], 1)
        state = room.state()
        self.assertEqual(len(state["frames"]), 6)  # placement + 5 generations
        # Frames are only resent when the client hasn't seen them yet.
        self.assertIsNone(room.state(state["frames_id"])["frames"])

    def test_setup_timer_starts_the_game(self):
        room, (host, guest) = make_room()
        room.submit_stroke(host, [[2, 2], [3, 2], [2, 3], [3, 3]], 0)
        room.setup_deadline = time.monotonic() - 1
        self.assertEqual(room.state()["phase"], "action")

    def test_rematch_resets_the_board(self):
        room, (host, guest) = make_room()
        room.submit_stroke(host, [[2, 2], [3, 2], [2, 3], [3, 3]], 0)
        room.start(host)
        room.submit_stroke(host, [], 1)
        room.submit_stroke(guest, [], 1)
        self.assertEqual(room.phase, "finished")
        with self.assertRaises(ValueError):
            room.rematch(guest)  # Only the host may start a rematch.
        room.rematch(host)
        state = room.state()
        self.assertEqual(state["phase"], "setup")
        self.assertEqual(state["cells"], [])
        self.assertEqual(state["match_number"], 2)
        self.assertTrue(all(player["alive"] for player in state["players"]))

    def test_bots_play_full_rounds(self):
        for mode in ("1v1", "2v2"):
            with self.subTest(mode=mode):
                room, (host,) = make_room(mode, generations=10, bots=True)
                room.submit_stroke(host, [[x, 5] for x in range(5, 15)], 0)
                room.start(host)
                for _ in range(10):
                    if room.phase != "action" or not room.players[0]["alive"]:
                        break
                    room.submit_stroke(host, [], room.round_number)
                self.assertIn(room.phase, ("action", "finished"))

    def test_quick_chat_and_spectator_reactions(self):
        room, (host, guest) = make_room()
        room.react(guest, "gg")
        reactions = room.state()["reactions"]
        self.assertEqual(reactions[0]["emoji"], "GG")
        self.assertEqual(reactions[0]["kind"], "chat")
        with self.assertRaises(ValueError):
            room.react(guest, "not-a-reaction")

    def test_generations_setting_is_validated(self):
        with self.assertRaises(ValueError):
            game.GameRoom("1v1", game.MAX_GENERATIONS_PER_ROUND + 1, "1")


class AchievementTest(unittest.TestCase):
    def test_match_achievements(self):
        state = {
            "game_type": "koth",
            "draft": True,
            "bot_difficulty": "Hard",
            "players": [{"team": 0}, {"team": 1}],
            "scores": {"0": 5, "1": 40},
            "stats": {"attack_hits": {"0": 60}},
        }
        earned = set(game.match_achievements(state, 0, True))
        self.assertTrue(
            {"first_game", "first_win", "koth_win", "card_shark",
             "robot_slayer", "underdog", "demolition"} <= earned
        )
        self.assertTrue(earned <= set(game.ACHIEVEMENTS))
        self.assertEqual(
            set(game.match_achievements(state, 0, False)), {"first_game", "demolition"}
        )

    def test_every_game_type_has_a_win_achievement(self):
        for game_type in game.GAME_TYPES:
            if game_type != "classic":
                self.assertIn(f"{game_type}_win", game.ACHIEVEMENTS)


class HowToPlayTest(unittest.TestCase):
    def test_pages_fit_the_demo_board(self):
        pages = game.build_how_to_play_pages()
        self.assertGreaterEqual(len(pages), 8)
        kinds = {kind for kind, _text in game.HOW_TO_LEGEND}
        for title, _text, frames in pages:
            for frame in frames or ():
                for x, y, kind in frame:
                    with self.subTest(page=title):
                        self.assertTrue(0 <= x < game.HOW_TO_COLUMNS)
                        self.assertTrue(0 <= y < game.HOW_TO_ROWS)
                        self.assertIn(kind, kinds)

    def test_attack_demo_targets_enemy_cells(self):
        pages = game.build_how_to_play_pages()
        attack_frames = next(f for t, _x, f in pages if "Attack" in t)
        enemy = {(x, y) for x, y, kind in attack_frames[0] if kind == "enemy"}
        marked = {
            (x, y) for frame in attack_frames for x, y, kind in frame
            if kind == "attack_x"
        }
        self.assertTrue(marked)
        self.assertTrue(marked <= enemy)
        self.assertTrue(all(x >= game.HOW_TO_COLUMNS // 2 for x, _y in marked))


class GameModeTest(unittest.TestCase):
    def test_king_of_the_hill_scores_points(self):
        room, (host, guest) = make_room(game_type="koth")
        self.assertEqual(room._territory(32, 20), game.NEUTRAL_AREA)
        room.submit_stroke(host, block_at(2, 2), 0)
        room.submit_stroke(guest, block_at(50, 2), 0)
        room.start(host)
        with self.assertRaises(ValueError):
            room.submit_stroke(host, [[30, 20]], 1)  # Can't draw on the hill.
        # A vertical line touching the hill edge grows into it.
        room.submit_stroke(host, [[25, 19], [25, 20], [25, 21]], 1)
        room.submit_stroke(guest, [], 1)
        self.assertIn((26, 20), room.cells)  # Born inside the hill.
        self.assertEqual(room.cells[(26, 20)], game.PLAYER_COLORS[0])
        self.assertEqual(room.koth_scores[0], 1)

    def test_shrinking_board(self):
        room, (host, guest) = make_room(game_type="royale")
        room.submit_stroke(host, block_at(0, 0) + block_at(10, 10), 0)
        room.submit_stroke(guest, block_at(50, 10), 0)
        room.start(host)
        for _ in range(game.ROYALE_SHRINK_EVERY):
            room.submit_stroke(host, [], room.round_number)
            room.submit_stroke(guest, [], room.round_number)
        self.assertEqual(room.dead_margin, game.ROYALE_SHRINK_STEP)
        self.assertNotIn((0, 0), room.cells)  # The corner block died.
        self.assertIn((10, 10), room.cells)
        with self.assertRaises(ValueError):
            room.submit_stroke(host, [[0, 5]], room.round_number)

    def test_card_draft(self):
        room, (host, guest) = make_room(draft=True)
        room.submit_stroke(host, block_at(2, 2), 0)
        room.submit_stroke(guest, block_at(50, 2), 0)
        room.start(host)
        hand = room.draft_hands[0]
        self.assertEqual(len(hand), game.DRAFT_HAND_SIZE)
        with self.assertRaises(ValueError):
            room.submit_stroke(host, [[10, 10]], 1)  # Free drawing is off.
        missing = next(card for card in game.DRAFT_CARDS if card not in hand)
        with self.assertRaises(ValueError):
            room.submit_stroke(
                host, [], 1, {"name": missing, "anchor": [10, 10], "rotation": 0}
            )
        room.draft_hands[0] = ["Blinker", "Bomb", "Glider"]
        room.submit_stroke(host, [], 1, {"name": "Bomb", "anchor": [50, 2], "rotation": 0})
        room.submit_stroke(guest, [], 1)
        self.assertEqual(room.state()["player_cells"]["1"], 0)

    def test_pattern_cards_stay_home(self):
        room, (host, guest) = make_room(draft=True)
        room.submit_stroke(host, block_at(2, 2), 0)
        room.start(host)
        room.draft_hands[0] = ["Blinker", "Block", "Glider"]
        with self.assertRaises(ValueError):
            room.submit_stroke(
                host, [], 1, {"name": "Blinker", "anchor": [50, 20], "rotation": 0}
            )

    def test_coop_virus_spawns_and_can_be_cleared(self):
        room, (host,) = make_room(game_type="coop", bots=True)
        self.assertEqual(room.players[1]["team"], room.players[0]["team"])
        room.submit_stroke(host, block_at(14, 18), 0)
        room.start(host)
        room.submit_stroke(host, [], 1)  # Round 2 begins and the virus spawns.
        virus = [p for p, c in room.cells.items()
                 if c == game.VIRUS_COLOR and room._territory(*p) == 0]
        self.assertTrue(virus)
        room.submit_stroke(host, [list(p) for p in virus[:3]], room.round_number)
        self.assertGreaterEqual(room.stats["attack_hits"].get(0, 0), 1)

    def test_coop_win_after_enough_rounds(self):
        room, (host,) = make_room(game_type="coop", bots=True)
        room.submit_stroke(host, block_at(14, 18), 0)
        room.start(host)
        room.round_number = game.COOP_SURVIVE_ROUNDS
        room._check_coop_end()
        self.assertEqual(room.phase, "finished")
        self.assertEqual(room.winner, 0)

    def test_open_borders_let_patterns_cross(self):
        room, (host, guest) = make_room(game_type="open", generations=8)
        room.submit_stroke(host, [[x + 28, y + 18] for x, y in game.PATTERNS["Glider"]], 0)
        room.submit_stroke(guest, block_at(55, 30), 0)
        room.start(host)
        for _ in range(2):
            room.submit_stroke(host, [], room.round_number)
            room.submit_stroke(guest, [], room.round_number)
        host_color = game.PLAYER_COLORS[0]
        crossed = [p for p, c in room.cells.items() if c == host_color and p[0] >= 32]
        self.assertTrue(crossed)
        self.assertGreater(room.state()["player_cells"]["0"], 0)

    def test_capture_the_flag(self):
        room, (host, guest) = make_room(game_type="flag")
        flag = room.flags[1]
        self.assertEqual(flag["hp"], game.FLAG_HIT_POINTS)
        room.submit_stroke(host, block_at(2, 2), 0)
        room.start(host)
        target = [list(sorted(flag["cells"])[0])]
        with self.assertRaises(ValueError):
            room.submit_stroke(host, [list(sorted(room.flags[0]["cells"])[0])], 1)
        for hit in range(game.FLAG_HIT_POINTS):
            self.assertTrue(room.players[1]["alive"])
            room.submit_stroke(host, target, room.round_number)
            room.submit_stroke(guest, [], room.round_number)
        self.assertEqual(room.phase, "finished")
        self.assertEqual(room.winner, 0)

    def test_flags_never_die_naturally(self):
        room, (host, guest) = make_room(game_type="flag", generations=10)
        room.start(host)
        room.submit_stroke(host, [], 1)
        room.submit_stroke(guest, [], 1)
        self.assertTrue(room.flags[0]["cells"] <= set(room.cells))
        self.assertEqual(room.phase, "action")

    def test_robots_play_every_mode_and_difficulty(self):
        for game_type in game.GAME_TYPES:
            for difficulty in game.BOT_DIFFICULTIES:
                for draft in (False, True):
                    with self.subTest(game_type=game_type, difficulty=difficulty, draft=draft):
                        room, (host,) = make_room(
                            "2v2", generations=5, bots=True, game_type=game_type,
                            bot_difficulty=difficulty, draft=draft,
                        )
                        room.submit_stroke(host, block_at(5, 5) + block_at(10, 10), 0)
                        room.start(host)
                        for _ in range(8):
                            if room.phase != "action" or not room.players[0]["alive"]:
                                break
                            room.submit_stroke(host, [], room.round_number)
                        state = room.state()
                        self.assertIn(state["phase"], ("action", "finished"))

    def test_replay_contains_the_match(self):
        room, (host, guest) = make_room(generations=3)
        room.submit_stroke(host, block_at(2, 2), 0)
        room.submit_stroke(guest, block_at(50, 2), 0)
        room.start(host)
        room.submit_stroke(host, [], 1)
        room.submit_stroke(guest, [], 1)
        replay = room.replay(host)
        self.assertEqual(len(replay["frames"]), 1 + 4)  # start + placement + 3
        self.assertEqual(len(replay["players"]), 2)


if __name__ == "__main__":
    unittest.main()
