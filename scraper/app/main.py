import os
import shutil

from fastapi import FastAPI, HTTPException

from app.discoverers.engineers import discover_engineer_contacts
from app.discoverers.hr import discover_hr_contacts
from app.models import Contact, DiscoverRequest, DiscoverResponse

app = FastAPI(
    title="Job Outreach Discovery API",
    description=(
        "Open-source contact discovery for job outreach. "
        "HR: theHarvester + website scraping. "
        "Engineers: public search indexes only (Google CSE / Bing / DuckDuckGo). "
        "Never logs into LinkedIn or performs any LinkedIn actions."
    ),
    version="1.1.0",
)


@app.get("/health")
async def health() -> dict:
    return {
        "status": "ok",
        "theharvester": shutil.which("theHarvester") is not None,
        "google_cse_configured": bool(
            os.getenv("GOOGLE_CSE_API_KEY") and os.getenv("GOOGLE_CSE_ID")
        ),
        "linkedin_policy": "public_index_only_no_login_no_actions",
    }


@app.post("/api/v1/discover", response_model=DiscoverResponse)
async def discover_contacts(body: DiscoverRequest) -> DiscoverResponse:
    domain = body.domain.strip().lower().removeprefix("https://").removeprefix("http://")
    domain = domain.split("/")[0]
    if not domain or "." not in domain:
        raise HTTPException(status_code=400, detail="Invalid domain")

    warnings: list[str] = []
    hr_contacts: list[Contact] = []
    engineer_contacts: list[Contact] = []

    modes = {m.lower() for m in body.modes}

    if "hr" in modes:
        hr_contacts, hr_warnings = await discover_hr_contacts(
            domain=domain,
            company_name=body.company_name,
            limit=body.hr_limit,
        )
        warnings.extend(hr_warnings)

    if "engineers" in modes:
        engineer_contacts, eng_warnings = await discover_engineer_contacts(
            company_name=body.company_name,
            linkedin_company=body.linkedin_company,
            search_term=body.engineer_search_term,
            limit=body.engineer_limit,
        )
        warnings.extend(eng_warnings)

    return DiscoverResponse(
        domain=domain,
        company_name=body.company_name,
        hr_contacts=hr_contacts,
        engineer_contacts=engineer_contacts,
        warnings=warnings,
    )
