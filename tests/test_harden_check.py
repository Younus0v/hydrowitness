import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), "tools"))
import harden_node  # noqa: E402

OFF = """FLASH_CRYPT_CNT (BLOCK0) Flash encryption mode counter = 0 R/W (0b000)
ABS_DONE_1 (BLOCK0) Secure boot V2 enabled = False R/W (0b0)
JTAG_DISABLE (BLOCK0) Disable JTAG = False R/W (0b0)
UART_DOWNLOAD_DIS (BLOCK0) Disable UART download mode = False R/W (0b0)
"""
ON = OFF.replace("counter = 0", "counter = 1").replace("= False", "= True")


def test_unhardened_dump_reads_off(tmp_path):
    rows = {r[0]: r[1] for r in harden_node.check(OFF)}
    assert set(rows.values()) == {"off"}


def test_hardened_dump_reads_set():
    assert {r[1] for r in harden_node.check(ON)} == {"SET"}


def test_missing_fields_are_not_found_rather_than_off():
    rows = {r[0]: r[1] for r in harden_node.check("MAC (BLOCK1) = aa:bb:cc\n")}
    assert set(rows.values()) == {"not found"}


def test_exit_code_and_usage(tmp_path):
    f = tmp_path / "f.txt"
    f.write_text(OFF)
    assert harden_node.main(["check", str(f)]) == 1
    f.write_text(ON)
    assert harden_node.main(["check", str(f)]) == 0
    assert harden_node.main([]) == 2
