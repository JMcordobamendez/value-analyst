import os
from pathlib import Path

import pytest

from valor.config import ConfigError, default_config_file, load_config, require_user_agent


def test_environment_wins_over_file(tmp_path):
    f = tmp_path / "config.toml"
    f.write_text('sec_user_agent = "File Name file@example.com"\ndata_dir = "~/x"\n')
    cfg = load_config({"VALOR_SEC_USER_AGENT": "Env Name env@example.com"}, f)
    assert cfg.sec_user_agent == "Env Name env@example.com"
    assert cfg.cache_dir.name == "cache" and cfg.db_path.name == "valor.sqlite"


def test_defaults_without_file_or_env(tmp_path):
    cfg = load_config({}, tmp_path / "missing.toml")
    assert cfg.sec_user_agent is None and cfg.offline is False
    assert str(cfg.data_dir).endswith(".local/share/valor")


def test_offline_flag_from_env(tmp_path):
    assert load_config({"VALOR_OFFLINE": "1"}, tmp_path / "x.toml").offline is True


def test_user_agent_must_carry_a_contact(tmp_path):
    with pytest.raises(ConfigError, match="contact address"):
        require_user_agent(load_config({}, tmp_path / "x.toml"))
    with pytest.raises(ConfigError):
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": "no-contact"}, tmp_path / "x"))
    ok = load_config({"VALOR_SEC_USER_AGENT": "Jane jane@example.com"}, tmp_path / "x")
    assert require_user_agent(ok) == "Jane jane@example.com"


@pytest.mark.parametrize("raw,expected", [
    ("1", True), ("true", True), ("YES", True), ("On", True),
    ("0", False), ("false", False), ("No", False), ("OFF", False),
])
def test_offline_env_accepts_an_explicit_set(tmp_path, raw, expected):
    assert load_config({"VALOR_OFFLINE": raw}, tmp_path / "x.toml").offline is expected


@pytest.mark.parametrize("raw", ["", "maybe", "2"])
def test_offline_env_rejects_anything_else(tmp_path, raw):
    with pytest.raises(ConfigError, match="VALOR_OFFLINE"):
        load_config({"VALOR_OFFLINE": raw}, tmp_path / "x.toml")


def test_offline_in_file_must_be_a_real_boolean(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('offline = "false"\n')
    with pytest.raises(ConfigError, match="offline"):
        load_config({}, f)
    f.write_text("offline = true\n")
    assert load_config({}, f).offline is True


def test_malformed_toml_is_a_config_error(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text("sec_user_agent = \n")
    with pytest.raises(ConfigError, match="c.toml"):
        load_config({}, f)


@pytest.mark.parametrize("ua", ["José jose@example.com", "@", "Jane @", "Jane jane@"])
def test_user_agent_must_be_ascii_with_a_real_address(tmp_path, ua):
    with pytest.raises(ConfigError):
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": ua}, tmp_path / "x"))


def test_default_lookup_never_reaches_the_real_home():
    pwd = pytest.importorskip("pwd")
    real_home = Path(pwd.getpwuid(os.getuid()).pw_dir)
    real_config = real_home / ".config" / "valor" / "config.toml"
    assert default_config_file() != real_config
    cfg = load_config({})
    assert cfg.sec_user_agent is None
    assert cfg.data_dir != real_home / ".local" / "share" / "valor"


@pytest.mark.parametrize("ua", ["Quux quux@corp.example\r\n", "  Quux quux@corp.example\n",
                                "\tQuux quux@corp.example "])
def test_surrounding_whitespace_of_the_user_agent_is_stripped(tmp_path, ua):
    cfg = load_config({"VALOR_SEC_USER_AGENT": ua}, tmp_path / "x")
    assert require_user_agent(cfg) == "Quux quux@corp.example"


@pytest.mark.parametrize("ua", ["Quux\x00 quux@corp.example", "Ja\tne quux@corp.example",
                                "Quux\r\nX-Evil: 1 quux@corp.example", "Quux\x7f quux@corp.example",
                                "Quux\x1f quux@corp.example"])
def test_a_control_character_inside_the_user_agent_is_rejected_without_echoing_it(tmp_path, ua):
    with pytest.raises(ConfigError) as caught:
        require_user_agent(load_config({"VALOR_SEC_USER_AGENT": ua}, tmp_path / "x"))
    assert "quux@corp.example" not in str(caught.value) and "Quux" not in str(caught.value)


def test_the_user_agent_comes_from_the_file_alone_or_from_the_environment_alone(tmp_path):
    f = tmp_path / "c.toml"
    f.write_text('sec_user_agent = "FromFile file@corp.example"\n')
    assert require_user_agent(load_config({}, f)) == "FromFile file@corp.example"
    assert load_config({"VALOR_SEC_USER_AGENT": "FromEnv env@corp.example"},
                       tmp_path / "none.toml").sec_user_agent == "FromEnv env@corp.example"
    both = load_config({"VALOR_SEC_USER_AGENT": "FromEnv env@corp.example"}, f)
    assert both.sec_user_agent == "FromEnv env@corp.example"  # the environment wins


def test_the_user_agent_hint_is_neutral_and_survives_redaction():
    from valor.redact import redact
    with pytest.raises(ConfigError) as caught:
        require_user_agent(load_config({}, Path("/nonexistent/c.toml")))
    text = str(caught.value)
    assert " her " not in text and '"Jane Doe"' in text
    assert redact(text, [None]) == text


@pytest.fixture(scope="module")
def home_seen_by_a_module_fixture():
    return Path.home()


def test_a_module_fixture_never_sees_the_real_home(home_seen_by_a_module_fixture, tmp_path_factory):
    assert home_seen_by_a_module_fixture.is_relative_to(tmp_path_factory.getbasetemp())
