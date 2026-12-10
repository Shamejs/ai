# Čūska, kas mācās — Zane

Q-learning aģents izmanto tikai iemācītās Q vērtības un nepilda maršruta meklēšanu.
`agent.py` ielādē blakus esošo `q_table.json`; tā importēšana nesāk treniņu.

## Palaišana

No repozitorija saknes:

```powershell
python "snake\Zane\live.py"
python "snake\Zane\train.py"
```

`live.py` uzreiz atver animētu logu, kurā var izvēlēties karti, gājienu ātrumu,
kopējo spēļu limitu un gājienu limitu vienai spēlei. Var iestatīt arī mērķa ābolu
vidējo skaitu pēdējās 50 spēlēs; vērtība `0` šo apstāšanās nosacījumu izslēdz.
`train.py` izpilda atkārtojamus eksperimentus, atjauno Q-tabulu un
`report/report.html`. Aģents un treniņš lieto tikai Python standarta bibliotēku.

## Pazīmes un eksperimenti

Pamata stāvokļa pazīmes ir vides `basic_features` 11 vērtības. Papildus tabula
redz brīvo šūnu skaitu taisni/pa labi/pa kreisi līdz trim šūnām un ābola
Manhetenas attāluma grupu. Tabulā ir stāvokļu atslēgas un trīs Q vērtības.

| Eksperiments | Spēles | Izmaiņas |
|---|---:|---|
| Bāzes Q-tabula | 1 000 | 11 pamata pazīmes; tikai karte_1; α=0,20, γ=0,90, ε=0,15 |
| Uzlabotas pazīmes | 1 000 | Tālāki šķēršļi un ābola attālums; samazinās ε |
| Treniņš vairākās kartēs | 2 000 | Uzlabotas pazīmes; kartes 1–3; α=0,10, γ=0,95, ε līdz 0,04; neliela attāluma atalgojuma pielāgošana treniņā |

Treniņā izmantotās vides sēklas ir ārpus turnīra diapazona, bet tās ir
deterministiskas. Novērtēšana katrai kartei lieto 20 spēles ar sēklām 42–61.
karte_klavs un šīs mapes `karte.txt` nav izmantotas apmācībā; tās novērtē pārnesi.
Novērtējuma rezultāti (20 spēles uz karti, sēklas 42–61):

| Aģents | karte_1 | karte_2 | karte_3 | karte_klavs | mana karte | Kopā |
|---|---:|---:|---:|---:|---:|---:|
| Nejaušais | 0,00 | 0,00 | 0,05 | 0,10 | 0,10 | 0,05 |
| Bāzes Q | 25,50 | 3,75 | 2,40 | 6,05 | 13,20 | 10,18 |
| Labākais Q | 17,50 | 10,70 | 4,30 | 6,05 | 11,30 | 9,97 |

Labākais modelis palielināja vidējo uz kartēm ar sienām `karte_2` (3,75→10,70)
un `karte_3` (2,40→4,30), bet uz atklātās kartes bāzes Q-tabula ir stiprāka.
Tas rāda gan pārneses progresu uz treniņā redzētām sienām, gan ierobežotu
pārnesi uz nepieredzētām kartēm. Atjaunotie rezultāti un vizualizācijas atrodas
[atskaitē](report/report.html).

## Kāpēc bāzes aģentam sienās krītas rezultāts

Vienpadsmit pamata pazīmes apraksta tikai tūlītējas briesmas, virzienu un ābola
pusi. Tās neatšķir, piemēram, brīvu ceļu no tāda, kas dažus soļus tālāk beidzas
pie sienas. Turklāt bāzes tabula trenēta tikai atklātā kartē; uzlabotās pazīmes
un treniņš vairākās kartēs pievieno ģeometrijas informāciju.

## Aizstāvēšana

1. `Q(s,a)` novērtē darbību `a` stāvoklī `s`; `r` ir tūlītējais atalgojums;
   `α` nosaka atjauninājuma soli; `γ` sver nākotnes atalgojumu; `max Q(s',a')`
   ir labākā nākamā stāvokļa vērtība. Terminālā stāvoklī nākotnes vērtība ir 0.
2. Ja ε ir 0, aģents nepēta un var iestrēgt; ja ε ir 1, tas vienmēr rīkojas
   nejauši un ignorē iemācītās vērtības.
3. Bāzes tabulai trūkst informācijas par attālākiem šķēršļiem un tā nav redzējusi
   sienu kartes apmācībā.
4. Visa laukuma stāvoklis radītu milzīgu skaitu reti sastopamu konfigurāciju;
   Q-tabula prasītu daudz atmiņas un pieredzes, un līdzīgas situācijas nedalītu
   zināšanas.
5. Q-learning apgūst darbību vērtības no pieredzes un atalgojuma. BFS meklē
   ceļu zināmā grafā katrā meklēšanas reizē; šis aģents ceļu neplāno.
