# Adapter for Isolating Application Contracts from External APIs

An application often needs to collaborate with external systems such as payment gateways, shipping services, email platforms, identity APIs, or storage providers. Each system has its own protocol, data types, terminology, statuses, and error representations. If business code calls those APIs directly, technical differences will leak into the application's workflows.

For example, Checkout needs to know whether a payment has been captured. However, the provider's API returns a large response with many statuses, error codes, and proprietary fields. If Checkout parses the response itself, converts currency units, catches SDK exceptions, and handles retries, it depends on how the provider implements payments.

The **Adapter Pattern** creates a translation component between the contract the application needs and the external system's interface. The adapter receives requests in the application's language, converts them into provider requests, calls the API, and translates responses or errors back into results the application understands. As a result, business rules can collaborate through a stable contract while integration details are confined to the boundary.

This lesson presents the role of an adapter, how to define the application contract, how to design request/response and error translation, how to manage authentication, timeouts, retries, idempotency, pagination, and webhooks, and how to test adapters to ensure integration remains faithful to the contract.

## 1. What Problem Does an Adapter Solve?

An adapter is a component that converts an interface or collaboration model into the interface a consumer expects. In system integration, it enables an application to use an external API without forcing every business module to know the API's details.

Suppose Checkout needs to process a payment. A provider might require:

- creating a PaymentIntent;
- passing the amount in the currency's minor units;
- passing a provider-issued customer ID;
- sending a confirm flag;
- reading a provider-specific set of statuses;
- catching SDK exceptions or handling HTTP status codes.

Checkout only needs to know:

- which order needs to be paid;
- the amount and currency;
- the customer identifier within the application;
- whether the outcome is authorized, captured, declined, or pending;
- how to handle an undetermined outcome.

The adapter sits between the two sides:

~~~mermaid
flowchart LR
    A["Checkout / Business Policy"]
    P["PaymentPort / Application Contract"]
    D["Payment Adapter"]
    S["SDK or HTTP Client"]
    E["Provider API"]
    A --> P
    P --> D
    D --> S
    S --> E
    E --> S
    S --> D
    D --> P
~~~

In the codebase, the core depends on the application contract. The adapter implements that contract and depends on the external SDK or protocol. When switching providers, the adapter can be replaced or rewritten as long as the application contract can still be satisfied.

### 1.1. What an Adapter Should Isolate

An adapter is typically responsible for translating:

- field names and request structures;
- data types and units;
- internal identifiers and provider identifiers;
- response statuses into business statuses;
- HTTP errors, SDK exceptions, or protocol errors into contract errors;
- authentication, token refresh, and connection configuration;
- pagination cursors and continuation tokens;
- external webhooks into internal events;
- retry and rate-limit details according to an agreed policy.

Not every responsibility has to live inside a single adapter class. You can separate an HTTP client, mapper, credential provider, webhook verifier, or retry policy into supporting components. However, business consumers should only see the contract they need, not those details.

### 1.2. An Adapter Does Not Automatically Create a Good Contract

A wrapper that merely forwards calls is not enough to achieve loose coupling:

~~~python
class PaymentAdapter:
    def __init__(self, sdk):
        self._sdk = sdk

    def create_payment_intent(self, **params):
        return self._sdk.PaymentIntent.create(**params)
~~~

The caller still has to know the SDK's parameters, response types, and statuses. This adapter only moves the call site; it has not translated the contract.

An adapter is useful when it implements an application-defined contract and meaningfully translates in both directions.

## 2. Distinguishing the Application Contract from the External API

Before writing an adapter, you need to understand the two interfaces it connects.

### 2.1. The Application Contract

The application contract expresses the capability a use case needs. It should use terminology, data types, and results belonging to the application.

For example:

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
~~~

Checkout or Order can depend on `PaymentPort`. It does not need to know whether the provider uses a PaymentIntent, Charge, Transaction, or another resource.

The contract must define the semantics of `authorize` and `capture`, which statuses can be returned, validity conditions, completion timing, how duplicate requests are identified, and which errors the caller must handle.

### 2.2. The External API

The external API is designed around the provider's model and constraints. It may use:

- REST, GraphQL, RPC, or a proprietary protocol;
- resource and field names that differ from the application;
- its own status codes and error structures;
- its own currency types or time units;
- its own pagination rules and request limits;
- its own authentication mechanism and token lifecycle.

These details make sense within integration, but they are not necessarily suitable as an internal contract.

### 2.3. Responsibility Mapping Table

| Concern | Application Contract | Adapter and External API |
|---|---|---|
| Operations | authorize, capture, refund | endpoint, resource, HTTP method |
| Identifiers | OrderId, PaymentId | provider reference, customer token |
| Money | Money with amount and currency | minor units, API-specific currency codes |
| Status | AUTHORIZED, CAPTURED, DECLINED, PENDING | provider status strings |
| Errors | PaymentDeclined, PaymentUnavailable | HTTP 4xx/5xx, SDK exceptions |
| Pagination | page request or opaque token | cursor, offset, next URL |
| Authentication | application-level identity or tenant | API key, OAuth token, account header |
| Events | PaymentCaptured, PaymentDeclined | webhook payload and provider signature |

The adapter is where both sides are known and where translation takes place. If the caller has to handle part of the right-hand column itself, the boundary has leaked.

## 3. Designing the Port the Adapter Will Implement

A port is the contract needed by the core or consumer. An adapter is one implementation of that port. Designing the port first gives the adapter a clear target.

### 3.1. Start from the Use Case

Suppose Checkout needs to authorize payment for an order. Ask:

1. What data does the caller need to send?
2. What outcomes does the caller need to know to proceed?
3. What is guaranteed when the operation succeeds?
4. What happens when the provider does not respond?
5. Can the caller safely resend the request?
6. Are there capability differences across providers that affect the workflow?

Do not start by copying every method of the SDK. Choose the minimal capability the use case needs.

### 3.2. Use Application Data Types

For example:

~~~python
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Protocol, NewType

OrderId = NewType("OrderId", str)
CustomerId = NewType("CustomerId", str)
PaymentId = NewType("PaymentId", str)
AuthorizationId = NewType("AuthorizationId", str)
RequestId = NewType("RequestId", str)

@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str

@dataclass(frozen=True)
class PaymentAuthorization:
    order_id: OrderId
    customer_id: CustomerId
    amount: Money
    request_id: RequestId

class AuthorizationStatus(Enum):
    AUTHORIZED = "authorized"
    DECLINED = "declined"
    PENDING = "pending"

@dataclass(frozen=True)
class AuthorizationResult:
    status: AuthorizationStatus
    authorization_id: AuthorizationId | None = None

class PaymentPort(Protocol):
    def authorize(
        self,
        request: PaymentAuthorization,
    ) -> AuthorizationResult:
        ...
~~~

These types describe the data the application needs. `NewType` helps static analysis tools distinguish identifiers, though it does not perform runtime validation on its own. `Money` also needs to validate `amount`, `currency`, and precision rules in its constructor or parser if the data comes from outside.

### 3.3. Do Not Expose SDK Types

Avoid signatures like:

~~~python
def authorize(request: ProviderPaymentIntentCreateParams) -> ProviderPaymentIntent:
    ...
~~~

If the provider's request and response types appear in the port, the caller is forced to depend on the SDK. The adapter should accept `PaymentAuthorization`, build `ProviderPaymentIntentCreateParams` internally, and map the response to `AuthorizationResult`.

### 3.4. Keep Contracts Small and Role-Focused

Not every caller needs the full set of payment capabilities. A use case that only needs authorization can depend on `AuthorizationPort`; another workflow that needs refunds can use `RefundPort`.

Splitting ports by role helps:

- limit permissions and dependency scope;
- reduce the number of fake methods to implement;
- reduce the impact when a group of operations changes;
- clarify each caller's intent.

Do not split an interface into many fragments just to have more files. Group operations that share the same consumers and the same reasons to change.

## 4. How Does an Adapter Translate Requests?

Request mapping is the process of converting data from the application model into the structure required by the external API.

### 4.1. Field Name Translation

The application may use:

~~~python
PaymentAuthorization(
    order_id=OrderId("ORD-42"),
    customer_id=CustomerId("CUS-8"),
    amount=Money(Decimal("125.50"), "USD"),
    request_id=RequestId("PAY-REQ-42"),
)
~~~

The external API may require:

~~~json
{
  "customer": "cus_ext_91",
  "amount": 12550,
  "currency": "usd",
  "confirm": true,
  "metadata": {
    "order_reference": "ORD-42"
  }
}
~~~

The adapter is responsible for mapping `customer_id` to the provider identifier, `amount` to minor units, `currency` to lowercase convention, and `request_id` to the idempotency mechanism supported by the API.

The caller should not build this payload itself because the structure can change across API versions.

### 4.2. Unit and Precision Conversion

Units are an important part of the contract. If the application uses `Decimal` in major currency units, the provider may require integers in minor units.

Do not assume every currency has the same number of decimal places. The conversion function must rely on defined currency rules:

~~~python
def to_provider_minor_units(money: Money, currency_rules) -> int:
    scale = currency_rules.minor_unit_scale(money.currency)
    multiplier = Decimal(10) ** scale
    scaled = money.amount * multiplier

    if scaled != scaled.to_integral_value():
        raise UnsupportedMoneyPrecision(money.currency)

    return int(scaled)
~~~

This is illustrative code. A real implementation must clearly specify whether to round or reject excess precision, which currency codes are supported, and amount limits. Do not use `float` for monetary calculations if there is a risk of representation error.

### 4.3. Identifier Mapping

The application may use `CustomerId`, while the provider only knows `provider_customer_id`. The adapter or an integration component can look up a mapping table:

~~~python
provider_customer_id = customer_reference_store.get_provider_reference(
    request.customer_id
)
~~~

If no mapping is found, it must return a contract error such as `CustomerNotLinkedToPaymentProvider`. Every caller should not be required to store and pass `provider_customer_id` itself.

External identifiers may still be needed for reconciliation or support. Expose them through a dedicated integration model if there is a genuine need, and clearly define who owns the reference's lifecycle.

### 4.4. Do Not Mechanically Forward Every Field

Do not serialize an entire domain object and send it to the provider. A domain model may contain internal data, sensitive information, or fields meaningless to the external API.

Build requests from an allowlist of fields defined by the integration contract. This reduces data exposure and prevents callers from becoming coupled to external schemas.

## 5. How Does an Adapter Translate Responses?

Response mapping converts external structures into results meaningful to the application.

### 5.1. Expose Only the Data the Caller Needs

A provider response may contain dozens of fields: status, charge, payment method, fees, risk assessment, metadata, and technical details. The caller may only need:

- the payment status;
- the application's `PaymentId` or authorization reference;
- the processed amount;
- the completion timestamp, if available.

The adapter maps those fields into `AuthorizationResult` or `CaptureResult`. Do not return the raw SDK response or embed all of it in a `provider_data` field on a business DTO.

### 5.2. Map Statuses by Meaning

For example, the external API returns:

~~~json
{
  "id": "pi_ext_123",
  "status": "requires_capture",
  "amount": 12550,
  "currency": "usd"
}
~~~

The adapter can map `requires_capture` to `AUTHORIZED` if the provider's contract confirms that funds have been held and not yet captured.

Do not map simply by comparing string names. Read the semantics of the status and determine which next steps it permits the application to take.

### 5.3. Unknown Statuses

An API may introduce new statuses. If the adapter encounters an unknown status, it must not default to success or failure.

Possible options include:

- returning an explicit `UNKNOWN` status if the contract allows it;
- raising an uninterpretable protocol error;
- routing the response to a manual review or reconciliation workflow;
- logging in a controlled manner and raising an alert.

The decision depends on business risk. For payments, an unrecognized status must never automatically become `PAID`.

### 5.4. Preserve Data Needed for Reconciliation

Some external information such as provider transaction references, reconciliation codes, or event IDs may be needed. They can be stored in an integration model owned by the Payment module.

Do not expose the entire SDK object to callers just to preserve a few fields. Separate business data from integration data and expose the right API for each purpose.

## 6. Error Translation at the Adapter

External APIs can return network, authentication, rate-limit, invalid-data, conflicting-state, or system errors. Business callers should not have to know SDK-specific exceptions or provider HTTP status codes.

### 6.1. Classify Errors by Application Meaning

| External Error | Potentially Appropriate Interpretation | What the Caller Needs to Know |
|---|---|---|
| HTTP 401 due to expired integration credentials | IntegrationAuthenticationFailed | Configuration/integration needs attention; do not ask the customer to re-enter a password |
| HTTP 429 | PaymentTemporarilyUnavailable or RateLimited | Can be retried within limits |
| Timeout after sending request | PaymentResultUnknown | Must not assume failure; query before resending |
| Card declined | PaymentDeclined | Customer can choose another payment method |
| Invalid payload due to integration bug | ProviderProtocolError | Adapter or contract needs fixing |
| HTTP 5xx | ProviderTemporarilyUnavailable | Can be retried if the operation is safe |

Mapping must be based on actual semantics, not just numeric codes. The same HTTP status can mean different things depending on the endpoint and response body.

### 6.2. Preserve the Original Exception for Diagnostics

The adapter can translate exceptions:

~~~python
try:
    response = self._client.capture(...)
except ProviderTimeout as exc:
    raise PaymentResultUnknown() from exc
except ProviderRateLimit as exc:
    raise PaymentTemporarilyUnavailable() from exc
~~~

The caller catches errors defined by the application contract. The original exception is preserved as the cause for internal logging and diagnostics. Do not send stack traces, internal URLs, auth headers, or sensitive responses to public APIs.

### 6.3. Do Not Collapse All Errors into One Generic Error

If the adapter turns every exception into `IntegrationFailed`, the caller cannot distinguish between:

- invalid data that needs fixing;
- a declined transaction;
- a transient error that can be retried;
- an undetermined outcome;
- a misconfigured integration.

Conversely, do not expose every SDK exception either. Choose a set of errors sufficient for the caller to make the right decisions and keep the rest in logs or system-level error handlers.

### 6.4. Do Not Catch Errors and Pretend Success

An adapter must not swallow provider errors and return a default success result. If it does not know whether the operation succeeded, it must represent an unknown outcome. If an error cannot be interpreted, it must raise a protocol error or route to an appropriate handling flow.

## 7. Timeouts, Retries, and Idempotency

These topics must be designed alongside the adapter because external systems may process a request even when the caller never receives a response.

### 7.1. A Timeout Does Not Mean Failure

A request can follow this sequence:

1. The application sends a payment request.
2. The provider receives and processes it.
3. The provider completes the charge.
4. The response is lost or arrives after the timeout deadline.
5. The adapter receives a timeout.

If the adapter returns `PaymentFailed` and the caller sends a new request, the customer could be charged twice.

When a timeout occurs after the request has been sent, the outcome may be unknown. The adapter needs idempotency, status lookup, or reconciliation by request reference.

### 7.2. Idempotency

An idempotent operation guarantees that resending the same intent produces no additional side effects beyond the contractually defined result.

The application can generate a `RequestId` and the adapter translates it into an idempotency key in the way the provider supports:

~~~python
response = self._client.create_payment(
    ...,
    idempotency_key=str(request.request_id),
)
~~~

The contract should specify:

- the uniqueness scope of `request_id`;
- how the same `request_id` with the same payload is handled;
- whether the same `request_id` with a different payload is rejected or how it is handled;
- how long the provider retains deduplication keys;
- how to query the outcome on timeout;
- what happens if the provider does not support idempotency.

Merely passing a key does not automatically create a guarantee. The adapter must verify the provider supports that usage and handle its limits.

### 7.3. Conditional Retries

Do not retry every error:

- connection errors before the request is sent may be safe to retry;
- timeouts after sending may leave an unknown outcome;
- invalid data errors are not solved by retrying;
- authentication errors require fixing credentials;
- rate-limit errors must respect wait times and limits;
- non-idempotent operations can cause duplicate side effects.

A retry policy can live inside the adapter if it is a technical detail and the contract guarantees the caller does not have to control it. If retrying is a business decision or part of a long-running workflow, the application may orchestrate it. Avoid retrying at multiple layers simultaneously, which can multiply call counts unexpectedly.

### 7.4. Backoff and Limits

When retrying transient errors, increasing wait intervals with jitter and a cap on attempt count or total duration are usually needed. If the provider returns `Retry-After`, the adapter should respect it per the contract.

The caller should only receive a transient error or a pending status if it has to decide what to do next. It should not have to parse provider-specific headers or error codes.

## 8. Authentication and Integration Configuration

Credentials and endpoints are integration details. Do not let business rules read secrets or instantiate SDKs directly.

### 8.1. Place Credentials at the System Edge

A composition root can construct the client:

~~~python
def build_payment_adapter(config, secret_store):
    api_key = secret_store.get(config.payment_secret_name)
    client = ProviderClient(
        api_key=api_key,
        base_url=config.payment_base_url,
        timeout=config.payment_timeout,
    )
    return ProviderPaymentAdapter(client)
~~~

Checkout only receives `PaymentPort`. It does not need to know secret names, API keys, or URLs.

### 8.2. Do Not Pass Credentials Through Business Contracts

Avoid:

~~~python
payment.authorize(
    request,
    api_key=os.environ["PAYMENT_API_KEY"],
    account_header=provider_account,
)
~~~

The caller should not pass credentials on every operation. The adapter manages credentials, token refresh, and authentication headers according to its provided configuration.

If the application has multiple tenants or payment accounts and selecting an account is a business requirement, the contract can accept an application-owned `TenantId` or `PaymentAccountId`. The adapter maps it to the provider's account context and verifies appropriate permissions.

### 8.3. Client Lifecycle Management

SDK clients may maintain connection pools, token caches, or sessions. The adapter or an infrastructure component should manage client lifecycle, close resources on application shutdown, and avoid creating a new client per request unnecessarily.

This is an implementation detail. A business port should not expose client types or require callers to close connections manually.

## 9. Adapters for Pagination and Queries

External APIs may paginate by offset, page number, cursor, or next URL. Callers should not be forced to know those mechanisms when they only need to query according to the application contract.

### 9.1. Translate Cursors into Application Tokens

Example port:

~~~python
@dataclass(frozen=True)
class PageRequest:
    page_size: int
    continuation_token: str | None = None

@dataclass(frozen=True)
class CustomerPage:
    customers: tuple[CustomerSummary, ...]
    next_token: str | None

class CustomerDirectory(Protocol):
    def list_customers(self, request: PageRequest) -> CustomerPage:
        ...
~~~

The adapter converts `continuation_token` to the cursor the provider requires. The exposed token should be treated as opaque; callers store and pass it back without decoding or constructing it themselves.

### 9.2. Standardize Pagination Rules

The adapter should handle:

- page size limits;
- responses with no next page;
- expired or invalid cursors;
- duplicate items across pages;
- result ordering if the provider does not guarantee stability;
- limits on page count or query duration.

If callers require a consistent snapshot or specific ordering, the contract must state this. Not every provider guarantees data will not change between pages.

### 9.3. Do Not Load Everything Just to Hide a Cursor

Sometimes an adapter can loop through all pages and return a single list. That is simple for callers, but it can consume excessive memory, time, and requests. Choose an iterator, stream, or page token based on real needs and data limits.

## 10. Adapters for Webhooks and External Events

Webhooks are the communication direction from the provider back to the application. The adapter at the webhook boundary is responsible for verifying and translating payloads into application events.

### 10.1. Webhook Ingestion Flow

A webhook adapter typically performs:

1. Receive the raw request and headers.
2. Verify the signature or authentication mechanism per provider documentation.
3. Check the timestamp, event identifier, and replay potential.
4. Parse the payload according to supported schemas/versions.
5. Map to an application event such as `PaymentCaptured`.
6. Dispatch the event to an application handler or internal queue.
7. Return the protocol-required response once accepted according to policy.

Never convert an unverified payload into a trusted business event.

### 10.2. Duplicate and Out-of-Order Events

Providers may resend webhooks if they do not receive a response. Events may arrive duplicated or out of order. The adapter or event-handling layer should:

- use the event ID to detect duplicates;
- record processed events safely;
- check the current state before applying state transitions;
- not assume arrival order matches business order;
- handle stale or no-longer-relevant events.

If a `PaymentCaptured` webhook arrives after `PaymentRefunded` due to transport ordering, the application must not blindly overwrite the state to captured. State transition rules belong to the module owning `Payment`.

### 10.3. Do Not Let Provider Webhook Models Leak into the Domain

The domain should not receive `ProviderWebhookEvent` or framework request types. The adapter translates the payload into an application-contract event:

~~~python
@dataclass(frozen=True)
class PaymentCaptured:
    payment_id: PaymentId
    transaction_id: TransactionId
    amount: Money
    occurred_at: datetime
~~~

The event only contains data needed for application rules. Headers, signatures, and provider-specific fields remain inside the adapter.

## 11. Adapter and Anti-Corruption Layer

The Adapter Pattern and Anti-Corruption Layer (ACL) are related but not entirely synonymous.

- An Adapter focuses on converting an interface or model so one side can use what another side provides.
- An ACL is a broader translation boundary that protects a domain model from the language, rules, and assumptions of an external system.

A simple adapter might only rename fields and convert data types. An ACL may additionally need to:

- translate concepts between two domains;
- normalize status codes and units;
- apply validation rules or data enrichment;
- handle lifecycle differences;
- isolate rules and assumptions of a legacy system.

For example, an external shipping system uses statuses `label_created`, `manifested`, `in_transit`, and `exception`. The application's Shipping model might need `READY_FOR_HANDOFF`, `IN_TRANSIT`, `DELIVERY_DELAYED`, and `DELIVERED`. The ACL maps statuses, validates meaning, and handles unknown values.

Do not translate mechanically when the two models have genuine business differences. If the external system does not provide enough information to infer an internal status, keep the status undetermined or request additional data.

## 12. One Adapter or Multiple Integration Layers?

An adapter does not have to be one large class. When an integration has multiple responsibilities, you can split it:

~~~text
PaymentPort
    |
ProviderPaymentAdapter
    |-- PaymentRequestMapper
    |-- PaymentResponseMapper
    |-- ProviderErrorTranslator
    |-- ProviderCustomerReferenceStore
    |-- ProviderClient
    |-- RetryPolicy
~~~

Splitting is helpful when parts have distinct reasons to change or be tested separately. However, do not create multiple classes just to forward a call without clear logic, responsibility, or boundaries.

### 12.1. Request Mapper

Converts domain types into external payloads. It can validate units, required fields, and map identifiers.

### 12.2. Response Mapper

Converts external responses into public result types. It must handle unknown statuses and missing data.

### 12.3. Error Translator

Converts technical errors into errors or outcomes the caller can handle. Preserves original causes for internal diagnostics.

### 12.4. Client

Manages HTTP/SDK, timeouts, connection pools, and serialization. The client should not contain application business rules.

### 12.5. Retry Policy

Defines which errors are retried, attempt limits, backoff, and jitter. The policy must coordinate with idempotency and business deadlines.

## 13. Testing Adapters

An adapter is a high-risk boundary: data is transformed, errors are interpreted, and provider guarantees must be verified. A domain unit test does not prove that the external integration works properly.

| Test Type | Purpose | Example |
|---|---|---|
| Request mapping test | Payload has correct structure and units | `Money` 125.50 USD is converted to exact minor units |
| Response mapping test | External status maps accurately to internal outcome | `requires_capture` maps to `AUTHORIZED` per contract |
| Error translation test | Technical errors map to appropriate public errors | Timeout maps to `PaymentResultUnknown` |
| Contract test | Adapter complies with port | Same behavior across contract cases |
| Integration test | Communicates with real test API | Sends request and reads result from sandbox |
| Webhook test | Signature verification and event handling | Rejects bad signature, safely handles duplicate events |
| Compatibility test | Supports published schemas/versions | Supported response version parses properly |
| Architecture test | Callers do not import SDK | Domain/application does not depend on provider package |

### 13.1. Testing Request Mapping

~~~python
def test_payment_request_maps_to_provider_units():
    request = PaymentAuthorization(
        order_id=OrderId("ORD-42"),
        customer_id=CustomerId("CUS-8"),
        amount=Money(Decimal("125.50"), "USD"),
        request_id=RequestId("REQ-42"),
    )

    payload = mapper.to_provider_request(
        request,
        provider_customer_id="cus_ext_91",
    )

    assert payload["customer"] == "cus_ext_91"
    assert payload["amount"] == 12550
    assert payload["currency"] == "usd"
    assert payload["idempotency_key"] == "REQ-42"
~~~

This test verifies conversion rules in the adapter. Add cases for currencies with different decimal places, boundary amounts, and unsupported precision.

### 13.2. Testing Response Mapping

~~~python
def test_provider_authorized_response_maps_to_authorized():
    response = {
        "id": "pi_ext_123",
        "status": "requires_capture",
    }

    result = mapper.to_authorization_result(response)

    assert result.status is AuthorizationStatus.AUTHORIZED
    assert result.authorization_id is not None
~~~

This is an illustrative example. Real tests must be based on verified provider semantics and must include unknown statuses or missing data.

### 13.3. Contract Tests for Multiple Implementations

If the application has multiple adapters implementing the same port, share a contract test suite:

- valid inputs are handled per contract;
- invalid data is rejected;
- business outcomes are distinguished;
- timeouts are not assumed to be failures;
- duplicate requests behave correctly;
- technical errors do not leak to callers;
- consistency guarantees are upheld.

Fakes can also run contract tests to avoid modeling semantics incorrectly. However, fakes do not replace integration tests against real providers.

### 13.4. Architecture Tests

You can enforce a rule that business packages must not import:

- payment SDKs;
- provider HTTP clients;
- provider models or enums;
- webhook frameworks or external request classes.

Adapters are allowed to import those packages. The rule can be checked in CI using an appropriate dependency-analysis tool.

## 14. Managing External API Changes

Providers may change versions, add statuses, rename fields, deprecate endpoints, or change authentication policies. The adapter is the central point for assessing impact.

### 14.1. Adding New Fields or Statuses

When a response contains a new field:

- determine whether the field affects the internal contract;
- ignore it if unneeded and ignoring it is safe;
- map it if it provides necessary business information;
- test to ensure the parser does not silently misinterpret it.

When a new status appears, do not automatically treat it as success. Evaluate its semantics, add mapping, or transition to an unknown status per contract.

### 14.2. Schema or API Version Changes

Adapters can support multiple versions during a transition period:

~~~text
PaymentPort
    |
    +-- ProviderV1Adapter
    |
    +-- ProviderV2Adapter
~~~

Callers continue using the same application contract if both adapters uphold the same guarantees. If a new version changes capabilities or semantics, re-evaluate the port and business workflows.

### 14.3. Replacing a Provider

Process for replacing a provider:

1. Review the application contract and required guarantees.
2. Compare the new provider's capabilities against each operation.
3. Identify differences that cannot be translated away.
4. Write a new adapter and dedicated mappings.
5. Run shared contract tests and integration tests.
6. Switch configuration at the composition root.
7. Monitor outcomes, errors, and reconciliation during the transition.

Not every provider swap is just an adapter swap. If differing capabilities alter policies or user experience, the contract or workflow may need intentional changes.

## 15. Common Pitfalls

### 15.1. An Adapter That Only Renames Methods

A wrapper forwarding raw requests/responses does not isolate the contract. Translate types, semantics, and errors so callers do not have to know the provider.

### 15.2. Returning Raw SDK Responses

Callers will quickly depend on provider-specific fields or statuses. Return application-owned DTOs or results containing only the necessary information.

### 15.3. Putting Business Rules Inside the Adapter

An adapter translates protocols and data. It should not decide whether an order can be confirmed or whether a refund is permitted by policy.

### 15.4. Collapsing All Errors into One Generic Error

Callers lose the ability to distinguish fixable errors, retryable errors, unknown outcomes, and declined operations. Expose meaningful scenarios.

### 15.5. Retrying Without Idempotency

Retrying an operation that causes side effects can create duplicate transactions. Design request identity, outcome lookup, and retry limits.

### 15.6. Assuming Providers Are Equivalent

A provider may not support a guarantee the business requires. The adapter must not fake success; it must expose capabilities, limits, or reject the implementation.

### 15.7. Letting Callers Manage Credentials or Cursors

Callers should not have to know how to refresh tokens or parse provider-specific cursors. Keep those details in the adapter unless the application contract has a clear reason to expose an equivalent concept.

### 15.8. Letting the Adapter Become an Oversized Class

If a single adapter manages HTTP, mapping, retries, webhooks, business logic, logging, and persistence, it may be carrying too many responsibilities. Split parts with independent reasons to change and test, while avoiding unnecessary fragmentation.

## 16. Adapter Design Process

When integrating an external API, follow these steps:

1. **Identify callers:** Which use cases need capabilities from the external system?
2. **Write the application contract:** Operations, data types, outcomes, errors, and required guarantees.
3. **Read the external API:** Identify requests, responses, statuses, errors, authentication, limits, and versions.
4. **Build a translation table:** Map fields, units, identifiers, statuses, and errors.
5. **Design the adapter:** Keep all protocol and SDK details at the boundary.
6. **Handle operational concerns:** Define timeouts, retries, idempotency, pagination, and webhooks if applicable.
7. **Handle capability differences:** Do not assume providers satisfy identical guarantees.
8. **Assemble via DI:** Construct the client and adapter at the composition root.
9. **Test:** Mapping, error translation, contract, integration, and architecture tests.
10. **Manage change:** Track API versions and swap adapters when needed.

## 17. Review Checklist

Before accepting an adapter, ask:

- [ ] Is the port designed around caller needs?
- [ ] Do callers only depend on application-owned types and outcomes?
- [ ] Does the adapter translate requests and responses instead of forwarding them as-is?
- [ ] Are units, currencies, timestamps, and identifiers mapped accurately?
- [ ] Are provider statuses and errors interpreted semantically?
- [ ] Are unknown statuses prevented from defaulting to success?
- [ ] Do timeouts and retries handle unknown outcomes and idempotency?
- [ ] Are credentials and configuration managed at the edge?
- [ ] Do pagination and webhooks avoid leaking proprietary protocols?
- [ ] Are capability differences honestly exposed?
- [ ] Does the adapter have appropriate unit/mapping tests, contract tests, and integration tests?
- [ ] Do business modules avoid importing provider SDKs or types?
- [ ] Is the adapter focused on its responsibilities and easy to replace?

## 18. Key Takeaways

- An adapter translates between an application contract and an external API, keeping integration details at the boundary.
- Contracts should be designed around caller needs; adapters implement the contract using a specific SDK or protocol.
- Requests, responses, units, identifiers, statuses, and errors may all require translation.
- A timeout does not prove failure; retries must be paired with idempotency and outcome lookup.
- Credentials, pagination, rate limits, and webhooks generally belong to the adapter or supporting integration components.
- An adapter must honestly reflect provider capability differences rather than fabricating false guarantees.
- Contract tests verify adapter compliance; integration tests verify real integration; architecture tests protect dependency direction.

When an adapter stays in its proper role, the application can change SDKs, protocols, or providers while business rules continue collaborating through the same clear contract.
