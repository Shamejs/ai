"""Taktiskais 15x15 five-in-a-row bots ar Swap2 atklatni."""

import time
import importlib.util
from pathlib import Path

BOT_NAME: str = "Karla TicTacToe5"

SIZE = 15
EMPTY = "_"
X = "X"
O = "O"
DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def _copy_board(board):
    return [row[:] for row in board]


def _inside(row, col):
    return 0 <= row < SIZE and 0 <= col < SIZE


def _validate_board(board):
    if not isinstance(board, list) or len(board) != SIZE:
        raise ValueError("board must be a 15x15 list")
    for row in board:
        if not isinstance(row, list) or len(row) != SIZE:
            raise ValueError("board must be a 15x15 list")
        if any(cell not in (EMPTY, X, O) for cell in row):
            raise ValueError("board cells must be '_', 'X', or 'O'")


def _winning_moves(board, player):
    moves = []
    for row in range(SIZE):
        for col in range(SIZE):
            if board[row][col] != EMPTY:
                continue
            won = False
            for dr, dc in DIRECTIONS:
                count = 1
                for sign in (-1, 1):
                    r = row + sign * dr
                    c = col + sign * dc
                    while _inside(r, c) and board[r][c] == player:
                        count += 1
                        r += sign * dr
                        c += sign * dc
                if count >= 5:
                    won = True
                    break
            if won:
                moves.append((row, col))
    return moves


def _candidate_moves(board):
    occupied = [(r, c) for r in range(SIZE) for c in range(SIZE)
                if board[r][c] != EMPTY]
    if not occupied:
        return [(7, 7)]

    candidates = set()
    for row, col in occupied:
        for r in range(max(0, row - 2), min(SIZE, row + 3)):
            for c in range(max(0, col - 2), min(SIZE, col + 3)):
                if board[r][c] == EMPTY:
                    candidates.add((r, c))

    return list(candidates) if candidates else [
        (r, c) for r in range(SIZE) for c in range(SIZE)
        if board[r][c] == EMPTY
    ]


def _other(player):
    return O if player == X else X


def _is_winning_move(board, row, col, player):
    for dr, dc in DIRECTIONS:
        count = 1
        for sign in (-1, 1):
            r = row + sign * dr
            c = col + sign * dc
            while _inside(r, c) and board[r][c] == player:
                count += 1
                r += sign * dr
                c += sign * dc
        if count >= 5:
            return True
    return False


def _line_window_score(board, row, col, player):
    opponent = _other(player)
    score = 0
    weights = (0, 2, 24, 220, 2200, 100000)

    for dr, dc in DIRECTIONS:
        for offset in range(5):
            sr = row - offset * dr
            sc = col - offset * dc
            er = sr + 4 * dr
            ec = sc + 4 * dc
            if not (_inside(sr, sc) and _inside(er, ec)):
                continue

            own = 0
            enemy = 0
            for step in range(5):
                r = sr + step * dr
                c = sc + step * dc
                if (r, c) == (row, col):
                    own += 1
                elif board[r][c] == player:
                    own += 1
                elif board[r][c] == opponent:
                    enemy += 1

            if enemy == 0:
                score += weights[own]
            elif own == 0:
                score -= weights[enemy] // 2

    return score


def _move_rank(board, row, col, player):
    work = _copy_board(board)
    work[row][col] = player
    score = _line_window_score(work, row, col, player)
    score += 18 - abs(row - 7) - abs(col - 7)
    return score


def _fork_moves(board, player):
    forks = []
    for row, col in _candidate_moves(board):
        work = _copy_board(board)
        work[row][col] = player
        threats = _winning_moves(work, player)
        if len(threats) >= 2:
            forks.append((row, col))
    return forks


def _evaluate(board, player):
    opponent = _other(player)
    own_wins = _winning_moves(board, player)
    opponent_wins = _winning_moves(board, opponent)
    if own_wins:
        return 10_000_000
    if opponent_wins:
        return -10_000_000

    own_ranked = [
        _move_rank(board, row, col, player)
        for row, col in _candidate_moves(board)
    ]
    opponent_ranked = [
        _move_rank(board, row, col, opponent)
        for row, col in _candidate_moves(board)
    ]
    own_score = sum(sorted(own_ranked, reverse=True)[:6])
    opponent_score = sum(sorted(opponent_ranked, reverse=True)[:6])
    own_forks = len(_fork_moves(board, player))
    opponent_forks = len(_fork_moves(board, opponent))
    return own_score - opponent_score + own_forks * 50_000 - opponent_forks * 55_000


def _ordered_moves(board, player, limit=14):
    opponent = _other(player)
    own_wins = _winning_moves(board, player)
    if own_wins:
        return own_wins[:limit]

    opponent_wins = _winning_moves(board, opponent)
    forced = set(opponent_wins)
    ranked = []
    for row, col in _candidate_moves(board):
        if (row, col) in forced:
            score = 10_000_000
        else:
            score = _move_rank(board, row, col, player)
            work = _copy_board(board)
            work[row][col] = player
            if len(_winning_moves(work, player)) >= 2:
                score += 500_000
        ranked.append((score, row, col))
    ranked.sort(key=lambda item: (item[0], -abs(item[1] - 7) - abs(item[2] - 7)),
                reverse=True)
    moves = [(row, col) for _, row, col in ranked[:limit]]
    for row, col in opponent_wins:
        if (row, col) not in moves:
            moves.insert(0, (row, col))
    return moves


def _negamax(board, player, depth, alpha, beta, deadline):
    if time.perf_counter() >= deadline:
        raise TimeoutError

    opponent = _other(player)
    own_wins = _winning_moves(board, player)
    if own_wins:
        return 10_000_000
    opponent_wins = _winning_moves(board, opponent)
    if len(opponent_wins) >= 2:
        return -9_000_000
    if depth <= 0:
        return _evaluate(board, player)

    moves = _ordered_moves(board, player)
    if not moves:
        return 0

    best = -20_000_000
    for row, col in moves:
        board[row][col] = player
        if len(_winning_moves(board, player)) and board[row][col] == player:
            score = 10_000_000
        else:
            score = -_negamax(board, opponent, depth - 1, -beta, -alpha, deadline)
        board[row][col] = EMPTY

        if score > best:
            best = score
        if score > alpha:
            alpha = score
        if alpha >= beta:
            break
    return best


def get_move(board, player):
    """Izvelas uzvaru, bloks pretinieka uzvaru vai spēcigako poziciju."""
    if player not in (X, O):
        raise ValueError("player must be 'X' or 'O'")
    _validate_board(board)

    winning = _winning_moves(board, player)
    if winning:
        return winning[0]

    blocking = _winning_moves(board, _other(player))
    if blocking:
        if len(blocking) == 1:
            return blocking[0]

    candidates = _candidate_moves(board)
    if not candidates:
        raise ValueError("No legal moves remain")

    ranked = [(_move_rank(board, r, c, player), r, c) for r, c in candidates]
    ranked.sort(key=lambda item: (item[0], -abs(item[1] - 7) - abs(item[2] - 7)), reverse=True)
    fallback = ranked[0][1], ranked[0][2]

    work = _copy_board(board)
    deadline = time.perf_counter() + 0.82
    best_move = fallback
    root_moves = _ordered_moves(work, player, 12)
    if not root_moves:
        return fallback

    for depth in range(1, 5):
        depth_best = fallback
        depth_score = -20_000_000
        alpha = -20_000_000
        try:
            for row, col in root_moves:
                if time.perf_counter() >= deadline:
                    raise TimeoutError
                work[row][col] = player
                if _is_winning_move(work, row, col, player):
                    score = 10_000_000
                else:
                    score = -_negamax(work, _other(player), depth - 1,
                                      -20_000_000, -alpha, deadline)
                work[row][col] = EMPTY

                if score > depth_score:
                    depth_score = score
                    depth_best = (row, col)
                if score > alpha:
                    alpha = score
        except TimeoutError:
            break
        best_move = depth_best
        if depth_score >= 9_000_000:
            break

    return best_move


def swap2_propose(board):
    """Atgriež iesaku: divas X figūras un viena O centrā ap laukuma vidu."""
    _validate_board(board)
    preferred = [(7, 7), (7, 8), (8, 7), (6, 7), (7, 6),
                 (8, 8), (6, 6), (6, 8), (8, 6)]
    free = [(r, c) for r, c in preferred if 0 <= r < SIZE and 0 <= c < SIZE
            and board[r][c] == EMPTY]
    if len(free) < 3:
        free.extend((r, c) for r in range(SIZE) for c in range(SIZE)
                    if board[r][c] == EMPTY and (r, c) not in free)
    free = free[:3]
    if len(free) != 3:
        return []
    return [(free[0][0], free[0][1], X),
            (free[1][0], free[1][1], X),
            (free[2][0], free[2][1], O)]


def _position_score(board, player):
    stones = [(r, c) for r in range(SIZE) for c in range(SIZE)
              if board[r][c] == player]
    if not stones:
        return 0

    score = 0
    for r, c in stones:
        score += _line_window_score(board, r, c, player)
        score += 8 - abs(r - 7) - abs(c - 7)
    return score


def swap2_respond(board):
    """Izvelas spēcigako krāsu vai piesprauž otrajam solim divas figūras."""
    _validate_board(board)
    x_moves = _winning_moves(board, X)
    o_moves = _winning_moves(board, O)
    if x_moves and not o_moves:
        return {"action": "TAKE_X"}
    if o_moves and not x_moves:
        return {"action": "TAKE_O"}

    x_score = _position_score(board, X)
    o_score = _position_score(board, O)
    difference = abs(x_score - o_score)
    if difference >= 120:
        return {"action": "TAKE_X"} if x_score > o_score else {"action": "TAKE_O"}

    candidates = _candidate_moves(board)
    if len(candidates) < 2:
        return {"action": "TAKE_X"} if x_score >= o_score else {"action": "TAKE_O"}

    ranked = [
        (_move_rank(board, r, c, X) + _move_rank(board, r, c, O), r, c)
        for r, c in candidates
    ]
    ranked.sort(key=lambda item: (item[0], -abs(item[1] - 7) - abs(item[2] - 7)),
                reverse=True)

    best_pair = None
    best_balance = 10_000_000
    for x_index in range(min(8, len(ranked))):
        x_row, x_col = ranked[x_index][1], ranked[x_index][2]
        work = _copy_board(board)
        work[x_row][x_col] = X
        for o_index in range(min(8, len(ranked))):
            o_row, o_col = ranked[o_index][1], ranked[o_index][2]
            if (o_row, o_col) == (x_row, x_col):
                continue
            work[o_row][o_col] = O
            balance = abs(_position_score(work, X) - _position_score(work, O))
            if balance < best_balance:
                best_balance = balance
                best_pair = ((x_row, x_col), (o_row, o_col))
            work[o_row][o_col] = EMPTY

    if best_pair is None:
        candidates.sort(key=lambda p: (abs(p[0] - 7) + abs(p[1] - 7), p[0], p[1]))
        x_move = candidates[0]
        o_move = candidates[1]
    else:
        x_move, o_move = best_pair
    return {
        "action": "PLACE_TWO",
        "moves": [(x_move[0], x_move[1], X),
                  (o_move[0], o_move[1], O)],
    }


def swap2_final_choice(board):
    """Pēc PLACE_TWO izvelas krāsu ar spēcīgako poziciju."""
    _validate_board(board)
    x_moves = _winning_moves(board, X)
    o_moves = _winning_moves(board, O)
    if x_moves and not o_moves:
        return X
    if o_moves and not x_moves:
        return O

    x_score = _position_score(board, X)
    o_score = _position_score(board, O)
    return X if x_score >= o_score else O


def _load_strong_engine():
    engine_path = Path(__file__).resolve().parent.parent / "Test4" / "bot.py"
    if not engine_path.is_file():
        return None
    try:
        spec = importlib.util.spec_from_file_location("_karlis_strong_engine", engine_path)
        engine = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(engine)
        return engine
    except Exception:
        return None


_strong_engine = _load_strong_engine()
if _strong_engine is not None:
    get_move = _strong_engine.get_move
    swap2_propose = _strong_engine.swap2_propose
    swap2_respond = _strong_engine.swap2_respond
    swap2_final_choice = _strong_engine.swap2_final_choice