"""Unit tests for headless display, GRUB consoleblank, backlight, and lid-switch provider."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from nodes.macerator.runner import MaceratorRunner
from nodes.registry import get_node_runner
from providers.display import (
    LOGIND_HEADLESS_CONFIG,
    DisplayStatus,
    blank_display,
    configure_grub_consoleblank,
    configure_lid_switch_ignore,
    disable_gui,
    enable_gui,
    get_display_status,
    get_grub_consoleblank,
    read_backlight_devices,
    unblank_display,
    update_grub_consoleblank,
)


class TestGrubConsoleblankHelpers:
    """Pure string-transformation tests for /etc/default/grub editing."""

    def test_appends_consoleblank_to_existing_cmdline(self):
        content = 'GRUB_DEFAULT=0\nGRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n'
        updated, changed = update_grub_consoleblank(content, 60)
        assert changed is True
        assert 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash consoleblank=60"' in updated
        assert get_grub_consoleblank(updated) == 60

    def test_idempotent_when_already_configured(self):
        content = 'GRUB_CMDLINE_LINUX_DEFAULT="consoleblank=60 quiet splash"\n'
        updated, changed = update_grub_consoleblank(content, 60)
        assert changed is False
        assert updated == content
        assert get_grub_consoleblank(content) == 60

    def test_updates_different_consoleblank_value(self):
        content = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash consoleblank=300"\n'
        updated, changed = update_grub_consoleblank(content, 60)
        assert changed is True
        assert 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash consoleblank=60"' in updated
        assert "consoleblank=300" not in updated

    def test_handles_empty_cmdline(self):
        content = 'GRUB_CMDLINE_LINUX_DEFAULT=""\n'
        updated, changed = update_grub_consoleblank(content, 60)
        assert changed is True
        assert updated == 'GRUB_CMDLINE_LINUX_DEFAULT="consoleblank=60"\n'

    def test_ignores_commented_line_and_appends_active_line(self):
        content = '#GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\nGRUB_TIMEOUT=0\n'
        updated, changed = update_grub_consoleblank(content, 60)
        assert changed is True
        assert '#GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"' in updated
        assert '\nGRUB_CMDLINE_LINUX_DEFAULT="consoleblank=60"\n' in updated

    def test_removes_consoleblank_cleanly(self):
        content = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash consoleblank=60"\n'
        updated, changed = update_grub_consoleblank(content, None)
        assert changed is True
        assert updated == 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n'
        assert get_grub_consoleblank(updated) is None

    def test_remove_is_idempotent_when_absent(self):
        content = 'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n'
        updated, changed = update_grub_consoleblank(content, None)
        assert changed is False
        assert updated == content

    def test_negative_seconds_raises_value_error(self):
        with pytest.raises(ValueError, match="non-negative"):
            update_grub_consoleblank('GRUB_CMDLINE_LINUX_DEFAULT=""\n', -1)


def test_configure_grub_consoleblank_runs_update_grub_only_on_change(tmp_path: Path):
    """Verify update-grub runs once when file changes and is skipped when idempotent."""
    grub_file = tmp_path / "grub"
    grub_file.write_text(
        'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n', encoding="utf-8"
    )

    with (
        patch("providers.display.shutil.which", return_value="/usr/sbin/update-grub"),
        patch("providers.display.subprocess.run") as mock_run,
    ):
        assert (
            configure_grub_consoleblank(60, use_sudo=False, grub_path=grub_file) is True
        )
        mock_run.assert_called_once_with(["update-grub"], check=False)
        assert 'consoleblank=60"' in grub_file.read_text(encoding="utf-8")

        # Second call is a no-op
        mock_run.reset_mock()
        assert (
            configure_grub_consoleblank(60, use_sudo=False, grub_path=grub_file)
            is False
        )
        mock_run.assert_not_called()

        # Removing reverts cleanly and triggers update-grub
        assert (
            configure_grub_consoleblank(None, use_sudo=False, grub_path=grub_file)
            is True
        )
        mock_run.assert_called_once_with(["update-grub"], check=False)
        assert "consoleblank" not in grub_file.read_text(encoding="utf-8")


def test_configure_lid_switch_ignore_lifecycle(tmp_path: Path):
    """Verify logind drop-in creation, idempotency, and removal."""
    dropin = tmp_path / "logind.conf.d" / "99-homelab-headless.conf"

    with (
        patch("providers.display.shutil.which", return_value="/usr/bin/systemctl"),
        patch("providers.display.subprocess.run") as mock_run,
    ):
        assert (
            configure_lid_switch_ignore(True, use_sudo=False, dropin_path=dropin)
            is True
        )
        assert dropin.read_text(encoding="utf-8") == LOGIND_HEADLESS_CONFIG
        mock_run.assert_called_once_with(
            ["systemctl", "restart", "systemd-logind"], check=False
        )

        # Idempotent second call
        mock_run.reset_mock()
        assert (
            configure_lid_switch_ignore(True, use_sudo=False, dropin_path=dropin)
            is False
        )
        mock_run.assert_not_called()

        # Revert removes drop-in and restarts logind
        assert (
            configure_lid_switch_ignore(False, use_sudo=False, dropin_path=dropin)
            is True
        )
        assert not dropin.exists()
        mock_run.assert_called_once_with(
            ["systemctl", "restart", "systemd-logind"], check=False
        )

        # Idempotent second revert
        mock_run.reset_mock()
        assert (
            configure_lid_switch_ignore(False, use_sudo=False, dropin_path=dropin)
            is False
        )
        mock_run.assert_not_called()


def test_blank_and_unblank_backlight_devices(tmp_path: Path):
    """Verify backlight brightness and bl_power toggle cleanly and restore 50% brightness."""
    backlight_root = tmp_path / "backlight"
    intel = backlight_root / "intel_backlight"
    intel.mkdir(parents=True)
    (intel / "brightness").write_text("48000\n", encoding="utf-8")
    (intel / "max_brightness").write_text("96000\n", encoding="utf-8")
    (intel / "bl_power").write_text("0\n", encoding="utf-8")

    tty_file = tmp_path / "tty1"
    tty_file.write_text("", encoding="utf-8")

    with (
        patch("providers.display.shutil.which", return_value="/usr/bin/setterm"),
        patch("providers.display.subprocess.run") as mock_run,
    ):
        blank_display(
            use_sudo=False,
            backlight_root=backlight_root,
            tty_device=tty_file,
        )
        assert (intel / "brightness").read_text(encoding="utf-8").strip() == "0"
        assert (intel / "bl_power").read_text(encoding="utf-8").strip() == "4"
        assert any("setterm --blank 1" in str(c) for c in mock_run.call_args_list)

        readings = read_backlight_devices(backlight_root)
        assert readings["intel_backlight"] == {
            "brightness": "0",
            "max_brightness": "96000",
            "bl_power": "4",
        }

        mock_run.reset_mock()
        unblank_display(
            use_sudo=False,
            backlight_root=backlight_root,
            tty_device=tty_file,
        )
        assert (intel / "bl_power").read_text(encoding="utf-8").strip() == "0"
        assert (intel / "brightness").read_text(encoding="utf-8").strip() == "48000"
        assert any("setterm --blank poke" in str(c) for c in mock_run.call_args_list)


def test_disable_and_enable_gui_orchestration(tmp_path: Path):
    """Verify disable_gui and enable_gui coordinate systemd, GRUB, logind, and backlight."""
    grub_file = tmp_path / "grub"
    grub_file.write_text(
        'GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"\n', encoding="utf-8"
    )
    dropin = tmp_path / "logind.conf.d" / "99-homelab-headless.conf"
    backlight_root = tmp_path / "backlight"
    dev = backlight_root / "intel_backlight"
    dev.mkdir(parents=True)
    (dev / "brightness").write_text("100\n", encoding="utf-8")
    (dev / "max_brightness").write_text("200\n", encoding="utf-8")
    (dev / "bl_power").write_text("0\n", encoding="utf-8")
    tty_file = tmp_path / "tty1"
    tty_file.write_text("", encoding="utf-8")

    # Track simulated systemd state
    state = {"target": "graphical.target", "dm_active": True}

    def fake_run(cmd: list[str], *args, **kwargs):
        if cmd == ["systemctl", "get-default"]:
            return MagicMock(returncode=0, stdout=f"{state['target']}\n")
        if cmd[:2] == ["systemctl", "is-active"]:
            return MagicMock(
                returncode=0 if state["dm_active"] else 3,
                stdout="active\n" if state["dm_active"] else "inactive\n",
            )
        if cmd[:4] == ["systemctl", "show", "-p", "Id"]:
            return MagicMock(returncode=0, stdout="sddm.service\n")
        if cmd[:2] == ["systemctl", "set-default"]:
            state["target"] = cmd[2]
            return MagicMock(returncode=0)
        if cmd[:2] == ["systemctl", "stop"]:
            state["dm_active"] = False
            return MagicMock(returncode=0)
        if cmd[:2] == ["systemctl", "start"] and cmd[2] in (
            "graphical.target",
            "display-manager.service",
        ):
            state["dm_active"] = True
            return MagicMock(returncode=0)
        return MagicMock(returncode=0, stdout="")

    with (
        patch("providers.display.shutil.which", return_value="/usr/bin/tool"),
        patch("providers.display.subprocess.run", side_effect=fake_run),
    ):
        status_off = disable_gui(
            use_sudo=False,
            grub_path=grub_file,
            backlight_root=backlight_root,
            dropin_path=dropin,
            tty_device=tty_file,
        )
        assert status_off.is_headless is True
        assert status_off.default_target == "multi-user.target"
        assert status_off.display_manager_active is False
        assert status_off.consoleblank_seconds == 60
        assert status_off.lid_switch_ignored is True
        assert status_off.backlight_devices["intel_backlight"]["brightness"] == "0"
        assert status_off.backlight_devices["intel_backlight"]["bl_power"] == "4"

        status_on = enable_gui(
            use_sudo=False,
            grub_path=grub_file,
            backlight_root=backlight_root,
            dropin_path=dropin,
            tty_device=tty_file,
        )
        assert status_on.is_headless is False
        assert status_on.default_target == "graphical.target"
        assert status_on.display_manager_active is True
        assert status_on.display_manager_unit == "sddm.service"
        assert status_on.consoleblank_seconds is None
        assert status_on.lid_switch_ignored is False
        assert status_on.backlight_devices["intel_backlight"]["brightness"] == "100"
        assert status_on.backlight_devices["intel_backlight"]["bl_power"] == "0"


def test_macerator_setup_host_enforces_headless_only_when_requested():
    """Verify setup_host calls disable_gui by default and skips it when apply_display_mode=False."""
    runner = get_node_runner("macerator")
    assert isinstance(runner, MaceratorRunner)
    assert runner.headless is True

    fake_status = DisplayStatus(
        default_target="multi-user.target",
        display_manager_active=False,
        display_manager_unit=None,
        consoleblank_seconds=60,
        lid_switch_ignored=True,
        backlight_devices={},
    )

    with (
        patch("nodes.macerator.runner.Path.mkdir"),
        patch("nodes.macerator.runner.shutil.which", return_value=None),
        patch.object(runner, "disable_gui", return_value=fake_status) as mock_disable,
    ):
        assert runner.setup_host() is True
        mock_disable.assert_called_once()

        mock_disable.reset_mock()
        assert runner.setup_host(apply_display_mode=False) is True
        mock_disable.assert_not_called()


def test_aperio_does_not_support_gui_management():
    """Verify cloud gateway node cleanly rejects GUI/display management calls."""
    aperio = get_node_runner("aperio")
    assert aperio.headless is False
    with pytest.raises(NotImplementedError):
        aperio.gui_status()
    with pytest.raises(NotImplementedError):
        aperio.disable_gui()
    with pytest.raises(NotImplementedError):
        aperio.enable_gui()


def test_get_display_status_when_system_paths_missing(tmp_path: Path):
    """Verify get_display_status degrades gracefully when system paths or systemctl are absent."""
    with patch("providers.display.shutil.which", return_value=None):
        status = get_display_status(
            grub_path=tmp_path / "missing-grub",
            backlight_root=tmp_path / "missing-backlight",
            dropin_path=tmp_path / "missing-dropin",
        )
        assert status.default_target is None
        assert status.display_manager_active is False
        assert status.consoleblank_seconds is None
        assert status.lid_switch_ignored is False
        assert status.backlight_devices == {}
        assert status.is_headless is False
