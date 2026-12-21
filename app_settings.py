import json
import logging
import sys

from dataclasses import asdict, dataclass
from pathlib import Path


logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class AppSettings:
  restore_output: str | None = None
  auto_input: bool = False
  input_device: str | None = None
  notify_windows_startup: bool = False
  notify_audio_change: bool = True
  notify_low_battery: bool = True

def portable_path(suffix):
  if getattr(sys, "frozen", False):
    executable = Path(sys.executable)
    return executable.with_name(f"{executable.stem}{suffix}")

  return Path(__file__).resolve().with_name(f"ArctisTray{suffix}")


def _endpoint_id(value):
  if isinstance(value, str) and value.strip():
    return value

  return None


def load_settings(path=None):
  path = Path(path) if path is not None else portable_path("_settings.json")

  try:
    data = json.loads(path.read_text(encoding="utf-8"))
  except FileNotFoundError:
    return AppSettings()
  except (OSError, ValueError):
    logger.warning("Cannot read settings: %s", path, exc_info=True)
    return AppSettings()

  if not isinstance(data, dict):
    logger.warning("Invalid settings format: %s", path)
    return AppSettings()

  return AppSettings(
    restore_output=_endpoint_id(data.get("restore_output")),
    auto_input=data.get("auto_input") is True,
    input_device=_endpoint_id(data.get("input_device")),
    notify_windows_startup=(
      data.get("notify_windows_startup") is True
    ),
    notify_audio_change=(
      data.get("notify_audio_change") is not False
    ),
    notify_low_battery=(
      data.get("notify_low_battery") is not False
    ),
  )


def save_settings(settings, path=None):
  path = Path(path) if path is not None else portable_path("_settings.json")
  temporary = path.with_suffix(path.suffix + ".tmp")

  try:
    temporary.write_text(
      json.dumps(asdict(settings), indent=2, ensure_ascii=False) + "\n",
      encoding="utf-8",
    )
    temporary.replace(path)
  finally:
    temporary.unlink(missing_ok=True)