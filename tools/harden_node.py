"""Check how far a Witness Node's chip has been hardened, from the text `espefuse summary` prints.

  espefuse.py --port COM5 summary > fuses.txt          (read-only; burns nothing)
  python tools/harden_node.py check fuses.txt

This tool only READS text. It never talks to the chip and never burns anything. Burning fuses cannot be undone, and a wrong step can
make the board unusable, so those steps stay with you: follow Espressif's current documentation for your exact chip and revision
(docs/SECURE_BOOT_FLASH_ENCRYPTION.md lists what to read and what to decide first). Field names differ between chip families and
tool versions; a line this tool cannot find is reported as "not found", never as "off".
"""
import re
import sys

# label -> (field names tried, meaning). A fuse counts as "set" when its value is not zero / not False.
CHECKS = [
    ("Flash encryption", ["FLASH_CRYPT_CNT", "SPI_BOOT_CRYPT_CNT"], "flash contents (secrets, models) are encrypted on the chip"),
    ("Secure boot", ["ABS_DONE_1", "ABS_DONE_0", "SECURE_BOOT_EN"], "only firmware signed with your key will start"),
    ("JTAG debugging off", ["JTAG_DISABLE", "DIS_PAD_JTAG", "DIS_USB_JTAG", "HARD_DIS_JTAG"], "nobody can attach a debugger to read memory"),
    ("ROM download mode restricted", ["UART_DOWNLOAD_DIS", "DIS_DOWNLOAD_MODE", "ENABLE_SECURITY_DOWNLOAD"], "the serial bootloader cannot be used to read the flash"),
]


def parse(text):
    """Returns {field: raw value text} for every `NAME (...) = value` style line."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*([A-Z0-9_]+)\s.*?=\s*([^\s(]+)", line)
        if m and m.group(1) not in out:
            out[m.group(1)] = m.group(2)
    return out


def is_set(v):
    v = v.strip().lower()
    return v not in ("0", "false", "0b0", "0x0", "0b000", "none", "")


def check(text):
    fields = parse(text)
    rows = []
    for label, names, meaning in CHECKS:
        found = [(n, fields[n]) for n in names if n in fields]
        if not found:
            rows.append((label, "not found", meaning, None))
        else:
            on = any(is_set(v) for _, v in found)
            rows.append((label, "SET" if on else "off", meaning, found))
    return rows


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if len(argv) != 2 or argv[0] != "check":
        print(__doc__)
        return 2
    rows = check(open(argv[1], encoding="utf-8", errors="replace").read())
    for label, status, meaning, found in rows:
        extra = "  (" + ", ".join(f"{n}={v}" for n, v in found) + ")" if found else ""
        print(f"{label:30s} {status:10s}{extra}\n    {meaning}")
    print("\nThis shows what the fuse dump says. It does not prove the firmware is genuine or that the secrets are unreadable.")
    return 0 if all(r[1] == "SET" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
