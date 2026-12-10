# Conway's Game of Life

Konveja "Dzīves spēle" ar diviem režīmiem:

- **Singleplayer:** bezgalīgs laukums, kurā var zīmēt, likt slavenus rakstus un izmēģināt dažādus noteikumus. Ir pamācība un izaicinājumi.
- **Multiplayer:** spēle pa lokālo tīklu (Wi-Fi/LAN) 1 pret 1 vai 2 pret 2, ar 6 spēles režīmiem, kāršu režīmu un robotiem.

Uzrakstīts Python valodā ar Tkinter, bez papildu bibliotēkām.

---

## Palaišana

Vajag **Python 3.8 vai jaunāku**. Tkinter ir iekļauts parastajā Windows Python instalācijā.

```
python game_of_life.py
```

Visiem `.py` failiem jābūt **vienā mapē**. Ja kāda faila trūkst, `game_of_life.py` uzrakstīs, kura tieši.

**Testi** (atvērt logu nevajag):

```
python -m unittest test_game_of_life.py
```

---

## Kā spēlēt

### Singleplayer

Zīmē šūnas ar peli un palaid simulāciju ar **Space**.

| Taustiņš | Darbība |
|---|---|
| Space | sākt / apturēt |
| N | viena paaudze uz priekšu |
| B | viena paaudze atpakaļ |
| R / C | nejaušs laukums / notīrīt |
| E vai Shift | dzēšgumija |
| T | pagriezt rakstu (stamp) |
| Peles ritenis | tālummaiņa |

- **Stamp:** gatavi raksti, piemēram, glider, pulsar un Gosper glider gun.
- **Rules:** Conway, HighLife, Day & Night, Seeds, Life without Death.
- **Inherit colors:** jaunā šūna paņem savu "vecāku" krāsu.
- **Tutorial:** 7 soļi par noteikumiem ar piemēriem.
- **Challenges:** 5 uzdevumi, kurus spēle pārbauda automātiski.

### Multiplayer

1. Viens spēlētājs spiež **Multiplayer → Host**, izvēlas režīmu un spiež **Host game**. Ekrānā parādās **adrese** un **istabas kods**.
2. Pārējie spiež **Multiplayer → Join**. Spiežot **Find games on this Wi-Fi**, adresi atrod automātiski, bet istabas kods jāieraksta pašam.
3. **Setup** posmā katrs uzzīmē sākuma rakstu savā teritorijā (60 sekundes).
4. Katrā gājienā visi zīmē **vienlaicīgi**:
   - šūnas savā teritorijā tiek **pievienotas**;
   - sarkanie krustiņi pretinieka teritorijā **iznīcina** pretinieka šūnas.
5. Kad visi iesniedz gājienu (Space), laukums izspēlē vairākas paaudzes ar animāciju.
6. Kura teritorija paliek tukša, tas spēlētājs izkrīt. Pēdējā izdzīvojusī komanda uzvar.

Bez otra cilvēka var spēlēt ar galvenās izvēlnes pogu **Play vs robot**.

| Taustiņš | Darbība |
|---|---|
| Space | iesniegt gājienu |
| G | priekšskatījums ieslēgts / izslēgts |
| T | pagriezt kārti |
| H vai F1 | atvērt "How to play" |

**Ko nozīmē simboli uz laukuma:**
- **Pārtrauktas kastītes tavā krāsā:** priekšskatījums, kur būs tavas šūnas pēc gājiena.
- **Sarkanas pārtrauktas kastītes:** pretinieka teritorija pēc tava uzbrukuma.
- **Sarkans krustiņš:** šūna, kuru tu uzbruksi.

### Spēles režīmi

| Režīms | Noteikumi |
|---|---|
| Classic | Pēdējā izdzīvojusī komanda uzvar. |
| King of the hill | Vidū ir neitrāls "HILL" laukums. Kurš pēc gājiena tur vairāk šūnu, iegūst punktu. Līdz 10 punktiem uzvar. |
| Shrinking board | Ik pēc 3 gājieniem malas sabrūk un laukums sarūk. |
| Co-op vs virus | Visi ir vienā komandā pret violetu vīrusu, kas uzbrūk no malām. Uz vīrusa šūnām uzzīmētās šūnas to iznīcina. Jāizdzīvo 20 gājieni. |
| Open borders | Raksti var šķērsot robežas, un glideri kļūst par "raķetēm". Šūnas skaitās tam, kura krāsā tās ir. |
| Capture the flag | Katram ir neiznīcināms karogs. 5 trāpījumi pretinieka karogā izsit pretinieku. |

**Card draft** (Options) var ieslēgt ar jebkuru režīmu. Brīvas zīmēšanas vietā katru gājienu izvēlas vienu no 3 kārtīm: Glider, Block, Blinker, Beacon, Toad, R-pentomino, Lightweight spaceship vai Bomb (iznīcina 3×3 laukumu). Tas ir labs veids, kā sākt iesācējiem.

**Robotu grūtība:** Easy, Medium, Hard (Options vai Play vs robot).

### Citas funkcijas

- **Watch replay:** pēc spēles var noskatīties visu maču.
- **Achievements:** 17 sasniegumi.
- **Match history:** rezultātu vēsture.
- **Colorblind symbols:** katram spēlētājam sava forma uz šūnām, ne tikai krāsa.

---

## Kā programma ir uzbūvēta

### Faili

| Fails | Saturs |
|---|---|
| `game_of_life.py` | Palaišana. Pārbauda, vai visi faili ir vietā. |
| `game_core.py` | Tīra spēles loģika bez loga un tīkla: Life noteikumi (`life_step`, `board_life_step`), raksti, režīmi, kārtis, izaicinājumi, pamācības saturs, saglabātie faili. |
| `game_server.py` | `GameRoom` (visi multiplayer noteikumi un roboti), `GameServer` (TCP serveris + UDP paziņojumi tīklā), `GameClient`. |
| `game_ui.py` | Galvenais logs `GameOfLife`, kas apvieno zemāk minētās daļas. |
| `ui_singleplayer.py` | Singleplayer laukums, stamp, pamācība, izaicinājumi. |
| `ui_lobby.py` | Host / Join forma, spēles izveide, spēļu meklēšana tīklā. |
| `ui_multiplayer.py` | Multiplayer laukums, kārtis, priekšskatījums, animācija, rezultāti. |
| `ui_dialogs.py` | Logi: noteikumi, "How to play", iestatījumi, sasniegumi, replay. |
| `ui_theme.py` | Krāsas un izmēri. |
| `test_game_of_life.py` | 34 automātiskie testi. |

Logs ir sadalīts **mixin klasēs**: `GameOfLife(SingleplayerMixin, MultiplayerMixin, DialogsMixin)`. Katra daļa atrodas savā failā, bet kopā tās veido vienu logu.

### Klients un serveris

```
 Host dators                                   Citi spēlētāji
┌──────────────────────────┐                 ┌──────────────┐
│ GameServer (TCP 50505)   │◄── JSON ────────│ GameClient   │
│   └─ GameRoom (noteikumi)│    pieprasījumi │  + logs      │
│ GameClient + logs        │                 └──────────────┘
│ UDP 50506 paziņojums ────┼──► "Find games on this Wi-Fi"
└──────────────────────────┘
```

- **Host** darbina serveri, un visi noteikumi tiek izpildīti **tikai serverī** (`GameRoom`). Klienti sūta tikai darbības: pievienoties, iesniegt gājienu, reakcija. Tāpēc klients nevar "krāpties".
- Katrs pieprasījums ir viena JSON rinda pa TCP. Klients ik pēc 0,5 sekundēm prasa jaunāko stāvokli (**polling**). Tas ir vienkāršāk un drošāk nekā pastāvīgs savienojums.
- **Vienlaicīgi gājieni:** serveris krāj visu spēlētāju gājienus. Kad visi ir iesnieguši vai beidzies laiks, `_resolve_round` tos visus pielieto vienlaikus un izspēlē paaudzes.
- **Animācija:** serveris saglabā katras paaudzes kadru (`frames`), un klienti tos atskaņo. Kadri tiek nosūtīti tikai vienreiz (`frames_id`), lai netērētu tīklu.
- **Atkārtota pievienošanās:** ja savienojums pazūd, ar to pašu vārdu un krāsu var pieslēgties atpakaļ.
- **Drošība:** istabas kods netiek izziņots tīklā, savienojumu aizsargā nejaušs `token`, un pieprasījumu izmērs ir ierobežots.

### Priekšskatījums

Priekšskatījums izmanto **to pašu funkciju** `board_life_step` kā serveris, tāpēc tā prognoze vienmēr sakrīt ar īsto rezultātu, ja citi spēlētāji neko nedara.

### Roboti

Robots pirms gājiena izmēģina vairākus variantus. Katram variantam tas **simulē nākamās paaudzes** un izvēlas to, kurā tam paliek visvairāk šūnu. Uzbrūkot tas izvēlas to variantu, kurā pretiniekam paliek vismazāk šūnu.

| Grūtība | Izmēģināto variantu skaits | Uzbrukuma iespēja gājienā |
|---|---|---|
| Easy | 3 | 10% |
| Medium | 8 | 25% |
| Hard | 20 | 40% |

### Saglabātie faili (lietotāja mapē)

- `.conway_life_history.json`: maču vēsture
- `.conway_life_settings.json`: sasniegumi, colorblind iestatījums, izpildītie izaicinājumi
- `conway_life_crash_log.txt`: kļūdu žurnāls, ja kaut kas noiet greizi

---

## Testi

`test_game_of_life.py` pārbauda spēles loģiku bez loga:

- **Life noteikumi:** blinker, glider, pulsar, Gosper glider gun, HighLife noteikumi.
- **Izaicinājumi:** katram ir pareizs atrisinājums, un nepareizi atrisinājumi neiziet.
- **Multiplayer:** uzbrukumi, komandas biedrus nevar uzbrukt, animācijas kadri, setup taimeris, rematch.
- **Katrs spēles režīms:** kalns, sarūkošs laukums, kārtis, vīruss, atvērtās robežas, karogs.
- **Roboti** spēlē katrā režīmā un katrā grūtībā.
- **Replay, sasniegumi** un pamācības animācijas.

---

## Zināmie ierobežojumi

- Spēle darbojas tikai lokālajā tīklā (Wi-Fi/LAN), ne pa internetu.
- Windows ugunsmūris pirmajā reizē var prasīt atļauju Python lietot tīklu: atļauj to privātos tīklos.
- Priekšskatījums nezina citu spēlētāju gājienus, jo tie notiek vienlaicīgi.
