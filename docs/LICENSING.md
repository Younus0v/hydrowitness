# Commercial Open-Core Model: What Is Free and What Is Sold (audit item 48)

HydroWitness follows a defensible open-core model (aligned with `results/financial_model.md` and `how-it-works.html`). All commercial prices below are **proposed targets; no commercial sales have taken place yet**.

## What is free (Apache 2.0)
The single-site read-only verification core in this repository: Time-to-Trouble hydraulic clock, seven SCADA consistency rules, weighted latching Trust Engine, passive/read-only protocol readers (`modbus_tcp`, `modbus_rtu_passive`, `opcua`, `historian_csv`), SHA-256 hash-chained evidence log, portable C++ DSP core, Lockout Playbook, and in-browser sandbox. Any utility or regulator can audit the code to verify zero write-back safety or self-host the core server at no cost.

## What is sold (proposed commercial tiers)
1. **Factory-Sealed Industrial Witness Node — target $299 / node (one-time):** A pre-calibrated, IP65 clamp-on enclosure with a custom PCB, hardware-protected signing keys/certificates, mains-sense backup power, status LEDs, and local alarm buzzer — ready to clamp onto an above-grade pump motor in under 15 minutes with zero PLC wiring or DIY soldering. Priced below the $350–$600 one-time municipal operator survey band (`docs/industry/EXTERNAL_REVIEWS.md`) and under $1,000 town micro-purchase limits (`docs/PROCUREMENT_THRESHOLDS.md`) for 1–3 pump stations.
2. **HydroWitness Pro Fleet & Compliance SaaS — target $588 / site / year ($49/mo, closed-source commercial tier, planned — not yet built):** Multi-station fleet dashboard, managed encrypted external log anchoring for audit trails, managed private alerting with escalation, signed OTA firmware updates, and operator-tunable (5%–25%) bearing-wear vibration trend analytics.
3. **State Rural Water Association Fleet Plan — target $2,500 / year (proposed — not yet built):** Circuit-rider demo kits, hands-on Drill Mode operator workshops, and discounted bulk hardware pricing for small-town member utilities.

## Why keep the verification core open source
A cyber-physical monitor that a utility or state regulator cannot inspect is harder to trust around drinking water. Open-sourcing the single-site verification core lets independent engineers verify zero write-back safety and reproduce every hydraulic and cyber benchmark, while commercial sustainability comes from factory-sealed industrial hardware, fleet management, and channel support.

## Open commercial questions
Full 3-year scenario math (Low 36 / Base 120 / High 240 sites, loaded $100 pilot unit cost, $190.03 hardware gross margin per node, 45% Pro SaaS attach rate, and $7,500 startup capital) is published with every input labelled `SOURCED`, `ASSUMPTION`, or `NEEDS BUYER INPUT` in `results/financial_model.md`. Paid pilot conversions and supplier board-house quotes remain open milestones.
