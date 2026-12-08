# Encrypting the connection and managing node keys

What exists, what is tested, and what only you can do.

## 1. HTTPS (and optional mutual TLS) for the server
```
python tools/make_tls_certs.py --out certs --host 192.168.50.10 --node NA --node NB
python -m hydrowitness.serve --host 0.0.0.0 --port 8443 --cert certs/server.crt --key certs/server.key [--client-ca certs/ca.crt]
```
* `serve` refuses to run plain HTTP on any address except localhost.
* With `--client-ca`, every connection must present a certificate from your CA. That includes browsers: use it when the dashboard
  is opened only from machines you have given a certificate, or run a second instance for the nodes.
* Keep `ca.key` offline after you have made the certificates. Server and node certificates last a year; run the tool again with
  `--reuse-ca` to renew.

## 2. Node side
In `config.h` set `USE_TLS 1` and `SERVER_URL "https://..."`; put `SERVER_CA_PEM` in `secrets.h`. For mutual TLS also set `USE_MTLS 1`
and put the node's `NODE_CERT_PEM` / `NODE_KEY_PEM` in `secrets.h`. The node needs the right time to check certificate dates, which it
already gets from NTP (or from the server's signed time).

## 3. Node secrets: new, rotate, revoke
```
python tools/node_keys.py new    NB --file secrets.json
python tools/node_keys.py rotate NB --file secrets.json --grace-hours 24
python tools/node_keys.py revoke NB --file secrets.json
```
Rotation: re-flash the node with the new secret; until the grace period ends the server accepts both. Revocation: restart the server,
or call `POST /api/admin/node/NB/revoke` (admin role) to act at once and log it as evidence. Old flat secrets files keep working.

## What is tested, and what is not
Tested on a computer: real certificates, a real HTTPS server on localhost, a real mutual-TLS handshake that refuses a missing client
certificate and one from a different CA, node messages over HTTPS, rotation grace period, revocation, the key tool, and that the
firmware sketch still type-checks with TLS and mutual TLS switched on.

**Not tested (needs you or hardware):**
* The ESP32's TLS stack talking to this server (needs a board; memory use with TLS is unmeasured).
* Anything about a real certificate authority, certificate revocation lists, or hardware key storage.
* The node secret and (with mutual TLS) the node's private key sit in the node's flash. Without flash encryption an attacker who holds
  the board can read them. Flash encryption and secure boot are irreversible eFuse steps: see `docs/SECURE_BOOT_FLASH_ENCRYPTION.md`
  and do them yourself on a board you can afford to lose.
* A plain-HTTP node on a private network stays the tested default.
