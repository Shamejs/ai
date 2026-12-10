# Game of Life

Uzdevums un prasības: [RULES.md](RULES.md).

| Mape | Programma | Bibliotēkas |
|---|---|---|
| [ance](ance/) | `30_10_py (game of life)` | `pygame` |
| [Undine](Undine/) | `Life.py` | `numpy`, `matplotlib` |
| [valters](valters/) | `gol_ansons.py` | `numpy`, `matplotlib`, `seaborn` |
| [zane](zane/) | `game_of_life.py` | nav (tikai Tkinter) |

Zanes spēles apraksts ir failā [README_LV.txt](zane/README_LV.txt), Ances izstrādes atskaite —
[30_10_py_izstrades_atskaite.md](ance/30_10_py_izstrades_atskaite.md).

## Kur to izmanto praksē

Vienkārši lokāli noteikumi, ko atkārto visās šūnās vienlaikus (šūnu automāts).

| Joma | Kā tas izpaužas |
|---|---|
| Meža ugunsgrēku izplatība | šūna ir koks, uguns vai tukšums; aizdegšanās atkarīga no kaimiņiem un vēja |
| Epidēmiju modelēšana | šūna ir vesela, slima vai imūna; inficējas no kaimiņiem |
| Satiksmes plūsma | šūna ir ceļa posms; auto virzās, ja priekšā ir brīvs |
| Kristālu un audu augšana | jauna šūna rodas blakus esošajām |
| Datorspēles | alu un reljefa ģenerēšana no nejauša trokšņa |
| Attēlu apstrāde | trokšņu tīrīšana pēc kaimiņu pikseļiem |
