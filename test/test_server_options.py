"""How the web server's host, port and debug mode are chosen: flags first, then CM_ settings."""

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
