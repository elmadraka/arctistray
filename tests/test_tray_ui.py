import pytest

from app_settings import AppSettings
from tray_ui import TrayPanel, TRANSLATIONS

import tray_ui

from types import SimpleNamespace
from unittest.mock import Mock
from tray_ui import TrayController
from device_indicator import get_device_indicator

class FakeCombo:
  def __init__(self):
    self.items = []
    self.current_index = -1

  def clear(self):
    self.items.clear()

  def addItem(self, label, value):
    self.items.append((label, value))

  def count(self):
    return len(self.items)

  def setCurrentIndex(self, index):
    self.current_index = index

class FakePanel:
  update_audio_devices = TrayPanel.update_audio_devices
  _populate_audio_combo = TrayPanel._populate_audio_combo

  def __init__(self):
    self.output_combo = FakeCombo()
    self.input_combo = FakeCombo()

  def _tr(self, key):
    return TRANSLATIONS["es"][key]


@pytest.mark.parametrize(
  ("selected_id", "expected_index", "expected_last"),
  [
    (None, 0, ("Altavoces", "speakers")),
    ("SPEAKERS", 1, ("Altavoces", "speakers")),
    ("old", 2, ("Auriculares (No disponible)", "old")),
    ("missing", 2, ("Salida configurada (No disponible)", "missing")),
  ],
)
def test_output_device_selection(
  selected_id,
  expected_index,
  expected_last,
):
  panel = FakePanel()

  catalog = {
    "outputs": [
      {
        "id": "speakers",
        "name": "Altavoces",
      },
    ],
    "devices": [
      {
        "id": "old",
        "flow": "output",
        "name": "Auriculares",
        "available": False,
      },
    ],
  }

  panel.update_audio_devices(
    catalog,
    AppSettings(restore_output=selected_id),
  )

  combo = panel.output_combo

  assert combo.items[0] == ("Automática (última salida)", None)
  assert combo.items[-1] == expected_last
  assert combo.current_index == expected_index


@pytest.mark.parametrize(
  ("enabled", "selected_id", "expected_index", "expected_last"),
  [
    (False, None, 0, ("Micrófono", "mic")),
    (True, None, 0, ("Micrófono", "mic")),
    (False, "MIC", 0, ("Micrófono", "mic")),
    (True, "MIC", 1, ("Micrófono", "mic")),
    (False, "old", 0, ("Micrófono", "mic")),
    (True, "old", 2, ("Micrófono USB (No disponible)", "old")),
    (True, "missing", 2, ("Entrada configurada (No disponible)", "missing")),
  ],
)
def test_input_device_selection(
  enabled,
  selected_id,
  expected_index,
  expected_last,
):
  panel = FakePanel()

  catalog = {
    "inputs": [
      {
        "id": "mic",
        "name": "Micrófono",
      },
    ],
    "devices": [
      {
        "id": "old",
        "flow": "input",
        "name": "Micrófono USB",
        "available": False,
      },
    ],
  }

  panel.update_audio_devices(
    catalog,
    AppSettings(
      auto_input=enabled,
      input_device=selected_id,
    ),
  )

  combo = panel.input_combo

  assert combo.items[0] == ("No", None)
  assert combo.items[-1] == expected_last
  assert combo.current_index == expected_index

@pytest.fixture
def tray_controller(monkeypatch):
  controller = TrayController.__new__(TrayController)

  controller.panel = Mock(language="es")
  controller.tray = Mock()
  controller._indicator = None
  controller._blink_on = True
  controller._blink_timer = Mock()
  controller._blink_timer.isActive.return_value = False

  draw = Mock()

  monkeypatch.setattr(
    tray_ui,
    "_create_device_icon",
    draw,
  )

  return controller, draw


def make_device_state(**kwargs):
  values = {
    "dongle_connected": True,
    "headset_on": "on",
    "battery_level": 3,
    "battery_status": "discharging",
    "mixdial_game": 50,
    "mixdial_chat": 50,
    "usb_connected": False,
  }

  values.update(kwargs)

  return SimpleNamespace(**values)


def test_tray_icon_not_redrawn_for_mixdial(tray_controller):
  controller, draw = tray_controller

  controller.update_device_state(
    "Arctis",
    make_device_state(),
  )

  controller.update_device_state(
    "Arctis",
    make_device_state(
      mixdial_game=70,
      mixdial_chat=30,
    ),
  )

  draw.assert_called_once()

  controller.panel.set_indicator_icon.assert_called_once_with(
    draw.return_value
  )

  controller.tray.setToolTip.assert_called_once_with(
    "ArctisTray · Batería: 75%"
  )

  controller._blink_timer.start.assert_not_called()


def test_critical_battery_blink(tray_controller):
  controller, draw = tray_controller

  controller.update_device_state(
    "Arctis",
    make_device_state(battery_level=0),
  )

  controller._blink_timer.start.assert_called_once_with(500)
  controller._blink_timer.isActive.return_value = True

  assert controller._blink_on is True

  controller._toggle_blink()

  assert controller._blink_on is False

  draw.assert_called_with(
    controller._indicator,
    blink_on=False,
  )

  controller.update_device_state(
    "Arctis",
    make_device_state(battery_level=2),
  )

  controller._blink_timer.stop.assert_called_once()

  assert controller._blink_on is True

  draw.assert_called_with(
    controller._indicator,
    blink_on=True,
  )

  draw_count = draw.call_count

  controller._toggle_blink()

  assert draw.call_count == draw_count


def test_charging_does_not_restart_blink(tray_controller):
  controller, draw = tray_controller

  controller.update_device_state(
    "Arctis",
    make_device_state(battery_level=0),
  )

  controller._blink_timer.isActive.return_value = True
  controller._toggle_blink()

  controller.update_device_state(
    "Arctis",
    make_device_state(
      battery_level=0,
      battery_status="charging",
    ),
  )

  controller._blink_timer.start.assert_called_once_with(500)

  assert controller._blink_on is False

  controller.tray.setToolTip.assert_called_with(
    "ArctisTray · Batería crítica · Cargando"
  )

@pytest.mark.parametrize(
  ("changes", "expected"),
  [
    ({}, 70),
    ({"headset_on": "off"}, None),
    ({"dongle_connected": False}, None),
    ({"usb_connected": True}, None),
    ({"mixdial_game": None}, None),
    ({"mixdial_chat": None}, None),
  ],
)
def test_panel_mixdial(changes, expected):
  panel = Mock()

  values = {
    "mixdial_game": 70,
    "mixdial_chat": 30,
  }

  values.update(changes)

  TrayPanel.update_device_state(
    panel,
    "Arctis",
    make_device_state(**values),
  )

  valid = expected is not None

  panel.mixdial_slider.setEnabled.assert_called_once_with(valid)
  panel.chat_icon.setEnabled.assert_called_once_with(valid)
  panel.game_icon.setEnabled.assert_called_once_with(valid)

  if valid:
    panel.mixdial_slider.setValue.assert_called_once_with(expected)
  else:
    panel.mixdial_slider.setValue.assert_not_called()


@pytest.mark.parametrize(
  ("changes", "status", "value", "visible"),
  [
    ({}, "Encendidos", "75 %", True),
    ({"battery_level": 0}, "Encendidos", "Crítica", True),
    ({"battery_level": 1}, "Encendidos", "—", True),
    ({"headset_on": "off"}, "Apagados", "", False),
    ({"dongle_connected": False}, "Sin conexión", "", False),
    ({"battery_estimated_percent": 68.4}, "Encendidos", "68 %", True),
  ],
)
def test_panel_device_indicator(changes, status, value, visible):
  panel = Mock(language="es")
  panel._tr.side_effect = lambda key: TRANSLATIONS["es"][key]

  indicator = get_device_indicator(
    make_device_state(**changes)
  )

  TrayPanel.update_indicator(panel, indicator)

  panel.connection_status.setText.assert_called_once_with(status)
  panel.battery_value.setText.assert_called_once_with(value)
  panel.battery_value.setVisible.assert_called_once_with(visible)


@pytest.mark.parametrize("expanded", [False, True])
def test_panel_settings_expansion(expanded):
  panel = Mock()
  panel._tr.side_effect = lambda key: TRANSLATIONS["es"][key]

  TrayPanel._set_settings_expanded(panel, expanded)

  panel.settings_container.setVisible.assert_called_once_with(
    expanded
  )

  panel.exit_button.setVisible.assert_called_once_with(
    expanded
  )

  panel.adjustSize.assert_called_once()

@pytest.fixture(scope="module")
def qt_app():
  from PySide6.QtWidgets import QApplication

  return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("debug", [False, True])
def test_panel_initialization(qt_app, debug):
  panel = TrayPanel(debug=debug)

  try:
    panel.update_audio_devices({}, AppSettings())

    assert panel.settings_container.isHidden()
    assert panel.exit_button.isHidden()
    assert panel.input_combo.currentData() is None

    panel.settings_button.setChecked(True)

    assert not panel.settings_container.isHidden()
    assert not panel.input_container.isHidden()
    assert not panel.exit_button.isHidden()

    panel.settings_button.setChecked(False)

    assert panel.settings_container.isHidden()
    assert panel.exit_button.isHidden()

  finally:
    panel.close()

@pytest.mark.parametrize(
  ("reason", "expanded"),
  [
    (tray_ui.QSystemTrayIcon.ActivationReason.Trigger, False),
    (tray_ui.QSystemTrayIcon.ActivationReason.Context, True),
  ],
)
@pytest.mark.parametrize(
  ("visible", "current_matches"),
  [
    (False, False),
    (False, True),
    (True, False),
    (True, True),
  ],
)
def test_tray_click_opens_requested_panel(
  tray_controller,
  reason,
  expanded,
  visible,
  current_matches,
):
  controller, _ = tray_controller

  controller.panel.isVisible.return_value = visible

  controller.panel.settings_button.isChecked.return_value = (
    expanded if current_matches else not expanded
  )

  controller._position_panel = Mock()

  controller._on_tray_activated(reason)

  if visible and current_matches:
    controller.panel.hide.assert_called_once()
    controller.panel.show.assert_not_called()

  else:
    controller.panel.hide.assert_not_called()

    controller.panel.settings_button.setChecked.assert_called_once_with(
      expanded
    )

    controller.panel.show.assert_called_once()
    controller.panel.activateWindow.assert_called_once()

@pytest.mark.parametrize("opens_panel", [False, True])
def test_notification_click(qt_app, opens_panel):
  from PySide6.QtTest import QTest

  callback = Mock() if opens_panel else None

  notification = tray_ui.show_notification(
    "started" if opens_panel else "already_running",
    on_click=callback,
  )

  notification.setAttribute(
    tray_ui.Qt.WidgetAttribute.WA_DeleteOnClose,
    False,
  )

  try:
    QTest.mouseClick(
      notification,
      tray_ui.Qt.MouseButton.RightButton,
    )

    assert notification.isVisible()

    if opens_panel:
      callback.assert_not_called()

    QTest.mouseClick(
      notification,
      tray_ui.Qt.MouseButton.LeftButton,
    )

    assert not notification.isVisible()

    if opens_panel:
      callback.assert_called_once_with()

  finally:
    notification.close()
    notification.deleteLater()

def test_notification_settings(qt_app):
  panel = TrayPanel()

  try:
    panel.update_notification_settings(AppSettings())

    assert not panel.notify_windows_startup.isChecked()
    assert panel.notify_audio_change.isChecked()
    assert panel.notify_low_battery.isChecked()

    assert panel.notifications_container.isHidden()

    panel.settings_button.setChecked(True)

    assert panel.notifications_container.isHidden()

    panel.notifications_button.setChecked(True)

    assert not panel.notifications_container.isHidden()

    panel.update_notification_settings(
      AppSettings(
        notify_windows_startup=True,
        notify_audio_change=False,
        notify_low_battery=False,
      )
    )

    assert panel.notify_windows_startup.isChecked()
    assert not panel.notify_audio_change.isChecked()
    assert not panel.notify_low_battery.isChecked()

    panel.settings_button.setChecked(False)

    assert panel.notifications_container.isHidden()
    assert not panel.notifications_button.isChecked()

  finally:
    panel.close()

def test_audio_notifications_share_dimensions(qt_app):
  sizes = []

  for message_key, input_changed in (
    ("powered_on", True),
    ("powered_on", False),
    ("powered_off", False),
    ("powered_off", True),
  ):
    notification = tray_ui.show_notification(
      message_key,
      input_changed=input_changed,
    )

    try:
      microphone = notification.findChild(
        tray_ui.QLabel,
        "notificationMicrophone",
      )

      assert (microphone is not None) == input_changed

      sizes.append((
        notification.width(),
        notification.height(),
      ))

    finally:
      notification.close()

  assert len(set(sizes)) == 1