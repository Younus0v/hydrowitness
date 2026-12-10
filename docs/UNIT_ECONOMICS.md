# Hardware unit economics (audit item 46)

**Status: not backed by receipts.** The figures below are catalogue-level targets. A fully loaded cost needs purchase receipts and supplier quotes that only a person who buys the parts can supply. The model that uses them is `docs/FINANCIAL_MODEL.md` (`results/financial_model.md`).

| Line | Per node | Label | What replaces it |
|---|---|---|---|
| Parts (ESP32, genuine MPU6050, GY-SPH0645LM4H, LEDs, buzzer, button, power parts) | about $40 delivered at about 100 units | ASSUMPTION | The receipts from the teammate ordering the first set (`docs/WIRING.md` parts list) and a bulk quote |
| PCB fabrication and assembly | included in the $35 assembly + enclosure line | ASSUMPTION | A quote from a board house for the v2 design (`docs/HARDWARE_V2_SPEC.md`) |
| IP65/NEMA 4X enclosure, cable gland, mounting clamp | included in the $35 line | ASSUMPTION | A catalogue price and a quote |
| Radio/safety compliance (FCC, UL) | startup cost $5,000 in the model, not per unit | NEEDS BUYER INPUT | A test-lab quote. Using a pre-certified ESP32 module may reduce testing; ask the lab |
| Backup power (battery, charger) | not in the $40 | NEEDS BUYER INPUT | A part choice and price |
| Shipping, first-year support | $25 | ASSUMPTION | Actual freight and support time |
| Installation | $0 (customer clamps it on) | ASSUMPTION | A trial install with a real operator |

**Do this to close the item:** keep every receipt (photo and total) in one folder, list each part with supplier and price in a sheet, and replace each ASSUMPTION above with the real number. Until then, say "target parts cost" and never "our cost".
