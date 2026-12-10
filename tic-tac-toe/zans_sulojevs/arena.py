"""Headless match runner for the bot in this folder.

The script plays the bot against the other tournament bots.
It uses the match function of the tournament file main.py.
So the Swap2 flow and the 1.0 s limit are the real ones.
The script opens no window.

The table shows two times for the slowest call of the bot.
The first time is the time inside the bot function.
The second time is the time that the tournament measures for a move.

Examples:
    python arena.py
    python arena.py --games 4 --jobs 3
    python arena.py --only Test1,Test4 --games 6
"""

import argparse
import contextlib
import importlib.util
import io
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

# The script must not leave cache files in the folders of other bots.
sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MY_ID = HERE.name
TIMED = ("get_move", "swap2_propose", "swap2_respond", "swap2_final_choice")


def load_tournament():
    """Import main.py as a module. The import opens no window."""
    spec = importlib.util.spec_from_file_location("tournament_main", ROOT / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_bots(tournament):
    """Load all bots and hide the load messages of the tournament."""
    with contextlib.redirect_stdout(io.StringIO()):
        bots = tournament.load_all_bots()
    return {bot["id"]: bot for bot in bots}


def timed_copy(bot, record):
    """Return a copy of the bot that records the time of each call."""
    copy = dict(bot)
    for name in TIMED:
        original = bot[name]

        def wrapper(*args, _original=original, _name=name):
            started = time.perf_counter()
            try:
                return _original(*args)
            finally:
                record.append((_name, time.perf_counter() - started))

        copy[name] = wrapper
    return copy


def play_pair(opponent_id, games, progress=True):
    """Play the games against one opponent. The bot starts each second game."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    tournament = load_tournament()
    bots = load_bots(tournament)
    record = []
    outer = []
    me = timed_copy(bots[MY_ID], record)
    other = bots[opponent_id]
    result = {
        "id": opponent_id, "name": other["name"],
        "first": [0, 0, 0], "second": [0, 0, 0], "notes": [], "technical": 0,
    }

    def on_timing(bot_id, elapsed):
        if bot_id == MY_ID:
            outer.append(elapsed)

    for game in range(games):
        i_start = game % 2 == 0
        p1, p2 = (me, other) if i_start else (other, me)
        winner, reason = tournament.play_match(p1, p2, on_timing=on_timing)
        row = result["first"] if i_start else result["second"]
        if winner == "DRAW":
            row[1] += 1
        elif winner == MY_ID:
            row[0] += 1
        else:
            row[2] += 1
        if winner != "DRAW" and "5 rindā" not in reason:
            result["technical"] += 1
        if winner != MY_ID or "5 rindā" not in reason:
            role = "P1" if i_start else "P2"
            result["notes"].append(f"{game + 1}. partija ({role}): {winner} | {reason}")
        if progress:
            print(f"  {opponent_id} {game + 1}/{games}: {winner} | {reason}", flush=True)
    result["max_inner"] = max((t for _, t in record), default=0.0)
    result["max_outer"] = max(outer, default=0.0)
    return result


def main():
    parser = argparse.ArgumentParser(description="Bota pārbaudes mači bez loga.")
    parser.add_argument("--games", type=int, default=2,
                        help="partiju skaits pret katru pretinieku")
    parser.add_argument("--jobs", type=int, default=1,
                        help="paralēlo procesu skaits")
    parser.add_argument("--only", default="",
                        help="pretinieku mapes, atdalītas ar komatu")
    args = parser.parse_args()
    # Some Windows consoles cannot print Latvian letters without this.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    tournament = load_tournament()
    bots = load_bots(tournament)
    if MY_ID not in bots:
        print(f"Bots {MY_ID} nav ielādēts.")
        return 1
    wanted = [name.strip() for name in args.only.split(",") if name.strip()]
    opponents = [b for b in bots if b != MY_ID and (not wanted or b in wanted)]
    print(f"Pretinieki: {', '.join(opponents)}")
    print(f"Partijas pret katru: {args.games}, procesi: {args.jobs}")

    started = time.perf_counter()
    if args.jobs > 1:
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            results = list(pool.map(play_pair, opponents, [args.games] * len(opponents)))
    else:
        results = [play_pair(name, args.games) for name in opponents]

    print()
    print(f"{'Pretinieks':<34} {'Kā 1. spēlētājs':<16} {'Kā 2. spēlētājs':<16} "
          f"{'Kopā U-N-Z':<11} {'Maks. laiks (botā / turnīrā)'}")
    print("-" * 92)
    total = [0, 0, 0]
    worst = 0.0
    for res in results:
        first, second = res["first"], res["second"]
        both = [first[i] + second[i] for i in range(3)]
        for i in range(3):
            total[i] += both[i]
        worst = max(worst, res["max_inner"], res["max_outer"])
        label = f"{res['name']} ({res['id']})"[:33]
        print(f"{label:<34} {'-'.join(map(str, first)):<16} "
              f"{'-'.join(map(str, second)):<16} {'-'.join(map(str, both)):<11} "
              f"{res['max_inner']:.3f} s / {res['max_outer']:.3f} s")
    print("-" * 92)
    print(f"Kopā uzvaras-neizšķirti-zaudējumi: {'-'.join(map(str, total))}")
    technical = sum(res["technical"] for res in results)
    print(f"Partijas ar tehnisku iznākumu (laiks, kļūda, nelegāls gājiens): {technical}")
    print(f"Lielākais viena izsaukuma laiks: {worst:.3f} s (limits 1.000 s)")
    print(f"Kopējais mērījuma laiks: {time.perf_counter() - started:.0f} s")
    notes = [note for res in results for note in
             [f"{res['id']}: {n}" for n in res["notes"]]]
    if notes:
        print()
        print("Partijas, kurās bots neuzvarēja:")
        for note in notes:
            print("  " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
