import py5
import random
import math

CELL_SIZE = 18
HEADER_HEIGHT = 120
WORLD_WIDTH = 120
WORLD_HEIGHT = 120

GOSPER_GUN = [
	(1, 5), (1, 6), (2, 5), (2, 6),
	(11, 5), (11, 6), (11, 7), (12, 4), (12, 8), (13, 3), (13, 9),
	(14, 3), (14, 9), (15, 6), (16, 4), (16, 8), (17, 5), (17, 6),
	(17, 7), (18, 6), (21, 3), (21, 4), (21, 5), (22, 3), (22, 4),
	(22, 5), (23, 2), (23, 6), (25, 1), (25, 2), (25, 6), (25, 7),
	(35, 3), (35, 4), (36, 3), (36, 4),
]
PULSAR = (
	[(x, y) for y in (0, 5, 7, 12) for x in (2, 3, 4, 8, 9, 10)]
	+ [(x, y) for y in (2, 3, 4, 8, 9, 10) for x in (0, 5, 7, 12)]
)
SCENARIOS = [
	("1 Planieris", [(1, 0), (2, 1), (0, 2), (1, 2), (2, 2)]),
	("2 Blinkeris", [(-1, 0), (0, 0), (1, 0)]),
	("3 Bloks", [(0, 0), (1, 0), (0, 1), (1, 1)]),
	("4 R-pent.", [(1, 0), (2, 0), (0, 1), (1, 1), (1, 2)]),
	("5 Gosper", GOSPER_GUN),
	("6 Pulsar", PULSAR),
	("7 Nejaušs", None),
]
ACTION_LABELS = ["SPACE Pauze", "N Solis", "+ Pievienot", "- Noņemt", "C Notīrīt"]
ACTION_LABELS.append("FIT Viss (F)")
SCENARIO_START_X = 115
SCENARIO_BUTTON_Y = 54
ACTION_BUTTON_Y = 86
PACMAN_ACTION_LABELS = ["RESTART (R)", "GAME OF LIFE (M)"]

grid = []
GRID_WIDTH = 0
GRID_HEIGHT = 0
camera_x = 0.0
camera_y = 0.0
zoom = 1.0
mouse_down = False
mouse_was_dragged = False
last_mouse_x = 0
last_mouse_y = 0
paused = False
frame_counter = 0
generation = 0
selected_scenario = 0
game_mode = "life"
pacman_walls = []
pacman_dots = set()
pacman_ghosts = []
pacman_player = (0, 0)
pacman_score = 0
pacman_lives = 3
pacman_tick = 0
pacman_cell_size = 24


def settings():
	py5.full_screen()


def setup():
	global grid, GRID_WIDTH, GRID_HEIGHT, camera_x, camera_y
	py5.frame_rate(30)
	GRID_WIDTH = WORLD_WIDTH
	GRID_HEIGHT = WORLD_HEIGHT
	grid = [[False for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]
	camera_x = (GRID_WIDTH - visible_columns()) / 2
	camera_y = (GRID_HEIGHT - visible_rows()) / 2
	create_pacman_game()


def draw():
	global frame_counter
	py5.background(245, 241, 220)
	draw_header()
	if game_mode == "pacman":
		draw_pacman()
	else:
		draw_grid()
		if not paused:
			frame_counter += 1
			if frame_counter >= 6:
				step_generation()
				frame_counter = 0


def draw_header():
	py5.no_stroke()
	py5.fill(35, 75, 58)
	py5.rect(0, 0, py5.width, HEADER_HEIGHT)
	py5.fill(255)
	py5.text_size(19)
	if game_mode == "pacman":
		py5.text("PAC-MAN MINI SPĒLE", 14, 27)
		py5.text_size(12)
		py5.text(f"Punkti: {pacman_score}  |  Dzīvības: {pacman_lives}", 230, 27)
		py5.text("Bultiņas/WASD: kustība  |  Savāc punktus, izvairies no spokiem  |  ESC: iziet", 14, 49)
		draw_button_row(PACMAN_ACTION_LABELS, ACTION_BUTTON_Y, 14)
	else:
		py5.text("GAME OF LIFE", 14, 27)
		py5.text_size(12)
		status = "Pauze" if paused else "Darbojas"
		py5.text(f"{status}  |  Paaudze: {generation}", 190, 27)
		py5.text(
			"Klikšķis: šūna  |  Vilkšana: pārvieto  |  Ritenis / [ ]: zoom  |  F: viss laukums",
			14,
			45,
		)
		py5.text(f"Zoom: {zoom * 100:.0f}%", py5.width - 100, 27)
		draw_button_row(
			[label for label, _ in SCENARIOS],
			SCENARIO_BUTTON_Y,
			SCENARIO_START_X,
			selected_scenario,
		)
		draw_button_row(ACTION_LABELS + ["PAC-MAN (M)"], ACTION_BUTTON_Y, 14)


def button_layout(labels, start_x, y):
	gap = 8
	available_width = py5.width - start_x - 14
	button_width = min(150, (available_width - gap * (len(labels) - 1)) / len(labels))
	return [
		(start_x + index * (button_width + gap), y, button_width, 26)
		for index in range(len(labels))
	]


def draw_button_row(labels, y, start_x, active_index=None):
	for index, (x, button_y, width, height) in enumerate(button_layout(labels, start_x, y)):
		if index == active_index:
			py5.fill(220, 82, 57)
		else:
			py5.fill(65, 101, 80)
		py5.rect(x, button_y, width, height, 5)
		py5.fill(255)
		py5.text_size(12)
		py5.text_align(py5.CENTER, py5.CENTER)
		py5.text(labels[index], x + width / 2, button_y + height / 2)
	py5.text_align(py5.LEFT, py5.BASELINE)


def draw_grid():
	py5.stroke(205, 202, 184)
	cell_size = CELL_SIZE * zoom
	first_column = max(0, math.floor(camera_x))
	first_row = max(0, math.floor(camera_y))
	last_column = min(GRID_WIDTH, math.ceil(camera_x + visible_columns()) + 1)
	last_row = min(GRID_HEIGHT, math.ceil(camera_y + visible_rows()) + 1)
	offset_x = -(camera_x - first_column) * cell_size
	offset_y = HEADER_HEIGHT - (camera_y - first_row) * cell_size
	for row in range(first_row, last_row):
		for column in range(first_column, last_column):
			if grid[row][column]:
				py5.fill(220, 82, 57)
			else:
				py5.fill(255, 252, 240)
			py5.rect(
					offset_x + (column - first_column) * cell_size,
					offset_y + (row - first_row) * cell_size,
					cell_size,
					cell_size,
				)


def visible_columns():
	return py5.width / (CELL_SIZE * zoom)


def visible_rows():
	return (py5.height - HEADER_HEIGHT) / (CELL_SIZE * zoom)


def clamp_camera():
	global camera_x, camera_y
	view_width = visible_columns()
	view_height = visible_rows()
	if view_width >= GRID_WIDTH:
		camera_x = (GRID_WIDTH - view_width) / 2
	else:
		camera_x = min(max(camera_x, 0), GRID_WIDTH - view_width)
	if view_height >= GRID_HEIGHT:
		camera_y = (GRID_HEIGHT - view_height) / 2
	else:
		camera_y = min(max(camera_y, 0), GRID_HEIGHT - view_height)


def zoom_view(factor, anchor_x=None, anchor_y=None):
	global zoom, camera_x, camera_y
	if anchor_x is None:
		anchor_x = py5.width / 2
	if anchor_y is None:
		anchor_y = HEADER_HEIGHT + (py5.height - HEADER_HEIGHT) / 2
	old_cell_size = CELL_SIZE * zoom
	world_x = camera_x + anchor_x / old_cell_size
	world_y = camera_y + (anchor_y - HEADER_HEIGHT) / old_cell_size
	zoom = min(3.0, max(0.08, zoom * factor))
	new_cell_size = CELL_SIZE * zoom
	camera_x = world_x - anchor_x / new_cell_size
	camera_y = world_y - (anchor_y - HEADER_HEIGHT) / new_cell_size
	clamp_camera()


def fit_world():
	global zoom, camera_x, camera_y
	zoom = min(
		py5.width / (GRID_WIDTH * CELL_SIZE),
		(py5.height - HEADER_HEIGHT) / (GRID_HEIGHT * CELL_SIZE),
	)
	camera_x = 0
	camera_y = 0
	clamp_camera()


def visible_cell_bounds():
	left = max(0, math.floor(camera_x))
	top = max(0, math.floor(camera_y))
	right = min(GRID_WIDTH, math.ceil(camera_x + visible_columns()))
	bottom = min(GRID_HEIGHT, math.ceil(camera_y + visible_rows()))
	return left, top, right, bottom


def step_generation():
	global grid, generation
	next_grid = [[False for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]

	for row in range(GRID_HEIGHT):
		for column in range(GRID_WIDTH):
			neighbors = count_neighbors(row, column)
			is_alive = grid[row][column]

			# Dzīva šūna izdzīvo ar 2 vai 3 kaimiņiem; tukša atdzīvojas ar 3.
			if is_alive and neighbors in (2, 3):
				next_grid[row][column] = True
			elif not is_alive and neighbors == 3:
				next_grid[row][column] = True

	grid = next_grid
	generation += 1


def count_neighbors(row, column):
	count = 0
	for row_offset in (-1, 0, 1):
		for column_offset in (-1, 0, 1):
			if row_offset == 0 and column_offset == 0:
				continue

			neighbor_row = row + row_offset
			neighbor_column = column + column_offset
			if 0 <= neighbor_row < GRID_HEIGHT and 0 <= neighbor_column < GRID_WIDTH:
				if grid[neighbor_row][neighbor_column]:
					count += 1
	return count


def mouse_pressed():
	global mouse_down, mouse_was_dragged, last_mouse_x, last_mouse_y, game_mode
	if game_mode == "pacman":
		if py5.mouse_y < HEADER_HEIGHT:
			for index, (x, y, width, height) in enumerate(
				button_layout(PACMAN_ACTION_LABELS, 14, ACTION_BUTTON_Y)
			):
				if x <= py5.mouse_x <= x + width and y <= py5.mouse_y <= y + height:
					if index == 0:
						create_pacman_game(reset_score=True)
					else:
						game_mode = "life"
					return
		return

	if py5.mouse_y < HEADER_HEIGHT:
		for index, (x, y, width, height) in enumerate(
			button_layout([label for label, _ in SCENARIOS], SCENARIO_START_X, SCENARIO_BUTTON_Y)
		):
			if x <= py5.mouse_x <= x + width and y <= py5.mouse_y <= y + height:
				load_scenario(index)
				return

		for index, (x, y, width, height) in enumerate(
			button_layout(ACTION_LABELS + ["PAC-MAN (M)"], 14, ACTION_BUTTON_Y)
		):
			if x <= py5.mouse_x <= x + width and y <= py5.mouse_y <= y + height:
				if index == len(ACTION_LABELS):
					game_mode = "pacman"
					create_pacman_game(reset_score=True)
				else:
					run_action(index)
				return
		return

	mouse_down = True
	mouse_was_dragged = False
	last_mouse_x = py5.mouse_x
	last_mouse_y = py5.mouse_y


def mouse_dragged():
	global camera_x, camera_y, mouse_was_dragged, last_mouse_x, last_mouse_y
	if not mouse_down:
		return
	delta_x = py5.mouse_x - last_mouse_x
	delta_y = py5.mouse_y - last_mouse_y
	if abs(py5.mouse_x - py5.pmouse_x) + abs(py5.mouse_y - py5.pmouse_y) > 2:
		mouse_was_dragged = True
		cell_size = CELL_SIZE * zoom
		camera_x -= delta_x / cell_size
		camera_y -= delta_y / cell_size
		clamp_camera()
	last_mouse_x = py5.mouse_x
	last_mouse_y = py5.mouse_y


def mouse_released():
	global mouse_down
	if mouse_down and not mouse_was_dragged and game_mode == "life":
		cell_size = CELL_SIZE * zoom
		column = math.floor(camera_x + py5.mouse_x / cell_size)
		row = math.floor(camera_y + (py5.mouse_y - HEADER_HEIGHT) / cell_size)
		if 0 <= row < GRID_HEIGHT and 0 <= column < GRID_WIDTH:
			grid[row][column] = not grid[row][column]
	mouse_down = False


def mouse_wheel(event):
	if game_mode == "life" and py5.mouse_y >= HEADER_HEIGHT:
		zoom_view(0.85 if event.get_count() > 0 else 1.18, py5.mouse_x, py5.mouse_y)


def load_scenario(index):
	global grid, generation, selected_scenario, camera_x, camera_y
	selected_scenario = index
	generation = 0
	grid = [[False for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]
	cells = SCENARIOS[index][1]
	if cells is None:
		fill_random_visible()
		return

	min_x = min(x for x, _ in cells)
	max_x = max(x for x, _ in cells)
	min_y = min(y for _, y in cells)
	max_y = max(y for _, y in cells)
	start_x = GRID_WIDTH // 2 - (min_x + max_x) // 2
	start_y = GRID_HEIGHT // 2 - (min_y + max_y) // 2
	for x, y in cells:
		column = start_x + x
		row = start_y + y
		if 0 <= row < GRID_HEIGHT and 0 <= column < GRID_WIDTH:
			grid[row][column] = True
	camera_x = start_x + (min_x + max_x) / 2 - visible_columns() / 2
	camera_y = start_y + (min_y + max_y) / 2 - visible_rows() / 2
	clamp_camera()


def fill_random():
	global generation
	generation = 0
	for row in range(GRID_HEIGHT):
		for column in range(GRID_WIDTH):
			grid[row][column] = random.random() < 0.25


def fill_random_visible():
	global generation
	generation = 0
	left, top, right, bottom = visible_cell_bounds()
	for row in range(top, bottom):
		for column in range(left, right):
			grid[row][column] = random.random() < 0.25


def add_random_cells():
	left, top, right, bottom = visible_cell_bounds()
	empty_cells = [
		(row, column)
		for row in range(top, bottom)
		for column in range(left, right)
		if not grid[row][column]
	]
	for row, column in random.sample(empty_cells, min(25, len(empty_cells))):
		grid[row][column] = True


def remove_random_cells():
	left, top, right, bottom = visible_cell_bounds()
	living_cells = [
		(row, column)
		for row in range(top, bottom)
		for column in range(left, right)
		if grid[row][column]
	]
	for row, column in random.sample(living_cells, min(25, len(living_cells))):
		grid[row][column] = False


def clear_grid():
	global grid, generation
	grid = [[False for _ in range(GRID_WIDTH)] for _ in range(GRID_HEIGHT)]
	generation = 0


def run_action(index):
	global paused
	if index == 0:
		paused = not paused
	elif index == 1:
		step_generation()
	elif index == 2:
		add_random_cells()
	elif index == 3:
		remove_random_cells()
	elif index == 4:
		clear_grid()
	elif index == 5:
		fit_world()


def key_pressed():
	global paused, selected_scenario, game_mode
	if game_mode == "pacman":
		if py5.key in ("m", "M"):
			game_mode = "life"
		elif py5.key in ("r", "R"):
			create_pacman_game(reset_score=True)
		else:
			move_pacman()
		return

	if py5.key == " ":
		paused = not paused
	elif py5.key in ("n", "N"):
		step_generation()
	elif py5.key in ("r", "R"):
		selected_scenario = len(SCENARIOS) - 1
		load_scenario(selected_scenario)
	elif py5.key in ("c", "C"):
		clear_grid()
	elif py5.key in ("+", "="):
		add_random_cells()
	elif py5.key == "-":
		remove_random_cells()
	elif py5.key == "]":
		zoom_view(1.2)
	elif py5.key == "[":
		zoom_view(0.83)
	elif py5.key in ("f", "F"):
		fit_world()
	elif py5.key in tuple(str(number) for number in range(1, len(SCENARIOS) + 1)):
		load_scenario(int(py5.key) - 1)
	elif py5.key in ("m", "M"):
		game_mode = "pacman"
		create_pacman_game(reset_score=True)


def create_pacman_game(reset_score=False):
	global pacman_walls, pacman_dots, pacman_ghosts, pacman_player
	global pacman_score, pacman_lives, pacman_tick, pacman_cell_size
	columns = max(15, min(29, py5.width // 30))
	rows = max(11, min(21, (py5.height - HEADER_HEIGHT) // 30))
	if columns % 2 == 0:
		columns -= 1
	if rows % 2 == 0:
		rows -= 1
	pacman_cell_size = min(
		py5.width // columns,
		(py5.height - HEADER_HEIGHT) // rows,
		32,
	)
	pacman_walls = [[False for _ in range(columns)] for _ in range(rows)]
	for row in range(rows):
		for column in range(columns):
			pacman_walls[row][column] = (
				row == 0 or row == rows - 1 or column == 0 or column == columns - 1
			)
	for row in range(2, rows - 2, 4):
		gap = 2 if (row // 4) % 2 == 0 else columns - 3
		for column in range(2, columns - 2):
			if column != gap and column != columns // 2:
				pacman_walls[row][column] = True
	for column in range(4, columns - 3, 6):
		gap = rows // 2
		for row in range(2, rows - 2):
			if row != gap and not pacman_walls[row][column]:
				pacman_walls[row][column] = True
	pacman_player = (columns // 2, rows // 2)
	pacman_ghosts = [
		(1, 1),
		(columns - 2, 1),
		(1, rows - 2),
	]
	open_cells = {
		(column, row)
		for row in range(rows)
		for column in range(columns)
		if not pacman_walls[row][column]
	}
	pacman_dots = open_cells - {pacman_player, *pacman_ghosts}
	pacman_tick = 0
	if reset_score:
		pacman_score = 0
		pacman_lives = 3


def draw_pacman():
	global pacman_tick
	columns = len(pacman_walls[0])
	rows = len(pacman_walls)
	offset_x = (py5.width - columns * pacman_cell_size) / 2
	offset_y = HEADER_HEIGHT + (py5.height - HEADER_HEIGHT - rows * pacman_cell_size) / 2
	py5.no_stroke()
	for row in range(rows):
		for column in range(columns):
			x = offset_x + column * pacman_cell_size
			y = offset_y + row * pacman_cell_size
			if pacman_walls[row][column]:
				py5.fill(35, 75, 130)
				py5.rect(x + 1, y + 1, pacman_cell_size - 2, pacman_cell_size - 2, 5)
			elif (column, row) in pacman_dots:
				py5.fill(255, 226, 135)
				py5.circle(x + pacman_cell_size / 2, y + pacman_cell_size / 2, 5)
	py5.fill(255, 220, 30)
	py5.circle(
		offset_x + (pacman_player[0] + 0.5) * pacman_cell_size,
		offset_y + (pacman_player[1] + 0.5) * pacman_cell_size,
		pacman_cell_size * 0.72,
	)
	ghost_colors = [(240, 70, 90), (80, 190, 235), (240, 120, 190)]
	for index, (column, row) in enumerate(pacman_ghosts):
		py5.fill(*ghost_colors[index % len(ghost_colors)])
		py5.circle(
			offset_x + (column + 0.5) * pacman_cell_size,
			offset_y + (row + 0.5) * pacman_cell_size,
			pacman_cell_size * 0.7,
		)
	pacman_tick += 1
	if pacman_tick >= 8 and pacman_lives > 0 and pacman_dots:
		pacman_tick = 0
		move_ghosts()


def move_pacman():
	global pacman_player, pacman_score
	if pacman_lives <= 0 or not pacman_dots:
		return
	directions = {
		"w": (0, -1), "a": (-1, 0), "s": (0, 1), "d": (1, 0),
	}
	key = py5.key.lower()
	if key in directions:
		dx, dy = directions[key]
	elif py5.key_code == py5.LEFT:
		dx, dy = -1, 0
	elif py5.key_code == py5.RIGHT:
		dx, dy = 1, 0
	elif py5.key_code == py5.UP:
		dx, dy = 0, -1
	elif py5.key_code == py5.DOWN:
		dx, dy = 0, 1
	else:
		return
	column, row = pacman_player
	new_position = (column + dx, row + dy)
	if not pacman_walls[new_position[1]][new_position[0]]:
		pacman_player = new_position
		if new_position in pacman_dots:
			pacman_dots.remove(new_position)
			pacman_score += 10
	check_pacman_collision()


def move_ghosts():
	global pacman_ghosts
	moved_ghosts = []
	for ghost in pacman_ghosts:
		column, row = ghost
		neighbors = [
			(column + dx, row + dy)
			for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
			if not pacman_walls[row + dy][column + dx]
		]
		if neighbors:
			random.shuffle(neighbors)
			ghost = min(
				neighbors,
				key=lambda position: abs(position[0] - pacman_player[0])
				+ abs(position[1] - pacman_player[1]),
			)
		moved_ghosts.append(ghost)
	pacman_ghosts = moved_ghosts
	check_pacman_collision()


def check_pacman_collision():
	global pacman_lives, pacman_player, pacman_ghosts
	if pacman_player in pacman_ghosts:
		pacman_lives -= 1
		pacman_player = (len(pacman_walls[0]) // 2, len(pacman_walls) // 2)
		columns = len(pacman_walls[0])
		rows = len(pacman_walls)
		pacman_ghosts = [(1, 1), (columns - 2, 1), (1, rows - 2)]


py5.run_sketch()
