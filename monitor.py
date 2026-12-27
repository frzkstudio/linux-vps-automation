"""Read disk usage locally, persist the alert level, and emit JSON to stdout."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time

DEMO = (63, 82, 93, 89, 74)


def level(used, previous=None):
    """Use a five-point recovery margin to prevent flapping."""
    if not 0 <= used <= 100:
        raise ValueError("disk percentage outside 0..100")
    if used >= 90 or (previous == "critical" and used >= 85):
        return "critical"
    if used >= 80 or (previous in ("warning", "critical") and used >= 75):
        return "warning"
    return "ok"


def read_state(path):
    if path is None:
        return None
    try:
        value = path.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return None
    except UnicodeError:
        return None
    return value if value in ("ok", "warning", "critical") else None


def checkpoint(path, current):
    with tempfile.NamedTemporaryFile(
        dir=path.parent, mode="w", encoding="ascii", delete=False
    ) as stream:
        tmp = Path(stream.name)
        stream.write(current + "\n")
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def measure(used, previous, path=None):
    current = level(used, previous)
    changed = current != previous
    if changed and path is not None:
        checkpoint(path, current)
    return {"used_pct": round(used, 2), "level": current,
            "event": "start" if previous is None else "change" if changed else "sample"}


def disk_percent():
    usage = shutil.disk_usage("/")
    return usage.used * 100 / usage.total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--once", action="store_true", help="read the local root disk once")
    mode.add_argument("--service", action="store_true", help="run under systemd")
    args = parser.parse_args()
    path = None
    if args.service:
        directory = os.environ.get("STATE_DIRECTORY")
        if not directory:
            parser.error("--service requires StateDirectory in the systemd unit")
        path = Path(directory) / "level"
    previous = read_state(path)
    samples = iter(DEMO)
    while True:
        if args.service or args.once:
            used = disk_percent()
        else:
            used = next(samples, None)
            if used is None:
                break
        record = measure(used, previous, path)
        print(json.dumps(record), flush=True)
        previous = record["level"]
        if args.once:
            break
        if args.service:
            time.sleep(60)


if __name__ == "__main__":
    try:
        main()
    except OSError as exc:
        print(json.dumps({"event": "io_error", "errno": exc.errno}),
              file=sys.stderr, flush=True)
        sys.exit(1)
