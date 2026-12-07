import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import pytest  # noqa: E402

from hydrowitness.demo import DEMO_SECRETS, demo_profile  # noqa: E402


@pytest.fixture
def profile():
    return demo_profile()


@pytest.fixture
def secrets():
    return dict(DEMO_SECRETS)


# --- No silently skipped tests in CI -----------------------------------------------------------------------------------------
# A skipped test is a check that did not run. On CI (CI is set) or with HW_FAIL_ON_SKIP=1, any skip fails the run unless its
# reason starts with "optional:" (a check that needs outside equipment, such as a real ntfy server). This is what keeps "the 49 C++
# firmware tests ran" true: without a compiler they would skip, and now that fails instead.
def _fail_on_skip() -> bool:
    return bool(os.environ.get("HW_FAIL_ON_SKIP") or os.environ.get("CI")) and os.environ.get("HW_FAIL_ON_SKIP") != "0"


def is_allowed_skip(reason: str) -> bool:
    return reason.strip().lower().startswith("optional:")


def pytest_sessionstart(session):
    session.config._hw_bad_skips = []


def pytest_runtest_logreport(report):
    if report.skipped and _fail_on_skip():
        reason = report.longrepr[2] if isinstance(report.longrepr, tuple) else str(report.longrepr)
        reason = reason.removeprefix("Skipped: ")
        if not is_allowed_skip(reason):
            _BAD.append(f"{report.nodeid}: {reason}")


_BAD: list[str] = []


def pytest_sessionfinish(session, exitstatus):
    if _BAD and exitstatus == 0:
        print("\n\nSKIPPED TESTS ARE NOT ALLOWED ON CI (a skipped test is a check that did not run):")
        for b in _BAD:
            print("  ", b)
        session.exitstatus = 1
