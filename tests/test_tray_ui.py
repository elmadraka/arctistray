import pytest

from app_settings import AppSettings
from tray_ui import TrayPanel, TRANSLATIONS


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