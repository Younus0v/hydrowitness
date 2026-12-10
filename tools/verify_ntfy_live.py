"""End-to-end verification of HydroWitness private alerts against a real ntfy server (audit item 33).

Starts a real private `ntfy` server (`--auth-default-access=deny-all`), provisions a user, topic
ACL and bearer token, runs `tests/test_ntfy_delivery.py` (including the real-server test) and then
exercises live delivery, wrong-token rejection, a real process outage with outbox queuing and retry,
and unacknowledged-RED escalation, reading every delivered message back from ntfy's own JSON cache.

Run:
    python3 tools/verify_ntfy_live.py --ntfy /path/to/ntfy    # writes results/ntfy_live.{json,md}
    python3 tools/verify_ntfy_live.py --check                 # verifies saved markdown matches saved JSON
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from hydrowitness import config as C  # noqa: E402
from hydrowitness.alerts import AlertManager, NtfySink  # noqa: E402

SCHEMA = 1
TOPIC = "hydrowitness-test"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_health(base_url: str, timeout_s: float = 15.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/v1/health", timeout=1.0) as r:
                if r.status == 200:
                    return
        except Exception:
            time.sleep(0.15)
    raise RuntimeError(f"ntfy server at {base_url} did not become healthy within {timeout_s} s")


def _wait_down(base_url: str, timeout_s: float = 10.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{base_url}/v1/health", timeout=0.5):
                time.sleep(0.15)
        except Exception:
            return
    raise RuntimeError(f"ntfy server at {base_url} did not stop within {timeout_s} s")


def _poll_messages(base_url: str, topic: str, token: str) -> list[dict[str, Any]]:
    req = urllib.request.Request(
        f"{base_url}/{topic}/json?poll=1&since=all",
        headers={"Authorization": f"Bearer {token}"},
    )
    with urllib.request.urlopen(req, timeout=5.0) as r:
        lines = [ln for ln in r.read().decode("utf-8").splitlines() if ln.strip()]
    msgs = [json.loads(ln) for ln in lines]
    return [m for m in msgs if m.get("event") == "message"]


def _http_status(url: str, *, method: str = "POST", data: bytes = b"probe", headers: dict[str, str] | None = None) -> int:
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=5.0) as r:
            return int(r.status)
    except urllib.error.HTTPError as e:
        return int(e.code)


def _start_ntfy(ntfy_bin: str, port: int, auth_db: Path, cache_db: Path) -> subprocess.Popen:
    cmd = [
        ntfy_bin, "serve",
        "--listen-http", f"127.0.0.1:{port}",
        "--auth-file", str(auth_db),
        "--auth-default-access", "deny-all",
        "--cache-file", str(cache_db),
        "--cache-duration", "1h",
        "--log-level", "WARN",
    ]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def run_live(ntfy_bin: str) -> dict[str, Any]:
    ver_out = subprocess.check_output([ntfy_bin, "--version"], text=True).strip()
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    checks: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="hw_ntfy_live_") as td:
        tdir = Path(td)
        auth_db = tdir / "user.db"
        cache_db = tdir / "cache.db"
        env_pw = dict(os.environ, NTFY_PASSWORD="HydroWitnessLiveTestPassword!9")

        # 1. Start the real ntfy server first so it initializes auth_db and cache_db, then provision user/ACL/token.
        proc = _start_ntfy(ntfy_bin, port, auth_db, cache_db)
        try:
            _wait_health(base_url)
            subprocess.run(
                [ntfy_bin, "user", "--auth-file", str(auth_db), "--auth-default-access", "deny-all", "add", "hwuser"],
                check=True, env=env_pw, capture_output=True, text=True,
            )
            subprocess.run(
                [ntfy_bin, "access", "--auth-file", str(auth_db), "--auth-default-access", "deny-all", "hwuser", TOPIC, "rw"],
                check=True, capture_output=True, text=True,
            )
            tok_res = subprocess.run(
                [ntfy_bin, "token", "--auth-file", str(auth_db), "--auth-default-access", "deny-all", "add", "hwuser"],
                check=True, capture_output=True, text=True,
            )
            m_tok = re.search(r"(tk_[A-Za-z0-9]+)", tok_res.stdout + tok_res.stderr)
            if not m_tok:
                raise RuntimeError(f"Could not parse token from ntfy output: {tok_res.stdout!r} {tok_res.stderr!r}")
            token = m_tok.group(1)

            # Check 1: Unauthenticated and wrong-token publish rejected (deny-all private mode)
            no_auth_code = _http_status(f"{base_url}/{TOPIC}", data=b"unauth")
            bad_tok_code = _http_status(f"{base_url}/{TOPIC}", data=b"badtok", headers={"Authorization": "Bearer tk_wrongtoken00000000000000000000"})
            wrong_sink_ok = NtfySink(base_url, TOPIC, "tk_wrongtoken00000000000000000000", timeout=5.0)(
                {"message": "should fail", "title": "bad", "level": "red"}
            )
            cached_after_bad = _poll_messages(base_url, TOPIC, token)
            assert no_auth_code in (401, 403), no_auth_code
            assert bad_tok_code in (401, 403), bad_tok_code
            assert wrong_sink_ok is False and cached_after_bad == []
            checks.append({
                "id": "private_auth_enforced",
                "ok": True,
                "detail": f"deny-all enforced: unauthenticated HTTP {no_auth_code}, wrong-token HTTP {bad_tok_code}, 0 messages cached",
            })

            # Check 2: Run repository's official pytest suite against this live server (including test_delivery_to_a_real_ntfy_server)
            env_pt = dict(os.environ, HW_NTFY_URL=base_url, HW_NTFY_TOPIC=TOPIC, HW_NTFY_TOKEN=token)
            pt = subprocess.run(
                [sys.executable, "-m", "pytest", "tests/test_ntfy_delivery.py", "-v", "-p", "no:cacheprovider"],
                cwd=ROOT, env=env_pt, capture_output=True, text=True,
            )
            assert pt.returncode == 0, pt.stdout + "\n" + pt.stderr
            assert "test_delivery_to_a_real_ntfy_server PASSED" in pt.stdout, pt.stdout
            assert "skipped" not in pt.stdout.lower(), pt.stdout
            summary_line = [ln.strip() for ln in pt.stdout.splitlines() if "passed" in ln][-1]
            checks.append({
                "id": "pytest_ntfy_delivery_suite",
                "ok": True,
                "detail": f"tests/test_ntfy_delivery.py passed with zero skips ({summary_line})",
            })

            # Check 3: Live AlertManager AMBER + RED delivery and verbatim readback from ntfy cache
            sink = NtfySink(base_url, TOPIC, token, timeout=5.0)
            mgr = AlertManager([sink], deferred=True, escalate_after_s=60.0)
            mgr.on_state(100.0, "green", "amber", "Demo Valley", "Check the pump against the screen", ["manager", "backup"])
            assert mgr.deliver_pending(100.0) == 1
            mgr.on_state(200.0, "amber", "red", "Demo Valley", "Do not trust the screen", ["manager", "backup"])
            assert mgr.deliver_pending(200.0) == 1
            assert mgr.delivery(201.0)["channel"] == "ok"

            msgs = _poll_messages(base_url, TOPIC, token)
            amber_m = [m for m in msgs if m.get("title") == "HydroWitness AMBER at Demo Valley"]
            red_m = [m for m in msgs if m.get("title") == "HydroWitness RED at Demo Valley"]
            assert len(amber_m) == 1 and amber_m[0]["priority"] == 4 and amber_m[0]["message"] == "Check the pump against the screen"
            assert len(red_m) == 1 and red_m[0]["priority"] == 5 and red_m[0]["message"] == "Do not trust the screen"
            checks.append({
                "id": "live_amber_and_red_delivery",
                "ok": True,
                "detail": "AMBER (priority 4/high) and RED (priority 5/urgent) delivered and read back verbatim from ntfy JSON cache",
            })

            # Check 4: Live escalation on unacknowledged RED
            mgr.tick(265.0, True, "Demo Valley", "Do not trust the screen", ["manager", "backup"])
            assert mgr.deliver_pending(265.0) == 1
            msgs_esc = _poll_messages(base_url, TOPIC, token)
            esc_m = [m for m in msgs_esc if str(m.get("title", "")).startswith("ESCALATION")]
            assert len(esc_m) == 1 and esc_m[0]["priority"] == 5
            checks.append({
                "id": "live_escalation",
                "ok": True,
                "detail": f"Unacknowledged RED escalated and verified on server (title={esc_m[0]['title']!r}, priority={esc_m[0]['priority']})",
            })

            # Check 5: Real process outage -> alert queues -> restart ntfy -> automatic retry delivers marked as delayed
            proc.terminate()
            proc.wait(timeout=10)
            _wait_down(base_url)

            mgr2 = AlertManager([NtfySink(base_url, TOPIC, token, timeout=2.0)], deferred=True, escalate_after_s=60.0)
            mgr2.on_state(500.0, "green", "red", "Outage Plant", "Pump 2 disagrees with SCADA", ["manager", "backup"])
            assert mgr2.deliver_pending(500.0) == 1  # attempted once against the stopped server
            assert mgr2.deliver_pending(501.0) == 0  # backoff prevents hammering while server is down
            st_down = mgr2.delivery(501.0)
            assert st_down["channel"] == "waiting" and st_down["waiting"] == 1

            # Restart the real ntfy server on the same port and SQLite databases
            proc = _start_ntfy(ntfy_bin, port, auth_db, cache_db)
            _wait_health(base_url)

            t_retry = 500.0 + C.ALERT_RETRY_S + 2.0
            assert mgr2.deliver_pending(t_retry) == 1
            st_up = mgr2.delivery(t_retry + 1.0)
            assert st_up["channel"] == "ok" and st_up["waiting"] == 0

            msgs_after = _poll_messages(base_url, TOPIC, token)
            outage_m = [m for m in msgs_after if m.get("title") == "HydroWitness RED at Outage Plant"]
            assert len(outage_m) == 1 and "Delayed: first tried" in outage_m[0]["message"] and outage_m[0]["priority"] == 5
            checks.append({
                "id": "real_outage_queue_and_retry",
                "ok": True,
                "detail": "ntfy process stopped -> RED queued (waiting=1) -> ntfy restarted -> retry delivered with 'Delayed: first tried' marker and verified in cache",
            })
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()

    return {
        "schema": SCHEMA,
        "date_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "ntfy_version": ver_out,
        "platform": platform.platform(),
        "python": platform.python_version(),
        "auth_mode": "deny-all (private user + bearer token + per-topic rw ACL)",
        "checks": checks,
        "all_passed": all(c["ok"] for c in checks),
    }


def markdown(data: dict[str, Any]) -> str:
    L: list[str] = []
    a = L.append
    a("# Live private ntfy server verification (audit item 33)")
    a("")
    a(f"Verified on **{data['date_utc']}** against the real **{data['ntfy_version']}** server binary "
      f"(mode: `{data['auth_mode']}`), running on {data['platform']}, Python {data['python']}.")
    a("")
    a("| check | result | observed behaviour |")
    a("|---|---|---|")
    for c in data["checks"]:
        a(f"| `{c['id']}` | {'PASS' if c['ok'] else 'FAIL'} | {c['detail']} |")
    a("")
    a("**What this proves:** HydroWitness's `NtfySink` and `AlertManager` deliver authenticated AMBER/RED alerts, "
      "reject unauthenticated/wrong-token requests, queue alerts across a real `ntfy` server process outage, "
      "automatically retry with a delayed-delivery marker once the server returns, and deliver unacknowledged-RED "
      "escalations to a live private `ntfy` server.")
    a("")
    a("**What it does not prove:** Push delivery to an iOS/Android phone over a real cellular network or TLS certificate "
      "verification with a public domain (this test ran over `127.0.0.1` HTTP).")
    a("")
    a("Re-run with any installed `ntfy` binary: `python3 tools/verify_ntfy_live.py --ntfy /path/to/ntfy`.")
    a("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ntfy", default=shutil.which("ntfy") or "", help="path to real ntfy binary")
    ap.add_argument("--out", default=str(ROOT / "results"), help="output directory")
    ap.add_argument("--check", action="store_true", help="verify results/ntfy_live.md matches results/ntfy_live.json")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if a.check:
        js_p, md_p = out / "ntfy_live.json", out / "ntfy_live.md"
        if not js_p.is_file() or not md_p.is_file():
            print("results/ntfy_live.* missing")
            return 1
        data = json.loads(js_p.read_text(encoding="utf-8"))
        if md_p.read_text(encoding="utf-8") != markdown(data) or not data.get("all_passed"):
            print("results/ntfy_live.* out of date or failed")
            return 1
        print("results/ntfy_live.* is up to date")
        return 0
    if not a.ntfy or not Path(a.ntfy).is_file():
        print("Pass --ntfy /path/to/ntfy (or put ntfy on PATH).")
        return 2
    data = run_live(a.ntfy)
    out.mkdir(parents=True, exist_ok=True)
    (out / "ntfy_live.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    (out / "ntfy_live.md").write_text(markdown(data), encoding="utf-8", newline="\n")
    print(markdown(data))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
