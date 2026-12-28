"""Host display, GUI target, backlight, GRUB consoleblank, and lid-switch provider."""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

GRUB_DEFAULT_PATH = Path("/etc/default/grub")
BACKLIGHT_ROOT = Path("/sys/class/backlight")
LOGIND_DROPIN_PATH = Path("/etc/systemd/logind.conf.d/99-homelab-headless.conf")
TTY_DEVICE = Path("/dev/tty1")
DEFAULT_CONSOLEBLANK_SECONDS = 60
DISPLAY_MANAGER_UNITS = ("display-manager.service", "sddm.service")

LOGIND_HEADLESS_CONFIG = (
    "# Managed by Pluribus Homelab (homelab host gui disable)\n"
    "# Prevents laptop hardware from suspending when the physical lid is closed.\n"
    "[Login]\n"
    "HandleLidSwitch=ignore\n"
    "HandleLidSwitchExternalPower=ignore\n"
    "HandleLidSwitchDocked=ignore\n"
)

_GRUB_CMDLINE_RE = re.compile(
    r"^(GRUB_CMDLINE_LINUX_DEFAULT=)([\"'])(.*?)(\2)[ \t]*$",
    re.MULTILINE,
)


@dataclass(frozen=True)
class DisplayStatus:
    """Snapshot of a Linux host's headless / GUI display configuration."""

    default_target: str | None
    display_manager_active: bool
    display_manager_unit: str | None
    consoleblank_seconds: int | None
    lid_switch_ignored: bool
    backlight_devices: dict[str, dict[str, str]]

    @property
    def is_headless(self) -> bool:
        """True when configured for multi-user.target with no active display manager."""
        return (
            self.default_target == "multi-user.target"
            and not self.display_manager_active
        )


def _sudo_prefix(use_sudo: bool) -> list[str]:
    return ["sudo"] if use_sudo else []


def _write_system_file(
    path: Path,
    content: str,
    *,
    use_sudo: bool,
    create_parents: bool = False,
) -> bool:
    """Write content to a system file directly or via sudo tee."""
    if not use_sudo:
        if create_parents:
            path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return True

    if create_parents and not path.parent.exists():
        subprocess.run(["sudo", "mkdir", "-p", str(path.parent)], check=False)

    res = subprocess.run(
        ["sudo", "tee", str(path)],
        input=content,
        text=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )
    return res.returncode == 0


def _remove_system_file(path: Path, *, use_sudo: bool) -> bool:
    """Remove a system file if it exists. Returns True when a file was removed."""
    if not path.exists():
        return False
    if not use_sudo:
        path.unlink(missing_ok=True)
        return True
    res = subprocess.run(["sudo", "rm", "-f", str(path)], check=False)
    return res.returncode == 0


def get_grub_consoleblank(content: str) -> int | None:
    """Extract the configured consoleblank=<seconds> kernel parameter from GRUB config."""
    match = _GRUB_CMDLINE_RE.search(content)
    if not match:
        return None
    for token in match.group(3).split():
        if token.startswith("consoleblank="):
            raw_val = token.split("=", 1)[1]
            if raw_val.isdigit():
                return int(raw_val)
    return None


def update_grub_consoleblank(content: str, seconds: int | None) -> tuple[str, bool]:
    """Add, update, or remove consoleblank=<seconds> in GRUB_CMDLINE_LINUX_DEFAULT.

    Args:
        content: Raw text of /etc/default/grub.
        seconds: Target blanking timeout in seconds (e.g. 60), or None to remove it.

    Returns:
        Tuple of (updated_content, changed).
    """
    if seconds is not None and seconds < 0:
        raise ValueError("consoleblank timeout must be non-negative.")

    match = _GRUB_CMDLINE_RE.search(content)
    if not match:
        if seconds is None:
            return content, False
        suffix = "" if not content or content.endswith("\n") else "\n"
        return (
            f'{content}{suffix}GRUB_CMDLINE_LINUX_DEFAULT="consoleblank={seconds}"\n',
            True,
        )

    tokens = match.group(3).split()
    consoleblank_tokens = [t for t in tokens if t.startswith("consoleblank=")]
    other_tokens = [t for t in tokens if not t.startswith("consoleblank=")]

    if seconds is None:
        if not consoleblank_tokens:
            return content, False
        new_tokens = other_tokens
    else:
        target_token = f"consoleblank={seconds}"
        if consoleblank_tokens == [target_token]:
            return content, False
        new_tokens = [*other_tokens, target_token]

    quote = match.group(2)
    replacement = f"{match.group(1)}{quote}{' '.join(new_tokens)}{quote}"
    updated = content[: match.start()] + replacement + content[match.end() :]
    return updated, updated != content


def get_default_target() -> str | None:
    """Return the active systemd default target (e.g. multi-user.target)."""
    if not shutil.which("systemctl"):
        return None
    res = subprocess.run(
        ["systemctl", "get-default"],
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode == 0:
        return res.stdout.strip() or None
    return None


def get_active_display_manager() -> str | None:
    """Return the name of the active display manager systemd unit, or None if inactive."""
    if not shutil.which("systemctl"):
        return None
    for unit in DISPLAY_MANAGER_UNITS:
        res = subprocess.run(
            ["systemctl", "is-active", unit],
            capture_output=True,
            text=True,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip() == "active":
            if unit == "display-manager.service":
                resolved = subprocess.run(
                    ["systemctl", "show", "-p", "Id", "--value", unit],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                if resolved.returncode == 0 and resolved.stdout.strip():
                    return resolved.stdout.strip()
            return unit
    return None


def read_backlight_devices(
    backlight_root: Path = BACKLIGHT_ROOT,
) -> dict[str, dict[str, str]]:
    """Inspect sysfs backlight devices and return current brightness/power readings."""
    devices: dict[str, dict[str, str]] = {}
    if not backlight_root.exists():
        return devices

    for dev_dir in sorted(backlight_root.iterdir()):
        if not dev_dir.is_dir():
            continue
        info: dict[str, str] = {}
        for attr in ("brightness", "max_brightness", "bl_power"):
            attr_path = dev_dir / attr
            if attr_path.exists():
                try:
                    info[attr] = attr_path.read_text(encoding="utf-8").strip()
                except OSError:
                    info[attr] = "unreadable"
        if info:
            devices[dev_dir.name] = info
    return devices


def blank_display(
    *,
    use_sudo: bool,
    backlight_root: Path = BACKLIGHT_ROOT,
    tty_device: Path = TTY_DEVICE,
) -> None:
    """Immediately blank the Linux virtual console and power down laptop backlights."""
    sudo = _sudo_prefix(use_sudo)

    if tty_device.exists() and shutil.which("setterm"):
        subprocess.run(
            [
                *sudo,
                "sh",
                "-c",
                f"TERM=linux setterm --blank 1 --powerdown 1 --blank force <{tty_device}",
            ],
            check=False,
        )

    if backlight_root.exists():
        for dev_dir in sorted(backlight_root.iterdir()):
            if not dev_dir.is_dir():
                continue
            brightness = dev_dir / "brightness"
            if brightness.exists():
                _write_system_file(brightness, "0\n", use_sudo=use_sudo)
            bl_power = dev_dir / "bl_power"
            if bl_power.exists():
                _write_system_file(bl_power, "4\n", use_sudo=use_sudo)


def unblank_display(
    *,
    use_sudo: bool,
    backlight_root: Path = BACKLIGHT_ROOT,
    tty_device: Path = TTY_DEVICE,
) -> None:
    """Power laptop backlights back on and wake the Linux virtual console."""
    sudo = _sudo_prefix(use_sudo)

    if backlight_root.exists():
        for dev_dir in sorted(backlight_root.iterdir()):
            if not dev_dir.is_dir():
                continue
            bl_power = dev_dir / "bl_power"
            if bl_power.exists():
                _write_system_file(bl_power, "0\n", use_sudo=use_sudo)

            brightness = dev_dir / "brightness"
            max_brightness = dev_dir / "max_brightness"
            if brightness.exists():
                try:
                    current = int(brightness.read_text(encoding="utf-8").strip())
                except (OSError, ValueError):
                    current = 0
                if current == 0:
                    target = 1
                    if max_brightness.exists():
                        try:
                            max_val = int(
                                max_brightness.read_text(encoding="utf-8").strip()
                            )
                            if max_val > 0:
                                target = max(1, max_val // 2)
                        except (OSError, ValueError):
                            pass
                    _write_system_file(brightness, f"{target}\n", use_sudo=use_sudo)

    if tty_device.exists() and shutil.which("setterm"):
        subprocess.run(
            [
                *sudo,
                "sh",
                "-c",
                f"TERM=linux setterm --blank poke <{tty_device}",
            ],
            check=False,
        )


def configure_grub_consoleblank(
    seconds: int | None,
    *,
    use_sudo: bool,
    grub_path: Path = GRUB_DEFAULT_PATH,
) -> bool:
    """Idempotently set or remove consoleblank=<seconds> in /etc/default/grub.

    Runs update-grub only when /etc/default/grub actually changed.
    Returns True if GRUB configuration was updated.
    """
    if not grub_path.exists():
        return False

    original = grub_path.read_text(encoding="utf-8")
    updated, changed = update_grub_consoleblank(original, seconds)
    if not changed:
        return False

    if not _write_system_file(grub_path, updated, use_sudo=use_sudo):
        return False

    if shutil.which("update-grub"):
        subprocess.run([*_sudo_prefix(use_sudo), "update-grub"], check=False)

    return True


def configure_lid_switch_ignore(
    ignore: bool,
    *,
    use_sudo: bool,
    dropin_path: Path = LOGIND_DROPIN_PATH,
) -> bool:
    """Idempotently install or remove the systemd-logind lid-switch ignore drop-in.

    Restarts systemd-logind only when the drop-in file actually changes.
    Returns True if the drop-in file was created, updated, or removed.
    """
    changed = False
    if ignore:
        existing = (
            dropin_path.read_text(encoding="utf-8") if dropin_path.exists() else None
        )
        if existing != LOGIND_HEADLESS_CONFIG:
            changed = _write_system_file(
                dropin_path,
                LOGIND_HEADLESS_CONFIG,
                use_sudo=use_sudo,
                create_parents=True,
            )
    else:
        changed = _remove_system_file(dropin_path, use_sudo=use_sudo)

    if changed and shutil.which("systemctl"):
        subprocess.run(
            [*_sudo_prefix(use_sudo), "systemctl", "restart", "systemd-logind"],
            check=False,
        )

    return changed


def get_display_status(
    *,
    grub_path: Path = GRUB_DEFAULT_PATH,
    backlight_root: Path = BACKLIGHT_ROOT,
    dropin_path: Path = LOGIND_DROPIN_PATH,
) -> DisplayStatus:
    """Inspect and return the host's current GUI/headless display state."""
    default_target = get_default_target()
    dm_unit = get_active_display_manager()
    consoleblank: int | None = None
    if grub_path.exists():
        try:
            consoleblank = get_grub_consoleblank(grub_path.read_text(encoding="utf-8"))
        except OSError:
            consoleblank = None

    return DisplayStatus(
        default_target=default_target,
        display_manager_active=dm_unit is not None,
        display_manager_unit=dm_unit,
        consoleblank_seconds=consoleblank,
        lid_switch_ignored=dropin_path.exists(),
        backlight_devices=read_backlight_devices(backlight_root),
    )


def disable_gui(
    *,
    use_sudo: bool,
    consoleblank_seconds: int = DEFAULT_CONSOLEBLANK_SECONDS,
    grub_path: Path = GRUB_DEFAULT_PATH,
    backlight_root: Path = BACKLIGHT_ROOT,
    dropin_path: Path = LOGIND_DROPIN_PATH,
    tty_device: Path = TTY_DEVICE,
) -> DisplayStatus:
    """Idempotently switch a Linux host into true headless mode.

    1. Sets systemd default target to multi-user.target.
    2. Stops any active display manager (e.g. sddm.service).
    3. Configures GRUB consoleblank=<seconds> and runs update-grub if changed.
    4. Installs systemd-logind drop-in to ignore lid-close suspend events.
    5. Immediately blanks tty1 and powers down laptop panel backlights.
    """
    sudo = _sudo_prefix(use_sudo)

    if shutil.which("systemctl"):
        if get_default_target() != "multi-user.target":
            subprocess.run(
                [*sudo, "systemctl", "set-default", "multi-user.target"],
                check=False,
            )
        active_dm = get_active_display_manager()
        if active_dm:
            subprocess.run(
                [*sudo, "systemctl", "stop", active_dm],
                check=False,
            )

    configure_grub_consoleblank(
        consoleblank_seconds,
        use_sudo=use_sudo,
        grub_path=grub_path,
    )
    configure_lid_switch_ignore(
        True,
        use_sudo=use_sudo,
        dropin_path=dropin_path,
    )
    blank_display(
        use_sudo=use_sudo,
        backlight_root=backlight_root,
        tty_device=tty_device,
    )

    return get_display_status(
        grub_path=grub_path,
        backlight_root=backlight_root,
        dropin_path=dropin_path,
    )


def enable_gui(
    *,
    use_sudo: bool,
    grub_path: Path = GRUB_DEFAULT_PATH,
    backlight_root: Path = BACKLIGHT_ROOT,
    dropin_path: Path = LOGIND_DROPIN_PATH,
    tty_device: Path = TTY_DEVICE,
) -> DisplayStatus:
    """Revert a headless Linux host back to graphical desktop mode.

    1. Restores systemd default target to graphical.target.
    2. Removes consoleblank from GRUB and runs update-grub if changed.
    3. Removes the systemd-logind lid-switch ignore drop-in.
    4. Restores laptop panel backlight and unblanks tty1.
    5. Starts graphical.target (and display-manager.service if needed).
    """
    sudo = _sudo_prefix(use_sudo)

    configure_grub_consoleblank(
        None,
        use_sudo=use_sudo,
        grub_path=grub_path,
    )
    configure_lid_switch_ignore(
        False,
        use_sudo=use_sudo,
        dropin_path=dropin_path,
    )
    unblank_display(
        use_sudo=use_sudo,
        backlight_root=backlight_root,
        tty_device=tty_device,
    )

    if shutil.which("systemctl"):
        if get_default_target() != "graphical.target":
            subprocess.run(
                [*sudo, "systemctl", "set-default", "graphical.target"],
                check=False,
            )
        if not get_active_display_manager():
            subprocess.run(
                [*sudo, "systemctl", "start", "graphical.target"],
                check=False,
            )
            if not get_active_display_manager():
                subprocess.run(
                    [*sudo, "systemctl", "start", "display-manager.service"],
                    check=False,
                )

    return get_display_status(
        grub_path=grub_path,
        backlight_root=backlight_root,
        dropin_path=dropin_path,
    )
