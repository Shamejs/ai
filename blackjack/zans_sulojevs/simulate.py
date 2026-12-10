"""Headless simulator for the blackjack tournament.

The simulator follows the round flow of `blackjack/tournament.py`, but it
opens no window. It uses the same shoe, the same reshuffle rule, the same
split and double rules, the same payouts and the same penalties.

Run `python simulate.py --help` to see the options.
"""

import argparse
import copy
import importlib.util
import math
import multiprocessing
import os
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLACKJACK_DIR = HERE.parent

RANKS = ("2", "3", "4", "5", "6", "7", "8", "9", "T", "J", "Q", "K", "A")
SUITS = ("H", "D", "C", "S")
BOT_TIME_LIMIT = 0.5
MIN_BET = 10
MAX_BET = 200
START_BANKROLL = 1000
DEFAULT_ROUNDS = 100
DEFAULT_DECKS = 4
DEFAULT_CUT_PERCENT = 75
DEFAULT_SEATS = 9


# ---------------------------------------------------------------------------
# Rules that are the same as in tournament.py
# ---------------------------------------------------------------------------

def hand_value(hand):
    """Return the blackjack total of a hand."""
    total = 0
    aces = 0
    for card in hand:
        rank = card[:-1]
        if rank == "A":
            total += 11
            aces += 1
        elif rank in {"T", "J", "Q", "K"}:
            total += 10
        else:
            total += int(rank)
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def is_natural(hand, was_split=False):
    """Tell if a hand is a blackjack. A split hand is never a blackjack."""
    return not was_split and len(hand) == 2 and hand_value(hand) == 21


def make_shoe(deck_count, rng):
    """Return a new shuffled shoe."""
    shoe = [rank + suit for _ in range(deck_count) for suit in SUITS for rank in RANKS]
    rng.shuffle(shoe)
    return shoe


def new_hand(bet, was_split=False):
    """Return the record of one hand."""
    return {"cards": [], "bet": bet, "done": False, "was_split": was_split,
            "split_used": False}


# ---------------------------------------------------------------------------
# Players
# ---------------------------------------------------------------------------

class Seat:
    """One player at the table with its chips and its call statistics."""

    def __init__(self, name, player):
        self.name = name
        self.place_bet = player.place_bet
        self.decide_action = player.decide_action
        self.bankroll = 0.0
        self.hands = []
        self.bet = 0
        self.calls = 0
        self.errors = 0
        self.timeouts = 0
        self.max_time = 0.0
        self.total_time = 0.0
        self.bet_sum = 0
        self.rounds_played = 0


class BasicStrategyPlayer:
    """A player that bets the minimum and follows the basic strategy table."""

    def __init__(self, table_function):
        self._table_function = table_function

    def place_bet(self, bankroll, history, decks_remaining):
        return MIN_BET

    def decide_action(self, hand, dealer_upcard, history, can_double, can_split):
        return self._table_function(hand, dealer_upcard, can_double, can_split)


class MimicDealerPlayer:
    """A player that bets the minimum and plays as the dealer plays."""

    def place_bet(self, bankroll, history, decks_remaining):
        return MIN_BET

    def decide_action(self, hand, dealer_upcard, history, can_double, can_split):
        return "HIT" if hand_value(hand) < 17 else "STAND"


def load_module(path, module_name):
    """Load a bot file as a module, as the tournament does."""
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise ImportError("no module specification")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(module_name, None)
        raise
    return module


def load_own_bot():
    """Load the bot of this folder."""
    return load_module(HERE / "bot.py", "zans_sulojevs_bot")


def load_field(skip=()):
    """Load each `bot.py` below the blackjack folder, as the tournament does.

    `skip` holds folder names of bots that do not play. Return the seats and
    a list of load errors.
    """
    seats = []
    errors = []
    skip = {name.lower() for name in skip}
    for index, bot_path in enumerate(sorted(BLACKJACK_DIR.rglob("bot.py"))):
        if "__pycache__" in bot_path.parts:
            continue
        if bot_path.parent.name.lower() in skip:
            continue
        module_name = f"blackjack_bot_{index}_{bot_path.parent.name}"
        try:
            module = load_module(bot_path, module_name)
            if not callable(getattr(module, "place_bet", None)):
                raise AttributeError("no place_bet function")
            if not callable(getattr(module, "decide_action", None)):
                raise AttributeError("no decide_action function")
            name = str(getattr(module, "BOT_NAME", bot_path.parent.name))
            seats.append(Seat(name, module))
        except Exception as exc:
            relative = bot_path.relative_to(BLACKJACK_DIR)
            errors.append(f"{relative}: {type(exc).__name__}: {exc}")
    return seats, errors


def make_trio(seat_count):
    """Return the seats for the measurement of this bot.

    The table holds this bot, a flat-bet basic strategy player and a player
    that plays as the dealer. Extra basic strategy players fill the table,
    because the real tournament table is also full.
    """
    bot = load_own_bot()
    seats = []
    for number in range(max(0, seat_count - 3)):
        filler = BasicStrategyPlayer(bot.basic_strategy_action)
        seats.append(Seat(f"(galda pildītājs {number + 1})", filler))
    seats.append(Seat(bot.BOT_NAME, bot))
    seats.append(Seat("Pamatstratēģija, likme 10",
                      BasicStrategyPlayer(bot.basic_strategy_action)))
    seats.append(Seat("Dīlera atdarinātājs, likme 10", MimicDealerPlayer()))
    return seats


# ---------------------------------------------------------------------------
# Table
# ---------------------------------------------------------------------------

class Table:
    """A blackjack table that mirrors the round flow of the tournament."""

    def __init__(self, seats, decks=DEFAULT_DECKS, cut_percent=DEFAULT_CUT_PERCENT,
                 rng=None, time_limit=BOT_TIME_LIMIT, use_threads=False):
        self.seats = seats
        self.decks = decks
        self.cut_percent = cut_percent
        self.rng = rng or random.Random()
        self.time_limit = time_limit
        self.use_threads = use_threads
        self.shoe = []
        self.history = []
        self.dealer_hand = []
        self.round_number = 0
        self.shuffles = 0

    def new_tournament(self, bankroll=START_BANKROLL):
        """Start a tournament with a new shoe."""
        self.round_number = 0
        self.shoe = make_shoe(self.decks, self.rng)
        self.history = []
        self.dealer_hand = []
        for seat in self.seats:
            seat.bankroll = bankroll
            seat.hands = []
            seat.bet = 0

    def _call(self, seat, function, *args):
        """Call a bot function. Return a flag for success and the result.

        The default mode calls the function directly and measures the time.
        A call that is longer than the limit counts as a timeout. The thread
        mode does the same as `run_with_timeout` in the tournament.
        """
        seat.calls += 1
        start = time.perf_counter()
        result = None
        failed = False
        timed_out = False
        if self.use_threads:
            safe_args = [copy.deepcopy(arg) for arg in args]
            executor = ThreadPoolExecutor(max_workers=1)
            future = executor.submit(function, *safe_args)
            try:
                result = future.result(timeout=self.time_limit)
            except FuturesTimeoutError:
                timed_out = True
            except Exception:
                failed = True
            finally:
                executor.shutdown(wait=False, cancel_futures=True)
            elapsed = time.perf_counter() - start
        else:
            safe_args = [list(arg) if isinstance(arg, list) else arg for arg in args]
            try:
                result = function(*safe_args)
            except Exception:
                failed = True
            elapsed = time.perf_counter() - start
            timed_out = elapsed > self.time_limit
        seat.total_time += elapsed
        if elapsed > seat.max_time:
            seat.max_time = elapsed
        if timed_out:
            seat.timeouts += 1
            return False, None
        if failed:
            seat.errors += 1
            return False, None
        return True, result

    def _draw_card(self, visible):
        if not self.shoe:
            raise RuntimeError("The shoe is empty in the middle of a round.")
        card = self.shoe.pop()
        if visible:
            self.history.append(card)
        return card

    def play_round(self):
        """Play one round. Return False when no player can bet."""
        active = [seat for seat in self.seats if seat.bankroll >= MIN_BET]
        if not active:
            return False

        shoe_size = self.decks * 52
        cut_size = int(shoe_size * (1 - self.cut_percent / 100))
        if len(self.shoe) < max(2 * len(active) + 2, cut_size):
            self.shoe = make_shoe(self.decks, self.rng)
            self.history = []
            self.shuffles += 1

        self.round_number += 1
        self.dealer_hand = []
        for seat in self.seats:
            seat.hands = []
            seat.bet = 0
            if seat not in active:
                continue
            max_allowed = min(MAX_BET, int(seat.bankroll))
            ok, bet = self._call(seat, seat.place_bet, int(seat.bankroll),
                                 self.history, len(self.shoe) / 52)
            if not ok or isinstance(bet, bool) or not isinstance(bet, int):
                if ok:
                    seat.errors += 1
                bet = MIN_BET
            else:
                bet = max(MIN_BET, min(max_allowed, bet))
            seat.bet = bet
            seat.bet_sum += bet
            seat.rounds_played += 1
            seat.bankroll -= bet
            seat.hands = [new_hand(bet)]

        for _ in range(2):
            for seat in active:
                seat.hands[0]["cards"].append(self._draw_card(visible=True))
            self.dealer_hand.append(self._draw_card(visible=(len(self.dealer_hand) == 0)))

        self._play_all(active)

        # The dealer shows the hole card and draws to 17 or more.
        self.history.append(self.dealer_hand[1])
        while hand_value(self.dealer_hand) < 17:
            self.dealer_hand.append(self._draw_card(visible=True))
        self._settle()
        return True

    def _play_all(self, active):
        for seat in active:
            hand_index = 0
            while hand_index < len(seat.hands):
                hand = seat.hands[hand_index]
                if is_natural(hand["cards"]):
                    hand["done"] = True
                    hand_index += 1
                    continue
                actions = 0
                while not hand["done"]:
                    actions += 1
                    if actions > 40:
                        hand["done"] = True
                        break
                    can_double = len(hand["cards"]) == 2 and seat.bankroll >= hand["bet"]
                    pair = (
                        len(hand["cards"]) == 2
                        and hand_value([hand["cards"][0]]) == hand_value([hand["cards"][1]])
                    )
                    can_split = pair and not hand["split_used"] and seat.bankroll >= hand["bet"]
                    ok, action = self._call(
                        seat, seat.decide_action, hand["cards"], self.dealer_hand[0],
                        self.history, can_double, can_split,
                    )
                    try:
                        legal = ok and action in {"HIT", "STAND", "DOUBLE", "SPLIT"}
                    except Exception:
                        legal = False
                    if not legal:
                        if ok:
                            seat.errors += 1
                        action = "STAND"
                    elif action == "DOUBLE" and not can_double:
                        action = "STAND"
                    elif action == "SPLIT" and not can_split:
                        action = "STAND"

                    if action == "HIT":
                        hand["cards"].append(self._draw_card(visible=True))
                        if hand_value(hand["cards"]) >= 21:
                            hand["done"] = True
                    elif action == "DOUBLE":
                        seat.bankroll -= hand["bet"]
                        hand["bet"] *= 2
                        hand["cards"].append(self._draw_card(visible=True))
                        hand["done"] = True
                    elif action == "SPLIT":
                        first_card, second_card = hand["cards"]
                        seat.bankroll -= hand["bet"]
                        hand["cards"] = [first_card, self._draw_card(visible=True)]
                        hand["split_used"] = True
                        hand["was_split"] = True
                        second_hand = new_hand(hand["bet"], was_split=True)
                        second_hand["cards"] = [second_card, self._draw_card(visible=True)]
                        second_hand["split_used"] = True
                        seat.hands.insert(hand_index + 1, second_hand)
                        hand["done"] = (
                            hand_value(hand["cards"]) >= 21 or first_card[:-1] == "A"
                        )
                        second_hand["done"] = (
                            hand_value(second_hand["cards"]) >= 21
                            or second_card[:-1] == "A"
                        )
                    else:
                        hand["done"] = True
                hand_index += 1

    def _settle(self):
        dealer_total = hand_value(self.dealer_hand)
        dealer_natural = is_natural(self.dealer_hand)
        dealer_bust = dealer_total > 21
        for seat in self.seats:
            for hand in seat.hands:
                total = hand_value(hand["cards"])
                natural = is_natural(hand["cards"], hand["was_split"])
                if total > 21:
                    payout = 0
                elif natural and dealer_natural:
                    payout = hand["bet"]
                elif natural:
                    payout = hand["bet"] * 2.5
                elif dealer_natural:
                    payout = 0
                elif dealer_bust or total > dealer_total:
                    payout = hand["bet"] * 2
                elif total == dealer_total:
                    payout = hand["bet"]
                else:
                    payout = 0
                seat.bankroll += payout


# ---------------------------------------------------------------------------
# Experiments
# ---------------------------------------------------------------------------

def run_sessions(seats, sessions, rounds, seed, refill, decks=DEFAULT_DECKS,
                 cut_percent=DEFAULT_CUT_PERCENT, use_threads=False):
    """Play many sessions and return the results for each seat.

    With `refill` each player gets the start chips again before each round.
    The result of a session is then the sum of all round results. This
    measures the average result without the effect of a low bankroll.
    Without `refill` a session is one real tournament.
    """
    rng = random.Random(seed)
    random.seed(seed)
    table = Table(seats, decks, cut_percent, rng, use_threads=use_threads)
    results = [[] for _ in seats]
    wins = [0.0] * len(seats)
    for _ in range(sessions):
        table.new_tournament(START_BANKROLL)
        totals = [0.0] * len(seats)
        for _ in range(rounds):
            if refill:
                for seat in seats:
                    seat.bankroll = START_BANKROLL
            if not table.play_round():
                break
            if refill:
                for index, seat in enumerate(seats):
                    totals[index] += seat.bankroll - START_BANKROLL
        if refill:
            for index in range(len(seats)):
                results[index].append(totals[index])
        else:
            best = max(seat.bankroll for seat in seats)
            winners = [i for i, seat in enumerate(seats) if seat.bankroll == best]
            for index in winners:
                wins[index] += 1.0 / len(winners)
            for index, seat in enumerate(seats):
                results[index].append(seat.bankroll)
    report = []
    for index, seat in enumerate(seats):
        report.append({
            "name": seat.name, "results": results[index], "wins": wins[index],
            "calls": seat.calls, "errors": seat.errors, "timeouts": seat.timeouts,
            "max_time": seat.max_time, "total_time": seat.total_time,
            "bet_sum": seat.bet_sum, "rounds_played": seat.rounds_played,
        })
    return report


def _worker(task):
    """Run one part of an experiment in a worker process."""
    sys.dont_write_bytecode = True
    lineup, seat_count, sessions, rounds, seed, refill, decks, cut, threads, skip = task
    if lineup == "field":
        seats, load_errors = load_field(skip)
    else:
        seats, load_errors = make_trio(seat_count), []
    report = run_sessions(seats, sessions, rounds, seed, refill, decks, cut, threads)
    return report, load_errors


def run_experiment(lineup, seat_count, sessions, rounds, seed, refill, workers,
                   decks=DEFAULT_DECKS, cut_percent=DEFAULT_CUT_PERCENT,
                   use_threads=False, skip=()):
    """Split an experiment over worker processes and join the results."""
    workers = max(1, min(workers, sessions))
    share, extra = divmod(sessions, workers)
    tasks = []
    for number in range(workers):
        part = share + (1 if number < extra else 0)
        tasks.append((lineup, seat_count, part, rounds, seed + 7919 * number,
                      refill, decks, cut_percent, use_threads, tuple(skip)))
    if workers == 1:
        parts = [_worker(tasks[0])]
    else:
        with multiprocessing.Pool(workers) as pool:
            parts = pool.map(_worker, tasks)
    merged = None
    load_errors = parts[0][1]
    for report, _ in parts:
        if merged is None:
            merged = report
            continue
        for total, part in zip(merged, report):
            total["results"].extend(part["results"])
            for key in ("wins", "calls", "errors", "timeouts", "total_time",
                        "bet_sum", "rounds_played"):
                total[key] += part[key]
            total["max_time"] = max(total["max_time"], part["max_time"])
    return merged, load_errors


# ---------------------------------------------------------------------------
# Bet ramp study
# ---------------------------------------------------------------------------

# Each entry is (EDGE_LOW, EDGE_HIGH, BANKROLL_DIVISOR) for the bot.
STUDY_RAMPS = (
    (1.0, 2.0, 4),
    (0.0, 0.03, 4),
    (0.0, 0.02, 4),
    (0.0, 0.01, 4),
    (0.0, 0.005, 4),
    (0.0, 0.0001, 4),
    (-0.003, 0.007, 4),
    (0.0, 0.01, 8),
    (0.0, 0.01, 6),
    (0.0, 0.01, 3),
    (0.0, 0.01, 2),
)


class EdgeProbe:
    """A player that plays as the bot, bets the minimum and records the edge."""

    def __init__(self, bot):
        self.bot = bot
        self.edge = 0.0

    def place_bet(self, bankroll, history, decks_remaining):
        bot = self.bot
        decks = bot._infer_decks(history, decks_remaining)
        self.edge = bot._round_edge(bot._composition(history, decks))
        bot._STATE.update(decks=decks, bankroll=START_BANKROLL, bet=MIN_BET)
        return MIN_BET

    def decide_action(self, hand, dealer_upcard, history, can_double, can_split):
        return self.bot.decide_action(hand, dealer_upcard, history, can_double, can_split)


def _study_worker(task):
    """Play tournaments against the field with a probe in the seat of the bot.

    The other bots play real tournaments. The probe gets the start chips
    again before each round. For each round the worker records the edge
    estimate and the result for a bet of one unit.
    """
    sys.dont_write_bytecode = True
    sessions, rounds, seed, decks, cut, skip = task
    bot = load_own_bot()
    probe = EdgeProbe(bot)
    seats, _ = load_field(skip)
    probe_seat = None
    for index, seat in enumerate(seats):
        if seat.name == bot.BOT_NAME:
            probe_seat = Seat(seat.name, probe)
            seats[index] = probe_seat
    if probe_seat is None:
        probe_seat = Seat(bot.BOT_NAME, probe)
        seats.append(probe_seat)
    random.seed(seed)
    table = Table(seats, decks, cut, random.Random(seed))
    data = []
    for _ in range(sessions):
        table.new_tournament(START_BANKROLL)
        rows = []
        for _ in range(rounds):
            probe_seat.bankroll = START_BANKROLL
            if not table.play_round():
                break
            rows.append((probe.edge, (probe_seat.bankroll - START_BANKROLL) / MIN_BET))
        others = [seat.bankroll for seat in seats if seat is not probe_seat]
        best = max(others) if others else 0.0
        data.append((rows, best, sum(1 for chips in others if chips == best)))
    return data


def replay_ramp(bot, data, ramp):
    """Replay the recorded rounds with one bet ramp.

    Return the final chips of each tournament, the number of wins and the
    average bet. The replay supposes that the chips always permit a double
    and a split. This is true when the divisor of the ramp is 4 or more.
    """
    bot.EDGE_LOW, bot.EDGE_HIGH, bot.BANKROLL_DIVISOR = ramp
    finals = []
    wins = 0.0
    bet_sum = 0
    bet_count = 0
    for rows, best_other, best_count in data:
        bankroll = float(START_BANKROLL)
        for edge, unit_result in rows:
            if bankroll < MIN_BET:
                break
            bet = bot._bet_for_edge(edge, int(bankroll))
            bet = max(MIN_BET, min(MAX_BET, int(bankroll), bet))
            bet_sum += bet
            bet_count += 1
            bankroll += bet * unit_result
        finals.append(bankroll)
        if bankroll > best_other:
            wins += 1.0
        elif bankroll == best_other:
            wins += 1.0 / (1 + best_count)
    return finals, wins, bet_sum / max(1, bet_count)


def run_ramp_study(sessions, rounds, seed, workers, decks, cut_percent, skip):
    """Record rounds in worker processes and print one line for each ramp."""
    workers = max(1, min(workers, sessions))
    share, extra = divmod(sessions, workers)
    tasks = [(share + (1 if number < extra else 0), rounds, seed + 104729 * number,
              decks, cut_percent, tuple(skip)) for number in range(workers)]
    if workers == 1:
        parts = [_study_worker(tasks[0])]
    else:
        with multiprocessing.Pool(workers) as pool:
            parts = pool.map(_study_worker, tasks)
    data = [entry for part in parts for entry in part]
    bot = load_own_bot()
    current = (bot.EDGE_LOW, bot.EDGE_HIGH, bot.BANKROLL_DIVISOR)

    all_rows = [row for rows, _, _ in data for row in rows]
    played = max(1, len(all_rows))
    mean_unit, unit_deviation = mean_and_deviation([result for _, result in all_rows])
    unit_half = 1.96 * unit_deviation / math.sqrt(played)
    mean_edge = sum(edge for edge, _ in all_rows) / played
    positive = sum(1 for edge, _ in all_rows if edge > 0) / played
    print(f"   Partijas: {len(all_rows)}. Vidējais novērtētais pārsvars pirms partijas: "
          f"{100 * mean_edge:+.2f} %.")
    print(f"   Vidējais īstais rezultāts ar nemainīgu likmi: {100 * mean_unit:+.2f} % no likmes "
          f"(95 % intervāls ±{100 * unit_half:.2f} %).")
    print(f"   Partijas ar pozitīvu novērtējumu: {100 * positive:.1f} %.")
    print(f"{'Likmju kāpnes (no / līdz / dalītājs)':<40}{'Vid. beigu žetoni':>18}"
          f"{'95 % intervāls':>18}{'Mediāna':>9}{'Bankrots':>10}{'Zem 500':>9}"
          f"{'Uzvaras':>9}{'Vid. likme':>12}")
    count = max(1, len(data))
    for ramp in STUDY_RAMPS + (() if current in STUDY_RAMPS else (current,)):
        finals, wins, average_bet = replay_ramp(bot, data, ramp)
        mean, deviation = mean_and_deviation(finals)
        half = 1.96 * deviation / math.sqrt(count)
        ruined = 100.0 * sum(1 for value in finals if value < MIN_BET) / count
        low = 100.0 * sum(1 for value in finals if value < 500) / count
        if ramp[0] >= 1.0:
            label = "vienmēr 10"
        else:
            label = f"{100 * ramp[0]:+.1f} % / {100 * ramp[1]:+.2f} % / {ramp[2]}"
        if ramp == current:
            label += "  <- bots"
        interval = f"[{mean - half:.0f}; {mean + half:.0f}]"
        print(f"{label:<40}{mean:>18.1f}{interval:>18}{percentile(finals, 0.5):>9.0f}"
              f"{ruined:>9.1f}%{low:>8.1f}%{100.0 * wins / count:>8.1f}%{average_bet:>12.1f}")
    bot.EDGE_LOW, bot.EDGE_HIGH, bot.BANKROLL_DIVISOR = current


# ---------------------------------------------------------------------------
# Statistics and output
# ---------------------------------------------------------------------------

def mean_and_deviation(values):
    """Return the mean and the sample standard deviation."""
    count = len(values)
    if count == 0:
        return 0.0, 0.0
    mean = sum(values) / count
    if count < 2:
        return mean, 0.0
    variance = sum((value - mean) ** 2 for value in values) / (count - 1)
    return mean, math.sqrt(variance)


def percentile(values, share):
    """Return the value at a share between 0 and 1 of the sorted list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    position = min(len(ordered) - 1, max(0, int(round(share * (len(ordered) - 1)))))
    return ordered[position]


def print_average_report(report, rounds):
    """Print the average result of each player for 100 rounds."""
    scale = 100.0 / rounds
    print(f"{'Spēlētājs':<32}{'Vidēji uz 100 partijām':>24}{'95 % intervāls':>22}"
          f"{'Vid. likme':>12}{'Pārsvars':>11}")
    for entry in report:
        if entry["name"].startswith("("):
            continue
        values = [value * scale for value in entry["results"]]
        mean, deviation = mean_and_deviation(values)
        half = 1.96 * deviation / math.sqrt(max(1, len(values)))
        average_bet = entry["bet_sum"] / max(1, entry["rounds_played"])
        total = sum(entry["results"])
        edge = 100.0 * total / max(1, entry["bet_sum"])
        interval = f"[{mean - half:+.1f}; {mean + half:+.1f}]"
        print(f"{entry['name']:<32}{mean:>+18.1f} žet.{interval:>22}"
              f"{average_bet:>12.1f}{edge:>+10.2f}%")


def print_tournament_report(report, show_wins):
    """Print the final chips of each player over many tournaments."""
    header = (f"{'Spēlētājs':<32}{'Vid. beigu žetoni':>18}{'95 % intervāls':>20}"
              f"{'Mediāna':>9}{'5 %':>7}{'95 %':>7}{'Bankrots':>10}")
    if show_wins:
        header += f"{'Uzvaras':>9}"
    print(header)
    for entry in report:
        if entry["name"].startswith("("):
            continue
        values = entry["results"]
        count = max(1, len(values))
        mean, deviation = mean_and_deviation(values)
        half = 1.96 * deviation / math.sqrt(count)
        ruined = 100.0 * sum(1 for value in values if value < MIN_BET) / count
        interval = f"[{mean - half:.0f}; {mean + half:.0f}]"
        line = (f"{entry['name']:<32}{mean:>18.1f}{interval:>20}"
                f"{percentile(values, 0.5):>9.0f}{percentile(values, 0.05):>7.0f}"
                f"{percentile(values, 0.95):>7.0f}{ruined:>9.1f}%")
        if show_wins:
            line += f"{100.0 * entry['wins'] / count:>8.1f}%"
        print(line)


def print_call_report(report):
    """Print the call time and the penalties of each player."""
    print(f"{'Spēlētājs':<32}{'Izsaukumi':>11}{'Vid. laiks, ms':>16}"
          f"{'Maks. laiks, ms':>17}{'Kļūdas':>8}{'Noilgumi':>10}")
    for entry in report:
        if entry["name"].startswith("("):
            continue
        average = 1000.0 * entry["total_time"] / max(1, entry["calls"])
        print(f"{entry['name']:<32}{entry['calls']:>11}{average:>16.3f}"
              f"{1000.0 * entry['max_time']:>17.2f}{entry['errors']:>8}"
              f"{entry['timeouts']:>10}")


def main():
    # The texts hold Latvian letters. Some consoles need UTF-8 for them.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    parser = argparse.ArgumentParser(
        description="Blackjack turnīra simulators bez loga."
    )
    parser.add_argument("--sessions", type=int, default=600,
                        help="sesiju skaits katrā mērījumā (noklusējumā 600)")
    parser.add_argument("--rounds", type=int, default=DEFAULT_ROUNDS,
                        help="partiju skaits vienā sesijā (noklusējumā 100)")
    parser.add_argument("--seats", type=int, default=DEFAULT_SEATS,
                        help="spēlētāju skaits pie galda mērījumā (noklusējumā 9)")
    parser.add_argument("--decks", type=int, default=DEFAULT_DECKS,
                        help="kavu skaits (noklusējumā 4)")
    parser.add_argument("--cut", type=int, default=DEFAULT_CUT_PERCENT,
                        help="jaukšanas slieksnis procentos (noklusējumā 75)")
    parser.add_argument("--field", type=int, default=0, metavar="N",
                        help="papildus izspēlēt N turnīrus pret visiem botiem")
    parser.add_argument("--only-field", action="store_true",
                        help="izlaist mērījumus un spēlēt tikai turnīrus pret visiem botiem")
    parser.add_argument("--ramp-study", type=int, default=0, metavar="N",
                        help="salīdzināt likmju kāpnes N turnīros pret visiem botiem")
    parser.add_argument("--only-study", action="store_true",
                        help="izlaist pārējo un veikt tikai likmju kāpņu salīdzinājumu")
    parser.add_argument("--skip", action="append", default=[], metavar="MAPE",
                        help="bota mape, kuru turnīrā pret visiem botiem izlaist "
                             "(var norādīt vairākas reizes)")
    parser.add_argument("--threads", action="store_true",
                        help="botus izsaukt atsevišķā pavedienā, tieši kā turnīrā")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) // 2),
                        help="paralēlo procesu skaits (noklusējumā puse no procesora kodoliem)")
    parser.add_argument("--seed", type=int, default=2026, help="gadījuma skaitļu sēkla")
    args = parser.parse_args()
    sys.dont_write_bytecode = True

    common = dict(decks=args.decks, cut_percent=args.cut, use_threads=args.threads)
    print(f"Noteikumi: {args.decks} kavas, jaukšana pēc {args.cut} % kāršu, "
          f"likme {MIN_BET}–{MAX_BET}, sākumā {START_BANKROLL} žetoni.")

    only_one = args.only_field or args.only_study
    if not only_one:
        started = time.perf_counter()
        report, _ = run_experiment("trio", args.seats, args.sessions, args.rounds,
                                   args.seed, True, args.workers, **common)
        print()
        print(f"1. Vidējais rezultāts: {args.sessions} sesijas pa {args.rounds} partijām, "
              f"{args.seats} spēlētāji pie galda.")
        print("   Pirms katras partijas spēlētājam atkal ir 1000 žetoni (bankrots nav iespējams).")
        print_average_report(report, args.rounds)
        print(f"   Laiks: {time.perf_counter() - started:.1f} s")

        started = time.perf_counter()
        report, _ = run_experiment("trio", args.seats, args.sessions, args.rounds,
                                   args.seed + 1, False, args.workers, **common)
        print()
        print(f"2. Īsts turnīrs: {args.sessions} turnīri pa {args.rounds} partijām, "
              f"sākumā {START_BANKROLL} žetoni.")
        print_tournament_report(report, show_wins=False)
        print()
        print_call_report(report)
        print(f"   Laiks: {time.perf_counter() - started:.1f} s")

    if (args.field > 0 and not args.only_study) or args.only_field:
        count = args.field if args.field > 0 else args.sessions
        started = time.perf_counter()
        report, load_errors = run_experiment("field", 0, count, args.rounds,
                                             args.seed + 2, False, args.workers,
                                             skip=args.skip, **common)
        print()
        print(f"3. Turnīrs pret visiem botiem: {count} turnīri pa {args.rounds} partijām.")
        print("   Neizšķirta pirmā vieta dalās vienādās daļās.")
        if args.skip:
            print("   Izlaistie boti: " + ", ".join(args.skip))
        for error in load_errors:
            print("   Ielādes kļūda: " + error)
        print_tournament_report(report, show_wins=True)
        print()
        print_call_report(report)
        print(f"   Laiks: {time.perf_counter() - started:.1f} s")

    if (args.ramp_study > 0 and not args.only_field) or args.only_study:
        count = args.ramp_study if args.ramp_study > 0 else args.sessions
        started = time.perf_counter()
        print()
        print(f"4. Likmju kāpņu salīdzinājums: {count} turnīri pa {args.rounds} partijām "
              "pret visiem botiem.")
        print("   Visas kāpnes izspēlē vienas un tās pašas partijas. Mainās tikai likme.")
        print("   Kāpnes: likme 10 līdz pārsvaram 'no', likme 200 no pārsvara 'līdz', "
              "likme ne lielāka par žetoniem / dalītājs.")
        if args.skip:
            print("   Izlaistie boti: " + ", ".join(args.skip))
        run_ramp_study(count, args.rounds, args.seed + 3, args.workers, args.decks,
                       args.cut, args.skip)
        print(f"   Laiks: {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
