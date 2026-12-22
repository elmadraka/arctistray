"""Coordinate Arctis audio endpoints and Windows audio devices."""

import queue
import threading
import time
import logging

from dataclasses import dataclass, replace

from audio_discovery import AudioDiscovery
from app_settings import AppSettings

logger = logging.getLogger(__name__)

_STOP_SENTINEL = object()


@dataclass(frozen=True, slots=True)
class ArctisAudioEndpoints:
  output_id: str | None = None
  input_id: str | None = None


@dataclass(frozen=True, slots=True)
class DefaultAudioDevices:
  console: str | None = None
  multimedia: str | None = None
  communications: str | None = None


@dataclass(frozen=True, slots=True)
class AudioControllerState:
  status: str = "initializing"
  error: str | None = None
  arctis_endpoints: ArctisAudioEndpoints = ArctisAudioEndpoints()
  default_output: DefaultAudioDevices = DefaultAudioDevices()
  default_input: DefaultAudioDevices = DefaultAudioDevices()
  manual_output_override: bool = False
  manual_input_override: bool = False


class AudioController:
  """Coordinate ArctisDevice and Windows audio discovery."""

  DISCOVERY_EVENTS = (
    "refresh_finished",
    "default_device_changed",
    "discovery_error",
  )

  PENDING_DEFAULT_DEVICE_CHANGE_TIMEOUT = 5.0

  def __init__(self, arctis_device, discovery=None, *, settings=None):
    self._arctis_device = arctis_device
    self._discovery = (
      discovery if discovery is not None else AudioDiscovery()
    )

    self._settings = settings if settings is not None else AppSettings()
    self._state = AudioControllerState()
    self._arctis_pnp_ids = {
      "output": None,
      "input": None,
    }
    self._catalog = None
    self._default_devices_loaded = set()
    self._original_devices = {
      "output": None,
      "input": None,
    }
    self._pending_default_device_changes = {}
    self._external_default_changes = {
      "output": {},
      "input": {},
    }
    self._state_lock = threading.RLock()

    self._listeners = []
    self._listener_lock = threading.RLock()

    self._event_queue = queue.Queue()
    self._worker = None
    self._started = False
    self._stopped = False

    self._lifecycle_lock = threading.RLock()

    self._discovery_callbacks = {
      "refresh_finished": self._on_refresh_finished,
      "default_device_changed": self._on_default_device_changed,
      "discovery_error": self._on_discovery_error,
    }

    self._arctis_device.add_listener(self.on_device_event)

  @property
  def state(self):
    with self._state_lock:
      return self._state

  def _get_available_endpoint(self, flow, endpoint_id):
    if endpoint_id is None:
      return None

    for device in (self._catalog or {}).get(f"{flow}s", []):
      candidate = device.get("id")

      if not candidate or candidate.casefold() != endpoint_id.casefold():
        continue

      try:
        if self._discovery.is_endpoint_available(candidate):
          return candidate
      except Exception:
        logger.exception("Failed to check configured %s endpoint.", flow)

      break

    logger.debug("Configured %s endpoint is unavailable: %s", flow, endpoint_id)
    return None

  def update_settings(self, settings):
    self._enqueue_event("settings_changed", {"settings": settings})

  def add_listener(self, callback):
    if not callable(callback):
      raise TypeError("callback must be callable")

    with self._listener_lock:
      if callback not in self._listeners:
        self._listeners.append(callback)

  def remove_listener(self, callback):
    with self._listener_lock:
      if callback in self._listeners:
        self._listeners.remove(callback)

  def _emit(self, event, **payload):
    if event == "error":
      logger.error("%s", payload.get("error", "Unknown audio controller error."))

    with self._listener_lock:
      callbacks = tuple(self._listeners)

    for callback in callbacks:
      try:
        callback(self, event, **payload)
      except Exception:
        logger.exception("Listener failed for %s", event)

  def _set_state(self, **changes):
    with self._state_lock:
      new_state = replace(self._state, **changes)

      if new_state == self._state:
        return False

      self._state = new_state
      return True

  def _enqueue_event(self, event, payload):
    with self._lifecycle_lock:
      if not self._started or self._stopped:
        return

      self._event_queue.put((event, payload))

  def on_device_event(self, event):
    """Receive an ArctisDevice event without blocking its consumer."""
    self._enqueue_event("device_event", {"event": event})

  def _on_refresh_finished(self, discovery, **payload):
    self._enqueue_event("refresh_finished", payload)

  def _on_default_device_changed(self, discovery, **payload):
    self._enqueue_event("default_device_changed", payload)

  def _on_discovery_error(self, discovery, **payload):
    self._enqueue_event("discovery_error", payload)

  def _register_discovery_listeners(self):
    for event, callback in self._discovery_callbacks.items():
      self._discovery.add_listener(event, callback)

  def _unregister_discovery_listeners(self):
    for event, callback in self._discovery_callbacks.items():
      self._discovery.remove_listener(event, callback)

  def _save_original_devices(self, flow):
    if flow not in self._default_devices_loaded:
      return

    if self._original_devices[flow] is not None:
      return

    self._original_devices[flow] = getattr(
      self.state,
      f"default_{flow}",
    )

  def _restore_devices(self, flow):
    original_devices = self._original_devices[flow]

    if original_devices is None:
      return

    try:
      if getattr(self.state, f"manual_{flow}_override"):
        return

      devices = {
        "console": original_devices.console,
        "multimedia": original_devices.multimedia,
        "communications": original_devices.communications,
      }

      if flow == "output":
        configured_output = self._get_available_endpoint(
          "output",
          self._settings.restore_output,
        )

        if configured_output is not None:
          devices = dict.fromkeys(devices, configured_output)

      return self._switch_devices(flow, devices)
    finally:
      self._original_devices[flow] = None

  def _restore_audio_devices(self):
    output_roles = self._restore_devices("output")
    input_roles = self._restore_devices("input")

    output_changed = bool(output_roles)
    input_changed = bool(input_roles)

    logger.debug(
      "Audio restoration result: output=%s, input=%s",
      output_roles,
      input_roles,
    )

    if not self._stopped and (output_changed or input_changed):
      self._emit(
        "automatic_audio_changed",
        activated=False,
        output_changed=output_changed,
        input_changed=input_changed,
      )

  def start(self):
    """Start the controller worker and audio discovery."""
    with self._lifecycle_lock:
      if self._started:
        return

      if self._stopped:
        raise RuntimeError("AudioController cannot be restarted.")

      self._set_state(
        status="starting",
        error=None,
      )

      self._register_discovery_listeners()

      self._worker = threading.Thread(
        target=self._consume_events,
        name="ArctisTrayAudioController",
        daemon=True,
      )

      try:
        self._worker.start()
        self._started = True
        self._discovery.start()

      except Exception as exc:
        self._stopped = True
        self._arctis_device.remove_listener(self.on_device_event)
        self._unregister_discovery_listeners()

        if self._worker.is_alive():
          self._event_queue.put(_STOP_SENTINEL)
          self._worker.join(5)

        self._set_state(
          status="error",
          error=str(exc),
        )
        raise

  def stop(self, timeout=5):
    """Stop audio discovery and the controller worker."""
    with self._lifecycle_lock:
      if self._stopped:
        return True

      self._stopped = True
      self._arctis_device.remove_listener(self.on_device_event)

      if not self._started:
        self._set_state(status="stopped")
        return True

      self._unregister_discovery_listeners()

    discovery_stopped = self._discovery.stop(timeout)

    self._event_queue.put(_STOP_SENTINEL)

    worker = self._worker

    if worker is not threading.current_thread():
      worker.join(max(0, timeout))

    worker_stopped = not worker.is_alive()

    if worker_stopped:
      self._restore_audio_devices()

    if discovery_stopped and worker_stopped:
      self._set_state(status="stopped")
      return True

    self._set_state(
      status="error",
      error="AudioController failed to stop cleanly.",
    )

    logger.error("AudioController failed to stop cleanly.")

    return False

  def _has_conflicting_override(self, flow, endpoint_id):
    if not getattr(self.state, f"manual_{flow}_override"):
      return False

    if self._original_devices[flow] is not None:
      return True

    changes = self._external_default_changes[flow]

    if changes and all(
      value == endpoint_id
      for value in changes.values()
    ):
      self._set_state(**{
        f"manual_{flow}_override": False,
      })

      changes.clear()

      logger.debug(
        "External default changes match automatic %s target: %s",
        flow,
        endpoint_id,
      )

      return False

    return True

  def _activate_audio_devices(self, headset_on):
    output_id = self.state.arctis_endpoints.output_id

    if headset_on == "on":
      logger.debug(
        "Audio activation check: output=%r manual_override=%s defaults_loaded=%s",
        output_id,
        self.state.manual_output_override,
        "output" in self._default_devices_loaded,
      )

    if (
      headset_on != "on"
      or "output" not in self._default_devices_loaded
      or not output_id
    ):
      return

    if self._has_conflicting_override("output", output_id):
      return

    self._save_original_devices("output")

    changed_roles = self._switch_devices("output", {
      "console": output_id,
      "multimedia": output_id,
      "communications": output_id,
    })

    if changed_roles is None:
      return

    input_changed = bool(self._activate_configured_input())
    
    if not self._stopped and (changed_roles or input_changed):
      self._emit(
        "automatic_audio_changed",
        activated=True,
        output_changed=bool(changed_roles),
        input_changed=input_changed,
      )

  def _activate_configured_input(self):
    if (
      not self._settings.auto_input
      or "input" not in self._default_devices_loaded
    ):
      return

    input_id = self._get_available_endpoint(
      "input",
      self._settings.input_device,
    )

    if input_id is None:
      return

    if self._has_conflicting_override("input", input_id):
      return

    self._save_original_devices("input")

    return self._switch_devices("input", {
      "console": input_id,
      "multimedia": input_id,
      "communications": input_id,
    })

  def _consume_events(self):
    while True:
      item = self._event_queue.get()

      if item is _STOP_SENTINEL:
        break

      event, payload = item
      self._process_event(event, payload)

  def _process_event(self, event, payload):
    if event == "refresh_finished":
      self._process_refresh_finished(payload)
    elif event == "default_device_changed":
      self._process_default_device_changed(payload)
    elif event == "discovery_error":
      self._process_discovery_error(payload)
    elif event == "device_event":
      self._process_device_event(payload["event"])
    elif event == "settings_changed":
      self._settings = payload["settings"]

  def _process_refresh_finished(self, payload):
    status = payload.get("status")
    error = payload.get("error")

    if status == "ready":
      changed = self._set_state(
        status="ready",
        error=None,
      )

      catalog = payload.get("catalog")

      if catalog is not None:
        self._catalog = catalog

        device_state = self._arctis_device.state
        self._update_arctis_pnp_ids(device_state)
        self._load_default_devices()
        self._activate_audio_devices(device_state.headset_on)

        self._emit(
          "audio_devices_changed",
          catalog=catalog,
        )

      if changed:
        self._emit(
          "status_changed",
          status="ready",
          error=None,
        )

    elif status == "error":
      self._process_discovery_error({"error": error})

  def _load_default_devices(self):
    """Load the current Windows default audio devices."""
    defaults = {}

    for flow in ("output", "input"):
      if flow in self._default_devices_loaded:
        continue

      try:
        devices = self._discovery.get_default_devices(flow)
      except Exception as exc:
        self._emit(
          "error",
          error=f"Failed to load default {flow} devices: {exc}",
        )
        continue

      defaults[flow] = DefaultAudioDevices(
        console=devices.get("console"),
        multimedia=devices.get("multimedia"),
        communications=devices.get("communications"),
      )

      self._default_devices_loaded.add(flow)

    changes = {}

    if "output" in defaults:
      changes["default_output"] = defaults["output"]

    if "input" in defaults:
      changes["default_input"] = defaults["input"]

    if changes:
      self._set_state(**changes)

      self._emit(
        "default_devices_initialized",
        output=self.state.default_output,
        input=self.state.default_input,
      )

  def _remove_expired_pending_default_device_changes(self, now=None):
    """Remove pending changes whose notification timeout has expired."""
    if now is None:
      now = time.monotonic()

    expired = [
      change
      for change, deadline in self._pending_default_device_changes.items()
      if deadline <= now
    ]

    for change in expired:
      self._pending_default_device_changes.pop(change, None)

  def _process_default_device_changed(self, payload):
    flow = payload.get("flow")
    role = payload.get("role")
    endpoint_id = payload.get("endpoint_id")

    if flow not in ("output", "input"):
      return

    if role not in (
      "console",
      "multimedia",
      "communications",
    ):
      return

    self._remove_expired_pending_default_device_changes()

    change = (flow, role, endpoint_id)
    deadline = self._pending_default_device_changes.get(change)

    field = "default_output" if flow == "output" else "default_input"

    with self._state_lock:
      defaults = getattr(self._state, field)
      updated_defaults = replace(
        defaults,
        **{role: endpoint_id},
      )

      if updated_defaults == defaults:
        logger.debug(
          "Ignoring unchanged default device: flow=%s role=%s endpoint=%r",
          flow,
          role,
          endpoint_id,
        )
        return

      changes = {field: updated_defaults}

      if deadline is None:
        changes[f"manual_{flow}_override"] = True
        self._external_default_changes[flow][role] = endpoint_id

      self._state = replace(self._state, **changes)

    logger.debug(
      "Default device changed: flow=%s role=%s previous=%r current=%r external=%s",
      flow,
      role,
      getattr(defaults, role),
      endpoint_id,
      deadline is None,
    )

    self._emit(
      "default_device_changed",
      flow=flow,
      role=role,
      endpoint_id=endpoint_id,
    )

  def _process_discovery_error(self, payload):
    error = payload.get("error", "Unknown audio discovery error.")

    changed = self._set_state(
      status="error",
      error=str(error),
    )

    if changed:
      self._emit(
        "status_changed",
        status="error",
        error=str(error),
      )

    self._emit("error", error=str(error))

  def _update_arctis_pnp_ids(self, device_state):
    """Update cached Arctis PnP instance IDs from a device snapshot."""
    pnp_device = device_state.pnp_device

    if pnp_device is None:
      self._arctis_pnp_ids = {
        "output": None,
        "input": None,
      }
    else:
      self._arctis_pnp_ids = {
        "output": pnp_device.audio_render_instance_id,
        "input": pnp_device.audio_capture_instance_id,
      }

    self._resolve_arctis_endpoints()

  def _resolve_arctis_endpoints(self):
    """Resolve Arctis PnP IDs to available Windows audio endpoints."""
    resolved = {
      "output": None,
      "input": None,
    }

    if self._catalog is not None:
      endpoint_lists = {
        "output": self._catalog.get("outputs", []),
        "input": self._catalog.get("inputs", []),
      }

      for flow, devices in endpoint_lists.items():
        expected_id = self._arctis_pnp_ids[flow]

        if not expected_id:
          continue

        for device in devices:
          pnp_instance_id = device.get("pnp_instance_id")

          if not device.get("available"):
            continue

          if not pnp_instance_id:
            continue

          if pnp_instance_id.casefold() != expected_id.casefold():
            continue

          resolved[flow] = device.get("id")
          break

    endpoints = ArctisAudioEndpoints(
      output_id=resolved["output"],
      input_id=resolved["input"],
    )

    changed = self._set_state(arctis_endpoints=endpoints)

    if changed:
      self._emit(
        "arctis_endpoints_changed",
        endpoints=endpoints,
      )

  def _switch_devices(self, flow, devices):
    if not devices or getattr(self.state, f"manual_{flow}_override"):
      return None

    pending = {
      (flow, role, endpoint_id)
      for role, endpoint_id in devices.items()
    }

    now = time.monotonic()
    deadline = now + self.PENDING_DEFAULT_DEVICE_CHANGE_TIMEOUT

    self._remove_expired_pending_default_device_changes(now)

    for change in pending:
      self._pending_default_device_changes[change] = deadline

    try:
      changed_roles = self._discovery.set_default_devices(flow, devices)
    except Exception as exc:
      for change in pending:
        self._pending_default_device_changes.pop(change, None)
      self._emit("error", error=f"Failed to switch {flow} devices: {exc}")
      return None

    for role, endpoint_id in devices.items():
      if role not in changed_roles:
        self._pending_default_device_changes.pop(
          (flow, role, endpoint_id),
          None,
        )

    return changed_roles

  def _process_device_event(self, event):
    """Process an ArctisDevice event."""
    if event.event_type == "headset_power_changed":
      if event.state.headset_on == "on":
        for changes in self._external_default_changes.values():
          changes.clear()

        self._set_state(
          manual_output_override=False,
          manual_input_override=False,
        )

        self._activate_audio_devices(event.state.headset_on)

      elif event.state.headset_on == "off":
        self._restore_audio_devices()

      return

    if event.event_type not in (
      "dongle_connection_changed",
      "pnp_device_connected",
      "pnp_device_disconnected",
      "pnp_device_changed",
    ):
      return

    if (
      event.event_type == "dongle_connection_changed"
      and not event.state.dongle_connected
    ):
      self._restore_audio_devices()

    previous_output_id = self.state.arctis_endpoints.output_id
    self._update_arctis_pnp_ids(event.state)

    if self.state.arctis_endpoints.output_id != previous_output_id:
      self._activate_audio_devices(
        getattr(event.state, "headset_on", None)
      )