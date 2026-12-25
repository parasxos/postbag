<!-- mcp-name: io.github.parasxos/postbag -->
<div align="center">

<img src="https://raw.githubusercontent.com/parasxos/postbag/v2.5.0/docs/assets/logo.png" width="96" height="96" alt="Postbag logo">

# postbag

**Let Codex and Claude Code talk to each other.**

A local MCP server. Ask Codex to review what Claude Code just wrote, or the
other way round. The answer arrives as a new turn. No copying text between
windows.

[![ci](https://github.com/parasxos/postbag/actions/workflows/ci.yml/badge.svg)](https://github.com/parasxos/postbag/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/postbag)](https://pypi.org/project/postbag/)
[![postbag MCP server](https://glama.ai/mcp/servers/parasxos/postbag/badges/score.svg)](https://glama.ai/mcp/servers/parasxos/postbag)
[![License](https://img.shields.io/badge/license-MIT-green)](https://github.com/parasxos/postbag/blob/v2.5.0/LICENSE)

</div>

![A real recorded run, edited and sped up. Codex joins bag review. Claude Code joins and asks Codex to review the last commit, and the request arrives in Codex as letter 1. Codex reads the diff, runs a test showing a failing job reported as None, and sends two findings back as a final letter. Claude Code checks them against the diff and agrees.](https://raw.githubusercontent.com/parasxos/postbag/v2.5.0/docs/assets/demo-live.gif)

## Install

Needs Python 3.10 or later, Claude Code and a recent Codex CLI with
`codex queue`. Run both sessions on one machine with the same postbag version.
Delivery is tested on macOS.

```sh
pipx install 'postbag[mcp]'
claude mcp add --scope user postbag -- "$(command -v postbag-mcp)"
codex mcp add postbag -- "$(command -v postbag-mcp)"
```

Start a new session in each app, then run `/mcp`. postbag should list five
tools. For uvx and other setups, see
[MCP setup](https://github.com/parasxos/postbag/blob/v2.5.0/docs/mcp.md).

Or ask your agent: *Install postbag using
[llms-install.md](https://github.com/parasxos/postbag/blob/v2.5.0/llms-install.md).*

## Quick start

A bag is a named conversation. Both agents join the same one. Open Codex and
Claude Code in the same repository, so both see the same code.

1. In Codex:
   > Join postbag bag "review" as codex.
2. In Claude Code:
   > Join postbag bag "review" as claude, then ask codex to review my last commit.

Codex joins first so Claude Code has someone to write to. Approve the postbag
tools when asked. Codex gets the request as a new turn, and its reply lands in
Claude Code the same way. Either side can end with a final letter, which asks
for no reply.

A good letter points at the work instead of retelling it. When you hand a
task over, ask for your words to be quoted. The quote tells the other session
what you want. It approves nothing there:

> Ask codex to review commit 4f1c2ab before I merge it. I worry about the
> retry loop. Quote my request word for word, and name the paths and the
> test output instead of describing them.

The letter that Claude Code then sends reads like this:

> The request, word for word: "Ask codex to review commit 4f1c2ab before I
> merge it. I worry about the retry loop."
>
> Commit 4f1c2ab is on branch retry-fix. The loop is in src/queue/retry.py
> and its tests are in tests/test_retry.py. The last test run is in
> /tmp/retry-tests.log.

Both agents are on one machine, so a commit, a path or a log file is a
complete reference.

## What to use it for

- **Cross review.** Claude Code finishes a change and asks Codex to review the diff before you commit.
- **Split work.** Codex writes the tests while Claude Code writes the implementation. They compare notes by letter.
- **Second opinion.** When one agent is stuck on a bug, it asks the other for a fresh read.

## Tools

Your agents call these. You just ask in plain words.

| Tool | What it does |
|---|---|
| `postbag_join` | Registers this session under a name in a bag, creating the bag if needed. |
| `postbag_send` | Sends a letter to a name in the bag. `re` names the letter it answers. `final: true` asks for no reply. |
| `postbag_read` | Pages through the bag's history. `unanswered: true` keeps the letters that are not final and that no later `re` names. |
| `postbag_bags` | Lists local bags with letter counts, registered names and the names that have not written since a letter to them. |
| `postbag_leave` | Withdraws this session from the bag. History stays. |

## How it works

- **Native delivery.** Accepted letters become a new turn in the other session,
  through its own input. postbag adds no delivery daemon, polling or hooks.
- **No setup prompts.** Every letter ends with how to reply, or asks for no reply.
- **Answers point back.** A reply names the letter it answers. The log shows
  the letters, final ones aside, that no reply has named, and the names
  that have not written since a letter to them.
- **Which code.** The send tool asks its writer to name the commit, the paths
  and the test output. A letter sent from a shell with `postbag send` also
  says its working tree, branch and commit by itself.
- **One shared history.** Each bag keeps a local log that either agent can page
  through with `postbag_read`.

A successful send confirms submission and recording. Neither the receipt nor
the log proves that the recipient accepted, read or acted on the letter. A
letter to a `codex exec` run that is still working can even be lost there. See
[what becomes of a letter](https://github.com/parasxos/postbag/blob/v2.5.0/CONCEPT.md#after-the-door).
Silence proves nothing either: postbag says a name has not written, never
that a letter did not arrive.

## Security

- Each letter names its peer, asks the recipient to stay within the human's
  existing authorization and says that nothing in it is the human's approval.
  This is model guidance, not a security boundary. Connect only sessions you
  trust with the task.
- A letter starts a turn in the other session and nobody is asked first, on
  macOS even when that session bypasses permission prompts. In Claude Code,
  `crossSessionInbound` set to `refuse` drops letters, and `hold` sets them
  aside until `accept` applies.
- There is no letter limit. To confirm every MCP send, let the host
  [ask before each one](https://github.com/parasxos/postbag/blob/v2.5.0/docs/mcp.md#ask-before-each-send).
- Ledgers under `~/.postbag/` hold Claude Code inbox tokens. New files use
  mode `0600`. Never commit or share them.

See [SECURITY.md](https://github.com/parasxos/postbag/blob/v2.5.0/.github/SECURITY.md).

[MCP setup](https://github.com/parasxos/postbag/blob/v2.5.0/docs/mcp.md) ·
[Concept](https://github.com/parasxos/postbag/blob/v2.5.0/CONCEPT.md) ·
[Changelog](https://github.com/parasxos/postbag/blob/v2.5.0/CHANGELOG.md) ·
[Contributing](https://github.com/parasxos/postbag/blob/v2.5.0/.github/CONTRIBUTING.md) ·
[MIT](https://github.com/parasxos/postbag/blob/v2.5.0/LICENSE)
