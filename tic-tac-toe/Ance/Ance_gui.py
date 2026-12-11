"""Choose between regular five-in-a-row and the 15x15 Swap2 game."""

import random
import tkinter as tk

try:
    import pygame
except ImportError as error:
    raise SystemExit(
        "Pygame nav instalēts. Izpildi: python -m pip install pygame-ce"
    ) from error

import bot


BACKGROUND = (18, 22, 30)
HEADER_BACKGROUND = (27, 33, 44)
BUTTON_COLOR = (47, 58, 74)
BUTTON_HOVER = (66, 82, 103)
TEXT_COLOR = (235, 240, 248)
MUTED_TEXT = (167, 178, 195)
WINDOW_SIZE = (580, 330)


def select_version() -> str | None:
    pygame.init()
    screen = pygame.display.set_mode(WINDOW_SIZE)
    pygame.display.set_caption("Einšteins — izvēlies spēles versiju")
    title_font = pygame.font.Font(None, 38)
    body_font = pygame.font.Font(None, 24)
    small_font = pygame.font.Font(None, 20)
    clock = pygame.time.Clock()
    choices = (
        (pygame.Rect(80, 130, 195, 86), "classic"),
        (pygame.Rect(305, 130, 195, 86), "swap2"),
    )

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                return None
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                pygame.quit()
                return None
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                for rect, version in choices:
                    if rect.collidepoint(event.pos):
                        return version

        screen.fill(BACKGROUND)
        pygame.draw.rect(
            screen,
            HEADER_BACKGROUND,
            (0, 0, WINDOW_SIZE[0], 95),
        )
        title = title_font.render("Izvēlies spēles versiju", True, TEXT_COLOR)
        screen.blit(title, title.get_rect(center=(WINDOW_SIZE[0] // 2, 43)))

        for (rect, version) in choices:
            color = (
                BUTTON_HOVER
                if rect.collidepoint(pygame.mouse.get_pos())
                else BUTTON_COLOR
            )
            pygame.draw.rect(screen, color, rect, border_radius=10)
            label = "Parastā spēle" if version == "classic" else "Swap-2"
            text = body_font.render(label, True, TEXT_COLOR)
            screen.blit(text, text.get_rect(center=(rect.centerx, rect.y + 28)))
            description = (
                "15 × 15, pieci pēc kārtas"
                if version == "classic"
                else "15 × 15 laukums, 5 pēc kārtas"
            )
            detail = small_font.render(description, True, MUTED_TEXT)
            screen.blit(detail, detail.get_rect(center=(rect.centerx, rect.y + 58)))

        help_text = small_font.render(
            "Abās versijās: 15 × 15 laukums un uzvara ar pieciem pēc kārtas.",
            True,
            MUTED_TEXT,
        )
        screen.blit(help_text, help_text.get_rect(center=(290, 260)))
        pygame.display.flip()
        clock.tick(60)



SIZE = 15
EMPTY = "_"
X = "X"
O = "O"
CELL_SIZE = 30
BOARD_WIDTH = SIZE * CELL_SIZE
HEADER_HEIGHT = 154
INFO_HEIGHT = 82
WINDOW_WIDTH = BOARD_WIDTH
WINDOW_HEIGHT = HEADER_HEIGHT + BOARD_WIDTH + INFO_HEIGHT
GRID_COLOR = (42, 49, 62)
GRID_HOVER = (54, 64, 80)
CELL_TEXT = TEXT_COLOR
X_COLOR = (105, 220, 170)
O_COLOR = (99, 179, 237)
LAST_COLOR = (241, 196, 92)

ACCENT_COLOR = "#69dcaa"
_dialog_root: tk.Tk | None = None
_close_requested = False

ENCOURAGEMENTS = (
    "Katrs gājiens ir pieredze — nākamajā partijā tev noteikti veiksies labāk!",
    "Labs mēģinājums! Atpūties un izaicini Anci vēlreiz!",
    "Tu jau esi soli tuvāk uzvarai. Turpini trenēties!",
    "Neuztraucies — arī labākajiem gadās zaudēt. Nākamā spēle būs tava!",
)


def show_result(result: str) -> None:
    global _dialog_root, _close_requested

    if _dialog_root is not None:
        raise RuntimeError("A game result dialog is already open")
    _close_requested = False

    if result == "win":
        title = "Tu uzvarēji!!!!!!"
        message = "🥳🎉😁🌟🏆🎊\nLieliska spēle! Einšteins tevi apsveic!"
    elif result == "loss":
        title = "Tu zaudēji"
        message = f"{random.choice(ENCOURAGEMENTS)}\n💪🙂"
    else:
        title = "Neizšķirts!"
        message = "Lieliska cīņa — spēlē vēlreiz! 🤝😊"

    window = tk.Tk()
    _dialog_root = window
    window.title("Spēle beigusies")
    window.configure(bg=BACKGROUND)
    window.resizable(False, False)
    window.attributes("-topmost", True)

    width, height = 440, 250
    left = (window.winfo_screenwidth() - width) // 2
    top = (window.winfo_screenheight() - height) // 2
    window.geometry(f"{width}x{height}+{left}+{top}")

    header = tk.Frame(window, bg=HEADER_BACKGROUND, height=62)
    header.pack(fill=tk.X)
    header.pack_propagate(False)
    tk.Label(
        header,
        text=title,
        bg=HEADER_BACKGROUND,
        fg=ACCENT_COLOR if result == "win" else TEXT_COLOR,
        font=("Segoe UI", 18, "bold"),
    ).pack(expand=True)

    tk.Label(
        window,
        text=message,
        bg=BACKGROUND,
        fg=TEXT_COLOR,
        font=("Segoe UI", 12),
        justify=tk.CENTER,
        wraplength=390,
    ).pack(fill=tk.BOTH, expand=True, padx=22, pady=(18, 8))

    button = tk.Button(
        window,
        text="Turpināt",
        command=_close_dialog,
        bg=BUTTON_COLOR,
        fg=TEXT_COLOR,
        activebackground=BUTTON_HOVER,
        activeforeground=TEXT_COLOR,
        font=("Segoe UI", 10, "bold"),
        relief=tk.FLAT,
        borderwidth=0,
        padx=24,
        pady=8,
        cursor="hand2",
    )
    button.pack(pady=(0, 18))
    button.bind("<Enter>", lambda _event: button.configure(bg=BUTTON_HOVER))
    button.bind("<Leave>", lambda _event: button.configure(bg=BUTTON_COLOR))

    window.bind("<Return>", lambda _event: _close_dialog())
    window.bind("<Escape>", lambda _event: _close_dialog())
    window.protocol("WM_DELETE_WINDOW", _close_dialog)
    window.update_idletasks()
    window.grab_set()
    window.focus_force()


def _close_dialog() -> None:
    global _close_requested
    _close_requested = True


def pump_dialogs() -> None:
    global _dialog_root, _close_requested

    root = _dialog_root
    if root is None:
        return
    root.update()
    if _close_requested:
        _dialog_root = None
        _close_requested = False
        root.destroy()


def winner(board: list[list[str]]) -> str | None:
    """Return the symbol with five connected stones, if present."""
    for row in range(SIZE):
        for col in range(SIZE):
            symbol = board[row][col]
            if symbol == EMPTY:
                continue
            for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
                end_row = row + 4 * dr
                end_col = col + 4 * dc
                if not (
                    0 <= end_row < SIZE
                    and 0 <= end_col < SIZE
                ):
                    continue
                if all(
                    board[row + step * dr][col + step * dc] == symbol
                    for step in range(1, 5)
                ):
                    return symbol
    return None


def get_bot_move(board: list[list[str]], player: str) -> tuple[int, int]:
    """Ask Einšteins for a move without changing the caller's board."""
    if player not in (X, O):
        raise ValueError("Player must be X or O")
    if winner(board) is not None:
        raise ValueError("The game has already been won")
    return bot.get_move(board, player)


class AnceTicTacToe:
    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Einšteins — 5 rindā (parastā spēle)")
        self.title_font = pygame.font.Font(None, 32)
        self.cell_font = pygame.font.Font(None, 25)
        self.small_font = pygame.font.Font(None, 20)
        self.clock = pygame.time.Clock()
        self.human_starts = True
        self.help_enabled = False
        self.buttons: list[tuple[pygame.Rect, str]] = []
        self.preview_cell: tuple[int, int] | None = None
        self.preview_reply: tuple[int, int] | None = None
        self.reset_game()

    def reset_game(self) -> None:
        self.board = [[EMPTY for _ in range(SIZE)] for _ in range(SIZE)]
        self.human_symbol = X if self.human_starts else O
        self.bot_symbol = O if self.human_starts else X
        self.current_player = X
        self.last_move: tuple[int, int] | None = None
        self.phase = "playing"
        self._invalidate_preview()
        self.status = (
            "Tavs gājiens (X)"
            if self.human_symbol == X
            else "Einšteins sāk ar X..."
        )
        self.bot_move_at = (
            pygame.time.get_ticks() + 350
            if self.bot_symbol == X
            else None
        )

    def play_move(self, row: int, col: int, player: str) -> None:
        if self.phase != "playing" or player != self.current_player:
            return
        if self.board[row][col] != EMPTY:
            return

        self.board[row][col] = player
        self.last_move = (row, col)
        self._invalidate_preview()

        winning_symbol = winner(self.board)
        if winning_symbol is not None:
            self.phase = "game_over"
            self.status = (
                "Tu uzvarēji!"
                if winning_symbol == self.human_symbol
                else "Einšteins uzvarēja!"
            )
            self.bot_move_at = None
            show_result("win" if winning_symbol == self.human_symbol else "loss")
            return
        if all(cell != EMPTY for line in self.board for cell in line):
            self.phase = "game_over"
            self.status = "Neizšķirts!"
            self.bot_move_at = None
            show_result("draw")
            return

        self.current_player = O if player == X else X
        if self.current_player == self.human_symbol:
            self.status = f"Tavs gājiens ({self.current_player})"
            self.bot_move_at = None
        else:
            self.status = f"Einšteins domā ({self.current_player})..."
            self.bot_move_at = pygame.time.get_ticks() + 350

    def _invalidate_preview(self) -> None:
        self.preview_cell = None
        self.preview_reply = None

    def _update_preview(self) -> None:
        if (
            not self.help_enabled
            or self.phase != "playing"
            or self.current_player != self.human_symbol
        ):
            self._invalidate_preview()
            return

        mouse_x, mouse_y = pygame.mouse.get_pos()
        if not (
            0 <= mouse_x < BOARD_WIDTH
            and HEADER_HEIGHT <= mouse_y < HEADER_HEIGHT + BOARD_WIDTH
        ):
            self._invalidate_preview()
            return
        row = (mouse_y - HEADER_HEIGHT) // CELL_SIZE
        col = mouse_x // CELL_SIZE
        cell = (row, col)
        if cell == self.preview_cell:
            return

        self.preview_cell = cell
        self.preview_reply = None
        if self.board[row][col] != EMPTY:
            return

        preview_board = [line[:] for line in self.board]
        preview_board[row][col] = self.human_symbol
        if winner(preview_board) is not None or all(
            value != EMPTY for line in preview_board for value in line
        ):
            return
        self.preview_reply = get_bot_move(preview_board, self.bot_symbol)

    def draw_button(
        self, text: str, rect: pygame.Rect, action: str
    ) -> None:
        color = (
            BUTTON_HOVER
            if rect.collidepoint(pygame.mouse.get_pos())
            else BUTTON_COLOR
        )
        pygame.draw.rect(self.screen, color, rect, border_radius=7)
        label = self.small_font.render(text, True, CELL_TEXT)
        self.screen.blit(label, label.get_rect(center=rect.center))
        self.buttons.append((rect, action))

    def draw_header(self) -> None:
        pygame.draw.rect(
            self.screen,
            HEADER_BACKGROUND,
            (0, 0, WINDOW_WIDTH, HEADER_HEIGHT),
        )
        self.screen.blit(
            self.title_font.render("PARASTĀ SPĒLE", True, CELL_TEXT),
            (14, 8),
        )
        self.screen.blit(
            self.small_font.render(self.status, True, MUTED_TEXT),
            (14, 42),
        )
        self.draw_button(
            "Jauna spēle",
            pygame.Rect(14, 74, 92, 34),
            "new_game",
        )
        starter = "Pirmais: Tu" if self.human_starts else "Pirmais: Einšteins"
        self.draw_button(
            starter,
            pygame.Rect(114, 74, 112, 34),
            "toggle_starter",
        )
        self.draw_button(
            f"Palīggājieni {'ON' if self.help_enabled else 'OFF'}",
            pygame.Rect(234, 74, 128, 34),
            "toggle_help",
        )
        self.draw_button(
            "Atpakaļ",
            pygame.Rect(370, 74, 70, 34),
            "back",
        )

    def draw_board(self) -> None:
        mouse_x, mouse_y = pygame.mouse.get_pos()
        for row in range(SIZE):
            for col in range(SIZE):
                rect = pygame.Rect(
                    col * CELL_SIZE,
                    HEADER_HEIGHT + row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                hovering = rect.collidepoint(mouse_x, mouse_y)
                color = (
                    GRID_HOVER
                    if hovering and self.board[row][col] == EMPTY
                    else BACKGROUND
                )
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, GRID_COLOR, rect, 2)

                symbol = self.board[row][col]
                if symbol != EMPTY:
                    text_color = X_COLOR if symbol == X else O_COLOR
                    if self.last_move == (row, col):
                        text_color = LAST_COLOR
                    label = self.cell_font.render(symbol, True, text_color)
                    self.screen.blit(label, label.get_rect(center=rect.center))
                elif self.help_enabled and self.preview_cell == (row, col):
                    preview = self.cell_font.render(
                        self.human_symbol,
                        True,
                        X_COLOR if self.human_symbol == X else O_COLOR,
                    )
                    preview.set_alpha(110)
                    self.screen.blit(preview, preview.get_rect(center=rect.center))

        if self.preview_reply is not None:
            row, col = self.preview_reply
            rect = pygame.Rect(
                col * CELL_SIZE,
                HEADER_HEIGHT + row * CELL_SIZE,
                CELL_SIZE,
                CELL_SIZE,
            )
            preview = self.cell_font.render(
                self.bot_symbol,
                True,
                X_COLOR if self.bot_symbol == X else O_COLOR,
            )
            preview.set_alpha(110)
            self.screen.blit(preview, preview.get_rect(center=rect.center))

    def draw_info_panel(self) -> None:
        y = HEADER_HEIGHT + BOARD_WIDTH
        pygame.draw.rect(
            self.screen,
            HEADER_BACKGROUND,
            (0, y, WINDOW_WIDTH, INFO_HEIGHT),
        )
        self.screen.blit(
            self.small_font.render("SPĒLES INFO", True, MUTED_TEXT),
            (12, y + 8),
        )
        details = (
            f"Tu: {self.human_symbol}  |  Einšteins: {self.bot_symbol}  |  "
            f"Gājiens: {self.current_player if self.phase == 'playing' else '—'}"
        )
        self.screen.blit(
            self.small_font.render(details, True, CELL_TEXT),
            (12, y + 30),
        )
        self.screen.blit(
            self.small_font.render(
                f"15 x 15  |  5 pēc kārtas uzvar  |  Palīggājieni: "
                f"{'ON' if self.help_enabled else 'OFF'}",
                True,
                MUTED_TEXT,
            ),
            (12, y + 53),
        )

    def run(self) -> None:
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for rect, action in self.buttons:
                        if rect.collidepoint(event.pos):
                            if action == "new_game":
                                self.reset_game()
                            elif action == "toggle_starter":
                                self.human_starts = not self.human_starts
                                self.reset_game()
                            elif action == "toggle_help":
                                self.help_enabled = not self.help_enabled
                                self._invalidate_preview()
                            elif action == "back":
                                pygame.quit()
                                return
                            break
                    else:
                        if (
                            event.pos[1] >= HEADER_HEIGHT
                            and event.pos[1] < HEADER_HEIGHT + BOARD_WIDTH
                            and event.pos[0] < BOARD_WIDTH
                            and self.phase == "playing"
                            and self.current_player == self.human_symbol
                        ):
                            col = event.pos[0] // CELL_SIZE
                            row = (event.pos[1] - HEADER_HEIGHT) // CELL_SIZE
                            self.play_move(row, col, self.human_symbol)

            pump_dialogs()
            self._update_preview()
            if (
                self.phase == "playing"
                and self.current_player == self.bot_symbol
                and self.bot_move_at is not None
                and pygame.time.get_ticks() >= self.bot_move_at
            ):
                row, col = get_bot_move(self.board, self.bot_symbol)
                self.play_move(row, col, self.bot_symbol)

            self.buttons = []
            self.draw_header()
            self.draw_board()
            self.draw_info_panel()
            pygame.display.flip()
            self.clock.tick(60)



def _board_wins(
    board: list[list[str]], row: int, col: int, symbol: str
) -> bool:
    for dr, dc in ((0, 1), (1, 0), (1, 1), (1, -1)):
        count = 1
        for sign in (-1, 1):
            r = row + sign * dr
            c = col + sign * dc
            while (
                0 <= r < SIZE
                and 0 <= c < SIZE
                and board[r][c] == symbol
            ):
                count += 1
                r += sign * dr
                c += sign * dc
        if count >= 5:
            return True
    return False


class Swap2Game:
    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption("Einšteins — Swap-2")
        self.title_font = pygame.font.Font(None, 32)
        self.cell_font = pygame.font.Font(None, 25)
        self.small_font = pygame.font.Font(None, 20)
        self.clock = pygame.time.Clock()
        self.human_starts = True
        self.help_enabled = False
        self.buttons: list[tuple[pygame.Rect, str]] = []
        self.preview_cell: tuple[int, int] | None = None
        self.preview_reply: tuple[int, int] | None = None
        self.reset_game()

    def reset_game(self) -> None:
        self.board = [[EMPTY for _ in range(SIZE)] for _ in range(SIZE)]
        self.human_color: str | None = None
        self.bot_color: str | None = None
        self.current_player: str | None = None
        self.last_move: tuple[int, int] | None = None
        self.opening_symbols: list[str] = []
        self.extra_symbols: list[str] = []
        self.pending_bot_action: str | None = None
        self.bot_action_at: int | None = None
        self._invalidate_preview()
        if self.human_starts:
            self.phase = "human_open"
            self.opening_symbols = ["X", "X", "O"]
            self.status = "Atklātne: novieto divus X, pēc tam O"
        else:
            self.phase = "bot_open"
            self.status = "Einšteins veido Swap2 atklātni..."
            self.schedule_bot("open")

    def copy_board(self) -> list[list[str]]:
        return [row[:] for row in self.board]

    def place(self, row: int, col: int, symbol: str) -> None:
        if not (0 <= row < SIZE and 0 <= col < SIZE):
            raise ValueError(f"Nederīga koordināta: {(row, col)}")
        if self.board[row][col] != EMPTY:
            raise ValueError(f"Rūtiņa {(row, col)} jau ir aizņemta")
        self.board[row][col] = symbol
        self.last_move = (row, col)
        self._invalidate_preview()

    @staticmethod
    def other(symbol: str) -> str:
        return "O" if symbol == "X" else "X"

    def schedule_bot(self, action: str) -> None:
        self.pending_bot_action = action
        self.bot_action_at = pygame.time.get_ticks() + 300

    def start_regular_game(self) -> None:
        self.current_player = "O"
        if self.current_player == self.human_color:
            self.phase = "human_turn"
            self.status = "Tavs gājiens (O)"
        else:
            self.phase = "bot_turn"
            self.status = "Einšteins gājiens (O)..."
            self.schedule_bot("move")

    def bot_open(self) -> None:
        for row, col, symbol in bot.swap2_propose(self.copy_board()):
            self.place(row, col, symbol)
        self.phase = "human_swap"
        self.status = "Izvēlies krāsu vai PIEVIENO divas figūras"

    def bot_respond(self) -> None:
        response = bot.swap2_respond(self.copy_board())
        action = response.get("action")
        if action in ("TAKE_X", "TAKE_O"):
            self.bot_color = action[-1]
            self.human_color = self.other(self.bot_color)
            self.start_regular_game()
        elif action == "PLACE_TWO":
            moves = response.get("moves")
            if not isinstance(moves, (list, tuple)) or len(moves) != 2:
                raise ValueError("Bots atgrieza nederīgus PLACE_TWO gājienus")
            for row, col, symbol in moves:
                self.place(row, col, symbol)
            self.phase = "human_final_choice"
            self.status = "Izvēlies, ar kuru krāsu spēlēsi"
        else:
            raise ValueError("Bots atgrieza nederīgu Swap2 atbildi")

    def bot_final_choice(self) -> None:
        self.bot_color = bot.swap2_final_choice(self.copy_board())
        if self.bot_color not in ("X", "O"):
            raise ValueError("Bots izvēlējās nederīgu krāsu")
        self.human_color = self.other(self.bot_color)
        self.start_regular_game()

    def handle_human_swap(self, action: str) -> None:
        if action in ("TAKE_X", "TAKE_O"):
            self.human_color = action[-1]
            self.bot_color = self.other(self.human_color)
            self.start_regular_game()
        elif action == "PLACE_TWO":
            self.phase = "human_place_two"
            self.extra_symbols = ["X", "O"]
            self.status = "Novieto vēl vienu X un vienu O"

    def handle_board_click(self, row: int, col: int) -> None:
        if not (0 <= row < SIZE and 0 <= col < SIZE):
            return
        if self.board[row][col] != EMPTY:
            return

        if self.phase == "human_open":
            symbol = self.opening_symbols.pop(0)
            self.place(row, col, symbol)
            if self.opening_symbols:
                self.status = f"Atklātne: tagad novieto {self.opening_symbols[0]}"
            else:
                self.phase = "bot_response"
                self.status = "Einšteins izvērtē atklātni..."
                self.schedule_bot("respond")
        elif self.phase == "human_place_two" and self.extra_symbols:
            symbol = self.extra_symbols.pop(0)
            self.place(row, col, symbol)
            if self.extra_symbols:
                self.status = "Tagad novieto O"
            else:
                self.phase = "bot_final_choice"
                self.status = "Einšteins izvēlas krāsu..."
                self.schedule_bot("final_choice")
        elif self.phase == "human_turn" and self.current_player == self.human_color:
            self.place(row, col, self.current_player)
            self.finish_turn(self.current_player)

    def is_winner(self, row: int, col: int, symbol: str) -> bool:
        return _board_wins(self.board, row, col, symbol)

    def _invalidate_preview(self) -> None:
        self.preview_cell = None
        self.preview_reply = None

    def _update_preview(self) -> None:
        if (
            not self.help_enabled
            or self.phase != "human_turn"
            or self.current_player != self.human_color
            or self.bot_color is None
        ):
            self._invalidate_preview()
            return

        mouse_x, mouse_y = pygame.mouse.get_pos()
        if not (
            0 <= mouse_x < BOARD_WIDTH
            and HEADER_HEIGHT <= mouse_y < HEADER_HEIGHT + BOARD_WIDTH
        ):
            self._invalidate_preview()
            return
        row = (mouse_y - HEADER_HEIGHT) // CELL_SIZE
        col = mouse_x // CELL_SIZE
        cell = (row, col)
        if cell == self.preview_cell:
            return

        self.preview_cell = cell
        self.preview_reply = None
        if self.board[row][col] != EMPTY:
            return

        preview_board = self.copy_board()
        preview_board[row][col] = self.human_color
        if _board_wins(preview_board, row, col, self.human_color) or all(
            value != EMPTY for line in preview_board for value in line
        ):
            return
        self.preview_reply = bot.get_move(preview_board, self.bot_color)

    def finish_turn(self, symbol: str) -> None:
        if self.last_move is None:
            return
        row, col = self.last_move
        if self.is_winner(row, col, symbol):
            self.phase = "game_over"
            self.status = "Tu uzvarēji!" if symbol == self.human_color else "Einšteins uzvarēja!"
            show_result("win" if symbol == self.human_color else "loss")
            return
        if all(cell != EMPTY for line in self.board for cell in line):
            self.phase = "game_over"
            self.status = "Neizšķirts!"
            show_result("draw")
            return

        self.current_player = self.other(symbol)
        if self.current_player == self.human_color:
            self.phase = "human_turn"
            self.status = f"Tavs gājiens ({self.current_player})"
        else:
            self.phase = "bot_turn"
            self.status = f"Einšteins domā ({self.current_player})..."
            self.schedule_bot("move")

    def bot_move(self) -> None:
        if self.current_player is None or self.bot_color is None:
            raise RuntimeError("Krāsas nav piešķirtas")
        row, col = bot.get_move(self.copy_board(), self.bot_color)
        self.place(row, col, self.current_player)
        self.finish_turn(self.current_player)

    def draw_button(
        self, text: str, rect: pygame.Rect, action: str
    ) -> None:
        color = (
            BUTTON_HOVER
            if rect.collidepoint(pygame.mouse.get_pos())
            else BUTTON_COLOR
        )
        pygame.draw.rect(self.screen, color, rect, border_radius=6)
        label = self.small_font.render(text, True, CELL_TEXT)
        self.screen.blit(label, label.get_rect(center=rect.center))
        self.buttons.append((rect, action))

    def draw_header(self) -> None:
        pygame.draw.rect(
            self.screen,
            HEADER_BACKGROUND,
            (0, 0, WINDOW_WIDTH, HEADER_HEIGHT),
        )
        self.screen.blit(
            self.title_font.render("SWAP-2", True, CELL_TEXT),
            (14, 8),
        )
        self.screen.blit(
            self.small_font.render(self.status, True, MUTED_TEXT),
            (14, 42),
        )
        self.draw_button("Jauna spēle", pygame.Rect(14, 74, 92, 34), "new")
        starter = "Pirmais: Tu" if self.human_starts else "Pirmais: Einšteins"
        self.draw_button(
            starter,
            pygame.Rect(114, 74, 112, 34),
            "toggle_starter",
        )
        self.draw_button(
            f"Palīggājieni {'ON' if self.help_enabled else 'OFF'}",
            pygame.Rect(234, 74, 128, 34),
            "toggle_help",
        )
        self.draw_button("Atpakaļ", pygame.Rect(370, 74, 70, 34), "back")

        if self.phase == "human_swap":
            self.draw_button("TAKE X", pygame.Rect(14, 112, 78, 34), "TAKE_X")
            self.draw_button("TAKE O", pygame.Rect(100, 112, 78, 34), "TAKE_O")
            self.draw_button(
                "PLACE TWO",
                pygame.Rect(186, 112, 98, 34),
                "PLACE_TWO",
            )
        elif self.phase == "human_final_choice":
            self.draw_button("Spēlē X", pygame.Rect(14, 112, 90, 34), "CHOOSE_X")
            self.draw_button("Spēlē O", pygame.Rect(112, 112, 90, 34), "CHOOSE_O")

    def draw_board(self) -> None:
        mouse_x, mouse_y = pygame.mouse.get_pos()
        for row in range(SIZE):
            for col in range(SIZE):
                rect = pygame.Rect(
                    col * CELL_SIZE,
                    HEADER_HEIGHT + row * CELL_SIZE,
                    CELL_SIZE,
                    CELL_SIZE,
                )
                hovering = rect.collidepoint(mouse_x, mouse_y)
                color = (
                    GRID_HOVER
                    if hovering and self.board[row][col] == EMPTY
                    else BACKGROUND
                )
                pygame.draw.rect(self.screen, color, rect)
                pygame.draw.rect(self.screen, GRID_COLOR, rect, 1)

                symbol = self.board[row][col]
                if symbol != EMPTY:
                    text_color = X_COLOR if symbol == "X" else O_COLOR
                    if self.last_move == (row, col):
                        text_color = LAST_COLOR
                    label = self.cell_font.render(symbol, True, text_color)
                    self.screen.blit(label, label.get_rect(center=rect.center))
                elif self.help_enabled and self.preview_cell == (row, col):
                    preview = self.cell_font.render(
                        self.human_color or "X",
                        True,
                        X_COLOR if self.human_color == "X" else O_COLOR,
                    )
                    preview.set_alpha(110)
                    self.screen.blit(preview, preview.get_rect(center=rect.center))

        if self.preview_reply is not None and self.bot_color is not None:
            row, col = self.preview_reply
            rect = pygame.Rect(
                col * CELL_SIZE,
                HEADER_HEIGHT + row * CELL_SIZE,
                CELL_SIZE,
                CELL_SIZE,
            )
            preview = self.cell_font.render(
                self.bot_color,
                True,
                X_COLOR if self.bot_color == "X" else O_COLOR,
            )
            preview.set_alpha(110)
            self.screen.blit(preview, preview.get_rect(center=rect.center))

    def draw_info_panel(self) -> None:
        y = HEADER_HEIGHT + BOARD_WIDTH
        pygame.draw.rect(
            self.screen,
            HEADER_BACKGROUND,
            (0, y, WINDOW_WIDTH, INFO_HEIGHT),
        )
        self.screen.blit(
            self.small_font.render("SPĒLES INFO", True, MUTED_TEXT),
            (12, y + 8),
        )
        details = (
            f"Tu: {self.human_color or '—'}  |  Einšteins: {self.bot_color or '—'}  |  "
            f"Gājiens: {self.current_player or '—'}"
        )
        self.screen.blit(
            self.small_font.render(details, True, CELL_TEXT),
            (12, y + 30),
        )
        self.screen.blit(
            self.small_font.render(
                f"Swap2  |  15 x 15  |  5 pēc kārtas uzvar  |  Palīggājieni: "
                f"{'ON' if self.help_enabled else 'OFF'}",
                True,
                MUTED_TEXT,
            ),
            (12, y + 53),
        )

    def process_bot_action(self) -> None:
        action = self.pending_bot_action
        self.pending_bot_action = None
        self.bot_action_at = None
        if action == "open":
            self.bot_open()
        elif action == "respond":
            self.bot_respond()
        elif action == "final_choice":
            self.bot_final_choice()
        elif action == "move":
            self.bot_move()

    def run(self) -> None:
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    return
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    for rect, action in self.buttons:
                        if rect.collidepoint(event.pos):
                            if action == "new":
                                self.reset_game()
                            elif action == "toggle_starter":
                                self.human_starts = not self.human_starts
                                self.reset_game()
                            elif action == "toggle_help":
                                self.help_enabled = not self.help_enabled
                                self._invalidate_preview()
                            elif action == "back":
                                pygame.quit()
                                return
                            elif action in ("TAKE_X", "TAKE_O", "PLACE_TWO"):
                                self.handle_human_swap(action)
                            elif action == "CHOOSE_X":
                                self.human_color = "X"
                                self.bot_color = "O"
                                self.start_regular_game()
                            elif action == "CHOOSE_O":
                                self.human_color = "O"
                                self.bot_color = "X"
                                self.start_regular_game()
                            break
                    else:
                        if (
                            HEADER_HEIGHT <= event.pos[1] < HEADER_HEIGHT + BOARD_WIDTH
                            and event.pos[0] < BOARD_WIDTH
                        ):
                            col = event.pos[0] // CELL_SIZE
                            row = (event.pos[1] - HEADER_HEIGHT) // CELL_SIZE
                            self.handle_board_click(row, col)

            pump_dialogs()
            self._update_preview()
            if (
                self.pending_bot_action is not None
                and self.bot_action_at is not None
                and pygame.time.get_ticks() >= self.bot_action_at
            ):
                self.process_bot_action()

            self.buttons = []
            self.draw_header()
            self.draw_board()
            self.draw_info_panel()
            pygame.display.flip()
            self.clock.tick(60)



def main() -> None:
    while True:
        version = select_version()
        if version is None:
            return
        if version == "classic":
            AnceTicTacToe().run()
        else:
            Swap2Game().run()


if __name__ == "__main__":
    main()
