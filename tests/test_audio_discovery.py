import importlib.util
import sys
import threading
import time
import types
import unittest
from enum import IntEnum
from unittest.mock import Mock, patch
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
  sys.path.insert(0, str(PROJECT_ROOT))

MODULE_PATH = PROJECT_ROOT / "audio_discovery.py"

# Provide import-time stand-ins for Windows-only dependencies.
comtypes = types.ModuleType("comtypes")
comtypes.CoInitialize = Mock()
comtypes.CoUninitialize = Mock()
comtypes.COMError = type("COMError", (Exception,), {})

pycaw = types.ModuleType("pycaw")
callbacks = types.ModuleType("pycaw.callbacks")
constants = types.ModuleType("pycaw.constants")
pycaw_core = types.ModuleType("pycaw.pycaw")

class EDataFlow(IntEnum):
  eRender = 0
  eCapture = 1

class ERole(IntEnum):
  eConsole = 0
  eMultimedia = 1
  eCommunications = 2

class MMNotificationClient:
  pass

class AudioUtilities:
  enumerator = None
  devices = []
  set_default_calls = []

  @classmethod
  def GetDeviceEnumerator(cls):
    return cls.enumerator

  @classmethod
  def GetAllDevices(cls):
    return cls.devices

  @classmethod
  def SetDefaultDevice(cls, endpoint_id, roles=None):
    cls.set_default_calls.append((endpoint_id, roles))

callbacks.MMNotificationClient = MMNotificationClient
constants.EDataFlow = EDataFlow
constants.ERole = ERole
pycaw_core.AudioUtilities = AudioUtilities
spec = importlib.util.spec_from_file_location(
  "_audio_discovery_test",
  MODULE_PATH,
)

if spec is None or spec.loader is None:
  raise ImportError(f"Cannot load AudioDiscovery from {MODULE_PATH}")

audio_discovery = importlib.util.module_from_spec(spec)

with patch.dict(sys.modules, {
  "comtypes": comtypes,
  "pycaw": pycaw,
  "pycaw.callbacks": callbacks,
  "pycaw.constants": constants,
  "pycaw.pycaw": pycaw_core,
  spec.name: audio_discovery,
}):
  spec.loader.exec_module(audio_discovery)

AudioDiscovery = audio_discovery.AudioDiscovery

class FakeEndpoint:
  def __init__(self, endpoint_id):
    self.endpoint_id = endpoint_id

  def GetId(self):
    return self.endpoint_id

class FakeEnumerator:
  def __init__(self):
    self.defaults = {
      (EDataFlow.eRender.value, ERole.eConsole.value): "out-console",
      (EDataFlow.eRender.value, ERole.eMultimedia.value): "out-media",
      (EDataFlow.eRender.value, ERole.eCommunications.value): "out-comms",
      (EDataFlow.eCapture.value, ERole.eConsole.value): "in-console",
      (EDataFlow.eCapture.value, ERole.eMultimedia.value): "in-media",
      (EDataFlow.eCapture.value, ERole.eCommunications.value): "in-comms",
    }
    self.registered = []
    self.unregistered = []

  def GetDefaultAudioEndpoint(self, flow, role):
    endpoint_id = self.defaults.get((flow, role))
    if endpoint_id is None:
      raise RuntimeError("No endpoint for role")
    return FakeEndpoint(endpoint_id)

  def RegisterEndpointNotificationCallback(self, observer):
    self.registered.append(observer)

  def UnregisterEndpointNotificationCallback(self, observer):
    self.unregistered.append(observer)

class FakeCoreDevice:
  def __init__(self, endpoint_id, state=1, friendly_name=None):
    self.id = endpoint_id
    self.FriendlyName = friendly_name or endpoint_id
    self._dev = Mock()
    self._dev.GetState.return_value = state

class AudioDiscoveryTests(unittest.TestCase):
  def setUp(self):
    AudioUtilities.enumerator = FakeEnumerator()
    AudioUtilities.devices = []
    AudioUtilities.set_default_calls = []
    comtypes.CoInitialize.reset_mock()
    comtypes.CoUninitialize.reset_mock()

    self.discovery = AudioDiscovery()

  def tearDown(self):
    self.discovery.stop(timeout=1)

  def test_identifier_helpers(self):
    self.assertEqual(audio_discovery.normalize(" {ABC-DEF} "), "abc-def")
    self.assertEqual(
      audio_discovery.get_endpoint_guid("{0.0.0.00000000}.{ABC-DEF}"),
      "abc-def",
    )
    self.assertIsNone(audio_discovery.get_endpoint_guid("not-an-endpoint"))

  def test_catalog_separates_all_devices_from_available_devices(self):
    self.discovery.discover = Mock(
      return_value=[
        {
          "id": "o1",
          "name": "Physical Output",
          "flow": "output",
          "kind": "physical",
          "available": True,
        },
        {
          "id": "i1",
          "name": "Physical Input",
          "flow": "input",
          "kind": "physical",
          "available": True,
        },
        {
          "id": "v1",
          "name": "SteelSeries Sonar - Gaming",
          "flow": "output",
          "kind": "virtual",
          "available": True,
        },
        {
          "id": "o2",
          "name": "Disabled Output",
          "flow": "output",
          "kind": "physical",
          "available": False,
        },
      ]
    )

    catalog = self.discovery.get_catalog()

    self.assertEqual(
      set(catalog),
      {"devices", "outputs", "inputs"},
    )
    self.assertEqual(
      [item["id"] for item in catalog["devices"]],
      ["o1", "i1", "v1", "o2"],
    )
    self.assertEqual(
      [item["id"] for item in catalog["outputs"]],
      ["o1"],
    )
    self.assertEqual(
      [item["id"] for item in catalog["inputs"]],
      ["i1"],
    )
    
  def test_catalog_returns_copies(self):
    self.discovery.discover = Mock(
      return_value=[{"id": "o1", "name": "Headset", "flow": "output", "kind": "physical", "available": True}]
    )
    catalog = self.discovery.get_catalog()
    catalog["devices"][0]["name"] = "mutated"
    self.assertEqual(self.discovery.get_catalog()["devices"][0]["name"], "Headset")

  def test_get_pnp_data_parses_endpoint_records(self):
    stdout = "\n".join([
      "ENDPOINT|Arctis Output|SWD\\MMDEVAPI\\{0.0.0.00000000}.{ABC-DEF}|OK",
      "ENDPOINT|Microphone|SWD\\MMDEVAPI\\{0.0.1.00000000}.{DEF-ABC}|Disabled",
    ])

    result = types.SimpleNamespace(
      returncode=0,
      stdout=stdout,
      stderr="",
    )

    with unittest.mock.patch.object(
      audio_discovery.subprocess,
      "run",
      return_value=result,
    ):
      endpoints = self.discovery.get_pnp_data()

    self.assertEqual(len(endpoints), 2)
    self.assertEqual(endpoints[0]["name"], "Arctis Output")
    self.assertEqual(
      endpoints[0]["instance_id"],
      "SWD\\MMDEVAPI\\{0.0.0.00000000}.{ABC-DEF}",
    )
    self.assertEqual(endpoints[0]["status"], "OK")
    self.assertEqual(endpoints[1]["status"], "Disabled")

  def test_get_pnp_data_raises_on_powershell_failure(self):
    result = types.SimpleNamespace(returncode=1, stdout="", stderr="PowerShell failed")
    with unittest.mock.patch.object(audio_discovery.subprocess, "run", return_value=result):
      with self.assertRaisesRegex(RuntimeError, "PowerShell failed"):
        self.discovery.get_pnp_data()

  def test_discover_keeps_all_endpoints_and_classifies_virtual_devices(self):
    endpoint_output = "{0.0.0.00000000}.{ABC-DEF}"
    endpoint_input = "{0.0.1.00000000}.{DEF-ABC}"
    endpoint_virtual = "{0.0.0.00000000}.{123-456}"

    self.discovery.get_pnp_data = Mock(
      return_value=[
        {
          "name": "Arctis Output",
          "instance_id": f"SWD\\MMDEVAPI\\{endpoint_output}",
          "status": "OK",
        },
        {
          "name": "Microphone",
          "instance_id": f"SWD\\MMDEVAPI\\{endpoint_input}",
          "status": "OK",
        },
        {
          "name": "SteelSeries Sonar - Gaming",
          "instance_id": f"SWD\\MMDEVAPI\\{endpoint_virtual}",
          "status": "OK",
        },
      ]
    )

    AudioUtilities.devices = [
      FakeCoreDevice(endpoint_output, 1, "Arctis 7+ Game"),
      FakeCoreDevice(endpoint_input, 1, "Arctis 7+ Microphone"),
      FakeCoreDevice(endpoint_virtual, 1, "SteelSeries Sonar - Gaming"),
      FakeCoreDevice(
        "{0.0.0.00000000}.{789-012}",
        2,
        "Inactive Output",
      ),
    ]

    devices = self.discovery.discover()

    self.assertEqual(len(devices), 4)

    output = next(
      item for item in devices if item["id"] == endpoint_output
    )
    virtual = next(
      item for item in devices if item["id"] == endpoint_virtual
    )
    inactive = next(
      item for item in devices if item["name"] == "Inactive Output"
    )

    self.assertEqual(output["kind"], "physical")
    self.assertEqual(output["flow"], "output")
    self.assertEqual(
      output["pnp_instance_id"],
      f"SWD\\MMDEVAPI\\{endpoint_output}",
    )
    self.assertTrue(output["available"])

    self.assertEqual(virtual["kind"], "virtual")
    self.assertTrue(virtual["available"])

    self.assertEqual(inactive["kind"], "physical")
    self.assertFalse(inactive["available"])
  def test_endpoint_event_refreshes_catalog(self):
    self.discovery.discover = Mock(return_value=[
      {"id": "o1", "name": "Headset", "flow": "output", "kind": "physical", "available": True}
    ])
    callback = Mock()
    self.discovery.add_listener("endpoint_added", callback)
    self.discovery._process_native_event("endpoint_added", {"endpoint_id": "o1"})
    callback.assert_called_once_with(self.discovery, endpoint_id="o1")
    self.discovery.discover.assert_called_once()
    self.assertEqual(self.discovery.get_catalog()["devices"][0]["id"], "o1")

  def test_listener_registration_deduplicates_and_removes(self):
    callback = Mock()
    self.discovery.add_listener("sample", callback)
    self.discovery.add_listener("sample", callback)
    self.discovery._emit("sample", {"value": 5})
    callback.assert_called_once_with(self.discovery, value=5)
    self.discovery.remove_listener("sample", callback)
    self.discovery._emit("sample", {"value": 6})
    callback.assert_called_once()

  def test_listener_errors_do_not_break_other_listeners(self):
    good = Mock()
    self.discovery.add_listener("sample", Mock(side_effect=ValueError("listener")))
    self.discovery.add_listener("sample", good)
    self.discovery._emit("sample", {"value": 1})
    good.assert_called_once_with(self.discovery, value=1)

  def test_get_default_devices_returns_each_role(self):
    result = self.discovery.get_default_devices("output")
    self.assertEqual(result["console"], "out-console")
    self.assertEqual(result["multimedia"], "out-media")
    self.assertEqual(result["communications"], "out-comms")

  def test_get_default_devices_rejects_invalid_flow(self):
    with self.assertRaises(ValueError):
      self.discovery.get_default_devices("render")

  def test_set_default_devices_changes_only_requested_roles(self):
    changed = self.discovery.set_default_devices("output", {"console": "new-out"})
    self.assertEqual(changed, {"console"})
    self.assertEqual(
      AudioUtilities.set_default_calls,
      [("new-out", [ERole.eConsole])],
    )

  def test_set_default_devices_skips_already_default_endpoint(self):
    changed = self.discovery.set_default_devices("output", {"console": "out-console"})
    self.assertEqual(changed, set())
    self.assertEqual(AudioUtilities.set_default_calls, [])

  def test_set_default_devices_validates_roles(self):
    with self.assertRaises(ValueError):
      self.discovery.set_default_devices("output", {"unknown": "out1"})
    with self.assertRaises(TypeError):
      self.discovery.set_default_devices("output", [("console", "out1")])

  def test_endpoint_availability(self):
    AudioUtilities.devices = [FakeCoreDevice("active", 1), FakeCoreDevice("inactive", 2)]
    self.assertTrue(self.discovery.is_endpoint_available("active"))
    self.assertFalse(self.discovery.is_endpoint_available("inactive"))
    self.assertFalse(self.discovery.is_endpoint_available("missing"))
    self.assertFalse(self.discovery.is_endpoint_available(None))

  def test_native_default_change_emits_structured_event(self):
    callback = Mock()
    self.discovery.add_listener("default_device_changed", callback)
    self.discovery._process_native_event(
      "default_device_changed",
      {"flow": "output", "role": "console", "endpoint_id": "out-new"},
    )
    callback.assert_called_once_with(
      self.discovery, flow="output", role="console", endpoint_id="out-new"
    )
    # A default-device change alone must not trigger a full discovery.
    self.discovery.discover = Mock()
    self.discovery._process_native_event(
      "default_device_changed",
      {"flow": "input", "role": "communications", "endpoint_id": "in-new"},
    )
    self.discovery.discover.assert_not_called()

  def test_stop_then_start_restarts_monitor(self):
    started = threading.Event()
    initial_refresh_finished = threading.Event()
    started_count = []
    processing = threading.Event()
    release_processing = threading.Event()

    self.discovery.discover = Mock(return_value=[])
    self.discovery.add_listener(
      "refresh_finished",
      lambda discovery, **payload: initial_refresh_finished.set(),
    )

    def on_started(discovery):
      started_count.append(time.monotonic())
      if len(started_count) >= 2:
        started.set()

    self.discovery.add_listener("monitoring_started", on_started)
    self.discovery.start()
    deadline = time.monotonic() + 2
    while not started_count and time.monotonic() < deadline:
      time.sleep(0.01)
    self.assertTrue(started_count, "monitor did not start")
    self.assertTrue(
      initial_refresh_finished.wait(2),
      "initial refresh did not finish",
    )

    def blocked_process(event, payload, refresh=True):
      processing.set()
      release_processing.wait(2)

    self.discovery._process_native_event = blocked_process
    self.discovery._enqueue_native_event("endpoint_added", {"endpoint_id": "x"})
    self.assertTrue(processing.wait(2), "worker did not process queued event")

    # Force stop() to time out while the worker is handling an event.
    self.assertFalse(self.discovery.stop(timeout=0.01))
    release_processing.set()
    worker = self.discovery._worker
    worker.join(timeout=2)
    self.assertFalse(worker.is_alive(), "worker did not stop after release")

    # Restart without an extra stop() call; queued sentinels must not leak.
    self.discovery.start()
    started.wait(2)
    self.assertGreaterEqual(len(started_count), 2, "monitor did not restart")
    time.sleep(0.05)
    self.assertTrue(self.discovery._monitoring, "monitor exited due to a stale stop event")

  def test_repeated_catalog_reads_reuse_cached_snapshot(self):
    devices = [
      {
        "id": "o1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": True,
      }
    ]
    self.discovery.discover = Mock(return_value=devices)

    first = self.discovery.get_catalog()
    second = self.discovery.get_catalog()
    third = self.discovery.get_catalog()

    self.discovery.discover.assert_called_once()
    self.assertEqual(first, second)
    self.assertEqual(second, third)

  def test_request_refresh_coalesces_pending_requests(self):
    self.discovery._worker = Mock()
    self.discovery._worker.is_alive.return_value = True

    self.discovery.request_refresh()
    self.discovery.request_refresh()
    self.discovery.request_refresh()

    self.assertTrue(self.discovery._refresh_pending)
    self.assertEqual(self.discovery._event_queue.qsize(), 1)

  def test_request_refresh_is_ignored_during_active_refresh(self):
    self.discovery._worker = Mock()
    self.discovery._worker.is_alive.return_value = True

    with self.discovery._condition:
      self.discovery._refreshing = True

    self.discovery.request_refresh()
    self.discovery.request_refresh()

    self.assertFalse(self.discovery._refresh_pending)
    self.assertTrue(self.discovery._event_queue.empty())

  def test_refresh_clears_pending_flag_when_started(self):
    self.discovery._refresh_pending = True
    self.discovery.discover = Mock(return_value=[])

    self.discovery._refresh()

    self.assertFalse(self.discovery._refresh_pending)
    self.assertFalse(self.discovery._refreshing)
    self.assertEqual(self.discovery.get_status()["status"], "ready")

  def test_native_event_is_emitted_once_by_event_processor(self):
    callback = Mock()
    self.discovery.add_listener("endpoint_added", callback)

    self.discovery._process_native_event(
      "endpoint_added",
      {"endpoint_id": "endpoint-1"},
      refresh=False,
    )

    callback.assert_called_once_with(
      self.discovery,
      endpoint_id="endpoint-1",
    )


  def test_native_event_during_refresh_triggers_followup_refresh(self):
    first_refresh_started = threading.Event()
    release_first_refresh = threading.Event()
    second_refresh_started = threading.Event()

    devices = [
      {
        "id": "o1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": True,
      }
    ]

    def discover():
      call_number = self.discovery.discover.call_count

      if call_number == 1:
        first_refresh_started.set()
        if not release_first_refresh.wait(3):
          raise TimeoutError("First refresh was never released")
      elif call_number == 2:
        second_refresh_started.set()

      return devices

    self.discovery.discover = Mock(side_effect=discover)
    endpoint_callback = Mock()
    self.discovery.add_listener("endpoint_added", endpoint_callback)

    self.discovery.start()

    try:
      self.assertTrue(
        first_refresh_started.wait(2),
        "Initial refresh did not start",
      )

      # Queue a native event while discovery is blocked.
      self.discovery._enqueue_native_event(
        "endpoint_added",
        {"endpoint_id": "o2"},
      )
    finally:
      release_first_refresh.set()

    self.assertTrue(
      second_refresh_started.wait(3),
      "Native event did not trigger a follow-up refresh",
    )

    # Wait until the follow-up refresh has completed.
    self.discovery.get_catalog()

    self.assertEqual(self.discovery.discover.call_count, 2)
    endpoint_callback.assert_called_once_with(
      self.discovery,
      endpoint_id="o2",
    )

  def test_debounce_groups_native_events_without_duplicate_emission(self):
    self.discovery._REFRESH_DEBOUNCE_SECONDS = 0.15

    devices = [
      {
        "id": "o1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": True,
      }
    ]

    second_refresh_started = threading.Event()

    def discover():
      if self.discovery.discover.call_count == 2:
        second_refresh_started.set()
      return devices

    self.discovery.discover = Mock(side_effect=discover)

    callbacks = {
      event: Mock()
      for event in (
        "endpoint_added",
        "endpoint_removed",
        "endpoint_state_changed",
      )
    }
    for event, callback in callbacks.items():
      self.discovery.add_listener(event, callback)

    first_event_processed = threading.Event()
    original_process = self.discovery._process_native_event

    def track_native_event(event, payload, refresh=True):
      original_process(event, payload, refresh=refresh)
      if event == "endpoint_added":
        first_event_processed.set()

    self.discovery._process_native_event = track_native_event
    self.discovery.start()

    # Wait for the initial enumeration to finish.
    self.discovery.get_catalog()
    self.assertEqual(self.discovery.discover.call_count, 1)

    self.discovery._enqueue_native_event(
      "endpoint_added",
      {"endpoint_id": "o2"},
    )
    self.assertTrue(
      first_event_processed.wait(2),
      "First native event was not processed",
    )

    # These events arrive inside the same debounce window.
    self.discovery._enqueue_native_event(
      "endpoint_removed",
      {"endpoint_id": "o3"},
    )
    self.discovery._enqueue_native_event(
      "endpoint_state_changed",
      {"endpoint_id": "o1", "state": 1},
    )

    self.assertTrue(
      second_refresh_started.wait(3),
      "Debounced refresh did not start",
    )

    # Wait for the refresh to finish before checking the count.
    self.discovery.get_catalog()

    self.assertEqual(
      self.discovery.discover.call_count,
      2,
      "Events in one debounce window should trigger one refresh",
    )

    for event, callback in callbacks.items():
      with self.subTest(event=event):
        callback.assert_called_once()

  def test_refresh_emits_started_and_finished_without_catalog_changes(self):
    devices = [
      {
        "id": "o1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": True,
      }
    ]
    self.discovery.discover = Mock(return_value=devices)
    started = Mock()
    finished = Mock()

    self.discovery.add_listener("refresh_started", started)
    self.discovery.add_listener("refresh_finished", finished)

    self.discovery._refresh()
    self.discovery._refresh()

    self.assertEqual(started.call_count, 2)
    self.assertEqual(finished.call_count, 2)
    finished.assert_called_with(
      self.discovery,
      status="ready",
      error=None,
      catalog=self.discovery._build_catalog(self.discovery._devices),
    )

  def test_refresh_emits_finished_when_discovery_fails(self):
    self.discovery.discover = Mock(
      side_effect=RuntimeError("Simulated discovery failure")
    )
    started = Mock()
    finished = Mock()

    self.discovery.add_listener("refresh_started", started)
    self.discovery.add_listener("refresh_finished", finished)

    with self.assertRaisesRegex(
      RuntimeError, "Simulated discovery failure"
    ):
      self.discovery._refresh()

    started.assert_called_once_with(self.discovery)
    finished.assert_called_once_with(
      self.discovery,
      status="error",
      error="Simulated discovery failure",
      catalog=None,
    )
    self.assertFalse(self.discovery._refreshing)
    self.assertEqual(self.discovery.get_status()["status"], "error")

  def test_state_change_to_active_refreshes_catalog(self):
    self.discovery._devices = [
      {
        "id": "endpoint-1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": False,
      }
    ]
    self.discovery.discover = Mock(return_value=[])

    self.assertTrue(
      self.discovery._event_requires_refresh(
        "endpoint_state_changed",
        {"endpoint_id": "endpoint-1", "state": "Active", "state_id": 1},
      )
    )

  def test_state_change_between_inactive_states_does_not_refresh(self):
    self.discovery._devices = [
      {
        "id": "endpoint-1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": False,
      }
    ]

    self.assertFalse(
      self.discovery._event_requires_refresh(
        "endpoint_state_changed",
        {"endpoint_id": "endpoint-1", "state": 2},
      )
    )
    self.assertFalse(
      self.discovery._event_requires_refresh(
        "endpoint_state_changed",
        {"endpoint_id": "endpoint-1", "state": 4},
      )
    )

  def test_repeated_active_state_does_not_refresh_catalog(self):
    self.discovery._devices = [
      {
        "id": "endpoint-1",
        "name": "Headset",
        "flow": "output",
        "kind": "physical",
        "available": True,
      }
    ]

    self.assertFalse(
      self.discovery._event_requires_refresh(
        "endpoint_state_changed",
        {"endpoint_id": "endpoint-1", "state": 1},
      )
    )

  def test_radio_state_does_not_trigger_catalog_refresh(self):
    self.discovery.discover = Mock(return_value=[])

    self.assertFalse(
      self.discovery._event_requires_refresh(
        "headset_connected",
        {},
      )
    )
    self.discovery.discover.assert_not_called()

  def test_native_state_change_from_active_refreshes_catalog(self):
    observer = audio_discovery._AudioNotificationClient(
      self.discovery
    )

    for state, state_id in (
      ("Disabled", 2),
      ("NotPresent", 4),
      ("Unplugged", 8),
    ):
      with self.subTest(state=state):
        self.discovery._devices = [
          {
            "id": "endpoint-1",
            "available": True,
          }
        ]

        self.discovery.discover = Mock(return_value=[])

        observer.on_device_state_changed(
          "endpoint-1",
          state,
          state_id,
        )

        event, payload = self.discovery._event_queue.get_nowait()
        self.discovery._process_native_event(event, payload)

        self.discovery.discover.assert_called_once()

if __name__ == "__main__":
  unittest.main(verbosity=2)