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
| Protect | Read-only design (never sends commands); signed node messages with replay and clock-skew checks; named accounts with viewer, operator and admin roles; lockout after repeated wrong tokens; rate limits on the node endpoints | HTTPS and mutual TLS are built and tested on a computer (`docs/TLS_AND_KEYS.md`) but not on a real ESP32; no hardened device (secure boot, flash encryption are documented steps, not done); no network segmentation |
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

## MITRE ATT&CK for ICS: what HydroWitness is built to notice

Technique names and IDs below were read from the live matrix (attack.mitre.org/matrices/ics/, fetched Dec 8 2026; the matrix was
renumbered recently, so older write-ups show different IDs, for example T0856 is now T1692.002). **The match to HydroWitness is our own
reading, not MITRE's and not an assessor's.** "Notices" means the trust light can go amber or red; it never means prevents.

| Technique (ID) | What it looks like at a pump station | HydroWitness | Notes |
|---|---|---|---|
| Unauthorized Message: Reporting Message (T1692.002) | A forged "pump running" status sent to SCADA | Notices when the node and flow/level disagree with the claim | The core case; tested in the simulator (`results/` attack suite), not on a real plant |
| Manipulation of View (T0832) | The screen shows normal while the process is not | Notices through the independent node and the hydraulic checks | Frozen-screen drill included |
| Loss of View (T0829) / Denial of View (T0815) | Operators lose their readings | Shows amber when its own sources go quiet; the Time-to-Trouble clock still runs | Does not restore the view |
| Unauthorized Message: Command Message (T1692.001), Modify Parameter (T0836) | A pump forced on or off | Notices if the pump state or tank trend contradicts the command log | A careful forgery needs a person to confirm (limitation) |
| Block Operational Technology Message: Reporting Message (T1691.002) / Alarm Suppression (T0878) | Alarms or status stop reaching operators | Amber when SCADA data goes stale while the node still reports | Not an alarm system itself |
| Block Communications: Wi-Fi (T1695.003) / Denial of Service (T0814) | Jamming or flooding the node's link | Amber, never green; buffered events are sent afterwards and checked | Wi-Fi jamming cannot be prevented here |
| Modify Firmware (T1693) on the node | Altered node firmware that always says "stopped" | Not detected: the reported firmware hash is self-reported | Production units enable hardware secure boot & flash encryption (planned for commercial PCB) |
| Valid Accounts (T0859) / Hardcoded Credentials (T1694.002) | Stolen dashboard token or node secret | Named roles, lockout, per-node secrets, rotation and revocation (`docs/TLS_AND_KEYS.md`) | The node secret sits in unencrypted flash until the chip is hardened |
| Adversary-in-the-Middle (T0830) / Network Sniffing (T0842) | Watching or altering traffic | Per-message signatures; HTTPS and mutual TLS available | Not run on a real ESP32 |
| Indicator Removal on Host (T0872) | Deleting or editing the log | Hash chain plus external anchoring and `tools/check_anchors.py` | Needs an anchor destination the attacker cannot reach |
| Loss of Control (T0827), Loss of Safety (T0880), Damage to Property (T0879) | Consequences | Not detected or prevented; the Time-to-Trouble clock only helps people react | |

## IEC 62443 (industrial automation security), at the level of ideas

**Unverified, and the standard was not read.** IEC 62443 is a paid standard we do not have. We only say, from public summaries, that it is
organised around zones and conduits, security levels, and requirements on components and on the supplier's development process.
HydroWitness fits the "conduit that only observes" idea (it never writes to the plant) and has a written development process in
`docs/` and CI, but it has **not** been assessed, makes no security-level claim, and has no supplier certification. Do not state an IEC
62443 level for it anywhere.

## CISA / EPA / FBI "Top Cyber Actions for Securing Water Systems" (Feb 2024)

The eight actions below were read from the EPA fact sheet (epa.gov/system/files/documents/2024-02/top8factsheet.pdf, retrieved Dec 2026).
**The "HydroWitness" column is our own reading.** The honest result: HydroWitness addresses almost none of these eight. They are basic cyber
hygiene a utility must do first, and the product should be sold as the layer after them, not instead of them.

| # | Action (as titled by the agencies) | HydroWitness |
|---|---|---|
| 1 | Reduce exposure to the public-facing internet | Does not help. Designed for localhost or a private network; do not expose it either (limitation L12) |
| 2 | Conduct regular cybersecurity assessments | Does not help. Its own code is scanned in CI, which is not an assessment of the utility |
| 3 | Change default passwords immediately | Partly: it refuses to start without a token on a network address and has per-user accounts, but it cannot change the PLC's passwords |
| 4 | Conduct an inventory of OT/IT assets | Does not help. It lists only its own pumps, tank and nodes |
| 5 | Develop and exercise incident response and recovery plans | Supports: Lockout Playbook, drills, evidence log and incident bundle for after-action review. It is not a response plan |
| 6 | Back up OT/IT systems | Does not help. Its evidence log can be exported, which is not a backup of the plant |
| 7 | Reduce exposure to vulnerabilities (patching) | Does not help for the plant. Its own dependencies are audited in CI |
| 8 | Conduct cybersecurity awareness training | Does not help. The drills are practice for one specific situation |

**Where HydroWitness sits:** none of the eight actions says anything about independently checking that the plant's own status readings are
true. That is the gap it targets. Do not present it as meeting or replacing any of the eight.

## NIST SP 800-82 Rev. 3: what was read

The record page and abstract were read (published Sep 2023, supersedes Rev. 2; authors from NIST and MITRE; a Rev. 4 draft was open for comment
until Nov 30 2026). The control-by-control text was **not** read, so the theme table above stays marked unverified.

## EPA AWIA Section 2013 & AWWA G430-24 (water-sector guidance, thematic alignment)

* **EPA America's Water Infrastructure Act (AWIA) Section 2013** requires community water systems serving >3,300 people to conduct Risk and Resilience Assessments (RRAs) covering electronic/computer/automated systems (including SCADA) and maintain Emergency Response Plans (ERPs). Small utilities serving ≤3,300 residents are statutorily exempt from mandatory filing, yet face identical cyber-physical risks. HydroWitness supports RRA/ERP operational readiness by providing read-only SCADA integrity verification, a hydraulic Time-to-Trouble manual-operation clock, a structured Lockout Playbook template, and a hash-chained post-incident evidence log—without modifying certified plant controls.
* **AWWA G430-24 (Security Practices for Operation and Management)** is a paid American Water Works Association standard whose full clause text was **not** purchased or audited clause-by-clause. Based strictly on public AWWA G430 scope summaries (monitoring/detection, threat response procedures, and operational continuity), HydroWitness aligns conceptually as an independent, read-only monitoring and incident-rehearsal layer. **No AWWA G430 or EPA AWIA certification or compliance is claimed**; each utility determines its own regulatory posture.

## What this table cannot say

* HydroWitness is **not certified or independently assessed** against AWIA, AWWA G430, NIST, or IEC 62443. A utility's compliance officer should decide whether and how HydroWitness fits their program.
* No third party has tested the security of the code. The CI runs a linter, a static scanner (bandit) and a
  dependency vulnerability audit; those find some mistakes, not all.
* Items still needing a human or hardware: TLS certificates, node provisioning and key rotation on real devices,
  flash encryption and secure boot (one-way and irreversible, see `docs/HARDWARE_STAGE.md`).
