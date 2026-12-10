# Labirints

Uzdevums un kartes formāts: [RULES.md](RULES.md).

Kopīgās bibliotēkas (`pygame-ce`, `arcade`) ir failā `requirements.txt`.

| Mape | Programma | Papildu bibliotēkas |
|---|---|---|
| [Ance](Ance/) | `Ance_maze.py`, spēle `Ance_maze_game.py` | `pygame-ce` |
| [Arturs](Arturs/) | `Labirints.py` (evakuācijas spēle) | nav |
| [Karlis](Karlis/) | `Karlis_maze.py` | nav |
| [Klavs](Klavs/) | `Klavs_maze.py` | nav |
| [Undine](Undine/) | `Undine_maze.py` | `arcade` |
| [Valters](Valters/) | `Valters_maze.py` | `numpy`, `matplotlib` |
| [Zane](Zane/) | `Zane_maze.py`, skat. [README](Zane/README.md) | `matplotlib`, `seaborn` |

Kursa kartes (`maze_15x25.txt`, `maze_25x41.txt`, `maze_201x301.txt`) un studentu kartes ir mapē `maze/`, lai programmas tās atrastu.

## Undīnes labirintu laboratorija

Arcade ir pārbaudīts ar Python 3.13.

Spēlē turiet bultiņu, lai kāmītis skrietu pa eju; atlaižot taustiņu, viņš pabeidz iesākto soli un apstājas. Atslēga atrodas labirinta sānu atzarā, tāpēc tā jāatrod, novirzoties no ceļa. Ar atslēgu atveriet vārtus un sasniedziet gurķi. Pēc gurķa atrašanas zvaigznes paliek uz ekrāna; nospiediet `Space`, lai tās notīrītu un sāktu nākamo līmeni. `P` vai `Esc` ieslēdz pauzi.

Katram līmenim ir numurs un sava pasaule: Candy Land, Volcano Land, Underwater World, Enchanted Forest, Moon Base un Desert Ruins. Labirinti un vajadzīgo soļu skaits pakāpeniski pieaug. Skrienot samazinās enerģija; ja tā beidzas, spēle ir zaudēta. Enerģija tiek atjaunota katrā jaunā līmenī. `P` vai `Esc` ieslēdz/izslēdz pauzi, bet `R` sāk līmeni no jauna.

Programmai ir arī karšu un algoritmu vizualizētājs, termināļa versija un karšu saraksts.

### Karšu formāts

Programma automātiski pārbauda mapes `maze` `.txt` failus pēc satura, nevis faila nosaukuma. Karte ir taisnstūrveida: visām rindām jābūt vienāda platuma. Sienas var apzīmēt ar `#`, `X` vai `1`; brīvos lauciņus ar atstarpi, `.` vai `0`. Sākumam izmantojiet vienu `A` vai `S`, bet mērķim vienu `B`, `E` vai `G`.

## Ances labirintu risinātājs

Programma automātiski atrod un nolasa visas derīgās `.txt` kartes, kas atrodas
`maze` mapē.

Kartei jābūt taisnstūrveida teksta režģim: `#` apzīmē sienu, atstarpe — eju,
`A` — sākumu un `B` — galamērķi. Katrā kartē jābūt tieši vienam `A` un vienam
`B`.

### Vadība

- Bultiņas pa kreisi/pa labi — pārslēgt karti.
- `Enter` — atrisināt karti vēlreiz.
- `Space` — apturēt vai turpināt risinājuma animāciju.
- `R` — atkārtot animāciju.
- `Esc` — aizvērt programmu.

Programma vienlaikus palaiž BFS un DFS. BFS atrod īsāko ceļu; logā tiek
salīdzināti atrasto soļu skaits, izpildes laiks un apskatīto šūnu skaits.
Mērījumi var nedaudz mainīties katrā palaišanas reizē.

### Dārzeņu labirinta spēle (Ance)

Spēlē divi spēlētāji sacenšas vienā un tajā pašā, saimnieka ģenerētajā 20
līmeņu kartē. Katrā nākamajā līmenī labirints kļūst lielāks. Pirmajā līmenī
izeja atveras pēc 60 sekundēm, lai to nevarētu pabeigt ātrāk. Savāktā ⭐ balva
noņem 5 sekundes no spēlētāja kopējā laika. Rezultāti un vietu tabula tiek
saglabāti `maze/Ance/maze_scores.json`.

Spēlētāji ievada vārdus, izvēlas dārzeņu emoji avatārus un spēles izvēlnē
izvēlas solo spēli vai LAN sacīksti. Izvēles un avatārus var noklikšķināt,
vai izmantot ekrānā redzamos īsinājumtaustiņus. LAN režīmā saimnieks izvēlas
`2`, bet otrs spēlētājs — `3` un ievada saimnieka lokālo IP adresi.
Pārvietojies, turot WASD vai bultiņu taustiņu; pirmais līdz izejai iegūst
līmeņa uzvaras punktus. Solo spēlē pēc finiša uznirstošajā logā vari izvēlēties
nākamo līmeni vai atgriezties izvēlnē. Izeju var sasniegt, nesavācot visas
zvaigznes.

## Klāva labirinta risinātājs

Grafisks BFS/DFS vizualizētājs ar termināļa režīmu. `Klavs_maze_kopija.py` (agrāk `JusJaunards_maze.py`) ir tā pati programma ar citu aprakstu.

## Kur to izmanto praksē

Ceļa meklēšana grafā: BFS, DFS, A*.

| Joma | Kā tas izpaužas |
|---|---|
| Navigācija | krustojumi ir virsotnes, ceļi — šķautnes ar garumu vai laiku |
| Robotputekļsūcēji un noliktavu roboti | telpas karte ir režģis ar šķēršļiem |
| Datortīklu maršrutēšana | pakete meklē lētāko ceļu starp maršrutētājiem |
| Spēļu varoņi | pretinieks atrod ceļu līdz spēlētājam |
| Elektronikas plates | celiņu izvietošana bez krustošanās |
| Evakuācijas plānošana | īsākais ceļš no katras telpas līdz izejai |
