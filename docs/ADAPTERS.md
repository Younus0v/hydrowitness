# Read-only adapters

HydroWitness can read a plant's own protocol and feed the same `/api/scada` interface the dashboard uses. Every adapter only
reads. This is guaranteed in the code, not just by configuration:

* **Modbus TCP:** the client implements function codes 1 to 4 (read coils, discrete inputs, holding registers, input registers) and
  refuses any other code before sending anything. There is no write method.
* **Passive Modbus RTU (RX-only serial tap):** listens passively to overheard RS-485/RS-232 frames with the TX line disconnected
  (or replays a raw capture file), verifies CRC-16, pairs FC 1–4 read requests with slave replies, and drops all write codes (FC 5, 6,
  15, 16) so legacy PLCs (e.g., SLC500 / MicroLogix) need zero ladder-logic edits and zero spare ports.
* **OPC UA:** only `read_value` is called. No write, method call or subscription.
* **Historian CSV:** the file is opened for reading.

**Tested only against simulated servers and captured frames** (a local Modbus TCP server that records every function code it receives, simulated Modbus RTU frame streams, a local OPC UA
server, and CSV files). No real PLC, SCADA product, RS-485 bus or historian has been tried. **DNP3 is not built**: no usable Python library
could be installed here. Treat each adapter as a starting point for a utility's own IT staff to verify.

## Run one

```
python -m hydrowitness.adapters --config plant.json --server http://127.0.0.1:8000 --token <operator token>
```

The token needs the operator role (see `docs/INTERFACES.md`). A failed read sends nothing, so HydroWitness sees SCADA go stale,
which is the truth.

## Modbus TCP config

```json
{"type": "modbus_tcp", "host": "10.0.0.20", "port": 502, "unit": 1, "poll_s": 5, "map": {
  "tank_level_ft": {"fc": 3, "addr": 0,  "type": "int16",   "scale": 0.01},
  "pressure_psi":  {"fc": 4, "addr": 0,  "type": "uint16",  "scale": 0.1},
  "demand_gpm":    {"fc": 3, "addr": 4,  "type": "float32"},
  "pumps": {"P1": {"status": {"fc": 1, "addr": 0}, "flow_gpm": {"fc": 3, "addr": 10, "scale": 0.1}},
            "P2": {"status": {"fc": 3, "addr": 20, "type": "uint16"}}}}}
```

Register types: `int16`, `uint16`, `int32`, `uint32`, `float32` (big-endian, high word first). Check your PLC's word order and the
address base (some documentation counts from 1, the protocol from 0) before trusting any value.

## Passive Modbus RTU (RX-only serial tap) config

Uses the exact same `map` structure as Modbus TCP, listening on an RX-only serial tap (`port`, requires optional `pyserial`) or tailing a raw capture file (`capture_path`, stdlib only):

```json
{"type": "modbus_rtu_passive", "unit": 1, "capture_path": "rtu_tap.bin", "poll_s": 2, "map": {
  "tank_level_ft": {"fc": 3, "addr": 0, "type": "int16", "scale": 0.01},
  "pumps": {"P1": {"status": {"fc": 1, "addr": 0}, "flow_gpm": {"fc": 3, "addr": 10, "scale": 0.1}}}}}
```

For live RS-485 eavesdropping, replace `"capture_path"` with `"port": "/dev/ttyUSB0", "baudrate": 9600` and leave the adapter's TX wire physically disconnected so transmission is impossible at the wire level.

## OPC UA config

```json
{"type": "opcua", "url": "opc.tcp://10.0.0.20:4840", "nodes": {
  "tank_level_ft": {"id": "ns=2;i=2", "scale": 0.01}, "pressure_psi": "ns=2;i=3",
  "pumps": {"P1": {"status": "ns=2;i=5", "flow_gpm": "ns=2;i=6"}}}}
```

Anonymous, unencrypted connections only for now. A real utility would need certificate-based security, which is not built.

## Historian CSV config

```json
{"type": "historian_csv", "path": "export.csv", "time_format": "iso", "columns": {
  "t": "Timestamp", "tank_level_ft": "Tank1_Level",
  "pumps": {"P1": {"status": "P1_Run", "flow_gpm": "P1_Flow"}}}}
```

Each poll sends only rows newer than the last one seen. Pump status accepts 0/1, true/false, on/off, run/stop.
