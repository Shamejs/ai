# Ceļa zīmju atpazīšana (GTSRB) — Žans Sulojevs

Paša būvēts konvolūcijas neironu tīkls (PyTorch), kas attēlā atpazīst vienu no 43 ceļa zīmju klasēm.

**Atskaite ar grafikiem:** [report/report.html](report/report.html)

## Testa rezultāts

| Rādītājs | Vērtība |
|---|---:|
| Testa accuracy (12 630 attēli) | **99,07 %** |
| Testa macro F1 | **0,9847** |
| Validācijas accuracy (labākā epoha, 23.) | 99,25 % |
| Modeļa parametri | 823 499 |

Mērķis bija vismaz 95 %. Testa kopa lietota vienu reizi, gala vērtējumam.

## Faili

| Fails | Nozīme |
|---|---|
| `live.py` | Grafiskā vide: ātrs treniņš tiešraidē ar katru 8. attēlu |
| `train.py` | Pilnais treniņš: 7 eksperimenti un gala modelis, saglabā svarus un līknes |
| `evaluate.py` | Gala vērtējums testa kopā, visi grafiki un `report/report.html` |
| `zans_signs.py` | Kopīgais kods: attēlu ielāde, tīkls, treniņa cikls, augmentācija |
| `charts.py` | Grafiku stils un treniņa līkņu zīmēšana |
| `ui_kit.py` | Loga krāsas un pogas (`live.py`) |
| `report/` | `report.html`, 8 attēli, `history.json` (līknes), `results.json` (testa skaitļi) |

Svaru fails `best_model.pt` un dati repozitorijā nav.

## Palaišana

```bash
pip install torch pandas pillow matplotlib scikit-learn
python signs/zans_sulojevs/live.py       # logs atveras uzreiz, treniņš ap 20 s ar GPU
python signs/zans_sulojevs/train.py      # pilnais treniņš, 15–20 minūtes ar GPU
python signs/zans_sulojevs/evaluate.py   # testa vērtējums un atskaite
```

Visur ir `seed = 42`: datu dalīšanā (`split_train_val`), svaru inicializācijā, attēlu secībā un augmentācijā.
Citā datorā vai bez GPU skaitļi var atšķirties pēdējā zīmē.

## A. Grafiskā vide (`live.py`)

Logā treniņa laikā pašas atjaunojas loss un accuracy līknes, epohas numurs un 12 validācijas zīmes
ar modeļa minējumu un pārliecību. Zaļš rāmītis nozīmē pareizu minējumu, sarkans — kļūdu.
Treniņam ir katrs 8. attēls (`train_df.iloc[::8]`, 3923 attēli) un 12 epohas. Testa kopa netiek lietota.

## B. Analītika

### Tīkls

3 bloki: `Conv2D → BatchNorm → ReLU` divas reizes, tad `MaxPool`. Kanālu skaits ir 32, 64, 128.
Pēc tam `Linear(2048 → 256)`, `Dropout` un `Linear(256 → 43)`. Ieejā ir zīme, kas izgriezta pēc `Roi` un samazināta līdz 32×32.

### Eksperimenti

Katrs solis pieliek vienu izmaiņu labākajam līdzšinējam modelim, 12 epohas. Izmaiņa paliek tikai tad,
ja validācijas accuracy pieaug.

| Nr. | Kas mainīts | Treniņa acc | Validācijas acc | Lēmums |
|---|---|---:|---:|---|
| E1 | Bāzes modelis: 3 `Conv2D` slāņi, viss attēls 32×32 | 100,00 % | 89,55 % | paturēts |
| E2 | + BatchNorm | 100,00 % | 95,76 % | paturēts |
| E3 | + Dropout (0,4 pirms pēdējā slāņa, 0,2 pēc blokiem) | 98,88 % | 97,78 % | paturēts |
| E4 | + augmentācija (pagrieziens ±12°, mērogs, nobīde, gaišums; bez spoguļa) | 95,32 % | 97,60 % | atmests |
| E5 | + `Roi` izgriešana | 99,50 % | 98,44 % | paturēts |
| E6 | + klašu svari | 98,73 % | 98,17 % | atmests |
| E7 | + dziļāks tīkls (2 `Conv2D` katrā blokā) | 99,94 % | 99,13 % | paturēts |
| — | **Gala modelis**: E7 iestatījumi, 30 epohas, 23. epohas svari | – | **99,25 %** | saglabāts |

Ko tas rāda:

- **Bāzes modelis pārmācās**: treniņā 100 %, validācijā 89,55 %. BatchNorm un Dropout samazina šo starpību.
- **`Roi` izgriešana** noņem fonu, un zīme aizņem visu 32×32 attēlu (+0,66 procentpunkti).
- **Augmentācija 12 epohās nepalīdzēja** (97,60 % pret 97,78 %). Treniņa accuracy ar to ir zemāka nekā validācijas,
  tātad 12 epohās tīkls vēl nepaspēja iemācīties grūtākos attēlus. Garāku treniņu ar augmentāciju neizmēģināju.
- **Klašu svari nepalīdzēja** (98,17 % pret 98,44 %).
- Spoguļošanu nelietoju: “pa labi” spogulī kļūst par “pa kreisi”.

### Pārmācīšanās

Gala modelī pārmācīšanās sākas ap 10. epohu (atskaites 3. att.): validācijas loss paliek ap 0,03–0,04,
bet treniņa loss krīt no 0,014 līdz 0,0005. To mazina BatchNorm, Dropout un tas,
ka saglabāju epohu ar augstāko validācijas accuracy, nevis pēdējo.

### Kļūdu analīze

Biežāk jauktās “dvīņu zīmes” testa kopā (atskaites 6. att.):

| Īstā klase | Prognoze | Attēli |
|---|---|---:|
| Bīstami pagriezieni | Krustojums ar mazāk svarīgu ceļu | 30 |
| Apdzīšanas aizlieguma beigas | Apdzīt aizliegts | 7 |
| 80 km/h beigas | 80 km/h | 7 |
| Citas briesmas | Luksofors | 5 |
| 60 km/h | 80 km/h | 5 |

Zemākais F1 ir klasei “Bīstami pagriezieni” (0,80). Tā ir neliela klase (330 treniņa un 90 testa attēli), un kļūdas ir trijstūra zīmju grupā,
kur atšķiras tikai mazais melnais simbols vidū. Tāpēc macro F1 (0,9847) ir zemāks par accuracy (99,07 %).

Trīs testa attēli, kuros modelis kļūdījās ar vislielāko pārliecību (atskaites 8. att.):

| Attēls | Īstā klase | Prognoze | Kāpēc |
|---|---|---|---|
| `Test/02494.png` | 50 km/h | 30 km/h, 100,0 % | Attēls ir tumšs un izplūdis. Zemā izšķirtspējā cipars “5” izskatās kā “3”. |
| `Test/07330.png` | 100 km/h | 120 km/h, 100,0 % | Zīme ir pret gaišām debesīm, tāpēc cipari ir gandrīz melni. “100” un “120” atšķiras tikai ar vidējo ciparu. |
| `Test/06960.png` | Iebraukt aizliegts | Galvenais ceļš, 100,0 % | Attēls ir tikai 27×31 px, pārgaismots un izplūdis. Baltā svītra un sarkanais fons saplūst kopā. |

Modelis par šīm kļūdām ir pilnīgi pārliecināts. Softmax pārliecība tātad nenozīmē, ka atbilde ir pareiza.

## Atbildes aizstāvēšanai

1. **Ko dara konvolūcijas slānis?** Tas slidina mazu 3×3 filtru pa attēlu un katrā vietā aprēķina, cik labi vieta atbilst filtram.
   Manās *feature maps* (atskaites 7. att.) pirmā slāņa filtri reaģē uz vertikālām un horizontālām malām: redzama zīmes kontūra un burti.
2. **Kurā epohā sākās pārmācīšanās?** Ap 10. epohu. Mazināju ar BatchNorm, Dropout un labākās epohas saglabāšanu.
3. **Kāpēc nedrīkst dalīt nejauši pa attēliem?** Katra zīme ir nofotografēta ap 30 reižu pēc kārtas. Ja kadri no vienas sērijas
   ir gan treniņā, gan validācijā, validācijas accuracy ir maldīgi augsta.
4. **Kuras zīmes modelis jauc?** Skat. tabulu augstāk: trijstūra brīdinājuma zīmes savā starpā un ātruma ierobežojumus.
5. **Kāpēc nepietiek ar accuracy?** Lielās klases nosaka accuracy. Maza klase var būt slikta (F1 0,80), un accuracy to gandrīz neparāda.
