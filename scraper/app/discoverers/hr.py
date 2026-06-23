import asyncio
import json
import re
import shutil
import subprocess

from app.discoverers.website import pattern_hr_emails, scrape_website_emails
from app.models import Contact

EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")

HR_TITLE_HINTS = (
    "hr",
    "human resources",
    "recruiter",
    "recruiting",
    "talent",
    "people",
    "hiring",
    "staffing",
)


def _looks_like_hr(title: str | None, email: str) -> bool:
    text = f"{title or ''} {email}".lower()
    return any(h in text for h in HR_TITLE_HINTS)


async def run_theharvester(domain: str, limit: int = 50) -> list[dict]:
    if not shutil.which("theHarvester"):
        return []

    cmd = [
        "theHarvester",
        "-d",
        domain,
        "-b",
        "google,bing,duckduckgo",
        "-l",
        str(limit),
    ]

    def _run() -> list[dict]:
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=120,
                check=False,
            )
        except (subprocess.TimeoutExpired, OSError):
            return []

        output = f"{proc.stdout}\n{proc.stderr}"
        results: list[dict] = []
        for email in set(EMAIL_RE.findall(output)):
            if domain.lower() in email.lower():
                results.append({"email": email.lower(), "source": "theharvester"})
        return results

    return await asyncio.to_thread(_run)


async def discover_hr_contacts(
    domain: str,
    company_name: str,
    limit: int,
) -> tuple[list[Contact], list[str]]:
    warnings: list[str] = []
    candidates: dict[str, Contact] = {}

    website_hits, patterns, harvester_hits = await asyncio.gather(
        scrape_website_emails(domain),
        asyncio.to_thread(pattern_hr_emails, domain),
        run_theharvester(domain),
    )

    if not shutil.which("theHarvester"):
        warnings.append(
            "theHarvester not installed — using website scrape + pattern emails only. "
            "See https://github.com/laramies/theHarvester"
        )

    for item in website_hits + patterns + harvester_hits:
        email = item["email"]
        title = "Recruiting / HR" if item["source"] == "pattern" else None
        if not _looks_like_hr(title, email) and item["source"] == "theharvester":
            # Keep harvester hits that aren't obviously engineering
            if any(x in email for x in ("engineer", "dev", "tech@", "it@", "support@")):
                continue

        if email not in candidates:
            candidates[email] = Contact(
                name=None,
                email=email,
                title=title,
                linkedin=None,
                company=company_name,
                source=item["source"],
            )

    # Prefer verified sources over guessed patterns
    ordered = sorted(
        candidates.values(),
        key=lambda c: (
            0 if c.source == "website" else 1 if c.source == "theharvester" else 2,
            c.email or "",
        ),
    )

    if not ordered:
        warnings.append(f"No HR emails found for {domain}. Add contacts manually in sheet.")

    return ordered[:limit], warnings
