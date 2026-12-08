# Draft for a patent attorney: independent physical witness for pump status (audit item 37)

**This is a draft for an attorney, not a filing and not legal advice.** Nothing has been filed. Prior art listed below is incomplete; a professional search is the next step. A provisional application is filed by a person (the inventors or an attorney) with the patent office; I cannot file it. Do not publish details beyond what is already public before talking to an attorney: disclosures can limit patent rights in some countries.

## Title
Method and apparatus for verifying reported pump state in a water system using an independent clamp-on physical sensor, a signed message channel and a worst-case time-to-depletion estimate.

## Problem
A water utility's control system (SCADA) reports pump and tank status. If the reported status is false (a fault, a fault injected by an attacker or a frozen screen), operators act on false information. Existing detectors watch network traffic or the control signals; they do not give an independent reading of whether the pump is physically running, and they do not tell the operator how long the system can last if the report is wrong.

## Summary of the described system
1. A sensor unit clamped on the outside of a pump, with no electrical connection to plant wiring, measures vibration and sound and decides whether the pump is running, with a confidence value.
2. The unit signs each message (keyed hash over a fixed field order, boot counter, sequence counter, time) and sends it to a server over a separate channel; the server accepts only fresh, correctly signed, non-replayed messages, and a signed time challenge prevents clock spoofing.
3. The server compares SCADA's claim, the unit's reading and operator entries with a rule set and outputs a trust state (green, amber, red), with a rule that two independent witnesses are needed to reach red automatically.
4. The server computes a worst-case and an expected-case time until a storage tank can no longer maintain pressure, using the tank level, pump claims and an observed demand that overrides the configured peak when actual demand exceeds it.
5. Events recorded while the server is unreachable are stored on the unit with a counter and sent later in a signed batch; a hash-chained log with external anchoring makes tampering with the history detectable.

## Possible claims (for the attorney to shape)
* A method comprising: receiving a pump-running indication from a control system; receiving a second indication from an out-of-band sensor classifying vibration or sound from a pump casing; verifying a keyed signature and a monotonic sequence on the second indication; determining a trust state from agreement and disagreement over time; and outputting the trust state.
* The method wherein the time-to-depletion estimate substitutes an observed drawdown rate for a configured demand when the observed rate exceeds it.
* The method wherein buffered, signed indications are accepted retroactively as history but are excluded from the current trust state.

## Prior art to review (not exhaustive)
* Urbina et al., CCS 2016 (stealthy-attack detection with physical models).
* SIGA OT Solutions, Level-0 signal monitoring (vendor documents).
* Network OT monitors (Dragos, Nozomi, Claroty) and unidirectional gateways (Waterfall).
* BATADAL (Taormina et al., 2018) benchmark.
* Commercial vibration monitors and current-sensing pump monitors (not searched).

## Weaknesses of this draft
No real-pump data supports the classifier yet; claims about advantage over a current sensor are untested; the combination may be considered obvious. An attorney should decide whether a provisional is worth the cost now.
