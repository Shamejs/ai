# AI kursa projekti

<<<<<<< HEAD
Šajā repozitorijā ir četras Python projektu grupas:

1. [Labirinti](#labirinti)
2. [Tic-Tac-Toe ar Swap2](#tic-tac-toe-ar-swap2)
3. [Blackjack ar kāršu skaitīšanas botu](#blackjack-ar-kāršu-skaitīšanas-botu)
4. [Game of Life un Pocket Party](#game-of-life-un-pocket-party)
=======
## Iesniegtie darbi

Atjaunots 2026-12-10 13:52. **X** — darbs ir iesniegts, **–** — nav iesniegts,
tukšs lauks — darbs vēl nav uzdots.
Tabula rāda tikai to, vai darbs ir iesniegts, nevis tā vērtējumu.
Piezīmēs zem tabulas norādīti arī liekie faili un tas, kas vēl jāizlabo.
>>>>>>> db191a621f0deb15984b99a0354766ecfbcf1b56

| Students | Game of Life | Labirints | Tic-Tac-Toe | Blackjack | IMDB | Ceļa zīmes | Čūska |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| [Anete / Ance](https://github.com/Babushka007/ai) | X | X | – | X ¹ | X | X | – |
| [Artūrs Krauklis](https://github.com/Krauklitis349-cloud/ai) ² | X | X | – ³ | X | X | – | X ⁴ |
| [Karlis](https://github.com/Shamejs/ai) | X ⁵ | X | – | X | – | – | X ⁶ |
| [Klāvs Barons-Kaupa](https://github.com/Klaavs451/ai) | X | X | X | X | X | X | X ⁷ |
| [Undine Stafecka](https://github.com/undinestafecka1/ai) | X ⁸ | X | X | X | – | – | – |
| [Valters](https://github.com/valt3rs/MI_kurss) | X | X | – | X ⁹ | – | – | – |
| [Zane Goldmane](https://github.com/littlezany/ai) | X | X | X | X | X | X | X |
| [Žans Sulojevs](https://github.com/exploit123321/ai) ¹⁰ | X | X | X | X | X | X | X |
| [Ņikita](https://github.com/nikadon54-pixel/ai) | – | – | – | – | – | – | – |

¹ Lieks fails: `blackjack/Ance/RULES.md`, veca kopija no kopīgajiem noteikumiem.

² Game of Life, IMDB un Čūska paņemti no Artūra repozitorija 2026-12-04 bez Pull Request: tie bija mapē
`tic-tac-toe/Arturs bez z/`. Tagad tie ir mapēs `game-of-life/Arturs/`, `imdb/Arturs/` un `snake/Arturs/`.

³ Mapē `Arturs bez z/` ir tikai `gui.py`, identisks kopīgajam. Lai ieskaitītu darbu, jāiesūta savs `bot.py`.

⁴ Aģents trenēts ar paša pārveidotu vidi un citām kartēm (12 × 16 bez malu sienām, papildu `karte_4`), tāpēc
README rezultāti nav salīdzināmi. `agent.py` turnīrā darbojas, bet `train.py`, `live.py` un `test_snake.py` meklē
`karte_4` un ar kopīgo vidi nestrādā. Jāpārtrenē ar kopīgo `snake_env.py`.

⁵ Fails `Game of life Kārlis.py` ir mapes `game-of-life/` saknē, nevis savā mapē `game-of-life/Karlis/`.

⁶ Aģents kartēs, kuru sienas tas atpazīst, iet pa iepriekš aprēķinātu Hamiltona ciklu (`cycle.py`), un Q tabulu
lieto tikai kā rezervi. Tā ir ar roku rakstīta stratēģija, ko noteikumi (4.1) aizliedz; aģentam jāmācās pašam.

⁷ Iesniegtas divas versijas, `snake/Klavs/Klavs_v1/` un `snake/Klavs/Klavs_v2/`, un turnīrā piedalās abas.
Vērtējumam jānorāda, kura ir galvenā, vai otra jāizņem.

⁸ Liekie faili: `Thumbs.db` un divi `.webp` attēli; programma tos tieši nepiemin.

⁹ Lieks fails: `final bot.py` (cits funkciju formāts, turnīrs to nelieto).

¹⁰ Visi darbi iesniegti ar Pull Request #35–#41 un apvienoti ar `main` 2026-12-04.
Katrs darbs ir savā mapē `<darbs>/zans_sulojevs/`. Agrāk iesniegtā spēle Pocket Party (PR #6) no repozitorija ir izņemta.

Ja tavs darbs ir gatavs, bet tabulā nav atzīmēts, iesūti to ar Pull Request.

## Darbi

- **Game of Life** — Konveja šūnu simulācija ar grafisko saskarni un paša izdomātiem papildinājumiem. [Noteikumi](game-of-life/RULES.md) · [Apraksts](game-of-life/README.md)
- **Labirints** — programma, kas nolasa labirintu no teksta faila, atrod un parāda ceļu no sākuma līdz mērķim. [Noteikumi](maze/RULES.md) · [Apraksts](maze/README.md)
- **Tic-Tac-Toe** — bots 15 × 15 laukumam: uzvar 5 simboli pēc kārtas, atklātne Swap2. [Noteikumi](tic-tac-toe/RULES.md) · [Apraksts](tic-tac-toe/README.md)
- **Blackjack** — bots, kas izvēlas likmi un gājienus un sacenšas turnīrā ar citiem botiem. [Noteikumi](blackjack/RULES.md) · [Apraksts](blackjack/README.md)
- **IMDB** — modelis, kas pēc filmas atsauksmes teksta nosaka, vai tā ir pozitīva vai negatīva. [Noteikumi](imdb/RULES.md) · [Apraksts](imdb/README.md)
- **Ceļa zīmes** — neironu tīkls, kas attēlā atpazīst vienu no 43 ceļa zīmju klasēm. [Noteikumi](signs/RULES.md) · [Apraksts](signs/README.md)
- **Čūska** — čūska, kas spēlē pati un mācās no atalgojuma (Q-learning) kartēs ar sienām. [Noteikumi](snake/RULES.md) · [Apraksts](snake/README.md)

## Jaunākā versija citā datorā

Ja strādā vairākos datoros, pirms darba otrā datorā ielādē jaunāko versiju no GitHub:

```
git fetch origin
git reset --hard origin/main
git clean -fd
```

Pēc šīm komandām mape būs tieši tāda pati kā `origin/main` GitHub.

**Uzmanību, šīs komandas neatgriezeniski izdzēš lokālās izmaiņas:**

- `git reset --hard` izdzēš visas nesaglabātās (ne-commit) izmaiņas failos, kas jau ir repozitorijā.
- `git reset --hard` izdzēš arī lokālos commit, kas nav aizsūtīti ar `git push`.
- `git clean -fd` izdzēš jaunus failus un mapes, kas vēl nav pievienoti ar `git add`, piemēram, tikko izveidotu `bot.py`.
- Faili, kas minēti `.gitignore` (dati mapē `data/`, `*.csv`, uztrenētie svari `*.pt` un `*.keras`, `.venv/`), paliek, jo `git clean` bez `-x` tos neaiztiek.

Pirms palaišanas pārbaudi, vai nekas netiks pazaudēts:

```
git status                  # nesaglabātās izmaiņas un jaunie faili
git log origin/main..HEAD   # lokālie commit, kas nav GitHub
git clean -nd               # ko izdzēstu git clean (neko nedzēš)
```

<<<<<<< HEAD
Tests:

```powershell
python -m unittest tic-tac-toe/test_game.py -v
```

## Blackjack ar kāršu skaitīšanas botu

[`blackjack/Undine/blackjack.py`](blackjack/Undine/blackjack.py) ir Tkinter Blackjack
spēle ar četrām kavām, kuras sajauc pēc 52 izspēlētām kārtīm. Spēlētājs sāk ar 1000
žetoniem. Bots spēlē automātiski un turpina arī pēc žetonu iztērēšanas: bilance tiek
papildināta līdz 1000, tiek sajaukta jauna kava, un uzvaru/zaudējumu statistika
saglabājas. Gājieni seko ar īsām pauzēm (50 ms starp botu darbībām un 100 ms starp
partijām). Bots liek 5–25 žetonus atkarībā no Hi-Lo patiesā skaita un precīzi
aprēķina atlikušās kavas EV ņemšanai, palikšanai un dubultošanai; pāru dalīšanai
izmanto standarta pamatstratēģiju. Dīlera aizklātā kārts tiek varbūtiski modelēta.
Kārtis attēlotas ar mastīm un kāršu zīmējumu. Spēlei ir palaišanas fails
[`Play Blackjack.bat`](game-of-life/zane/Play%20Blackjack.bat).

```powershell
$env:PYTHONPATH = "blackjack\Undine"
python blackjack\Undine\blackjack.py
python -m unittest discover -s game-of-life\zane -p test_blackjack.py -v
```

## Game of Life un Pocket Party

[`game-of-life/`](game-of-life/) satur vairākas patstāvīgas Conway's Game of Life
implementācijas, kā arī lokālu 3D ballīšu galda spēli.

**Studentu devums:**

- **Valters** — izveidoja [`valters/gol_ansons.py`](game-of-life/valters/gol_ansons.py),
  interaktīvu Game of Life versiju ar iestatījumu logu un vizualizāciju.
- **Anete (Ance)** — izveidoja [`ance/`](game-of-life/ance/) Pygame/Tkinter versiju,
  centrālo simetriju, krāsu sajaukšanu, zīmējumu saglabāšanu/atvēršanu un testus.
- **Zane Goldmane** — izveidoja [`zane/`](game-of-life/zane/) Solo un LAN multiplayer
  versiju, dzēšanu ar atslēgu, serveri/klientu un palaišanas failus.
- **Undine Stafecka** — izveidoja [`Undine/Life.py`](game-of-life/Undine/Life.py),
  paplašināmu vizuāli bagātu simuliāciju ar tēmu, animāciju un importēšanu.
- **GitHub `exploit123321`** — izveidoja [`Pocket Party`](game-of-life/pocket-party/)
  3D pass-and-play ballīšu spēli ar Python noteikumiem, Three.js skatu, saglabāšanu,
  mini-spēlēm un testiem.
- **Eduards Rens** — integrēja Pocket Party projektu, pakalpojuma palaišanu un GitHub Actions
  testu vidi, kā arī apvienoja atsevišķās Game of Life versijas vienā repozitorijā.

### Pocket Party palaišana

Nepieciešams Python 3.10+ un pārlūks ar WebGL2; papildu pip pakotnes nav vajadzīgas.

```powershell
cd game-of-life\pocket-party
python server.py --open
```

Uz Windows var izmantot [`Play Game.bat`](game-of-life/pocket-party/Play%20Game.bat).
Detalizētas Pocket Party instrukcijas atrodas [`game-of-life/pocket-party/README.md`](game-of-life/pocket-party/README.md).
=======
Ja kaut ko gribi paturēt, pirms aiziešanas no pirmā datora izpildi `git add`, `git commit` un `git push`,
vai arī noglabā izmaiņas ar `git stash -u` un vēlāk atjauno ar `git stash pop`.
>>>>>>> db191a621f0deb15984b99a0354766ecfbcf1b56
