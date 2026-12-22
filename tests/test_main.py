import pytest
import main as application

from contextlib import nullcontext
from unittest.mock import Mock
from types import SimpleNamespace
from dataclasses import replace

import app_settings

@pytest.mark.parametrize(
  ("arguments", "show_notice"),
  [
    ([], True),
    (["--debug"], True),
    (["--startup"], False),
    (["--startup", "--debug"], False),
  ],
)
def test_duplicate_instance(monkeypatch, arguments, show_notice):
  monkeypatch.setattr(
    application.sys,
    "argv",
    ["main.py", *arguments],
  )

  monkeypatch.setattr(
    application,
    "single_instance",
    lambda: nullcontext(False),
  )

  run_application = Mock()
  qt_app = Mock()
  notice = Mock()
  configure_logging = Mock()

  monkeypatch.setattr(application, "run_application", run_application)
  monkeypatch.setattr(application, "QApplication", qt_app)
  monkeypatch.setattr(application, "show_notification", notice)
  monkeypatch.setattr(application, "configure_logging", configure_logging)

  assert application.main() == 0

  run_application.assert_not_called()
  configure_logging.assert_not_called()

  if show_notice:
    qt_app.assert_called_once()
    notice.assert_called_once_with("already_running")

    app = qt_app.return_value

    app.setQuitOnLastWindowClosed.assert_called_once_with(False)
    notice.return_value.destroyed.connect.assert_called_once_with(
      app.quit
    )
    app.exec.assert_called_once()
  else:
    qt_app.assert_not_called()
    notice.assert_not_called()


def test_first_instance_starts_application(monkeypatch):
  monkeypatch.setattr(
    application.sys,
    "argv",
    ["main.py", "--debug"],
  )

  monkeypatch.setattr(
    application,
    "single_instance",
    lambda: nullcontext(True),
  )

  run_application = Mock(return_value=7)
  monkeypatch.setattr(application, "run_application", run_application)

  configure_logging = Mock()
  monkeypatch.setattr(application, "configure_logging", configure_logging)

  assert application.main() == 7

  run_application.assert_called_once()

  args, qt_args = run_application.call_args.args

  assert args.debug is True
  assert args.startup is False
  assert qt_args == []

  configure_logging.assert_called_once_with(True)


@pytest.mark.parametrize("frozen", [False, True])
def test_logging_only_enabled_in_debug(monkeypatch, tmp_path, frozen):
  monkeypatch.setattr(application.sys, "frozen", frozen, raising=False)

  if frozen:
    monkeypatch.setattr(
      application.sys,
      "executable",
      str(tmp_path / "ArctisTray-beta.exe"),
    )
    expected_path = tmp_path / "ArctisTray-beta_log.log"
  else:
    monkeypatch.setattr(
      app_settings,
      "__file__",
      str(tmp_path / "app_settings.py"),
    )
    expected_path = tmp_path / "ArctisTray_log.log"

  basic_config = Mock()
  monkeypatch.setattr(application.logging, "basicConfig", basic_config)

  application.configure_logging(False)

  basic_config.assert_not_called()
  assert not expected_path.exists()

  application.configure_logging(True)

  basic_config.assert_called_once()

  options = basic_config.call_args.kwargs

  assert options["filename"] == expected_path
  assert options["filemode"] == "w"
  assert options["level"] == application.logging.DEBUG

@pytest.fixture
def startup_controls(monkeypatch):
  panel = Mock()

  supported = Mock(return_value=True)
  read = Mock(return_value=False)
  write = Mock()

  monkeypatch.setattr(
    application,
    "is_startup_supported",
    supported,
  )

  monkeypatch.setattr(
    application,
    "is_startup_enabled",
    read,
  )

  monkeypatch.setattr(
    application,
    "set_startup_enabled",
    write,
  )

  return panel, supported, read, write


def test_startup_unsupported(startup_controls):
  panel, supported, read, write = startup_controls

  supported.return_value = False

  application.configure_startup(panel)

  panel.startup.setEnabled.assert_called_once_with(False)
  panel.startup.clicked.connect.assert_not_called()

  read.assert_not_called()
  write.assert_not_called()


@pytest.mark.parametrize("enabled", [False, True])
def test_startup_initial_state(startup_controls, enabled):
  panel, supported, read, write = startup_controls

  read.return_value = enabled

  application.configure_startup(panel)

  panel.startup.setChecked.assert_called_once_with(enabled)
  panel.startup.setEnabled.assert_called_with(True)
  panel.startup.clicked.connect.assert_called_once()

  write.assert_not_called()


@pytest.mark.parametrize("checked", [False, True])
def test_startup_changed(startup_controls, checked):
  panel, supported, read, write = startup_controls

  read.return_value = not checked

  application.configure_startup(panel)

  callback = panel.startup.clicked.connect.call_args.args[0]
  callback(checked)

  write.assert_called_once_with(checked)
  panel.show_startup_save_error.assert_not_called()


@pytest.mark.parametrize("checked", [False, True])
def test_startup_write_error(startup_controls, checked):
  panel, supported, read, write = startup_controls

  read.return_value = not checked
  write.side_effect = PermissionError

  application.configure_startup(panel)

  callback = panel.startup.clicked.connect.call_args.args[0]
  callback(checked)

  write.assert_called_once_with(checked)
  panel.startup.setChecked.assert_called_with(not checked)
  panel.show_startup_save_error.assert_called_once()


def test_startup_read_error(startup_controls):
  panel, supported, read, write = startup_controls

  read.side_effect = PermissionError

  application.configure_startup(panel)

  panel.startup.setEnabled.assert_called_once_with(False)
  panel.startup.clicked.connect.assert_not_called()
  panel.show_startup_save_error.assert_not_called()

  write.assert_not_called()

@pytest.mark.parametrize(
  ("debug", "startup", "notify_startup", "show_notice"),
  [
    (False, False, False, True),
    (True, False, False, False),
    (False, True, False, False),
    (True, True, False, False),
    (False, True, True, True),
    (True, True, True, True),
    (False, False, True, True),
  ],
)
def test_first_instance_notification(
  monkeypatch,
  debug,
  startup,
  notify_startup,
  show_notice,
):
  for name in (
    "QApplication",
    "QSystemTrayIcon",
    "TrayController",
    "configure_startup",
    "load_settings",
    "ArctisDevice",
    "AudioController",
    "QTimer",
    "show_notification",
  ):
    monkeypatch.setattr(application, name, Mock())

  monkeypatch.setattr(
    application,
    "signal",
    Mock(SIGINT=application.signal.SIGINT),
  )

  app = application.QApplication.return_value
  app.exec.return_value = 0

  args = SimpleNamespace(
    debug=debug,
    startup=startup,
  )

  application.load_settings.return_value = app_settings.AppSettings(
    notify_windows_startup=notify_startup,
  )

  assert application.run_application(args, []) == 0

  if show_notice:
    application.show_notification.assert_called_once_with(
      "started",
      on_click=application.TrayController.return_value.show_panel,
    )
  else:
    application.show_notification.assert_not_called()

@pytest.mark.parametrize("startup", [False, True])
@pytest.mark.parametrize("enabled", [False, True])
def test_critical_battery_notification(
  monkeypatch,
  startup,
  enabled,
):
  for name in (
    "QApplication",
    "QSystemTrayIcon",
    "TrayController",
    "configure_startup",
    "load_settings",
    "ArctisDevice",
    "AudioController",
    "QTimer",
    "show_notification",
  ):
    monkeypatch.setattr(application, name, Mock())

  monkeypatch.setattr(
    application,
    "signal",
    Mock(SIGINT=application.signal.SIGINT),
  )

  app = application.QApplication.return_value
  started_notice = Mock()
  battery_notice = Mock()

  application.load_settings.return_value = app_settings.AppSettings(
    notify_audio_change=False,
    notify_low_battery=enabled,
  )

  application.show_notification.side_effect = (
    [battery_notice]
    if startup
    else [started_notice, battery_notice]
  )

  def simulate_events():
    device = application.ArctisDevice.return_value
    audio = application.AudioController.return_value

    device.state = SimpleNamespace(
      dongle_connected=True,
      headset_on="on",
      battery_level=0,
      battery_status="discharging",
    )

    device_callback = (
      application.ArctisDevice.call_args.kwargs["on_event"]
    )

    audio_callback = (
      audio.add_listener.call_args.args[0]
    )

    refresh = (
      application.QTimer.return_value
      .timeout.connect.call_args_list[0].args[0]
    )

    device_callback(SimpleNamespace(state=device.state))
    refresh()

    assert application.show_notification.call_count == (
      0 if startup else 1
    )

    audio_callback(
      audio,
      "automatic_audio_changed",
      activated=True,
      output_changed=True,
      input_changed=False,
      initial=False,
    )
    refresh()

    device_callback(SimpleNamespace(state=device.state))
    audio_callback(
      audio,
      "automatic_audio_changed",
      activated=True,
      output_changed=True,
      input_changed=False,
      initial=False,
    )
    refresh()

    return 0

  app.exec.side_effect = simulate_events

  assert application.run_application(
    SimpleNamespace(debug=False, startup=startup),
    [],
  ) == 0

  calls = application.show_notification.call_args_list

  assert len(calls) == (
    (0 if startup else 1) + int(enabled)
  )

  if enabled:
    assert calls[-1].args == ("battery_low",)
    assert calls[-1].kwargs["indicator"].critical is True

    assert calls[-1].kwargs["on_click"] == (
      application.TrayController.return_value.show_panel
    )

  if not startup:
    assert calls[0].args == ("started",)

    if enabled:
      started_notice.close.assert_called_once()
    else:
      started_notice.close.assert_not_called()

@pytest.mark.parametrize(
  ("enabled", "previous_id", "selected_id"),
  [
    (False, None, "mic"),
    (True, "mic", None),
    (True, "mic", "other"),
    (False, None, None),
  ],
)
def test_input_settings_selection(
  monkeypatch,
  enabled,
  previous_id,
  selected_id,
):
  for name in (
    "QApplication",
    "QSystemTrayIcon",
    "TrayController",
    "configure_startup",
    "load_settings",
    "save_settings",
    "ArctisDevice",
    "AudioController",
    "QTimer",
    "show_notification",
  ):
    monkeypatch.setattr(application, name, Mock())

  monkeypatch.setattr(
    application,
    "signal",
    Mock(SIGINT=application.signal.SIGINT),
  )

  original = app_settings.AppSettings(
    restore_output="speakers",
    auto_input=enabled,
    input_device=previous_id,
  )

  expected = app_settings.AppSettings(
    restore_output="speakers",
    auto_input=selected_id is not None,
    input_device=selected_id,
  )

  application.load_settings.return_value = original

  app = application.QApplication.return_value
  panel = application.TrayController.return_value.panel
  audio = application.AudioController.return_value

  def simulate_selection():
    panel.input_combo.itemData.return_value = selected_id

    callback = (
      panel.input_combo.activated.connect.call_args.args[0]
    )

    callback(0 if selected_id is None else 1)

    return 0

  app.exec.side_effect = simulate_selection

  assert application.run_application(
    SimpleNamespace(debug=True, startup=False),
    [],
  ) == 0

  if original == expected:
    application.save_settings.assert_not_called()
    audio.update_settings.assert_not_called()
  else:
    application.save_settings.assert_called_once_with(expected)
    audio.update_settings.assert_called_once_with(expected)

@pytest.mark.parametrize(
  ("setting", "checked"),
  [
    ("notify_windows_startup", True),
    ("notify_audio_change", False),
    ("notify_low_battery", False),
  ],
)
@pytest.mark.parametrize("save_error", [False, True])
def test_notification_settings_selection(
  monkeypatch,
  setting,
  checked,
  save_error,
):
  for name in (
    "QApplication",
    "QSystemTrayIcon",
    "TrayController",
    "configure_startup",
    "load_settings",
    "save_settings",
    "ArctisDevice",
    "AudioController",
    "QTimer",
    "show_notification",
  ):
    monkeypatch.setattr(application, name, Mock())

  monkeypatch.setattr(
    application,
    "signal",
    Mock(SIGINT=application.signal.SIGINT),
  )

  original = app_settings.AppSettings(
    restore_output="speakers",
    auto_input=True,
    input_device="mic",
  )

  expected = replace(
    original,
    **{setting: checked},
  )

  application.load_settings.return_value = original

  if save_error:
    application.save_settings.side_effect = OSError(
      "Simulated write error"
    )

  app = application.QApplication.return_value
  panel = application.TrayController.return_value.panel
  audio = application.AudioController.return_value

  def simulate_selection():
    checkbox = getattr(panel, setting)

    callback = (
      checkbox.clicked.connect.call_args.args[0]
    )

    callback(checked)

    return 0

  app.exec.side_effect = simulate_selection

  assert application.run_application(
    SimpleNamespace(debug=True, startup=False),
    [],
  ) == 0

  application.save_settings.assert_called_once_with(expected)

  if save_error:
    audio.update_settings.assert_not_called()

    assert panel.update_notification_settings.call_count == 2

    panel.update_notification_settings.assert_called_with(
      original
    )

    panel.show_settings_save_error.assert_called_once()

  else:
    audio.update_settings.assert_called_once_with(expected)

@pytest.mark.parametrize(
  (
    "enabled",
    "activated",
    "output_changed",
    "input_changed",
    "expected_key",
    "expected_microphone",
  ),
  [
    (True, True, True, True, "powered_on", True),
    (True, True, True, False, "powered_on", False),
    (True, True, False, True, "powered_on", True),
    (True, False, True, True, "powered_off", True),
    (True, False, True, False, "powered_off", False),
    (False, True, True, True, None, False),
    (True, True, False, False, None, False),
  ],
)
def test_audio_change_notification(
  monkeypatch,
  enabled,
  activated,
  output_changed,
  input_changed,
  expected_key,
  expected_microphone,
):
  for name in (
    "QApplication",
    "QSystemTrayIcon",
    "TrayController",
    "configure_startup",
    "load_settings",
    "ArctisDevice",
    "AudioController",
    "QTimer",
    "show_notification",
  ):
    monkeypatch.setattr(application, name, Mock())

  monkeypatch.setattr(
    application,
    "signal",
    Mock(SIGINT=application.signal.SIGINT),
  )

  application.load_settings.return_value = app_settings.AppSettings(
    notify_audio_change=enabled,
  )

  app = application.QApplication.return_value
  audio = application.AudioController.return_value
  device = application.ArctisDevice.return_value

  def simulate_events():
    device.state = SimpleNamespace(
      dongle_connected=True,
      headset_on="on" if activated else "off",
      battery_level=3,
      battery_status="discharging",
    )

    callback = audio.add_listener.call_args.args[0]

    callback(
      audio,
      "automatic_audio_changed",
      activated=activated,
      output_changed=output_changed,
      input_changed=input_changed,
    )

    refresh = (
      application.QTimer.return_value
      .timeout.connect.call_args_list[0].args[0]
    )

    refresh()

    return 0

  app.exec.side_effect = simulate_events

  assert application.run_application(
    SimpleNamespace(debug=False, startup=True),
    [],
  ) == 0

  if expected_key is None:
    application.show_notification.assert_not_called()

  else:
    application.show_notification.assert_called_once_with(
      expected_key,
      on_click=application.TrayController.return_value.show_panel,
      input_changed=expected_microphone,
    )

@pytest.mark.parametrize(
  ("connected", "power"),
  [
    (True, "off"),
    (False, None),
  ],
)
def test_battery_estimate_persistence(
  monkeypatch,
  connected,
  power,
):
  from arctis_device import DeviceState
  from dataclasses import replace

  for name in (
    "QApplication",
    "QSystemTrayIcon",
    "TrayController",
    "configure_startup",
    "load_settings",
    "save_settings",
    "ArctisDevice",
    "AudioController",
    "QTimer",
    "show_notification",
  ):
    monkeypatch.setattr(application, name, Mock())

  monkeypatch.setattr(
    application,
    "signal",
    Mock(SIGINT=application.signal.SIGINT),
  )

  original = app_settings.AppSettings(
    restore_output="speakers",
    battery_estimated_percent=68.25,
    battery_autonomy_hours=28.5,
  )

  application.load_settings.return_value = original

  app = application.QApplication.return_value
  device = application.ArctisDevice.return_value

  def simulate_events():
    arguments = application.ArctisDevice.call_args.kwargs

    assert arguments["battery_estimated_percent"] == 68.25
    assert arguments["battery_autonomy_hours"] == 28.5

    callback = arguments["on_event"]

    refresh = (
      application.QTimer.return_value
      .timeout.connect.call_args_list[0].args[0]
    )

    device.state = DeviceState(
      dongle_connected=True,
      headset_on="on",
      battery_level=3,
      battery_status="discharging",
      battery_estimated_percent=66.5,
      battery_autonomy_hours=28.5,
    )

    callback(SimpleNamespace(state=device.state))
    refresh()

    application.save_settings.assert_not_called()

    device.state = replace(
      device.state,
      dongle_connected=connected,
      headset_on=power,
      battery_status=None,
    )

    callback(SimpleNamespace(state=device.state))
    callback(SimpleNamespace(state=device.state))
    refresh()

    application.save_settings.assert_called_once_with(
      replace(
        original,
        battery_estimated_percent=66.5,
      )
    )

    device.state = replace(
      device.state,
      dongle_connected=True,
      headset_on="on",
      battery_estimated_percent=64.0,
    )

    stop = app.aboutToQuit.connect.call_args.args[0]
    stop()

    assert application.save_settings.call_count == 2

    application.save_settings.assert_called_with(
      replace(
        original,
        battery_estimated_percent=64.0,
      )
    )

    return 0

  app.exec.side_effect = simulate_events

  assert application.run_application(
    SimpleNamespace(debug=True, startup=False),
    [],
  ) == 0