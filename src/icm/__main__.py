"""CLI entry point for Ingress Canary Manager (icm)."""
import sys
import click
from rich.console import Console

from icm.config import ConfigManager
from icm.release import ReleaseManager
from icm.traffic import TrafficController
from icm.analysis import AnalysisRunner

console = Console()


@click.group()
@click.version_option(version="0.1.0", prog_name="icm")
@click.option("--config", default="config.yaml", help="Config file path")
@click.option("--namespace", default="default", help="Kubernetes namespace")
@click.pass_context
def main(ctx: click.Context, config: str, namespace: str):
    """Ingress Canary Manager -- GitOps-ready canary release tool for K8s."""
    ctx.ensure_object(dict)
    cfg_mgr = ConfigManager()
    ctx.obj["config"] = cfg_mgr.load(config)
    ctx.obj["namespace"] = namespace


# Release commands
@main.group("release")
def release():
    """Manage canary releases."""
    pass

@release.command("create")
@click.argument("name")
@click.option("--stable-image", required=True, help="Stable deployment image")
@click.option("--canary-image", required=True, help="Canary deployment image")
@click.option("--weight", default=0, help="Initial canary weight (0-100)")
@click.option("--strategy", type=click.Choice(["canary", "blue-green", "abtest"]), default="canary")
@click.pass_context
def release_create(ctx, name, stable_image, canary_image, weight, strategy):
    """Create a new canary release."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    mgr = ReleaseManager(cfg, ns)
    try:
        mgr.create_release(name, stable_image, canary_image, weight, strategy)
        console.print(f"[green]OK[/green] Canary release [bold]{name}[/bold] created")
        console.print(f"  Stable: {stable_image}")
        console.print(f"  Canary: {canary_image}")
        console.print(f"  Weight: {weight}%")
    except Exception as e:
        console.print(f"[red]FAIL[/red] {e}")
        raise click.Abort()

@release.command("promote")
@click.argument("name")
@click.option("--step", default=10, help="Weight increment percentage")
@click.option("--to", "target_weight", type=int, default=None, help="Target weight (0-100)")
@click.pass_context
def release_promote(ctx, name, step, target_weight):
    """Increase canary weight (promote)."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    mgr = ReleaseManager(cfg, ns)
    current = mgr.get_weight(name)
    new_weight = target_weight if target_weight is not None else min(current + step, 100)
    mgr.set_weight(name, new_weight)
    console.print(f"[green]OK[/green] {name}: {current}% -> {new_weight}%")

@release.command("rollback")
@click.argument("name")
@click.pass_context
def release_rollback(ctx, name):
    """Set canary weight to 0% (rollback)."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    mgr = ReleaseManager(cfg, ns)
    current = mgr.get_weight(name)
    mgr.set_weight(name, 0)
    console.print(f"[yellow]Rollback[/yellow] {name}: {current}% -> 0%")

@release.command("status")
@click.argument("name", required=False)
@click.option("--watch", is_flag=True, help="Watch mode")
@click.pass_context
def release_status(ctx, name, watch):
    """Show canary release status."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    mgr = ReleaseManager(cfg, ns)
    if not name:
        releases = mgr.list_releases()
        console.print(f"[bold]Canary Releases in [{ns}][/bold]")
        for r in releases:
            w = mgr.get_weight(r["name"])
            color = "green" if w == 0 else "yellow" if w < 50 else "red"
            console.print(f"  [{color}]{r['name']}[/{color}]: {w}% canary")
        return
    info = mgr.get_release_info(name)
    from icm.rich_table import build_status_table
    build_status_table(console, name, info)

@release.command("render")
@click.argument("name")
@click.option("--weight", type=int, required=True, help="Canary weight (0-100)")
@click.option("--output", "-o", default="canary-ingress.yaml", help="Output file")
@click.pass_context
def release_render(ctx, name, weight, output):
    """Render canary Ingress YAML (GitOps / Argo CD mode)."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    mgr = ReleaseManager(cfg, ns)
    yaml_content = mgr.render_ingress(name, weight)
    with open(output, "w", encoding="utf-8") as f:
        f.write(yaml_content)
    console.print(f"[green]OK[/green] Rendered -> [bold]{output}[/bold] ({weight}% canary)")

@release.command("delete")
@click.argument("name")
@click.option("--force", is_flag=True, help="Skip confirmation")
@click.pass_context
def release_delete(ctx, name, force):
    """Delete a canary release."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    if not force:
        ok = click.confirm(f"Delete canary release [bold]{name}[/bold]?")
        if not ok:
            return
    mgr = ReleaseManager(cfg, ns)
    mgr.delete_release(name)
    console.print(f"[green]OK[/green] Deleted [bold]{name}[/bold]")

# Traffic commands
@main.group("traffic")
def traffic():
    """Control traffic routing patterns."""
    pass

@traffic.command("split")
@click.argument("name")
@click.option("--header", help="Header rule, e.g. X-Canary:always")
@click.option("--cookie", help="Cookie rule, e.g. canary=user1")
@click.option("--weight", type=int, required=True, help="Canary weight (0-100)")
@click.pass.context
def traffic_split(ctx, name, header, cookie, weight):
    """Set traffic split with header/cookie routing."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    tc = TrafficController(cfg, ns)
    tc.set_split(name, weight, header=header, cookie=cookie)
    console.print(f"[green]OK[/green] Traffic split for [bold]{name}[/bold]: {weight}% canary")
    if header:
        console.print(f"  Header: {header}")
    if cookie:
        console.print(f"  Cookie: {cookie}")

@traffic.command("mirror")
@click.argument("name")
@click.option("--enable/--disable", default=True, help="Enable/disable mirroring")
@click.option("--mirror-percent", type=int, default=10, help="Mirror traffic percentage")
@click.pass_context
def traffic_mirror(ctx, name, enable, mirror_percent):
    """Enable/disable traffic mirroring to canary (shadow testing)."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    tc = TrafficController(cfg, ns)
    tc.set_mirroring(name, enable, mirror_percent)
    state = "enabled" if enable else "disabled"
    console.print(f"[green]OK[/green] Mirroring {state} for [bold]{name}[/bold]")

# Analysis commands
@main.group("analysis")
def analysis():
    """Run canary analysis and health checks."""
    pass

@analysis.command("run")
@click.argument("name")
@click.option("--threshold", type=int, default=3, help="Number of checks")
@click.pass_context
def analysis_run(ctx, name, threshold):
    """Run canary analysis checks (Flagger / Argo Rollouts)."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    runner = AnalysisRunner(cfg, ns)
    results = runner.run_analysis(name, count=threshold)
    from icm.rich_table import build_analysis_table
    build_analysis_table(console, results)

@analysis.command("webhook")
@click.argument("name")
@click.pass_context
def analysis_webhook(ctx, name):
    """Simulate a Flagger analysis webhook call (for testing)."""
    cfg = ctx.obj["config"]
    ns = ctx.obj["namespace"]
    runner = AnalysisRunner(cfg, ns)
    result = runner.simulate_webhook(name)
    console.print(f"[bold]Webhook result for {name}:[/bold] {result}")

# Dashboard
@main.command("dashboard")
@click.option("--port", type=int, default=8501, help="Dashboard port")
@click.option("--host", default="0.0.0.0", help="Dashboard host")
@click.pass_context
def dashboard(ctx, port, host):
    """Start the web management dashboard (Streamlit)."""
    import subprocess, sys
    console.print(f"[cyan]Starting dashboard at http://{host}:{port}[/cyan]")
    subprocess.run([
        sys.executable, "-m", "streamlit", "run",
        "src/icm/dashboard.py",
        "--server.port", str(port),
        "--server.address", host,
        "--browser.gatherUsageStats", "false",
    ])

# Config command
@main.command("config")
@click.option("--validate", is_flag=True, help="Validate config file")
@click.option("--show", is_flag=True, help="Show current config")
@click.pass_context
def config_cmd(ctx, validate, show):
    """Validate or show configuration."""
    import yaml
    cfg = ctx.obj["config"]
    if show:
        console.print(yaml.dump(cfg, default_flow_style=False, allow_unicode=True))
    if validate:
        console.print("[green]OK[/green] Config is valid")

if __name__ == "__main__":
    main()
