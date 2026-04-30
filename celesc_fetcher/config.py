import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import yaml

from .exceptions import ConfigError


@dataclass
class CredentialEntry:
    username: str
    password: str
    name: Optional[str] = None
    ucs: List[int] = field(default_factory=list)

    @property
    def label(self) -> str:
        return self.name or self.username

    @property
    def is_populated(self) -> bool:
        return bool(self.ucs)


@dataclass
class CelescConfig:
    credentials: List[CredentialEntry]
    defaults: Dict[str, Any] = field(default_factory=dict)


def _coerce_uc(value: Any, cred_label: str) -> int:
    if isinstance(value, bool):
        raise ConfigError(f"UC for credential {cred_label!r} must be an integer, got bool")
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    raise ConfigError(f"UC for credential {cred_label!r} must be an integer, got {value!r}")


def _parse_credential(raw: Any, idx: int) -> CredentialEntry:
    if not isinstance(raw, dict):
        raise ConfigError(f"credentials[{idx}] must be a mapping, got {type(raw).__name__}")
    username = raw.get("username")
    password = raw.get("password")
    name = raw.get("name")
    if not username or not isinstance(username, str):
        raise ConfigError(f"credentials[{idx}].username is required and must be a string")
    if not password or not isinstance(password, str):
        raise ConfigError(f"credentials[{idx}].password is required and must be a string")
    if name is not None and not isinstance(name, str):
        raise ConfigError(f"credentials[{idx}].name must be a string when present")

    label = name or username
    raw_ucs = raw.get("ucs")
    ucs: List[int] = []
    if raw_ucs is None:
        ucs = []
    elif isinstance(raw_ucs, list):
        ucs = [_coerce_uc(v, label) for v in raw_ucs]
    else:
        raise ConfigError(
            f"credentials[{idx}].ucs must be a list of integers, got {type(raw_ucs).__name__}"
        )

    return CredentialEntry(username=username, password=password, name=name, ucs=ucs)


def load_config(path: Union[str, Path]) -> CelescConfig:
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"config file not found: {p}")
    try:
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"invalid YAML in {p}: {e}") from e
    if data is None:
        raise ConfigError(f"config file {p} is empty")
    if not isinstance(data, dict):
        raise ConfigError(f"config file {p} must contain a mapping at the root")

    raw_creds = data.get("credentials")
    if not isinstance(raw_creds, list) or not raw_creds:
        raise ConfigError("config must contain a non-empty 'credentials' list")
    credentials = [_parse_credential(c, i) for i, c in enumerate(raw_creds)]

    raw_defaults = data.get("defaults") or {}
    if not isinstance(raw_defaults, dict):
        raise ConfigError("config 'defaults' must be a mapping when present")

    return CelescConfig(credentials=credentials, defaults=raw_defaults)


def _credential_to_dict(cred: CredentialEntry) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    if cred.name is not None:
        out["name"] = cred.name
    out["username"] = cred.username
    out["password"] = cred.password
    out["ucs"] = list(cred.ucs)
    return out


def save_config(cfg: CelescConfig, path: Union[str, Path]) -> None:
    p = Path(path)
    payload: Dict[str, Any] = {
        "credentials": [_credential_to_dict(c) for c in cfg.credentials],
    }
    if cfg.defaults:
        payload["defaults"] = dict(cfg.defaults)

    text = yaml.safe_dump(
        payload, sort_keys=False, allow_unicode=True, default_flow_style=False
    )
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, p)
