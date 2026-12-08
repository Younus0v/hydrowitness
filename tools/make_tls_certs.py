"""Make a private certificate authority, a server certificate and (optionally) one client certificate per Witness Node.

  python tools/make_tls_certs.py --out certs --host 192.168.50.10 --host hydrowitness.local --node NB --node NA

Writes: ca.crt (give this to the nodes and browsers), server.crt + server.key, and for each --node <id>.crt + <id>.key.
Private keys are written readable by their owner only. The CA key (ca.key) is what can mint new certificates: after you have made
everything you need, move it offline (a USB stick in a drawer). Server and node certificates last one year by default; renew by
running this again with the same CA (--reuse-ca). Not done here: trust in a public CA, hardware key storage, revocation lists.
"""
import argparse
import datetime as dt
import ipaddress
import os
import sys

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID


def _write(path, data, private=False):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600 if private else 0o644)
    with os.fdopen(fd, "wb") as f:
        f.write(data)


def _key_pem(k):
    return k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())


def _name(cn):
    return x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "HydroWitness site"), x509.NameAttribute(NameOID.COMMON_NAME, cn)])


def _san(hosts):
    out = []
    for h in hosts:
        try:
            out.append(x509.IPAddress(ipaddress.ip_address(h)))
        except ValueError:
            out.append(x509.DNSName(h))
    return x509.SubjectAlternativeName(out)


def _issue(cn, pub, ca_key, ca_cert, days, usage, san=None):
    now = dt.datetime.now(dt.timezone.utc)
    b = (x509.CertificateBuilder().subject_name(_name(cn)).issuer_name(ca_cert.subject).public_key(pub)
         .serial_number(x509.random_serial_number()).not_valid_before(now - dt.timedelta(minutes=5))
         .not_valid_after(now + dt.timedelta(days=days))
         .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
         .add_extension(x509.ExtendedKeyUsage([usage]), critical=False)
         .add_extension(x509.SubjectKeyIdentifier.from_public_key(pub), critical=False)
         .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_cert.public_key()), critical=False))
    if san:
        b = b.add_extension(san, critical=False)
    return b.sign(ca_key, hashes.SHA256())


def make(out, hosts, nodes, days=365, reuse_ca=False):
    os.makedirs(out, exist_ok=True)
    now = dt.datetime.now(dt.timezone.utc)
    ca_key_path, ca_crt_path = os.path.join(out, "ca.key"), os.path.join(out, "ca.crt")
    if reuse_ca:
        ca_key = serialization.load_pem_private_key(open(ca_key_path, "rb").read(), None)
        ca_cert = x509.load_pem_x509_certificate(open(ca_crt_path, "rb").read())
    else:
        ca_key = ec.generate_private_key(ec.SECP256R1())
        ca_cert = (x509.CertificateBuilder().subject_name(_name("HydroWitness private CA")).issuer_name(_name("HydroWitness private CA"))
                   .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(now - dt.timedelta(minutes=5)).not_valid_after(now + dt.timedelta(days=3650))
                   .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
                   .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
                   .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
                   .sign(ca_key, hashes.SHA256()))
        _write(ca_key_path, _key_pem(ca_key), private=True)
        _write(ca_crt_path, ca_cert.public_bytes(serialization.Encoding.PEM))
    sk = ec.generate_private_key(ec.SECP256R1())
    sc = _issue(hosts[0], sk.public_key(), ca_key, ca_cert, days, ExtendedKeyUsageOID.SERVER_AUTH, _san(hosts))
    _write(os.path.join(out, "server.key"), _key_pem(sk), private=True)
    _write(os.path.join(out, "server.crt"), sc.public_bytes(serialization.Encoding.PEM))
    for n in nodes:
        k = ec.generate_private_key(ec.SECP256R1())
        c = _issue(n, k.public_key(), ca_key, ca_cert, days, ExtendedKeyUsageOID.CLIENT_AUTH)
        _write(os.path.join(out, f"{n}.key"), _key_pem(k), private=True)
        _write(os.path.join(out, f"{n}.crt"), c.public_bytes(serialization.Encoding.PEM))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="certs")
    ap.add_argument("--host", action="append", required=True, help="a name or IP address the server is reached by (repeatable)")
    ap.add_argument("--node", action="append", default=[], help="make a client certificate for this node id (repeatable)")
    ap.add_argument("--days", type=int, default=365)
    ap.add_argument("--reuse-ca", action="store_true")
    a = ap.parse_args(argv)
    make(a.out, a.host, a.node, a.days, a.reuse_ca)
    print(f"Written to {a.out}/. Next: run the server with  python -m hydrowitness.serve --cert {a.out}/server.crt --key {a.out}/server.key")
    return 0


if __name__ == "__main__":
    sys.exit(main())
