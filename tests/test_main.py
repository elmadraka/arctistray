import pytest
import main as application

from contextlib import nullcontext
from unittest.mock import Mock
import app_settings

@pytest.mark.parametrize(
  ("arguments", "show_notice"),
  [
    ([], True),
    (["--startup"], False),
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
  monkeypatch.setattr(application, "show_already_running", notice)
  monkeypatch.setattr(application, "configure_logging", configure_logging)

  assert application.main() == 0

  run_application.assert_not_called()
  configure_logging.assert_not_called()

  if show_notice:
    qt_app.assert_called_once()
    notice.assert_called_once()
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