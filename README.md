# AnimeKai Scraper API

This repository now exposes the original AnimeKai scraping flow through a FastAPI service instead of the Kotlin/Tachiyomi source surface under [`Source/`](/home/spreadsheets600/Development/AnimeKai-API/Source).

## What it provides

- `GET /catalog/popular` for trending anime
- `GET /catalog/latest` for recently updated anime
- `GET /catalog/search` with the same filter groups used by the original scraper
- `GET /anime/details` for title metadata
- `GET /anime/episodes` for episode tokens and watch paths
- `GET /videos` for resolved MegaUp HLS streams and subtitle tracks
- built-in Swagger UI at `/docs`
- built-in ReDoc at `/redoc`

## Setup

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Run

```bash
.venv/bin/uvicorn app.main:app --reload
```

The service starts on `http://127.0.0.1:8000` by default.

## Environment variables

- `ANIMEKAI_BASE_URL`: default `https://anikai.to`
- `ANIMEKAI_INCLUDE_ADULT`: default `false`
- `ANIMEKAI_TITLE_LANGUAGE`: `en` or `romaji`
- `ANIMEKAI_ENABLED_TYPES`: comma-separated values from `sub,dub,softsub`
- `ANIMEKAI_PREFERRED_QUALITY`: default `1080`
- `ANIMEKAI_PREFERRED_TYPE`: default `Subtitled`
- `ANIMEKAI_PREFERRED_SERVER`: default `Server 1`
- `ANIMEKAI_USER_AGENT`: override the outgoing scraper user agent
- `ANIMEKAI_TIMEOUT_SECONDS`: request timeout for upstream calls

## Example flow

1. Search the catalog:

```bash
curl "http://127.0.0.1:8000/catalog/search?query=naruto"
```

2. Fetch the anime metadata:

```bash
curl "http://127.0.0.1:8000/anime/details?anime_path=/watch/naruto"
```

3. Fetch episodes:

```bash
curl "http://127.0.0.1:8000/anime/episodes?anime_path=/watch/naruto"
```

4. Resolve streams with the `watch_path` and `token` returned by the previous step:

```bash
curl "http://127.0.0.1:8000/videos?watch_path=/watch/naruto&episode_token=..."
```

## Filter discovery

Use `GET /filters` to inspect supported sort values, genre ids, ratings, and other filter categories. The search endpoint accepts either the raw source ids or the labels returned by `/filters`.

## Tests

```bash
.venv/bin/pytest
```
