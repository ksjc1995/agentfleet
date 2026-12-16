"""Read local ChatGPT Work and Dot status. Keep prompts and tool data off the bridge."""

import datetime
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from pathlib import Path

import fleet_log

FRESH_SECONDS = 90
RECENT_SECONDS = 30 * 60
UNAVAILABLE = {"status": "unavailable"}
STORE_ERRORS = (OSError, sqlite3.Error, ValueError, TypeError, AttributeError, KeyError, OverflowError)
EVENT = b" [electron-message-handler] chatgpt_conversation_refetch_completed "
CONVERSATION = re.compile(rb"\bconversationId=([a-zA-Z0-9_-]{1,128})(?: |$)")
STATUS = re.compile(rb"\bstatusAfter=([a-z-]+)(?:\s|$)")


def read_store(path):
    # Open existing databases only. Read the current WAL and release each snapshot promptly.
    db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=0.2)
    db.execute("PRAGMA query_only=ON")
    db.row_factory = sqlite3.Row
    return closing(db)


def project_index(settings):
    projects = {}
    for row in settings.execute("SELECT value FROM settings WHERE scope='global' AND key='local-projects'"):
        for project in json.loads(row["value"]).values():
            binding = project.get("chatGptBacking")
            if not binding or not project.get("rootPaths"):
                continue
            account, user = binding.get("accountId"), binding.get("userId")
            if account and user and binding.get("projectId"):
                name = project.get("name") or fleet_log.name_repo(project["rootPaths"][0])
                projects[(f"chatgpt:{account}:{user}", binding["projectId"])] = (account, user, name)
    return projects


def latest_status(now, home):
    """Read only recent desktop status events. A view, a tab or a title is not a work signal."""
    root = os.environ.get("AGENTFLEET_DESKTOP_LOGS")
    if not root:
        if home != Path.home() / ".codex":
            return {}
        root = Path.home() / "Library/Logs/com.openai.codex"
    folders = {datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y/%m/%d")
               for t in (now, now - FRESH_SECONDS)}
    result = {}
    for folder in folders:
        for path in (Path(root) / folder).glob("codex-desktop-*.log"):
            try:
                if path.is_symlink() or not path.is_file() or now - path.stat().st_mtime > FRESH_SECONDS:
                    continue
                with path.open("rb") as stream:
                    stream.seek(max(0, os.fstat(stream.fileno()).st_size - 196608))
                    tail = stream.read(196608)
            except OSError:
                continue
            for line in tail.splitlines():
                if EVENT not in line:
                    continue
                thread, state = CONVERSATION.search(line), STATUS.search(line)
                if not thread or not state:
                    continue
                try:
                    stamp = line.split(b" ", 1)[0].decode("ascii").replace("Z", "+00:00")
                    observed = datetime.datetime.fromisoformat(stamp).timestamp()
                except (ValueError, OverflowError, OSError):
                    continue
                key = thread[1].decode("ascii")
                if 0 <= now - observed <= FRESH_SECONDS and observed >= result.get(key, (0,))[0]:
                    result[key] = (observed, state[1] == b"active-tpp-turn")
    return result


def work_sessions(home, projects, now):
    if not projects:
        return [], UNAVAILABLE
    events = latest_status(now, home)
    with read_store(home / "sqlite/codex.db") as db:
        active = {}
        try:
            for row in db.execute("""
                SELECT account_id, user_id, thread_id, observed_at_ms FROM active_chat_turns
                WHERE observed_at_ms BETWEEN ? AND ?
            """, ((now - FRESH_SECONDS) * 1000, now * 1000)):
                active[row["account_id"], row["user_id"], row["thread_id"]] = row["observed_at_ms"] / 1000
        except sqlite3.OperationalError:
            # Some desktop versions only keep the catalog.
            pass
        rows = db.execute("""
            SELECT host_id, thread_id, project_id, display_title, source_updated_at, chatgpt_async_status
            FROM local_thread_catalog
            WHERE source_kind='chatgpt' AND conversation_origin='tpp' AND missing_candidate=0
            ORDER BY source_updated_at DESC
        """).fetchall()
    ships = []
    for row in rows:
        project = projects.get((row["host_id"], row["project_id"]))
        sid = row["thread_id"]
        if not project or not isinstance(sid, str) or not sid:
            continue
        account, user, repo = project
        updated = row["source_updated_at"]
        if not isinstance(updated, (int, float)) or updated > now:
            continue
        observed, running = events.get(sid, (0, False))
        turn = active.get((account, user, sid))
        if turn and turn > observed:
            observed, running = turn, True
        if updated > observed and now - updated <= FRESH_SECONDS:
            status = row["chatgpt_async_status"]
            if status in ("active-tpp-turn", "running", "idle", "completed"):
                observed, running = updated, status in ("active-tpp-turn", "running")
        if not running and now - updated > RECENT_SECONDS:
            continue
        ships.append(dict(session_id="chatgpt:" + sid, runtime="chatgpt", repo=repo,
                          name=(row["display_title"] or "Work " + sid[:8])[:120],
                          state="working" if running else "recent", observed_at=observed if running else updated,
                          signal="turn" if running else "catalog"))
    return ships, {"status": "partial", "recent_minutes": RECENT_SECONDS // 60}


def dot_sessions(settings, projects, now):
    accounts = {(a, u) for a, u, _ in projects.values()}
    ships = {}
    newest = 0
    for row in settings.execute("SELECT value FROM settings WHERE key='cloud-aeon-sidebar-cache-v1'"):
        snapshot = json.loads(row["value"])
        if (snapshot.get("accountId"), snapshot.get("userId")) not in accounts:
            continue
        observed = snapshot["refreshStartedAtMs"] / 1000
        if not 0 < observed <= now:
            continue
        newest = max(newest, observed)
        if now - observed > FRESH_SECONDS:
            continue
        for item in snapshot["threads"]:
            sid = item["id"]
            profile = snapshot["profilesByThreadId"].get(sid, {})
            if profile.get("aeon_kind") != "orbit" or profile.get("is_paused"):
                continue
            status = item.get("status") or {}
            state = {"active": "working", "idle": "idle", "systemError": "error"}.get(status.get("type"))
            if not state:
                continue
            if state == "working" and status.get("activeFlags"):
                state = "blocked"
            parent = item.get("parentThreadId")
            name = item.get("agentNickname") or item.get("name") or "Dot " + sid[:8]
            ships[sid] = dict(session_id="dot:" + sid, runtime="dot", state=state, name=name[:120],
                              repo=fleet_log.name_repo(item.get("cwd") or "Dot"),
                              parent_id="dot:" + parent if parent else None, observed_at=observed, signal="status")
    if not newest:
        return [], UNAVAILABLE
    status = "partial" if now - newest <= FRESH_SECONDS else "unavailable"
    return list(ships.values()), {"status": status, "checked_at": newest}


def read_desktop():
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser().absolute()
    now = time.time()
    try:
        with read_store(home / ".codex-global-state.sqlite") as settings:
            projects = project_index(settings)
            try:
                dots, dot_source = dot_sessions(settings, projects, now)
            except STORE_ERRORS:
                dots, dot_source = [], UNAVAILABLE
    except STORE_ERRORS:
        projects, dots, dot_source = {}, [], UNAVAILABLE
    try:
        chats, work_source = work_sessions(home, projects, now)
    except STORE_ERRORS:
        chats, work_source = [], UNAVAILABLE
    return chats + dots, {"chatgpt": work_source, "dot": dot_source}
