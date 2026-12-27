"""The choice between a window and the browser: kept in a file, offered on the page, followed at the start."""

import json
import sys
import threading
import urllib.error
import urllib.request

import pytest

from cotrainer import settings, web
from cotrainer.bridge import Bridge
from cotrainer.window import NoWindow, Window


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path))
    return tmp_path


@pytest.fixture
def server():
    server = web.PageServer(Bridge("http://localhost:1"), port=0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def ask(server, path, body=None, origin=None):
    address = f"http://127.0.0.1:{server.server_port}"
    request = urllib.request.Request(
        address + path, headers={"Origin": origin or address}, data=None if body is None else json.dumps(body).encode())
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=5) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, None


def test_opens_a_window_unless_told_otherwise():
    assert settings.load() == {"open_in": "window"}
    settings.save("open_in", "browser")
    assert settings.load() == {"open_in": "browser"}


@pytest.mark.parametrize("content", ["", "{", "[]", '{"open_in": "tab"}', '{"open_in": ["browser"]}'])
def test_survives_a_file_spoilt_by_hand(folder, content):
    (folder / "settings.json").write_text(content, encoding="utf-8")
    assert settings.load() == {"open_in": "window"}


def test_reads_a_file_saved_by_notepad_and_keeps_what_it_does_not_know(folder):
    (folder / "settings.json").write_text('{"open_in": "browser", "later": 1}', encoding="utf-8-sig")
    assert settings.load() == {"open_in": "browser"}
    settings.save("open_in", "window")
    assert json.loads((folder / "settings.json").read_text(encoding="utf-8")) == {"open_in": "window", "later": 1}


def test_page_reads_and_changes_the_choice(server):
    assert ask(server, "/api/settings") == (200, {"open_in": "window", "window": False})
    assert ask(server, "/api/settings", {"open_in": "browser"}) == (200, {"open_in": "browser"})
    assert settings.load() == {"open_in": "browser"}
    for wrong in ({}, [], {"open_in": "tab"}, {"open_in": 1}, {"other": "browser"}):
        assert ask(server, "/api/settings", wrong)[0] == 400
    assert ask(server, "/api/settings", {"open_in": "window"}, origin="http://example.com")[0] == 403
    assert settings.load() == {"open_in": "browser"}


def test_another_start_shows_the_page_where_it_is(server, monkeypatch):
    opened, shown = [], []
    monkeypatch.setattr(web.webbrowser, "open", opened.append)
    address = f"http://localhost:{server.server_port}/"
    web._show_running(address)
    assert opened == [address]
    server.window = type("Shown", (), {"show": lambda self: shown.append(True)})()
    web._show_running(address)
    assert shown == [True] and opened == [address]


class Started(Exception):
    pass


@pytest.fixture
def started(monkeypatch):
    """What main() opens; it ends where it would serve in the browser."""
    opened = []

    def serve(self):
        raise Started

    monkeypatch.setattr(web, "PORT", 0)
    monkeypatch.setattr(web, "PageServer", lambda bridge, make=web.PageServer: make(bridge, 0))
    monkeypatch.setattr(web.ThreadingHTTPServer, "serve_forever", serve)
    monkeypatch.setattr(web.webbrowser, "open", opened.append)
    return opened


def test_opens_the_browser_if_chosen(started, monkeypatch):
    monkeypatch.setattr(web, "Window", lambda *_: pytest.fail("opened a window"))
    settings.save("open_in", "browser")
    with pytest.raises(Started):
        web.main()
    assert len(started) == 1


def test_opens_the_browser_where_there_can_be_no_window(started, monkeypatch, capsys):
    def none(*_):
        raise NoWindow("kein WebView2")

    monkeypatch.setattr(web, "Window", none)
    with pytest.raises(Started):
        web.main()
    assert len(started) == 1
    assert "kein WebView2" in capsys.readouterr().out


@pytest.mark.skipif(sys.platform in ("darwin", "win32"), reason="there is a window")
def test_knows_where_there_is_no_window():
    with pytest.raises(NoWindow):
        Window("http://localhost/", lambda: None)
