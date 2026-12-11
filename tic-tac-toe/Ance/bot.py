"""Tactical 15x15 Tic-Tac-Toe bot with Swap2 support."""

BOT_NAME = "Einšteins"

SIZE = 15
EMPTY = "_"
X = "X"
O = "O"
DIRECTIONS = ((0, 1), (1, 0), (1, 1), (1, -1))


def _other(player: str) -> str:
    return O if player == X else X


def _is_winning_move(board: list[list[str]], row: int, col: int, player: str) -> bool:
    for dr, dc in DIRECTIONS:
        count = 1
        for sign in (-1, 1):
            r = row + sign * dr
            c = col + sign * dc
            while 0 <= r < SIZE and 0 <= c < SIZE and board[r][c] == player:
                count += 1
                r += sign * dr
                c += sign * dc
        if count >= 5:
            return True
    return False


def _winning_moves(board: list[list[str]], player: str) -> list[tuple[int, int]]:
    moves = []
    for row in range(SIZE):
        for col in range(SIZE):
            if board[row][col] == EMPTY and _is_winning_move(
                board, row, col, player
            ):
                moves.append((row, col))
    return moves


def _candidate_moves(board: list[list[str]]) -> list[tuple[int, int]]:
    occupied = [
        (row, col)
        for row in range(SIZE)
        for col in range(SIZE)
        if board[row][col] != EMPTY
    ]
    if not occupied:
        return [(7, 7)]

    candidates = set()
    for row, col in occupied:
        for r in range(max(0, row - 2), min(SIZE, row + 3)):
            for c in range(max(0, col - 2), min(SIZE, col + 3)):
                if board[r][c] == EMPTY:
                    candidates.add((r, c))
    return list(candidates)


def _move_score(
    board: list[list[str]], row: int, col: int, player: str
) -> int:
    opponent = _other(player)
    score = 0

    for dr, dc in DIRECTIONS:
        for offset in range(5):
            start_row = row - offset * dr
            start_col = col - offset * dc
            end_row = start_row + 4 * dr
            end_col = start_col + 4 * dc
            if not (
                0 <= start_row < SIZE
                and 0 <= start_col < SIZE
                and 0 <= end_row < SIZE
                and 0 <= end_col < SIZE
            ):
                continue

            own = 0
            opponent_count = 0
            for step in range(5):
                r = start_row + step * dr
                c = start_col + step * dc
                if (r, c) == (row, col):
                    own += 1
                elif board[r][c] == player:
                    own += 1
                elif board[r][c] == opponent:
                    opponent_count += 1

            if opponent_count == 0:
                score += (0, 2, 18, 220, 12_000, 1_000_000)[own]
            elif own == 1:
                score += (0, 0, 90, 880, 5000)[
                    min(opponent_count, 4)
                ]

    score += 14 - abs(row - 7) - abs(col - 7)
    return score


def _rank_moves(
    board: list[list[str]], player: str
) -> list[tuple[int, int, int]]:
    ranked = [
        (_move_score(board, row, col, player), row, col)
        for row, col in _candidate_moves(board)
    ]
    ranked.sort(
        key=lambda item: (
            item[0],
            -abs(item[1] - 7) - abs(item[2] - 7),
        ),
        reverse=True,
    )
    return ranked


def get_move(board: list[list[str]], player: str) -> tuple[int, int]:
    """Return a winning move, an urgent block, or the strongest candidate move."""
    wins = _winning_moves(board, player)
    if wins:
        return wins[0]

    blocks = _winning_moves(board, _other(player))
    if blocks:
        return blocks[0]

    ranked = _rank_moves(board, player)
    if ranked:
        _, row, col = ranked[0]
        return row, col

    for row in range(SIZE):
        for col in range(SIZE):
            if board[row][col] == EMPTY:
                return row, col
    raise ValueError("No legal moves remain")


def swap2_propose(board: list[list[str]]) -> list[tuple[int, int, str]]:
    """Propose two X stones and one O stone around the center."""
    return [(7, 7, X), (7, 8, X), (8, 7, O)]


def swap2_respond(board: list[list[str]]) -> dict:
    """Take a clearly stronger color, otherwise offer a balanced PLACE_TWO."""
    x_ranked = _rank_moves(board, X)
    o_ranked = _rank_moves(board, O)

    x_strength = x_ranked[0][0] if x_ranked else 0
    o_strength = o_ranked[0][0] if o_ranked else 0
    if abs(x_strength - o_strength) > max(100, max(x_strength, o_strength) // 4):
        return {"action": "TAKE_X" if x_strength > o_strength else "TAKE_O"}

    if not x_ranked or not o_ranked:
        return {"action": "TAKE_X" if x_strength >= o_strength else "TAKE_O"}

    x_move = (x_ranked[0][1], x_ranked[0][2])
    o_move = next(
        (
            (row, col)
            for _, row, col in o_ranked
            if (row, col) != x_move
            and board[row][col] == EMPTY
        ),
        None,
    )
    if o_move is None:
        return {"action": "TAKE_X" if x_strength >= o_strength else "TAKE_O"}

    return {
        "action": "PLACE_TWO",
        "moves": [(x_move[0], x_move[1], X), (o_move[0], o_move[1], O)],
    }


def swap2_final_choice(board: list[list[str]]) -> str:
    """Choose the color with the stronger continuation."""
    x_ranked = _rank_moves(board, X)
    o_ranked = _rank_moves(board, O)
    x_strength = x_ranked[0][0] if x_ranked else 0
    o_strength = o_ranked[0][0] if o_ranked else 0
    return X if x_strength >= o_strength else O
