import os
"""CI must not let a skipped test pass as if it had run."""
import subprocess
import sys
import textwrap

from tests.conftest import is_allowed_skip


# Windows needs SYSTEMROOT (and TEMP) in the child environment or Python cannot start its network layer.
_OS = {k: v for k, v in os.environ.items() if k in ("SYSTEMROOT", "SystemRoot", "TEMP", "TMP", "WINDIR")}


def test_only_optional_skips_are_allowed():
    assert is_allowed_skip("optional: set HW_NTFY_URL to run against a real server")
    assert not is_allowed_skip("needs a C++ compiler")
    assert not is_allowed_skip("could not import 'wntr'")


def test_a_skip_fails_the_run_on_ci_and_an_optional_one_does_not(tmp_path):
    src = open("tests/conftest.py").read()
    (tmp_path / "conftest.py").write_text("import os\n" + src[src.index("# --- No silently skipped"):])    # only the skip policy
    (tmp_path / "test_a.py").write_text(textwrap.dedent('''
        import pytest
        def test_ok(): pass
        @pytest.mark.skip(reason="optional: needs outside equipment")
        def test_optional(): pass
    '''))
    ok = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_a.py"], cwd=tmp_path,
                        env={"HW_FAIL_ON_SKIP": "1", "PATH": "/usr/bin:/bin", **_OS}, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stdout
    (tmp_path / "test_b.py").write_text('import pytest\n@pytest.mark.skip(reason="needs a C++ compiler")\ndef test_x(): pass\n')
    bad = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_b.py"], cwd=tmp_path,
                         env={"HW_FAIL_ON_SKIP": "1", "PATH": "/usr/bin:/bin", **_OS}, capture_output=True, text=True)
    assert bad.returncode == 1 and "SKIPPED TESTS ARE NOT ALLOWED" in bad.stdout
    free = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_b.py"], cwd=tmp_path,
                          env={"PATH": "/usr/bin:/bin", **_OS}, capture_output=True, text=True)
    assert free.returncode == 0                                         # outside CI a skip is just a skip
