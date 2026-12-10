# Ceļa zīmju atpazīšana (GTSRB) — Zane Goldmane

Paša būvēts konvolūcijas neironu tīkls (PyTorch), kas attēlā atpazīst vienu no 43 ceļa zīmju klasēm.

**Atskaite ar grafikiem:** [report/report.html](report/report.html)

## Palaišana

```bash
pip install torch numpy pandas pillow matplotlib scikit-learn
python "signs/Zane Goldmane/live.py"
python "signs/Zane Goldmane/train.py"
python "signs/Zane Goldmane/evaluate.py"
```

`live.py` parāda ātru treniņu, neizmantojot testa kopu. `train.py` veic pilnu treniņu un saglabā
`best_model.pt` tikai lokāli. `evaluate.py` izmanto testu vienu reizi gala vērtējumam un ģenerē
`report/report.html` kopā ar attēliem.

## Attēlu glabāšana

Pilnā datu kopa tiek saglabāta lokāli mapē `signs/data/gtsrb/`. Pirmajā palaišanas reizē tā tiek lejupielādēta
un sagatavota; nākamajās reizēs tiek ielādēta no diska. `live.py` pārveidotos 32×32 attēlus saglabā
`signs/data/zane_cache/` un atkārtoti izmanto nākamajos palaidienos. Abas mapes ir Git ignorētas.

## Faili

| Fails | Nozīme |
|---|---|
| `live.py` | Grafiskā vide tiešraidē |
| `train.py` | Pilnais treniņš, eksperimenti un treniņa līknes |
| `evaluate.py` | Testa accuracy, macro F1, kļūdas un HTML atskaite |
| `signs.py` | Attēlu ielāde, CNN, augmentācija un treniņa cikls |
| `charts.py` | Grafiku stilizēšana un līkņu zīmēšana |
| `ui_kit.py` | Grafiskās vides loga komponenti |
| `report/` | Ģenerētā HTML atskaite un PNG attēli |

Visi nejaušie procesi izmanto `seed=42`. Treniņa un validācijas sadalījums notiek pa zīmju sērijām ar
`split_train_val`, lai viena fiziskā zīme nenonāktu abās kopās.
