# HydroWitness 3D-Printable Witness Node Enclosure

Open-source 2-piece protective enclosure matching the Witness Node V3 concept shell (`112 × 74 × 38 mm`) using **zero extra electronic components** — designed for the exact ESP32 DevKit V1, MPU-6050, GY-SPH0645LM4H/INMP441 microphone, 3 LEDs, tactile `CAL` button, and buzzer already on the prototype board.

## Files

- `witness_node_enclosure.scad` — Parametric OpenSCAD CAD source (editable dimensions, screw sizes, and clamp channel).
- `witness_node_base.stl` — Slicer-ready watertight base tray (`112 × 74 × 24 mm`) with internal rigid MPU-6050 vibration-transfer boss, ESP32 support rails, 4 M3 corner screw bosses, side microphone acoustic grille, USB power cutout, and perimeter gasket step.
- `witness_node_lid.stl` — Slicer-ready watertight top lid (`112 × 74 × 14 mm`) with 18 mm center hose-clamp/zip-tie strap channel + retention ribs, 4 countersunk M3 corner holes, `CAL` button opening, and 3 × 5.2 mm LED domes (Green / Amber / Red).

Regenerate & verify watertightness of both STL meshes:

```bash
python tools/build_enclosure_stl.py
python tools/build_enclosure_stl.py --check
```

## Recommended 3D Print Settings (School / Makerspace Printer)

- **Material:** PETG or ABS (moisture-resistant for damp pump rooms; PLA works for indoor bench/demo builds).
- **Orientation:** Base flat on floor; lid flipped upside-down (top face on build plate) for **zero supports**.
- **Layer height:** `0.20 mm` · **Walls:** `4` perimeters · **Infill:** `25%` gyroid.
- **Fasteners & sealing:** 4 × `M3 × 16 mm` stainless screws; optional 1.5 mm silicone cord or printed TPU strip in the lid step for splash resistance; stainless hose clamp or heavy zip-tie through the top center channel.
- **Vibration mounting rule:** Secure the MPU-6050 firmly onto the flat internal vibration boss with electrical tape under its solder pins so motor vibration transfers rigidly through the 3 mm bottom wall.
