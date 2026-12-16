# Identifying Abstractions That Still Leak Provider Details

Adding an interface or wrapper around an SDK does not guarantee a loosely coupled boundary. An abstraction can carry a neutral name yet still force consumers to know which endpoint the provider uses, which status codes, response shapes, pagination rules, or retry policies apply. In that case, provider details have merely moved through an intermediate layer without being hidden.

For example, Checkout calls `PaymentGateway` instead of calling the SDK directly. Yet `PaymentGateway` returns raw `ProviderPaymentIntent` objects, requires callers to pass `providerCustomerId`, and throws SDK-specific exceptions. The caller still depends on the provider despite the signature bearing the name `PaymentGateway`.

A good abstraction should be judged by **the knowledge it forces the consumer to possess**. If the caller must understand concepts, data types, or behaviors that exist solely because of one specific provider, the abstraction still leaks implementation details. This lesson helps identify those leak forms, distinguish them from genuine business differences, design contracts around caller needs, and test so adapters keep all provider-specific knowledge at the right boundary.

## 1. When Does an Abstraction Still Leak the Provider?

An abstraction is a contract created so consumers depend on a needed capability rather than a concrete implementation. Yet an interface helps only if it eliminates unnecessary knowledge.

Consider this interface:

~~~python
class PaymentGateway(Protocol):
    def create_payment_intent(
        self,
        amount,
        currency,
        customer,
        confirm=True,
    ):
        ...
~~~

The class name sounds generic, yet the method still bears the imprint of a specific SDK:

- `payment intent` is a provider-coined concept;
- callers must know `amount` is specified in the currency's minor units;
- `customer` may have to be an identifier from the provider's system;
- `confirm` triggers an SDK-specific workflow;
- the return value may be the provider's response type and statuses.

If switching providers forces editing every caller because these concepts change, the abstraction has not protected business policy.

### 1.1. Core Warning Signs

An abstraction may be leaking provider details if:

- callers must import SDK packages or data types;
- method names, parameters, or result fields match terminology unique to the external API;
- callers must construct URLs, endpoints, headers, query parameters, or payloads following the provider's protocol;
- callers must understand provider-specific status codes, error codes, or exceptions;
- callers must handle pagination, retries, token refreshes, or rate limits the SDK's way;
- callers store internal provider identifiers as if they were business identifiers;
- changing providers forces modifying multiple business modules even though business requirements did not change;
- test fakes for the abstraction have to simulate SDK response shapes or SDK-specific behavior to test callers.

A generic name like `PaymentGateway`, `StorageClient`, or `NotificationService` is insufficient proof of independence. Inspect full signatures, data types, errors, and behavioral semantics.

### 1.2. Quick Litmus Test

Imagine replacing the current provider with an alternative solution. If consumers must change because:

- a provider enum changed names;
- the response structure no longer matches;
- error codes or exceptions differ;
- pagination or retry mechanics differ;
- customer or resource identifiers differ;
- a technical parameter no longer exists;

then the abstraction leaks provider-owned knowledge. If changes stay inside the adapter while the business contract remains satisfied, the boundary is doing its job.

## 2. Common Layers Where Leaks Occur

Provider details can surface in many places, not just class names.

| Location | Leak Sign | What Callers Are Forced to Know |
|---|---|---|
| Names and signatures | `createPaymentIntent`, `bucketVersion`, `providerCustomerId` | Provider terminology and model |
| Input/output types | SDK requests, responses, entities, or enums | External packages and data structures |
| Errors | `ProviderTimeout`, `SdkRateLimitError` | Provider-specific exceptions and error codes |
| Protocol | URLs, endpoints, headers, queries, HTTP statuses | How to call the provider's API |
| Operations | Retry tokens, cursors, backoff, webhook secrets | Integration-specific operational mechanics |
| Identifiers | Provider-assigned IDs passed throughout every module | How the provider manages resources |
| Semantics | Success or completion defined by provider rules | Provider lifecycle and guarantees |
| Configuration | SDK clients, credentials, regions, account objects | How the provider initializes and authenticates |

Multiple leak categories can appear at once. A wrapper might hide response types while still exposing error codes, or hide endpoints while forcing callers to manage cursors.

## 3. Leaks in Method Names and Signatures

Method names are often the easiest place to spot leaks. When an abstraction's names mirror the external API, check whether it describes the caller's needs or merely forwards calls.

### 3.1. Method Names Bearing SDK Imprints

Example:

~~~python
class PaymentPort(Protocol):
    def payment_intents_create(self, **params): ...
    def payment_intents_confirm(self, intent_id, **params): ...
    def payment_intents_capture(self, intent_id, **params): ...
~~~

Callers still have to understand the `PaymentIntent` resource, call ordering, and how SDK parameters are passed. The class name changed, yet the interaction model did not.

A needs-driven contract could be:

~~~python
class PaymentPort(Protocol):
    def authorize(self, request: PaymentAuthorization) -> AuthorizationResult:
        ...

    def capture(
        self,
        authorization_id: AuthorizationId,
        amount: Money,
    ) -> CaptureResult:
        ...

    def void(self, authorization_id: AuthorizationId) -> VoidResult:
        ...
~~~

The new names describe behaviors the application needs. The contract still must define clearly whether `authorize` holds a limit or captures funds, whether `capture` collects an authorized amount or something else, and in which states `void` can execute.

### 3.2. Provider Parameters Appearing in the Interface

Parameters like `expand`, `connected_account`, `idempotency_key_header`, `payment_intent_id`, or `provider_region` can be API-specific details.

Not every technical parameter must be stripped away. If a requirement like an idempotency ID or processing region matters to the business or system guarantees, the abstraction may need to express it. However, its name, type, and meaning should belong to the application contract.

Example:

~~~python
@dataclass(frozen=True)
class PaymentAuthorization:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId
~~~

The adapter can convert `request_id` into whatever header or parameter the provider requires. Callers know only that it identifies a payment intent, and the contract must state the deduplication guarantees.

### 3.3. Generic Signatures That Still Leak

A wrapper might accept dictionaries to avoid exposing SDK types:

~~~python
class PaymentPort(Protocol):
    def execute(self, operation: str, params: dict) -> dict:
        ...
~~~

This does not make callers more independent. Callers still must know which operations are supported, which keys to pass, and which response keys will come back. Constraints are simply pushed to runtime and external documentation.

When behaviors are known, express them with concrete methods and data types. A generic abstraction fits only when the domain genuinely needs an open set of operations with a clear contract for that extension mechanism.

## 4. Leaks Through Data Types and Identifiers

Even when method names are neutral, input and output types can still expose the provider.

### 4.1. Returning Raw SDK Responses

~~~python
class PaymentGateway:
    def capture(self, payment_id) -> ProviderPaymentIntent:
        return self._client.PaymentIntent.capture(payment_id)
~~~

Callers can start reading:

- `response.status`;
- `response.latest_charge`;
- `response.payment_method`;
- `response.last_payment_error`;
- attributes or methods unique to the SDK.

When the SDK changes structure or another provider uses a different model, callers must be edited.

Convert the response into an outcome the caller needs:

~~~python
@dataclass(frozen=True)
class CaptureResult:
    status: CaptureStatus
    transaction_id: TransactionId | None
    captured_amount: Money | None
~~~

The adapter reads the SDK response, determines its meaning, and constructs `CaptureResult`. Expose only the fields callers need to proceed with the workflow.

### 4.2. Provider Identifiers Used as Business Identifiers

A system might store `provider_customer_id` or `provider_payment_intent_id` and pass those values across multiple modules. This couples those modules to how the provider identifies resources.

Distinguish among:

- `CustomerId`: application-owned customer identifier;
- `PaymentId`: payment identifier within the application's domain;
- `ProviderReference`: reference needed by the adapter to look up an external resource.

`ProviderReference` can be stored inside the adapter or an integration model owned by Payments. Business callers should generally work with application `PaymentId` or `AuthorizationId` values.

There is no need to hide every provider-issued ID. If an ID is needed for reconciliation, auditing, or customer support, it can be exposed as a named external reference with a clear purpose. However, it should not serve as the primary key across the entire domain when the application does not own its lifecycle.

### 4.3. Nested Provider Data Structures

A seemingly neutral response can still carry fields like:

~~~json
{
  "status": "authorized",
  "provider_data": {
    "payment_intent": {
      "latest_charge": "ch_123",
      "capture_method": "manual"
    }
  }
}
~~~

The `provider_data` field opens a backdoor for callers to keep depending on provider structures. If provider-specific data is needed for operations or reconciliation, expose it via a dedicated integration API with clear ownership rather than embedding it in every business result.

## 5. Leaks Through Statuses, Errors, and Semantics

This group of leaks is subtle because data types may appear neutral while meanings remain provider-bound.

### 5.1. Provider Status Enums

Example:

~~~python
class PaymentStatus(Enum):
    REQUIRES_PAYMENT_METHOD = "requires_payment_method"
    REQUIRES_ACTION = "requires_action"
    REQUIRES_CONFIRMATION = "requires_confirmation"
    REQUIRES_CAPTURE = "requires_capture"
    PROCESSING = "processing"
    SUCCEEDED = "succeeded"
~~~

If these are raw statuses from an SDK, callers depend on that provider's payment lifecycle. Another provider may use different statuses or combine them.

Identify the business decisions callers genuinely need to make:

- cannot proceed yet due to missing info or authentication;
- authorized;
- captured;
- awaiting outcome;
- declined;
- cancelled or completed under specific conditions.

Define statuses belonging to the application contract and map from each provider. Avoid collapsing statuses if they carry distinct workflow meanings.

### 5.2. Provider Error Codes and Exceptions

If callers must catch `ProviderCardError`, `SdkRateLimitError`, or inspect API error codes, the abstraction does not shield errors.

The contract can publish:

- `PaymentDeclined`: payment was declined;
- `PaymentActionRequired`: further customer action required;
- `PaymentTemporarilyUnavailable`: eligible for retry per policy;
- `PaymentResultUnknown`: cannot verify whether the operation completed.

The adapter translates technical errors into these contract errors or results while keeping the original exception as the internal cause for diagnostics.

### 5.3. Same Word, Different Guarantees

One provider might return `succeeded` when money is captured; another might use `completed` when only authorization finishes. If an adapter maps both to `PAID`, the application could confirm orders before funds are actually collected.

Distinguish concepts carefully:

| Business Concept | Meaning to Confirm |
|---|---|
| Authorized | Provider approved or placed a hold per contract |
| Captured | Funds have been collected under agreed guarantees |
| Settled | Transaction reconciled or funds settled in the system's exact sense |
| Pending | No final outcome yet |
| Declined | Request was rejected |

Neutral names alone are insufficient. Contracts must specify conditions and timing so callers know which step can safely follow.

### 5.4. Timeouts and Undetermined Outcomes

A timeout does not prove an operation failed. The provider may have processed the request while the response never reached the caller. If an abstraction simply returns a generic error encouraging retries, callers can create duplicate side effects.

If the business needs safe retries, the contract must define:

- a unique request identifier;
- how same identifier + same content is handled;
- how same identifier + different content is handled;
- how to query the outcome of a prior intent;
- the deduplication guarantee window;
- which states count as undetermined.

The adapter translates provider-specific idempotency mechanisms into guarantees the application requires. If a provider lacks that guarantee, do not pretend the abstraction provides it.

## 6. Leaks Through Operational Mechanics

An abstraction can hide request APIs yet still require callers to drive the provider's operational mechanisms.

### 6.1. Pagination

An API might expose:

~~~python
class CustomerDirectory(Protocol):
    def list_customers(self, starting_after: str, limit: int):
        ...
~~~

`starting_after` may be a provider-specific cursor. If callers must hold cursors, understand next-page rules, and parse provider responses, pagination details have leaked.

The contract can use an application-owned page model:

~~~python
@dataclass(frozen=True)
class PageRequest:
    page_size: int
    continuation_token: str | None = None

@dataclass(frozen=True)
class Page:
    items: tuple[CustomerSummary, ...]
    next_token: str | None
~~~

The adapter converts the application's continuation token to the provider's cursor and back. If callers do not need manual pagination control and simply iterate over all items, provide an iterator or a more suitable query operation.

Continuation tokens should be treated as opaque values: callers store and return them per the contract without parsing internal structures. If tokens could contain sensitive info or provider bindings, the adapter must handle encryption, expiration, and compatibility.

### 6.2. Retries and Rate Limits

If callers must inspect `ProviderRateLimit`, read `Retry-After` headers, calculate backoff themselves, or recognize HTTP 429, operational logic has escaped the adapter.

Determine who owns retry policies:

- adapters may retry transient connection errors when the operation is safe;
- the application may orchestrate retries when it is a business decision or long-running process;
- callers should receive retry details only when they must make an informed decision.

Never blindly retry all errors. Non-idempotent operations can cause duplicate side effects; authentication or invalid-input errors usually cannot be resolved by retrying. Contracts must state conditions and bounds.

### 6.3. Webhooks and Signatures

A business abstraction should not require Checkout to verify webhook signatures using a provider's custom algorithm or parse provider-specific headers.

The adapter receives the webhook, verifies the signature with the proper secret, checks the sender origin, and converts the payload into an application-contract event. The core receives `PaymentCaptured` or `PaymentDeclined` under defined semantics.

If an event fails verification or cannot be mapped safely, the adapter must reject it or route it to error handling. Never turn unverified payloads into trusted business events.

### 6.4. Configuration and Authentication

If a business service's constructor accepts `ProviderSdkClient`, `ProviderCredentials`, or `ProviderRegion`, the abstraction leaks integration mechanics.

Credentials, endpoints, regions, account contexts, and client lifecycles typically belong in the composition root or adapter. Business callers need only capabilities like `PaymentPort`. If a tenant or account is a business concept requiring selection, model it with an application identifier and let the adapter map it to the provider account.

## 7. Distinguishing Provider Details from Real Business Differences

Not every difference between providers should be hidden. An abstraction must never drop information the business needs to make sound decisions.

### 7.1. Technical Details That Can Be Translated

Usually safe to keep inside adapters:

- URLs, HTTP methods, headers, and query parameters;
- provider JSON field names;
- SDK request/response classes;
- technical exceptions and error codes;
- pagination cursors;
- authentication and token refresh flows;
- convertible timestamp formats or transport units;
- connections, pooling, and serialization mechanics.

### 7.2. Capability Differences Affecting Business Logic

Some differences change business decisions or guarantees:

- provider A supports authorize-then-capture, while provider B only charges immediately;
- provider A supports idempotency on refunds, while provider B does not;
- provider A returns synchronous results, while provider B delivers outcomes only via webhook;
- provider A allows voiding authorizations, while provider B disallows it past a certain state;
- provider A guarantees atomic reservations, while provider B returns approximate stock counts.

These differences cannot be hidden behind an adapter when they affect workflows. There are three options:

1. Choose a common contract at the lowest guarantee level all implementations genuinely satisfy.
2. Expose an optional capability or separate contract for workflows needing the special feature.
3. Decline to support providers failing mandatory requirements.

Never define a seemingly unified interface where one implementation gives stronger guarantees than another without callers being able to tell.

### 7.3. Capabilities Should Not Become Provider Flags

A leaky design:

~~~python
if gateway.provider_name == "ProviderA":
    gateway.capture_later(...)
else:
    gateway.charge_now(...)
~~~

Callers must know provider names and branch by vendor. If deferred capture is a business requirement, represent that capability with a dedicated contract:

~~~python
class DeferredCapturePort(Protocol):
    def capture_authorized(
        self,
        authorization_id: AuthorizationId,
        amount: Money,
    ) -> CaptureResult:
        ...
~~~

The application can check capabilities at wiring time or select the right workflow. Never scatter `provider_name` conditionals across multiple modules.

## 8. Comprehensive Example: A Leaky Payment Abstraction

### 8.1. Neutrally Named Wrapper Still Coupled to SDK

~~~python
class PaymentGateway:
    def __init__(self, sdk):
        self._sdk = sdk

    def create_payment(self, order):
        try:
            return self._sdk.PaymentIntent.create(
                amount=int(order.total * 100),
                currency="usd",
                customer=order.provider_customer_id,
                confirm=True,
            )
        except ProviderRateLimitError:
            raise
~~~

Caller:

~~~python
intent = gateway.create_payment(order)
if intent.status == "succeeded":
    order.mark_paid(intent.id)
~~~

Signs of leakage:

- returns the raw SDK response;
- caller inspects provider-defined status strings;
- caller persists `intent.id`;
- money conversion occurs in the gateway without documenting unit rules;
- provider-specific rate limit exceptions escape outward;
- `create` may have captured funds immediately, yet the name `create_payment` leaves timing and guarantees unclear.

### 8.2. Identifying Checkout's Real Needs

Checkout needs to:

- request authorization or capture per order policy;
- use application-owned customer identifiers;
- pass amounts with currencies;
- know whether the payment is authorized, captured, declined, or pending;
- receive an application-owned payment identifier;
- know how undetermined outcomes should be queried or handled next.

Checkout does not need to know `PaymentIntent`, SDK status strings, or rate-limit exceptions.

### 8.3. Designing the Contract

~~~python
@dataclass(frozen=True)
class PaymentRequest:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId

class PaymentOutcome(Enum):
    AUTHORIZED = "authorized"
    CAPTURED = "captured"
    DECLINED = "declined"
    PENDING = "pending"
    RESULT_UNKNOWN = "result_unknown"

@dataclass(frozen=True)
class PaymentResult:
    payment_id: PaymentId | None
    outcome: PaymentOutcome

class PaymentPort(Protocol):
    def execute(self, request: PaymentRequest) -> PaymentResult:
        ...

    def get_result(self, request_id: RequestId) -> PaymentResult:
        ...
~~~

This is an illustrative contract example. In a system with separate `authorize` and `capture` steps, expose both operations rather than merging them into `execute`. The contract must state which statuses carry a `payment_id`, when `get_result` may be called, and what guarantees `request_id` provides.

### 8.4. Adapter Mapping the Provider

~~~python
class ProviderPaymentAdapter:
    def __init__(self, sdk, customer_mapper):
        self._sdk = sdk
        self._customer_mapper = customer_mapper

    def execute(self, request):
        try:
            response = self._sdk.PaymentIntent.create(
                amount=to_provider_minor_units(request.amount),
                currency=to_provider_currency(request.amount.currency),
                customer=self._customer_mapper.to_provider_id(
                    request.customer_id
                ),
                confirm=True,
                idempotency_key=str(request.request_id),
            )
        except ProviderRateLimitError as exc:
            raise PaymentTemporarilyUnavailable() from exc
        except ProviderTimeout as exc:
            return PaymentResult(
                payment_id=None,
                outcome=PaymentOutcome.RESULT_UNKNOWN,
            )

        return map_provider_payment(response)
~~~

The adapter handles the SDK, currency minor units, currency codes, external customer IDs, and exceptions. `map_provider_payment` translates response statuses into `PaymentOutcome` per the agreed contract.

This illustration does not imply every timeout can simply return `RESULT_UNKNOWN` without persisting references. Real implementations must persist `request_id`, check whether the provider may have received the request, and support querying or reconciliation. If the adapter cannot determine state, callers must receive an explicit undetermined outcome and must never assume failure.

### 8.5. Caller After Refactoring

~~~python
result = payment_port.execute(
    PaymentRequest(
        order_id=order.id,
        customer_id=order.customer_id,
        amount=order.total,
        request_id=order.payment_request_id,
    )
)

if result.outcome is PaymentOutcome.CAPTURED:
    order.mark_paid(result.payment_id)
elif result.outcome is PaymentOutcome.DECLINED:
    order.record_payment_declined()
elif result.outcome in (
    PaymentOutcome.PENDING,
    PaymentOutcome.RESULT_UNKNOWN,
):
    order.await_payment_result()
~~~

Checkout uses application concepts. When switching providers, the adapter is swapped or updated. If a new provider introduces capability differences affecting workflows, the team evaluates the contract and business flow rather than hiding the gap.

## 9. Process for Auditing Existing Abstractions

When an abstraction already exists, do not just rename the interface right away. Trace how callers actually use it.

### 9.1. Map the Leaks

Inspect:

- method signatures and generic types;
- imports inside callers;
- return types and fields accessed by callers;
- caught exceptions;
- status codes compared;
- configuration parameters and identifiers passed;
- retry, pagination, and webhook rules executed by callers.

Record each detail and where it belongs. For instance, a provider cursor might only need to be stored and passed back as an opaque token; callers do not need to decode it.

### 9.2. Classify Each Detail

For each detail, ask:

1. Does it carry business meaning to the caller?
2. Could it change when the provider changes even if business requirements remain unchanged?
3. Does the caller need to make decisions based on it?
4. Can it be translated inside the adapter without losing key guarantees?
5. If it cannot be translated, must a capability or separate contract be published?

If a detail serves only provider communication, keep it in the adapter. If it expresses a business guarantee, place it in the contract in application language.

### 9.3. Design the Target Contract

Write the contract from the caller's perspective:

- operations to perform;
- domain data and types to pass;
- meaningful outcomes and errors;
- preconditions/postconditions;
- idempotency and completion timing;
- consistency and handling of undetermined outcomes;
- mandatory capabilities.

Do not design contracts merely by renaming existing classes and methods.

### 9.4. Migrate Callers Incrementally

When many callers already depend on provider details:

1. Add types and operations matching the new contract.
2. Build mappers in the adapter to translate responses and errors.
3. Migrate callers one by one to the published types.
4. Remove SDK imports, provider enums, and provider-specific branches from callers.
5. Mark old APIs deprecated if a migration window is needed.
6. Delete old methods or fields after confirming no valid callers remain.
7. Run contract tests and integration tests for each implementation.

Never silently alter types or semantics of an API already in use. Changing an abstraction is a contract change whenever callers rely on it.

## 10. Testing to Catch Leaks

Abstractions should be verified both structurally and behaviorally.

| Test Type | What to Confirm | Example |
|---|---|---|
| API surface test | Public types do not reference SDKs | No `ProviderPaymentIntent` in signatures |
| Architecture test | Callers do not import provider packages | Domain and application do not import SDKs |
| Unit test | Callers branch solely on business outcomes | Checkout handles `CAPTURED` and `DECLINED` |
| Contract test | Adapters honor shared port semantics | Every adapter returns the same outcome for the same contract case |
| Mapping test | Provider statuses and errors map accurately | Timeouts become `RESULT_UNKNOWN` per policy |
| Compatibility test | Contract does not change unexpectedly | Public schemas and enums are checked |
| Integration test | Real integration upholds guarantees | Re-sending the same `request_id` does not double-charge |

### 10.1. Checking Caller Imports

An architecture rule can forbid business packages from importing SDKs:

~~~python
def test_payment_domain_does_not_import_provider_sdk():
    imports = collect_imports("src/payment/domain")
    forbidden = ("provider_sdk", "provider_http", "provider_models")

    assert not any(
        name.startswith(prefix)
        for name in imports
        for prefix in forbidden
    )
~~~

This is illustrative pseudocode. Real projects should use a parser or architecture-testing tool suited to their language. Adapters are the legitimate place to import SDKs.

### 10.2. Running Contract Tests Across Multiple Adapters

If multiple `PaymentPort` implementations exist, share one contract test suite. Each adapter must cover:

- authorized payments;
- captured funds;
- declined payments;
- pending states;
- timeouts or undetermined outcomes;
- retried `request_id`s;
- unsupported errors or invalid responses.

Contract tests expose implementations pretending to support guarantees the provider lacks.

### 10.3. Do Not Rely Only on Neutral Naming

An interface named `PaymentPort` can still leak if:

- output types are SDK objects;
- callers read provider status strings;
- provider-specific exceptions escape;
- callers handle cursors or retry headers manually;
- synchronous/asynchronous behavior differs without being documented.

Therefore, reviews and tests must inspect actual usage, not just scan signatures for vendor names.

## 11. Common Mistakes

### 11.1. Renaming a Wrapper While Keeping the External API

Renaming `StripeClient` to `PaymentGateway` while retaining `PaymentIntent` methods and response types does not decouple callers. Change semantics, types, and errors to match application needs.

### 11.2. Using Dictionaries to Hide Provider Types

Returning a `dict` instead of an SDK object merely discards type support. If keys remain `latest_charge`, `payment_intent`, or `provider_status`, callers still depend on the provider and must validate structures manually at runtime.

### 11.3. Mapping Error Codes Without Mapping Semantics

Translating HTTP 400 to `INVALID_REQUEST` is inadequate if that error could mean bad input, missing permissions, or invalid state. Identify the actual meaning the caller needs.

### 11.4. Masking Capability Differences

If a provider does not support an operation the business needs, the adapter must not fake success or fabricate an equivalent outcome. Expose the capability gap, adjust the workflow, or reject that implementation.

### 11.5. Pushing All Provider Handling into Callers

If callers refresh tokens, paginate, retry, verify webhooks, and map statuses themselves, the abstraction has failed to keep integration knowledge in the right place.

### 11.6. Building Overly Generic Abstractions

A universal `execute(operation, payload)` blurs types and constraints. When meaningful operations are known, expose specific operations.

### 11.7. Hiding Information Needed for Operations

Some provider references are genuinely needed for reconciliation, support, or auditing. Expose them through a dedicated integration model with clear naming and access controls. Do not embed the entire provider response inside business results just to retain a few operational fields.

## 12. Abstraction Review Checklist

Before approving an interface or wrapper, ask:

- [ ] Which caller and task does the abstraction serve?
- [ ] Do method names express business behavior rather than copying provider endpoints/resources?
- [ ] Do parameters avoid SDK-specific types, identifiers, or flags?
- [ ] Are return types contract DTOs/value objects rather than provider responses?
- [ ] Are callers free from knowing provider-specific enums, status codes, or exceptions?
- [ ] Are URLs, headers, cursors, tokens, retries, and rate limits kept out of callers?
- [ ] Are `authorize`, `capture`, `settle`, `complete`, and `pending` semantics clearly distinguished?
- [ ] Are timeouts and duplicate submissions backed by explicit guarantees or undetermined outcomes?
- [ ] Are capability differences between providers honestly exposed?
- [ ] Does the adapter translate types, units, statuses, and errors?
- [ ] Can callers be tested with fakes without the real SDK?
- [ ] Do contract tests verify the adapter upholds guarantees?
- [ ] Can switching providers require editing only the adapter when the contract still holds?

## 13. Practical Remediation Process

When spotting signs of a leaky abstraction:

1. **Pick one concrete caller:** identify the module using the abstraction and the decisions it must make.
2. **Trace every usage site:** inspect parameters, return types, errors, statuses, cursors, and configuration.
3. **Flag provider details:** categorize names, types, behaviors, and operational mechanics that exist solely due to the provider.
4. **Preserve business needs:** identify the data, outcomes, and guarantees the caller actually requires.
5. **Redesign the contract:** use application terminology, types, and operations.
6. **Translate inside the adapter:** map requests, responses, units, and errors.
7. **Expose capability differences:** never pretend providers are equivalent when guarantees differ.
8. **Migrate callers:** remove SDK imports and provider-detail handling from business code.
9. **Test:** apply appropriate unit, contract, mapping, architecture, and integration tests.
10. **Remove the old path:** delete forwarding APIs once callers have migrated and the new contract is verified.

## 14. Takeaways

- A neutrally named interface can still expose providers through signatures, data types, errors, statuses, and behavioral semantics.
- Leaks also hide in cursors, retries, rate limits, webhooks, credentials, configuration, and external identifiers.
- Evaluate abstractions by the knowledge callers are forced to hold, not by whether an interface or wrapper exists.
- Ports should describe capabilities and guarantees callers need in application language.
- Adapters hold provider-specific knowledge, translate data and errors, and faithfully uphold the contract.
- Business-meaningful capability differences must be exposed rather than masked behind fake equivalence.
- Unit tests, contract tests, mapping tests, and architecture tests help catch recurring leaks.

An abstraction becomes genuinely useful when consumers can focus on their business decisions. When switching providers, adapters can change; callers should only change when the needs or guarantees they rely on genuinely change.
