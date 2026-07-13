import asyncio, sys, os, random, pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from src.runners.parallel import (
    DistributedExecutionRunner, AITestCase, ExecutionStatus,
    compare_model_outputs, OutputComparison,
)

_rng = random.Random(42)

async def always_pass(): return "ok"
async def always_fail(): raise AssertionError("Expected failure")
async def sometimes_fail():
    if _rng.random() < 0.5:
        raise AssertionError("Flaky!")
    return "ok"

@pytest.mark.asyncio
async def test_always_pass():
    runner = DistributedExecutionRunner(workers=2)
    report = await runner.run_suite([AITestCase("pass", always_pass, retries=3)], "test")
    assert report.results[0].status == ExecutionStatus.PASS
    assert report.results[0].pass_rate == 1.0

@pytest.mark.asyncio
async def test_always_fail():
    runner = DistributedExecutionRunner(workers=2)
    report = await runner.run_suite([AITestCase("fail", always_fail, retries=3)], "test")
    assert report.results[0].status == ExecutionStatus.FAIL
    assert report.results[0].pass_rate == 0.0

@pytest.mark.asyncio
async def test_parallel_execution():
    import time
    async def slow(): await asyncio.sleep(0.1); return "ok"
    tests = [AITestCase(f"t{i}", slow, retries=1) for i in range(8)]
    runner = DistributedExecutionRunner(workers=4)
    t0 = time.perf_counter()
    report = await runner.run_suite(tests, "parallel")
    elapsed = time.perf_counter() - t0
    # 8 tests at 0.1s each = 0.8s serial; parallel should be faster
    assert elapsed < 0.7, f"Expected parallel speedup, took {elapsed:.2f}s"
    assert report.total == 8

@pytest.mark.asyncio
async def test_timeout_detection():
    async def hangs(): await asyncio.sleep(999)
    runner = DistributedExecutionRunner(workers=1)
    report = await runner.run_suite(
        [AITestCase("timeout_test", hangs, timeout_seconds=0.1, retries=1)], "test"
    )
    assert report.results[0].status == ExecutionStatus.ERROR

@pytest.mark.asyncio
async def test_output_comparison():
    async def m_a(p): return f"neural network answer to {p}"
    async def m_b(p): return f"neural network answer to {p}"  # identical
    comps = await compare_model_outputs(["test prompt"], m_a, m_b)
    assert comps[0].similarity == pytest.approx(1.0)
    assert not comps[0].diverged

@pytest.mark.asyncio
async def test_output_comparison_different():
    async def m_a(p): return "cats dogs birds"
    async def m_b(p): return "x y z q w e r t y"
    comps = await compare_model_outputs(["q"], m_a, m_b)
    assert comps[0].similarity < 0.5
