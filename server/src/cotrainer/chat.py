"""Questions on the page, answered by the AI the user chose there, from the running career."""

import json
import os
import subprocess
import tempfile
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from .assistants import ASSISTANTS, ChatError
from .history import folder

_LONGEST = 10 * 60
_KEPT = 100


class Chat:
    """One conversation per AI, going on until the user starts a new one, also after the page was closed."""

    def __init__(self) -> None:
        self._busy = threading.Lock()
        self._process: subprocess.Popen[str] | None = None

    def messages(self, ai: str) -> list[dict[str, str]]:
        return self._load(ai)["messages"]

    def stop(self) -> None:
        """Ends an answer under way, because the co-trainer ends."""
        process = self._process
        if process and process.poll() is None:
            process.kill()

    def reset(self, ai: str) -> None:
        if not self._busy.acquire(blocking=False):
            raise ChatError("busy")
        try:
            self._save(ai, {"session": None, "messages": []})
        finally:
            self._busy.release()

    def ask(self, ai: str, question: str) -> Iterator[dict[str, str]]:
        """Yields {"text": ...} as the answer grows and {"reading": ...} whenever the game is asked."""
        if not self._busy.acquire(blocking=False):
            raise ChatError("busy")
        try:
            kept = self._load(ai)
            answer = ""
            try:
                for event in self._run(ai, question, kept):
                    answer += event.get("text", "")
                    yield event
            except ChatError as error:
                # The program no longer knows the conversation, e.g. because it was tidied up. Then it starts anew.
                if error.code != "forgotten":
                    raise
                kept["session"] = None
                for event in self._run(ai, question, kept):
                    answer += event.get("text", "")
                    yield event
            kept["messages"] += [{"from": "user", "text": question}, {"from": ai, "text": answer}]
            kept["messages"] = kept["messages"][-_KEPT:]
            self._save(ai, kept)
        finally:
            self._busy.release()

    def _run(self, ai: str, question: str, kept: dict[str, Any]) -> Iterator[dict[str, str]]:
        assistant = ASSISTANTS[ai]
        place = folder() / "chat"  # Claude Code keeps conversations by folder
        place.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as given:
            command = assistant.command(Path(given), kept["session"])
            with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as complaints:
                process = subprocess.Popen(
                    command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=complaints, cwd=place, env=assistant.environment(),
                    text=True, encoding="utf-8", errors="replace")
                self._process = process
                clock = threading.Timer(_LONGEST, process.kill)
                clock.start()
                try:
                    try:
                        process.stdin.write(question)
                        process.stdin.close()
                    except OSError:
                        pass  # it ended before reading; its output says why
                    done = yield from assistant.events(process.stdout, kept)
                    process.wait()
                finally:
                    clock.cancel()
                    if process.poll() is None:
                        process.kill()
                    process.wait()
                    process.stdout.close()
                if not done:
                    complaints.seek(0)
                    raise assistant.reason(complaints.read().strip()[-500:])

    def _load(self, ai: str) -> dict[str, Any]:
        try:
            return json.loads(_file(ai).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {"session": None, "messages": []}

    def _save(self, ai: str, kept: dict[str, Any]) -> None:
        path = _file(ai)
        path.parent.mkdir(parents=True, exist_ok=True)
        draft = path.with_suffix(f".{os.getpid()}.tmp")
        draft.write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
        draft.replace(path)


def _file(ai: str) -> Path:
    return folder() / ("chat.json" if ai == "claude" else f"chat-{ai}.json")
