"""Blackjack tournament bot that plays by expected value (EV).

The bot counts the cards that remain in the shoe. It then computes the EV of
each legal action from that composition and selects the best action. It also
computes the EV of the next round before the deal and sets the bet from it.

The tournament rules that matter for the math:
- The dealer stands on all 17 (soft 17 also).
- The dealer does not look at the hole card. A dealer blackjack wins all
  bets, and this includes doubled bets and split bets.
- A hand can split one time. Split aces get one card each.
- A 21 after a split is not a blackjack.
- A double after a split is possible.

The module uses only the Python standard library. No code runs on import.
"""

from operator import mul

BOT_NAME = "Zans"

MIN_BET = 10
MAX_BET = 200
DEFAULT_DECKS = 4

# Bet ramp. The bot bets MIN_BET when the estimated edge is at or below
# EDGE_LOW. It bets MAX_BET when the edge is at or above EDGE_HIGH. Between
# the two values the bet grows in a straight line.
# The values come from simulation. The README shows the measured results of
# other ramps. A steeper ramp gave the same average chips and more risk.
EDGE_LOW = 0.0
EDGE_HIGH = 0.01
# The bet is at most bankroll / BANKROLL_DIVISOR. A value of 4 keeps chips
# for a split and a double on each split hand. It also makes the bet smaller
# after losses, and this lowers the risk of ruin.
BANKROLL_DIVISOR = 4

# The engine needs some cards to compute sensible probabilities.
_MIN_CARDS = 8
_EPSILON = 1e-9

_RANK_INDEX = {
    "A": 0, "2": 1, "3": 2, "4": 3, "5": 4, "6": 5, "7": 6, "8": 7, "9": 8,
    "T": 9, "J": 9, "Q": 9, "K": 9, "10": 9,
}

# The bot remembers facts from place_bet for the calls of decide_action.
_STATE = {"decks": DEFAULT_DECKS, "bankroll": None, "bet": None}

# Memo for the states of all hands with two cards. The first use fills it.
_TWO_CARD_STATES = []

# Basic strategy for the tournament rules. Each row has one letter for each
# dealer upcard in the order 2, 3, 4, 5, 6, 7, 8, 9, T, A.
# H = hit, S = stand, D = double or hit, d = double or stand, P = split.
_HARD_ROWS = {
    4: "HHHHHHHHHH", 5: "HHHHHHHHHH", 6: "HHHHHHHHHH", 7: "HHHHHHHHHH",
    8: "HHHHHHHHHH", 9: "HDDDDHHHHH", 10: "DDDDDDDDHH", 11: "DDDDDDDDHH",
    12: "HHSSSHHHHH", 13: "SSSSSHHHHH", 14: "SSSSSHHHHH", 15: "SSSSSHHHHH",
    16: "SSSSSHHHHH",
}
_SOFT_ROWS = {
    12: "HHHHHHHHHH", 13: "HHHDDHHHHH", 14: "HHHDDHHHHH", 15: "HHDDDHHHHH",
    16: "HHDDDHHHHH", 17: "HDDDDHHHHH", 18: "SddddSSHHH",
}
_PAIR_ROWS = {
    0: "PPPPPPPPPH", 1: "PPPPPPHHHH", 2: "PPPPPPHHHH", 3: "HHHPPHHHHH",
    5: "PPPPPHHHHH", 6: "PPPPPPHHHH", 7: "PPPPPPPPHH", 8: "PPPPPSPPSS",
}


def _card_index(card):
    """Return 0 for an ace, 1 to 8 for the ranks 2 to 9, and 9 for a ten."""
    return _RANK_INDEX[str(card)[:-1].upper()]


def _hand_state(indices):
    """Return the total of a hand and a flag that tells if the hand is soft."""
    total = 0
    aces = 0
    for index in indices:
        total += index + 1
        if index == 0:
            aces += 1
    if aces and total + 10 <= 21:
        return total + 10, True
    return total, False


def _add_card(total, soft, index):
    """Return the hand state after one more card."""
    if soft:
        new_total = total + index + 1
        if new_total > 21:
            return new_total - 10, False
        return new_total, True
    if index == 0 and total + 11 <= 21:
        return total + 11, True
    return total + index + 1, False


def _two_card_states():
    """Return a table with the hand state for each pair of card indices."""
    if not _TWO_CARD_STATES:
        table = []
        for first in range(10):
            start = _add_card(0, False, first)
            table.append(
                tuple(_add_card(start[0], start[1], second) for second in range(10))
            )
        # One call adds the full table, so no caller sees a part of it.
        _TWO_CARD_STATES.extend(table)
    return _TWO_CARD_STATES


# ---------------------------------------------------------------------------
# Fallback: basic strategy table
# ---------------------------------------------------------------------------

def basic_strategy_action(hand, dealer_upcard, can_double, can_split):
    """Return the basic strategy action for the tournament rules.

    The function does not use the card history. The bot uses it when the EV
    engine fails. The simulator uses it as a comparison player.
    """
    indices = [_card_index(card) for card in hand]
    column = (_card_index(dealer_upcard) - 1) % 10
    total, soft = _hand_state(indices)
    if total >= 21:
        return "STAND"
    two_cards = len(indices) == 2
    if can_split and two_cards and indices[0] == indices[1]:
        row = _PAIR_ROWS.get(indices[0])
        if row is not None and row[column] == "P":
            return "SPLIT"
    if soft:
        letter = _SOFT_ROWS.get(total, "SSSSSSSSSS")[column]
    else:
        letter = _HARD_ROWS.get(total, "SSSSSSSSSS")[column]
    if letter == "D":
        return "DOUBLE" if can_double and two_cards else "HIT"
    if letter == "d":
        return "DOUBLE" if can_double and two_cards else "STAND"
    return "HIT" if letter == "H" else "STAND"


# ---------------------------------------------------------------------------
# Shoe composition
# ---------------------------------------------------------------------------

def _full_counts(decks):
    """Return the card counts of a new shoe."""
    return [4 * decks] * 9 + [16 * decks]


def _composition(history, decks, known=()):
    """Return the counts of the cards that the bot did not see.

    `known` holds card indices that the bot sees for sure (its hand and the
    dealer upcard). The function removes them also when the history does not
    list them. A history that does not fit the shoe gives a full shoe.
    """
    need = [0] * 10
    for index in known:
        need[index] += 1
    full = _full_counts(decks)
    try:
        seen = [0] * 10
        for card in history:
            seen[_card_index(card)] += 1
        counts = [full[i] - max(seen[i], need[i]) for i in range(10)]
        if min(counts) >= 0 and sum(counts) >= _MIN_CARDS:
            return counts
    except Exception:
        pass
    return [max(full[i] - need[i], 0) for i in range(10)]


def _infer_decks(history, decks_remaining):
    """Return the number of decks in the shoe.

    Before the deal the tournament gives the exact shoe size. The seen cards
    plus the cards in the shoe make the full shoe.
    """
    try:
        cards = len(history) + int(round(float(decks_remaining) * 52))
        decks, rest = divmod(cards, 52)
        if rest == 0 and 1 <= decks <= 16:
            return decks
    except Exception:
        pass
    return DEFAULT_DECKS


# ---------------------------------------------------------------------------
# EV engine
# ---------------------------------------------------------------------------
# The engine draws cards with replacement from a probability list `p`.
# p[0] is the ace probability, p[1] to p[8] are the ranks 2 to 9, and p[9] is
# the probability of a ten. Each table is a list with the hand total as index.
# This makes each state one fast sum over a list slice. The tables are the
# memo of the recursion: each state is computed one time.

def _dealer_tables(p, up=None):
    """Return the dealer result tables for the draw probabilities `p`.

    hard[k][t] is the probability that the dealer ends on 17 + k from the
    hard total t. soft[k][t] is the same for a soft total t. The dealer
    stands on all 17. The missing probability is the dealer bust.

    With an upcard `up` the function computes only the totals that the
    dealer can get from that upcard. This saves time. The other entries
    stay at zero, and the caller must not read them.
    """
    p_ace = p[0]
    p_tail = p[1:]
    hard = []
    soft = []
    if up is None:
        soft_stop, low_hard = 10, range(10, 1, -1)
    elif up == 9:
        soft_stop, low_hard = 16, ()
    elif up == 0:
        soft_stop, low_hard = 11, ()
    else:
        # The upcard has the value up + 1. An ace makes it soft up + 12.
        soft_stop = min(16, up + 11)
        low_hard = list(range(11, up + 2, -1)) + [up + 1]
    for k in range(5):
        h = [0.0] * 32
        s = [0.0] * 22
        h[17 + k] = 1.0
        s[17 + k] = 1.0
        for t in range(16, 11, -1):
            h[t] = sum(map(mul, p, h[t + 1:t + 11]))
        for t in range(16, soft_stop, -1):
            s[t] = sum(map(mul, p, s[t + 1:22] + h[12:t + 1]))
        for t in low_hard:
            if t == 11:
                h[t] = sum(map(mul, p, h[t + 1:t + 11]))
            else:
                h[t] = p_ace * s[t + 11] + sum(map(mul, p_tail, h[t + 2:t + 11]))
        hard.append(h)
        soft.append(s)
    return hard, soft


def _dealer_final(up, p, tables):
    """Return the dealer result list for 17 to 21 and the blackjack chance.

    The hole card and all later cards come from `p`.
    """
    hard, soft = tables
    if up == 0:
        head = p[:9]
        return [sum(map(mul, head, s[12:21])) for s in soft], p[9]
    if up == 9:
        tail = p[1:]
        return [sum(map(mul, tail, h[12:21])) for h in hard], p[0]
    return [h[up + 1] for h in hard], 0.0


def _stand_values(final, blackjack):
    """Return the EV of a stand for each total from 0 to 31.

    A total above 21 loses one unit. A dealer blackjack wins against each
    total, because the dealer does not look at the hole card first.
    """
    made = sum(final)
    bust = 1.0 - made - blackjack
    values = [bust - made - blackjack] * 17
    below = 0.0
    for chance in final:
        above = made - below - chance
        values.append(bust + below - above - blackjack)
        below += chance
    values.extend([-1.0] * 10)
    return values


def _player_tables(p, stand, lowest_hard=4, with_double=True):
    """Return the best-play tables and the double tables.

    best_hard[t] and best_soft[t] hold the better value of stand and hit.
    A total of 21 ends the hand, as in the tournament.
    double_hard[t] and double_soft[t] hold the value of a double (two units).

    With `lowest_hard` of 11 or more the function computes only the hard
    totals from that value up. This saves time. The other tables are then
    None. Without `with_double` the double tables are None.
    """
    p_ace = p[0]
    p_tail = p[1:]
    best_hard = stand[:]
    for t in range(20, max(10, lowest_hard - 1), -1):
        hit = sum(map(mul, p, best_hard[t + 1:t + 11]))
        if hit > best_hard[t]:
            best_hard[t] = hit
    if lowest_hard >= 11:
        return best_hard, None, None, None
    best_soft = stand[:22]
    for t in range(20, 11, -1):
        hit = sum(map(mul, p, best_soft[t + 1:22] + best_hard[12:t + 1]))
        if hit > best_soft[t]:
            best_soft[t] = hit
    for t in range(10, 3, -1):
        hit = p_ace * best_soft[t + 11] + sum(
            map(mul, p_tail, best_hard[t + 2:t + 11])
        )
        if hit > best_hard[t]:
            best_hard[t] = hit
    if not with_double:
        return best_hard, best_soft, None, None
    double_hard = [-2.0] * 22
    for t in range(20, 10, -1):
        double_hard[t] = 2.0 * sum(map(mul, p, stand[t + 1:t + 11]))
    for t in range(10, 3, -1):
        double_hard[t] = 2.0 * (
            p_ace * stand[t + 11] + sum(map(mul, p_tail, stand[t + 2:t + 11]))
        )
    double_soft = [-2.0] * 22
    for t in range(20, 11, -1):
        double_soft[t] = 2.0 * sum(map(mul, p, stand[t + 1:22] + stand[12:t + 1]))
    return best_hard, best_soft, double_hard, double_soft


def _solve(p, up, lowest_hard=4, with_double=True):
    """Return all tables for one dealer upcard and one probability list.

    `lowest_hard` and `with_double` limit the work, as in `_player_tables`.
    A `lowest_hard` of 21 or more gives no player tables.
    """
    tables = _dealer_tables(p, up)
    final, blackjack = _dealer_final(up, p, tables)
    stand = _stand_values(final, blackjack)
    if lowest_hard >= 21:
        return (stand, None, None, None, None, tables)
    return (stand,) + _player_tables(p, stand, lowest_hard, with_double) + (tables,)


def _split_hand_value(pair, card, solution, double_after_split):
    """Return the EV of one split hand that holds `pair` and `card`."""
    stand, best_hard, best_soft, double_hard, double_soft = solution[:5]
    total, soft = _two_card_states()[pair][card]
    if pair == 0 or total == 21:
        # Split aces get one card. A total of 21 ends the hand.
        return stand[total]
    if soft:
        value = best_soft[total]
        if double_after_split and double_soft[total] > value:
            value = double_soft[total]
    else:
        value = best_hard[total]
        if double_after_split and double_hard[total] > value:
            value = double_hard[total]
    return value


def _action_values(hand_indices, up, counts, can_double, can_split,
                   double_after_split=True):
    """Return a dictionary with the EV of each legal action.

    The first card that the player or the dealer draws comes from the exact
    remaining cards. Later cards come with replacement from the cards that
    remain after that first card.
    """
    cards_left = sum(counts)
    total, soft = _hand_state(hand_indices)
    pair = len(hand_indices) == 2 and hand_indices[0] == hand_indices[1]
    do_double = can_double and len(hand_indices) == 2
    do_split = can_split and pair

    final_exact = [0.0] * 5
    blackjack_exact = 0.0
    hit = 0.0
    double = 0.0
    split = 0.0
    for card in range(10):
        count = counts[card]
        if count <= 0:
            continue
        chance = count / cards_left
        scale = 1.0 / (cards_left - 1)
        p = [n * scale for n in counts]
        p[card] = (count - 1) * scale
        # The engine computes only the tables that this card needs.
        new_total, new_soft = _add_card(total, soft, card)
        if do_split:
            solution = _solve(p, up)
        elif new_total >= 21 or (not new_soft and new_total >= 11):
            solution = _solve(p, up, new_total, False)
        else:
            solution = _solve(p, up, 4, False)
        stand, best_hard, best_soft = solution[0], solution[1], solution[2]
        hard_table, soft_table = solution[5]

        # Dealer result when this card is the hole card.
        if (up == 0 and card == 9) or (up == 9 and card == 0):
            blackjack_exact += chance
        else:
            if up == 0:
                source, state = soft_table, 12 + card
            elif card == 0:
                source, state = soft_table, up + 12
            else:
                source, state = hard_table, up + card + 2
            for k in range(5):
                final_exact[k] += chance * source[k][state]

        # Player result when the player draws this card.
        if new_total >= 21:
            hit += chance * stand[new_total]
        elif new_soft:
            hit += chance * best_soft[new_total]
        else:
            hit += chance * best_hard[new_total]
        if do_double:
            double += chance * 2.0 * stand[new_total]
        if do_split:
            split += chance * 2.0 * _split_hand_value(
                hand_indices[0], card, solution, double_after_split
            )

    values = {
        "STAND": _stand_values(final_exact, blackjack_exact)[total],
        "HIT": hit,
    }
    if do_double:
        values["DOUBLE"] = double
    if do_split:
        values["SPLIT"] = split
    return values


def _round_edge(counts):
    """Return the EV of the next round for a bet of one unit.

    The function uses the exact chance of each dealer upcard and of each
    player start hand. All later cards come with replacement from the cards
    that remain after the upcard.
    """
    cards_left = sum(counts)
    states = _two_card_states()
    edge = 0.0
    for up in range(10):
        if counts[up] <= 0:
            continue
        up_chance = counts[up] / cards_left
        left = counts[:]
        left[up] -= 1
        n = cards_left - 1
        p = [c / n for c in left]
        solution = _solve(p, up)
        stand, best_hard, best_soft, double_hard, double_soft = solution[:5]
        pairs_norm = 1.0 / (n * (n - 1))
        value = 0.0
        for first in range(10):
            if left[first] <= 0:
                continue
            for second in range(first, 10):
                if first == second:
                    weight = left[first] * (left[first] - 1) * pairs_norm
                else:
                    weight = 2.0 * left[first] * left[second] * pairs_norm
                if weight <= 0.0:
                    continue
                if first == 0 and second == 9:
                    # Player blackjack. A dealer blackjack makes a push.
                    if up == 0:
                        dealer_bj = (left[9] - 1) / (n - 2)
                    elif up == 9:
                        dealer_bj = (left[0] - 1) / (n - 2)
                    else:
                        dealer_bj = 0.0
                    value += weight * 1.5 * (1.0 - dealer_bj)
                    continue
                total, soft = states[first][second]
                if soft:
                    best = max(best_soft[total], double_soft[total])
                else:
                    best = max(best_hard[total], double_hard[total])
                if first == second:
                    # Value of a split: two hands that start with this card.
                    split = 0.0
                    for card in range(10):
                        chance = p[card]
                        if chance <= 0.0:
                            continue
                        total, soft = states[first][card]
                        if first == 0 or total == 21:
                            hand_value = stand[total]
                        elif soft:
                            hand_value = max(best_soft[total], double_soft[total])
                        else:
                            hand_value = max(best_hard[total], double_hard[total])
                        split += chance * hand_value
                    split *= 2.0
                    if split > best:
                        best = split
                value += weight * best
        edge += up_chance * value
    return edge


# ---------------------------------------------------------------------------
# Tournament interface
# ---------------------------------------------------------------------------

def _bet_for_edge(edge, bankroll):
    """Return the bet for an estimated edge and the current bankroll."""
    limit = min(MAX_BET, bankroll)
    if limit <= MIN_BET:
        return MIN_BET
    if edge <= EDGE_LOW:
        return MIN_BET
    if edge >= EDGE_HIGH:
        bet = MAX_BET
    else:
        share = (edge - EDGE_LOW) / (EDGE_HIGH - EDGE_LOW)
        bet = MIN_BET + share * (MAX_BET - MIN_BET)
    bet = min(bet, bankroll / BANKROLL_DIVISOR, limit)
    return max(MIN_BET, int(bet))


def place_bet(bankroll, history, decks_remaining):
    """Return the bet for the next round.

    The bet is the minimum when the remaining cards favor the dealer. The
    bet grows when the remaining cards favor the player.
    """
    try:
        bankroll = int(bankroll)
        decks = _infer_decks(history, decks_remaining)
        _STATE["decks"] = decks
        counts = _composition(history, decks)
        bet = _bet_for_edge(_round_edge(counts), bankroll)
        _STATE["bankroll"] = bankroll
        _STATE["bet"] = bet
        return bet
    except Exception:
        _STATE["bankroll"] = None
        _STATE["bet"] = None
        return MIN_BET


def _can_double_after_split():
    """Tell if the chips permit a double after a split."""
    bankroll = _STATE.get("bankroll")
    bet = _STATE.get("bet")
    if not isinstance(bankroll, int) or not isinstance(bet, int) or bet <= 0:
        return True
    return bankroll - 2 * bet >= bet


def decide_action(hand, dealer_upcard, history, can_double, can_split):
    """Return "HIT", "STAND", "DOUBLE" or "SPLIT" for the current hand.

    The bot never returns an action that the flags do not permit.
    """
    try:
        indices = [_card_index(card) for card in hand]
        up = _card_index(dealer_upcard)
        total, _ = _hand_state(indices)
        if not indices or total >= 21:
            return "STAND"
        counts = _composition(history, _STATE.get("decks") or DEFAULT_DECKS,
                              indices + [up])
        values = _action_values(
            indices, up, counts, bool(can_double), bool(can_split),
            _can_double_after_split(),
        )
        # On equal values the bot takes the action with less risk.
        best_action = "STAND"
        best_value = values["STAND"]
        for action in ("HIT", "DOUBLE", "SPLIT"):
            value = values.get(action)
            if value is not None and value > best_value + _EPSILON:
                best_action = action
                best_value = value
        return best_action
    except Exception:
        pass
    try:
        return basic_strategy_action(
            hand, dealer_upcard, bool(can_double), bool(can_split)
        )
    except Exception:
        return "STAND"
