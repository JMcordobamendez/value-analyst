from valor.config import load_config

KEY = "SECRETKEY"


def test_the_key_comes_from_the_environment_or_the_config_file_and_is_never_shown(tmp_path):
    cfg = load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_ALPHAVANTAGE_KEY": KEY},
                      tmp_path / "none.toml")
    assert cfg.alpha_vantage_key == KEY and KEY not in repr(cfg)
    path = tmp_path / "config.toml"
    path.write_text('alpha_vantage_key = "FROMFILE"\n')
    assert load_config({"VALOR_DATA_DIR": str(tmp_path)}, path).alpha_vantage_key == "FROMFILE"
    assert load_config({"VALOR_DATA_DIR": str(tmp_path), "VALOR_ALPHAVANTAGE_KEY": KEY},
                       path).alpha_vantage_key == KEY
    assert load_config({"VALOR_DATA_DIR": str(tmp_path)}, tmp_path / "none.toml"
                       ).alpha_vantage_key is None
