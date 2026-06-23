from pydantic import BaseModel, Field


class DiscoverRequest(BaseModel):
    domain: str = Field(..., description="Company domain, e.g. stripe.com")
    company_name: str = Field(..., description="Display name, e.g. Stripe")
    linkedin_company: str | None = Field(
        None,
        description="LinkedIn company slug from linkedin.com/company/<slug>",
    )
    modes: list[str] = Field(
        default=["hr", "engineers"],
        description='Discovery modes: "hr", "engineers"',
    )
    hr_limit: int = Field(default=5, ge=1, le=20)
    engineer_limit: int = Field(default=5, ge=1, le=20)
    engineer_search_term: str = Field(default="software engineer")


class Contact(BaseModel):
    name: str | None = None
    email: str | None = None
    title: str | None = None
    linkedin: str | None = None
    company: str
    source: str


class DiscoverResponse(BaseModel):
    domain: str
    company_name: str
    hr_contacts: list[Contact]
    engineer_contacts: list[Contact]
    warnings: list[str] = []
