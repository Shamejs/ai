# Ance — Nokia LCD Snake, kas mācās

Q-learning čūska ar 2000. gadu sākuma monohromā mobilā telefona LCD noformējumu.
Laukums izmanto zaļas pikseļu šūnas, vienkrāsainu čūsku un vienkāršu ābola simbolu;
interfeiss veidots ar Tkinter un Python standarta bibliotēkām.

## Palaišana

No repozitorija saknes:

```powershell
python "snake\Ance\live.py"
python "snake\Ance\train.py"
python -m unittest discover -s "snake\Ance" -p "test_*.py" -v
```

`live.py` uzreiz atver logu un pēc īsas pauzes automātiski sāk apmācību.
Pirms sākuma izvēlies karti; **START 1000** ļauj sākt jaunu sesiju un
**SLOW/FAST** pārslēdz animācijas ātrumu. Dzīvā sesija
saglabā atsevišķu `live_q_table.json`; tā neaizstāj turnīra `q_table.json`.
`train.py` trenē trīs eksperimentus, novērtē tos ar turnīra sēklām un atjauno
`q_table.json` un [vizuālo atskaiti](report/report.html).

## Faili

| Fails | Nozīme |
|---|---|
| `agent.py` | Turnīra interfeiss `AGENT_NAME` un `act(view) -> int`; importēšana nesāk treniņu |
| `ance_features.py` | 11 pamata pazīmes, 15 darbību un ēdiena pazīmes, īstermiņa apmeklējumu atmiņa |
| `learning.py` | Q-tabula, Q-learning atjauninājums un līdzīgu stāvokļu Q-vērtību pārnese |
| `train.py` | Atsevišķi treniņa eksperimenti, novērtēšana un atskaites izveide |
| `live.py` | Animēta apmācība Nokia LCD stila logā |
| `karte.txt` | Ances paštaisītā, apmācībā neizmantotā pārneses karte |
| `q_table.json` | Apmācītā labākā Q-tabula, ko izmanto turnīra aģents |
| `q_table_90k.json` | Agrīnais Q-learning kontrolpunkts, ko apvieno ar galīgo tabulu |
| `report/report.html` | Grafiki, momentuzņēmumi, salīdzinājums un secinājumi |

## Metode un eksperimenti

Aģents izvēlas vienu no trim relatīvām darbībām: taisni, pa labi vai pa kreisi.
Tas izmanto Q-learning atjauninājumu
`Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`; terminālā stāvoklī
nākotnes vērtība ir nulle. Aģents nemeklē maršrutu ar BFS/A* un tam nav ar roku
ierakstītas ābola ķeršanas stratēģijas. Uzlabotais stāvoklis katrai iespējamai
darbībai apraksta lokālo brīvo ceļu, atvērtās izejas, atkārtotu šūnas apmeklējumu
un virzību uz ābolu; papildus tiek ņemts vērā ābola relatīvais virziens un čūskas
augšanas posms. Apmeklējumu atmiņa tiek notīrīta pēc ābola un jaunā raundā.
Ja precīzs stāvoklis tabulā nav redzēts, aģents izmanto vidējās iemācītās
Q-vērtības stāvokļiem ar vienādām pirmajām 14 pazīmēm; ja tādu nav, izmanto
pirmo 12 pazīmju grupu. Tas ļauj izmantot iemācīto informāciju bez ieprogrammēta
maršruta. Galīgais modelis apvieno 30% Q vērtību no 90 000 epizožu kontrolpunkta
ar 70% vērtību no 180 000 epizožu tabulas.

| Eksperiments | Epizodes | Pazīmes / kartes | Izmaiņas |
|---|---:|---|---|
| Bāzes Q | 1 000 | 11 pamata pazīmes, tikai `karte_1` | ε=0.20; α=0.20; γ=0.90 |
| Uzlabotas pazīmes | 3 000 | Lokālās telpas, izeju, ābola virziena un apmeklējumu pazīmes, `karte_1` | ε lineāri samazinās no 1.0 līdz 0.02; α=0.12; γ=0.95 |
| Vairāku karšu Q | 180 000 | Uzlabotās pazīmes un apmeklējumu atmiņa, cikliski visas kopīgās kartes | ε lineāri samazinās no 1.0 līdz 0.01 58 500 epizožu laikā; α=0.10; γ=0.90; bez attāluma atalgojuma |

Tabulas un grafiku rezultātus pēc izpildes ieraksta [report/report.html](report/report.html)
un `report/results.json`. Ziņojumā katrs aģents spēlē 20 spēles ar vienādām
sēklām 42–61 uz visām kopīgajām kartēm, ieskaitot `karte_klavs`, un Ances kartes
pārneses testā. Treniņa vides sēklas sākas no 1000 un netiek izmantotas novērtēšanā.

## Eksperimentu rezultāti

Vidējais ābolu skaits spēlē pēc pēdējās `train.py` palaišanas (mērījumi tiek
pārrakstīti pēc katras apmācības):

| Aģents | karte_1 | karte_2 | karte_3 | karte_klavs | Ances karte | Kopā |
|---|---:|---:|---:|---:|---:|---:|
| Nejaušais | 0.00 | 0.00 | 0.05 | 0.10 | 0.00 | 0.03 |
| Bāzes Q | 16.05 | 5.50 | 2.25 | 6.00 | 2.80 | 6.52 |
| Labākais Q | 29.45 | 23.75 | 21.35 | 25.90 | 24.85 | 25.06 |

Labākais Q vidējo palielināja no 6.52 līdz 25.06 āboliem un pārspēja bāzi
visās četrās kopīgajās kartēs un nepieredzētajā Ances kartē. Pilna tabula un
nāves analīze ir vizuālajā atskaitē.

## Oficiālais turnīrs

`snake\tournament.py` katram aģentam izspēlē 20 vienādas sēklas katrā kopīgajā
kartē un ierobežo gājiena laiku līdz 0.05 sekundēm. Pēc jaunās apmācības Ance
ieguva **4. vietu no 8** ar 25.1 āboliem vidēji; rezultāti pa kartēm:

| Aģents | karte_1 | karte_2 | karte_3 | karte_klavs | Vidēji |
|---|---:|---:|---:|---:|---:|
| Ance — Nokia Q | 29.4 | 23.8 | 21.4 | 25.9 | 25.1 |
| Klavs | 22.1 | 11.8 | 9.8 | 15.8 | 14.8 |
| Zane Q-learning | 17.5 | 10.7 | 4.3 | 6.0 | 9.6 |
| Q-learning: uzlabots | 14.0 | 7.5 | 2.5 | 7.0 | 7.8 |

Tātad Ance pārspēj pārējos uzskaitītos Q-learning iesniegumus un Klavs aģentu,
bet nav turnīra labākais modelis; trīs augstāk ierindotie aģenti joprojām ir
priekšā.
