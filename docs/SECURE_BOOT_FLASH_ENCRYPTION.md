# Hardening a Witness Node: flash encryption, secure boot, firmware attestation (audit item 7)

**Status: planned, not done, not tested.** Nothing here has been run on a board. These steps burn eFuses, which can never be undone:
a mistake can make a board permanently unusable. Do them on a board you can afford to lose first, never on your only demo unit.

## Why
The node's HMAC secret (and, with mutual TLS, its private key) sits in flash. Without flash encryption anyone holding the board can
read it. Without secure boot, anyone holding the board can load different firmware. The firmware hash the node reports today
(`f`) is a label the node itself writes, so it proves nothing against a modified node.

## What to do (a human, with Espressif's documentation open)
1. Pick the exact chip (ESP32 or ESP32-S3) and read Espressif's current pages for **flash encryption**, **secure boot** and
   **security download mode** for that chip revision. Commands and fuse names differ between chips and tool versions; this repository
   does not copy them because they could not be checked here.
2. The stock Arduino-ESP32 bootloader does not enable these on its own. You need a build that does (Espressif's ESP-IDF, or a custom
   Arduino core build). Settle that first; it decides how much of the sketch has to move.
3. Practise first on a spare board in the **development** mode Espressif describes (it can be undone a limited number of times).
   Only then use release mode, on the board you intend to ship.
4. Keep the signing key offline, backed up twice. Losing it means you can never update that board again.
5. Afterwards read the chip's fuses (`espefuse summary`, read-only) and run:
   `python tools/harden_node.py check fuses.txt`
   It reports whether flash encryption, secure boot, JTAG disable and restricted download mode appear ON. It reads a text file and
   changes nothing.

## Firmware attestation (what is and is not built)
* Built: the node reports a firmware tag `f`, signed together with every message.
* Not built: proof that the running code is the code you released. With secure boot on, only firmware signed by your key will run,
  which is the practical form of this. Remote attestation beyond that needs a secure element and is out of scope for now.

## What you must record
Date, chip revision, which steps were done on which board, the output of the checker, and where the signing key is stored. Until
that exists, say "hardening designed, not applied" in every talk, page and answer.
