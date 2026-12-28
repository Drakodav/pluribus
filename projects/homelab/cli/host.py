"""Host lifecycle management commands (executed directly on a node)."""

from __future__ import annotations

import typer
from rich.console import Console
from rich.table import Table

from context import AppContext
from nodes.base import BaseNodeRunner
from nodes.registry import get_node_runner
from providers.display import DisplayStatus

host_app = typer.Typer(
    help="Host lifecycle management commands (executed directly on a node)."
)
gui_app = typer.Typer(
    help="Manage host GUI / headless display mode (disable, enable, status)."
)
host_app.add_typer(gui_app, name="gui")
console = Console()


def _elevate_if_needed(command_label: str) -> None:
    """Re-exec with sudo when invoked as non-root directly on a homelab node."""
    ctx = AppContext()
    if not ctx.runtime.is_root and not ctx.runtime.is_local_workstation:
        import os
        import sys

        console.print(f"[yellow]>>> Elevating '{command_label}' with sudo...[/yellow]")
        os.execvp("sudo", ["sudo", *sys.argv])


def _render_display_status(node_name: str, status: DisplayStatus) -> None:
    """Render a summary table of a host's GUI / headless display configuration."""
    table = Table(title=f"Host '{node_name}' Display & Headless Status")
    table.add_column("Setting", style="bold cyan")
    table.add_column("State")

    mode_str = (
        "[bold green]Headless (GUI Disabled)[/bold green]"
        if status.is_headless
        else "[bold yellow]Graphical (GUI Enabled)[/bold yellow]"
    )
    dm_str = (
        f"[yellow]Active ({status.display_manager_unit})[/yellow]"
        if status.display_manager_active
        else "[green]Inactive[/green]"
    )
    grub_str = (
        f"[green]{status.consoleblank_seconds}s[/green]"
        if status.consoleblank_seconds is not None
        else "[dim]Not configured[/dim]"
    )
    lid_str = (
        "[green]Ignored (99-homelab-headless.conf)[/green]"
        if status.lid_switch_ignored
        else "[dim]System default[/dim]"
    )

    if status.backlight_devices:
        parts = []
        for dev, readings in status.backlight_devices.items():
            cur = readings.get("brightness", "?")
            mx = readings.get("max_brightness", "?")
            pwr = readings.get("bl_power", "?")
            parts.append(f"{dev}: brightness={cur}/{mx}, bl_power={pwr}")
        backlight_str = "; ".join(parts)
    else:
        backlight_str = "[dim]None detected[/dim]"

    table.add_row("Mode", mode_str)
    table.add_row("Default Target", status.default_target or "[dim]unknown[/dim]")
    table.add_row("Display Manager", dm_str)
    table.add_row("GRUB consoleblank", grub_str)
    table.add_row("Lid Switch Policy", lid_str)
    table.add_row("Backlight", backlight_str)
    console.print(table)


def get_current_host_runner(node_override: str | None = None) -> BaseNodeRunner:
    """Resolve the appropriate node runner for the current host or override."""
    ctx = AppContext()

    if node_override:
        return get_node_runner(node_override)

    if ctx.runtime.is_macerator:
        return get_node_runner("macerator")
    if ctx.runtime.is_aperio:
        return get_node_runner("aperio")
    if not ctx.runtime.is_local_workstation and ctx.runtime.node_name:
        return get_node_runner(ctx.runtime.node_name)

    if ctx.runtime.is_local_workstation:
        console.print(
            f"[bold red]Host Execution Error:[/bold red] Running on local workstation '{ctx.runtime.hostname}'. "
            "'homelab host' commands are intended to run directly on a homelab node.\n"
            "[yellow]Hint: To execute host commands remotely from your workstation, use:[/yellow]\n"
            "  uv run homelab node run <node-name> <command>\n"
            "  uv run homelab node ssh <node-name>"
        )
        raise typer.Exit(code=1)

    try:
        return get_node_runner(ctx.runtime.hostname)
    except Exception as exc:
        console.print(
            f"[bold red]Error:[/bold red] Host '{ctx.runtime.hostname}' is not a registered homelab node: {exc}"
        )
        raise typer.Exit(code=1) from exc


@host_app.callback(invoke_without_command=True)
def host_callback(ctx: typer.Context) -> None:
    """Host lifecycle management commands."""
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())
        raise typer.Exit(code=0)


@host_app.command("setup")
def host_setup(
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Prepare host-level prerequisites, directories, firewall rules, and display mode."""
    _elevate_if_needed("host setup")

    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Setting up host environment for '{runner.name}'...[/bold blue]"
    )
    success = runner.setup_host()
    if success:
        console.print(
            f"[bold green]Host environment for '{runner.name}' prepared successfully.[/bold green]"
        )
    else:
        console.print(
            f"[bold red]Failed to set up host environment for '{runner.name}'.[/bold red]"
        )
        raise typer.Exit(code=1)


@host_app.command("build")
def host_build(
    svc: str | None = typer.Option(
        None, "--svc", "-s", help="Optional specific service to build"
    ),
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Build custom container images for assigned services on this host."""
    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Building custom service images on '{runner.name}' (service={svc or 'all'})...[/bold blue]"
    )
    results = runner.build(service_name=svc)
    if not results:
        console.print(
            "[yellow]No services with custom Dockerfile build definitions found.[/yellow]"
        )
        return

    table = Table(title=f"Host '{runner.name}' Build Status")
    table.add_column("Service", style="bold cyan")
    table.add_column("Status", justify="center")

    all_ok = True
    for s_name, ok in results.items():
        status_text = (
            "[bold green]Built[/bold green]" if ok else "[bold red]Failed[/bold red]"
        )
        table.add_row(s_name, status_text)
        if not ok:
            all_ok = False

    console.print(table)
    if not all_ok:
        raise typer.Exit(code=1)


@host_app.command("up")
def host_up(
    svc: str | None = typer.Option(
        None, "--svc", "-s", help="Optional specific service to start"
    ),
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Prepare host and bring up all (or targeted) assigned services in dependency order."""
    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Bringing up host '{runner.name}' (service={svc or 'all'})...[/bold blue]"
    )
    results = runner.up(service_name=svc)

    table = Table(title=f"Host '{runner.name}' Services Up Status")
    table.add_column("Service", style="bold cyan")
    table.add_column("Status", justify="center")

    all_ok = True
    for s_name, ok in results.items():
        status_text = (
            "[bold green]Started[/bold green]" if ok else "[bold red]Failed[/bold red]"
        )
        table.add_row(s_name, status_text)
        if not ok:
            all_ok = False

    console.print(table)
    if not all_ok:
        raise typer.Exit(code=1)


@host_app.command("down")
def host_down(
    svc: str | None = typer.Option(
        None, "--svc", "-s", help="Optional specific service to stop"
    ),
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Stop all (or targeted) assigned services on this host."""
    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Stopping host '{runner.name}' (service={svc or 'all'})...[/bold blue]"
    )
    results = runner.down(service_name=svc)
    for s_name, ok in results.items():
        status_text = (
            "[bold green]Stopped[/bold green]" if ok else "[bold red]Failed[/bold red]"
        )
        console.print(f"  {s_name}: {status_text}")


@host_app.command("restart")
def host_restart(
    svc: str | None = typer.Option(
        None, "--svc", "-s", help="Optional specific service to restart"
    ),
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Restart all (or targeted) assigned services on this host."""
    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Restarting host '{runner.name}' (service={svc or 'all'})...[/bold blue]"
    )
    results = runner.restart(service_name=svc)
    for s_name, ok in results.items():
        status_text = (
            "[bold green]Restarted[/bold green]"
            if ok
            else "[bold red]Failed[/bold red]"
        )
        console.print(f"  {s_name}: {status_text}")


@host_app.command("destroy")
def host_destroy(
    svc: str | None = typer.Option(
        None, "--svc", "-s", help="Optional specific service to destroy"
    ),
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Confirm destruction without prompt"
    ),
) -> None:
    """Tear down and destroy assigned services on this host (requires confirmation)."""
    runner = get_current_host_runner(node)

    if not yes:
        target_desc = (
            f"service '{svc}'" if svc else f"all services on host '{runner.name}'"
        )
        typer.confirm(
            f"⚠️  Are you sure you want to destroy {target_desc}? This will stop containers and delete ephemeral volumes!",
            abort=True,
        )

    console.print(
        f"[bold red]>>> Destroying host '{runner.name}' services (service={svc or 'all'})...[/bold red]"
    )
    results = runner.destroy(service_name=svc)
    for s_name, ok in results.items():
        status_text = (
            "[bold green]Destroyed[/bold green]"
            if ok
            else "[bold red]Failed[/bold red]"
        )
        console.print(f"  {s_name}: {status_text}")


@host_app.command("status")
def host_status(
    svc: str | None = typer.Option(
        None, "--svc", "-s", help="Optional specific service to inspect"
    ),
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Query runtime status of services on this host."""
    runner = get_current_host_runner(node)
    statuses = runner.status(service_name=svc)
    table = Table(title=f"Host '{runner.name}' Services Status")
    table.add_column("Service", style="bold cyan")
    table.add_column("Details", style="green")

    for s_name, details in statuses.items():
        table.add_row(s_name, str(details))

    console.print(table)


@gui_app.callback(invoke_without_command=True)
def gui_callback(ctx: typer.Context) -> None:
    """Manage host GUI / headless display mode."""
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())
        raise typer.Exit(code=0)


@gui_app.command("status")
def host_gui_status(
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Inspect current GUI/headless, GRUB consoleblank, lid-switch, and backlight state."""
    runner = get_current_host_runner(node)
    try:
        status = runner.gui_status()
    except NotImplementedError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    _render_display_status(runner.name, status)


@gui_app.command("disable")
def host_gui_disable(
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Switch host into true headless mode (multi-user.target, blank screen, ignore lid)."""
    _elevate_if_needed("host gui disable")
    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Disabling GUI and enabling headless mode on '{runner.name}'...[/bold blue]"
    )
    try:
        status = runner.disable_gui()
    except NotImplementedError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    _render_display_status(runner.name, status)
    console.print(
        "[bold green]Headless mode applied.[/bold green] "
        "[dim]To revert later: uv run homelab host gui enable (or 'just macerator-gui enable' from your workstation).[/dim]"
    )


@gui_app.command("enable")
def host_gui_enable(
    node: str | None = typer.Option(
        None, "--node", "-n", help="Optional node name override"
    ),
) -> None:
    """Revert host back to graphical desktop mode (graphical.target, SDDM, backlight, lid policy)."""
    _elevate_if_needed("host gui enable")
    runner = get_current_host_runner(node)
    console.print(
        f"[bold blue]>>> Re-enabling graphical desktop (GUI) on '{runner.name}'...[/bold blue]"
    )
    try:
        status = runner.enable_gui()
    except NotImplementedError as exc:
        console.print(f"[bold red]Error:[/bold red] {exc}")
        raise typer.Exit(code=1) from exc

    _render_display_status(runner.name, status)
    console.print("[bold green]Graphical desktop mode restored.[/bold green]")
    if runner.headless:
        console.print(
            f"[yellow]Note:[/yellow] '{runner.name}' declares headless=True in code. "
            "Future 'homelab host setup' / 'homelab node deploy' runs will re-apply headless mode "
            "unless headless is set to False on its node runner."
        )
