"""Read session cards, report overlapping writes and contested resources."""
import argparse
import json
from itertools import combinations
from pathlib import Path
import re
import sys

STATES = ("decision", "working", "waiting", "planned", "done")
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
FIELDS = {"owner", "repo", "revision", "state", "writes", "holds", "needs", "next", "evidence"}


def single_line(value):
    return (isinstance(value, str) and value == value.strip() and bool(value)
            and value.isprintable())


def unique_fields(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError(f"duplicate field {key!r}")
        result[key] = value
    return result


def read_card(path):
    if path.is_symlink() or not path.is_file() or not ID.fullmatch(path.stem):
        raise ValueError("expected a regular file named <lowercase-id>.json")
    card = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_fields)
    if not isinstance(card, dict):
        raise ValueError("expected an object")
    if set(card) != FIELDS:
        raise ValueError(f"missing {sorted(FIELDS - card.keys())}, unknown {sorted(card.keys() - FIELDS)}")
    for field in FIELDS - {"writes", "holds", "needs"}:
        if not single_line(card[field]):
            raise ValueError(f"{field} must be one nonempty line")
    if not ID.fullmatch(card["repo"]) or card["state"] not in STATES:
        raise ValueError("invalid repo id or state")
    for field in ("writes", "holds", "needs"):
        entries = card[field]
        if not isinstance(entries, list) or not all(single_line(x) for x in entries):
            raise ValueError(f"{field} must be an array of strings")
        if len(entries) != len(set(entries)):
            raise ValueError(f"duplicate entry in {field}")
    for name in card["writes"]:
        if any(c in name for c in "\\:*?[]") or any(
                part in ("", ".", "..") for part in name.split("/")):
            raise ValueError(f"expected literal repo-relative path: {name!r}")
    if any(not ID.fullmatch(x) for x in card["holds"] + card["needs"]):
        raise ValueError("invalid resource id")
    if set(card["holds"]) & set(card["needs"]):
        raise ValueError("a resource cannot be both held and requested")
    if card["state"] in ("planned", "done") and card["holds"]:
        raise ValueError("planned or finished work cannot hold a resource")
    if card["state"] == "done" and card["needs"]:
        raise ValueError("release requests before marking done")
    return {"id": path.stem, **card}


def report(folder):
    if not folder.is_dir():
        raise ValueError("expected a card directory")
    cards = []
    for path in sorted(folder.glob("*.json")):
        try:
            cards.append(read_card(path))
        except (OSError, ValueError, RecursionError) as exc:
            raise ValueError(f"{path.name}: {exc}") from exc
    if not cards:
        raise ValueError("no JSON cards found")
    live = [card for card in cards if card["state"] != "done"]
    conflicts = []
    for a, b in combinations(live, 2):
        if a["repo"] == b["repo"]:
            for left in a["writes"]:
                for right in b["writes"]:
                    if (left == right or left.startswith(right + "/")
                            or right.startswith(left + "/")):
                        conflicts.append(f"WRITE {a['repo']} {a['id']}:{left} <> {b['id']}:{right}")
        for name in sorted(set(a["holds"]) & set(b["holds"])):
            conflicts.append(f"HOLD {name} {a['id']} <> {b['id']}")
    requests = []
    for card in live:
        for name in card["needs"]:
            holders = [c["id"] for c in live if name in c["holds"]]
            requests.append({"requester": card["id"], "resource": name, "holders": holders})
    cards.sort(key=lambda c: STATES.index(c["state"]))
    return {"cards": cards, "conflicts": conflicts, "requests": requests}


def display(data):
    for line in data["conflicts"]:
        print("CONFLICT", line)
    for request in data["requests"]:
        holders = ", ".join(request["holders"]) or "unclaimed, verify before use"
        print(f"REQUEST {request['requester']} -> {request['resource']} ({holders})")
    for card in data["cards"]:
        print(f"[{card['state']}] {card['id']} ({card['owner']}, {card['repo']}@{card['revision']})")
        print(f"  {card['next']} | {card['evidence']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--json", action="store_true", help="output one JSON snapshot")
    args = parser.parse_args()
    try:
        data = report(args.directory)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
    else:
        display(data)
    return 1 if data["conflicts"] else 0


if __name__ == "__main__":
    sys.exit(main())
