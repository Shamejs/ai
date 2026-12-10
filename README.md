# AI kursa projekti

## Iesniegtie darbi

Atjaunots 2026-12-10 13:52. **X** — darbs ir iesniegts, **–** — nav iesniegts,
tukšs lauks — darbs vēl nav uzdots.
Tabula rāda tikai to, vai darbs ir iesniegts, nevis tā vērtējumu.
Piezīmēs zem tabulas norādīti arī liekie faili un tas, kas vēl jāizlabo.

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

Ja kaut ko gribi paturēt, pirms aiziešanas no pirmā datora izpildi `git add`, `git commit` un `git push`,
vai arī noglabā izmaiņas ar `git stash -u` un vēlāk atjauno ar `git stash pop`.
