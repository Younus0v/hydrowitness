// HydroWitness Witness Node — Open-Source 3D-Printable 2-Piece Enclosure
// Matches the Witness Node V3 concept geometry using zero extra electronic parts:
//   - Outer envelope: 112 x 74 x 38 mm (base 24 mm + lid 14 mm)
//   - Center 18 mm clamp/zip-tie strap channel with twin retention ribs
//   - 4 corner M3 bolt bosses (countersunk lid, 3.0 mm pilot holes in base)
//   - Top CAL tactile button bore + 3 x 5.2 mm LED domes (Green / Amber / Red)
//   - Side acoustic microphone grille + USB power cable port
//   - Rigid internal MPU-6050 boss bonded directly to base floor for clean vibration coupling
//
// Print flat (lid upside-down) in PETG or ABS, 0.20 mm layer height, 4 walls, 25% infill, no supports.

$fn = 36;

// --- Parametric dimensions (mm) ---
W = 112;
D = 74;
H_BASE = 24;
H_LID = 14;
WALL = 3.0;
CORNER_R = 6.0;
SCREW_INSET = 7.5;
BOSS_R = 4.2;
SCREW_PILOT_R = 1.45;  // M3 self-tapping or heat-set adjust
SCREW_CLEAR_R = 1.7;
SCREW_HEAD_R = 3.1;

module rounded_box(w, d, h, r) {
  hull() {
    for (x = [r, w - r], y = [r, d - r])
      translate([x, y, 0]) cylinder(h = h, r = r);
  }
}

module base_tray() {
  difference() {
    union() {
      // Outer shell
      rounded_box(W, D, H_BASE, CORNER_R);
    }
    // Inner cavity
    translate([WALL, WALL, WALL])
      rounded_box(W - 2 * WALL, D - 2 * WALL, H_BASE, max(2, CORNER_R - WALL));
    // Perimeter silicone gasket step (1.5 mm wide x 2 mm deep)
    translate([WALL / 2, WALL / 2, H_BASE - 2.0])
      rounded_box(W - WALL, D - WALL, 3.0, max(2.5, CORNER_R - WALL / 2));
    // USB / power cable port on right wall (X = W)
    translate([W - WALL - 2, D / 2 - 7, WALL + 3])
      cube([WALL + 4, 14, 9]);
    // Side acoustic microphone grille holes (3 x 3 array on right wall)
    for (iy = [-1 : 1], iz = [-1 : 1])
      translate([W - WALL - 2, 18 + iy * 3.5, 11 + iz * 3.5])
        rotate([0, 90, 0]) cylinder(h = WALL + 4, r = 1.0);
  }

  // Internal corner M3 bosses
  for (x = [SCREW_INSET, W - SCREW_INSET], y = [SCREW_INSET, D - SCREW_INSET])
    difference() {
      translate([x, y, WALL]) cylinder(h = H_BASE - WALL - 2.0, r = BOSS_R);
      translate([x, y, WALL + 2]) cylinder(h = H_BASE, r = SCREW_PILOT_R);
    }

  // Rigid MPU-6050 vibration coupling pad (direct solid path to flat bottom wall)
  translate([68, 22, WALL]) cube([24, 18, 2.5]);
  // ESP32 DevKit V1 support rails
  translate([16, 20, WALL]) cube([56, 3.0, 4.0]);
  translate([16, 48, WALL]) cube([56, 3.0, 4.0]);
}

module top_lid() {
  difference() {
    union() {
      rounded_box(W, D, H_LID, CORNER_R);
      // Twin hose-clamp / zip-tie retention ribs framing an 18 mm center channel
      translate([W / 2 - 11.5, 4, H_LID]) cube([2.5, D - 8, 2.5]);
      translate([W / 2 + 9.0, 4, H_LID]) cube([2.5, D - 8, 2.5]);
      // Raised CAL + LED bezel pad
      translate([69, 17, H_LID]) rounded_box(30, 34, 1.5, 4.0);
    }
    // Hollow underside leaving solid top roof
    translate([WALL + 0.3, WALL + 0.3, -1])
      rounded_box(W - 2 * WALL - 0.6, D - 2 * WALL - 0.6, H_LID - WALL + 1, max(2, CORNER_R - WALL));
    // 4 countersunk M3 corner screw holes
    for (x = [SCREW_INSET, W - SCREW_INSET], y = [SCREW_INSET, D - SCREW_INSET]) {
      translate([x, y, -1]) cylinder(h = H_LID + 4, r = SCREW_CLEAR_R);
      translate([x, y, H_LID - 3.5]) cylinder(h = 6, r = SCREW_HEAD_R);
    }
    // Center CAL tactile button opening (12 mm diameter)
    translate([84, 30, -1]) cylinder(h = H_LID + 5, r = 6.0);
    // 3 status LED openings (Green, Amber, Red — 5.2 mm diameter)
    for (ix = [-7.5, 0, 7.5])
      translate([84 + ix, 43, -1]) cylinder(h = H_LID + 5, r = 2.6);
  }
}

// Render both parts side by side for preview; comment out one to export individually
base_tray();
translate([0, D + 14, 0]) top_lid();
