# Outreach Targets & Execution Playbook (audit items 41, 42, 43, 44, 47)

This playbook documents our outreach targets, anonymous operator survey setup, and copy-paste email templates. Individual names and email addresses are kept out of the public repository in accordance with `docs/industry/README.md` ("Protect people"); every sent email is tracked anonymously by role and organization in `docs/industry/OUTREACH_LOG.csv`, with our adult coach CC'd on every first contact.

---

## Step 1: Anonymous Google Form (`SURVEY.md`)

Live form: **Small Water System Monitoring — Anonymous 5-Minute Student Survey** (`https://forms.gle/PBhq4tjGk89G1EHp6`) — "Collect email addresses" and "Limit to 1 response" are **OFF**, and every field is optional so responses stay strictly anonymous.

- **Form description:** *"Anonymous. Student engineering project (Static Head Labs, Conrad Challenge). Takes under 5 minutes. Please do NOT include your name, utility name, town, or any security details."*
- **Questions:** All 10 questions from `docs/industry/SURVEY.md` (lines 5–16), plus an optional last field if a respondent chooses to share a contact email separately.

---

## Step 2: State Rural Water Associations & University EFCs (closes #44, drives #41 & #47)

These organizations serve small rural water utilities (<3,300 served) directly — including the states where the Aliquippa (PA), Muleshoe (TX), and Colorado (CO) water incidents occurred and where town procurement policies were verified (`docs/PROCUREMENT_THRESHOLDS.md`).

| # | Organization | Contact Role Reached via Public Directory | Website | Why Relevant |
|---|---|---|---|---|
| 1 | **Texas Rural Water Association (TRWA)** | General / training contact | https://www.trwa.org | Largest state rural water association; state of Muleshoe 2024 incident |
| 2 | **Colorado Rural Water Association (CRWA)** | Training staff | https://crwa.net | State of Aug 2026 small-utility OT incidents |
| 3 | **Oregon Association of Water Utilities (OAWU)** | Small Systems Circuit Riders (2 contacts) | https://oawu.net | Co-administers NRWA/USDA Cybersecurity Circuit Rider Study |
| 4 | **Vermont Rural Water Association (VRWA)** | Executive leadership | https://vtruralwater.org | Co-administers NRWA/USDA Cybersecurity Circuit Rider Study; procurement verified (Georgia, VT) |
| 5 | **Florida Rural Water Association (FRWA)** | Executive leadership | https://www.frwa.net | Active small-system technical assistance & circuit riders |
| 6 | **Environmental Finance Center Network (EFCN)** | Small-water technical assistance (UNM, UNC, Wichita State) | https://efcnetwork.org | University small-water (<3,300) technical & financial assistance centers |
| 7 | **Kansas Rural Water Association (KRWA)** | Training / member contact | https://krwa.net | Large base of rural water districts (<3,300 served) |
| 8 | **Ohio Rural Water Association (ORWA)** | Training / events staff | https://ohioruralwater.org | Small-utility training and Ohio WARN network |
| 9 | **Michigan Rural Water Association (MRWA)** | Member services | https://mrwa.net | Member services & operator training newsletters |
| 10 | **North Carolina Rural Water Association (NCRWA)** | General / operator contact | https://www.ncrwa.com | Large small-system operator community |

### Copy-paste email for Rural Water Associations

**Subject:** Student team seeking brief feedback from small-system water operators

> Hello [Association Name] Team,
>
> We are a two-student team (Static Head Labs) competing in the Conrad Challenge (Cyber-Technology & Security). We are building **HydroWitness**, an open-source, read-only "second opinion" monitor for small water utilities serving under 3,300 people — a low-cost clamp-on box outside a pump that checks whether the pump agrees with SCADA and estimates minutes until tank pressure drops below 20 psi.
>
> We are not selling anything and want to learn where our assumptions are wrong from real small-system operators. Could you possibly share our **anonymous, 5-minute, 10-question survey** in your operator newsletter or with 1–2 circuit riders? It collects no names, locations, or security details:
>
> Survey link: https://forms.gle/PBhq4tjGk89G1EHp6  
> Project overview & open-source repo: https://hydrowitness.vercel.app | https://github.com/Younus0v/hydrowitness
>
> Even 10 minutes of honest feedback on what operators would trust — or refuse to touch — would help us tremendously. Our adult coach is copied on this email.
>
> Thank you very much for your time,  
> Younus & Arnat — Static Head Labs

---

## Step 3: BATADAL & Water-Cybersecurity Researchers (closes #43 — Technical Review)

We ran HydroWitness's SCADA-only consistency rules on the official **BATADAL** water-cyberattack benchmark (`results/batadal.md`) and validated the hydraulic clock against EPANET/WNTR (`results/wntr.md`), and reached out to public faculty/lab contacts behind those tools for independent technical critique.

| # | Research Group / Institution | Public Project | Specific Connection |
|---|---|---|---|
| 1 | **TU Delft (Urban Water Infrastructure)** | BATADAL | Lead authors of BATADAL (Taormina et al., 2018) |
| 2 | **Cornell University (Civil & Environmental Engineering)** | BATADAL / epanetCPA | Co-authors of BATADAL & epanetCPA |
| 3 | **University of Cyprus (KIOS CoE)** | BATADAL | Co-authors of BATADAL & smart water network security |
| 4 | **Technion (Civil & Environmental Engineering)** | BATADAL | Co-authors of BATADAL & water distribution hydraulics |
| 5 | **CISPA Helmholtz Center for Information Security** | BATADAL / CPS Security | Co-authors of BATADAL & Urbina et al. (ACM CCS 2016) |
| 6 | **Sandia National Laboratories** | WNTR | Maintainers of WNTR (EPANET Python library used in our V1 validation) |

### Copy-paste email for Independent Technical Review (#43)

**Subject:** Student water-security project benchmarked on BATADAL — brief critique request

> Dear Professor [Last Name],
>
> I am a high school student on a two-person team (Static Head Labs) entering the Conrad Challenge in Cyber-Technology & Security. We read your BATADAL paper (Taormina et al., 2018) and ran our open-source prototype's SCADA consistency rules against all three official BATADAL datasets (`dataset03`, `dataset04`, and held-out `test_dataset`), documenting every score, miss, and limit here:
>
> - BATADAL report: https://github.com/Younus0v/hydrowitness/blob/main/results/batadal.md
> - Validation matrix & limitations: https://github.com/Younus0v/hydrowitness/blob/main/docs/VALIDATION_MATRIX.md
> - Threat model & FMEA: https://github.com/Younus0v/hydrowitness/blob/main/docs/THREAT_MODEL.md
>
> Our prototype (HydroWitness) pairs SCADA consistency rules with an out-of-band clamp-on vibration/sound Witness Node and a conservative Time-to-Trouble hydraulic clock for small utilities (<3,300 people). We explicitly label everything simulated vs. untested (our real-pump hardware recordings are scheduled next).
>
> Would you be willing to send even a **short 3–5 sentence written critique** pointing out the weakest technical assumption in our BATADAL evaluation, hydraulic clock, or threat model? Critical feedback is exactly what we want so we can fix blind spots and include an honest external engineering review. Our adult coach is copied.
>
> Thank you for your time and for making BATADAL public,  
> Younus (with teammate Arnat) — Static Head Labs

---

## Step 4: Log every outreach email & follow up once

- Record every email sent in `docs/industry/OUTREACH_LOG.csv` (date, contact kind, anonymized role, channel, topic, outcome).
- Wait 5 days; send one polite 2-sentence bump if no reply.
- If someone sends thoughtful written feedback, reply with a thank-you note and ask if they are comfortable letting us quote their unedited review or include a short 3–5 sentence letter of support (`docs/industry/OUTREACH.md` template #4) for `#42` and `#43`.
