# IMDb sentimenta klasifikators — Klāvs

Modelis pēc angļu valodas filmu atsauksmes nosaka pozitīvu (`1`) vai negatīvu
(`0`) sentimentu.

## Palaišana

No repozitorija saknes:

```powershell
python -m pip install -r imdb/Klavs/requirements.txt
python imdb/Klavs/sentiment.py
python imdb/Klavs/predict.py
```

Pirmajā palaišanas reizē `imdb/load_data.py` lejupielādē IMDb datu kopu un
saglabā lokālu kopiju. Dati un apmācītais `model.joblib` netiek iekļauti Git.
Pēc apmācības interaktīvajā programmā var ievadīt savu atsauksmi vai nodot to
komandrindā:

```powershell
python imdb/Klavs/predict.py "This movie was not good at all."
```

Prognozē redzama klase, pārliecība un ietekmīgākie vārdi/frāzes.

## Darba gaita

1. Tiek apskatītas 4 nejaušas treniņa atsauksmes pirms un pēc attīrīšanas.
2. 25 000 treniņa piemēri tiek sadalīti stratificēti: 20 000 apmācībai un
   5 000 validācijai.
3. Validācijā salīdzina TF–IDF unigrammas/bigrammas, vārdnīcas izmēru,
   `min_df`, angļu stop-vārdus, Naive Bayes un LinearSVC. Atsevišķi izvēlas
   loģistiskās regresijas `C` parametru.
4. Labāko loģistiskās regresijas konfigurāciju pārmāca uz visiem 25 000
   treniņa piemēriem un vienreiz novērtē uz atsevišķās 25 000 piemēru testa
   kopas. Eksperimentu izvēlei testa kopa netiek lietota.
5. Tiek izveidota grafiskā atskaite un atlasītas trīs pārliecinātākās kļūdainās
   testa prognozes ar to ietekmīgākajiem vārdiem/frāzēm.

## Rezultāti

Gala modelis sasniedza **90,60% accuracy** un **90,59% F1** uz atsevišķās
25 000 piemēru testa kopas. Validācijā labākā loģistiskās regresijas
konfigurācija bija bigrammas ar `sublinear_tf=True`, `min_df=2` un `C=30`.

| Eksperiments | Validācijas accuracy | Validācijas F1 |
|---|---:|---:|
| Bāze — unigrammas | 88,76% | 88,89% |
| + bigrammas | 88,94% | 89,07% |
| 20 000 pazīmes | 89,58% | 89,66% |
| `min_df=3` | 89,54% | 89,62% |
| Angļu stop-vārdi | 88,24% | 88,44% |
| Naive Bayes | 88,36% | 88,06% |
| LinearSVC | 90,56% | 90,63% |
| Pielāgota loģistiskā regresija | **90,94%** | **90,99%** |

Bigrammas palīdz iemācīties tādas frāzes kā “not good”, bet vienas pašas
uzlaboja bāzi tikai nedaudz. `max_features=20000` deva labāku rezultātu nekā
neierobežots vārdu krājums ar noklusēto `C`. Angļu stop-vārdu filtrs
pasliktināja rezultātu, jo izņem arī sentimentam svarīgo “not”. Lielāks
`C=30` kopā ar `sublinear_tf` palīdzēja izmantot retākas pazīmes, neļaujot
biežiem vārdiem dominēt.

## Kļūdu analīze

Trīs pārliecinātākās kļūdainās prognozes ir saglabātas `worst_errors.json` un
parādītas [grafiskajā atskaitē](report/report.html).

* **Atsauksme 12061:** negatīvs marķējums, bet modelis ar 99,95% pārliecību
  paredzēja pozitīvu. Tekstā ir “pure genius”, “brilliant”, “favorite” un
  vērtējums “9.5/10”; marķējums, iespējams, ir kļūdains.
* **Atsauksme 6245:** negatīvs marķējums, pozitīva prognoze ar 99,94%
  pārliecību. Teksts daudz slavē aktierus, filmas un ieteikumus, lai gan
  atsauksmes noslēgums par filmu ir jauktāks. Vārdu biežumu modelis uztvēra
  pozitīvos signālus, bet vājāk uztvēra kopējo kontekstu.
* **Atsauksme 20621:** pozitīvs marķējums, negatīva prognoze ar 99,90%
  pārliecību. “worst”, “pointless” un “unfortunately” ir izteikti negatīvi
  vārdi, kas nosver prognozi, lai gan atsauksme piemin arī filmas humoru un
  Laurel un Hardy.

`results.json` glabā mērījumus; `report/report.html` ietver svarīgāko pazīmju
diagrammu, testa kļūdu matricu, validācijas eksperimentus, pārliecības un ROC/PR
grafikus. Automātiskās pārbaudes palaiž ar `python imdb/Klavs/test_sentiment.py`.
