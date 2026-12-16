"""Run the real bridge UI with local sample data. This server has no agent access.

Check these failures in the browser:
- Apps and projects mix sessions or lose the selected ship when the user switches.
- A missing app gets a planet. An app with a long list hides its total or its alerts.
- A planet opens the wrong filter. The back action clears the other filter.
- Ships or names overlap, leave the frame or cover controls on small screens.
- Trails leave their ships. Paused or hidden maps keep moving.
- A change to the working count moves ships. The map forgets its mode on reload.
- Many projects repeat planets or cause a long scroll. One project hides most ships.
- A search misses ships on later pages. A filter leaves a hidden selection.
- A session update moves the selection, restarts all orbits or clears a draft.
- Message lists and ship counts grow without a limit in the page.
- Long names hide controls on narrow screens. A search with no results has no exit.
- A parent link opens the wrong ship. The same name can occur on many ships.
"""

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APPS = ("claude", "chatgpt", "codex", "dot")
STARTED_AT = int(time.time())
BRIDGE = Path(__file__).resolve().parents[1] / "bridge"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"), "/bridge.css": ("bridge.css", "text/css"),
          "/arcade.js": ("arcade.js", "text/javascript"), "/pixel.woff2": ("pixel.woff2", "font/woff2")}


def sample(size, projects, live):
    now = int(time.time())
    ships, hails, reports, groups = [], [], [], {}
    for i in range(size):
        number = 0 if i < size // 2 else (i - size // 2) % projects
        repo = "atlas" if not number else f"project-{number:02d}"
        name = ["Index files", "Check imports", "Review output", "Review output"][i % 4]
        if i == size - 1:
            name = "Lighthouse " + ("long-name-" * 9) + "end"
        runtime = APPS[i % len(APPS)]
        state = ("working", "working", "working", "working", "shell", "recent", "idle")[i % 7]
        for interval, special in [(47, "error"), (23, "blocked"), (29, "asks"), (31, "report")]:
            if (i + 1) % interval == 0:
                state = special
        if i == 0 or i == size - 1:
            state = "asks"
        elif live and i == 2:
            state = "working" if now // 6 % 2 == 0 else "idle"
        sid = f"demo-{i + 1:05d}"
        ship = dict(session_id=sid, name=name, state=state, repo=repo, runtime=runtime)
        if i % len(APPS) == 1 and i > len(APPS):
            ship["parent_id"] = f"demo-{i + 1 - len(APPS):05d}"
        ships.append(ship)
        groups.setdefault(repo, []).append(sid)
        if state in ("report", "asks"):
            entry = dict(id=i + 1, ship=name, repo=repo, session_id=sid, created_at=STARTED_AT - size + i,
                         text=f"Sample {i + 1}", kind="report" if state == "report" else "question")
            if i == 0:
                entry.update(kind="picker", request=dict(key="test", tool_input=dict(questions=[
                    dict(question="Which set?", options=[dict(label="Small"), dict(label="Large")])])))
            (reports if state == "report" else hails).append(entry)
    counts = {s: sum(ship["state"] == s for ship in ships) for s in ["working", "blocked", "idle"]}
    counts.update(ships=len(ships), hails=len(hails), reports=len(reports))
    return dict(ships=ships, planets=[dict(repo=k, ships=v) for k, v in groups.items()],
                hails=hails, reports=reports, counts=counts, paired=True,
                sources={k: dict(status="connected" if k != "dot" else "local") for k in APPS},
                sync=dict(ok=True, checked_at=now))


class Preview(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/fleet":
            fleet = sample(args.ships, args.projects, args.live)
            if args.demo:
                fleet.update(paired=False, hails=[], reports=[])
            data = json.dumps(fleet).encode()
            mime = "application/json"
        elif self.path in ASSETS:
            filename, mime = ASSETS[self.path]
            data = (BRIDGE / filename).read_bytes()
            if args.demo and self.path == "/":
                banner = (f'<div class="notice">Demo fleet · {args.ships:,} sample ships. '
                          'This map has no connection to real agents.</div>')
                data = data.replace(b"</header>", b"</header>" + banner.encode())
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ships", type=int, default=1000)
    parser.add_argument("--projects", type=int, default=50)
    parser.add_argument("--port", type=int, default=1702)
    parser.add_argument("--live", action="store_true", help="Change one ship state every six seconds.")
    parser.add_argument("--demo", action="store_true", help="Label the demo and disable replies.")
    args = parser.parse_args()
    if args.ships < 0 or args.projects < 1:
        parser.error("Use at least one project and a nonnegative ship count.")
    ThreadingHTTPServer(("127.0.0.1", args.port), Preview).serve_forever()
