"""Opens the co-trainer in its real window, tries what only a real one can show, and closes it. Only for the CI.

Run from server/: uv run python ../scripts/test_window.py [<picture>]
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request

ADDRESS = "http://localhost:5128/"


def ask(path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        ADDRESS + path, headers={"Origin": ADDRESS.rstrip("/")}, data=None if body is None else json.dumps(body).encode())
    with urllib.request.urlopen(request, timeout=10) as answer:
        return json.load(answer)


def inside() -> None:
    """The co-trainer itself, with someone at its window."""
    from cotrainer import web
    opened: list[str] = []
    web.webbrowser.open = lambda address, *_: opened.append(address)

    def until(what: str, done) -> None:
        deadline = time.monotonic() + 60
        while not done():
            if time.monotonic() > deadline:
                raise AssertionError(f"Waited in vain: {what}; opened in the browser: {opened}")
            time.sleep(0.3)

    def visit() -> None:
        import webview
        until("window", lambda: webview.windows and webview.windows[0].events.loaded.is_set())
        window = webview.windows[0]

        def run(code):  # not window.evaluate_js: that uses eval(), which the page forbids
            return window.gui.evaluate_js(f"pywebview.stringify({code})", window.uid, True)

        until("texts", lambda: run("document.getElementById('chat').textContent") not in ("", None))
        # A question that needs no game to be answered.
        assert run("document.querySelector('#settings [name=open_in]:checked').value") == "window"
        assert run("window.isSecureContext && !!navigator.clipboard && 'showPopover' in HTMLElement.prototype")
        assert ask("api/settings") == {"open_in": "window", "window": True}
        run("document.getElementById('settings').showPopover()")
        time.sleep(2)
        if len(sys.argv) > 2:
            picture(sys.argv[2])
        run("document.querySelector('#settings [value=browser]').click()")
        until("setting", lambda: ask("api/settings")["open_in"] == "browser")
        run("document.querySelector('#about a').click()")
        until("link", lambda: any(address.startswith("https://github.com/") for address in opened))
        run("openApp('claude://claude.ai/new?q=a%20b')")
        until("app", lambda: "claude://claude.ai/new?q=a%20b" in opened)
        # Another start of the co-trainer finds this one and shows its window.
        subprocess.run([sys.executable, "-m", "cotrainer.web"], check=True, timeout=60)
        assert ADDRESS not in opened, "The second start opened a browser."
        if sys.platform == "darwin":
            from AppKit import NSApp, NSSavePanel
            from PyObjCTools import AppHelper
            run("(() => { const a = el('a', { href: URL.createObjectURL(new Blob(['x'])), download: 'x.png' }); document.body.append(a); a.click(); })()")
            until("save panel", lambda: isinstance(NSApp.modalWindow(), NSSavePanel))
            AppHelper.callAfter(NSApp.modalWindow().cancel_, None)
            until("save panel to go", lambda: NSApp.modalWindow() is None)
        print("Closing.", flush=True)
        if sys.platform == "darwin":
            AppHelper.callAfter(window.native.performClose_, None)
        else:
            window.destroy()

    def visitor() -> None:
        try:
            visit()
        except BaseException:
            traceback.print_exc()
            sys.stderr.flush()
            os._exit(1)

    threading.Thread(target=visitor, daemon=True).start()
    web.main()


def picture(path: str) -> None:
    if sys.platform == "darwin":
        subprocess.run(["screencapture", "-x", path], check=False)
    else:
        subprocess.run(["powershell", "-NoProfile", "-Command", (
            "Add-Type -AssemblyName System.Windows.Forms, System.Drawing; $s = [Windows.Forms.Screen]::PrimaryScreen.Bounds; "
            "$b = New-Object Drawing.Bitmap $s.Width, $s.Height; [Drawing.Graphics]::FromImage($b).CopyFromScreen(0, 0, 0, 0, $b.Size); "
            f"$b.Save('{path}')")], check=False)


def main() -> None:
    if not os.environ.get("CI"):
        sys.exit("Only for the CI.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as data:
        ended = subprocess.run(
            [sys.executable, __file__, "inside", *sys.argv[1:]], env=os.environ | {"COTRAINER_DATA": data, "PYTHONIOENCODING": "utf-8"},
            stdout=subprocess.PIPE, encoding="utf-8", timeout=300)
    print(ended.stdout)
    assert ended.returncode == 0, ended.returncode
    assert ended.stdout.rstrip().endswith("der Co-Trainer ist beendet.")
    try:
        ask("api/version")
    except OSError:
        print("Closing the window ended the co-trainer.")
    else:
        sys.exit("The page still answers.")


if __name__ == "__main__":
    inside() if sys.argv[1:2] == ["inside"] else main()
