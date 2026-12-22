"""Run one foreground command under a cooperative, per-user local lock."""
import argparse
import errno
import os
from pathlib import Path
import re
import subprocess
import sys
import time

if os.name == "nt":
    import msvcrt

    def acquire(handle):
        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
else:
    import fcntl

    def acquire(handle):
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def main(argv):
    parser = argparse.ArgumentParser(usage="%(prog)s resource [--wait seconds] -- command [arg ...]")
    parser.add_argument("resource")
    parser.add_argument("--wait", type=int, default=0)
    if "--" not in argv:
        parser.error("a command after -- is required")
    split = argv.index("--")
    args = parser.parse_args(argv[:split])
    command = argv[split + 1:]
    if not command or args.wait < 0:
        parser.error("provide a command and a nonnegative wait")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", args.resource):
        parser.error("use a short lowercase resource name, e.g. integration-db")

    folder = Path.home() / ".cache" / "shared-test-turn"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = folder / ("resource-" + args.resource + ".lock")
    deadline = time.monotonic() + args.wait
    with path.open("a+b") as handle:
        # Windows permits locking a byte beyond the end of the file.
        while True:
            try:
                acquire(handle)
                break
            except OSError as exc:
                if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                    raise
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    print("BUSY", args.resource, file=sys.stderr, flush=True)
                    return 75
                time.sleep(min(0.1, remaining))
        print("ACQUIRED", args.resource, file=sys.stderr, flush=True)
        try:
            code = subprocess.run(command, check=False).returncode
        finally:
            handle.close()
            print("RELEASED", args.resource, file=sys.stderr, flush=True)
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except OSError as exc:
        print("ERROR", exc, file=sys.stderr)
        sys.exit(1)
