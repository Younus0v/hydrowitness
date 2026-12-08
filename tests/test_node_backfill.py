"""Offline buffering on the Witness Node and authenticated backfill on the server (audit item 26).

The C++ buffer (firmware/witness_node/hw_buffer.h) runs here as a host program with a pretend flash that can lose power in the middle of
a write; its batch output goes straight into the real server endpoint. What this does NOT show: that the ESP32 flash file behaves like
the pretend flash. That is a bench check (docs/HARDWARE_STAGE.md).
"""
import json
import os
import shutil
import subprocess
import time

import pytest
from fastapi.testclient import TestClient

from hydrowitness.api import create_app
from hydrowitness.demo import DEMO_SECRETS, demo_profile
from hydrowitness.schemas import ScadaSnapshot
from hydrowitness.security.nodesig import make_wire, sign_backfill

ROOT = os.path.dirname(os.path.dirname(__file__))
needs_gpp = pytest.mark.skipif(shutil.which("g++") is None, reason="needs a C++ compiler (g++); the firmware tests must run on CI")
SECRET = DEMO_SECRETS["NB"]


@pytest.fixture(scope="module")
def cli(tmp_path_factory):
    out = str(tmp_path_factory.mktemp("fwbuf") / "buffer_cli")
    r = subprocess.run(["g++", "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror", "-o", out,
                        os.path.join(ROOT, "firmware", "host_tests", "buffer_cli.cpp")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return out


def run(cli, script):
    r = subprocess.run([cli, "NB", SECRET.decode()], input=script, capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return r.stdout.splitlines()


def batches(lines):
    return [(int(l.split(" ", 2)[1]), json.loads(l.split(" ", 2)[2])) for l in lines if l.startswith("BATCH ") and l != "BATCH none"]


def server():
    app = create_app(demo_profile(), dict(DEMO_SECRETS), run_background=False)
    return TestClient(app), app.state.hw


def env(recs, lost=0, secret=SECRET, n="NB"):
    return {"n": n, "lost": lost, "sig": sign_backfill(secret, n, recs[0]["ec"], recs[-1]["ec"], len(recs), lost), "r": recs}


def rec(ec, seq, t, st="S", boot=1, secret=SECRET):
    return {"ec": ec, "w": make_wire(secret, n="NB", b=boot, s=seq, t_ms=int(t * 1000), k="ev", st=st, c=940, ca=st, cm=st, p=1, f="abcd")}


# ------------------------------------------------------------------------------ firmware buffer
@needs_gpp
def test_buffer_batch_is_accepted_by_the_server(cli):
    now = time.time()
    lines = run(cli, "".join(f"put {i} {int((now - 600 + i * 30) * 1000)} {'S' if i % 2 else 'R'}\n" for i in range(1, 6)) + "batch\n")
    (last, body), = batches(lines)
    assert last == 4 and len(body["r"]) == 5
    c, live = server()
    r = c.post("/api/node/backfill", json=body)
    assert r.status_code == 200 and r.json()["records"] == 5 and r.json()["acked_ec"] == 4


@needs_gpp
def test_ack_then_nothing_left_and_lost_reply_resends_harmlessly(cli):
    now = time.time()
    put = "".join(f"put {i} {int((now - 300 + i) * 1000)} S\n" for i in range(1, 4))
    (last, body), = batches(run(cli, put + "batch\n"))
    c, live = server()
    first = c.post("/api/node/backfill", json=body).json()
    again = c.post("/api/node/backfill", json=body).json()          # the reply was lost, so the node sends the same batch again
    assert first["records"] == 3 and again["accepted"] and again["records"] == 0 and again["duplicates"] == 3
    out = run(cli, put + "batch\nack 2\nbatch\nstate\n")
    assert "BATCH none" in out and out[-1] == "STATE 2 3 0"


@needs_gpp
def test_power_cut_mid_write_skips_that_record_and_counts_it(cli):
    now = time.time()
    script = f"put 1 {int((now - 90) * 1000)} S\nput 2 {int((now - 60) * 1000)} R\ncut\nput 3 {int((now - 30) * 1000)} S\nreboot\nput 4 {int((now - 10) * 1000)} R\nbatch\n"
    (last, body), = batches(run(cli, script))
    assert [r["ec"] for r in body["r"]] == [0, 1, 3] and body["lost"] == 1 and last == 3
    c, live = server()
    r = c.post("/api/node/backfill", json=body)
    assert r.status_code == 200 and r.json()["records"] == 3
    assert live.live.backfill["NB"]["lost"] == 1


@needs_gpp
def test_event_counter_survives_reboot_and_full_ring_overwrites_oldest(cli):
    now = int(time.time() * 1000) - 60000
    lines = run(cli, "".join(f"put {i} {now + i}  R\n" for i in range(200)) + "reboot\nbatch\nstate\n")
    (last, body), = batches(lines)
    assert len(body["r"]) == 20 and body["r"][0]["ec"] == 200 - 128 and body["lost"] == 200 - 128    # only the newest 128 are kept
    assert lines[-1] == "STATE -1 200 1"


# ------------------------------------------------------------------------------ server rules
def test_server_rejects_tampering_old_future_and_replays():
    c, live = server()
    now = time.time()
    good = [rec(0, 1, now - 100), rec(1, 2, now - 50)]
    bad_env = env(good)
    bad_env["lost"] = 5                                                      # envelope no longer matches its signature
    assert c.post("/api/node/backfill", json=bad_env).status_code == 403
    flipped = env(json.loads(json.dumps(good)))
    flipped["r"][0]["w"]["st"] = "R"                                         # a record altered after signing
    assert c.post("/api/node/backfill", json=flipped).json()["reason"] == "backfill_bad_signature"
    assert c.post("/api/node/backfill", json=env([rec(0, 1, now - 8 * 86400)])).json()["reason"] == "backfill_bad_time"
    assert c.post("/api/node/backfill", json=env([rec(0, 1, now + 3600)])).json()["reason"] == "backfill_bad_time"
    assert c.post("/api/node/backfill", json=env([rec(0, 1, now - 5, secret=b"wrong")])).json()["reason"] == "backfill_bad_signature"
    assert c.post("/api/node/backfill", json=env(good, n="ZZ")).json()["reason"] == "unknown_node"
    assert c.post("/api/node/backfill", json={"junk": 1}).json()["reason"] == "backfill_malformed"
    ok = c.post("/api/node/backfill", json=env(good)).json()
    assert ok["accepted"] and ok["records"] == 2
    # the same readings under a new counter are a replay, not new events
    assert c.post("/api/node/backfill", json=env([rec(5, 1, now - 100)])).json()["reason"] == "backfill_replay"
    assert len(live.live.registry.rejected) >= 6


def test_server_rejects_oversize_and_misordered_batches():
    c, _ = server()
    now = time.time()
    assert c.post("/api/node/backfill", json=env([rec(i, i + 1, now - 400 + i) for i in range(21)])).json()["reason"] == "backfill_malformed"
    assert c.post("/api/node/backfill", json=env([rec(1, 2, now - 50), rec(2, 1, now - 40)])).json()["reason"] == "backfill_order"


def test_backfill_checks_against_scada_but_never_changes_the_light():
    c, live = server()
    now = time.time()
    live.live.ingest_scada(ScadaSnapshot(t=now - 100, tank_level_ft=22.0, pump_status={"P1": False, "P2": True}, pump_flow_gpm={"P1": 0.0, "P2": 180.0}, demand_gpm=180.0, pressure_psi=26.8))
    before = live.live.state
    # SCADA said P2 (node NB) was running; the buffered, signed event says it was stopped
    r = c.post("/api/node/backfill", json=env([rec(0, 1, now - 100, st="S")])).json()
    assert r["accepted"] and r["contradictions"] == 1
    assert live.live.state == before and live.live.backfill["NB"]["contradictions"] == 1
    kinds = [e["type"] for e in live.live.log.records]
    assert "node_backfill" in kinds and "node_backfill_event" in kinds
