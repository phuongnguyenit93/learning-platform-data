# Verifying Contracts with Usage Examples and Failure Cases

**Chapter:** Contracts and APIs  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

A collaboration contract is only useful when the provider and consumer share the same understanding of how to invoke it, what outcomes to expect, and what can fail. Method signatures or API documentation alone are not enough to prove both sides abide by the same meaning. Contracts must be verified with concrete usage examples, including valid cases, boundary data, and observable errors.

*Contract testing* turns those commitments into executable examples that can be evaluated automatically. Consumers can verify that an implementation satisfies what they need. Providers can verify that their API, adapter, or service returns results and errors as promised. When multiple implementations exist, running the same contract test suite confirms they are interchangeable within the defined behavior.

This lesson shows how to write usage examples as executable specifications, identify failure cases, test error translation in adapters, and choose the right test scope. The goal is to keep contracts clear so components can change independently without forcing callers to guess behavior.

## 1. Contracts Must Be Verified at the Behavioral Level

A contract describes what consumers are permitted to rely on when collaborating with a component. Depending on the API type, a contract may cover:

- public operations and input conditions;
- meaning of results, empty states, and ordering if guaranteed;
- published errors and conditions under which they arise;
- side effects and post-operation state;
- timing, timeout, retry, and idempotency conditions;
- data formats, protocols, and version compatibility rules.

Contract tests focus on what is observable across the boundary. For example, a caller can rely on a valid but unsupported country code raising `DestinationUnsupported`. The caller does not need to know which HTTP library the adapter calls or where configuration is stored.

A test that only checks whether a method exists or returns the right data type is insufficient. Two implementations could both return a `Quote` object, yet one rounds prices before tax while the other rounds after tax. Identical signatures, different meanings.

## 2. Turning Contracts into Usage Examples

Good examples show context, inputs, operations, and expected outcomes. They should be written from the caller's perspective so readers understand how to use the API without opening internal source code.

A usage example should answer four questions:

1. What is the caller trying to accomplish?
2. What data must the caller supply, and what conditions must that data satisfy?
3. What does a successful outcome mean?
4. If conditions fail or a dependency breaks, what does the caller receive and how should it react?

You can lay out a scenario table before writing tests:

| Category | Example | What to Verify |
|---|---|---|
| Basic success | Request quote for a supported destination | Result has exact amount and currency |
| Input normalization | Country code has whitespace or lowercase | Normalization rule is applied consistently |
| Boundary values | Weight is 0, negative, or exceeds limit | API rejects per published input error |
| Unsupported | Valid country code with no shipping route | Caller receives an understandable business error |
| Transient failure | External provider times out | Caller receives a stable infrastructure error to decide retry |
| Malformed response | Provider returns invalid price or currency | Adapter blocks bad data from entering the domain |

Do not turn every implementation detail into an example. Select scenarios representing real guarantees and risks that could cause callers to mishandle outcomes.

## 3. Contract Example: Shipping Quote Service

Suppose an application needs shipping prices based on destination country and parcel weight. The application may use an internal rate table or an external provider. Callers need a uniform contract so they do not have to know how prices are obtained.

The contract for this example specifies:

- Country code is a two-letter code; leading/trailing whitespace is trimmed and letters are uppercased.
- Weight must be a decimal greater than 0 and at most 30 kg.
- A valid but unsupported destination raises `DestinationUnsupported`.
- The returned price is a non-negative amount using a three-uppercase-letter currency code.
- Transient errors from external providers are translated into `QuoteServiceUnavailable`.
- Quoting only reads pricing data and does not create a shipment or reserve carrier capacity.

These limits and error types are part of an illustrative contract. In a real system, they must be confirmed against business rules and provider SLAs.

### 3.1. Public Contract Declaration

```python
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Protocol


class InvalidShipment(ValueError):
    """Invalid quote request data."""


class DestinationUnsupported(Exception):
    """Valid destination without shipping service."""


class QuoteServiceUnavailable(Exception):
    """Unable to fetch quote due to transient failure or invalid response."""


@dataclass(frozen=True)
class Quote:
    amount: Decimal
    currency: str


class ShippingQuotePort(Protocol):
    def quote(self, destination: str, weight_kg: Decimal) -> Quote:
        """Return a shipping quote per contract."""
        ...
```

Public error types help callers distinguish bad input, unsupported destinations, and temporary service failures. Callers do not need to depend on `TimeoutError`, HTTP status codes, or third-party library exceptions.

### 3.2. Shared Input Validation Rules

```python
def normalize_destination(destination: str) -> str:
    if not isinstance(destination, str):
        raise InvalidShipment("destination must be a country code")

    normalized = destination.strip().upper()
    if not re.fullmatch(r"[A-Z]{2}", normalized):
        raise InvalidShipment("destination must be a two-letter country code")
    return normalized


def validate_weight(weight_kg: Decimal) -> None:
    if not isinstance(weight_kg, Decimal):
        raise InvalidShipment("weight_kg must be Decimal")
    if not weight_kg.is_finite() or weight_kg <= 0 or weight_kg > Decimal("30"):
        raise InvalidShipment("weight_kg must be greater than 0 and at most 30")
```

Normalization and input checks execute at the API boundary. Callers therefore do not have to duplicate country-code uppercasing rules or decide which weight values are accepted.

### 3.3. First Implementation: In-Memory Rate Table

```python
class MemoryShippingQuote:
    def __init__(self, rates_per_kg: dict[str, Decimal]):
        self._rates = {}
        for country, rate in rates_per_kg.items():
            normalized = normalize_destination(country)
            if normalized in self._rates:
                raise ValueError(f"duplicate destination: {normalized}")
            if not isinstance(rate, Decimal) or not rate.is_finite() or rate < 0:
                raise ValueError("rates must be finite, non-negative Decimal values")
            self._rates[normalized] = rate

    def quote(self, destination: str, weight_kg: Decimal) -> Quote:
        country = normalize_destination(destination)
        validate_weight(weight_kg)

        try:
            rate = self._rates[country]
        except KeyError:
            raise DestinationUnsupported(country) from None

        amount = (rate * weight_kg).quantize(Decimal("0.01"))
        return Quote(amount=amount, currency="USD")
```

This implementation looks up rates from a dictionary. That structure is an internal detail; callers only see the `quote()` operation and the `Quote` result type.

### 3.4. Second Implementation: Adapter for an External Provider

The adapter translates between the internal contract and the provider's API. In this example, an injected client has a `get_quote()` method returning a dictionary or `None` if the route is unsupported.

```python
class HttpShippingQuoteAdapter:
    def __init__(self, client):
        self._client = client

    def quote(self, destination: str, weight_kg: Decimal) -> Quote:
        country = normalize_destination(destination)
        validate_weight(weight_kg)

        try:
            payload = self._client.get_quote(
                destination=country,
                weight_kg=str(weight_kg),
            )
        except TimeoutError as exc:
            raise QuoteServiceUnavailable("shipping provider timed out") from exc

        if payload is None:
            raise DestinationUnsupported(country)

        try:
            amount = Decimal(payload["amount"])
            currency = payload["currency"]
        except (KeyError, TypeError, InvalidOperation) as exc:
            raise QuoteServiceUnavailable("invalid provider response") from exc

        if (
            not amount.is_finite()
            or amount < 0
            or not isinstance(currency, str)
            or not re.fullmatch(r"[A-Z]{3}", currency)
        ):
            raise QuoteServiceUnavailable("invalid provider response")

        return Quote(amount=amount.quantize(Decimal("0.01")), currency=currency)
```

The adapter validates external responses and translates technical failures into contract errors. If callers had to catch HTTP library exceptions directly or read provider JSON fields, integration details would have leaked across the boundary.

In a real application, the HTTP client also needs connect/read timeouts, authentication, bounded retries, and controlled logging. Those responsibilities belong to the adapter or the infrastructure component owning transport, depending on system organization.

## 4. Writing Contract Tests That Run Across Multiple Implementations

A contract test suite describes the behaviors every implementation of the same contract must satisfy. Rather than writing separate tests checking only each class's internal structure, we run the same usage examples across multiple implementations.

To illustrate, a fake provider client can be used in adapter unit tests:

```python
class FakeRateClient:
    def __init__(self, rates_per_kg, should_timeout=False):
        self._rates = rates_per_kg
        self._should_timeout = should_timeout

    def get_quote(self, destination: str, weight_kg: str):
        if self._should_timeout:
            raise TimeoutError("simulated timeout")

        rate = self._rates.get(destination)
        if rate is None:
            return None

        amount = (rate * Decimal(weight_kg)).quantize(Decimal("0.01"))
        return {"amount": str(amount), "currency": "USD"}
```

With `pytest`, a single fixture can parameterize both implementations:

```python
import pytest


@pytest.fixture(
    params=[
        pytest.param(
            lambda: MemoryShippingQuote({"VN": Decimal("2.00")}),
            id="memory",
        ),
        pytest.param(
            lambda: HttpShippingQuoteAdapter(
                FakeRateClient({"VN": Decimal("2.00")})
            ),
            id="provider-adapter",
        ),
    ]
)
def quote_port(request):
    return request.param()
```

Behavioral tests then use this fixture without knowing which implementation is running:

```python
def test_quote_success_contract(quote_port):
    result = quote_port.quote(" vn ", Decimal("2.5"))

    assert result == Quote(amount=Decimal("5.00"), currency="USD")


@pytest.mark.parametrize(
    "destination, weight",
    [
        ("VNM", Decimal("1")),
        ("VN", Decimal("0")),
        ("VN", Decimal("-1")),
        ("VN", Decimal("30.01")),
    ],
)
def test_invalid_input_contract(quote_port, destination, weight):
    with pytest.raises(InvalidShipment):
        quote_port.quote(destination, weight)


def test_unsupported_destination_contract(quote_port):
    with pytest.raises(DestinationUnsupported):
        quote_port.quote("JP", Decimal("1"))
```

These tests verify success outputs, normalization rules, input bounds, and consistent business errors. When adding a new implementation, register its factory in the fixture to run the same contract suite.

### 4.1. Testing Adapter-Specific Failures

Not all implementations share the same infrastructure failures. An in-memory rate table has no network timeouts, whereas an external adapter can time out. Test how adapters map their specific failures in an additional test suite:

```python
def test_provider_timeout_is_translated():
    port = HttpShippingQuoteAdapter(
        FakeRateClient({"VN": Decimal("2.00")}, should_timeout=True)
    )

    with pytest.raises(QuoteServiceUnavailable) as error:
        port.quote("VN", Decimal("1"))

    assert isinstance(error.value.__cause__, TimeoutError)
```

Malformed responses must also be caught at the adapter:

```python
class BrokenRateClient:
    def get_quote(self, destination: str, weight_kg: str):
        return {"amount": "not-a-number", "currency": "USD"}


def test_malformed_provider_response_is_translated():
    port = HttpShippingQuoteAdapter(BrokenRateClient())

    with pytest.raises(QuoteServiceUnavailable):
        port.quote("VN", Decimal("1"))
```

Shared tests verify the contract seen by callers; adapter-specific tests verify the adapter translates external failures into that contract. Separating them avoids forcing an in-memory implementation to fake network timeouts just to pass an irrelevant test.

## 5. Testing Usage Examples from the Caller's Perspective

Callers should handle error types by business meaning rather than implementation details:

```python
def show_shipping_quote(port: ShippingQuotePort, destination: str, weight: Decimal):
    try:
        quote = port.quote(destination, weight)
    except InvalidShipment:
        return "Invalid shipment information."
    except DestinationUnsupported:
        return "Shipping to this destination is not supported yet."
    except QuoteServiceUnavailable:
        return "Unable to retrieve quote. Please try again later."

    return f"Shipping fee: {quote.amount} {quote.currency}"
```

A usage example like this can become a caller test:

```python
def test_caller_handles_unsupported_destination():
    port = MemoryShippingQuote({"VN": Decimal("2.00")})

    message = show_shipping_quote(port, "JP", Decimal("1"))

    assert message == "Shipping to this destination is not supported yet."
```

This test verifies how the caller uses the contract. It does not need to know whether `MemoryShippingQuote` looks up rates via a dictionary or another structure. If the caller caught `KeyError` instead of `DestinationUnsupported`, it would be coupled to implementation details and could break when switching to another adapter.

Do not catch every exception and return the same generic success or failure message if that prevents the caller from deciding its next action. Input errors must be corrected; unsupported destinations must be communicated; transient errors may allow retries. A good contract distinguishes cases that require different handling.

## 6. Principles for Selecting Failure Cases

A useful failure test list must come from the contract and how callers recover. Cases can be grouped as follows:

| Failure Category | Examples | Contract Behavior to Verify |
|---|---|---|
| Validation errors | Missing required field, bad format, out of bounds | Clear rejection; no side effects created |
| Not found or unsupported | Nonexistent ID, unavailable feature | Return published status or business error |
| State conflict | Resource already updated, version mismatch | Do not silently overwrite; provide conflict resolution |
| Transient failure | Timeout, connection loss, rate limit | Report recognizable error; define retry and wait behavior |
| External system data error | Missing field, wrong type, unexpected status code | Adapter validates and translates error before returning to caller |
| Partial failure | Data saved but event emission failed | Clarify state and recovery or reconciliation mechanism |

For each case, verify at least three things: what error the caller receives, what the system state is after the error, and whether the operation can be retried safely. If a failure can occur after a side effect, check that side effect as well.

### 6.1. Checking State After Failure

A test that only checks an exception was raised can miss severe bugs. For instance, a reservation operation might raise `InsufficientStock` yet still have deducted partial stock. The contract must state whether failures leave changes behind, and tests must inspect post-operation state.

For write APIs, check promised atomicity: either the whole operation succeeds or state remains unchanged; if the system allows partial results, the caller must receive enough info to reconcile.

### 6.2. Checking Retries and Idempotency

A timeout does not prove the receiving side failed to process the request. If a caller resends an order creation or payment command without duplicate protection, two transactions can occur. The contract must specify whether the operation is idempotent, supports an idempotency key, or requires the caller to query status before retrying.

For read-only APIs like quoting, retries are usually lower risk yet still need attempt limits and backoff to avoid load spikes. Tests should verify retry policy in the layer owning that policy rather than repeating identical retry logic in every caller.

## 7. Contracts Between Consumer and Provider

For APIs or networked services, both sides can test the contract from two perspectives:

- **Consumer contract:** the consumer records the requests, responses, and errors it relies on. Tests verify the consumer does not assume extra fields or behaviors outside the contract.
- **Provider contract:** the provider runs matching examples to confirm the real API satisfies the promised requests, responses, status codes, and error rules.

In a consumer-driven contract model, consumers can publish the minimal expectations the provider must satisfy. The provider runs those expectations in its pipeline. This is valuable when many consumers share one API and the provider releases independently.

An HTTP contract can check:

| Element | Example to Verify |
|---|---|
| Method and path | `GET /shipping/quotes` |
| Query or body | `destination` and `weight_kg` conform to schema |
| Success response | HTTP 200, `amount` is numeric, `currency` is a three-letter code |
| Input error | HTTP 400 with stable error code |
| Unsupported | HTTP 404 or explicitly defined business code |
| Transient failure | HTTP 503 or equivalent per contract |
| Compatibility | Old consumers still work when provider adds optional fields |

The HTTP examples above illustrate points needing agreement; specific status codes must be chosen and documented in the actual API. Never leave consumers to infer meaning from undocumented status codes.

Contract tests can use schemas or dedicated tools, yet schemas only validate data shape. Examples verifying meaning are still necessary: is the amount a unit price or total price, is the timestamp UTC or local time, does an error mean retryable or not.

## 8. Avoiding Weak or Overly Brittle Contract Tests

Certain testing habits reduce the value of contract tests:

- **Testing only the happy path:** success-only tests say nothing about what callers receive on invalid input or dependency failure.
- **Checking only data types:** a structurally well-typed response can still carry wrong meaning, wrong units, or wrong state.
- **Testing private details:** tests tied to helper names, internal data structures, or internal call sequences fail on harmless refactors.
- **Mocking the entire system:** mocks can mirror test assumptions and miss an adapter sending wrong requests or mis-mapping responses.
- **Asserting uncommitted details:** tests turn incidental behavior or accidental ordering into rigid API constraints.
- **Ignoring post-failure state:** tests see an exception raised without checking data or side effects.

Keep tests high-level enough to reflect how callers actually use the API, paired with adapter or integration tests verifying integration with external systems. You do not need to mock every class; place test doubles at boundaries where the caller needs isolation.

## 9. Process for Building and Maintaining a Contract Test Suite

When designing or modifying a contract, follow this process:

1. **Identify consumers and usage purposes.** List key callers and the decisions they make based on the API.
2. **Write success examples.** Use realistic data, explicitly stating outcomes, side effects, and defaults.
3. **Write failure examples.** Cover validation, not found, unsupported, conflicts, transient failures, and bad external data where relevant.
4. **Define post-failure state.** Verify whether data changes, whether retries are safe, or whether reconciliation is needed.
5. **Run the same contract suite across all implementations.** Ensure adapters, fakes, and substitute implementations share the same public semantics.
6. **Verify both consumer and provider.** For distributed APIs, confirm both the requests/responses consumers require and the real behavior the provider delivers.
7. **Integrate tests into the pipeline.** Run automatically on API, adapter, or implementation changes to catch violations before release.
8. **Manage contract changes.** When commitments must change, update docs, versions, and consumers under a clear compatibility plan.

During code reviews, ask how each important test maps to a specific contract guarantee. If you cannot articulate what contract rule a test protects, it may be testing an unnecessary detail.

## 10. Conclusion

Verifying contracts with usage examples and failure cases turns collaboration expectations into executable evidence. Success examples verify callers use the API properly; failure examples verify consistent responses on invalid inputs, unsupported features, or dependency failures. Checking post-failure state and retryability catches bugs that merely asserting an exception is thrown will miss.

Write contract tests through the public surface, run the same suite across alternative implementations, and verify both consumer and provider over network boundaries. A strong contract clearly states data, outcomes, errors, and semantics to keep stable—allowing components to evolve internally while collaborators continue understanding and using them the same way.
