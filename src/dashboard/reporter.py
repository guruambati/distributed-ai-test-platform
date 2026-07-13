"""P4 reporter: Rich terminal + HTML dashboard."""
from __future__ import annotations
import json
from pathlib import Path
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich import box
from src.runners.parallel import OutputComparison, PlatformReport, ExecutionStatus

console = Console()
STATUS_STYLE = {
    ExecutionStatus.PASS:  ("✅", "green"),
    ExecutionStatus.FAIL:  ("❌", "red"),
    ExecutionStatus.FLAKY: ("⚠️",  "yellow"),
    ExecutionStatus.ERROR: ("💥", "red"),
    ExecutionStatus.SKIP:  ("⏭️",  "dim"),
}


def print_platform_report(report: PlatformReport):
    console.print()
    console.print(Panel(
        f"[bold cyan]Distributed AI Test Platform[/bold cyan]  "
        f"Suite: [yellow]{report.suite_name}[/yellow]  "
        f"Workers: {report.worker_count}",
        border_style="blue",
    ))

    t = Table(box=box.ROUNDED, header_style="bold blue", title="Test Results")
    t.add_column("Test", style="cyan", width=32)
    t.add_column("Status", justify="center", width=10)
    t.add_column("Pass Rate", justify="right", width=10)
    t.add_column("Mean Dur", justify="right", width=10)
    t.add_column("Runs", justify="right", width=6)
    t.add_column("Tags", width=24)

    for r in report.results:
        icon, style = STATUS_STYLE.get(r.status, ("?", "white"))
        pr_style = "green" if r.pass_rate > 0.8 else "yellow" if r.pass_rate > 0.5 else "red"
        t.add_row(
            r.test_name,
            f"[{style}]{icon} {r.status.value}[/{style}]",
            f"[{pr_style}]{r.pass_rate*100:.0f}%[/{pr_style}]",
            f"{r.mean_duration_ms:.0f}ms",
            str(len(r.runs)),
            ", ".join(r.tags[:3]),
        )
        if r.is_flaky:
            fails = [run for run in r.runs if run.status == ExecutionStatus.FAIL]
            if fails:
                t.add_row(f"  ↳ flaky error", "", "", "", "",
                          f"[dim]{(fails[0].error or '')[:50]}[/dim]")

    console.print(t)

    flaky_pct = (report.flaky / report.total * 100) if report.total else 0
    console.print(Panel(
        f"Total: {report.total}  "
        f"[green]Pass: {report.passed}[/green]  "
        f"[red]Fail: {report.failed}[/red]  "
        f"[yellow]Flaky: {report.flaky} ({flaky_pct:.1f}%)[/yellow]  "
        f"[red]Error: {report.errors}[/red]",
        border_style="blue",
    ))


def print_comparison_report(comparisons: list[OutputComparison]):
    t = Table(title="Model Output Comparison", box=box.ROUNDED, header_style="bold magenta")
    t.add_column("Prompt", width=30)
    t.add_column("Similarity", justify="right")
    t.add_column("Diff Tokens", justify="right")
    t.add_column("Diverged", justify="center")

    for c in comparisons:
        sim_style = "green" if c.similarity > 0.7 else "yellow" if c.similarity > 0.4 else "red"
        div = "[red]YES[/red]" if c.diverged else "[green]NO[/green]"
        t.add_row(
            c.prompt[:30] + ("..." if len(c.prompt) > 30 else ""),
            f"[{sim_style}]{c.similarity:.2f}[/{sim_style}]",
            str(c.diff_tokens), div,
        )
    console.print(t)


def export_html_dashboard(report: PlatformReport, path: str = "test_dashboard.html"):
    names = [r.test_name[:20] for r in report.results]
    pass_rates = [r.pass_rate * 100 for r in report.results]
    durations = [r.mean_duration_ms for r in report.results]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<title>Distributed AI Test Platform</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;600&family=JetBrains+Mono:wght@400&display=swap" rel="stylesheet"/>
<style>
  :root{{--bg:#080c14;--s:#0e1420;--b:#1f2d45;--t:#e2eaf8;--m:#5a6a8a;--g:#22c55e;--r:#ef4444;--y:#f59e0b;--a:#3b82f6;}}
  *{{box-sizing:border-box;margin:0;padding:0;}}
  body{{background:var(--bg);color:var(--t);font-family:'DM Sans',sans-serif;padding:2rem;}}
  h1{{font-size:1.5rem;margin-bottom:.2rem;}} .sub{{color:var(--m);font-size:.85rem;margin-bottom:1.5rem;}}
  .kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:1rem;margin-bottom:2rem;}}
  .kpi{{background:var(--s);border:1px solid var(--b);border-radius:10px;padding:1rem;}}
  .kval{{font-size:2rem;font-weight:600;font-family:'JetBrains Mono',monospace;}}
  .klbl{{font-size:.7rem;color:var(--m);text-transform:uppercase;letter-spacing:.8px;margin-top:4px;}}
  .charts{{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;}}
  .card{{background:var(--s);border:1px solid var(--b);border-radius:12px;padding:1.5rem;}}
  .card h3{{font-size:.75rem;color:var(--m);text-transform:uppercase;letter-spacing:.8px;margin-bottom:1rem;}}
  table{{width:100%;border-collapse:collapse;font-size:.85rem;margin-top:1rem;}}
  th{{text-align:left;color:var(--m);font-size:.7rem;text-transform:uppercase;padding:.5rem;border-bottom:1px solid var(--b);}}
  td{{padding:.5rem;border-bottom:1px solid var(--b);}}
</style>
</head>
<body>
<h1>🧪 Distributed AI Test Platform</h1>
<div class="sub">Suite: {report.suite_name} · Workers: {report.worker_count} · {report.started_at}</div>
<div class="kpis">
  <div class="kpi"><div class="kval" style="color:var(--a)">{report.total}</div><div class="klbl">Total Tests</div></div>
  <div class="kpi"><div class="kval" style="color:var(--g)">{report.passed}</div><div class="klbl">Passed</div></div>
  <div class="kpi"><div class="kval" style="color:var(--r)">{report.failed}</div><div class="klbl">Failed</div></div>
  <div class="kpi"><div class="kval" style="color:var(--y)">{report.flaky}</div><div class="klbl">Flaky</div></div>
  <div class="kpi"><div class="kval" style="color:var(--r)">{report.errors}</div><div class="klbl">Errors</div></div>
</div>
<div class="charts">
  <div class="card">
    <h3>Pass Rate per Test</h3>
    <canvas id="c1"></canvas>
  </div>
  <div class="card">
    <h3>Mean Duration per Test (ms)</h3>
    <canvas id="c2"></canvas>
  </div>
  <div class="card" style="grid-column:1/-1">
    <h3>All Test Results</h3>
    <table>
      <tr><th>Test</th><th>Status</th><th>Pass Rate</th><th>Mean Duration</th><th>Tags</th></tr>
      {''.join(f"<tr><td>{r.test_name}</td><td>{r.status.value}</td><td>{r.pass_rate*100:.0f}%</td><td>{r.mean_duration_ms:.0f}ms</td><td>{', '.join(r.tags)}</td></tr>" for r in report.results)}
    </table>
  </div>
</div>
<script>
const opts = {{responsive:true,plugins:{{legend:{{display:false}}}},
  scales:{{x:{{ticks:{{color:'#5a6a8a',maxRotation:45}},grid:{{color:'#1f2d45'}}}},
            y:{{ticks:{{color:'#5a6a8a'}},grid:{{color:'#1f2d45'}}}}}}  }};
new Chart('c1',{{type:'bar',data:{{labels:{json.dumps(names)},datasets:[{{label:'Pass%',data:{json.dumps(pass_rates)},backgroundColor:'#22c55e88'}}]}},options:opts}});
new Chart('c2',{{type:'bar',data:{{labels:{json.dumps(names)},datasets:[{{label:'ms',data:{json.dumps(durations)},backgroundColor:'#3b82f688'}}]}},options:opts}});
</script>
</body></html>"""

    Path(path).write_text(html)
    console.print(f"[dim]HTML dashboard → {path}[/dim]")
