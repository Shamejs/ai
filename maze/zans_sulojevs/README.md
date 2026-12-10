# Labirinta risinātājs (Žans Sulojevs)

Programma nolasa labirintu no teksta faila, atrod ceļu no `A` līdz `B` un parāda meklēšanu logā.
Tā salīdzina četrus algoritmus: BFS, DFS, A* un Greedy.

Uzdevuma noteikumi: [../RULES.md](../RULES.md).

## Faili

| Fails | Saturs |
|---|---|
| `Zans_maze.py` | Programma: karšu ielāde, algoritmi, mērījumi un logs. |
| `test_Zans_maze.py` | Testi kartes ielādei un algoritmiem (`unittest`). |
| `../maze_Zans_41x61.txt` | Mana karte, 41 rinda un 61 kolonna. |

## Palaišana

Vajag Python 3.10 vai jaunāku. Papildu bibliotēkas nav vajadzīgas.
Logs izmanto Tkinter, kas ir Python standarta bibliotēkā.
Programma ir pārbaudīta ar Python 3.14 sistēmā Windows 11.

```
cd maze/zans_sulojevs
python Zans_maze.py
```

Teksta režīms izdrukā salīdzinājuma tabulu visām kartēm un beidz darbu:

```
python Zans_maze.py --text
```

Ja tabulu saglabā failā, lieto UTF-8, lai latviešu burti paliek pareizi:

```
python -X utf8 Zans_maze.py --text > rezultati.txt
```

Testi:

```
python -m unittest -v test_Zans_maze
```

## Logs

- Kreisajā pusē ir karšu saraksts. Zem tā ir izlaistie faili un iemesls.
- Vidū ir labirints. Zem tā ir krāsu apzīmējumi.
- Labajā pusē ir skaitļi, algoritma izvēle, animācijas ātrums un salīdzinājuma tabula.
- Augšā ir pogas «Gaišā tēma», «Visas kartes» un «Risināt».

Krāsas: zaļš ir sākums, sarkans ir mērķis, blāvi violets ir apmeklēta šūna, spilgti violets ir atrastais ceļš.

## Vadība

| Darbība | Pele | Taustiņš |
|---|---|---|
| Izvēlēties karti | klikšķis sarakstā | bultiņa uz augšu vai uz leju |
| Izvēlēties algoritmu | pogas BFS, DFS, A*, Greedy | `1`, `2`, `3`, `4` |
| Sākt meklēšanas animāciju | «Risināt» | `Enter` |
| Mainīt ātrumu (1 līdz 10) | slīdnis | bultiņa pa kreisi vai pa labi |
| Parādīt gala rezultātu uzreiz | «Izlaist līdz beigām» | `End` |
| Notīrīt labirintu | «Notīrīt» | `Esc` |
| Atvērt visu karšu tabulu | «Visas kartes» | `V` |
| Mainīt tēmu (tumša vai gaiša) | «Gaišā tēma» / «Tumšā tēma» | `T` |

Ja rezultāts jau ir redzams un tu izvēlies citu algoritmu, programma uzreiz parāda šī algoritma rezultātu.
Tā var ātri salīdzināt ceļus.

## Algoritmi

Visi algoritmi iet četros virzienos: uz augšu, pa labi, uz leju, pa kreisi.

| Algoritms | Kā strādā | Vai ceļš ir īsākais |
|---|---|---|
| BFS | Meklē pa slāņiem. Vispirms visas šūnas 1 soļa attālumā, tad 2 soļu attālumā. | Jā |
| DFS | Iet pa vienu eju līdz strupceļam, tad atgriežas. | Nē |
| A* | Izvēlas šūnu ar mazāko summu: noietie soļi plus Manhetenas attālums līdz mērķim. | Jā |
| Greedy | Izvēlas šūnu, kas ir vistuvāk mērķim pēc Manhetenas attāluma. Noietos soļus neskaita. | Nē |

Programma katram algoritmam rāda trīs skaitļus:

- **Ceļš** ir soļu skaits no `A` līdz `B`.
- **Apmeklēts** ir šūnu skaits, ko algoritms paņēma no rindas, steka vai kaudzes, līdz atrada mērķi.
- **Laiks** ir meklēšanas laiks milisekundēs. Zīmēšana laikā neietilpst.

Laiku mēra ar `time.perf_counter`.
Programma atkārto meklēšanu līdz 7 reizēm vai līdz mērījumi kopā aizņem 0,1 sekundi.
Tā parāda labāko laiku. Mazai kartei ir 7 mērījumi, lielai kartei ir mazāk.

## Kartes

Programma pati atrod visus `.txt` failus mapē `maze/`.
Mapes ceļu tā aprēķina no sava faila atrašanās vietas, tāpēc to var palaist no jebkuras mapes.
To, vai fails ir karte, nosaka faila saturs, nevis nosaukums.

| Nozīme | Simboli |
|---|---|
| Siena | `#`, `X`, `1` |
| Eja | atstarpe, `.`, `0` |
| Sākums (tieši viens) | `A`, `S` |
| Mērķis (tieši viens) | `B`, `E`, `G` |

- Mazie burti arī der.
- Ja rinda ir īsāka par garāko rindu, programma to papildina ar sienām.
- Ja failā ir cits simbols vai nav tieši viena sākuma un viena mērķa, programma failu izlaiž un parāda iemeslu.
- Fails `requirements.txt` nav karte, tāpēc tas ir izlaisto failu sarakstā.

Mana karte `maze_Zans_41x61.txt` lieto tikai kopīgo formātu (`#`, atstarpe, `A`, `B`).
To izveidoja ģenerators ar fiksētu sēklu. Pēc tam 38 sienas tika noņemtas, lai kartē būtu cilpas.
`A` ir augšējā kreisajā stūrī, `B` ir apakšējā labajā stūrī.

## Ko rāda salīdzinājums

Ceļa garums un apmeklēto šūnu skaits katrā palaišanas reizē ir vienāds.
Laiks ir atkarīgs no datora un mainās.

| Karte | Izmērs | BFS ceļš | DFS ceļš | A* ceļš | Greedy ceļš | BFS apm. | DFS apm. | A* apm. | Greedy apm. |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ances labirints.txt | 21×31 | 202 | 202 | 202 | 202 | 287 | 227 | 279 | 277 |
| mana_maze.txt | 9×15 | 42 | 42 | 42 | 42 | 43 | 43 | 43 | 43 |
| maze_15x25.txt | 15×25 | 42 | 42 | 42 | 42 | 106 | 43 | 74 | 96 |
| maze_201x301.txt | 201×301 | 5848 | 5848 | 5848 | 5848 | 27870 | 14791 | 26745 | 14640 |
| maze_25x41.txt | 25×41 | 76 | 76 | 76 | 228 | 286 | 77 | 222 | 357 |
| maze_Klavs_101x151.txt | 101×151 | 560 | 1062 | 560 | 680 | 7133 | 1476 | 5472 | 1251 |
| maze_Zans_41x61.txt | 41×61 | 244 | 292 | 244 | 364 | 1204 | 329 | 1182 | 620 |
| zanes_labirints.txt | 7×13 | 16 | 16 | 16 | 16 | 33 | 17 | 22 | 25 |
| **Kopā** | | 7030 | 7580 | 7030 | 7422 | 36962 | 17003 | 34039 | 17309 |

Secinājumi:

1. BFS un A* atrod īsāko ceļu visās 8 kartēs. To ceļa garums vienmēr ir vienāds.
2. Piecās kartēs visi četri algoritmi atrod vienāda garuma ceļu. Atšķiras tikai apmeklēto šūnu skaits un laiks.
3. Kartēs ar cilpām DFS un Greedy ceļš var būt garāks. Kartē `maze_Klavs_101x151.txt` DFS ceļš ir 1062 soļi, bet īsākais ceļš ir 560 soļi. Manā kartē DFS ceļš ir 292 soļi, Greedy ceļš ir 364 soļi, bet īsākais ceļš ir 244 soļi.
4. DFS un Greedy kopā apmeklē apmēram divas reizes mazāk šūnu nekā BFS. Tie atrod ceļu ātri, bet negarantē īsāko ceļu.
5. A* apmeklē mazāk šūnu nekā BFS vai tikpat daudz. Labirintā ieguvums ir mazs (kopā 34039 pret 36962), jo ejas bieži ved prom no mērķa un Manhetenas attālums maz palīdz.
6. A* un Greedy vienai šūnai patērē vairāk laika nekā BFS un DFS, jo tie lieto prioritāšu kaudzi. Vienā mērījumā kartē `maze_201x301.txt` BFS laiks bija apmēram 10 ms, DFS 6 ms, A* 25 ms un Greedy 12 ms.
7. Jo lielāka karte, jo lielāka atšķirība starp algoritmiem. Mazā kartē (7×13) visi laiki ir zem 0,1 ms.
