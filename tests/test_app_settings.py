import json
import pytest
import app_settings

from app_settings import AppSettings, load_settings, save_settings


def test_missing_settings_uses_defaults(tmp_path):
  path = tmp_path / "settings.json"

  assert load_settings(path) == AppSettings()
  assert not path.exists()


def test_save_and_load_settings(tmp_path):
  path = tmp_path / "settings.json"

  settings = AppSettings(
    restore_output="speakers",
    auto_input=True,
    input_device="microphone",
    notify_windows_startup=True,
    notify_audio_change=False,
    notify_low_battery=False,
  )

  save_settings(settings, path)

  assert load_settings(path) == settings
  assert json.loads(path.read_text(encoding="utf-8")) == {
    "restore_output": "speakers",
    "auto_input": True,
    "input_device": "microphone",
    "notify_windows_startup": True,
    "notify_audio_change": False,
    "notify_low_battery": False,
  }

  assert not path.with_suffix(".json.tmp").exists()

  save_settings(AppSettings(), path)

  assert load_settings(path) == AppSettings()


def test_partial_settings_preserve_valid_values(tmp_path):
  path = tmp_path / "settings.json"

  path.write_text(
    json.dumps({
      "restore_output": "speakers",
      "unknown": "ignored",
    }),
    encoding="utf-8",
  )

  assert load_settings(path) == AppSettings(
    restore_output="speakers",
  )


def test_invalid_values_use_defaults(tmp_path):
  path = tmp_path / "settings.json"

  path.write_text(
    json.dumps({
      "restore_output": 123,
      "auto_input": "true",
      "input_device": [],
      "notify_windows_startup": "true",
      "notify_audio_change": "false",
      "notify_low_battery": 0,
    }),
  )

  assert load_settings(path) == AppSettings()


@pytest.mark.parametrize("content", ["{invalid", "[]"])
def test_invalid_settings_file_uses_defaults(tmp_path, content):
  path = tmp_path / "settings.json"
  path.write_text(content, encoding="utf-8")

  assert load_settings(path) == AppSettings()
  assert path.read_text(encoding="utf-8") == content


@pytest.mark.parametrize("frozen", [False, True])
def test_portable_settings_path(monkeypatch, tmp_path, frozen):
  monkeypatch.setattr(app_settings.sys, "frozen", frozen, raising=False)

  if frozen:
    monkeypatch.setattr(
      app_settings.sys,
      "executable",
      str(tmp_path / "ArctisTray-beta.exe"),
    )
    expected_path = tmp_path / "ArctisTray-beta_settings.json"
  else:
    monkeypatch.setattr(
      app_settings,
      "__file__",
      str(tmp_path / "app_settings.py"),
    )
    expected_path = tmp_path / "ArctisTray_settings.json"

  settings = AppSettings(
    restore_output="speakers",
  )

  save_settings(settings)

  assert expected_path.is_file()
  assert load_settings() == settings