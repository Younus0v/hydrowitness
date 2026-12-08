"""Run the server over HTTPS, optionally requiring a client certificate (mutual TLS).

  python -m hydrowitness.serve --host 0.0.0.0 --port 8443 --cert server.crt --key server.key [--client-ca ca.crt]

With --client-ca, every connection must present a certificate signed by that CA. That covers browsers too, so use it when the
dashboard is reached only from machines you have issued certificates to, or put it on a separate instance for the nodes.
Without --cert and --key it refuses to start on any address except localhost, so plain HTTP never reaches a network by accident.
"""
import argparse
import ssl
import sys

LOCAL = {"127.0.0.1", "::1", "localhost"}


def build_ssl_kwargs(cert, key, client_ca):
    kw = {"ssl_certfile": cert, "ssl_keyfile": key}
    if client_ca:
        kw["ssl_ca_certs"] = client_ca
        kw["ssl_cert_reqs"] = ssl.CERT_REQUIRED
    return kw


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8443)
    ap.add_argument("--cert")
    ap.add_argument("--key")
    ap.add_argument("--client-ca")
    a = ap.parse_args(argv)
    if bool(a.cert) != bool(a.key):
        print("give both --cert and --key", file=sys.stderr)
        return 2
    if a.client_ca and not a.cert:
        print("--client-ca needs --cert and --key", file=sys.stderr)
        return 2
    if not a.cert and a.host not in LOCAL:
        print(f"refusing to serve plain HTTP on {a.host}: give --cert and --key, or use --host 127.0.0.1", file=sys.stderr)
        return 2
    import uvicorn

    from hydrowitness.api import app
    kw = build_ssl_kwargs(a.cert, a.key, a.client_ca) if a.cert else {}
    uvicorn.run(app, host=a.host, port=a.port, log_level="warning", **kw)
    return 0


if __name__ == "__main__":
    sys.exit(main())
