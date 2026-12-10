# Blackjack botu turnīrs — noteikumi un specifikācija

Vairāki boti spēlē pie viena galda pret dīleri. Dīleri vada turnīra programma vai, pēc izvēles, cilvēks.
Visi boti spēlē no vienas kopīgas kurpes: 4 kavas (208 kārtis). To pārmaisa pirms partijas, ja izspēlēti ap 75 % kāršu.
Kavu skaitu un slieksni var mainīt turnīra iestatījumos.

## 1. Faila novietojums un struktūra
* Katrs dalībnieks izveido savu mapi: `blackjack/<vards_uzvards>/bot.py` (piem., `blackjack/janis_berzins/bot.py`).
* Failā **nedrīkst** izmantot `input()`, garus `print()` žurnālus vai ārējas bibliotēkas (tikai Python standarta bibliotēka: `random`, `time`, `math`, `collections` u.c.).
* Importējot `bot.py`, nedrīkst palaisties nekāds aprēķinu kods — visu testēšanu liec zem `if __name__ == "__main__":`.

## 2. Kāršu formāts
Katra kārts ir 2–3 simbolu virkne (`str`), piemēram: `"AS"`, `"TH"`, `"KD"`, `"2C"`:
* **Vērtība (`card[:-1]`):** `"2"`, `"3"`, `"4"`, `"5"`, `"6"`, `"7"`, `"8"`, `"9"`, `"T"`, `"J"`, `"Q"`, `"K"`, `"A"`.
* **Masts (`card[-1]`):** `"H"` (ercens), `"D"` (kāravs), `"C"` (kreics), `"S"` (pīķis).
* **Punkti:** `2–9` atbilst nominālam; `T, J, Q, K` = `10` punkti; `A` (dūzis) = `11` vai `1` punkts.

## 3. Obligātie elementi failā `bot.py`

### `BOT_NAME: str`
Tavs bota nosaukums tabulai (bez garumzīmēm, lai korekti attēlojas konsolē), piemēram:
```python
BOT_NAME = "MonteCarloBot"
```
Ja `BOT_NAME` nav, turnīrs lieto mapes nosaukumu.

### `place_bet(bankroll: int, history: list[str], decks_remaining: float) -> int`
Izsauc pirms katras partijas kāršu izdalīšanas.
- `bankroll` — tavs pašreizējais žetonu skaits (sākumā `1000`).
- `history` — saraksts ar visām kārtīm, kas jau redzētas no pašreizējās kurpes. Pēc pārmaisīšanas saraksts ir tukšs.
- `decks_remaining` — aptuvenais atlikušo kavu skaits kurpē (piem., `3.4`).
- **Atgriež:** veselu skaitli (`int`) intervālā `[10, min(200, bankroll)]`. Veselu skaitli ārpus intervāla turnīrs pielīdzina tuvākajai robežai.

### `decide_action(hand: list[str], dealer_upcard: str, history: list[str], can_double: bool, can_split: bool) -> str`
Izsauc katru reizi, kad ir tavs gājiens pie galda.
- `hand` — tavas kārtis rokā (piem., `["8S", "9D"]`).
- `dealer_upcard` — dīlera atvērtā kārts (piem., `"6C"`).
- `history` — visas līdz šim redzētās kārtis kurpē (ieskaitot savas, citu botu atklātās kārtis šajā partijā un dīlera atvērto kārti).
- `can_double` — `True`, ja tev ir tieši 2 kārtis un pietiek žetonu likmes dubultošanai.
- `can_split` — `True`, ja tev ir tieši 2 kārtis ar vienādu punktu vērtību (piem., `"8H"` un `"8S"`, arī `"TH"` un `"KD"`), roka vēl nav dalīta un pietiek žetonu.
- **Atgriež:** vienu no virknēm: `"HIT"`, `"STAND"`, `"DOUBLE"` vai `"SPLIT"`.

## 4. Spēles noteikumi un limiti
- **Partiju skaits:** noklusējumā 100, sākumā katram 1000 žetonu. Uzvar bots ar lielāko žetonu skaitu pēc pēdējās partijas.
- **Izstāšanās:** bots ar mazāk nekā 10 žetoniem partijās vairs nepiedalās.
- **Dīlera noteikumi:** Dīleris velk kārti, kamēr punktu summa ir `< 17`, un vienmēr apstājas pie `>= 17` (arī uz *Soft 17*). Ja dīleri vada cilvēks, viņš drīkst apstāties arī agrāk.
- **Izmaksas:** Uzvara `1:1`, Blackjack (21 ar pirmajām 2 kārtīm) `3:2` (`1.5x`), neizšķirts (*Push*) atgriež likmi. 21 ar 2 kārtīm pēc `SPLIT` nav Blackjack. Dīlera Blackjack uzvar jebkuru citu roku; ja Blackjack ir abiem, ir *Push*.
- **21 punkts:** ja pēc `HIT` rokā ir 21 vai vairāk punktu, roka beidzas automātiski.
- **`DOUBLE`:** likme dubultojas, roka saņem tieši vienu kārti un beidzas.
- **`SPLIT`:** katrā rokā paliek viena kārts, tai pieliek vēl vienu, un otrai rokai ir tāda pati likme. Dalītu roku vēlreiz dalīt nevar. Dalītiem dūžiem katrā rokā dod tikai vienu papildu kārti.
- **Laika limits:** Maksimums **0.5 sekundes** vienam lēmumam (`place_bet` vai `decide_action`).
- **Sodi par kļūdām:** Ja bots pārsniedz laiku, izmet kļūdu vai atgriež nelegālu darbību (piem., `"DOUBLE"`, kad `can_double=False`), tiek piemērots `STAND`. Ja kļūda ir `place_bet` (laiks, izņēmums vai rezultāts nav `int`), likme ir `10`.

## 5. Iesniegšana
Ar Pull Request mapi `blackjack/<vards_uzvards>/` ar failu `bot.py`. Turnīra apraksts: [README.md](README.md).
