# Blackjack botu turnīrs

Vizuālā turnīra programma ir `tournament.py`. Tā pati atrod visus `bot.py` failus blackjack apakšmapēs. Katram botam jānodrošina
`place_bet(bankroll, history, decks_remaining)` un
`decide_action(hand, dealer_upcard, history, can_double, can_split)` funkcijas,
kā aprakstīts [RULES.md](RULES.md).

Iestatiet partiju skaitu, sākuma žetonus (programmā — čipus), kavu skaitu, kavas jaukšanas slieksni
un automātiskā režīma pauzi. Likmes robežas nav maināmas: saskaņā ar noteikumiem
likmei jābūt no 10 līdz `min(200, bankroll)` žetoniem. Spiediet **Jauns turnīrs**, lai
sāktu manuāli ar pogu **Nākamā partija**, vai **Sākt auto**, lai turpinātu
partijas automātiski. Atzīme **Automātisks dīleris** liek dīlerim vilkt līdz
17 punktiem; ja tā nav atzīmēta, dīleri vada lietotājs ar pogām.

Turnīra notikumu vēsturē var meklēt tekstu, nešķirojot lielos un mazos burtus.
Spiediet **Ctrl+F**, ievadiet meklējamo tekstu un izmantojiet **Iepr.**/**Tālāk**,
lai pārvietotos starp atrastajiem rezultātiem.

Uzvar bots ar lielāko žetonu skaitu pēc norādītā partiju skaita.
Ja bots neatbild 0,5 sekundēs, turnīrs to vairs negaida, ieraksta kļūdu notikumos un
piemēro minimālo likmi vai `STAND`.

## Kur to izmanto praksē

Lēmumi nenoteiktībā: varbūtības, sagaidāmā vērtība, Montekarlo simulācija, likmes lielums.

| Joma | Kā tas izpaužas |
|---|---|
| Ieguldījumi | cik lielu kapitāla daļu riskēt vienā darījumā |
| Apdrošināšana | prēmija pēc zaudējuma varbūtības un lieluma |
| Krājumu plānošana | cik preces pasūtīt, ja pieprasījums nav zināms |
| Projektu termiņi | simulē tūkstošiem variantu un iegūst termiņa varbūtību |
| Medicīnas lēmumi | ārstēt, gaidīt vai veikt vēl vienu pārbaudi |
| Reklāmu un variantu testēšana | izvēle starp zināmu variantu un jauna izmēģināšanu |
