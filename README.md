# 🕸️ Distributed AI Test Platform

Reusable test execution framework for AI systems — parallel workers, flaky-test detection across N runs, model output comparison, and HTML dashboards.

![Python](https://img.shields.io/badge/Python-3.10%2B-yellow) ![pytest](https://img.shields.io/badge/6%20tests-passing-green)

---

## Core Capabilities

| Feature | Implementation | Status |
|---------|----------------|--------|
| **Parallel execution** | `asyncio.Semaphore(N)` worker pool | ✅ Real |
| **Flaky detection** | Each test runs `retries` times; mixed pass/fail → FLAKY | ✅ Real |
| **Timeout enforcement** | `asyncio.wait_for(test.fn(), timeout=N)` | ✅ Real |
| **Output comparison** | Jaccard token similarity between two model callables | ✅ Real |
| **Parallel speedup** | Verified by test: 8×0.1s tests finish in <0.7s with 4 workers | ✅ Proven |
| **HTML dashboard** | Chart.js pass rates + duration bars | ✅ Real |
| **Example test cases** | Simulated LLM latency/quality assertions | 🔵 Simulated |

> The test runner, flaky detector, parallelism, and output comparison are real infrastructure. The **example test cases** in `run_platform.py` use `asyncio.sleep` + `random` to simulate LLM latency and flakiness so the framework can be demoed without an API key. Swap `test.fn` with any real async coroutine to test a live model.

---

## Quickstart

```bash
pip install -r requirements.txt

python run_platform.py --workers 4 --flaky-rate 0.2   # demo mode
python run_platform.py --workers 8 --flaky-rate 0.05  # cleaner output
```

---

## Using the Runner with Real Tests

```python
from src.runners.parallel import DistributedTestRunner, TestCase
import openai

client = openai.AsyncOpenAI(api_key="sk-...")

async def test_response_not_empty():
    resp = await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "Say hello."}],
    )
    assert resp.choices[0].message.content.strip() != ""

async def test_latency_under_2s():
    import time
    t0 = time.perf_counter()
    await client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": "One word answer: yes or no?"}],
    )
    assert (time.perf_counter() - t0) < 2.0

runner = DistributedTestRunner(workers=4)
report = await runner.run_suite([
    TestCase("response_not_empty", test_response_not_empty, tags=["smoke"], retries=3),
    TestCase("latency_under_2s",   test_latency_under_2s,   tags=["perf"],  retries=5),
])
```

---

## Flaky Test Detection

A test with `retries=5` that passes 3/5 times is marked **FLAKY**, not PASS or FAIL. This catches non-deterministic AI behaviour that a single-run test would miss.

```
┌─────────────────────────┬────────┬──────────┬──────────┐
│ Test                    │ Status │ Pass Rate │ Mean Dur │
├─────────────────────────┼────────┼──────────┼──────────┤
│ no_hallucination_basic  │ ⚠️ FLAKY│ 60%      │ 112ms    │
│ json_output_valid       │ ⚠️ FLAKY│ 75%      │ 47ms     │
│ model_responds          │ ✅ PASS │ 100%     │ 51ms     │
└─────────────────────────┴────────┴──────────┴──────────┘
```
