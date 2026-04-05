from contextlib import asynccontextmanager
from datetime import datetime

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse

from app.config import settings
from app.constants import SortOption, TitleLanguage, VideoType
from app.filters import (
    COUNTRY_OPTIONS,
    GENRES,
    LANGUAGE_OPTIONS,
    RATING_OPTIONS,
    SEASON_OPTIONS,
    STATUS_OPTIONS,
    TYPE_OPTIONS,
)
from app.models import (
    AnimeDetails,
    AnimeListResponse,
    APIInfo,
    Episode,
    FilterCatalog,
    FilterDefinition,
    HealthResponse,
    SearchResult,
    VideoListResponse,
)
from app.service import AnimeKaiError, AnimeKaiService, SearchFilters


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(
        timeout=settings.timeout_seconds, follow_redirects=True
    ) as client:
        app.state.service = AnimeKaiService(settings=settings, client=client)
        yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    summary="FastAPI wrapper around the AnimeKai scraping workflow.",
    description=(
        "This service converts the original AnimeKai scraper logic into an HTTP API with "
        "typed responses, Swagger UI, and ReDoc. Search filters mirror the source site and "
        "stream resolution preserves the same token and MegaUp extraction flow used in the Kotlin scraper."
    ),
    contact={"name": "Local conversion from the original scraper module"},
    lifespan=lifespan,
)


def get_service(request: Request) -> AnimeKaiService:
    return request.app.state.service


@app.exception_handler(AnimeKaiError)
async def handle_animekai_error(_: Request, exc: AnimeKaiError) -> JSONResponse:
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(ValueError)
async def handle_value_error(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.exception_handler(httpx.HTTPStatusError)
async def handle_http_status_error(
    _: Request, exc: httpx.HTTPStatusError
) -> JSONResponse:
    return JSONResponse(
        status_code=502,
        content={
            "detail": f"Upstream request failed with status {exc.response.status_code}."
        },
    )


@app.exception_handler(httpx.HTTPError)
async def handle_http_error(_: Request, exc: httpx.HTTPError) -> JSONResponse:
    return JSONResponse(
        status_code=502, content={"detail": f"Upstream request failed: {exc}"}
    )


@app.get("/", response_model=APIInfo, tags=["Meta"], summary="Service overview")
async def index() -> APIInfo:
    return APIInfo(
        name=settings.app_name,
        version=settings.app_version,
        docs_url="/docs",
        redoc_url="/redoc",
    )


@app.get(
    "/health", response_model=HealthResponse, tags=["Meta"], summary="Health check"
)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", upstream_base_url=settings.base_url)


@app.get(
    "/filters",
    response_model=FilterCatalog,
    tags=["Catalog"],
    summary="Available search filters",
)
async def filters() -> FilterCatalog:
    current_year = datetime.now().year
    decades = [f"{year}s" for year in range(1990, 1899, -10)]
    return FilterCatalog(
        sort=[option.value for option in SortOption],
        genres=[FilterDefinition(id=item.id, label=item.label) for item in GENRES],
        statuses=[
            FilterDefinition(id=item.id, label=item.label) for item in STATUS_OPTIONS
        ],
        types=[FilterDefinition(id=item.id, label=item.label) for item in TYPE_OPTIONS],
        seasons=[
            FilterDefinition(id=item.id, label=item.label) for item in SEASON_OPTIONS
        ],
        languages=[
            FilterDefinition(id=item.id, label=item.label) for item in LANGUAGE_OPTIONS
        ],
        countries=[
            FilterDefinition(id=item.id, label=item.label) for item in COUNTRY_OPTIONS
        ],
        ratings=[
            FilterDefinition(id=item.id, label=item.label) for item in RATING_OPTIONS
        ],
        years=[str(year) for year in range(current_year, 1999, -1)] + decades,
    )


@app.get(
    "/catalog/popular",
    response_model=AnimeListResponse,
    tags=["Catalog"],
    summary="Popular anime",
)
async def popular(
    request: Request,
    page: int = Query(1, ge=1),
    base_url: str | None = Query(
        None, description="Override the default AnimeKai domain."
    ),
    include_adult: bool = Query(settings.include_adult),
    title_language: TitleLanguage = Query(settings.title_language),
) -> AnimeListResponse:
    return await get_service(request).popular(
        page,
        base_url=base_url,
        include_adult=include_adult,
        title_language=title_language,
    )


@app.get(
    "/catalog/latest",
    response_model=AnimeListResponse,
    tags=["Catalog"],
    summary="Latest updates",
)
async def latest(
    request: Request,
    page: int = Query(1, ge=1),
    base_url: str | None = Query(
        None, description="Override the default AnimeKai domain."
    ),
    include_adult: bool = Query(settings.include_adult),
    title_language: TitleLanguage = Query(settings.title_language),
) -> AnimeListResponse:
    return await get_service(request).latest(
        page,
        base_url=base_url,
        include_adult=include_adult,
        title_language=title_language,
    )


@app.get(
    "/catalog/search",
    response_model=SearchResult,
    tags=["Catalog"],
    summary="Search anime",
)
async def search(
    request: Request,
    query: str = Query("", description="AnimeKai keyword search."),
    page: int = Query(1, ge=1),
    sort: SortOption = Query(SortOption.AUTO),
    genres: list[str] = Query(
        default_factory=list, description="Genre ids or labels from /filters."
    ),
    exclude_genres: list[str] = Query(
        default_factory=list, description="Genre ids or labels to exclude."
    ),
    statuses: list[str] = Query(
        default_factory=list, description="Status ids or labels from /filters."
    ),
    types: list[str] = Query(
        default_factory=list, description="Type ids or labels from /filters."
    ),
    seasons: list[str] = Query(
        default_factory=list, description="Season ids or labels from /filters."
    ),
    languages: list[str] = Query(
        default_factory=list, description="Language ids or labels from /filters."
    ),
    countries: list[str] = Query(
        default_factory=list, description="Country ids or labels from /filters."
    ),
    ratings: list[str] = Query(
        default_factory=list, description="Rating ids or labels from /filters."
    ),
    years: list[str] = Query(
        default_factory=list, description="Exact years or decade buckets like 1990s."
    ),
    base_url: str | None = Query(
        None, description="Override the default AnimeKai domain."
    ),
    include_adult: bool = Query(settings.include_adult),
    title_language: TitleLanguage = Query(settings.title_language),
) -> SearchResult:
    return await get_service(request).search(
        query=query,
        page=page,
        filters=SearchFilters(
            sort=sort,
            genres=genres,
            exclude_genres=exclude_genres,
            statuses=statuses,
            types=types,
            seasons=seasons,
            languages=languages,
            countries=countries,
            ratings=ratings,
            years=years,
        ),
        base_url=base_url,
        include_adult=include_adult,
        title_language=title_language,
    )


@app.get(
    "/anime/details",
    response_model=AnimeDetails,
    tags=["Anime"],
    summary="Anime details",
)
async def anime_details(
    request: Request,
    anime_path: str = Query(
        ..., description="Relative AnimeKai watch path, for example /watch/naruto."
    ),
    base_url: str | None = Query(
        None, description="Override the default AnimeKai domain."
    ),
    title_language: TitleLanguage = Query(settings.title_language),
) -> AnimeDetails:
    return await get_service(request).anime_details(
        anime_path,
        base_url=base_url,
        title_language=title_language,
    )


@app.get(
    "/anime/episodes",
    response_model=list[Episode],
    tags=["Anime"],
    summary="Episode listing",
)
async def anime_episodes(
    request: Request,
    anime_path: str = Query(
        ..., description="Relative AnimeKai watch path, for example /watch/naruto."
    ),
    base_url: str | None = Query(
        None, description="Override the default AnimeKai domain."
    ),
) -> list[Episode]:
    return await get_service(request).episodes(anime_path, base_url=base_url)


@app.get(
    "/videos",
    response_model=VideoListResponse,
    tags=["Streaming"],
    summary="Resolve playable streams",
)
async def videos(
    request: Request,
    watch_path: str = Query(
        ..., description="Relative watch path returned from /anime/episodes."
    ),
    episode_token: str = Query(
        ..., description="Episode token returned from /anime/episodes."
    ),
    base_url: str | None = Query(
        None, description="Override the default AnimeKai domain."
    ),
    enabled_types: list[VideoType] = Query(
        default=[
            VideoType.SUB,
            VideoType.DUB,
            VideoType.SOFTSUB,
        ],
        description="Which stream groups should be resolved.",
    ),
    preferred_quality: str = Query(
        settings.preferred_quality, description="Used only for result sorting."
    ),
    preferred_type_label: str = Query(
        settings.preferred_type_label, description="Used only for result sorting."
    ),
    preferred_server: str = Query(
        settings.preferred_server, description="Used only for result sorting."
    ),
) -> VideoListResponse:
    return await get_service(request).videos(
        watch_path=watch_path,
        episode_token=episode_token,
        base_url=base_url,
        enabled_types={item.value for item in enabled_types},
        preferred_quality=preferred_quality,
        preferred_type_label=preferred_type_label,
        preferred_server=preferred_server,
    )
