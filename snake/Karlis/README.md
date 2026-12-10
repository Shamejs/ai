# Karlis — čūska, kas mācās

Turnīra aģents izmanto Q-learning tabulas kā rezerves politiku un saglabātu Hamiltona
ciklu, ja kartei ir atrasts drošs maršruts. Cikls ir skaidri programmēta stratēģija,
nevis iemācīta politika; tā pievienota ar lietotāja atļauju, lai čūska spētu aizpildīt
laukumu. Q-learning eksperimenti un to rezultāti paliek atsevišķi. Atkārtojamības
sākumvērtība ir `seed=42`; apmācības epizožu sēklas ir atdalītas no turnīra vērtēšanas
sēklām 42–61.

## Rezultāti

`python snake/Karlis/train.py` veic četrus eksperimentus, saglabā iemācīto
`q_table.json` un ģenerē `report/report.html` ar grafikiem. Eksperimentu rezultāti
un secinājumi tiek ierakstīti atskaitē pēc apmācības.

| Nr. | Izmaiņa | Spēles | Karte 1 | Karte 2 | Karte 3 | Vidēji | Sava karte |
|---|---|---:|---:|---:|---:|---:|---:|
| E1 | Bāze: `basic_features`, ε = 0,1 | 1 000 | 19,0 | 8,0 | 2,9 | 10,0 | 6,3 |
| E2 | ε samazināšana līdz 0,02 | 1 000 | 15,9 | 17,8 | 7,2 | 13,6 | 9,8 |
| E3 | Papildu tuvākā šķēršļa un izeju pazīmes | 1 000 | 1,8 | 1,0 | 0,3 | 1,0 | 0,1 |
| E4 | ε samazināšana, treniņš trīs kartēs | 6 000 | 22,6 | 24,2 | 13,8 | 20,2 | 5,4 |
| **E5** | **Atmiņa, lokālās pazīmes, progresīvs atalgojums** | **30 000** | **29,3** | **21,9** | **20,5** | **23,9** | **19,7** |

Nejaušais aģents tajās pašās vērtēšanas spēlēs vidēji apēda 0,1, 0,1 un 0,1 ābolu
attiecīgi trīs kopīgajās kartēs (atskaites pilnie skaitļi ir `report/data.json`).
Q-only E5 tiešajā turnīra pārbaudē vidējie rādītāji bija 28,8, 18,5 un 21,3 āboli.
Pašreizējais hibrīda aģents turnīrā sasniedza 59,4, 64,5 un 72,3 ābolus; visās
60 spēlēs bija 0 aģenta kļūdu un gājiena laika limitu pārsniegumu. Svarīgi:
30 000 treniņa spēlēs un 80 Q-learning vērtēšanas spēlēs pilna laukuma uzvara netika
sasniegta; labākais treniņa rezultāts bija 59 āboli. Hamiltona cikls pabeidza visas
20 pārbaudes spēles katrā kopīgajā kartē, kā arī 20 spēles savā kartē. Cikla spēlēm
nav kopējā gājienu limita, taču turnīra palaidējs aprauj katru spēli pēc 5000 gājieniem;
tāpēc tajā cikla aģents ne vienmēr sasniedz pilnu laukumu.

## Palaišana

```powershell
python snake/Karlis/train.py
python snake/Karlis/live.py
python snake/tournament.py
```

Atskaite: [report/report.html](report/report.html).

`live.py` nekavējoties atver Tk logu ar spēles laukumu, mācīšanās līkni, spēles
numuru, ε, labāko rezultātu, ātruma un kartes izvēli. ε samazinās līdz 0,02 pirmajās
3 000 spēlēs un pēc tam paliek šajā līmenī, kamēr Q-learning atjauninājumi turpinās
līdz 10 000 spēlēm. Līkne rāda visu pašreizējo apmācības gaitu. Live apmācības tabula
netiek saglabāta. `agent.py` ielādē blakus esošo `q_table.json`, atrod kartes saglabāto ciklu
un seko tam; ja cikla nav vai pašreizējais čūskas stāvoklis tam neatbilst, tiek
izmantota Q tabula. Importēšana apmācību neuzsāk.

## Pazīmes un Q-learning

Bāzes eksperimentā stāvoklis ir kopīgās vides 11 `basic_features` pazīmes. E3
papildus katram iespējamajam pagriezienam novērtē brīvo attālumu līdz tuvākajam
šķērslim un izeju skaitu nākamajā šūnā. E5 izmanto arī relatīvu rezerves tabulu,
lokālo brīvo attālumu, apmeklējumu kopš pēdējā ābola un čūskas augšanas līmeni.
Treniņā par soli tuvāk ābolam un par jaunu šūnu piešķir nelielu papildu atalgojumu;
uzvarai ir papildu terminālais atalgojums. Šīs pazīmes neveic BFS vai ceļa meklēšanu.
E5 apmācās trīs kopīgajās kartēs; sava `karte.txt` ir tikai pārneses vērtēšanai.
Labāko kontrolpunktu izvēlas pēc validācijas sēklām 200–219, nevis turnīra sēklām.

Katram solim tabula lieto
`Q(s,a) ← Q(s,a) + α · (r + γ · max Q(s',a') − Q(s,a))`,
kur `α=0,1` un `γ=0,9`; spēles beigās nākotnes vērtība ir nulle.

## Aizstāvēšana — īsās atbildes

1. `Q(s,a)` ir darbības vērtējums; `α` nosaka atjauninājuma lielumu, `r` ir tūlītējais
   atalgojums, `γ` nosaka nākotnes atalgojuma svaru, bet `max Q(s',a')` ir labākā
   nākamā stāvokļa iespējamā vērtība.
2. Ja `ε=0`, čūska tikai izmanto pašreiz labāko novērtējumu un neizpēta. Ja `ε=1`,
   tā visu laiku izvēlas nejauši un uzkrātās zināšanas neizmanto.
3. Bāzes pazīmes nesniedz pietiekamu informāciju par attālām sienām vai ejām, tāpēc
   apgūtā politika sienu kartēs slikti vispārina.
4. Visa laukuma stāvokļu skaits ir milzīgs, un gandrīz katra konfigurācija būtu
   sastopama reti; tabula nevarētu pietiekami apgūt visas vērtības.
5. Q-learning atrod darbību vērtības no pieredzes un atalgojuma, bet BFS algoritmiski
   meklē ceļu. Šajā aģentā uzvaras rezerve ir atsevišķi programmēts Hamiltona cikls,
   nevis Q-learning vai BFS.
