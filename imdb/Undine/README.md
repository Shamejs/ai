# Undines IMDb sentimenta klasifikators

## Palaišana

No repozitorija saknes:

```powershell
python -m pip install -r imdb/Undine/requirements.txt
python imdb/Undine/classifier.py
```

Pirmā palaišana lejupielādē IMDb datu kopu un saglabā `imdb/data/imdb.parquet`.
Pēc apmācības:

```powershell
python imdb/Undine/classifier.py predict "This movie was not good at all."
python imdb/Undine/classifier.py interactive
python -m unittest imdb/Undine/test_classifier.py
```

## Ieviešana

Programma attīra HTML tagus, atstarpes un burtu reģistru, izmanto TF-IDF un
salīdzina unigrammas, bigrammas, `max_features`, stop-vārdus, loģistisko
regresiju un Naive Bayes validācijas kopā. Labākais modeļa variants tiek pārmācīts
uz visu treniņa kopu un novērtēts atsevišķi uz testa kopas.

Atskaitei tiek saglabāti `output/experiments.png`,
`output/confusion_matrix.png`, `output/feature_importance.png`,
`output/confidence.png`, `output/diagnostics.png`, `output/report.html` un
`output/top_errors.html`. Saglabātais modelis ir `model.joblib`.

## GUI lietotne

Pirmo reizi apmācību un grafikus veido ar:

```powershell
python imdb/Undine/classifier.py
```

Pēc tam atver grafisko lietotni:

```powershell
python imdb/Undine/app.py
```

Lietotnē var ievadīt savu atsauksmi, redzēt pozitīvās/negatīvās varbūtības,
ietekmīgākās TF-IDF pazīmes, testa rezultātus, eksperimentu tabulu un saglabātos
grafikus. Atsevišķi HTML pogas atver grafisko atskaiti un lielākās kļūdas.

Lietotne izskatās IMDb stilā: tumšs dizains, zeltaini elementi un atsevišķs
filmas nosaukuma lauks. Ievadot atsauksmi, lietotne parāda pozitīvās/negatīvās
varbūtības, pārliecību, vērtējumu skalā no 1 līdz 10 un gan TF-IDF, gan
konteksta signālus (negācijas, kontrasta vārdi, frāžu nozīmi un pēdējā teikuma
svaru). Konteksta korekcija papildina, bet neaizstāj mašīnmācīšanās modeli.

Atsauksmes tagad tiek novērtētas teikumu līmenī: katram teikumam tiek aprēķināta
atsevišķa prognoze, pēdējā teikuma un kontrasta klauzulu svaru palielināta,
un negācijas, sarkasma, kā arī tieši norādīts 1–10 vērtējums tiek ņemts vērā.
Rezultāts kombinē TF-IDF modeli ar konteksta signāliem.

Poga "Saglabāt atsauksmi" saglabā filmas nosaukumu, atsauksmi, modeli noteikto
klasi, pārliecību un vērtējumu failā `saved_reviews.json`. Poga
"Saglabātās atsauksmes" atver atsevišķu logu, kur ieraksti ir apskatāmi tabulas
veidā un detaļās.
