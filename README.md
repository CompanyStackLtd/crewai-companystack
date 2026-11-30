# crewai-companystack

CrewAI tools for the [CompanyStack API](https://companystack.co.uk/docs). Agents in a crew can search UK companies by name and read a company's register profile, officers and persons with significant control (PSC).

CompanyStack's data is a copy of public registers, mainly the Companies House register. It may be incomplete or out of date. Check anything important against the company's entry at Companies House. CompanyStack is not affiliated with or endorsed by Companies House. Contains public sector information licensed under the Open Government Licence v3.0.

## Install

```bash
pip install -U crewai-companystack
```

## API key

Create an account at <https://companystack.co.uk/signup> to get a free API key, then set it:

```bash
export COMPANYSTACK_API_KEY="cs_your_key"
```

Or pass it to each tool: `CompanyStackCompanyTool(api_key="cs_your_key")`.

## Tools

| Tool | API call | Plans |
|---|---|---|
| `CompanyStackSearchTool` | `GET /company/search` | Free (first 10 results) and above |
| `CompanyStackCompanyTool` | `GET /company/{number}` | Free and above |
| `CompanyStackOfficersTool` | `GET /officers/company/{number}` | Starter and above, or pay-as-you-go credits |
| `CompanyStackPSCTool` | `GET /psc/company/{number}` | Starter and above, or pay-as-you-go credits |

Each tool returns the API's JSON as a string. If a call fails, the tool returns a message starting `Error:` that says what to do, for example the upgrade link when a call is not on the key's plan, or where to get a free key when none is set.

## Use

```python
from crewai_companystack import CompanyStackCompanyTool, CompanyStackSearchTool

print(CompanyStackSearchTool().run(query="tesco", limit=3))
print(CompanyStackCompanyTool().run(company_number="00445790"))
```

In a crew:

```python
from crewai import Agent, Crew, Task
from crewai_companystack import companystack_tools

researcher = Agent(
    role="Company researcher",
    goal="Answer questions about UK companies from the register",
    backstory="You check UK companies before the business trades with them.",
    tools=companystack_tools(),
)
task = Task(
    description="Find Tesco PLC and say when its next accounts are due.",
    expected_output="The company number and the next accounts due date.",
    agent=researcher,
)
print(Crew(agents=[researcher], tasks=[task]).kickoff())
```

The crew example also needs a model configured for CrewAI (for example `OPENAI_API_KEY`).

## Plans and limits

From <https://companystack.co.uk/llms.txt>, where current prices and limits are kept:

- **Free:** £0. 1,000 requests a day, 30 a minute. Search companies (top 10 results) and pull a full company profile by number.
- **Starter:** £29/month or £288/year. 10,000 requests a day, 60 a minute. Adds officers, owners (PSC) and filing history, among other things.
- **Pay as you go:** prepaid credits, from £10 for 1,000 credits, for calls your plan does not include. A standard lookup costs 1 credit.

Full details: <https://companystack.co.uk/pricing?product=api>.

## Development

```bash
pip install -e ".[test]"
pytest
```

The tests use a mocked HTTP transport and make no network calls.

## Licence

MIT. See [LICENSE](LICENSE).
