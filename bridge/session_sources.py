"""Read session metadata. Never infer work from an open window or an old chat."""
import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

import desktop_sessions
import fleet_log

OLD_JOB_SECONDS = 24 * 3600
HEARTBEAT_SECONDS = 5
HEARTBEAT_EXPIRY = 3 * HEARTBEAT_SECONDS


def claude_config():
    return Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")


def interactive_sessions():
    """Match each registration to the Claude binary running under the same PID."""
    records = {}
    for path in (claude_config() / "sessions").glob("*.json"):
        if not path.stem.isdecimal() or path.is_symlink():
            continue
        try:
            item = json.loads(path.read_text())
            if (item.get("kind") == "interactive" and str(item.get("pid")) == path.stem
                    and isinstance(item.get("sessionId"), str) and item["sessionId"]):
                records[path.stem] = item
        except (OSError, ValueError, AttributeError):
            continue
    if not records:
        return []
    try:
        result = subprocess.run(
            ["lsof", "-a", "-p", ",".join(records), "-d", "txt", "-Fpn"],
            capture_output=True, text=True, timeout=3,
        )
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    if result.returncode not in (0, 1):
        return None
    pid, live = "", {}
    for line in result.stdout.splitlines():
        if line.startswith("p"):
            pid = line[1:]
        elif line.startswith("n") and pid in records:
            version = records[pid].get("version")
            if line.endswith("/claude") or (version and line.endswith("/claude/versions/" + str(version))):
                live[pid] = records[pid]
    return list(live.values())


def merge_claude(sessions):
    terminals = interactive_sessions()
    merged = {row["sessionId"]: row for row in sessions}
    for row in terminals or ():
        sid = row["sessionId"]
        if sid not in merged:
            merged[sid] = row
    recent, older = [], []
    now = time.time()
    for session in merged.values():
        job = str(session.get("id", ""))
        if (session.get("kind") == "background" and re.fullmatch("[0-9a-fA-F-]{8,36}", job)
                and (session.get("state") or session.get("status")) in ("blocked", "idle")):
            try:
                modified = (claude_config() / "jobs" / job / "state.json").stat().st_mtime
                if now - modified > OLD_JOB_SECONDS:
                    older.append({"name": session.get("name") or job[:8], "changed": modified})
                    continue
            except OSError:
                pass
        recent.append(session)
    return recent, {"status": "connected" if terminals is not None else "limited",
                    "older": len(older), "history": older}


def loaded_threads():
    """Use the running Codex daemon. Do not start one or resume any threads."""
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    if not (home / "app-server-control/app-server-control.sock").exists():
        return None
    with subprocess.Popen(["codex", "app-server", "proxy"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) as proc:
        timer = threading.Timer(4, proc.kill)
        timer.start()
        try:
            def send(payload):
                proc.stdin.write(json.dumps(payload) + "\n")
                proc.stdin.flush()

            def request(method, params):
                send({"id": 1, "method": method, "params": params})
                for line in proc.stdout:
                    msg = json.loads(line)
                    if msg.get("id") == 1 and "method" not in msg:
                        if "error" in msg:
                            raise ValueError("Codex declined a metadata request")
                        return msg["result"]
                raise EOFError

            request("initialize", {"clientInfo": {"name": "agentfleet", "version": "1.0"}})
            send({"method": "initialized"})
            threads, cursor = [], None
            while True:
                page = request("thread/loaded/list", {"cursor": cursor, "limit": 100})
                for key in page["data"]:
                    info = request("thread/read", {"threadId": key, "includeTurns": False})
                    thread = info["thread"]
                    if thread["status"]["type"] != "notLoaded":
                        threads.append(thread)
                cursor = page.get("nextCursor")
                if not cursor:
                    return threads
        finally:
            timer.cancel()
            proc.terminate()


def codex_ships(threads):
    result = []
    for thread in threads:
        status = thread["status"]
        state = {"active": "working", "idle": "idle", "systemError": "error"}.get(status["type"], "unknown")
        if state == "working" and status.get("activeFlags"):
            state = "blocked"
        parent = thread.get("parentThreadId")
        name = thread.get("agentNickname") or thread.get("name") or "Codex " + thread["id"][:8]
        result.append(dict(runtime="codex", session_id="codex:" + thread["id"], state=state,
                           name=name, repo=fleet_log.name_repo(thread.get("cwd") or "Codex"),
                           parent_id="codex:" + parent if parent else None))
    return result


def local_tasks():
    # A command reports its own lifetime. It cannot approve a prompt or supply a session key.
    tasks = []
    for path in (Path(fleet_log.find_fleet_home()) / "activity").glob("*.json"):
        try:
            if path.is_symlink() or not 0 <= time.time() - path.stat().st_mtime <= HEARTBEAT_EXPIRY:
                continue
            record = json.loads(path.read_text())
            if record["runtime"] not in ("codex", "chatgpt", "dot"):
                continue
            key = record.get("session")
            sid = record["runtime"] + ":" + key if key else "task:" + path.stem
            tasks.append(dict(runtime=record["runtime"], session_id=sid, state="working", signal="command",
                              name=str(record["name"])[:120], repo=str(record["repo"])[:100]))
        except (ValueError, KeyError, TypeError, OSError):
            continue
    return tasks


def read_other_sources(local_map=False):
    ships, sources = desktop_sessions.read_desktop() if local_map else ([], {})
    try:
        threads = loaded_threads()
        ships.extend(codex_ships(threads or []))
    except (OSError, EOFError, KeyError, TypeError, ValueError, AttributeError):
        threads = None
    sources["codex"] = {"status": "connected" if threads is not None else "unavailable"}
    for runtime in ("chatgpt", "dot"):
        sources.setdefault(runtime, {"status": "unavailable"})
    # Merge a local command with its parent. Do not hide a reported error or request.
    indexed = {ship["session_id"]: ship for ship in ships}
    for task in local_tasks():
        existing = indexed.get(task["session_id"])
        if not existing:
            indexed[task["session_id"]] = task
        elif existing["state"] in ("recent", "idle", "unknown"):
            existing.update(state="working", signal="command")
            existing.pop("observed_at", None)
        if sources[task["runtime"]]["status"] == "unavailable":
            sources[task["runtime"]] = {"status": "local"}
    return list(indexed.values()), sources
