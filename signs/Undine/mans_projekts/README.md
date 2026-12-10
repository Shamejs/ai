# Ceļa zīmju atpazīšana — mans projekts

PyTorch CNN GTSRB 43 ceļa zīmju klasēm.

**Pilnā atskaite:** [report/report.html](report/report.html)

## Uzstādīšana

No repozitorija saknes:

```powershell
pip install pandas pillow numpy matplotlib scikit-learn torch
python signs/load_data.py
```

## Palaišana

```powershell
# Grafiskā tiešraides demonstrācija
python signs/Undine/mans_projekts/live.py

# Pilni eksperimenti un gala modeļa saglabāšana
python signs/Undine/mans_projekts/train.py

# Testa novērtējums un pilnās HTML atskaites izveide
python signs/Undine/mans_projekts/evaluate.py
```

Atskaite satur klasēs piemērus, klašu izplatījumu, treniņa līknes, eksperimentu salīdzinājumu, testa minējumu režģi, kļūdu matricu, pirmā Conv2D slāņa filtrus un trīs pārliecinātākās kļūdas.

## Reproducējamība

- datu dalīšana notiek pa fotografēšanas sērijām;
- visur tiek izmantots `seed=42`;
- testa kopa tiek izmantota tikai `evaluate.py` gala vērtējumam;
- dati un modeļa svari repozitorijā netiek glabāti.
