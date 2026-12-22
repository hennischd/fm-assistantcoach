"""Questions on the page, answered by the user's own Claude Code from the running career.

The page only starts the program as the user installed it and signed in to it. It never sees or passes on a login.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .history import folder

_SERVER = "fm-cotrainer"
_PROMPT = """You are the user's assistant coach in Football Manager 27. You answer on a small local web page.
Answer only from the fm-cotrainer tools, which read the user's running career. You have no web access, and what you know
about real football is not this career. If the tools can't tell, say so instead of guessing.
The career moves on between questions: read again whatever may have changed instead of relying on earlier answers.
A field listed under "unanswered" or "pending" was not answered by the game; never present it as zero or empty.
Answer in the language of the question, briefly and in plain words: the answer first, then the reasons. Use short
paragraphs, lists and bold text, but no tables, headings or code. Never mention tool or field names.
"""
_LONGEST = 10 * 60
_KEPT = 100


class ChatError(Exception):
    """Why there is no answer. The code tells the page which explanation to show."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


class Chat:
    """One conversation that goes on until the user starts a new one, also after the page was closed."""

    def __init__(self) -> None:
        self._busy = threading.Lock()

    def messages(self) -> list[dict[str, str]]:
        return self._load()["messages"]

    def reset(self) -> None:
        if not self._busy.acquire(blocking=False):
            raise ChatError("busy")
        try:
            self._save({"session": None, "messages": []})
        finally:
            self._busy.release()

    def ask(self, question: str) -> Iterator[dict[str, str]]:
        """Yields {"text": ...} as the answer grows and {"reading": ...} whenever the game is asked."""
        if not self._busy.acquire(blocking=False):
            raise ChatError("busy")
        try:
            kept = self._load()
            answer = ""
            try:
                for event in self._run(question, kept):
                    answer += event.get("text", "")
                    yield event
            except ChatError as error:
                # The program no longer knows the conversation, e.g. because it was tidied up. Then it starts anew.
                if error.code != "forgotten":
                    raise
                kept["session"] = None
                for event in self._run(question, kept):
                    answer += event.get("text", "")
                    yield event
            kept["messages"] += [{"from": "user", "text": question}, {"from": "claude", "text": answer}]
            kept["messages"] = kept["messages"][-_KEPT:]
            self._save(kept)
        finally:
            self._busy.release()

    def _run(self, question: str, kept: dict[str, Any]) -> Iterator[dict[str, str]]:
        place = folder() / "chat"  # Claude Code keeps conversations by folder
        place.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as given:
            tools, prompt = Path(given, "tools.json"), Path(given, "prompt.txt")
            tools.write_text(json.dumps({"mcpServers": {_SERVER: {
                "command": sys.executable, "args": ["-m", "cotrainer.server"]}}}), encoding="utf-8")
            prompt.write_text(_PROMPT, encoding="utf-8")
            command = [
                program(), "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
                # None of its own tools, so no files, commands or web, and none of the user's other servers or settings.
                "--tools", "", "--strict-mcp-config", "--mcp-config", str(tools), "--allowedTools", f"mcp__{_SERVER}",
                "--permission-mode", "dontAsk", "--setting-sources", "", "--system-prompt-file", str(prompt)]
            if kept["session"]:
                command += ["--resume", kept["session"]]
            with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as complaints:
                process = subprocess.Popen(
                    command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=complaints, cwd=place, env=environment(),
                    text=True, encoding="utf-8", errors="replace")
                clock = threading.Timer(_LONGEST, process.kill)
                clock.start()
                try:
                    try:
                        process.stdin.write(question)
                        process.stdin.close()
                    except OSError:
                        pass  # it ended before reading; its output says why
                    done = yield from _events(process.stdout, kept)
                    process.wait()
                finally:
                    clock.cancel()
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    process.stdout.close()
                if not done:
                    complaints.seek(0)
                    raise _reason(complaints.read().strip()[-500:])

    def _load(self) -> dict[str, Any]:
        try:
            return json.loads(_file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"session": None, "messages": []}

    def _save(self, kept: dict[str, Any]) -> None:
        path = _file()
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_suffix(f".{os.getpid()}.tmp")
        draft.write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
        draft.replace(path)


def _events(lines: Any, kept: dict[str, Any]) -> Iterator[dict[str, str]]:
    written = False
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            if not any(server.get("name") == _SERVER and server.get("status") == "connected" for server in event.get("mcp_servers", [])):
                raise ChatError("tools")
        elif kind == "stream_event":
            part = event.get("event", {})
            block, delta = part.get("content_block") or {}, part.get("delta") or {}
            if block.get("type") == "tool_use":
                yield {"reading": block.get("name", "")}
            elif block.get("type") == "text" and written:
                yield {"text": "\n\n"}
            elif delta.get("type") == "text_delta" and delta.get("text"):
                written = True
                yield {"text": delta["text"]}
        elif kind == "rate_limit_event" and (event.get("rate_limit_info") or {}).get("status") == "rejected":
            raise ChatError("limit")
        elif kind == "result":
            if event.get("is_error"):
                raise _reason(" ".join([str(event.get("result") or ""), *map(str, event.get("errors") or [])]).strip())
            kept["session"] = event.get("session_id")
            return True
    return False


def _reason(text: str) -> ChatError:
    lower = text.lower()
    for code, signs in {
        "forgotten": ("no conversation found",),
        "signed_out": ("not logged in", "/login", "authentication", "oauth token"),
        "limit": ("usage limit", "session limit", "weekly limit", "rate limit", "hit your limit"),
    }.items():
        if any(sign in lower for sign in signs):
            return ChatError(code, text)
    return ChatError("failed", text)


def program() -> str:
    """Claude Code as installed by the user, or else the one that comes with the Claude app on the Mac."""
    home = Path.home()
    name = "claude.exe" if os.name == "nt" else "claude"
    found = shutil.which("claude")
    if found:
        return found
    for path in (home / ".local/bin" / name, Path("/opt/homebrew/bin/claude"), Path("/usr/local/bin/claude")):
        if path.is_file():
            return str(path)
    bundled = sorted(
        (home / "Library/Application Support/Claude/claude-code").glob("*/**/claude.app/Contents/MacOS/claude"),
        key=lambda path: path.stat().st_mtime)
    if bundled:
        return str(bundled[-1])
    raise ChatError("missing")


def environment() -> dict[str, str]:
    """Without settings that send Claude Code somewhere else or bill it differently: the page promises the user's plan."""
    own = {name: value for name, value in os.environ.items() if not name.startswith(("ANTHROPIC_", "CLAUDE_CODE_", "CLAUDECODE"))}
    # Older versions (seen with 2.1.220) otherwise ask the model before the co-trainer's tools are there.
    return own | {"MCP_CONNECTION_NONBLOCKING": "0", "MCP_CONNECT_TIMEOUT_MS": "60000"}


def sign_in() -> None:
    """Opens Claude Code's own sign-in in the browser. Its terminal is the page's window, in case it asks for a code."""
    subprocess.Popen([program(), "auth", "login"], env=environment())


def _file() -> Path:
    return folder() / "chat.json"
