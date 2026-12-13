"""Motore di download sequenziale delle immagini."""

from dataclasses import dataclass
from http.client import HTTPException
from pathlib import Path
import threading
import time
from typing import Callable, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from url_parser import UrlSequence

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:133.0) "
    "Gecko/20100101 Firefox/133.0"
)
FALLBACK_USER_AGENT = "Mozilla/5.0"


@dataclass
class DownloadStats:
    """Statistiche aggregate della sessione di download."""

    downloaded: int = 0
    not_found: int = 0
    skipped: int = 0
    errors: int = 0


@dataclass(frozen=True)
class DownloadResult:
    """Esito del download di una singola immagine."""

    status: str  # "OK", "SKIP", "404", "ERR"
    filename: str
    url: str
    size_bytes: int = 0
    detail: str = ""


def format_size(num_bytes: int) -> str:
    """Formatta la dimensione in byte in formato leggibile."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


_DOWNLOADER_MESSAGES = {
    "en": {
        "already_exists": "already exists",
        "html_response": "HTML response instead of an image",
        "empty_response": "empty response from server",
        "downloaded": "downloaded ({size})",
        "not_found": "not found (HTTP 404)",
        "incomplete_http": "incomplete HTTP response: {err}",
        "network_error": "network error: {err}",
        "io_error": "I/O error: {err}",
        "unknown_error": "unknown error during download",
    },
    "it": {
        "already_exists": "già presente",
        "html_response": "risposta HTML invece di un'immagine",
        "empty_response": "risposta vuota dal server",
        "downloaded": "scaricata ({size})",
        "not_found": "non trovata (HTTP 404)",
        "incomplete_http": "risposta HTTP incompleta: {err}",
        "network_error": "errore di rete: {err}",
        "io_error": "errore I/O: {err}",
        "unknown_error": "errore sconosciuto durante il download",
    },
    "es": {
        "already_exists": "ya existe",
        "html_response": "respuesta HTML en lugar de una imagen",
        "empty_response": "respuesta vacía del servidor",
        "downloaded": "descargada ({size})",
        "not_found": "no encontrada (HTTP 404)",
        "incomplete_http": "respuesta HTTP incompleta: {err}",
        "network_error": "error de red: {err}",
        "io_error": "error de E/S: {err}",
        "unknown_error": "error desconocido durante la descarga",
    },
    "fr": {
        "already_exists": "déjà existant",
        "html_response": "réponse HTML au lieu d'une image",
        "empty_response": "réponse vide du serveur",
        "downloaded": "téléchargée ({size})",
        "not_found": "introuvable (HTTP 404)",
        "incomplete_http": "réponse HTTP incomplète : {err}",
        "network_error": "erreur réseau : {err}",
        "io_error": "erreur d'E/S : {err}",
        "unknown_error": "erreur inconnue lors du téléchargement",
    },
}


def _dmsg(lang: str, key: str, **kwargs: object) -> str:
    table = _DOWNLOADER_MESSAGES.get(lang, _DOWNLOADER_MESSAGES["en"])
    return table[key].format(**kwargs)


def download_single_image(
    url: str,
    dest_path: Path,
    *,
    skip_existing: bool = True,
    timeout: float = 20.0,
    user_agent: str = DEFAULT_USER_AGENT,
    lang: str = "en",
) -> DownloadResult:
    """Scarica una singola immagine scrivendo su file temporaneo prima di rinominare."""
    filename = dest_path.name

    if skip_existing and dest_path.exists() and dest_path.stat().st_size > 0:
        return DownloadResult(
            status="SKIP",
            filename=filename,
            url=url,
            size_bytes=dest_path.stat().st_size,
            detail=_dmsg(lang, "already_exists"),
        )

    temp_path = dest_path.with_name(f".{filename}.part")
    agents_to_try = [user_agent]
    if user_agent == DEFAULT_USER_AGENT:
        agents_to_try.append(FALLBACK_USER_AGENT)

    for attempt_idx, current_ua in enumerate(agents_to_try):
        req = Request(
            url,
            headers={
                "User-Agent": current_ua,
                "Accept": "image/avif,image/webp,image/png,image/svg+xml,image/*;q=0.8,*/*;q=0.5",
            },
        )
        try:
            with urlopen(req, timeout=timeout) as response:
                headers = getattr(response, "headers", None)
                content_type = (
                    headers.get("Content-Type", "") if headers is not None else ""
                ).lower()
                if content_type.startswith("text/html"):
                    return DownloadResult(
                        status="ERR",
                        filename=filename,
                        url=url,
                        detail=_dmsg(lang, "html_response"),
                    )

                data = response.read()
                if not data:
                    return DownloadResult(
                        status="ERR",
                        filename=filename,
                        url=url,
                        detail=_dmsg(lang, "empty_response"),
                    )
                temp_path.write_bytes(data)
                temp_path.replace(dest_path)
                return DownloadResult(
                    status="OK",
                    filename=filename,
                    url=url,
                    size_bytes=len(data),
                    detail=_dmsg(lang, "downloaded", size=format_size(len(data))),
                )
        except HTTPError as exc:
            try:
                exc.close()
            except Exception:
                pass
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            if exc.code == 404:
                return DownloadResult(
                    status="404",
                    filename=filename,
                    url=url,
                    detail=_dmsg(lang, "not_found"),
                )
            return DownloadResult(
                status="ERR",
                filename=filename,
                url=url,
                detail=f"HTTP {exc.code}: {exc.reason}",
            )
        except HTTPException as exc:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            if attempt_idx + 1 < len(agents_to_try):
                continue
            return DownloadResult(
                status="ERR",
                filename=filename,
                url=url,
                detail=_dmsg(lang, "incomplete_http", err=exc),
            )
        except URLError as exc:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            return DownloadResult(
                status="ERR",
                filename=filename,
                url=url,
                detail=_dmsg(lang, "network_error", err=exc.reason),
            )
        except OSError as exc:
            if temp_path.exists():
                temp_path.unlink(missing_ok=True)
            return DownloadResult(
                status="ERR",
                filename=filename,
                url=url,
                detail=_dmsg(lang, "io_error", err=exc),
            )

    return DownloadResult(
        status="ERR",
        filename=filename,
        url=url,
        detail=_dmsg(lang, "unknown_error"),
    )


def run_download_batch(
    sequence: UrlSequence,
    output_dir: Path,
    *,
    delay_ms: int = 150,
    skip_existing: bool = True,
    stop_event: Optional[threading.Event] = None,
    on_result: Optional[Callable[[int, int, DownloadResult, DownloadStats], None]] = None,
    lang: str = "en",
) -> tuple[DownloadStats, bool]:
    """Esegue il download ordinato di tutta la sequenza.

    Restituisce (statistiche, completato_senza_interruzione).
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    stats = DownloadStats()
    total = sequence.total_count
    delay_sec = max(0, delay_ms) / 1000.0

    for idx, _num, url, filename in sequence.iter_items():
        if stop_event is not None and stop_event.is_set():
            return stats, False

        dest_path = output_dir / filename
        result = download_single_image(
            url,
            dest_path,
            skip_existing=skip_existing,
            lang=lang,
        )

        if result.status == "OK":
            stats.downloaded += 1
        elif result.status == "SKIP":
            stats.skipped += 1
        elif result.status == "404":
            stats.not_found += 1
        else:
            stats.errors += 1

        if on_result is not None:
            on_result(idx, total, result, stats)

        if idx < total and delay_sec > 0 and result.status != "SKIP":
            if stop_event is not None:
                if stop_event.wait(delay_sec):
                    return stats, False
            else:
                time.sleep(delay_sec)

    return stats, True
