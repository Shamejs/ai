# 5. praktiskais darbs: ceļa zīmju atpazīšana (GTSRB)

## 1. Mērķis

Uztrenēt konvolūcijas neironu tīklu (CNN), kas attēlā atpazīst vienu no **43** Vācijas ceļa zīmju klasēm.
Datu kopa: GTSRB (*German Traffic Sign Recognition Benchmark*).

Mērķa precizitāte testa kopā: **vismaz 95 %**.

## 2. Dati

### Lejupielāde

Datu ielāde ir failā `load_data.py` (bibliotēkas: `pandas`, `pillow`). Pirmajā reizē tas lejupielādē ap 365 MB un
izpako attēlus mapē `signs/data/gtsrb/`. Tas aizņem dažas minūtes un ap 400 MB diskā. Pēc tam lasa tikai no diska.

Trenēšanai vēl vajadzēs neironu tīklu bibliotēku (PyTorch vai Keras), `matplotlib` un `scikit-learn`.

### Lietošana savā kodā

`signs/<tavs_vārds>/train.py`:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from load_data import CLASS_NAMES, DATA_DIR, get_gtsrb_data, split_train_val
from PIL import Image

train_df, test_df = get_gtsrb_data()
train_df, val_df = split_train_val(train_df)      # seed=42

row = train_df.iloc[0]
image = Image.open(DATA_DIR / row["Path"])
print(CLASS_NAMES[row["ClassId"]], image.size)
```

### Kolonnas (`Train.csv`, `Test.csv`)

| Kolonna | Tips | Apraksts |
|---|---|---|
| `Width`, `Height` | int | Attēla izmērs pikseļos. Tas ir mainīgs: 25–266 px. |
| `Roi.X1`, `Roi.Y1` | int | Zīmes rāmīša (*Region of Interest*) augšējais kreisais stūris. |
| `Roi.X2`, `Roi.Y2` | int | Zīmes rāmīša apakšējais labais stūris. Noder, ja grib izgriezt zīmi bez fona. |
| `ClassId` | int, 0–42 | Klases numurs, piemēram, 14 = STOP. Nosaukumi ir sarakstā `CLASS_NAMES`. |
| `Path` | str | Attēla ceļš, piemēram, `Train/14/00014_00000_00001.png`. |

### Kas par datiem jāzina

- **Apjoms:** 39 209 treniņa un 12 630 testa attēli.
- **Klases nav līdzsvarotas:** treniņā klasē ir no 210 līdz 2250 attēliem.
- **Attēli ir sērijās:** katra fiziskā zīme ir nofotografēta ap 30 reižu pēc kārtas. Ja treniņu un validāciju dala
  nejauši pa attēliem, gandrīz vienādi kadri nonāk abās pusēs un validācijas precizitāte ir maldīgi augsta.
  Tāpēc lieto `split_train_val`, kas dala pa sērijām.
- **torchvision kopa atšķiras:** `torchvision.datasets.GTSRB` treniņa daļā ir mazāk attēlu (26 640).
  Lai rezultāti būtu salīdzināmi, visi lieto `load_data.py`.

## 3. Noteikumi

1. **Testa kopa ir tikai gala vērtējumam.** Modeli, epohu skaitu un citus parametrus izvēlas pēc validācijas kopas.
2. **Reproducējamība:** visur `seed=42` / `random_state=42` — datu dalīšanā, modeļa inicializācijā un augmentācijā.
3. **Git:** datus (`data/`) un svarus (`*.pt`, `*.keras`) repozitorijā neliek. Tie jau ir `.gitignore` failā.
   Atskaiti (`report.html` un tās `.png` attēlus) liek.
4. **Savs modelis:** vismaz viens CNN jāuzbūvē un jāuztrenē no nulles. Gatavu, iepriekš trenētu tīklu drīkst
   izmantot tikai salīdzinājumam.

## 4. Darba gaita

1. **Izpēte.** Parādi dažus attēlus no katras klases un klašu lieluma diagrammu.
2. **Sagatavošana.** Pārveido attēlus vienādā izmērā (piemēram, 32×32) un normalizē. Pēc izvēles izgriez zīmi pēc `Roi`.
3. **Bāzes modelis.** Neliels CNN ar 2–3 `Conv2D` slāņiem. Pieraksti validācijas precizitāti.
4. **Eksperimenti.** Izmēģini vismaz **3 uzlabojumus** un salīdzini tos tabulā. Piemēram: augmentācija, *Dropout*,
   *BatchNorm*, klašu svari, `Roi` izgriešana, cits attēla izmērs.
   Uzmanību: spoguļošana dažām zīmēm maina nozīmi ("pa labi" kļūst par "pa kreisi").
5. **Gala vērtējums.** Labāko modeli pārbaudi testa kopā: *Accuracy* un *macro F1*.
6. **Kļūdu analīze.** Atrodi 3 testa attēlus, kuros modelis kļūdījās ar vislielāko pārliecību, un paskaidro, kāpēc.

**Darbam ir divas atsevišķas daļas: vispirms grafiskā vide, pēc tam analītika.**

**A. Grafiskā vide (`live.py`).** **To palaiž bez slēdžiem, un uzreiz atveras logs, kurā redzams, kā modelis mācās:**

```bash
python signs/<tavs_vārds>/live.py
```

- **Logs treniņa laikā pats atjaunojas. Tajā redzama *loss* un validācijas precizitātes līkne, epohas numurs un vismaz
  9 validācijas zīmes ar modeļa minējumu un pārliecību (zaļš rāmītis — pareizi, sarkans — kļūda).**
- **Tas ir ātrs paraugs, kas pabeidz darbu 1–2 minūtēs: katrs 8. treniņa attēls (`train_df.iloc[::8]`) un dažas epohas.
  Neņem pirmos N attēlus, jo dati ir sakārtoti pa klasēm.**
- **Testa kopu šeit nelieto, un šos skaitļus eksperimentu tabulā neliek.**

**B. Analītika (`train.py` un `evaluate.py`).** **Pilnais treniņš ar visiem datiem un eksperimentiem, tad gala vērtējums
testa kopā un `report.html`. Palaiž atsevišķi, kad grafiskajā vidē redzams, ka modelis mācās.**

## 5. Vizuālās atskaites

| Atskaite | Kas jāparāda |
|---|---|
| **Treniņa līknes** | Treniņa un validācijas *loss* un *accuracy*. Atjaunojas katras epohas beigās. Jāatzīmē, kur sākas pārmācīšanās (*overfitting*). |
| **Zīmju minēšanas režģis** | 3×3 vai 4×4 testa zīmes, arī izplūdušas, tumšas un slīpas. Zaļš rāmītis — pareizi, sarkans — kļūda. Apakšā modeļa pārliecība, piemēram, `80 km/h: 94 %, 60 km/h: 4 %`. |
| **Kļūdu matrica** | 43×43 *heatmap*. Nosauc biežāk jauktās "dvīņu zīmes". |
| **Filtru redze** | Viena zīme un blakus 6–8 melnbalti attēli (*feature maps*) no pirmā `Conv2D` slāņa. Apraksti, uz ko reaģē daži no filtriem. |

Visi grafiki jāapkopo vienā HTML failā `signs/<tavs_vārds>/report/report.html`:

- failu izveido programma (`evaluate.py`), nevis ar roku;
- katram grafikam ir numurs, virsraksts un 1–2 teikumu secinājums;
- sākumā ir satura rādītājs ar saitēm uz katru grafiku, un tekstā uz grafikiem atsaucas pēc numura
  (piemēram, "skat. 3. att.");
- attēli ir tajā pašā mapē, un HTML tos ielādē ar relatīvu ceļu (`<img src="confusion_matrix.png">`),
  lai atskaite atvērtos arī citā datorā;
- `README.md` ir saite uz `report/report.html`.

## 6. Iesniegšana

Iesniedz ar Pull Request mapi `signs/<tavs_vārds>/`:

```
signs/<tavs_vārds>/
    README.md      eksperimentu tabula, testa rezultāts, kļūdu analīze, saite uz atskaiti
    live.py        grafiskā vide: ātrs treniņš tiešraidē
    train.py       trenē modeli, saglabā svarus un treniņa līknes
    evaluate.py    novērtē testa kopā un izveido report.html
    report/        report.html un tās attēli
```

Svaru repozitorijā nav, tāpēc pēc `train.py` un `evaluate.py` palaišanas jāiegūst līdzīgs rezultāts.

## 7. Aizstāvēšana

Students parāda strādājošu programmu un grafikus un atbild uz jautājumiem:

1. Ko dara konvolūcijas slānis, un ko redzi savās *feature maps*?
2. Kurā epohā sākās pārmācīšanās, un kā to mazināji?
3. Kāpēc treniņu un validāciju nedrīkst dalīt nejauši pa attēliem?
4. Kuras zīmes modelis jauc visbiežāk, un kāpēc?
5. Kāpēc ar *accuracy* vien nepietiek, ja klases nav līdzsvarotas?
