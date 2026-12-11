# IMDB sentimenta analizators

## Atvērt kā lietotni

Veic dubultklikšķi uz `Atvert_aplikaciju.bat`. Atvērsies logs, kurā vari
ievadīt atsauksmi angļu valodā un nospiest **Analizēt atsauksmi** vai
`Ctrl+Enter`.

Lietotnei nepieciešama projekta `.venv` vide un apmācītais modelis:
`output/imdb_sentiment_model.joblib`. Ja modelis vēl nav izveidots, atver
PowerShell repozitorija mapē un palaid:

```powershell
& ".\.venv\Scripts\python.exe" ".\imdb\Karlis\IMBD.py" --no-interactive
```

Tas apmācīs modeli un saglabās to `output` mapē.
