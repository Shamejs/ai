# Blackjack bots „Zans”

Autors: Žans Sulojevs. Bots spēlē turnīrā `blackjack/tournament.py` pēc noteikumiem `blackjack/RULES.md`.

## Faili

| Fails | Saturs |
|---|---|
| `bot.py` | Turnīra bots: `BOT_NAME = "Zans"`, `place_bet`, `decide_action`. Izmanto tikai Python standarta bibliotēku. Importējot nekas netiek rēķināts. |
| `test_bot.py` | 49 `unittest` testi botam un simulatoram. |
| `simulate.py` | Simulators bez loga. Tas atkārto turnīra partijas gaitu un mēra bota rezultātu. |
| `README.md` | Šis apraksts. |

## Stratēģija īsumā

1. Bots no `history` saskaita, kuras kārtis kurpē vēl nav redzētas.
2. Katrā gājienā bots aprēķina katras atļautās darbības sagaidāmo vērtību (EV) un izvēlas darbību ar lielāko EV.
3. Pirms partijas bots novērtē nākamās partijas EV. Ja kurpe ir slikta, likme ir 10. Ja kurpe ir laba, likme aug līdz 200.
4. Ja aprēķins neizdodas, bots lieto iebūvētu pamatstratēģijas tabulu. Bots nekad neatgriež darbību, ko karodziņi neatļauj.

## Turnīra noteikumi, kas ietekmē stratēģiju

Šie fakti ir nolasīti no `tournament.py` koda.

- Dīleris velk kārtis līdz 17 un apstājas arī pie „mīkstā” 17 (dūzis un 6).
- Dīleris slēpto kārti atklāj tikai pēc visu botu gājieniem. Pirms tam neviens nepārbauda, vai dīlerim ir Blackjack.
- Ja dīlerim ir Blackjack, bots zaudē visu likmi. Tas attiecas arī uz dubultoto likmi un uz abu dalīto roku likmēm. Tāpēc pret dīlera 10 un dūzi bots riskē mazāk. Pilnā kurpē bots 11 pret 10 nedubulto, 8-8 pret 10 vai dūzi nedala un dūžus pret dūzi nedala.
- `DOUBLE` ir atļauts jebkurām divām kārtīm, arī pēc `SPLIT`, ja pietiek žetonu.
- `SPLIT` ir atļauts vienu reizi. Abas rokas uzreiz saņem otro kārti. Dalīti dūži vairāk kāršu nesaņem. 21 pēc dalīšanas nav Blackjack un maksā 1:1.
- Roka beidzas automātiski, kad tajā ir 21 vai vairāk punktu.
- Ja botam ir Blackjack, turnīrs `decide_action` neizsauc. Blackjack maksā 3:2.
- `history` satur visas atklātās kārtis, arī citu botu kārtis šajā partijā un dīlera atvērto kārti. Dīlera slēptā kārts sarakstā nonāk tikai dīlera gājienā. Pēc pārmaisīšanas saraksts ir tukšs.
- `decks_remaining` ir precīzs skaitlis: kāršu skaits kurpē, dalīts ar 52. Tāpēc `len(history) + 52 * decks_remaining` ir pilnas kurpes lielums. Bots no tā nosaka kavu skaitu.
- Kurpi pārmaisa pirms partijas, ja tajā ir mazāk nekā 52 kārtis (25 % no 208).
- Turnīrs likmi ierobežo intervālā no 10 līdz `min(200, žetoni)`. Ja `place_bet` izmet kļūdu, strādā ilgāk par 0,5 s vai neatgriež `int`, likme ir 10.
- Ja `decide_action` izmet kļūdu, strādā ilgāk par 0,5 s vai atgriež neatļautu darbību, turnīrs piemēro `STAND`.
- Bots ar mazāk nekā 10 žetoniem vairs nespēlē.

## Kā bots izvēlas darbību

**1. Kurpes sastāvs.** Bots sāk ar pilnu kurpi (turnīrā 4 kavas) un atņem visas kārtis no `history`. Paliek 10 skaitļi: dūžu skaits, katras kārts no 2 līdz 9 skaits un desmitnieku (T, J, Q, K) skaits. Dīlera slēptā kārts ir viena no šīm neredzētajām kārtīm. Ja `history` neatbilst kurpei (pārāk daudz kāršu vai nederīgi ieraksti), bots rēķina ar pilnas kurpes sastāvu.

**2. Dīlera rezultāts.** Bots aprēķina varbūtību, ka dīleris beigs ar 17, 18, 19, 20, 21, ar pārsniegumu vai ar Blackjack. Aprēķins lieto turnīra dīlera noteikumu.

**3. Darbību EV.**

- `STAND`: bots salīdzina savus punktus ar dīlera rezultāta varbūtībām.
- `HIT`: bots izskata katru iespējamo nākamo kārti. Pēc tās bots atkal ņem labāko no `STAND` un `HIT` (rekursija). Pie 21 roka beidzas.
- `DOUBLE`: viena kārts, tad `STAND`. Rezultāts ir divkāršs.
- `SPLIT`: divas rokas, katra ar vienu sākuma kārti. Dalītiem dūžiem ir tikai viena papildu kārts. Citām rokām bots ņem labāko no `STAND`, `HIT` un `DOUBLE`.

Dīlera Blackjack ir iekļauts visās vērtībās. `DOUBLE` un `SPLIT` šajā gadījumā zaudē divas likmes.

**4. Tuvinājums.** Pirmo kārti, ko velk bots vai dīleris, aprēķins ņem precīzi no atlikušajām kārtīm. Nākamās kārtis aprēķins velk „ar atlikšanu” no sastāva, kas paliek pēc šīs pirmās kārts. Tāpēc katru stāvokli (punktu summa, mīksta vai cieta roka) aprēķins apstrādā tikai vienu reizi. Tabulas ar šiem stāvokļiem ir aprēķina memoizācija. Tests salīdzina `STAND` vērtību ar pilnu pārlasi bez atlikšanas. Starpība testā ir mazāka par 0,01 likmes.

**5. Rezerves ceļš.** Viss aprēķins ir `try/except` blokā. Ja aprēķins izmet kļūdu, bots lieto pamatstratēģijas tabulu šiem turnīra noteikumiem. Ja arī tabula neizdodas, bots atgriež `STAND`. `DOUBLE` bots atgriež tikai tad, ja `can_double` ir `True`. `SPLIT` bots atgriež tikai tad, ja `can_split` ir `True`.

## Kā bots izvēlas likmi

Pirms partijas bots ar to pašu aprēķinu novērtē nākamās partijas EV vienai likmes vienībai (pārsvaru). Aprēķins iet cauri visām dīlera atvērtajām kārtīm un visām bota sākuma rokām.

Likmju kāpnes:

- Ja novērtētais pārsvars ir 0 % vai mazāks, likme ir 10.
- Ja pārsvars ir no 0 % līdz 1 %, likme aug lineāri no 10 līdz 200.
- Ja pārsvars ir 1 % vai lielāks, likme ir 200.
- Likme nekad nav lielāka par ceturtdaļu no bota žetoniem.

Ceturtdaļas noteikumam ir divi mērķi. Botam vienmēr pietiek žetonu dalīšanai un dubultošanai abās dalītajās rokās. Pēc zaudējumiem likme kļūst mazāka, un bankrota risks samazinās.

Kāpnes ir izvēlētas pēc simulācijas (skatīt 4. tabulu).

## Drošība un laiks

- Katrs izsaukums veic ierobežotu darba apjomu: ne vairāk kā 10 kāršu sastāvi un nelielas tabulas. Aprēķinā nav gadījuma simulāciju un nav ciklu, kuru garums aug kopā ar kāršu skaitu.
- `place_bet` kļūdas gadījumā atgriež 10.
- `decide_action` kļūdas gadījumā lieto tabulu un pēc tam `STAND`.
- Bots nemaina saņemtos sarakstus, neko nedrukā un nelasa failus.

## Simulācijas rezultāti

Skaitļi ir mērīti ar `simulate.py` uz izstrādes datora (Windows 11, Python 3.14). Ja mērījums ir veikts ar palīgskriptu, kas nav šajā mapē, tas ir pateikts pie skaitļa. Noteikumi: 4 kavas, pārmaisīšana pēc 75 % kāršu, likme no 10 līdz 200, sākumā 1000 žetoni, 100 partijas. Mērījumu laikā dators bija aizņemts arī ar citiem procesiem.

Simulators atkārto `tournament.py` partijas gaitu. Tests `test_simulator_gives_the_same_chips_as_the_tournament_code` izspēlē 60 partijas ar īsto turnīra kodu (bez loga) un ar simulatoru. Žetonu skaits pēc katras partijas sakrīt.

### 1. Vidējais rezultāts uz 100 partijām

Komanda: `python simulate.py --sessions 6000 --workers 6`. Pie galda ir 9 spēlētāji, kā īstajā turnīrā: šis bots, pamatstratēģija ar likmi 10, dīlera atdarinātājs ar likmi 10 un 6 pamatstratēģijas spēlētāji, kas aizpilda galdu. Pirms katras partijas spēlētājam atkal ir 1000 žetoni, tāpēc bankrots rezultātu neietekmē. Kopā 600 000 partijas.

| Spēlētājs | Vidēji uz 100 partijām | 95 % ticamības intervāls | Vidējā likme | Rezultāts pret likmju summu |
|---|---:|---:|---:|---:|
| Zans | +60,7 žetoni | no +37,1 līdz +84,3 | 45,2 | +1,34 % |
| Pamatstratēģija, likme 10 | −7,1 žetoni | no −9,9 līdz −4,3 | 10,0 | −0,71 % |
| Dīlera atdarinātājs, likme 10 | −57,5 žetoni | no −59,9 līdz −55,0 | 10,0 | −5,75 % |

Dīlera atdarinātājs velk līdz 17, nedubulto un nedala.

### 2. Īsts turnīrs tajā pašā sastāvā

Tā pati komanda. 6000 turnīri pa 100 partijām, žetoni netiek papildināti.

| Spēlētājs | Vidējie beigu žetoni | 95 % ticamības intervāls | Mediāna | 5 % kvantile | 95 % kvantile | Bankrots |
|---|---:|---:|---:|---:|---:|---:|
| Zans | 1062,0 | no 1041 līdz 1083 | 914 | 34 | 2612 | 4,2 % |
| Pamatstratēģija, likme 10 | 996,3 | no 993 līdz 999 | 1000 | 810 | 1180 | 0,0 % |
| Dīlera atdarinātājs, likme 10 | 942,6 | no 940 līdz 945 | 940 | 785 | 1105 | 0,0 % |

Bankrots nozīmē, ka botam beigās ir mazāk nekā 10 žetoni.

### 3. Turnīrs pret visiem botiem

Simulators ielādē visus `blackjack/*/bot.py` failus tāpat kā turnīrs. Visi boti spēlē no vienas kurpes pret vienu dīlera roku. Sodi ir tādi paši kā turnīrā. Fails `Karlis/MonteCarloBot.py` ir tukšs, un tas nav `bot.py`, tāpēc ne turnīrs, ne simulators to neielādē. Ielādes kļūdu nebija.

Uzvaru daļa ir turnīru daļa, kuros botam beigās ir visvairāk žetonu. Neizšķirta pirmā vieta dalās vienādās daļās.

**3.a. Astoņi boti (bez `zanylegoat`), 6000 turnīri.** Komanda: `python simulate.py --only-field --field 6000 --skip zanylegoat --workers 6`. Bots `zanylegoat` šeit ir izlaists, jo viens tā izsaukums ilgst vidēji ap 0,15 s. Ar to 6000 turnīri prasītu daudzas stundas.

| Bots | Vidējie beigu žetoni | 95 % ticamības intervāls | Mediāna | Bankrots | Uzvaru daļa |
|---|---:|---:|---:|---:|---:|
| AnceBlackCountBot | 1018,9 | no 1007 līdz 1031 | 1015 | 3,2 % | 14,3 % |
| Arturs | 1024,7 | no 1006 līdz 1044 | 1005 | 17,1 % | 21,9 % |
| klavs_bot | 993,6 | no 991 līdz 997 | 995 | 0,0 % | 6,4 % |
| Half Smart bot | 1005,2 | no 998 līdz 1012 | 1000 | 0,1 % | 6,5 % |
| YOLO-17 bot | 471,5 | no 445 līdz 498 | 0 | 77,5 % | 13,0 % |
| Undine | 1012,0 | no 1006 līdz 1018 | 1010 | 0,0 % | 6,2 % |
| Valters | 998,7 | no 995 līdz 1003 | 1000 | 0,0 % | 4,9 % |
| **Zans** | **1064,0** | no 1042 līdz 1085 | 939 | 4,8 % | **26,7 %** |

Uzvaru daļas 95 % intervāls botam Zans ir no 25,6 % līdz 27,8 %. Nevienam botam nebija kļūdu un noilgumu.

**3.b. Visi deviņi boti, 120 turnīri.** Komanda: `python simulate.py --only-field --field 120 --threads --workers 3`. Katrs izsaukums notiek atsevišķā pavedienā ar 0,5 s limitu, tieši kā turnīrā.

| Bots | Vidējie beigu žetoni | 95 % ticamības intervāls | Mediāna | Bankrots | Uzvaru daļa |
|---|---:|---:|---:|---:|---:|
| AnceBlackCountBot | 1003,2 | no 923 līdz 1083 | 1035 | 2,5 % | 11,7 % |
| Arturs | 1098,1 | no 966 līdz 1230 | 1110 | 11,7 % | 22,5 % |
| klavs_bot | 994,0 | no 976 līdz 1012 | 1010 | 0,0 % | 3,3 % |
| Half Smart bot | 1032,8 | no 989 līdz 1076 | 1045 | 0,0 % | 5,8 % |
| YOLO-17 bot | 645,8 | no 433 līdz 859 | 0 | 70,0 % | 15,0 % |
| Undine | 1056,6 | no 1015 līdz 1098 | 1065 | 0,0 % | 5,0 % |
| Valters | 998,4 | no 971 līdz 1026 | 1005 | 0,0 % | 0,8 % |
| **Zans** | **1187,7** | no 1031 līdz 1344 | 1102 | 1,7 % | **33,3 %** |
| zanylegoat | 991,0 | no 970 līdz 1012 | 983 | 0,0 % | 2,5 % |

Šī izlase ir maza. Uzvaru daļas 95 % intervāls botam Zans ir apmēram no 25 % līdz 42 %. Tas saskan ar 3.a mērījumu.

Bots `zanylegoat` šajā mērījumā pārsniedza laika limitu 1290 reizes no 27 832 izsaukumiem un saņēma sodus. Mērījumā vienlaikus strādāja trīs procesi uz aizņemta datora, tāpēc īstā turnīrā šis skaits var būt mazāks. Pārējiem botiem kļūdu un noilgumu nebija.

### 4. Likmju kāpņu salīdzinājums

Komanda: `python simulate.py --only-study --ramp-study 12000 --skip zanylegoat --workers 6`.

Metode: bota vietā pie galda sēž zonde. Zonde spēlē ar bota gājieniem un vienmēr liek likmi 10. Katrā partijā zonde pieraksta novērtēto pārsvaru un rezultātu uz vienu likmes vienību. Pārējie 7 boti spēlē īstu turnīru. Pēc tam simulators katras kāpnes izspēlē uz tām pašām 1 200 000 partijām. Mainās tikai likme, tāpēc kāpnes var salīdzināt precīzāk nekā atsevišķos mērījumos.

Metodes pieņēmums: dubultošanai un dalīšanai vienmēr pietiek žetonu. Ar dalītāju 4 vai lielāku tas ir spēkā gandrīz vienmēr. Ar dalītāju 2 un 3 rezultāts tabulā ir nedaudz labāks nekā īstā spēlē.

Kāpnes apraksta trīs skaitļi:

- „no”: pārsvars, līdz kuram likme ir 10.
- „līdz”: pārsvars, no kura likme ir 200.
- „dalītājs”: likme nav lielāka par žetoniem, dalītiem ar šo skaitli.

| Kāpnes (no / līdz / dalītājs) | Vidējie beigu žetoni | 95 % ticamības intervāls | Mediāna | Bankrots | Beigās zem 500 | Uzvaru daļa | Vidējā likme |
|---|---:|---:|---:|---:|---:|---:|---:|
| vienmēr 10 | 998,5 | no 997 līdz 1001 | 1000 | 0,0 % | 0,0 % | 6,0 % | 10,0 |
| 0 % / 3 % / 4 | 1047,4 | no 1037 līdz 1058 | 1018 | 1,4 % | 19,9 % | 20,4 % | 28,8 |
| 0 % / 2 % / 4 | 1054,3 | no 1042 līdz 1067 | 1001 | 2,5 % | 26,4 % | 23,6 % | 33,9 |
| **0 % / 1 % / 4 (bots)** | **1061,6** | no 1046 līdz 1077 | 927 | 4,6 % | 34,6 % | 26,5 % | 41,3 |
| 0 % / 0,5 % / 4 | 1062,8 | no 1046 līdz 1080 | 846 | 6,4 % | 39,4 % | 27,3 % | 46,2 |
| 0 % / 0,01 % / 4 | 1064,6 | no 1046 līdz 1083 | 720 | 8,3 % | 43,5 % | 27,8 % | 52,0 |
| −0,3 % / 0,7 % / 4 | 1063,8 | no 1047 līdz 1081 | 868 | 7,5 % | 39,0 % | 27,6 % | 49,1 |
| 0 % / 1 % / 8 | 1044,7 | no 1033 līdz 1057 | 888 | 0,1 % | 21,5 % | 19,7 % | 34,5 |
| 0 % / 1 % / 6 | 1054,8 | no 1041 līdz 1069 | 860 | 0,7 % | 29,3 % | 23,2 % | 38,2 |
| 0 % / 1 % / 3 | 1062,1 | no 1047 līdz 1078 | 978 | 10,0 % | 34,6 % | 27,5 % | 42,7 |
| 0 % / 1 % / 2 | 1062,7 | no 1047 līdz 1079 | 1006 | 18,5 % | 33,5 % | 28,1 % | 44,6 |

Bota kāpnēm tiešais mērījums (3.a tabula) dod 1064,0 žetonus, 4,8 % bankrotu un 26,7 % uzvaru. Tas saskan ar šīs tabulas rindu.

Tas pats mērījums rāda vēl trīs faktus:

- Novērtētais pārsvars pirms partijas vidēji ir −0,44 %.
- Īstais vidējais rezultāts ar nemainīgu likmi ir −0,15 % no likmes (95 % intervāls ±0,20 %).
- Novērtējums ir pozitīvs 28,9 % partiju.

### 5. Laiks vienam izsaukumam

Limits ir 0,5 s. Mērķis bija sliktākais gadījums zem 0,1 s.

| Mērījums | Bota izsaukumi | Vidējais laiks | Lielākais laiks |
|---|---:|---:|---:|
| Simulators, viens process, 8 boti, 100 turnīri | 23 699 | 0,80 ms | 7,7 ms |
| Īstais turnīra kods ar pavedieniem (bez loga), visi 9 boti, 4 turnīri | 997 | 0,84 ms | 3,4 ms |
| Simulators ar `--threads`, visi 9 boti, 45 turnīri, 3 procesi vienlaikus | 10 649 | 3,18 ms | 93,0 ms |
| Simulators, 600 turnīri, 6 procesi vienlaikus | 140 999 | 1,73 ms | 73,6 ms |
| Simulators, 600 turnīri, 11 procesi vienlaikus | 141 728 | 3,22 ms | 162,2 ms |

Komandas pirmajai, trešajai, ceturtajai un piektajai rindai:

```
python simulate.py --only-field --field 100 --skip zanylegoat --workers 1
python simulate.py --only-field --field 45 --threads --workers 3 --seed 77
python simulate.py --workers 6
python simulate.py --workers 11
```

Secinājums: vienā procesā, kā īstajā turnīrā, lielākais laiks ir zem 10 ms. Mērķis 0,1 s ir sasniegts arī ar 3 un 6 procesiem vienlaikus. Ar 11 procesiem uz 12 kodolu datora, kas jau bija aizņemts, lielākais laiks bija 162 ms. Tas pārsniedz mērķi, bet ne 0,5 s limitu. Šādā mērījumā operētājsistēma procesu uz laiku aptur, un tas skar jebkuru botu.

Otrā rinda ir mērīta ar palīgskriptu, kas nav šajā mapē. Skripts izsauc `tournament.py` partiju kodu bez loga, tāpat kā tests `test_simulator_gives_the_same_chips_as_the_tournament_code`.

Trešā rinda ir slodzes tests. Tajā bots `zanylegoat` pārsniedza limitu 252 reizes, un tā pavedieni turpināja strādāt fonā. Pārējo ātro botu lielākais laiks šajā mērījumā bija no 57 līdz 250 ms. Tātad šādas aizkaves rada dators un citu botu pavedieni, nevis šī bota aprēķins. Trešās rindas turnīros Zans uzvarēja 9 no 45 turnīriem (20,0 %). Kopā ar 3.b mērījumu tas ir 49 no 165 turnīriem (29,7 %).

Botam Zans nebija kļūdu vai noilgumu nevienā mērījumā, kurā simulators skaita sodus (kopā ap 2,9 miljoniem izsaukumu). Atsevišķā pārbaudē ar palīgskriptu (300 turnīri, 71 140 izsaukumi) EV aprēķins ne reizi neizmeta kļūdu, tātad rezerves tabula netika lietota.

**Piezīme par versijām.** 1.–3. mērījums ir veikts ar agrāku aprēķina versiju, kas bija apmēram divas reizes lēnāka. Pēc tam aprēķins tika paātrināts: tas vairs nerēķina tabulu daļas, kuras nav vajadzīgas. Abas versijas tika salīdzinātas uz 1200 pārsvara novērtējumiem, 6296 darbību vērtību kopām un 3148 lēmumiem. Visas vērtības sakrita precīzi, tāpēc žetonu rezultāti nemainās. Ar agrāko versiju lielākie izmērītie laiki bija 187 ms (1.–2. mērījums, 6 procesi uz aizņemta datora), 146 ms (3.a mērījums) un 421 ms (3.b mērījums, pavedieni un lēnais bots). Tie pārsniedz 0,1 s mērķi, bet ne 0,5 s limitu. 3.b mērījumā arī vienkāršāko botu lielākais laiks bija 240–300 ms.

## Kā palaist

Visas komandas izpilda mapē `blackjack/zans_sulojevs`.

```
python -m unittest -v test_bot
python simulate.py
python simulate.py --sessions 6000 --workers 6
python simulate.py --only-field --field 6000 --skip zanylegoat --workers 6
python simulate.py --only-field --field 120 --threads --workers 3
python simulate.py --only-study --ramp-study 12000 --skip zanylegoat --workers 6
python simulate.py --help
```

- Pirmā komanda izpilda testus (dažas sekundes).
- `python simulate.py` bez parametriem veic ātru mērījumu ar 600 sesijām (apmēram 1,5 minūtes). Tas izdrukā 1. un 2. tabulu. Ar 600 sesijām šī bota ticamības intervāls ir plats: apmēram ±75 žetoni uz 100 partijām.
- `--field N` pievieno N turnīrus pret visiem botiem no `blackjack/*/bot.py`.
- `--skip MAPE` izlaiž bota mapi. Bots `zanylegoat` ir lēns, tāpēc lielos mērījumos tas ir izlaists.
- `--threads` izsauc botus atsevišķā pavedienā ar 0,5 s limitu, tieši kā turnīrs.
- `--ramp-study N` salīdzina likmju kāpnes.
- `--workers N` nosaka paralēlo procesu skaitu. Noklusējums ir puse no procesora kodoliem.
- `--seed` maina gadījuma skaitļu sēklu. Žetonu rezultāti atkārtojas ar to pašu sēklu un to pašu procesu skaitu. Laiki neatkārtojas. Ar `--threads` un lēnu botu neatkārtojas arī žetoni, jo noilgumi ir atkarīgi no laika.

Turnīru ar logu palaiž no repozitorija saknes ar `python blackjack/tournament.py`. Turnīrs botu atrod pats.

## Kompromiss starp vidējo rezultātu un bankrota risku

Skaitļi ir no 4. tabulas.

- Visas kāpnes, kas ceļ likmi pie pozitīva pārsvara, dod līdzīgu vidējo rezultātu: no 1045 līdz 1065 žetoniem. Galvenā atšķirība ir risks.
- Stāvākas kāpnes (likme 200 jau pie ļoti maza pārsvara) dod par 3 žetoniem lielāku vidējo rezultātu un par 1,3 procentpunktiem lielāku uzvaru daļu. Bankrota risks pieaug no 4,6 % līdz 8,3 %. Šī vidējā rezultāta starpība ir daudz mazāka par ticamības intervālu.
- Lēzenākas kāpnes (likme 200 tikai pie 2 % vai 3 % pārsvara) samazina bankrota risku līdz 2,5 % vai 1,4 %. Vidējais rezultāts krītas par 7 vai 14 žetoniem. Uzvaru daļa krītas par 3 vai 6 procentpunktiem.
- Mazāks dalītājs (3 vai 2) vidējo rezultātu nemaina, bet bankrota risks ir 10 % vai 18,5 %.
- Lielāks dalītājs (6 vai 8) bankrotu gandrīz izslēdz. Tas atņem 7 vai 17 žetonus un 3 vai 7 procentpunktus uzvaru daļas.
- Nemainīga likme 10 ir visdrošākā. Ar to bots vidēji nedaudz zaudē un uzvar tikai 6 % turnīru.

Izvēlētās kāpnes (0 % / 1 % / dalītājs 4) ir kompromiss. Vidējais rezultāts ir 3 žetonu attālumā no labākā. Bankrota risks ir zem 5 %. Uzvaru daļa ir 26–27 %.

Cena par to ir liela izkliede. Mediāna ir ap 930 žetoniem, tātad vairāk nekā pusē turnīru bots beidz ar mazāk nekā 1000 žetoniem. Apmēram 35 % turnīru bots beidz ar mazāk nekā 500 žetoniem. Vidējo rezultātu virs 1000 veido retāki turnīri ar lielu laimestu: 5 % turnīru bots beidz ar vairāk nekā 2600 žetoniem.

Ja mērķis ir stabils rezultāts, nevis pirmā vieta, failā `bot.py` var mainīt `EDGE_HIGH = 0.03` vai `BANKROLL_DIVISOR = 8`.

## Zināmās vājās vietas

- **Liela izkliede.** Likmju kāpnes palielina vidējo rezultātu, bet mediāna ir zem 1000 žetoniem. Apmēram 4–5 % turnīru bots beidz ar mazāk nekā 10 žetoniem.
- **Spēles ieguvums ir mazs.** Lielākā daļa ieguvuma nāk no likmes lieluma, nevis no gājieniem. Ar nemainīgu likmi bota spēle dod −0,15 % ± 0,20 % no likmes (4. mērījums). Pamatstratēģija dod −0,71 % ± 0,28 % (1. mērījums). Tie ir divi atsevišķi mērījumi. Pāru mērījumā ar palīgskriptu, kas nav šajā mapē (12 000 turnīri, vienas un tās pašas kārtis), bota spēle bija par 0,19 ± 0,22 procentpunktiem labāka. Tātad ieguvums no gājieniem ir dažas desmitdaļas procenta, un tas nav droši izmērīts.
- **Hi-Lo skaitīšana der gandrīz tikpat labi.** Tajā pašā palīgmērījumā likme pēc Hi-Lo patiesā skaita (likme 200 no skaita +1, dalītājs 4) deva 1057 žetonus un 27,5 % uzvaru. Likme pēc EV novērtējuma (likme 200 virs 0 %, dalītājs 4) deva 1053 žetonus un 27,1 % uzvaru. Starpība ir mērījuma kļūdas robežās. EV novērtējums likmei nav pierādīti labāks par Hi-Lo.
- **Pārsvara novērtējums ir piesardzīgs.** Novērtējums pirms partijas vidēji ir par aptuveni 0,3 procentpunktiem zemāks par īsto rezultātu (4. mērījums). Viens iemesls: novērtējums neņem vērā kārtis, ko citi boti atklās pirms šī bota gājiena.
- **Tuvinājums „ar atlikšanu”.** Pēc pirmās kārts aprēķins nemaina sastāvu. Kļūda aug, kad kurpē ir maz kāršu.
- **Dalītās rokas.** Aprēķins abas dalītās rokas vērtē neatkarīgi.
- **Atmiņa starp izsaukumiem.** Kavu skaitu, žetonus un likmi bots atceras no `place_bet`. Ja `place_bet` nav izsaukts vai neizdodas, bots lieto pēdējo zināmo kavu skaitu (sākumā 4) un pieņem, ka pēc dalīšanas var dubultot.
- **Bots nezina turnīra stāvokli.** Bots nezina partijas numuru un citu botu žetonus. Tāpēc bots turnīra beigās nemaina taktiku.
- **Cilvēks dīlera vietā.** Aprēķins pieņem automātisko dīleri. Ja dīleri vada cilvēks un apstājas agrāk, varbūtības vairs neatbilst.
- **Laiks ir atkarīgs no datora.** Limits ir sienas pulksteņa laiks. Ja dators ir pārslogots vai cita bota pavediens pēc noilguma turpina strādāt, jebkura bota izsaukums var aizkavēties (5. mērījums).
- **Citi pretinieki.** Uzvaru daļa ir mērīta pret šī repozitorija botiem. Pret citiem botiem tā būs cita.
- **Nav pārbaudīts.** Kods nav palaists ar Python 3.10–3.13 (pārbaudīta tikai sintakse ar 3.10 gramatiku). Kods nav palaists Linux vai macOS vidē. Turnīra logs nav atvērts, pārbaudīta ir tikai partiju loģika bez loga. Citi kavu skaiti un citi jaukšanas sliekšņi simulācijā nav mērīti.
