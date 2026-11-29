import multiprocessing
import time
from decimal import Decimal

import pytest

from tools import worker
from tools.base import Tool, ToolInputError, ureg
from tools.units.unit_converter import UnitConverter


class SleepyTool(Tool):  # module level so the worker process can import it
    slug = name = domain = summary = "sleepy"

    def compute(self, seconds):
        time.sleep(seconds)


class CrashingTool(Tool):
    slug = name = domain = summary = "crashing"

    def compute(self):
        return 1 / 0


def test_returns_result_from_worker_process():
    values = {"value": Decimal("12"), "category": "length", "from_unit": "inch",
              "to_unit": "centimeter"}
    result = worker.compute(UnitConverter(), values)
    assert result.answer_display == "30.48 cm"
    # Pint quantities must come back attached to the app's registry, not Pint's default.
    assert result.answer.to("mm").magnitude == pytest.approx(304.8)
    assert result.answer._REGISTRY is ureg


def test_input_errors_pass_through():
    values = {"value": Decimal("1"), "category": "advanced", "from_unit": "m", "to_unit": "s"}
    with pytest.raises(ToolInputError, match="Can't convert"):
        worker.compute(UnitConverter(), values)


def test_runaway_computation_is_killed():
    start = time.perf_counter()
    with pytest.raises(ToolInputError, match=r"longer than 0\.5 s"):
        worker.compute(SleepyTool(), {"seconds": 30}, timeout=0.5)
    assert time.perf_counter() - start < 3
    assert multiprocessing.active_children() == []  # the worker process is gone


def test_unexpected_errors_are_raised_not_hidden():
    with pytest.raises(RuntimeError, match="ZeroDivisionError"):
        worker.compute(CrashingTool(), {})


def test_default_timeout_is_five_seconds():
    assert worker.TIMEOUT_SECONDS == 5
