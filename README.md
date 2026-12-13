# Sequential Image Downloader

A lightweight Windows desktop application that downloads a sequence of numbered images in order from a start URL and an end URL.

## Features
- **Automatic range detection**: paste the start URL and end URL (e.g. `.../img-0001.jpg` and `.../img-0150.jpg`) and the app automatically computes all intermediate integer numbers while preserving leading zeros.
- **Custom output folder** with a quick **Open folder** button.
- **Real-time operation log** showing each file's status (`OK`, `SKIP`, `404`, `ERR`), with optional `.txt` log export.
- **Download controls**: configurable request delay, skip existing files, and stop anytime.
- **Multi-language UI**: defaults to English, with Italian, Spanish, and French selectable from **Settings** (`⚙`).
- **Dark Mode by default**: switch between Dark Mode and Light Mode in **Settings** (`⚙`), with saved preferences.

## Usage (Windows)
1. Download `SequentialImageDownloader.exe` from the **Releases** page.
2. Launch the executable, paste the **Start URL** and **End URL**, choose the **Output folder**, and click **Start download**.

## Running from Source
Requires Python 3.10+ (no external runtime dependencies):

```bash
python app.py
```

### Automated Tests
```bash
python -m unittest discover -s tests -v
```

### Build Windows Executable (.exe)
```bash
pip install pyinstaller
python -m PyInstaller --noconfirm --onefile --windowed --icon app_icon.ico --add-data "app_icon.ico;." --name SequentialImageDownloader app.py
```
