# Compliance mapping (what HydroWitness supports, and what it does not)

HydroWitness is a student prototype. It is **not certified or assessed** against any standard, and nothing here
claims compliance. This page says which parts of well-known guidance its features line up with, so a utility can
see where it might help and where it does nothing.

**How far this was checked.** Only the existence, title and date of the two documents below were confirmed (NIST
SP 800-82 Rev. 3, "Guide to Operational Technology (OT) Security", September 2023; NIST Cybersecurity Framework
2.0, February 2024). Their text was **not** read control by control for this page, so no control numbers are cited.
Anyone who relies on this mapping should read the current document and confirm each row. Marked rows say
**unverified** where the match is our reading, not an assessor's.

## NIST Cybersecurity Framework 2.0, by function

| Function | What HydroWitness provides | What it does not do |
|---|---|---|
| Govern | Written threat model, limitations and validation matrix (`docs/`) | No policy, roles or risk process for the utility; that is the utility's |
| Identify | Per-site profile of pumps, tank and pipes; named node identities | No asset discovery, no inventory of the plant network |
| Protect | Read-only design (never sends commands); signed node messages with replay and clock-skew checks; named accounts with viewer, operator and admin roles; lockout after repeated wrong tokens; rate limits on the node endpoints | No encryption on the wire by itself (run behind TLS); no hardened device (secure boot, flash encryption are documented steps, not done); no network segmentation |
| Detect | Seven consistency rules comparing SCADA, operator readings and the independent Witness Node; hash-chained evidence log; anchoring of the log head to a second place; trust state green/amber/red | Detects disagreement, not every attack; a careful forgery is only red with a person in the loop (see `LIMITATIONS.md`) |
| Respond | Lockout Playbook, private alerts with a retry queue, Syslog alert sink, CEF export, incident bundle with a hash manifest | No automatic containment, by design |
| Recover | Time-to-Trouble clock to plan manual operation; evidence for after-action review | No backup or restore of the plant |

## NIST SP 800-82 Rev. 3 (OT security), themes

Rev. 3 covers OT risk management, architecture, and applying security controls to OT. Rows below are by theme,
**unverified** against the document's own wording:

| Theme | Relevance |
|---|---|
| Monitoring and logging | Evidence log, CEF and syslog export, anchors. These feed a utility's own monitoring; HydroWitness is not a SIEM |
| Independent verification of process data | The Witness Node is a second source that does not pass through the PLC or SCADA |
| Network architecture | HydroWitness reads only and sends nothing to the plant; placement and segmentation are the utility's job |
| Access control | Named accounts and roles exist; there is no integration with a utility's directory or multi-factor sign-in |
| Incident response | Playbook and incident bundle support a response; they are not a response plan |

## What this table cannot say

* It says nothing about the **America's Water Infrastructure Act** risk-and-resilience requirements, EPA
  cybersecurity assessments, state rules, or AWWA guidance. We have not mapped to them. A utility's compliance
  person should decide whether and how HydroWitness fits.
* No third party has tested the security of the code. The CI runs a linter, a static scanner (bandit) and a
  dependency vulnerability audit; those find some mistakes, not all.
* Items still needing a human or hardware: TLS certificates, node provisioning and key rotation on real devices,
  flash encryption and secure boot (one-way and irreversible, see `docs/HARDWARE_STAGE.md`).
