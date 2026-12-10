# Ceļa zīmju atpazīšana — mans projekts

PyTorch CNN GTSRB 43 ceļa zīmju klasēm. Projekts veidojas pēc šī repozitorija noteikumiem: treniņš un validācija tiek dalīti pa fotogrāfēšanas sērijām; testa kopa tiek izmantota tikai gala novērtējumā.

**Atskaite:** [report/report.html](report/report.html)

## Uzstādīšana

No repozitorija saknes:

```powershell
pip install pandas pillow numpy matplotlib scikit-learn torch
python signs/load_data.py
```

## Palaišana

```powershell
# Grafiskā tiešraides demonstrācija (bez testa kopas)
python signs/mans_projekts/live.py

# Pilni eksperimenti un gala modeļa saglabāšana
python signs/mans_projekts/train.py

# Gala novērtējums testa kopā un HTML atskaites izveide
python signs/mans_projekts/evaluate.py
```

## Eksperimenti

Skripts `train.py` salīdzina trīs variantus:

1. Vienkāršs bāzes CNN.
2. CNN ar BatchNorm.
3. CNN ar BatchNorm un Dropout.

Labākais variants tiek trenēts 18 epohas un saglabāts failā `model.pt`. Svari un dati netiek glabāti repozitorijā.

## Rezultāti

Pēc `train.py` un `evaluate.py` palaišanas šeit papildini testa accuracy, macro F1 un kļūdu analīzi.

## Reproducējamība

- datu dalīšanai un modeļa inicializācijai tiek izmantots `seed=42`;
- spoguļošanas augmentācija netiek izmantota, jo virziena ceļa zīmes var mainīt nozīmi;
- modeļa hiperparametri un izvēle tiek balstīta uz validācijas kopu, nevis testa kopu.
