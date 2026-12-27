"""Local configuration. Secrets and contact data live outside the repo, never in it."""

from __future__ import annotations

import os
import re
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path


class ConfigError(Exception):
    """A required local setting is missing or invalid."""


@dataclass(frozen=True)
class Config:
    data_dir: Path
    sec_user_agent: str | None = None
    offline: bool = False
    # The Alpha Vantage key (decision 0001). A secret: out of ``repr`` so no log or traceback shows it.
    alpha_vantage_key: str | None = field(default=None, repr=False)

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "valor.sqlite"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "documents"

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"


def default_config_file() -> Path:
    return Path.home() / ".config" / "valor" / "config.toml"


def db_path_of(env: Mapping[str, str] | None = None) -> Path:
    """Where the store is, for a command that reads no configuration: it never fails, and a configuration
    that cannot be read says nothing."""
    env = os.environ if env is None else env
    named = env.get("VALOR_DATA_DIR")
    try:
        path = default_config_file()
        named = named or (tomllib.loads(path.read_text(encoding="utf-8")).get("data_dir")
                          if path.is_file() else None)
    except (OSError, ValueError):  # a broken file
        pass
    data_dir = Path(str(named)).expanduser() if named else Path.home() / ".local" / "share" / "valor"
    return Config(alpha_vantage_key=None, data_dir=data_dir, sec_user_agent=None, offline=True).db_path


def load_config(env: Mapping[str, str] | None = None, config_file: Path | None = None) -> Config:
    """Environment wins over the config file. Keys: sec_user_agent, data_dir, offline,
    alpha_vantage_key (environment: ``VALOR_ALPHAVANTAGE_KEY``)."""
    env = os.environ if env is None else env
    file_values: dict[str, object] = {}
    path = config_file if config_file is not None else default_config_file()
    if path.is_file():
        try:
            file_values = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{path}: not valid TOML ({exc})") from exc

    data_dir = env.get("VALOR_DATA_DIR") or file_values.get("data_dir")
    user_agent = env.get("VALOR_SEC_USER_AGENT") or file_values.get("sec_user_agent")
    offline = _parse_offline(env.get("VALOR_OFFLINE"), file_values.get("offline"))
    file_key = file_values.get("alpha_vantage_key")
    if file_key is not None and not isinstance(file_key, str):
        raise ConfigError("alpha_vantage_key in the config file must be a TOML string")
    key = (env.get("VALOR_ALPHAVANTAGE_KEY") or "").strip() or (file_key or "").strip()
    if key and not _KEY_SHAPE.fullmatch(key):  # it travels in a URL: never echoed, never encoded
        raise ConfigError("the Alpha Vantage key must be 8 to 64 letters and digits (check for quotes, "
                          "spaces or a pasted line); it is not shown here")
    return Config(
        alpha_vantage_key=key or None,
        data_dir=Path(str(data_dir)).expanduser() if data_dir
        else Path.home() / ".local" / "share" / "valor",
        sec_user_agent=str(user_agent) if user_agent else None,
        offline=offline,
    )


_KEY_SHAPE = re.compile(r"[A-Za-z0-9]{8,64}")
_TRUE = {"1", "true", "yes", "on"}
_FALSE = {"0", "false", "no", "off"}


def _parse_offline(env_value: str | None, file_value: object) -> bool:
    if env_value is not None:
        word = env_value.strip().lower()
        if word in _TRUE:
            return True
        if word in _FALSE:
            return False
        raise ConfigError(f"VALOR_OFFLINE={env_value!r}: use one of 1/true/yes/on or 0/false/no/off")
    if file_value is None:
        return False
    if not isinstance(file_value, bool):
        raise ConfigError("offline in the config file must be a TOML boolean (true or false)")
    return file_value


def require_user_agent(config: Config) -> str:
    """The SEC requires a descriptive User-Agent with a contact address."""
    ua = (config.sec_user_agent or "").strip()  # a trailing newline or CRLF from a file
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in ua):
        raise ConfigError(
            "the SEC User-Agent contains a control character (a tab, a line break...); it is not "
            "shown here. Set VALOR_SEC_USER_AGENT on one clean line.")
    if not ua or not ua.isascii() or not re.search(r"[^@\s]+@[^@\s]+", ua):
        raise ConfigError(
            "SEC needs a descriptive User-Agent with an ASCII contact address. Set "
            "VALOR_SEC_USER_AGENT (or sec_user_agent in ~/.config/valor/config.toml), "
            'as your name and your e-mail address on one line, e.g. "Jane Doe" followed by the '
            "address. It is never stored in the repo."
        )
    return ua
