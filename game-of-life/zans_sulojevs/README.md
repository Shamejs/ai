# Dzīvības spēle (Game of Life) — Žans Sulojevs

Konveja šūnu automāts ar grafisko saskarni. Programma izmanto tikai Python standarta bibliotēku (Tkinter),
tāpēc `requirements.txt` nav vajadzīgs.

## Palaišana

Vajadzīgs Python 3.10 vai jaunāks.

```
cd game-of-life/zans_sulojevs
python game_of_life.py
```

Pēc palaišanas laukumā jau ir dažas figūras. Nospied „Palaist” vai atstarpes taustiņu.

## Vadība

| Darbība | Kā to izdarīt |
|---|---|
| Palaist vai apturēt simulāciju | poga „Palaist” / „Pauze” vai atstarpes taustiņš |
| Viens solis | poga „Solis”, taustiņš `N` vai bultiņa pa labi |
| Aizpildīt laukumu nejauši | poga „Nejauši” vai taustiņš `F` |
| Notīrīt laukumu | poga „Notīrīt”, taustiņš `C` vai `Delete` |
| Zīmēt šūnas | kreisā peles poga, var vilkt |
| Dzēst šūnas | labā peles poga, var vilkt (vai rīks „Dzēst” un kreisā poga) |
| Novietot gatavu figūru | izvēlies figūru sarakstā un klikšķini uz laukuma |
| Pagriezt vai spoguļot figūru | pogas „Pagriezt” un „Spoguļot”, taustiņi `R` un `M` |
| Mainīt rīku | taustiņi `1` (zīmēt), `2` (dzēst), `3` (figūra) |
| Mainīt ātrumu | slīdnis „Ātrums” vai taustiņi `+` un `-` |
| Mainīt tēmu | poga „Gaišā tēma” / „Tumšā tēma” vai taustiņš `T` |
| Saglabāt un atvērt laukumu | pogas „Saglabāt” un „Atvērt”, `Ctrl+S` un `Ctrl+O` |

Labās puses paneļa sadaļas atver un aizver ar klikšķi uz sadaļas nosaukuma. Paneli var ritināt ar peles ritenīti.

## Paša papildinājumi

1. **Zīmēšana ar peli.** Šūnas var zīmēt un dzēst, arī velkot peli. Ātra vilkšana neatstāj tukšumus līnijā.
2. **Krāsa pēc vecuma.** Jauna šūna ir viskontrastainākā, ar vecumu tā kļūst violeta un pēc tam blāva. Sadaļā „Izskats” ir krāsu
   skala un slēdzis.
3. **Gatavo figūru bibliotēka.** 15 figūras: planieris, trīs kosmosa kuģi (LWSS, MWSS, HWSS), pulsārs, Gospera
   planieru lielgabals, R-pentomino, zīle, sīkstulis (Diehard), pentadekatlons, mirkšķinātājs, krupis, bāka, bloks un
   bišu strops. Figūru var pagriezt un spoguļot. Pirms klikšķa laukumā redzams figūras priekšskatījums.
4. **Citi dzimšanas un izdzīvošanas noteikumi.** Gatavie noteikumi: Conway `B3/S23`, HighLife `B36/S23`, Seeds `B2/S`,
   Day & Night `B3678/S34678`, Maze `B3/S12345`. Teksta laukā var ierakstīt savu noteikumu formātā `B.../S...`.
5. **Saglabāšana un ielāde.** Laukumu saglabā JSON failā kopā ar šūnu vecumu, noteikumu, paaudzes numuru un malu
   režīmu.
6. **Simulācijas vadība.** Ātruma slīdnis (1–60 paaudzes sekundē), viens solis, pauze, notīrīšana, nejauša aizpilde
   ar izvēlētu blīvumu, savienotas malas (ieslēgt vai izslēgt).
7. **Statistika.** Paaudzes numurs, dzīvo šūnu skaits, faktiskais ātrums un populācijas grafiks par pēdējām 240
   paaudzēm.
8. **Tumšā un gaišā tēma.** Visas krāsas ir vienā vārdnīcā `TOKENS`.

## Faili

| Fails | Saturs |
|---|---|
| `game_of_life.py` | grafiskā saskarne (Tkinter) |
| `engine.py` | simulācijas dzinējs, noteikumi un figūru bibliotēka, bez Tkinter |
| `test_game_of_life.py` | dzinēja testi (`unittest`) |
| `test_ui_smoke.py` | saskarnes pārbaudes testi, uz īsu brīdi atver logu |

## Testi

```
cd game-of-life/zans_sulojevs
python -m unittest
```

Dzinēja testi pārbauda mirkšķinātāju, bloku, planiera kustību, kosmosa kuģus, pulsāru, Gospera lielgabalu, noteikumu
tekstus, malu režīmu, figūru pagriešanu un saglabāšanu ar ielādi. Saskarnes testi izlaižas, ja datoram nav ekrāna.

## Kā tas strādā

- Dzinējs glabā tikai dzīvās šūnas vārdnīcā `(x, y) -> vecums`. Viens solis saskaita kaimiņus tikai dzīvajām šūnām,
  tāpēc 120×80 laukums darbojas raiti.
- Laukums ekrānā ir viens attēls. Pēc katra soļa programma nosūta attēlam tikai mainītās rindas.
- Saglabātā faila piemērs:

```json
{"format": "game-of-life", "version": 1, "width": 120, "height": 80, "wrap": true,
 "rule": "B3/S23", "generation": 12, "cells": [[5, 3, 1], [6, 4, 2]]}
```

Katra šūna ir `[x, y, vecums]`.

## Zināmie ierobežojumi

- Tkinter nezīmē noapaļotus stūrus, tāpēc pogas un lauki ir taisnstūri.
- Nav darbību atsaukšanas (undo). Iestatījumi netiek saglabāti līdz nākamajai palaišanai.
- Loga mazākais izmērs ir aptuveni 820×560 pikseļi.
- Ļoti lielā logā ātrums var būt mazāks par izvēlēto. Faktisko ātrumu rāda lauks „Ātrums”.
