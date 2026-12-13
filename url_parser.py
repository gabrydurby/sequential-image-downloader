"""Parsing e generazione di sequenze di URL con numeri interi ordinati."""

from dataclasses import dataclass
from pathlib import Path
import re
from typing import Iterator
from urllib.parse import unquote, urlsplit


_INVALID_WIN_CHARS = re.compile(r'[<>:"/\\|?*]')


def _sanitize_filename(name: str) -> str:
    return _INVALID_WIN_CHARS.sub("_", name).strip()


@dataclass(frozen=True)
class UrlSequence:
    """Rappresenta una sequenza ordinata di URL numerati."""

    prefix: str
    suffix: str
    start_num: int
    end_num: int
    width: int

    @property
    def total_count(self) -> int:
        """Restituisce il numero totale di elementi nella sequenza."""
        return self.end_num - self.start_num + 1

    def format_number(self, number: int) -> str:
        """Formatta il numero rispettando l'eventuale padding di zeri iniziali."""
        return f"{number:0{self.width}d}" if self.width > 1 else str(number)

    def format_url(self, number: int) -> str:
        """Costruisce l'URL completo per un determinato numero intero."""
        return f"{self.prefix}{self.format_number(number)}{self.suffix}"

    def _raw_filename(self, number: int) -> str:
        url = self.format_url(number)
        path = unquote(urlsplit(url).path)
        return _sanitize_filename(Path(path).name)

    def filename_for(self, number: int) -> str:
        """Estrae un nome file univoco dall'URL per il numero specificato."""
        num_str = self.format_number(number)
        name = self._raw_filename(number)
        if not name:
            return f"image_{num_str}.jpg"

        # Se il numero variabile sta in una cartella o query string, il nome file
        # grezzo sarebbe identico per tutta la sequenza: aggiungi il numero al nome.
        if self.start_num != self.end_num and self._raw_filename(self.start_num) == self._raw_filename(
            self.end_num
        ):
            stem = Path(name).stem
            ext = Path(name).suffix or ".jpg"
            return f"{stem}_{num_str}{ext}"

        return name

    def iter_items(self) -> Iterator[tuple[int, int, str, str]]:
        """Genera (indice_1_based, numero, url, nome_file) per l'intera sequenza."""
        for idx, number in enumerate(range(self.start_num, self.end_num + 1), start=1):
            yield idx, number, self.format_url(number), self.filename_for(number)


_PARSER_MESSAGES = {
    "en": {
        "missing_urls": "Enter both the start URL and the end URL.",
        "invalid_start": "The start URL is not a valid HTTP/HTTPS URL.",
        "invalid_end": "The end URL is not a valid HTTP/HTTPS URL.",
        "no_number": "No number found in the URL.",
        "mismatch": "Both URLs must have the same structure and differ only by the integer number.",
        "reversed": "The start number ({start}) cannot be greater than the end number ({end}).",
    },
    "it": {
        "missing_urls": "Inserisci sia il link iniziale che il link finale.",
        "invalid_start": "Il link iniziale non è un URL HTTP/HTTPS valido.",
        "invalid_end": "Il link finale non è un URL HTTP/HTTPS valido.",
        "no_number": "Nessun numero trovato nel link.",
        "mismatch": "I due link devono avere la stessa struttura e differire solo per il numero intero.",
        "reversed": "Il numero iniziale ({start}) non può essere maggiore di quello finale ({end}).",
    },
    "es": {
        "missing_urls": "Introduce tanto el enlace inicial como el enlace final.",
        "invalid_start": "El enlace inicial no es una URL HTTP/HTTPS válida.",
        "invalid_end": "El enlace final no es una URL HTTP/HTTPS válida.",
        "no_number": "No se encontró ningún número en el enlace.",
        "mismatch": "Ambos enlaces deben tener la misma estructura y diferir solo en el número entero.",
        "reversed": "El número inicial ({start}) no puede ser mayor que el número final ({end}).",
    },
    "fr": {
        "missing_urls": "Saisissez l'URL de début et l'URL de fin.",
        "invalid_start": "L'URL de début n'est pas une URL HTTP/HTTPS valide.",
        "invalid_end": "L'URL de fin n'est pas une URL HTTP/HTTPS valide.",
        "no_number": "Aucun numéro trouvé dans l'URL.",
        "mismatch": "Les deux URL doivent avoir la même structure et ne différer que par le nombre entier.",
        "reversed": "Le numéro de début ({start}) ne peut pas être supérieur au numéro de fin ({end}).",
    },
}


def _msg(lang: str, key: str, **kwargs: object) -> str:
    table = _PARSER_MESSAGES.get(lang, _PARSER_MESSAGES["en"])
    return table[key].format(**kwargs)


def _validate_http_url(url: str, label_key: str, lang: str) -> None:
    parsed = urlsplit(url)
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError(_msg(lang, label_key))


def parse_url_range(start_url: str, end_url: str, lang: str = "en") -> UrlSequence:
    """Analizza link iniziale e finale e individua l'intervallo numerico intero.

    Supporta zeri iniziali (es. 0001 -> 0150), cambi di cifra (es. 9 -> 15 o
    0999 -> 1005) e numeri posizionati in qualunque punto dell'URL.
    """
    start = start_url.strip()
    end = end_url.strip()

    if not start or not end:
        raise ValueError(_msg(lang, "missing_urls"))

    _validate_http_url(start, "invalid_start", lang)
    _validate_http_url(end, "invalid_end", lang)

    if start == end:
        matches = list(re.finditer(r"\d+", start))
        if not matches:
            raise ValueError(_msg(lang, "no_number"))
        last = matches[-1]
        num_str = last.group(0)
        num = int(num_str)
        return UrlSequence(
            prefix=start[: last.start()],
            suffix=start[last.end() :],
            start_num=num,
            end_num=num,
            width=len(num_str) if len(num_str) > 1 and num_str.startswith("0") else 1,
        )

    min_len = min(len(start), len(end))
    lcp = 0
    while lcp < min_len and start[lcp] == end[lcp]:
        lcp += 1

    # Se il prefisso comune ha inglobato cifre iniziali (es. '00' in 0001 vs 0010),
    # arretra fino all'inizio del blocco numerico.
    while lcp > 0 and start[lcp - 1].isdigit():
        lcp -= 1

    lcs = 0
    while (
        lcs < (len(start) - lcp)
        and lcs < (len(end) - lcp)
        and start[len(start) - 1 - lcs] == end[len(end) - 1 - lcs]
    ):
        lcs += 1

    # Se il suffisso comune ha inglobato cifre finali (es. '0' in 10 vs 20),
    # riduci il suffisso finché non esce dal blocco numerico.
    while lcs > 0 and (
        start[len(start) - lcs].isdigit() or end[len(end) - lcs].isdigit()
    ):
        lcs -= 1

    start_mid = start[lcp : len(start) - lcs]
    end_mid = end[lcp : len(end) - lcs]

    if not start_mid or not end_mid or not start_mid.isdigit() or not end_mid.isdigit():
        raise ValueError(_msg(lang, "mismatch"))

    start_num = int(start_mid)
    end_num = int(end_mid)

    if start_num > end_num:
        raise ValueError(_msg(lang, "reversed", start=start_num, end=end_num))

    if len(start_mid) > 1 and start_mid.startswith("0"):
        width = len(start_mid)
    elif len(end_mid) > 1 and end_mid.startswith("0"):
        width = len(end_mid)
    else:
        width = 1

    return UrlSequence(
        prefix=start[:lcp],
        suffix=start[len(start) - lcs :],
        start_num=start_num,
        end_num=end_num,
        width=width,
    )
