# Game of Life

## 1. Mērķis

Uzbūvēt Konveja šūnu simulāciju ar grafisko saskarni un paša izdomātiem papildinājumiem.

## 2. Simulācijas noteikumi

Katrai šūnai ir 8 kaimiņi. Visas šūnas pāriet uz nākamo paaudzi vienlaikus:

- dzīva šūna ar 2 vai 3 dzīviem kaimiņiem paliek dzīva;
- dzīva šūna ar mazāk nekā 2 vai vairāk nekā 3 dzīviem kaimiņiem mirst;
- tukša šūna ar tieši 3 dzīviem kaimiņiem atdzimst.

## 3. Prasības

- Grafiskā saskarne, kurā redzama simulācijas gaita.
- Paša izdomāti papildinājumi. Idejas: zīmēšana ar peli, krāsas, gatavas figūras, saglabāšana, citi dzimšanas un
  izdzīvošanas noteikumi, režīms vairākiem spēlētājiem.

## 4. Iesniegšana

Ar Pull Request mapi `game-of-life/<vards_uzvards>/` ar programmu. Ja vajadzīgas papildu bibliotēkas, pievieno
`requirements.txt`.
