import pytest

from app_settings import AppSettings
from tray_ui import TrayPanel, TRANSLATIONS

import tray_ui

from types import SimpleNamespace
from unittest.mock import Mock
from tray_ui import TrayController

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


class FakeCheckBox:
  def __init__(self):
    self.checked = False

  def setChecked(self, checked):
    self.checked = checked


class FakePanel:
  update_audio_devices = TrayPanel.update_audio_devices
  _populate_audio_combo = TrayPanel._populate_audio_combo

  def __init__(self):
    self.output_combo = FakeCombo()
    self.input_combo = FakeCombo()
    self.auto_input = FakeCheckBox()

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
    (True, "MIC", 1, ("Micrófono", "mic")),
    (False, "old", 2, ("Micrófono USB (No disponible)", "old")),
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

  assert combo.items[0] == ("Seleccionar micrófono", None)
  assert combo.items[-1] == expected_last
  assert combo.current_index == expected_index
  assert panel.auto_input.checked is enabled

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