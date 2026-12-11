"""Multiplayer server and client for Conway's Game of Life.

GameRoom holds all the multiplayer rules. GameServer runs a room over TCP on
the local network (plus a UDP broadcast so others can find it), and
GameClient is what each player's app uses to talk to the host.
"""
import json
import math
import random
import secrets
import socket
import socketserver
import threading
import time

from game_core import *  # noqa: F401,F403  (rules, patterns, constants)


class GameRoom:
    """All multiplayer game rules. The host runs one room; clients poll it."""

    def __init__(
        self,
        mode,
        generations_per_round,
        room_code,
        bot_enabled=False,
        max_setup_cells=MAX_SETUP_CELLS,
        round_time_limit_seconds=ROUND_TIME_LIMIT_SECONDS,
        game_time_limit_seconds=GAME_TIME_LIMIT_SECONDS,
        max_turn_cells=DEFAULT_TURN_CELLS,
        game_type="classic",
        draft=False,
        bot_difficulty=DEFAULT_BOT_DIFFICULTY,
    ):
        if mode not in ("1v1", "2v2"):
            raise ValueError("Game mode must be 1v1 or 2v2.")
        if not (
            MIN_GENERATIONS_PER_ROUND
            <= generations_per_round
            <= MAX_GENERATIONS_PER_ROUND
        ):
            raise ValueError(
                f"Generations per turn must be between "
                f"{MIN_GENERATIONS_PER_ROUND} and {MAX_GENERATIONS_PER_ROUND}."
            )
        if not MIN_SETUP_CELLS <= max_setup_cells <= MAX_STARTING_CELLS:
            raise ValueError(
                f"Starting cells must be between {MIN_SETUP_CELLS} and "
                f"{MAX_STARTING_CELLS}."
            )
        if not MIN_ROUND_TIME_SECONDS <= round_time_limit_seconds <= MAX_ROUND_TIME_SECONDS:
            raise ValueError(
                f"Drawing time must be between {MIN_ROUND_TIME_SECONDS} and "
                f"{MAX_ROUND_TIME_SECONDS} seconds."
            )
        if not MIN_GAME_TIME_SECONDS <= game_time_limit_seconds <= MAX_GAME_TIME_SECONDS:
            raise ValueError(
                f"Game time must be between {MIN_GAME_TIME_SECONDS // 60} and "
                f"{MAX_GAME_TIME_SECONDS // 60} minutes."
            )
        if not MIN_TURN_CELLS <= max_turn_cells <= MAX_TURN_CELLS:
            raise ValueError(
                f"Cells per turn must be between {MIN_TURN_CELLS} and "
                f"{MAX_TURN_CELLS}."
            )
        if game_type not in GAME_TYPES:
            raise ValueError("Unknown game type.")
        if bot_difficulty not in BOT_DIFFICULTIES:
            raise ValueError("Unknown robot difficulty.")
        self.mode = mode
        self.game_type = game_type
        self.draft = bool(draft)
        self.bot_enabled = bot_enabled
        self.bot_difficulty = bot_difficulty
        self.player_count = 2 if mode == "1v1" else 4
        self.width = 64
        self.height = 40 if mode == "1v1" else 64
        self.generations_per_round = generations_per_round
        self.max_setup_cells = max_setup_cells
        self.round_time_limit_seconds = round_time_limit_seconds
        self.game_time_limit_seconds = game_time_limit_seconds
        self.max_turn_cells = max_turn_cells
        self.room_code = room_code
        self.neutral_zone = (
            neutral_zone_for(self.width, self.height) if game_type == "koth" else None
        )
        self.lock = threading.RLock()
        self.players = []
        self.tokens = {}
        self.cells = {}
        self.phase = "lobby"
        self.current_turn = None
        self.round_number = 0
        self.generation = 0
        self.winner = None
        self.started_at = None
        self.round_deadline = None
        self.round_submissions = {}
        self.message = "Waiting for players to join."
        self.previous_generation_scores = None
        self.reactions = {}
        self._territory_cache = {}
        self.setup_deadline = None
        # Frames of the last resolved round, so clients can animate it.
        self.frames = []
        self.frames_id = 0
        # Latest announcement (eliminations, rematch, ...) shown as a banner.
        self.event = {"id": 0, "text": ""}
        self.match_number = 1
        self._reset_match_state()

    def _reset_match_state(self):
        self.stats = {"attack_hits": {}, "peak_cells": {0: 0, 1: 0}}
        self.dead_margin = 0
        self.koth_scores = {0: 0, 1: 0}
        self.flags = {}
        self.draft_hands = {}
        self.replay_frames = []
        self.replay_margins = []

    # ----- Board geometry and ownership -----

    def _announce(self, text):
        self.event = {"id": self.event["id"] + 1, "text": text}

    def _territory(self, x, y):
        point = (x, y)
        cached = self._territory_cache.get(point)
        if cached is None:
            cached = board_territory(
                self.mode, self.width, self.height, x, y, self.neutral_zone
            )
            self._territory_cache[point] = cached
        return cached

    def _playable(self, x, y):
        return in_play(self.width, self.height, self.dead_margin, x, y)

    def _connected(self, area, other_area):
        return areas_connected(self.game_type, area, other_area)

    def _team(self, player_index):
        if self.game_type == "coop":
            return 0
        if self.mode == "1v1":
            return player_index
        return player_index % 2

    def _color_owner(self, color):
        for player in self.players:
            if player["color"] == color:
                return player["index"]
        return None

    def _owner(self, point, color):
        """Which player a living cell counts for (None for virus/neutral)."""
        if color in (VIRUS_COLOR, ATTACK_COLOR, None):
            return None
        if self.game_type == "open":
            return self._color_owner(color)
        area = self._territory(*point)
        return None if area == NEUTRAL_AREA else area

    def _team_cell_counts(self):
        counts = {0: 0, 1: 0}
        for point, color in self.cells.items():
            owner = self._owner(point, color)
            if owner is not None and owner < len(self.players):
                counts[self._team(owner)] += 1
        return counts

    def _player_cell_counts(self):
        counts = {player["index"]: 0 for player in self.players}
        for point, color in self.cells.items():
            owner = self._owner(point, color)
            if owner in counts:
                counts[owner] += 1
        return counts

    def _flag_cells(self):
        return {
            point
            for flag in self.flags.values()
            if flag["hp"] > 0
            for point in flag["cells"]
        }

    def _team_with_most_cells(self):
        current_scores = self._team_cell_counts()
        highest_score = max(current_scores.values())
        leaders = [
            team for team, score in current_scores.items()
            if score == highest_score
        ]
        if len(leaders) == 1:
            return leaders[0], "cell count"

        if self.previous_generation_scores is not None:
            previous_highest = max(self.previous_generation_scores.values())
            previous_leaders = [
                team
                for team, score in self.previous_generation_scores.items()
                if score == previous_highest
            ]
            if len(previous_leaders) == 1:
                return previous_leaders[0], "cell count before the last generation"

        return self.players[0]["team"], "host tie-break"

    def _team_label(self, team):
        if self.game_type == "coop":
            return "Your team"
        if self.mode == "1v1":
            return next(
                player["name"]
                for player in self.players
                if player["team"] == team
            )
        return f"Team {team + 1}"

    # ----- Joining and lobby -----

    def join(self, name, room_code, color=None):
        with self.lock:
            if room_code != self.room_code:
                raise ValueError("That room code is incorrect.")
            clean_name = " ".join(str(name).split())[:20] or f"Player {len(self.players) + 1}"
            used_colors = {player["color"] for player in self.players}
            if color is None:
                color = next(
                    (available for available in PLAYER_COLORS if available not in used_colors),
                    None,
                )
            if color not in PLAYER_COLORS:
                raise ValueError("Choose one of the 10 available player colors.")

            now = time.monotonic()
            reconnecting_player = next(
                (
                    player
                    for player in self.players
                    if not player.get("is_bot")
                    and player["name"] == clean_name
                    and player["color"] == color
                ),
                None,
            )
            if reconnecting_player is not None:
                if self.phase == "finished":
                    raise ValueError("This game has already finished.")
                if (
                    reconnecting_player["connected"]
                    and now - reconnecting_player["last_seen"]
                    < RECONNECT_TIMEOUT_SECONDS
                ):
                    raise ValueError(
                        "A player with this name and color is already connected."
                    )

                player_index = reconnecting_player["index"]
                for existing_token, existing_index in list(self.tokens.items()):
                    if existing_index == player_index:
                        del self.tokens[existing_token]
                token = secrets.token_urlsafe(24)
                self.tokens[token] = player_index
                reconnecting_player["connected"] = True
                reconnecting_player["last_seen"] = now
                if (
                    self.phase == "action"
                    and self.round_submissions.get(player_index, {}).get(
                        "disconnected"
                    )
                ):
                    del self.round_submissions[player_index]
                self.message = f"{clean_name} rejoined the game."
                return {
                    "token": token,
                    "player_index": player_index,
                    "state": self.state(),
                }

            if self.phase != "lobby":
                raise ValueError(
                    "This game has started. Rejoin using your original name and color."
                )
            if len(self.players) >= self.player_count:
                raise ValueError("This game is full.")
            if color in used_colors:
                raise ValueError("That color is already taken. Choose another color.")

            index = len(self.players)
            token = secrets.token_urlsafe(24)
            self.players.append(
                {
                    "index": index,
                    "name": clean_name,
                    "team": self._team(index),
                    "color": color,
                    "alive": True,
                    "connected": True,
                    "last_seen": now,
                }
            )
            self.tokens[token] = index

            if self.bot_enabled:
                for bot_index in range(1, self.player_count):
                    self.players.append(
                        {
                            "index": bot_index,
                            "name": f"Robot {bot_index}",
                            "team": self._team(bot_index),
                            "color": next(
                                available
                                for available in PLAYER_COLORS
                                if available not in {
                                    player["color"] for player in self.players
                                }
                            ),
                            "alive": True,
                            "connected": True,
                            "is_bot": True,
                        }
                    )
                self._enter_setup()
            elif len(self.players) == self.player_count:
                self._enter_setup()
            else:
                self.message = (
                    f"Waiting for players ({len(self.players)}/{self.player_count})."
                )
            return {"token": token, "player_index": index, "state": self.state()}

    def _authenticated_player(self, token):
        player_index = self.tokens.get(token)
        if player_index is None:
            raise ValueError("The game connection is not authorized.")
        player = self.players[player_index]
        player["last_seen"] = time.monotonic()
        player["connected"] = True
        return player_index

    def _disconnect_player(self, player):
        if not player["connected"]:
            return
        player["connected"] = False
        player["last_seen"] = time.monotonic()
        player_index = player["index"]
        for token, token_player_index in list(self.tokens.items()):
            if token_player_index == player_index:
                del self.tokens[token]
        if self.phase == "action" and player["alive"]:
            self.round_submissions.setdefault(
                player_index,
                {"cells": set(), "color": None, "disconnected": True},
            )
        self.message = f"{player['name']} disconnected; they can rejoin."

    def _mark_stale_players_disconnected(self):
        now = time.monotonic()
        for player in self.players:
            if (
                not player.get("is_bot")
                and player["connected"]
                and now - player["last_seen"] >= RECONNECT_TIMEOUT_SECONDS
            ):
                self._disconnect_player(player)
        if self.phase == "action" and self._all_alive_players_submitted():
            self._resolve_round()

    def _enter_setup(self):
        self.phase = "setup"
        self.setup_deadline = time.monotonic() + SETUP_TIME_LIMIT_SECONDS
        self.message = (
            "Draw your starting pattern in your own territory. "
            "The game starts automatically when the setup timer ends."
        )
        if self.game_type == "flag":
            self.flags = {}
            for player in self.players:
                center_x, center_y = territory_center(
                    self.mode, self.width, self.height, player["index"]
                )
                cells = {
                    (center_x + dx, center_y + dy)
                    for dx in (0, 1)
                    for dy in (0, 1)
                }
                self.flags[player["index"]] = {"cells": cells, "hp": FLAG_HIT_POINTS}
                for point in cells:
                    self.cells[point] = player["color"]

    def start(self, token):
        with self.lock:
            self._finish_if_time_expired()
            player_index = self._authenticated_player(token)
            if player_index != 0:
                raise ValueError("Only the host can start the game.")
            if self.phase != "setup":
                raise ValueError("Wait until all players have joined.")
            self._start_match()

    def _start_match(self):
        if self.bot_enabled:
            for player_index in range(1, self.player_count):
                center_x, center_y = territory_center(
                    self.mode, self.width, self.height, player_index
                )
                start_x, start_y = center_x - 1, center_y - 8
                for offset_x, offset_y in BOT_START_OFFSETS:
                    point = (start_x + offset_x, start_y + offset_y)
                    self.cells[point] = self.players[player_index]["color"]
        self.phase = "action"
        self.setup_deadline = None
        self.started_at = time.monotonic()
        self.replay_frames = [self._frame(self.cells)]
        self.replay_margins = [self.dead_margin]
        self._announce(f"{GAME_TYPES[self.game_type]} - good luck!")
        self._begin_round()

    def _start_if_setup_expired(self):
        if (
            self.phase == "setup"
            and self.setup_deadline is not None
            and time.monotonic() >= self.setup_deadline
        ):
            self._start_match()

    def rematch(self, token):
        with self.lock:
            player_index = self._authenticated_player(token)
            if player_index != 0:
                raise ValueError("Only the host can start a rematch.")
            if self.phase != "finished":
                raise ValueError("A rematch is only possible after a game ends.")
            self.cells = {}
            self.round_number = 0
            self.generation = 0
            self.winner = None
            self.started_at = None
            self.round_deadline = None
            self.round_submissions = {}
            self.previous_generation_scores = None
            self.reactions = {}
            self.frames = []
            self.frames_id += 1
            self._reset_match_state()
            self.match_number += 1
            for player in self.players:
                player["alive"] = True
            self._enter_setup()
            self._announce(f"Rematch! Game {self.match_number} is starting.")

    def leave(self, token):
        with self.lock:
            self._finish_if_time_expired()
            player_index = self._authenticated_player(token)
            player = self.players[player_index]
            self._disconnect_player(player)
            if self.phase == "action" and self._all_alive_players_submitted():
                self._resolve_round()

    # ----- Player actions -----

    def _cells_from_card(self, player_index, card):
        if not isinstance(card, dict):
            raise ValueError("Invalid card.")
        name = card.get("name")
        anchor = card.get("anchor")
        rotation = card.get("rotation", 0)
        if name not in self.draft_hands.get(player_index, ()):
            raise ValueError("That card is not in your hand.")
        if (
            not isinstance(anchor, list)
            or len(anchor) != 2
            or type(anchor[0]) is not int
            or type(anchor[1]) is not int
            or type(rotation) is not int
        ):
            raise ValueError("Invalid card position.")
        cells = card_cells(
            name, tuple(anchor), rotation % 4, self._territory, self._playable
        )
        if not cells:
            raise ValueError("The card doesn't fit there.")
        return [list(point) for point in sorted(cells)], name

    def submit_stroke(self, token, cells, round_number, card=None):
        with self.lock:
            self._start_if_setup_expired()
            self._finish_if_time_expired()
            self._finish_round_if_expired()
            player_index = self._authenticated_player(token)
            if round_number != self.round_number:
                raise ValueError("This drawing belongs to an earlier round.")
            player = self.players[player_index]
            if not player["alive"]:
                raise ValueError("You have been eliminated.")
            if not isinstance(cells, list):
                raise ValueError("A drawing must be a list of cells.")

            card_name = None
            if self.phase == "action" and self.draft:
                if card is not None:
                    cells, card_name = self._cells_from_card(player_index, card)
                elif cells:
                    raise ValueError("In card mode, pick a card from your hand.")

            if self.phase == "setup" and (
                not cells or len(cells) > self.max_setup_cells
            ):
                raise ValueError(
                    f"A starting drawing must contain between 1 and "
                    f"{self.max_setup_cells} cells."
                )
            if (
                self.phase == "action"
                and card_name is None
                and len(cells) > self.max_turn_cells
            ):
                raise ValueError(
                    f"A round can contain at most {self.max_turn_cells} cells."
                )

            own_flag_cells = {
                point
                for owner, flag in self.flags.items()
                if flag["hp"] > 0 and self._team(owner) == self._team(player_index)
                for point in flag["cells"]
            }
            flag_cells = self._flag_cells()
            checked_cells = []
            seen = set()
            for point in cells:
                if (
                    not isinstance(point, list)
                    or len(point) != 2
                    or type(point[0]) is not int
                    or type(point[1]) is not int
                ):
                    raise ValueError("The drawing contains an invalid cell.")
                x, y = point
                if not (0 <= x < self.width and 0 <= y < self.height):
                    raise ValueError("You can only draw inside the game board.")
                if not self._playable(x, y):
                    raise ValueError("That part of the board has collapsed.")
                if (x, y) in own_flag_cells and card_name != BOMB_CARD:
                    raise ValueError("You can't draw on your own flag.")
                seen.add((x, y))
                checked_cells.append((x, y))

            destroy_only = False
            if self.phase == "setup":
                target_area = player_index
                color = player["color"]
                existing_cells = {
                    point
                    for point in self.cells
                    if self._territory(*point) == player_index
                } - flag_cells
                if len(existing_cells | seen) > self.max_setup_cells:
                    raise ValueError(
                        f"Your starting pattern can contain at most "
                        f"{self.max_setup_cells} cells."
                    )
            elif self.phase == "action":
                if player_index in self.round_submissions:
                    raise ValueError("You have already submitted this round.")
                if seen:
                    target_area = self._territory(*checked_cells[0])
                    if any(self._territory(*point) != target_area for point in seen):
                        raise ValueError(
                            "One round's drawing must stay in one territory."
                        )
                    if target_area == NEUTRAL_AREA:
                        raise ValueError(
                            "You can't draw on the hill - grow your cells into it!"
                        )
                    if target_area != player_index:
                        if self._team(target_area) == self._team(player_index):
                            raise ValueError(
                                "You can attack opponents, not a teammate."
                            )
                        if card_name not in (None, BOMB_CARD):
                            raise ValueError(
                                "Pattern cards go in your own territory. "
                                "Use a Bomb to attack."
                            )
                        color = ATTACK_COLOR
                    else:
                        if card_name == BOMB_CARD:
                            if self.game_type != "coop":
                                raise ValueError("Bombs go in an enemy territory.")
                            destroy_only = True  # Clears virus cells only.
                        color = player["color"]
                else:
                    color = None
            else:
                raise ValueError("The game is not accepting drawings right now.")

            if seen and any(
                self._territory(x, y) != target_area for x, y in checked_cells
            ):
                raise ValueError("Drawings must stay inside the selected territory.")

            if self.phase == "setup":
                for point in seen:
                    self.cells[point] = color
            else:
                self.round_submissions[player_index] = {
                    "cells": seen,
                    "color": color,
                    "destroy_only": destroy_only,
                }
                if self.bot_enabled:
                    self._submit_bot_turn()
                if self._all_alive_players_submitted():
                    self._resolve_round()

    def erase_cells(self, token, cells, round_number):
        with self.lock:
            player_index = self._authenticated_player(token)
            if self.phase != "setup":
                raise ValueError("Cells can only be erased during setup.")
            if round_number != self.round_number:
                raise ValueError("This drawing belongs to an earlier round.")
            if not isinstance(cells, list) or len(cells) > self.max_setup_cells:
                raise ValueError("The eraser request contains invalid cells.")

            flag_cells = self._flag_cells()
            for point in cells:
                if (
                    not isinstance(point, list)
                    or len(point) != 2
                    or type(point[0]) is not int
                    or type(point[1]) is not int
                ):
                    raise ValueError("The eraser request contains an invalid cell.")
                x, y = point
                if (
                    not (0 <= x < self.width and 0 <= y < self.height)
                    or self._territory(x, y) != player_index
                ):
                    raise ValueError("You can only erase cells in your own territory.")
                if (x, y) not in flag_cells:
                    self.cells.pop((x, y), None)

    def react(self, token, reaction):
        """Show an emoji or quick-chat message above the player's territory.

        Eliminated players stay as spectators and can still react.
        """
        with self.lock:
            self._start_if_setup_expired()
            self._finish_if_time_expired()
            self._finish_round_if_expired()
            player_index = self._authenticated_player(token)
            if not isinstance(reaction, str) or (
                reaction not in REACTION_EMOJIS and reaction not in QUICK_CHAT
            ):
                raise ValueError("Choose a supported reaction.")
            if self.phase not in ("setup", "action", "finished"):
                raise ValueError("Reactions are only available during a game.")
            is_chat = reaction in QUICK_CHAT
            self.reactions[player_index] = {
                "emoji": QUICK_CHAT[reaction] if is_chat else REACTION_EMOJIS[reaction],
                "kind": "chat" if is_chat else "emoji",
                "expires_at": time.monotonic() + REACTION_DISPLAY_SECONDS,
            }

    def replay(self, token):
        with self.lock:
            self._authenticated_player(token)
            frames = self.replay_frames
            margins = self.replay_margins
            if len(frames) > REPLAY_FRAME_LIMIT:
                step = len(frames) / REPLAY_FRAME_LIMIT
                picks = [int(index * step) for index in range(REPLAY_FRAME_LIMIT)]
                picks.append(len(frames) - 1)
                frames = [self.replay_frames[index] for index in picks]
                margins = [self.replay_margins[index] for index in picks]
            return {
                "frames": frames,
                "margins": margins,
                "flags": [
                    [list(point) for point in sorted(flag["cells"])]
                    for flag in self.flags.values()
                ],
                "width": self.width,
                "height": self.height,
                "mode": self.mode,
                "neutral_zone": self.neutral_zone,
                "players": [
                    {"index": p["index"], "name": p["name"], "color": p["color"]}
                    for p in self.players
                ],
            }

    # ----- Rounds -----

    def _begin_round(self):
        self.round_number += 1
        self.current_turn = None
        self.round_deadline = (
            time.monotonic() + self.round_time_limit_seconds
        )
        self.round_submissions = {}
        self.message = (
            f"Round {self.round_number}: all players draw at the same time. "
            f"You have {self.round_time_limit_seconds} seconds."
        )
        if self.draft:
            self.draft_hands = {
                player["index"]: random.sample(DRAFT_CARDS, DRAFT_HAND_SIZE)
                for player in self.players
                if player["alive"]
            }
        if self.game_type == "coop" and self.round_number >= 2:
            self._spawn_virus()

    def _spawn_virus(self):
        """Launch virus gliders from the edges of every living player's land."""
        directions = ((1, 1), (-1, 1), (-1, -1), (1, -1))  # Per rotation.
        count = 1 + (self.round_number - 1) // 6
        flag_cells = self._flag_cells()
        spawned = 0
        for player in self.players:
            if not player["alive"]:
                continue
            area = player["index"]
            x1, y1, x2, y2 = territory_bounds(self.mode, self.width, self.height, area)
            center_x, center_y = (x1 + x2) // 2, (y1 + y2) // 2
            for _ in range(count):
                for _attempt in range(10):
                    side = random.randrange(4)
                    if side == 0:
                        start = (random.randrange(x1 + 1, x2 - 4), y1 + 1)
                    elif side == 1:
                        start = (random.randrange(x1 + 1, x2 - 4), y2 - 4)
                    elif side == 2:
                        start = (x1 + 1, random.randrange(y1 + 1, y2 - 4))
                    else:
                        start = (x2 - 4, random.randrange(y1 + 1, y2 - 4))
                    direction = (
                        1 if center_x >= start[0] else -1,
                        1 if center_y >= start[1] else -1,
                    )
                    rotation = directions.index(direction)
                    glider = {
                        (start[0] + x, start[1] + y)
                        for x, y in rotate_pattern(PATTERNS["Glider"], rotation)
                    }
                    if all(
                        self._territory(*point) == area
                        and self._playable(*point)
                        and point not in self.cells
                        and point not in flag_cells
                        for point in glider
                    ):
                        for point in glider:
                            self.cells[point] = VIRUS_COLOR
                        spawned += 1
                        break
        if spawned:
            self.message += f"  The virus attacks with {spawned} glider(s)!"

    def _all_alive_players_submitted(self):
        return all(
            not player["alive"] or player["index"] in self.round_submissions
            for player in self.players
        )

    def _finish_round_if_expired(self):
        if (
            self.phase == "action"
            and self.round_deadline is not None
            and time.monotonic() >= self.round_deadline
        ):
            self._resolve_round()

    def _resolve_round(self):
        """Apply everyone's drawings at once, then run the generations.

        Own-territory drawings add cells (and destroy virus cells they touch).
        Attack drawings (red) destroy enemy cells they land on, or damage a
        flag. Every step is recorded in self.frames so clients can animate.
        """
        if self.bot_enabled:
            self._submit_bot_turn()
        hits = self.stats["attack_hits"]
        flag_cells = self._flag_cells()
        attacks = []
        for player_index in sorted(self.round_submissions):
            submission = self.round_submissions[player_index]
            if submission["color"] == ATTACK_COLOR:
                attacks.append((player_index, submission["cells"]))
                continue
            for point in submission["cells"]:
                if self.cells.get(point) == VIRUS_COLOR:
                    del self.cells[point]
                    hits[player_index] = hits.get(player_index, 0) + 1
                elif point in flag_cells or submission.get("destroy_only"):
                    continue
                else:
                    self.cells[point] = submission["color"]

        frames = []
        if attacks:
            marked_cells = dict(self.cells)
            for _player_index, cells in attacks:
                for point in cells:
                    marked_cells[point] = ATTACK_COLOR
            frames.append(self._frame(marked_cells))
            for player_index, cells in attacks:
                for owner, flag in self.flags.items():
                    if flag["hp"] > 0 and cells & flag["cells"]:
                        flag["hp"] -= 1
                        name = self.players[owner]["name"]
                        if flag["hp"] <= 0:
                            for point in flag["cells"]:
                                self.cells.pop(point, None)
                            self._announce(f"{name}'s flag was destroyed!")
                        else:
                            self._announce(
                                f"{name}'s flag was hit! {flag['hp']} hit(s) left."
                            )
                destroyed = 0
                for point in cells - flag_cells:
                    if self.cells.pop(point, None) is not None:
                        destroyed += 1
                hits[player_index] = hits.get(player_index, 0) + destroyed

        if (
            self.game_type == "royale"
            and self.round_number % ROYALE_SHRINK_EVERY == 0
        ):
            self._shrink_board()
        frames.append(self._frame(self.cells))

        self._advance_life(frames)
        self.frames = frames
        self.frames_id += 1
        self.replay_frames.extend(frames)
        self.replay_margins.extend([self.dead_margin] * len(frames))
        if len(self.replay_frames) > REPLAY_FRAME_LIMIT * 2:
            self.replay_frames = self.replay_frames[::2]
            self.replay_margins = self.replay_margins[::2]
        if self.phase == "finished":
            return
        self._begin_round()

    def _shrink_board(self):
        max_margin = min(self.width, self.height) // 2 - 2
        if self.dead_margin >= max_margin:
            return
        self.dead_margin = min(max_margin, self.dead_margin + ROYALE_SHRINK_STEP)
        self.cells = {
            point: color
            for point, color in self.cells.items()
            if self._playable(*point)
        }
        self._announce("The board is shrinking!")

    @staticmethod
    def _frame(cells):
        return [[x, y, color] for (x, y), color in cells.items()]

    # ----- Robots -----

    def _area_allowed(self, area):
        def allowed(point):
            x, y = point
            return (
                0 <= x < self.width
                and 0 <= y < self.height
                and self._playable(x, y)
                and self._territory(x, y) == area
            )
        return allowed

    def _area_cells(self, area, own_only=True):
        cells = set()
        for point, color in self.cells.items():
            if self._territory(*point) != area:
                continue
            if own_only and color == VIRUS_COLOR:
                continue
            cells.add(point)
        return cells

    def _empty_neighbors(self, cells, allowed):
        frontier = set()
        for x, y in cells:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    point = (x + dx, y + dy)
                    if (
                        (dx or dy)
                        and point not in cells
                        and point not in self.cells
                        and allowed(point)
                    ):
                        frontier.add(point)
        return frontier

    def _bot_frontier(self, bot_index):
        own_cells = self._area_cells(bot_index)
        allowed = self._area_allowed(bot_index)
        frontier = self._empty_neighbors(own_cells, allowed)
        if not frontier:
            frontier = {
                (x, y)
                for x in range(self.width)
                for y in range(self.height)
                if allowed((x, y)) and (x, y) not in self.cells
            }
        return own_cells, allowed, list(frontier)

    def _plan_bot_growth(self, bot_index, plans):
        """Try several placements and keep the one that grows the most.

        Each candidate is simulated for a full round, so the robot actually
        "looks ahead" instead of placing cells blindly.
        """
        own_cells, allowed, frontier = self._bot_frontier(bot_index)
        if not frontier:
            return set()
        limit = self.max_turn_cells
        candidates = []
        for _ in range(plans):
            size = random.randint(max(1, limit // 2), limit)
            candidates.append(set(random.sample(frontier, min(size, len(frontier)))))
        r_pentomino = PATTERNS["R-pentomino"]
        if limit >= len(r_pentomino) and plans >= 6:
            for _ in range(3):
                anchor_x, anchor_y = random.choice(frontier)
                stamp = {
                    (anchor_x + x, anchor_y + y)
                    for x, y in rotate_pattern(r_pentomino, random.randrange(4))
                }
                if all(allowed(point) for point in stamp):
                    candidates.append(stamp - own_cells - set(self.cells))
        return self._best_growth(own_cells, allowed, candidates)

    def _best_growth(self, own_cells, allowed, candidates):
        best_plan, best_score = set(), -1
        for plan in candidates:
            result = simulate(
                own_cells | plan, self.generations_per_round, allowed=allowed
            )
            if len(result) > best_score:
                best_plan, best_score = plan, len(result)
        return best_plan

    def _plan_bot_attack(self, target_area, plans, limit=None):
        """Pick enemy cells whose removal leaves the fewest survivors."""
        enemy_cells = self._area_cells(target_area)
        flag = self.flags.get(target_area)
        if flag and flag["hp"] > 0:
            # Always hit the flag: it is the fastest way to win.
            flag_point = sorted(flag["cells"])[0]
            others = sorted(enemy_cells - flag["cells"])[: (limit or self.max_turn_cells) - 1]
            return {flag_point, *others}
        if not enemy_cells:
            return set()
        allowed = self._area_allowed(target_area)
        limit = min(limit or self.max_turn_cells, len(enemy_cells))
        enemy_list = list(enemy_cells)

        def crowding(point):
            x, y = point
            return sum(
                (x + dx, y + dy) in enemy_cells
                for dx in (-1, 0, 1)
                for dy in (-1, 0, 1)
                if dx or dy
            )

        candidates = [set(sorted(enemy_list, key=crowding, reverse=True)[:limit])]
        for _ in range(plans):
            candidates.append(set(random.sample(enemy_list, limit)))
        best_plan, best_score = set(), None
        for plan in candidates:
            result = simulate(
                enemy_cells - plan, self.generations_per_round, allowed=allowed
            )
            if best_score is None or len(result) < best_score:
                best_plan, best_score = plan, len(result)
        return best_plan

    def _enemy_targets(self, bot_index):
        return [
            area
            for area in range(self.player_count)
            if self._team(area) != self._team(bot_index)
            and self.players[area]["alive"]
            and self._area_cells(area)
        ]

    def _plan_bot_card(self, bot_index, settings):
        """Choose a card from the robot's hand and where to put it."""
        hand = self.draft_hands.get(bot_index, [])
        own_cells, allowed, frontier = self._bot_frontier(bot_index)
        color = self.players[bot_index]["color"]
        virus = [
            point for point, cell_color in self.cells.items()
            if cell_color == VIRUS_COLOR and self._territory(*point) == bot_index
        ]
        if BOMB_CARD in hand and self.game_type == "coop" and virus:
            anchor = random.choice(virus)
            return BOMB_CARD, anchor, 0, color
        enemies = self._enemy_targets(bot_index)
        if (
            BOMB_CARD in hand
            and enemies
            and self.game_type != "coop"
            and random.random() < settings["attack"] + 0.2
        ):
            target = random.choice(enemies)
            plan = self._plan_bot_attack(target, settings["plans"], limit=1)
            if plan:
                return BOMB_CARD, next(iter(plan)), 0, ATTACK_COLOR
        best = None
        for name in hand:
            if name == BOMB_CARD:
                continue
            for _ in range(max(1, settings["plans"] // 2)):
                if not frontier:
                    break
                anchor = random.choice(frontier)
                rotation = random.randrange(4)
                cells = card_cells(name, anchor, rotation, self._territory, self._playable)
                if not cells or not all(
                    allowed(point) and point not in self._flag_cells() for point in cells
                ):
                    continue
                score = len(simulate(
                    own_cells | cells, self.generations_per_round, allowed=allowed
                ))
                if best is None or score > best[0]:
                    best = (score, name, anchor, rotation)
        if best is None:
            return None
        return best[1], best[2], best[3], color

    def _submit_bot_turn(self):
        if not self.bot_enabled or self.phase != "action":
            return
        settings = BOT_DIFFICULTIES[self.bot_difficulty]
        for bot_index in range(1, self.player_count):
            if (
                not self.players[bot_index]["alive"]
                or bot_index in self.round_submissions
            ):
                continue
            own_color = self.players[bot_index]["color"]
            submission = {"cells": set(), "color": None, "destroy_only": False}
            if self.draft:
                choice = self._plan_bot_card(bot_index, settings)
                if choice is not None:
                    name, anchor, rotation, color = choice
                    cells = card_cells(
                        name, anchor, rotation, self._territory, self._playable
                    )
                    submission = {
                        "cells": cells,
                        "color": color,
                        "destroy_only": name == BOMB_CARD and color != ATTACK_COLOR,
                    }
                self.round_submissions[bot_index] = submission
                continue

            virus = [
                point for point, color in self.cells.items()
                if color == VIRUS_COLOR and self._territory(*point) == bot_index
            ]
            enemies = self._enemy_targets(bot_index)
            own_count = len(self._area_cells(bot_index))
            if virus:
                cells = set(random.sample(virus, min(len(virus), self.max_turn_cells)))
                submission = {"cells": cells, "color": own_color, "destroy_only": True}
            elif (
                enemies
                and (own_count >= 8 or self.game_type == "flag")
                and random.random() < settings["attack"]
            ):
                target_area = random.choice(enemies)
                submission["cells"] = self._plan_bot_attack(target_area, settings["plans"])
                submission["color"] = ATTACK_COLOR
            else:
                submission["cells"] = self._plan_bot_growth(bot_index, settings["plans"])
                submission["color"] = own_color
            self.round_submissions[bot_index] = submission

    # ----- Life -----

    def _advance_life(self, frames=None):
        flag_colors = {
            point: self.players[owner]["color"]
            for owner, flag in self.flags.items()
            if flag["hp"] > 0
            for point in flag["cells"]
        }
        for _ in range(self.generations_per_round):
            self.previous_generation_scores = self._team_cell_counts()
            self.cells = board_life_step(
                self.cells, self.width, self.height, self._territory,
                self._playable, self.game_type, flag_colors,
            )
            self.generation += 1
            if frames is not None:
                frames.append(self._frame(self.cells))
            for team, count in self._team_cell_counts().items():
                peaks = self.stats["peak_cells"]
                peaks[team] = max(peaks.get(team, 0), count)

        self._check_eliminations()
        if self.game_type == "coop":
            self._check_coop_end()
        elif self.game_type == "koth":
            self._score_hill()
            if self.phase != "finished":
                self._check_last_team_standing()
        else:
            self._check_last_team_standing()

    def _check_eliminations(self):
        if self.game_type == "flag":
            alive_owners = {
                owner for owner, flag in self.flags.items() if flag["hp"] > 0
            }
        else:
            alive_owners = {
                self._owner(point, color) for point, color in self.cells.items()
            }
        eliminated = []
        for player in self.players:
            if player["alive"] and player["index"] not in alive_owners:
                player["alive"] = False
                eliminated.append(player["name"])
        if eliminated:
            self._announce(
                f"{' and '.join(eliminated)} "
                f"{'has' if len(eliminated) == 1 else 'have'} been eliminated!"
            )

    def _finish(self, winner, message):
        self.phase = "finished"
        self.current_turn = None
        self.winner = winner
        self.message = message

    def _check_last_team_standing(self):
        alive_teams = {player["team"] for player in self.players if player["alive"]}
        if len(alive_teams) > 1:
            return
        if alive_teams:
            winner = next(iter(alive_teams))
            self._finish(winner, f"{self._team_label(winner)} wins!")
        else:
            winner, reason = self._team_with_most_cells()
            self._finish(
                winner,
                f"No players survived. {self._team_label(winner)} wins by {reason}.",
            )

    def _check_coop_end(self):
        if not any(player["alive"] for player in self.players):
            self._finish(None, "The virus took over. Better luck next time!")
        elif self.round_number >= COOP_SURVIVE_ROUNDS:
            self._finish(
                0, f"You survived {COOP_SURVIVE_ROUNDS} rounds of virus attacks!"
            )

    def _score_hill(self):
        x1, y1, x2, y2 = self.neutral_zone
        hill = {0: 0, 1: 0}
        for (x, y), color in self.cells.items():
            if x1 <= x < x2 and y1 <= y < y2:
                owner = self._color_owner(color)
                if owner is not None:
                    hill[self._team(owner)] += 1
        if hill[0] == hill[1]:
            return
        leader = 0 if hill[0] > hill[1] else 1
        self.koth_scores[leader] += 1
        self.message = (
            f"{self._team_label(leader)} holds the hill "
            f"({hill[leader]} vs {hill[1 - leader]} cells) and scores!"
        )
        if self.koth_scores[leader] >= KOTH_TARGET_POINTS:
            self._finish(
                leader,
                f"{self._team_label(leader)} is King of the Hill with "
                f"{KOTH_TARGET_POINTS} points!",
            )

    def _finish_if_time_expired(self):
        if (
            self.phase != "action"
            or self.started_at is None
            or time.monotonic() - self.started_at < self.game_time_limit_seconds
        ):
            return
        self._announce("Time is up!")
        if self.game_type == "coop":
            if any(player["alive"] for player in self.players):
                self._finish(0, "Time is up - you held off the virus!")
            else:
                self._finish(None, "The virus took over.")
            return
        if self.game_type == "koth" and self.koth_scores[0] != self.koth_scores[1]:
            leader = 0 if self.koth_scores[0] > self.koth_scores[1] else 1
            self._finish(
                leader, f"Time is up. {self._team_label(leader)} wins on hill points."
            )
            return
        winner, reason = self._team_with_most_cells()
        self._finish(winner, f"Time is up. {self._team_label(winner)} wins by {reason}.")

    # ----- Public state -----

    def state(self, known_frames_id=None):
        """Return the public game state.

        Animation frames are large, so they are only included when the
        caller hasn't seen the latest set yet (known_frames_id differs).
        """
        with self.lock:
            self._mark_stale_players_disconnected()
            self._start_if_setup_expired()
            self._finish_if_time_expired()
            self._finish_round_if_expired()
            now = time.monotonic()
            self.reactions = {
                player_index: reaction
                for player_index, reaction in self.reactions.items()
                if reaction["expires_at"] > now
            }
            time_remaining = None
            if self.phase == "action" and self.started_at is not None:
                time_remaining = max(
                    0,
                    self.game_time_limit_seconds
                    - int(time.monotonic() - self.started_at),
                )
            round_time_remaining = None
            if self.phase == "action" and self.round_deadline is not None:
                round_time_remaining = max(
                    0, math.ceil(self.round_deadline - time.monotonic())
                )
            setup_time_remaining = None
            if self.phase == "setup" and self.setup_deadline is not None:
                setup_time_remaining = max(
                    0, math.ceil(self.setup_deadline - time.monotonic())
                )
            include_frames = known_frames_id != self.frames_id
            return {
                "mode": self.mode,
                "game_type": self.game_type,
                "draft": self.draft,
                "bot_difficulty": self.bot_difficulty if self.bot_enabled else None,
                "width": self.width,
                "height": self.height,
                "phase": self.phase,
                "players": [
                    {
                        key: value
                        for key, value in player.items()
                        if key != "last_seen"
                    }
                    for player in self.players
                ],
                "cells": [
                    [x, y, color] for (x, y), color in self.cells.items()
                ],
                "current_turn": self.current_turn,
                "round": self.round_number,
                "generation": self.generation,
                "winner": self.winner,
                "message": self.message,
                "generations_per_round": self.generations_per_round,
                "max_setup_cells": self.max_setup_cells,
                "round_time_limit_seconds": self.round_time_limit_seconds,
                "game_time_limit_seconds": self.game_time_limit_seconds,
                "max_turn_cells": self.max_turn_cells,
                "time_remaining": time_remaining,
                "round_time_remaining": round_time_remaining,
                "submitted_players": sorted(self.round_submissions),
                "reactions": [
                    {
                        "player_index": player_index,
                        "emoji": reaction["emoji"],
                        "kind": reaction.get("kind", "emoji"),
                    }
                    for player_index, reaction in self.reactions.items()
                ],
                "setup_time_remaining": setup_time_remaining,
                "scores": {
                    str(team): count
                    for team, count in self._team_cell_counts().items()
                },
                "player_cells": {
                    str(index): count
                    for index, count in self._player_cell_counts().items()
                },
                "stats": {
                    "attack_hits": {
                        str(index): hits
                        for index, hits in self.stats["attack_hits"].items()
                    },
                    "peak_cells": {
                        str(team): peak
                        for team, peak in self.stats["peak_cells"].items()
                    },
                },
                "neutral_zone": list(self.neutral_zone) if self.neutral_zone else None,
                "koth_scores": {str(team): score for team, score in self.koth_scores.items()},
                "koth_target": KOTH_TARGET_POINTS,
                "dead_margin": self.dead_margin,
                "flags": {
                    str(owner): {
                        "cells": [list(point) for point in sorted(flag["cells"])],
                        "hp": flag["hp"],
                    }
                    for owner, flag in self.flags.items()
                },
                "coop_rounds": COOP_SURVIVE_ROUNDS,
                "draft_hands": {
                    str(index): hand for index, hand in self.draft_hands.items()
                },
                "event": dict(self.event),
                "match_number": self.match_number,
                "frames_id": self.frames_id,
                "frames": self.frames if include_frames else None,
                "available_colors": [
                    color
                    for color in PLAYER_COLORS
                    if color not in {player["color"] for player in self.players}
                ],
            }


class _GameRequestHandler(socketserver.StreamRequestHandler):
    def handle(self):
        try:
            self.request.settimeout(10.0)
            raw_request = self.rfile.readline(65537)
            if len(raw_request) > 65536:
                raise ValueError("The request is too large.")
            request = json.loads(raw_request.decode("utf-8"))
            response = self.server.dispatch(request)
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
            response = {"error": str(error)}
        except (ConnectionError, OSError):
            return

        try:
            self.wfile.write(json.dumps(response).encode("utf-8") + b"\n")
        except (ConnectionError, OSError):
            return


class _GameTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, room):
        self.room = room
        super().__init__(address, _GameRequestHandler)

    def dispatch(self, request):
        if not isinstance(request, dict):
            raise ValueError("Invalid game request.")
        action = request.get("action")
        if action == "join":
            return self.room.join(
                request.get("name", ""),
                request.get("code", ""),
                request.get("color"),
            )
        token = request.get("token", "")
        if action == "state":
            self.room._authenticated_player(token)
            return {"state": self.room.state(request.get("frames_id"))}
        if action == "rematch":
            self.room.rematch(token)
            return {"state": self.room.state()}
        if action == "start":
            self.room.start(token)
            return {"state": self.room.state()}
        if action == "leave":
            self.room.leave(token)
            return {"state": self.room.state()}
        if action == "replay":
            return {"replay": self.room.replay(token)}
        if action == "stroke":
            self.room.submit_stroke(
                token, request.get("cells"), request.get("round"), request.get("card")
            )
            return {"state": self.room.state()}
        if action == "erase":
            self.room.erase_cells(
                token, request.get("cells"), request.get("round")
            )
            return {"state": self.room.state()}
        if action == "react":
            self.room.react(token, request.get("reaction"))
            return {"state": self.room.state()}
        raise ValueError("Unknown game request.")


class GameServer:
    def __init__(
        self,
        mode,
        generations_per_round=10,
        bind_address="0.0.0.0",
        bot_enabled=False,
        max_setup_cells=MAX_SETUP_CELLS,
        round_time_limit_seconds=ROUND_TIME_LIMIT_SECONDS,
        game_time_limit_seconds=GAME_TIME_LIMIT_SECONDS,
        max_turn_cells=DEFAULT_TURN_CELLS,
        host_name="Player",
        announce=False,
        game_type="classic",
        draft=False,
        bot_difficulty=DEFAULT_BOT_DIFFICULTY,
    ):
        self.room_code = f"{secrets.randbelow(1_000_000):06d}"
        self.room = GameRoom(
            mode,
            generations_per_round,
            self.room_code,
            bot_enabled=bot_enabled,
            max_setup_cells=max_setup_cells,
            round_time_limit_seconds=round_time_limit_seconds,
            game_time_limit_seconds=game_time_limit_seconds,
            max_turn_cells=max_turn_cells,
            game_type=game_type,
            draft=draft,
            bot_difficulty=bot_difficulty,
        )
        self.server = _GameTCPServer((bind_address, PORT), self.room)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.bind_address = bind_address
        self.host_name = host_name
        self.announce = announce
        self.announce_stop = threading.Event()

    def start(self):
        self.thread.start()
        if self.announce:
            threading.Thread(target=self._announce_loop, daemon=True).start()

    def _announce_loop(self):
        """Broadcast this game on the local network so Join can find it.

        The room code is NOT broadcast: players still need it from the host.
        """
        try:
            sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sender.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        except OSError:
            LOGGER.exception("Could not start LAN discovery.")
            return
        with sender:
            while not self.announce_stop.is_set():
                with self.room.lock:
                    humans = sum(
                        1 for player in self.room.players if not player.get("is_bot")
                    )
                    payload = {
                        "magic": DISCOVERY_MAGIC,
                        "host": self.bind_address,
                        "name": self.host_name,
                        "mode": self.room.mode,
                        "players": humans,
                        "capacity": self.room.player_count,
                        "phase": self.room.phase,
                        "game_type": self.room.game_type,
                    }
                try:
                    sender.sendto(
                        json.dumps(payload).encode("utf-8"),
                        ("255.255.255.255", DISCOVERY_PORT),
                    )
                except OSError:
                    pass
                self.announce_stop.wait(DISCOVERY_INTERVAL_SECONDS)

    def close(self):
        self.announce_stop.set()
        if self.thread.is_alive():
            self.server.shutdown()
        self.server.server_close()


def discover_games(listen_seconds=DISCOVERY_LISTEN_SECONDS):
    """Listen for game broadcasts on the LAN and return the games found."""
    found = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("", DISCOVERY_PORT))
        deadline = time.monotonic() + listen_seconds
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            listener.settimeout(remaining)
            try:
                data, (sender_ip, _port) = listener.recvfrom(4096)
            except socket.timeout:
                break
            try:
                game = json.loads(data.decode("utf-8"))
            except (UnicodeDecodeError, ValueError):
                continue
            if not isinstance(game, dict) or game.get("magic") != DISCOVERY_MAGIC:
                continue
            host = game.get("host") or sender_ip
            found[host] = {
                "host": str(host),
                "name": str(game.get("name", "Player"))[:20],
                "mode": "Duo" if game.get("mode") == "2v2" else "Solo",
                "players": int(game.get("players", 0)),
                "capacity": int(game.get("capacity", 2)),
                "phase": str(game.get("phase", "")),
                "game_type": GAME_TYPES.get(game.get("game_type"), "Classic"),
            }
    return list(found.values())


class GameClient:
    def __init__(self, host, name, room_code, color=None):
        self.host = host
        self.name = name
        self.room_code = room_code
        self.color = color
        self.token = None
        self.player_index = None

    def _request(self, payload):
        with socket.create_connection((self.host, PORT), timeout=2.0) as connection:
            connection.settimeout(2.0)
            with connection.makefile("rwb") as stream:
                stream.write(json.dumps(payload).encode("utf-8") + b"\n")
                stream.flush()
                line = stream.readline(16_000_001)
        if not line:
            raise ConnectionError("The host closed the connection.")
        response = json.loads(line.decode("utf-8"))
        if "error" in response:
            raise ValueError(response["error"])
        return response

    def join(self):
        response = self._request(
            {
                "action": "join",
                "name": self.name,
                "code": self.room_code,
                "color": self.color,
            }
        )
        self.token = response["token"]
        self.player_index = response["player_index"]
        return response["state"]

    def get_state(self, known_frames_id=None):
        return self._request(
            {"action": "state", "token": self.token, "frames_id": known_frames_id}
        )["state"]

    def rematch(self):
        return self._request({"action": "rematch", "token": self.token})["state"]

    def start_game(self):
        return self._request({"action": "start", "token": self.token})["state"]

    def leave_game(self):
        return self._request({"action": "leave", "token": self.token})["state"]

    def submit_stroke(self, cells, round_number, card=None):
        return self._request(
            {
                "action": "stroke",
                "token": self.token,
                "cells": cells,
                "round": round_number,
                "card": card,
            }
        )["state"]

    def get_replay(self):
        return self._request({"action": "replay", "token": self.token})["replay"]

    def erase_cells(self, cells, round_number):
        return self._request(
            {
                "action": "erase",
                "token": self.token,
                "cells": cells,
                "round": round_number,
            }
        )["state"]

    def react(self, reaction):
        return self._request(
            {
                "action": "react",
                "token": self.token,
                "reaction": reaction,
            }
        )["state"]


def local_ipv4_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 80))
            return probe.getsockname()[0]
        except OSError:
            return "127.0.0.1"
