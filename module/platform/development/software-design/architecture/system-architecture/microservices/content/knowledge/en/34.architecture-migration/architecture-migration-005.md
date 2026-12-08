# Anti-Corruption Layer to Protect the New Model from Legacy Systems

## 1. Context: Legacy Integration Can Pull the New Model Back to Old Thinking

When modernizing a long-lived system, development teams usually cannot replace the entire application at once. New services must coexist with ERPs, billing systems, CRMs, mainframes, shared databases, batch files, or legacy APIs. Those systems may use different field names, statuses, business rules, and protocols.

For example, the new system models an order as:

```text
Order
- orderId
- customerId
- totalAmount
- currency
- status: DRAFT | CONFIRMED | CANCELLED
- lines[]
```

Meanwhile, the legacy system provides only:

```text
LEGACY_ORD_HDR
- DOC_NO
- CUST_NO
- NET_AMT
- CURR_CD
- DOC_STS: "0", "1", "9"

LEGACY_ORD_DTL
- DOC_NO
- ITEM_NO
- QTY
- UNIT_NET
```

Status codes `0`, `1`, and `9` may carry historical meanings, and `NET_AMT` may exclude taxes or shipping fees. If the new model directly adopts legacy fields, enums, and rules, old concepts bleed into the new domain. Replacing the legacy system then becomes difficult because the new implementation depends deeply on legacy representations.

An **Anti-Corruption Layer (ACL)** is an integration boundary that translates models and semantics between an external system and an internal model. An ACL protects the new domain model from being dominated by the APIs, schemas, terminology, protocols, and rules of a legacy system or another bounded context.

An ACL does more than rename fields. It must keep **business meanings consistent inside the new model**, while isolating differences and limitations of the legacy system in a single place that can be controlled, observed, tested, and gradually replaced.

### Learning Objectives

After this lesson, you will be able to:
1. Explain the role of an ACL in Domain-Driven Design and architecture modernization.
2. Distinguish an ACL from technical adapters, facades, API gateways, mappers, and shared domain models.
3. Identify differences in language, states, data, transactions, and errors that must be isolated.
4. Design a translation model between legacy contracts and the new domain model.
5. Handle synchronous, asynchronous, retry, idempotency, and consistency concerns across boundaries.
6. Organize ACLs by bounded context and data ownership.
7. Execute strangler migrations without letting legacy semantics leak into the new system.
8. Test contracts, mappings, errors, and historical data edge cases.
9. Monitor integration quality and plan the narrowing or removal of the ACL once legacy is replaced.

## 2. What Is an Anti-Corruption Layer?

In DDD, each bounded context has a model, language, and rules valid within its boundary. Two contexts may both use the word "Customer" without describing the same concept.

For example:
- CRM views Customer as a relationship profile, marketing preferences, and interaction history.
- Billing views Customer as the party responsible for payment, billing address, and credit terms.
- Identity views User as a principal with credentials, roles, and authentication state.
- Commerce views Buyer as the person placing transactions and receiving the shopping experience.

If the new system directly imports CRM DTOs or entities, CRM's model can become the default language inside Commerce. A CRM change could force Commerce code edits even when Commerce's business meaning has not changed.

An ACL establishes a boundary:

```text
      Legacy CRM Context
  API / DTO / schema / status codes
                |
                v
       [ ACL / Translator ]
       - protocol adapter
       - validation
       - semantic mapping
       - error translation
       - identity correlation
                |
                v
       New Commerce Context
       Buyer / Purchase / Order
       rules and invariants owned here
```

An ACL:
- Reads external system contracts.
- Validates and converts data into internal language.
- Maps states and behaviors by business meaning.
- Isolates legacy protocols, errors, and quirks.
- Preserves invariants of the new domain.
- Prevents legacy internal types and enums from leaking across public boundaries.
- Provides a centralized place to measure, test, and replace integrations.

**An ACL is a boundary with semantic responsibility**, not a fancy name for an auto-mapping library.

## 3. How Legacy Can "Corrupt" a New Domain

Corruption takes several forms.

### 3.1 Language Corruption

New code starts using names like `DOC_NO`, `CUST_NO`, `FLG_09`, or `LEGACY_STATUS_1` inside domain entities. Legacy vocabulary spreads into new business logic, causing the model to no longer reflect the language agreed upon by the domain team.

### 3.2 Data Structure Corruption

The new domain directly uses:
- Legacy DTOs as service parameters.
- Legacy JPA entities in the domain layer.
- Legacy database column types and nullability rules.
- Status enums holding historical numeric or string codes.
- A shared model library modified simultaneously by multiple contexts.

This causes legacy schema changes to ripple across multiple modules.

### 3.3 Business Rule Corruption

For example, legacy lets an order transition from `CANCELLED` back to `OPEN` because of an internal reopen workflow. The new domain forbids that transition after a refund occurs. Copying old logic verbatim breaks the new model's invariants.

### 3.4 Error and Protocol Corruption

Legacy returns HTTP 200 with an error code in the body, SOAP faults, or file responses with custom error headers. If domain services must understand those conventions, protocol details have escaped the boundary.

### 3.5 Operational Corruption

The new model depends on:
- Batches running at a fixed hour.
- Legacy supporting only one request at a time.
- Timeouts failing to distinguish "unprocessed" from "processed but response lost."
- Fields editable only via legacy screens.
- Legacy requiring shared session cookies or shared credentials.

These constraints must be turned into explicit integration policies rather than scattered as workarounds across every use case.

## 4. Distinguishing ACL from Related Patterns

| Pattern | Primary responsibility | Relationship to ACL |
| --- | --- | --- |
| **Adapter** | Converts interfaces/protocols so two components interoperate | May be a technical building block inside an ACL |
| **Translator/Mapper** | Converts data and meaning between two models | Core component of an ACL |
| **Facade** | Provides a simplified interface over a complex subsystem | Can sit in front of an ACL, yet does not necessarily translate domain semantics |
| **API Gateway** | Routing, auth, rate limiting, edge concerns | Typically at the network edge; does not replace domain translation |
| **DTO mapper** | Copies/reshapes object structures | Insufficient when business semantics differ |
| **Strangler Fig** | Replaces legacy capabilities piece by piece | ACLs typically protect the new parts during transition |
| **Shared Kernel** | Shares part of a model/code between contexts by tight agreement | Serves a different goal; do not use shared models to force contexts to match |
| **Open Host Service** | Context exposes a stable public interface to consumers | Can act as the provider-side contract, while ACL sits on the consumer side |

For example, an API Gateway can verify a JWT and route a request to a Legacy SOAP Adapter. Yet if `CUSTOMER_TYPE=03` must be interpreted as `BusinessBuyer` or `ConsumerBuyer` according to Commerce rules, that belongs to domain translation inside the ACL.

A technical adapter merely helps calls succeed; an ACL also ensures **the received meaning matches the internal model**.

## 5. ACL in DDD Context Maps

A Context Map describes relationships between bounded contexts. Common relationships include:
- Upstream/downstream.
- Customer/Supplier.
- Conformist.
- Anti-Corruption Layer.
- Open Host Service.
- Published Language.
- Shared Kernel.

When an upstream context cannot or should not change for downstream needs, downstream can build an ACL.

```text
[Legacy Billing Context]
      |
      | legacy invoice schema / API
      v
[Billing ACL owned by New Finance Context]
      |
      | Invoice, Money, TaxBreakdown
      v
[New Finance Domain]
```

The ACL belongs to the **protected context** or the integration team owning it for that context, because that team understands the internal model being shielded. The legacy provider still owns its own contracts and data.

Placing the ACL inside the legacy team and forcing the new model to use legacy DTOs inverts the boundary's purpose. Both teams can collaborate on contract design, yet the consumer must control translation into its own domain.

### When to Use an ACL

An ACL is especially helpful when:
- Legacy has a language or data model ill-suited to the new domain.
- Upstream is owned by a vendor/another unit and hard to change.
- Multiple systems carry different semantics despite identical field names.
- Migrating from a monolith to microservices capability by capability.
- An integration has idiosyncratic errors, protocols, or data quality.
- Preventing legacy dependencies from spreading across multiple bounded contexts.

You do not need a heavy ACL for every integration. If two sides genuinely share a language and stable contract, a thin adapter suffices. ACL weight should match semantic divergence and risk.

## 6. Start by Identifying Semantic Differences

Before writing mappers, build a concept comparison table:

| Concept | Legacy meaning | New domain meaning | Action |
| --- | --- | --- | --- |
| Customer | An account in CRM | Buyer executing transactions | Lookup/correlation, do not reuse ID directly |
| Order status `0` | May mean draft or newly entered | DRAFT | Verify against docs and real data |
| Order status `1` | May mean recorded, not necessarily paid | CONFIRMED only after new invariants | Do not map mechanically |
| Net amount | Pre-tax/pre-fee value | Money total structured with line/tax/fee | Recalculate or obtain sourced breakdown |
| Date | Local date in office timezone | Instant or business date per use case | Clarify timezone/semantics |
| Empty string | Not entered or unknown | Optional value/unknown | Do not blindly turn into empty domain value |
| Deleted flag | Soft delete/hidden | Archived/removed per lifecycle | Clarify behavior |

For every field, ask:
1. What business fact does this field represent?
2. Who creates it and who is authorized to change it?
3. How do null, empty, zero, and missing differ?
4. Does the value carry units, currency, timezone, or locale?
5. Have status codes kept identical meanings over time?
6. Is there historical data with bad formats or exceptions?
7. When unmappable, should we reject, quarantine, or keep unknown?
8. Can it be cross-checked against another source to verify?

**Identical names do not prove identical meanings.** Conversely, different names can represent the same business fact; analyze contracts and rules, not just code.

## 7. Designing Integration Layer Boundaries

An illustrative structure:

```text
application/
  usecase/
    ImportLegacyOrder.java

domain/
  model/
    Order.java
    BuyerId.java
    Money.java
    OrderStatus.java
  service/
    OrderImportPolicy.java

integration/
  legacyorder/
    LegacyOrderClient.java
    LegacyOrderResponse.java
    LegacyOrderTranslator.java
    LegacyOrderAcl.java
    LegacyErrorTranslator.java
    LegacyIdentityResolver.java

infrastructure/
  http/
  persistence/
```

Role separation:
- **LegacyOrderClient:** handles HTTP/SOAP/file protocols, authentication, timeouts, and parsing.
- **LegacyOrderResponse:** DTO mirroring the external contract strictly, living only inside the integration boundary.
- **LegacyOrderTranslator:** converts legacy payloads into domain commands/value objects.
- **LegacyOrderAcl:** orchestrates client, translator, identity resolver, and domain use cases.
- **LegacyErrorTranslator:** converts error codes/faults into meaningful internal error types.
- **LegacyIdentityResolver:** maps external IDs to internal identities.
- **Domain model:** holds only concepts and invariants of the new domain; never imports legacy DTOs.

Another layout could use an `acl` or `anti_corruption` package. Directory names matter less than **dependency direction**: the new domain must never depend directly on legacy DTOs, clients, or persistence models.

## 8. Dependency Direction: Keeping the New Model Unbound by Legacy

A clean boundary:

```text
Legacy system
     ^
     | protocol/DTO
     |
Legacy client + DTO
     |
Translator / ACL
     |
New application command
     |
New domain model
```

In code, interfaces needed by the application should be phrased in the application's language. Outer adapters implement those interfaces and translate contracts.

Example:

```java
public interface LegacyOrderLookup {
    Optional<ExternalOrderSnapshot> findByReference(
        ExternalOrderReference reference
    );
}
```

`ExternalOrderSnapshot` remains an integration concept, not necessarily a domain entity. A use case can accept an internal command:

```java
public record ImportOrderCommand(
    String sourceReference,
    BuyerId buyerId
) {}
```

Do not pass `LegacyOrderResponse` into `Order.importFromLegacy(...)` if that forces the domain to know the provider's schema. Instead, application/ACL converts the payload into a meaningful command.

## 9. Status Mapping Example: Never Map Enums by Position

Suppose legacy has:

```java
public enum LegacyStatus {
    CODE_0,
    CODE_1,
    CODE_2,
    CODE_9
}
```

The new domain has:

```java
public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    FULFILLING,
    COMPLETED,
    CANCELLED,
    PENDING_REVIEW
}
```

Never do:

```java
OrderStatus status =
    OrderStatus.values()[legacyStatus.ordinal()];
```

Ordinals depend on enum declaration order and convey zero business meaning. Nor should you guess `0 -> DRAFT` if legacy docs note `0` could mean "not yet confirmed by accounting."

Use an explicit mapping table:

```java
public OrderStatus translateStatus(
    LegacyOrderStatus legacy,
    LegacyOrderFacts facts
) {
    return switch (legacy.code()) {
        case "0" -> {
            if (facts.isSubmitted()) {
                yield OrderStatus.PENDING_REVIEW;
            }
            yield OrderStatus.DRAFT;
        }
        case "1" -> {
            if (facts.isPaymentConfirmed()
                && facts.hasValidLines()) {
                yield OrderStatus.CONFIRMED;
            }
            yield OrderStatus.PENDING_REVIEW;
        }
        case "2" -> OrderStatus.FULFILLING;
        case "9" -> OrderStatus.CANCELLED;
        default -> throw new UnsupportedLegacyStatus(
            legacy.code()
        );
    };
}
```

This is illustrative pseudocode; status meanings and conditions must be confirmed with domain experts and actual contracts. If data is insufficient to decide, **do not guess**. Route the record to quarantine/manual review or represent an unknown state within the integration workflow, per contract.

The new domain status should reflect **verified business facts**, not blindly mirror codes sent by legacy.

## 10. Mapping Data with Explicit Units and Rules

### Money and Currency

Legacy may return `NET_AMT=125000` and `CURR_CD=VND`. The new domain should use a `Money` type pairing amount and currency, never storing money as `double`.

```java
public record Money(
    BigDecimal amount,
    Currency currency
) {}
```

You must know:
- Whether the amount is in major or minor units.
- Decimal scale per currency.
- Rounding mode.
- Whether price includes tax.
- Whether shipping/discounts are already applied.
- Whether negative amounts are valid for refunds/adjustments.
- Whether legacy uses locale-specific commas/periods.

Never multiply or divide by 100 automatically simply because a field is named `AMT`. Contracts may return decimal strings or integer minor units.

### Date and Time

Distinguish:
- `Instant`: an absolute point in time.
- `LocalDate`: a business calendar date without time of day.
- `LocalDateTime`: local date and time without timezone.
- `ZonedDateTime`/`OffsetDateTime`: carries explicit timezone/offset rules.
- Business date: accounting/trading date governed by custom calendars.

A legacy system storing `2026-11-12 00:30` in Bangkok/Vietnam time will be misinterpreted if parsed as UTC. The ACL must know the source timezone, daylight saving rules if relevant, and how to treat missing offsets.

### Null, Empty, and Default

These values:
- Missing field in payload.
- `null` value.
- Empty string.
- Whitespace-only string.
- Numeric `0`.
- `UNKNOWN` code.

May each represent different states. An ACL should not collapse all of them into `null` if the domain distinguishes "unknown," "not applicable," and "confirmed absent."

### Units and Quantities

If legacy returns weight in grams while the domain uses kilograms, convert with explicit scale/rounding. For length, volume, timezone, locale, and percentages, units belong in the contract or mapping policy; avoid magic conversions hidden in business logic.

## 11. Correlation IDs and Identity Mapping

Legacy IDs are often unsuitable as new domain IDs:
- Legacy customer numbers may be reused after account closure.
- Order references may be unique only within one business unit.
- A system with multiple company codes may reset sequences yearly.
- IDs with leading zeros may get converted into numbers by parsers.
- Records may merge or split during migration.

Designing identity mapping:
1. Identify source ID namespaces: system, tenant, company, region.
2. Retain raw external identifiers when auditing requires it.
3. Map to stable internal IDs.
4. Enforce unique constraints on composite external keys if business rules permit.
5. Handle merges, aliases, and collisions with audits.
6. Never treat numeric-looking IDs as quantities; preserve meaningful leading zeros.
7. Never adopt an external ID as the domain primary key solely for migration convenience.

Example:

```text
External identity:
  sourceSystem = LEGACY_ERP
  companyCode = VN01
  externalCustomerNo = "00008421"

Internal identity:
  buyerId = "buyer_01J..."
```

Mappings should be durably persisted when correlation is needed across retries, replays, and reconciliation. Using cache alone risks losing mappings during DR and creating duplicate entities.

## 12. Translating Legacy Errors into Domain-Level Outcomes

A legacy endpoint may return:

```json
{
  "success": false,
  "errorCode": "E-104",
  "message": "Document locked by user"
}
```

Domain/application code should never know `E-104`. The ACL translates it into semantic error categories:

| Legacy outcome | Integration interpretation | Domain/application action |
| --- | --- | --- |
| E-104 | Record locked | Conditional retry or report conflict |
| E-210 | Customer code missing | Reject or require identity resolution |
| E-500 | Upstream system error | Transient/unknown, apply retry budget |
| HTTP timeout | Unknown if upstream processed it | Query/reconcile by operation ID |
| Invalid payload | Contract/data quality error | Quarantine and alert |

Do not map every error into `LegacyIntegrationException` and force callers to parse string messages. Classify into:
- Validation/business rejection.
- Authentication/authorization failure.
- Not found/identity mismatch.
- Conflict/concurrency.
- Rate limit/quota.
- Transient availability.
- Unknown outcome.
- Contract/schema incompatibility.

Crucially, **a timeout does not mean a command was not executed**. If legacy committed data while the response was lost, non-idempotent retries create duplicate records. Maintain operation IDs, reference lookups, or reconciliation.

## 13. ACL and Anti-Corruption for Synchronous APIs

A synchronous flow:

```text
New Order Use Case
      |
      v
Legacy Order ACL
      |
      +--> Translate command to legacy request
      |
      +--> Legacy HTTP/SOAP client
      |
      +--> Translate response/error
      |
      v
New domain result
```

Design considerations:
- Explicit end-to-end deadline.
- Bounded connect/read timeouts.
- Retry only for errors classified as transient and operations with safe semantics.
- Circuit breakers to avoid piling load onto a degraded legacy system.
- Bulkheads so slow legacy calls do not exhaust all threads/connection pools in the new service.
- Rate limits respecting upstream quotas.
- Caching only for data with suitable freshness policies.
- Correlation IDs for traceability.
- Idempotency or read-after-timeout reconciliation for commands.

Do not let domain services configure arbitrary per-call timeouts for legacy. Centralize integration policies in the ACL/client with telemetry.

## 14. ACL and Asynchronous Integration

When legacy supports batch files, polling, or message queues, the ACL translates events/records into internal commands:

```text
Legacy batch / CDC / queue
          |
          v
Legacy Ingestion ACL
          |
          +--> Parse + validate
          +--> Translate legacy semantics
          +--> Resolve identity
          +--> Deduplicate/version check
          |
          v
New domain command / inbox
          |
          v
Domain application
```

Questions to resolve:
- What file headers/versions and encodings exist?
- If a file is re-sent, how is the batch identified?
- Are errors isolated per record or does the whole file fail?
- How is ordering guaranteed across files/records?
- Are watermarks or sequences available?
- Are duplicate events detected via stable event IDs or composite business keys?
- If ingestion stops mid-way, where is the checkpoint?
- Can bad records be quarantined without breaking business ordering?

The ACL may retain raw payloads under strict controls for investigation, applying retention, encryption, and data minimization. Never dump raw sensitive data into logs.

## 15. Keeping the Internal Model Clean: Preventing Legacy DTOs from Leaking

What to avoid:

```java
@Entity
public class Order {
    @Column(name = "DOC_NO")
    private String docNo;

    private String legacyStatusCode;

    public void updateFromLegacy(
        LegacyOrderResponse response
    ) {
        this.legacyStatusCode = response.status();
    }
}
```

Here the domain entity directly knows the legacy schema and protocol. A cleaner boundary:

```java
public record LegacyOrderResponse(
    String docNo,
    String custNo,
    String netAmount,
    String currencyCode,
    String documentStatus
) {}

public record ImportOrderCommand(
    OrderId orderId,
    BuyerId buyerId,
    Money total,
    OrderStatus status
) {}
```

The translator converts `LegacyOrderResponse` into command/domain inputs. The domain knows only `OrderId`, `BuyerId`, `Money`, and `OrderStatus`.

When mapping requires domain rules, avoid stuffing logic into MapStruct expressions or static utilities. Separate:
- Structural mapping: simple renames/unit conversions.
- Semantic mapping: requiring domain policies and facts.
- Identity resolution: persistent mapping lookups.
- Validation: verifying contracts and invariants.
- Error translation: mapping provider errors to internal outcomes.

**Mapping tools do not substitute for domain understanding.**

## 16. Java/Spring Boot: Implementation Skeleton

Example package layout:

```text
com.example.orders
├── domain
│   ├── model
│   ├── policy
│   └── repository
├── application
│   ├── command
│   ├── port
│   └── usecase
└── integration
    └── legacyerp
        ├── client
        ├── dto
        ├── translator
        ├── acl
        └── error
```

Application-side port:

```java
public interface LegacyOrderPort {
    LegacyOrderSnapshot fetch(
        ExternalOrderReference reference
    );
}
```

Integration-side DTO:

```java
public record LegacyOrderDto(
    String docNo,
    String customerNo,
    String amount,
    String currency,
    String statusCode
) {}
```

Translator:

```java
@Component
public class LegacyOrderTranslator {

    public LegacyOrderSnapshot translate(
        LegacyOrderDto source,
        BuyerId buyerId
    ) {
        Money total = parseMoney(
            source.amount(),
            source.currency()
        );

        OrderStatus status = mapStatus(source.statusCode());

        return new LegacyOrderSnapshot(
            new ExternalOrderReference(source.docNo()),
            buyerId,
            total,
            status
        );
    }
}
```

ACL adapter:

```java
@Component
@RequiredArgsConstructor
public class LegacyOrderAcl implements LegacyOrderPort {

    private final LegacyOrderHttpClient client;
    private final LegacyOrderTranslator translator;
    private final LegacyIdentityResolver identityResolver;

    @Override
    public LegacyOrderSnapshot fetch(
        ExternalOrderReference reference
    ) {
        LegacyOrderDto dto = client.fetch(reference.value());

        BuyerId buyerId =
            identityResolver.resolve(dto.customerNo());

        return translator.translate(dto, buyerId);
    }
}
```

This is a conceptual skeleton. Production code must add validation, exception mapping, timeouts, metrics, trace propagation, authorization, resilience, and tests. Depending on the use case, the port may return a domain command/input instead of `LegacyOrderSnapshot`.

### Dependency Rules

- Domain never imports Spring HTTP clients or legacy DTOs.
- Application defines ports matching use-case needs.
- Integration implements ports and depends on clients/translators.
- DTOs must never be returned across public domain APIs.
- Never share a legacy DTO library across multiple bounded contexts.
- Mapping policies need independent tests with sample data.

## 17. Handling Unmappable Statuses

Not every legacy status has a counterpart in the new domain. Legacy may have `CLOSED_BY_BATCH`, `REVERSED_PENDING`, or historical codes existing only in old data.

Options:
1. **Map to an equivalent internal state** when business meaning is clear.
2. **Map to a pending/review state** if extra evidence is needed before deciding.
3. **Quarantine the record** if payload is invalid or invariants cannot be guaranteed.
4. **Reject the operation** if the request is disallowed by policy.
5. **Preserve the source fact** as integration metadata for audit, without letting it drive domain behavior.
6. **Escalate mapping policy** if new statuses appear frequently.

Do not build an internal enum containing every legacy code just to avoid parse errors. That couples the new domain to the provider's history.

An `UNKNOWN` state must itself have a clear meaning and behavior: is it an unknown source value, unknown outcome, or unclassified? Never use a single catch-all label for all cases.

## 18. Bidirectional Sync and Data Ownership

An ACL does not imply strictly one-way traffic. During migration, the new domain may send commands to legacy or sync data both ways. Yet **every business fact requires a clear owner**.

Example:
- Legacy ERP remains the system of record for accounting codes.
- New Commerce owns Buyer experience and the new Order lifecycle.
- ACL sends ERP status update commands per contract.
- ERP returns results, and the ACL interprets them into domain outcomes.
- Never allow both systems to edit the same fact without a conflict policy.

Before designing bidirectional sync, answer:
1. Which source is authoritative for each field/fact?
2. Who may write, and under what conditions?
3. Are versions/sequences or optimistic concurrency used?
4. When both sides change concurrently, how are conflicts resolved?
5. Are tombstone/deletion semantics defined?
6. How much sync lag violates business rules?
7. Are reconciliation and audit trails in place for corrections?

**Bidirectional sync is not two webhooks updating each other.** Without ownership and version rules, systems can trigger feedback loops or overwrite newer data with older versions.

## 19. Preventing Loops and Duplicates in Synchronization

Consider a scenario:
1. New system sends `BuyerUpdated` to legacy.
2. Legacy emits `CustomerChanged`.
3. ACL receives the event and updates New system.
4. New system emits `BuyerUpdated` again because state changed.

Without origin/correlation metadata, the loop can repeat endlessly.

Safeguards:
- Attach event ID, causation ID, source system, and operation ID.
- Distinguish user/domain-originated updates from sync-mirror updates.
- Track per-record versions or sequences.
- Deduplicate events and commands.
- Emit domain events only when business state actually changes, not on mirror updates.
- Define conflict resolution and field-level ownership.
- Include loop detection and alerts.

Do not ignore an event simply because its source system is legacy; it may carry genuinely new business facts. Distinguish the emitting source from the fact's authoritative owner.

## 20. Idempotency and Timeouts When Invoking Legacy Commands

Suppose the ACL sends `CreateInvoice`:
- Legacy creates the invoice.
- The response times out.
- The ACL retries.
- Legacy creates a second invoice.

You need a stable operation identity:
```text
operationId = invoice-create:order-42:v1
sourceReference = order-42
requestHash = stable hash of canonical command
```

If the provider supports idempotency keys, follow their exact semantics and retention windows. Otherwise:
- Query by business reference before retrying.
- Maintain a durable integration journal.
- Distinguish known failures from unknown outcomes.
- Reconcile after timeouts.
- Route unverifiable cases to manual review.
- Never generate a new ID on every retry.

An integration journal can store:
- Operation ID.
- Request identity/hash.
- Upstream reference.
- State: `CREATED`/`SENT`/`ACKNOWLEDGED`/`UNKNOWN`/`RECONCILED`.
- Attempt count and timestamps.
- Correlation/trace IDs.
- Sanitized response summary.

Do not use the journal as a business ledger. It is integration coordination evidence requiring its own retention and access policies.

## 21. ACL and Transactional Outbox/Inbox

If the new domain commits to its database and needs to send commands/events to legacy, do not dual-write arbitrarily:

```text
New Domain DB transaction
  ├─ update Order state
  └─ write Outbox command
          |
          v
     ACL Relay
          |
          v
     Legacy system
          |
          v
     Response / callback
          |
          v
     ACL translator + Inbox
          |
          v
     New Domain application
```

Outbox guarantees the business update and intent to send the command/event commit in the same internal transaction. The relay may deliver duplicates, so the ACL needs stable operation IDs and legacy/providers need deduplication or outcome lookups.

Inbox records received events alongside business state in an internal transaction. Yet it does not create an atomic transaction with legacy. If legacy executed a command while the callback was lost, reconciliation is still required.

## 22. Errors, Retries, Timeouts, and Circuit Breakers in the ACL

The ACL is an ideal boundary for resilience policies because it understands provider-specific behavior.

| Situation | Behavior to consider |
| --- | --- |
| Validation rejection from legacy | Do not retry; convert to business outcome |
| 401/403 | Check credentials/authorization; alert, do not retry repeatedly |
| 404 | Distinguish missing resource vs. wrong route |
| 409/lock conflict | Conditional retry or return conflict |
| 429 | Respect quota/`Retry-After` and rate limits |
| Transient 5xx | Bounded retry with exponential backoff/jitter if operation is safe |
| Timeout before send | May retry based on client/network evidence |
| Timeout after send | Unknown outcome; query/reconcile before retry |
| Schema mismatch | Quarantine/alert, do not retry infinitely |
| Circuit open | Fail fast or enqueue command durably if contract permits |

Never configure retries independently in Gateway, ACL, HTTP client, and legacy SDK without a total retry budget. If each layer retries three times, one operation can trigger far more upstream calls than intended.

### Deadline-Aware Timeouts

```text
User request deadline: 2 seconds
  ├─ auth: 100 ms
  ├─ ACL call: 1,200 ms
  ├─ local work: 300 ms
  └─ response/overhead reserve: 400 ms
```

These numbers are illustrative. Deadlines must propagate across layers, with remaining time deciding whether to invoke dependencies. Never set timeouts larger than the caller's deadline and hold threads pointlessly.

## 23. Data Quality and Quarantine

Legacy data may contain:
- Unmapped customer IDs.
- Unsupported currency codes.
- Malformed dates.
- Negative quantities violating business rules.
- Duplicate business references.
- Unrecognized statuses.
- Truncated fields from old schemas.
- Missing fields from historical migrations.
- Incorrect character encodings.

The ACL should classify:
- **Syntactic invalidity:** payload cannot be parsed.
- **Contract invalidity:** missing required fields or wrong schema version.
- **Semantic invalidity:** parsable values violating business meaning/rules.
- **Reference mismatch:** identity/relationship cannot be resolved.
- **Temporal inconsistency:** invalid version or timestamp.
- **Unknown value:** valid schema yet unrecognized code/status.

Quarantine:
- Store references and minimal necessary raw payloads securely.
- Record error class, mapping version, and correlation ID.
- Assign an owner and resolution deadline.
- Allow fixing mappings and performing controlled replays.
- Never silently drop records or coerce them to defaults.
- Track metrics by error type and record age.

If data is sensitive, raw payloads need encryption, retention limits, and minimal access. Never dump full request bodies into logs for debugging convenience.

## 24. Security at the Integration Boundary

ACLs typically communicate across trust boundaries:
- Service-to-service authentication and dedicated credentials.
- Least privilege for required operations.
- TLS and certificate verification.
- Managed secret rotation.
- Clear audience/scope and tenant context.
- Input validation to prevent injection/unsafe deserialization.
- Never trust identity or roles solely from fields inside legacy payloads.
- Never log PII/secrets in logs/traces.
- Enforce egress controls and endpoint allowlists where policy requires.
- Audit data-mutating actions and admin operations.

An ACL must never escalate user privileges. For example, a request from Buyer A must never use a shared ERP credential to read Buyer B's data simply because the adapter holds broad technical privileges. Propagate context and enforce authorization at the proper resource owner.

### Trust Boundary and Data Minimization

```text
Untrusted legacy response
          |
          v
Parse + schema validation
          |
          v
Authorization / tenant mapping
          |
          v
Semantic translation
          |
          v
Minimal domain command
          |
          v
New domain
```

A schema-valid payload can still contain another tenant's data or an unauthorized state. Validation and authorization are two separate steps.

## 25. Contract Versioning and Legacy Changes

Legacy changes infrequently, yet contracts can still shift due to:
- Vendor upgrades.
- Added fields or enums.
- Encoding/date format changes.
- SOAP WSDL updates.
- Batch file header changes.
- API moves from v1 to v2.
- Changed status interpretations after internal migrations.

The ACL should:
1. Tag explicit contract versions or detect formats cleanly.
2. Maintain representative test fixtures for supported versions.
3. Have compatibility policies and deprecation windows.
4. Handle unknown fields/enums according to policy.
5. Never silently coerce new values to defaults.
6. Version mapping rules when semantics change.
7. Support replay/backfill when mapping policies must correct derived data.
8. Test old/new payloads in staging before cutover.

If a legacy status changed meaning on an effective date, version or context metadata is needed to know which semantics apply. Mapping one code solely with current logic can misinterpret historical data.

## 26. ACL in Strangler Fig Migration

Strangler Fig incrementally replaces legacy functionality with new parts while traffic routes by capability or use case.

```text
                Client
                  |
                  v
             Routing layer
               /      \
              /        \
       New service    Legacy app
            |              |
            |              |
         New DB       Legacy DB/API
            |
            v
      New domain model

Legacy integration ACL
      bridges only
      where needed
```

Roadmap:
1. Select a capability with clear boundaries and owner.
2. Identify which data/behaviors remain owned by legacy.
3. Build an ACL so the new model avoids direct dependency on legacy contracts.
4. Route a portion of read/write traffic to the new service per policy.
5. Reconcile old/new outputs during shadow/canary phases.
6. Transfer ownership of business facts and write paths under control.
7. Retire old consumers/endpoints once traffic hits zero.
8. Remove the ACL once dependencies genuinely disappear, or retain a necessary adapter for remaining providers.

Do not force every request through an ACL once a capability is fully migrated with no legacy dependency. An ACL is an integration-isolation tool, not a mandatory permanent layer.

## 27. Read Paths and Write Paths May Require Different Strategies

### Read Path

Options:
- Query legacy APIs.
- Sync periodically into a new projection.
- Consume CDC/events.
- Use caches with freshness contracts.
- Backfill historical records.

Define freshness, ownership, conflicts, and behavior when sources are unavailable.

### Write Path

Higher risk due to side effects:
- Is legacy the source of truth?
- Can writes be safely retried?
- Is dual-write involved?
- Are transactions/compensation required?
- When timeouts yield unknown outcomes, how is status queried?
- Who emits events post-commit?
- Can code roll back without rolling back business operations?

Some systems adopt **strangler read first**, then cut over writes after projections and mappings are verified. This is not universal; business criticality and sync feasibility may dictate otherwise.

Never use stale read replicas/projections as the basis for write decisions if freshness fails invariants.

## 28. Shadow Traffic and Dual-Run

Before switching traffic, send a read-only request copy to the new system or compare outputs of both systems:

```text
Real request
    |
    v
Legacy response -----------------> User (current path)
    |
    +---- shadow copy ------------> New ACL/domain
                                      |
                                      v
                                 Compare outputs
                                      |
                                      v
                                Metrics/report
```

Guidelines:
- Shadow requests must never generate real side effects.
- Redact/minimize sensitive data.
- Cap traffic rates and load on legacy/new.
- Compare by semantic equivalence, not raw JSON.
- Record versions and mapping rules.
- Classify valid differences vs. real defects.
- Never let shadow results write into canonical databases.

Write dual-runs are far more complex. If both systems process payments, ship goods, or issue invoices, duplicate side effects result. Run writes in parallel only with sandboxes, simulations, or proven fencing/deduplication mechanisms.

## 29. Data Cutover: Snapshots, Change Streams, and Reconciliation

A migration workflow may include:
1. Snapshot legacy data at a defined watermark/sequence.
2. Import and map into the new model.
3. Consume changes after the watermark.
4. Reconcile counts, relationships, and business invariants.
5. Run shadow reads and compare semantic outputs.
6. Temporarily control writes during cutover windows if needed.
7. Switch ownership/routing.
8. Monitor mismatches and rollback gates.
9. Keep legacy read-only for the retention period.
10. Decommission once evidenced.

```text
Legacy snapshot at W
       |
       v
ACL import + translation
       |
       v
New domain/projection
       |
       +<--- changes after W (CDC/events)
       |
       v
Reconcile + parity checks
       |
       v
Controlled cutover
```

Without reliable sequences/CDC, simple timestamps can create gaps or duplicates. Use source-appropriate watermarks, stable keys, and reconciliation windows.

## 30. ACL and Eventual Consistency

When an ACL reads from legacy and updates a new projection asynchronously:
- Users may see stale data.
- An older update may arrive after a newer one.
- Retries may emit duplicates.
- A full snapshot import may overwrite newer deltas.
- Consumer lag may spike when legacy sends bursts.

Mechanisms:
- Per-entity version/sequence.
- Monotonic updates: apply only newer versions per contract.
- Stable event/record IDs.
- Idempotent upserts.
- Durable checkpoints.
- Bounded retries and DLQ/quarantine.
- Periodic reconciliation.
- Freshness SLIs and "data syncing" states if needed.

Never rely on `updated_at` as a version if timestamps lack precision or multiple writers can produce identical values. Use sequences, rowversions, ETags, or provider change tokens.

## 31. Organizing ACLs by Ownership and Accountability

An ACL should have owners just like any critical service/integration:
- The team owning the new bounded context owns semantic mapping into the domain.
- Platform/integration teams own client libraries, credentials, connectivity, or broker infrastructure per division of duties.
- Legacy owners remain accountable for their contracts and availability.
- Domain experts validate business mappings.
- Security reviews trust boundaries and data handling.
- Operations monitors SLOs, retries, lag, and quarantine.

A critical ACL needs:
- Contract owner.
- Business mapping owner.
- On-call/escalation.
- Dashboards and runbooks.
- Schema/fixture versions.
- Dependency inventory.
- Decommission criteria.

If an ACL is a shared library across contexts, avoid putting any single context's domain model into the shared library. Share technical transport/client primitives if appropriate, while keeping semantic translation at each consumer boundary.

## 32. Observability: Measuring Both Technical and Translation Errors

An ACL can return HTTP 200 while mapping values wrongly. Therefore multiple metric groups are needed:

| Metric | Purpose |
| --- | --- |
| `acl_requests_total` by operation/outcome | Integration traffic and outcomes |
| `acl_latency_seconds` p50/p95/p99 | Upstream and total ACL latency |
| `acl_translation_failures_total` | Unmappable schemas/semantics |
| `acl_unknown_enum_total` | New/unsupported status values |
| `acl_identity_resolution_failures_total` | Unresolved IDs |
| `acl_upstream_timeout_total` | Timeouts, including unknown outcomes |
| `acl_retry_attempts_total` | Retry amplification |
| `acl_circuit_state` | Breaker state |
| `acl_quarantine_records` / oldest age | Data needing investigation |
| `acl_sync_lag_seconds` | Freshness during async sync |
| `acl_reconciliation_mismatch_total` | Divergence between source and new model |
| `acl_contract_version` | Active payload/provider versions |
| `acl_deprecated_path_usage` | Tracking retirement of legacy routes |

Never put raw customer/order IDs into metric labels due to cardinality and privacy. Use access-controlled traces/logs, correlation IDs, and sampling policies.

### Cross-Boundary Tracing

```text
New API request
  -> use case
  -> ACL
  -> legacy HTTP call
  -> translator
  -> domain command
  -> DB transaction
```

Traces should capture:
- Provider/system name and operation.
- Contract version/mapping version.
- Latency, retry count, and outcome class.
- Correlation/causation IDs.
- Error category, free of secrets/raw PII.
- Protected domain operation ID.

If legacy lacks trace-context support, the ACL can record external request IDs and correlation mappings to link logs on both sides.

## 33. Testing the ACL: Contracts, Mappings, and Failure Behavior

### 33.1 Mapping Unit Tests

Test:
- Every supported legacy status.
- Unknown statuses.
- Null/empty/missing fields.
- Money scale/currencies.
- Timezone and date boundaries.
- Leading zeros/ID collisions.
- Duplicate lines and ordering.
- Unusual historical legacy data.
- Multi-field semantic rules.

### 33.2 Contract Tests

- DTO parsing per provider version.
- SOAP WSDL/schemas or JSON schemas.
- Added/removed/retyped fields.
- Error responses and HTTP statuses.
- Encodings and date formats.
- Backward compatibility with old fixtures.
- Consumer expectations and provider behavior.

### 33.3 Integration Tests

- Authentication/authorization.
- Timeouts, 429, 5xx, and circuit breakers.
- Connection resets after commands may have executed.
- Duplicate responses/callbacks.
- Retries and idempotency.
- Checkpoint restarts/replays.
- Rate limiting and payload sizes.

### 33.4 Domain Invariants

After translation, verify:
- Valid money/currency.
- Buyer identity authorized and matching tenant.
- Permitted order transitions.
- Balanced quantities and totals.
- No duplicate aggregates/operations.
- No illegal transitions out of terminal states.
- Unknown never turns into confirmed.

Do not test only that the mapper returns the expected object. Verify **the domain rejects or safely handles translated data**.

## 34. Golden Fixtures and Mapping Versions

Maintain representative legacy sample payloads:
- Happy paths.
- Every status code.
- Null/optional fields.
- Old and new versions.
- Encoding edge cases.
- Error payloads.
- Signs of data corruption.
- Tenant/company variations.

Each fixture should record:
- Source contract version.
- Effective period or semantics phase.
- Expected mapping.
- Provenance/approval from domain owners.
- Synthetic/redacted data, never raw production PII.

When mapping rules change, decide whether historical records should be remapped. Projections can be rebuilt under the new mapping version. For committed business states or executed side effects, never auto-run new mappings to rewrite history without a migration/reconciliation plan.

## 35. An ACL Is Not a Dumping Ground for Every Problem

An overgrown ACL can become an integration monolith:
- Holding logic for multiple bounded contexts.
- Mapping every system into an overly broad canonical model.
- Containing hundreds of provider-specific conditionals.
- Holding read/write access to every database.
- Lacking a clear owner.
- Lacking independent SLOs or tests.
- Becoming a central dependency for every service.

Remedies:
- Split ACLs by consumer bounded context or integration responsibility.
- Keep domain rules inside domain owners.
- Share transport/client primitives only when genuinely common.
- Separate workloads and failure domains when integrations differ in load/criticality.
- Set clear contracts, versioning, and ownership.
- Track mapping complexity, change frequency, and deprecation progress.

**An ACL isolates coupling; it does not eliminate coupling.** If a new service depends synchronously on legacy for every action, legacy's availability and latency still impact new journeys. Consider caches/projections, async workflows, or ownership transfers when appropriate.

## 36. When Should an ACL Be Removed?

An ACL can shrink or be removed when:
- The legacy capability is decommissioned.
- Data ownership transferred to the new domain.
- No consumers still use the old contract.
- All required historical records are migrated/reconciled.
- No batches, scheduled jobs, or manual processes depend on it.
- Monitoring shows legacy path usage at zero over a sufficiently long window.
- Old contracts, credentials, network routes, and service catalogs are cleaned up.
- Runbooks and DR plans point to the new source.

Do not delete an ACL simply because traffic dropped for one week. Monthly jobs, audit queries, or rare fallbacks may remain. Conduct a full consumer inventory and inspect usage telemetry.

A decommission plan:
1. Mark legacy integration deprecated.
2. Block creating new consumers.
3. Identify all clients, jobs, reports, and data exports.
4. Migrate remaining consumers.
5. Monitor usage across required business cycles.
6. Disable credentials/routes within a change window.
7. Retain data and audits per retention rules.
8. Delete code/ACL once zero dependencies remain.
9. Close related ADRs/exceptions with evidence.

## 37. Case Study: Migrating Order Management Off a Legacy ERP

### Current State

The legacy ERP owns order headers, line items, status codes, and invoice references. New Commerce needs independent deployment for web/mobile, while ERP continues handling accounting and warehousing.

Issues:
- ERP returns coded statuses.
- Customer identities use company-scoped numbers.
- Amounts are net amounts, with taxes in another table.
- Update commands can time out after ERP commits.
- Batch exports run every 15 minutes.
- No formal idempotency keys exist.

### ACL Design

New Order context owns:
- New Order IDs and lifecycles.
- Internal buyer identities.
- Money/tax breakdowns per the new contract.
- Domain invariants and public APIs.

The ERP ACL handles:
- Calling ERP APIs/batches.
- Translating legacy DTOs and statuses.
- Resolving customer/order references.
- Maintaining an operation journal for commands.
- Managing retries, unknown outcomes, and reconciliation.
- Routing mapping errors to quarantine.
- Publishing domain integration events via appropriate outbox/inbox.

### Roadmap

1. Build read adapters and mapping fixtures.
2. Import historical data as a projection without changing write ownership.
3. Compare semantic outputs between ERP and the new model.
4. Shift read paths by cohort/traffic.
5. Define command contracts and operation identities.
6. Run sandbox/controlled write integrations.
7. Transfer order-creation ownership per capability.
8. Retain an ERP adapter for accounting fields still owned by ERP.
9. Retire old endpoints once consumers migrate.

### Outcomes to Measure

- Rate of unmappable records.
- Rate of unknown command outcomes.
- Order state mismatches.
- Import lag and batch completion age.
- Duplicate operation attempts.
- Number of user journeys still directly dependent on legacy.
- Number of integration-specific branches inside domain code.
- Lead time to release new changes to production.

Do not declare success simply because the new API receives traffic. Verify data correctness, business ownership, and recovery paths when ERP is unavailable.

## 38. Architecture Decision Record for an ACL

An ADR for an ACL can document:
- Which bounded context is protected.
- Legacy systems/contracts in scope.
- Which business facts each side owns.
- Mapping principles and unknown-value policies.
- Sync/async boundaries and consistency targets.
- Idempotency/retry/reconciliation models.
- Security/trust boundaries.
- Observability and SLOs.
- Migration stages and decommission triggers.
- Consequences, operational costs, and risks.

An exception may be needed if:
- Temporarily accessing a shared database during migration.
- Legacy lacks support for new auth standards.
- Data must preserve an old format temporarily.
- A consumer cannot upgrade to a new schema version yet.

ADRs select **boundary designs**; exceptions record **time-boxed deviations**. Never use an ADR to rubber-stamp violations of mandatory policies.

## 39. Common Anti-Patterns

**"An ACL is just a MapStruct mapper."** Structural mapping cannot handle semantic mismatches, unknown outcomes, and business invariants.

**"Use legacy DTOs as domain entities for speed."** Couples old schemas and enums across the entire new model.

**"Build one shared canonical model for all systems."** Overly broad generalized models erase meaningful differences between bounded contexts.

**"Map every unknown status to UNKNOWN and carry on."** Drops vital information and breaks business logic; apply quarantine/review per policy.

**"HTTP 200 means the command succeeded."** Legacy may return business errors in the body or incomplete states.

**"Retry immediately on timeout."** Can duplicate side effects if upstream already committed.

**"Every service calls ERP in its own way."** Scatters mappings, credentials, and error handling, making audits and replacement hard.

**"Put new business policies inside the ACL too."** Integration boundaries should not hold domain logic; policies belong to domain owners.

**"Bidirectional sync is just updating each other."** Without field ownership, sequences, and loop detection, feedback loops and overwrites ensue.

**"Shadow traffic can trigger real writes."** Can produce duplicate invoices/payments/orders.

**"90% traffic shifted, delete legacy now."** The remaining 10% may include batches, reconciliation, or key customers; rely on inventories and decommission gates.

**"ACLs are temporary so they don't need solid operations."** They can live for years as critical integrations; give them SLOs, owners, runbooks, and security.

**"An ACL removes all dependencies."** It isolates semantics, yet does not eliminate legacy network, availability, quota, or data dependencies.

## 40. ACL Design and Operations Checklist

### Domain Boundary
- [ ] New domain model never imports legacy DTOs/entities.
- [ ] Terminology and business invariants confirmed by domain owner.
- [ ] Field/status mappings rely on semantics, not names or ordinals.
- [ ] Unknown values have clear policies: reject, pending, quarantine, or review.
- [ ] IDs, money, dates, timezones, and units convert explicitly.
- [ ] Data ownership and source of truth defined per fact.

### Integration Behavior
- [ ] Client/protocol isolated in the integration layer.
- [ ] Timeouts/deadlines and retry budgets clearly defined.
- [ ] Unknown outcomes have idempotency/reconciliation paths.
- [ ] Rate limits, breakers, and bulkheads match upstream limits.
- [ ] Batches/checkpoints/replays are recoverable.
- [ ] Duplicates, out-of-order messages, and loop detection handled.
- [ ] Sync/async consistency and freshness targets published.

### Security and Operations
- [ ] Dedicated credentials/workload identities with least privilege.
- [ ] TLS, tenant mapping, and authorization respect trust boundaries.
- [ ] Logs/traces omit PII/secrets.
- [ ] Owner, dashboards, SLOs, and runbooks clearly assigned.
- [ ] Quarantine has retention, access controls, and a remediation owner.
- [ ] Provider/version changes monitored.

### Migration and Lifecycle
- [ ] Contract fixtures and mapping tests exist.
- [ ] Shadow/dry-run produces zero side effects.
- [ ] Cutover has parity/reconciliation and rollback criteria.
- [ ] Legacy consumers/jobs inventoried.
- [ ] Decommission has usage evidence and retention plans.
- [ ] ADRs/exceptions/service catalogs updated.

## 41. Practical Exercises

### Exercise 1 — Status Mapping

Legacy ERP returns statuses `0`, `1`, `2`, and `9`. The new domain has `DRAFT`, `CONFIRMED`, `FULFILLING`, `COMPLETED`, `CANCELLED`. Design a mapping table, identify additional facts needed, and decide how to handle unknown codes.

### Exercise 2 — Finding Model Corruption

A domain class `Order` has fields `legacyDocNo`, `erpStatusCode`, and method `updateFromSapDto`. Identify dependency violations and redesign the interface/translator.

### Exercise 3 — Money and Timezones

Legacy returns amount as string `"1.250,50"` and timestamp `2026-11-12 00:30`. List locale, currency, timezone, and rounding assumptions to clarify before mapping.

### Exercise 4 — Timeout with Unknown Outcome

The ACL sends `CreateInvoice`, receives a timeout, yet ERP created the invoice. Design an operation journal, stable idempotency key, query/reconciliation flow, and state machine preventing a second invoice.

### Exercise 5 — Bidirectional Sync

New Customer service and legacy CRM can both edit addresses. Define field owner, versioning, conflict policy, origin metadata, and update-loop prevention.

### Exercise 6 — Shadow Migration

Design shadow reads from legacy to the new model for 5% of traffic. Specify semantic comparison, privacy controls, load budget, and criteria to switch the read path.

### Exercise 7 — Quarantine

A 10,000-record batch file has 30 records with unresolvable customer IDs. Propose how to store evidence, handle bad records, checkpoint, preserve ordering, and replay without dropping the 9,970 valid records.

### Exercise 8 — Security Boundary

The ACL uses a shared ERP credential able to read all companies. A request from tenant A asks for customer B. Identify the trust flaw and how to enforce tenant authorization in both the new domain and integration.

### Exercise 9 — Decommission

Legacy API usage drops to zero for 20 days, yet a reconciliation job runs monthly. Build a decommission checklist and explain why API traffic alone cannot prove zero remaining dependencies.

### Exercise 10 — Architecture Decision

Compare context-specific ACLs against one enterprise-wide shared integration service. Choose based on domain semantics, ownership, operational complexity, and ability to retire legacy.

## 42. Key Takeaways

- **An ACL protects the language, model, and invariants of a new bounded context** from external contracts and semantics.
- **An ACL is not just renaming fields**; it handles states, identities, money, time, errors, protocols, and business rules.
- **The new domain must not depend directly on legacy DTOs/entities**; dependency direction flows through ports, adapters, and translators.
- **Never map statuses by ordinal or guesswork**; unknown values require explicit policies, potentially quarantine or manual review.
- **Every business fact needs a clear source of truth/owner**, especially during bidirectional sync.
- **Timeouts may represent unknown outcomes**, so command retries must rely on idempotency and reconciliation.
- **Outbox/inbox support durability and dedup within local transactions**, yet do not create a global transaction with legacy.
- **Shadow traffic and dual-runs must prevent duplicate side effects**; compare by semantics, not merely raw payloads.
- **ACLs need SLOs, metrics, owners, runbooks, and security controls** when sitting on critical paths.
- **Strangler migrations use ACLs to shift capabilities incrementally**, then remove or shrink adapters once dependencies disappear.
- **ADRs record boundary and mapping decisions; exceptions govern bounded deviations; contract tests protect compatibility.**

A well-designed Anti-Corruption Layer preserves the new system's distinct language and rules while still leveraging legacy data and capabilities during transition. It creates a verifiable, replaceable boundary so **the cost of the past does not become the mandatory structure of the future**.

### References

- Eric Evans — *Domain-Driven Design: Tackling Complexity in the Heart of Software*, sections on Context Map and Anti-Corruption Layer.
- Vaughn Vernon — *Implementing Domain-Driven Design*, section on Context Mapping.
- Martin Fowler — Anti-Corruption Layer: https://martinfowler.com/bliki/AntiCorruptionLayer.html
- Martin Fowler — Strangler Fig Application: https://martinfowler.com/bliki/StranglerFigApplication.html
- Microsoft Azure Architecture Center — Anti-Corruption Layer pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/anti-corruption-layer
- Microsoft Azure Architecture Center — Strangler Fig pattern: https://learn.microsoft.com/en-us/azure/architecture/patterns/strangler-fig
- Martin Fowler — Bounded Context: https://martinfowler.com/bliki/BoundedContext.html
- Chris Richardson — Microservices Patterns: https://microservices.io/patterns/refactoring/anti-corruption-layer.html
- OpenTelemetry — Context Propagation: https://opentelemetry.io/docs/concepts/context-propagation/
- OWASP — API Security Top 10: https://owasp.org/www-project-api-security/

System names, status codes, APIs, Java classes, numbers, and workflows in this lesson are illustrative examples. When applying them, confirm semantics with domain and contract owners, verify data classification, access permissions, compliance requirements, and actual legacy system behavior.
