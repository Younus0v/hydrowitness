# Security Policy

## Read-Only Operational Boundary

HydroWitness is designed strictly as an **advisory-only, read-only monitor** for water distribution pump stations:

- No API route, SCADA reader, or firmware module implements write-back commands, PLC setpoints, or actuator control.
- Built-in readers (`modbus_tcp`, `modbus_rtu_passive`, `opcua`, `historian_csv`) are read-only by construction and tested against simulated servers and captured frames.
- HydroWitness is an early-stage prototype under active validation, **not** a certified safety system. Never deploy it as the sole safeguard for live drinking-water operations or expose the server directly to the public internet without utility IT/OT controls (`docs/THREAT_MODEL.md`).

## Supported Versions

Security fixes are applied directly to the `main` branch. Every push to `main` runs automated static and dependency checks in `.github/workflows/ci.yml`:

- `ruff check .` (bug patterns and code quality)
- `bandit -q -r hydrowitness -ll` (medium/high static security analysis)
- `pip-audit -r requirements.txt` (known dependency vulnerabilities)
- Hypothesis property-based API and engine fuzzing (`tests/test_properties.py`)

## Reporting a Vulnerability

Please report suspected security defects (authentication bypass, replay acceptance, hash-chain tampering bypass, parser crash, or accidental write path) privately rather than opening a public issue:

- **Contact:** `hydrowitness@gmail.com`
- **Important:** **Never send real utility credentials, passwords, IP addresses, SCADA network diagrams, or identifiable plant security configurations.** Synthetic reproductions or unit tests are always sufficient.
- We aim to acknowledge reports within 5 business days and credit reporters (with explicit written permission) once fixed.
