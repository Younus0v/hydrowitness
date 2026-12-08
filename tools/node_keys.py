"""Create, rotate and revoke Witness Node secrets in the server's secrets file.

  python tools/node_keys.py new    NB  --file secrets.json      make a secret for a new node
  python tools/node_keys.py rotate NB  --file secrets.json --grace-hours 24
  python tools/node_keys.py revoke NB  --file secrets.json      (add --restore to undo)
  python tools/node_keys.py list       --file secrets.json

new/rotate print the line to paste into that node's secrets.h. The secret is shown once on your screen and stored in the file, so
keep the file private (it is written readable by its owner only where the system supports that).

Rotation: the node switches to the new secret when you re-flash it. Until the grace period ends the server accepts both the new
and the old secret, so nodes can be updated one at a time. Revocation is immediate after the server restarts, or at once through
POST /api/admin/node/<id>/revoke while it runs.
"""
import argparse
import json
import os
import secrets as pysecrets
import sys
import time


def load(path):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def save(path, data):
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def entry(v):
    return {"current": v} if isinstance(v, str) else dict(v)


def show(node, hexkey):
    print(f'Put this in firmware/witness_node/secrets.h for node {node}:\n#define NODE_SECRET_HEX "{hexkey}"')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["new", "rotate", "revoke", "list"])
    ap.add_argument("node", nargs="?")
    ap.add_argument("--file", required=True)
    ap.add_argument("--grace-hours", type=float, default=24.0)
    ap.add_argument("--restore", action="store_true")
    a = ap.parse_args(argv)
    data = load(a.file)
    if a.cmd == "list":
        now = time.time()
        for nid, v in sorted(data.items()):
            e = entry(v)
            flags = []
            if e.get("revoked"):
                flags.append("REVOKED")
            if e.get("previous") and now <= float(e.get("previous_until", 0)):
                flags.append("old secret still accepted")
            print(nid, "-", ", ".join(flags) or "active")
        return 0
    if not a.node or len(a.node) > 16:
        print("give a node id of at most 16 characters", file=sys.stderr)
        return 2
    if a.cmd == "new":
        if a.node in data:
            print(f"{a.node} already exists; use rotate to change its secret", file=sys.stderr)
            return 1
        k = pysecrets.token_hex(32)
        data[a.node] = k
        save(a.file, data)
        show(a.node, k)
        return 0
    if a.node not in data:
        print(f"no node called {a.node} in {a.file}", file=sys.stderr)
        return 1
    e = entry(data[a.node])
    if a.cmd == "rotate":
        e["previous"], e["previous_until"] = e["current"], time.time() + a.grace_hours * 3600
        e["current"] = pysecrets.token_hex(32)
        e.pop("revoked", None)
        data[a.node] = e
        save(a.file, data)
        show(a.node, e["current"])
        print(f"The old secret is accepted for {a.grace_hours:g} more hours. Restart the server to load the new file.")
        return 0
    e["revoked"] = not a.restore
    data[a.node] = e
    save(a.file, data)
    print(f"{a.node} is now {'trusted again' if a.restore else 'revoked'} in the file. Restart the server (or call the revoke endpoint to act at once).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
