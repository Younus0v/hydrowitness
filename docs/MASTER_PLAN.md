# Plan for all 56 audit items (written Dec 9 2026)

Dates: **freeze Dec 28**, submit **Jan 5**, deadline **Jan 7 2027, 11:59 PM CT**. Status words: **DONE** (finished and checked by tests, CI or a written source), **DRAFTED** (document ready, a person must act), **BUILD** (needs the physical node or a real pump), **PEOPLE** (needs outside people), **OUT** (cannot be finished by the team in this time; say so openly).

## Done now (21)
5, 9, 10, 11, 12, 13, 26, 28, 29, 32 (scoped: systems with storage only), 33 (against a stand-in server; the run against a real ntfy server is on Younus's list below), 34, 36, 39, 40, 48, 52, 53, 54, 55, 56.

## Code finished, one human step left (7)
| # | What is built | Human step, owner, date |
|---|---|---|
| 6 | HTTPS, mutual TLS, key rotation and revocation | Test with the real ESP32: hardware teammate, Dec 24 |
| 7 | Plan, fuse checker | Burn fuses on a board that can be lost: hardware teammate, Dec 26 |
| 27 | Modbus TCP, OPC UA, historian CSV readers | Run against any real or lab PLC: Younus, Dec 22. DNP3 is not built and is listed as a limit |
| 30 | Escalation to Red needs two independent witnesses | Needs a second node on the same pump: hardware teammate, Dec 26 |
| 33 | Alert delivery | Run `docs/NTFY_TESTING.md` against a real ntfy server: Younus, Dec 12 |
| 1, 3, 4 | Bench attack suite, one-way receiver, spoof protocol | Run them on the bench with the real node: hardware teammate, Dec 26 |

## Drafted, a person must act (12)
| # | Document | Action, owner, date |
|---|---|---|
| 15 | No script yet (needs the data) | Download the BATADAL CSVs on your own computer and send them: Younus, Dec 12. I then write and run the evaluation the same day |
| 23 | `docs/HARDWARE_V2_SPEC.md` | Order and build the board only if funded; otherwise state it as a plan: Younus decides Dec 15 |
| 37 | `docs/PROVISIONAL_PATENT_DRAFT.md` | Show an attorney or file it yourselves before any more public disclosure: Younus, Dec 20 |
| 41, 47 | Ten-question written survey (`docs/industry/SURVEY.md`) | Send to rural water associations and any operator contact; target 10 answers: business teammate, send Dec 12, close Dec 26 |
| 42 | Letter template (`docs/industry/OUTREACH.md`) | Request one letter from any utility, association or mentor: Younus, Dec 14, collect by Dec 26 |
| 43 | Review request in the outreach kit | Ask one operator, hydraulic engineer or security professional to read it: Younus, Dec 14 |
| 44 | `docs/PROCUREMENT_THRESHOLDS.md` | Add one rural water association contact: business teammate, Dec 20 |
| 45, 46 | `docs/FINANCIAL_MODEL.md`, `docs/UNIT_ECONOMICS.md` | Replace assumptions with receipts and survey results: hardware teammate gives receipts Dec 20; I update the model the same day |
| 49 | `docs/PROJECT_BRIEF_DRAFT.md`, `docs/LEAN_CANVAS.md` | Paste the official questions; write the team lines; record the video: Younus, Dec 26 |
| 50 | None | Send names, photos, school, coach, contributions; I build the Team page: Younus, Dec 12 |

## Needs the physical node or a pump (BUILD)
14, 16, 17, 18, 19, 20, 21, 22, 24, 25, 35, 38. Plan: parts ordered by Dec 9; arrive by Dec 20; genuine MPU6050 test the same day (must print 0x68); bench logs Dec 21 to 24; two-pump recording Dec 24 to 27; `python3 training/measure.py report` runs the day the data exists. Whatever is not recorded by Dec 27 is stated as "not done" on the site, never implied.

## Cannot be finished in this time (OUT, stated openly)
2 (independent penetration test), 8 (wireless jamming test), 31 (hidden valve closure), 42 beyond one letter, 51 (the project is eight weeks old; the commit history shows the real timeline).

## What I do next
Update the model and the site the day receipts, survey answers, BATADAL data or bench logs arrive; keep every number sourced; re-run all tests before each zip.
