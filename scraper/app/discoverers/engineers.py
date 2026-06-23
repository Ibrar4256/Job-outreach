"""Discover engineers via publicly indexed LinkedIn profile URLs.

NO LinkedIn login. NO scraping linkedin.com. NO automated LinkedIn actions.
Only search-engine / Google CSE queries for already-public profile links.
"""

import asyncio
import os

from app.discoverers.public_search import (
    search_bing,
    search_duckduckgo,
    search_google_cse,
)
from app.models import Contact

SOURCE_PRIORITY = {
    "google_cse": 0,
    "bing": 1,
    "duckduckgo": 2,
}


def _slug_name(url: str) -> str:
    slug = url.rsplit("/", 1)[-1]
    return slug.replace("-", " ").title()


async def discover_engineer_contacts(
    company_name: str,
    linkedin_company: str | None,
    search_term: str,
    limit: int,
) -> tuple[list[Contact], list[str]]:
    warnings: list[str] = []

    if not os.getenv("GOOGLE_CSE_API_KEY") or not os.getenv("GOOGLE_CSE_ID"):
        warnings.append(
            "For best engineer results, set GOOGLE_CSE_API_KEY + GOOGLE_CSE_ID "
            "(free tier: 100 searches/day). Create a Custom Search Engine for "
            "site:linkedin.com/in/* — see https://github.com/RipFran/linkedinHunter"
        )

    cse_hits, bing_hits, ddg_hits = await asyncio.gather(
        search_google_cse(company_name, search_term, limit),
        search_bing(company_name, search_term, limit),
        search_duckduckgo(company_name, search_term, limit),
    )

    merged: dict[str, dict] = {}
    for item in cse_hits + bing_hits + ddg_hits:
        linkedin = item.get("linkedin")
        if not linkedin:
            continue

        existing = merged.get(linkedin)
        if existing is None:
            merged[linkedin] = dict(item)
            continue

        if SOURCE_PRIORITY.get(item["source"], 9) < SOURCE_PRIORITY.get(existing["source"], 9):
            merged[linkedin] = {
                **item,
                "title": item.get("title") or existing.get("title"),
                "name": item.get("name") or existing.get("name"),
            }
        else:
            if not existing.get("title") and item.get("title"):
                existing["title"] = item["title"]
            if (
                not existing.get("name")
                or existing.get("name") == _slug_name(linkedin)
            ) and item.get("name"):
                existing["name"] = item["name"]

    ordered = sorted(
        merged.values(),
        key=lambda x: (SOURCE_PRIORITY.get(x["source"], 9), x.get("name") or ""),
    )

    contacts: list[Contact] = []
    for item in ordered[:limit]:
        contacts.append(
            Contact(
                name=item.get("name"),
                email=None,
                title=item.get("title"),
                linkedin=item["linkedin"],
                company=company_name,
                source=item["source"],
            )
        )

    if not contacts:
        warnings.append(
            f"No public LinkedIn profiles found for {company_name}. "
            "Add GOOGLE_CSE credentials or add contacts manually to your sheet."
        )

    return contacts, warnings
