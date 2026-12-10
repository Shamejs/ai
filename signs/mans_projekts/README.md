# Ceļa zīmju atpazīšana — mans projekts

Paša veidots PyTorch CNN GTSRB 43 ceļa zīmju klasēm.

**Atskaite:** [report/report.html](report/report.html)

## Uzstādīšana

No repozitorija saknes:

```powershell
pip install pandas pillow numpy matplotlib scikit-learn torch
python signs/load_data.py
```

## Palaišana

```powershell
python signs/mans_projekts/live.py
python signs/mans_projekts/train.py
python signs/mans_projekts/evaluate.py
```

- `live.py` atver tiešraides logu un neizmanto testa kopu.
- `train.py` salīdzina trīs CNN variantus validācijas kopā un saglabā labāko modeli `model.pt`.
- `evaluate.py` novērtē modeli testa kopā, aprēķina accuracy un macro F1 un izveido `report/report.html`.

## Reproducējamība

Treniņu/validāciju dala pa fotogrāfēšanas sērijām; visur tiek izmantots `seed=42`. Dati un modeļa svari nav iekļauti repozitorijā.
