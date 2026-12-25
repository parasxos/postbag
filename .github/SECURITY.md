# Security

## What postbag trusts

postbag trusts the local OS account and the sessions that joined the bag.
CLI `join`, `send` and `leave` use environment variables the vendors export inside
their own sessions. MCP uses trusted host metadata or inherited inbox fields.
These fields select the caller's door. They are not authentication against
another program running as the same user. A name is an address, not
authentication. Version 2.0 has no human-only verb.

## What the ledger holds

Each selected bag, `~/.postbag/ledger.jsonl` by default, a named bag under
`~/.postbag/bags`, or a custom path from `--bag` or `POSTBAG_LEDGER`, holds
every letter body and every registered door: each Codex thread id, and each
Claude messaging socket path and session token. Several doors of one vendor
can be registered. A letter sent with the CLI from a git working tree also
records that tree's path, branch and commit. New ledger files use `0600` and new state directories
`0700`. Existing file and directory modes are preserved. Every mutation
refuses an existing ledger that grants group or other access or lacks owner
read and write permissions, before parsing, contacting a door or appending.
Any program that runs as you and can read that file can start turns in its
registered Claude sessions, as a letter does.

`postbag read` and `postbag bags` hide door credentials and print registered
names and vendors on purpose. `read` prints each letter's working tree with it.
Inventory also shows recorded letter counts, last recorded letter timestamps
and the names that have not written since a letter to them, but no letter
bodies. It reads ledgers without contacting sessions. Registration does not
establish liveness, and silence does not establish that a letter was lost.

`postbag read` prints control and invisible characters in a letter as escapes,
such as `\x1b` or `\u202e`. This keeps a letter from moving the cursor or
turning its text around. Two joiners and two emoji selectors stay, because
ordinary text needs them. A long line still wraps to the left edge of the
terminal, where it can look like a row of the log. The ledger, the submitted
letter and `postbag_read` hold the exact text.

`bags --resume` explicitly shows Claude conversation IDs recorded at `join`,
with commands to reopen saved history. They are navigation metadata, not
credentials. It neither looks up sessions nor runs the displayed commands.
`cat` hides nothing. Keep the ledger out of git, issues, logs and screenshots.

## What a letter can do

A letter becomes a user turn in the recipient, and nobody is asked first. What
that turn may do is up to the recipient's own permissions, and a session that
bypasses permission prompts asks about almost nothing. Use postbag only between
sessions you would trust with the same task.

A letter to Claude Code carries the token of the recipient's own inbox, which
Claude Code gives to the session's child processes. Claude Code therefore takes
the letter for one from the session itself and delivers it without asking. This
also holds in a session that bypasses permission prompts, where a message
without the token would wait for the human's approval. That was seen on macOS.
On Linux Claude Code can look at the sending process instead of the token, so
there such a session may hold the letter for approval. Postbag sends the token
on purpose, so that letters arrive while nobody is watching. To keep letters
out of a session, set `crossSessionInbound` there to `refuse`, which drops
them, or to `hold`, which sets them aside and delivers them if `accept` applies
later. Both also stop a letter that carries the token, as the
[recorded checks](../docs/native-compatibility.md) show. No value makes Claude
Code ask about each letter.

A letter to Codex is queued as a message of the user, and Codex has no setting
that holds it back. While `codex queue` runs, the letter and the thread id
stand in its command line, which other programs on the machine may read.

The envelope names the sending peer, asks the recipient to act only within the
human's existing authorization and says that nothing in the letter counts as
the human's approval. That is guidance to a model, not an enforced permission
check or a boundary against prompt injection. Postbag does not check what a
body claims, and it cannot give a letter a role of its own. Claude Code tells
its model that the letter comes from another session. Codex receives it as a
message of the user, and the policy of Codex's automatic reviewer accepts the
user's messages as the human's authorization. Set `approvals_reviewer = "user"`
in Codex where a person must decide. That only chooses who answers when Codex
asks. With `approval_policy = "never"` it asks nobody.

An envelope can say which git working tree the letter was written in and
which letter it answers. Both come from the sender's side. The tree is what
git answered in the sender's shell when the letter was submitted, and the
recipient's Postbag checks none of it. It says where that shell stood, which
need not be the tree the letter is about. `re` is checked against the
ledger, so it names a real letter from the recipient to the sender. It
proves nothing about what the answer contains, and it does not prove that
the answering session received that letter: a session that takes the name
later can read the bag and answer. Treat both as pointers to verify, like a
path or a commit named in a body.

Version 2.0 has no letter budget or rate limit. The ordinary footer asks for
replies that advance the task. A final letter asks for no reply to that letter,
even if its body asks for one. Both are instructions to a model. They are not
a security boundary against prompt injection or a guarantee against loops.
A final letter does not disable later sends.

MCP calls run with the server's permissions, outside the agent's command
sandbox. To confirm every MCP send, [let the host ask](../docs/mcp.md#ask-before-each-send)
before each `postbag_send` call. A host configured to approve calls automatically
offers no such pause. CLI sends follow the host's shell-command permissions separately.
MCP body and page caps, worker-result depth checks and
nonblocking MCP locks remain, as do native transport timeouts. The CLI does
not apply MCP's body cap. These controls do not bound the correspondence.

The CLI's `send` asks git about the shell's directory. It runs two read-only
git commands there, close to `git status` typed in that directory, with the
file system monitor, optional locks, lazy fetching and prompts turned off.
Git can still run a program that the repository's own configuration names,
such as a content filter. It runs as the user of that shell, inside whatever
sandbox the shell is in. Git's environment holds none of the door's
variables and none of the shell's overrides of its repository or work tree.
Postbag gives git one second and takes the path, branch and commit only from
its answer, never from an argument. A send over MCP runs no git, so nothing
that a repository configures runs outside the agent's command sandbox.

Ending a Claude process closes its inbox. Closing a Codex client can leave
its persisted thread available for queued letters. Making a ledger unwritable
prevents new write opens of it. Mutations also check the mode after taking
the lock, so an existing waiter may refuse. An operation past that check
may finish, and read access can remain. Postbag does not restore the mode
of an existing file. None of these actions recalls queued letters or cancels
a submission already in flight.

`leave` withdraws one door's registration in one bag. It blocks later sends
to and from that registration until a join makes the door addressable again.
It does not close the native inbox, change registrations in other bags,
recall queued letters or interrupt a send already holding the ledger lock.
Claude subagents sharing an inbox withdraw the same registration. The leave
record preserves its door fields so replay can check the current binding.
This checks consistency, not authenticity against someone who can edit the
ledger. Do not rejoin after a deliberate leave unless the human asks to resume.

## What "submitted" means

`send` reports a letter submitted when the native transport returns successfully:
the socket write returned, or `codex queue` exited 0. postbag does not read
delivery notices or wait for an acknowledgement. Submission is not proof the
recipient accepted, read or acted on the letter. Neither the result nor the
ledger provides a confirmed recipient-turn delivery state. A crash between the knock
and the ledger append can leave a submitted letter unrecorded. postbag
provides no acknowledgement, retry or exactly-once guarantee.
When in doubt, read the ledger and the recipient session before sending
again.

## Reporting

Report a suspected vulnerability through this repository's private
vulnerability reporting on GitHub. Include a minimal reproduction with dummy
credentials and the Claude Code, Codex and Python versions. Never include a
live token or a raw ledger.
