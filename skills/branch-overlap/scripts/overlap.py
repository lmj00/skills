"""Report common changed paths for each pair of Git tips or supplied lists."""

import argparse
import json
import os
import subprocess
import sys
from functools import lru_cache
from itertools import combinations
from pathlib import Path


def git(*args):
    # Resolve only locally available history, including in partial clones.
    result = subprocess.run(
        ["git", "--no-optional-locks", *args],
        env=dict(
            os.environ,
            GIT_ALLOW_PROTOCOL="",
            GIT_NO_LAZY_FETCH="1",
            GIT_TERMINAL_PROMPT="0",
        ),
        capture_output=True,
    )
    if result.returncode:
        if args[0] == "merge-base" and result.returncode == 1:
            raise ValueError("no common ancestor in local history")
        detail = result.stderr.decode("utf-8", errors="replace").strip()
        raise ValueError(f"git {args[0]} failed: {detail!r}")
    if args[0] == "rev-parse" and result.stderr.strip():
        raise ValueError(
            "Git warned while resolving a ref. Check it and use a full ref or commit ID."
        )
    return result.stdout.decode("utf-8")


def label(value):
    return isinstance(value, str) and bool(value.strip()) and value.isprintable()


def pair(left, right, base, a, b):
    return dict(
        left=left,
        right=right,
        base=base,
        left_count=len(a),
        right_count=len(b),
        shared={
            path: {left: a[path], right: b[path]}
            for path in sorted(a.keys() & b.keys())
        },
    )


def from_git(refs):
    if len(refs) < 2 or len(set(refs)) != len(refs):
        raise ValueError("supply at least two distinct ref names")
    if any(not label(ref) or ref.startswith("-") for ref in refs):
        raise ValueError("invalid ref name")
    # Pin tips once so a branch update cannot change a later pair mid-report.
    tips = {
        ref: git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}").strip()
        for ref in refs
    }

    @lru_cache(maxsize=128)
    def changes(base, tip):
        paths = git(
            "diff-tree",
            "-r",
            "--no-commit-id",
            "--raw",
            "--no-abbrev",
            "-z",
            "--no-renames",
            "--no-relative",
            "--no-color",
            "--no-ext-diff",
            "--no-textconv",
            "--ignore-submodules=none",
            base,
            tip,
            "--",
        )
        # With rename detection off, each raw record has one header and one path.
        if not paths:
            return {}
        fields = paths.removesuffix("\0").split("\0")
        versions = {}
        for i in range(0, len(fields), 2):
            _, mode, _, oid, _ = fields[i].split()
            versions[fields[i + 1]] = mode + ":" + oid
        return versions

    results = []
    for left, right in combinations(refs, 2):
        a, b = tips[left], tips[right]
        bases = git("merge-base", "--all", a, b).splitlines()
        if len(bases) != 1:
            raise ValueError(f"{left} and {right} need a unique merge base")
        base = bases[0]
        results.append(pair(left, right, base, changes(base, a), changes(base, b)))
    return dict(source="git", tips=tips, pairs=results)


def unique_fields(items):
    obj = {}
    for key, value in items:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def read_json(filename):
    raw = sys.stdin.buffer.read() if filename == "-" else Path(filename).read_bytes()
    return json.loads(raw, object_pairs_hook=unique_fields)


def from_lists(obj):
    if not isinstance(obj, dict) or set(obj) != {"base", "branches"}:
        raise ValueError("expected an object with base and branches")
    base, branches = obj["base"], obj["branches"]
    if not label(base) or not isinstance(branches, dict) or len(branches) < 2:
        raise ValueError("provide a common base label and at least two named lists")
    paths = {}
    for name, entries in branches.items():
        if not label(name) or not isinstance(entries, (list, dict)):
            raise ValueError("each branch must have a name and a list or map of paths")
        for path in entries:
            if (
                not isinstance(path, str)
                or "\0" in path
                or any(part in {"", ".", ".."} for part in path.split("/"))
                or path.startswith("\\")
                or path[1:3] in {":/", ":\\"}
            ):
                raise ValueError(f"expected a repository-relative path in {name!r}")
        if isinstance(entries, dict) and not all(label(v) for v in entries.values()):
            raise ValueError("file version labels must be nonempty strings")
        paths[name] = dict.fromkeys(entries) if isinstance(entries, list) else entries
    return dict(
        source="lists",
        pairs=[pair(a, b, base, paths[a], paths[b]) for a, b in combinations(paths, 2)],
    )


def baseline(previous, report):
    if isinstance(previous, dict) and "branches" in previous:
        previous = from_lists(previous)
    if (
        not isinstance(previous, dict)
        or previous.get("source") != report["source"]
        or not isinstance(previous.get("pairs"), list)
    ):
        raise ValueError("previous snapshot must come from the same input mode")
    expected = {frozenset([p["left"], p["right"]]) for p in report["pairs"]}
    by_pair = {}
    for row in previous["pairs"]:
        if not isinstance(row, dict) or not all(
            label(row.get(k)) for k in ("left", "right", "base")
        ):
            raise ValueError("invalid branch pair in previous snapshot")
        names = frozenset([row["left"], row["right"]])
        if (
            names not in expected
            or names in by_pair
            or not isinstance(row.get("shared"), dict)
        ):
            raise ValueError("expected the same branch pairs exactly once")
        for path, versions in row["shared"].items():
            if (
                not path
                or not isinstance(versions, dict)
                or versions.keys() != names
                or any(v is not None and not label(v) for v in versions.values())
            ):
                raise ValueError("invalid path versions in previous snapshot")
        by_pair[names] = row
    if by_pair.keys() != expected:
        raise ValueError("missing branch pair in previous snapshot")
    return by_pair


def review(previous, report):
    previous_pairs = baseline(previous, report)
    for p in report["pairs"]:
        old = previous_pairs[frozenset([p["left"], p["right"]])]
        then, now = old["shared"], p["shared"]
        result = {"changed": {}, "new": [], "recheck": [], "same": [], "dropped": []}
        for path in sorted(then.keys() | now.keys()):
            if path not in now:
                result["dropped"].append(path)
            elif path not in then:
                result["new"].append(path)
            elif (
                old["base"] != p["base"]
                or None in then[path].values()
                or None in now[path].values()
            ):
                result["recheck"].append(path)
            else:
                sides = [name for name, v in now[path].items() if then[path][name] != v]
                if sides:
                    result["changed"][path] = sides
                else:
                    result["same"].append(path)
        p["previous_base"] = old["base"]
        p["review"] = result


def display(p):
    print(
        f"{p['left']} ({p['left_count']}) / {p['right']} ({p['right_count']})"
        f" | base {p['base']} | shared {len(p['shared'])}"
    )
    if "review" not in p:
        for path in p["shared"]:
            print(" ", repr(path))
        return
    r = p["review"]
    if p["previous_base"] != p["base"]:
        print("  Base changed. Recheck continuing overlaps.")
    for path, sides in r["changed"].items():
        print("  CHANGED", repr(path), "by", ", ".join(sides))
    for key in ("new", "recheck", "same", "dropped"):
        for path in r[key]:
            print(" ", key.upper(), repr(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("refs", nargs="*", help="local Git refs, e.g. HEAD feature")
    parser.add_argument("--input", metavar="FILE", help="JSON lists, or - for stdin")
    parser.add_argument(
        "--previous", metavar="FILE", help="prior --json report or matching input lists"
    )
    parser.add_argument("--json", action="store_true", help="print JSON")
    args = parser.parse_args()
    if args.input is not None and args.refs:
        parser.error("choose Git refs or --input")
    try:
        if args.input is None:
            report = from_git(args.refs)
        else:
            report = from_lists(read_json(args.input))
        if args.previous is not None:
            if args.input == args.previous == "-":
                parser.error("only one input can use stdin")
            review(read_json(args.previous), report)
    except (ValueError, OSError, RecursionError) as exc:
        parser.error(str(exc))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for p in report["pairs"]:
            display(p)
    return int(any(p["shared"] for p in report["pairs"]))


if __name__ == "__main__":
    sys.exit(main())
