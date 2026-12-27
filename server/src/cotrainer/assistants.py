"""The AIs that can answer on the page. Each runs through its maker's own program, as the user installed it and signed in to it.

The page never sees or passes on a login. Every AI gets the co-trainer's tools and nothing else: no web, files or commands.
"""

import json
import os
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path
from typing import Any

SERVER = "fm-cotrainer"
PROMPT = """You are the user's assistant coach in Football Manager 27. You answer on a small local web page.
Answer only from the fm-cotrainer tools, which read the user's running career. You have no web access, and what you know
about real football is not this career. If the tools can't tell, say so instead of guessing.
The career moves on between questions: read again whatever may have changed instead of relying on earlier answers.
You can read the match being played right now: score, minute, both teams' statistics, condition and ratings. For every question
about the current match, its tactics or substitutions, call fm_get_current_match first, each time anew, also if an earlier answer
said there were no live data. If the tool isn't in view, search your tools for that name. Never ask the user for a screenshot
or for numbers it gives you. Only if it answers running: false is no match open.
You can read the inbox, also transfer and loan offers for the user's players. For every question about offers read
the open offers with their terms first, then the inbox texts for what the player thinks, then the club's own data on the player: contract,
value, minutes and who else plays there. You can't accept, reject or change anything.
A field listed under "unanswered" or "pending" was not answered by the game; never present it as zero or empty.
Answer in the language of the question, briefly and in plain words: the answer first, then the reasons. Use short
paragraphs, lists and bold text, but no tables, headings or code. Never mention tool or field names.
Whenever you check, list or recommend team instructions, write them so that the user finds each one on the game's tactics
screen. Read the current tactic first and use the names in its menus, in the language of your answer:
- Two lists in the order of the screen, "Mit Ball" and "Ohne Ball" (English "In Possession" and "Out of Possession"), and no
  groups of your own, such as one for transitions. Mentality, formation and roles come before them.
- One line per menu: the menu in bold, then its option, e.g. "**Pressinglinie:** Mittlerer Block". Never describe an option
  in other words, such as "Mittelfeldpressing", and recommend only options the menu has.
- For a change, the option now and the one you recommend: "**Tempo:** Standard → Höher". Leave out what stays as it is,
  unless the user asked for a check or for everything.
- What you can't read goes into the same lists at its place, with the option you recommend and a note to look it up there.
When you plan for the next opponent, also read what the assistant in the game advises for that match and end the plan with a
comparison under that assistant's name:
- Where you agree, one line. Where you don't, one line per point: the game's advice, yours, and why, by the same menu names.
- Look at what each rests on. The game's often counts goals and chances of this season, yours the opponent's strengths and style. Early
  in a season a few matches prove little: say so. If the game's reason is the better one, change your plan instead of defending it.
- Go through the advised instructions against single opponents too: which fit your plan and which are risky, such as tackling hard with
  a player on a booking or marking a man out of your shape. Say which are already set.
- Say what you would do in the end. If the game gives no advice for this match, say that in one line and don't invent any.
"""


class ChatError(Exception):
    """Why there is no answer. The code tells the page which explanation to show."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(detail or code)
        self.code = code


class Claude:
    """Claude Code, on the user's Claude plan."""

    def command(self, given: Path, session: str | None) -> list[str]:
        tools, prompt = given / "tools.json", given / "prompt.txt"
        tools.write_text(json.dumps({"mcpServers": {SERVER: {
            "command": sys.executable, "args": ["-m", "cotrainer.server"]}}}), encoding="utf-8")
        prompt.write_text(PROMPT, encoding="utf-8")
        return [
            self.program(), "-p", "--output-format", "stream-json", "--verbose", "--include-partial-messages",
            # None of its own tools, so no files, commands or web, and none of the user's other servers or settings.
            "--tools", "", "--strict-mcp-config", "--mcp-config", str(tools), "--allowedTools", f"mcp__{SERVER}",
            "--permission-mode", "dontAsk", "--setting-sources", "", "--system-prompt-file", str(prompt),
            *(["--resume", session] if session else [])]

    def events(self, lines: Any, kept: dict[str, Any]) -> Iterator[dict[str, str]]:
        written = False
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind = event.get("type")
            if kind == "system" and event.get("subtype") == "init":
                if not any(server.get("name") == SERVER and server.get("status") == "connected" for server in event.get("mcp_servers", [])):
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
                    raise self.reason(" ".join([str(event.get("result") or ""), *map(str, event.get("errors") or [])]).strip())
                kept["session"] = event.get("session_id")
                return True
        return False

    def reason(self, text: str) -> ChatError:
        return _sorted(text, {
            "forgotten": ("no conversation found",),
            "signed_out": ("not logged in", "/login", "authentication", "oauth token"),
            "limit": ("usage limit", "session limit", "weekly limit", "rate limit", "hit your limit"),
        })

    def program(self) -> str:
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

    def environment(self) -> dict[str, str]:
        """Without settings that send Claude Code somewhere else or bill it differently: the page promises the user's plan."""
        # Older versions (seen with 2.1.220) otherwise ask the model before the co-trainer's tools are there.
        return _without("ANTHROPIC_", "CLAUDE_CODE_", "CLAUDECODE") | {"MCP_CONNECTION_NONBLOCKING": "0", "MCP_CONNECT_TIMEOUT_MS": "60000"}

    def sign_in(self) -> None:
        """Opens Claude Code's own sign-in in the browser. Its terminal is the page's window, in case it asks for a code."""
        subprocess.Popen([self.program(), "auth", "login"], env=self.environment())


class Codex:
    """OpenAI's Codex, on the user's ChatGPT plan."""

    # What gives Codex tools of its own, as far as the installed version has it. Without the shell it never runs at all.
    _EXTRAS = (
        "unified_exec", "view_image", "multi_agent", "multi_agent_v2", "apps", "plugins", "remote_plugin", "image_generation", "hooks",
        "browser_use", "browser_use_external", "computer_use", "in_app_browser", "goals", "sleep_tool", "tool_suggest", "memories",
        "skill_mcp_dependency_install", "workspace_dependencies")
    _SETTINGS = {
        "web_search": "disabled",
        # Editing files can't be switched off, so nothing may be written and nobody is asked for an exception.
        "sandbox_mode": "read-only",
        "approval_policy": "never",
        "agents.enabled": False,
        "project_doc_max_bytes": 0,
        "skills.include_instructions": False,
        "skills.bundled.enabled": False,
        "include_environment_context": False,
        "include_permissions_instructions": False,
        "include_apps_instructions": False,
        "include_collaboration_mode_instructions": False,
        f"mcp_servers.{SERVER}.command": sys.executable,
        f"mcp_servers.{SERVER}.args": ["-m", "cotrainer.server"],
        f"mcp_servers.{SERVER}.required": True,
        f"mcp_servers.{SERVER}.default_tools_approval_mode": "approve",
        f"mcp_servers.{SERVER}.startup_timeout_sec": 60,
        f"mcp_servers.{SERVER}.tool_timeout_sec": 300,
    }
    _FOREIGN = ("command_execution", "file_change", "web_search", "collab_tool_call")

    def command(self, given: Path, session: str | None) -> list[str]:
        program = self.program()
        self._check_plan(program)
        prompt = given / "prompt.txt"
        prompt.write_text(PROMPT, encoding="utf-8")
        settings = self._SETTINGS | self._login_place() | {"model_instructions_file": str(prompt)}
        # Codex hands its servers only a few variables of its own choice.
        for name in ("COTRAINER_BRIDGE_URL", "COTRAINER_DATA"):
            if os.environ.get(name):
                settings[f"mcp_servers.{SERVER}.env.{name}"] = os.environ[name]
        return [
            program, "exec", *(["resume"] if session else []), "--json", "--strict-config", "--skip-git-repo-check",
            # None of the user's other servers or settings. The login stays.
            "--ignore-user-config", "--ignore-rules", "--disable", "shell_tool", *self._without_extras(program),
            # JSON writes these values as TOML does.
            *(part for name, value in settings.items() for part in ("-c", f"{name}={json.dumps(value, ensure_ascii=False)}")),
            *([session] if session else []), "-"]

    def events(self, lines: Any, kept: dict[str, Any]) -> Iterator[dict[str, str]]:
        session, written, complaint = kept.get("session"), False, ""
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind, item = event.get("type"), event.get("item") or {}
            if item.get("type") in self._FOREIGN or item.get("type") == "mcp_tool_call" and item.get("server") != SERVER:
                raise ChatError("strayed", str(item.get("type")))
            if kind == "thread.started":
                session = event.get("thread_id")
            elif kind == "item.started" and item.get("type") == "mcp_tool_call":
                yield {"reading": item.get("tool", "")}
            elif kind == "item.completed" and item.get("type") == "agent_message" and item.get("text"):
                yield {"text": ("\n\n" if written else "") + item["text"]}
                written = True
            elif kind == "error":
                complaint = str(event.get("message") or "")  # may only announce another try
            elif kind == "turn.failed":
                raise self.reason(str((event.get("error") or {}).get("message") or complaint))
            elif kind == "turn.completed":
                kept["session"] = session
                return True
        if complaint:
            raise self.reason(complaint)
        return False

    def reason(self, text: str) -> ChatError:
        return _sorted(text, {
            "forgotten": ("no rollout found",),
            "tools": ("required mcp servers failed",),
            "version": ("unknown configuration field", "unknown feature flag", "unexpected argument", "requires a newer version"),
            "signed_out": ("not logged in", "401 unauthorized", "refresh token", "log in again", "sign in again"),
            "limit": ("usage limit", "rate limit", "out of credits"),
        })

    def program(self) -> str:
        """Codex as installed by the user, or else the one that comes with OpenAI's app on the Mac."""
        found = shutil.which("codex")
        if found and not found.lower().endswith((".cmd", ".bat", ".ps1")):
            return found
        # Windows would garble the settings on their way through npm's script; the real program lies below it.
        inside = sorted(Path(found).parent.glob("node_modules/@openai/**/codex.exe")) if found else []
        name = "codex.exe" if os.name == "nt" else "codex"
        for path in (*inside, Path.home() / ".local/bin" / name, Path("/opt/homebrew/bin/codex"), Path("/usr/local/bin/codex"),
                     *(folder / f"{app}.app/Contents/Resources" / place for folder in (Path("/Applications"), Path.home() / "Applications")
                       for app in ("ChatGPT", "Codex") for place in ("codex-cli/bin/codex", "codex"))):
            if path.is_file():
                return str(path)
        raise ChatError("missing")

    def environment(self) -> dict[str, str]:
        """Without keys that would bill the question to something else than the user's plan."""
        return _without("OPENAI_", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN")

    def sign_in(self) -> None:
        """Opens Codex's own sign-in in the browser."""
        subprocess.Popen([self.program(), "login"], env=self.environment())

    def _check_plan(self, program: str) -> None:
        said = self._ask(program, "login", "status")
        if "using chatgpt" in said.lower():
            return
        # Signed in with a key, every question would cost extra.
        raise ChatError("signed_out" if "not logged in" in said.lower() else "no_plan" if "logged in" in said.lower() else "failed", said[-500:])

    def _without_extras(self, program: str) -> list[str]:
        known = {line.split()[0] for line in self._ask(program, "features", "list").splitlines() if line.strip()}
        return [part for name in self._EXTRAS if name in known for part in ("--disable", name)]

    def _ask(self, program: str, *question: str) -> str:
        try:
            answer = subprocess.run(
                [program, *question], env=self.environment(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                timeout=30, encoding="utf-8", errors="replace")
        except (OSError, subprocess.TimeoutExpired) as error:
            raise ChatError("failed", str(error)) from error
        return answer.stdout.strip()

    def _login_place(self) -> dict[str, str]:
        """Where the user lets Codex keep the login: the one setting of theirs it needs."""
        home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        try:
            place = tomllib.loads((home / "config.toml").read_text(encoding="utf-8")).get("cli_auth_credentials_store")
        except (OSError, ValueError):
            place = None
        return {"cli_auth_credentials_store": place} if isinstance(place, str) else {}


ASSISTANTS = {"claude": Claude(), "codex": Codex()}


def _sorted(text: str, signs: dict[str, tuple[str, ...]]) -> ChatError:
    lower = text.lower()
    return ChatError(next((code for code, some in signs.items() if any(sign in lower for sign in some)), "failed"), text)


def _without(*prefixes: str) -> dict[str, str]:
    return {name: value for name, value in os.environ.items() if not name.startswith(prefixes)}
