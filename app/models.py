from typing import Any

from pydantic import BaseModel, Field

from app.constants import SortOption


class APIInfo(BaseModel):
    name: str
    version: str
    docs_url: str
    redoc_url: str


class FilterDefinition(BaseModel):
    id: str
    label: str


class FilterCatalog(BaseModel):
    sort: list[str]
    genres: list[FilterDefinition]
    statuses: list[FilterDefinition]
    types: list[FilterDefinition]
    seasons: list[FilterDefinition]
    languages: list[FilterDefinition]
    countries: list[FilterDefinition]
    ratings: list[FilterDefinition]
    years: list[str]


class AnimeCard(BaseModel):
    title: str
    alt_title: str | None = None
    path: str
    thumbnail_url: str | None = None
    adult: bool = False


class AnimeListResponse(BaseModel):
    page: int
    has_next_page: bool
    source_url: str
    items: list[AnimeCard]


class AnimeDetails(BaseModel):
    path: str
    title: str
    alt_title: str | None = None
    thumbnail_url: str | None = None
    description: str | None = None
    genres: list[str] = Field(default_factory=list)
    status: str | None = None
    studios: list[str] = Field(default_factory=list)
    producers: list[str] = Field(default_factory=list)


class Episode(BaseModel):
    number: float
    title: str | None = None
    name: str
    labels: list[str] = Field(default_factory=list)
    token: str
    watch_path: str


class SubtitleTrack(BaseModel):
    url: str
    label: str


class VideoStream(BaseModel):
    quality: str
    url: str
    headers: dict[str, str]
    subtitles: list[SubtitleTrack] = Field(default_factory=list)
    source_type: str
    source_type_label: str
    server_name: str


class VideoListResponse(BaseModel):
    total: int
    preferred_quality: str
    preferred_type_label: str
    preferred_server: str
    items: list[VideoStream]


class SearchAppliedFilters(BaseModel):
    sort: SortOption
    genres: list[str] = Field(default_factory=list)
    exclude_genres: list[str] = Field(default_factory=list)
    statuses: list[str] = Field(default_factory=list)
    types: list[str] = Field(default_factory=list)
    seasons: list[str] = Field(default_factory=list)
    languages: list[str] = Field(default_factory=list)
    countries: list[str] = Field(default_factory=list)
    ratings: list[str] = Field(default_factory=list)
    years: list[str] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    upstream_base_url: str


class SearchResult(BaseModel):
    page: int
    has_next_page: bool
    source_url: str
    applied_filters: SearchAppliedFilters
    items: list[AnimeCard]


class UpstreamJSONResult(BaseModel):
    result: Any
