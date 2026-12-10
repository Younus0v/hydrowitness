# Project brief, draft answers (audit item 49, part)

**Draft from repository facts. The official question list and word limits were not provided to me: paste them and I will fit these answers to the form. No answer below uses a result that does not exist.** Items marked [TEAM] need your own words or facts only the team knows.

1. **What is the problem?** Small water systems depend on one control screen and a few operators. If a reading or a pump status is wrong because of a fault or an attack, the operators cannot tell. (Real incidents with hydraulic effects: see the website's incident list.)
2. **Your solution?** A read-only second opinion: a clamp-on node listens to the pump, and a server compares what SCADA says, what the pump does and what the operator reports, then shows green, amber or red and a countdown to trouble.
3. **How does it work?** [see `docs/ARCHITECTURE.md`, summarize in your words] Signed messages, a rule-based trust engine, a worst-case and expected-case time-to-trouble clock, and a hash-chained evidence log.
4. **What is new?** `docs/NOVELTY.md`: not a new algorithm; a small-system design combining an independent per-pump witness, a trust state and an adaptive worst-case clock at low cost.
5. **Who is it for?** Small US community water systems with pumped storage; `docs/LEAN_CANVAS.md`.
6. **What have you tested?** Simulation only: 310 EPANET systems (0/200 unsafe within assumptions), 120/120 attack runs detected against 40/120 for a panel-only baseline, 0 false amber or red in 434 simulated site-days; public BATADAL water-cyberattack benchmark (SCADA-only, no Witness Nodes: 0 false alarms in 365 clean days, 6/7 dev and 5/7 held-out test attacks alone, 7/7 on both splits paired with standard threshold alarms, S=0.766 held-out test); 587 automated tests. **No real-pump results yet.** [TEAM: add bench results when they exist]
7. **What are the limits?** `docs/LIMITATIONS.md`: simulation only, no real-pump data, cannot detect chemical dosing, hidden valve closures not detected.
8. **Business model?** `docs/LICENSING.md` and `docs/FINANCIAL_MODEL.md`; prices untested.
9. **Who is on the team and what does each do?** [TEAM]
10. **What happens next?** Build and test the node on two real pumps, run the written operator survey, run a read-only trial with a utility that agrees to it.

## Video (3 to 5 minutes)
Cannot be written or recorded by me. Outline: 20 s problem, 40 s how it works, 60 s live demonstration of the node on a pump with a forged SCADA status (needs the real hardware), 40 s results with the limits stated, 30 s next steps. Use only footage that exists.
