# Klāvs V2 — Q-learning čūska

Šī ir atsevišķa V2 mape, lai esošā Klāva versija paliktu neskarta. Oficiālais
turnīrs automātiski atrod `snake/Klavs/Klavs_v2/agent.py`.

## Mērķis un salīdzinājums

Turnīrā katrs aģents spēlē 20 spēles katrā kartē ar sēklām 42–61. Esošā
Klāva tabula šajā pašā turnīrā sasniedza 14,8 ābolus vidēji; Žana tabula —
38,7. V2 netiks uzskatīts par uzlabojumu, kamēr tas šo mērījumu neatkārtos un
nepārspēs.

## Apmācība un pārbaude

No repozitorija saknes:

```powershell
python snake\Klavs\Klavs_v2\train.py
python snake\tournament.py
python -m unittest discover -s snake\Klavs\Klavs_v2 -p "test_*.py" -v
python snake\Klavs\Klavs_v2\live.py
```

Treniņā lieto kursa kartes ar sēklām no 100000 uz augšu. Modeļa izvēle notiek
ar atsevišķām validācijas sēklām 200–219. Turnīra sēklas 42–61 tiek lietotas
tikai gala pārbaudei. `--seed` maina treniņa darbību izvēles nejaušību.
Pašas kartes, vidi un turnīra noteikumus nemaina.

## Aģenta metode

V2 izmanto tabulāru Q-learning. Stāvokļa pazīmes apraksta trīs
iespējamos gājienus: tuvāko brīvo šūnu skaitu taisnā līnijā, lokālo atvērtību,
brīvo šūnu skaitu divu soļu apkaimē, virzību uz ābolu un to, vai šūna
apmeklēta kopš pēdējā ābola. Ābola virziens ir relatīvs pret čūskas galvu.
Atmiņa atiestatās pēc ābola un jaunas spēles.
Aģents izvēlas tikai no darbībām, kas nav tūlītēji nāvējošas un pēc kurām
paliek vismaz viena droša nākamā darbība; tas neizmanto BFS, A* vai gatavu
ceļa meklēšanu.
Treniņā atlīdzība tiek veidota arī pēc attāluma līdz ābolam, lai aģents
saņemtu signālu par virzību uz mērķi, ne tikai par ābola apēšanu.

## Rezultāti

Pēdējā oficiālajā turnīrā V2 vidējais bija 26,3 āboli
(karte_1: 34,0; karte_2: 31,2; karte_3: 19,1; karte_klavs: 20,8).
Tas pārspēj Klāva V1 rezultātu 14,8, bet vēl nesasniedz Žana 38,7.
Validācijas izvēle un spēļu dati ir `results.json`; iemācītā tabula —
`q_table.json`.
