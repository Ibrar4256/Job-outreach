import re
from urllib.parse import urljoin, urlparse

import httpx

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

HR_KEYWORDS = (
    "hr",
    "human resources",
    "recruit",
    "talent",
    "people",
    "careers",
    "jobs",
    "hiring",
)

COMMON_PATHS = (
    "/",
    "/careers",
    "/jobs",
    "/about",
    "/about-us",
    "/contact",
    "/team",
)


def _normalize_domain(domain: str) -> str:
    domain = domain.strip().lower()
    domain = domain.removeprefix("https://").removeprefix("http://")
    return domain.split("/")[0]


def _is_hr_email(email: str, domain: str) -> bool:
    local = email.split("@")[0].lower()
    if not email.lower().endswith(f"@{domain.lower()}"):
        return False
    return any(k in local for k in HR_KEYWORDS)


async def scrape_website_emails(domain: str, timeout: float = 12.0) -> list[dict]:
    domain = _normalize_domain(domain)
    found: dict[str, dict] = {}

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=timeout,
        headers={"User-Agent": "Mozilla/5.0 (compatible; JobOutreachBot/1.0)"},
    ) as client:
        for path in COMMON_PATHS:
            url = f"https://{domain}{path}"
            try:
                response = await client.get(url)
                if response.status_code >= 400:
                    url = f"http://{domain}{path}"
                    response = await client.get(url)
                if response.status_code >= 400:
                    continue
            except httpx.HTTPError:
                continue

            for email in EMAIL_RE.findall(response.text):
                email = email.lower().strip(".")
                if domain not in email:
                    continue
                if email not in found:
                    found[email] = {
                        "email": email,
                        "source": "website",
                        "url": str(response.url),
                    }

    return list(found.values())


def pattern_hr_emails(domain: str) -> list[dict]:
    domain = _normalize_domain(domain)
    prefixes = (
        "careers",
        "jobs",
        "hr",
        "recruiting",
        "recruitment",
        "talent",
        "people",
        "hiring",
    )
    return [
        {"email": f"{prefix}@{domain}", "source": "pattern", "url": None}
        for prefix in prefixes
    ]
