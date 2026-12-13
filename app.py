"""Windows desktop GUI for sequential image downloading."""

from datetime import datetime
import json
import os
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Optional

from downloader import DownloadResult, DownloadStats, run_download_batch
from url_parser import UrlSequence, parse_url_range

PREFS_PATH = Path.home() / ".sequential_image_downloader_prefs.json"

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "app_name": "Sequential Image Downloader",
        "switch_lang_btn": "Italiano",
        "night_mode_btn": "Night Mode",
        "light_mode_btn": "Light Mode",
        "start_url_label": "Start URL (primary):",
        "end_url_label": "End URL:",
        "preview_empty": "Paste the start URL and end URL to preview the sequence.",
        "preview_need_end": "Paste the end URL as well to compute the sequence.",
        "preview_need_start": "Paste the start URL as well to compute the sequence.",
        "preview_valid": "Valid sequence: {count} images ({first} → {last})",
        "output_dir_label": "Output folder:",
        "browse_btn": "Browse...",
        "browse_title": "Select output folder",
        "open_dir_btn": "Open folder",
        "dir_missing_title": "Folder not specified",
        "dir_missing_msg": "Enter an output folder first.",
        "dir_not_found_title": "Folder not found",
        "dir_not_found_msg": "The output folder does not exist yet (it will be created when downloading starts).",
        "delay_label": "Delay (ms):",
        "skip_existing_chk": "Skip existing files",
        "save_log_chk": "Save log (.txt)",
        "start_btn": "Start download",
        "stop_btn": "Stop",
        "clear_btn": "Clear log",
        "stats_fmt": "Progress: {idx}/{total}  |  Downloaded: {downloaded}  |  Skipped: {skipped}  |  404: {not_found}  |  Errors: {errors}",
        "log_frame": "Operation log",
        "invalid_urls_title": "Invalid URLs",
        "large_batch_title": "Confirm large sequence",
        "large_batch_msg": "The sequence contains {count} images. Do you want to continue anyway?",
        "missing_dir_title": "Missing folder",
        "missing_dir_msg": "Select an output folder.",
        "log_start": "Starting download of {count} images into '{out_dir}'...",
        "log_stopping": "Stopping download...",
        "status_done": "Download completed!",
        "status_stopped": "Download stopped by user.",
        "log_summary": "{status} Downloaded: {downloaded}, Skipped: {skipped}, Not found (404): {not_found}, Errors: {errors}.",
        "log_saved": "Log saved to: {filename}",
        "log_save_err": "Unable to save log file: {err}",
        "fatal_err": "Unexpected error: {err}",
        "close_title": "Download in progress",
        "close_msg": "A download is currently in progress. Stop it and close?",
    },
    "it": {
        "app_name": "Scaricatore Immagini Sequenziali",
        "switch_lang_btn": "English",
        "night_mode_btn": "Night Mode",
        "light_mode_btn": "Light Mode",
        "start_url_label": "Link iniziale (primario):",
        "end_url_label": "Link finale:",
        "preview_empty": "Incolla il link iniziale e quello finale per vedere l'anteprima della sequenza.",
        "preview_need_end": "Incolla anche il link finale per calcolare la sequenza.",
        "preview_need_start": "Incolla anche il link iniziale per calcolare la sequenza.",
        "preview_valid": "Sequenza valida: {count} immagini ({first} → {last})",
        "output_dir_label": "Cartella di output:",
        "browse_btn": "Sfoglia...",
        "browse_title": "Seleziona cartella di output",
        "open_dir_btn": "Apri cartella",
        "dir_missing_title": "Cartella non specificata",
        "dir_missing_msg": "Inserisci prima una cartella di output.",
        "dir_not_found_title": "Cartella non trovata",
        "dir_not_found_msg": "La cartella di output non esiste ancora (verrà creata all'avvio del download).",
        "delay_label": "Ritardo (ms):",
        "skip_existing_chk": "Salta file già esistenti",
        "save_log_chk": "Salva log (.txt)",
        "start_btn": "Avvia download",
        "stop_btn": "Ferma",
        "clear_btn": "Pulisci log",
        "stats_fmt": "Avanzamento: {idx}/{total}  |  Scaricate: {downloaded}  |  Saltate: {skipped}  |  404: {not_found}  |  Errori: {errors}",
        "log_frame": "Log operazioni",
        "invalid_urls_title": "Link non validi",
        "large_batch_title": "Conferma sequenza ampia",
        "large_batch_msg": "La sequenza contiene {count} immagini. Vuoi procedere comunque?",
        "missing_dir_title": "Cartella mancante",
        "missing_dir_msg": "Seleziona una cartella di output.",
        "log_start": "Avvio download di {count} immagini in '{out_dir}'...",
        "log_stopping": "Richiesta interruzione in corso...",
        "status_done": "Download completato!",
        "status_stopped": "Download interrotto dall'utente.",
        "log_summary": "{status} Scaricate: {downloaded}, Saltate: {skipped}, Non trovate (404): {not_found}, Errori: {errors}.",
        "log_saved": "Log salvato in: {filename}",
        "log_save_err": "Impossibile salvare il file di log: {err}",
        "fatal_err": "Errore imprevisto: {err}",
        "close_title": "Download in corso",
        "close_msg": "Un download è attualmente in corso. Vuoi interromperlo e chiudere?",
    },
}

THEMES = {
    "light": {
        "ttk_theme": "vista",
        "bg": "#f3f4f6",
        "surface": "#ffffff",
        "input_bg": "#ffffff",
        "fg": "#1f2328",
        "muted": "#57606a",
        "border": "#d0d7de",
        "button_bg": "#e5e7eb",
        "button_active": "#d1d5db",
        "accent": "#0969da",
        "select_bg": "#0969da",
        "select_fg": "#ffffff",
        "preview_neutral": "#333333",
        "preview_ok": "#1b7f37",
        "preview_warn": "#b35900",
        "log_ok": "#1b7f37",
        "log_skip": "#1f6feb",
        "log_404": "#b35900",
        "log_err": "#c92a2a",
        "log_info": "#222222",
    },
    "dark": {
        "ttk_theme": "clam",
        "bg": "#161b22",
        "surface": "#0d1117",
        "input_bg": "#21262d",
        "fg": "#e6edf3",
        "muted": "#8b949e",
        "border": "#30363d",
        "button_bg": "#21262d",
        "button_active": "#30363d",
        "accent": "#2f81f7",
        "select_bg": "#1f6feb",
        "select_fg": "#ffffff",
        "preview_neutral": "#8b949e",
        "preview_ok": "#3fb950",
        "preview_warn": "#d29922",
        "log_ok": "#3fb950",
        "log_skip": "#58a6ff",
        "log_404": "#d29922",
        "log_err": "#f85149",
        "log_info": "#c9d1d9",
    },
}


def _set_windows_titlebar_dark(root: tk.Tk, dark: bool) -> None:
    """Enable or disable dark window titlebar on Windows 10/11."""
    try:
        import ctypes

        root.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
        value = ctypes.c_int(1 if dark else 0)
        for attr in (20, 19):
            res = ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, attr, ctypes.byref(value), ctypes.sizeof(value)
            )
            if res == 0:
                break
    except Exception:
        pass


class ImageDownloaderApp:
    """Tkinter desktop application for sequential image downloads."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.geometry("840x630")
        self.root.minsize(720, 520)

        self._event_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._stop_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self._is_running = False
        self._log_lines: list[str] = []

        prefs = self._load_prefs()
        self._dark_mode = bool(prefs.get("dark_mode", False))
        lang = prefs.get("language", "en")
        self._lang = lang if lang in TRANSLATIONS else "en"

        self._last_idx = 0
        self._last_total = 0
        self._last_stats = DownloadStats()

        self.start_url_var = tk.StringVar()
        self.end_url_var = tk.StringVar()
        self.output_dir_var = tk.StringVar(
            value=str(Path.home() / "Downloads" / "downloaded_images")
        )
        self.delay_ms_var = tk.IntVar(value=150)
        self.skip_existing_var = tk.BooleanVar(value=True)
        self.save_log_var = tk.BooleanVar(value=True)

        self.preview_var = tk.StringVar()
        self.stats_var = tk.StringVar()

        self._build_ui()
        self._apply_language()
        self._apply_theme()
        self._bind_events()
        self._poll_queue()

    def _tr(self, key: str, **kwargs: object) -> str:
        text = TRANSLATIONS.get(self._lang, TRANSLATIONS["en"])[key]
        return text.format(**kwargs) if kwargs else text

    def _load_prefs(self) -> dict[str, object]:
        try:
            if PREFS_PATH.exists():
                data = json.loads(PREFS_PATH.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}

    def _save_prefs(self) -> None:
        try:
            PREFS_PATH.write_text(
                json.dumps({"dark_mode": self._dark_mode, "language": self._lang}),
                encoding="utf-8",
            )
        except Exception:
            pass

    def _toggle_theme(self) -> None:
        self._dark_mode = not self._dark_mode
        self._save_prefs()
        self._apply_theme()

    def _toggle_language(self) -> None:
        self._lang = "it" if self._lang == "en" else "en"
        self._save_prefs()
        self._apply_language()

    def _current_palette(self) -> dict[str, str]:
        return THEMES["dark"] if self._dark_mode else THEMES["light"]

    def _build_ui(self) -> None:
        self.style = ttk.Style(self.root)

        main = ttk.Frame(self.root, padding=14)
        main.pack(fill=tk.BOTH, expand=True)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(7, weight=1)

        # Header with app title, language switcher, and Night Mode button
        header = ttk.Frame(main)
        header.grid(row=0, column=0, columnspan=3, sticky=tk.EW, pady=(0, 10))
        header.columnconfigure(0, weight=1)

        self.title_label = ttk.Label(header, font=("Segoe UI", 11, "bold"))
        self.title_label.grid(row=0, column=0, sticky=tk.W)

        header_actions = ttk.Frame(header)
        header_actions.grid(row=0, column=1, sticky=tk.E)

        self.lang_btn = ttk.Button(header_actions, command=self._toggle_language)
        self.lang_btn.pack(side=tk.LEFT, padx=(0, 6))

        self.theme_btn = ttk.Button(header_actions, command=self._toggle_theme)
        self.theme_btn.pack(side=tk.LEFT)

        # Start URL
        self.start_url_label = ttk.Label(main)
        self.start_url_label.grid(row=1, column=0, sticky=tk.W, pady=(0, 6), padx=(0, 8))
        self.start_entry = ttk.Entry(main, textvariable=self.start_url_var)
        self.start_entry.grid(row=1, column=1, columnspan=2, sticky=tk.EW, pady=(0, 6))

        # End URL
        self.end_url_label = ttk.Label(main)
        self.end_url_label.grid(row=2, column=0, sticky=tk.W, pady=(0, 6), padx=(0, 8))
        self.end_entry = ttk.Entry(main, textvariable=self.end_url_var)
        self.end_entry.grid(row=2, column=1, columnspan=2, sticky=tk.EW, pady=(0, 6))

        # Sequence preview
        self.preview_label = ttk.Label(main, textvariable=self.preview_var)
        self.preview_label.grid(row=3, column=0, columnspan=3, sticky=tk.W, pady=(0, 10))

        # Output folder
        self.output_dir_label = ttk.Label(main)
        self.output_dir_label.grid(row=4, column=0, sticky=tk.W, pady=(0, 8), padx=(0, 8))
        self.output_entry = ttk.Entry(main, textvariable=self.output_dir_var)
        self.output_entry.grid(row=4, column=1, sticky=tk.EW, pady=(0, 8), padx=(0, 6))

        dir_buttons = ttk.Frame(main)
        dir_buttons.grid(row=4, column=2, sticky=tk.E, pady=(0, 8))
        self.browse_btn = ttk.Button(dir_buttons, command=self._choose_dir)
        self.browse_btn.pack(side=tk.LEFT, padx=(0, 4))
        self.open_dir_btn = ttk.Button(dir_buttons, command=self._open_output_dir)
        self.open_dir_btn.pack(side=tk.LEFT)

        # Options and action buttons
        controls = ttk.Frame(main)
        controls.grid(row=5, column=0, columnspan=3, sticky=tk.EW, pady=(0, 10))

        self.delay_label = ttk.Label(controls)
        self.delay_label.pack(side=tk.LEFT)
        self.delay_spin = ttk.Spinbox(
            controls, from_=0, to=10000, increment=50, width=7, textvariable=self.delay_ms_var
        )
        self.delay_spin.pack(side=tk.LEFT, padx=(4, 14))

        self.skip_chk = ttk.Checkbutton(controls, variable=self.skip_existing_var)
        self.skip_chk.pack(side=tk.LEFT, padx=(0, 12))

        self.save_log_chk = ttk.Checkbutton(controls, variable=self.save_log_var)
        self.save_log_chk.pack(side=tk.LEFT)

        actions = ttk.Frame(controls)
        actions.pack(side=tk.RIGHT)
        self.clear_btn = ttk.Button(actions, command=self._clear_log)
        self.clear_btn.pack(side=tk.RIGHT, padx=(6, 0))
        self.stop_btn = ttk.Button(actions, command=self._stop_download, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.RIGHT, padx=(6, 0))
        self.start_btn = ttk.Button(actions, command=self._start_download)
        self.start_btn.pack(side=tk.RIGHT)

        # Progress bar and counters
        progress_frame = ttk.Frame(main)
        progress_frame.grid(row=6, column=0, columnspan=3, sticky=tk.EW, pady=(0, 8))
        progress_frame.columnconfigure(0, weight=1)

        self.progress = ttk.Progressbar(progress_frame, mode="determinate")
        self.progress.grid(row=0, column=0, sticky=tk.EW, pady=(0, 4))

        ttk.Label(progress_frame, textvariable=self.stats_var).grid(
            row=1, column=0, sticky=tk.W
        )

        # Log area
        self.log_frame = ttk.LabelFrame(main, padding=6)
        self.log_frame.grid(row=7, column=0, columnspan=3, sticky=tk.NSEW)
        self.log_frame.columnconfigure(0, weight=1)
        self.log_frame.rowconfigure(0, weight=1)

        self.log_text = scrolledtext.ScrolledText(
            self.log_frame,
            wrap=tk.WORD,
            state=tk.DISABLED,
            font=("Consolas", 9),
            height=14,
            relief=tk.FLAT,
            borderwidth=1,
        )
        self.log_text.grid(row=0, column=0, sticky=tk.NSEW)

    def _apply_language(self) -> None:
        self.root.title(self._tr("app_name"))
        self.title_label.configure(text=self._tr("app_name"))
        self.lang_btn.configure(text=self._tr("switch_lang_btn"))
        self.theme_btn.configure(
            text=self._tr("light_mode_btn") if self._dark_mode else self._tr("night_mode_btn")
        )
        self.start_url_label.configure(text=self._tr("start_url_label"))
        self.end_url_label.configure(text=self._tr("end_url_label"))
        self.output_dir_label.configure(text=self._tr("output_dir_label"))
        self.browse_btn.configure(text=self._tr("browse_btn"))
        self.open_dir_btn.configure(text=self._tr("open_dir_btn"))
        self.delay_label.configure(text=self._tr("delay_label"))
        self.skip_chk.configure(text=self._tr("skip_existing_chk"))
        self.save_log_chk.configure(text=self._tr("save_log_chk"))
        self.start_btn.configure(text=self._tr("start_btn"))
        self.stop_btn.configure(text=self._tr("stop_btn"))
        self.clear_btn.configure(text=self._tr("clear_btn"))
        self.log_frame.configure(text=self._tr("log_frame"))

        self._update_stats_text(self._last_idx, self._last_total, self._last_stats)
        self._update_preview()

    def _update_stats_text(self, idx: int, total: int, stats: DownloadStats) -> None:
        self._last_idx = idx
        self._last_total = total
        self._last_stats = stats
        self.stats_var.set(
            self._tr(
                "stats_fmt",
                idx=idx,
                total=total,
                downloaded=stats.downloaded,
                skipped=stats.skipped,
                not_found=stats.not_found,
                errors=stats.errors,
            )
        )

    def _apply_theme(self) -> None:
        palette = self._current_palette()
        ttk_theme = palette["ttk_theme"]
        if ttk_theme in self.style.theme_names():
            self.style.theme_use(ttk_theme)

        self.root.configure(background=palette["bg"])

        if self._dark_mode:
            self.style.configure("TFrame", background=palette["bg"])
            self.style.configure("TLabel", background=palette["bg"], foreground=palette["fg"])
            self.style.configure(
                "TLabelframe",
                background=palette["bg"],
                bordercolor=palette["border"],
                lightcolor=palette["border"],
                darkcolor=palette["border"],
            )
            self.style.configure(
                "TLabelframe.Label", background=palette["bg"], foreground=palette["fg"]
            )
            self.style.configure(
                "TEntry",
                fieldbackground=palette["input_bg"],
                foreground=palette["fg"],
                insertcolor=palette["fg"],
                bordercolor=palette["border"],
                lightcolor=palette["border"],
                darkcolor=palette["border"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["select_fg"],
            )
            self.style.map(
                "TEntry",
                fieldbackground=[("disabled", palette["surface"])],
                foreground=[("disabled", palette["muted"])],
            )
            self.style.configure(
                "TSpinbox",
                fieldbackground=palette["input_bg"],
                foreground=palette["fg"],
                insertcolor=palette["fg"],
                background=palette["button_bg"],
                arrowcolor=palette["fg"],
                bordercolor=palette["border"],
                selectbackground=palette["select_bg"],
                selectforeground=palette["select_fg"],
            )
            self.style.map(
                "TSpinbox",
                fieldbackground=[("disabled", palette["surface"])],
                foreground=[("disabled", palette["muted"])],
            )
            self.style.configure(
                "TButton",
                background=palette["button_bg"],
                foreground=palette["fg"],
                bordercolor=palette["border"],
                lightcolor=palette["button_bg"],
                darkcolor=palette["button_bg"],
                focuscolor=palette["accent"],
            )
            self.style.map(
                "TButton",
                background=[("active", palette["button_active"]), ("disabled", palette["surface"])],
                foreground=[("disabled", palette["muted"])],
            )
            self.style.configure(
                "TCheckbutton",
                background=palette["bg"],
                foreground=palette["fg"],
                indicatorbackground=palette["input_bg"],
                indicatorforeground=palette["accent"],
            )
            self.style.map(
                "TCheckbutton",
                background=[("active", palette["bg"])],
                foreground=[("disabled", palette["muted"])],
            )
            self.style.configure(
                "Horizontal.TProgressbar",
                troughcolor=palette["input_bg"],
                background=palette["accent"],
                bordercolor=palette["border"],
                lightcolor=palette["accent"],
                darkcolor=palette["accent"],
            )
            self.theme_btn.configure(text=self._tr("light_mode_btn"))
        else:
            self.style.configure("TFrame", background=palette["bg"])
            self.style.configure("TLabel", background=palette["bg"], foreground=palette["fg"])
            self.style.configure("TLabelframe", background=palette["bg"])
            self.style.configure(
                "TLabelframe.Label", background=palette["bg"], foreground=palette["fg"]
            )
            self.style.configure("TCheckbutton", background=palette["bg"], foreground=palette["fg"])
            self.theme_btn.configure(text=self._tr("night_mode_btn"))

        self.log_text.configure(
            background=palette["surface"],
            foreground=palette["fg"],
            insertbackground=palette["fg"],
            selectbackground=palette["select_bg"],
            selectforeground=palette["select_fg"],
            highlightbackground=palette["border"],
            highlightcolor=palette["accent"],
            highlightthickness=1,
        )
        self.log_text.tag_configure("OK", foreground=palette["log_ok"])
        self.log_text.tag_configure("SKIP", foreground=palette["log_skip"])
        self.log_text.tag_configure("404", foreground=palette["log_404"])
        self.log_text.tag_configure("ERR", foreground=palette["log_err"])
        self.log_text.tag_configure("INFO", foreground=palette["log_info"])

        _set_windows_titlebar_dark(self.root, self._dark_mode)
        self._update_preview()

    def _bind_events(self) -> None:
        self.start_url_var.trace_add("write", lambda *_: self._update_preview())
        self.end_url_var.trace_add("write", lambda *_: self._update_preview())
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _update_preview(self) -> None:
        palette = self._current_palette()
        start = self.start_url_var.get().strip()
        end = self.end_url_var.get().strip()
        if not start or not end:
            self.preview_label.configure(foreground=palette["preview_neutral"])
            if not start and not end:
                self.preview_var.set(self._tr("preview_empty"))
            elif not end:
                self.preview_var.set(self._tr("preview_need_end"))
            else:
                self.preview_var.set(self._tr("preview_need_start"))
            return
        try:
            seq = parse_url_range(start, end, lang=self._lang)
            first_file = seq.filename_for(seq.start_num)
            last_file = seq.filename_for(seq.end_num)
            self.preview_label.configure(foreground=palette["preview_ok"])
            self.preview_var.set(
                self._tr(
                    "preview_valid",
                    count=seq.total_count,
                    first=first_file,
                    last=last_file,
                )
            )
        except ValueError as exc:
            self.preview_label.configure(foreground=palette["preview_warn"])
            self.preview_var.set(str(exc))

    def _choose_dir(self) -> None:
        initial = self.output_dir_var.get().strip() or str(Path.home())
        selected = filedialog.askdirectory(
            initialdir=initial, title=self._tr("browse_title")
        )
        if selected:
            self.output_dir_var.set(selected)

    def _open_output_dir(self) -> None:
        out_str = self.output_dir_var.get().strip()
        if not out_str:
            messagebox.showinfo(
                self._tr("dir_missing_title"), self._tr("dir_missing_msg")
            )
            return
        out_path = Path(out_str)
        if not out_path.exists():
            messagebox.showinfo(
                self._tr("dir_not_found_title"), self._tr("dir_not_found_msg")
            )
            return
        os.startfile(str(out_path))  # type: ignore[attr-defined]

    def _append_log(self, tag: str, message: str) -> None:
        timestamp = datetime.now().strftime("%H:%M:%S")
        line = f"[{timestamp}] [{tag}] {message}"
        self._log_lines.append(line)

        self.log_text.configure(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "\n", tag)
        self.log_text.see(tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _clear_log(self) -> None:
        self._log_lines.clear()
        self.log_text.configure(state=tk.NORMAL)
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state=tk.DISABLED)

    def _set_running_state(self, running: bool) -> None:
        self._is_running = running
        entry_state = tk.DISABLED if running else tk.NORMAL
        self.start_entry.configure(state=entry_state)
        self.end_entry.configure(state=entry_state)
        self.output_entry.configure(state=entry_state)
        self.browse_btn.configure(state=entry_state)
        self.delay_spin.configure(state=entry_state)
        self.skip_chk.configure(state=entry_state)
        self.save_log_chk.configure(state=entry_state)
        self.lang_btn.configure(state=entry_state)
        self.start_btn.configure(state=tk.DISABLED if running else tk.NORMAL)
        self.stop_btn.configure(state=tk.NORMAL if running else tk.DISABLED)

    def _start_download(self) -> None:
        if self._is_running:
            return

        try:
            sequence = parse_url_range(
                self.start_url_var.get(), self.end_url_var.get(), lang=self._lang
            )
        except ValueError as exc:
            messagebox.showerror(self._tr("invalid_urls_title"), str(exc))
            return

        if sequence.total_count > 5000:
            if not messagebox.askyesno(
                self._tr("large_batch_title"),
                self._tr("large_batch_msg", count=sequence.total_count),
            ):
                return

        out_dir_str = self.output_dir_var.get().strip()
        if not out_dir_str:
            messagebox.showerror(
                self._tr("missing_dir_title"), self._tr("missing_dir_msg")
            )
            return
        output_dir = Path(out_dir_str)

        try:
            delay_ms = max(0, int(self.delay_ms_var.get()))
        except (tk.TclError, ValueError):
            delay_ms = 150
        self.delay_ms_var.set(delay_ms)

        self._stop_event.clear()
        self.progress.configure(maximum=sequence.total_count, value=0)
        self._update_stats_text(0, sequence.total_count, DownloadStats())
        self._set_running_state(True)
        self._append_log(
            "INFO",
            self._tr("log_start", count=sequence.total_count, out_dir=output_dir),
        )

        skip_existing = self.skip_existing_var.get()
        save_log = self.save_log_var.get()
        active_lang = self._lang

        self._worker_thread = threading.Thread(
            target=self._worker_run,
            args=(sequence, output_dir, delay_ms, skip_existing, save_log, active_lang),
            daemon=True,
        )
        self._worker_thread.start()

    def _worker_run(
        self,
        sequence: UrlSequence,
        output_dir: Path,
        delay_ms: int,
        skip_existing: bool,
        save_log: bool,
        lang: str,
    ) -> None:
        def on_result(idx: int, total: int, result: DownloadResult, stats: DownloadStats) -> None:
            self._event_queue.put(("progress", (idx, total, result, stats)))

        try:
            stats, completed = run_download_batch(
                sequence,
                output_dir,
                delay_ms=delay_ms,
                skip_existing=skip_existing,
                stop_event=self._stop_event,
                on_result=on_result,
                lang=lang,
            )
            self._event_queue.put(("done", (stats, completed, output_dir, save_log)))
        except Exception as exc:
            self._event_queue.put(("fatal", str(exc)))

    def _stop_download(self) -> None:
        if self._is_running:
            self._stop_event.set()
            self._append_log("INFO", self._tr("log_stopping"))
            self.stop_btn.configure(state=tk.DISABLED)

    def _poll_queue(self) -> None:
        while True:
            try:
                kind, payload = self._event_queue.get_nowait()
            except queue.Empty:
                break

            if kind == "progress":
                idx, total, result, stats = payload  # type: ignore[misc]
                self.progress.configure(value=idx)
                self._update_stats_text(idx, total, stats)
                self._append_log(result.status, f"{result.filename} - {result.detail}")

            elif kind == "done":
                stats, completed, output_dir, save_log = payload  # type: ignore[misc]
                status_msg = (
                    self._tr("status_done") if completed else self._tr("status_stopped")
                )
                self._append_log(
                    "INFO",
                    self._tr(
                        "log_summary",
                        status=status_msg,
                        downloaded=stats.downloaded,
                        skipped=stats.skipped,
                        not_found=stats.not_found,
                        errors=stats.errors,
                    ),
                )
                if save_log:
                    self._write_log_file(output_dir)
                self._set_running_state(False)

            elif kind == "fatal":
                self._append_log("ERR", self._tr("fatal_err", err=payload))
                self._set_running_state(False)

        self.root.after(80, self._poll_queue)

    def _write_log_file(self, output_dir: Path) -> None:
        try:
            output_dir.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_path = output_dir / f"download_log_{stamp}.txt"
            log_path.write_text("\n".join(self._log_lines) + "\n", encoding="utf-8")
            self._append_log("INFO", self._tr("log_saved", filename=log_path.name))
        except OSError as exc:
            self._append_log("ERR", self._tr("log_save_err", err=exc))

    def _on_close(self) -> None:
        if self._is_running:
            if not messagebox.askyesno(
                self._tr("close_title"), self._tr("close_msg")
            ):
                return
            self._stop_event.set()
        self.root.destroy()


def _enable_dpi_awareness() -> None:
    try:
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main() -> None:
    """Application entry point."""
    _enable_dpi_awareness()
    root = tk.Tk()
    ImageDownloaderApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
