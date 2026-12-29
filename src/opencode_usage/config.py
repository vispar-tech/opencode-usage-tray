"""Local settings storage (Application Support/config.json) and helpers."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

APP_SUPPORT_DIR_NAME = "OpenCode Usage"
CONFIG_FILE_NAME = "config.json"


@dataclass
class Config:
    api_key: str = ""
    plan: str = "go"
    refresh_seconds: int = 60
    config_path: str = ""


def normalize_plan(value: str | None, default: str | None = None) -> str | None:
    text = (value or "").strip().lower().replace("_", "-").replace(" ", "-")
    if text in ("go", "go-plus", "go-teams"):
        return text
    if "team" in text:
        return "go-teams"
    if "plus" in text:
        return "go-plus"
    if text.startswith("go-") or text == "go":
        return "go"
    return default


def get_config_dir(override: str | Path | None = None) -> Path:
    if override:
        return Path(override).expanduser()
    from_env = os.environ.get("OPENCODE_USAGE_CONFIG_DIR")
    if from_env:
        return Path(from_env).expanduser()
    return Path.home() / "Library" / "Application Support" / APP_SUPPORT_DIR_NAME


def config_file_path(config_dir: str | Path | None = None) -> Path:
    return get_config_dir(config_dir) / CONFIG_FILE_NAME


def load_config(config_dir: str | Path | None = None) -> Config:
    path = config_file_path(config_dir)
    data: dict = {}
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(parsed, dict):
            data = parsed
    except (FileNotFoundError, OSError, ValueError):
        pass
    api_key = str(data.get("api_key") or "").strip()
    plan = normalize_plan(str(data.get("plan") or ""), "go") or "go"
    try:
        refresh = int(data.get("refresh_seconds") or 60)
    except (TypeError, ValueError):
        refresh = 60
    return Config(
        api_key=api_key,
        plan=plan,
        refresh_seconds=max(15, refresh),
        config_path=str(path),
    )


def save_config(cfg: Config) -> None:
    path = Path(cfg.config_path) if cfg.config_path else config_file_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(path.parent, 0o700)
    except OSError:
        pass
    payload = {
        "api_key": cfg.api_key,
        "plan": cfg.plan,
        "refresh_seconds": int(cfg.refresh_seconds),
    }
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)
        fh.write("\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def mask_key(key: str) -> str:
    key = (key or "").strip()
    if not key:
        return ""
    if len(key) <= 10:
        return "•" * len(key)
    return f"{key[:6]}…{key[-4:]}"
