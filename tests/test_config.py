import shutil
from pathlib import Path

import pytest

from celesc_fetcher.config import (
    CelescConfig,
    CredentialEntry,
    load_config,
    save_config,
)
from celesc_fetcher.exceptions import ConfigError

FIXTURE = Path(__file__).parent / "fixtures" / "sample_config.yaml"


def test_load_sample_config():
    cfg = load_config(FIXTURE)
    assert len(cfg.credentials) == 3

    rafael, another, empty = cfg.credentials
    assert rafael.name == "rafael"
    assert rafael.username == "rafael.f.ru@gmail.com"
    assert rafael.password == "246rrkK!"
    assert rafael.ucs == [4836570, 26614449]
    assert rafael.is_populated
    assert rafael.label == "rafael"

    assert another.name is None
    assert another.label == "another@example.com"
    assert another.ucs == []
    assert not another.is_populated

    assert empty.ucs == []
    assert not empty.is_populated

    assert cfg.defaults == {"headless": True, "timeout": 30}


def test_round_trip(tmp_path):
    src = tmp_path / "cfg.yaml"
    shutil.copy(FIXTURE, src)
    cfg = load_config(src)
    cfg.credentials[1].ucs = [9999999]
    save_config(cfg, src)

    reloaded = load_config(src)
    assert reloaded.credentials[1].ucs == [9999999]
    assert reloaded.credentials[0].ucs == [4836570, 26614449]
    assert reloaded.credentials[0].name == "rafael"
    assert reloaded.defaults == cfg.defaults


def test_atomic_save_no_temp_left(tmp_path):
    src = tmp_path / "cfg.yaml"
    shutil.copy(FIXTURE, src)
    cfg = load_config(src)
    save_config(cfg, src)
    leftovers = list(tmp_path.glob("*.tmp"))
    assert leftovers == []


def test_missing_ucs_treated_as_empty(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text(
        "credentials:\n"
        "  - username: a@b\n"
        "    password: x\n"
        "  - username: c@d\n"
        "    password: y\n"
        "    ucs: null\n"
        "  - username: e@f\n"
        "    password: z\n"
        "    ucs: []\n",
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert all(not c.is_populated for c in cfg.credentials)
    assert all(c.ucs == [] for c in cfg.credentials)


def test_invalid_yaml_raises(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text("credentials: [\n  this is not valid yaml", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_empty_file_raises(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text("", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_missing_credentials_raises(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text("defaults:\n  headless: true\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(p)


def test_nonexistent_file_raises(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path / "nope.yaml")


def test_uc_string_coerces_to_int(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text(
        "credentials:\n"
        "  - username: a@b\n"
        "    password: x\n"
        "    ucs:\n"
        "      - '12345'\n"
        "      - 67890\n",
        encoding="utf-8",
    )
    cfg = load_config(p)
    assert cfg.credentials[0].ucs == [12345, 67890]


def test_uc_invalid_value_raises(tmp_path):
    p = tmp_path / "cfg.yaml"
    p.write_text(
        "credentials:\n"
        "  - username: a@b\n"
        "    password: x\n"
        "    ucs: ['not-a-number']\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError):
        load_config(p)


def test_save_preserves_defaults_when_empty(tmp_path):
    src = tmp_path / "cfg.yaml"
    cfg = CelescConfig(
        credentials=[CredentialEntry(username="u", password="p")],
        defaults={},
    )
    save_config(cfg, src)
    reloaded = load_config(src)
    assert reloaded.credentials[0].username == "u"
    assert reloaded.defaults == {}
