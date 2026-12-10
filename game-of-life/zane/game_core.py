"""Game rules and shared data for Conway's Game of Life.

Everything here is pure Python (no Tk, no networking): the Life rules,
famous patterns, game-type settings, challenges, tutorial content and the
small JSON files used for match history, settings and achievements.
"""
import json
import logging
from collections import Counter
from pathlib import Path


PORT = 50505
DISCOVERY_PORT = 50506
DISCOVERY_MAGIC = "conway-life-v1"
DISCOVERY_INTERVAL_SECONDS = 1.0
DISCOVERY_LISTEN_SECONDS = 2.5
SETUP_TIME_LIMIT_SECONDS = 60
DEFAULT_GENERATIONS_PER_ROUND = 10
MIN_GENERATIONS_PER_ROUND = 1
MAX_GENERATIONS_PER_ROUND = 30
ANIMATION_FRAME_MS = 90
BANNER_DISPLAY_SECONDS = 2.5
BOT_CANDIDATE_PLANS = 12
HISTORY_PATH = Path.home() / ".conway_life_history.json"
HISTORY_LIMIT = 50
LOGGER = logging.getLogger(__name__)
GAME_TIME_LIMIT_SECONDS = 5 * 60
ROUND_TIME_LIMIT_SECONDS = 15
MAX_SETUP_CELLS = 20
MIN_SETUP_CELLS = 1
MAX_STARTING_CELLS = 100
MAX_TURN_CELLS = 20
DEFAULT_TURN_CELLS = 6
MIN_TURN_CELLS = 1
MIN_ROUND_TIME_SECONDS = 5
MAX_ROUND_TIME_SECONDS = 20
MIN_GAME_TIME_SECONDS = 60
MAX_GAME_TIME_SECONDS = 30 * 60
ATTACK_COLOR = "#ff4545"
RECONNECT_TIMEOUT_SECONDS = 10
REACTION_DISPLAY_SECONDS = 3
REACTION_EMOJIS = {
    "happy": "😊",
    "sad": "😢",
    "angry": "😠",
}
QUICK_CHAT = {
    "nice": "Nice!",
    "watch": "Watch out!",
    "gg": "GG",
    "oops": "Oops!",
}
MULTIPLAYER_WIN_MESSAGES = (
    "GOOD JOB!",
    "You made a square move; omg, how did you do that?",
    "Oh wow, good job!",
)
MULTIPLAYER_LOSS_MESSAGES = (
    "Whoops!",
    "Aww, no :(",
    "Not this time!",
    "Better luck next round!",
)
MULTIPLAYER_FACTS = (
    (
        "The world's first computer programmer was a woman. In 1843, Ada Lovelace "
        "wrote an algorithm for Charles Babbage's Analytical Engine to calculate "
        "Bernoulli numbers."
    ),
    (
        'The first computer "bug" was a real insect. In 1947, Grace Hopper and her '
        "team found a moth trapped in a Harvard Mark II relay and taped it into "
        'their logbook with the note, "First actual case of bug being found."'
    ),
    (
        "\"Algorithm\" comes from a person's name: the Latinized form of the name of "
        "9th-century Persian mathematician Muhammad ibn Musa al-Khwarizmi."
    ),
    (
        "George Boole developed Boolean algebra in 1854, nearly a century before "
        "the first electronic computer—and without knowing about computers."
    ),
    (
        'Physicist William Higinbotham created "Tennis for Two" on an oscilloscope '
        "in 1958 to entertain laboratory visitors."
    ),
    (
        "Apollo 11's guidance software was woven by hand into core-rope memory. "
        'Margaret Hamilton led the software team; the memory was nicknamed "LOL '
        'memory," short for "Little Old Lady memory."'
    ),
    (
        'Creeper was an early computer worm. In 1971, Bob Thomas created the '
        'experimental program to move across ARPANET and display: "I\'m the '
        'creeper, catch me if you can!"'
    ),
    (
        "Reaper was created to find and remove copies of Creeper. Like Creeper, "
        "Reaper spread through the network as a worm."
    ),
    (
        "FORTRAN was developed by IBM in 1957 and is often described as the oldest "
        "high-level language still in use. It remains used in supercomputing and "
        "weather forecasting."
    ),
    (
        "The first web browser was called WorldWideWeb. Tim Berners-Lee wrote it "
        "on a NeXT computer in 1990 and later renamed it Nexus to avoid confusion "
        "with the World Wide Web."
    ),
    (
        "Python was named after the British comedy group Monty Python, not after "
        "the snake."
    ),
    (
        "Java was originally called Oak, after a tree near James Gosling's office. "
        "The name changed because of trademark concerns; Java was inspired by "
        "coffee."
    ),
    (
        "Brendan Eich created the first JavaScript prototype in 10 days in 1995 "
        "for the Netscape Navigator 2.0 release."
    ),
    (
        'Java and JavaScript are about as related as "car" and "carpet"; the name '
        "JavaScript was chosen partly for marketing reasons."
    ),
    (
        "C followed the B programming language, which was a simplified descendant "
        "of BCPL (Basic Combined Programming Language)."
    ),
    (
        "The # in C# is a musical sharp sign, suggesting a step up from C++; it "
        "also resembles four plus signs arranged together."
    ),
    (
        "Ruby's creator, Yukihiro Matsumoto, designed it with programmer happiness "
        "in mind and drew inspiration from languages including Perl and Python."
    ),
    (
        "Kotlin is named after Kotlin Island near Saint Petersburg, following "
        "Java's island-inspired name."
    ),
    (
        "Rust is named after rust fungi. Its creator, Graydon Hoare, described them "
        "as being over-engineered for survival."
    ),
    (
        "Go's gopher mascot was drawn by Renée French, who also created Glenda, "
        "the rabbit mascot for the Plan 9 operating system."
    ),
    (
        "Brainfuck has only eight commands, yet it is Turing complete and can "
        "express any computable algorithm."
    ),
    (
        "Whitespace uses spaces, tabs, and line breaks as its instructions; "
        "ordinary visible characters are ignored."
    ),
    (
        "In the Shakespeare programming language, programs resemble plays: "
        "characters act as variables, and insults or compliments set values."
    ),
    (
        "Chef programs are written to look like recipes: ingredients represent "
        "variables and mixing bowls represent stacks."
    ),
    (
        "LOLCODE is inspired by internet cat-speak. A program begins with "
        "HAI 1.2 and ends with KTHXBYE."
    ),
    (
        "ArnoldC uses Arnold Schwarzenegger quotes as commands. For example, "
        "I LIED means false, and I'LL BE BACK means return."
    ),
    (
        "Malbolge was designed to be extremely difficult to program in. Its first "
        "program was generated by a search algorithm two years after the language "
        "was released."
    ),
    (
        "Piet programs look like abstract paintings. Their instructions are "
        "encoded in color transitions, and the language is named after artist "
        "Piet Mondrian."
    ),
    (
        "INTERCAL, created in 1972 as a parody, requires the word PLEASE at just "
        "the right frequency or its compiler complains that the program is "
        "impolite or overly flattering."
    ),
    (
        "Rockstar is a programming language whose code is designed to read like "
        "1980s rock ballads."
    ),
    (
        "Euclid's algorithm for finding the greatest common divisor is over "
        "2,300 years old and is still used in modern computing."
    ),
    (
        "Bogosort repeatedly shuffles a list and checks whether it is sorted. "
        "Its expected running time grows factorially, making it wildly "
        "impractical for large lists."
    ),
    (
        "Sleep Sort starts a timer for each number and prints it after that many "
        "seconds, using timing to put the numbers in order."
    ),
    (
        "Stalin Sort scans a list and deletes any item that breaks ascending "
        "order, leaving a sorted subsequence."
    ),
    (
        "Edsger Dijkstra said he came up with his shortest-path algorithm in "
        "about 20 minutes while sitting at a café with his fiancée."
    ),
    (
        "Tim Peters created Timsort in 2002. It combines merge sort and insertion "
        "sort and is used by Python and several other platforms."
    ),
    (
        "Quicksort averages O(n log n) time, but poor pivot choices can make its "
        "worst-case running time O(n²)."
    ),
    (
        "The Fast Fourier Transform makes many signal-processing tasks practical, "
        "including parts of audio and image compression and wireless "
        "communications."
    ),
    (
        "Google's PageRank is named after co-founder Larry Page, not simply after "
        "web pages. The algorithm was patented in 1998."
    ),
    (
        "A Bloom filter can produce false positives, but not false negatives: it "
        "can say an item might be present or that it is definitely absent."
    ),
    (
        "Zero-based indexing became common partly because an array index can "
        "represent an offset from the array's starting address."
    ),
    (
        "Floating-point arithmetic cannot represent many decimal fractions "
        "exactly, which is why 0.1 + 0.2 may not equal 0.3 in code."
    ),
    (
        "The Year 2038 problem affects some 32-bit systems when Unix time exceeds "
        "the maximum signed 32-bit integer on January 19, 2038."
    ),
    (
        "The Y2K problem arose because many programs stored years with two digits, "
        "so 99 could mean 1999. Fixing the issue required changes to many systems."
    ),
    (
        "A kibibyte (KiB) is 1,024 bytes, while a kilobyte (kB) is 1,000 bytes. "
        "The IEC standardized binary prefixes such as KiB in 1998."
    ),
    (
        "In IEEE 754 arithmetic, NaN is not equal to itself: NaN == NaN evaluates "
        "to false."
    ),
    (
        "Quake III Arena's famous fast inverse square-root routine used the "
        "constant 0x5f3759df and included the memorable source comment "
        '"// what the fuck?"'
    ),
    (
        "UTF-8 preserves ASCII: its encodings for the first 128 characters match "
        "the ASCII bytes exactly."
    ),
    (
        "IPv6 provides 2¹²⁸ addresses—enough to assign trillions of addresses to "
        "every square meter of Earth's surface."
    ),
    (
        "Google was originally called BackRub, a name referring to its analysis "
        "of web backlinks."
    ),
    (
        "The Ariane 5 rocket was destroyed 37 seconds after launch in 1996 after "
        "a conversion from a 64-bit value to a 16-bit value caused a software "
        "failure. The loss was valued at about $370 million."
    ),
    (
        "Mariner 1 was destroyed shortly after launch in 1962 after a missing "
        "overbar in a formula contributed to a guidance error."
    ),
    (
        "NASA's Mars Climate Orbiter was lost in 1999 after its teams used "
        "different units: one system used newton-seconds while another used "
        "pound-force seconds."
    ),
    (
        "A popular story says Civilization's Gandhi became aggressive because of "
        "an integer overflow. Designer Sid Meier later said this was a myth that "
        "was added to later games as a joke."
    ),
    (
        "Knight Capital lost about $440 million in 45 minutes in 2012 after old "
        "test code was accidentally activated in its trading system."
    ),
    (
        "A race condition in the Therac-25 radiation therapy machine's software "
        "contributed to several patients receiving dangerous radiation "
        "overdoses."
    ),
    (
        "In 2016, removing the 11-line npm package left-pad broke many projects "
        "that depended on it, including projects in the React and Babel "
        "ecosystems."
    ),
    (
        "Intel paid about $475 million to settle claims related to the Pentium "
        "FDIV floating-point division bug discovered in 1994."
    ),
    (
        "The Heartbleed bug was a memory-read vulnerability in OpenSSL that could "
        "expose data from a server's memory."
    ),
    (
        "Investigations into Toyota's unintended-acceleration incidents found "
        "complex software with thousands of global variables, raising concerns "
        "about its safety and maintainability."
    ),
    (
        "Linus Torvalds named Linux after himself. He later joked that he named "
        "Git after himself too; in British slang, 'git' can mean an unpleasant "
        "or stubborn person."
    ),
    (
        "Bill Gates wrote his first program at age 13: a Tic-Tac-Toe game in "
        "BASIC."
    ),
    (
        "Steve Wozniak wrote the Apple II BASIC interpreter without access to a "
        "computer for testing, translating parts of the code into machine code "
        "by hand."
    ),
    (
        "Ken Thompson wrote the first version of Unix in 1969 while his family "
        "was away on vacation."
    ),
    (
        "Donald Knuth offers a $2.56 check for errors found in The Art of "
        "Computer Programming—a hexadecimal dollar."
    ),
    (
        "The Konami Code (Up, Up, Down, Down, Left, Right, Left, Right, B, A) "
        "was added to Gradius in 1986 to make testing easier."
    ),
    (
        "In 1979, Warren Robinett hid a room with his name in Atari's Adventure, "
        "creating one of the earliest well-known video-game Easter eggs."
    ),
    (
        '"// Magic. Do not touch." is a familiar kind of programming folklore: '
        "a mysterious code fragment that nobody dares remove."
    ),
    (
        "Rubber duck debugging means explaining code line by line to an object, "
        "such as a toy duck; talking through the logic can reveal a bug."
    ),
    (
        "The bus factor is the smallest number of team members whose absence "
        "would leave a project without essential knowledge."
    ),
    (
        "The world's first website is still available at info.cern.ch. It used "
        "simple text and links."
    ),
    (
        "CAPTCHA stands for Completely Automated Public Turing test to tell "
        "Computers and Humans Apart. Some early text CAPTCHAs also helped digitize "
        "old books."
    ),
    (
        "One of the first web banner ads appeared in 1994. Its question, "
        '"Have you ever clicked your mouse right HERE? You will," reportedly '
        "achieved a 44% click-through rate."
    ),
    (
        "RSA is named for its creators, Rivest, Shamir, and Adleman. They "
        "published it in 1977; a similar method had been developed secretly at "
        "GCHQ in 1973."
    ),
    (
        "Joseph Weizenbaum created ELIZA in 1966. Its therapist-style scripts "
        "rephrased users' statements as questions, and some users felt it "
        "understood them."
    ),
    (
        "IBM's Deep Blue defeated world chess champion Garry Kasparov in a "
        "standard time-control match in 1997 and could evaluate about 200 million "
        "positions per second."
    ),
    (
        "In 2016, AlphaGo's 37th move against Lee Sedol looked unusual to human "
        "experts but became one of the match's celebrated strategic moves."
    ),
    (
        "SQL injection remains a common vulnerability. Parameterized queries are "
        "a standard way to prevent untrusted input from being treated as SQL code."
    ),
    (
        "Peter Shor's 1994 quantum algorithm showed how a sufficiently capable "
        "quantum computer could factor large integers much faster than known "
        "classical methods."
    ),
    (
        "Bitcoin's proof-of-work uses SHA-256, a cryptographic hash function "
        "designed by the U.S. National Security Agency."
    ),
    (
        "Moore's Law is a technology-industry observation, not a law of physics. "
        "In 1965, Gordon Moore predicted that transistor counts would roughly "
        "double every two years."
    ),
    (
        "Brooks's Law says that adding people to a late software project can make "
        "it later, because onboarding and communication take time."
    ),
    (
        "Conway's Law observes that organizations tend to design systems that "
        "mirror their communication structures."
    ),
    (
        "Hofstadter's Law says that a task always takes longer than expected, "
        "even when you account for Hofstadter's Law."
    ),
    (
        "Kernighan's Law jokes that debugging is twice as hard as writing code; "
        "if you write code as cleverly as possible, you may not be able to "
        "debug it."
    ),
    (
        "The P versus NP problem asks whether every problem whose solution can be "
        "checked quickly can also be solved quickly. It is one of the Millennium "
        "Prize Problems."
    ),
    (
        "Alan Turing proved in 1936 that no general algorithm can determine for "
        "every program whether it will eventually halt or run forever."
    ),
    (
        "The Pareto principle is often used as a rule of thumb in software: a "
        "small portion of code may account for much of the runtime or many bugs."
    ),
    (
        "Hyrum's Law says that with enough users, every observable behavior of a "
        "system will eventually be depended on by someone."
    ),
    (
        "Linus's Law says: 'Given enough eyeballs, all bugs are shallow.' It is "
        "often associated with open-source development."
    ),
    (
        "Software developers often spend more time reading and understanding "
        "existing code than writing new code."
    ),
    (
        "A Stack Overflow survey once found a correlation between using spaces "
        "instead of tabs and higher developer salaries; that does not show that "
        "spaces cause higher pay."
    ),
    (
        "GitHub's Arctic Code Vault project stored open-source code on film in "
        "an abandoned coal mine in Svalbard, with the goal of preserving it for "
        "1,000 years."
    ),
    (
        "The Linux kernel contains tens of millions of lines of code and is built "
        "through contributions from developers around the world."
    ),
    (
        'The word "code" comes from the Latin "codex." The word referred to a '
        "book or manuscript before gaining its modern meanings related to rules "
        "and coded messages."
    ),
    (
        "Markus Persson created the first version of Minecraft in Java in about "
        "six days in May 2009."
    ),
    (
        "Ray Tomlinson chose @ in 1971 to separate a user name from a host name "
        "in email addresses; it was uncommon in personal names."
    ),
    (
        'Brian Kernighan used "Hello, World!" in a 1972 tutorial on the B '
        "programming language. The phrase became widely known through later "
        "programming books."
    ),
    (
        "The first computer mouse was made of wood. Douglas Engelbart built it "
        "in 1964 with two metal wheels for horizontal and vertical movement."
    ),
    (
        "The inventors of the B-tree never settled on what the B stands for. "
        "Suggested meanings include balanced, broad, Bayer, and Boeing."
    ),
    (
        "Pressing Ctrl+C in a terminal commonly sends SIGINT, a Unix signal that "
        "asks a running process to interrupt."
    ),
    (
        "A qubit can be in a quantum superposition of 0 and 1; measurement yields "
        "a definite outcome."
    ),
    (
        'A famous computer-science joke says there are only two hard things: '
        '"cache invalidation and naming things"—often followed by off-by-one '
        "errors."
    ),
    (
        "The CERN room 404 story is a myth. HTTP 404 is simply the status code "
        "for Not Found; its first digit places it in the client-error range."
    ),
    (
        "There are hundreds of programming languages, but only a few dozen are "
        "widely used in everyday software development."
    ),
)
PLAYER_COLOR_OPTIONS = (
    ("Mint green", "#59e1a5"),
    ("Sky blue", "#5aa9ff"),
    ("Gold", "#ffd166"),
    ("Lavender", "#c792ea"),
    ("Cyan", "#56cfe1"),
    ("Pink", "#ff8fab"),
    ("Lime", "#a3e635"),
    ("Orange", "#ff9f1c"),
    ("Periwinkle", "#b8c0ff"),
    ("White", "#f4f7fb"),
)
PLAYER_COLORS = tuple(option[1] for option in PLAYER_COLOR_OPTIONS)
PLAYER_COLOR_BY_NAME = dict(PLAYER_COLOR_OPTIONS)
PLAYER_COLOR_NAME_BY_VALUE = {
    color: name for name, color in PLAYER_COLOR_OPTIONS
}
BOT_START_OFFSETS = ((1, 0), (2, 1), (0, 2), (1, 2), (2, 2))
PIXEL_FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01111", "10000", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "J": ("00111", "00010", "00010", "00010", "10010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "11001", "10101", "10011", "10011", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "'": ("00100", "00100", "00010", "00000", "00000", "00000", "00000"),
}

# Life rules as (birth counts, survival counts).
LIFE_RULES = {
    "Conway (B3/S23)": (frozenset({3}), frozenset({2, 3})),
    "HighLife (B36/S23)": (frozenset({3, 6}), frozenset({2, 3})),
    "Day & Night (B3678/S34678)": (
        frozenset({3, 6, 7, 8}),
        frozenset({3, 4, 6, 7, 8}),
    ),
    "Seeds (B2/S)": (frozenset({2}), frozenset()),
    "Life without Death (B3/S012345678)": (
        frozenset({3}),
        frozenset(range(9)),
    ),
}
DEFAULT_RULE = "Conway (B3/S23)"
CONWAY_BIRTH, CONWAY_SURVIVE = LIFE_RULES[DEFAULT_RULE]


def _pattern_from_rows(*rows):
    return tuple(
        (x, y)
        for y, row in enumerate(rows)
        for x, character in enumerate(row)
        if character == "O"
    )


PATTERNS = {
    "Glider": _pattern_from_rows(".O.", "..O", "OOO"),
    "Blinker": _pattern_from_rows("OOO"),
    "Block": _pattern_from_rows("OO", "OO"),
    "Beacon": _pattern_from_rows("OO..", "OO..", "..OO", "..OO"),
    "Toad": _pattern_from_rows(".OOO", "OOO."),
    "Lightweight spaceship": _pattern_from_rows(
        ".O..O", "O....", "O...O", "OOOO."
    ),
    "R-pentomino": _pattern_from_rows(".OO", "OO.", ".O."),
    "Pulsar": _pattern_from_rows(
        "..OOO...OOO..",
        ".............",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        "..OOO...OOO..",
        ".............",
        "..OOO...OOO..",
        "O....O.O....O",
        "O....O.O....O",
        "O....O.O....O",
        ".............",
        "..OOO...OOO..",
    ),
    "Gosper glider gun": _pattern_from_rows(
        "........................O...........",
        "......................O.O...........",
        "............OO......OO............OO",
        "...........O...O....OO............OO",
        "OO........O.....O...OO..............",
        "OO........O...O.OO....O.O...........",
        "..........O.....O.......O...........",
        "...........O...O....................",
        "............OO......................",
    ),
}


def rotate_pattern(cells, turns):
    """Rotate a pattern 90 degrees clockwise `turns` times, keeping it at 0,0."""
    points = list(cells)
    for _ in range(turns % 4):
        points = [(-y, x) for x, y in points]
    if not points:
        return ()
    min_x = min(x for x, _ in points)
    min_y = min(y for _, y in points)
    return tuple((x - min_x, y - min_y) for x, y in points)


def life_step(cells, birth=CONWAY_BIRTH, survive=CONWAY_SURVIVE, allowed=None):
    """Return the next generation of a set of live cells.

    `allowed(point)` can limit where cells may exist (for board edges and
    territories). Cells outside it are never counted or born.
    """
    neighbor_counts = Counter()
    for x, y in cells:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx or dy:
                    neighbor_counts[(x + dx, y + dy)] += 1
    next_cells = set()
    for point, count in neighbor_counts.items():
        if allowed is not None and not allowed(point):
            continue
        if point in cells:
            if count in survive:
                next_cells.add(point)
        elif count in birth:
            next_cells.add(point)
    if 0 in survive:
        # Isolated cells have no neighbor entry, so add survivors explicitly.
        next_cells.update(
            point for point in cells if neighbor_counts[point] == 0
        )
    return next_cells


def simulate(cells, generations, birth=CONWAY_BIRTH, survive=CONWAY_SURVIVE,
             allowed=None):
    current = set(cells)
    for _ in range(generations):
        current = life_step(current, birth, survive, allowed)
        if not current:
            break
    return current


def normalize_pattern(cells):
    if not cells:
        return frozenset()
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return frozenset((x - min_x, y - min_y) for x, y in cells)


def is_spaceship(cells, max_generations=60):
    """True if the pattern reappears with the same shape somewhere else."""
    start = set(cells)
    if not start:
        return False
    start_shape = normalize_pattern(start)
    start_origin = (min(x for x, _ in start), min(y for _, y in start))
    current = start
    for _ in range(max_generations):
        current = life_step(current)
        if not current or len(current) > 200:
            return False
        if normalize_pattern(current) == start_shape:
            origin = (min(x for x, _ in current), min(y for _, y in current))
            return origin != start_origin
    return False


def is_oscillator(cells, max_period=30):
    """True if the pattern returns to exactly itself after 2+ generations."""
    start = frozenset(cells)
    if not start:
        return False
    current = set(start)
    for generation in range(1, max_period + 1):
        current = life_step(current)
        if frozenset(current) == start:
            return generation >= 2
    return False


def peak_population(cells, generations=300):
    current = set(cells)
    peak = len(current)
    for _ in range(generations):
        current = life_step(current)
        peak = max(peak, len(current))
        if not current:
            break
    return peak


# Each challenge: (title, description, max starting cells, check function).
# A check returns (passed, explanation).
def _check_survivor(cells):
    remaining = simulate(cells, 100)
    if remaining:
        return True, f"Still alive after 100 generations ({len(remaining)} cells)."
    return False, "Everything died before generation 100."


def _check_oscillator(cells):
    if is_oscillator(cells):
        return True, "It repeats itself - that's an oscillator!"
    return False, "It doesn't return to its starting shape within 30 generations."


def _check_spaceship(cells):
    if is_spaceship(cells):
        return True, "It travels across the grid - that's a spaceship!"
    return False, "It doesn't move while keeping its shape."


def _check_explosion(cells):
    peak = peak_population(cells)
    if peak >= 100:
        return True, f"Peak population reached {peak} cells."
    return False, f"Peak population was only {peak}; you need 100."


def _check_still_life(cells):
    if cells and life_step(set(cells)) == set(cells):
        return True, "Nothing changes - a perfect still life."
    return False, "The pattern changes in the next generation."


CHALLENGES = (
    (
        "Still life",
        "Build a pattern of at least 4 cells that never changes.",
        12,
        lambda cells: (
            (False, "Use at least 4 cells.") if len(cells) < 4
            else _check_still_life(cells)
        ),
    ),
    (
        "Survivor",
        "Make something that is still alive after 100 generations, using at "
        "most 6 cells.",
        6,
        _check_survivor,
    ),
    (
        "Oscillator",
        "Build a pattern that blinks: it must return to its exact starting "
        "shape after 2 or more generations.",
        16,
        _check_oscillator,
    ),
    (
        "Spaceship",
        "Build a pattern that moves across the grid, using at most 10 cells.",
        10,
        _check_spaceship,
    ),
    (
        "Explosion",
        "Start with at most 7 cells and reach a population of 100 or more.",
        7,
        _check_explosion,
    ),
)

TUTORIAL_STEPS = (
    (
        "Welcome",
        "The Game of Life is a grid of cells that are either alive or dead. "
        "Every generation, each cell looks at its 8 neighbours and follows "
        "two simple rules. Press 'Show me' on each step to load an example "
        "onto the board, then press N to advance one generation.",
        None,
    ),
    (
        "Loneliness",
        "A live cell with fewer than 2 live neighbours dies, as if from "
        "loneliness. This lone pair will vanish after one step.",
        _pattern_from_rows("OO"),
    ),
    (
        "Overcrowding",
        "A live cell with more than 3 live neighbours dies from "
        "overcrowding. The centre of this plus sign has 4 neighbours, so it "
        "dies.",
        _pattern_from_rows(".O.", "OOO", ".O."),
    ),
    (
        "Birth",
        "A dead cell with exactly 3 live neighbours comes to life. This "
        "L-shape grows into a 2x2 block - a 'still life' that never changes.",
        _pattern_from_rows("OO", "O."),
    ),
    (
        "Oscillators",
        "Some patterns repeat forever. The blinker flips between a "
        "horizontal and a vertical line every generation.",
        PATTERNS["Blinker"],
    ),
    (
        "Spaceships",
        "The glider moves one cell diagonally every 4 generations. Press "
        "Space to watch it travel. Gliders are the 'missiles' of Life.",
        PATTERNS["Glider"],
    ),
    (
        "Your turn",
        "Try the stamp menu for famous patterns like the Gosper glider gun, "
        "or open Challenges to test your skills. Good luck!",
        PATTERNS["Gosper glider gun"],
    ),
)


# ----- Game types, cards and robot difficulty -----
GAME_TYPES = {
    "classic": "Classic",
    "koth": "King of the hill",
    "royale": "Shrinking board",
    "coop": "Co-op vs virus",
    "open": "Open borders",
    "flag": "Capture the flag",
}
GAME_TYPE_BY_LABEL = {label: key for key, label in GAME_TYPES.items()}
GAME_TYPE_DESCRIPTIONS = {
    "classic": "Keep cells alive in your territory. Last team standing wins.",
    "koth": (
        "A neutral hill sits in the middle. Grow into it: whoever holds more "
        "hill cells after a turn scores a point. First to 10 points wins."
    ),
    "royale": (
        "Every 3 turns the edges of the board die and the playing area "
        "shrinks. Stay away from the edges!"
    ),
    "coop": (
        "Everyone is on the same team. A purple virus invades from the edges "
        "every turn - draw on virus cells to destroy them. Survive 20 turns."
    ),
    "open": (
        "Borders are open: patterns can grow into enemy land, and gliders "
        "become missiles. Cells count for whoever's colour they are."
    ),
    "flag": (
        "Each player has an unbreakable flag (gold-outlined block). Hit an "
        "enemy flag with attacks 5 times to knock that player out."
    ),
}
NEUTRAL_AREA = -1
NEUTRAL_ZONE_HALF = 6
KOTH_TARGET_POINTS = 10
ROYALE_SHRINK_EVERY = 3
ROYALE_SHRINK_STEP = 2
COOP_SURVIVE_ROUNDS = 20
FLAG_HIT_POINTS = 5
VIRUS_COLOR = "#8a2be2"
FLAG_OUTLINE = "#ffd166"
DEAD_ZONE_COLOR = "#1c2638"
HILL_COLOR = "#ffd166"
DRAFT_HAND_SIZE = 3
BOMB_CARD = "Bomb"
DRAFT_CARDS = (
    "Glider",
    "Block",
    "Blinker",
    "Beacon",
    "Toad",
    "R-pentomino",
    "Lightweight spaceship",
    BOMB_CARD,
)
CARD_DESCRIPTIONS = {
    "Glider": "Travels diagonally",
    "Block": "Never changes",
    "Blinker": "Flips every turn",
    "Beacon": "Blinks in place",
    "Toad": "Wiggles in place",
    "R-pentomino": "Explodes into many cells",
    "Lightweight spaceship": "Flies sideways",
    BOMB_CARD: "Destroys a 3x3 area",
}
# plans: how many moves a robot simulates before choosing the best one.
# attack: chance per turn that it attacks instead of growing.
BOT_DIFFICULTIES = {
    "Easy": {"plans": 3, "attack": 0.1},
    "Medium": {"plans": 8, "attack": 0.25},
    "Hard": {"plans": 20, "attack": 0.4},
}
DEFAULT_BOT_DIFFICULTY = "Medium"
REPLAY_FRAME_LIMIT = 600


def neutral_zone_for(width, height):
    center_x, center_y = width // 2, height // 2
    return (
        center_x - NEUTRAL_ZONE_HALF,
        center_y - NEUTRAL_ZONE_HALF,
        center_x + NEUTRAL_ZONE_HALF,
        center_y + NEUTRAL_ZONE_HALF,
    )


def board_territory(mode, width, height, x, y, neutral_zone=None):
    """Which area a cell belongs to: a player index, or NEUTRAL_AREA."""
    if neutral_zone is not None:
        x1, y1, x2, y2 = neutral_zone
        if x1 <= x < x2 and y1 <= y < y2:
            return NEUTRAL_AREA
    if mode == "1v1":
        return 0 if x < width // 2 else 1
    column = 0 if x < width // 2 else 1
    row = 0 if y < height // 2 else 1
    return row * 2 + column


def territory_bounds(mode, width, height, area):
    """(x1, y1, x2, y2) of a player's territory, end-exclusive."""
    if mode == "1v1":
        half = width // 2
        return (0, 0, half, height) if area == 0 else (half, 0, width, height)
    half_x, half_y = width // 2, height // 2
    x1 = 0 if area % 2 == 0 else half_x
    y1 = 0 if area < 2 else half_y
    return (x1, y1, x1 + half_x, y1 + half_y)


def territory_center(mode, width, height, area):
    x1, y1, x2, y2 = territory_bounds(mode, width, height, area)
    return ((x1 + x2) // 2, (y1 + y2) // 2)


def in_play(width, height, margin, x, y):
    return margin <= x < width - margin and margin <= y < height - margin


def areas_connected(game_type, area, other_area):
    """Can a cell in `area` count as a neighbour of a cell in `other_area`?

    Normally each territory runs its own separate Life. Open borders joins
    everything; King of the hill joins every territory to the hill only.
    """
    if area == other_area or game_type == "open":
        return True
    return game_type == "koth" and NEUTRAL_AREA in (area, other_area)


def board_life_step(cells, width, height, territory_of, playable, game_type,
                    fixed_cells=None):
    """One multiplayer generation. `cells` maps (x, y) -> colour.

    Used by both the server (the real game) and the client (the preview), so
    the preview always follows exactly the same rules.
    A newborn cell takes the most common colour of its three parents.
    `fixed_cells` (flags) never die.
    """
    neighbor_counts = {}
    parent_colors = {}
    for (x, y), color in cells.items():
        area = territory_of(x, y)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                if dx == 0 and dy == 0:
                    continue
                nx, ny = x + dx, y + dy
                if (
                    0 <= nx < width
                    and 0 <= ny < height
                    and playable(nx, ny)
                    and areas_connected(game_type, area, territory_of(nx, ny))
                ):
                    neighbor = (nx, ny)
                    neighbor_counts[neighbor] = neighbor_counts.get(neighbor, 0) + 1
                    parent_colors.setdefault(neighbor, []).append(color)
    next_cells = {}
    for point, count in neighbor_counts.items():
        if point in cells:
            if count in (2, 3):
                next_cells[point] = cells[point]
        elif count == 3:
            next_cells[point] = Counter(parent_colors[point]).most_common(1)[0][0]
    if fixed_cells:
        next_cells.update(fixed_cells)
    return next_cells


def card_cells(name, anchor, rotation, territory_of, playable):
    """Cells covered by a draft card placed with its centre at `anchor`."""
    x, y = anchor
    if name == BOMB_CARD:
        area = territory_of(x, y)
        return {
            (x + dx, y + dy)
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            if playable(x + dx, y + dy) and territory_of(x + dx, y + dy) == area
        }
    pattern = rotate_pattern(PATTERNS[name], rotation)
    width = max(px for px, _ in pattern) + 1
    height = max(py for _, py in pattern) + 1
    return {(x - width // 2 + px, y - height // 2 + py) for px, py in pattern}


# ----- Multiplayer "How to play" pages -----
# Each page is (title, text, frames). A frame is a list of (x, y, kind) drawn
# on a small 24x10 demo board split into "your" half (left) and an enemy half.
HOW_TO_COLUMNS = 24
HOW_TO_ROWS = 10
HOW_TO_OWN = "#5aa9ff"
HOW_TO_ENEMY = "#ffd166"
TUTORIAL_SEEN_PATH = Path.home() / ".conway_life_tutorial_seen"


def _demo_allowed(left_half):
    half = HOW_TO_COLUMNS // 2

    def allowed(point):
        x, y = point
        in_half = x < half if left_half else x >= half
        return in_half and 0 <= y < HOW_TO_ROWS

    return allowed


def _place(pattern, x, y):
    return {(x + px, y + py) for px, py in pattern}


def _evolve_frames(cells, generations, kind, left_half):
    frames = []
    current = set(cells)
    for _ in range(generations + 1):
        frames.append([(x, y, kind) for x, y in current])
        current = life_step(current, allowed=_demo_allowed(left_half))
    return frames


def _merge(*frame_lists):
    """Combine frame lists side by side (shorter lists repeat their last frame)."""
    length = max(len(frames) for frames in frame_lists)
    merged = []
    for index in range(length):
        frame = []
        for frames in frame_lists:
            frame.extend(frames[min(index, len(frames) - 1)])
        merged.append(frame)
    return merged


def build_how_to_play_pages():
    own_block = _place(PATTERNS["Block"], 2, 2)
    own_blinker = _place(PATTERNS["Blinker"], 6, 6)
    enemy_glider = _place(PATTERNS["Glider"], 14, 1)
    enemy_block = _place(PATTERNS["Block"], 19, 6)
    enemy_blinker = _place(PATTERNS["Blinker"], 14, 6)
    enemy_safe_block = _place(PATTERNS["Block"], 19, 1)

    goal = _merge(
        _evolve_frames(own_block | own_blinker, 12, "own", True),
        _evolve_frames(enemy_glider | enemy_block, 12, "enemy", False),
    )

    l_shape = _place(_pattern_from_rows("OO", "O."), 3, 3)
    lonely = _place(_pattern_from_rows("OO"), 8, 7)
    rules = [
        [(x, y, "own") for x, y in l_shape | lonely],
        [(x, y, "own") for x, y in life_step(l_shape | lonely)],
    ]
    rules = [rules[0]] * 3 + [rules[1]] * 3

    setup_pattern = sorted(_place(PATTERNS["R-pentomino"], 4, 3) | own_block)
    setup = [
        [(x, y, "own") for x, y in setup_pattern[:count]]
        for count in range(len(setup_pattern) + 1)
    ] + [[(x, y, "own") for x, y in setup_pattern]] * 3

    grow_base = _place(PATTERNS["Blinker"], 3, 4)
    grow_added = [(3, 3), (4, 5), (5, 3)]
    grow = []
    for count in range(len(grow_added) + 1):
        frame = [(x, y, "own") for x, y in grow_base]
        frame += [(x, y, "stroke") for x, y in grow_added[:count]]
        grow.append(frame)
    grow += [grow[-1]] * 3

    preview_cells = grow_base | set(grow_added)
    ghost = simulate(preview_cells, 10, allowed=_demo_allowed(True))
    preview_frame = [(x, y, "own") for x, y in grow_base]
    preview_frame += [(x, y, "stroke") for x, y in grow_added]
    preview_frame += [(x, y, "ghost_own") for x, y in ghost]
    preview_plain = [(x, y, "own") for x, y in grow_base]
    preview_plain += [(x, y, "stroke") for x, y in grow_added]
    preview = [preview_plain] * 3 + [preview_frame] * 6

    # Hit the blinker's centre and two corners of the lower block; the
    # upper block is left alone so the red preview has something to show.
    enemy_cells = enemy_block | enemy_blinker | enemy_safe_block
    targets = {(15, 6), (19, 6), (20, 7)}
    after_attack = enemy_cells - targets
    enemy_ghost = simulate(after_attack, 10, allowed=_demo_allowed(False))
    aim = [(x, y, "enemy") for x, y in enemy_cells]
    attack = [list(aim)]
    for count in range(1, len(targets) + 1):
        frame = list(aim)
        frame += [(x, y, "attack_x") for x, y in sorted(targets)[:count]]
        attack.append(frame)
    attack.append(attack[-1] + [(x, y, "ghost_enemy") for x, y in enemy_ghost])
    attack.append(attack[-1])
    attack.append(
        [(x, y, "enemy") for x, y in after_attack]
        + [(x, y, "flash") for x, y in targets]
    )
    attack.append(attack[-1])
    attack += _evolve_frames(after_attack, 4, "enemy", False)
    attack += [attack[-1]] * 2

    turn = _merge(
        [[(x, y, "own") for x, y in preview_cells]] * 2
        + _evolve_frames(preview_cells, 10, "own", True)[1:],
        [
            [(x, y, "enemy") for x, y in after_attack]
            + [(x, y, "flash") for x, y in targets]
        ] * 2
        + _evolve_frames(after_attack, 10, "enemy", False)[1:],
    )

    glider = _place(PATTERNS["Glider"], 6, 1)
    open_borders = []
    current = set(glider)
    for _ in range(26):
        open_borders.append([
            (x, y, "own") for x, y in current
            if 0 <= x < HOW_TO_COLUMNS and 0 <= y < HOW_TO_ROWS
        ])
        current = life_step(current)
    open_borders += [open_borders[-1]] * 3

    return (
        (
            "1. The goal",
            "The board is split in two (four in Duo). The left half is YOUR "
            "territory, the right half belongs to your opponent. Keep living "
            "cells in your territory - if your half becomes empty, you are "
            "out. The last player or team with cells wins. If the match timer "
            "runs out, whoever has the most cells wins.",
            goal,
        ),
        (
            "2. How cells live and die",
            "Every generation each cell counts its 8 neighbours. A live cell "
            "with 2 or 3 live neighbours survives; with fewer it dies of "
            "loneliness, with more it dies of overcrowding. An empty cell "
            "with exactly 3 live neighbours is born. Here the L-shape grows "
            "into a stable 2x2 block, while the lonely pair dies.",
            rules,
        ),
        (
            "3. Setup",
            "At the start everyone draws a starting pattern in their own "
            "territory (up to the host's cell limit). Erase with E or by "
            "holding Shift. The game starts when the host presses Start or "
            "when the 60-second setup timer runs out. Tip: a 2x2 block never "
            "changes, so it is a safe 'base' to start with.",
            setup,
        ),
        (
            "4. Your turn: grow",
            "Each turn everyone draws at the same time. Click cells in your "
            "own territory to add them (outlined in white until you submit). "
            "You can only place a few cells per turn, so choose carefully. "
            "Press Space or 'Submit turn' when you're done - or the turn "
            "timer submits for you.",
            grow,
        ),
        (
            "5. The preview (dashed boxes)",
            "The DASHED boxes in your colour are a prediction: they show where "
            "your cells will be after this turn's generations have run. They "
            "are not real cells. Change your drawing until the preview looks "
            "good, then submit. Press G to turn the preview on or off.",
            preview,
        ),
        (
            "6. Attacking (red X)",
            "Click cells in an ENEMY territory to attack. Each attacked cell "
            "gets a red X; when the turn runs, any enemy cell under an X is "
            "destroyed. The RED dashed boxes preview what the enemy will look "
            "like after your attack. Aim at the cells that hold their "
            "patterns together. One turn = grow OR attack, one territory only.",
            attack,
        ),
        (
            "7. After everyone submits",
            "The board plays the turn as an animation. It first flashes SOLID "
            "RED where attacks landed, then those cells disappear and the "
            "generations run. Then the next turn begins. Watch the score bar "
            "under the board to see who is ahead.",
            turn,
        ),
        (
            "8. Game types and cards",
            "Classic: last one standing.  King of the hill: hold the dashed "
            "HILL in the middle to score points.  Shrinking board: the edges "
            "collapse every 3 turns.  Co-op vs virus: team up and destroy the "
            "purple virus.  Open borders: patterns (like this glider) can fly "
            "into enemy land.  Capture the flag: hit the enemy's gold flag 5 "
            "times.  Card draft: instead of drawing, pick one of 3 pattern "
            "cards each turn - great for beginners!",
            open_borders,
        ),
        (
            "9. What everything means",
            None,
            None,
        ),
    )


HOW_TO_LEGEND = (
    ("own", "Your living cells (shown in your colour)."),
    ("enemy", "Enemy living cells (shown in their colour)."),
    ("stroke", "Cells you are adding this turn (not submitted yet)."),
    ("ghost_own", "Dashed box in your colour: where your cells will be after the turn."),
    ("attack_x", "Red X: an enemy cell you will destroy this turn."),
    ("ghost_enemy", "Red dashed box: what the enemy will look like after your attack."),
    ("flash", "Solid red during the animation: an attack that hit."),
)


def draw_demo_cell(canvas, left, top, size, kind):
    inset = max(1, size * 0.1)
    x1, y1 = left + inset, top + inset
    x2, y2 = left + size - inset, top + size - inset
    if kind == "own":
        canvas.create_rectangle(x1, y1, x2, y2, fill=HOW_TO_OWN, outline="")
    elif kind == "enemy":
        canvas.create_rectangle(x1, y1, x2, y2, fill=HOW_TO_ENEMY, outline="")
    elif kind == "stroke":
        canvas.create_rectangle(
            x1, y1, x2, y2, fill=HOW_TO_OWN, outline="#ffffff", width=2
        )
    elif kind == "ghost_own":
        canvas.create_rectangle(
            x1 + 1, y1 + 1, x2 - 1, y2 - 1, outline=HOW_TO_OWN, dash=(3, 2)
        )
    elif kind == "ghost_enemy":
        canvas.create_rectangle(
            x1 + 1, y1 + 1, x2 - 1, y2 - 1, outline=ATTACK_COLOR, dash=(3, 2)
        )
    elif kind == "attack_x":
        canvas.create_rectangle(x1, y1, x2, y2, outline=ATTACK_COLOR, width=2)
        canvas.create_line(x1, y1, x2, y2, fill=ATTACK_COLOR, width=2)
        canvas.create_line(x2, y1, x1, y2, fill=ATTACK_COLOR, width=2)
    elif kind == "flash":
        canvas.create_rectangle(x1, y1, x2, y2, fill=ATTACK_COLOR, outline="")


SETTINGS_PATH = Path.home() / ".conway_life_settings.json"
ACHIEVEMENTS = {
    "student": ("Student", "Finish the singleplayer tutorial."),
    "ready_to_play": ("Ready to play", "Read the whole multiplayer guide."),
    "glider_pilot": ("Glider pilot", "Place a glider stamp in singleplayer."),
    "gun_smith": ("Gun smith", "Place a Gosper glider gun."),
    "rule_explorer": ("Rule explorer", "Try 3 different rule sets in singleplayer."),
    "challenge_master": ("Challenge master", "Complete every challenge."),
    "first_game": ("Hello, world", "Finish your first multiplayer game."),
    "first_win": ("First victory", "Win a multiplayer game."),
    "underdog": ("Underdog", "Win while your team has fewer than 10 cells."),
    "demolition": ("Demolition", "Destroy 50 enemy or virus cells in one game."),
    "card_shark": ("Card shark", "Win a game with card draft on."),
    "robot_slayer": ("Robot slayer", "Beat Hard robots."),
    "koth_win": ("King of the hill", "Win a King of the hill game."),
    "royale_win": ("Last one standing", "Win a Shrinking board game."),
    "coop_win": ("Vaccinated", "Survive the virus in Co-op."),
    "open_win": ("Borderless", "Win an Open borders game."),
    "flag_win": ("Flag captor", "Win a Capture the flag game."),
}


def load_settings():
    try:
        with SETTINGS_PATH.open("r", encoding="utf-8") as settings_file:
            settings = json.load(settings_file)
    except (OSError, ValueError):
        settings = {}
    if not isinstance(settings, dict):
        settings = {}
    settings.setdefault("colorblind", False)
    settings.setdefault("achievements", {})
    settings.setdefault("rules_used", [])
    settings.setdefault("challenges_done", [])
    return settings


def save_settings(settings):
    try:
        with SETTINGS_PATH.open("w", encoding="utf-8") as settings_file:
            json.dump(settings, settings_file, indent=2)
    except OSError:
        LOGGER.exception("Could not save settings.")


def match_achievements(state, player_index, is_winner):
    """Which achievements a finished multiplayer game earns this player."""
    earned = ["first_game"]
    hits = state.get("stats", {}).get("attack_hits", {}).get(str(player_index), 0)
    if hits >= 50:
        earned.append("demolition")
    if not is_winner:
        return earned
    earned.append("first_win")
    game_type = state.get("game_type", "classic")
    if game_type != "classic":
        earned.append(f"{game_type}_win")
    if state.get("draft"):
        earned.append("card_shark")
    if state.get("bot_difficulty") == "Hard":
        earned.append("robot_slayer")
    my_team = state["players"][player_index]["team"]
    if state.get("scores", {}).get(str(my_team), 0) < 10:
        earned.append("underdog")
    return earned


def load_match_history():
    try:
        with HISTORY_PATH.open("r", encoding="utf-8") as history_file:
            history = json.load(history_file)
    except (OSError, ValueError):
        return []
    return history if isinstance(history, list) else []


def save_match_result(entry):
    history = load_match_history()
    history.append(entry)
    history = history[-HISTORY_LIMIT:]
    try:
        with HISTORY_PATH.open("w", encoding="utf-8") as history_file:
            json.dump(history, history_file, indent=2)
    except OSError:
        LOGGER.exception("Could not save match history.")
