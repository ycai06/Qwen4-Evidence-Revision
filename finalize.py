"""Finish the workstation run and release its dedicated inference server."""

import argparse
import json
import os
import signal
from datetime import datetime, timezone
from pathlib import Path

from benchmark import rows
from report import report


def identity(pid):
    proc = Path("/proc") / str(pid)
    args = (proc / "cmdline").read_bytes().decode().split("\0")
    started = (proc / "stat").read_text().rsplit(")", 1)[1].split()[19]
    return args, started


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", type=Path)
    parser.add_argument("--server-pid", type=int, required=True)
    parser.add_argument("--server-start", required=True)
    args = parser.parse_args()
    try:
        command, started = identity(args.server_pid)
    except FileNotFoundError:
        command, started = [], ""
    dedicated = any(a.endswith("/llama-server") for a in command) and (
        "--port",
        "18214",
    ) in zip(command, command[1:])
    if dedicated and started == args.server_start:
        os.kill(args.server_pid, signal.SIGTERM)
    progress = args.runs / "stable-sweep" / "status.json"
    if progress.exists():
        state = json.loads(progress.read_text())
        if state["state"] == "running":
            state["state"] = "window ended"
            state["completed"] = len(rows(progress.parent / "predictions.jsonl"))
            state["updated_at"] = datetime.now(timezone.utc).isoformat()
            temporary_status = progress.with_suffix(".final.tmp")
            temporary_status.write_text(json.dumps(state, indent=2) + "\n")
            temporary_status.replace(progress)

    temporary = args.runs / "final-report.tmp"
    temporary.write_text(report(args.runs))
    temporary.replace(args.runs / "report.md")


if __name__ == "__main__":
    main()
