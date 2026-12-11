# Contributing to HydroWitness

Thank you for your interest in HydroWitness. We welcome bug reports, hydraulic or cybersecurity reviews, documentation improvements, and pull requests from water operators, researchers, and engineers.

## Reporting bugs or limitations

- Open an issue at `https://github.com/Younus0v/hydrowitness/issues` with a minimal reproduction or log snippet.
- If you identify an unmodeled hydraulic assumption, security gap, or edge case, we record it transparently in `docs/LIMITATIONS.md` alongside the reviewer's preferred attribution (named or anonymous).
- For sensitive security vulnerabilities, please email `hydrowitness@gmail.com` before opening a public issue.

## Safety and scope rules

HydroWitness is **strictly read-only toward water plant equipment**:

- Never add code paths that send commands, setpoints, or write operations to any PLC, RTU, SCADA server, pump, or valve.
- Never claim real-plant or real-pump validation unless backed by committed recordings under `measurements/` processed by `training/measure.py report`.
- Never commit site credentials, Wi-Fi passwords, node secrets (`firmware/witness_node/secrets.h`), or personal contact data (`docs/industry/OUTREACH_LOG.csv` must stay anonymized).

## Development workflow

1. Fork the repository and create a branch off `main`.
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the verification suite before opening a pull request:
   ```bash
   python3 tools/verify_all.py
   ruff check .
   ```
4. If you change website sources (`tools/site_src/` or `tools/build_site.py`), rebuild the static site and verify zero drift:
   ```bash
   python3 tools/build_site.py
   python3 tools/build_site.py --check
   ```
5. Every pull request must pass all CI jobs (Linux Python 3.11 & 3.13, Windows, macOS, and static/dependency security checks).
