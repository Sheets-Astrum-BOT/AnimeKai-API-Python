from dataclasses import dataclass
from typing import Iterable


def _slug(value: str) -> str:
    return (
        value.strip()
        .lower()
        .replace("&", "and")
        .replace("+", "plus")
        .replace("/", " ")
        .replace("_", " ")
        .replace("-", " ")
    )


@dataclass(frozen=True, slots=True)
class FilterOption:
    id: str
    label: str

    @property
    def aliases(self) -> set[str]:
        return {self.id.lower(), _slug(self.label), _slug(self.id)}


GENRES = [
    FilterOption("47", "Action"),
    FilterOption("1", "Adventure"),
    FilterOption("235", "Avant Garde"),
    FilterOption("184", "Boys Love"),
    FilterOption("7", "Comedy"),
    FilterOption("127", "Demons"),
    FilterOption("66", "Drama"),
    FilterOption("8", "Ecchi"),
    FilterOption("34", "Fantasy"),
    FilterOption("926", "Girls Love"),
    FilterOption("436", "Gourmet"),
    FilterOption("196", "Harem"),
    FilterOption("421", "Horror"),
    FilterOption("77", "Isekai"),
    FilterOption("225", "Iyashikei"),
    FilterOption("555", "Josei"),
    FilterOption("35", "Kids"),
    FilterOption("78", "Magic"),
    FilterOption("857", "Mahou Shoujo"),
    FilterOption("92", "Martial Arts"),
    FilterOption("219", "Mecha"),
    FilterOption("134", "Military"),
    FilterOption("27", "Music"),
    FilterOption("48", "Mystery"),
    FilterOption("356", "Parody"),
    FilterOption("240", "Psychological"),
    FilterOption("798", "Reverse Harem"),
    FilterOption("145", "Romance"),
    FilterOption("9", "School"),
    FilterOption("36", "Sci-Fi"),
    FilterOption("189", "Seinen"),
    FilterOption("183", "Shoujo"),
    FilterOption("37", "Shounen"),
    FilterOption("125", "Slice of Life"),
    FilterOption("220", "Space"),
    FilterOption("10", "Sports"),
    FilterOption("350", "Super Power"),
    FilterOption("49", "Supernatural"),
    FilterOption("322", "Suspense"),
    FilterOption("241", "Thriller"),
    FilterOption("126", "Vampire"),
]

STATUS_OPTIONS = [
    FilterOption("info", "Not Aired Yet"),
    FilterOption("releasing", "Releasing"),
    FilterOption("completed", "Completed"),
]

TYPE_OPTIONS = [
    FilterOption("movie", "Movie"),
    FilterOption("tv", "TV"),
    FilterOption("ova", "OVA"),
    FilterOption("ona", "ONA"),
    FilterOption("special", "Special"),
    FilterOption("music", "Music"),
]

SEASON_OPTIONS = [
    FilterOption("fall", "Fall"),
    FilterOption("summer", "Summer"),
    FilterOption("spring", "Spring"),
    FilterOption("winter", "Winter"),
    FilterOption("unknown", "Unknown"),
]

LANGUAGE_OPTIONS = [
    FilterOption("sub", "Hard Sub"),
    FilterOption("softsub", "Soft Sub"),
    FilterOption("dub", "Dub"),
    FilterOption("subdub", "Sub & Dub"),
]

COUNTRY_OPTIONS = [
    FilterOption("11", "Japan"),
    FilterOption("2", "China"),
]

RATING_OPTIONS = [
    FilterOption("g", "G - All Ages"),
    FilterOption("pg", "PG - Children"),
    FilterOption("pg_13", "PG 13 - Teens 13 or older"),
    FilterOption("r", "R-17+, Violence & Profanity"),
    FilterOption("r%2B", "R+ - Profanity & Mild Nudity"),
    FilterOption("rx", "Rx - Hentai"),
]


def resolve_filter_values(
    values: Iterable[str], options: list[FilterOption], category: str
) -> list[str]:
    if not values:
        return []

    lookup: dict[str, str] = {}
    for option in options:
        for alias in option.aliases:
            lookup[alias] = option.id

    resolved: list[str] = []
    for value in values:
        key = _slug(value)
        option_id = lookup.get(key) or lookup.get(value.lower()) or value
        if option_id not in resolved:
            resolved.append(option_id)

    invalid = [
        value for value in resolved if value not in {option.id for option in options}
    ]
    if invalid:
        raise ValueError(
            f"Invalid {category} value(s): {', '.join(invalid)}. "
            f"Use the ids or labels from /filters."
        )

    return resolved
