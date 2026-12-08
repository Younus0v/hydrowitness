# Witness Node v2 specification (audit item 23)

**Status: a specification, not a built board.** Nothing here has been fabricated or tested. The audit item is closed only when a board is built in an enclosure and
passes the checks at the end. Pins match `firmware/witness_node/config.h`.

## Goal
A pump-room node on one printed circuit board in a sealed enclosure, clamped to the outside of the pump, powered from a protected supply with battery backup.

## Block diagram
`24 V or 5 V input -> surge protection -> fuse -> buck regulator -> 3.3 V rail -> ESP32 module`, with `battery charger -> backup cell -> rail`, `mains-sense divider -> ADC pin`, `MPU6050 (I2C)`, `INMP441 (I2S)`, `button`, `3 LEDs`, `buzzer`.

## Connections (from the firmware)
| Function | ESP32 pin | Part |
|---|---|---|
| I2C SDA / SCL | 21 / 22 | MPU6050 |
| I2S bit clock / word select / data | 14 / 15 / 32 | INMP441 |
| Button | 4 | 6 mm switch to ground, internal pull-up |
| LED green / amber / red | 25 / 26 / 33 | each with a 330 ohm resistor |
| Buzzer | 27 | active piezo, driven by a 2N2222/BC547 with a 1 kohm base resistor |
| Mains sense | 34 (ADC1, input only) | 100k/100k divider from the wall-side 5 V rail; see `docs/WIRING.md` |

## Changes from the breadboard
1. **Power:** wide-input buck (9 to 36 V in) so a 12 or 24 V control supply can feed it; a TVS diode across the input, a resettable fuse, and reverse-polarity protection.
2. **Backup:** a single lithium cell with a protected charger and power-path so the node runs through an outage. The cell must stay inside the enclosure's rated temperature range.
3. **Mains sense:** isolate it from the mains by sensing the low-voltage side of the supply, as the firmware assumes (`MAINS_LOST_MV`).
4. **Sensors:** a genuine MPU6050 (WHO_AM_I must read 0x68) soldered to the board, mounted rigidly to the clamp plate; the microphone behind a vent membrane and a gasket, away from the plastic wall.
5. **Connectors:** a cable gland for power and a sealed connector for the optional wired uplink. No bare jumper wires.
6. **Wired option:** footprint for an RS-485 or Ethernet module so a node can avoid Wi-Fi (audit item 8). Not built.

## Enclosure
Target IP65 / NEMA 4X rating, UV-stable, with a stainless hose clamp and a rigid plate. The rating comes from the enclosure maker's data sheet; **our assembled unit has not been tested**.

## Bill of materials (price column left for real quotes)
| Part | Qty | Price |
|---|---|---|
| ESP32-WROOM-32 module or DevKit | 1 | quote needed |
| MPU6050 (genuine) | 1 | quote needed |
| INMP441 | 1 | quote needed |
| Wide-input buck, TVS, fuse, reverse-protection | 1 set | quote needed |
| Battery charger + cell + connector | 1 set | quote needed |
| LEDs, resistors, transistor, buzzer, button | 1 set | quote needed |
| Enclosure, gland, membrane, clamp | 1 set | quote needed |
| PCB fabrication and assembly | 1 | quote needed |

## Acceptance tests (a person with the unit does these)
1. Boots, prints WHO_AM_I = 0x68, 1 kHz vibration capture with zero FIFO errors for one hour.
2. Runs one hour on the backup cell with the supply unplugged; mains-lost is reported.
3. Survives a bench surge test and a spray test at the level the enclosure data sheet claims (a lab does the formal rating).
4. Runs a full calibration on a real pump and reports a signed message accepted by the server (`docs/PUMP_TEST_PROTOCOL.md`).
5. Photos of the build and a log of every test, kept with the receipts.
