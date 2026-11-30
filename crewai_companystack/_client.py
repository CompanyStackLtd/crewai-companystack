"""A small HTTP client for the CompanyStack REST API (https://api.companystack.co.uk).

It covers the four calls the tools in this package make: company search, company
profile, officers and persons with significant control. Errors from the API are
turned into ``CompanyStackError`` with a message a person or an agent can act on.
"""

from __future__ import annotations

import os
import re
from typing import Any
from urllib.parse import quote

import httpx

DEFAULT_BASE_URL = "https://api.companystack.co.uk"
API_KEY_ENV = "COMPANYSTACK_API_KEY"
SIGNUP_URL = "https://companystack.co.uk/signup"
PRICING_URL = "https://companystack.co.uk/pricing?product=api"
BILLING_URL = "https://companystack.co.uk/dashboard/billing"

_NUMBER_RE = re.compile(r"^[A-Z0-9]{1,8}$")
_PREFIXED_RE = re.compile(r"^([A-Z]{2})(\d{1,6})$")


class CompanyStackError(Exception):
    """An error from the CompanyStack API, or a missing API key."""

    def __init__(
        self,
        message: str,
        *,
        status: int | None = None,
        code: str | None = None,
        upgrade_url: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.upgrade_url = upgrade_url


def normalise_company_number(value: str) -> str:
    """Return the 8-character Companies House number for ``value``.

    Spaces are removed and letters upper-cased. A number made of digits only is
    padded with leading zeros (``445790`` becomes ``00445790``), and a number with
    a two-letter prefix is padded after the prefix (``SC5861`` becomes ``SC005861``).
    """
    cleaned = re.sub(r"\s+", "", value or "").upper()
    if not _NUMBER_RE.match(cleaned):
        raise ValueError(
            f"{value!r} is not a UK company number: expected up to 8 letters and digits, "
            "for example 00445790 or SC586124."
        )
    if cleaned.isdigit():
        return cleaned.zfill(8)
    prefixed = _PREFIXED_RE.match(cleaned)
    if prefixed:
        return prefixed.group(1) + prefixed.group(2).zfill(6)
    return cleaned


def _missing_key_message() -> str:
    return (
        f"No CompanyStack API key. Set the {API_KEY_ENV} environment variable or pass api_key. "
        f"A free key (1,000 requests a day) is available at {SIGNUP_URL}."
    )


def _error_message(response: httpx.Response) -> CompanyStackError:
    status = response.status_code
    try:
        body: Any = response.json()
    except ValueError:
        body = None
    data: dict[str, Any] = body if isinstance(body, dict) else {}
    code = data.get("code") if isinstance(data.get("code"), str) else None
    text = str(data.get("message") or data.get("error") or response.reason_phrase or "Request failed")
    upgrade_url = data.get("upgrade_url") if isinstance(data.get("upgrade_url"), str) else None

    if status == 401:
        message = (
            f"CompanyStack did not accept the API key ({code or 'unauthorised'}): {text}. "
            f"Check {API_KEY_ENV}, or get a free key at {SIGNUP_URL}."
        )
    elif status == 402:
        message = (
            f"Not enough pay-as-you-go credits for this call: {text}. Nothing was charged. "
            f"Top up at {BILLING_URL}."
        )
    elif status == 403 and code == "plan_upgrade_required":
        plan = data.get("current_plan")
        needed = data.get("required_plan")
        url = upgrade_url or PRICING_URL
        detail = f" (current plan: {plan}; needed: {needed})" if plan and needed else ""
        message = (
            f"{text}{detail}. This call is not included in the API key's plan. "
            f"Upgrade the plan or buy pay-as-you-go credits: {url}"
        )
        upgrade_url = url
    elif status == 404:
        message = f"Not found: {text}"
    elif status == 429:
        retry = response.headers.get("Retry-After")
        wait = f" Try again in {retry} seconds." if retry else ""
        message = f"CompanyStack rate limit reached: {text}.{wait}"
    else:
        message = f"CompanyStack API error {status}: {text}"
    return CompanyStackError(message, status=status, code=code, upgrade_url=upgrade_url)


class CompanyStackClient:
    """Synchronous client for the CompanyStack REST API.

    Args:
        api_key: A CompanyStack API key (``cs_...``). Defaults to ``COMPANYSTACK_API_KEY``.
        base_url: The API address. Defaults to ``https://api.companystack.co.uk``.
        timeout: Seconds to wait for each request.
        transport: An optional ``httpx`` transport, used by tests.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        transport: httpx.BaseTransport | None = None,
        user_agent: str = "crewai-companystack",
    ) -> None:
        key = api_key or os.environ.get(API_KEY_ENV)
        if not key:
            raise CompanyStackError(_missing_key_message(), code="missing_api_key")
        self._http = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers={
                "Authorization": f"Bearer {key}",
                "Accept": "application/json",
                "User-Agent": user_agent,
            },
            timeout=timeout,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        query = {k: v for k, v in (params or {}).items() if v is not None and v != ""}
        try:
            response = self._http.get(path, params=query)
        except httpx.HTTPError as exc:
            raise CompanyStackError(f"Could not reach the CompanyStack API: {exc}") from exc
        if response.status_code >= 400:
            raise _error_message(response)
        return response.json()

    def search_companies(
        self,
        query: str,
        *,
        limit: int = 10,
        status: str | None = None,
        postcode: str | None = None,
    ) -> Any:
        """``GET /company/search``: companies whose names match ``query``."""
        q = (query or "").strip()
        if len(q) < 2:
            raise ValueError("The search needs at least 2 characters.")
        return self.get(
            "/company/search",
            {"q": q, "limit": max(1, min(int(limit), 100)), "status": status, "postcode": postcode},
        )

    def get_company(self, company_number: str) -> Any:
        """``GET /company/{number}``: the company's register profile."""
        return self.get(f"/company/{quote(normalise_company_number(company_number), safe='')}")

    def get_officers(self, company_number: str) -> Any:
        """``GET /officers/company/{number}``: directors, secretaries and LLP members."""
        return self.get(f"/officers/company/{quote(normalise_company_number(company_number), safe='')}")

    def get_persons_with_significant_control(self, company_number: str) -> Any:
        """``GET /psc/company/{number}``: persons with significant control."""
        return self.get(f"/psc/company/{quote(normalise_company_number(company_number), safe='')}")
