"""
Distributed AI Test Platform.
Runs tests in parallel, collects metrics, detects flaky behaviour.
"""
from __future__ import annotations

import asyncio
import hashlib
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Coroutine, Optional


class ExecutionStatus(str, Enum):
    PASS = "PASS"
    FAIL = "FAIL"
    FLAKY = "FLAKY"
    ERROR = "ERROR"
    SKIP = "SKIP"


@dataclass
class AITestCase:
    name: str
    fn: Callable[[], Coroutine]
    tags: list[str] = field(default_factory=list)
    timeout_seconds: float = 30.0
    retries: int = 3  # run multiple times to detect flakiness


@dataclass
class ExecutionRun:
    test_name: str
    attempt: int
    status: ExecutionStatus
    duration_ms: float
    error: Optional[str] = None
    output: Any = None
    worker_id: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class ExecutionResult:
    test_name: str
    runs: list[ExecutionRun] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)

    @property
    def status(self) -> ExecutionStatus:
        statuses = {r.status for r in self.runs}
        if len(statuses) == 1:
            return statuses.pop()
        if ExecutionStatus.PASS in statuses and ExecutionStatus.FAIL in statuses:
            return ExecutionStatus.FLAKY
        if ExecutionStatus.FAIL in statuses:
            return ExecutionStatus.FAIL
        return ExecutionStatus.PASS

    @property
    def pass_rate(self) -> float:
        if not self.runs:
            return 0.0
        return sum(1 for r in self.runs if r.status == ExecutionStatus.PASS) / len(self.runs)

    @property
    def mean_duration_ms(self) -> float:
        if not self.runs:
            return 0.0
        return sum(r.duration_ms for r in self.runs) / len(self.runs)

    @property
    def is_flaky(self) -> bool:
        return self.status == ExecutionStatus.FLAKY


@dataclass
class PlatformReport:
    suite_name: str
    results: list[ExecutionResult] = field(default_factory=list)
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    finished_at: Optional[str] = None
    worker_count: int = 0

    @property
    def total(self) -> int:   return len(self.results)
    @property
    def passed(self) -> int:  return sum(1 for r in self.results if r.status == ExecutionStatus.PASS)
    @property
    def failed(self) -> int:  return sum(1 for r in self.results if r.status == ExecutionStatus.FAIL)
    @property
    def flaky(self) -> int:   return sum(1 for r in self.results if r.is_flaky)
    @property
    def errors(self) -> int:  return sum(1 for r in self.results if r.status == ExecutionStatus.ERROR)


# ── Parallel runner ───────────────────────────────────────────────────────────

class DistributedExecutionRunner:
    def __init__(self, workers: int = 4):
        self.workers = workers
        self._semaphore = asyncio.Semaphore(workers)
        self._metrics: list[ExecutionRun] = []

    async def _run_single(self, test: AITestCase, attempt: int, worker_id: str) -> ExecutionRun:
        async with self._semaphore:
            t0 = time.perf_counter()
            try:
                output = await asyncio.wait_for(test.fn(), timeout=test.timeout_seconds)
                dur = (time.perf_counter() - t0) * 1000
                run = ExecutionRun(test.name, attempt, ExecutionStatus.PASS, dur,
                              output=output, worker_id=worker_id)
            except asyncio.TimeoutError:
                dur = (time.perf_counter() - t0) * 1000
                run = ExecutionRun(test.name, attempt, ExecutionStatus.ERROR, dur,
                              error=f"Timeout after {test.timeout_seconds}s",
                              worker_id=worker_id)
            except AssertionError as e:
                dur = (time.perf_counter() - t0) * 1000
                run = ExecutionRun(test.name, attempt, ExecutionStatus.FAIL, dur,
                              error=str(e), worker_id=worker_id)
            except Exception as e:
                dur = (time.perf_counter() - t0) * 1000
                run = ExecutionRun(test.name, attempt, ExecutionStatus.ERROR, dur,
                              error=f"{type(e).__name__}: {e}", worker_id=worker_id)

            self._metrics.append(run)
            return run

    async def run_suite(
        self,
        tests: list[AITestCase],
        suite_name: str = "AI Test Suite",
    ) -> PlatformReport:
        report = PlatformReport(suite_name=suite_name, worker_count=self.workers)

        # Fan out all tests × retries concurrently
        tasks = []
        for test in tests:
            for attempt in range(1, test.retries + 1):
                worker_id = f"worker-{hashlib.md5(f'{test.name}{attempt}'.encode()).hexdigest()[:4]}"
                tasks.append(self._run_single(test, attempt, worker_id))

        all_runs = await asyncio.gather(*tasks)

        # Group by test name
        by_name: dict[str, list[ExecutionRun]] = {}
        for run in all_runs:
            by_name.setdefault(run.test_name, []).append(run)

        for test in tests:
            runs = by_name.get(test.name, [])
            report.results.append(ExecutionResult(
                test_name=test.name, runs=runs, tags=test.tags,
            ))

        report.finished_at = datetime.now(timezone.utc).isoformat()
        return report


# ── Output comparison ─────────────────────────────────────────────────────────

@dataclass
class OutputComparison:
    prompt: str
    model_a: str
    model_b: str
    output_a: str
    output_b: str
    similarity: float      # 0–1 cosine-like score
    diverged: bool
    diff_tokens: int

    @classmethod
    def compare(cls, prompt: str, a_model: str, b_model: str,
                a_out: str, b_out: str) -> "OutputComparison":
        # Token-level jaccard similarity
        a_toks = set(a_out.lower().split())
        b_toks = set(b_out.lower().split())
        union = a_toks | b_toks
        inter = a_toks & b_toks
        sim = len(inter) / len(union) if union else 1.0
        diff = len(a_toks.symmetric_difference(b_toks))
        return cls(prompt, a_model, b_model, a_out, b_out, sim, sim < 0.5, diff)


async def compare_model_outputs(
    prompts: list[str],
    model_a_fn: Callable,
    model_b_fn: Callable,
    model_a_name: str = "model-A",
    model_b_name: str = "model-B",
) -> list[OutputComparison]:
    results = []
    for prompt in prompts:
        a_out, b_out = await asyncio.gather(model_a_fn(prompt), model_b_fn(prompt))
        results.append(OutputComparison.compare(prompt, model_a_name, model_b_name, a_out, b_out))
    return results
