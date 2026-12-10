# IMDB sentimenta klasifikators — Žans Sulojevs

Modelis pēc filmas atsauksmes teksta nosaka, vai tā ir pozitīva (`1`) vai negatīva (`0`).

**Grafiskā atskaite:** [report/report.html](report/report.html)

## Rezultāts

| Modelis | Accuracy (tests) | F1 (tests) |
|---|---:|---:|
| Bāzes modelis (E1): TF-IDF vārdi + loģistiskā regresija | 87,98 % | 87,99 % |
| **Gala modelis**: vārdi un vārdu pāri, `sublinear_tf`, `min_df=2`, `C=30` | **90,64 %** | **90,64 %** |

ROC AUC gala modelim ir 0,967.

## Faili

| Fails | Nozīme |
|---|---|
| `imdb_sentiment.py` | Attīrīšana, eksperimenti, gala modelis, `results.json`, atskaite |
| `predict.py` | Interaktīvā pārbaude: ieraksti savu atsauksmi un redzi prognozi un pārliecību |
| `report.py` | Grafiki un `report/report.html` |
| `results.json` | Visu eksperimentu skaitļi |
| `worst_errors.json` | 3 testa atsauksmes, kurās modelis kļūdījās ar vislielāko pārliecību |
| `report/` | Atskaite un tās attēli |

Modeļa fails `model.joblib` (8 MB) repozitorijā nav. To izveido `imdb_sentiment.py`.

## Palaišana

```bash
pip install datasets scikit-learn matplotlib pandas pyarrow
python imdb/zans_sulojevs/imdb_sentiment.py    # dažas minūtes
python imdb/zans_sulojevs/predict.py           # interaktīvā pārbaude
python imdb/zans_sulojevs/predict.py "This movie was not good at all."
```

Piemērs:

```
> A wonderful, touching film. I loved every minute of it.
Prognoze: POZITĪVA (pārliecība 99.7 %, P(pozitīva) = 0.997)
Svarīgākie vārdi: wonderful (+2.16), loved (+1.85), touching (+1.32), it (+0.35), minute (-0.29)
```

## Darba gaita

1. **Attīrīšana.** `clean_text` izņem HTML tagus (`<br />`), liekās atstarpes un pārvērš tekstu mazajos burtos.
   Programma sākumā izdrukā 4 nejaušus treniņa ierakstus pirms un pēc attīrīšanas.
2. **Bāzes modelis.** `TfidfVectorizer` + `LogisticRegression`.
3. **Eksperimenti.** Treniņa kopa ir sadalīta: 20 000 atsauksmes treniņam, 5000 validācijai (`random_state=42`).
   Modeli izvēlos pēc validācijas. Testa kopa ir tikai mērījumam.
4. **Gala modelis.** Labākie iestatījumi, treniņš ar visām 25 000 atsauksmēm.

## Eksperimenti

| Nr. | Iestatījumi | Pazīmes | Validācija acc | Tests acc | Tests F1 |
|---|---|---:|---:|---:|---:|
| E0 | Bez attīrīšanas, vārdi (1,1), LogReg | 68 486 | 88,54 % | 87,92 % | 87,94 % |
| E1 | **Bāzes modelis**: attīrīts teksts, vārdi (1,1), LogReg | 68 475 | 88,82 % | 87,98 % | 87,99 % |
| E2 | + bigrammas `ngram_range=(1,2)` | 1 292 705 | 88,96 % | 88,11 % | 88,22 % |
| E3a | (1,2), `max_features=5000` | 5 000 | 88,52 % | 88,47 % | 88,54 % |
| E3b | (1,2), `max_features=20000` | 20 000 | 89,58 % | 89,08 % | 89,13 % |
| E3c | (1,2), `max_features=50000` | 50 000 | 89,58 % | 89,04 % | 89,08 % |
| E4 | (1,2), `min_df=3` | 221 617 | 89,54 % | 88,63 % | 88,69 % |
| E5 | (1,2), `stop_words="english"` | 1 469 081 | 88,24 % | 87,05 % | 87,09 % |
| E6 | (1,2), `MultinomialNB` | 1 292 705 | 88,36 % | 86,45 % | 85,80 % |
| E7 | (1,2), `LinearSVC` | 1 292 705 | 90,54 % | 89,94 % | 89,97 % |
| E8 | (1,2), `sublinear_tf`, `min_df=2`, LogReg `C=30` | 365 659 | 90,94 % | 90,36 % | 90,36 % |
| — | **Gala modelis**: E8 ar visām 25 000 atsauksmēm | 436 587 | – | **90,64 %** | **90,64 %** |

`C` izvēle E8 modelim (validācija): C=1 → 89,74 %, C=3 → 90,48 %, C=10 → 90,88 %, C=30 → 90,94 %, C=100 → 90,84 %.

## Ko rāda eksperimenti

- **Bigrammas (E2)** vienas pašas dod maz (+0,14 procentpunkti testā). Pazīmju kļūst 19 reizes vairāk,
  un ar noklusēto `C=1` modelis retajiem vārdu pāriem dod pārāk mazus svarus.
- **Vārdnīcas izmērs (E3).** 20 000 biežākās pazīmes ir labāk nekā visas 1,3 miljoni ar to pašu `C` (89,08 % pret 88,11 %).
  5000 ir par maz (88,47 %).
- **Stop-vārdi (E5)** rezultātu pasliktina par 1,06 procentpunktiem pret E2. Sarakstā `english` ir “not”, “no”, “never”,
  un bez tiem “not good” kļūst par “good”.
- **Algoritmi.** Naive Bayes (86,45 %) ir vājāks par LogReg (88,11 %) un LinearSVC (89,94 %) ar tām pašām pazīmēm.
- **Pielāgošana (E8).** Lielāks `C` ļauj modelim lietot arī retākus vārdu pārus, un `sublinear_tf` mazina
  vārda atkārtošanas ietekmi. Tas dod lielāko pieaugumu: +2,39 procentpunkti pret bāzes modeli.

## Kļūdu analīze

Trīs testa atsauksmes, kurās modelis kļūdījās ar vislielāko pārliecību (pilns teksts ar iekrāsotiem vārdiem ir atskaites 7. attēlā):

| Testa ieraksts | Īstā klase | Prognoze | Iemesls |
|---|---|---|---|
| 6245 | negatīva | pozitīva, 99,9 % | Teksts filmu un aktierus slavē un iesaka citas labas filmas. Zemais vērtējums tekstā nav redzams. |
| 12061 | negatīva | pozitīva, 99,9 % | Tekstā ir “pure genius”, “brilliant”, “9.5/10”. Visticamāk, kļūdains ir marķējums datu kopā. |
| 20621 | pozitīva | negatīva, 99,9 % | Gandrīz viss teksts kritizē sižetu (“worst part”, “contrived and pointless”), uzslava ir viens teikums. |

No 2340 kļūdām 620 ir ar varbūtību 40–60 %, bet 363 kļūdās modelis bija pārliecināts vairāk nekā par 90 %.

## Atbildes aizstāvēšanai

1. **Kā teksts kļūst par skaitļiem?** `TfidfVectorizer` izveido vārdnīcu no vārdiem un vārdu pāriem.
   Katra atsauksme kļūst par vektoru: katrai pazīmei ir TF (cik bieži tā ir atsauksmē) reiz IDF (cik reta tā ir visās atsauksmēs).
   Loģistiskā regresija sareizina vektoru ar svariem, saskaita un ar sigmoīdu iegūst varbūtību.
2. **Kāpēc parametrs palīdzēja vai traucēja?** Skat. sadaļu “Ko rāda eksperimenti”.
3. **Kāpēc modelis kļūdījās?** Modelis saskaita vārdu svarus un nesaprot teikuma jēgu. Daļa “kļūdu” ir kļūdains marķējums datos.
