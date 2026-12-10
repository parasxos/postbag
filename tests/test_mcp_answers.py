"""2.4 over the wire: a letter names the letter it answers, and no letter sent here says a working tree.

The fixtures come from test_mcp: isolated HOME, fake native executable, real SDK stdio client.
"""

import asyncio
import os

import pytest

pytest.importorskip("mcp", reason="MCP wire checks require the optional mcp extra")

from test_mcp import (  # noqa: E402
    FAKE_TOKEN, THREAD_A, THREAD_B, checked, checked_read, checked_send, codex_join, letter, meta, wire,
)
import postbag  # noqa: E402
import postbag_mcp  # noqa: E402

__all__ = ["wire"]

THREAD_C = "ffffffff-ffff-4fff-8fff-ffffffffffff"
INBOX = {"CLAUDECODE": "1", "CLAUDE_CODE_MESSAGING_SOCKET": "/tmp/postbag-mcp-unused-tree-socket",
         "CLAUDE_CODE_MESSAGING_TOKEN": FAKE_TOKEN}
TREE = {"repo": "/Users/me/repo", "branch": "main", "head": "374b592c1a2b" + "0" * 28, "dirty": True}


def claude_join(name):
    return {"kind": "join", "peer": name, "vendor": "claude", "socket": INBOX["CLAUDE_CODE_MESSAGING_SOCKET"],
            "token": FAKE_TOKEN}


def letters(wire, bag="default"):
    return [row for row in wire.rows(bag) if row["kind"] == "letter"]


# answers ---------------------------------------------------------------------------------

def test_an_answer_names_its_letter_in_the_receipt_the_ledger_the_envelope_and_read(wire):
    wire.seed(codex_join("ada", THREAD_A), codex_join("bob", THREAD_B))

    async def exercise():
        async with wire.session() as client:
            checked_send(await client.call_tool("postbag_send", {"to": "bob", "body": "question"}, meta=meta()))
            answered = checked_send(await client.call_tool(
                "postbag_send", {"to": "ada", "body": "answer", "re": 1}, meta=meta(THREAD_B)), re=1)
            assert answered["data"]["letter"] == 2
            data = checked_read(await client.call_tool("postbag_read", {}))
            assert [(row["letter"], row["re"]) for row in data["records"] if row["kind"] == "letter"] == [(1, None), (2, 1)]
            assert [(name["name"], name["letter"]) for name in data["silent"]] == [("ada", 2)]
            assert data["silent"][0]["at"] == data["records"][-1]["at"] and data["silent"][0]["minutes"] in (0, 1)
            waiting = checked_read(await client.call_tool("postbag_read", {"unanswered": True}))
            assert [row["letter"] for row in waiting["records"]] == [2] and waiting["letters"] == 2
            bags = checked(await client.call_tool("postbag_bags", {}))["data"]["bags"]
            assert [(name["name"], name["letter"]) for name in bags[0]["silent"]] == [("ada", 2)]
    asyncio.run(exercise())
    assert [row.get("re") for row in letters(wire)] == [None, 1]
    first, second = (call[-1] for call in wire.calls())
    assert first.splitlines()[0] == "Letter 1 from @ada to @bob via postbag (bag default)."
    assert "\nIf you have Postbag MCP tools, call postbag_send with bag default, to @ada and re 1 (without re if the tool has none).\n" in first
    assert second.splitlines()[0] == "Letter 2 from @bob to @ada via postbag (bag default), answering letter 1."
    assert "\nIf you have Postbag MCP tools, call postbag_send with bag default, to @bob and re 2 (without re if the tool has none).\n" in second


@pytest.mark.parametrize("arguments", [
    {"to": "ada", "re": 3},   # no such letter
    {"to": "ada", "re": 2},   # the sender's own letter
    {"to": "cleo", "re": 1},  # a letter to the sender, from someone else
], ids=["missing", "own", "another-sender"])
def test_an_re_that_names_no_letter_from_the_recipient_refuses_before_transport(wire, arguments):
    wire.seed(codex_join("ada", THREAD_A), codex_join("bob", THREAD_B), codex_join("cleo", THREAD_C),
              letter("one"), letter("two", "bob", "ada"))
    before = wire.path().read_bytes()

    async def exercise():
        async with wire.session() as client:
            result = await client.call_tool("postbag_send", {"body": "answer", **arguments}, meta=meta(THREAD_B))
            value = checked(result, ok=False)
            assert value["error_code"] == "refused" and value["submission_state"] == "not_submitted"
            assert value["data"] == {"recovery": {"action": "read", "actor": "caller", "bag": "default"}}
            assert value["message"] == (
                f"re {arguments['re']} names no earlier letter from @{arguments['to']} to @bob. Call postbag_read "
                "with bag=\"default\" to inspect the registered names and letters; stop and ask the human")
            assert wire.path().read_bytes() == before and wire.calls() == []
            checked_send(await client.call_tool(
                "postbag_send", {"to": "ada", "body": "answer", "re": 1}, meta=meta(THREAD_B)), re=1)
    asyncio.run(exercise())
    assert [row.get("re") for row in letters(wire)] == [None, None, 1]


@pytest.mark.parametrize("tool, arguments", [
    ("postbag_send", {"to": "bob", "body": "strict", "re": "1"}),
    ("postbag_send", {"to": "bob", "body": "strict", "re": 0}),
    ("postbag_send", {"to": "bob", "body": "strict", "re": -1}),
    ("postbag_send", {"to": "bob", "body": "strict", "re": True}),
    ("postbag_send", {"to": "bob", "body": "strict", "re": 1.5}),
    ("postbag_send", {"to": "bob", "body": "strict", "re": [1]}),
    ("postbag_read", {"unanswered": "yes"}),
    ("postbag_read", {"unanswered": 1}),
    ("postbag_read", {"unanswered": None}),
])
def test_re_and_unanswered_are_strict_before_any_side_effect(wire, tool, arguments):
    wire.seed(codex_join("ada", THREAD_A), codex_join("bob", THREAD_B), letter("one", "bob", "ada"))
    before = wire.path().read_bytes()

    async def exercise():
        async with wire.session() as client:
            assert (await client.call_tool(tool, arguments, meta=meta())).is_error
            assert wire.path().read_bytes() == before and wire.calls() == []
            checked_send(await client.call_tool(  # null is the same as leaving re out
                "postbag_send", {"to": "bob", "body": "no pointer", "re": None}, meta=meta()))
    asyncio.run(exercise())
    assert "re" not in letters(wire)[-1]


@pytest.mark.parametrize("value", ["1", 0, -1, True, 1.5, [1]])
def test_the_worker_refuses_an_re_that_is_no_letter_number(tmp_path, monkeypatch, value):
    monkeypatch.setenv("HOME", str(tmp_path))
    refused = postbag_mcp.worker({"operation": "send", "vendor": "codex", "arguments": {
        "bag": "default", "to": "bob", "body": "from a parent that checks less", "final": False, "re": value}})
    assert refused == {"ok": False, "error_code": "invalid_input", "submission_state": "not_submitted",
                       "message": "re must be the number of a letter; stop and ask the human", "data": {}}
    assert not (tmp_path / ".postbag").exists()


def test_the_unanswered_view_pages_through_its_own_selection(wire):
    wire.seed(codex_join("ada", THREAD_A), codex_join("bob", THREAD_B),
              letter("one"), letter("two"), {**letter("three", "bob", "ada"), "re": 1},
              letter("four", final=True), letter("five"))
    before = wire.path().read_bytes()

    async def exercise():
        async with wire.session() as client:
            page = checked_read(await client.call_tool("postbag_read", {"unanswered": True, "limit": 2}))
            assert [row["letter"] for row in page["records"]] == [3, 5] and page["next_before"] == 5
            assert all(row["kind"] == "letter" and row["final"] is False for row in page["records"])
            older = checked_read(await client.call_tool(
                "postbag_read", {"unanswered": True, "limit": 2, "before": page["next_before"]}))
            assert [row["letter"] for row in older["records"]] == [2] and older["next_before"] is None
            assert older["letters"] == page["letters"] == 5
            everything = checked_read(await client.call_tool("postbag_read", {"unanswered": False}))
            assert len(everything["records"]) == 7
            assert [(name["name"], name["letter"]) for name in everything["silent"]] == [("bob", 7 - 2)]
    asyncio.run(exercise())
    assert wire.path().read_bytes() == before and wire.calls() == []


# the working tree ----------------------------------------------------------------------

def test_no_send_over_mcp_asks_git_or_says_a_tree(wire, tmp_path):
    """No host tells the server where the calling session works. The server's own directory is where it
    was started: a session leaves it and keeps its server, and one server can serve several threads."""
    wire.seed(claude_join("ada"), codex_join("bob", THREAD_B), codex_join("cleo", THREAD_A))
    ran, shadow = tmp_path / "git-ran", tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "git").write_text(f"#!/bin/sh\n: > '{ran}'\nexit 1\n")
    (shadow / "git").chmod(0o700)
    startup = {"PATH": f"{shadow}{os.pathsep}{wire.environment['PATH']}", "PWD": str(tmp_path),
               "CLAUDE_PROJECT_DIR": str(tmp_path)}

    async def exercise():
        async with wire.session(extra={**startup, **INBOX}) as client:  # Claude Code: one session, one server
            sent = checked_send(await client.call_tool("postbag_send", {"to": "bob", "body": "from claude"}))
            assert "ritten in" not in sent["message"]
        async with wire.session(extra=startup) as client:  # Codex: the caller comes with each call
            checked_send(await client.call_tool("postbag_send", {"to": "bob", "body": "from codex"},
                                                meta={**meta(), "cwd": str(tmp_path)}))
            data = checked_read(await client.call_tool("postbag_read", {}))
            assert [row["ctx"] for row in data["records"] if row["kind"] == "letter"] == [None, None]
    asyncio.run(exercise())
    assert not ran.exists()
    assert [(row["from"], "ctx" in row) for row in letters(wire)] == [("ada", False), ("cleo", False)]
    assert [call[-1].splitlines()[1] for call in wire.calls()] == ["Registered names in this bag: @ada, @bob, @cleo."] * 2
    assert not any("Written in" in call[-1] for call in wire.calls())


@pytest.mark.parametrize("arguments", [{"cwd": "/tmp"}, {"ctx": TREE}, {"repo": "/tmp"}, {"context_dir": "/tmp"}])
def test_no_tool_argument_can_name_the_tree(wire, arguments):
    wire.seed(claude_join("ada"), codex_join("bob", THREAD_B))
    before = wire.path().read_bytes()

    async def exercise():
        async with wire.session(extra=INBOX) as client:
            refused = await client.call_tool("postbag_send", {"to": "bob", "body": "named by the model", **arguments})
            assert refused.is_error
    asyncio.run(exercise())
    assert wire.path().read_bytes() == before and wire.calls() == []


@pytest.mark.parametrize("extra", [{}, {"cwd": "/some/where"}, {"cwd": None}, {"ctx": TREE}],
                         ids=["plain", "directory", "null", "tree"])
def test_the_worker_names_no_directory_whatever_its_request_says(tmp_path, monkeypatch, extra):
    """A worker runs where the module is installed, and a parent of any version knows no better place."""
    monkeypatch.setenv("HOME", str(tmp_path))
    seen = {}

    def sent(to, body, **options):
        seen.update(options)
        return {"bag": "default", "from": "ada", "to": to, "record": 3, "letter": 1, "final": options["final"],
                "re": options["re"], "submission_state": "submitted"}

    monkeypatch.setattr(postbag, "send", sent)
    value = postbag_mcp.worker({"operation": "send", "vendor": "claude", **extra, "arguments": {
        "bag": "default", "to": "bob", "body": "fixture", "final": False, "re": 4}})
    assert value["ok"] is True and value["data"]["re"] == 4
    assert seen == {"final": False, "re": 4, "wait": False}


def test_read_gives_the_tree_that_a_letter_from_a_shell_says(wire):
    wire.seed(codex_join("ada", THREAD_A), codex_join("bob", THREAD_B),
              {**letter("from a shell"), "ctx": TREE}, letter("from a tool", "bob", "ada"))
    before = wire.path().read_bytes()

    async def exercise():
        async with wire.session() as client:
            data = checked_read(await client.call_tool("postbag_read", {}))
            assert [row["ctx"] for row in data["records"] if row["kind"] == "letter"] == [TREE, None]
    asyncio.run(exercise())
    assert wire.path().read_bytes() == before


def test_the_send_tool_says_that_its_letters_carry_no_tree(wire):
    async def exercise():
        async with wire.session() as client:
            tools = {tool.name: tool for tool in (await client.list_tools()).tools}
            said = " ".join(tools["postbag_send"].description.split())
            assert ("A letter sent with this tool does not say which git working tree it was written in, so "
                    "when it is about code, name the tree, the branch and the commit in the body.") in said
    asyncio.run(exercise())
