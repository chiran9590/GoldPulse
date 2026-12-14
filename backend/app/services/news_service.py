
import asyncio
import html
import re
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlparse
import xml.etree.ElementTree as ET

import httpx

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
FED_RSS_URL = "https://www.federalreserve.gov/feeds/press_monetary.xml"
ECB_RSS_URL = "https://www.ecb.europa.eu/rss/press.html"
BOE_RSS_URL = "https://www.bankofengland.co.uk/rss/news"

ENABLE_GDELT = False
CACHE_SECONDS = 300
GDELT_MIN_INTERVAL = 5
FAILURE_BACKOFF_SECONDS = 900

_cache = {
    "gdelt_articles": [],
    "rss_articles": [],
    "gdelt_time": 0.0,
    "rss_time": 0.0,
    "last_gdelt_request": 0.0,
    "gdelt_retry_after": 0.0,
    "gdelt_error": None,
    "rss_retry_after": 0.0,
    "rss_error": None,
}

_cache_lock = asyncio.Lock()


class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def get_text(self):
        return " ".join(self.parts).strip()


def clean_text(value):
    if not value:
        return ""

    parser = TextExtractor()
    parser.feed(html.unescape(str(value)))
    return re.sub(r"\s+", " ", parser.get_text()).strip()


def classify_article(title, summary=""):
    text = f"{title} {summary}".lower()

    gold_terms = [
        "gold price", "gold prices", "bullion", "precious metal",
        "precious metals", "xau", "spot gold", "gold futures",
        "gold market", "gold rises", "gold falls", "gold rally",
    ]

    dollar_terms = [
        "dxy", "us dollar", "u.s. dollar", "dollar index",
        "usd", "greenback", "currency market",
    ]

    central_bank_terms = [
        "federal reserve", "fomc", "interest rate",
        "monetary policy", "central bank", "treasury yield",
        "treasury yields", "bond yield", "bond yields",
    ]

    inflation_terms = [
        "inflation", "consumer price index", "cpi",
        "producer price index", "pce price",
    ]

    employment_terms = [
        "employment", "unemployment", "nonfarm payroll",
        "jobs report", "labor market", "labour market",
    ]

    if any(term in text for term in gold_terms):
        return "gold"

    if any(term in text for term in dollar_terms):
        return "dollar"

    if any(term in text for term in central_bank_terms):
        return "central_bank"

    if any(term in text for term in inflation_terms):
        return "inflation"

    if any(term in text for term in employment_terms):
        return "employment"

    return "other"


def valid_url(value):
    if not value:
        return ""

    parsed = urlparse(value)
    return value if parsed.scheme in ("http", "https") else ""


def parse_gdelt_date(value):
    if not value:
        return None

    try:
        return datetime.strptime(
            value, "%Y%m%dT%H%M%SZ"
        ).replace(tzinfo=timezone.utc).isoformat()
    except ValueError:
        return None


def parse_rss_date(value):
    if not value:
        return None

    try:
        date = parsedate_to_datetime(value)

        if date.tzinfo is None:
            date = date.replace(tzinfo=timezone.utc)

        return date.astimezone(timezone.utc).isoformat()

    except (TypeError, ValueError):
        return None


async def fetch_gdelt(client):
    params = {
        "query": (
            '("gold price" OR bullion OR "precious metals" OR XAU '
            'OR DXY OR "US dollar" OR "Federal Reserve" '
            'OR inflation OR "interest rates" OR "Treasury yields" '
            'OR "nonfarm payrolls")'
        ),
        "mode": "ArtList",
        "format": "json",
        "maxrecords": 50,
        "timespan": "7d",
        "sort": "DateDesc",
    }

    response = await client.get(GDELT_URL, params=params)
    response.raise_for_status()

    data = response.json()
    articles = []

    for item in data.get("articles", []):
        title = clean_text(item.get("title"))
        url = valid_url(item.get("url"))

        if not title or not url:
            continue

        category = classify_article(title)

        if category == "other":
            continue

        articles.append({
            "id": url,
            "title": title,
            "summary": "",
            "url": url,
            "source": item.get("domain") or "GDELT",
            "image": valid_url(item.get("socialimage")),
            "published_at": parse_gdelt_date(item.get("seendate")),
            "category": category,
            "provider": "GDELT",
        })

    return articles


async def fetch_federal_reserve(client):
    response = await client.get(FED_RSS_URL)
    response.raise_for_status()

    root = ET.fromstring(response.content)
    articles = []

    for item in root.findall(".//item"):
        title = clean_text(item.findtext("title"))
        url = valid_url(item.findtext("link"))
        description = clean_text(item.findtext("description"))
        published = parse_rss_date(item.findtext("pubDate"))

        if not title or not url:
            continue

        category = classify_article(title, description)
        if category == "other":
            category = "central_bank"

        articles.append({
            "id": url,
            "title": title,
            "summary": description,
            "url": url,
            "source": "Federal Reserve",
            "image": "",
            "published_at": published,
            "category": category,
            "provider": "Federal Reserve RSS",
        })

    return articles


async def fetch_ecb(client):
    response = await client.get(ECB_RSS_URL)
    response.raise_for_status()

    root = ET.fromstring(response.content)
    articles = []

    for item in root.findall(".//item"):
        title = clean_text(item.findtext("title"))
        url = valid_url(item.findtext("link"))
        description = clean_text(item.findtext("description"))
        published = parse_rss_date(item.findtext("pubDate"))

        if not title or not url:
            continue

        category = classify_article(title, description)
        if category == "other":
            category = "central_bank"

        articles.append({
            "id": url,
            "title": title,
            "summary": description,
            "url": url,
            "source": "European Central Bank",
            "image": "",
            "published_at": published,
            "category": category,
            "provider": "ECB RSS",
        })

    return articles


async def fetch_boe(client):
    response = await client.get(BOE_RSS_URL)
    response.raise_for_status()

    root = ET.fromstring(response.content)
    articles = []

    for item in root.findall(".//item"):
        title = clean_text(item.findtext("title"))
        url = valid_url(item.findtext("link"))
        description = clean_text(item.findtext("description"))
        published = parse_rss_date(item.findtext("pubDate"))

        if not title or not url:
            continue

        category = classify_article(title, description)
        if category == "other":
            category = "central_bank"

        articles.append({
            "id": url,
            "title": title,
            "summary": description,
            "url": url,
            "source": "Bank of England",
            "image": "",
            "published_at": published,
            "category": category,
            "provider": "BOE RSS",
        })

    return articles


async def update_gdelt(client, now):
    if now < _cache["gdelt_retry_after"]:
        return

    elapsed = now - _cache["last_gdelt_request"]

    if elapsed < GDELT_MIN_INTERVAL:
        await asyncio.sleep(GDELT_MIN_INTERVAL - elapsed)

    _cache["last_gdelt_request"] = time.monotonic()

    try:
        articles = await fetch_gdelt(client)

        _cache["gdelt_articles"] = articles
        _cache["gdelt_time"] = time.monotonic()
        _cache["gdelt_error"] = None
        _cache["gdelt_retry_after"] = 0.0

    except Exception as error:
        _cache["gdelt_error"] = str(error)
        _cache["gdelt_retry_after"] = (
            time.monotonic() + FAILURE_BACKOFF_SECONDS
        )


async def update_rss(client, now):
    if now < _cache["rss_retry_after"]:
        return

    try:
        results = await asyncio.gather(
            fetch_federal_reserve(client),
            fetch_ecb(client),
            fetch_boe(client),
            return_exceptions=True,
        )

        articles = []

        for result in results:
            if isinstance(result, Exception):
                continue
            articles.extend(result)

        _cache["rss_articles"] = articles
        _cache["rss_time"] = time.monotonic()
        _cache["rss_error"] = None
        _cache["rss_retry_after"] = 0.0

    except Exception as error:
        _cache["rss_error"] = str(error)
        _cache["rss_retry_after"] = (
            time.monotonic() + FAILURE_BACKOFF_SECONDS
        )


async def get_news(category="all", limit=40):
    async with _cache_lock:
        now = time.monotonic()

        async with httpx.AsyncClient(
            timeout=20,
            headers={"User-Agent": "GoldPulse/1.0"},
            follow_redirects=True,
        ) as client:

            if ENABLE_GDELT and now - _cache["gdelt_time"] >= CACHE_SECONDS:
                await update_gdelt(client, now)

            if now - _cache["rss_time"] >= CACHE_SECONDS:
                await update_rss(client, now)

        articles = (
            _cache["gdelt_articles"] + _cache["rss_articles"]
        )

        unique = {}

        for article in articles:
            unique[article["url"]] = article

        articles = sorted(
            unique.values(),
            key=lambda item: item["published_at"] or "",
            reverse=True,
        )

        errors = []

        if _cache["gdelt_error"]:
            errors.append({
                "source": "GDELT",
                "message": _cache["gdelt_error"],
            })

        if _cache["rss_error"]:
            errors.append({
                "source": "RSS Feeds",
                "message": _cache["rss_error"],
            })

        if category != "all":
            articles = [
                article for article in articles
                if article["category"] == category
            ]

        sources = ["Federal Reserve RSS", "ECB RSS", "BOE RSS"]
        if ENABLE_GDELT:
            sources.insert(0, "GDELT")

        return {
            "status": "available" if articles else "unavailable",
            "count": min(len(articles), limit),
            "category": category,
            "articles": articles[:limit],
            "sources": sources,
            "cached_for_seconds": CACHE_SECONDS,
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "errors": errors,
        }
