# AgentFleet

Track Claude Code, ChatGPT Work, Codex and Dot sessions on a local map. Each ship represents one session. Switch between **Apps** and **Projects** to see where the same ship works.

![Sixteen ships move from four app planets to four project planets. AF-01 stays selected.](docs/media/sector-map.gif)

Blue trails show work. A yellow **?** marks a request. A red **!** marks a block or an error. All images on this page use sample sessions.

## Screenshots

Select an image to open it at full size.

<p align="center">
  <a href="docs/media/desktop.jpg"><img src="docs/media/desktop.jpg" width="35%" alt="Desktop map with four apps and a question about cart totals"></a>
  <a href="docs/media/roster.jpg"><img src="docs/media/roster.jpg" width="49%" alt="Fleet roster with the selected session and a request in the inbox"></a>
  <a href="docs/media/mobile.jpg"><img src="docs/media/mobile.jpg" width="13%" alt="Mobile view with two sessions that need attention"></a>
</p>

## Try the demo

Run the sample fleet with Python 3. The demo does not read your sessions or install hooks.

```sh
git clone https://github.com/ksjc1995/agentfleet.git
cd agentfleet
python3 tests/preview_fleet.py --ships 1000 --projects 50 --live --demo
```

Open [the demo](http://127.0.0.1:1702/). Press Ctrl+C in the terminal to stop it.

### Find one ship in a fleet of 1,000

The [large fleet map](docs/media/large-fleet.jpg) shows a sample in orbit. Each planet counts all matching ships. The roster includes every match.

1. Select **List** and then **Needs attention**. The demo shows 97 matches.
2. Set the status to **Blocked** and the source to **Codex**. Ten ships remain.
3. Select **AF-575** and switch to **Map**. The mint frame marks the same ship.

![The list narrows from 1,000 ships to 10 blocked Codex sessions. The map highlights AF-575.](docs/media/find-a-ship.gif)

## View local sessions

On macOS, run `bridge/Start-Bridge.command` from the clone. Open [the local map](http://127.0.0.1:1701/). The launcher keeps its data in `.local-map/` and leaves your hooks unchanged.

Select **Session sources** to check which apps report activity. Some cloud tasks can be missing. **Recent** means a ChatGPT Work chat had an update without a current work signal. See the [bridge guide](docs/bridge.md) for source limits, filters and controls.

## Install session instructions and hooks

This step is optional. Run the setup command for each host you use. Keep the clone in place because sessions load files from it.

```sh
./setup --host claude
./setup --host codex
```

- **Claude Code** links `~/.claude/CLAUDE.md`, `linear.md`, the rules, hooks and skills to this clone. Setup registers the hooks in `~/.claude/settings.json`.
- **Codex** gets a copy of `~/.codex/AGENTS.md` built from the prime directives and your captain's log. Setup links the skills. Only Claude Code uses the path rules, `linear.md` and hooks.
- **Backups** go to `~/.agentfleet/backups/<time>/` before setup replaces a file. A second run keeps the existing links.

Run `git pull` to update the clone. Run `./setup --host codex` again to update the Codex instructions. To undo setup, remove the links and restore the files from the backup directory. The registered Claude Code hooks then do nothing until you remove them.

### Answer Claude Code requests

After you install the Claude Code hooks, stop the local map and start the bridge from the clone.

```sh
python3 bridge/serve.py
```

Open the one-time link that the terminal prints. The paired browser can answer questions and approve or deny commands. You can also answer in the original session. After a bridge update, run `./setup --host claude` again and restart the bridge. See [browser pairing](docs/bridge.md#pair-your-browser-once-per-start) for details.

## Prime directives

| File | When a session reads it |
|---|---|
| `prime-directives/AGENTS.md` | Every session, from the start |
| `prime-directives/rules/*.md` | When the session touches a file matching the rule's `paths:` list |
| `prime-directives/linear.md` | Before filing, updating or closing a Linear issue, or starting work from one |

Examples in them are neutral. Your own repo names, teammates and real examples go in your captain's log, `~/.agentfleet/captains-log.md`. It stays on your machine with its own git history: Claude Code loads it through the last line of `AGENTS.md`, and `setup --host codex` appends it to Codex's `AGENTS.md`.

## Academy

`/academy` reads your recent sessions and every project's memories, finds the corrections you keep repeating, and proposes changes: generic lessons as a draft PR to this repo, named ones to your captain's log. It writes nothing until you approve. Its ledger lives in `~/.agentfleet/academy/`. `academy/kobayashi-maru/` will hold the hard eval set; it is empty.

## Also here

| Path | What it is |
|---|---|
| `skills/runbook/` | Plans or runs a multi-PR project from a Linear runbook |
| `skills/prune-tests/` | Deletes unit tests that wouldn't catch a bug the flow tests miss |
| `hooks/` | Claude Code hooks: the fleet log the bridge reads, a naming and comment check after each commit, a list of merged worktrees when you say "merged", and a reminder of the writing rules after compaction |
| `bridge/` | The bridge server, its page and the fleet log they share |
| `docs/architecture.md` | How setup, the hooks, the fleet log and the bridge fit together |
| `docs/bridge.md` | What the bridge shows, where each hail and report comes from, and what clears it |

Extra folders for the merged-worktree hook to search go in `~/.agentfleet/repo-globs`, one glob per line.
