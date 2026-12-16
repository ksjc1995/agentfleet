import http.client
import json
import os
import queue
import signal
import sqlite3
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager, suppress
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
HOOK = REPO / "hooks" / "fleet-log.py"
ANSWER_HOOK = REPO / "hooks" / "wait-for-bridge-answer.py"
SERVER = REPO / "bridge" / "serve.py"

FAKE_CLAUDE = """#!/bin/sh
cat "$FAKE_AGENTS_FILE"
"""
FAKE_GH = """#!/bin/sh
cat "$FAKE_PR_STATE_FILE"
"""


@pytest.fixture
def fleet(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in (("claude", FAKE_CLAUDE), ("gh", FAKE_GH)):
        path = bin_dir / name
        path.write_text(body)
        path.chmod(0o755)
    agents_file = tmp_path / "agents.json"
    agents_file.write_text("[]")
    pr_file = tmp_path / "pr.json"
    pr_file.write_text('{"state": "OPEN"}')
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        **os.environ,
        "AGENTFLEET_HOME": str(tmp_path / "home"),
        "CLAUDE_CONFIG_DIR": str(tmp_path / "claude-config"),
        "CODEX_HOME": str(tmp_path / "codex"),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FAKE_AGENTS_FILE": str(agents_file),
        "FAKE_PR_STATE_FILE": str(pr_file),
        "AGENTFLEET_BRIDGE_PORT": str(port),
    }
    fleet = Fleet(env, agents_file, pr_file, bin_dir, tmp_path)
    yield fleet
    for process in fleet.answer_hooks:
        if process.poll() is None:
            process.kill()


class Fleet:
    def __init__(self, env, agents_file, pr_file, bin_dir, tmp_path):
        self.env, self.agents_file, self.pr_file = env, agents_file, pr_file
        self.bin_dir, self.tmp_path = bin_dir, tmp_path
        self.answer_hooks = []

    def set_running_sessions(self, *sessions):
        self.agents_file.write_text(json.dumps([
            {"sessionId": sid, "name": name, "cwd": cwd, "status": status, "kind": "interactive", "pid": 1, "startedAt": 0}
            for sid, name, cwd, status in sessions
        ]))

    def break_session_list(self):
        self.agents_file.write_text("not json")

    def send_hook(self, payload):
        result = subprocess.run(
            [sys.executable, str(HOOK)], input=json.dumps(payload) if isinstance(payload, dict) else payload,
            capture_output=True, text=True, env=self.env, timeout=10,
        )
        assert result.returncode == 0, result.stderr
        assert result.stdout == "", "the hook must print nothing: stdout becomes session context"
        return result

    def start_answer_hook(self, event):
        process = subprocess.Popen(
            [sys.executable, str(ANSWER_HOOK)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, env=self.env,
        )
        process.stdin.write(json.dumps(event))
        process.stdin.close()
        self.answer_hooks.append(process)
        return process

    def read_decision(self, process):
        process.wait(timeout=10)
        output, errors = process.stdout.read(), process.stderr.read()
        assert process.returncode == 0, errors
        if not output:
            return None
        decision = json.loads(output)["hookSpecificOutput"]
        assert decision["hookEventName"] == "PermissionRequest"
        return decision["decision"]

    @contextmanager
    def start_bridge(self, paired=True, local_map=False):
        port = self.env["AGENTFLEET_BRIDGE_PORT"]
        process = subprocess.Popen(
            [sys.executable, str(SERVER), "--port", port, *(["--local-map"] if local_map else [])], env=self.env,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        try:
            lines = queue.Queue()
            threading.Thread(target=lambda: [lines.put(line) for line in process.stdout], daemon=True).start()
            printed = ""
            while "#pair=" not in printed:
                printed += lines.get(timeout=10)
            bridge = Bridge(f"http://127.0.0.1:{port}", printed.split("#pair=")[1].split()[0])
            if paired:
                assert bridge.pair(bridge.pairing_code) == 200
            yield bridge
        finally:
            process.terminate()
            process.wait(timeout=5)


class Bridge:
    def __init__(self, base, pairing_code):
        self.base, self.pairing_code, self.key = base, pairing_code, None

    def send_request(self, path, method="GET", headers=None, body=None):
        headers = {**({"X-Bridge-Key": self.key} if self.key else {}), **(headers or {})}
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                self.last_body = response.read()
                return response.status
        except urllib.error.HTTPError as error:
            return error.code

    def read_fleet(self):
        assert self.send_request("/api/fleet") == 200
        return json.loads(self.last_body)

    def pair(self, code):
        status = self.send_request("/api/pair", "POST", body={"code": code})
        if status == 200:
            self.key = json.loads(self.last_body)["key"]
        return status

    def mark_read(self, entry_id):
        return self.send_request(f"/api/entries/{entry_id}/resolve", "POST")

    def mark_all_read(self, through_id):
        return self.send_request(f"/api/reports/resolve?through={through_id}", "POST", {"Origin": self.base})

    def answer(self, request_key, answer):
        return self.send_request(f"/api/answers/{request_key}", "POST", body=answer)

    def wait_for_answerable_hail(self):
        for _ in range(50):
            hail = next((hail for hail in self.read_fleet()["hails"] if hail.get("request")), None)
            if hail:
                return hail
            time.sleep(0.1)
        raise AssertionError("no hook waits on any hail")

    def read_page(self):
        with urllib.request.urlopen(self.base + "/", timeout=5) as response:
            return response.read().decode()


def find_ship(fleet_state, name):
    return next(ship for ship in fleet_state["ships"] if ship["name"] == name)


def build_event(event, session="s1", cwd="/work/projects/api", **fields):
    return {"hook_event_name": event, "session_id": session, "cwd": cwd, "transcript_path": "/dev/null", **fields}


def test_running_sessions_appear_as_ships_around_their_repo(fleet):
    fleet.set_running_sessions(
        ("s1", "checkout", "/work/projects/api/.claude/worktrees/feat-checkout", "busy"),
        ("s2", "search", "/work/projects/web/main", "idle"),
    )
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
        assert "agentfleet" in bridge.read_page()
    assert {planet["repo"] for planet in state["planets"]} == {"api", "web"}
    assert find_ship(state, "checkout")["state"] == "working"
    assert find_ship(state, "search")["state"] == "idle"
    assert state["counts"]["idle"] == 1


def test_prompt_sets_the_mission_and_a_final_answer_waits_as_a_report(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    fleet.send_hook(build_event("SessionStart", source="startup"))
    fleet.send_hook(build_event("UserPromptSubmit", prompt="Add refunds to checkout\nwith partial amounts"))
    fleet.send_hook(build_event("Stop", last_assistant_message="Refunds are in, and the tests pass.", stop_hook_active=False))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
        ship = find_ship(state, "checkout")
        assert ship["mission"] == "Add refunds to checkout"
        assert ship["state"] == "report"
        [report] = state["reports"]
        assert report["text"] == "Refunds are in, and the tests pass."
        assert bridge.mark_read(report["id"]) == 200
        state = bridge.read_fleet()
    assert state["reports"] == []
    assert find_ship(state, "checkout")["state"] == "idle"


def test_a_turn_ending_in_a_question_is_a_hail_until_you_reply(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    fleet.send_hook(build_event("Stop", last_assistant_message="The migration is ready.\n\nShould I run it on staging now?"))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert find_ship(state, "checkout")["state"] == "asks"
    [hail] = state["hails"]
    assert hail["kind"] == "question"
    assert "Should I run it on staging now?" in hail["text"]

    fleet.send_hook(build_event("UserPromptSubmit", prompt="yes"))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert state["hails"] == []


def test_a_picker_question_is_a_hail_with_its_options_until_answered(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    questions = [{"question": "Which payment provider?", "header": "Provider", "multiSelect": False,
                  "options": [{"label": "Stripe", "description": "a"}, {"label": "Adyen", "description": "b"}]}]
    fleet.send_hook(build_event("PreToolUse", tool_name="AskUserQuestion", tool_input={"questions": questions}))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert find_ship(state, "checkout")["state"] == "asks"
    [hail] = state["hails"]
    assert hail["kind"] == "picker"
    assert hail["options"] == [{"question": "Which payment provider?", "options": ["Stripe", "Adyen"]}]

    fleet.send_hook(build_event("PostToolUse", tool_name="AskUserQuestion", tool_input={"questions": questions}, tool_response={}))
    with fleet.start_bridge() as bridge:
        assert bridge.read_fleet()["hails"] == []


def test_an_open_picker_is_one_hail_when_claude_code_also_asks_for_permission(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    questions = [{"question": "Which payment provider?", "header": "Provider", "multiSelect": False,
                  "options": [{"label": "Stripe", "description": "a"}, {"label": "Adyen", "description": "b"}]}]
    fleet.send_hook(build_event("PreToolUse", tool_name="AskUserQuestion", tool_input={"questions": questions}))
    fleet.send_hook(build_event("PermissionRequest", tool_name="AskUserQuestion", tool_input={"questions": questions}))
    fleet.send_hook(build_event("Notification", notification_type="permission_prompt", message="Claude needs your permission"))
    with fleet.start_bridge() as bridge:
        assert [hail["kind"] for hail in bridge.read_fleet()["hails"]] == ["picker"]


def test_a_permission_hail_names_the_command_until_it_runs_or_fails(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    fleet.send_hook(build_event("PermissionRequest", tool_name="Bash", tool_input={"command": "make deploy\n  --env staging", "description": "Deploy"}))
    fleet.send_hook(build_event("Notification", notification_type="permission_prompt", message="Claude needs your permission to use Bash"))
    with fleet.start_bridge() as bridge:
        assert [(hail["kind"], hail["text"]) for hail in bridge.read_fleet()["hails"]] == [("permission", "Bash: make deploy")]

    fleet.send_hook(build_event(
        "PostToolUseFailure", tool_name="Bash", tool_input={"command": "make deploy\n  --env staging", "description": "Deploy"},
        error="exit status 2",
    ))
    with fleet.start_bridge() as bridge:
        assert bridge.read_fleet()["hails"] == []


def test_a_permission_prompt_is_a_hail_until_the_next_tool_runs(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    fleet.send_hook(build_event("Notification", notification_type="permission_prompt", message="Claude needs your permission to use Bash"))
    with fleet.start_bridge() as bridge:
        [hail] = bridge.read_fleet()["hails"]
    assert hail["kind"] == "permission"

    fleet.send_hook(build_event("PostToolUse", tool_name="Bash", tool_input={"command": "ls"}, tool_response={"stdout": ""}))
    with fleet.start_bridge() as bridge:
        assert bridge.read_fleet()["hails"] == []


def test_a_pull_request_waits_on_you_until_github_says_merged(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    fleet.send_hook(build_event(
        "PostToolUse", tool_name="Bash",
        tool_input={"command": "cat > test_pr.py <<'EOF'\nrun('gh pr create --draft')\nEOF\npytest -q"},
        tool_response={"stdout": "E  assert 'https://github.com/acme/api/pull/7' == ''\n1 failed\n", "stderr": ""},
    ))
    fleet.send_hook(build_event(
        "PostToolUse", tool_name="Bash", tool_input={"command": 'grep -h "gh pr create" logs/*.jsonl | tail -1'},
        tool_response={"stdout": '{"command": "gh pr create", "url": "https://github.com/acme/api/pull/8"}\n', "stderr": ""},
    ))
    with fleet.start_bridge() as bridge:
        assert bridge.read_fleet()["hails"] == []
    fleet.send_hook(build_event(
        "PostToolUse", tool_name="Bash",
        tool_input={"command": "cat > body.md <<'EOF'\nRefunds.\nEOF\ngh pr create --draft --body-file body.md 2>&1 | tail -1"},
        tool_response={"stdout": "gh event listen --resource https://github.com/acme/api/pull/42 --event merged\n", "stderr": ""},
    ))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    [hail] = state["hails"]
    assert hail["kind"] == "pr"
    assert hail["url"] == "https://github.com/acme/api/pull/42"
    assert find_ship(state, "checkout")["state"] == "asks"

    fleet.pr_file.write_text('{"state": "MERGED"}')
    with fleet.start_bridge() as bridge:
        assert bridge.read_fleet()["hails"] == []


def test_the_message_naming_a_pull_request_goes_on_its_hail(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    for number in (4, 42):
        fleet.send_hook(build_event(
            "PostToolUse", tool_name="Bash",
            tool_input={"command": f"gh pr create --draft --title 'Change {number}'"},
            tool_response={"stdout": f"https://github.com/acme/api/pull/{number}\n", "stderr": ""},
        ))
    linked = "I've opened draft PR #42: https://github.com/acme/api/pull/42\n\nStill to do: the refund email."
    short = "I fixed the review findings on api#4. Still to do: one more test."
    fleet.send_hook(build_event("Stop", last_assistant_message=linked))
    fleet.send_hook(build_event("Stop", last_assistant_message=short))
    fleet.send_hook(build_event("Stop", last_assistant_message="#42 is live on staging."))
    fleet.send_hook(build_event("Stop", last_assistant_message="The search fix in web#42 is unrelated."))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert [(hail["url"][-2:], hail["text"]) for hail in state["hails"]] == [("/4", short), ("42", "#42 is live on staging.")]
    assert [report["text"] for report in state["reports"]] == ["The search fix in web#42 is unrelated."]


def test_a_session_that_exits_leaves_orbit_with_its_report(fleet):
    fleet.break_session_list()
    fleet.send_hook(build_event("SessionStart", source="startup"))
    fleet.send_hook(build_event("Stop", last_assistant_message="Refunds are in."))
    fleet.send_hook(build_event("SessionEnd", reason="prompt_input_exit"))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert state["ships"] == []
    assert state["reports"] == []


def test_a_session_that_dies_without_ending_leaves_only_its_pull_request(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    fleet.send_hook(build_event(
        "PostToolUse", tool_name="Bash", tool_input={"command": "gh pr create --draft"},
        tool_response={"stdout": "https://github.com/acme/api/pull/42\n"},
    ))
    fleet.send_hook(build_event("Stop", last_assistant_message="Should I run it on staging now?"))
    fleet.set_running_sessions()
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert state["ships"] == []
    assert [hail["kind"] for hail in state["hails"]] == ["pr"]


def test_a_permission_prompt_clears_when_the_turn_ends(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    fleet.send_hook(build_event("Notification", notification_type="permission_prompt", message="Claude needs your permission to use Bash"))
    fleet.send_hook(build_event("Stop", last_assistant_message="The deploy failed, so I left staging as it was."))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert state["hails"] == []
    assert [report["text"] for report in state["reports"]] == ["The deploy failed, so I left staging as it was."]


def test_a_numbered_question_with_options_is_a_hail(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"), ("s2", "search", "/work/projects/web", "idle"))
    fleet.send_hook(build_event("Stop", last_assistant_message=(
        "The release notes are updated.\n\nNothing else waits on me until the release is out.\n\n"
        "1. **Should I remove the leftover search worktree?** Its pull request has merged.\n"
        "   - **A (my pick):** leave it for that session to clean up.\n   - **B:** remove it now."
    )))
    fleet.send_hook(build_event("Stop", session="s2", cwd="/work/projects/web", last_assistant_message=(
        "**Does the order of the two deploys matter?** No. Nothing in the client sends the new header yet."
    )))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    [hail] = state["hails"]
    assert hail["ship"] == "checkout"
    assert hail["text"].startswith("1. **Should I remove the leftover search worktree?**")
    assert hail["text"].endswith("remove it now.")
    assert [report["ship"] for report in state["reports"]] == ["search"]


def test_questions_under_a_heading_are_one_hail(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"), ("s2", "search", "/work/projects/web", "idle"))
    fleet.send_hook(build_event("Stop", last_assistant_message=(
        "The index is built.\n\n## Questions\n\n1. Run it on staging?\n\n2. Pick the window: tonight or Saturday."
        "\n\n## Decided\n\nKeep the old index until Monday."
    )))
    fleet.send_hook(build_event("Stop", session="s2", cwd="/work/projects/web", last_assistant_message=(
        "## Question 1: why was search slow?\n\nThe index was missing.\n\n## Question 2: is it fixed?\n\nYes, queries take 40 ms now."
    )))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    [hail] = state["hails"]
    assert hail["ship"] == "checkout"
    assert "Pick the window" in hail["text"]
    assert "Keep the old index" not in hail["text"]
    assert [report["ship"] for report in state["reports"]] == ["search"]


def test_each_report_stays_until_you_mark_it_read(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"), ("s2", "search", "/work/projects/web", "idle"))
    fleet.send_hook(build_event("Stop", last_assistant_message="First pass done."))
    fleet.send_hook(build_event("UserPromptSubmit", prompt="Now the docs"))
    fleet.send_hook(build_event("Stop", last_assistant_message="Docs done too."))
    fleet.send_hook(build_event("Stop", session="s2", cwd="/work/projects/web", last_assistant_message="Search is fixed."))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
        assert [report["text"] for report in state["reports"]] == ["Search is fixed.", "Docs done too.", "First pass done."]
        assert find_ship(state, "checkout")["state"] == "report"
        fleet.send_hook(build_event("Stop", last_assistant_message="Arrived after you looked."))
        assert bridge.mark_all_read(state["reports"][0]["id"]) == 200
        state = bridge.read_fleet()
    assert [report["text"] for report in state["reports"]] == ["Arrived after you looked."]
    assert find_ship(state, "search")["state"] == "idle"


def test_a_session_can_report_while_the_bridge_waits_on_github(fleet):
    stop = fleet.tmp_path / "stop.json"
    stop.write_text(json.dumps(build_event("Stop", session="s2", cwd="/work/projects/web", last_assistant_message="Search is fixed.")))
    (fleet.bin_dir / "gh").write_text(f'#!/bin/sh\n"{sys.executable}" "{HOOK}" < "{stop}"\ncat "$FAKE_PR_STATE_FILE"\n')
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"), ("s2", "search", "/work/projects/web", "busy"))
    fleet.send_hook(build_event(
        "PostToolUse", tool_name="Bash", tool_input={"command": "gh pr create --draft"},
        tool_response={"stdout": "https://github.com/acme/api/pull/42\n"},
    ))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
    assert [report["text"] for report in state["reports"]] == ["Search is fixed."]


def test_another_site_cannot_read_or_clear_the_bridge(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"), ("s2", "deploy", "/work/projects/infra", "idle"))
    fleet.send_hook(build_event("Stop", last_assistant_message="Refunds are in."))
    fleet.send_hook(build_event("Stop", session="s2", cwd="/work/projects/infra", last_assistant_message="Should I promote it to production?"))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
        [report] = state["reports"]
        assert bridge.send_request("/api/fleet", headers={"Host": "attacker.example:1701"}) == 403
        resolve_report = f"/api/entries/{report['id']}/resolve"
        assert bridge.send_request(resolve_report, "POST", {"Origin": "https://attacker.example"}) == 403
        assert bridge.send_request(resolve_report, "POST", {"Origin": bridge.base}) == 200
        state = bridge.read_fleet()
    assert state["reports"] == []
    assert [hail["kind"] for hail in state["hails"]] == ["question"]


def test_the_fleet_log_is_private(fleet):
    fleet.send_hook(build_event("SessionStart", source="startup"))
    assert Path(fleet.env["AGENTFLEET_HOME"]).stat().st_mode & 0o077 == 0


def test_setup_registers_the_fleet_log_once_and_no_hook_can_block_a_session(fleet):
    claude_home = fleet.tmp_path / "claude"
    claude_home.mkdir()
    old_command = f"python3 {claude_home / 'hooks' / 'list-merged-worktrees.py'}"
    (claude_home / "settings.json").write_text(json.dumps(
        {"hooks": {"UserPromptSubmit": [{"hooks": [{"type": "command", "command": old_command, "timeout": 30}]}]}}
    ))
    env = {**fleet.env, "HOME": str(fleet.tmp_path), "CLAUDE_HOME": str(claude_home)}
    for _ in range(2):
        subprocess.run([str(REPO / "setup"), "--host", "claude"], env=env, check=True, capture_output=True, text=True, timeout=60)

    hooks = json.loads((claude_home / "settings.json").read_text())["hooks"]
    registered = {
        event: [(group.get("matcher"), hook["command"]) for group in groups for hook in group["hooks"]]
        for event, groups in hooks.items()
    }
    fleet_log_matchers = {
        event: [matcher for matcher, command in pairs if "fleet-log.py" in command] for event, pairs in registered.items()
    }
    assert {event: matchers for event, matchers in fleet_log_matchers.items() if matchers} == {
        "SessionStart": [None], "UserPromptSubmit": [None], "PreToolUse": ["AskUserQuestion"], "PermissionRequest": [None],
        "PostToolUse": [None], "PostToolUseFailure": [None], "Notification": [None], "Stop": [None], "SessionEnd": [None],
    }
    [answer_hook] = [
        hook for event, groups in hooks.items() for group in groups for hook in group["hooks"]
        if "wait-for-bridge-answer.py" in hook["command"]
    ]
    assert answer_hook["command"].endswith(" || true")
    assert answer_hook["timeout"] >= 24 * 3600
    assert "wait-for-bridge-answer.py" in str(hooks["PermissionRequest"])
    assert [command for _, command in registered["UserPromptSubmit"] if "list-merged-worktrees" in command] == [
        f"{old_command} || true"
    ]

    [stop_command] = [command for _, command in registered["Stop"] if "fleet-log.py" in command]
    stop = json.dumps(build_event("Stop", last_assistant_message="Refunds are in."))
    subprocess.run(["sh", "-c", stop_command], input=stop, env=env, check=True, capture_output=True, text=True)
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    with fleet.start_bridge() as bridge:
        assert [report["text"] for report in bridge.read_fleet()["reports"]] == ["Refunds are in."]

    (claude_home / "hooks" / "fleet-log.py").unlink()
    after_undo = subprocess.run(["sh", "-c", stop_command], input=stop, env=env, capture_output=True, text=True)
    assert after_undo.returncode == 0


def test_the_hook_never_fails_a_session(fleet):
    fleet.send_hook("not json")
    fleet.send_hook({"hook_event_name": "Stop"})
    assert fleet.read_decision(fleet.start_answer_hook("not json")) is None
    assert fleet.read_decision(fleet.start_answer_hook({"hook_event_name": "PermissionRequest"})) is None
    (Path(fleet.env["AGENTFLEET_HOME"]) / "fleet.db").mkdir(parents=True)
    assert fleet.send_hook(build_event("Stop", last_assistant_message="Done.")).stderr == ""


PICKER = {"questions": [
    {"question": "Which files should I create?", "header": "Files", "multiSelect": True, "options": [
        {"label": "a.txt", "description": "Create a.txt"}, {"label": "b.txt", "description": "Create b.txt"},
        {"label": "c.txt", "description": "Create c.txt"},
    ]},
    {"question": "What should the extra file be called?", "header": "Name", "multiSelect": False, "options": [
        {"label": "one.txt", "description": "A short name"}, {"label": "two.txt", "description": "Another"},
    ]},
]}
DEPLOY = {"command": "make deploy \\\n  --env production", "description": "Deploy to production"}


def test_you_answer_a_picker_from_the_bridge(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    fleet.send_hook(build_event("PreToolUse", tool_name="AskUserQuestion", tool_input=PICKER))
    with fleet.start_bridge() as bridge:
        waiting = fleet.start_answer_hook(build_event("PermissionRequest", tool_name="AskUserQuestion", tool_input=PICKER))
        hail = bridge.wait_for_answerable_hail()
        assert hail["request"]["tool_input"] == PICKER
        answers = {"Which files should I create?": "a.txt, c.txt", "What should the extra file be called?": "zed.txt"}
        assert bridge.answer(hail["request"]["key"], {"answers": {"Which files should I create?": "a.txt"}}) == 400
        assert bridge.answer(hail["request"]["key"], {"answers": answers}) == 200
        assert fleet.read_decision(waiting) == {"behavior": "allow", "updatedInput": {**PICKER, "answers": answers}}
        assert bridge.read_fleet()["hails"] == []


def test_you_allow_or_deny_a_command_from_the_bridge(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    with fleet.start_bridge() as bridge:
        fleet.send_hook(request)
        waiting = fleet.start_answer_hook(request)
        hail = bridge.wait_for_answerable_hail()
        assert hail["request"]["tool_input"]["command"] == DEPLOY["command"]
        assert bridge.answer(hail["request"]["key"], {"behavior": "deny"}) == 200
        denied = fleet.read_decision(waiting)
        assert denied["behavior"] == "deny" and "bridge" in denied["message"]
        assert bridge.read_fleet()["hails"] == []

        fleet.send_hook(request)
        first = fleet.start_answer_hook(request)
        bridge.wait_for_answerable_hail()
        fleet.send_hook(request)
        again = fleet.start_answer_hook(request)
        assert fleet.read_decision(first) is None
        hail = bridge.wait_for_answerable_hail()
        assert len(bridge.read_fleet()["hails"]) == 1
        assert again.poll() is None
        assert bridge.answer(hail["request"]["key"], {"behavior": "allow"}) == 200
        assert fleet.read_decision(again) == {"behavior": "allow"}


def test_only_the_browser_you_paired_can_answer_or_dismiss(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"), ("s2", "search", "/work/projects/web", "idle"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    fleet.send_hook(request)
    fleet.send_hook(build_event("Stop", session="s2", cwd="/work/projects/web", last_assistant_message="Search is fixed."))
    with fleet.start_bridge(paired=False) as bridge:
        waiting = fleet.start_answer_hook(request)
        stranger = Bridge(bridge.base, None)
        assert stranger.read_fleet()["reports"] == []
        assert stranger.read_fleet()["paired"] is False
        assert stranger.pair("not-the-code") == 403

        assert bridge.pair(bridge.pairing_code) == 200
        assert bridge.read_fleet()["paired"] is True
        [report] = bridge.read_fleet()["reports"]
        assert stranger.pair(bridge.pairing_code) == 403
        hail = bridge.wait_for_answerable_hail()
        assert stranger.answer(hail["request"]["key"], {"behavior": "allow"}) == 403
        assert stranger.send_request(f"/api/entries/{hail['id']}/resolve", "POST") == 403
        assert stranger.mark_read(report["id"]) == 403
        assert waiting.poll() is None
        assert bridge.answer(hail["request"]["key"], {"behavior": "allow"}) == 200
        assert fleet.read_decision(waiting) == {"behavior": "allow"}
    with fleet.start_bridge(paired=False) as restarted:
        restarted.key = bridge.key
        assert restarted.read_fleet()["paired"] is False
        assert restarted.mark_read(report["id"]) == 403


def test_answering_in_the_terminal_stops_the_waiting_hook(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    fleet.send_hook(build_event("PreToolUse", tool_name="AskUserQuestion", tool_input=PICKER))
    with fleet.start_bridge() as bridge:
        waiting = fleet.start_answer_hook(build_event("PermissionRequest", tool_name="AskUserQuestion", tool_input=PICKER))
        hail = bridge.wait_for_answerable_hail()
        answered = {**PICKER, "answers": {"Which files should I create?": "b.txt", "What should the extra file be called?": "one.txt"}}
        fleet.send_hook(build_event("PostToolUse", tool_name="AskUserQuestion", tool_input=answered, tool_response=answered))
        late = {"Which files should I create?": "a.txt", "What should the extra file be called?": "two.txt"}
        assert bridge.answer(hail["request"]["key"], {"answers": late}) == 409
        assert fleet.read_decision(waiting) is None
        assert bridge.read_fleet()["hails"] == []


def test_dismissing_a_hail_leaves_it_to_the_terminal(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    fleet.send_hook(request)
    fleet.send_hook(build_event(
        "PostToolUse", session="s2", cwd="/work/projects/web", tool_name="Bash", tool_input={"command": "gh pr create --draft"},
        tool_response={"stdout": "https://github.com/acme/web/pull/42\n"},
    ))
    with fleet.start_bridge() as bridge:
        waiting = fleet.start_answer_hook(request)
        hail = bridge.wait_for_answerable_hail()
        [pull_request] = [hail for hail in bridge.read_fleet()["hails"] if hail["kind"] == "pr"]
        assert bridge.send_request(f"/api/entries/{hail['id']}/resolve", "POST") == 200
        assert fleet.read_decision(waiting) is None
        assert bridge.send_request(f"/api/entries/{pull_request['id']}/resolve", "POST") == 200
        assert bridge.read_fleet()["hails"] == []


def test_a_hail_no_hook_waits_on_is_answered_in_the_terminal(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    fleet.send_hook(build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY))
    with fleet.start_bridge() as bridge:
        [hail] = bridge.read_fleet()["hails"]
        assert hail.get("request") is None
        assert bridge.answer(hail["request_key"], {"behavior": "allow"}) == 409


def test_the_waiting_hook_ends_with_its_session(fleet):
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    fleet.send_hook(request)
    event_file = fleet.tmp_path / "request.json"
    event_file.write_text(json.dumps(request))
    runs_hook = (
        "import subprocess, sys\n"
        f"shell = subprocess.Popen(['sh', '-c', '{sys.executable} {ANSWER_HOOK} < {event_file} || true'])\n"
        "print(shell.pid, flush=True)\nshell.wait()\n"
    )
    session = subprocess.Popen([sys.executable, "-c", runs_hook], stdout=subprocess.PIPE, text=True, env=fleet.env, start_new_session=True)
    shell_pid = int(session.stdout.readline())
    try:
        time.sleep(1)
        session.kill()
        session.wait()
        for _ in range(50):
            try:
                os.kill(shell_pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        raise AssertionError("the hook kept waiting after its session ended")
    finally:
        with suppress(ProcessLookupError):
            os.killpg(session.pid, signal.SIGKILL)


def test_an_answer_its_hook_never_collected_is_not_given_to_a_later_ask(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    with fleet.start_bridge() as bridge:
        fleet.send_hook(request)
        first = fleet.start_answer_hook(request)
        hail = bridge.wait_for_answerable_hail()
        first.kill()
        first.wait()
        assert bridge.answer(hail["request"]["key"], {"behavior": "allow"}) == 200

        fleet.send_hook(request)
        again = fleet.start_answer_hook(request)
        bridge.wait_for_answerable_hail()
        time.sleep(1)
        assert again.poll() is None


def test_another_tool_finishing_leaves_the_prompt_answerable(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    with fleet.start_bridge() as bridge:
        fleet.send_hook(request)
        waiting = fleet.start_answer_hook(request)
        bridge.wait_for_answerable_hail()
        fleet.send_hook(build_event("PostToolUse", tool_name="Read", tool_input={"file_path": "/work/projects/api/README.md"}, tool_response={}))
        time.sleep(1)
        assert waiting.poll() is None
        hail = bridge.wait_for_answerable_hail()
        assert bridge.answer(hail["request"]["key"], {"behavior": "allow"}) == 200
        assert fleet.read_decision(waiting) == {"behavior": "allow"}


def test_with_no_bridge_running_the_prompt_stays_in_the_terminal(fleet):
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    fleet.send_hook(request)
    assert fleet.read_decision(fleet.start_answer_hook(request)) is None


def test_an_unpaired_page_sees_no_command_in_full(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    fleet.send_hook(request)
    with fleet.start_bridge(paired=False) as bridge:
        fleet.start_answer_hook(request)
        time.sleep(1.5)
        state = bridge.read_fleet()
        assert state["counts"]["hails"] == 1 and state["hails"] == []
        assert "make deploy" not in str(state)



def test_a_second_process_asking_for_the_same_hail_leaves_it_to_the_terminal(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    request = build_event("PermissionRequest", tool_name="Bash", tool_input=DEPLOY)
    with fleet.start_bridge() as bridge:
        fleet.send_hook(request)
        waiting = fleet.start_answer_hook(request)
        hail = bridge.wait_for_answerable_hail()
        copy = {"session_id": "s1", "tool_name": "Bash", "tool_input": DEPLOY, "entry_id": hail["id"], "nonce": "copied"}
        assert bridge.send_request("/api/waits", "POST", body=copy) == 200
        [shown] = bridge.read_fleet()["hails"]
        assert shown.get("request") is None
        assert bridge.answer(hail["request"]["key"], {"behavior": "allow"}) == 409
        time.sleep(1)
        assert waiting.poll() is None


@pytest.mark.parametrize("length", ["\u00b2", "9" * 5000, "-1"])
def test_a_malformed_body_length_is_refused(fleet, length):
    with fleet.start_bridge() as bridge:
        connection = http.client.HTTPConnection(bridge.base.removeprefix("http://"), timeout=5)
        connection.putrequest("POST", "/api/waits")
        connection.putheader("Content-Length", length)
        connection.endheaders()
        assert connection.getresponse().status == 400


def test_arcade_map_reads_current_and_legacy_sessions(fleet):
    fleet.agents_file.write_text(json.dumps([
        dict(sessionId="s1", name="checkout", state="blocked", cwd="/work/projects/api"),
        dict(sessionId="s2", name="search", state="running", cwd="/work/projects/api"),
        dict(sessionId="s3", name="cache", status="busy", cwd="/work/projects/web"),
        dict(sessionId="s4", name="other", state="unrecognized", cwd="/work/projects/web"),
    ]))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
        assert state["sync"]["ok"]
        assert [s["state"] for s in state["ships"]] == ["blocked", "working", "working", "unknown"]
        assert state["counts"]["idle"] == 0
        assert state["counts"]["blocked"] == 1
        assert state["hails"] == []
        for asset in ["/arcade.js", "/bridge.css", "/pixel.woff2"]:
            assert bridge.send_request(asset) == 200
            assert len(bridge.last_body) > 500
        fleet.send_hook(build_event("Stop", last_assistant_message="Which project?"))
        assert find_ship(bridge.read_fleet(), "checkout")["state"] == "asks"


def test_failed_poll_keeps_last_map_until_claude_recovers(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "busy"))
    with fleet.start_bridge() as bridge:
        checked = bridge.read_fleet()["sync"]["checked_at"]
        fleet.break_session_list()
        for _ in range(80):
            snapshot = bridge.read_fleet()
            if not snapshot["sync"]["ok"]:
                break
            time.sleep(0.1)
        assert snapshot["sync"] == {"ok": False, "checked_at": checked}
        assert find_ship(snapshot, "checkout")["state"] == "working"
        fleet.set_running_sessions()
        for _ in range(80):
            snapshot = bridge.read_fleet()
            if snapshot["sync"]["ok"]:
                break
            time.sleep(0.1)
        assert snapshot["sync"]["ok"] and snapshot["sync"]["checked_at"] > checked
        assert snapshot["ships"] == []


def test_view_only_map_keeps_task_text_private(fleet):
    fleet.set_running_sessions(("s1", "checkout", "/work/projects/api", "idle"))
    fleet.send_hook(build_event("UserPromptSubmit", prompt="Private task"))
    fleet.send_hook(build_event("Stop", last_assistant_message="Private report"))
    with fleet.start_bridge(paired=False) as bridge:
        state = bridge.read_fleet()
        assert state["ships"][0]["name"] == "checkout"
        assert state["counts"]["reports"] == 1 and state["reports"] == []
        assert "Private" not in str(state) and "/work/projects" not in str(state)
        assert bridge.pair(bridge.pairing_code) == 200
        state = bridge.read_fleet()
        assert state["ships"][0]["mission"] == "Private task"
        assert state["reports"][0]["text"] == "Private report"


def test_interactive_sessions_merge_with_the_cli_and_old_jobs_leave_the_map(fleet):
    config = Path(fleet.env["CLAUDE_CONFIG_DIR"])
    records = config / "sessions"
    records.mkdir(parents=True)
    for pid, state in [(321, "busy"), (322, "idle"), (323, "shell"), (324, "busy")]:
        (records / f"{pid}.json").write_text(json.dumps(dict(
            sessionId=f"s{pid}", pid=pid, version="2.1.0", cwd="/test/editor",
            name=f"Terminal {pid}", kind="interactive", status=state,
        )))
    (records / "431.json").write_text("partial")
    lsof = fleet.bin_dir / "lsof"
    lsof.write_text("#!/bin/sh\n" + "".join(
        f"echo p{pid}\necho n/bin/claude/versions/2.1.0\n" for pid in (321, 322, 323)
    ) + "echo p324\necho n/bin/other\n")
    lsof.chmod(0o755)
    job = config / "jobs/abcdef01/state.json"
    job.parent.mkdir(parents=True)
    job.write_text("{}")
    os.utime(job, (1, 1))
    fleet.agents_file.write_text(json.dumps([
        dict(sessionId="s321", cwd="/test/editor", kind="interactive", name="Terminal 321", status="busy"),
        dict(sessionId="old", name="Dormant", cwd="/test/editor", kind="background", state="blocked", id="abcdef01"),
    ]))
    with fleet.start_bridge() as bridge:
        state = bridge.read_fleet()
        assert {s["session_id"]:s["state"] for s in state["ships"]} == {
            "s321":"working", "s322":"idle", "s323":"shell",
        }
        assert state["sources"]["claude"]["older"] == 1
        assert state["sources"]["codex"]["status"] == "unavailable"
        assert state["sources"]["dot"]["status"] == "unavailable"
        assert state["counts"]["working"] == 1
        assert state["counts"]["blocked"] == 0
        (records / "322.json").unlink()
        for _ in range(80):
            if bridge.read_fleet()["counts"]["ships"] == 2:
                break
            time.sleep(0.1)
        assert {s["session_id"] for s in bridge.read_fleet()["ships"]} == {"s321", "s323"}


def test_loaded_codex_threads_and_local_dot_task_have_separate_states(fleet):
    control = Path(fleet.env["CODEX_HOME"]) / "app-server-control/app-server-control.sock"
    control.parent.mkdir(parents=True)
    control.touch()
    proxy = fleet.bin_dir / "codex"
    proxy.write_text("""#!/usr/bin/env python3
import json,sys
assert sys.argv[1:] == ["app-server","proxy"]
for line in sys.stdin:
    r = json.loads(line)
    if "id" not in r: continue
    if r["method"] == "initialize": result = {}
    elif r["method"] == "thread/loaded/list": result = {"data":["parent","child","gone"]}
    else:
        assert r["method"] == "thread/read" and r["params"]["includeTurns"] is False
        key = r["params"]["threadId"]
        status = {"type":"active","activeFlags":["waitingOnApproval"] if key=="child" else []}
        if key=="gone": status = {"type":"notLoaded"}
        result = {"thread":{"id":key,"status":status,"cwd":"/test/editor","name":key,"preview":"Private",
                            "parentThreadId":"parent" if key=="child" else None}}
    print(json.dumps({"id":r["id"],"result":result}),flush=True)
""")
    proxy.chmod(0o755)
    with subprocess.Popen([sys.executable, str(REPO / "bridge/track.py"), "dot", "Local task", "--",
                           sys.executable, "-c", "import time; time.sleep(4)"], env=fleet.env) as task:
        time.sleep(0.3)
        with fleet.start_bridge(paired=False) as bridge:
            state = bridge.read_fleet()
            assert {s["name"]:s["state"] for s in state["ships"]} == {
                "parent":"working", "child":"blocked", "Local task":"working",
            }
            assert find_ship(state,"child")["parent_id"] == find_ship(state,"parent")["session_id"]
            assert "Private" not in str(state) and "/test/editor" not in str(state)
            assert state["sources"]["codex"]["status"] == "connected"
            assert state["sources"]["dot"]["status"] == "local"
            assert task.wait(timeout=6) == 0
            for _ in range(80):
                if bridge.read_fleet()["counts"]["ships"] == 2:
                    break
                time.sleep(0.1)
            assert {s["runtime"] for s in bridge.read_fleet()["ships"]} == {"codex"}


def desktop_files(fleet):
    home = Path(fleet.env["CODEX_HOME"])
    (home / "sqlite").mkdir(parents=True)
    fleet.env["AGENTFLEET_DESKTOP_LOGS"] = str(home / "logs")
    db = sqlite3.connect(home / "sqlite/codex.db")
    db.executescript("""
        CREATE TABLE local_thread_catalog (
           thread_id, host_id, source_kind, conversation_origin, project_id,
           display_title, source_updated_at, missing_candidate, chatgpt_async_status);
        CREATE TABLE active_chat_turns (thread_id, account_id, user_id, observed_at_ms);
    """)
    settings = sqlite3.connect(home / ".codex-global-state.sqlite")
    settings.execute("CREATE TABLE settings (scope, key, value)")
    project = dict(name="editor", rootPaths=["/private/editor"], chatGptBacking=dict(
        accountId="account", userId="user", projectId="project"))
    settings.execute("INSERT INTO settings VALUES ('global','local-projects',?)", (json.dumps({"p":project}),))
    settings.commit()
    return home, db, settings


def test_desktop_map_distinguishes_work_from_recent_chats(fleet):
    home, db, settings = desktop_files(fleet)
    now = time.time()
    for key, age in [("recent", 100), ("active", 3500), ("old", 1900), ("removed", 1), ("other", 1),
                     ("chat", 3), ("stale", 10), ("other-user", 1)]:
        db.execute("INSERT INTO local_thread_catalog VALUES (?,?,?,?,?,?,?,?,?)", (
            key, "chatgpt:account:alien" if key == "other-user" else "chatgpt:account:user", "chatgpt",
            None if key == "chat" else "tpp", "wrong" if key == "other" else "project", key,
            now - age, key == "removed", None))
    for key, who, age in [("active","user",2), ("stale","user",200), ("recent","alien",0)]:
        db.execute("INSERT INTO active_chat_turns VALUES (?,?,?,?)", (key, "account", who, (now-age)*1000))
    db.commit()
    with fleet.start_bridge(paired=False,local_map=True) as bridge:
        data = bridge.read_fleet()
        assert {s["name"]:s["state"] for s in data["ships"]} == {
            "recent":"recent", "stale":"recent", "active":"working"}
        assert data["counts"]["working"] == 1
        assert data["sources"]["chatgpt"]["status"] == "partial"
        assert all(s["repo"]=="editor" and s["runtime"]=="chatgpt" for s in data["ships"])
        assert "/private/" not in str(data) and "chatgpt:account" not in str(data)
        db.execute("DELETE FROM active_chat_turns")
        db.commit()
        for _ in range(80):
            if bridge.read_fleet()["counts"]["working"] == 0:
                break
            time.sleep(0.1)
        assert {s["name"] for s in bridge.read_fleet()["ships"]} == {"stale","recent"}
    with fleet.start_bridge(paired=False) as bridge:
        assert bridge.read_fleet()["ships"] == []
    settings.close()
    db.close()


def test_desktop_map_uses_only_fresh_turn_events_and_matching_dot_status(fleet):
    import datetime
    home, db, settings = desktop_files(fleet)
    now = time.time()
    date = datetime.datetime.fromtimestamp(now, datetime.timezone.utc)
    folder = home / "logs" / date.strftime("%Y/%m/%d")
    folder.mkdir(parents=True)
    events = []
    for sid, age, status in [("a",1,"active-tpp-turn"), ("b",200,"active-tpp-turn"),
                             ("c",2,"active-tpp-turn"), ("c",1,"idle")]:
        when = datetime.datetime.fromtimestamp(now-age, datetime.timezone.utc).isoformat().replace("+00:00","Z")
        events.append(f"{when} info [electron-message-handler] chatgpt_conversation_refetch_completed "
                      f"asyncStatus=null conversationId={sid} statusAfter={status} statusBefore=idle\n")
    for sid in "abc":
        db.execute("INSERT INTO local_thread_catalog VALUES (?, 'chatgpt:account:user','chatgpt','tpp',"
                   "'project',?,?,0,NULL)", (sid,sid,now-300))
    db.commit()
    (folder / "codex-desktop-sample.log").write_text("unrelated Private message\n"+"".join(events))
    dots = dict(accountId="account",userId="user",refreshStartedAtMs=now*1000,
                profilesByThreadId={k:dict(aeon_kind="orbit",status="active") for k in ["root","child","gone"]},
                threads=[dict(id="root",name="Root",status=dict(type="active"),preview="Private message"),
                         dict(id="child",name="Child",parentThreadId="root",status=dict(
                             type="active",activeFlags=["waitingOnApproval"])),
                         dict(id="gone",name="Gone",status=dict(type="notLoaded"))])
    settings.execute("INSERT INTO settings VALUES ('test','cloud-aeon-sidebar-cache-v1',?)",(json.dumps(dots),))
    settings.commit()
    with fleet.start_bridge(paired=False,local_map=True) as bridge:
        data = bridge.read_fleet()
        assert {s["name"]:s["state"] for s in data["ships"]} == {
            "a":"working","b":"recent","c":"recent","Root":"working","Child":"blocked"}
        assert find_ship(data,"Child")["parent_id"] == find_ship(data,"Root")["session_id"]
        assert data["counts"]["working"] == 2 and "Private" not in str(data)
        assert data["sources"]["dot"]["status"] == "partial"
    dots["refreshStartedAtMs"] = (now-300)*1000
    settings.execute("UPDATE settings SET value=? WHERE key='cloud-aeon-sidebar-cache-v1'",(json.dumps(dots),))
    settings.commit()
    with fleet.start_bridge(paired=False,local_map=True) as bridge:
        data = bridge.read_fleet()
        assert data["sources"]["dot"]["status"] == "unavailable"
        assert not any(s["runtime"]=="dot" for s in data["ships"])
    settings.close()
    db.close()


def test_desktop_map_bad_store_does_not_break_other_sources(fleet):
    home, db, settings = desktop_files(fleet)
    db.execute("DROP TABLE local_thread_catalog")
    db.commit()
    settings.execute("INSERT INTO settings VALUES ('test','cloud-aeon-sidebar-cache-v1','invalid')")
    settings.commit()
    fleet.set_running_sessions(("c","Check","/work/api","busy"))
    with fleet.start_bridge(paired=False,local_map=True) as bridge:
        data = bridge.read_fleet()
        assert data["sync"]["ok"] and data["counts"]["working"]==1
        assert data["sources"]["chatgpt"]["status"]=="unavailable"
    settings.close()
    db.close()


def test_chatgpt_command_merges_with_recent_chat_then_expires(fleet):
    home, db, settings = desktop_files(fleet)
    db.execute("INSERT INTO local_thread_catalog VALUES ('session','chatgpt:account:user','chatgpt','tpp',"
               "'project','Editor',?,0,NULL)", (time.time(),))
    db.commit()
    with subprocess.Popen([sys.executable,str(REPO / "bridge/track.py"),"--session","session","chatgpt",
                           "Build","--",sys.executable,"-c","import time; time.sleep(3)"],env=fleet.env) as task:
        time.sleep(.3)
        with fleet.start_bridge(paired=False,local_map=True) as bridge:
            state = bridge.read_fleet()
            assert len(state["ships"]) == 1
            assert find_ship(state,"Editor")["state"]=="working"
            assert task.wait(timeout=5)==0
            for _ in range(80):
                if bridge.read_fleet()["counts"]["working"] == 0:
                    break
                time.sleep(.1)
            assert find_ship(bridge.read_fleet(),"Editor")["state"] == "recent"
    settings.close()
    db.close()
