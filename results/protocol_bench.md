# Live Industrial Protocol & mTLS Bench Verification

> **Result:** **4/4 live wire-level checks passed** (`python tools/live_protocol_bench.py`).  
> **Honest scope:** All four checks execute against real local TCP/OPC-UA sockets and real binary CRC-16/TLS wire frames using HydroWitness's production adapters and core. They verify wire-level read-only safety, attack escalation, and transport security without a municipal utility PLC.

| Protocol / Transport | Status | Key Wire-Level & End-to-End Evidence |
|---|---|---|
| Modbus TCP (live local TCP socket server) | **PASS** | 70 raw TCP packets audited; observed FCs `[1, 3, 4]`; **0 write FCs on wire**; 6/6 client writes blocked; healthy `green` -> forged PLC `red` (clock `461.5 min`); disconnect/reconnect OK; log chain valid |
| OPC UA (live asyncua.Server over opc.tcp) | **PASS** | 7 live `read_value()` polls against real `asyncua.Server`; healthy `green` -> forged tags `red`; shutdown `AdapterError` handled; log chain valid |
| Passive RX-only Modbus RTU (CRC-16 RS-485 wire frames) | **PASS** | 6 binary CRC-16 frames decoded (3 snapshots); 2/2 corrupt-CRC frames rejected; 2/2 write frames ignored; zero TX methods verified |
| Mutual TLS (tools/make_tls_certs.py + live TLS 1.2+ socket) | **PASS** | valid CA-signed node cert accepted (`CN=NB`); missing client cert rejected=True; rogue-CA client cert rejected=True |

## What this proves and what remains open

- **Proven on real sockets & wire frames:** HydroWitness's Modbus TCP, OPC UA (`asyncua`), passive Modbus RTU, and mTLS certificate stack work end-to-end with `HydroWitnessCore`, emit zero write function codes on the wire, recover cleanly from PLC disconnects, and escalate forged PLC states to **Red** when paired with signed Witness Nodes.
- **Still open:** Live integration on a real municipal utility PLC (e.g., Allen-Bradley MicroLogix/CompactLogix or SCADAPack) inside a utility pump station remains for field shadow pilots.
