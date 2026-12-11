# Klāvs — ceļa zīmju atpazīšana

No jauna trenēts PyTorch CNN 43 GTSRB ceļa zīmju klasēm.

## Palaišana

No repozitorija saknes:

```powershell
python -m pip install torch pandas pillow matplotlib scikit-learn
python signs\Klavs\live.py
python signs\Klavs\train.py
python signs\Klavs\evaluate.py
```

Pirmajā palaišanas reizē `signs\load_data.py` lejupielādē un sagatavo GTSRB
datus. `live.py` rāda ātro treniņu katram astotajam treniņa attēlam un izmanto
tikai validāciju. `train.py` salīdzina piecas CNN konfigurācijas pēc
validācijas rezultāta un saglabā labāko gala modeli. `evaluate.py` vienu reizi
novērtē saglabāto modeli oficiālajā testa kopā un izveido šo atskaiti:

[Ceļa zīmju atskaite](report/report.html)

Sadalījums treniņā/validācijā ir pa fotogrāfiju sērijām ar seed 42. Testa kopa
netiek lietota konfigurāciju vai epohu izvēlei. Dati un `best_model.pt` ir
ignorēti Git; modelis tiek reproducēts, palaižot treniņu.

## Rezultāts

| Rādītājs | Mērījums |
|---|---:|
| Testa kopas lielums | 12 630 |
| Testa accuracy | **98,66%** |
| Testa macro F1 | **0,9820** |
| Labākā validācijas accuracy | **98,30%** |
| Labākā epoha | 18 |
| Mācīšanās ierīce | CPU |

95% testa accuracy mērķis ir sasniegts. Testa kopa izmantota tikai gala
novērtējumam, nevis modeļa konfigurācijas izvēlei.

## Tīkla un eksperimentu plāns

Modelis izmanto trīs `Conv2D → BatchNorm → ReLU → MaxPool` blokus ar
kanāliem 32, 64 un 128 un klasifikācijas galvu 43 klasēm. Labākā konfigurācija
izmanto ROI izgriešanu, BatchNorm, Dropout 0,25 un mērenu augmentāciju.
Horizontālu spoguļošanu nelieto, jo tā mainītu virziena zīmju nozīmi.
Eksperimentu lēmumi balstās tikai uz validācijas kopu.

| Eksperiments | Labākā validācijas accuracy | Lēmums |
|---|---:|---|
| E1 — bāzes CNN | 73,75% | Paturēts |
| E2 — + BatchNorm | 92,39% | Paturēts |
| E3 — + Dropout | 93,52% | Paturēts |
| E4 — + ROI izgriešana | 96,13% | Paturēts |
| E5 — + augmentācija | 96,48% | Gala konfigurācija |

Testa kļūdu matricā biežākās atsevišķās kļūdas bija “Bīstami pagriezieni” →
“Krustojums ar mazāk svarīgu ceļu” (13), “60 km/h” → “80 km/h” (11) un
“Krustojums ar mazāk svarīgu ceļu” → “Sniegs / apledojums” (10). Trīs
pārliecinātākajās kļūdās modeļa pārliecība pārsniedza 99,9%; piemēram,
“100 km/h” tika sajaukta ar “120 km/h”. Pilna analīze ir atskaitē.
