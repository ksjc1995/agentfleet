# The bridge

The local map groups sessions by app or project. Each ship represents one session or a tracked command. Only Claude Code hooks can accept answers. Start it yourself with `python3 bridge/serve.py` (`--port` to move it off 1701), open the link it prints, and keep that tab.

## Use the local pixel map

Run `bridge/Start-Bridge.command` on macOS to start the local map. It uses the private `.local-map` directory in this checkout by default. It does not run setup or install hooks. Open `http://127.0.0.1:1701/`. Stop the server with Ctrl+C.

- Select **Needs attention** to find requests, blocked sessions and errors. These ships also come first in the full roster. Select a state below the map to see only that state. Select **All** to remove the state filter.
- Press `/` to search all pages by name, ship code, session ID, project or source. You can combine words. Press Esc to clear the search. **Clear** removes all filters. The map, list, ship details and arrow keys use the same results.
- Select **Apps** to give each app or harness a planet. Select **Projects** to group the same ships by project. The browser saves this choice. It starts with **Apps**. A switch keeps your current ship and filters.
- Select a planet or its name to filter the fleet. Select it again to remove that filter. For example, select an app and then **Projects** to see only projects that use that app.
- Each planet counts all matching ships. Blue shows how many are working. Red shows how many need attention. A large fleet uses a sample in each orbit. Select a planet to page through all its ships. The page size depends on the space available.
- Select **List** to put the roster first. For more than two pages, select the range to jump to a page. Select a row and switch to **Map** to locate that ship. The selection stays in place during updates if the ship still matches. Select its code in **Ship details** to copy its session ID.
- The inbox includes all sessions. In a paired browser, **View request** or **View report** opens the correct message page. Select the code in a message to return to its ship. This clears filters if they hide that ship. Draft answers stay in memory until you reload the page.
- Expand the map to inspect the orbits. Press Esc to return. The pause button stops animation. Session checks continue.
- Live shows the time of the last successful Claude session check. Stale means that check failed or the data is over 30 seconds old. Offline means the bridge did not respond.
- A red exclamation mark shows a block or an error. A yellow question mark means there is a hail. A block alone does not create an approval request.
- Ships orbit their planet. A blue trail and light pulses indicate work. A flashing marker shows requests, blocks and errors. The mint frame marks your selection. Hover over a ship or focus it with Tab to see its name and pause its orbit. The motion control stops all ships.
- Select the source bar to see which sources are available. “No feed” means the map cannot count those agents.

## Session sources

| Source | What the bridge can see |
|---|---|
| Claude Code | The command list plus open terminals. A terminal record must match a running Claude executable. The bridge counts each session once. It puts idle or blocked background jobs with no file update for 24 hours in the older jobs list. |
| ChatGPT | Work chats in linked desktop projects. The desktop app can omit active cloud turns. Recent chats stay on the map for 30 minutes after the last update. A fresh turn signal or a tracked local command changes the state to Working. |
| Codex | Loaded threads from an existing local Codex server. An active thread waiting for input or approval is blocked. Select a child to find its parent if the parent is on the map. A separate desktop or cloud session can be outside this server. |
| Dot | The local map can show a loaded Dot task if the desktop app has a status from the last 90 seconds. It also shows tracked local commands. Check Dot Activity for the full list. |

A local task can run a command through `bridge/track.py`. Supply the runtime, a short public label, then the command and its arguments. Use the same checkout and data directory as the bridge. For example, a local Dot task can run `python3 bridge/track.py dot "Build docs" -- make docs`. The wrapper reports the lifetime of that command. It does not send the prompt, command or output to the map. A record expires after 15 seconds without an update. Use a label that is safe to display before pairing.

Select **ChatGPT** in the source filter to see Work chats. Select **Recent** to see which chats lack a current work signal. Select the ship code in the details panel to copy its session ID. A local command can use that ID to report work on the same ship. For example, run the following command with the copied ID.

```sh
python3 bridge/track.py --session "chatgpt:example-id" chatgpt "Build docs" -- make docs
```

Use the command label for public information only. The launcher reads local status data without changing the desktop app. The map cannot start or answer a ChatGPT or Dot task. Desktop data formats can change. If the data is missing or the bridge cannot read it, check **Session sources**.

The browser draws the sprites locally. Press Start 2P is bundled under the SIL Open Font License in `bridge/pixel-LICENSE.txt`.

## Pair your browser once per start

`serve.py` prints `To answer from the page, open this link once: http://127.0.0.1:1701/#pair=<code>`. Opening it gives that browser the bridge's key, and the address bar drops back to `http://127.0.0.1:1701/`. In view-only mode, the map shows names, projects, states and message counts. Pair to see task text, commands and messages. Hooks must use the same data directory and port as the bridge. The link works once; a restart prints a new one, and the page asks again.

## Read a ship's status

Ship colors identify individual sessions. The marker and the text in the roster show the state.

| State | Meaning |
|---|---|
| Blocked | Claude reports a block without an open question or permission request. Check the terminal for the reason. |
| Needs input | A question or permission request is open, or a pull request needs review after the turn. |
| Working | A session reports work or a tracked command is running. |
| Recent | A ChatGPT Work chat has an update in the last 30 minutes. The bridge lacks a fresh work signal and excludes it from the working count. |
| Shell | Claude reports an open shell. It does not count as working. |
| Error | Codex reports a system error. |
| Report | A completed task has an unread report. |
| Idle | The session is open without an active task. |
| Unknown | The session has no known state. |

## Each hail and report has one source and one thing that clears it

| You see | It comes from | It clears when |
|---|---|---|
| A Claude ship joins its project | Claude session metadata or the `SessionStart` hook | The session exits or disappears from both Claude sources |
| The task panel shows the first line of your prompt | `UserPromptSubmit` | The turn ends (`Stop`) |
| A question hail | `Stop` reads the turn's final message: the text under a Questions heading, a numbered line ending in "?" in its last section, or a last paragraph ending in "?" | You send the session your next prompt, or it exits |
| A picker hail, with each question and its options | `PreToolUse` on `AskUserQuestion` | You send an answer or dismiss it on the bridge, it's answered or fails in the terminal (`PostToolUse`, `PostToolUseFailure`), your next prompt, or the turn ends |
| A permission hail naming the tool and its command, file or URL | `PermissionRequest`; a `permission_prompt` `Notification` adds one only when no picker or permission hail is open | You allow, deny or dismiss it on the bridge, the tool runs or fails, your next prompt, or the turn ends; the same request asked again replaces it |
| Answer buttons on a picker or permission hail | `wait-for-bridge-answer.py`, which waits on that exact request | As the hail; "Answer it in the terminal" shows instead when no hook waits on it, as for a permission hail added from a `Notification` or one asked while the bridge was down |
| A PR hail with "Open the PR", linking only to `https://github.com/` | `PostToolUse` on a `Bash` call that runs `gh pr create` as a command, at the start of a line or after `;`, `&`, `\|` or `(`, and prints a PR link | GitHub shows the PR merged or closed, checked about once a minute, or you dismiss it |
| The session's message about its PR, on the PR hail | `Stop`: a final message that names one of the session's open PRs by link, `repo#N` or `#N` replaces the hail's text instead of becoming a report | As the PR hail |
| A report under "Reports", newest first | `Stop`: a final message with no question | You mark it read, "Mark all" clears reports across all pages up to the latest report in that update, or the session exits |
| The idle count | Ships with nothing open | Select Idle in the status filter to list them |

## Answering from the bridge

- **A picker** shows each question with its options as buttons; "(pick any)" marks a multi-select question. Type in the box under a question to give your own answer: for a single-choice question it replaces the button you picked, for a multi-select one it joins them. Send stays greyed out until every question has an answer. The session gets your answer as if you had picked it in the terminal.
- **A permission prompt** shows the session's description and the tool's full input: a `Bash` command in full with any other settings under it (such as `run_in_background`), any other tool's input as JSON. Allow runs it once; Deny tells the session "The user denied this on the bridge." Neither changes the session's permission rules.
- **Dismiss** takes a hail off the bridge without answering it. A picker or permission prompt stays open in the terminal, and its waiting hook stops.
- **The terminal still works.** The prompt is on screen there the whole time; answering it there clears the hail and stops the waiting hook.
- **"This was already answered, or the session stopped waiting for it"** shows when you answer a prompt that was answered in the terminal a moment before, or whose hook stopped. A prompt that a second process also asks about loses its buttons the same way.

## Known limits

- **A question left in the turn's text** is answered by your next prompt in the terminal.
- **A missing feed gives no count.** A Codex server can report its own loaded threads. The map cannot infer all active sessions from recent chat titles or open processes.
- **A session started before `setup` registered `fleet-log.py`** shows as a ship with no hails or reports.
- **A text question in another form is a report,** for example a question in the middle of the message.
- **A prefixed command isn't recognized as creating a PR,** for example `timeout 30 gh pr create`.
- **A later message about a PR replaces the earlier one** on its hail; another session's message about the PR stays a report.
- **A bare `#N` meaning an issue** lands on the session's open PR with the same number.

- **Allowing a command in the terminal leaves its hail until the command finishes.** A click on the bridge in that time changes nothing.
- **Denying in the terminal, or pressing Esc,** leaves the hail until your next prompt or the turn ends.
- **Restarting the bridge sends every waiting prompt back to the terminal,** since each hook stops when it finds no bridge.
- **A `claude -p` run that hits a permission prompt can wait while the bridge runs,** until you answer it on the bridge or the bridge marks its ship gone.
- **The pairing link doesn't stop everything:** see `docs/architecture.md` for what it leaves open.

## Checking a change

`uvx pytest tests -q` runs `tests/test_bridge.py`, which pipes hook events into `hooks/fleet-log.py`, runs `hooks/wait-for-bridge-answer.py` and calls the bridge's HTTP API for each row above. To see the page, run `AGENTFLEET_HOME=<scratch dir> python3 bridge/serve.py --port 1702` and open the link it prints. A waiting hook asks port 1701 unless the session runs with `AGENTFLEET_BRIDGE_PORT=1702`.
