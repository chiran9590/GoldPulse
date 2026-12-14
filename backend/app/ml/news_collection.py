import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path

from app.services.news_service import get_news

BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUT_FILE = BASE_DIR / "data" / "news_articles.json"


async def collect_news():
    result = await get_news(category="all", limit=75)

    if result["status"] == "unavailable":
        raise RuntimeError("News collection returned no available articles")

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    payload = {
        "status": result["status"],
        "fetched_at": result["fetched_at"],
        "count": result["count"],
        "sources": result["sources"],
        "errors": result["errors"],
        "articles": result["articles"],
    }

    temporary_file = OUTPUT_FILE.with_suffix(".tmp")

    with open(temporary_file, "w") as file:
        json.dump(payload, file, indent=2, ensure_ascii=False)

    temporary_file.replace(OUTPUT_FILE)

    print("News collection completed")
    print("Articles:", result["count"])
    print("Sources:", result["sources"])
    print("Saved:", OUTPUT_FILE)

    return payload


def main():
    return asyncio.run(collect_news())


if __name__ == "__main__":
    main()
