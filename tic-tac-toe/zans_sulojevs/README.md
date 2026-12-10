# Zans — bots spēlei "pieci rindā" (15 × 15, Swap2 atklātne)

Autors: Žans Sulojevs. Bota nosaukums turnīrā: `Zans`.

Bots izmanto tikai Python standarta bibliotēku. Tas darbojas ar Python 3.10 un jaunākām versijām.

## Faili

| Fails | Saturs |
|---|---|
| `bot.py` | Bots: `BOT_NAME`, `get_move`, `swap2_propose`, `swap2_respond`, `swap2_final_choice` |
| `test_bot.py` | 27 `unittest` testi |
| `arena.py` | Mači pret pārējiem botiem bez loga |
| `README.md` | Šis apraksts |

## Kā bots izvēlas gājienu

### 1. Laukuma kopija un līnijas

Bots nekad nemaina saņemto `board`. Tas pārraksta laukumu savā sarakstā ar 225 skaitļiem.

Katra rinda, kolonna un diagonāle ir viens vesels skaitlis. Katra rūtiņa tajā aizņem 2 bitus: tukša, `X`, `O` vai mala. Tāpēc bots var ātri nolasīt 9 rūtiņu logu ap jebkuru rūtiņu.

### 2. Rakstu vērtēšana

Katrai tukšai rūtiņai un katram no 4 virzieniem bots uzdod vienu jautājumu: "Kas rodas šajā līnijā, ja spēlētājs šeit noliek figūru?" Atbildi dod tabula pēc 9 rūtiņu loga.

| Raksts | Nozīme |
|---|---|
| Piecinieks | 5 vai vairāk figūras pēc kārtas, uzvara |
| Atvērts četrinieks | Četrinieks ar 2 vai vairāk uzvaras rūtiņām |
| Četrinieks | Četrinieks ar 1 uzvaras rūtiņu |
| Atvērts trijnieks | Trijnieks, kas var kļūt par atvērtu četrinieku |
| Slēgts trijnieks | Trijnieks, kas var kļūt tikai par četrinieku |
| Atvērts un slēgts divnieks | Vājāki raksti, kas dod pozīcijas vērtību |

Tabulu bots neraksta ar roku. Maza rekursīva funkcija izrēķina katru logu: tā pārbauda, cik nākamo figūru vajag līdz pieciniekam un cik ceļu uz to ved. Rezultātus bots saglabā, tāpēc katru logu tas rēķina vienu reizi.

Rūtiņas vērtība ir 4 virzienu summa. Vērtība ir sadalīta bitu laukos: piecinieki, atvērti četrinieki, četrinieki, atvērti trijnieki un mazie raksti. Tāpēc viena funkcija `max` uzreiz parāda, vai spēlētājam ir uzvaras gājiens, četrinieka gājiens vai dakša.

Pēc katra gājiena bots atjauno tikai rūtiņas, kas atrodas līdz 4 soļu attālumā uz 4 līnijām. Tas ir ne vairāk kā 32 rūtiņas.

### 3. Gājiena izvēles secība

1. Ja botam ir piecinieka gājiens, bots uzvar.
2. Ja pretiniekam ir piecinieka gājiens, bots to bloķē.
3. Ja botam ir atvērta četrinieka vai dubulta četrinieka gājiens, bots to izdara.
4. Bots meklē uzvaru ar nepārtrauktiem četriniekiem (VCF): katrs bota gājiens ir četrinieks, un pretiniekam ir tikai viena atbilde.
5. Citādi bots sāk alfa-beta meklēšanu.

### 4. Meklēšana

- Meklēšana ir negamax alfa-beta ar iteratīvu padziļināšanu: dziļums 1, 2, 3 un tālāk, līdz beidzas laiks.
- Saknē bots apskata 14 labākos kandidātus, kokā 9. Kandidātus kārto pēc rūtiņu vērtībām abiem spēlētājiem.
- Atbilde uz četrinieku ir vienīgais gājiens, un tā nesamazina dziļumu. Tāpēc bots redz garas piespiedu virknes.
- Ja pretinieks draud ar atvērtu četrinieku, bots apskata tikai blokus un savus četriniekus.
- Dakšas bots atpazīst uzreiz: 4+4, 4+3 un 3+3 ir uzvara, ja pretiniekam nav neviena četrinieka gājiena.
- Pirmajos divos koka līmeņos bots papildus pārbauda VCF abām pusēm. Tā bots neielaiž gājienu, pēc kura pretinieks uzvar ar četriniekiem.
- Transpozīciju tabula (Zobrist jaucējkods) glabā jau apskatītās pozīcijas. Vēlie kandidāti vispirms saņem seklāku meklēšanu.

### 5. Pozīcijas novērtējums

Lapas pozīcijā bots saskaita visu tukšo rūtiņu vērtības katram spēlētājam.

`vērtība = 2 × (gājiena veicēja summa) − (pretinieka summa)`

Gājiena veicēju bots skaita divreiz, jo viņš savas iespējas izmanto pirmais. Šo svaru es izvēlējos ar testa mačiem: ar svaru 2 bots uzvarēja 55 no 80 partijām pret versiju ar svaru 1,25.

### 6. Laiks un drošība

- Noteikumu limits ir 1,0 s vienam izsaukumam. Bota budžets ir 0,45 s gājienam un 0,40 s Swap2 lēmumam.
- Bots pārbauda pulksteni katrā meklēšanas mezglā. Kad laiks beidzas, bots atdod labāko gājienu no pēdējās pabeigtās iterācijas.
- Viss `get_move` kods ir `try` blokā. Ja rodas kļūda vai rezultāts nav legāls, bots atdod vienkāršu legālu gājienu blakus esošām figūrām.
- Modulī nav `input()` un nav `print()`. Importējot moduli, nekas netiek palaists: tabulas bots uzbūvē pirmajā izsaukumā (dažas milisekundes).

## Swap2 lēmumi

### `swap2_propose`

Bots nejauši izvēlas vienu no 4 formām un nejauši to apgriež vai pagriež. Visās formās divi `X` stāv uz vienas diagonāles ar tukšu rūtiņu starp tiem, un `O` stāv 3 līdz 4 rūtiņas tālāk. Piemērs: `X (7, 6)`, `X (5, 8)`, `O (6, 3)`.

Formas es izvēlējos ar mačiem ar iepriekš noteiktām krāsām. No 12 kandidātiem es paturēju 4 formas. Ar tām bots pret 4 stiprākajiem botiem uzvarēja 36 no 40 partijām: 19 no 20 ar `X` un 17 no 20 ar `O`. Tāpēc pretinieka krāsas izvēle botam maz kaitē.

### `swap2_respond`

Bots meklē 0,40 s no `O` puses, jo nākamo gājienu veic `O`.

- Ja vērtība ir vismaz 22000, bots atbild `TAKE_O`.
- Citādi bots atbild `TAKE_X`.

Slieksnis nav 0, jo novērtējums gājiena veicēju skaita divreiz. Slieksni es noteicu ar 44 atklātnēm un 3 paša bota partijām katrā. Ja divi `X` stāv tuvu centram un tuvu viens otram, parasti uzvar `X`. Ja `X` figūras ir tālu viena no otras, labāka krāsa ir `O`.

`PLACE_TWO` bots neizmanto. Šī darbība atdod krāsas izvēli pretiniekam. Ja bots pats izvēlas labāko krāsu pēc sava novērtējuma, rezultāts nekad nav sliktāks.

### `swap2_final_choice`

Tas pats noteikums: `"O"`, ja vērtība no `O` puses ir vismaz 22000, citādi `"X"`.

## Kā palaist testus

No mapes `tic-tac-toe/zans_sulojevs`:

```powershell
python -m unittest test_bot -v
```

Testi pārbauda:

- legālu gājienu 40 nejaušās pozīcijās, uz tukša laukuma un uz gandrīz pilna laukuma,
- tūlītēju uzvaru un tūlītēja zaudējuma bloku visos 4 virzienos,
- atvērta trijnieka bloku, atvērta četrinieka un dakšas izveidi,
- to, ka ieejas `board` paliek nemainīts,
- to, ka katrs izsaukums ir īsāks par 0,9 s,
- visu Swap2 atbilžu formātu,
- to, ka imports un izsaukumi neko nedrukā.

## Kā palaist mačus un turnīru

Mači bez loga pret visiem botiem, kurus turnīrs ielādē:

```powershell
python arena.py --games 10 --jobs 5
```

`arena.py` izmanto `main.py` funkciju `play_match`. Tāpēc Swap2 gaita un 1,0 s limits ir īstie. Skripts parāda uzvaras, neizšķirtus un zaudējumus pret katru pretinieku un lielāko bota izsaukuma laiku. Ar `--only "Zane G,Test4"` var izvēlēties pretiniekus pēc mapes nosaukuma.

Pilns turnīrs no mapes `tic-tac-toe`:

```powershell
python main.py --cli   # konsolē
python main.py         # ar logu
```

Ja konsole nevar izdrukāt latviešu burtus, pirms `--cli` palaišanas izpildi `$env:PYTHONIOENCODING = "utf-8"`.

## Rezultāti

Mērījums: `python arena.py --games 10 --jobs 5`, divas reizes. Kopā 160 partijas ar īsto Swap2 gaitu un īsto 1,0 s limitu. Pret katru pretinieku bots spēlēja 10 partijas kā 1. spēlētājs un 10 kā 2. spēlētājs. Dators mērījuma laikā bija noslogots ar citiem procesiem.

| Pretinieks | Mape | Kā 1. spēlētājs (U-N-Z) | Kā 2. spēlētājs (U-N-Z) | Kopā (U-N-Z) |
|---|---|---|---|---|
| GrandmasterAI v1 | `Test1` | 10-0-0 | 9-0-1 | 19-0-1 |
| GreedyAI 2 | `Test2` | 10-0-0 | 10-0-0 | 20-0-0 |
| IQ 1 | `Test3` | 10-0-0 | 10-0-0 | 20-0-0 |
| GrandmasterAI v4 | `Test4` | 9-0-1 | 10-0-0 | 19-0-1 |
| Strategiskais Zirneklis | `Undine` | 10-0-0 | 10-0-0 | 20-0-0 |
| zanythegreat | `Zane G` | 8-0-2 | 10-0-0 | 18-0-2 |
| Peteris Punins | `peteris_punins` | 10-0-0 | 9-0-1 | 19-0-1 |
| Klāvs Top 1 (v2) | `studenti/klavs_barons-kaupa` | 10-0-0 | 10-0-0 | 20-0-0 |
| **Kopā** | | 77-0-3 | 78-0-2 | **155-0-5** |

- Tehnisku zaudējumu (laiks, kļūda, nelegāls gājiens) nebija nevienam botam.
- Lielākais laiks bota funkcijas iekšpusē: 0,461 s.
- Lielākais laiks, ko vienam bota gājienam izmērīja turnīra kods: 0,636 s. Šajā laikā ietilpst arī laukuma kopēšana un pavediena palaišana uz noslogota datora.
- Mape `klavs` turnīrā nepiedalās: tās `bot.py` nav četru obligāto funkciju, un `main.py` to izlaiž.

## Zināmās vājās vietas

- Bots ir rakstīts tīrā Python, tāpēc meklēšanas dziļums ir mazs: parasti 3 līdz 7 pusgājieni 0,45 sekundēs.
- Ar `O` bots spēlē vājāk nekā ar `X`. Garu uzbrukumu ar trijniekiem bots redz tikai meklēšanas dziļumā.
- Novērtējums stipri atkarīgs no tā, kurš veic gājienu. Tāpēc vērtība svārstās starp pāra un nepāra dziļumu.
- Krāsas izvēles slieksnis ir noteikts ar nelielu partiju skaitu. Vidējās pozīcijās izvēle var būt nepareiza.
- Kandidātu skaits ir ierobežots (14 saknē, 9 kokā). Kluss gājiens ārpus šī saraksta paliek neapskatīts.
- Laiku es mērīju tikai uz viena datora. Uz daudz lēnāka datora rezerve līdz 1,0 s ir mazāka.
