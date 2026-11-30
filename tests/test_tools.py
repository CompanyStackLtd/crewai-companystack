from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from crewai_companystack import (
    CompanyStackCompanyTool,
    CompanyStackOfficersTool,
    CompanyStackPSCTool,
    CompanyStackSearchTool,
    companystack_tools,
)

UPGRADE = {
    "error": "This endpoint needs the Starter API plan or above",
    "code": "plan_upgrade_required",
    "current_plan": "free",
    "required_plan": "starter",
    "upgrade_url": "https://companystack.co.uk/pricing?product=api",
    "message": "This endpoint needs the Starter API plan or above",
}


class Recorder:
    def __init__(self, status: int = 200, body: Any = None, headers: dict[str, str] | None = None) -> None:
        self.status = status
        self.body = body if body is not None else {"ok": True}
        self.headers = headers or {}
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status, json=self.body, headers=self.headers)


def make(tool_cls: type, rec: Recorder) -> Any:
    return tool_cls(api_key="cs_test_key", transport=httpx.MockTransport(rec))


def test_search_sends_query_and_key() -> None:
    rec = Recorder(body={"total": 1, "limit": 3, "offset": 0, "results": [{"company_number": "00445790"}]})
    out = make(CompanyStackSearchTool, rec).run(query="tesco", limit=3)
    req = rec.requests[0]
    assert req.url.host == "api.companystack.co.uk"
    assert req.url.path == "/company/search"
    assert req.url.params["q"] == "tesco"
    assert req.url.params["limit"] == "3"
    assert req.headers["Authorization"] == "Bearer cs_test_key"
    assert json.loads(out)["results"][0]["company_number"] == "00445790"


@pytest.mark.parametrize(
    ("tool_cls", "path"),
    [
        (CompanyStackCompanyTool, "/company/SC005861"),
        (CompanyStackOfficersTool, "/officers/company/SC005861"),
        (CompanyStackPSCTool, "/psc/company/SC005861"),
    ],
)
def test_number_tools_call_the_right_path(tool_cls: type, path: str) -> None:
    rec = Recorder()
    make(tool_cls, rec).run(company_number="sc 5861")
    assert rec.requests[0].url.path == path


def test_plan_upgrade_message() -> None:
    out = make(CompanyStackPSCTool, Recorder(status=403, body=UPGRADE)).run(company_number="00445790")
    assert out.startswith("Error: ")
    assert "not included in the API key's plan" in out
    assert "https://companystack.co.uk/pricing?product=api" in out


def test_missing_key_message(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("COMPANYSTACK_API_KEY", raising=False)
    out = CompanyStackCompanyTool().run(company_number="00445790")
    assert "No CompanyStack API key" in out
    assert "https://companystack.co.uk/signup" in out


def test_key_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("COMPANYSTACK_API_KEY", "cs_env_key")
    rec = Recorder()
    CompanyStackCompanyTool(transport=httpx.MockTransport(rec)).run(company_number="00445790")
    assert rec.requests[0].headers["Authorization"] == "Bearer cs_env_key"


def test_insufficient_credits_message() -> None:
    body = {"error": "Not enough credits", "code": "insufficient_credits"}
    out = make(CompanyStackOfficersTool, Recorder(status=402, body=body)).run(company_number="00445790")
    assert "Nothing was charged" in out


def test_invalid_number_makes_no_request() -> None:
    rec = Recorder()
    out = make(CompanyStackCompanyTool, rec).run(company_number="??")
    assert "is not a UK company number" in out
    assert rec.requests == []


def test_api_key_hidden_from_repr_and_dump() -> None:
    tool = CompanyStackCompanyTool(api_key="cs_secret_value")
    assert "cs_secret_value" not in repr(tool)
    assert "cs_secret_value" not in json.dumps(tool.model_dump(mode="json"), default=str)


def test_companystack_tools_returns_four() -> None:
    tools = companystack_tools(api_key="cs_test_key")
    assert [type(t).__name__ for t in tools] == [
        "CompanyStackSearchTool",
        "CompanyStackCompanyTool",
        "CompanyStackOfficersTool",
        "CompanyStackPSCTool",
    ]
    assert all(t.env_vars[0].name == "COMPANYSTACK_API_KEY" for t in tools)


def test_tool_schema_for_function_calling() -> None:
    tool = CompanyStackSearchTool(api_key="cs_test_key")
    schema = tool.args_schema.model_json_schema()
    assert schema["required"] == ["query"]
    assert "limit" in schema["properties"]
