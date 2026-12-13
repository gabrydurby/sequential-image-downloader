# Sequential Image Downloader

Semplice applicazione desktop per Windows che scarica in ordine una serie di immagini a partire da un link iniziale e un link finale.

## Funzionalità
- **Riconoscimento automatico dell'intervallo**: incolla il link iniziale e quello finale (es. `.../img-0001.jpg` e `.../img-0150.jpg`) e il programma calcola automaticamente tutti i numeri intermedi mantenendo gli zeri iniziali.
- **Cartella di output personalizzabile** con pulsante per aprirla direttamente.
- **Log in tempo reale** con stato di ogni file (`OK`, `SKIP`, `404`, `ERR`) e salvataggio opzionale su file `.txt`.
- **Opzioni utili**: ritardo configurabile tra un download e l'altro, salto dei file già esistenti, interruzione in qualsiasi momento.
- **Night Mode / Light Mode** con salvataggio della preferenza.

## Utilizzo (Windows)
1. Scarica `ScaricatoreImmagini.exe` dalla sezione **Releases** del repository.
2. Avvia l'eseguibile, incolla il **Link iniziale** e il **Link finale**, scegli la **Cartella di output** e clicca su **Avvia download**.

## Esecuzione da sorgente
Richiede Python 3.10+ (nessuna dipendenza esterna per l'esecuzione):

```bash
python app.py
```

### Test automatici
```bash
python -m unittest discover -s tests -v
```

### Compilazione eseguibile (.exe)
```bash
pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --name ScaricatoreImmagini app.py
```
