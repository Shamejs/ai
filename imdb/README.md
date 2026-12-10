# IMDB sentimenta klasifikators

Uzdevums un prasības: [RULES.md](RULES.md).

## Dati

Datu ielāde ir failā `load_data.py`. Pirmajā reizē tas lejupielādē datu kopu un saglabā to failā
`imdb/data/imdb.parquet`, pēc tam lasa no diska.
Datus Git repozitorijā neliek.

## Iesniegtie darbi

| Mape | Programma |
|---|---|
| [Ance](Ance/) | `Ance_imdb.py` |
| [Zane Golmane](Zane%20Golmane/) | `sentiment_model.py` |

Klāva vietējais, vēl neiesniegtais risinājums: [Klavs/README.md](Klavs/README.md).

## Kur to izmanto praksē

Teksta klasifikācija: vārdu biežumi, svērta summa, varbūtība.

| Joma | Kā tas izpaužas |
|---|---|
| Surogātpasta un pikšķerēšanas filtri | e-pasts → ir vai nav; dārgi ir bloķēt īstu vēstuli |
| Klientu pieteikumu šķirošana | teksts → atbildīgā nodaļa |
| Toksisku komentāru filtrs | komentārs → ir vai nav; sarkasms ir grūts arī šeit |
| Valodas vai autora noteikšana | vārdu vietā burtu n-grammas vai stop-vārdi |
| Žurnālfailu analīze | "vārdi" ir notikumu kodi; meklē kļūmes |
| DNS sekvences | "vārdi" ir burtu virknes, piemēram, `ATG` |
