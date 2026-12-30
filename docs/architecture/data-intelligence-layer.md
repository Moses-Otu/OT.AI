# Data Intelligence Layer

The Data Intelligence Layer works out what a customer's columns mean. Python measures the data, an LLM suggests meanings, Python checks the suggestions, and an authorised person approves them. The LLM never sees raw records, never writes to the database and never transforms data.

It is a group of modules in the existing backend, not a new service: `profiling`, `schema_discovery`, `suggestions` and `mapping`.

**Status:** design approved on 30 December 2026. Nothing is built yet. The code samples show the pattern to follow.

## Flow

```mermaid
flowchart TD
  F[Original file] --> P[Profile and infer types<br/>Python]
  P --> K{Approved mapping fits?}
  K -- Yes --> T
  K -- No --> R[Rule-based suggestions<br/>Python]
  R --> E{LLM switched on<br/>for this customer?}
  E -- Yes --> B[Build anonymised request<br/>Python]
  B --> L[[LLM suggests meanings]]
  L --> C[Check every suggestion<br/>Python and Pydantic]
  E -- No --> C
  C --> U[Person answers questions<br/>and approves]
  U --> S[(PostgreSQL<br/>versions and history)]
  S --> T[Transform and load<br/>Python]
```

| Step | Done by | Same input, same result? |
| --- | --- | --- |
| Profile, infer types and units | Python | Yes |
| Build the anonymised request | Python | Yes |
| Suggest meanings | LLM | No |
| Check suggestions, set confidence | Python and Pydantic | Yes |
| Answer questions, approve | Authorised user | A recorded decision |
| Transform and load | Python | Yes |

The one uncertain step sits between two certain ones, and its output is only a proposal.

## What the LLM receives

| Sent | Example |
| --- | --- |
| Column names, after screening | `ot_hrs` |
| Inferred type and unit | decimal, unit unknown |
| Percentage of blanks | 0 |
| Anonymised sample values | See below |
| Dataset context | `overtime_records`, 9 columns |
| The relevant part of the canonical data dictionary | `overtime_event.worked_hours`: hours recorded as worked |
| The list of allowed conversions | `parse_decimal`, `minutes_to_hours` |

**Never sent:** rows, employee names, staff numbers, individual pay, free text, file names, the customer's name, or any internal ID.

### Anonymising sample values

No value from the file leaves the platform unless it is on a short, fixed list of harmless words kept in our code, such as `WKDY`, `REST`, `Approved` or `NGN`.

| Kind of column | What is sent | Example |
| --- | --- | --- |
| Codes and identifiers | Invented values with the same shape | `00412` becomes `73058` |
| Known harmless words | The words themselves | `WKDY`, `REST` |
| Numbers | A rounded range and a rounded middle value | between 1 and 10, typically 2 |
| Dates and times | Invented dates in the same format | `2031-02-17` |
| Names, contact details, free text, suspected sensitive | Nothing; marked `withheld` | |
| Anything unclear | Nothing; marked `withheld` | |

Three further rules:

- Ranges need at least 20 rows. In a smaller file, a range could reveal one person's pay.
- An invented value is regenerated if it happens to match a real value in the column.
- Column names are screened too. A header that looks like a name, number, email address or date is replaced by `column_7`, because some files use employee names as headings.

The request is built from an explicit list of allowed fields. It is never made by removing fields from a full profile, so a new profile field cannot leak by accident. The exact request is stored, so an auditor can see everything that was sent.

These rules reduce the risk but do not remove it. A column name or a date pattern can still say something about a customer.

### Example request, shortened

This was produced from [`overtime_records.csv`](../examples/synthetic-data/overtime_records.csv) by a test version of these rules.

```json
{
  "contract_version": "1",
  "dataset_type": "overtime_records",
  "columns": [
    {
      "column_ref": "c1",
      "name": "staff_no",
      "inferred_type": "text",
      "inferred_unit": null,
      "blank_percent": 0,
      "sample_kind": "invented",
      "samples": ["98259", "91907"]
    },
    {
      "column_ref": "c3",
      "name": "ot_type",
      "inferred_type": "text",
      "inferred_unit": null,
      "blank_percent": 0,
      "sample_kind": "known_words",
      "samples": ["REST", "WKDY"]
    },
    {
      "column_ref": "c4",
      "name": "ot_hrs",
      "inferred_type": "decimal",
      "inferred_unit": null,
      "blank_percent": 0,
      "sample_kind": "range",
      "samples": ["between 1 and 10", "typically 2"]
    },
    {
      "column_ref": "c5",
      "name": "ot_amount",
      "inferred_type": "decimal",
      "inferred_unit": null,
      "blank_percent": 0,
      "sample_kind": "range",
      "samples": ["between 2000 and 50000", "typically 4000"]
    },
    {
      "column_ref": "c9",
      "name": "reason",
      "inferred_type": "text",
      "inferred_unit": null,
      "blank_percent": 0,
      "sample_kind": "withheld",
      "samples": []
    }
  ],
  "canonical_fields": [
    {
      "target": "overtime_event.approved_hours",
      "meaning": "Hours authorised",
      "type": "number",
      "required": false,
      "conversions": ["parse_decimal", "minutes_to_hours"]
    },
    {
      "target": "overtime_event.worked_hours",
      "meaning": "Hours recorded as worked",
      "type": "number",
      "required": false,
      "conversions": ["parse_decimal", "minutes_to_hours"]
    }
  ]
}
```

## What the LLM returns

The response has a fixed shape. Each column has one of three outcomes:

| Outcome | Meaning |
| --- | --- |
| `suggested` | One meaning clearly fits |
| `ambiguous` | Two or more fit. The LLM lists them and writes a question. |
| `no_match` | Nothing in the dictionary fits |

```json
{
  "columns": [
    {
      "column_ref": "c4",
      "outcome": "ambiguous",
      "candidates": [
        {
          "target": "overtime_event.worked_hours",
          "conversion": "parse_decimal",
          "confidence": "medium",
          "reason": "The name suggests overtime hours, and values between 1 and 10 fit a daily total."
        },
        {
          "target": "overtime_event.approved_hours",
          "conversion": "parse_decimal",
          "confidence": "medium",
          "reason": "The file has a status column, so these may be the hours that were approved."
        }
      ],
      "question": "Are the hours in ot_hrs the hours worked or the hours approved?"
    }
  ]
}
```

The instructions tell the LLM to prefer `ambiguous` over a guess. The design does not rely on that: Python applies its own rules afterwards.

## Contracts

These Pydantic models are the only thing the pipeline and a provider share.

```python
# modules/suggestions/contracts.py
from typing import Literal

from pydantic import BaseModel, ConfigDict

Level = Literal["high", "medium", "low"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class SourceColumn(Contract):
    column_ref: str
    name: str
    inferred_type: str
    inferred_unit: str | None
    blank_percent: int
    sample_kind: Literal["known_words", "invented", "range", "withheld"]
    samples: list[str]


class CanonicalField(Contract):
    target: str
    meaning: str
    type: str
    required: bool
    conversions: list[str]


class SuggestionRequest(Contract):
    contract_version: Literal["1"]
    dataset_type: str
    columns: list[SourceColumn]
    canonical_fields: list[CanonicalField]


class Candidate(Contract):
    target: str
    conversion: str
    confidence: Level
    reason: str


class ColumnSuggestion(Contract):
    column_ref: str
    outcome: Literal["suggested", "ambiguous", "no_match"]
    candidates: list[Candidate]
    question: str | None


class SuggestionResponse(Contract):
    columns: list[ColumnSuggestion]
```

`extra="forbid"` rejects any field that was not agreed, in both directions.

## Keeping the provider replaceable

The pipeline depends on a small interface. Only one file imports the OpenAI library.

```python
# modules/suggestions/providers/base.py
from dataclasses import dataclass
from typing import Protocol

from app.modules.suggestions.contracts import SuggestionRequest, SuggestionResponse


class ProviderFailed(Exception):
    """Timeout, rate limit, outage or rejected credentials."""


class ProviderRefused(Exception):
    """The model declined to answer."""


class ProviderInvalid(Exception):
    """The answer did not fit the contract."""


@dataclass(frozen=True)
class ProviderResult:
    response: SuggestionResponse
    model: str
    input_tokens: int
    output_tokens: int


class SuggestionProvider(Protocol):
    name: str

    def suggest(self, request: SuggestionRequest, instructions: str) -> ProviderResult: ...
```

```python
# modules/suggestions/providers/openai_provider.py
from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from app.modules.suggestions.contracts import SuggestionRequest, SuggestionResponse
from app.modules.suggestions.providers.base import (
    ProviderFailed,
    ProviderInvalid,
    ProviderRefused,
    ProviderResult,
)


class OpenAIProvider:
    name = "openai"

    def __init__(self, client: OpenAI, model: str) -> None:
        self._client = client
        self._model = model

    def suggest(self, request: SuggestionRequest, instructions: str) -> ProviderResult:
        try:
            reply = self._client.responses.parse(
                model=self._model,
                instructions=instructions,
                input=request.model_dump_json(),
                text_format=SuggestionResponse,
                store=False,
            )
        except ValidationError as error:
            raise ProviderInvalid from error
        except OpenAIError as error:
            raise ProviderFailed from error
        if reply.status != "completed":
            raise ProviderInvalid
        if reply.output_parsed is None:
            raise ProviderRefused
        return ProviderResult(
            response=reply.output_parsed,
            model=reply.model,
            input_tokens=reply.usage.input_tokens if reply.usage else 0,
            output_tokens=reply.usage.output_tokens if reply.usage else 0,
        )
```

To change provider, write one more class with the same `suggest` method and change a setting. Contracts, checks, approval and transformation stay the same. The instructions may need retuning, so each prompt has a version and is compared using the test set below.

The model name is a setting and is never written in code. Tests use a fake provider that returns prepared answers, so they need no network or API key.

OpenAI's [Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) make the reply follow the contract's shape. The same guide warns that replies can still contain mistakes, so the right shape is not proof of the right meaning.

## Checking suggestions

Every suggestion passes these checks before a user sees it. None of them uses an LLM.

| Check | If it fails |
| --- | --- |
| The reply matches the Pydantic contract | One retry, then rules only |
| Each column sent appears exactly once, and no other column appears | Extra answers are dropped; missing columns become unresolved |
| The target exists in the canonical field list for this dataset type | Candidate rejected |
| The conversion is on the fixed list and allowed for that target | Candidate rejected |
| A trial conversion works on at least 95% of the column's filled values | Candidate rejected |
| Converted values are plausible, for example daily hours between 0 and 24 | Column becomes ambiguous |
| No two columns claim the same target | Both become ambiguous |
| `suggested` comes with exactly one candidate | Column becomes ambiguous |
| Every required field has a column or a constant | The mapping cannot be submitted |

The trial conversion runs inside the platform on the real file, so it can check what the LLM was not allowed to see. The 95% limit is a starting value, to be adjusted with experience.

```python
# modules/suggestions/checks.py
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field

from app.modules.suggestions.contracts import Candidate, SuggestionRequest, SuggestionResponse


@dataclass
class CheckedColumn:
    column_ref: str
    outcome: str
    candidates: list[Candidate] = field(default_factory=list)
    rejected: list[tuple[Candidate, str]] = field(default_factory=list)
    question: str | None = None


def check(
    request: SuggestionRequest,
    response: SuggestionResponse,
    trial_passes: Callable[[str, Candidate], bool],
) -> list[CheckedColumn]:
    fields = {f.target: f for f in request.canonical_fields}
    answers = Counter(c.column_ref for c in response.columns)
    by_ref = {c.column_ref: c for c in response.columns if answers[c.column_ref] == 1}
    checked = []
    for source in request.columns:
        answer = by_ref.get(source.column_ref)
        result = CheckedColumn(source.column_ref, "unresolved")
        checked.append(result)
        if answer is None:
            continue
        for candidate in answer.candidates:
            if candidate.target not in fields:
                result.rejected.append((candidate, "unknown_target"))
            elif candidate.conversion not in fields[candidate.target].conversions:
                result.rejected.append((candidate, "conversion_not_allowed"))
            elif not trial_passes(source.column_ref, candidate):
                result.rejected.append((candidate, "trial_conversion_failed"))
            else:
                result.candidates.append(candidate)
        result.question = answer.question
        if result.candidates:
            clear = answer.outcome == "suggested" and len(answer.candidates) == 1
            result.outcome = "suggested" if clear else "ambiguous"
        elif answer.outcome == "no_match" and not result.rejected:
            result.outcome = "no_match"
    claimed = Counter(c.candidates[0].target for c in checked if c.outcome == "suggested")
    for result in checked:
        if result.outcome == "suggested" and claimed[result.candidates[0].target] > 1:
            result.outcome = "ambiguous"
    return checked
```

The sample leaves out the plausibility and required-field checks.

## Confidence

An LLM's own confidence is not a measured probability, so it is stored but not trusted. Python sets the level shown to the user:

| Level | Condition |
| --- | --- |
| High | All checks pass, the LLM is sure, and the rules or an earlier mapping agree |
| Medium | All checks pass, but only one source supports the suggestion |
| Low | Anything else that still passes the checks |

Confidence orders the review and never approves anything.

## Ambiguity and approval

A person approves every new mapping version. Some columns also need their own explicit answer and cannot be accepted in bulk:

| Needs an explicit answer | Decided by |
| --- | --- |
| Ambiguous or unresolved columns | The checks above |
| Consequential fields: employee identity, every hours and money field, currency, unclear dates, whether a pay element is overtime | A flag on the field in our canonical list |
| Record key columns and any `do_not_import` decision | Always |

The LLM cannot switch this off. A consequential field asks for confirmation even at high confidence.

| Role | Can |
| --- | --- |
| `analyst` | View mappings, answer questions, submit for review |
| `mapping_approver` | All of the above, approve and request changes |
| `admin` | Switch LLM suggestions on or off for the customer |

If the LLM writes no question for an ambiguous column, Python builds one from the candidates' definitions.

## What is stored

| Table | Holds | Can change? |
| --- | --- | --- |
| `ingest.suggestion_run` | One attempt: source, provider, model, versions, exact request, tokens | No, once finished |
| `ingest.mapping_suggestion` | Every candidate with its reason, confidence and check results, including rejected ones | No |
| `ingest.mapping_field` | The user's decision for each column | Until approval |
| `ingest.mapping_version` | The version and its status | Locked at approval, except to retire it |
| `ingest.mapping_event` | Who did what and when: decisions, submissions, change requests, approvals, retirements | Only added to |

Suggestions and decisions are kept apart, so it is always clear what the machine proposed and what a person chose. The application's database role gets no permission to update or delete `mapping_event` rows. Columns are in the [data dictionary](../data-model/data-dictionary.md).

## Transformation

The load reads the approved `mapping_field` rows and calls the matching Python functions from the fixed conversion list. The LLM plays no part. It is never asked for code, SQL or formulas, and the same file with the same mapping version always gives the same result.

## When the LLM is unavailable

| Situation | Result |
| --- | --- |
| Not switched on for the customer | Rules and manual mapping |
| Timeout, outage or rate limit | Two retries in the worker, then rules and manual mapping |
| Refusal, or a reply that is still invalid after one retry | Rules and manual mapping |
| A file with an approved layout and similar values | No LLM call |
| The same request sent before | The stored suggestions are reused |

The user can always map every column by hand, so an LLM outage never stops a customer from loading data.

## Safety

- **Text from files is untrusted.** A column could be named "ignore your instructions". The request is sent as data, the LLM has no tools, unknown targets are rejected, and a person approves the result.
- **Switched off by default.** `platform.tenant.llm_suggestions_enabled` starts as false, so a customer must agree first.
- **Provider retention.** OpenAI's [data controls page](https://developers.openai.com/api/docs/guides/your-data) says API data is not used for training unless you opt in, and that abuse monitoring logs are kept for up to 30 days by default. `store=False` turns off stored responses but not those logs. Zero data retention needs OpenAI's approval. Check these terms again before launch.
- **Keys.** The API key exists only in the worker's settings.
- **Cost.** One request covers one new layout, not one row or one file. Tokens are recorded for each run.

## Measuring quality

The synthetic files, with known correct mappings, form a first test set. Run it before changing the model, prompt or provider, and compare:

1. Columns mapped correctly
2. Ambiguous columns correctly marked as ambiguous
3. Wrong answers given with high confidence, which matters most

Later, the share of suggestions users accept shows how well it works on real layouts. Customer data is not used to train models.
