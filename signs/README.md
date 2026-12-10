# Ceļa zīmju atpazīšana (GTSRB)

Uzdevums un prasības: [RULES.md](RULES.md).

## Dati

Datu ielāde ir failā `load_data.py`. Pirmajā reizē tas lejupielādē ap 365 MB un sagatavo attēlus mapē
`signs/data/gtsrb/`, pēc tam lasa no diska.
Datus Git repozitorijā neliek.

## Kur to izmanto praksē

Attēlu klasifikācija: konvolūcijas filtri meklē lokālus rakstus, softmax dod klašu varbūtības.

| Joma | Kā tas izpaužas |
|---|---|
| Autovadītāja palīgsistēmas | ātruma ierobežojuma nolasīšana no kameras |
| Ražošanas kontrole | detaļas foto → laba vai brāķis; brāķu ir maz |
| Medicīnas attēli | rentgens → ir vai nav patoloģija; dārgi ir to palaist garām |
| Augu slimības | lapas foto → slimība |
| Skaņas atpazīšana | skaņu pārvērš spektrogrammā, un tā kļūst par attēlu |
| EKG un vibrācijas | signāls → norma vai kļūme ar viendimensijas konvolūciju |
