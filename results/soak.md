# Soak and load test of the server

Run on a computer with 12 CPU(s), Python 3.12.10, Windows-11-10.0.26300-SP0. The server is the real one (uvicorn, the same app `run_local.py` starts), with simulated SCADA, two Witness Nodes and dashboard pages polling it. **These numbers describe this software on that computer. They say nothing about a real plant or a real network.**

1x is a realistic rate: one SCADA update every 5 s, one heartbeat per node every 10 s, one dashboard poll every 2 s. Higher levels multiply it.

## 1x for 2400 s (1 dashboard poller(s))

| request | count | median ms | 95th ms | 99th ms | worst ms | answers | connection failures |
|---|---|---|---|---|---|---|---|
| node_NB | 237 | 16.09 | 29.38 | 335.2 | 504.32 | 200: 237 | 0 |
| node_NA | 237 | 15.39 | 29.53 | 335.16 | 486.63 | 200: 237 | 0 |
| scada | 470 | 16.84 | 28.71 | 119.32 | 619.77 | 200: 470 | 0 |
| dashboard_poll | 1171 | 5.4 | 9.45 | 20.41 | 589.02 | 200: 1171 | 0 |

Server memory: 61 MB at the start of the level, 34 MB at the end, 65 MB peak. Evidence log grew by 4 kB.

## 10x for 2400 s (1 dashboard poller(s))

| request | count | median ms | 95th ms | 99th ms | worst ms | answers | connection failures |
|---|---|---|---|---|---|---|---|
| node_NA | 2174 | 4.04 | 13.12 | 20.76 | 1451.04 | 200: 2174 | 1 |
| node_NB | 2175 | 4.38 | 12.86 | 20.91 | 1449.96 | 200: 2175 | 0 |
| dashboard_poll | 10856 | 13.09 | 27.2 | 36.53 | 1789.02 | 200: 10856 | 1 |
| scada | 4345 | 6.92 | 23.51 | 34.18 | 1791.59 | 200: 4345 | 1 |

Server memory: 34 MB at the start of the level, 65 MB at the end, 65 MB peak. Evidence log grew by 3 kB.

## 20x for 2400 s (2 dashboard poller(s))

| request | count | median ms | 95th ms | 99th ms | worst ms | answers | connection failures |
|---|---|---|---|---|---|---|---|
| node_NB | 3868 | 6.9 | 55.87 | 89.31 | 1229.54 | 200: 3868 | 0 |
| dashboard_poll | 19324 | 39.62 | 80.39 | 114.6 | 1323.79 | 200: 19324 | 1 |
| scada | 7732 | 6.67 | 58.5 | 92.77 | 1355.96 | 200: 7732 | 1 |
| node_NA | 3868 | 6.86 | 53.91 | 87.14 | 1223.45 | 200: 3868 | 0 |

Server memory: 65 MB at the start of the level, 46 MB at the end, 77 MB peak. Evidence log grew by 3 kB.

After the load, the tamper-evident evidence log verified: `{"ok": true, "bad_at": null, "message": "chain intact", "records": 30, "head_hash": "5c35a278db77ff20ff74493199c880e8e7e09606a9475675cc515ba95d72293e"}`. Server still answering: True.
