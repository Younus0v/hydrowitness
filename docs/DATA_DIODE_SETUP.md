# One-way data path: data diode or passive tap (software side)

Goal: let HydroWitness see the plant's data with **no network path back into the plant**. This page covers the software.
The hardware part (a commercial data diode, a one-fibre link, or a network TAP / switch mirror port) is chosen and installed by the
utility's IT staff. **None of this has been tried on a real diode or tap.** The tests use loopback UDP on one computer.

## Layout

```
 plant network                         diode / tap / one fibre                       monitoring computer
 PLC <-- read-only adapter --> [sender] ---------------- one way ----------------> [receiver] -> HydroWitness
```

* **Inside:** `python -m hydrowitness.adapters.oneway send --config plant.json --host <receiver address> --port 5005 --secret-file diode.key`
  reads the PLC with a read-only adapter (`docs/ADAPTERS.md`) and fires signed UDP datagrams.
* **Outside:** `python -m hydrowitness.adapters.oneway receive --bind <address of the card facing the diode> --port 5005 --secret-file diode.key --server http://127.0.0.1:8000 --token <operator token>`
  (Without `--bind` the receiver listens on this computer only, so a sender on another machine will not reach it. This is deliberate: it never listens on every network card by accident.)
  checks the signature, a rising sequence number and the clock (60 s), and passes the snapshot to HydroWitness.
* The receiver never transmits. A test proves it sends nothing, and that the code has no send call. The sender uses UDP, so it does not wait for
  an answer either; a lost datagram is lost and HydroWitness sees a stale value, which it treats as a finding.

## What the signature does and does not do

* Stops anyone on the monitoring side from inventing plant data, and a recorded datagram cannot be replayed (the sequence must rise).
* Does not protect against someone who has the key. Create it with `python -c "import secrets;print(secrets.token_hex(32))" > diode.key`,
  put one copy on the sender and one on the receiver, and keep both out of shared folders.
* The sender's clock matters: a datagram more than 60 s off the receiver's clock is dropped. Use the plant's time source on both ends.

## Passive tap or mirror port instead of a PLC poll

A tap sees the plant's own traffic without asking the PLC anything. Reading Modbus or OPC UA from a capture needs a protocol parser that
is **not built** here. What you can do today: capture with the utility's own tool (for example `tcpdump` on the mirror port), export the
values to a historian-style CSV, and use the `historian_csv` adapter on the receiving side. That is a manual and delayed path; it is not
live monitoring.

## What a person has to do

1. Decide with the utility which one-way device is acceptable to them and who installs it.
2. Put the sender on a computer inside the plant network that is allowed to read the PLC, and the receiver outside.
3. Test that a command from the outside, such as a ping to the sender, gets no answer across the device (the device, not this software, guarantees that).
4. Record what was tried and what happened in `docs/VALIDATION_MATRIX.md`.
