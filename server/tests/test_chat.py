"""The conversation on the page, with Claude Code replaced by a small program that writes the same kind of output."""

import http.client
import json
import subprocess
import sys
import threading

import pytest

from cotrainer import chat, web
from cotrainer.bridge import Bridge

FAKE = """
import json, pathlib, sys
here = pathlib.Path(__file__).parent
question = sys.stdin.buffer.read().decode("utf-8")  # as Claude Code reads it, also on Windows
calls = here / "calls.json"
earlier = json.loads(calls.read_text()) if calls.exists() else []
arguments = sys.argv[1:]
tools = json.loads(pathlib.Path(arguments[arguments.index("--mcp-config") + 1]).read_text())
calls.write_text(json.dumps(earlier + [{"question": question, "arguments": arguments, "tools": tools}]))
def say(**event): print(json.dumps(event), flush=True)
def part(**event): say(type="stream_event", event=event)
mode = (here / "mode").read_text()
if mode == "silent": sys.exit("something broke")
if mode == "forgotten" and "--resume" in arguments:
    say(type="result", is_error=True, errors=["No conversation found with session ID: 1"]); sys.exit(1)
say(type="system", subtype="init", mcp_servers=[{"name": "fm-cotrainer", "status": "failed" if mode == "tools" else "connected"}])
if mode == "signed_out":
    say(type="result", is_error=True, result="Not logged in \\u00b7 Please run /login"); sys.exit(1)
if mode == "limit":
    say(type="rate_limit_event", rate_limit_info={"status": "rejected"}); sys.exit(1)
part(type="content_block_start", content_block={"type": "text"})
part(type="content_block_delta", delta={"type": "text_delta", "text": "Moment."})
part(type="content_block_start", content_block={"type": "tool_use", "name": "mcp__fm-cotrainer__fm_status"})
part(type="content_block_start", content_block={"type": "text"})
part(type="content_block_delta", delta={"type": "text_delta", "text": "K\\u00f6ln."})
say(type="result", is_error=False, session_id="session-%d" % (len(earlier) + 1))
"""


class Claude:
    def __init__(self, folder):
        self.folder = folder
        (folder / "claude.py").write_text(FAKE, encoding="utf-8")
        self.mode("fine")

    def mode(self, mode):
        (self.folder / "mode").write_text(mode)

    def calls(self):
        return json.loads((self.folder / "calls.json").read_text())


@pytest.fixture
def claude(tmp_path, monkeypatch):
    monkeypatch.setenv("COTRAINER_DATA", str(tmp_path / "data"))
    start = subprocess.Popen
    monkeypatch.setattr(chat, "program", lambda: "claude")
    monkeypatch.setattr(chat.subprocess, "Popen", lambda command, **given: start(
        [sys.executable, str(tmp_path / "claude.py"), *command[1:]], **given))
    return Claude(tmp_path)


@pytest.fixture
def post(claude):
    server = web.PageServer(Bridge("http://localhost:1"), port=0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    own = f"http://127.0.0.1:{server.server_port}"

    def send(path, body=None, method="POST", origin=own):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=20)
        connection.request(method, path, json.dumps(body or {}), {"Origin": origin} if origin else {})
        answer = connection.getresponse()
        text = answer.read().decode()
        connection.close()
        return answer.status, [json.loads(line) for line in text.splitlines()] if answer.status != 403 else text

    yield send
    server.shutdown()
    server.server_close()


def test_answers_and_goes_on_where_it_was(post, claude):
    status, events = post("/api/chat", {"question": "Wen führe ich, Größe egal?"})
    assert status == 200
    assert events == [{"text": "Moment."}, {"reading": "mcp__fm-cotrainer__fm_status"}, {"text": "\n\n"}, {"text": "Köln."}, {"done": "yes"}]
    post("/api/chat", {"question": "Und jetzt?"})
    first, second = claude.calls()
    assert first["question"] == "Wen führe ich, Größe egal?"
    assert "--resume" not in first["arguments"]
    assert second["arguments"][-2:] == ["--resume", "session-1"]
    assert post("/api/chat", method="GET")[1][0]["messages"] == [
        {"from": "user", "text": "Wen führe ich, Größe egal?"}, {"from": "claude", "text": "Moment.\n\nKöln."},
        {"from": "user", "text": "Und jetzt?"}, {"from": "claude", "text": "Moment.\n\nKöln."}]


def test_gives_claude_the_game_and_nothing_else(post, claude):
    post("/api/chat", {"question": "?"})
    call = claude.calls()[0]
    arguments = call["arguments"]
    given = dict(zip(arguments, arguments[1:]))
    assert given["--tools"] == given["--setting-sources"] == ""
    assert "--strict-mcp-config" in arguments
    assert given["--allowedTools"] == "mcp__fm-cotrainer"
    assert call["tools"] == {"mcpServers": {"fm-cotrainer": {"command": sys.executable, "args": ["-m", "cotrainer.server"]}}}


def test_starts_anew(post, claude):
    post("/api/chat", {"question": "?"})
    assert post("/api/chat/new")[0] == 200
    assert post("/api/chat", method="GET")[1] == [{"messages": []}]
    post("/api/chat", {"question": "?"})
    assert "--resume" not in claude.calls()[-1]["arguments"]


def test_asks_again_when_claude_forgot_the_conversation(post, claude):
    post("/api/chat", {"question": "eins"})
    claude.mode("forgotten")
    assert post("/api/chat", {"question": "zwei"})[1][-1] == {"done": "yes"}
    assert len(post("/api/chat", method="GET")[1][0]["messages"]) == 4


@pytest.mark.parametrize("mode, code", [("signed_out", "signed_out"), ("limit", "limit"), ("tools", "tools"), ("silent", "failed")])
def test_says_why_there_is_no_answer(post, claude, mode, code):
    claude.mode(mode)
    assert post("/api/chat", {"question": "?"})[1][-1]["code"] == code
    assert post("/api/chat", method="GET")[1] == [{"messages": []}]
    claude.mode("fine")
    assert post("/api/chat", {"question": "?"})[1][-1] == {"done": "yes"}


def test_says_when_claude_code_is_missing(post, monkeypatch):
    def missing():
        raise chat.ChatError("missing")

    monkeypatch.setattr(chat, "program", missing)
    assert post("/api/chat", {"question": "?"})[1][-1]["code"] == "missing"
    status, (answer,) = post("/api/chat/sign-in")
    assert (status, answer["code"]) == (503, "missing")


def test_answers_one_question_at_a_time(claude):
    talk = chat.Chat()
    first = talk.ask("eins")
    next(first)
    with pytest.raises(chat.ChatError, match="busy"):
        next(talk.ask("zwei"))
    with pytest.raises(chat.ChatError, match="busy"):
        talk.reset()
    first.close()
    talk.reset()


@pytest.mark.parametrize("origin", ["http://example.com", None])
def test_only_the_page_may_ask(post, claude, origin):
    assert post("/api/chat", {"question": "?"}, origin=origin)[0] == 403
    assert not (claude.folder / "calls.json").exists()


def test_refuses_an_empty_question(post):
    assert post("/api/chat", {"question": " "})[0] == post("/api/chat")[0] == 400


def test_uses_the_plan_of_the_user(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://example.com")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    monkeypatch.setenv("COTRAINER_URL", "kept")
    given = chat.environment()
    assert not any(name.startswith("ANTHROPIC_") for name in given)
    assert given["COTRAINER_URL"] == "kept"


def test_waits_for_the_tools():
    assert chat.environment()["MCP_CONNECTION_NONBLOCKING"] == "0"
