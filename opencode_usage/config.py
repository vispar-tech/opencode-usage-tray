"""Application settings singleton (Application Support/config.json)."""

from __future__ import annotations

import json
import os
from contextlib import suppress
from pathlib import Path
from typing import Any

APP_SUPPORT_DIR_NAME = "OpenCode Usage"
CONFIG_FILE_NAME = "config.json"
DEFAULT_LANGUAGE = "en"
LANGUAGES: tuple[tuple[str, str], ...] = (("en", "English"), ("ru", "Русский"))
LANGUAGE_CODES: set[str] = {code for code, _ in LANGUAGES}


def normalize_language(value: str | None, default: str = DEFAULT_LANGUAGE) -> str:
    """Normalize a language code and fall back to *default*.

    Returns:
        Supported language code (``"en"`` or ``"ru"``).
    """
    text = (value or "").strip().lower()
    return text if text in LANGUAGE_CODES else default


def normalize_plan(value: str | None, default: str | None = None) -> str | None:
    """Normalize a Go plan name.

    Returns:
        Normalized plan key or *default* when the input is unknown.
    """
    text = (value or "").strip().lower().replace("_", "-").replace(" ", "-")
    if text in {"go", "go-plus", "go-teams"}:
        return text
    if "team" in text:
        return "go-teams"
    if "plus" in text:
        return "go-plus"
    if text.startswith("go-") or text == "go":
        return "go"
    return default


def get_config_dir(override: str | Path | None = None) -> Path:
    """Return the settings directory, honoring overrides and env vars.

    Returns:
        Directory path containing ``config.json``.
    """
    if override:
        return Path(override).expanduser()
    from_env = os.environ.get("OPENCODE_USAGE_CONFIG_DIR")
    if from_env:
        return Path(from_env).expanduser()
    return Path.home() / "Library" / "Application Support" / APP_SUPPORT_DIR_NAME


def mask_key(key: str) -> str:
    """Mask an API key for display, keeping only a short prefix and suffix.

    Returns:
        Masked key or an empty string for empty input.
    """
    key = (key or "").strip()
    if not key:
        return ""
    if len(key) <= 10:
        return "•" * len(key)
    return f"{key[:6]}…{key[-4:]}"


class Settings:
    """User settings singleton accessed through :meth:`Settings.instance`."""

    _instance: Settings | None = None

    def __init__(self, config_dir: str | Path | None = None) -> None:
        """Load settings from *config_dir* or the default location."""
        self.config_path: Path = get_config_dir(config_dir) / CONFIG_FILE_NAME
        self.api_key: str = ""
        self.plan: str = "go"
        self.refresh_seconds: int = 60
        self.language: str = DEFAULT_LANGUAGE
        self.load()

    @classmethod
    def instance(cls) -> Settings:
        """Return the process-wide settings singleton, loading it on first use.

        Returns:
            The singleton settings instance.
        """
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    @classmethod
    def reload(cls, config_dir: str | Path | None = None) -> Settings:
        """(Re)load the singleton from disk; used by CLI overrides and tests.

        Returns:
            The reloaded singleton settings instance.
        """
        cls._instance = cls(config_dir)
        return cls._instance

    def load(self) -> None:
        """Read and normalize settings from ``config.json``."""
        data: dict[str, Any] = {}
        try:
            parsed = json.loads(self.config_path.read_text(encoding="utf-8"))
            if isinstance(parsed, dict):
                data = parsed
        except FileNotFoundError, OSError, ValueError:
            pass
        self.api_key = str(data.get("api_key") or "").strip()
        self.plan = normalize_plan(str(data.get("plan") or ""), "go") or "go"
        try:
            refresh = int(data.get("refresh_seconds") or 60)
        except TypeError, ValueError:
            refresh = 60
        self.refresh_seconds = max(15, refresh)
        self.language = normalize_language(
            str(data.get("language") or DEFAULT_LANGUAGE)
        )

    def save(self) -> None:
        """Write settings atomically with ``600`` permissions."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        with suppress(OSError):
            Path(self.config_path.parent).chmod(0o700)
        payload = {
            "api_key": self.api_key,
            "plan": self.plan,
            "refresh_seconds": int(self.refresh_seconds),
            "language": normalize_language(self.language),
        }
        tmp = self.config_path.with_name(self.config_path.name + ".tmp")
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2)
            fh.write("\n")
        Path(tmp).chmod(0o600)
        Path(tmp).replace(self.config_path)

    def update(
        self,
        *,
        api_key: str | None = None,
        plan: str | None = None,
        refresh_seconds: int | None = None,
        language: str | None = None,
        save: bool = True,
    ) -> None:
        """Update selected fields in memory and optionally persist them."""
        if api_key is not None:
            self.api_key = api_key.strip()
        if plan is not None:
            self.plan = normalize_plan(plan, self.plan) or self.plan
        if refresh_seconds is not None:
            self.refresh_seconds = max(15, int(refresh_seconds))
        if language is not None:
            self.language = normalize_language(language, self.language)
        if save:
            previous = (self.api_key, self.plan, self.refresh_seconds, self.language)
            try:
                self.save()
            except Exception:
                self.api_key, self.plan, self.refresh_seconds, self.language = previous
                raise
