import pytest

from valor.config import ConfigError, load_config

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


def test_an_environment_key_does_not_leak_into_tests(tmp_path):
    import os
    import subprocess
    import sys
    probe = tmp_path / "test_probe.py"
    probe.write_text("import os\n\ndef test_probe():\n"
                     "    assert 'VALOR_ALPHAVANTAGE_KEY' not in os.environ\n")
    conftest = (__import__("pathlib").Path(__file__).parent / "conftest.py").read_text()
    (tmp_path / "conftest.py").write_text(conftest)
    env = {**os.environ, "VALOR_ALPHAVANTAGE_KEY": KEY}
    done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                           str(probe)], env=env, cwd=tmp_path, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout[-500:]


def test_the_key_is_stripped_and_a_blank_one_counts_as_absent(tmp_path):
    base = {"VALOR_DATA_DIR": str(tmp_path)}
    none = tmp_path / "none.toml"
    assert load_config({**base, "VALOR_ALPHAVANTAGE_KEY": f"  {KEY}\n"}, none
                       ).alpha_vantage_key == KEY
    assert load_config({**base, "VALOR_ALPHAVANTAGE_KEY": "   "}, none
                       ).alpha_vantage_key is None
    path = tmp_path / "config.toml"
    path.write_text('alpha_vantage_key = "  "\n')
    assert load_config(base, path).alpha_vantage_key is None
    path.write_text('alpha_vantage_key = "  FROMFILE "\n')
    assert load_config(base, path).alpha_vantage_key == "FROMFILE"
    assert load_config({**base, "VALOR_ALPHAVANTAGE_KEY": " "}, path
                       ).alpha_vantage_key == "FROMFILE"


def test_a_non_string_key_in_the_file_is_an_error_that_does_not_echo_it(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text("alpha_vantage_key = 123456789\n")
    with pytest.raises(ConfigError, match="alpha_vantage_key") as err:
        load_config({"VALOR_DATA_DIR": str(tmp_path)}, path)
    assert "123456789" not in str(err.value)
