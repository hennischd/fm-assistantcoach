"""The conversation on the page, with Claude Code and Codex replaced by small programs that write the same kind of output."""

import http.client
import json
import subprocess
import sys
import threading

import pytest

from cotrainer import assistants, chat, server, web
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
    monkeypatch.setattr(assistants.Claude, "program", lambda self: "claude")
    monkeypatch.setattr(chat.subprocess, "Popen", lambda command, **given: start(
        [sys.executable, str(tmp_path / "claude.py"), *command[1:]], **given))
    return Claude(tmp_path)


@pytest.fixture
def post(claude):
    server = web.PageServer(Bridge("http://localhost:1"), port=0)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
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
    def missing(self):
        raise chat.ChatError("missing")

    monkeypatch.setattr(assistants.Claude, "program", missing)
    assert post("/api/chat", {"question": "?"})[1][-1]["code"] == "missing"
    status, (answer,) = post("/api/chat/sign-in")
    assert (status, answer["code"]) == (503, "missing")


def test_answers_one_question_at_a_time(claude):
    talk = chat.Chat()
    first = talk.ask("claude", "eins")
    next(first)
    with pytest.raises(chat.ChatError, match="busy"):
        next(talk.ask("claude", "zwei"))
    with pytest.raises(chat.ChatError, match="busy"):
        talk.reset("claude")
    first.close()
    talk.reset("claude")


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
    given = assistants.Claude().environment()
    assert not any(name.startswith("ANTHROPIC_") for name in given)
    assert given["COTRAINER_URL"] == "kept"


def test_waits_for_the_tools():
    assert assistants.Claude().environment()["MCP_CONNECTION_NONBLOCKING"] == "0"


CODEX = """
import json, pathlib, sys
here = pathlib.Path(__file__).parent
arguments, mode = sys.argv[1:], (here / "mode").read_text()
if arguments == ["login", "status"]:
    print({"signed_out": "Not logged in", "key": "Logged in using an API key - sk-1"}.get(mode, "Logged in using ChatGPT"))
    sys.exit(mode == "signed_out")
if arguments == ["features", "list"]:
    print("shell_tool  stable  true\\nimage_generation  stable  true"); sys.exit()
question = sys.stdin.buffer.read().decode("utf-8")
calls = here / "calls.json"
earlier = json.loads(calls.read_text()) if calls.exists() else []
calls.write_text(json.dumps(earlier + [{"question": question, "arguments": arguments}]))
def say(kind, **event): print(json.dumps({"type": kind, **event}), flush=True)
def item(when, **item): say("item." + when, item=item)
if mode == "forgotten" and "resume" in arguments: sys.exit("Error: thread/resume failed: no rollout found for thread id 1")
if mode == "tools": sys.exit("Error: required MCP servers failed to initialize: fm-cotrainer")
if mode == "version": sys.exit("Error: unknown configuration field `x` for -c/--config.")
say("thread.started", thread_id="thread-%d" % (len(earlier) + 1))
say("error", message="Reconnecting... 1/5")
if mode == "limit": say("turn.failed", error={"message": "You've hit your usage limit."}); sys.exit(1)
if mode == "strayed": item("started", type="command_execution", command="ls")
if mode == "other": item("started", type="mcp_tool_call", server="mail", tool="read")
item("completed", type="agent_message", text="Moment.")
item("started", type="mcp_tool_call", server="fm-cotrainer", tool="fm_status")
item("completed", type="agent_message", text="K\u00f6ln.")
say("turn.completed")
"""


@pytest.fixture
def codex(tmp_path, monkeypatch, claude):
    (tmp_path / "codex.py").write_text(CODEX, encoding="utf-8")
    monkeypatch.setenv("CODEX_HOME", str(tmp_path))
    monkeypatch.setattr(assistants.Codex, "program", lambda self: "codex")
    start = subprocess.Popen  # as replaced for Claude Code, whose program is swapped for this one here

    def launch(command, **given):
        if command[0] != "codex":
            return start(command, **given)
        return REAL([sys.executable, str(tmp_path / "codex.py"), *command[1:]], **given)

    monkeypatch.setattr(subprocess, "Popen", launch)
    return claude


REAL = subprocess.Popen


def _settings(arguments):
    return dict(value.split("=", 1) for flag, value in zip(arguments, arguments[1:]) if flag == "-c")


def test_codex_answers_and_goes_on_where_it_was(post, codex):
    status, events = post("/api/chat", {"ai": "codex", "question": "Wen führe ich?"})
    assert status == 200
    assert events == [{"text": "Moment."}, {"reading": "fm_status"}, {"text": "\n\nKöln."}, {"done": "yes"}]
    post("/api/chat", {"ai": "codex", "question": "Und jetzt?"})
    first, second = codex.calls()
    assert first["question"] == "Wen führe ich?"
    assert "resume" not in first["arguments"]
    assert second["arguments"][:2] == ["exec", "resume"] and second["arguments"][-2:] == ["thread-1", "-"]


def test_codex_gets_the_game_and_nothing_else(post, codex, monkeypatch):
    monkeypatch.setenv("COTRAINER_BRIDGE_URL", "http://localhost:1")
    (codex.folder / "config.toml").write_text('cli_auth_credentials_store = "keyring"\nmodel = "x"\n[mcp_servers.mail]\ncommand = "mail"\n')
    post("/api/chat", {"ai": "codex", "question": "?"})
    arguments = codex.calls()[0]["arguments"]
    given = _settings(arguments)
    assert {"--ignore-user-config", "--ignore-rules", "--strict-config"} <= set(arguments)
    # Only what this version of Codex has can be switched off, but never without the shell among it.
    assert [name for flag, name in zip(arguments, arguments[1:]) if flag == "--disable"] == ["shell_tool", "image_generation"]
    assert (given["web_search"], given["sandbox_mode"], given["approval_policy"]) == ('"disabled"', '"read-only"', '"never"')
    assert {name.split(".")[1] for name in given if name.startswith("mcp_servers.")} == {"fm-cotrainer"}
    assert given["mcp_servers.fm-cotrainer.required"] == "true"
    assert given["mcp_servers.fm-cotrainer.env.COTRAINER_BRIDGE_URL"] == '"http://localhost:1"'
    assert given["cli_auth_credentials_store"] == '"keyring"'
    assert "model" not in given


def test_each_ai_has_its_own_conversation(post, codex):
    post("/api/chat", {"ai": "codex", "question": "eins"})
    post("/api/chat", {"question": "zwei"})
    kept = {ai: post(f"/api/chat?ai={ai}", method="GET")[1][0]["messages"] for ai in ("claude", "codex")}
    assert [message["text"] for message in kept["codex"]] == ["eins", "Moment.\n\nKöln."]
    assert [message["from"] for message in kept["codex"]] == ["user", "codex"]
    assert kept["claude"][0]["text"] == "zwei"
    post("/api/chat/new", {"ai": "codex"})
    assert post("/api/chat?ai=codex", method="GET")[1] == [{"messages": []}]
    assert post("/api/chat", method="GET")[1][0]["messages"] == kept["claude"]


def test_asks_again_when_codex_forgot_the_conversation(post, codex):
    post("/api/chat", {"ai": "codex", "question": "eins"})
    codex.mode("forgotten")
    assert post("/api/chat", {"ai": "codex", "question": "zwei"})[1][-1] == {"done": "yes"}


@pytest.mark.parametrize("mode, code", [
    ("signed_out", "signed_out"), ("key", "no_plan"), ("limit", "limit"), ("tools", "tools"), ("version", "version"),
    ("strayed", "strayed"), ("other", "strayed")])
def test_says_why_codex_gives_no_answer(post, codex, mode, code):
    codex.mode(mode)
    assert post("/api/chat", {"ai": "codex", "question": "?"})[1][-1]["code"] == code
    assert post("/api/chat?ai=codex", method="GET")[1] == [{"messages": []}]


def test_codex_uses_the_plan_of_the_user(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("CODEX_API_KEY", "x")
    monkeypatch.setenv("CODEX_HOME", "kept")
    given = assistants.Codex().environment()
    assert not {"OPENAI_API_KEY", "CODEX_API_KEY"} & given.keys()
    assert given["CODEX_HOME"] == "kept"


def test_finds_the_program_below_the_script_of_npm(tmp_path, monkeypatch):
    program = tmp_path / "node_modules/@openai/codex/node_modules/@openai/codex-win32-x64/vendor/x/bin/codex.exe"
    program.parent.mkdir(parents=True)
    program.touch()
    monkeypatch.setattr(assistants.shutil, "which", lambda name: str(tmp_path / "codex.CMD"))
    assert assistants.Codex().program() == str(program)


@pytest.mark.parametrize("ai", ["gpt", None, ["codex"]])
def test_refuses_an_unknown_ai(post, ai):
    assert post("/api/chat", {"ai": ai, "question": "?"})[0] == 400
    assert post("/api/chat?ai=gpt", method="GET")[0] == 400


def test_says_how_other_programs_start_the_tools(post, codex, monkeypatch):
    monkeypatch.setenv("UV", "/tools/uv")
    status, (given,) = post("/api/setup", method="GET")
    assert status == 200 and given["found"] == {"claude": True, "codex": True}
    assert given["command"] == "/tools/uv" and given["args"][-1] == "fm-cotrainer"
    assert (chat.Path(given["args"][2]) / "pyproject.toml").is_file()


@pytest.mark.skipif(assistants.os.name == "nt", reason="only the Mac app brings Codex along")
def test_finds_the_codex_of_the_chatgpt_app(tmp_path, monkeypatch):
    program = tmp_path / "Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex"
    program.parent.mkdir(parents=True)
    program.touch()
    monkeypatch.setattr(assistants.shutil, "which", lambda name: None)
    monkeypatch.setattr(assistants.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(assistants.Path, "is_file", lambda path: path == program)
    assert assistants.Codex().program() == str(program)


def test_the_ais_know_of_the_live_match():
    """Codex shows its AI only the first line about the tools before it searches them, and it didn't find this one by itself."""
    assert "fm_get_current_match" in assistants.PROMPT
    assert "match being played" in server.INSTRUCTIONS.splitlines()[0]


def test_stops_an_answer_under_way_when_the_co_trainer_ends(claude):
    (claude.folder / "claude.py").write_text("import time; print('{}', flush=True); time.sleep(60)", encoding="utf-8")
    talk = chat.Chat()
    talk.stop()  # nothing to stop yet

    def ask():
        with pytest.raises(chat.ChatError):
            next(talk.ask("claude", "?"))

    asking = threading.Thread(target=ask, daemon=True)
    asking.start()
    while talk._process is None:
        asking.join(0.01)
    talk.stop()
    assert talk._process.wait(10) != 0
    asking.join(10)
