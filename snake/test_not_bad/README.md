# Čūska, kas mācās (Q-learning) — test_not_bad

Q tabulas aģents, kas pats iemācās ķert ābolus. Noteikumi: [RULES.md](../RULES.md).
Visi grafiki: [report/report.html](report/report.html).

## Palaišana

```powershell
pip install matplotlib pillow          # tikai train.py atskaitei; live.py un agent.py lieto standarta bibliotēku
python snake/test_not_bad/live.py              # grafiskā vide: mācīšanās tiešraidē
python snake/test_not_bad/train.py             # visi eksperimenti, q_table.json un atskaite (ap 1 min)
python snake/tournament.py             # turnīrs ar agent.py
```

## Grafiskā vide (`live.py`)

Logs atveras uzreiz, un čūska sāk mācīties ar tukšu Q tabulu (ε = 1).

| Daļa | Ko rāda |
|---|---|
| Laukums | Čūska, ābols, sienas. **Q bultas** pie galvas: trīs darbību Q vērtības, labākā ir treknāka |
| Siltumkarte | *nāves vietas* (cipars sienā — cik reizes tajā ietriecās) vai *apmeklējumi* |
| Lēmums | Pašreizējais stāvoklis kā pazīmju rūtiņas, Q stabiņi trim darbībām, vai pēdējais gājiens bija nejaušs (izpēte) vai pēc Q, un Q atjaunošana ar skaitļiem: `Q ← vecā + α·(mērķis − vecā)` |
| 1. Mācīšanās līkne | Āboli katrā spēlē, vidējais pēdējām 50, ε (labā ass), kartes maiņas; pārbaudes spēles zaļas |
| 2. Kā spēle beidzas | Siena, ķermenis, riņķošana vai uzvara pa 50 spēļu blokiem |
| Parametri | α, γ un ε samazinājums mainās uzreiz; atalgojuma par tuvošanos ābolam slēdzis; notikumu žurnāls |

Vadība: **Karte** (arī „visas 3 pēc kārtas”, Q tabula paliek tā pati), **Pazīmes** (`basic` 11 vai `extended` 14;
maiņa sāk no jauna), **Ātrums** (no „Ļoti lēni” līdz „Turbo”), **Pārbaude (ε = 0)** spēlē sēklas 500–519 un tabulu
nemaina, **Ielādēt q_table.json** parāda iemācīto aģentu.

Taustiņi: atstarpe — pauze, → — viens solis, `T` — pārbaude, `R` — no jauna, `Q` — Q bultas, `H` — siltumkarte,
`1`–`5` — ātrums.

## Faili

| Fails | Nozīme |
|---|---|
| `eduards_core.py` | Pazīmes, Q aģents, spēle pa soļiem, sava karte |
| `live.py` | Grafiskā vide |
| `train.py` | Eksperimenti, `q_table.json`, `results.json`, `report/` |
| `agent.py` | Turnīra aģents (`AGENT_NAME`, `act`), tabulu ielādē no faila |
| `karte.txt` | Sava karte 17 × 20, treniņā netiek lietota |

## Pazīmes

`basic` ir 11 kopīgās pazīmes (`basic_features`). `extended` pievieno 3: **strupceļš** taisni, pa labi un pa kreisi —
vai pēc gājiena čūskai paliek mazāk brīvu šūnu nekā tās garums. Tā ir pazīme, nevis ceļa meklēšana: kurp iet,
čūska iemācās pati.

## Eksperimenti

3000 treniņa spēles katram (sēklas no 1000), α = 0,1, ε no 1 līdz 0,01. Tabulā: vidēji āboli validācijā (sēklas 500–519).

| Kods | Eksperiments | karte_1 | karte_2 | karte_3 | mana_karte | Vidēji 1–3 |
|---|---|---:|---:|---:|---:|---:|
| E1 | Bāze: 11 pazīmes, karte_1, γ = 0,9, ε × 0,995 | 23,9 | 13,8 | 4,6 | 7,3 | 14,1 |
| E2 | γ = 0,95, ε × 0,998 | 22,4 | 5,9 | 2,8 | 4,2 | 10,3 |
| E3 | + strupceļa pazīmes (14) | 40,0 | 27,1 | 5,0 | 24,0 | 24,0 |
| E4 | + treniņš visās 3 kartēs | 36,5 | 38,4 | 21,1 | 17,1 | 32,0 |
| **E5** | + treniņā ±0,1 par soli tuvāk / tālāk ābolam | **41,8** | 31,9 | **22,7** | 12,8 | **32,1** |

Gala salīdzinājums turnīra sēklās 42–61:

| Aģents | karte_1 | karte_2 | karte_3 | mana_karte |
|---|---:|---:|---:|---:|
| Nejaušais | 0,0 | 0,1 | 0,0 | 0,0 |
| Bāze (E1) | 20,7 | 8,9 | 5,5 | 7,1 |
| Labākais (E5) | 38,5 | 26,0 | 19,1 | 9,8 |

## Secinājumi

- Bāzes aģents kartē karte_1 apēd ~21 ābolu, bet kartē karte_3 — tikai 5,5. Kartēs ar sienām 70 % tā spēļu beidzas ar
  riņķošanu: ābols ir aiz sienas, pazīmes saka tikai „ābols pa labi” un „briesmas taisni”, un čūska griežas uz vietas.
- Strupceļa pazīmes (E3) karte_1 rezultātu gandrīz divkāršo, bet kartē karte_3 nepalīdz, jo tādas situācijas
  treniņā nebija.
- Treniņš visās trīs kartēs (E4) kartē karte_3 dod 21 ābolu četru vietā. Tas ir lielākais uzlabojums.
- Atalgojums par tuvošanos ābolam (E5) validācijā E4 gandrīz nemaina (32,1 pret 32,0), bet uzlabo karte_1 un karte_3
  un pasliktina karte_2 un savu karti. Atšķirība ir mazāka par nejaušo svārstību.
- E2 (lielāks γ, lēnāka ε samazināšana) 3000 spēlēs ir sliktāks: aģents ilgāk pēta un mazāk izmanto iemācīto.
- Savā kartē, kurā netrenēja, labākais aģents apēd 9,8 ābolus (E3 — 24). Pārnese strādā, jo pazīmes ir relatīvas,
  bet garajām iekšējām sienām ar šauru eju tā ir vājāka.
