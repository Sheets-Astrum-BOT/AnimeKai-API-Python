from contextlib import contextmanager

import httpx
import pytest

from app.constants import SortOption, TitleLanguage
from app.main import app
from app.models import VideoStream
from app.service import (
    AnimeKaiError,
    SearchFilters,
    build_search_params,
    normalize_mega_payload,
    parse_anime_cards,
    parse_details,
    parse_episode_listing,
    sort_videos,
)

pytestmark = pytest.mark.anyio


@contextmanager
def override_service(fake_service: object):
    original_service = getattr(app.state, "service", None)
    app.state.service = fake_service
    try:
        yield
    finally:
        if original_service is None:
            delattr(app.state, "service")
        else:
            app.state.service = original_service


def test_build_search_params_switches_auto_sort_for_non_empty_queries() -> None:
    params = build_search_params(
        query="naruto",
        page=2,
        filters=SearchFilters(sort=SortOption.AUTO).normalized(),
    )
    assert ("sort", "most_relevance") in params
    assert ("page", "2") in params


def test_parse_anime_cards_skips_adult_entries_when_disabled() -> None:
    html = """
    <div class="aitem">
      <a href="/watch/keep-me"></a>
      <a class="title" title="Keep Me" data-jp="Keep Me JP"></a>
      <div class="poster"><img data-src="https://image/1.jpg" /></div>
    </div>
    <div class="aitem">
      <a href="/watch/skip-me"></a>
      <a class="title" title="Skip Me" data-jp="Skip Me JP"></a>
      <div class="poster"><img data-src="https://image/2.jpg" /></div>
      <div class="tags"><div class="adult">18+</div></div>
    </div>
    <ul class="pagination"><a rel="next" href="/browser?page=2"></a></ul>
    """
    items, has_next_page = parse_anime_cards(
        html, TitleLanguage.ENGLISH, include_adult=False
    )
    assert has_next_page is True
    assert [item.path for item in items] == ["/watch/keep-me"]


def test_parse_episode_listing_extracts_tokens_and_labels() -> None:
    html_fragment = """
    <div class="eplist titles">
      <ul class="range">
        <li><a num="1" slug="ep-1" token="abc" langs="1"><span data-jp="Pilot">Pilot</span></a></li>
        <li><a class="filler" num="2" slug="ep-2" token="def" langs="3"><span data-jp="Filler">Filler</span></a></li>
      </ul>
    </div>
    """
    episodes = parse_episode_listing(html_fragment, "/watch/sample")
    assert episodes[0].token == "def"
    assert episodes[0].labels == ["Sub & Dub", "Filler"]
    assert episodes[1].token == "abc"


def test_sort_videos_prioritizes_preferred_quality_type_and_server() -> None:
    items = [
        VideoStream(
            quality="Dubbed | Server 2 | 720p",
            url="https://stream/720.m3u8",
            headers={},
            subtitles=[],
            source_type="dub",
            source_type_label="Dubbed",
            server_name="Server 2",
        ),
        VideoStream(
            quality="Subtitled | Server 1 | 1080p",
            url="https://stream/1080.m3u8",
            headers={},
            subtitles=[],
            source_type="sub",
            source_type_label="Subtitled",
            server_name="Server 1",
        ),
    ]
    sorted_items = sort_videos(items, "1080", "Subtitled", "Server 1")
    assert sorted_items[0].url == "https://stream/1080.m3u8"


def test_normalize_mega_payload_accepts_dict_and_json_string() -> None:
    payload = {"sources": [{"file": "https://cdn/master.m3u8"}], "tracks": []}
    assert normalize_mega_payload(payload) == payload
    assert (
        normalize_mega_payload(
            '{"sources":[{"file":"https://cdn/master.m3u8"}],"tracks":[]}'
        )
        == payload
    )


def test_parse_details_reads_exact_labeled_rows() -> None:
    html = """
    <h1 class="title" data-jp="NARUTO">Naruto</h1>
    <div class="poster"><img src="https://image/naruto.jpg" /></div>
    <div class="desc text-expand">A ninja story.</div>
    <div class="detail">
      <div>
        <div>Country: <span><a href="/countries/japan">Japan</a></span></div>
        <div>Genres: <span><a href="/genres/action">Action</a>, <a href="/genres/comedy">Comedy</a></span></div>
        <div>Premiered: <span><a href="/browser?season=fall&year=2002">Fall 2002</a></span></div>
      </div>
      <div>
        <div>Status: <span>Completed</span></div>
        <div>Studios: <span><a href="/studios/pierrot"><span>Studio Pierrot</span></a></span></div>
        <div>Producers: <span><a href="/producers/aniplex"><span>Aniplex</span></a>, <a href="/producers/tv-tokyo"><span>TV Tokyo</span></a></span></div>
      </div>
    </div>
    """
    details = parse_details(html, "/watch/naruto-9r5k", TitleLanguage.ENGLISH)
    assert details.title == "Naruto"
    assert details.alt_title == "NARUTO"
    assert details.genres == ["Action", "Comedy"]
    assert details.status == "Completed"
    assert details.studios == ["Studio Pierrot"]
    assert details.producers == ["Aniplex", "TV Tokyo"]


async def _request(path: str) -> httpx.Response:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        return await client.get(path)


async def test_popular_route_returns_502_for_scraper_errors() -> None:
    class FailingService:
        async def popular(self, *args, **kwargs):
            raise AnimeKaiError("upstream broke")

    with override_service(FailingService()):
        response = await _request("/catalog/popular")

    assert response.status_code == 502
    assert response.json() == {"detail": "upstream broke"}


async def test_search_route_returns_422_for_value_errors() -> None:
    class FailingService:
        async def search(self, *args, **kwargs):
            raise ValueError("bad filter")

    with override_service(FailingService()):
        response = await _request("/catalog/search")

    assert response.status_code == 422
    assert response.json() == {"detail": "bad filter"}


async def test_latest_route_returns_502_for_http_status_errors() -> None:
    request = httpx.Request("GET", "https://example.test/latest")
    response = httpx.Response(503, request=request)

    class FailingService:
        async def latest(self, *args, **kwargs):
            raise httpx.HTTPStatusError("boom", request=request, response=response)

    with override_service(FailingService()):
        latest_response = await _request("/catalog/latest")

    assert latest_response.status_code == 502
    assert latest_response.json() == {
        "detail": "Upstream request failed with status 503."
    }
