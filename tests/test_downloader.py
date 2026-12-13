"""Test automatici per il parser URL e il motore di download."""

from http.client import IncompleteRead, RemoteDisconnected
from io import BytesIO
from pathlib import Path
import tempfile
import threading
import tkinter as tk
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from app import ImageDownloaderApp
from downloader import run_download_batch
from url_parser import parse_url_range


class TestUrlParser(unittest.TestCase):
    def test_standard_zero_padded_range(self) -> None:
        seq = parse_url_range(
            "https://example.com/images/IMG-0001.jpg",
            "https://example.com/images/IMG-0150.jpg",
        )
        self.assertEqual(seq.total_count, 150)
        self.assertEqual(seq.width, 4)
        self.assertEqual(
            seq.format_url(1),
            "https://example.com/images/IMG-0001.jpg",
        )
        self.assertEqual(
            seq.format_url(150),
            "https://example.com/images/IMG-0150.jpg",
        )
        self.assertEqual(seq.filename_for(7), "IMG-0007.jpg")

    def test_leading_zeros_not_eaten_by_common_prefix(self) -> None:
        seq = parse_url_range(
            "https://example.com/IMG-0001.jpg",
            "https://example.com/IMG-0010.jpg",
        )
        self.assertEqual(seq.start_num, 1)
        self.assertEqual(seq.end_num, 10)
        self.assertEqual(seq.width, 4)
        self.assertEqual(seq.format_url(9), "https://example.com/IMG-0009.jpg")
        self.assertEqual(seq.format_url(10), "https://example.com/IMG-0010.jpg")

    def test_trailing_zero_not_eaten_by_common_suffix(self) -> None:
        seq = parse_url_range(
            "https://example.com/img10.jpg",
            "https://example.com/img20.jpg",
        )
        self.assertEqual(seq.start_num, 10)
        self.assertEqual(seq.end_num, 20)
        self.assertEqual(seq.width, 1)
        self.assertEqual(seq.format_url(15), "https://example.com/img15.jpg")

    def test_unpadded_digit_growth(self) -> None:
        seq = parse_url_range(
            "https://example.com/card-9.png",
            "https://example.com/card-12.png",
        )
        self.assertEqual(seq.total_count, 4)
        self.assertEqual(
            [url for _, _, url, _ in seq.iter_items()],
            [
                "https://example.com/card-9.png",
                "https://example.com/card-10.png",
                "https://example.com/card-11.png",
                "https://example.com/card-12.png",
            ],
        )

    def test_same_url_single_item(self) -> None:
        seq = parse_url_range(
            "https://example.com/IMG-0005.jpg",
            "https://example.com/IMG-0005.jpg",
        )
        self.assertEqual(seq.total_count, 1)
        self.assertEqual(seq.format_url(5), "https://example.com/IMG-0005.jpg")

    def test_number_in_path_does_not_interfere(self) -> None:
        seq = parse_url_range(
            "https://example.com/2026/WM-0001.jpg",
            "https://example.com/2026/WM-0003.jpg",
        )
        self.assertEqual(seq.total_count, 3)
        self.assertEqual(seq.format_url(2), "https://example.com/2026/WM-0002.jpg")

    def test_padded_start_crossing_into_more_digits(self) -> None:
        seq = parse_url_range(
            "https://example.com/WM-0001.jpg",
            "https://example.com/WM-10000.jpg",
        )
        self.assertEqual(seq.width, 4)
        self.assertEqual(seq.format_url(1), "https://example.com/WM-0001.jpg")
        self.assertEqual(seq.format_url(9999), "https://example.com/WM-9999.jpg")
        self.assertEqual(seq.format_url(10000), "https://example.com/WM-10000.jpg")

    def test_filename_collision_when_number_in_folder_or_query(self) -> None:
        seq_folder = parse_url_range(
            "https://example.com/cards/0001/front.jpg",
            "https://example.com/cards/0003/front.jpg",
        )
        self.assertEqual(seq_folder.filename_for(1), "front_0001.jpg")
        self.assertEqual(seq_folder.filename_for(2), "front_0002.jpg")

        seq_query = parse_url_range(
            "https://example.com/img.php?id=1",
            "https://example.com/img.php?id=3",
        )
        self.assertEqual(seq_query.filename_for(1), "img_1.php")
        self.assertEqual(seq_query.filename_for(2), "img_2.php")

    def test_invalid_inputs_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            parse_url_range("", "https://example.com/1.jpg")
        with self.assertRaises(ValueError):
            parse_url_range("ftp://example.com/1.jpg", "ftp://example.com/2.jpg")
        with self.assertRaises(ValueError):
            parse_url_range(
                "https://example.com/a-0001.jpg",
                "https://example.com/b-0002.jpg",
            )
        with self.assertRaises(ValueError):
            parse_url_range(
                "https://example.com/0010.jpg",
                "https://example.com/0002.jpg",
            )


class TestDownloaderBatch(unittest.TestCase):
    def test_download_ok_404_and_skip_existing(self) -> None:
        files = {
            "https://example.com/img/WM-0001.jpg": b"fake-jpeg-1",
            "https://example.com/img/WM-0003.jpg": b"fake-jpeg-3",
        }

        class FakeResponse(BytesIO):
            def __enter__(self) -> "FakeResponse":
                return self

            def __exit__(self, *args: object) -> None:
                self.close()

        def fake_urlopen(req: object, timeout: float = 20.0) -> FakeResponse:
            url = getattr(req, "full_url", str(req))
            if url in files:
                return FakeResponse(files[url])
            raise HTTPError(url, 404, "Not Found", hdrs=None, fp=None)  # type: ignore[arg-type]

        seq = parse_url_range(
            "https://example.com/img/WM-0001.jpg",
            "https://example.com/img/WM-0003.jpg",
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            # Pre-popola WM-0001.jpg per verificare skip_existing
            (out_dir / "WM-0001.jpg").write_bytes(b"already-here")

            with patch("downloader.urlopen", side_effect=fake_urlopen):
                stats, completed = run_download_batch(
                    seq,
                    out_dir,
                    delay_ms=0,
                    skip_existing=True,
                )

            self.assertTrue(completed)
            self.assertEqual(stats.skipped, 1)
            self.assertEqual(stats.not_found, 1)
            self.assertEqual(stats.downloaded, 1)
            self.assertEqual(stats.errors, 0)
            self.assertEqual((out_dir / "WM-0001.jpg").read_bytes(), b"already-here")
            self.assertEqual((out_dir / "WM-0003.jpg").read_bytes(), b"fake-jpeg-3")
            self.assertFalse((out_dir / "WM-0002.jpg").exists())

    def test_html_response_and_incomplete_read_handled_as_errors(self) -> None:
        class FakeHtmlResponse(BytesIO):
            headers = {"Content-Type": "text/html; charset=utf-8"}

            def __enter__(self) -> "FakeHtmlResponse":
                return self

            def __exit__(self, *args: object) -> None:
                self.close()

        class FakeBrokenResponse:
            headers = {"Content-Type": "image/jpeg"}

            def __enter__(self) -> "FakeBrokenResponse":
                return self

            def __exit__(self, *args: object) -> None:
                pass

            def read(self) -> bytes:
                raise IncompleteRead(b"partial")

        def fake_urlopen(req: object, timeout: float = 20.0) -> object:
            url = getattr(req, "full_url", str(req))
            if url.endswith("0001.jpg"):
                return FakeHtmlResponse(b"<html>404</html>")
            return FakeBrokenResponse()

        seq = parse_url_range(
            "https://example.com/WM-0001.jpg",
            "https://example.com/WM-0002.jpg",
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            with patch("downloader.urlopen", side_effect=fake_urlopen):
                stats, completed = run_download_batch(seq, out_dir, delay_ms=0)

            self.assertTrue(completed)
            self.assertEqual(stats.errors, 2)
            self.assertEqual(stats.downloaded, 0)
            self.assertFalse((out_dir / "WM-0001.jpg").exists())
            self.assertFalse((out_dir / "WM-0002.jpg").exists())

    def test_stop_event_interrupts_batch(self) -> None:
        class FakeImgResponse(BytesIO):
            headers = {"Content-Type": "image/jpeg"}

            def __enter__(self) -> "FakeImgResponse":
                return self

            def __exit__(self, *args: object) -> None:
                self.close()

        stop = threading.Event()
        seq = parse_url_range(
            "https://example.com/WM-0001.jpg",
            "https://example.com/WM-0005.jpg",
        )

        def on_res(idx: int, _total: int, _res: object, _stats: object) -> None:
            if idx == 2:
                stop.set()

        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            with patch(
                "downloader.urlopen",
                side_effect=lambda *args, **kwargs: FakeImgResponse(b"jpgdata"),
            ):
                stats, completed = run_download_batch(
                    seq,
                    out_dir,
                    delay_ms=0,
                    stop_event=stop,
                    on_result=on_res,
                )

            self.assertFalse(completed)
            self.assertEqual(stats.downloaded, 2)

    def test_remote_disconnected_retries_with_fallback_user_agent(self) -> None:
        class FakeImgResponse(BytesIO):
            headers = {"Content-Type": "image/jpeg"}

            def __enter__(self) -> "FakeImgResponse":
                return self

            def __exit__(self, *args: object) -> None:
                self.close()

        seen_uas: list[str] = []

        def fake_urlopen(req: object, timeout: float = 20.0) -> object:
            ua = req.get_header("User-agent")  # type: ignore[attr-defined]
            seen_uas.append(ua)
            if len(seen_uas) == 1:
                raise RemoteDisconnected("Remote end closed connection without response")
            return FakeImgResponse(b"recovered-image")

        seq = parse_url_range(
            "https://example.com/WM-0001.jpg",
            "https://example.com/WM-0001.jpg",
        )
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            with patch("downloader.urlopen", side_effect=fake_urlopen):
                stats, completed = run_download_batch(seq, out_dir, delay_ms=0)

            self.assertTrue(completed)
            self.assertEqual(stats.downloaded, 1)
            self.assertEqual(stats.errors, 0)
            self.assertEqual(len(seen_uas), 2)
            self.assertNotEqual(seen_uas[0], seen_uas[1])
            self.assertEqual((out_dir / "WM-0001.jpg").read_bytes(), b"recovered-image")


class TestGuiSmoke(unittest.TestCase):
    def test_gui_defaults_to_dark_mode_english_and_settings_switch_all_languages(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            prefs_file = Path(tmp) / "prefs.json"
            with patch("app.PREFS_PATH", prefs_file):
                root = tk.Tk()
                try:
                    root.withdraw()
                    app = ImageDownloaderApp(root)
                    self.assertTrue(app._dark_mode)
                    self.assertEqual(app._lang, "en")
                    self.assertEqual(root.title(), "Sequential Image Downloader")
                    self.assertEqual(app.title_label.cget("text"), "Sequential Image Downloader")
                    self.assertEqual(app.settings_btn.cget("text"), "⚙")
                    self.assertEqual(app.log_text.cget("background"), "#0d1117")

                    app.start_url_var.set("https://example.com/images/IMG-0001.jpg")
                    app.end_url_var.set("https://example.com/images/IMG-0050.jpg")
                    root.update_idletasks()
                    self.assertIn("50 images", app.preview_var.get())

                    # Build Settings popup menu and test switching languages
                    menu = app._build_settings_menu()
                    self.assertIsInstance(menu, tk.Menu)
                    self.assertEqual(menu.entrycget(0, "label"), "Language")
                    self.assertIsNotNone(app._lang_submenu)
                    self.assertEqual(app._lang_submenu.index("end"), 3)

                    for code, expected_title, expected_lang_label, expected_word in [
                        ("it", "Scaricatore Immagini Sequenziali", "Lingua", "immagini"),
                        ("es", "Descargador de Imágenes Secuenciales", "Idioma", "imágenes"),
                        ("fr", "Téléchargeur d'Images Séquentielles", "Langue", "images"),
                        ("en", "Sequential Image Downloader", "Language", "images"),
                    ]:
                        app._set_language(code)
                        updated_menu = app._build_settings_menu()
                        root.update_idletasks()
                        self.assertEqual(root.title(), expected_title)
                        self.assertEqual(app.title_label.cget("text"), expected_title)
                        self.assertEqual(updated_menu.entrycget(0, "label"), expected_lang_label)
                        self.assertIn(expected_word, app.preview_var.get())

                    # Switch to Light Mode and back to Dark Mode
                    app._set_theme(False)
                    root.update_idletasks()
                    self.assertFalse(app._dark_mode)
                    self.assertEqual(app.log_text.cget("background"), "#ffffff")
                    self.assertTrue(prefs_file.exists())

                    app._set_theme(True)
                    root.update_idletasks()
                    self.assertTrue(app._dark_mode)
                    self.assertEqual(app.log_text.cget("background"), "#0d1117")
                finally:
                    root.destroy()


if __name__ == "__main__":
    unittest.main()
