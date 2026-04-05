import os
from dataclasses import dataclass, field

from app.constants import BASE_URLS, DEFAULT_USER_AGENT, TitleLanguage, VideoType


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_csv(name: str, default: set[str]) -> set[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    return {part.strip() for part in raw.split(",") if part.strip()}


@dataclass(slots=True)
class Settings:
    app_name: str = "AnimeKai Scraper API"
    app_version: str = "0.1.0"
    base_url: str = os.getenv("ANIMEKAI_BASE_URL", BASE_URLS[0]).rstrip("/")
    include_adult: bool = _env_bool("ANIMEKAI_INCLUDE_ADULT", False)
    title_language: TitleLanguage = TitleLanguage(
        os.getenv("ANIMEKAI_TITLE_LANGUAGE", TitleLanguage.ENGLISH.value),
    )
    enabled_types: set[str] = field(
        default_factory=lambda: _env_csv(
            "ANIMEKAI_ENABLED_TYPES",
            {VideoType.SUB.value, VideoType.DUB.value, VideoType.SOFTSUB.value},
        ),
    )
    preferred_quality: str = os.getenv("ANIMEKAI_PREFERRED_QUALITY", "1080")
    preferred_type_label: str = os.getenv("ANIMEKAI_PREFERRED_TYPE", "Subtitled")
    preferred_server: str = os.getenv("ANIMEKAI_PREFERRED_SERVER", "Server 1")
    user_agent: str = os.getenv("ANIMEKAI_USER_AGENT", DEFAULT_USER_AGENT)
    timeout_seconds: float = float(os.getenv("ANIMEKAI_TIMEOUT_SECONDS", "20"))


settings = Settings()
