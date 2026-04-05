from enum import Enum


class TitleLanguage(str, Enum):
    ENGLISH = "en"
    ROMAJI = "romaji"


class SortOption(str, Enum):
    AUTO = "auto"
    MOST_RELEVANCE = "most_relevance"
    UPDATED_DATE = "updated_date"
    RELEASE_DATE = "release_date"
    END_DATE = "end_date"
    TRENDING = "trending"
    TITLE_AZ = "title_az"
    AVG_SCORE = "avg_score"
    MAL_SCORE = "mal_score"
    TOTAL_VIEWS = "total_views"
    TOTAL_BOOKMARKS = "total_bookmarks"
    TOTAL_EPISODES = "total_episodes"


class VideoType(str, Enum):
    SUB = "sub"
    DUB = "dub"
    SOFTSUB = "softsub"


BASE_URLS = [
    "https://anikai.to",
    "https://animekai.to",
    "https://animekai.fi",
    "https://animekai.fo",
    "https://animekai.gs",
    "https://animekai.la",
    "https://animekai.bz",
]

DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
)

ENCODE_KAI_URL = "https://enc-dec.app/api/enc-kai?text="
DECODE_KAI_URL = "https://enc-dec.app/api/dec-kai?text="
DECODE_MEGA_URL = "https://enc-dec.app/api/dec-mega"
