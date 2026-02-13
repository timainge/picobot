"""Firecrawl tools: scrape and search via Firecrawl API."""

import json
import os
from typing import Any

from picobot.agent.tools.base import Tool


def _get_client(api_key: str):
    """Lazy-import and create AsyncFirecrawl client."""
    from firecrawl import AsyncFirecrawl
    return AsyncFirecrawl(api_key=api_key)


class FirecrawlScrapeTool(Tool):
    """Scrape a URL and return clean markdown content via Firecrawl."""

    name = "firecrawl_scrape"
    description = "Scrape a URL and extract clean markdown content. Better than web_fetch for JS-heavy sites."
    parameters = {
        "type": "object",
        "properties": {
            "url": {"type": "string", "description": "URL to scrape"},
            "formats": {
                "type": "array",
                "items": {"type": "string", "enum": ["markdown", "html", "links"]},
                "description": "Output formats (default: markdown)",
            },
        },
        "required": ["url"],
    }

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("FIRECRAWL_API_KEY", "")

    async def execute(self, url: str, formats: list[str] | None = None, **kwargs: Any) -> str:
        if not self.api_key:
            return "Error: Firecrawl API key not configured"

        try:
            client = _get_client(self.api_key)
            result = await client.scrape(url, formats=formats or ["markdown"])

            markdown = result.get("markdown", "")
            metadata = result.get("metadata", {})

            output = {
                "url": url,
                "title": metadata.get("title", ""),
                "length": len(markdown),
                "markdown": markdown[:50000] if len(markdown) > 50000 else markdown,
                "truncated": len(markdown) > 50000,
            }
            return json.dumps(output)
        except Exception as e:
            return json.dumps({"error": str(e), "url": url})


class FirecrawlSearchTool(Tool):
    """Search the web using Firecrawl with optional content scraping."""

    name = "firecrawl_search"
    description = "Search the web via Firecrawl. Can also scrape result pages. Prefer web_search (Brave) for fast lookups; use this when you need content from results."
    parameters = {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "Search query"},
            "limit": {
                "type": "integer",
                "description": "Max results (1-10)",
                "minimum": 1,
                "maximum": 10,
            },
            "scrapeResults": {
                "type": "boolean",
                "description": "Also scrape markdown from result pages (slower)",
            },
        },
        "required": ["query"],
    }

    def __init__(self, api_key: str | None = None):
        self.api_key = api_key or os.environ.get("FIRECRAWL_API_KEY", "")

    async def execute(self, query: str, limit: int = 5, scrapeResults: bool = False, **kwargs: Any) -> str:
        if not self.api_key:
            return "Error: Firecrawl API key not configured"

        try:
            client = _get_client(self.api_key)
            scrape_options = {"formats": ["markdown"]} if scrapeResults else None
            results = await client.search(query, limit=limit, scrape_options=scrape_options)

            items = results.get("data", [])
            if not items:
                return f"No results for: {query}"

            lines = [f"Results for: {query}\n"]
            for i, item in enumerate(items[:limit], 1):
                title = item.get("title", item.get("metadata", {}).get("title", ""))
                url = item.get("url", "")
                desc = item.get("description", "")
                lines.append(f"{i}. {title}\n   {url}")
                if desc:
                    lines.append(f"   {desc}")
                if scrapeResults and item.get("markdown"):
                    md = item["markdown"]
                    if len(md) > 2000:
                        md = md[:2000] + "..."
                    lines.append(f"   ---\n{md}")

            return "\n".join(lines)
        except Exception as e:
            return f"Error: {e}"
