import pytest

from valor.config import ConfigError, load_config, require_user_agent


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
