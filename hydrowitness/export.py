"""Getting evidence out of HydroWitness into the tools an operator or investigator already uses.

* CEF lines (ArcSight/Splunk/most SIEMs) and RFC 5424 syslog lines from the evidence log.
* A UDP/TCP syslog alert sink.
* An incident bundle: one zip with the evidence log, its verification, the current state and a manifest of hashes,
  so a utility can hand it to a regulator, insurer or investigator and they can check nothing changed afterwards.
"""
from __future__ import annotations

import hashlib
import io
import json
import socket
import time
import zipfile
from datetime import datetime, timezone
from typing import Optional

from .evidence_log import verify_records

_SEVERITY = {"red": 9, "amber": 6, "green": 1}


def _cef_esc(v: object, header: bool = False) -> str:
    s = str(v).replace("\\", "\\\\")
    s = s.replace("|", "\\|") if header else s.replace("=", "\\=")
    return s.replace("\n", " ").replace("\r", " ")


def _severity(rec: dict) -> int:
    c = rec.get("content", {})
    for k in ("state", "to", "level"):
        if isinstance(c.get(k), str) and c[k] in _SEVERITY:
            return _SEVERITY[c[k]]
    return 3


def cef_line(rec: dict, site: str = "site") -> str:
    ext = {"rt": int(rec["ts"] * 1000), "src": rec["source"], "cs1Label": "headHash", "cs1": rec["hash"],
           "cn1Label": "seq", "cn1": rec["seq"], "msg": json.dumps(rec["content"], sort_keys=True)[:900],
           "dvchost": site}
    ext_s = " ".join(f"{k}={_cef_esc(v)}" for k, v in ext.items())
    return "CEF:0|StaticHeadLabs|HydroWitness|1|{}|{}|{}|{}".format(
        _cef_esc(rec["type"], True), _cef_esc(rec["type"], True), _severity(rec), ext_s)


def cef_export(records: list[dict], site: str = "site") -> str:
    return "".join(cef_line(r, site) + "\n" for r in records)


def syslog_line(rec: dict, host: str = "hydrowitness", app: str = "hydrowitness") -> str:
    """RFC 5424, facility 13 (log audit), severity from the trust state."""
    sev = {9: 2, 6: 4, 1: 6}.get(_severity(rec), 6)
    pri = 13 * 8 + sev
    ts = datetime.fromtimestamp(rec["ts"], timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    sd = f'[hw seq="{rec["seq"]}" hash="{rec["hash"]}"]'
    msg = f'{rec["source"]} {rec["type"]} {json.dumps(rec["content"], sort_keys=True)}'[:1000]
    return f"<{pri}>1 {ts} {host} {app} - {_cef_esc(rec['type'], True)} {sd} {msg}"


class SyslogSink:
    """Alert sink: sends each alert as a syslog line to host:port (UDP by default). Returns False on failure so the
    alert outbox retries it, the same contract as the ntfy sink."""

    def __init__(self, host: str, port: int = 514, tcp: bool = False, timeout: float = 2.0):
        self.host, self.port, self.tcp, self.timeout = host, port, tcp, timeout

    def __call__(self, alert: dict) -> bool:
        line = (f"<{13 * 8 + 2}>1 {datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')} hydrowitness hydrowitness - ALERT - "
                f"{json.dumps(alert, sort_keys=True, default=str)[:1000]}\n").encode()
        try:
            if self.tcp:
                with socket.create_connection((self.host, self.port), timeout=self.timeout) as s:
                    s.sendall(line)
            else:
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                    s.settimeout(self.timeout)
                    s.sendto(line, (self.host, self.port))
            return True
        except OSError:
            return False


def incident_bundle(records: list[dict], state: dict, *, site: str = "site", anchors: Optional[list[dict]] = None,
                    now: Optional[float] = None) -> bytes:
    now = time.time() if now is None else now
    ok, bad, msg = verify_records(records)
    files = {
        "evidence.jsonl": "".join(json.dumps(r, sort_keys=True) + "\n" for r in records),
        "evidence.cef": cef_export(records, site),
        "state.json": json.dumps(state, sort_keys=True, indent=2, default=str),
        "verification.txt": (f"records: {len(records)}\nhead hash: {records[-1]['hash'] if records else '0' * 64}\n"
                             f"chain intact: {ok}\n{msg}\n"),
    }
    if anchors is not None:
        files["anchors.jsonl"] = "".join(json.dumps(a, sort_keys=True) + "\n" for a in anchors)
    manifest = {"site": site, "created": datetime.fromtimestamp(now, timezone.utc).isoformat(),
                "files": {n: hashlib.sha256(c.encode()).hexdigest() for n, c in files.items()},
                "note": ("Check each file against its hash, then run: python tools/check_anchors.py evidence.jsonl anchors.jsonl. "
                         "This bundle is advisory evidence from a student prototype, not a certified record.")}
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n, c in files.items():
            z.writestr(n, c)
        z.writestr("MANIFEST.json", json.dumps(manifest, sort_keys=True, indent=2))
    return buf.getvalue()
