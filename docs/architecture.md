# How agentfleet fits together

agentfleet is one set of instructions, skills and hooks that every Claude Code and Codex session on a machine loads, plus the bridge: a local page that shows every session and what waits on its user.

## Terms

| Term | Means |
|---|---|
| Prime directives | `prime-directives/AGENTS.md`, the instructions every session reads from its start |
| Rules | `prime-directives/rules/*.md`, read when a session touches a file matching the rule's `paths:` list |
| Captain's log | `~/.agentfleet/captains-log.md`: the user's own repos, people and real examples, kept off the repo |
| Ship | A running session; its planet is the repo it works in, worktrees included |
| Hail | Something a ship waits on the user for: a question its turn ended on, an open picker, a permission prompt, or a pull request to mark ready and merge |
| Report | A turn's final message that isn't a question |
| Fleet log | `~/.agentfleet/fleet.db`, the SQLite file the hooks write and the bridge reads |
| Pairing link | The one-time link `serve.py` prints when it starts; the browser that opens it can answer, dismiss and mark read |

## Setup links every session to the clone, so the main checkout is live

`./setup` makes the home directory point at files in the clone, so a change reaches every session as soon as the clone's `main` is pulled. Running it again changes nothing; each file it replaces moves to `~/.agentfleet/backups/<time>/`.

| `setup` | Writes |
|---|---|
| `--host claude` | Links `~/.claude/CLAUDE.md` to `prime-directives/AGENTS.md`, and links `linear.md`, `rules/`, `hooks/` and the skills; registers the hooks in `~/.claude/settings.json` |
| `--host codex` | Writes `~/.codex/AGENTS.md` as a copy of the prime directives plus the captain's log, and links the skills; Codex gets no rules, `linear.md` or hooks |

Each hook is registered as `python3 <hook> || true`. A missing script makes Python exit 2, and exit 2 tells Claude Code to block the prompt, tool call or turn end, so the `|| true` keeps a broken link from stopping every session.

## Names stay in the captain's log, never in the repo

The repo is public, so the prime directives, skills and docs use neutral examples. The last line of `prime-directives/AGENTS.md` loads `@~/.agentfleet/captains-log.md` into Claude Code; `setup --host codex` appends the log to Codex's copy. `~/.agentfleet/` is its own git repository, which ignores `fleet.db*` and `fleet-log-errors.log`.

## Hooks record and remind; one feeds the bridge and one carries your answers

| Hook | Runs on | Does |
|---|---|---|
| `fleet-log.py` | `SessionStart`, `UserPromptSubmit`, `PreToolUse` on `AskUserQuestion`, `PermissionRequest`, `PostToolUse`, `PostToolUseFailure`, `Notification`, `Stop`, `SessionEnd` | Records ships, hails and reports in the fleet log; prints nothing, so it never answers or blocks; its errors go to `~/.agentfleet/fleet-log-errors.log` |
| `wait-for-bridge-answer.py` | `PermissionRequest`, with a one-day timeout | Waits while the picker or permission prompt stays open, asking the bridge every half second for your answer to that exact request; prints the answer as Claude Code's decision, or nothing once the prompt is answered in the terminal, dismissed, no bridge runs or its session ends |
| `check-code-style.py` | `PostToolUse` on `Bash` | After a `git commit`, reports the branch's comment ratio and new names against `rules/code.md` |
| `list-merged-worktrees.py` | `UserPromptSubmit` | When the prompt says "merged", lists worktrees and branches whose pull request merged; extra folders to search go in `~/.agentfleet/repo-globs` |
| `remind-after-compaction.py` | `SessionStart` after a compaction | Puts the writing section of the prime directives and `rules/code.md` back in front of Claude |

## Local session discovery

`bridge/session_sources.py` merges the Claude command list with live terminal records. It checks the executable for each process ID with one `lsof` call. It reads the modification time of the background job record to separate older jobs from the live map.

The Codex reader connects through `codex app-server proxy` when the local service has a control socket. It asks for loaded thread IDs and reads metadata with `includeTurns` set to false. It never starts a daemon or resumes a thread. The server keeps this list in memory. The browser receives a parent ID when the source supplies one.

`bridge/track.py` runs one local command for a ChatGPT, Codex or Dot task. It writes a temporary activity record and updates it every five seconds. The map ignores records older than 15 seconds. The wrapper removes the record at exit. The runtime label comes from the caller. It is not proof of a connection to a cloud agent.

## The bridge reads the fleet log and keeps your answers in memory

1. Each session's `fleet-log.py` writes a `ships` row per session and an `entries` row per hail or report into `~/.agentfleet/fleet.db`.
2. `bridge/serve.py` reads `claude agents --json` every few seconds, to learn which sessions run and whether each is busy, and removes a session when both Claude sources lose it. About once a minute it asks `gh pr view` about each open PR hail and clears the ones GitHub shows merged or closed.
3. `bridge/arcade.js` fetches `/api/fleet` every three seconds. It draws the ships, project map, session details and messages. The CLI can supply `state` or the older `status` field. The server keeps the last valid map if the CLI fails. The `sync` object gives the check result and the time of the last success. The map flags stale data. An unpaired browser gets session names, IDs, project names, states, runtime and counts. Only a paired browser gets paths, task text, hails and reports.
4. The page's writes dismiss a hail or mark reports read (`POST /api/entries/<id>/resolve`, `POST /api/reports/resolve?through=<id>`) and answer a request (`POST /api/answers/<key>`).

With `--local-map`, `bridge/desktop_sessions.py` reads two local SQLite databases in read-only mode. A project must have a local folder and a matching account, user and project in the desktop catalog. The bridge reads only Work conversations. It does not fetch their turns. The map can display a conversation title, project name, ID, time and state before pairing.

The reader checks active turns, explicit catalog states and completed ChatGPT status updates in the desktop log. It checks at most the last 192 KiB of each recent desktop log file. It uses the timestamp, conversation ID and state. A fresh active signal expires after 90 seconds. A title change alone can only show a chat as Recent. Recent entries expire after 30 minutes. A Dot profile alone cannot create a ship. The desktop snapshot must have a fresh loaded thread for a linked account. If a source fails, other sources continue to work.

A local command can supply its parent ID with `bridge/track.py --session`. The bridge merges the command with the matching ship. It keeps a block or error visible. When the command ends, the next check uses the desktop state again. The bridge keeps this data in memory and does not copy chat history into the fleet log.

The bridge groups open entry types by session ID once per read. The browser indexes ships by session ID. Search and filters run on the complete list before paging. The map groups the results by runtime or project. It shows up to eight planets and up to ten ships per planet. Screen size sets both limits. The overview reserves space for work and alerts. It includes the selected session. A single planet uses pages in roster order. The roster shows 12 rows per page. Each inbox tab shows eight messages per page. The view keeps the selected session if it still matches. Activity on another project does not require a new star field.

The map uses one canvas for the trails in each orbit. A shared period and angle keep the trails and ships together. The browser keeps the position of each ship that remains in an orbit of the same size. A new ship takes an open position. The map pauses motion when the tab is hidden or a dialog is open. It uses the system motion preference until the user selects a setting.

Run `python3 tests/preview_fleet.py --live` to check the UI on port 1702 with 1,000 sample ships. The preview uses the same files as the bridge. It has no connection to an agent, accepts no answers and makes no changes to the fleet log.

Answers never pass through the fleet log, since any session can write it:

1. `fleet-log.py` stores a request key on each picker and permission hail: a hash of the session, the tool and its input. When that tool finishes, it closes the hail with the same key, and no other.
2. `wait-for-bridge-answer.py` finds its hail by that key, then sends `serve.py` the session, tool, input, hail id and a random code of its own on `POST /api/waits` every half second. The server works out the request key from the input and keeps the request in memory under a key made from it and the hook's code; a request not asked about for five seconds is dropped with any answer to it. When nothing listens on the port, the hook stops and the prompt stays in the terminal.
3. `/api/fleet` adds the request, with its full input, to the hail it names, but only for the paired page and only while one process asks about that hail; when a second one does, the hail shows no buttons and the bridge refuses answers to it. The page shows that input rather than the hail's text.
4. Your answer is checked against the request (every question of a picker answered; allow or deny for a command) and refused if the hail is already closed. It is held in memory until that hook's next ask takes it; the hook prints it and closes its hail. Only the hook that asked can take it, so the same command asked again later waits for its own answer.

`bridge/fleet_log.py` is the one module that reads and writes the fleet log; the hook and the server both import it. What each hail and report means, and what clears it, is in `docs/bridge.md`.

## The bridge answers only its own pages on 127.0.0.1, and changes only for the paired browser

`serve.py` listens on `127.0.0.1:1701`. It refuses a request whose `Host` isn't `127.0.0.1` or `localhost` on its port, and one whose `Origin` names another site, so a page on another site can't read the fleet log or clear entries, even through a DNS name rebound to 127.0.0.1. `~/.agentfleet/` is readable only by its owner.

Every session runs as you and can reach 127.0.0.1, so answers need more than that. When `serve.py` starts it makes a pairing code and a separate page key, both random and kept only in memory, and prints `http://127.0.0.1:1701/#pair=<code>`. The page that opens the link trades the code for the key once (`POST /api/pair`), keeps the key in its own storage and sends it as `X-Bridge-Key`; every answer, dismissal and mark-read without it is refused. A restart makes a new code and key.

This doesn't stop a session that started the bridge itself and so saw the link, any process that listens on the bridge's port while the bridge is down, one that drives your own browser, or one that reads the key from your browser's files. `POST /api/waits` takes no key, since the hooks have none, so a session can also log a picker under another session's name and ask for its answer: you see an ordinary picker, and what you choose or type goes to that session. It can't get a command approved that the card doesn't show.

## Specs are flow map artifacts; the docs describe what is built

A feature with more than a couple of states or actors starts as a flow map: an artifact outside the repo listing every path, which is updated while the paths get built. The PR that builds a path describes it here or in the feature's doc and marks it built on the map; once every path is built, the map is marked done.

## Trying a change

```
HOME=<scratch dir> ./setup --host claude
AGENTFLEET_HOME=<scratch dir> python3 bridge/serve.py --port 1702
uvx pytest tests -q
```

Use a scratch home for `setup`, never your own. The tests in `tests/test_bridge.py` pipe hook events into `hooks/fleet-log.py`, run `hooks/wait-for-bridge-answer.py` the way Claude Code does, and call the bridge's HTTP API the way the page does. The answer hook finds the bridge on port 1701, or on `AGENTFLEET_BRIDGE_PORT` when that's set, which the tests use to reach a bridge on a free port.
