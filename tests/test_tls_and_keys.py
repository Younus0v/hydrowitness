"""TLS, mutual TLS and the node key lifecycle (audit items 6 and 7a).

Real certificates are made with tools/make_tls_certs.py, a real HTTPS server is started on localhost, and a real handshake is made
with and without a client certificate. NOT shown here: the ESP32's TLS stack talking to this server (it needs the board; the node
side is compile-checked only), nor certificate handling on real devices.
"""
import json
import os
import socket
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

import pytest
import uvicorn

ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import make_tls_certs  # noqa: E402
import node_keys  # noqa: E402
from hydrowitness import serve  # noqa: E402
from hydrowitness.api import create_app  # noqa: E402
from hydrowitness.demo import DEMO_SECRETS, demo_profile  # noqa: E402
from hydrowitness.security.nodesig import NodeKeys, NodeRegistry, make_wire, parse_key_file  # noqa: E402

NOW = 1_800_000_000.0


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def certs(tmp_path_factory):
    d = str(tmp_path_factory.mktemp("certs"))
    make_tls_certs.make(d, ["127.0.0.1", "localhost"], ["NB"])
    return d


def run_server(certs, mtls):
    app = create_app(demo_profile(), dict(DEMO_SECRETS), token="t0ken-for-test", run_background=False)
    port = free_port()
    kw = serve.build_ssl_kwargs(os.path.join(certs, "server.crt"), os.path.join(certs, "server.key"), os.path.join(certs, "ca.crt") if mtls else None)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error", **kw))
    t = threading.Thread(target=srv.run, daemon=True)
    t.start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.1)
    assert srv.started
    return srv, t, port


def ctx(certs, client=None):
    c = ssl.create_default_context(cafile=os.path.join(certs, "ca.crt"))
    if client:
        c.load_cert_chain(os.path.join(certs, client + ".crt"), os.path.join(certs, client + ".key"))
    return c


def get(port, c, path="/api/health"):
    with urllib.request.urlopen(f"https://127.0.0.1:{port}{path}", context=c, timeout=5) as r:
        return r.status


def test_https_works_and_an_unknown_ca_is_refused(certs):
    srv, t, port = run_server(certs, mtls=False)
    try:
        assert get(port, ctx(certs)) == 200
        with pytest.raises(urllib.error.URLError):
            get(port, ssl.create_default_context())                      # does not trust our private CA
    finally:
        srv.should_exit = True
        t.join(5)


def test_node_message_over_https_is_accepted(certs):
    srv, t, port = run_server(certs, mtls=False)
    try:
        w = make_wire(DEMO_SECRETS["NB"], n="NB", b=1, s=1, t_ms=int(time.time() * 1000), k="hb", st="S", c=950, ca="S", cm="S", p=1, f="a1b2c3d4")
        req = urllib.request.Request(f"https://127.0.0.1:{port}/api/node", data=json.dumps(w).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, context=ctx(certs), timeout=5) as r:
            assert r.status == 200
    finally:
        srv.should_exit = True
        t.join(5)


def test_mutual_tls_requires_a_certificate_from_our_ca(certs, tmp_path):
    srv, t, port = run_server(certs, mtls=True)
    try:
        assert get(port, ctx(certs, "NB")) == 200
        with pytest.raises((urllib.error.URLError, ssl.SSLError, ConnectionError, OSError)):
            get(port, ctx(certs))                                        # no client certificate
        other = str(tmp_path / "other")
        make_tls_certs.make(other, ["127.0.0.1"], ["NB"])                 # a client certificate from a different CA
        c = ssl.create_default_context(cafile=os.path.join(certs, "ca.crt"))
        c.load_cert_chain(os.path.join(other, "NB.crt"), os.path.join(other, "NB.key"))
        with pytest.raises((urllib.error.URLError, ssl.SSLError, ConnectionError, OSError)):
            get(port, c)
    finally:
        srv.should_exit = True
        t.join(5)


def test_private_keys_are_owner_only(certs):
    if os.name == "nt":
        pytest.skip("optional: file permission bits are not meaningful on Windows")
    for f in ("ca.key", "server.key", "NB.key"):
        assert os.stat(os.path.join(certs, f)).st_mode & 0o077 == 0


def test_serve_refuses_plain_http_on_a_network_address():
    assert serve.main(["--host", "0.0.0.0"]) == 2
    assert serve.main(["--cert", "x"]) == 2
    assert serve.main(["--client-ca", "x"]) == 2


# ------------------------------------------------------------------------------ key lifecycle
def wire(secret, s=1, t=NOW, n="NB"):
    return make_wire(secret, n=n, b=1, s=s, t_ms=int(t * 1000), k="hb", st="R", c=900, ca="R", cm="R", p=1, f="abcd")


def test_rotation_accepts_old_secret_only_during_the_grace_period():
    old, new = b"old-secret", b"new-secret"
    keys = NodeKeys({"NB": new}, previous={"NB": (old, NOW + 3600)})
    reg = NodeRegistry(keys)
    assert reg.accept(wire(new, 1), NOW)[0]
    assert reg.accept(wire(old, 2, NOW + 10), NOW + 10)[0]                # a node not yet updated still works
    late = NOW + 7200
    assert reg.accept(wire(old, 3, late), late)[1] == "bad_signature"      # grace over
    assert reg.accept(wire(new, 4, late), late)[0]


def test_revoked_node_is_refused_everywhere():
    reg = NodeRegistry(NodeKeys({"NB": b"k"}, revoked={"NB"}))
    assert reg.accept(wire(b"k"), NOW)[1] == "revoked_node"
    assert reg.candidates("NB", NOW) == []


def test_revoke_endpoint_needs_admin_and_takes_effect_at_once():
    from fastapi.testclient import TestClient
    app = create_app(demo_profile(), dict(DEMO_SECRETS), token="t0ken-for-test", run_background=False)
    c = TestClient(app)
    w = make_wire(DEMO_SECRETS["NB"], n="NB", b=1, s=1, t_ms=int(time.time() * 1000), k="hb", st="S", c=950, ca="S", cm="S", p=1, f="a1b2c3d4")
    assert c.post("/api/node", json=w).status_code == 200
    assert c.post("/api/admin/node/NB/revoke").status_code in (401, 403)
    assert c.post("/api/admin/node/NB/revoke", headers={"Authorization": "Bearer t0ken-for-test"}).status_code == 200
    w2 = make_wire(DEMO_SECRETS["NB"], n="NB", b=1, s=2, t_ms=int(time.time() * 1000), k="hb", st="S", c=950, ca="S", cm="S", p=1, f="a1b2c3d4")
    assert c.post("/api/node", json=w2).status_code == 403
    assert c.get("/api/time", params={"n": "NB", "nonce": "abcdef0123"}).status_code == 403
    assert c.post("/api/admin/node/ZZ/revoke", headers={"Authorization": "Bearer t0ken-for-test"}).status_code == 404


def test_node_keys_tool_new_rotate_revoke(tmp_path, capsys):
    f = str(tmp_path / "secrets.json")
    assert node_keys.main(["new", "NB", "--file", f]) == 0
    first = json.load(open(f))["NB"]
    assert len(first) == 64 and "NODE_SECRET_HEX" in capsys.readouterr().out
    assert node_keys.main(["new", "NB", "--file", f]) == 1                 # never overwrites
    assert node_keys.main(["rotate", "NB", "--file", f, "--grace-hours", "2"]) == 0
    keys = parse_key_file(json.load(open(f)))
    assert keys["NB"] != bytes.fromhex(first) and keys.previous["NB"][0] == bytes.fromhex(first)
    assert node_keys.main(["revoke", "NB", "--file", f]) == 0
    assert "NB" in parse_key_file(json.load(open(f))).revoked
    assert node_keys.main(["revoke", "NB", "--file", f, "--restore"]) == 0
    assert "NB" not in parse_key_file(json.load(open(f))).revoked
    assert node_keys.main(["list", "--file", f]) == 0


def test_old_flat_secrets_files_still_load():
    k = parse_key_file({"NA": "00" * 32, "NB": "demo-text-secret"})
    assert k["NA"] == bytes(32) and k["NB"] == b"demo-text-secret" and not k.previous and not k.revoked


def test_firmware_sketch_still_passes_the_syntax_check_with_mutual_tls_on(tmp_path):
    import shutil
    if shutil.which("g++") is None:
        pytest.skip("optional: needs g++")
    for f in os.listdir(os.path.join(ROOT, "firmware", "witness_node")):
        if f != "secrets.h":
            shutil.copy(os.path.join(ROOT, "firmware", "witness_node", f), tmp_path / f)
    cfg = (tmp_path / "config.h").read_text().replace("#define USE_TLS            0", "#define USE_TLS            1").replace("#define USE_MTLS           0", "#define USE_MTLS           1")
    (tmp_path / "config.h").write_text(cfg)
    shutil.copy(os.path.join(ROOT, "firmware", "host_tests", "stubs", "secrets.h"), tmp_path / "secrets.h")
    stubs = os.path.join(ROOT, "firmware", "host_tests", "stubs")
    r = subprocess.run(["g++", "-std=gnu++20", "-fsyntax-only", "-Wall", "-Wextra", "-Wformat=2", "-Werror", "-isystem", stubs,
                        "-I", str(tmp_path), "-x", "c++", str(tmp_path / "witness_node.ino")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
