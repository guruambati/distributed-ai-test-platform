# Resume Bullets — Distributed AI Test Platform

## Senior level
- Architected parallel AI test execution platform using asyncio worker pools; detects flaky AI behaviour by running each test N times and flagging mixed pass/fail as FLAKY rather than binary pass/fail
- Built model output comparison pipeline computing Jaccard similarity across prompt batches; surfaces semantic divergence between model versions suitable for A/B release qualification
- Designed extensible TestCase abstraction supporting per-test retry counts, timeouts, and tag-based filtering; generates HTML dashboards and JSON reports for CI artifact ingestion

## Mid level
- Built distributed AI test runner executing tests in parallel across configurable worker pools; flaky test detection runs each case multiple times and flags non-deterministic behaviour
- Developed model output comparison system scoring semantic similarity between two model versions across a shared prompt set; outputs pass rate, mean duration, and flakiness metrics per test

## Technical summary line
**Distributed AI Test Platform:** Python · asyncio · Rich · Chart.js · pytest · flaky detection · parallel execution
