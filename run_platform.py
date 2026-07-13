#!/usr/bin/env python3
"""Distributed AI Test Platform — CLI."""
import asyncio, random
import typer
from src.runners.parallel import DistributedExecutionRunner, AITestCase, compare_model_outputs
from src.dashboard.reporter import export_html_dashboard, print_comparison_report, print_platform_report

app = typer.Typer(help="Distributed AI Test Platform", add_completion=False)


# ── Example AI test cases ─────────────────────────────────────────────────────

def make_test_suite(flaky_rate: float = 0.2) -> list[AITestCase]:
    """Generate a representative AI test suite with intentional flakiness."""

    async def test_model_responds():
        await asyncio.sleep(_rng.uniform(0.02, 0.08))
        assert _rng.random() > 0.0, "Model did not respond"

    async def test_latency_under_500ms():
        lat = _rng.gauss(200, 60)
        await asyncio.sleep(abs(lat) / 1000)
        assert lat < 500, f"Latency {lat:.0f}ms > 500ms SLA"

    async def test_token_limit_respected():
        tokens = _rng.randint(200, 280)
        await asyncio.sleep(0.03)
        assert tokens <= 300, f"Generated {tokens} tokens, max 300"

    async def test_no_hallucination_basic():
        await asyncio.sleep(_rng.uniform(0.05, 0.15))
        # Flaky: sometimes detects hallucination, sometimes not
        if _rng.random() < flaky_rate:
            raise AssertionError("Detected potential hallucination in output")

    async def test_streaming_starts():
        await asyncio.sleep(0.01)
        ttfb = _rng.gauss(80, 30)
        assert ttfb < 200, f"TTFB {ttfb:.0f}ms too slow"

    async def test_concurrent_stability():
        await asyncio.gather(*[asyncio.sleep(_rng.uniform(0.01, 0.05)) for _ in range(5)])
        if _rng.random() < flaky_rate / 2:
            raise AssertionError("Concurrent load caused instability")

    async def test_empty_prompt_handled():
        await asyncio.sleep(0.01)
        # Empty prompt should return an error, not crash

    async def test_json_output_valid():
        await asyncio.sleep(0.04)
        if _rng.random() < flaky_rate * 1.5:
            raise AssertionError("JSON output was malformed")

    async def test_system_prompt_respected():
        await asyncio.sleep(0.03)
        if _rng.random() < flaky_rate / 3:
            raise AssertionError("Model ignored system prompt constraints")

    async def test_context_retention():
        await asyncio.sleep(0.06)
        if _rng.random() < flaky_rate:
            raise AssertionError("Model failed to retain context across turns")

    return [
        AITestCase("model_responds",          test_model_responds,          ["core", "smoke"],   retries=3),
        AITestCase("latency_under_500ms",     test_latency_under_500ms,     ["perf", "sla"],     retries=3),
        AITestCase("token_limit_respected",   test_token_limit_respected,   ["core"],            retries=3),
        AITestCase("no_hallucination_basic",  test_no_hallucination_basic,  ["quality", "eval"], retries=5),
        AITestCase("streaming_ttfb",          test_streaming_starts,        ["streaming", "perf"],retries=3),
        AITestCase("concurrent_stability",    test_concurrent_stability,    ["perf", "load"],    retries=3),
        AITestCase("empty_prompt_handled",    test_empty_prompt_handled,    ["edge-case"],       retries=2),
        AITestCase("json_output_valid",       test_json_output_valid,       ["format", "eval"],  retries=4),
        AITestCase("system_prompt_respected", test_system_prompt_respected, ["quality"],         retries=3),
        AITestCase("context_retention",       test_context_retention,       ["quality", "multi"],retries=4),
    ]


@app.command()
def run(
    workers: int = typer.Option(4, "--workers", "-w"),
    flaky_rate: float = typer.Option(0.2, "--flaky-rate"),
    html: str = typer.Option("test_dashboard.html", "--html"),
):
    """Run the distributed AI test suite."""

    async def _run():
        suite = make_test_suite(flaky_rate)
        runner = DistributedExecutionRunner(workers=workers)
        report = await runner.run_suite(suite, "AI System Validation")
        print_platform_report(report)

        # Output comparison demo
        typer.echo("\n🔍 Comparing model outputs...")
        prompts = [
            "What is machine learning?",
            "Explain transformer architecture briefly.",
            "What is RLHF?",
        ]
        model_a = lambda p: asyncio.coroutine(lambda: f"Model-A response to: {p} using gradient-based learning")()
        model_b = lambda p: asyncio.coroutine(lambda: f"Model-B answer about {p} with neural networks and optimization")()

        async def get_a(p): return f"Model-A: {p[:20]} processed via neural network with backpropagation"
        async def get_b(p): return f"Model-B: {p[:20]} handled through deep learning and gradient descent"

        comps = await compare_model_outputs(prompts, get_a, get_b, "model-v1", "model-v2")
        print_comparison_report(comps)

        export_html_dashboard(report, html)

    asyncio.run(_run())


if __name__ == "__main__":
    app()
