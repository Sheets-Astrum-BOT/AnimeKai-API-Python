import json
from dataclasses import dataclass
from typing import Iterable
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from app.config import Settings
from app.constants import (
    DECODE_KAI_URL,
    DECODE_MEGA_URL,
    ENCODE_KAI_URL,
    SortOption,
    TitleLanguage,
    VideoType,
)
from app.filters import (
    COUNTRY_OPTIONS,
    GENRES,
    LANGUAGE_OPTIONS,
    RATING_OPTIONS,
    SEASON_OPTIONS,
    STATUS_OPTIONS,
    TYPE_OPTIONS,
    resolve_filter_values,
)
from app.models import (
    AnimeCard,
    AnimeDetails,
    AnimeListResponse,
    Episode,
    SearchAppliedFilters,
    SearchResult,
    SubtitleTrack,
    VideoListResponse,
    VideoStream,
)


class AnimeKaiError(Exception):
    """Raised when the upstream scraper flow fails."""


@dataclass(slots=True)
class SearchFilters:
    sort: SortOption = SortOption.AUTO
    genres: list[str] | None = None
    exclude_genres: list[str] | None = None
    statuses: list[str] | None = None
    types: list[str] | None = None
    seasons: list[str] | None = None
    languages: list[str] | None = None
    countries: list[str] | None = None
    ratings: list[str] | None = None
    years: list[str] | None = None

    def normalized(self) -> SearchAppliedFilters:
        return SearchAppliedFilters(
            sort=self.sort,
            genres=resolve_filter_values(self.genres or [], GENRES, "genre"),
            exclude_genres=resolve_filter_values(
                self.exclude_genres or [], GENRES, "genre"
            ),
            statuses=resolve_filter_values(
                self.statuses or [], STATUS_OPTIONS, "status"
            ),
            types=resolve_filter_values(self.types or [], TYPE_OPTIONS, "type"),
            seasons=resolve_filter_values(self.seasons or [], SEASON_OPTIONS, "season"),
            languages=resolve_filter_values(
                self.languages or [], LANGUAGE_OPTIONS, "language"
            ),
            countries=resolve_filter_values(
                self.countries or [], COUNTRY_OPTIONS, "country"
            ),
            ratings=resolve_filter_values(self.ratings or [], RATING_OPTIONS, "rating"),
            years=[str(year) for year in self.years or []],
        )


@dataclass(slots=True)
class StreamServer:
    source_type: str
    server_name: str
    stream_url: str


def normalize_mega_payload(payload: object) -> dict:
    if isinstance(payload, dict):
        return payload
    if isinstance(payload, str):
        loaded = json.loads(payload)
        if isinstance(loaded, dict):
            return loaded
    raise AnimeKaiError("Unexpected MegaUp decode payload format.")


def parse_anime_cards(
    html: str, title_language: TitleLanguage, include_adult: bool
) -> tuple[list[AnimeCard], bool]:
    soup = BeautifulSoup(html, "html.parser")
    cards: list[AnimeCard] = []

    for element in soup.select("div.aitem"):
        is_adult = element.select_one("div.tags div.adult") is not None
        if is_adult and not include_adult:
            continue

        anchor = element.select_one("a[href]")
        title_anchor = element.select_one("a.title")
        poster = element.select_one(".poster img")
        if anchor is None or title_anchor is None:
            continue

        english_title = title_anchor.get("title", "").strip()
        alt_title = title_anchor.get("data-jp", "").strip() or None
        cards.append(
            AnimeCard(
                title=english_title
                if title_language == TitleLanguage.ENGLISH
                else (alt_title or english_title),
                alt_title=alt_title
                if title_language == TitleLanguage.ENGLISH
                else english_title,
                path=anchor.get("href", "").strip(),
                thumbnail_url=poster.get("data-src") if poster else None,
                adult=is_adult,
            ),
        )

    has_next_page = soup.select_one("ul.pagination a[rel=next]") is not None
    return cards, has_next_page


def _detail_rows(soup: BeautifulSoup) -> list:
    return soup.select("div.detail > div > div")


def _find_detail_row(soup: BeautifulSoup, label: str):
    normalized_label = f"{label.lower()}:"
    for row in _detail_rows(soup):
        text = row.get_text(" ", strip=True).lower()
        if text.startswith(normalized_label):
            return row
    return None


def _extract_detail_values(soup: BeautifulSoup, label: str) -> list[str]:
    row = _find_detail_row(soup, label)
    if row is None:
        return []
    values = [
        node.get_text(strip=True)
        for node in row.select("span a, span > span")
        if node.get_text(strip=True)
    ]
    deduped: list[str] = []
    for value in values:
        if value not in deduped:
            deduped.append(value)
    return deduped


def _extract_detail_text(soup: BeautifulSoup, label: str) -> str | None:
    row = _find_detail_row(soup, label)
    if row is None:
        return None
    span = row.select_one("span")
    if span is not None:
        return span.get_text(" ", strip=True) or None
    text = row.get_text(" ", strip=True)
    return text.split(":", 1)[1].strip() if ":" in text else text or None


def parse_details(
    html: str, anime_path: str, title_language: TitleLanguage
) -> AnimeDetails:
    soup = BeautifulSoup(html, "html.parser")
    title_element = soup.select_one("h1.title")
    poster = soup.select_one(".poster img")
    description_node = soup.select_one("div.desc.text-expand")
    title = ""
    alt_title = None
    if title_element:
        english_title = title_element.get_text(strip=True)
        jp_title = title_element.get("data-jp", "").strip() or None
        title = (
            english_title
            if title_language == TitleLanguage.ENGLISH
            else (jp_title or english_title)
        )
        alt_title = (
            jp_title if title_language == TitleLanguage.ENGLISH else english_title
        )

    return AnimeDetails(
        path=anime_path,
        title=title,
        alt_title=alt_title,
        thumbnail_url=poster.get("src") if poster else None,
        description=description_node.get_text(strip=True) if description_node else None,
        genres=_extract_detail_values(soup, "Genres"),
        status=_extract_detail_text(soup, "Status"),
        studios=_extract_detail_values(soup, "Studios"),
        producers=_extract_detail_values(soup, "Producers"),
    )


def parse_episode_listing(html_fragment: str, watch_path: str) -> list[Episode]:
    soup = BeautifulSoup(html_fragment, "html.parser")
    episodes: list[Episode] = []
    for anchor in soup.select("div.eplist.titles ul.range li > a[num][slug][token]"):
        number_text = anchor.get("num", "0")
        episode_number = (
            float(number_text) if number_text.replace(".", "", 1).isdigit() else 0.0
        )
        title = None
        title_node = anchor.select_one("span[data-jp]")
        if title_node:
            title = title_node.get_text(strip=True) or None
        is_filler = "filler" in anchor.get("class", [])
        langs = anchor.get("langs", "")
        label_prefix = {
            "3": "Sub & Dub",
            "2": "Sub & Dub",
            "1": "Sub",
        }.get(langs)
        labels = [label_prefix] if label_prefix else []
        if is_filler:
            labels.append("Filler")
        episodes.append(
            Episode(
                number=episode_number,
                title=title,
                name=f"Episode {number_text}: {title}"
                if title
                else f"Episode {number_text}",
                labels=labels,
                token=anchor.get("token", "").strip(),
                watch_path=watch_path,
            ),
        )
    return list(reversed(episodes))


def build_search_params(
    query: str, page: int, filters: SearchAppliedFilters
) -> list[tuple[str, str]]:
    params: list[tuple[str, str]] = [("keyword", query), ("page", str(page))]

    sort = filters.sort
    if sort == SortOption.AUTO:
        sort = SortOption.MOST_RELEVANCE if query else SortOption.TRENDING
    params.append(("sort", sort.value))

    for value in filters.genres:
        params.append(("genre[]", value))
    for value in filters.exclude_genres:
        params.append(("genre[]", f"-{value}"))
    for value in filters.statuses:
        params.append(("status[]", value))
    for value in filters.types:
        params.append(("type[]", value))
    for value in filters.seasons:
        params.append(("season[]", value))
    for value in filters.languages:
        params.append(("language[]", value))
    for value in filters.countries:
        params.append(("country[]", value))
    for value in filters.ratings:
        params.append(("rating[]", value))
    for value in filters.years:
        params.append(("year[]", value))

    return params


def type_display_name(source_type: str) -> str:
    return {
        VideoType.SUB.value: "Subtitled",
        VideoType.DUB.value: "Dubbed",
        VideoType.SOFTSUB.value: "Softsubed",
    }.get(source_type, source_type.title())


def sort_videos(
    videos: Iterable[VideoStream],
    preferred_quality: str,
    preferred_type_label: str,
    preferred_server: str,
) -> list[VideoStream]:
    return sorted(
        videos,
        key=lambda item: (
            preferred_quality in item.quality,
            preferred_type_label in item.quality,
            preferred_server in item.quality,
        ),
        reverse=True,
    )


class AnimeKaiService:
    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.client = client

    async def _get_text(
        self,
        url: str,
        *,
        params: list[tuple[str, str]] | None = None,
        referer: str | None = None,
    ) -> str:
        headers = {"User-Agent": self.settings.user_agent}
        if referer:
            headers["Referer"] = referer
        response = await self.client.get(url, params=params, headers=headers)
        response.raise_for_status()
        return response.text

    async def _get_json_value(
        self,
        url: str,
        *,
        params: list[tuple[str, str]] | None = None,
        referer: str | None = None,
    ) -> str:
        payload = await self._get_text(url, params=params, referer=referer)
        return json.loads(payload)["result"]

    async def popular(
        self,
        page: int,
        *,
        base_url: str | None,
        include_adult: bool,
        title_language: TitleLanguage,
    ) -> AnimeListResponse:
        active_base = (base_url or self.settings.base_url).rstrip("/")
        source_url = f"{active_base}/browser"
        html = await self._get_text(
            source_url,
            params=[
                ("keyword", ""),
                ("sort", SortOption.TRENDING.value),
                ("page", str(page)),
            ],
        )
        items, has_next_page = parse_anime_cards(html, title_language, include_adult)
        return AnimeListResponse(
            page=page, has_next_page=has_next_page, source_url=source_url, items=items
        )

    async def latest(
        self,
        page: int,
        *,
        base_url: str | None,
        include_adult: bool,
        title_language: TitleLanguage,
    ) -> AnimeListResponse:
        active_base = (base_url or self.settings.base_url).rstrip("/")
        source_url = f"{active_base}/updates"
        html = await self._get_text(source_url, params=[("page", str(page))])
        items, has_next_page = parse_anime_cards(html, title_language, include_adult)
        return AnimeListResponse(
            page=page, has_next_page=has_next_page, source_url=source_url, items=items
        )

    async def search(
        self,
        query: str,
        page: int,
        filters: SearchFilters,
        *,
        base_url: str | None,
        include_adult: bool,
        title_language: TitleLanguage,
    ) -> SearchResult:
        active_base = (base_url or self.settings.base_url).rstrip("/")
        normalized = filters.normalized()
        params = build_search_params(query, page, normalized)
        source_url = f"{active_base}/browser"
        html = await self._get_text(source_url, params=params)
        items, has_next_page = parse_anime_cards(html, title_language, include_adult)
        return SearchResult(
            page=page,
            has_next_page=has_next_page,
            source_url=source_url,
            applied_filters=normalized,
            items=items,
        )

    async def anime_details(
        self, anime_path: str, *, base_url: str | None, title_language: TitleLanguage
    ) -> AnimeDetails:
        active_base = (base_url or self.settings.base_url).rstrip("/")
        html = await self._get_text(urljoin(active_base, anime_path))
        return parse_details(html, anime_path, title_language)

    async def episodes(self, anime_path: str, *, base_url: str | None) -> list[Episode]:
        active_base = (base_url or self.settings.base_url).rstrip("/")
        watch_url = urljoin(active_base, anime_path)
        html = await self._get_text(watch_url)
        soup = BeautifulSoup(html, "html.parser")
        rate_box = soup.select_one("div.rate-box")
        anime_id = rate_box.get("data-id", "").strip() if rate_box else ""
        if not anime_id:
            raise AnimeKaiError("animeID not found on the watch page.")

        token = await self._get_json_value(f"{ENCODE_KAI_URL}{anime_id}")
        fragment = await self._get_json_value(
            f"{active_base}/ajax/episodes/list",
            params=[("ani_id", anime_id), ("_", token)],
            referer=watch_url,
        )
        return parse_episode_listing(fragment, anime_path)

    async def videos(
        self,
        watch_path: str,
        episode_token: str,
        *,
        base_url: str | None,
        enabled_types: set[str],
        preferred_quality: str,
        preferred_type_label: str,
        preferred_server: str,
    ) -> VideoListResponse:
        active_base = (base_url or self.settings.base_url).rstrip("/")
        watch_url = urljoin(active_base, watch_path)
        stream_servers = await self._resolve_stream_servers(
            active_base=active_base,
            watch_url=watch_url,
            episode_token=episode_token,
            enabled_types=enabled_types,
        )

        videos: list[VideoStream] = []
        extraction_errors: list[str] = []
        for server in stream_servers:
            try:
                videos.extend(
                    await self._extract_megaup_videos(
                        server=server,
                        referer=active_base,
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                extraction_errors.append(
                    f"{server.source_type}/{server.server_name}: {exc}"
                )

        if not videos and extraction_errors:
            raise AnimeKaiError(
                "Unable to extract video streams from the resolved servers. "
                + " | ".join(extraction_errors[:3])
            )
        sorted_videos = sort_videos(
            videos, preferred_quality, preferred_type_label, preferred_server
        )
        return VideoListResponse(
            total=len(sorted_videos),
            preferred_quality=preferred_quality,
            preferred_type_label=preferred_type_label,
            preferred_server=preferred_server,
            items=sorted_videos,
        )

    async def _resolve_stream_servers(
        self,
        *,
        active_base: str,
        watch_url: str,
        episode_token: str,
        enabled_types: set[str],
    ) -> list[StreamServer]:
        secondary_token = await self._get_json_value(f"{ENCODE_KAI_URL}{episode_token}")
        fragment = await self._get_json_value(
            f"{active_base}/ajax/links/list",
            params=[("token", episode_token), ("_", secondary_token)],
            referer=watch_url,
        )

        soup = BeautifulSoup(fragment, "html.parser")
        results: list[StreamServer] = []
        for server_div in soup.select("div.server-items"):
            source_type = server_div.get("data-id", "").strip()
            if source_type not in enabled_types:
                continue

            for server_node in server_div.select("span.server[data-lid]"):
                server_name = server_node.get_text(strip=True)
                server_id = server_node.get("data-lid", "").strip()
                if not server_id:
                    continue
                stream_token = await self._get_json_value(
                    f"{ENCODE_KAI_URL}{server_id}"
                )
                encoded_link = await self._get_json_value(
                    f"{active_base}/ajax/links/view",
                    params=[("id", server_id), ("_", stream_token)],
                    referer=watch_url,
                )
                decrypted = await self._get_text(f"{DECODE_KAI_URL}{encoded_link}")
                results.append(
                    StreamServer(
                        source_type=source_type,
                        server_name=server_name,
                        stream_url=json.loads(decrypted)["result"]["url"],
                    ),
                )
        return results

    async def _extract_megaup_videos(
        self, server: StreamServer, referer: str
    ) -> list[VideoStream]:
        parsed = urlparse(server.stream_url)
        path_segments = [segment for segment in parsed.path.split("/") if segment]
        token = path_segments[-1].split("?")[0] if path_segments else ""
        if not token:
            raise AnimeKaiError(f"No MegaUp token found in {server.stream_url}.")

        mega_base_url = f"{parsed.scheme}://{parsed.netloc}"
        source_label = type_display_name(server.source_type)
        stream_headers = {"User-Agent": self.settings.user_agent, "Referer": referer}
        mega_token = await self._get_json_value(f"{mega_base_url}/media/{token}")
        post_response = await self.client.post(
            DECODE_MEGA_URL,
            json={"text": mega_token, "agent": self.settings.user_agent},
            headers={"User-Agent": self.settings.user_agent},
        )
        post_response.raise_for_status()
        mega_payload = normalize_mega_payload(post_response.json()["result"])

        sources = mega_payload.get("sources", [])
        tracks = mega_payload.get("tracks", [])
        master_playlist_url = None
        for source in sources:
            file_url = source.get("file")
            if (
                isinstance(file_url, str)
                and "list" in file_url
                and file_url.endswith(".m3u8")
            ):
                master_playlist_url = file_url
                break
        if master_playlist_url is None and sources:
            master_playlist_url = sources[0].get("file")
        if not master_playlist_url:
            return []

        subtitles = [
            SubtitleTrack(url=track["file"], label=track.get("label") or "Unknown")
            for track in sorted(
                tracks, key=lambda item: bool(item.get("default")), reverse=True
            )
            if track.get("kind") == "captions"
            and str(track.get("file", "")).endswith(".vtt")
        ]

        playlist_response = await self.client.get(
            master_playlist_url,
            headers=stream_headers,
        )
        playlist_response.raise_for_status()
        playlist_content = playlist_response.text
        if "#EXT-X-STREAM-INF" not in playlist_content:
            return [
                VideoStream(
                    quality=f"{source_label} | {server.server_name} | Unknown quality",
                    url=master_playlist_url,
                    headers=stream_headers,
                    subtitles=subtitles,
                    source_type=server.source_type,
                    source_type_label=source_label,
                    server_name=server.server_name,
                ),
            ]

        results: list[VideoStream] = []
        lines = playlist_content.splitlines()
        for index, line in enumerate(lines):
            if not line.startswith("#EXT-X-STREAM-INF"):
                continue

            height = None
            codecs = None
            for part in line.split(","):
                if "RESOLUTION=" in part:
                    resolution = part.split("RESOLUTION=", 1)[1]
                    if "x" in resolution:
                        height = resolution.split("x", 1)[1]
                if "CODECS=" in part:
                    codecs = part.split("CODECS=", 1)[1].strip('"')

            variant_url = lines[index + 1].strip() if index + 1 < len(lines) else ""
            if not variant_url:
                continue
            absolute_variant_url = (
                variant_url
                if variant_url.startswith("http")
                else urljoin(master_playlist_url, variant_url)
            )
            quality = f"{height}p" if height else "Unknown"
            if codecs:
                quality = f"{quality} [{codecs}]"
            results.append(
                VideoStream(
                    quality=f"{source_label} | {server.server_name} | {quality}",
                    url=absolute_variant_url,
                    headers=stream_headers,
                    subtitles=subtitles,
                    source_type=server.source_type,
                    source_type_label=source_label,
                    server_name=server.server_name,
                ),
            )
        return results
