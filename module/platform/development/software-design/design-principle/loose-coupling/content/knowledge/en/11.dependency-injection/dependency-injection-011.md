# Identifying Semantic Coupling Remaining After Applying Dependency Injection

**Chapter:** Dependency Injection  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Dependency Injection (DI) helps a component receive dependencies from outside instead of creating or looking up implementations itself. As a result, instantiation becomes more centralized, callers can swap implementations, and unit tests can pass fakes. However, DI only changes how objects are supplied. It does not automatically guarantee that two components agree on the meaning of data, states, errors, or the effects of an operation.

A service might receive `PaymentGateway` via its constructor without importing a provider's SDK, yet still rely on assumptions that `amount` is always in VND, `SUCCESS` means funds have been settled, a timeout means the transaction failed, or calling `charge()` twice does not create two charges. Those assumptions create **semantic coupling**. They exist in how the two sides interpret the contract, even when the dependency has been injected through an interface.

This lesson helps identify semantic coupling remaining after DI, distinguish structural contracts from semantic contracts, design explicit data types and states, translate external system semantics in adapters, and verify replaceability with contract tests.

## 1. DI changes how dependencies are supplied, not what they mean

Consider the following service:

```python
class PaymentService:
    def __init__(self, gateway):
        self._gateway = gateway

    def pay(self, order_id, amount):
        result = self._gateway.charge(order_id, amount)
        if result["status"] == "SUCCESS":
            return "paid"
        return "failed"
```

`PaymentService` does not create concrete clients itself. A real gateway or a fake can be passed into the constructor. That is the benefit of DI.

Yet the service still rests on several unstated assumptions:

- which currency unit `amount` uses and how it is represented;
- whether `SUCCESS` is an application-defined status or a provider-specific status string;
- whether all other statuses mean failure or could mean still processing;
- whether a timeout error means the transaction never happened or the outcome is undetermined;
- whether calling `charge()` again creates a new transaction or is recognized as the same request;
- whether `order_id` alone uniquely identifies one payment attempt or whether a separate idempotency key is needed.

Two implementations can both have a `charge(order_id, amount)` method and both return a dictionary, yet interpret them differently. One gateway returns `SUCCESS` after the provider confirms funds were captured; another returns `SUCCESS` as soon as the request is accepted into a queue. If the service treats both as paid, swapping implementations can break business logic.

Therefore, distinguish two questions:

1. **How is the dependency supplied?** This is a DI question.
2. **What do the parties commit to and understand the operation to mean?** This is a semantic contract question.

DI clarifies instantiation relationships. A semantic contract clarifies how collaboration works.

## 2. Where does semantic coupling usually hide?

Semantic coupling appears when one side relies on how the other side interprets data or behavior. Common forms include:

| Coupling form | Example assumption | Risk when swapping implementations |
|---|---|---|
| Units and data conventions | `amount=100` might mean 100 VND or 100 cents | Miscalculating money, duration, size, or rates |
| Statuses | `SUCCESS` means completed in one provider yet only accepted in another | Transitioning business state prematurely |
| Default values | Missing `currency` is assumed VND in one place, USD in another | Type-valid data that is business-invalid |
| Nulls and empty values | `None` means unknown, nonexistent, or not applicable | Callers mishandle missing data cases |
| Errors and retryability | Timeout is treated as a definitive failure | Resending operations with side effects |
| Ordering and timing | `save()` returns after commit in implementation A, yet only writes to a unit of work in B | Callers read data before it is durably persisted |
| Idempotency | Sending the same command twice yields one outcome or two outcomes | Duplicate orders, charges, or emitted events |
| Consistency | Returned data reflects immediate updates or eventual consistency after a delay | Reports or decisions based on stale data |
| Result ordering | List is sorted chronologically or in arbitrary order | UI or algorithms depend on accidental ordering |

Interface signatures typically express method names and basic data types. Commitments about meaning must be further specified via domain types, documentation, usage examples, preconditions/postconditions, and tests.

## 3. Structural contracts vs. semantic contracts

A **structural contract** states which operations, parameters, and return types a component has. A **semantic contract** explains what those values represent and what behaviors callers are permitted to rely on.

For example, two implementations satisfy the same signature:

```python
class PaymentGateway(Protocol):
    def charge(self, order_id: str, amount: int) -> dict:
        ...
```

The signature does not answer:

- whether `amount` is in minor currency units or display units;
- which values `dict["status"]` can take;
- when a transaction is considered finalized;
- which exceptions can be raised;
- whether a timeout leaves an undetermined outcome;
- whether calling again with the same `order_id` is safe.

A good semantic contract does not have to be long. It needs to state the points that affect caller decisions. Purely internal details, such as how an SDK signs HTTP requests, can stay inside the adapter.

### 3.1. Preconditions and postconditions

For each operation, specify:

- **Preconditions:** how inputs must be valid, what permissions the caller needs, and what state allows the operation.
- **Success outcome:** what has actually happened when the method returns.
- **Incomplete outcome:** how in-progress or undetermined outcomes are represented.
- **Error conditions:** which errors are business errors, infrastructure errors, or contract errors.
- **Side effects:** which data, resources, or events may have changed.
- **Repeatability:** whether resending the same request causes additional side effects or returns the same outcome.

For example, `save(order)` can carry two different meanings: staging changes in an ORM's memory awaiting transaction commit, or committing immediately to the database. If the caller relies on durability right when the method returns, those two implementations are not interchangeable unless the contract clarifies it.

### 3.2. Contracts should not depend on provider terminology

If a port exposes `AUTHORIZED`, `CAPTURED`, `SETTLED` statuses from a specific SDK, callers must understand the provider's model. Switching to another provider may lack a one-to-one mapping.

The contract should use concepts the application needs, such as `PaymentStatus.CAPTURED`, `AUTHORIZED`, `DECLINED`, `PENDING`, or `UNKNOWN`. The adapter is responsible for mapping external terminology to internal semantics, while handling cases that cannot be mapped safely.

## 4. Example: injecting a payment gateway yet retaining semantic coupling

Suppose a retail system injects a gateway into `CheckoutService`:

```python
class CheckoutService:
    def __init__(self, payment_gateway):
        self._payment_gateway = payment_gateway

    def checkout(self, order):
        response = self._payment_gateway.charge(
            order.id,
            int(order.total * 100),
        )
        if response["status"] == "SUCCESS":
            order.mark_paid(response["transaction_id"])
        else:
            order.mark_payment_failed()
```

The service has its dependency injected, yet remains tied to the gateway's specific conventions:

1. Multiplying the amount by 100 assumes every currency has two decimal places.
2. The value `SUCCESS` is treated as funds fully collected.
3. Every other status is treated as failure, including `PENDING`.
4. There is no idempotency key, so retries can create a second charge.
5. `transaction_id` is assumed always present on success.

This is remaining semantic coupling. Swapping SDKs or injecting another fake will not resolve it as long as the contract carries these assumptions.

## 5. Designing ports around application semantics

Instead of passing untyped dictionaries and unitless integers, express business concepts with explicit types.

### 5.1. Defining domain types

```python
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Protocol


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

    def __post_init__(self):
        if not isinstance(self.amount, Decimal):
            raise TypeError("amount must be Decimal")
        if not self.amount.is_finite() or self.amount < 0:
            raise ValueError("amount must be finite and non-negative")
        if (
            len(self.currency) != 3
            or not self.currency.isascii()
            or not self.currency.isalpha()
            or self.currency != self.currency.upper()
        ):
            raise ValueError("currency must be an uppercase three-letter code")


class PaymentStatus(Enum):
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    DECLINED = "declined"
    PENDING = "pending"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class PaymentRequest:
    order_id: str
    amount: Money
    idempotency_key: str


@dataclass(frozen=True)
class PaymentOutcome:
    status: PaymentStatus
    transaction_id: str | None = None


class PaymentGateway(Protocol):
    def charge(self, request: PaymentRequest) -> PaymentOutcome:
        """Execute or accept a payment request according to the application contract."""
        ...
```

These types make currency units explicit via `Money`, states explicit via `PaymentStatus`, and duplicate prevention explicit via `idempotency_key`. `UNKNOWN` represents cases where the outcome could not be determined; it does not mean `DECLINED`.

In a real system, define decimal precision rules per currency, rounding behavior, and the uniqueness scope of idempotency keys. The example above checks only basic structure; currency code validation should check against the catalog of currencies supported by the application.

### 5.2. Use cases rely on defined meanings

```python
class CheckoutService:
    def __init__(self, payment_gateway: PaymentGateway):
        self._payment_gateway = payment_gateway

    def checkout(self, order):
        request = PaymentRequest(
            order_id=order.id,
            amount=Money(order.total, order.currency),
            idempotency_key=f"checkout:{order.id}",
        )
        outcome = self._payment_gateway.charge(request)

        if outcome.status is PaymentStatus.CAPTURED:
            order.mark_paid(outcome.transaction_id)
        elif outcome.status is PaymentStatus.AUTHORIZED:
            order.mark_payment_authorized(outcome.transaction_id)
        elif outcome.status is PaymentStatus.DECLINED:
            order.mark_payment_declined()
        elif outcome.status is PaymentStatus.PENDING:
            order.mark_payment_pending()
        else:
            order.mark_payment_unknown()
```

The use case does not know whether the provider uses minor units, `captured` vs. `authorized` terminology, or which SDK exception represents a timeout. It makes decisions based on the business states published by the contract.

`PENDING` and `UNKNOWN` are kept separate because their meanings differ. `PENDING` indicates the request was accepted and is not yet complete under the contract. `UNKNOWN` indicates the caller lacks sufficient evidence to conclude whether the request was executed. In neither case should the order be marked paid or definitively failed.

## 6. Adapters translate provider semantics

The adapter is the right place to translate provider-specific units, field names, statuses, and errors into the application contract.

For example, suppose the provider returns:

- `captured`: funds have been collected;
- `authorized`: funds are only authorized;
- `processing`: request is being processed;
- `rejected`: request was declined.

The example application maps `captured` to `CAPTURED` and `authorized` to `AUTHORIZED`. These two states remain separate because authorization does not yet mean funds have been collected.

```python
class ProviderPaymentAdapter:
    def __init__(self, client):
        self._client = client

    def charge(self, request: PaymentRequest) -> PaymentOutcome:
        try:
            response = self._client.create_charge(
                reference=request.order_id,
                amount_minor_units=to_minor_units(request.amount),
                currency=request.amount.currency,
                idempotency_key=request.idempotency_key,
            )
        except TimeoutError:
            # Unknown whether the provider processed it; caller must reconcile.
            return PaymentOutcome(status=PaymentStatus.UNKNOWN)

        status_map = {
            "captured": PaymentStatus.CAPTURED,
            "authorized": PaymentStatus.AUTHORIZED,
            "rejected": PaymentStatus.DECLINED,
            "processing": PaymentStatus.PENDING,
        }

        try:
            status = status_map[response["status"]]
            transaction_id = response.get("transaction_id")
        except (KeyError, TypeError) as exc:
            raise PaymentProviderContractError("invalid payment response") from exc

        if status in {PaymentStatus.CAPTURED, PaymentStatus.AUTHORIZED} and not transaction_id:
            raise PaymentProviderContractError(
                "completed or authorized payment must include transaction_id"
            )

        return PaymentOutcome(
            status=status,
            transaction_id=transaction_id,
        )
```

`to_minor_units()` must apply well-defined currency rules, not default to multiplying by 100 for every currency. The adapter must also handle new or unrecognized statuses according to a published policy. Never silently map an unknown status to `DECLINED`, as that could cause callers to make wrong business decisions.

The example above illustrates mapping principles; real adapters must distinguish authentication failures, business rejections, transient errors, and invalid responses per provider documentation. When a timeout occurs, the idempotency key must be retained to query or retry according to the provider's contract.

## 7. Common forms of semantic coupling remaining after DI

### 7.1. Units of measure and representation

A port accepting `int amount` remains ambiguous without knowing whether it is VND, cents, or the minor unit of a currency. Likewise, `duration=30` could be seconds or minutes; `weight=5` could be kilograms or pounds.

Reduce ambiguity with value objects naming units, such as `Money`, `DurationSeconds`, `WeightKg`, or dedicated types for identifiers. If creating a separate class is unnecessary, parameter names and documentation must still state the unit.

### 7.2. States and state transitions

A string like `completed` can mean different things across modules. A completed order, a completed payment, and a completed delivery are three different states. Do not use a single generic string and let each caller interpret it differently.

Use domain-specific enums or state types, define valid transitions, and specify who is allowed to change state. If two domains have different lifecycles, keep separate state models and map at the boundary.

### 7.3. Nulls, missing data, and defaults

`None`, omitted fields, and empty strings can carry different meanings:

- value unknown;
- not supplied by the user;
- not applicable;
- record does not exist;
- value was cleared.

If one implementation returns `None` for "not found" while another returns an empty object, callers end up needing to know implementation details. Contracts must specify clearly whether optional result types, `NotFound` errors, or explicit domain states are used.

### 7.4. Errors and recoverability

A generic exception like `RuntimeError` does not tell the caller whether to fix input data, retry, or reconcile. DI does not make SDK exceptions a stable contract.

Adapters should translate technical errors into meaningful internal error categories: input errors, business rejections, transient errors, and undetermined outcomes. Only retry when the contract confirms the operation is safe or an idempotency mechanism is in place.

### 7.5. Ordering, consistency, and completion timing

An injected repository may return already-committed data or only write to an open transaction. A message publisher may return after enqueuing a message or after the broker confirms durable storage. A cache may return stale data within an allowed window.

Callers need to know guarantees meaningful to business logic: when data is considered persisted, whether events can be delivered redundantly, how stale reads may be, and what ordering is guaranteed. Otherwise, two implementations with identical signatures may still not be interchangeable.

## 8. Verifying semantics with contract tests

Contract tests should verify what callers are entitled to rely on, not just method names or return types. For a payment port, key examples include:

1. Amounts and currencies are passed with accurate semantics.
2. `CAPTURED` is returned only when funds are collected per contract; `AUTHORIZED` remains distinct.
3. `DECLINED`, `PENDING`, and `UNKNOWN` are not collapsed into one status.
4. Success outcomes include a transaction reference if the contract requires it.
5. Repeating the same idempotency key does not create two independent transactions.
6. Timeouts are not interpreted as definitive failures if the provider may have processed the request.
7. Unrecognized statuses or responses are handled according to the contract's error policy.

Example use case test:

```python
class FakePaymentGateway:
    def __init__(self, outcome):
        self.outcome = outcome
        self.requests = []

    def charge(self, request):
        self.requests.append(request)
        return self.outcome


def test_checkout_preserves_payment_semantics(order):
    gateway = FakePaymentGateway(
        PaymentOutcome(
            status=PaymentStatus.PENDING,
            transaction_id="txn-123",
        )
    )
    service = CheckoutService(gateway)

    service.checkout(order)

    assert order.payment_status is PaymentStatus.PENDING
    assert gateway.requests[0].amount.currency == order.currency
    assert gateway.requests[0].idempotency_key == f"checkout:{order.id}"
```

This test verifies that the use case treats `PENDING` as in-progress rather than marking the order paid. Another test should verify that `UNKNOWN` triggers reconciliation rather than blind retries.

### 8.1. Running the same contract suite across multiple adapters

If there are two payment adapters, say provider A and provider B, run the same contract examples against both. The adapters may use different APIs while still having to satisfy the same semantics required by the application.

A test suite can be structured with a fixture factory:

```python
@pytest.fixture(params=["provider_a", "provider_b"])
def payment_gateway(request):
    if request.param == "provider_a":
        return build_provider_a_adapter(test_config_a())
    return build_provider_b_adapter(test_config_b())


def test_captured_payment_contract(payment_gateway, valid_payment_request):
    outcome = payment_gateway.charge(valid_payment_request)

    assert outcome.status is PaymentStatus.CAPTURED
    assert outcome.transaction_id
```

In practice, integration tests need sandboxes or reliable emulators for each provider. Not every test must make network calls: adapter unit tests can use fake clients to check mapping, while a focused set of integration tests verifies real communication.

### 8.2. Consumer-driven contracts and usage examples

Consumer-driven contracts record the requests, responses, and errors a consumer actually uses. Providers or adapters are verified to ensure those expectations are met.

For internal APIs, usage examples can serve as executable documentation. For HTTP or message APIs, schemas validate payload structure, yet semantic tests are still needed for units, statuses, timing, and retry behavior. A valid schema does not prove that `status="accepted"` means funds have been collected.

## 9. Ways to reduce semantic coupling

Several practices can be applied as appropriate:

1. **Use the domain's language.** Name ports and states after what the application needs, rather than copying names from SDKs.
2. **Use semantically rich data types.** Represent money, units, identifiers, states, and outcomes with meaningful types.
3. **Define errors and undetermined states.** Do not collapse timeouts, rejections, and bad-data errors into one generic outcome.
4. **Clarify side effects.** State whether an operation is committed, queued, or merely accepted.
5. **Specify idempotency and ordering.** Define when callers may retry, whether messages can duplicate, or whether results have stable ordering.
6. **Map at the adapter.** Translate external units, statuses, responses, and exceptions into internal contracts.
7. **Contract-test every implementation.** The same set of examples must verify adapters uphold identical semantics.
8. **Manage contract changes.** When meaning changes, evaluate consumers, API versions, and migration paths.

There is no need to create a new abstraction for every single value. A dedicated type helps when it prevents confusion or protects an important rule. If an interface merely renames methods while forcing callers to understand provider semantics, the abstraction has not solved the real problem.

## 10. Process for reviewing an already-injected dependency

When reviewing a component receiving dependencies via constructor or parameters, inspect in order:

1. **Identify the concrete dependency and published contract.** List operations, data types, errors, and outcomes the caller uses.
2. **Find semantic assumptions in the caller.** Look for status string comparisons, unit multiplications/divisions, default values, `None` handling, retries, and call ordering.
3. **Ask whether another implementation could interpret them differently.** Compare at least two implementations or a fake against a real adapter.
4. **Put meaning into the contract.** Add domain types, enums, preconditions/postconditions, and error rules as needed.
5. **Move external details into the adapter.** Keep callers free of provider payloads, exceptions, or terminology.
6. **Write contract tests.** Cover success, decline, pending, timeout, invalid data, and repeatability as relevant.
7. **Verify implementation substitution.** Run the same test suite and confirm the caller needs no logic changes solely because the adapter was swapped.

A helpful review question is: *If the implementation were replaced by a component honoring the exact same signature yet using different conventions, would the caller still interpret outcomes accurately?* If the answer is no, look for unstated semantic assumptions.

## 11. When does DI not yet need a separate abstraction?

Not every injected dependency needs a new port or an elaborate set of types. If a helper is pure, stable, and resides within the same ownership boundary, passing it directly can be simpler.

Invest in semantic contracts when:

- there are multiple implementations or potential provider changes;
- callers make business decisions based on returned statuses;
- data has units, formats, or conversion rules prone to confusion;
- operations have side effects, retries, or undetermined outcomes;
- teams develop independently and need aligned expectations;
- current test doubles fail to simulate critical behavior of real implementations.

If there is only one implementation and no boundary of variation, a concrete class can still be used. Yet that class still needs a clear API and semantics; not using an interface is no reason to skip defining a contract.

## 12. Conclusion

Dependency Injection clarifies how a component receives dependencies and makes swapping implementations more convenient. It does not by itself eliminate semantic coupling: callers can still depend on units, statuses, errors, side effects, ordering, and consistency guarantees implicitly supplied by an implementation.

To reduce semantic coupling, define contracts in the application's language, represent important concepts with explicit data types, translate external system conventions in adapters, and test behavior across all implementations. When you do, DI does not just make swapping objects easier; components can genuinely collaborate reliably through a stable contract.
