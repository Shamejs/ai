# Čūska, kas mācās — Q-learning

Šī ir patstāvīga, standarta Python bibliotēku lietojoša iesnieguma mape. Tā izmanto
kopīgo vides API no `snake_env.py`; aģenta politika izmanto Q-tabulu, nevis BFS/A*.

## Palaišana

No repozitorija saknes:

```powershell
python "snake\Arturs\live.py"
python "snake\Arturs\train.py"
python -m unittest discover -s "snake\Arturs" -p test_snake.py -v
```

`live.py` uzreiz atver logu, ļauj izvēlēties karti, skatīt čūskas gājienus un
mācīšanās grafiku, kā arī pārslēgt lēnu/ātru attēlošanu. Tā saglabā savu atsevišķu
tabulu `live_q_table.json`. `train.py` trenē eksperimentus, saglabā turnīra
`q_table.json` un izveido `report/report.html` ar relatīviem SVG attēliem.
Turnīra modulis eksportē `AGENT_NAME` un `act(view) -> int`; importēšana nesāk treniņu.

## Eksperimenti un rezultāti

Novērtēšana katrai kartei izmanto sēklas 42–61 (20 spēles); apmācības videi tiek
dotas citas, reproducējamas sēklas. Tabulā norādīts vidējais ābolu skaits spēlē.
`karte_4` ir šīs mapes paštaisītā karte, kas nav izmantota Q-tabulas treniņā.

| Aģents | Apmācības metode | karte_1 | karte_2 | karte_3 | karte_4 |
|---|---|---:|---:|---:|---:|
| Nejaušais | nejauša darbība | 0.15 | 0.20 | 0.15 | 0.00 |
| Bāzes Q | 11 `basic_features`, tikai karte_1 | 17.60 | 6.65 | 2.60 | 1.55 |
| Labākais Q | paplašinātas pazīmes, vairāku karšu treniņš | 15.35 | 8.15 | 9.55 | 2.00 |

Kopējais vidējais pa visām kartēm: nejaušais **0.12**, bāzes Q **7.10**,
labākais Q **8.76**. Uzlabotais modelis pārspēj bāzi karšu 2, 3 un 4 vidējos
rezultātos, bet atklātajā kartē bāzes modelis joprojām ir labāks.

| Treniņa eksperiments | Spēles | Pēdējo 100 spēļu vidējais |
|---|---:|---:|
| Bāzes Q-tabula | 1,000 | 4.01 |
| Uzlabotas pazīmes | 1,000 | 4.63 |
| Vairākas kartes | 2,000 | 7.60 |

Detalizētie skaitļi, mācīšanās līknes, 10/100/1000 spēļu momentuzņēmumi,
nāves iemesli un siltumkartes ir [vizuālajā atskaitē](report/report.html).
Rezultāti var atšķirties, ja maina apmācības konfigurāciju; palaid `train.py`, lai
atjaunotu tabulu un atskaiti.

## Izmēģinātie uzlabojumi

| Izmaiņa | Kāpēc tā var palīdzēt |
|---|---|
| Skatīties šķēršļu attālumu līdz trim šūnām un ābola Manhetenas attāluma grupu | Samazina stāvokļu aliasingu; ar 11 pazīmēm atšķirīgas sienu situācijas bieži izskatās vienādas. |
| Samazināt ε no 1.0 līdz 0.04–0.05 | Sākumā aģents pēta, vēlāk biežāk izmanto apgūtos Q novērtējumus. |
| Mainīt α uz 0.12/0.10 un γ uz 0.95 | Lēnāki, stabilāki atjauninājumi un lielāka nākotnes ābola vērtības ieskaitīšana. |
| Trenēt uz `karte_1`–`karte_3` | Aģents redz sienas treniņā; `karte_4` paliek nepieredzēts pārneses tests. |
| Treniņā pievienot nelielu attāluma atalgojumu | Veicina virzību ābola virzienā, saglabājot vides +10/−10/−0.01 atlīdzību nemainītu. |

Bāzes aģents sienu kartēs krīt, jo tā 11 bitu stāvoklis redz tikai tūlītējas
briesmas, virzienu un ābola pusi. Tas neatšķir, piemēram, brīvu koridoru no
koridora, kas dažus soļus tālāk beidzas pie sienas; turklāt bāzes tabula trenēta
tikai atklātā kartē. Mērītajos rezultātos tas redzams: karte_3 bāzes vidējais ir
2.60, bet vairāku karšu aģentam — 9.55; karte_4 joprojām ir sarežģīta pārneses karte.

## Aizstāvēšanas jautājumi

1. **Q atjaunošana:** `Q(s,a)` ir novērtējums darbībai `a` stāvoklī `s`; `r` ir
   saņemtā atlīdzība; `α` nosaka atjauninājuma soli; `γ` nosaka nākotnes atlīdzību
   svaru; `max Q(s',a')` ir labākā nākamā stāvokļa vērtība. Terminālā stāvoklī
   nākotnes loceklis ir nulle.
2. **ε = 0:** aģents nepēta un var iestrēgt sliktā sākotnēji izvēlētā politikā.
   **ε = 1:** tas vienmēr rīkojas nejauši un neizmanto Q-tabulu.
3. **Sienas:** īsās pazīmes neiekodē tālāku ģeometriju, un tabula, kas redzējusi
   tikai atklātu karti, nezina sienu izraisītos stāvokļus.
4. **Pilns laukums:** katra čūskas un ābola pozīciju kombinācija veidotu milzīgu,
   reti atkārtotu stāvokļu telpu; Q-tabulai vajadzētu pārāk daudz atmiņas un
   piemēru, un līdzīgas situācijas nedalītos zināšanās.
5. **Q-learning pret BFS:** Q-learning ar izmēģinājumiem apgūst darbību vērtības
   no atlīdzības; BFS katrā reizē meklē konkrētu īsāko ceļu zināmā grafā. Šis
   aģents nemeklē maršrutu un tam nav ar roku ierakstītas ābola ķeršanas politikas.
