# Commercial Pilot BOM & Enclosure Reference Quotes (100-Unit Tier)

**Checked:** December 17, 2026  
**Purpose:** Substantiate the target commercial COGS assumptions in `tools/financial_model.py` (`$40.00` electronics/power + `$35.00` custom PCB assembly, secure element & IP65/NEMA 4X enclosure = `$75.00` factory-built unit before `$25.00` shipping/Year-1 warranty = `$100.00` loaded COGS) using dated, publicly verifiable 100-unit distributor and manufacturer catalog benchmarks.

*Honesty note: These are dated public catalog/distributor reference prices (DigiKey, Polycase, Bud Industries, JLCPCB) plus engineering allowances for custom CNC cutouts and power sub-assemblies — **not** signed turn-key factory purchase orders yet. Prototype single-unit bench receipts from RadioMart.kz are tracked separately for prototype verification.*

---

## 1. Active Commercial Component Upgrade & 100-Unit DigiKey / LCSC Benchmarks

Checking DigiKey lifecycle status on Dec 17, 2026 confirmed that two hobby breakout components used on our breadboard prototype (`MPU-6050` and bare `SPH0645LM4H-B`) are legacy/obsolete for new commercial board spins. The 100-unit pilot production BOM therefore specifies **Active, in-production industrial equivalents** with identical MCU/firmware architecture:

| Subsystem | Commercial Pilot Part (Lifecycle Status) | Distributor / Source | Unit Price @ Qty 100 (USD) | Notes |
|---|---|---|---:|---|
| **MCU + Wi-Fi + BLE** | `ESP32-WROOM-32E-N8` (Active) | DigiKey (`LCSC/JLCPCB` $2.65–$4.27) | **$4.10 – $4.18** | 8 MB flash; replaces prototype DevKit module |
| **Hardware Key Storage** | Microchip `ATECC608B` CryptoAuthentication IC (Active) | DigiKey (`LCSC` $0.70–$0.90) | **$0.75 – $0.80** | Hardware-protected HMAC/ECDSA key storage |
| **3-Axis / 6-Axis Vibration IMU** | TDK InvenSense `ICM-42688-P` (Active) | DigiKey (Cut Tape / Digi-Reel) | **$3.66** | Low-noise active replacement for prototype MPU-6050 |
| **Digital MEMS Microphone** | Syntiant/Knowles `SPH0644LM4H-1` PDM (Active) *(or `ICS-43434` I2S $2.21–$2.32)* | DigiKey | **$1.02** *(or $2.32)* | Active production digital MEMS acoustic sensor |
| **Power, Backup & UI Parts** | 5 V industrial wall supply + LiFePO4/backup charger circuit, active piezo buzzer, 3 LEDs, IP65 tactile `CAL` switch, passives, cable gland, stainless hose clamp | Distributor estimate (`ASSUMPTION`) | **$12.00 – $16.00** | Formal turn-key kitting quote pending PCB layout |
| **Subtotal: Electronics & Hardware (`node_parts`)** | | **Verified core + conservative allowance** | **$21.53 – $25.96** | **Model uses `$40.00` (+$14.04 to +$18.47 safety cushion)** |

---

## 2. IP65 / NEMA 4X Enclosure & Turn-Key PCBA Reference Quotes (100-Unit Tier)

| Manufacturing Item | Reference Vendor & SKU | Specifications | Unit Price @ Qty 100 (USD) | Notes |
|---|---|---|---:|---|
| **IP65 / NEMA 4X ABS Enclosure (Option A)** | **Polycase `WA-23`** *(or `WA-22` narrow)* | `4.5 × 3.5 × 2.1 in` (`115 × 90 × 55 mm`), dark gray flame-retardant ABS, silicone rubber gasket, IP65 / NEMA 1, 2, 4, 4X, 12, 13 | **$10.00 – $14.00** | Polycase catalog 100-unit tier; optional factory CNC cutouts extra |
| **IP65 / NEMA 4X ABS Enclosure (Option B)** | **Bud Industries `PN-1323-DG`** | `4.53 × 3.54 × 2.17 in`, UL94-HB dark gray ABS, brass inserts + silicone sponge gasket, IP65 / NEMA 4X | **$12.00 – $16.00** | Major distributors (DigiKey / Mouser / Newark) 100-unit tier |
| **4-Layer PCB Fab + SMT Assembly** | **JLCPCB Turn-Key PCBA** | Economic/Standard SMT (`$8–$30` one-time setup + `$0.0015–$0.007`/solder joint + 4-layer PCB fab amortized over 100 boards) | **$4.00 – $8.00** | Exact Gerber/BOM upload needed for binding quote |
| **Enclosure CNC Machining / Waterproof Membrane** | Polycase / local CNC + ePTFE acoustic vent | Button, LED, cable-gland & waterproof acoustic-vent cutouts | **$3.00 – $5.00** | Allowance (`ASSUMPTION`) |
| **Subtotal: Assembly & Enclosure (`node_assembly_enclosure`)** | | **Verified enclosure + PCBA + cutout allowance** | **$17.00 – $29.00** | **Model uses `$35.00` (+$6.00 to +$18.00 safety cushion)** |

---

## 3. Reconciliation Against `results/financial_model.json`

| Cost Line (`tools/financial_model.py`) | Financial Model Budget | 100-Unit Catalog Roll-Up | Conservative Cushion |
|---|---:|---:|---:|
| Electronics & power parts (`node_parts`) | `$40.00` | `$21.53 – $25.96` | `+$14.04` to `+$18.47` |
| PCB assembly & IP65 enclosure (`node_assembly_enclosure`) | `$35.00` | `$17.00 – $29.00` | `+$6.00` to `+$18.00` |
| Shipping, provisioning & Year-1 warranty (`node_ship_support_yr1`) | `$25.00` | `$25.00` (`ASSUMPTION`) | `$0.00` |
| **Total Loaded Unit COGS** | **`$100.00`** | **`$63.53 – $79.96`** | **`+$20.04` to `+$36.47` margin buffer** |

**Takeaway:** At our target commercial price of **`$299.00/node`** (less `$8.97` payment fee = `$290.03` net revenue), the financial model's conservative `$100.00` loaded COGS (`63.6%` gross margin, `$190.03` gross profit/node) includes a **`$20–$36/node` cost buffer** above dated 100-unit distributor benchmarks, protecting unit economics against freight, tariff, or low-volume CNC surcharge variances.

## 4. Early Prototype Manufacturing Sponsorship Offer (Dec 18, 2026)

On December 18, 2026, **PCBWay** (`sponsor@pcbway.com`, Overseas Marketing Team) reviewed HydroWitness and formally invited the team to apply to the **PCBWay Future Innovators Program**, which provides **50% off eligible manufacturing costs up to `$200 USD`** in PCBWay account credit covering custom PCB fabrication, PCBA, 3D printing, and CNC/sheet-metal prototyping (excluding shipping, taxes, and non-manufacturing fees). While not modeled into commercial 100-unit COGS above, this reduces out-of-pocket cash needed for our initial 5-unit pilot PCB and enclosure spin once schematic layout is finalized.
