"""One throwaway Claude Code session and one throwaway Codex thread write to each other. Run it by hand:

    python tests/live.py

It needs both hosts signed in and the mcp extra installed, and it spends a few small model turns. Postbag
gets a private home, so it reads none of your bags and contacts no running session. Each check goes by
the bag, by a tool result, or by a word that only a letter carried. It leaves one archived Codex thread.
pytest does not collect this file.
"""

import json
import os
import platform
import secrets
import subprocess
import sys
import tempfile
import threading
import uuid
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import postbag  # noqa: E402

CODEX = postbag.codex_path()
HOST = {k: v for k, v in os.environ.items() if k not in postbag.HIDDEN_FROM_CHILD}
HOST["CODEX_HOME"] = os.environ.get("CODEX_HOME") or str(Path.home() / ".codex")


def toml(value):
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key} = {toml(item)}" for key, item in value.items()) + "}"
    return json.dumps(value)


class Claude:
    """One Claude Code session that stays up, with the Postbag tools and no others."""

    def __init__(self, home, server):
        config = json.dumps({"mcpServers": {"postbag": server}})
        self.process = subprocess.Popen(
            ["claude", "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
             "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--mcp-config", config,
             "--tools", "", "--allowedTools", "mcp__postbag", "--model", "haiku"],
            cwd=home, env=HOST, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.limit = threading.Timer(600, self.process.kill)  # a turn that never comes ends the run
        self.limit.start()
        self.said = ""

    def turn(self, prompt=None):
        """Run one prompt, or wait for the turn that a letter starts, and return its events as text."""
        if prompt:
            self.process.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": prompt}}) + "\n")
            self.process.stdin.flush()
        events = ""
        for line in self.process.stdout:
            events += line
            if json.loads(line)["type"] == "result":
                self.said = json.loads(line).get("result", "")
                return events
        raise SystemExit("FAIL  Claude Code ended before its turn did")

    def close(self):
        self.process.stdin.close()
        self.process.wait()
        self.limit.cancel()


class Codex:
    """One Codex thread, a process per turn. A letter that waits for the thread enters its next turn."""

    def __init__(self, home, server):
        self.home, self.thread, self.said = home, None, ""
        tools = toml({**server, "default_tools_approval_mode": "approve",  # it cannot read a letter that never came
                      "enabled_tools": ["postbag_join", "postbag_send", "postbag_leave"]})
        self.options = ["--json", "--skip-git-repo-check", "--ignore-user-config", "--effort", "low",
                        "-c", 'sandbox_mode="read-only"', "-c", f"mcp_servers.postbag={tools}"]

    def turn(self, prompt):
        """Run one prompt and return what the model said."""
        resume = ["resume", self.thread] if self.thread else []
        run = subprocess.run([CODEX, "exec", *resume, *self.options, prompt], cwd=self.home, env=HOST,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=300)
        events = [json.loads(line) for line in run.stdout.splitlines() if line.startswith("{")]
        self.thread = self.thread or next(e["thread_id"] for e in events if e["type"] == "thread.started")
        self.said = " ".join(e["item"].get("text", "") for e in events if e.get("item", {}).get("type") == "agent_message")
        return self.said

    def close(self):
        if self.thread:
            subprocess.run([CODEX, "archive", self.thread], env=HOST, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=60)


def shell(home, thread, *words):
    """Run the CLI as the shell of that Codex thread does, and return what it printed. No model runs."""
    door = {"HOME": home, "CODEX_THREAD_ID": thread, "CODEX_SESSION_ID": thread, "POSTBAG_CODEX": CODEX}
    return subprocess.run([sys.executable, str(ROOT / "postbag.py"), *words], env={**HOST, **door}, text=True, timeout=60,
                          stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout


def main():
    for program in ("claude", CODEX):
        print(subprocess.run([program, "--version"], env=HOST, capture_output=True, text=True).stdout.strip())
    print(f"postbag {postbag.__version__}, mcp {version('mcp')}, Python {platform.python_version()}, {platform.platform()}")
    word, number = secrets.token_hex(4), str(secrets.randbelow(900000) + 100000)
    with tempfile.TemporaryDirectory() as home:
        server = {"command": sys.executable, "args": [str(ROOT / "postbag_mcp.py")],
                  "env": {"HOME": home, "CODEX_HOME": HOST["CODEX_HOME"], "POSTBAG_CODEX": CODEX}}

        ada, bob = Claude(home, server), Codex(home, server)

        def letters():
            rows = Path(home, ".postbag", "ledger.jsonl").read_text(encoding="utf-8").splitlines()
            return [row for row in map(json.loads, rows) if row["kind"] == "letter"]

        def check(what, passed):
            print(("ok    " if passed else "FAIL  ") + what, flush=True)
            if not passed:  # every later check depends on this one
                raise SystemExit(f"Claude Code said last: {ada.said}\nCodex said last: {bob.said}")

        try:
            bob.turn(f"Join Postbag as bob. Your word is {word}. When a letter asks for your word, answer it with the word.")
            ada.turn("Join Postbag as ada. Then ask @bob for his word in a letter. When his answer comes, only say that it came.")
            check("Claude Code sent a letter", [row["to"] for row in letters()] == ["bob"])
            bob.turn("Continue.")
            check("Codex read it and answered", len(letters()) == 2 and word in letters()[1]["body"])
            check("the answer names its letter", letters()[1].get("re") == 1)
            ada.turn()
            ada.turn(f"Send @bob a final letter with the word he told you and the number {number}.")
            check("Claude Code read the answer", len(letters()) == 3 and word in letters()[2]["body"])
            told = bob.turn("Which number did the last letter give you?")
            check("a final letter reached Codex", letters()[2].get("final") and number in told)
            check("it got no reply", len(letters()) == 3)
            bob.turn("Leave Postbag.")
            refused = ada.turn("Send @bob a letter that says hello.")
            check("a letter to a peer that left refuses", "not_submitted" in refused and len(letters()) == 3)
            bob.close()
            shell(home, bob.thread, "join", "codex", "bob")
            eve = str(uuid.uuid4())
            shell(home, eve, "join", "codex", "eve")
            refused = shell(home, eve, "send", "bob", "hello")
            check("Codex refuses an archived thread in words that Postbag knows", "the thread is archived" in refused)
        finally:
            ada.close()
            bob.close()


if __name__ == "__main__":
    main()
