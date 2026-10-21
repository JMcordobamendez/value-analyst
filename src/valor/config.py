"""Local configuration. Secrets and contact data live outside the repo, never in it."""

from __future__ import annotations

import os
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path


class ConfigError(Exception):
    """A required local setting is missing or invalid."""


@dataclass(frozen=True)
class Config:
    data_dir: Path
    sec_user_agent: str | None = None
    offline: bool = False

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "valor.sqlite"

    @property
    def docs_dir(self) -> Path:
        return self.data_dir / "documents"


def default_config_file() -> Path:
    return Path.home() / ".config" / "valor" / "config.toml"


def load_config(env: Mapping[str, str] | None = None, config_file: Path | None = None) -> Config:
    """Environment wins over the config file. Keys: sec_user_agent, data_dir, offline."""
    env = os.environ if env is None else env
    file_values: dict[str, object] = {}
    path = config_file if config_file is not None else default_config_file()
    if path.is_file():
        file_values = tomllib.loads(path.read_text(encoding="utf-8"))

    data_dir = env.get("VALOR_DATA_DIR") or file_values.get("data_dir")
    user_agent = env.get("VALOR_SEC_USER_AGENT") or file_values.get("sec_user_agent")
    offline = env.get("VALOR_OFFLINE")
    return Config(
        data_dir=Path(str(data_dir)).expanduser() if data_dir
        else Path.home() / ".local" / "share" / "valor",
        sec_user_agent=str(user_agent) if user_agent else None,
        offline=(offline == "1") if offline is not None else bool(file_values.get("offline")),
    )


def require_user_agent(config: Config) -> str:
    """The SEC requires a descriptive User-Agent with a contact address."""
    ua = config.sec_user_agent
    if not ua or "@" not in ua:
        raise ConfigError(
            "SEC needs a descriptive User-Agent with a contact address. Set "
            "VALOR_SEC_USER_AGENT (or sec_user_agent in ~/.config/valor/config.toml), "
            'e.g. "Jane Doe jane@example.com". It is never stored in the repo.'
        )
    return ua
