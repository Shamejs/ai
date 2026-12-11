# Arturciks — GTSRB ceļa zīmju atpazīšana

## Palaišana

No repozitorija saknes ar projekta `.venv`:

```powershell
.venv\Scripts\python.exe signs\Arturciks\live.py
.venv\Scripts\python.exe signs\Arturciks\train.py
.venv\Scripts\python.exe signs\Arturciks\evaluate.py
```

- `live.py` atver grafisko tiešsaistes treniņa logu.
- `train.py` salīdzina konfigurācijas pēc validācijas kopas un saglabā labākās epohas svarus.
- `evaluate.py` vienreiz novērtē modeli testa kopā un veido `report/report.html`.

Dati palaižot netiek izmantoti no Testa kopas treniņa vai validācijas izvēlei.

## Eksperimenti

Treniņa sērijas tiek sadalītas atsevišķi ar `seed=42`, tāpēc vienas zīmes tuvi
kadri netiek izkaisīti starp treniņu un validāciju. Eksperimenti salīdzina:
bāzes CNN, BatchNorm, Dropout, ROI izgriešanu un nelielu augmentāciju.

| Eksperiments | Labākā validācijas accuracy | Rezultāts |
|---|---:|---|
| E1 — bāzes CNN | 74,05% | Paturēts |
| E2 — BatchNorm | 92,39% | Paturēts |
| E3 — Dropout | 93,49% | Paturēts |
| E4 — ROI izgriešana | 96,07% | Paturēts |
| E5 — augmentācija | 96,55% | Gala konfigurācija |

## Gala rezultāts

| Rādītājs | Mērījums |
|---|---:|
| Ierīce | CPU |
| Treniņa attēli | 31 379 |
| Validācijas attēli | 7 830 |
| Testa attēli | 12 630 |
| Labākā validācijas accuracy | 98,20% |
| Labākā epohas numurs | 15 |
| Testa accuracy | **98,61%** |
| Testa macro F1 | **0,9795** |

Testa kopas mērķis vismaz 95% ir sasniegts. Testa kopa tika izmantota tikai
pēdējā vērtējumā.

Biežākā kļūda bija “Bīstami pagriezieni” → “Krustojums ar mazāk svarīgu ceļu”
(20 gadījumi). Pārliecinātākās kļūdas bija vizuāli līdzīgas zīmju un tumša,
zema kontrasta 50 km/h attēla gadījumos.

## Atskaites saite

[GTSRB atskaite](report/report.html)
