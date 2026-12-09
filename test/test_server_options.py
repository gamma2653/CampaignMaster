"""How the web server's host, port and debug mode are chosen: flags first, then CM_ settings."""

import importlib
import sys
from pathlib import Path

import pytest

from campaign_master.web.settings import Settings, resolve_server_options


@pytest.fixture
def clean_env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    for name in ("CM_WEB_HOST", "CM_WEB_PORT", "CM_DEBUG_MODE"):
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


def test_nothing_given_uses_the_built_in_defaults(clean_env):
    assert resolve_server_options() == ("127.0.0.1", 8000, False)


def test_nothing_given_uses_the_settings(clean_env):
    settings = Settings(web_host="0.0.0.0", web_port=9000, debug_mode=True)
    assert resolve_server_options(settings=settings) == ("0.0.0.0", 9000, True)


def test_given_values_win_over_the_settings(clean_env):
    settings = Settings(web_host="0.0.0.0", web_port=9000, debug_mode=True)
    assert resolve_server_options("localhost", 8001, False, settings) == ("localhost", 8001, False)


def test_zero_and_false_count_as_given(clean_env):
    settings = Settings(web_port=9000, debug_mode=True)
    _, port, debug = resolve_server_options(port=0, debug=False, settings=settings)
    assert port == 0
    assert debug is False


def test_the_environment_is_read_when_no_settings_are_passed(clean_env):
    clean_env.setenv("CM_WEB_HOST", "0.0.0.0")
    clean_env.setenv("CM_WEB_PORT", "9000")
    clean_env.setenv("CM_DEBUG_MODE", "true")
    assert resolve_server_options() == ("0.0.0.0", 9000, True)


def test_one_flag_given_leaves_the_others_to_the_environment(clean_env):
    clean_env.setenv("CM_WEB_HOST", "0.0.0.0")
    clean_env.setenv("CM_WEB_PORT", "9000")
    assert resolve_server_options(port=8001) == ("0.0.0.0", 8001, False)


def test_the_command_line_leaves_unset_flags_as_none():
    from campaign_master.__main__ import parser

    args = parser.parse_args(["--web"])
    assert args.host is None
    assert args.port is None
    assert args.debug is None


def test_the_command_line_passes_given_flags_through():
    from campaign_master.__main__ import parser

    args = parser.parse_args(["--web", "--host", "0.0.0.0", "--port", "9000", "--debug"])
    assert (args.host, args.port, args.debug) == ("0.0.0.0", 9000, True)


@pytest.fixture
def web_app(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """campaign_master.web.app with its settings replaced and uvicorn not started."""
    from campaign_master.web import app as web_app

    calls: list[dict] = []
    monkeypatch.setattr(
        web_app,
        "settings",
        Settings(web_host="0.0.0.0", web_port=9000, debug_mode=False, log_dir=tmp_path),
    )
    monkeypatch.setattr(web_app, "initialize_app", lambda settings_: None)
    monkeypatch.setattr(web_app.uvicorn, "run", lambda app, **kwargs: calls.append(kwargs))
    web_app.uvicorn_calls = calls
    yield web_app
    del web_app.uvicorn_calls


def test_run_dev_uses_the_settings_when_nothing_is_given(web_app):
    web_app.run_dev()
    (kwargs,) = web_app.uvicorn_calls
    assert (kwargs["host"], kwargs["port"], kwargs["log_level"]) == ("0.0.0.0", 9000, "info")
    assert "log_config" not in kwargs


def test_run_dev_takes_debug_mode_from_the_settings(web_app, monkeypatch, tmp_path):
    monkeypatch.setattr(web_app.settings, "debug_mode", True)
    web_app.run_dev()
    (kwargs,) = web_app.uvicorn_calls
    assert kwargs["log_level"] == "debug"
    assert "log_config" in kwargs


def test_run_dev_keeps_an_explicit_zero_port_and_false_debug(web_app, monkeypatch):
    monkeypatch.setattr(web_app.settings, "debug_mode", True)
    web_app.run_dev(host="localhost", port=0, debug=False)
    (kwargs,) = web_app.uvicorn_calls
    assert (kwargs["host"], kwargs["port"], kwargs["log_level"]) == ("localhost", 0, "info")


@pytest.fixture
def entry_web(monkeypatch: pytest.MonkeyPatch):
    """packaging/entry_web.py, imported the way test_pyinstaller_build.py does it."""
    packaging_dir = str(Path(__file__).parent.parent.resolve() / "packaging")
    monkeypatch.syspath_prepend(packaging_dir)
    return importlib.import_module("entry_web")


def _run_entry_web(entry_web, web_app, monkeypatch, argv: list[str]) -> list[dict]:
    calls: list[dict] = []
    monkeypatch.setattr(web_app, "run_dev", lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(sys, "argv", ["CampaignMasterWeb", *argv])
    with pytest.raises(SystemExit) as exit_info:
        entry_web.main()
    assert exit_info.value.code == 0
    return calls


def test_the_executable_falls_back_to_the_settings(entry_web, web_app, monkeypatch, capsys):
    (kwargs,) = _run_entry_web(entry_web, web_app, monkeypatch, [])
    assert kwargs == {"host": "0.0.0.0", "port": 9000, "debug": False}
    assert "http://0.0.0.0:9000" in capsys.readouterr().out


def test_the_executable_prefers_its_flags(entry_web, web_app, monkeypatch, capsys):
    (kwargs,) = _run_entry_web(
        entry_web, web_app, monkeypatch, ["--host", "localhost", "--port", "8001", "--debug"]
    )
    assert kwargs == {"host": "localhost", "port": 8001, "debug": True}
    assert "http://localhost:8001" in capsys.readouterr().out
