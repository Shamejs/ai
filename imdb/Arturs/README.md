# IMDB sentimenta klasifikators

No repozitorija saknes:

```powershell
python -m pip install -r "imdb\Arturs\requirements.txt"
python "imdb\Arturs\imdb_sentiment.py"
python "imdb\Arturs\imdb_sentiment.py" --interactive
python -m unittest discover -s "imdb\Arturs" -p test_imdb_sentiment.py -v
```

Pirmajā palaišanas reizē `load_data.py` lejupielādē publisko IMDB kopu un kešo
25 000 treniņa un 25 000 testa atsauksmju failā `data/imdb.parquet`. Datu un modeļa
faili ir ignorēti Git; tos nepievieno repozitorijam.

Treniņš salīdzina unigramu bāzes modeli, bigrammas, vārdnīcas izmēru, angļu
stop-vārdus un Naive Bayes pret Logistic Regression. Eksperimenti izvēlas variantu
pēc stratificētas validācijas kopas; oficiālā testa kopa tiek izmantota gala bāzes
un izvēlētā modeļa novērtēšanai. Atskaite, grafiki un rezultāti tiek saglabāti
`report/`; modelis, ko izmanto `--interactive`, — `models/`.

## Rezultāti (seed=42)

Eksperimentu tabulā ir stratificētā validācijas kopa. Labākais Logistic Regression
variants pēc F1 tika atkārtoti apmācīts visos 25 000 treniņa piemēros un tikai tad
novērtēts uz atsevišķajiem 25 000 testa piemēriem.

| Eksperiments | Accuracy | F1 |
|---|---:|---:|
| Bāze: unigram, 5 000 pazīmes | 0.8920 | 0.8929 |
| Bigrammas, 20 000 pazīmes | 0.9016 | 0.9022 |
| Bigrammas, 50 000 pazīmes | **0.9048** | **0.9054** |
| Bigrammas + angļu stop-vārdi | 0.8956 | 0.8969 |
| Multinomial Naive Bayes | 0.8720 | 0.8725 |

Oficiālajā testa kopā bāzes modeļa accuracy/F1 ir **0.8808/0.8806**; gala
modeļa — **0.8998/0.8998** (precision 0.8996, recall 0.9000, ROC-AUC 0.9640).
Gala kļūdu matricā rindas ir patiesās klases `[0, 1]`, kolonnas — prognozes:
`[[11245, 1255], [1250, 11250]]`.

## Aizstāvēšana

1. **Kā teksts kļūst par skaitļiem?** `TfidfVectorizer` veido vārdu un blakus
   vārdu pāru (n-grammu) vārdnīcu. Katram tekstam tas piešķir retinātu skaitļu
   vektoru: biežāk lietotiem vārdiem ir lielāks term frequency, bet visā kopā
   bieži sastopamiem vārdiem mazāks inverse document frequency.
2. **Kāpēc mainījās rezultāts?** Bigrammas spēj iemācīties īsas frāzes, piemēram,
   nolieguma savienojumus; 20k pazīmju variants F1 uzlaboja no 0.8929 līdz 0.9022,
   bet 50k — līdz 0.9054. Stop-vārdu modelim F1 kritās līdz 0.8969; angļu
   stop-vārdu saraksts izņem arī `not`, `no` un `never`. Naive Bayes sasniedza
   F1 0.8725, zemāk par Logistic Regression, jo tā vienkāršā neatkarīgo pazīmju
   pieņēmuma dēļ sliktāk izmanto pazīmju kombinācijas.
3. **Kāpēc modelis kļūdījās?** Pārliecinātākās kļūdas un ietekmīgākie termini ir
   [atskaites kļūdu analīzē](report/report.html). Piemēram, testa ID 6245
   prognozēts kā pozitīvs ar 99.5% pārliecību, galvenokārt pozitīvu vārdu svaru
   dēļ, lai gan patiesā etiķete ir negatīva. TF-IDF neizprot pilnu kontekstu,
   ironiju, sarkasmu vai nolieguma tvērumu, tāpēc augsta pārliecība negarantē
   pareizu interpretāciju.

Atskaite ietver pazīmju svarus, kļūdu matricu, Accuracy/F1 salīdzinājumu,
pārliecības histogrammu, ROC un Precision–Recall līknes, kļūdaino piemēru
pārliecinošākos gadījumus un atsauksmes garuma analīzi. Kļūdu analīzē tiek
saglabāti tikai testu indeksu ID un modelim nozīmīgie termini, nevis pilns
atsauksmju teksts.

Logistiskās regresijas koeficienti norāda, kādi TF-IDF vārdi vai n-grammas
ietekmē prognozi. Tie neapliecina cēloņsakarību; sarkasms, nolieguma tvērums un
sižeta konteksts joprojām var novest pie pārliecinātas kļūdas.
