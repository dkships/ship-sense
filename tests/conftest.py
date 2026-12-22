"""Session-level test hygiene."""
import os
import shutil
from pathlib import Path

import pytest

OUTPUTS = Path(__file__).resolve().parent.parent / "outputs"


@pytest.fixture(scope="session", autouse=True)
def _clean_pytest_outputs():
    """Tests write real run dirs under outputs/pytest*; drop them at session end
    so the outputs tree doesn't grow by one set per pytest invocation forever.
    scripts/test_parallel.py runs several sessions at once and does this itself
    when the last one ends: one session must not drop another's folders."""
    yield
    if os.environ.get("SHIP_SENSE_PARALLEL_TESTS"):
        return
    for p in OUTPUTS.glob("pytest*"):
        if p.is_dir():
            shutil.rmtree(p, ignore_errors=True)
