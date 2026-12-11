# AI kursa projekti

## Iesniegtie darbi

Atjaunots 2026-12-11. Skaitlis — darba vērtējums punktos, **X** — iesniegts, vēl nav novērtēts,
**–** — nav iesniegts, tukšs lauks — darbs vēl nav uzdots. **Kopā** — visu novērtēto darbu punktu summa.
Par ko atņemti punkti, jautājumi aizstāvēšanai un piezīmes (liekie faili, kas jāizlabo) ir sadaļā
[Vērtējumi](#vērtējumi) faila beigās.

| Students | Game of Life | Labirints | Tic-Tac-Toe | Blackjack | IMDB | Ceļa zīmes | Čūska | Kopā |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| [Ance](#ance) | X | 1,0 | 1,0 | 1,0 | 0,9 | 1,0 | 1,0 | **5,9** |
| [Artūrs](#artūrs) | X | 0,6 | 1,0 | 1,0 | 0,9 | 0,9 | 0,8 | **5,2** |
| [Kārlis](#kārlis) | X | 0,7 | 0,9 | 1,0 | 0,8 | – | 0,9 | **4,3** |
| [Klāvs](#klāvs) | X | 0,9 | 1,0 | 1,0 | 1,0 | 0,9 | 0,7 | **5,5** |
| [Ņikita](https://github.com/nikadon54-pixel/ai) | – | – | – | – | – | – | – | – |
| [Undīne](#undīne) | X | 1,0 | 1,0 | 1,0 | 0,9 | 0,9 | 0,8 | **5,6** |
| [Valters](#valters) | X | 0,7 | – | 0,9 | – | – | – | **1,6** |
| [Zane](#zane) | X | 1,0 | 0,9 | 1,0 | 0,8 | 1,0 | 1,0 | **5,7** |
| [Žans](#žans) | X | 1,0 | 1,0 | 1,0 | 1,0 | 1,0 | 1,0 | **6,0** |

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

<!-- vertejumi:sakums -->

## Vērtējumi

Novērtētajiem darbiem tabulā X vietā ir punkti. Iesniegts darbs dod 0,5 punktus, un vēl 0,1 par katru izpildīto
kritēriju (kritēriji ir zemāk). Ja punkti nav pilni, pie darba ir norādīts, par ko atņemts: to var izlabot un
iesūtīt ar Pull Request. Uz jautājumiem jāspēj atbildēt aizstāvēšanā, izskaidrojot savu darbu.

### Ance

**Labirints: 1,0**

Papildus: divu spēlētāju spēle ar LAN režīmu un rezultātu tabulu. Testi iziet.

Jautājumi:

1. Kāpēc BFS vienmēr atrod īsāko ceļu, bet DFS ne? Kartē `maze_25x41` BFS atrod 76 soļus, DFS 240.
2. Kāda datu struktūra ir BFS un kāda DFS? Kas mainītos, ja BFS rindu aizstātu ar sarakstu un `pop(0)`?
3. Kāda ir BFS sarežģītība atkarībā no šūnu skaita?
4. Kartē `Ances labirints.txt` BFS un DFS atrod vienādu ceļu (202). Kāpēc tā var būt?
5. Ko nozīmē „apskatītās šūnas”, un kāpēc tas ir labāks salīdzinājums nekā laiks milisekundēs?

**Blackjack: 1,0**

Jautājumi:

1. Kā darbojas Hi-Lo skaitīšana? Kāda ir atšķirība starp tekošo un patieso skaitu, un kāpēc dala ar atlikušo kavu
   skaitu?
2. Likme aug kā 10 · 2^(TC−1), līdz 200. Kāpēc eksponenciāli? Kāds ir bankrota risks?
3. Kāpēc pie 16 pret 10 bots paliek, ja patiesais skaits ≥ 0, bet citādi velk?
4. Kāpēc `decide_action` atlikušās kavas rēķina no `len(history)`, nevis izmanto `decks_remaining`?
5. Kāpēc dubulto mīksto 19 pret 6? Vai tas ir pareizi, ja dīleris apstājas pie mīkstā 17?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā `_move_score` novērtē rūtiņu? Kāpēc ņem tikai tos 5 rūtiņu logus, kuros nav pretinieka figūru?
2. Ko nozīmē otrā svaru tabula (90, 880, 5000)? Kad tā tiek izmantota?
3. `get_move` bloķē tikai tad, ja pretinieks var uzvarēt jau nākamajā gājienā. Kas notiek ar atvērtu trijnieku?
4. Kad `swap2_respond` izvēlas `PLACE_TWO`, nevis krāsu? Kāpēc `X` un `O` gājienus novērtēt atsevišķi var būt kļūda?
5. Kāpēc bots zaudē Test1 un studentu botiem? Ko tu uzlabotu vispirms?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): Interaktīvā pārbaude ar varbūtību ir, bet 3 pārliecinātāko kļūdu iemesli ir tikai automātiski (`review_error_cues`) un izdrukāti konsolē; nekur nav pierakstīti un izskaidroti.

Jautājumi:

1. Ko dod simbolu n-grammas (`analyzer="char"`, 3–5) papildus vārdiem?
2. Kā darbojas `RandomizedSearchCV` un krosvalidācija? Kāpēc testa kopa tur netiek izmantota?
3. Kāpēc LinearSVC vajag kalibrēšanu, lai iegūtu `predict_proba`?
4. Ko dara `remove_training_leakage`, un kāpēc tas svarīgi?
5. Izvēlies vienu no 3 pārliecinātākajām kļūdām un paskaidro to pati.

**Ceļa zīmes: 1,0**

Treniņu nepalaidu (CPU, stundas): vērtēts pēc koda, `report.html` un `results.json`.

Piezīme: kļūdu skaidrojumi ir ģenerēti automātiski pēc attēla gaišuma un asuma, nevis rakstīti pēc attēla apskates.

Jautājumi:

1. Ko dara konvolūcijas slānis? Ko rāda tavas *feature maps*?
2. Kāpēc normalizācija pēc katra konvolūcijas slāņa deva lielāko pieaugumu (+9 pp)?
3. Kāpēc `Roi` izgriešana palīdz?
4. Kā tavs kods nosaka, ka attēls ir „tumšs” vai „izplūdis”? Vai tas tiešām ir kļūdas iemesls?
5. Kāpēc spoguļošanu neizmanto?

**Čūska: 1,0**

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): 25,1 vidēji (5. vieta no 9). Kļūdu un laika pārsniegumu
nav. Testi (9) iziet. `live.py` atveras un sāk treniņu. `train.py` nav atkārtots (180 000 epizožu).

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Tava pazīme „šūna jau apmeklēta” izmanto atmiņu. Kāpēc stāvoklis vairs nav tikai pašreizējais laukums, un ko tas
   dod?
3. Ko dara vidējās Q vērtības neredzētam stāvoklim (14 un 12 pazīmes)? Kad tas var kaitēt?
4. Kāpēc gala aģents apvieno divas tabulas 30/70? Kā izvēlējies svaru?
5. 91 no 100 nāvēm ir ķermenis. Kāpēc tavas pazīmes to neredz laikus?

**Piezīmes**

Čūska: `report/learning_curve.svg` ir 4,4 MB un `report/results.json` 2 MB. Līknei pietiek ar slīdošo vidējo vai
PNG attēlu, un `results.json` var glabāt bez katras epizodes rezultāta.

### Artūrs

**Labirints: 0,6**

Atņemts:

- L1 Kopīgais formāts, atrisina (−0,1): Nelasa `.txt` failus; karte ierakstīta kodā. Risināšanas algoritma nav.
- L3 Soļi un laiks (−0,1): Skaita tikai paša spēlētāja gājienus un laiku; algoritmu vai karšu salīdzinājuma nav.
- L4 Pats atrod kartes (−0,1)
- L5 Sava karte (−0,1): Kartes faila nav.

Jautājumi:

1. Kur tavā programmā ir algoritms, kas atrod ceļu? Ja tāda nav, kā tu to uzrakstītu?
2. Kā atrast īsāko ceļu līdz tuvākajai no 3 izejām?
3. Spēlē jāsavāc 4 atslēgas. Kāds ir meklēšanas stāvoklis, ja jāatrod īsākais ceļš ar visām atslēgām?
4. Kā tu nolasītu karti no `.txt` faila ar `#`, atstarpēm, `A` un `B`?

**Blackjack: 1,0**

Jautājumi:

1. No kurienes ir tava pamatstratēģijas tabula, un kāpēc tā dod labāko sagaidāmo vērtību?
2. Kā darbojas Hi-Lo, un kāpēc dala ar atlikušajām kavām?
3. Tava likme ir 50 jau pie patiesā skaita 1 un 200 pie 4. Kāds tad ir spēlētāja pārsvars?
4. Kāpēc tik agresīvas likmes palielina bankrota risku?
5. Tu dubulto mīksto 13–16 pret dīlera 3. Ko par to saka pamatstratēģija?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): `--interactive` strādā, bet 3 pārliecinātākās kļūdas nav izskaidrotas: atskaitē tikai ID un termini, README vispārīgi apraksta vienu.

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš tekstu vektorā? Kāpēc vektors ir „retināts”?
2. Kāpēc bigrammas ar 50 000 pazīmēm bija labākas par 20 000?
3. Kāpēc Naive Bayes ir vājāks par loģistisko regresiju? Ko nozīmē „naivais” pieņēmums?
4. Izvēlies vienu no 3 pārliecinātākajām kļūdām un paskaidro, kāpēc modelis kļūdījās.
5. Kāpēc tev ir sava `load_data.py` kopija, nevis kopīgā `imdb/load_data.py`?

**Čūska: 0,8**

Atņemts:

- C1 Mācās ar Q tabulu, bez stratēģijas (−0,1): Q tabula, bet trenēta ar paša pārveidotu vidi un kartēm (12 × 16 bez malu sienām), nevis ar kopīgo `snake_env.py`.
- C4 Uzlabojumi, nejaušais, pārnese (−0,1): `train.py` un testi krīt: `FileNotFoundError: maps/karte_4.txt`. Pārnese mērīta citā vidē, rezultāti nav salīdzināmi.

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): 7,8 vidēji (7. vieta no 8). Kļūdu un laika pārsniegumu nav.

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Kāpēc tava čūska trenēta citā vidē, un kā tas ietekmē turnīra rezultātu?
3. Kas ir stāvokļu „aliasing” (README), un kā tavas pazīmes to mazina?
4. Kas notiek, ja ε visu laiku ir 0? Ja 1?
5. Kāpēc bāzes aģents kartēs ar sienām spēlē sliktāk?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā `WINDOW_SCORES` novērtē piecu rūtiņu logu? Kāpēc svari aug tik strauji?
2. Kāpēc tavs bots zaudē Test3 (Iterative Negamax)?
3. Kas ir `bot_easy.py` un `bot_smart.py`, un kurš no tiem ir turnīrā?
4. Kā `swap2_propose` izvēlas atklātni?
5. Ko pārbauda `test_game.py`?

**Ceļa zīmes: 0,9**

Atņemts:

- S3 Eksperimenti, acc, macro F1, kļūdas (−0,1): 5 eksperimenti, tests 98,61 %, macro F1 0,980, bet 3 kļūdas nav izskaidrotas: tabulā „kļūdas iemesls jāvērtē attēlā”, tikai izmērs un gaišums.

Treniņu nepalaidu (CPU, stundas): vērtēts pēc koda, `report.html` un `results.json`.

Jautājumi:

1. Ko dara konvolūcijas slānis? Ko rāda 6. attēls?
2. Kāpēc E1 bāzes modelim validācijā tikai 74 %?
3. Kāpēc augmentācijā nelieto spoguļošanu?
4. Paskaidro, kāpēc modelis 100 km/h sajauca ar 120 km/h ar 100 % pārliecību.
5. Ko pārbauda `test_signs.py`?

**Piezīmes**

Game of Life, IMDB un Čūska paņemti no Artūra repozitorija 2026-12-04 bez Pull Request: tie bija mapē
`tic-tac-toe/Arturs bez z/`. Tagad tie ir mapēs `game-of-life/Arturs/`, `imdb/Arturs/` un `snake/Arturs/`.

Tic-Tac-Toe: mapē `Arturs bez z/` ir tikai `gui.py`, identisks kopīgajam. Lai ieskaitītu darbu, jāiesūta savs `bot.py`.

### Kārlis

**Labirints: 0,7**

Atņemts:

- L1 Kopīgais formāts, atrisina (−0,1): Sākumu pazīst tikai kā `S/P/@`, mērķi kā `E/G/F/T`. `A` un `B` nepazīst, tāpēc neatver nevienu kursa karti: „neatpazīts simbols 'A'”.
- L4 Pats atrod kartes (−0,1): Meklē mapē `maze/` un `maps/`, bet visas kartes noraida (L1 dēļ): „Mapē nav atrasta derīga .txt karte”.
- L5 Sava karte (−0,1): Nav.

Jautājumi:

1. Kāpēc programma neatver nevienu kartes failu mapē `maze/`? Ko vajadzētu mainīt?
2. Kāda ir atšķirība starp Dijkstra un BFS šajā uzdevumā?
3. Kāda heiristika ir A*? Kāpēc tā nekad nepārvērtē attālumu, un kāpēc tas ir svarīgi?
4. Ko dara rinda `if cost != costs[current]: continue`?
5. Tavā DFS šūnai vecāku pieraksta, kad to ieliek stekā, nevis kad to izņem. Vai tas ir „īsts” DFS?

**Blackjack: 1,0**

Jautājumi:

1. Bots saucas `MonteCarloBot`. Kur kodā ir Montekarlo metode?
2. Kas ir indeksu spēles (`_count_deviation`)? Izskaidro vienu, piemēram, 15 pret 10 pie patiesā skaita ≥ 4.
3. Kāpēc likme ir ierobežota līdz 5 vienībām (50)?
4. Kāpēc `bot.py` ielādē citu failu caur `importlib`, nevis ar parastu `import`?

**IMDB: 0,8**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): Konsolē un GUI ar pārliecību un vārdu svariem, bet visām 3 kļūdām viens un tas pats kodā ierakstīts teikums („Modelis balstās uz leksiskajiem svariem un nevar pilnībā uztvert sarkasma, ironijas …”).
- I5 Palaižams, bez datiem, atskaite (−0,1): Palaižams no nulles (75 s), dati nav repozitorijā, bet atskaites nav: README apraksta tikai lietotnes atvēršanu, rezultātu un secinājumu nav.

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos?
2. Izvēlies vienu no 3 kļūdām un paskaidro, kāpēc modelis kļūdījās. Vai tiešām iemesls ir sarkasms?
3. Kāpēc bigrammas uzlaboja rezultātu?
4. Ko rāda precizitāte pēc atsauksmes garuma?
5. Kā `top_error_evidence` aprēķina katra vārda ieguldījumu?

**Čūska: 0,9**

Atņemts:

- C1 Mācās ar Q tabulu, bez stratēģijas (−0,1): Kartēs, kuru sienas atpazīst, aģents iet pa iepriekš aprēķinātu Hamiltona ciklu (`cycle.py`); Q tabula tikai rezervei. Ar roku rakstīta stratēģija (noteikumi 4.1).

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): 55,0 vidēji, 1. vieta, bet tikai Hamiltona cikla dēļ. Kļūdu un laika pārsniegumu nav.

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Kas ir Hamiltona cikls, un kāpēc čūska pa to nekad neietriecas sevī?
3. Kāpēc noteikumi aizliedz šādu stratēģiju? Cik ābolu tavs aģents apēd tikai ar Q tabulu?
4. Kāpēc E3 (papildu pazīmes) bija daudz sliktāks par E1?
5. Kas notiek, ja ε visu laiku ir 0?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais 0,90 s; 136 no 260 izsaukumiem virs 0,5 s (budžets 0,82 s). Limits 1 s, bet rezerve maza.

Pārbaudē ar testa botiem: zaudē Test2 un Test3, ar Test1 1 : 1.

Jautājumi:

1. Kā strādā tavs `_negamax` un kāpēc tam vajag `deadline`?
2. Kāpēc tavs bots domā 0,82 s, ja limits ir 1 s? Kas notiek ar lēnāku datoru?
3. Kāpēc tavs bots zaudē Test2, kas skatās tikai vienu gājienu uz priekšu?
4. Kā `_line_window_score` novērtē rūtiņu?
5. Kā `swap2_respond` izvēlas, ko darīt?

**Piezīmes**

Game of Life: fails `Game of life Kārlis.py` ir mapes `game-of-life/` saknē, nevis savā mapē `game-of-life/Karlis/`.

### Klāvs

**Labirints: 0,9**

Atņemts:

- L5 Sava karte (−0,1): Karte ir, bet ejas apzīmētas ar `.`, nevis atstarpi; noteikumi prasa savā kartē kopīgo formātu. Ances un Valtera programma to neatver.

Piezīme: `Klavs_maze_kopija.py` ir lieks fails (tas pats kods, atšķiras viena docstring rinda).

Jautājumi:

1. Kā darbojas divvirzienu BFS? Kāpēc tas parasti apskata mazāk šūnu nekā BFS?
2. Kā tu izvēlies satikšanās punktu, ja vienā slānī satiekas vairākas šūnas? Vai atrastais ceļš tad noteikti ir
   īsākais?
3. Kādu algoritmu izmanto `generate_maze`? Kāpēc pēc tā 3 % sienu nejauši nojauc?
4. Kāpēc DFS kartē ar cilpām atrod garāku ceļu?
5. Kāpēc savā kartē lietoji `.`, ja kopīgajā formātā eja ir atstarpe?

**Blackjack: 1,0**

Jautājumi:

1. Uzraksti Kellija formulu. Ko nozīmē `KELLY_FRACTION = 0.25`?
2. Aprēķini savu likmi pie patiesā skaita +4 un 1000 žetoniem.
3. Ko pārbauda `audit_public_shoe`? Kāpēc dispersijā ir reizinātājs (N − n)/(N − 1)?
4. Kāpēc „aizdomīgā” kurpē bots nedala un nedubulto? Vai turnīrā tas kādreiz notiek?
5. Kāpēc nedubulto 11 pret dūzi?

**Tic-Tac-Toe: 1,0**

Piezīme: README liek palaist `klava_bots.py` (GUI un `--test`), bet tāda faila mapē nav.

Jautājumi:

1. Kā darbojas alfa-beta nogriešana? Kāpēc kandidātu kārtība ietekmē, cik daudz nogriež?
2. Tavs novērtējums skaita visus 5 rūtiņu logus. Kāpēc logs ar pretinieka figūru dod 0?
3. Kāpēc aizsardzības vērtībai ir reizinātājs 1,1 (`defense * 11 // 10`)?
4. Meklēšana ir tikai 3 pusgājienus dziļa. Kā pretinieks var tevi pieķert ar dubultu draudu, ko tu neredzi?
5. Kāpēc `swap2_respond` nekad neizvēlas `PLACE_TWO`?

**IMDB: 1,0**

Jautājumi:

1. Kā TF-IDF pārvērš atsauksmi skaitļos? Ko dara `sublinear_tf`?
2. Kāpēc `max_features=20000` bija labāk nekā neierobežota vārdnīca ar to pašu `C`?
3. Ko nozīmē `C=30`, un kāpēc to izvēlējies validācijā, nevis testā?
4. Kāpēc stop-vārdu saraksts pasliktina rezultātu?
5. Kā `predict.py` atrod „ietekmīgākos vārdus” konkrētai atsauksmei?

**Ceļa zīmes: 0,9**

Atņemts:

- S3 Eksperimenti, acc, macro F1, kļūdas (−0,1): 5 eksperimenti, tests 98,66 %, macro F1 0,982, bet 3 kļūdas nav izskaidrotas: tabulā „kļūdas iemesls jāvērtē attēlā”, tikai izmērs un gaišums.

Treniņu nepalaidu (CPU, stundas): vērtēts pēc koda, `report.html` un `results.json`.

Jautājumi:

1. Ko dara konvolūcijas slānis? Ko rāda 6. attēls?
2. Kāpēc E1 bāzes modelim validācijā tikai 73,8 %?
3. Kāpēc augmentācijā nelieto spoguļošanu?
4. Paskaidro, kāpēc modelis 100 km/h sajauca ar 120 km/h ar 100 % pārliecību.
5. Kāpēc „Bīstami pagriezieni” jaucas ar „Krustojums ar mazāk svarīgu ceļu”?

**Čūska: 0,7**

Atņemts:

- C1 Mācās ar Q tabulu, bez stratēģijas (−0,1): Q tabula izvēlas tikai no `safe_actions`: ar roku rakstīts filtrs izmet gājienus, pēc kuriem nāve 1–2 soļos.
- C4 Uzlabojumi, nejaušais, pārnese (−0,1): Nav ≥ 3 uzlabojumu tabulas ar rezultātiem, nav salīdzinājuma ar nejaušo; sava karte `karte_klavs` ir kopīgajā `maps/` un izmantota treniņā, tātad pārneses nav.
- C5 `report.html` ar 5 atskaitēm (−0,1): Nav „pirms un pēc” (10/100/1000 spēles); atskaites bez numuriem.

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): v2 26,3, v1 14,8. Kļūdu un laika pārsniegumu nav.

Piezīme: iesniegtas divas versijas, un turnīrā piedalās abas. Jāatstāj viena.

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. `safe_actions` izmet nāvējošus gājienus pirms Q tabulas. Vai tā vēl ir čūska, kas pati iemācās nesadurties?
3. Kāpēc validācijai lieto citas sēklas nekā treniņam un turnīram?
4. Kāpēc Q tabula nederētu, ja stāvoklis būtu viss laukums?
5. Kuru versiju (v1 vai v2) atstāsi, un ar ko tās atšķiras?

### Undīne

**Labirints: 1,0**

Bez parametriem atveras spēle ar kāmīti (ģenerēti līmeņi, atslēga sānu atzarā, vārti, enerģija).

Jautājumi:

1. Kāda heiristika ir tavā A*, un kāpēc A* šajos labirintos apskata gandrīz tikpat daudz šūnu kā BFS?
   Kartē `maze_201x301`: BFS 27 870, A* 26 781.
2. Kāpēc laikam ņem mediānu, nevis vienu mērījumu vai vidējo?
3. Kā spēlē atslēga tiek novietota sānu atzarā? Kā tu atrodi šūnu, kas nav uz galvenā ceļa?
4. Kāds algoritms ģenerē līmeņus (`generate_level`), un kāpēc labirints vienmēr ir sasniedzams?
5. Kāpēc DFS kartē `mana_maze.txt` apskata tikpat šūnu kā BFS?

**Blackjack: 1,0**

Jautājumi:

1. Kā `_dealer_outcomes` aprēķina dīlera beigu punktu varbūtības? Kāpēc rekursija ar `lru_cache`?
2. `_stand_value` atgriež uzvaras varbūtību, kur neizšķirts skaitās 0,5. Kā no tā iegūst EV?
3. Rekursijā kāršu sastāvs pēc katras izvilktās kārts nemainās. Kāds tas ir tuvinājums, un kad kļūda ir liela?
4. Kāpēc dīlera rekursija apstājas pēc 4 kārtīm, bet spēlētāja pēc 3? Ko tas maina?
5. Kāpēc dalīšanu izvēlas pēc tabulas, nevis pēc EV aprēķina?
6. Kā tavs bots ņem vērā, ka turnīrā dīleris pirms gājieniem nepārbauda Blackjack?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā `_line_score` novērtē rūtiņu? Kāpēc pretinieka līnijām svars 1,35, nevis 1?
2. Kāpēc vērtība aug kā `10 ** (garums − 1)`?
3. Bots skatās tikai vienu gājienu uz priekšu. Kāds pretinieka gājiens to pieķer?
4. Kad `swap2_respond` izvēlas `PLACE_TWO`? Vai pēc 2 `X` un 1 `O` tas vispār var notikt?
5. Kā tavs GUI atdala spēles loģiku no bota lēmumiem?

**IMDB: 0,9**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): `interactive` un GUI ar varbūtību strādā, bet 3 pārliecinātākās kļūdas tikai parādītas (`top_errors.html`), nav izskaidrotas.

Jautājumi:

1. Kā `TfidfVectorizer` pārvērš atsauksmi skaitļos?
2. Izvēlies vienu no 3 kļūdām un paskaidro, kāpēc modelis kļūdījās.
3. Kāpēc stop-vārdu izmešana nedeva uzlabojumu?
4. Kā tava lietotne apvieno modeļa varbūtību ar konteksta signāliem? Vai tas vēl ir mašīnmācīšanās rezultāts?
5. Kāpēc Naive Bayes bija vājāks?

**Ceļa zīmes: 0,9**

Atņemts:

- S3 Eksperimenti, acc, macro F1, kļūdas (−0,1): 3 eksperimenti, tests 96,02 %, macro F1 0,944; 3 kļūdas tikai attēlā un tabulā ar vienu vispārīgu teikumu.

Treniņu nepalaidu (CPU, stundas): vērtēts pēc koda un `report.html`.

Jautājumi:

1. Ko dara konvolūcijas slānis? Ko rāda *feature maps*?
2. Kāpēc BatchNorm deva lielāko uzlabojumu?
3. Paskaidro vienu no 3 pārliecinātākajām kļūdām (60 km/h → 80 km/h).
4. Kāpēc macro F1 ir zemāks par accuracy?
5. Kas ir `zimes.py` un `app.py`, un ar ko tie atšķiras no `live.py`?

**Čūska: 0,8**

Atņemts:

- C4 Uzlabojumi, nejaušais, pārnese (−0,1): Nav nejaušā aģenta mērījuma, 3 uzlabojumu salīdzinājuma, savas kartes un pārneses.
- C5 `report.html` ar 5 atskaitēm (−0,1): Atskaitē 3 sadaļas (apmācības gaitas vēsture nav saglabāta, novērtējums pa kartēm, metode), nevis 5 atskaites.

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): 6,1 vidēji, 9. vieta no 10 (kopā ar testa aģentiem). 1 laika pārsniegums.

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Kāpēc tavai Q tabulai ir 218 tūkstoši stāvokļu? Kā tas ietekmē mācīšanos?
3. Kāpēc aģents labi spēlē tikai `karte_3`?
4. Cik ābolu apēd nejaušais aģents, un kā tu to izmērītu?
5. Ko dara `LOOP_PENALTY`?

**Piezīmes**

Game of Life: liekie faili `Thumbs.db` un divi `.webp` attēli; programma tos tieši nepiemin.

### Valters

**Labirints: 0,7**

Atņemts:

- L3 Soļi un laiks (−0,1): Salīdzina soļus un apmeklētās šūnas, bet laiku nemēra.
- L4 Pats atrod kartes (−0,1): Karte jāatver ar „Browse” vai jānorāda komandrindā.
- L5 Sava karte (−0,1): Kartes faila nav; ir tikai kodā iebūvēts labirints.

Piezīme: `numpy` un `matplotlib` nav pievienoti `maze/requirements.txt`.

Jautājumi:

1. Pastāsti par strupceļu aizpildīšanu (dead-end filling). Kad tā atrod tieši vienu ceļu, un kad paliek vairāki?
2. Kad sienas sekošana (kreisās rokas likums) nestrādā?
3. Kāds ir Trémaux noteikums? Kāpēc tava versija dažās kartēs ceļu neatrod?
4. Kāda ir atšķirība starp plūdu aizpildīšanu un BFS?
5. Kā tu salīdzinātu algoritmus pēc laika, nevis tikai pēc soļiem?

**Blackjack: 0,9**

Atņemts:

- B5 Kārtīga mape (−0,1): Lieks `final bot.py` (cits funkciju formāts). README apraksta failu `blackjack_bot.py`, kura nav, un 6 kavas.

Jautājumi:

1. Kā `StrategyTrainer` izvēlas profilu? Kāpēc ir atsevišķas apmācības un validācijas sēklas?
2. Kāpēc profilu pieņem tikai tad, ja 95 % intervāla apakšējā robeža ir virs 0? Vai 1,96 ir pareizs reizinātājs,
   ja ir tikai 4 validācijas sēklas?
3. Apmācības simulācija lieto 6 kavu kurpi, turnīrs 4. Kā tas ietekmē rezultātu?
4. Kāpēc likme ir ne vairāk kā 3 vienības (30)? Ko tas dod salīdzinājumā ar agresīvākiem botiem?
5. Izskaidro 16 pret 10 novirzi. Kāpēc tā atkarīga no patiesā skaita?

### Zane

**Labirints: 1,0**

Piezīme: animācijai vajag `seaborn`, kas ir `Zane/requirements.txt`, bet ne kopīgajā `maze/requirements.txt`.

Jautājumi:

1. Kā darbojas BFS, un kāpēc tas atrod īsāko ceļu?
2. Kā no BFS rezultāta atjauno pašu ceļu?
3. No kā ir atkarīgs risināšanas laiks? Kāpēc `maze_201x301` ir daudz lēnāks par `maze_25x41`?
4. Kāpēc izvēlējies tikai vienu algoritmu? Kurš otrs būtu interesants salīdzinājumam?
5. Kā `discover_maze_files` atrod kartes arī apakšmapēs, un kā tas atšķir karti no cita `.txt` faila?

**Blackjack: 1,0**

Jautājumi:

1. Kā darbojas Montekarlo novērtējums `_action_values`? Cik simulāciju, un kāda ir EV standartkļūda?
2. Kāpēc simulācijā izlaiž gadījumus, kad dīlerim ir Blackjack? Vai tas atbilst šim turnīram?
3. Kāpēc gadījumu skaitļu sēkla ir atkarīga no kurpes sastāva un rokas?
4. Kodā ir Q-mācīšanās, bet turnīrā `use_learning=False`. Kāpēc? Kā darbotos `_update_q`?
5. Tava likme ir `bankroll · pārsvars / 1,3` ar robežu bankroll/10. Tā ir Kellija formula. Kāpēc pie patiesā
   skaita +5 likme ir tikai 17?

**Tic-Tac-Toe: 0,9**

Atņemts:

- T4 Laiks (−0,1): Lielākais 0,82 s; 145 no 260 izsaukumiem virs 0,5 s (budžets 0,80 s). Limits 1 s, bet rezerve maza.

Jautājumi:

1. Kas ir negamax, un kā tas atšķiras no minimaksa? Kāpēc rezultātam maina zīmi (`-_negamax(...)`)?
2. Kam vajadzīga transpozīciju tabula, un kā strādā Zobrist jaucējkods?
3. Ko nozīmē karodziņi `TT_EXACT`, `TT_ALPHA`, `TT_BETA`?
4. Kā `_seg_level` atšķir `FOUR` no `OPEN4` un `OPEN3`?
5. Kas ir kvīsence (`_quiescence`), un kāpēc tā turpina tikai ar piespiedu blokiem?
6. Kāpēc bots dažreiz domā 0,82 s? Kā samazinātu laiku, nezaudējot spēku?

**IMDB: 0,8**

Atņemts:

- I3 Interaktīvi, 3 kļūdas izskaidrotas (−0,1): `--interactive` ir, bet `top_errors.html` tikai parāda 3 kļūdas, neskaidro iemeslu.
- I5 Palaižams, bez datiem, atskaite (−0,1): Nepalaižas no repozitorija: `ModuleNotFoundError: load_data` (mape `imdb` netiek pievienota `sys.path`, kā prasa noteikumi). Ar `PYTHONPATH=imdb` strādā līdz galam.

Piezīme: `sentiment_model.py` izmanto `clean_text` no kopīgā `imdb/load_data.py`. Zane to pārrakstīja savā PR
(slenga vārdu saraksti un marķieri `__negative_...__`), un tagad tas ir kopīgajā failā, nevis Zanes mapē.

Jautājumi:

1. Kā TF-IDF pārvērš atsauksmi skaitļos?
2. Ko dara tavi slenga marķieri `__negative_bad__`? Kāpēc tas var palīdzēt, ja modelis jau redz vārdu „bad”?
3. Tu izvēlies labāko modeli pēc testa kopas F1. Kāpēc tā nedrīkst darīt? Kā to izlabot?
4. Kāpēc saraksts `stop_words=["not","no","never"]` pasliktina rezultātu?
5. Paskaidro vienu no 3 pārliecinātākajām kļūdām `top_errors.html`.
6. Kāpēc tava `clean_text` ir kopīgajā `load_data.py`, nevis tavā mapē?

**Ceļa zīmes: 1,0**

Treniņu nepalaidu (CPU, stundas): vērtēts pēc koda, `report.html` un `results.json`.

Jautājumi:

1. Ko dara konvolūcijas slānis? Ko redzi savās *feature maps* (7. att.)?
2. Kurā epohā sākās pārmācīšanās, un kā to mazināji?
3. Kāpēc treniņu un validāciju nedrīkst dalīt nejauši pa attēliem?
4. Kāpēc augmentācija un klašu svari tika atmesti?
5. Kāpēc ar accuracy vien nepietiek?

**Čūska: 1,0**

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): 9,6 vidēji (6. vieta no 8). Kļūdu un laika pārsniegumu nav.

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Kas notiek, ja ε visu laiku ir 0? Ja 1?
3. Tavā tabulā labākais aģents kopumā ir vājāks par bāzes aģentu. Kāpēc tā var būt, un kāpēc to sauc par labāko?
4. Kāpēc bāzes aģents kartēs ar sienām spēlē sliktāk?
5. Kāpēc atalgojums par tuvošanos ābolam var arī kaitēt?

### Žans

**Labirints: 1,0**

Jautājumi:

1. Kāda ir atšķirība starp A* un Greedy? Kāpēc Greedy dažreiz atrod garāku ceļu?
2. Kāpēc A* šajās kartēs gandrīz neietaupa apmeklētās šūnas salīdzinājumā ar BFS, bet ir lēnāks laikā?
3. Karte glabāta kā viendimensijas masīvs ar `stride`. Kā no indeksa iegūst rindu un kolonnu, un kāpēc tas ir ātrāk?
4. Kāpēc laiku mēra vairākas reizes un ņem labāko rezultātu?
5. Kāpēc kaudzē „jaunākais elements uzvar” neizšķirta gadījumā? Kā tas ietekmē Greedy?

**Blackjack: 1,0**

Jautājumi:

1. Kā tu aprēķini dīlera beigu punktu sadalījumu no kurpes sastāva?
2. README apraksta tuvinājumu: pirmā kārts precīzi, tālāk „ar atlikšanu”. Kāpēc tā, un kā tu pārbaudīji kļūdu?
3. Kā novērtē nākamās partijas pārsvaru pirms likmes? Kāpēc likme nav lielāka par bankroll/4?
4. Stāvākas likmju kāpnes dod lielāku vidējo rezultātu, bet mediāna krīt zem 1000. Izskaidro atšķirību starp vidējo
   un mediānu.
5. Pāru mērījumā gājienu ieguvums bija 0,19 ± 0,22 procentpunkti. Ko nozīmē „nav droši izmērīts”?
6. Kāpēc 11 pret 10 pilnā kurpē nedubulto, lai gan pamatstratēģija to dara?

**Tic-Tac-Toe: 1,0**

Jautājumi:

1. Kā līnija tiek glabāta vienā veselā skaitlī, un kā no tā nolasa 9 rūtiņu logu?
2. Kas ir VCF? Kāpēc tas ir lēts salīdzinājumā ar pilnu meklēšanu?
3. Kāpēc atbilde uz četrinieku nesamazina meklēšanas dziļumu?
4. Kāpēc novērtējumā gājiena veicējs skaitās 2×? Kā tas ietekmē vērtības svārstības starp pāra un nepāra dziļumu?
5. Kāpēc `PLACE_TWO` nekad nav labāka izvēle par paša krāsas izvēli? Vai tas tiešām tā ir?
6. Kāpēc ar `O` bots spēlē vājāk nekā ar `X`?

**IMDB: 1,0**

Jautājumi:

1. Kā TF-IDF aprēķina vārda svaru atsauksmē? Ko dara `sublinear_tf`?
2. Kāpēc bigrammas ar `C=1` deva tikai +0,14 pp, bet ar `C=30` daudz vairāk? Ko nozīmē `C` loģistiskajā regresijā?
3. Kāpēc testa kopu nedrīkst izmantot parametru izvēlei?
4. Kā loģistiskā regresija no svariem iegūst varbūtību `predict_proba`?
5. Kāpēc 363 kļūdās modelis ir > 90 % pārliecināts? Ko tas saka par kalibrāciju?

**Ceļa zīmes: 1,0**

Treniņu nepalaidu (CPU, stundas): vērtēts pēc koda, `report.html` un `results.json`.

Jautājumi:

1. Ko dara konvolūcijas slānis un `MaxPool`? Kāpēc 3×3 filtri?
2. Ko dara BatchNorm, un kāpēc tas E2 deva +6 pp?
3. Kāpēc augmentācija 12 epohās nepalīdzēja? Kas notiktu ar garāku treniņu?
4. Kāpēc treniņu un validāciju dala pa sērijām?
5. Kāpēc macro F1 ir zemāks par accuracy?

**Čūska: 1,0**

Kopīgais `snake/tournament.py` (20 spēles × 4 kartes): 38,7 vidēji, 2. vieta aiz Kārļa (Kārlim aizliegts Hamiltona cikls), tātad faktiski labākais. Kļūdu un laika pārsniegumu nav.

Jautājumi:

1. Ko nozīmē katrs loceklis Q atjaunošanas formulā?
2. Kā tava „šaurā” pazīme tiek aprēķināta? Kāpēc tā nav ceļa meklēšana?
3. Kāpēc vajag rezerves tabulu? Kad galvenajā tabulā stāvokļa nav?
4. Kāpēc Q tabula nederētu, ja stāvoklis būtu viss laukums?
5. Ar ko tava čūska atšķiras no BFS?

**Piezīmes**

Visi darbi iesniegti ar Pull Request #35–#41 un apvienoti ar `main` 2026-12-04. Agrāk iesniegtā spēle
Pocket Party (PR #6) no repozitorija ir izņemta.

### Kritēriji

#### Labirints (`maze/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| L1 | Nolasa kopīgo formātu (`#`, atstarpe, `A`, `B`) un atrisina kursa kartes | 0,1 |
| L2 | Vizuāli parāda karti un risinājumu (ceļu vai kustību) | 0,1 |
| L3 | Salīdzina soļu skaitu **un** laiku dažādiem algoritmiem vai kartēm | 0,1 |
| L4 | Pats atrod kursa biedru `.txt` kartes mapē `maze/` | 0,1 |
| L5 | Sava karte mapē `maze/`, kopīgajā formātā | 0,1 |

#### Tic-Tac-Toe (`tic-tac-toe/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| T1 | `tic-tac-toe/<vārds>/bot.py` ar `BOT_NAME` un visām 4 funkcijām; importējot nekas nepalaižas, nav `input()` | 0,1 |
| T2 | `get_move` vienmēr atgriež brīvu rūtiņu laukumā un nemaina `board` | 0,1 |
| T3 | `swap2_propose`, `swap2_respond`, `swap2_final_choice` atgriež noteikumos prasīto formātu | 0,1 |
| T4 | Ievēro laika limitu 1 s (lielākais izmērītais laiks zem 0,5 s) | 0,1 |
| T5 | Spēlējams: turnīrā un pret cilvēku nospēlē pilnas partijas bez tehniskiem zaudējumiem | 0,1 |

#### Blackjack (`blackjack/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| B1 | `blackjack/<vārds>/bot.py` ar `BOT_NAME`, `place_bet`, `decide_action`; tikai standarta bibliotēka; importējot nekas netiek rēķināts | 0,1 |
| B2 | `place_bet` vienmēr atgriež `int` robežās 10–`min(200, bankroll)` | 0,1 |
| B3 | `decide_action` atgriež tikai atļautas darbības un nemet kļūdas | 0,1 |
| B4 | Ievēro laika limitu 0,5 s (lielākais izmērītais laiks zem 0,25 s) | 0,1 |
| B5 | Kārtīga mape: nav lieku failu, apraksts atbilst kodam | 0,1 |

#### IMDB (`imdb/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| I1 | Teksta attīrīšana un bāzes modelis; *accuracy* un *F1* testa kopā | 0,1 |
| I2 | Vismaz 3 eksperimenti (n-grammas, vārdnīca, stop-vārdi, cits klasifikators), rezultāti pierakstīti | 0,1 |
| I3 | Interaktīva pārbaude ar `predict_proba` un 3 pārliecinātākās kļūdas izskaidrotas | 0,1 |
| I4 | Obligātie grafiki: 15 + 15 svarīgākie vārdi, kļūdu matrica, eksperimentu salīdzinājums | 0,1 |
| I5 | Palaižams; datu kopa nav repozitorijā; atskaite iesniegta | 0,1 |

#### Ceļa zīmes (`signs/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| S1 | `live.py` bez slēdžiem atver logu: līknes, epoha, ≥ 9 zīmes ar rāmīšiem; darbs beidzas 1–2 minūtēs | 0,1 |
| S2 | Savs CNN no nulles; `split_train_val`, `seed=42`; testa kopa tikai gala vērtējumam | 0,1 |
| S3 | ≥ 3 eksperimenti tabulā; testa *accuracy* un *macro F1*; 3 kļūdas izskaidrotas | 0,1 |
| S4 | `report/report.html` ģenerē programma: līknes, minēšanas režģis, 43 × 43 matrica, *feature maps*; numuri, satura rādītājs, relatīvi ceļi | 0,1 |
| S5 | Testa precizitāte ≥ 95 %; iesniegšanas struktūra (README ar saiti, `train.py`, `evaluate.py`, nav svaru un datu) | 0,1 |

#### Čūska (`snake/RULES.md`)

| # | Kritērijs | Punkti |
|---|---|:---:|
| C1 | Aģents mācās ar Q tabulu; nav BFS vai ar roku rakstītas stratēģijas; kopīgā `snake_env.py` nav mainīta | 0,1 |
| C2 | `agent.py`: `AGENT_NAME`, `act(view)`, zem 0,05 s; importējot netrenē; `q_table.json` blakus | 0,1 |
| C3 | `live.py`: laukums, mācīšanās līkne, spēles numurs, ε, labākais rezultāts, ātruma maiņa, kartes izvēle | 0,1 |
| C4 | ≥ 3 uzlabojumi, salīdzinājums ar nejaušo aģentu, sava karte un pārnese uz to | 0,1 |
| C5 | `report/report.html` ar 5 atskaitēm (līkne, pirms/pēc, salīdzinājums, nāves iemesli, siltumkarte) | 0,1 |

<!-- vertejumi:beigas -->
