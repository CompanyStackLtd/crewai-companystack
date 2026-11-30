"""CrewAI tools for UK company data from the CompanyStack API."""

from __future__ import annotations

import json
from typing import Any

import httpx
from crewai.tools import BaseTool, EnvVar
from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from crewai_companystack._client import DEFAULT_BASE_URL, CompanyStackClient, CompanyStackError

_ENV_VARS = [
    EnvVar(
        name="COMPANYSTACK_API_KEY",
        description="CompanyStack API key (cs_...). A free key is available at https://companystack.co.uk/signup.",
        required=True,
    )
]


class _CompanyStackTool(BaseTool):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    api_key: str | None = Field(default=None, repr=False, exclude=True)
    """API key. Defaults to the COMPANYSTACK_API_KEY environment variable."""
    base_url: str = DEFAULT_BASE_URL
    timeout: float = 30.0
    transport: httpx.BaseTransport | None = Field(default=None, repr=False, exclude=True)
    """Optional httpx transport, for tests."""
    env_vars: list[EnvVar] = Field(default_factory=lambda: list(_ENV_VARS))
    package_dependencies: list[str] = Field(default_factory=lambda: ["httpx"])

    _client: CompanyStackClient | None = PrivateAttr(default=None)

    def _call(self, method: str, *args: Any, **kwargs: Any) -> str:
        """Run one API call. Errors come back as a plain message, never an exception."""
        try:
            if self._client is None:
                self._client = CompanyStackClient(
                    self.api_key,
                    base_url=self.base_url,
                    timeout=self.timeout,
                    transport=self.transport,
                    user_agent="crewai-companystack",
                )
            data = getattr(self._client, method)(*args, **kwargs)
        except (CompanyStackError, ValueError) as exc:
            return f"Error: {exc}"
        return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


class CompanySearchSchema(BaseModel):
    """Input for CompanyStackSearchTool."""

    query: str = Field(..., description="Words in the company name, at least 2 characters, e.g. 'tesco'.")
    limit: int = Field(default=10, ge=1, le=100, description="Results to return (the Free plan returns at most 10).")
    status: str | None = Field(default=None, description="Optional company status filter, e.g. 'active' or 'dissolved'.")


class CompanyNumberSchema(BaseModel):
    """Input for the tools that take a company number."""

    company_number: str = Field(
        ..., description="Companies House company number, e.g. '00445790' or 'SC586124'. Shorter numbers are padded."
    )


class CompanyStackSearchTool(_CompanyStackTool):
    """Search UK companies by name."""

    name: str = "Search UK companies"
    description: str = (
        "Search UK companies on the Companies House register by name. Returns matching companies with "
        "company number, name, status, type, incorporation date and registered office. Use the company "
        "number with the other CompanyStack tools."
    )
    args_schema: type[BaseModel] = CompanySearchSchema

    def _run(self, query: str, limit: int = 10, status: str | None = None, **_: Any) -> str:
        return self._call("search_companies", query, limit=limit, status=status)


class CompanyStackCompanyTool(_CompanyStackTool):
    """Get one UK company's register profile."""

    name: str = "Get UK company profile"
    description: str = (
        "Get a UK company's profile by company number: status, incorporation date, registered office, "
        "SIC codes, accounts and confirmation statement deadlines, previous names and counts of officers "
        "and persons with significant control."
    )
    args_schema: type[BaseModel] = CompanyNumberSchema

    def _run(self, company_number: str, **_: Any) -> str:
        return self._call("get_company", company_number)


class CompanyStackOfficersTool(_CompanyStackTool):
    """List a UK company's officers (Starter plan or pay-as-you-go credits)."""

    name: str = "Get UK company officers"
    description: str = (
        "List a UK company's officers by company number: directors, secretaries or LLP members, with "
        "roles and appointment and resignation dates. Needs the Starter API plan or pay-as-you-go credits; "
        "on a Free key it returns a message with the upgrade link."
    )
    args_schema: type[BaseModel] = CompanyNumberSchema

    def _run(self, company_number: str, **_: Any) -> str:
        return self._call("get_officers", company_number)


class CompanyStackPSCTool(_CompanyStackTool):
    """List a UK company's persons with significant control (Starter plan or credits)."""

    name: str = "Get UK company persons with significant control"
    description: str = (
        "List the persons with significant control (owners and controllers) of a UK company by company "
        "number, as recorded on the Companies House register. Needs the Starter API plan or pay-as-you-go "
        "credits; on a Free key it returns a message with the upgrade link."
    )
    args_schema: type[BaseModel] = CompanyNumberSchema

    def _run(self, company_number: str, **_: Any) -> str:
        return self._call("get_persons_with_significant_control", company_number)


def companystack_tools(api_key: str | None = None) -> list[BaseTool]:
    """Return all four CompanyStack tools, using ``api_key`` or COMPANYSTACK_API_KEY."""
    return [
        CompanyStackSearchTool(api_key=api_key),
        CompanyStackCompanyTool(api_key=api_key),
        CompanyStackOfficersTool(api_key=api_key),
        CompanyStackPSCTool(api_key=api_key),
    ]
