"""CrewAI tools for the CompanyStack API: UK company data from Companies House."""

from crewai_companystack._client import CompanyStackClient, CompanyStackError, normalise_company_number
from crewai_companystack.tools import (
    CompanyStackCompanyTool,
    CompanyStackOfficersTool,
    CompanyStackPSCTool,
    CompanyStackSearchTool,
    companystack_tools,
)

__version__ = "0.1.0"

__all__ = [
    "CompanyStackClient",
    "CompanyStackCompanyTool",
    "CompanyStackError",
    "CompanyStackOfficersTool",
    "CompanyStackPSCTool",
    "CompanyStackSearchTool",
    "__version__",
    "companystack_tools",
    "normalise_company_number",
]
