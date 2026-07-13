# Interview Notes — Distributed AI Test Platform

## What this project demonstrates
Platform engineering: building the *infrastructure* that test cases run on, not just writing the tests. This is what distinguishes a platform engineer from a QA engineer.

## Key talking points

### "What makes this 'distributed'?"
"The worker pool uses asyncio.Semaphore(N) to limit concurrency — N tests run simultaneously while the rest queue. Tests are fanned out via asyncio.gather so the total runtime approaches max(individual_test_times) rather than sum. On real test hardware you'd distribute across machines via Celery or Ray; the interface here is designed to support that extension."

### On flaky test detection
"Each test runs retries times. If a test passes on attempt 1 but fails on attempt 2, it's FLAKY — not PASS or FAIL. This is critical for AI systems because LLM outputs are non-deterministic. A single-run pass/fail test will miss intermittent failures. The retry count is tunable per test."

### On output comparison
"The `compare_model_outputs` function takes two async callables — one per model — and runs them in parallel on the same prompt list. It scores similarity using Jaccard token overlap, which is a simple proxy. In production you'd use BERTScore or an LLM judge for semantic similarity."

## Questions they might ask

**Q: How does this scale to hundreds of tests?**
The Semaphore already provides backpressure. For hundreds of tests across machines: use Ray or Celery as the execution backend, keep this framework's interface but replace asyncio.gather with remote task dispatch.

**Q: How would you detect flakiness in production CI?**
Run the test suite 5x on the same commit, track pass/fail per test. Any test with variance is marked FLAKY and quarantined — still reported but not blocking the build. Weekly flakiness reports drive investigation.

**Q: What's the difference between retries here and pytest's --reruns flag?**
pytest --reruns retries on failure to avoid false negatives. This framework runs all retries regardless of outcome to measure the distribution. A test that passes 4/5 is fundamentally different from one that fails 4/5 — both are useful signals.
