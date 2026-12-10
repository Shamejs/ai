"""Five-in-a-row bot for a 15 x 15 board with the Swap2 opening.

The bot keeps a threat score for each empty cell and for each player.
It updates these scores after each stone, so the search stays fast.
The search is an alpha-beta search with iterative deepening.
A separate search looks for a win with continuous fours.

The bot never changes the input board. It copies the board first.
Each call has a time budget that is less than half of the 1.0 s limit.
An error in the search gives a simple legal move, not a lost game.

The module uses only the Python standard library.
The module does no work on import. It builds its tables on the first call.
"""

import random
import time

BOT_NAME = "Zans"

_SIZE = 15
_NCELL = _SIZE * _SIZE
_EMPTY = "_"

# The tournament limit is 1.0 s for each call.
# The bot uses less than half of it, because the other machine can be slower.
_TIME_BUDGET = 0.45
_SWAP_BUDGET = 0.40
# O moves next after the opening, and the search value favors the side to
# move. Test games showed that O is the better color only above this value.
_TAKE_O_VALUE = 22000

# Bit fields of a cell score. One cell has four line directions.
# Each direction adds one value to the score of the cell.
# Bits 0-11 hold the move order value of the small patterns.
# Bits 12-23 hold the position value of the small patterns.
# The fields above count the strong patterns.
_SHIFT = 12
_OPEN3 = 1 << 24   # The stone makes a three that can become an open four.
_FOUR = 1 << 26    # The stone makes a four with one winning cell.
_OPEN4 = 1 << 29   # The stone makes a four with two or more winning cells.
_FIVE = 1 << 32    # The stone makes five or more in a row.
_FOUR2 = 2 * _FOUR
_FOUR3 = _FOUR + _OPEN3
_OPEN3X2 = 2 * _OPEN3
_THREE_MADE = 500 << _SHIFT  # The stone makes a three of some kind or more.

_WIN = 10 ** 9
_WIN_BOUND = _WIN - 1000
_INF = 2 * _WIN
_MAX_PLY = 60
_QUIET_LIMIT = -8

# Search widths: the number of candidate moves at the root and in the tree.
_ROOT_WIDTH = 14
_TREE_WIDTH = 9
_FOUR_PLY = 2         # The search for continuous fours runs up to this ply.
_FOUR_NODES = 300     # The node limit of one such search in the tree.
_LATE_FROM = 4        # Moves from this index get a reduced search first.
_TABLE_LIMIT = 150000

# Move order bonus for the strong patterns of the side to move.
# The index is 4 * (number of fours) + (number of open threes).
_ORDER_MINE = (0, 9000, 60000, 60000, 2500, 80000, 80000, 80000)
# Move order bonus for a block of the strong patterns of the opponent.
_ORDER_THEIRS = (0, 6000, 50000, 50000, 1200, 70000, 70000, 70000)

_clock = time.perf_counter

# Pattern levels for one line after a player puts a stone on the center cell.
_L_NONE, _L_ONE_S, _L_ONE, _L_TWO_S, _L_TWO, _L_THREE_S, _L_THREE, _L_FOUR, \
    _L_FOUR_O, _L_FIVE = range(10)

# Module tables. The function _init fills them on the first call.
_READY = False
_GEO = []          # For each cell: four tuples that describe its lines.
_EMPTY_LINES = []  # The bit codes of all lines on an empty board.
_CENTRAL = []      # A small bonus for cells near the center.
_ZOBRIST = []      # Random numbers for the position hash.
_PATTERN = []      # Window code -> (score for X, score for O).
_INTERN = {}
_LEVEL_MEMO = {}
_TABLE = {}        # Search results. The bot keeps them between calls.
_ZERO = (0, 0)
_CELLS = tuple(range(_NCELL))
_STATS = {"depth": 0, "nodes": 0}  # Facts about the last search, for tests.


class _Timeout(Exception):
    """The search raises this error when the time budget ends."""


def _init():
    """Build the geometry tables. This function runs one time."""
    global _READY
    if _READY:
        return
    line_of = [[0] * _NCELL for _ in range(4)]
    pos_of = [[0] * _NCELL for _ in range(4)]
    length = {}
    for r in range(_SIZE):
        for c in range(_SIZE):
            cell = r * _SIZE + c
            specs = (
                (r, c),
                (_SIZE + c, r),
                (2 * _SIZE + r - c + _SIZE - 1, min(r, c)),
                (4 * _SIZE - 1 + r + c, min(r, _SIZE - 1 - c)),
            )
            for d in range(4):
                line, pos = specs[d]
                line_of[d][cell] = line
                pos_of[d][cell] = pos
                length[line] = max(length.get(line, 0), pos + 1)

    # Each cell uses two bits in the code of its line.
    # Code 0 is empty, 1 is X, 2 is O and 3 is outside the board.
    # Four border cells stand on each side of a line.
    lines = [0] * (6 * _SIZE - 2)
    for line, n in length.items():
        code = 0xFF
        for p in range(n, n + 4):
            code |= 3 << (2 * (p + 4))
        lines[line] = code

    steps = ((0, 1), (1, 0), (1, 1), (1, -1))
    geo = []
    for r in range(_SIZE):
        for c in range(_SIZE):
            cell = r * _SIZE + c
            entry = []
            for d in range(4):
                dr, dc = steps[d]
                neighbors = []
                for k in (-4, -3, -2, -1, 1, 2, 3, 4):
                    rr, cc = r + dr * k, c + dc * k
                    if 0 <= rr < _SIZE and 0 <= cc < _SIZE:
                        nb = rr * _SIZE + cc
                        neighbors.append((nb, 2 * pos_of[d][nb], d * _NCELL + nb))
                pos = pos_of[d][cell]
                entry.append((
                    line_of[d][cell],
                    2 * (pos + 4),
                    d * _NCELL + cell,
                    2 * pos,
                    tuple(neighbors),
                ))
            geo.append(tuple(entry))

    rng = random.Random(20261203)
    zobrist = [
        [0] * _NCELL,
        [rng.getrandbits(62) for _ in range(_NCELL)],
        [rng.getrandbits(62) for _ in range(_NCELL)],
    ]
    central = [
        _SIZE - 1 - abs(cell // _SIZE - 7) - abs(cell % _SIZE - 7)
        for cell in range(_NCELL)
    ]

    _GEO[:] = geo
    _EMPTY_LINES[:] = lines
    _CENTRAL[:] = central
    _ZOBRIST[:] = zobrist
    _PATTERN[:] = [None] * (1 << 18)
    _INTERN[_ZERO] = _ZERO
    _READY = True


def _window_level(window):
    """Classify a window of nine cells for the player who owns the center.

    The window uses 0 for empty, 1 for an own stone and 2 for a blocked cell.
    The result is a pair: the pattern level and the number of ways to the
    next level.
    """
    found = _LEVEL_MEMO.get(window)
    if found is not None:
        return found
    run = 1
    i = 3
    while i >= 0 and window[i] == 1:
        run += 1
        i -= 1
    i = 5
    while i <= 8 and window[i] == 1:
        run += 1
        i += 1
    if run >= 5:
        result = (_L_FIVE, 0)
    else:
        counts = [0] * 10
        for i in range(9):
            if window[i] == 0:
                child = _window_level(window[:i] + (1,) + window[i + 1:])
                counts[child[0]] += 1
        if counts[_L_FIVE] >= 2:
            result = (_L_FOUR_O, counts[_L_FIVE])
        elif counts[_L_FIVE] == 1:
            result = (_L_FOUR, 1)
        elif counts[_L_FOUR_O]:
            result = (_L_THREE, counts[_L_FOUR_O])
        elif counts[_L_FOUR]:
            result = (_L_THREE_S, counts[_L_FOUR])
        elif counts[_L_THREE]:
            result = (_L_TWO, counts[_L_THREE])
        elif counts[_L_THREE_S]:
            result = (_L_TWO_S, counts[_L_THREE_S])
        elif counts[_L_TWO]:
            result = (_L_ONE, counts[_L_TWO])
        elif counts[_L_TWO_S]:
            result = (_L_ONE_S, counts[_L_TWO_S])
        else:
            result = (_L_NONE, 0)
    _LEVEL_MEMO[window] = result
    return result


def _level_value(level, ways):
    """Return the packed cell score of one line pattern."""
    if level == _L_FIVE:
        return _FIVE
    if level == _L_FOUR_O:
        return _OPEN4
    if level == _L_FOUR:
        return _FOUR
    if level == _L_THREE:
        return _OPEN3 + 400 * min(ways, 2)
    if level == _L_THREE_S:
        ways = min(ways, 3)
        return ((500 + 100 * ways) << _SHIFT) + 350 + 50 * ways
    if level == _L_TWO:
        ways = min(ways, 4)
        return ((60 + 30 * ways) << _SHIFT) + 200 + 60 * ways
    if level == _L_TWO_S:
        ways = min(ways, 3)
        return ((10 + 10 * ways) << _SHIFT) + 30 + 10 * ways
    return 0


def _fill_pattern(key):
    """Compute the table entry for one window code and store it."""
    view_x = []
    view_o = []
    for i in range(9):
        code = (key >> (2 * i)) & 3
        if code == 0:
            view_x.append(0)
            view_o.append(0)
        elif code == 1:
            view_x.append(1)
            view_o.append(2)
        elif code == 2:
            view_x.append(2)
            view_o.append(1)
        else:
            view_x.append(2)
            view_o.append(2)
    view_x[4] = 1
    view_o[4] = 1
    entry = (
        _level_value(*_window_level(tuple(view_x))),
        _level_value(*_window_level(tuple(view_o))),
    )
    entry = _INTERN.setdefault(entry, entry)
    _PATTERN[key] = entry
    return entry


class _Engine:
    """The board state with cell scores, and the search on this state."""

    __slots__ = (
        "board", "lines", "pv", "sx", "so", "score", "hash", "deadline",
        "nodes", "stop", "four_failed", "four_left",
    )

    def __init__(self, cells):
        self.board = list(cells)
        self.lines = list(_EMPTY_LINES)
        self.pv = [_ZERO] * (4 * _NCELL)
        self.sx = [0] * _NCELL
        self.so = [0] * _NCELL
        self.score = (None, self.sx, self.so)
        self.hash = 0
        self.deadline = 0.0
        self.nodes = 0
        self.stop = False
        self.four_failed = {}
        self.four_left = 0

        board = self.board
        lines = self.lines
        for cell in _CELLS:
            color = board[cell]
            if color:
                self.hash ^= _ZOBRIST[color][cell]
                for line, shift, _, _, _ in _GEO[cell]:
                    lines[line] |= color << shift
        pattern = _PATTERN
        pv = self.pv
        for cell in _CELLS:
            if board[cell]:
                continue
            tx = to = 0
            for line, _, own_index, own_shift, _ in _GEO[cell]:
                key = (lines[line] >> own_shift) & 262143
                entry = pattern[key]
                if entry is None:
                    entry = _fill_pattern(key)
                pv[own_index] = entry
                tx += entry[0]
                to += entry[1]
            self.sx[cell] = tx
            self.so[cell] = to

    def make(self, cell, color):
        """Put a stone on the board and update the scores of near cells."""
        board = self.board
        lines = self.lines
        pv = self.pv
        sx = self.sx
        so = self.so
        pattern = _PATTERN
        board[cell] = color
        self.hash ^= _ZOBRIST[color][cell]
        sx[cell] = 0
        so[cell] = 0
        for line, shift, _, _, neighbors in _GEO[cell]:
            code = lines[line] | (color << shift)
            lines[line] = code
            for nb, nb_shift, index in neighbors:
                if not board[nb]:
                    new = pattern[(code >> nb_shift) & 262143]
                    if new is None:
                        new = _fill_pattern((code >> nb_shift) & 262143)
                    old = pv[index]
                    if new is not old:
                        pv[index] = new
                        sx[nb] += new[0] - old[0]
                        so[nb] += new[1] - old[1]

    def unmake(self, cell, color):
        """Remove a stone and restore the scores of near cells."""
        board = self.board
        lines = self.lines
        pv = self.pv
        sx = self.sx
        so = self.so
        pattern = _PATTERN
        board[cell] = 0
        self.hash ^= _ZOBRIST[color][cell]
        tx = to = 0
        for line, shift, own_index, own_shift, neighbors in _GEO[cell]:
            code = lines[line] ^ (color << shift)
            lines[line] = code
            for nb, nb_shift, index in neighbors:
                if not board[nb]:
                    new = pattern[(code >> nb_shift) & 262143]
                    if new is None:
                        new = _fill_pattern((code >> nb_shift) & 262143)
                    old = pv[index]
                    if new is not old:
                        pv[index] = new
                        sx[nb] += new[0] - old[0]
                        so[nb] += new[1] - old[1]
            new = pattern[(code >> own_shift) & 262143]
            if new is None:
                new = _fill_pattern((code >> own_shift) & 262143)
            pv[own_index] = new
            tx += new[0]
            to += new[1]
        sx[cell] = tx
        so[cell] = to

    def candidates(self, me, width, best_mine, best_theirs):
        """Return the best moves for the search, the best move first."""
        mine = self.score[me]
        theirs = self.score[3 - me]
        if best_theirs >= _FOUR2:
            # The opponent can make an open four or a double four.
            # Only a block or an own four can help.
            ranked = [
                (m + t, c) for c, m, t in zip(_CELLS, mine, theirs)
                if t >= _FOUR or m >= _FOUR
            ]
            ranked.sort(reverse=True)
            return [c for _, c in ranked]
        order_mine = _ORDER_MINE
        order_theirs = _ORDER_THEIRS
        if best_mine < _FOUR and best_theirs >= _OPEN3X2 and (
                best_theirs >= _FOUR3 or best_theirs < _FOUR):
            # The opponent has a fork cell and the side to move has no four.
            # Only moves near the fork or moves that make a three can help.
            ranked = [
                (order_mine[m >> 24] + order_theirs[t >> 24]
                 + (m & 4095) + (t & 4095), c)
                for c, m, t in zip(_CELLS, mine, theirs)
                if t >= _THREE_MADE or m >= _THREE_MADE
            ]
        else:
            ranked = [
                (order_mine[m >> 24] + order_theirs[t >> 24]
                 + (m & 4095) + (t & 4095), c)
                for c, m, t in zip(_CELLS, mine, theirs)
                if m or t
            ]
        ranked.sort(reverse=True)
        return [c for _, c in ranked[:width]]

    def evaluate(self, me):
        """Return the static value of the position for the side to move.

        The value is the sum of the cell scores of the side to move minus
        the sum for the opponent. The side to move counts double, because
        this side uses its chances first. Test games gave this weight.
        """
        mine = sum(self.score[me]) >> _SHIFT
        theirs = sum(self.score[3 - me]) >> _SHIFT
        return 2 * mine - theirs

    def search(self, me, depth, alpha, beta, ply):
        """Alpha-beta search. The result is the value for the side to move."""
        self.nodes += 1
        if _clock() > self.deadline:
            raise _Timeout()
        opp = 3 - me
        mine = self.score[me]
        theirs = self.score[opp]
        best_mine = max(mine)
        if best_mine >= _FIVE:
            return _WIN - ply
        best_theirs = max(theirs)
        if ply >= _MAX_PLY:
            return self.evaluate(me)
        if best_theirs >= _FIVE:
            # The opponent has a four. The block is the only move.
            cell = theirs.index(best_theirs)
            self.make(cell, me)
            value = -self.search(opp, depth, -beta, -alpha, ply + 1)
            self.unmake(cell, me)
            return value
        if best_mine >= _FOUR2:
            # An open four or a double four wins in three plies.
            return _WIN - ply - 2
        if best_theirs < _FOUR:
            # The opponent has no four moves, so these forks win.
            if best_mine >= _FOUR3 or _OPEN3X2 <= best_mine < _FOUR:
                return _WIN - ply - 4
        threatened = best_theirs >= _FOUR2
        if depth <= 0 and (not threatened or depth <= _QUIET_LIMIT):
            return self.evaluate(me)

        key = self.hash ^ me
        entry = _TABLE.get(key)
        table_move = -1
        if entry is not None:
            e_depth, e_flag, e_value, table_move = entry
            if e_depth >= depth or e_value >= _WIN_BOUND or e_value <= -_WIN_BOUND:
                if e_flag == 0:
                    return e_value
                if e_flag == 1 and e_value >= beta:
                    return e_value
                if e_flag == 2 and e_value <= alpha:
                    return e_value

        if ply <= _FOUR_PLY and best_mine >= _FOUR:
            self.four_left = _FOUR_NODES
            if self.four_win(me, 12) >= 0:
                return _WIN - ply - 6
            if self.stop:
                raise _Timeout()

        moves = self.candidates(me, _TREE_WIDTH, best_mine, best_theirs)
        if not moves:
            return 0
        if table_move >= 0 and moves[0] != table_move:
            if table_move in moves:
                moves.remove(table_move)
                moves.insert(0, table_move)
            elif not self.board[table_move]:
                moves.insert(0, table_move)

        start_alpha = alpha
        best = -_INF
        best_move = moves[0]
        index = 0
        late = _LATE_FROM if (depth >= 3 and not threatened) else 99
        below = depth - 1
        for cell in moves:
            self.make(cell, me)
            if index == 0:
                value = -self.search(opp, below, -beta, -alpha, ply + 1)
            else:
                # Late moves get a search with less depth first.
                cut = 1 if index >= late else 0
                value = -self.search(
                    opp, below - cut, -alpha - 1, -alpha, ply + 1)
                if cut and value > alpha:
                    value = -self.search(
                        opp, below, -alpha - 1, -alpha, ply + 1)
                if alpha < value < beta:
                    value = -self.search(opp, below, -beta, -alpha, ply + 1)
            self.unmake(cell, me)
            index += 1
            if value > best:
                best = value
                best_move = cell
                if value > alpha:
                    alpha = value
                    if alpha >= beta:
                        break

        if best >= beta:
            flag = 1
        elif best <= start_alpha:
            flag = 2
        else:
            flag = 0
        _TABLE[key] = (depth, flag, best, best_move)
        return best

    def four_win(self, me, depth):
        """Search for a win with continuous fours for the side to move.

        The result is the first move of the win, or -1.
        The function sets the stop flag when the time ends.
        """
        self.nodes += 1
        self.four_left -= 1
        if _clock() > self.deadline:
            self.stop = True
            return -1
        opp = 3 - me
        mine = self.score[me]
        theirs = self.score[opp]
        best_mine = max(mine)
        if best_mine >= _FIVE:
            return mine.index(best_mine)
        best_theirs = max(theirs)
        key = 0
        if best_theirs >= _FIVE:
            # The block must also make a four, or the attack ends.
            cell = theirs.index(best_theirs)
            if mine[cell] < _FOUR:
                return -1
            moves = [cell]
        else:
            if best_mine >= _FOUR2:
                return mine.index(best_mine)
            if best_mine < _FOUR or depth <= 0 or self.four_left <= 0:
                return -1
            key = self.hash ^ me
            if self.four_failed.get(key, -1) >= depth:
                return -1
            ranked = [
                (m, c) for c, m in zip(_CELLS, mine) if m >= _FOUR
            ]
            ranked.sort(reverse=True)
            moves = [c for _, c in ranked]
        for cell in moves:
            self.make(cell, me)
            found = -1
            top = max(mine)
            if top >= _FIVE and max(theirs) < _FIVE:
                reply = mine.index(top)
                self.make(reply, opp)
                found = self.four_win(me, depth - 1)
                self.unmake(reply, opp)
            self.unmake(cell, me)
            if found >= 0:
                return cell
            if self.stop:
                return -1
        if key and self.four_left > 0:
            self.four_failed[key] = depth
        return -1


def _to_cells(board):
    """Copy the input board into a flat list of numbers."""
    cells = [0] * _NCELL
    index = 0
    for r in range(_SIZE):
        row = board[r]
        for c in range(_SIZE):
            mark = row[c]
            if mark == "X":
                cells[index] = 1
            elif mark == "O":
                cells[index] = 2
            index += 1
    return cells


def _think(cells, me, budget, start):
    """Find the best move. The result is a pair: the cell and the value."""
    eng = _Engine(cells)
    opp = 3 - me
    mine = eng.score[me]
    theirs = eng.score[opp]
    _STATS["depth"] = 0
    _STATS["nodes"] = 0

    best_mine = max(mine)
    if best_mine >= _FIVE:
        return mine.index(best_mine), _WIN
    best_theirs = max(theirs)
    if best_theirs >= _FIVE:
        return theirs.index(best_theirs), 0
    if best_mine >= _FOUR2:
        return mine.index(best_mine), _WIN - 2

    # First look for a forced win with continuous fours.
    eng.deadline = start + budget * 0.3
    eng.four_left = 100000
    cell = eng.four_win(me, 20)
    if cell >= 0:
        return cell, _WIN - 10
    eng.stop = False

    moves = eng.candidates(me, _ROOT_WIDTH, best_mine, best_theirs)
    if not moves:
        free = [c for c in _CELLS if not cells[c]]
        if not free:
            return -1, 0
        free.sort(key=_CENTRAL.__getitem__, reverse=True)
        return free[0], 0
    if len(moves) == 1:
        return moves[0], 0
    if len(_TABLE) > _TABLE_LIMIT:
        _TABLE.clear()

    eng.deadline = start + budget
    best_move = moves[0]
    best_value = 0
    for depth in range(1, 40):
        alpha = -_INF
        iteration_best = -1
        try:
            for index, cell in enumerate(moves):
                eng.make(cell, me)
                if index == 0:
                    value = -eng.search(opp, depth - 1, -_INF, _INF, 1)
                else:
                    value = -eng.search(opp, depth - 1, -alpha - 1, -alpha, 1)
                    if value > alpha:
                        value = -eng.search(opp, depth - 1, -_INF, -alpha, 1)
                eng.unmake(cell, me)
                if value > alpha:
                    alpha = value
                    iteration_best = cell
        except _Timeout:
            # A partial iteration is useful when it finished one move or more.
            if iteration_best >= 0:
                best_move = iteration_best
                best_value = alpha
            break
        best_move = iteration_best
        best_value = alpha
        _STATS["depth"] = depth
        _STATS["nodes"] = eng.nodes
        moves.remove(best_move)
        moves.insert(0, best_move)
        if alpha >= _WIN_BOUND or alpha <= -_WIN_BOUND:
            break
    return best_move, best_value


def _simple_move(board):
    """Return a legal move without a search. The bot uses it after an error."""
    best = None
    best_key = None
    for r in range(_SIZE):
        for c in range(_SIZE):
            if board[r][c] != _EMPTY:
                continue
            near = 0
            for rr in range(max(0, r - 1), min(_SIZE, r + 2)):
                for cc in range(max(0, c - 1), min(_SIZE, c + 2)):
                    if board[rr][cc] != _EMPTY:
                        near += 1
            key = (near, -abs(r - 7) - abs(c - 7))
            if best_key is None or key > best_key:
                best_key = key
                best = (r, c)
    if best is None:
        return (7, 7)
    return best


def _position_value(board, budget):
    """Return the search value of the position for O, who moves next."""
    start = _clock()
    _init()
    cells = _to_cells(board)
    _, value = _think(cells, 2, budget, start)
    return value


def get_move(board, player):
    """Return the move of the bot as a pair (row, column)."""
    start = _clock()
    try:
        _init()
        cells = _to_cells(board)
        if not any(cells):
            return (7, 7)
        me = 2 if player == "O" else 1
        cell, _ = _think(cells, me, _TIME_BUDGET, start)
        if 0 <= cell < _NCELL and not cells[cell]:
            return (cell // _SIZE, cell % _SIZE)
    except Exception:
        pass
    return _simple_move(board)


# Opening shapes for the first player: two X stones and one O stone.
# The X stones stand on one diagonal with a gap and the O stone stands apart.
# In test games the bot scored well with both colors from these shapes.
_OPENINGS = (
    ((7, 6, "X"), (5, 8, "X"), (6, 3, "O")),
    ((8, 6, "X"), (6, 8, "X"), (7, 3, "O")),
    ((7, 6, "X"), (5, 8, "X"), (9, 3, "O")),
    ((7, 6, "X"), (5, 8, "X"), (3, 5, "O")),
)


def swap2_propose(board):
    """Return three opening stones: two X stones and one O stone."""
    try:
        shape = random.choice(_OPENINGS)
        flip_rows = random.random() < 0.5
        flip_columns = random.random() < 0.5
        turn = random.random() < 0.5
        result = []
        for r, c, mark in shape:
            if flip_rows:
                r = _SIZE - 1 - r
            if flip_columns:
                c = _SIZE - 1 - c
            if turn:
                r, c = c, r
            result.append((r, c, mark))
        if all(board[r][c] == _EMPTY for r, c, _ in result):
            return result
        # The rules give an empty board. This part is only a safety net.
        free = [
            (r, c) for r in range(_SIZE) for c in range(_SIZE)
            if board[r][c] == _EMPTY
        ]
        free.sort(key=lambda cell: abs(cell[0] - 7) + abs(cell[1] - 7))
        return [
            (free[0][0], free[0][1], "X"),
            (free[1][0], free[1][1], "O"),
            (free[2][0], free[2][1], "X"),
        ]
    except Exception:
        return [(7, 6, "X"), (5, 8, "X"), (6, 3, "O")]


def swap2_respond(board):
    """Choose a color after the opponent put the first three stones.

    The bot does not use PLACE_TWO. That action gives the color choice to
    the opponent, and a direct choice of the better color is never worse.
    """
    try:
        value = _position_value(board, _SWAP_BUDGET)
        if value >= _TAKE_O_VALUE:
            return {"action": "TAKE_O"}
        return {"action": "TAKE_X"}
    except Exception:
        return {"action": "TAKE_X"}


def swap2_final_choice(board):
    """Choose a color after the opponent put two more stones."""
    try:
        value = _position_value(board, _SWAP_BUDGET)
        return "O" if value >= _TAKE_O_VALUE else "X"
    except Exception:
        return "X"
