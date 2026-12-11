# Ceļa zīmju atpazīšana — Karlis

Paša no nulles veidots PyTorch CNN atpazīst GTSRB 43 klases.

**Atskaite un vizualizācijas:** [report/report.html](report/report.html)

## Palaišana

No repozitorija saknes:

```powershell
pip install pandas pillow numpy matplotlib scikit-learn torch
python signs/load_data.py
python signs/Karlis/live.py
python signs/Karlis/train.py
python signs/Karlis/evaluate.py
```

`live.py` uzreiz atver logu un trenē ātro paraugu uz katra astotā treniņa un validācijas
attēla. Tas neizmanto testa kopu. `train.py` izveido validācijas kopu pa fotografēšanas
sērijām, salīdzina četrus modeļus un saglabā labāko gala modeli. Tikai `evaluate.py`
izmanto testa kopu gala accuracy, macro F1 un kļūdu analīzei.

### Tiešsaistes modeļa aplikācija

`live.py` izmanto modernizētu darbvirsmas interfeisu ar epohas progresa joslu,
validācijas metriku kartītēm, 3×3 zīmju režģi un atsevišķām loss/accuracy līknēm.
Zaļš rāmītis norāda pareizu prognozi, bet sarkans — kļūdainu prognozi.

## Reproducējamība un modelis

Python, NumPy un PyTorch izmanto `seed=42`; treniņa/validācijas dalīšana ir ar `seed=42`.
Spoguļošana netiek izmantota, jo tā var mainīt virziena zīmes nozīmi. Attēli tiek
samazināti līdz 32×32 un normalizēti ar treniņa kopas RGB vidējo un standartnovirzi.
Klašu sadalījuma un apmācības līkņu grafiki ir atskaitē.

## Rezultāti pēc palaišanas

Katrs variants tiek trenēts piecas epoho un salīdzināts pēc labākās validācijas
accuracy. Gala modelim tiek trenētas 18 epoho, un tiek paturēti labākās validācijas
epohas svari. `evaluate.py` atjauno tālāk esošo rezultātu sadaļu.

<!-- GENERATED_RESULTS_START -->
**Testa accuracy:** 98.65%  
**Testa macro F1:** 0.9795  
**Validācijas accuracy:** 98.68% (labākā epoha 18)  
**Mērķis ≥95%:** sasniegts

| Variants | Izmaiņa | Validācijas accuracy | Lēmums |
|---|---|---:|---|
| E1 | 3 Conv2D slāņi, pilns attēls 32×32 | 86.69% | salīdzināts |
| E2 | normalizācija pēc katra konvolūcijas slāņa | 95.63% | salīdzināts |
| E3 | Dropout 0,35 pilnībā savienotajā slānī | 96.81% | salīdzināts |
| E4 | izmanto zīmes reģionu, nevis visu fonu | 97.77% | izvēlēts |

Biežāk sajauktās testa klases:

| Īstā klase | Prognoze | Attēli |
|---|---|---:|
| 60 km/h | 80 km/h | 13 |
| Apdzīšanas aizlieguma beigas | Apdzīt aizliegts | 11 |
| 80 km/h beigas | 80 km/h | 9 |
| Taisni vai pa labi | Apbraukt pa labi | 8 |
| 120 km/h | 80 km/h | 7 |

Trīs pārliecinātākās kļūdas:

| Īstā klase | Prognoze | Pārliecība | Iespējamais skaidrojums |
|---|---|---:|---|
| 50 km/h | 30 km/h | 100.0% | Attēls ir tumšs; attēls ir salīdzinoši izplūdis; līdzīgas apaļās ātruma ierobežojuma zīmes atšķiras ar cipariem. |
| Citas briesmas | Luksofors | 100.0% | Zīmē ir mazs simbols vai detaļa, ko samazināšana līdz 32×32 var aizsegt. |
| 100 km/h | 120 km/h | 99.9% | Attēls ir tumšs; attēls ir salīdzinoši izplūdis; līdzīgas apaļās ātruma ierobežojuma zīmes atšķiras ar cipariem. |
<!-- GENERATED_RESULTS_END -->

Svari (`*.pt`) un lejupielādētie dati repozitorijā netiek likti.

## Aizstāvēšana

- Konvolūcijas filtrs slīd pa lokāliem attēla apgabaliem un reaģē uz malām, krāsu
  pārejām vai formām. Pirmā slāņa aktivācijas redzamas atskaites 7. attēlā.
- Pārmācīšanās redzama, kad treniņa loss turpina krist, bet validācijas loss vairs
  neuzlabojas; atskaitē šis punkts ir atzīmēts ar vertikālu svītru.
- Validācija tiek dalīta pa fotografēšanas sērijām, jo gandrīz identisku kadru
  ievietošana abās kopās radītu maldinošu novērtējumu.
- Sajauktās klases un kļūdu matrica ir atskaites 6. attēlā.
- Macro F1 papildina accuracy, jo katrai klasei ir vienāds svars arī tad, ja
  klašu attēlu skaits ir ļoti atšķirīgs.
