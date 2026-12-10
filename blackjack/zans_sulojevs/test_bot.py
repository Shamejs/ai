"""Unit tests for the blackjack bot and for the headless simulator.

Run the tests from this folder with `python -m unittest -v test_bot`.
"""

import importlib.util
import random
import sys
import time
import types
import unittest
from pathlib import Path

# The tests load other files. Python must not write cache files for them.
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ACTIONS = {"HIT", "STAND", "DOUBLE", "SPLIT"}
RANKS = "23456789TJQKA"
SUITS = "HDCS"
UPCARDS = ["2", "3", "4", "5", "6", "7", "8", "9", "T", "A"]


def _load(file_name, module_name):
    """Load a file of this folder as a module."""
    spec = importlib.util.spec_from_file_location(module_name, HERE / file_name)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


bot = _load("bot.py", "zans_bot_under_test")
simulate = _load("simulate.py", "zans_simulate_under_test")


def full_shoe():
    """Return the 208 cards of a shoe with four decks."""
    return [rank + suit for _ in range(4) for suit in SUITS for rank in RANKS]


def all_cards_of(ranks):
    """Return each card of the given ranks from a shoe with four decks."""
    return [rank + suit for _ in range(4) for suit in SUITS for rank in ranks]


def decide(hand, upcard, history=None, can_double=True, can_split=None):
    """Call the bot for a hand at a neutral count by default."""
    if history is None:
        history = []
    if can_split is None:
        can_split = (
            len(hand) == 2
            and simulate.hand_value([hand[0]]) == simulate.hand_value([hand[1]])
        )
    return bot.decide_action(list(hand), upcard, list(history), can_double, can_split)


class BotTestCase(unittest.TestCase):
    """A test case that starts each test with a clean bot memory."""

    def setUp(self):
        bot._STATE.update(decks=bot.DEFAULT_DECKS, bankroll=None, bet=None)


class InterfaceTests(BotTestCase):
    def test_bot_name_is_ascii_text(self):
        self.assertEqual(bot.BOT_NAME, "Zans")
        self.assertTrue(bot.BOT_NAME.isascii())

    def test_functions_exist(self):
        self.assertTrue(callable(bot.place_bet))
        self.assertTrue(callable(bot.decide_action))


class LegalActionTests(BotTestCase):
    def test_actions_are_legal_for_all_flag_combinations(self):
        rng = random.Random(7)
        shoe = full_shoe()
        for _ in range(300):
            rng.shuffle(shoe)
            seen = rng.randint(0, 150)
            size = rng.choice((2, 2, 2, 3, 4))
            hand = shoe[seen:seen + size]
            upcard = shoe[seen + size]
            history = shoe[:seen + size + 1]
            for can_double in (False, True):
                for can_split in (False, True):
                    action = bot.decide_action(
                        list(hand), upcard, list(history), can_double, can_split
                    )
                    self.assertIn(action, ACTIONS)
                    if not can_double:
                        self.assertNotEqual(action, "DOUBLE")
                    if not can_split:
                        self.assertNotEqual(action, "SPLIT")
                    if size != 2:
                        self.assertIn(action, {"HIT", "STAND"})

    def test_no_split_for_a_hand_that_is_not_a_pair(self):
        for upcard in UPCARDS:
            action = decide(["8H", "9S"], upcard + "C", can_split=True)
            self.assertNotEqual(action, "SPLIT")

    def test_every_pair_and_upcard_with_all_flags(self):
        for rank in RANKS:
            for upcard in UPCARDS:
                for can_double in (False, True):
                    for can_split in (False, True):
                        action = decide([rank + "H", rank + "S"], upcard + "D",
                                        can_double=can_double, can_split=can_split)
                        self.assertIn(action, ACTIONS)
                        if not can_double:
                            self.assertNotEqual(action, "DOUBLE")
                        if not can_split:
                            self.assertNotEqual(action, "SPLIT")


class BetTests(BotTestCase):
    def test_bet_is_an_integer_in_the_legal_range(self):
        rng = random.Random(11)
        shoe = full_shoe()
        for bankroll in (10, 11, 19, 20, 39, 40, 55, 100, 199, 200, 201, 500,
                         1000, 5000, 100000):
            for _ in range(12):
                rng.shuffle(shoe)
                seen = rng.randint(0, 156)
                bet = bot.place_bet(bankroll, shoe[:seen], (208 - seen) / 52)
                self.assertIs(type(bet), int)
                self.assertGreaterEqual(bet, 10)
                self.assertLessEqual(bet, min(200, bankroll))

    def test_new_shoe_gives_the_minimum_bet(self):
        self.assertEqual(bot.place_bet(1000, [], 4.0), 10)

    def test_shoe_with_many_tens_gives_a_larger_bet(self):
        history = all_cards_of("23456")
        bet = bot.place_bet(1000, history, (208 - len(history)) / 52)
        self.assertGreater(bet, 10)

    def test_shoe_with_few_tens_gives_the_minimum_bet(self):
        history = all_cards_of("TJQ") + all_cards_of("A")[:12]
        bet = bot.place_bet(1000, history, (208 - len(history)) / 52)
        self.assertEqual(bet, 10)

    def test_bet_leaves_chips_for_a_split_and_a_double(self):
        history = all_cards_of("23456")
        for bankroll in (40, 100, 400, 600, 1000):
            bet = bot.place_bet(bankroll, history, (208 - len(history)) / 52)
            self.assertLessEqual(bet * bot.BANKROLL_DIVISOR, max(bankroll, 40))


class BasicStrategyTests(BotTestCase):
    """Known decisions for a new shoe (neutral count)."""

    def test_stand_on_hard_17_or_more(self):
        hands = (["TH", "7S"], ["9H", "8S"], ["TH", "8S"], ["TH", "9S"],
                 ["5H", "6S", "6D"], ["4H", "5S", "9D"])
        for hand in hands:
            for upcard in UPCARDS:
                self.assertEqual(decide(hand, upcard + "C"), "STAND", (hand, upcard))

    def test_hit_hard_16_against_ten(self):
        self.assertEqual(decide(["TH", "6S"], "KD"), "HIT")
        self.assertEqual(decide(["9H", "7S"], "TD"), "HIT")

    def test_stand_on_hard_13_to_16_against_six(self):
        for hand in (["TH", "3S"], ["TH", "4S"], ["TH", "5S"], ["TH", "6S"]):
            self.assertEqual(decide(hand, "6D"), "STAND", hand)

    def test_hit_small_totals(self):
        for upcard in UPCARDS:
            self.assertEqual(decide(["2H", "3S"], upcard + "C"), "HIT")
            self.assertEqual(decide(["3H", "5S"], upcard + "C"), "HIT")

    def test_double_11_against_six(self):
        self.assertEqual(decide(["6H", "5S"], "6D"), "DOUBLE")
        self.assertEqual(decide(["7H", "4S"], "6D"), "DOUBLE")

    def test_hit_11_against_six_when_double_is_not_possible(self):
        self.assertEqual(decide(["6H", "5S"], "6D", can_double=False), "HIT")

    def test_split_eights(self):
        for upcard in ("2", "3", "4", "5", "6", "7", "8", "9"):
            self.assertEqual(decide(["8H", "8S"], upcard + "D"), "SPLIT", upcard)

    def test_split_aces(self):
        for upcard in ("2", "3", "4", "5", "6", "7", "8", "9", "T"):
            self.assertEqual(decide(["AH", "AS"], upcard + "D"), "SPLIT", upcard)

    def test_never_split_tens_at_neutral_count(self):
        for hand in (["TH", "TS"], ["KH", "QS"], ["JH", "TS"]):
            for upcard in UPCARDS:
                self.assertEqual(decide(hand, upcard + "D"), "STAND", (hand, upcard))

    def test_eights_against_six_without_split_stand(self):
        self.assertEqual(decide(["8H", "8S"], "6D", can_split=False), "STAND")

    def test_soft_18_hits_against_nine_and_stands_against_seven(self):
        self.assertEqual(decide(["AH", "7S"], "9D"), "HIT")
        self.assertEqual(decide(["AH", "7S"], "7D"), "STAND")

    def test_dealer_does_not_peek_so_11_against_ten_is_a_hit(self):
        # A dealer blackjack wins the doubled bet in this tournament.
        self.assertEqual(decide(["6H", "5S"], "KD"), "HIT")

    def test_stand_on_21(self):
        self.assertEqual(decide(["7H", "7S", "7D"], "TD"), "STAND")
        self.assertEqual(decide(["AH", "KS"], "AD"), "STAND")

    def test_engine_agrees_with_the_fallback_table_for_a_new_shoe(self):
        hands = []
        for low in range(2, 10):
            hands.append(["T", str(low)])
            for high in range(low + 1, 10):
                hands.append([str(low), str(high)])
        for rank in "23456789":
            hands.append(["A", rank])
        for rank in "23456789TA":
            hands.append([rank, rank])
        differences = 0
        cells = 0
        for ranks in hands:
            hand = [ranks[0] + "H", ranks[1] + "S"]
            pair = ranks[0] == ranks[1]
            for upcard in UPCARDS:
                cells += 1
                table = bot.basic_strategy_action(hand, upcard + "D", True, pair)
                if decide(hand, upcard + "D") != table:
                    differences += 1
        # A few hands differ, because the engine knows the exact cards.
        self.assertLessEqual(differences, cells // 50)


class CountTests(BotTestCase):
    def test_stand_on_16_against_ten_when_many_tens_remain(self):
        history = all_cards_of("2345") + ["TH", "6S", "KD"]
        self.assertEqual(decide(["TH", "6S"], "KD", history), "STAND")

    def test_hit_12_against_four_when_few_tens_remain(self):
        history = all_cards_of("TJQ") + ["KH", "2S", "4D"]
        self.assertEqual(decide(["KH", "2S"], "4D", history), "HIT")


def exact_dealer_results(counts, total, soft, cards):
    """Return the exact dealer results for a shoe without replacement.

    The keys are the totals 17 to 21, "blackjack" and "bust".
    """
    if total >= 17:
        if total > 21:
            return {"bust": 1.0}
        if total == 21 and cards == 2:
            return {"blackjack": 1.0}
        return {total: 1.0}
    results = {}
    cards_left = sum(counts)
    for card in range(10):
        count = counts[card]
        if count == 0:
            continue
        counts[card] -= 1
        new_total, new_soft = bot._add_card(total, soft, card)
        part = exact_dealer_results(counts, new_total, new_soft, cards + 1)
        counts[card] += 1
        for key, chance in part.items():
            results[key] = results.get(key, 0.0) + chance * count / cards_left
    return results


def exact_stand_value(counts, upcard, total):
    """Return the exact EV of a stand on `total`."""
    start_total, start_soft = bot._add_card(0, False, upcard)
    value = 0.0
    for key, chance in exact_dealer_results(list(counts), start_total, start_soft, 1).items():
        if key == "bust":
            value += chance
        elif key == "blackjack":
            value -= chance
        elif total > key:
            value += chance
        elif total < key:
            value -= chance
    return value


class EngineTests(BotTestCase):
    def test_stand_value_is_close_to_the_exact_value(self):
        rng = random.Random(21)
        shoe = [index for index in range(9) for _ in range(16)] + [9] * 64
        checked = 0
        while checked < 6:
            rng.shuffle(shoe)
            seen = rng.choice((0, 60, 120, 160))
            rest = shoe[seen:]
            hand, upcard = rest[:2], rest[2]
            total, _ = bot._hand_state(hand)
            if total >= 21:
                continue
            counts = [0] * 10
            for card in rest[3:]:
                counts[card] += 1
            values = bot._action_values(hand, upcard, counts, True, False)
            exact = exact_stand_value(counts, upcard, total)
            self.assertAlmostEqual(values["STAND"], exact, delta=0.01)
            checked += 1

    def test_dealer_results_sum_to_one(self):
        counts = bot._full_counts(4)
        cards_left = sum(counts)
        p = [count / cards_left for count in counts]
        tables = bot._dealer_tables(p)
        for upcard in range(10):
            final, blackjack = bot._dealer_final(upcard, p, tables)
            bust = 1.0 - sum(final) - blackjack
            self.assertTrue(0.0 < bust < 0.5)
            self.assertTrue(all(0.0 < chance < 1.0 for chance in final))
        # The dealer shows a ten and has an ace below it 1 time in 13.
        self.assertAlmostEqual(bot._dealer_final(9, p, tables)[1], 1 / 13)

    def test_edge_of_a_new_shoe_is_a_small_house_edge(self):
        edge = bot._round_edge(bot._full_counts(4))
        self.assertTrue(-0.012 < edge < -0.002)


class RobustnessTests(BotTestCase):
    def test_empty_history(self):
        self.assertIn(bot.decide_action(["8S", "9D"], "6C", [], True, False), ACTIONS)
        self.assertEqual(bot.place_bet(1000, [], 4.0), 10)

    def test_history_is_not_changed(self):
        history = ["8S", "9D", "6C", "2H"]
        copy = list(history)
        hand = ["8S", "9D"]
        bot.decide_action(hand, "6C", history, True, False)
        bot.place_bet(1000, history, 3.9)
        self.assertEqual(history, copy)
        self.assertEqual(hand, ["8S", "9D"])

    def test_history_with_more_cards_than_the_shoe(self):
        history = full_shoe() + full_shoe()
        self.assertEqual(bot.decide_action(["TH", "7S"], "6C", history, True, False),
                         "STAND")
        self.assertEqual(bot.decide_action(["6H", "5S"], "6C", history, True, False),
                         "DOUBLE")
        bet = bot.place_bet(1000, history, 0.0)
        self.assertTrue(10 <= bet <= 200)

    def test_history_with_too_many_cards_of_one_rank(self):
        history = ["5H"] * 40
        self.assertEqual(bot.decide_action(["TH", "7S"], "6C", history, True, False),
                         "STAND")
        self.assertEqual(bot.place_bet(1000, history, 3.2), 10)

    def test_history_with_bad_entries(self):
        for history in (["??", "", "ZZ"], [None, 5], None, "text", 42):
            action = bot.decide_action(["TH", "6S"], "TD", history, True, False)
            self.assertIn(action, {"HIT", "STAND"})
            bet = bot.place_bet(1000, history, 4.0)
            self.assertIs(type(bet), int)
            self.assertTrue(10 <= bet <= 200)

    def test_bad_hand_or_upcard_gives_a_legal_action(self):
        cases = (([], "6C"), (["??", "8S"], "6C"), (["8S", "9D"], ""),
                 (None, "6C"), (["8S", "9D"], None))
        for hand, upcard in cases:
            for can_double in (False, True):
                for can_split in (False, True):
                    action = bot.decide_action(hand, upcard, [], can_double, can_split)
                    self.assertIn(action, ACTIONS)
                    if not can_double:
                        self.assertNotEqual(action, "DOUBLE")
                    if not can_split:
                        self.assertNotEqual(action, "SPLIT")

    def test_other_card_spellings(self):
        self.assertEqual(bot.decide_action(["10H", "7s"], "6c", [], True, False), "STAND")

    def test_odd_bet_arguments(self):
        for bankroll, decks_remaining in ((1000, 0), (1000, -3), (1000, None),
                                          (1000, "x"), (1000.5, 4.0), (10, 4.0),
                                          (5, 4.0), (0, 4.0)):
            bet = bot.place_bet(bankroll, [], decks_remaining)
            self.assertIs(type(bet), int)
            self.assertTrue(10 <= bet <= 200)

    def test_other_shoe_sizes(self):
        for decks in (1, 2, 6, 8):
            history = [rank + suit for _ in range(decks) for suit in SUITS
                       for rank in "23456"]
            remaining = (52 * decks - len(history)) / 52
            bet = bot.place_bet(1000, history, remaining)
            self.assertGreater(bet, 10)


class TimeTests(BotTestCase):
    def test_each_call_is_much_faster_than_the_limit(self):
        rng = random.Random(3)
        shoe = full_shoe()
        worst = 0.0
        for _ in range(250):
            rng.shuffle(shoe)
            seen = rng.randint(0, 180)
            history = shoe[:seen]
            start = time.perf_counter()
            bot.place_bet(1000, history, (208 - seen) / 52)
            worst = max(worst, time.perf_counter() - start)
            hand = shoe[seen:seen + 2]
            upcard = shoe[seen + 2]
            history = shoe[:seen + 3]
            start = time.perf_counter()
            bot.decide_action(hand, upcard, history, True, True)
            worst = max(worst, time.perf_counter() - start)
        # The tournament limit is 0.5 s. A usual call takes a few milliseconds.
        self.assertLess(worst, 0.25)


class ScriptedPlayer:
    """A player that returns a fixed list of actions."""

    def __init__(self, actions, bet=10):
        self.actions = list(actions)
        self.bet = bet

    def place_bet(self, bankroll, history, decks_remaining):
        return self.bet

    def decide_action(self, hand, dealer_upcard, history, can_double, can_split):
        return self.actions.pop(0) if self.actions else "STAND"


def play_scripted_round(draws, actions, bet=10):
    """Play one round with a fixed card order. Return the seat and the table."""
    seat = simulate.Seat("test", ScriptedPlayer(actions, bet))
    table = simulate.Table([seat], rng=random.Random(1))
    table.new_tournament(1000)
    padding = ["2C"] * 60
    table.shoe = padding + list(reversed(draws))
    table.play_round()
    return seat, table


class SimulatorTests(unittest.TestCase):
    """The card order is: player, dealer upcard, player, dealer hole card."""

    def test_blackjack_pays_three_to_two(self):
        seat, _ = play_scripted_round(["AH", "TD", "KS", "9C"], [])
        self.assertEqual(seat.bankroll, 1015)

    def test_blackjack_against_dealer_blackjack_is_a_push(self):
        seat, _ = play_scripted_round(["AH", "TD", "KS", "AC"], [])
        self.assertEqual(seat.bankroll, 1000)

    def test_dealer_blackjack_wins_the_doubled_bet(self):
        seat, _ = play_scripted_round(["6H", "TD", "5S", "AC", "TH"], ["DOUBLE"])
        self.assertEqual(seat.bankroll, 980)

    def test_dealer_stands_on_soft_17(self):
        seat, table = play_scripted_round(["TH", "AD", "8S", "6C"], ["STAND"])
        self.assertEqual(len(table.dealer_hand), 2)
        self.assertEqual(seat.bankroll, 1010)

    def test_split_aces_get_one_card_and_21_is_not_a_blackjack(self):
        seat, _ = play_scripted_round(
            ["AH", "9D", "AS", "8C", "KH", "5S"], ["SPLIT", "HIT", "HIT"]
        )
        self.assertEqual([len(hand["cards"]) for hand in seat.hands], [2, 2])
        # The first hand has 21 and wins 10. The second hand has 16 and loses 10.
        self.assertEqual(seat.bankroll, 1000)

    def test_second_split_is_not_possible(self):
        seat, _ = play_scripted_round(
            ["8H", "TD", "8S", "7C", "8D", "8C", "TH", "TS"],
            ["SPLIT", "SPLIT", "STAND"],
        )
        self.assertEqual(len(seat.hands), 2)

    def test_illegal_action_counts_as_stand(self):
        seat, _ = play_scripted_round(["TH", "TD", "5S", "7C"], ["SPLIT"])
        self.assertEqual(len(seat.hands[0]["cards"]), 2)
        self.assertEqual(seat.bankroll, 990)

    def test_history_holds_the_hole_card_only_after_the_player_turn(self):
        seen = []

        class Spy(ScriptedPlayer):
            def decide_action(self, hand, dealer_upcard, history, can_double, can_split):
                seen.append(list(history))
                return "STAND"

        seat = simulate.Seat("spy", Spy([]))
        table = simulate.Table([seat], rng=random.Random(1))
        table.new_tournament(1000)
        table.shoe = ["2C"] * 60 + list(reversed(["TH", "9D", "8S", "KC"]))
        table.play_round()
        self.assertEqual(seen[0], ["TH", "9D", "8S"])
        self.assertEqual(table.history, ["TH", "9D", "8S", "KC"])

    def test_simulator_gives_the_same_chips_as_the_tournament_code(self):
        """Play the same shoes with the real tournament code and compare.

        The test makes the tournament object without its window. The test is
        skipped when Tkinter is not installed.
        """
        blackjack_dir = str(HERE.parent)
        if blackjack_dir not in sys.path:
            sys.path.insert(0, blackjack_dir)
        try:
            import tournament
        except Exception as exc:
            self.skipTest(f"tournament.py does not load: {exc}")

        def players():
            return [
                ("Zans", bot),
                ("Basic", simulate.BasicStrategyPlayer(bot.basic_strategy_action)),
                ("Mimic", simulate.MimicDealerPlayer()),
            ]

        rounds = 60
        seed = 12345
        original_make_shoe = tournament.make_shoe
        rng = random.Random(seed)
        tournament.make_shoe = lambda decks: simulate.make_shoe(decks, rng)
        try:
            game = object.__new__(tournament.BlackjackTournament)
            game.bots = [tournament.BotPlayer(name=name, module=player, bankroll=1000)
                         for name, player in players()]
            game.round_number = 0
            game.settings = {"rounds": rounds, "bankroll": 1000, "decks": 4,
                             "cut_percent": 75, "delay_ms": 0}
            game.shoe = tournament.make_shoe(4)
            game.history = []
            game.dealer_hand = []
            game.dealer_hole_hidden = False
            game.phase = "ready"
            game.auto_running = False
            game.after_id = None
            game.log_lines = []
            log = []
            game._log = log.append
            game._refresh_scoreboard = lambda: None
            game._draw_table = lambda: None
            game._set_status = lambda text: None
            game._finish_tournament = lambda: None
            game.auto_dealer_var = types.SimpleNamespace(get=lambda: True)
            button = types.SimpleNamespace(configure=lambda **options: None)
            game.hit_button = button
            game.stand_button = button
            expected = []
            for _ in range(rounds):
                game.play_next_round()
                expected.append([player.bankroll for player in game.bots])
        finally:
            tournament.make_shoe = original_make_shoe

        bot._STATE.update(decks=bot.DEFAULT_DECKS, bankroll=None, bet=None)
        seats = [simulate.Seat(name, player) for name, player in players()]
        table = simulate.Table(seats, rng=random.Random(seed))
        table.new_tournament(1000)
        actual = []
        for _ in range(rounds):
            table.play_round()
            actual.append([seat.bankroll for seat in seats])
        self.assertEqual(actual, expected)
        self.assertEqual([line for line in log if "kļūda" in line], [])

    def test_bet_is_limited_to_the_legal_range(self):
        seat, _ = play_scripted_round(["TH", "TD", "9S", "7C"], ["STAND"], bet=5000)
        self.assertEqual(seat.bankroll, 1200)
        seat, _ = play_scripted_round(["TH", "TD", "9S", "7C"], ["STAND"], bet=-5)
        self.assertEqual(seat.bankroll, 1010)
        seat, _ = play_scripted_round(["TH", "TD", "9S", "7C"], ["STAND"], bet=12.5)
        self.assertEqual(seat.bankroll, 1010)


if __name__ == "__main__":
    unittest.main()
