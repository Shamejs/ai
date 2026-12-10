# Čūska, kas mācās — Žans Sulojevs

Čūska mācās ar Q-learning. Q tabula ir vārdnīca: stāvoklis → 3 darbību vērtības.
Aģentā nav ceļa meklēšanas un nav ar roku rakstītas stratēģijas.

**Atskaite ar grafikiem:** [report/report.html](report/report.html)

## Rezultāts

Vidēji āboli 20 turnīra spēlēs katrā kartē (seed 42–61). To pašu rāda `python snake/tournament.py`.

| Aģents | karte_1 | karte_2 | karte_3 | Vidēji | sava karte |
|---|---:|---:|---:|---:|---:|
| Nejaušais | 0,0 | 0,0 | 0,0 | 0,0 | 0,0 |
| Bāzes aģents (E1) | 19,3 | 12,8 | 2,2 | 11,4 | 1,6 |
| **Labākais aģents (E6)** | **46,5** | **41,9** | **39,0** | **42,5** | **27,9** |

Savā kartē (`karte.txt`) aģents nav trenēts. Tā ir pārneses pārbaude.

## Faili

| Fails | Nozīme |
|---|---|
| `live.py` | Animēta mācīšanās: laukums, līkne, spēles numurs, ε, labākais rezultāts, ātrums, kartes izvēle |
| `train.py` | Pilnais treniņš: visi eksperimenti, `q_table.json` un atskaite |
| `agent.py` | Aģents turnīram (`AGENT_NAME`, `act(view)`) |
| `zans_core.py` | Kopīgais kods: pazīmes, Q tabula, treniņš, vērtēšana |
| `report.py` | Izveido `report/report.html` un attēlus no `report/data.json` |
| `ui_kit.py` | Loga krāsas un pogas (`live.py`) |
| `karte.txt` | Sava karte: istaba laukuma vidū ar četrām ejām |
| `q_table.json` | Iemācītā tabula (galvenā tabula un mazā rezerves tabula) |

## Palaišana

```bash
python snake/zans_sulojevs/live.py      # logs atveras uzreiz, treniņš sākas pats
python snake/zans_sulojevs/train.py     # pilnais treniņš, apmēram 8 minūtes
python snake/tournament.py              # turnīrs
```

`live.py` un `agent.py` lieto tikai Python standarta bibliotēku. `train.py` atskaitei vajag `matplotlib` un `pillow`.

`live.py` ātrums “Lēni” rāda katru gājienu. Ātrums “Ātri” pabeidz 3000 spēļu treniņu 1–2 minūtēs.
`live.py` tabulu nesaglabā un turnīra spēles nelieto.

## Kā čūska mācās

1. **Stāvoklis.** Pazīmju funkcija pārvērš `view` par īsu skaitļu virkni.
2. **Izvēle.** Ar varbūtību ε darbība ir nejauša. Citādi tā ir darbība ar lielāko Q vērtību.
3. **Atjaunošana** pēc katra soļa: `Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`.
   Ja spēle beigusies, `γ · max Q(s',a')` vietā ir 0.

Labākā aģenta pazīmes (`smart_features`), katrai no 3 darbībām:

- brīvais attālums tajā virzienā: 0 (nāve), 1, 2 vai 3+;
- “šaurs”: aiz gājiena sasniedzamo brīvo šūnu ir mazāk nekā čūskas garums (strupceļš);
- “apmeklēts”: galva šajā šūnā jau bija kopš pēdējā ābola.

Vēl 2 pazīmes: ābols ir priekšā vai aizmugurē, pa labi vai pa kreisi (pret kustības virzienu).

Apmeklētās šūnas aģents skaita pats, jo `view` to nedod. Skaitītājs sākas no jauna pēc katra ābola un katrā jaunā spēlē.
Brīvo šūnu skaitīšana ir pazīme, nevis ceļa meklēšana: tā nesaka, kur iet, un uz ābolu nerāda.
Ko ar pazīmi darīt, čūska iemācās no atalgojuma.

Ja galvenajā tabulā stāvokļa nav, aģents lasa otru, mazāku tabulu (64 stāvokļi), kas mācījās no tiem pašiem soļiem.

## Eksperimenti

Visur `seed = 42`, α = 0,1, γ = 0,9. Treniņa spēlēm ir seed no 100000. Skaitļi ir vidējie āboli turnīra spēlēs.

| Nr. | Kas mainīts | Spēles | karte_1 | karte_2 | karte_3 | Vidēji | sava karte |
|---|---|---:|---:|---:|---:|---:|---:|
| E0 | Nejaušais aģents | – | 0,0 | 0,0 | 0,0 | 0,0 | 0,0 |
| E1 | Bāzes aģents: `basic_features`, karte_1, ε = 0,1 | 1000 | 19,3 | 12,8 | 2,2 | 11,4 | 1,6 |
| E2 | + ε samazināšana no 1,0 līdz 0,01 | 1000 | 17,6 | 6,2 | 2,8 | 8,8 | 1,4 |
| E3 | + relatīvās pazīmes (64 stāvokļi) | 1000 | 25,6 | 3,9 | 3,5 | 11,0 | 1,8 |
| E4 | + attālums un strupceļš | 1000 | 30,0 | 4,2 | 1,7 | 12,0 | 0,3 |
| E5 | + treniņš 3 kartēs | 3000 | 31,6 | 28,6 | 9,0 | 23,1 | 2,8 |
| **E6** | **+ apmeklēto šūnu atmiņa** | 12000 | **46,5** | **41,9** | **39,0** | **42,5** | **27,9** |
| E7 | E6 + cits atalgojums treniņā | 12000 | 43,6 | 38,5 | 42,1 | 41,4 | 34,9 |

E6 tabulu izvēlējās pēc 20 validācijas spēlēm kartē (seed 200–219): labākā bija pēc 11 500 spēlēm.
Turnīra spēles (seed 42–61) izvēlē nepiedalījās.

## Secinājumi

- **Kāpēc bāzes aģents kartēs ar sienām spēlē sliktāk.** `basic_features` redz tikai šūnu tieši blakus galvai un ābola pusi.
  Ja starp galvu un ābolu ir siena, čūska iet uz ābolu, atduras, pagriežas un atkal iet uz ābolu.
  Kartē karte_3 19 no 20 spēlēm beidzas ar riņķošanu (badu).
- **Savas pazīmes kartē bez sienām palīdz (E3, E4)**, bet kartēs ar sienām ne: aģents sienas treniņā nav redzējis.
- **Treniņš 3 kartēs (E5)** paceļ karte_2 no 4,2 līdz 28,6. Kartē karte_3 čūska joprojām riņķo.
- **Apmeklēto šūnu atmiņa (E6)** novērš riņķošanu: karte_3 dod 39,0 ābolus. Biežākais nāves iemesls tagad ir paša ķermenis.
- **ε samazināšana (E2)** treniņa līknē ir labāka par nemainīgu ε, bet 20 turnīra spēlēs rezultāts ir zemāks (8,8 pret 11,4).
  Ar 1000 treniņa spēlēm un 20 vērtēšanas spēlēm šī starpība var būt nejauša.
- **Cits atalgojums (E7)** vidēji kursa kartēs nepalīdz (41,4 pret 42,5), bet savā kartē dod vairāk (34,9 pret 27,9).
  Gala aģentam atstāju E6: kursa kartēs starpība ir maza, un E6 atalgojums ir tāds pats kā vidē.
- **Pārnese.** Savā kartē, kurā treniņa nebija, E6 apēd 27,9 ābolus. Tas ir mazāk nekā kursa kartēs. Iespējamais iemesls: istabas ejas ir tikai 2 šūnas platas.
