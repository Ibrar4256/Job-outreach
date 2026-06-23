"""Find publicly indexed LinkedIn profile URLs via search engines.

Does NOT log into LinkedIn or scrape linkedin.com directly.
Only reads search-engine results for URLs already indexed by Google/Bing/DuckDuckGo.
Inspired by: https://github.com/RipFran/linkedinHunter
"""

import os
import re
from urllib.parse import quote_plus

import httpx

LINKEDIN_PROFILE_RE = re.compile(
    r"https?://(?:[\w-]+\.)?linkedin\.com/in/[a-zA-Z0-9\-_%]+/?",
    re.IGNORECASE,
)

# Strip tracking params and normalize
SKIP_SLUGS = frozenset(
    {
        "in",
        "pub",
        "company",
        "jobs",
        "feed",
        "login",
        "signup",
    }
)

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _normalize_profile_url(url: str) -> str | None:
    url = url.split("?")[0].split("#")[0].rstrip("/")
    slug = url.rsplit("/", 1)[-1].lower()
    if not slug or slug in SKIP_SLUGS or len(slug) < 2:
        return None
    return url


def _name_from_slug(url: str) -> str:
    slug = url.rsplit("/", 1)[-1]
    slug = re.sub(r"[-_]?\d{3,}$", "", slug)
    return slug.replace("-", " ").replace("_", " ").title()


def _parse_snippet_for_title(snippet: str, company_name: str) -> str | None:
    """Extract job title from search snippet when present."""
    if not snippet:
        return None
    # Common patterns: "Jane Doe - Staff Engineer at Stripe" or "Staff Engineer · Stripe"
    at_company = re.search(
        rf"(.+?)\s+(?:at|@|\·|\|)\s+{re.escape(company_name)}",
        snippet,
        re.IGNORECASE,
    )
    if at_company:
        title = at_company.group(1).strip(" -–|·")
        # Remove name prefix if duplicated
        if " - " in title:
            title = title.split(" - ", 1)[-1].strip()
        if len(title) > 3:
            return title[:120]
    return None


def _collect_from_html(html: str, company_name: str, source: str, limit: int) -> list[dict]:
    results: list[dict] = []
    seen: set[str] = set()

    for match in LINKEDIN_PROFILE_RE.findall(html):
        profile = _normalize_profile_url(match)
        if not profile or profile in seen:
            continue
        seen.add(profile)

        # Try to find nearby snippet text in HTML (rough heuristic)
        idx = html.find(match)
        snippet = html[max(0, idx - 200) : idx + 300]
        snippet_clean = re.sub(r"<[^>]+>", " ", snippet)
        snippet_clean = re.sub(r"\s+", " ", snippet_clean).strip()

        title = _parse_snippet_for_title(snippet_clean, company_name)
        results.append(
            {
                "name": _name_from_slug(profile),
                "linkedin": profile,
                "title": title,
                "source": source,
            }
        )
        if len(results) >= limit:
            break

    return results


async def search_google_cse(
    company_name: str,
    search_term: str,
    limit: int,
) -> list[dict]:
    api_key = os.getenv("GOOGLE_CSE_API_KEY", "").strip()
    cse_id = os.getenv("GOOGLE_CSE_ID", "").strip()
    if not api_key or not cse_id:
        return []

    query = f'site:linkedin.com/in "{company_name}" {search_term}'
    url = "https://www.googleapis.com/customsearch/v1"
    params = {
        "key": api_key,
        "cx": cse_id,
        "q": query,
        "num": min(limit, 10),
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError):
            return []

    results: list[dict] = []
    for item in data.get("items", []):
        link = item.get("link", "")
        profile = _normalize_profile_url(link)
        if not profile:
            continue
        snippet = item.get("snippet") or item.get("title") or ""
        title = _parse_snippet_for_title(snippet, company_name)
        name = item.get("title", "").split(" - ")[0].split(" | ")[0].strip()
        if not name or "linkedin" in name.lower():
            name = _name_from_slug(profile)
        results.append(
            {
                "name": name,
                "linkedin": profile,
                "title": title or search_term,
                "source": "google_cse",
            }
        )
        if len(results) >= limit:
            break

    return results


async def search_duckduckgo(
    company_name: str,
    search_term: str,
    limit: int,
) -> list[dict]:
    query = f'site:linkedin.com/in "{company_name}" {search_term}'
    headers = {"User-Agent": USER_AGENT}

    async with httpx.AsyncClient(follow_redirects=True, timeout=25.0, headers=headers) as client:
        try:
            response = await client.post(
                "https://html.duckduckgo.com/html/",
                data={"q": query, "b": "", "kl": ""},
            )
            response.raise_for_status()
        except httpx.HTTPError:
            return []

    return _collect_from_html(response.text, company_name, "duckduckgo", limit)


async def search_bing(
    company_name: str,
    search_term: str,
    limit: int,
) -> list[dict]:
    query = quote_plus(f'site:linkedin.com/in "{company_name}" {search_term}')
    url = f"https://www.bing.com/search?q={query}&count={min(limit, 20)}"
    headers = {"User-Agent": USER_AGENT, "Accept-Language": "en-US,en;q=0.9"}

    async with httpx.AsyncClient(follow_redirects=True, timeout=25.0, headers=headers) as client:
        try:
            response = await client.get(url)
            response.raise_for_status()
        except httpx.HTTPError:
            return []

    return _collect_from_html(response.text, company_name, "bing", limit)
