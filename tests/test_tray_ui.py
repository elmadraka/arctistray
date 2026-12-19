import pytest

from types import SimpleNamespace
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
  combo = FakeCombo()

  panel = SimpleNamespace(
    output_combo=combo,
    _tr=TRANSLATIONS["es"].__getitem__,
  )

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

  TrayPanel.update_output_devices(
    panel,
    catalog,
    selected_id,
  )

  assert combo.items[0] == ("Automática (última salida)", None)
  assert combo.items[-1] == expected_last
  assert combo.current_index == expected_index