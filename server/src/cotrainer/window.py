"""The page in a window of its own, drawn by what the system brings: WebKit on the Mac, WebView2 on Windows."""

import os
import sys
import webbrowser
from collections.abc import Callable
from pathlib import Path

from . import history

TITLE = "FM CoTrainer"
_ICON = Path(__file__).parent / "icon.ico"
_PATIENCE = 60


class NoWindow(Exception):
    """Why there can't be a window here."""


class Window:
    def __init__(self, address: str, closing: Callable[[], None]):
        """Prepares the window. closing is called when the user closes it or quits, before the program ends."""
        if sys.platform not in ("darwin", "win32"):
            raise NoWindow("nur auf dem Mac und unter Windows")
        try:
            if sys.platform == "win32":
                _check_webview2()
                # Without a name of its own the taskbar takes the window for Python's.
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("com.github.hennischd.fm-cotrainer")
            else:
                _call_app_by_name()
            import webview
            webview.settings["ALLOW_DOWNLOADS"] = True  # the picture of the season
            screen = webview.screens[0]
            self._webview, self._address, self._minimized = webview, address, False
            self._window = webview.create_window(
                TITLE, address, width=min(1320, int(screen.width * 0.92)), height=min(900, int(screen.height * 0.85)),
                min_size=(420, 400), background_color="#0b1220", text_select=True)
        except NoWindow:
            raise
        except Exception as error:  # whatever the system lacks, the browser still works
            raise NoWindow(repr(error)) from error
        events = self._window.events
        events.closing += lambda: closing()  # its result would decide whether the window may close
        events.minimized += lambda: self._remember(True)
        events.restored += lambda: self._remember(False)
        events.maximized += lambda: self._remember(False)

    def run(self) -> None:
        """Shows the window until it is closed. Has to be called on the main thread."""
        self._webview.start(
            self._watch, private_mode=False, storage_path=str(history.folder() / "window"), icon=str(_ICON))

    def show(self) -> None:
        """Brings the window to the front."""
        if self._minimized:
            self._window.restore()
        self._window.show()

    def _remember(self, minimized: bool) -> None:
        self._minimized = minimized

    def _watch(self) -> None:
        if not self._window.events.loaded.wait(_PATIENCE):
            print("Das Fenster bleibt leer, die Seite kommt deshalb in den Browser.", flush=True)
            webbrowser.open(self._address)


def _check_webview2() -> None:
    """Without WebView2 the window would be drawn by Internet Explorer, which can't show this page."""
    from webview.platforms import edgechromium  # noqa: F401, loads the libraries for the next line
    from Microsoft.Web.WebView2.Core import CoreWebView2Environment
    try:
        CoreWebView2Environment.GetAvailableBrowserVersionString()
    except Exception as error:
        raise NoWindow("es fehlt die WebView2-Laufzeit von Microsoft") from error


def _call_app_by_name() -> None:
    """The menu bar would say Python otherwise. Has to happen before the app exists."""
    from Foundation import NSBundle
    bundle = NSBundle.mainBundle()
    (bundle.localizedInfoDictionary() or bundle.infoDictionary())["CFBundleName"] = TITLE
