"""Rich table formatters for CLI output."""
from rich.console import Console
from rich.table import Table
from typing import Dict, Any, List
from icm.analysis import AnalysisResult


def build_status_table(console: Console, name: str, info: Dict[str, Any]) -> None:
    """Build and print a rich status table for a canary release."""
    weight = info.get("weight", 0)
    color = "green" if weight == 0 else "yellow" if weight < 50 else "red"
    table = Table(title=f"Canary Release: {name}", show_header=False, box=None)
    table.add_column("Key", style="cyan bold")
    table.add_column("Value", style="white")
    table.add_row("Namespace", info.get("namespace", "default"))
    table.add_row("Canary Weight", f"[{color}]{weight}%[/{color}]")
    table.add_row("Stable Replicas", str(info.get("stable_replicas", 0)))
    table.add_row("Canary Replicas", str(info.get("canary_replicas", 0)))
    table.add_row("Stable Image", info.get("stable_image", "---"))
    table.add_row("Canary Image", info.get("canary_image", "---"))
    tr = info.get("traffic_rules", {})
    if tr.get("header"):
        table.add_row("Header Rule", tr["header"])
    if tr.get("cookie"):
        table.add_row("Cookie Rule", tr["cookie"])
    console.print(table)


def build_analysis_table(console: Console, results: List[AnalysisResult]) -> None:
    """Build and print a rich analysis results table."""
    table = Table(title="Canary Analysis Results",
                  show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="white")
    table.add_column("Threshold", style="yellow")
    table.add_column("Status", style="white")
    for r in results:
        status = "[green]PASS[/green]" if r.passed else "[red]FAIL[/red]"
        table.add_row(r.metric, f"{r.value:.2f}", f"{r.threshold:.2f}", status)
    console.print(table)
