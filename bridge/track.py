#!/usr/bin/env python3
"""Show one local command on the bridge while it runs. Keep output and arguments off the map."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import uuid

import fleet_log
from session_sources import HEARTBEAT_SECONDS


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--session", help="Link this command to an existing session ID.")
    parser.add_argument("runtime", choices=["codex", "chatgpt", "dot"])
    parser.add_argument("label")
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("Specify the command to track.")
    directory = Path(fleet_log.local_map_home()) / "activity"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    record = directory / (uuid.uuid4().hex + ".json")
    task = dict(runtime=args.runtime, name=args.label, repo=fleet_log.name_repo(os.getcwd()))
    if args.session:
        task["session"] = args.session.removeprefix(args.runtime + ":")
    with subprocess.Popen(command) as child:
        try:
            record.write_text(json.dumps(task))
            while True:
                try:
                    return child.wait(timeout=HEARTBEAT_SECONDS)
                except subprocess.TimeoutExpired:
                    record.touch()
        finally:
            record.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
