# IMDB: filmu atsauksmju sentimenta klasifikators (NLP)

## 1. Projekta mērķis
Uzbūvēt mašīnmācīšanās modeli, kas pēc filmas atsauksmes teksta angļu valodā automātiski nosaka skatītāja noskaņojumu (**sentimentu**):
* **`1`** — pozitīva atsauksme (vērtējums $\ge 7/10$)
* **`0`** — negatīva atsauksme (vērtējums $\le 4/10$)

Uzdevums ir veidots pēc **"Code-to-Theory"** pieejas: vispirms uzbūvē strādājošu bāzes modeli, eksperimentē ar tā uzlabošanu un tikai pēc tam analizē, kā un kāpēc kods pieņem konkrētos lēmumus.

---

## 2. Kā iegūt un sagatavot IMDB datu kopu

Datu kopā ir **50 000** atsauksmju (25 000 treniņam un 25 000 testēšanai) ar divām kolonnām: `text` un `label`.

### Nepieciešamās bibliotēkas
```bash
pip install datasets scikit-learn matplotlib seaborn pandas pyarrow
```

### Datu ielāde Python kodā
```python
# Pirmajā reizē lejupielādē datu kopu, pēc tam lasa no diska
from load_data import get_imdb_data

train_texts, train_labels, test_texts, test_labels = get_imdb_data()
```

> **Svarīgi par Git:** Datu kopa nav jāiekļauj GitHub repozitorijā — `load_data.py` to saglabā failā `imdb/data/imdb.parquet`, ko Git ignorē. Ja tava programma ir apakšmapē, pirms importa pievieno mapi `imdb` ceļam `sys.path`.

---

## 3. Kas jāizdara (Darba gaita)

### 1. solis: Teksta attīrīšana (*Preprocessing*)
* Izpētīt 3–5 nejaušus treniņa ierakstus.
* Attīrīt tekstu no liekiem HTML tagiem (piem., `<br /><br />`), liekām atstarpēm un pielāgot burtu reģistru.

### 2. solis: Bāzes modeļa (*Baseline*) izveide
* Pārveidot tekstus skaitļu vektoros, izmantojot `TfidfVectorizer` vai `CountVectorizer` (no `scikit-learn`).
* Uztrenēt pirmo klasifikācijas modeli (piem., `LogisticRegression`, `MultinomialNB` vai `LinearSVC`).
* Izmērīt sākotnējo precizitāti (*Accuracy* un *F1-score*) uz testa kopas (`test_texts`).

### 3. solis: Modeļa uzlabošana un eksperimenti
Izmēģināt vismaz **3 dažādus uzlabojumus** un fiksēt, kā mainās precizitāte (mērķis: **> 88–90%**):
* **Vārdu savienojumi (*N-grams*):** salīdzināt `ngram_range=(1, 1)` pret `ngram_range=(1, 2)` (piem., lai atšķirtu `"good"` no `"not good"`).
* **Vārdnīcas izmērs un retie vārdi:** eksperimentēt ar `max_features` (piem., `5000`, `20000`, `50000`) un `min_df`.
* **Stop-vārdi (*Stopwords*):** pārbaudīt, vai `stop_words="english"` uzlabo vai pasliktina rezultātu (uzmanību: vārdi `"not"`, `"no"`, `"never"` ir kritiski svarīgi sentimentam!).
* **Algoritmu salīdzinājums:** salīdzināt vismaz divus dažādus klasifikatorus (piem., *Naive Bayes* pret *Logistic Regression*).

### 4. solis: Interaktīvā pārbaude un kļūdu analīze
* Izveidot konsoles vai vienkāršu testa funkciju, kurā var ierakstīt savu izdomātu atsauksmi angļu valodā un redzēt modeļa prognozi un pārliecības procentu (`predict_proba`).
* Atrast **3 testa atsauksmes**, kurās modelis kļūdījās ar vislielāko pārliecību, un izskaidrot kļūdas iemeslu (piem., sarkasms, ironija, šausmu filmas apraksts).

---

## 4. Grafiskās atskaites prasības

Lai darba gaita un rezultāti būtu uzskatāmi, programmai ir jāģenerē un jāsaglabā (vai jāparāda uz ekrāna) grafiskā atskaite.

### A. Minimālās obligātās prasības (Must-Have)
1. **Top vārdu svaru diagramma (*Feature Importance*):**
   * Horizontāla stabiņu diagramma (`matplotlib`), kur vienā pusē (zaļā krāsā) attēloti **15 vārdi / frāzes**, kas visspēcīgāk norāda uz **pozitīvu** atsauksmi, bet otrā pusē (sarkanā krāsā) — **15 vārdi / frāzes**, kas visspēcīgāk norāda uz **negatīvu** atsauksmi.
2. **Kļūdu matrica (*Confusion Matrix*):**
   * 2×2 vizuāla tabula (`ConfusionMatrixDisplay` vai `seaborn.heatmap`), kas parāda, cik pozitīvās un negatīvās atsauksmes ir atpazītas pareizi (*True Positives*, *True Negatives*) un cik sajauktas vietām (*False Positives*, *False Negatives*).
3. **Eksperimentu salīdzinājuma grafiks:**
   * Stabiņu diagramma, kas vizuāli parāda precizitātes (*Accuracy / F1*) pieaugumu starp tavām versijām (piem., *Baseline* $\rightarrow$ *+Bigrams* $\rightarrow$ *Tuned Model*).

---

### B. Paplašinātās vizualizācijas idejas (Papildu punktiem / dziļākai analīzei)
Ja vēlies padarīt atskaiti vēl iespaidīgāku un informatīvāku:
* **Teksta "rentgens" (*HTML Word Highlighting*):**
  * Automātiski uzģenerēt nelielu `.html` failu ar 3–5 testa atsauksmēm, kur katrs vārds ir iekrāsots zaļā vai sarkanā tonī atbilstoši tā svaram modelī (jo lielāks svars, jo spilgtāka krāsa). Tas uzskatāmi parāda, *kāpēc* modelis pieņēma konkrēto lēmumu.
* **Modeļa pārliecības sadalījums (*Confidence Histogram*):**
  * Histogramma ar prognozētajām varbūtībām (`0.0` līdz `1.0`), atsevišķi iekrāsojot pareizās un kļūdainās prognozes (parāda, vai modelis kļūdās tikai "šaubīgajos" 45–55% gadījumos, vai arī ir pārliecināts par kļūdām).
* **ROC līkne un Precision-Recall līkne:**
  * Klasiskas mašīnmācīšanās diagnostikas līknes dažādu klasifikācijas sliekšņu analīzei.
* **Vārdu mākonis (*WordCloud*):**
  * Divi atsevišķi vārdu mākoņi (`wordcloud` bibliotēka) — viens pozitīvajām, otrs negatīvajām atsauksmēm (pēc stop-vārdu attīrīšanas).
* **Atsauksmes garuma ietekmes grafiks:**
  * Analīze par to, vai garākas atsauksmes biežāk ir negatīvas nekā īsās, un vai modelis vienādi labi tiek galā gan ar 2 teikumu, gan ar 500 vārdu garām atsauksmēm.

---

## 5. Iesniegšana
Ar Pull Request mapi `imdb/<vards_uzvards>/` ar programmu un grafisko atskaiti.

---

## 6. Aizstāvēšanas kritēriji
Darba aizstāvēšanā students demonstrē strādājošu programmu, parāda uzģenerētos grafikus un atbild uz jautājumiem par savu kodu:
1. Kā teksts kodā tiek pārvērsts skaitļos?
2. Kāpēc konkrētais parametrs (piem., `ngram_range` vai `max_features`) uzlaboja vai pasliktināja precizitāti?
3. Kāpēc modelis kļūdījās dažos no piemēriem?