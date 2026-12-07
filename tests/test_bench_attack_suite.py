"""The bench harness: it only reads, times amber and red from the attack start, and records misses honestly."""
import json
from types import SimpleNamespace

import tools.bench_attack_suite as bs


class Clock:
    def __init__(self):
        self.t = 1000.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_watch_records_first_amber_and_first_red_from_the_attack_start():
    c = Clock()
    seq = iter(["green"] * 3 + ["amber"] * 4 + ["red"])
    r = bs.watch(lambda: {"trust": {"state": next(seq)}}, c.now(), now=c.now, sleep=c.sleep)
    assert r["amber"] == 3.0 and r["red"] == 7.0


def test_watch_reports_never_when_nothing_happens_and_counts_read_errors():
    c = Clock()
    r = bs.watch(lambda: {"trust": {"state": "green"}}, c.now(), now=c.now, sleep=c.sleep, limit_s=20)
    assert r["amber"] is None and r["red"] is None

    def boom():
        raise OSError("down")
    import pytest
    with pytest.raises(RuntimeError, match="cannot read"):
        bs.watch(boom, c.now(), now=c.now, sleep=c.sleep, limit_s=999)


def test_a_full_session_writes_the_file_with_a_skip_and_the_summary(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(bs, "ROOT", tmp_path)
    answers = iter(["", "", "froze it", ""] + ["skip"] * 5)           # attack 1 done, the others skipped
    states = iter(["green", "red"])
    args = SimpleNamespace(id="bench-test-1", server="x", token="t", limit=30.0)
    monkeypatch.setattr(bs.time, "sleep", lambda s: None)
    rc = bs.run(args, ask=lambda prompt: next(answers), read_state=lambda: {"trust": {"state": next(states)}})
    doc = json.loads((tmp_path / "measurements" / "bench-test-1" / "bench_attacks.json").read_text())
    assert rc == 0 and len(doc["results"]) == 1 and doc["results"][0]["id"] == "freeze_hmi" and doc["results"][0]["note"] == "froze it"
    assert doc["kind"].startswith("bench attacks, real hardware") and "| Frozen screen |" in capsys.readouterr().out


def test_the_tool_contains_no_write_or_exploit_code():
    src = open(bs.__file__).read()
    for word in ("write_register", "sendto", "socket", "scapy", "pymodbus"):
        assert word not in src
    assert bs.main(["plan"]) == 0
