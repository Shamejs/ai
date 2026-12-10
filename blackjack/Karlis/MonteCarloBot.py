"""Four-deck blackjack tournament bot using basic strategy and Hi-Lo counting."""

from __future__ import annotations

from math import floor


BOT_NAME: str = "MonteCarloBot"

_DECKS = 4
_MIN_BET = 10
_MAX_BET = 200
_RANK_VALUES = {
    "2": 2,
    "3": 3,
    "4": 4,
    "5": 5,
    "6": 6,
    "7": 7,
    "8": 8,
    "9": 9,
    "T": 10,
    "10": 10,
    "J": 10,
    "Q": 10,
    "K": 10,
    "A": 1,
}
_HI_LO = {
    "2": 1,
    "3": 1,
    "4": 1,
    "5": 1,
    "6": 1,
    "10": -1,
    "J": -1,
    "Q": -1,
    "K": -1,
    "A": -1,
}
_SUITS = frozenset(("H", "D", "C", "S"))


def _rank(card: str) -> str:
    if not isinstance(card, str) or len(card) not in (2, 3):
        raise ValueError(f"Nederīga kārts: {card!r}")
    rank = card[:-1].upper()
    suit = card[-1].upper()
    if rank not in _RANK_VALUES or suit not in _SUITS:
        raise ValueError(f"Nederīga kārts: {card!r}")
    return "10" if rank == "T" else rank


def _running_count(history: list[str]) -> int:
    return sum(_HI_LO.get(_rank(card), 0) for card in history)


def _true_count(history: list[str], decks_remaining: float) -> float:
    return _running_count(history) / max(float(decks_remaining), 0.25)


def place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int:
    """Increase the wager only when the publicly observed count is favorable."""
    bankroll_limit = min(_MAX_BET, max(_MIN_BET, int(bankroll)))
    true_count = _true_count(history, decks_remaining)
    if true_count < 2:
        units = 1
    else:
        units = min(5, floor(true_count))
    return min(bankroll_limit, _MIN_BET * units)


def _hand_state(hand: list[str]) -> tuple[list[str], int, bool]:
    ranks = [_rank(card) for card in hand]
    hard_total = sum(_RANK_VALUES[rank] for rank in ranks)
    soft = "A" in ranks and hard_total + 10 <= 21
    total = hard_total + (10 if soft else 0)
    return ranks, total, soft


def _dealer_value(card: str) -> int:
    rank = _rank(card)
    return 11 if rank == "A" else _RANK_VALUES[rank]


def _should_split(pair_value: int, dealer_value: int) -> bool:
    if pair_value in (1, 8):
        return True
    if pair_value == 9:
        return dealer_value in (2, 3, 4, 5, 6, 8, 9)
    if pair_value == 7:
        return 2 <= dealer_value <= 7
    if pair_value == 6:
        return 2 <= dealer_value <= 6
    if pair_value == 4:
        return dealer_value in (5, 6)
    if pair_value in (2, 3):
        return 2 <= dealer_value <= 7
    return False


def _count_deviation(total: int, dealer: int, true_count: float) -> str | None:
    if total == 16 and dealer == 10 and true_count >= 0:
        return "STAND"
    if total == 15 and dealer == 10 and true_count >= 4:
        return "STAND"
    if total == 14 and dealer == 10 and true_count >= 3:
        return "STAND"
    if total == 15 and dealer == 9 and true_count >= 2:
        return "STAND"
    if total == 15 and dealer == 11 and true_count >= 5:
        return "STAND"
    if total == 16 and dealer == 9 and true_count >= 5:
        return "STAND"
    if total == 16 and dealer == 11 and true_count >= 3:
        return "STAND"
    if total == 12 and dealer == 2 and true_count >= 3:
        return "STAND"
    if total == 12 and dealer == 3 and true_count >= 2:
        return "STAND"
    if total == 13 and dealer == 2 and true_count <= -1:
        return "HIT"
    if total == 9 and dealer == 2 and true_count >= 1:
        return "DOUBLE"
    if total == 9 and dealer == 7 and true_count >= 3:
        return "DOUBLE"
    if total == 10 and dealer in (10, 11) and true_count >= 4:
        return "DOUBLE"
    if total == 11 and dealer == 11 and true_count >= 1:
        return "DOUBLE"
    return None


def decide_action(
    hand: list[str],
    dealer_upcard: str,
    history: list[str],
    can_double: bool,
    can_split: bool,
) -> str:
    """Choose a legal action using basic strategy and conservative count indices."""
    ranks, total, soft = _hand_state(hand)
    dealer = _dealer_value(dealer_upcard)
    can_double = can_double and len(ranks) == 2
    true_count = _true_count(
        history,
        max(0.25, (_DECKS * 52 - len(history) - 1) / 52),
    )

    if (
        len(ranks) == 2
        and can_split
        and _RANK_VALUES[ranks[0]] == _RANK_VALUES[ranks[1]]
        and _should_split(_RANK_VALUES[ranks[0]], dealer)
    ):
        return "SPLIT"

    if not soft:
        deviation = _count_deviation(total, dealer, true_count)
        if deviation is not None:
            if deviation != "DOUBLE" or can_double:
                return deviation

    if soft:
        if total <= 14:
            if can_double and dealer in (5, 6):
                return "DOUBLE"
            return "HIT"
        if total <= 16:
            if can_double and 4 <= dealer <= 6:
                return "DOUBLE"
            return "HIT"
        if total == 17:
            if can_double and 3 <= dealer <= 6:
                return "DOUBLE"
            return "HIT"
        if total == 18:
            if can_double and 3 <= dealer <= 6:
                return "DOUBLE"
            if dealer in (9, 10, 11):
                return "HIT"
            return "STAND"
        return "STAND"

    if can_double and total == 9 and 3 <= dealer <= 6:
        return "DOUBLE"
    if can_double and total == 10 and 2 <= dealer <= 9:
        return "DOUBLE"
    if can_double and total == 11 and dealer <= 10:
        return "DOUBLE"
    if total <= 11:
        return "HIT"
    if total == 12:
        return "STAND" if 4 <= dealer <= 6 else "HIT"
    if 13 <= total <= 16:
        return "STAND" if dealer <= 6 else "HIT"
    return "STAND"