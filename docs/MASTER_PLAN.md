# Plan for all 56 audit items (written Dec 9 2026)

Dates: **freeze Dec 28**, submit **Jan 5**, deadline **Jan 7 2027, 11:59 PM CT**. Status words: **DONE** (finished and checked by tests, CI or a written source), **DRAFTED** (document ready, a person must act), **BUILD** (needs the physical node or a real pump), **PEOPLE** (needs outside people), **OUT** (cannot be finished by the team in this time; say so openly).

## Done now (25)
5, 9, 10, 11, 12, 13, 15 (SCADA-only BATADAL benchmark in `results/batadal.md`; Witness Nodes not present in BATADAL), 18 (sourced elevation error in `results/sensitivity.md`), 26, 28, 29, 32 (scoped: systems with storage only), 33 (verified live against real private `ntfy v2.38.4` in `results/ntfy_live.md`), 34, 35 (2-hour soak verified flat memory and intact log in `results/soak.md`; low-power SBC still noted as limit), 36, 39, 40, 43 (written hydraulic-clock engineering review received Dec 11 from an anonymous Water Distribution Systems Analysis Subject Matter Expert, logged in `docs/industry/EXTERNAL_REVIEWS.md` with all 3 critiques addressed; additional code/threat-model/operator reviews still sought), 48, 52, 53, 54, 55, 56.

## Code finished, one human step left (6)
| # | What is built | Human step, owner, date |
|---|---|---|
| 6 | HTTPS, mutual TLS, key rotation and revocation | Test with the real ESP32: hardware teammate, Dec 24 |
| 7 | Plan, fuse checker | Burn fuses on a board that can be lost: hardware teammate, Dec 26 |
| 27 | Modbus TCP, OPC UA, historian CSV readers | Run against any real or lab PLC: Younus, Dec 22. DNP3 is not built and is listed as a limit |
| 30 | Escalation to Red needs two independent witnesses | Needs a second node on the same pump: hardware teammate, Dec 26 |
| 1, 3, 4 | Bench attack suite, one-way receiver, spoof protocol | Run them on the bench with the real node: hardware teammate, Dec 26 |

## Drafted, a person must act (10)
| # | Document | Action, owner, date |
|---|---|---|
| 23 | `docs/HARDWARE_V2_SPEC.md` | Order and build the board only if funded; otherwise state it as a plan: Younus decides Dec 15 |
| 37 | `docs/PROVISIONAL_PATENT_DRAFT.md` | Show an attorney or file it yourselves before any more public disclosure: Younus, Dec 20 |
| 41, 47 | Ten-question written survey (`docs/industry/SURVEY.md`, live anonymous Google Form) | 9 emails delivered Dec 10 to rural water associations & university EFCs (`OUTREACH_LOG.csv`); follow up Dec 15, close Dec 26 |
| 42 | Letter template (`docs/industry/OUTREACH.md`) | Request one letter once replies arrive from outreach or local mentor: Younus, Dec 14–26 |
| 44 | `docs/PROCUREMENT_THRESHOLDS.md` (5 verified town/water-district policies) | 6 rural water association contacts emailed Dec 10 (`OUTREACH_LOG.csv`); awaiting reply to document engagement |
| 45, 46 | `docs/FINANCIAL_MODEL.md`, `docs/UNIT_ECONOMICS.md` | Replace assumptions with receipts and survey results: hardware teammate gives receipts Dec 20; update the model the same day |
| 49 | `docs/PROJECT_BRIEF_DRAFT.md`, `docs/LEAN_CANVAS.md` | Paste the official questions; write the team lines; record the video: Younus, Dec 26 |
| 50 | None | Collect names, photos, school, coach, and contributions and build the Team page: Younus & Arnat, Dec 12 |

## Needs the physical node or a pump (BUILD)
14, 16, 17, 19, 20, 21, 22, 24, 25, 38. Plan: parts ordered by Dec 9; arrive by Dec 20; genuine MPU6050 test the same day (must print 0x68); bench logs Dec 21 to 24; two-pump recording Dec 24 to 27; `python3 training/measure.py report` runs the day the data exists. Whatever is not recorded by Dec 27 is stated as "not done" on the site, never implied.

## Cannot be finished in this time (OUT, stated openly)
2 (independent penetration test), 8 (wireless jamming test), 31 (hidden valve closure), 42 beyond one letter, 51 (the project is eight weeks old; the commit history shows the real timeline).

## Next updates
Update the financial model, Innovation Brief, and website the day purchase receipts, survey answers, external reviews, or real-pump bench logs arrive; keep every number sourced and re-run `tools/verify_all.py` and the full test suite before every commit.
