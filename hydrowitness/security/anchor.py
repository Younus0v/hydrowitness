"""Sending the evidence log's head hash somewhere the plant's own computer cannot rewrite.

A hash chain shows that records were edited or removed. It cannot show that the whole log was swapped for a
new, internally consistent one. Anchors close that gap: each anchor (head hash and record count) is written to
a second place, and `check_anchors` later confirms the log still contains every anchored head.

Sinks (set by environment variable, any combination):
  HYDROWITNESS_ANCHOR_FILE   append to a file. Point it at a different disk or a mounted share; a file on the same
                             disk helps only against mistakes, not against someone who controls the machine.
  HYDROWITNESS_ANCHOR_URL    POST the anchor as JSON to a server you control (optional HYDROWITNESS_ANCHOR_TOKEN
                             sent as a Bearer token).
A sink that fails never stops the monitor; the failure is logged and the next anchor tries again.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import urllib.request
from typing import Callable, Optional

log = logging.getLogger("hydrowitness.anchor")


class FileAnchorSink:
    def __init__(self, path: str):
        self.path = path

    def __call__(self, anchor: dict) -> None:
        with open(self.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(anchor, sort_keys=True) + "\n")
            fh.flush()
            os.fsync(fh.fileno())


class WebhookAnchorSink:
    def __init__(self, url: str, token: Optional[str] = None, timeout: float = 3.0):
        if not url.lower().startswith(("https://", "http://")):
            raise ValueError("anchor URL must start with https:// or http://")
        self.url, self.token, self.timeout = url, token, timeout

    def __call__(self, anchor: dict) -> None:
        req = urllib.request.Request(self.url, data=json.dumps(anchor).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        if self.token:
            req.add_header("Authorization", f"Bearer {self.token}")
        with urllib.request.urlopen(req, timeout=self.timeout) as r:     # nosec B310 (scheme checked above)
            r.read(1024)


def combine(sinks: list[Callable[[dict], None]], *, threaded: bool = True) -> Callable[[dict], None]:
    """One sink that calls all of them. Each runs on its own short thread so a slow network cannot stall the monitor."""
    def run(sink, anchor):
        try:
            sink(anchor)
        except Exception:
            log.exception("anchor sink failed")

    def call(anchor: dict) -> None:
        for s in sinks:
            if threaded:
                threading.Thread(target=run, args=(s, dict(anchor)), daemon=True, name="anchor").start()
            else:
                run(s, anchor)
    return call


def from_env(env=os.environ) -> Optional[Callable[[dict], None]]:
    sinks: list = []
    if env.get("HYDROWITNESS_ANCHOR_FILE"):
        sinks.append(FileAnchorSink(env["HYDROWITNESS_ANCHOR_FILE"]))
    if env.get("HYDROWITNESS_ANCHOR_URL"):
        sinks.append(WebhookAnchorSink(env["HYDROWITNESS_ANCHOR_URL"], env.get("HYDROWITNESS_ANCHOR_TOKEN")))
    return combine(sinks) if sinks else None


def check_anchors(records: list[dict], anchors: list[dict]) -> tuple[bool, list[str]]:
    """Every anchored head must still be in the log at the position the anchor says.
    Returns (all_ok, problems)."""
    problems: list[str] = []
    for a in anchors:
        n, h = int(a.get("count", 0)), a.get("head_hash")
        if n == 0:
            continue
        if n > len(records):
            problems.append(f"anchor at {a.get('ts')}: log has {len(records)} records but {n} were anchored (records removed?)")
        elif records[n - 1].get("hash") != h:
            problems.append(f"anchor at {a.get('ts')}: record {n - 1} does not match the anchored head (log replaced or edited)")
    return (not problems), problems


def read_anchor_file(path: str) -> list[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]
