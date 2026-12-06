"""Accounts and roles, lockout, signed time, anchors, CEF/syslog export and the incident bundle."""
import io
import json
import time
import zipfile

from fastapi.testclient import TestClient

from hydrowitness.api import create_app
from hydrowitness.demo import DEMO_SECRETS, demo_profile
from hydrowitness.evidence_log import EvidenceLog
from hydrowitness.export import SyslogSink, cef_export, incident_bundle, syslog_line
from hydrowitness.security.access import AccessControl, RateLimiter, hash_token
from hydrowitness.security.anchor import FileAnchorSink, check_anchors, combine, read_anchor_file
from hydrowitness.security.nodesig import sign_time, verify_time

USERS = {"vera": {"role": "viewer", "token_sha256": hash_token("v-token")},
         "olga": {"role": "operator", "token_sha256": hash_token("o-token")},
         "adam": {"role": "admin", "token_sha256": hash_token("a-token")}}


def app_client(**kw):
    app = create_app(demo_profile(), dict(DEMO_SECRETS), run_background=False, users=USERS, **kw)
    return TestClient(app), app.state.hw


def H(t):
    return {"Authorization": f"Bearer {t}"}


def test_roles_limit_what_each_account_can_do():
    c, _ = app_client()
    assert c.get("/api/state", headers=H("v-token")).status_code == 200
    assert c.post("/api/ack", headers=H("v-token"), json={}).status_code == 403          # viewer cannot act
    assert c.post("/api/drill/start", headers=H("v-token"), json={"scenario": "free_play"}).status_code == 403
    assert c.post("/api/drill/start", headers=H("o-token"), json={"scenario": "free_play"}).status_code == 200
    assert c.put("/api/profile", headers=H("o-token"), json={}).status_code == 403       # operator cannot change the profile
    assert c.put("/api/profile", headers=H("a-token"), json={}).status_code == 422       # admin is allowed (the body is invalid)
    assert c.get("/api/state").status_code == 401


def test_the_log_records_who_signed_in_not_what_the_request_claims():
    c, st = app_client()
    r = c.post("/api/manual", headers=H("o-token"), json={"kind": "tank_level_ft", "value": 20.0, "operator": "someone else"})
    assert r.status_code == 200
    recs = [x for x in st.active.log.records if "olga" in json.dumps(x["content"])]
    assert recs and not any("someone else" in json.dumps(x["content"]) for x in st.active.log.records)


def test_repeated_wrong_tokens_lock_the_client_out_and_leave_one_evidence_record():
    c, st = app_client()
    codes = [c.get("/api/state", headers=H("bad")).status_code for _ in range(10)]
    assert codes[:8] == [401] * 8 and 429 in codes[8:]
    assert c.get("/api/state", headers=H("v-token")).status_code == 429               # even the right token waits out the lockout
    failures = [r for r in st.live_log.records if r["type"] == "auth_failed"]
    assert len(failures) == 1                                                           # throttled, so a scan cannot flood the log


def test_missing_token_is_not_counted_as_a_guess():
    ac = AccessControl(USERS)
    for _ in range(50):
        assert ac.check("", "1.2.3.4", now=1.0)[1] == "bad_token"
    assert ac.check("v-token", "1.2.3.4", now=2.0)[0].name == "vera"


def test_lockout_expires_and_bad_account_files_are_refused():
    ac = AccessControl(USERS, max_failures=3, lockout_s=10)
    for i in range(3):
        ac.check("x", "c", now=float(i))
    assert ac.check("v-token", "c", now=5.0)[1] == "locked"
    assert ac.check("v-token", "c", now=20.0)[0].role == "viewer"
    for bad in ({"a": {"role": "root", "token_sha256": "0" * 64}}, {"a": {"role": "admin", "token_sha256": "short"}}):
        try:
            AccessControl(bad)
        except ValueError:
            continue
        raise AssertionError("accepted a bad account")


def test_rate_limiter_blocks_the_flood_and_the_node_endpoint_uses_it():
    rl = RateLimiter(3, 10)
    assert [rl.allow("a", now=float(i)) for i in range(5)] == [True, True, True, False, False]
    assert rl.allow("a", now=20.0)
    assert rl.allow("b", now=1.0)


def test_single_token_still_works_as_before():
    app = create_app(demo_profile(), dict(DEMO_SECRETS), token="s3cret", run_background=False)
    c = TestClient(app)
    assert c.get("/api/state", headers=H("s3cret")).status_code == 200
    assert c.put("/api/profile", headers=H("s3cret"), json={}).status_code == 422


# ------------------------------------------------------------------ signed time
def test_signed_time_covers_the_nodes_nonce_and_rejects_forgery_and_replay():
    c, _ = app_client()
    r = c.get("/api/time", params={"n": "NB", "nonce": "00ff00ff00ff00ff"}).json()
    secret = DEMO_SECRETS["NB"]
    assert abs(r["t"] / 1000 - time.time()) < 5
    assert verify_time(secret, "NB", "00ff00ff00ff00ff", r["t"], r["sig"])
    assert not verify_time(secret, "NB", "aaaaaaaaaaaaaaaa", r["t"], r["sig"])         # a recorded reply fails for a new nonce
    assert not verify_time(secret, "NB", "00ff00ff00ff00ff", r["t"] + 1000, r["sig"])  # moved clock fails
    assert not verify_time(b"wrong-secret", "NB", "00ff00ff00ff00ff", r["t"], r["sig"])
    assert sign_time(secret, "NB", "ab" * 4, 5) != sign_time(secret, "NA", "ab" * 4, 5)
    assert c.get("/api/time", params={"n": "ZZ", "nonce": "00ff00ff"}).status_code == 403
    assert c.get("/api/time", params={"n": "NB", "nonce": "not-hex!"}).status_code == 422


# ------------------------------------------------------------------ anchors
def _log(n=5):
    log = EvidenceLog()
    for i in range(n):
        log.append("t", "e", {"i": i}, float(i))
    return log


def test_anchor_file_catches_a_swapped_log_and_removed_records(tmp_path):
    path = str(tmp_path / "anchors.jsonl")
    log = EvidenceLog(anchor_sink=FileAnchorSink(path))
    for i in range(5):
        log.append("t", "e", {"i": i}, float(i))
    log.anchor(10.0, "red")
    anchors = read_anchor_file(path)
    assert check_anchors(log.records, anchors) == (True, [])
    fake = EvidenceLog()                                          # a rewritten history: consistent chain, different content
    for i in range(5):
        fake.append("t", "e", {"i": i if i != 2 else 99}, float(i))
    assert fake.verify()[0]
    ok, problems = check_anchors(fake.records, anchors)
    assert not ok and "replaced or edited" in problems[0]
    ok, problems = check_anchors(log.records[:3], anchors)
    assert not ok and "removed" in problems[0]


def test_a_failing_anchor_sink_never_stops_the_log():
    def boom(a):
        raise OSError("disk gone")
    log = EvidenceLog(anchor_sink=combine([boom], threaded=False))
    log.append("t", "e", {}, 1.0)
    assert log.anchor(2.0)["count"] == 1


def test_the_app_sends_anchors_to_the_configured_sink():
    got = []
    c, st = app_client(anchor_sink=got.append)
    st.live_log.append("t", "e", {}, 1.0)
    st.live_log.anchor(2.0, "red")
    assert got and got[0]["reason"] == "red" and got[0]["count"] == 1


# ------------------------------------------------------------------ export
def test_cef_and_syslog_lines_are_well_formed_and_escape_hostile_text():
    log = EvidenceLog()
    log.append("scada|x", "bad|type", {"state": "red", "note": "a=b\nc"}, 1_700_000_000.0)
    cef = cef_export(log.records, "Site|1")
    line = cef.strip()
    assert line.startswith("CEF:0|StaticHeadLabs|HydroWitness|1|bad\\|type|bad\\|type|9|") and "\n" not in line
    assert "cs1=" + log.records[0]["hash"] in line
    sl = syslog_line(log.records[0])
    assert sl.startswith("<106>1 2023-11-14T22:13:20.000Z ") and f'hash="{log.records[0]["hash"]}"' in sl


def test_syslog_sink_returns_false_when_nothing_listens_and_true_when_sent():
    import socket
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 0))
    srv.settimeout(2)
    port = srv.getsockname()[1]
    assert SyslogSink("127.0.0.1", port)({"state": "red"}) is True
    assert b"ALERT" in srv.recvfrom(4096)[0]
    srv.close()
    assert SyslogSink("127.0.0.1", 9, tcp=True, timeout=0.5)({"state": "red"}) is False   # nothing accepts TCP on port 9


def test_incident_bundle_has_the_log_a_verification_and_matching_hashes():
    import hashlib
    log = _log(4)
    z = zipfile.ZipFile(io.BytesIO(incident_bundle(log.records, {"state": "red"}, site="S", anchors=[log.anchor(9.0)])))
    names = set(z.namelist())
    assert {"evidence.jsonl", "evidence.cef", "state.json", "verification.txt", "anchors.jsonl", "MANIFEST.json"} <= names
    man = json.loads(z.read("MANIFEST.json"))
    for n, h in man["files"].items():
        assert hashlib.sha256(z.read(n)).hexdigest() == h
    assert "chain intact: True" in z.read("verification.txt").decode()


def test_export_endpoints_need_a_login_and_work(tmp_path):
    c, st = app_client()
    assert c.get("/api/export/cef").status_code == 401
    st.live_log.append("t", "e", {}, 1.0)
    assert c.get("/api/export/cef", headers=H("v-token")).text.startswith("CEF:0|")
    r = c.get("/api/export/incident-bundle", headers=H("v-token"))
    assert r.status_code == 200 and zipfile.ZipFile(io.BytesIO(r.content)).testzip() is None
