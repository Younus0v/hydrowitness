# Lean Canvas (audit item 49, part)

Built only from what this repository supports. Anything untested says so.

| Block | Content |
|---|---|
| **Problem** | Small water systems run on one control screen and a few people. If the screen is wrong or hacked, nobody can tell, and a tank can drain before anyone knows. Existing tools watch the network, not whether the pump is really running. |
| **Customer segment** | Small community water systems with a pumped storage tank (the US has over 44,000 community water systems per EPA; how many fit is unknown). First: rural towns and districts with one to three pumps per site. |
| **Unique value proposition** | A second opinion from outside the plant: a clamp-on box that tells the operator when the screen and the pump disagree, plus a clock showing how many minutes of pressure remain. It cannot touch the plant. |
| **Solution** | Witness Node (clamp-on vibration and sound sensor), a read-only server, a green/amber/red trust light, the Time-to-Trouble clock and a tamper-evident log. |
| **Channels** | Rural water associations, state training events, a free download of the open-source software. None tested. |
| **Revenue streams** | One-time node ($199 target), setup and support, optional hosted service. All untested; see `docs/FINANCIAL_MODEL.md`. |
| **Cost structure** | Parts and assembly per node (target about $75 loaded, unverified), compliance testing, support, outreach. |
| **Key metrics** | Real-pump detection accuracy (unmeasured), false alarms per month (0 in 434 simulated site-days, 0 real), survey results (none yet). |
| **Unfair advantage** | None proven. Cost, size and openness are the claim; a patent is only drafted (`docs/PROVISIONAL_PATENT_DRAFT.md`). |
