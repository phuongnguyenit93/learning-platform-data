# Isolating External Models with an Anti-Corruption Layer

In distributed systems, each service or partner system typically has its own data model, terminology, and rules. A sales platform may call a payment status `CAPTURED`, a payment provider uses `SETTLED`, and an accounting system records `POSTED`. These names look similar yet can describe different points in time and business commitments.

If external system models are brought directly into the core, business rules become dependent on how partners organize data and workflows. When a partner changes schemas, field names, status codes, or interpretations, changes can ripple across multiple modules. The system also risks inadvertently applying external terminology to internal business logic even when meanings are not fully equivalent.

An **Anti-Corruption Layer (ACL)** establishes a boundary that translates models, terminology, and rules from an external system into the application's language. The ACL protects the internal model from being shaped by a partner's model, while converting application requests into formats the partner understands.

An ACL is particularly valuable when integrating systems with different lifecycles, data models, or domain expressions. The goal is to keep collaboration contracts explicit, isolate change at the edge, and reduce ripple effects in distributed systems.

## 1. Why Can External Models Corrupt Boundaries?

Suppose an order management application integrates with a payment provider. The partner's SDK returns:

~~~json
{
  "transaction_ref": "tx-9382",
  "state": "SETTLED",
  "gross_amount": 4900,
  "currency_code": "USD",
  "settled_at": "2026-12-11T10:15:00Z"
}
~~~

If an internal use case uses this DTO directly:

~~~java
if (response.state().equals("SETTLED")) {
    order.markPaid(response.transaction_ref());
}
~~~

then order logic now depends on the partner's field names, status codes, currency units, time representation, and SDK. If the partner renames `state` to `status`, changes `SETTLED` to `CAPTURED`, or returns amounts in a different unit, business logic may need modification.

A larger problem is that the application may interpret `SETTLED` as "fully paid", whereas the partner uses it to mean "reconciled with the payment network". The two concepts are related but not necessarily synonymous.

Integration boundaries must translate both **data structure** and **business meaning**. Merely renaming fields without checking semantics can still leak wrong concepts into the core.

## 2. Where Does an ACL Sit in the Architecture?

An ACL typically sits between the internal model and an external system. It can be implemented using adapters, translators, mappers, facades, or a group of collaborating components.

~~~mermaid
flowchart LR
    CORE[Application / Domain Model]
    PORT[Application-owned Port]
    ACL[Anti-Corruption Layer]
    SDK[External API / SDK]
    EXT[External System]

    CORE --> PORT
    PORT --> ACL
    ACL --> SDK
    SDK --> EXT
    EXT --> SDK
    SDK --> ACL
    ACL --> PORT
    PORT --> CORE
~~~

The core defines its needs via application-owned ports. The ACL implements the port and translates between the internal model and external model. Partner SDKs, protocols, and schemas remain outside the boundary.

| Component | Responsibility |
|---|---|
| Domain model | Expresses concepts and rules belonging to the application's domain |
| Application port | Defines capabilities the application requires from external systems |
| ACL / adapter | Translates terminology, data, states, and errors across the boundary |
| External client | Communicates using the partner's protocol or SDK |
| External system | System owning its own model and rules |

An ACL does not have to be a standalone service or middleware server. In many applications, it is simply an in-process adapter. For complex integrations, an ACL may consist of multiple mappers, policies, translators, and clients. What matters is an explicit boundary specifying where external models are allowed to appear.

## 3. Start from the Internal Domain Language

Before writing a mapper, identify what the application truly needs to understand. For example, an order domain may distinguish:

- `PaymentAuthorized`: provider authorized the transaction.
- `PaymentCaptured`: funds have been captured per the payment contract.
- `PaymentSettled`: funds have been settled per the provider's workflow.
- `PaymentFailed`: payment operation failed with a classified reason.
- `PaymentOutcomeUnknown`: outcome could not be determined due to timeout or connection loss.

These concepts should not be collapsed into a single `paid` boolean flag. Use cases need to decide next steps based on states with appropriate meaning.

For example, a sales system can define its own model:

~~~java
enum PaymentStatus {
    AUTHORIZED,
    CAPTURED,
    SETTLED,
    DECLINED,
    OUTCOME_UNKNOWN
}

record PaymentReference(String value) {}

record PaymentSnapshot(
        PaymentReference reference,
        PaymentStatus status,
        Money amount,
        Instant occurredAt) {
}
~~~

This is the application's language. If the provider introduces a `PENDING_REVIEW` status, the ACL must decide whether that corresponds to an existing internal concept, a new state, or an uninterpretable case. Do not automatically map every unknown status to `DECLINED` or `SETTLED`.

Ask domain owners about the meaning and consequences of each status. A dictionary translation is insufficient when two systems have different lifecycles.

## 4. Design Ports Around Internal Needs, Not Partner APIs

A good port describes capabilities the application needs. For instance, a use case needs payment status by reference:

~~~java
interface PaymentStatusPort {
    PaymentSnapshot findStatus(PaymentReference reference);
}
~~~

The port does not need to expose the provider's entire API such as creating customers, configuring webhooks, exporting reconciliation reports, or managing payment terminals if current use cases do not need those capabilities.

If a use case needs to request a refund, define a dedicated business operation:

~~~java
record RefundRequest(
        PaymentReference payment,
        Money amount,
        String reasonCode,
        String idempotencyKey) {
}

sealed interface RefundResult {
    record Accepted(RefundReference reference)
            implements RefundResult {}
    record Rejected(RefundRejectionReason reason)
            implements RefundResult {}
    record OutcomeUnknown()
            implements RefundResult {}
}

interface RefundPort {
    RefundResult refund(RefundRequest request);
}
~~~

The port speaks the internal language: `Money`, `PaymentReference`, `RefundRejectionReason`. Adapters map this to the provider's requests and responses. If the partner API changes naming or structure, the core keeps using its defined contract.

Do not create a giant interface containing every method of an SDK. That lets the external model dictate your abstraction and forces every consumer to depend on capabilities they do not use.

## 5. Translate Data in Both Directions

An ACL typically requires bidirectional translation:

1. **Outbound translation:** convert internal requests and data into requests the external system understands.
2. **Inbound translation:** convert external responses, events, or errors into internal types and meanings.

Payment adapter example:

~~~java
final class AcmePaymentAdapter implements PaymentStatusPort {
    private final AcmeClient client;
    private final PaymentStatusTranslator translator;

    AcmePaymentAdapter(
            AcmeClient client,
            PaymentStatusTranslator translator) {
        this.client = client;
        this.translator = translator;
    }

    @Override
    public PaymentSnapshot findStatus(PaymentReference reference) {
        AcmeTransactionResponse response =
                client.getTransaction(reference.value());

        return translator.toInternal(response);
    }
}
~~~

The translator keeps mapping rules centralized:

~~~java
final class PaymentStatusTranslator {
    PaymentSnapshot toInternal(AcmeTransactionResponse response) {
        PaymentStatus status = switch (response.state()) {
            case "AUTHORIZED" -> PaymentStatus.AUTHORIZED;
            case "CAPTURED" -> PaymentStatus.CAPTURED;
            case "SETTLED" -> PaymentStatus.SETTLED;
            case "DECLINED" -> PaymentStatus.DECLINED;
            default -> PaymentStatus.OUTCOME_UNKNOWN;
        };

        return new PaymentSnapshot(
                new PaymentReference(response.transactionRef()),
                status,
                Money.ofMinorUnits(
                        response.grossAmount(),
                        response.currencyCode()),
                response.occurredAt());
    }
}
~~~

This is an illustrative example. In production systems, the default branch should not casually convert a new status into `OUTCOME_UNKNOWN` if doing so causes the business workflow to proceed unsafely. It may be necessary to raise a structured contract error, quarantine the response, retain the original code for diagnosis, or require reconciliation.

### Currency and Unit Translation

Field names are not the only thing needing translation. If a partner returns `gross_amount` in cents while the application uses `Money`, the adapter must verify units and currency. Do not convert integers to decimals by dividing by 100 without checking currency, precision, and rounding rules. Different currencies have different decimal places; some systems also represent amounts according to custom rules.

### Time Translation

Partners may send timestamps as epoch milliseconds, local time strings, or offset timestamps. Applications should normalize to a time type with clear semantics, typically `Instant` for absolute points in time. Never arbitrarily assign UTC to a local timestamp unless the partner's contract specifies it.

### Identifier Translation

External transaction IDs are not necessarily internal identifiers. Use distinct types like `ExternalPaymentId` and `PaymentReference`, or store a mapping between internal and partner identifiers. Avoid using an untyped string without source distinction for every kind of ID.

## 6. Protecting Semantics When Mapping States and Errors

State mapping is where business bugs most commonly arise. Some codes share similar names yet differ in transition conditions or effective timing.

| External Code | Partner Meaning | Internal Handling to Define |
|---|---|---|
| `AUTHORIZED` | Approved/authorized | `AUTHORIZED` if application has equivalent state |
| `CAPTURED` | Funds captured | `CAPTURED` per internal contract |
| `SETTLED` | Funds settled | Map to `SETTLED` only if settlement obligations match |
| `PENDING_REVIEW` | Under review | Dedicated pending state or unknown-outcome handling |
| `DECLINED` | Rejected | `DECLINED` with normalized reason |

Do not collapse `AUTHORIZED`, `CAPTURED`, and `SETTLED` into a single `PAID` value if the application needs to distinguish those steps. A decision such as releasing shipment may depend on `CAPTURED`, whereas accounting reconciliation requires `SETTLED`.

Errors also need semantic translation:

- Authentication or configuration errors: integration lacks permission to execute the request.
- Business errors: partner rejected under rules such as insufficient funds.
- Transient errors: rate limits or service unavailability.
- Timeout with unknown outcome: request may have been processed, yet the response never arrived.
- Schema errors: response lacks required fields or has invalid data types.

Do not let SDK exceptions pass straight into use cases. The ACL translates them into structured internal errors, preserving technical context for logs and traces without coupling the core to provider exception names.

## 7. Isolating External Events and Messages

An external system may send webhooks or messages using its own schema. For example, a webhook may look like:

~~~json
{
  "type": "payment.completed",
  "data": {
    "id": "tx-9382",
    "status": "CAPTURED",
    "amount": 4900,
    "currency": "USD"
  }
}
~~~

Do not feed this payload directly into internal domain events. The inbound adapter should:

1. Verify signatures and sender authenticity per the security contract.
2. Validate schema and required fields.
3. Translate event codes, IDs, amounts, and timestamps to internal types.
4. Detect whether the event is duplicate or out of order.
5. Invoke a use case or emit an internal domain event per application rules.

Example:

~~~java
final class AcmeWebhookAdapter {
    private final PaymentWebhookTranslator translator;
    private final ApplyPaymentUpdate useCase;

    void receive(AcmeWebhookPayload payload, String signature) {
        verifySignature(payload, signature);

        PaymentUpdate update = translator.toInternal(payload);
        useCase.apply(update);
    }
}
~~~

`PaymentWebhookTranslator` serves as the semantic boundary. The core does not care whether the partner names the event `payment.completed`, `charge.succeeded`, or `transaction.captured`.

For webhooks, account for duplicate delivery, partner retries, event ordering, and stale events arriving after newer ones. Store event IDs or deduplication keys, check version or status before applying, and maintain reconciliation mechanisms in case webhooks are missed.

## 8. Avoid Creating a Single Common Intermediate Model for All Systems

A common mistake is creating one canonical model shared across every integration and forcing every system to translate into it. A standardized model can help on certain platforms, yet if it tries to cover every concept of every partner, it becomes bloated, overly abstract, and difficult to change.

An ACL should translate into **the relevant internal domain model**, not necessarily a global model. An application may have distinct concepts for payments, shipping, and accounting. Collapsing them all into one `ExternalStatus` or `GenericTransaction` can erase critical meaning.

For example, `ShipmentLabelCreated`, `ShipmentPickedUp`, `ShipmentDelivered`, `InvoicePosted`, and `PaymentSettled` represent events across distinct domains. They should not be lumped into one generic `COMPLETED` enum.

A good translation layer preserves important distinctions, strips unnecessary details, and exposes only the concepts internal consumers need.

## 9. ACL in Upstream and Downstream Relationships

When integrating two bounded contexts, one side may control the model that the other must follow. The provider of the model is commonly called *upstream*, and the consumer *downstream*.

If downstream adopts the upstream model directly, upstream terminology and structure can gradually dominate the internal model. An ACL helps downstream protect its own language and rules.

~~~mermaid
flowchart LR
    UP[Upstream Context]
    API[External Contract]
    ACL[Translation Boundary]
    DOWN[Downstream Domain]

    UP --> API
    API --> ACL
    ACL --> DOWN
~~~

An ACL does not reject upstream's model or try to alter upstream's rules. It simply protects downstream from direct dependence on upstream's modeling decisions.

In some collaborations, two sides agree on a shared kernel or a jointly governed contract. When both sides genuinely co-own a model and coordinate changes, a separate ACL may not be necessary for every field. However, never assume you can share entities or internal libraries merely because both systems are built by the same organization.

## 10. Choosing the Right ACL Scope

Too small an ACL may merely rename fields while letting external semantics leak through. Too large an ACL can turn into a complex middle layer duplicating the partner's entire model and inflating maintenance overhead.

You can start with this allocation of responsibilities:

| Responsibility | Where Should It Live? |
|---|---|
| HTTP, SDK, serialization | External client / adapter |
| Mapping field names and data types | Translator / mapper |
| Mapping states and error codes | Semantic translator / policy |
| Internal business rules | Domain model / use case |
| Provider selection and endpoint configuration | Composition Root / configuration |
| Retries, timeouts, circuit breakers | Integration adapter or integration infrastructure |
| Public event schemas | Integration contract |
| Webhook signature verification | Inbound adapter / security boundary |

You do not need a separate class for every mapping line. A single translator can organize small methods per payload or rule group. Split separately when rules carry significant meaning, change independently, or require separate testing.

## 11. Schema Evolution and Compatibility

External systems may add fields, rename codes, change data types, or retire endpoints. The ACL is the right place to absorb compatible changes, though it cannot automatically make every change safe.

Principles:

- Optional new fields can be ignored if they do not alter semantics.
- Missing required fields should produce explicit contract errors.
- New status codes should be handled according to an unknown-value policy.
- Changes in units or field meanings must be verified, not merely cast.
- If schemas are versioned, the adapter needs to detect versions and pick the matching translator.
- When breaking changes occur, adapters for multiple versions may be needed during transition.

For example, if API v1 returns `amount` in cents while API v2 returns a currency-scaled decimal, two translators can both convert into internal `Money`:

~~~java
interface PaymentResponseTranslator<T> {
    PaymentSnapshot toInternal(T response);
}

final class V1PaymentTranslator
        implements PaymentResponseTranslator<V1PaymentResponse> {
    // Convert minor units to Money.
}

final class V2PaymentTranslator
        implements PaymentResponseTranslator<V2PaymentResponse> {
    // Convert decimal and currency per v2 schema.
}
~~~

The core continues using `PaymentSnapshot`. Supporting both schemas remains confined to the integration edge for as long as needed.

Never silently default a missing required field without knowing its meaning. A wrong default can drive unsafe business decisions.

## 12. Testing an ACL for Contract and Semantics

An ACL should be tested as a component responsible for safeguarding the internal model. Tests should verify not just that mappers rename fields properly, but that meaning is preserved.

### Unit Tests for Translators

~~~java
@Test
void settledResponseMapsToInternalSettledStatus() {
    AcmeTransactionResponse response =
            new AcmeTransactionResponse(
                    "tx-9382",
                    "SETTLED",
                    4900,
                    "USD",
                    Instant.parse("2026-12-11T10:15:00Z"));

    PaymentSnapshot snapshot =
            translator.toInternal(response);

    assertEquals(PaymentStatus.SETTLED, snapshot.status());
    assertEquals(
            Money.ofMinorUnits(4900, "USD"),
            snapshot.amount());
    assertEquals("tx-9382", snapshot.reference().value());
}
~~~

Other tests should cover new status codes, error codes, missing fields, wrong types, unsupported currencies, invalid timestamps, and null data where schemas permit.

### Contract Tests for Adapters

Contract tests verify the adapter communicates properly with the partner API:

- Requests hit the right endpoint, headers, and format.
- Authentication credentials are supplied properly.
- Responses matching supported schemas deserialize cleanly.
- Timeouts and HTTP errors translate into suitable internal outcomes.
- Webhooks are authenticated and mapped to the right events.
- Old and new schema versions follow policy.

### Regression Tests for Use Cases

Use cases should be tested against internal ports and fake implementations. That way, business tests do not construct provider DTOs or initialize SDKs. When switching providers, the same use-case test suite keeps running.

## 13. Observability and Error Handling at the Boundary

An ACL hides implementation details from the core, yet it must not discard operational information needed for diagnostics. When integration fails, developers need to know which source failed, what error occurred, which schema was received, and which translator ran.

Useful details to record:

- Partner system name and operation.
- Correlation ID or trace ID.
- Schema version or webhook type.
- Response duration and retry count.
- Normalized internal error category.
- External reference ID protected per data policy.

Never log API keys, access tokens, webhook signatures, card data, or sensitive payloads. If payloads must be stored for investigation, enforce security policies, access control, retention limits, and redaction.

When encountering an uninterpretable response, do not silently drop it. Quarantine the message, log a contract error, alert, and await handling or reconciliation. For financial operations, keep unknown states explicit to prevent duplicate actions.

## 14. Common Mistakes

- **Bringing partner DTOs into the domain:** internal models become tied to external schemas and SDKs.
- **Only renaming fields:** structure changes while differing meanings remain merged.
- **Mapping multiple statuses into one boolean:** loses critical business distinctions like authorized, captured, and settled.
- **Using an overly broad canonical model:** the shared model grows confusing and absorbs concepts outside the internal domain.
- **Letting SDK exceptions leak past ports:** use cases become aware of provider-specific errors.
- **Scattering mappings across multiple use cases:** components interpret the same code differently.
- **Ignoring unknown values:** a partner adding a new status can crash the app or trigger wrong processing.
- **Defaulting missing required fields:** invalid data turns into seemingly valid data.
- **Putting business logic inside mappers:** translators become holders of domain rules rather than translating semantics across boundaries.
- **Not testing real payloads:** mapper unit tests pass while real integration breaks on schemas or units.
- **Depending directly on external events:** internal consumers become tied to partner event names and message structures.

## 15. Process for Building an Anti-Corruption Layer

When integrating a new system or separating a partner model from the core:

1. **Survey the external contract:** identify the partner's schemas, terminology, statuses, units, errors, and lifecycle.
2. **Define the internal language:** clarify the concepts and rules the application domain truly needs.
3. **Define ports around needs:** expose only operations required by use cases.
4. **Design bidirectional translators:** convert internal requests to external models and external responses/events to internal models.
5. **Protect semantics:** verify states, timestamps, currencies, identifiers, and errors carry equivalent meanings.
6. **Keep external SDKs and schemas at the edge:** never let partner DTOs or exceptions leak into domain/application layers.
7. **Specify unknown-value and versioning policies:** define handling for new codes, missing fields, and incompatible schemas.
8. **Test translators and adapters:** use representative fixtures, contract tests, and realistic failure tests.
9. **Monitor operations:** track mapping errors, schema versions, retries, and unknown outcomes.
10. **Review when partners change:** update adapters first, then evaluate impact on ports and internal models.

## 16. Checklist

- [ ] Partner models and terminology do not appear directly in the domain model.
- [ ] The application owns its own ports and collaboration contracts.
- [ ] The ACL translates both structure and business meaning.
- [ ] External statuses are mapped by semantics, not just by name.
- [ ] Currencies, units, timestamps, and identifiers are explicitly normalized.
- [ ] SDK exceptions and error codes do not leak across boundaries.
- [ ] Policies exist for unknown values, missing fields, and new schema versions.
- [ ] External webhooks/messages are authenticated, schema-validated, and translated before entering the core.
- [ ] Mappings are centralized and independently tested.
- [ ] No overly broad canonical models exist, and mappers do not hold misplaced business rules.
- [ ] Logs/traces provide enough diagnostic detail without exposing secrets or sensitive data.
- [ ] Use cases can be tested via fake ports without external SDKs or partner systems.

Isolating external models with an Anti-Corruption Layer helps an application keep ownership of its own language and rules. The ACL absorbs partner schemas, terminology, statuses, and errors and turns them into meaningful internal contracts. When ports reflect application needs, translators are thoroughly tested, and external details stay at the boundary, systems can swap providers or adapt to new schemas with minimal ripple impact on the core.
