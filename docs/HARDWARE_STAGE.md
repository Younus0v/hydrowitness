# The hardware stage: what needs the real parts, and in what order

Stages 1-6 of the build (shared formats, engines, node verification and evidence log, simulator and drills, API
and dashboard, firmware core and analysis tools) are software and are finished and tested without any hardware.
The three stages below are the only ones that need the parts. Do them in order; each has a gate you can check.

## Stage 7: parts and wiring (gate: the node boots, sees both sensors, and the server accepts its messages)

1. Assemble the bench sensor circuit per the internal hardware build guide. No pressure sensor is part of this design.
2. Install the Arduino IDE (or arduino-cli) and the **esp32 core by Espressif, version 3.0 or newer**.
   Board: "ESP32 Dev Module". Follow `firmware/README.md` to fill in `config.h` and `secrets.h`.
3. Start a server for the test: `HYDROWITNESS_TOKEN=test-token uvicorn hydrowitness.api:app --host 0.0.0.0 --port 8000`
   (the demo site has nodes `NA` and `NB`; for a real key, put the same 64-hex-character secret in `secrets.h` and in
   the server's secrets file).
4. Flash, open the serial monitor at 115200 baud and type `status`. Check, in this order:

| check | pass |
|---|---|
| boot line | prints node id, boot count, firmware hash, no `FATAL` |
| accelerometer | no "accelerometer not usable" line; the boot line `I,accelerometer: setting N ... measured X Hz` has X between 900 and 1100; `acc_rate` after a minute is between 990 and 1010 |
| microphone | no "microphone could not start" line; type `mic` to verify non-zero RMS/dBFS and `first_raw` (if silent, flip `MIC_USE_RIGHT_SLOT`; if SPH0645 shows static on classic ESP32, try `MIC_BCLK_INV 1`); with `dump on`, tap the box and the mic `F,...,m,...` rows change a lot |
| button and lights | **works (28 Oct).** The amber blink ("needs calibration") and the buzzer were right from the start. With the final 28 Oct firmware, holding the button 3 s gave one beep and a fast red blink and the node printed "calibration started ... room for 128 windows per baseline"; a second 3 s hold cancelled it. The earlier failure was memory: the firmware's `heap` and `heap_max` figures include instruction RAM that `malloc` cannot use; the usable memory is about 32 kB (`mem8`), and the old 31 kB request did not fit. Not yet done: a calibration run to the end, which needs a pump or a motor |
| Wi-Fi and time | `rssi` -59 to -74: the board joins Wi-Fi. `time=1` (clock set) was seen on 26 and 28 Oct; right after a reset `time=0` for a while, and the node sends nothing until the clock is set. `sent=0`: no server was reachable at `SERVER_URL`, as expected |
| server | the dashboard shows the node and its last heartbeat; `/api/health` is ok |

If `acc_rate` is outside 990-1010, the accelerometer's own clock is off and the 1x/2x mains-hum bands may sit
slightly outside their windows. Note the number; the other 13 features still work. If the microphone reads
silence, set `MIC_USE_RIGHT_SLOT 1` in `config.h`.

### Stage 7 progress

Recorded in `measurements/` (`python3 training/measure.py report` lists it in `results/measurements.md`).

| check | state |
|---|---|
| boot line | **seen, 25 Oct 2026**, node NB: boot 14, firmware 861255cb, mains 60 Hz, "not calibrated". The pasted text has no `FATAL`, "accelerometer not found" or "microphone could not start" line, but it stops at the next line, so nothing after it was supplied. Board: an ESP32-S development board with 38 pins. Buzzer: active, on GPIO27 (the pin `config.h` uses) |
| accelerometer | **works on the 28 Oct firmware.** On 26 Oct the old firmware gave `acc_rate` 3177, 3198, 3001 Hz (it asks for 1000), `acc_overflows` up to 2185 and `i2c_errs` up to 289. The module answers `WHO_AM_I` = `0x72` (a genuine MPU-6050 answers `0x68`) and its chip carries no visible marking. The `mpu` probe of 28 Oct shows why: with no low-pass and the divider, the FIFO overflows within 100 ms (the chip ignores the divider and runs faster than 1.7 kHz); with the 184 Hz low-pass (1 kHz base) it gives 940 Hz in the 100 ms probe. The firmware picked that setting, and five status lines then show `acc_rate` 999.0 to 999.4 Hz, 0 overflows, 0 bus errors; 200 test reads of `WHO_AM_I` had 0 failures. One oddity, left alone: the probe read 1.159 g in total with the board lying still, 16 percent above 1 g, so this clone's scale differs from the 16384 per g the sketch assumes (the node calibrates per unit). Not yet tested: whether the accelerometer sees a pump |
| microphone | `mic_errs=0` in every status line so far, so the I2S driver ran; not yet checked with `dump on` while tapping the box |
| button and lights | **works (28 Oct).** The amber blink ("needs calibration") and the buzzer were right from the start. With the final 28 Oct firmware, holding the button 3 s gave one beep and a fast red blink and the node printed "calibration started ... room for 128 windows per baseline"; a second 3 s hold cancelled it. The earlier failure was memory: the firmware's `heap` and `heap_max` figures include instruction RAM that `malloc` cannot use; the usable memory is about 32 kB (`mem8`), and the old 31 kB request did not fit. Not yet done: a calibration run to the end, which needs a pump or a motor |
| Wi-Fi and time | `rssi` -59 to -74: the board joins Wi-Fi. `time=1` (clock set) was seen on 26 and 28 Oct; right after a reset `time=0` for a while, and the node sends nothing until the clock is set. `sent=0`: no server was reachable at `SERVER_URL`, as expected |
| server | not yet tried |

The accelerometer gate (`acc_rate` between 990 and 1010) is passed on this board, and calibration starts when the button is held. Usable memory after Wi-Fi is up: `mem8` about 32 kB free, lowest ever 13.6 kB (this includes the calibration's 15 kB). Stage 7 is complete for everything that needs no pump; the server link is still untested.

## Stage 8: record on a real pump and measure (gate: validation V3)

The question: on this real equipment, do the node's features separate **on** from **off** for time periods the
model has never seen? Everything else depends on the answer.

1. Mount the enclosure directly onto bare motor housing metal with a metal hose clamp. If no water-system pump is available, use
   a real pump or motor of any size (a sump pump, a workshop motor) and say so in the write-up. A fan or a speaker
   playing a recording does not count.
2. Connect USB, start logging the serial output to a file (any terminal program can do that).
3. Type `dump on`. With the pump **off** and quiet, type `label S`; leave it 3-5 minutes. Start the pump, wait
   until it is steady, type `label R`; leave it 3-5 minutes. Type `label -` before every start, stop or touch of the box.
   Repeat the off/on cycle at least three times, and on at least two different days or times of day if you can.
4. Run `python3 training/train_classifier.py session1.log session2.log` and keep the whole printout.
5. Read the result:

| result | meaning | what to do |
|---|---|---|
| PASS | at least one channel separates on from off on unseen time periods, worst fold 90% or better | continue to stage 9 |
| MARGINAL | there is separation, but not reliably in every period | move the node (closer to the end bell, bare metal) and repeat, or log more days |
| FAIL | no channel separates reliably as mounted | try other mounting points first; if none works, that is the finding and goes in the submission as it is |
| NO DATA | not enough labelled windows | log longer |

6. Then do the real install calibration on the node itself (hold 3 s with the pump off, follow the lights). The
   node prints `calibration: accelerometer GOOD (0.98), microphone GOOD (0.99)` or similar. That printout is the
   second piece of V3 evidence.

Record for the write-up: the node's mounting, the pump's size and type, the number of sessions and days, the
train_classifier printout, and the on-device calibration verdicts. Do not summarise a FAIL as a pass.

## Stage 9: the real node replaces the fake node (gate: validation V4)

1. Run the server with the real site profile and secrets (`docs/INTERFACES.md`, section 3), with a token and a
   log file, and point the node's `SERVER_URL` at it.
2. Put the node on a pump the operator has agreed to, and let it run through a few real start/stop cycles. The
   dashboard should follow the pump within a few seconds of each change, and the evidence log should show each change.
3. Repeat the drills with the real node as the witness. Use a **bench pump or motor you control** for anything
   that switches a pump, never the plant's real controls:
   - pump switched off while the screen keeps claiming it runs (the dashboard's Drill Mode shows the screen side
     of this; here the node supplies the real witness);
   - power to the node's mains-sense circuit removed (if built): the dashboard must show backup power, not an alarm;
   - node unplugged: amber ("Witness Node ... has gone quiet") within about 30 s.
4. Measure from the moment of the physical change to amber and to red. Compare with the simulated numbers in
   `results/v2_drills.md`; they are the target, not the result.

## What has not been tested (read this before claiming anything)

| not tested | why it matters | where it gets tested |
|---|---|---|
| the ESP32 sketch running (I2S, I2C, Wi-Fi, flash storage, HTTP) | it compiles for the ESP32 (esp32 core 3.3.12, real compiles found and fixed a name clash and an attribute the Arduino IDE rejects), passes the computer tests, and **has booted on a real ESP32-S board** (see "Stage 7 progress" below). What it reads from the sensors, Wi-Fi to the server and everything involving a pump are not yet verified; the first full run may still need small fixes | stage 7 |
| whether real pump vibration and sound separate on from off | all node tests use synthetic signals | stage 8, V3 |
| the accelerometer's actual sample rate | the hum bands assume 1000 Hz | stage 7, `status` |
| HTTPS (`USE_TLS 1`, optional `USE_MTLS 1`) | server side tested with real certificates; node side compile-checked only, never run on a board; a plain-HTTP node on a private network is the tested path | stage 7, optional |
| the mains-sense circuit | needs two resistors and two diodes; `HAVE_MAINS_SENSE` is 0 until built | stage 9 |
| offline event buffering (LittleFS ring + backfill) | 128-slot CRC-protected LittleFS ring (`hw_buffer.h`) and signed `POST /api/node/backfill` endpoint are built and host-tested (`tests/test_node_backfill.py`, `evbuf_pending` / `backfill_sent` in `status`); physical ESP32 power-loss testing is pending | stage 7 / 9 |
| the alert queue and the Emergency view in a real outage | tested against stand-in alert servers that hang, refuse and come back, against a live ntfy server (`results/ntfy_live.md`), and in a browser against a simulated plant; never in a real utility outage | pilot, or stage 9 |
| reading a real SCADA system | read-only Modbus TCP, passive RX-only Modbus RTU serial eavesdropping, OPC UA and historian CSV adapters exist (`hydrowitness/adapters/`, `docs/ADAPTERS.md`) and are unit/simulation tested; no real PLC or utility SCADA server has been tried yet | site work |
| direct-pumping sites (no storage tank) | needs response curves per site from an EPANET model of that site: `tools/make_response_curves.py` makes them (tested on a small synthetic model only; no real direct-pumping site, and the curves are only as good as the model) | tool built; no site tried |
| the numbers on a real system | every drill and false-alarm figure is from a simulated plant and simulated nodes | a pilot |

Known gaps against the project document, to correct there: the accelerometer bands are 20-250 Hz (the MPU6050's
own low-pass is about 260 Hz), not 20-500 Hz; a careful forgery on its own reaches amber within about 90 s but
reaches red only when an operator looks (around 2 minutes), so the "red within 2 minutes with a node witness"
target holds only with an operator; a valve closed out of sight stays amber (customer reports can never make red
alone, by design); mains-sense is a small addition to the parts list.
