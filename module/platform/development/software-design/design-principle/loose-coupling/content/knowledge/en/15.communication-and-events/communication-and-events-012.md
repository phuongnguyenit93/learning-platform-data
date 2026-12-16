# Evaluating the Total Assumptions Between Parties Instead of Just Counting Calls

When assessing coupling between two components, the number of calls back and forth tells only part of the story. One service might call a single API yet still have to know the other service's table structure, processing order, retry rules, internal error codes, and data update timing. Conversely, two components might interact multiple times over a stable contract with clear data semantics and well-defined error rules; a higher call count does not necessarily imply high dependency.

What must be evaluated are **the assumptions that caller and provider must jointly uphold in order to collaborate accurately**. The more assumptions there are—and the more implicit, volatile, and widespread across consumers they are—the higher the coordination cost when changes happen. An interface with few methods that leaks implementation details can create strong coupling; a protocol with several messages built on small, independent, compatible contracts can be easier to maintain.

In loosely coupled design, evaluating assumptions keeps collaboration contracts explicit, limits cascading impact, and guides choosing the right communication mechanism. This lesson focuses on inventorying assumptions, assessing their scope and consequences, comparing synchronous calls with asynchronous events, and turning assumptions into automated contract tests.

## 1. Why Counting Calls Is Not Enough

Suppose `OrderService` calls `PaymentService` once:

```java
paymentService.charge(order.getCustomer().getAccount().getId(),
                      order.getTotal().getAmount().longValue());
```

There is only one call, yet the caller is assuming that:

- `Order` always has a `Customer` and an `Account`.
- The account ID is an identifier recognized by the payment service.
- `getTotal()` returns the currency unit expected by the API.
- `longValue()` neither truncates decimals nor overflows.
- The payment service can process the charge immediately when called.
- Returning normally means the transaction has been recorded.
- On timeout, the caller knows either the charge did not happen or retrying is safe.
- The payment service does not require an idempotency key or a separate verification step.

A single line of code carries numerous assumptions about models, units, timing, and failures. If any one changes, the caller may break even though the method signature stays identical.

Conversely, a use case might invoke several methods on a small port:

```java
PaymentAuthorization authorization = payments.authorize(command);
if (authorization.approved()) {
    orders.markPaymentAuthorized(command.orderId(), authorization.reference());
}
```

If `PaymentCommand`, `PaymentAuthorization`, and the statuses are defined under a stable contract, the caller does not need to know SDKs, database schemas, or internal steps of the payment provider. The call count is higher, yet implementation assumptions can be low.

Therefore, call count signals interaction frequency. It does not measure contract depth, shared knowledge, or how likely a change on one side forces edits on the other.

## 2. What Are Assumptions Between Two Parties?

An assumption is something one component believes its collaborator will do, understand, or maintain, even when not fully captured in the public contract. Some assumptions are necessary and stable; problems arise when they are undocumented, tied to implementation details, or changed without compatibility safeguards.

For instance, when calling `customerRepository.findById(id)`, the application may need to know:

- What format `id` uses and within what scope it is unique.
- Whether missing records return `Optional.empty()` or throw an exception.
- Whether results reflect the latest data or can come from a cache.
- How long the method may block.
- Whether the caller is permitted to mutate the returned object.
- Whether the repository opens its own transaction or joins the caller's transaction.

If these factors influence how the caller behaves, they belong to the collaboration contract and must be made explicit.

## 3. Categories of Assumptions to Inspect

Do not inspect only method signatures. Check these categories:

| Assumption Category | Questions to Answer | Example |
|---|---|---|
| Structure and data types | Do both sides depend on internal classes, fields, or schemas? | Consumer directly reads `customer.account.status` |
| Semantics | Do both sides share the same meaning for names, units, and statuses? | Is `amount` in VND or USD; does `approved` mean funds are captured? |
| Ordering | Must calls/messages arrive in a strict order? | `Created` must arrive before `Paid` |
| Timing | How fast must the other side respond or synchronize? | Caller assumes data is consistent right after API call |
| Errors and retries | How are timeouts, rejections, and transient errors distinguished? | Retrying charge could create a second transaction |
| Idempotency | What happens when the same request arrives multiple times? | Consumer lacks an idempotency key |
| State and consistency | Who owns the source of truth, and when do changes take effect? | Two services write to the same table |
| Versioning and compatibility | How can fields, enums, and schemas evolve? | Consumer crashes upon encountering a new enum value |
| Security and access | How are identity, tenant, and permissions passed? | Consumer infers tenant from global context |
| Lifecycle and operations | Who creates, closes, monitors, and drains backlogs? | Producer stops while consumer still holds unprocessed messages |

A good contract need not document every internal detail. It must document every assumption consumers actually rely on to behave correctly.

## 4. Evaluating Assumptions by Scope and Impact

An inventory of assumptions gives the team concrete items to discuss, yet raw counts alone are still not an absolute metric. Two assumptions can differ vastly in risk. For example, a date-formatting convention can be isolated in an adapter; an assumption that timeouts mean failed transactions can cause double charges and corrupt financial records.

For each assumption, record at least:

1. **Content:** what is the caller relying on?
2. **Owner:** is the provider or caller responsible for maintaining it?
3. **Scope:** one method, one consumer, multiple services, or system-wide?
4. **Visibility:** is it documented in the API/schema or buried in implementation?
5. **Volatility:** is it stable or tied to technology, vendor, load, or environment?
6. **Consequence:** if broken, does it cause a display glitch, lost data, duplicate transactions, or unauthorized access?
7. **Safeguard:** contract test, schema validation, timeout policy, versioning, or monitoring?

A review table like this can help:

| Assumption | Scope | Volatility | Consequence if Broken | Safeguard |
|---|---|---|---|---|
| Amount uses minor currency units | Payment port | Low if documented | Incorrect amount charged | Money type + contract test |
| Timeout leaves charge outcome unknown | One payment workflow | Occurs regularly | Duplicate charge | Idempotency key + status query |
| Events delivered exactly once | Producer/consumer | Cannot be universally guaranteed | Lost or duplicated processing | At-least-once + idempotent consumer |
| Enums never gain new values | All consumers | High when statuses grow | Consumer crashes or skips data | Unknown value handling |
| Consumer reads producer's internal tables | Multiple services | High on schema change | Cascading edits | Dedicated API/event contract |

If a team wants scoring, each assumption can be rated along three dimensions: likelihood of change, blast radius, and severity—for instance using low/medium/high to prioritize work. Never sum arbitrary scores and declare an architecture has "17 coupling points" as an objective metric; the goal is surfacing risks and comparing options in context.

## 5. Implicit Assumptions Are Often Riskier Than Call Count

Implicit assumptions emerge when consumers must infer behavior from implementation code, incomplete docs, or tribal knowledge.

One example is a consumer reading a database table owned by another service:

```sql
select id, status, paid_at
from payment_transaction
where order_id = ?;
```

The consumer begins relying on table names, `status` meanings, how nulls are used, rules updating `paid_at`, indexes, or transaction isolation. When the producer swaps ORMs, normalizes schemas, or alters status storage, the consumer breaks even though no API changed.

Another example is a consumer relying on event ordering accidentally observed in a test environment. Once the producer scales partitions or retries, order shifts. If ordering is a business requirement, it must be intentionally designed and published—such as per-aggregate ordering with sequence numbers.

Reduce implicit assumptions by:

- Using ports, DTOs, or event schemas shaped around collaboration needs.
- Naming elements after business meanings and stating units and statuses clearly.
- Publishing semantics for errors, timeouts, retries, ordering, and idempotency.
- Keeping translation between internal models and contracts inside adapters.
- Testing every guarantee consumers are allowed to depend on.

## 6. One Synchronous Call Can Carry Many Assumptions

Synchronous APIs are convenient when callers need an immediate answer to decide what comes next. However, a network call carries many properties that must be agreed upon.

Example payment contract:

```java
public record PaymentCommand(
    String orderId,
    long amountMinorUnits,
    String currency,
    String idempotencyKey
) {}

public enum AuthorizationStatus {
    APPROVED,
    DECLINED,
    PENDING
}

public record PaymentAuthorization(
    AuthorizationStatus status,
    String providerReference,
    String reason
) {
    public boolean approved() {
        return status == AuthorizationStatus.APPROVED;
    }

    public static PaymentAuthorization approved(String reference) {
        return new PaymentAuthorization(AuthorizationStatus.APPROVED, reference, null);
    }

    public static PaymentAuthorization declined(String reason) {
        return new PaymentAuthorization(AuthorizationStatus.DECLINED, null, reason);
    }

    public static PaymentAuthorization pending(String reference) {
        return new PaymentAuthorization(AuthorizationStatus.PENDING, reference, null);
    }
}

public interface PaymentPort {
    PaymentAuthorization authorize(PaymentCommand command);
}
```

This contract clarifies currency units, currency code, idempotency key, and `PENDING` status. Still, it must also specify:

- How long `authorize` may block and how timeouts are represented.
- Whether `DECLINED` is a business outcome or technical error.
- On timeout, which key/reference the caller uses to query status.
- Whether resending the same idempotency key returns the previous outcome.
- In which states `providerReference` can be null.
- How consumers should handle unknown enum values.

A small interface does not automatically create a low-assumption contract. Quality depends on documented and verified semantics and commitments.

## 7. Multiple Calls Over a Stable Abstraction Can Have Less Coupling

An application service may invoke several repository operations:

```java
Optional<Order> findById(OrderId id);
void save(Order order);
void markSubmitted(OrderId id, SubmissionReference reference);
```

When these operations speak business language without leaking SQL, ORM sessions, tables, or internal transactions, the consumer depends only on the repository contract. Three calls do not automatically introduce three sets of implementation coupling.

Conversely, a method like `executeSql(String sql)` is just a single call yet forces the caller to know schemas, SQL dialects, transactions, and data mapping. It is a single-method API with a massive assumption surface.

During review, examine what the consumer must know to call properly, interpret outcomes, and handle errors. That is the knowledge shared between the two parties.

## 8. Asynchronous Events Do Not Automatically Reduce Assumptions

Events let producers announce occurred facts without calling each consumer directly. They can reduce temporal coupling and enable independent consumers. Yet event-driven communication introduces different assumptions:

- Messages can be delivered multiple times.
- Consumers can run slowly or go offline.
- Events can arrive late or out of order without ordering guarantees.
- Schemas must remain compatible when producers and consumers deploy independently.
- Producers do not know whether all consumers finished processing.
- Retries, dead-letter queues, replays, and backlog monitoring must be managed.
- Consumers must process idempotently to guard against duplicates.

Example event:

```java
import java.time.Instant;

public record OrderPaid(
    String eventId,
    int schemaVersion,
    String orderId,
    long amountMinorUnits,
    String currency,
    long aggregateSequence,
    Instant occurredAt
) {}
```

Events should describe occurred facts (`OrderPaid`), not command consumers to perform actions (`SendInvoiceNow`). They typically need an event ID for deduplication, schema version for payload parsing, sequence if per-aggregate order checks apply, and timestamps with clear semantics.

Events should also avoid copying entire internal entities. Publish only data consumers are permitted to rely on. If consumers need more data, consider a separate query/API or supplementary event with a clear contract.

## 9. Comparing Assumptions in Synchronous Calls vs. Asynchronous Events

| Dimension | Synchronous Call | Asynchronous Event |
|---|---|---|
| Timing | Caller waits for response or timeout | Producer proceeds once publish is accepted |
| Outcome | Returns result directly | Consumers process later; producer rarely knows each consumer's result |
| Errors | Must distinguish business rejections, technical errors, and timeouts | Must handle retries, dead-letter queues, replays, and duplicates |
| Ordering | Call sequence within one flow is easier to observe | Ordering depends on broker, partitions, and keys |
| Compatibility | API versions and deployment compatibility | Schema versions and consumer/provider rollouts |
| Consistency | Caller may require read-after-write | Usually eventual consistency |
| Temporal coupling | Caller and provider must both be available for the request | Producers and consumers can operate at different times |
| Operations | Monitor latency, timeouts, and error rates | Monitor backlogs, message age, retries, and dead-letters |

Choose the communication mechanism matching the use case. If users need immediate feedback that payment was declined, a synchronous API fits well. If multiple components must react after an order is confirmed, events fit better. Never switch to events merely to lower call counts; weigh the new set of assumptions around delivery, ordering, consistency, and operations.

## 10. Assumptions About Ordering and Duplicates

A flow may emit `OrderCreated`, `PaymentAuthorized`, and `OrderFulfilled`. If a consumer receives `OrderFulfilled` before `PaymentAuthorized`, it might transition the order into an invalid state. If the broker redelivers `PaymentAuthorized`, the consumer might double-record the payment.

If per-aggregate ordering is required:

- Attach aggregate ID and sequence number to each event.
- Choose the aggregate as partition key when the broker supports per-partition ordering.
- Have consumers verify sequence numbers, detecting gaps or stale events.
- Define handling for out-of-order events: buffer, retry, or request replay.

When deliveries can repeat, consumers should handle them idempotently. A common pattern persists processed `eventId` values alongside business updates in the same transaction:

```sql
begin;

with newly_processed as (
    insert into processed_event(event_id)
    values (?)
    on conflict do nothing
    returning event_id
)
update invoice
set payment_status = 'PAID'
where order_id = ?
  and exists (select 1 from newly_processed);

commit;
```

This SQL uses PostgreSQL syntax and assumes `processed_event.event_id` has a unique constraint. The CTE updates `invoice` only when the event ID is newly recorded. What matters is protecting both idempotency tracking and business updates under the same transaction or equivalent consistency mechanism.

Never assume "exactly once" merely because a broker advertises a similarly named feature. Pin down the exact scope guaranteed: broker storage, consumer offsets, local transactions, external side effects, or the entire workflow. For payment APIs, idempotency keys must stay stable across retries and be retained long enough per provider contracts.

## 11. Assumptions About Errors and Timeouts

Timeouts do not equal failed operations. The caller may lose connectivity after the provider executed the action yet before the response arrived.

For instance, when `authorize()` times out, at least three possibilities exist:

1. The request never reached the provider.
2. The provider received it and is still processing.
3. The provider authorized successfully while the response was lost.

Automatically sending a fresh request with a new idempotency key could create a duplicate authorization. Contracts should define retry and status-query rules.

Useful error classification:

| Outcome Type | Meaning | Typical Handling |
|---|---|---|
| Business rejection | Business rules declined the request | Do not auto-retry; display or branch workflow |
| Validation error | Request violated contract | Fix request; do not retry verbatim |
| Transient failure | Temporary recoverable error | Retry with backoff, jitter, and limits |
| Timeout / unknown outcome | Unclear whether operation finished | Use idempotency key or query status before retrying |
| Permanent integration failure | Invalid credentials, endpoint, or config | Alert and fix configuration; do not retry indefinitely |

If consumers must inspect internal vendor exceptions to decide whether to retry, the contract leaks implementation details. Adapters should map technical exceptions to stable application-level error categories.

## 12. Assumptions About Data, Units, and Statuses

Identical words can mean different things across systems. For example, `createdAt` might mean record creation time, business occurrence time, or event emission time. `amount` might mean minor currency units or decimal units. `status=SUCCESS` might mean authorized, captured, or settled.

To reduce ambiguity:

- Use clear names like `amountMinorUnits`, `occurredAt`, `capturedAt`.
- Document units, currencies, time zones, and precision.
- Separate business statuses from technical statuses.
- State required, optional, nullable fields, and default values.
- Identify the source of truth for each piece of data.
- Never require consumers to query internal databases to complete an event's meaning.

A contract should clarify whether `OrderPaid` means payment was captured or merely authorized. That distinction directly affects fulfillment and accounting.

## 13. Assumptions About Versioning and Schema Evolution

Producers and consumers rarely deploy simultaneously. A new schema must remain compatible with older consumers during rollout windows, or follow an explicit versioning strategy.

Changes to assess:

| Change | Compatibility Risk |
|---|---|
| Adding an optional field with a clear default | Usually compatible if consumers ignore unknown fields |
| Adding a required field | Older consumers may fail to supply or parse it |
| Renaming a field | Older consumers cannot locate the data |
| Changing units or semantics | Payload parses yet behavior breaks |
| Adding an enum value | Consumers with exhaustive switches may fail |
| Removing a field | Older consumers may still depend on it |
| Changing a field's data type | Parsers or conversions may fail |

Adding a field is not automatically backward-compatible if consumers enforce strict schemas or deserialize into types rejecting unknown fields. Conversely, a change leaving the structural schema untouched can still break the contract if semantics shift.

A common strategy favors additive changes: consumers safely ignore unknown fields, producers keep older fields during migration, and only remove them after confirming consumers migrated. For incompatible changes, introduce a new version or migration path with clear support windows.

## 14. Public Contracts Should Be Small and Spoken in Business Language

A good API exposes only what consumers need to fulfill their responsibilities. For example, `PaymentPort` should accept `PaymentCommand` and return `PaymentAuthorization`; it should not return `VendorPaymentResponse`, `HttpStatusCode`, `JdbcEntity`, or an SDK object stuffed with internal fields.

Likewise, `OrderPaid` should carry facts needed for consumers to react to payment. Avoid emitting the entire `Order` object graph with ORM proxies, relations, and uncontracted fields.

Contracts should specify:

- Operation/event names and meanings.
- Data types, units, formats, and constraints.
- Success outcomes and error categories.
- Timeouts, retries, idempotency, and ordering where relevant.
- Ownership and source of truth.
- Compatibility, versioning, and deprecation policies.
- Security context, tenant scope, and access rights.

Avoid documenting implementation details such as database indexes, vendor class names, or internal method sequences unless they are truly supported parts of the contract.

## 15. Using Adapters to Contain External Assumptions

Adapters translate between internal contracts and external protocols. They isolate knowledge of vendors, schemas, or transports to one localized area.

```java
// PaymentAuthorization and the exceptions below belong to the application contract.
final class PaymentProviderProtocolException extends RuntimeException {
    PaymentProviderProtocolException(String message) {
        super(message);
    }
}

final class PaymentOutcomeUnknown extends RuntimeException {
    PaymentOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("Payment outcome is unknown for key " + idempotencyKey, cause);
    }
}

public interface PaymentPort {
    PaymentAuthorization authorize(PaymentCommand command);
}

public final class VendorPaymentAdapter implements PaymentPort {
    private final VendorClient client;

    public VendorPaymentAdapter(VendorClient client) {
        this.client = client;
    }

    @Override
    public PaymentAuthorization authorize(PaymentCommand command) {
        VendorRequest request = new VendorRequest(
            command.orderId(),
            command.amountMinorUnits(),
            command.currency(),
            command.idempotencyKey()
        );

        try {
            VendorResponse response = client.authorize(request);
            return switch (response.status()) {
                case "APPROVED" -> PaymentAuthorization.approved(response.reference());
                case "DECLINED" -> PaymentAuthorization.declined(response.reason());
                case "PENDING" -> PaymentAuthorization.pending(response.reference());
                default -> throw new PaymentProviderProtocolException(
                    "Unknown payment status"
                );
            };
        } catch (VendorTimeoutException ex) {
            throw new PaymentOutcomeUnknown(command.idempotencyKey(), ex);
        }
    }
}
```

`VendorClient`, `VendorRequest`, and `VendorResponse` belong to the external SDK. They never appear in the port or use cases. The adapter centralizes status mapping and timeouts; the application handles business-named outcomes.

An adapter cannot erase all assumptions on its own. It needs tests covering mappings, semantics, and SDK versions, and must honor the provider's idempotency and timeout contracts. The benefit is concentrating and governing those assumptions at one boundary rather than scattering them across many consumers.

## 16. Evaluating Assumptions in a Real Change

Suppose a payment provider changes `amount` from minor currency units to a decimal string. Compare two designs.

**Design A — Leaked SDK:** five services import `VendorRequest`, build requests themselves, convert amounts themselves, and catch vendor exceptions themselves. Changing this may force edits across five consumers, five test suites, and multiple mapping rules. Each service may make only one call, yet SDK assumptions are widespread.

**Design B — Adapter:** five use cases call the same `PaymentPort` using `Money` or `amountMinorUnits`. Only `VendorPaymentAdapter` changes request serialization; contract tests verify mapping, and use-case tests never know vendor field types. Call counts may be similar, yet provider assumptions are centralized in one place.

During review, ask:

- When a provider field/schema changes, how many consumers must know?
- When semantics change, how many business decisions are impacted?
- Can assumptions be verified in one adapter/test or across every caller?
- Must consumers deploy in lockstep with the provider?
- Can two versions coexist during migration?

Actual change footprint is a useful coupling indicator. Still, distinguish files edited due to duplicated code from consumers genuinely bound to a contract. The goal is curbing leaked implementation knowledge, not forcing every change into one file via overly generic abstractions.

## 17. Testing Contracts to Turn Assumptions into Commitments

Every critical assumption should be backed by automated tests or validations.

### 17.1. Unit Tests for Port Semantics

Application tests can use a fake `PaymentPort` to verify the use case handles `APPROVED`, `DECLINED`, `PENDING`, and unknown outcomes accurately. These tests verify application policy rather than vendor SDKs.

### 17.2. Adapter Tests for Mapping and Errors

Adapter tests verify:

- Amounts and currencies convert to exact units.
- Idempotency keys stay intact across retries.
- Vendor responses map to proper business statuses.
- Timeouts become `PaymentOutcomeUnknown` rather than declines.
- Unknown response values are handled safely.

### 17.3. Consumer-Driven Contract Tests

When multiple consumers share an API, consumer-driven contract tests capture the exact subset of the contract each consumer relies on. The provider runs verification to ensure expectations remain met before releasing.

Contract tests do not replace real provider integration tests in all cases. They check boundary agreements; integration tests also verify connectivity, authentication, serialization, and environmental behavior.

### 17.4. Event Schema and Consumer Tests

For events, run schema compatibility checks in CI and test consumers with:

- Missing optional fields.
- New fields unknown to the consumer.
- New enum values.
- Duplicate messages.
- Out-of-order messages or sequence gaps.
- Invalid payloads or unsupported versions.

Tests must verify assumptions affecting correctness, not just that JSON parses.

## 18. Observing Runtime to Validate Operational Assumptions

A contract can document retries and timeouts yet still fail operationally if real configurations drift. Monitor:

- API latency and timeout rates.
- Business rejection rates vs. technical error rates.
- Retry counts and duplicate idempotency-key hits.
- Event backlog, message age, retry counts, and dead-letter counts.
- Schema validation failure rates.
- Consumer lag and completion times.
- Fallbacks or post-timeout status queries.

Metrics and logs should link related steps via correlation IDs, request IDs, or event IDs. Avoid logging secrets, sensitive payment data, or unneeded personal information.

If processing time was assumed to be 200 ms yet p99 regularly exceeds 2 seconds, review timeout policies or call patterns. If consumers repeatedly receive duplicate events, check idempotency or broker semantics that consumers failed to account for.

## 19. When Not to Introduce a New Abstraction

Evaluating assumptions is not an excuse to create an interface for every class. If two classes live in the same module, share an owner, change at the same cadence, and have no distinct deployment boundary, extra abstractions may only bloat code.

Introduce dedicated ports/adapters or contracts when:

- Consumers must decouple from volatile vendors, frameworks, or infrastructure.
- Multiple consumers require the same stable semantics.
- Deployment, process, team, or data-ownership boundaries exist.
- Independent testing or per-environment implementation swapping is needed.
- An implementation change is currently rippling across multiple callers.

Do not split merely because a method is called often or a class name is long. Shape abstractions around consumer needs and domain language, and avoid overly generic interfaces like `execute(Object)` that push all semantics back into implicit assumptions.

## 20. Process for Evaluating Total Assumptions

When reviewing a collaboration relationship, follow these steps:

1. **Identify both parties.** Who is the consumer, who owns the contract, and who owns the data?
2. **List interactions.** Record method calls, requests, events, shared tables, and shared state.
3. **Inventory assumptions.** Inspect structure, semantics, ordering, timing, errors, idempotency, consistency, versioning, security, and lifecycle.
4. **Separate explicit vs. implicit.** What is written in schemas/APIs vs. what consumers must infer?
5. **Assess scope and impact.** If an assumption changes, how many consumers, workflows, or releases are affected?
6. **Assign owners.** Who upholds each commitment and where does mapping live?
7. **Pick communication style.** Synchronous when immediate results are required; events when decoupling timing and enabling independent reactions.
8. **Add safeguards.** Contract tests, schema validation, idempotency, versioning, timeouts, and observability.
9. **Verify rollout tolerance.** How long can providers and consumers run skewed versions?
10. **Re-evaluate after changes.** Did the number of affected consumers and leaked implementation details drop?

## 21. Self-Assessment Checklist

- Is the review merely counting calls or method counts?
- What structural and semantic details must each consumer know?
- Are units, time zones, precision, and status meanings explicit?
- Are timeouts, retries, transient errors, and unknown outcomes distinguished?
- Do requests use idempotency keys when retries could duplicate side effects?
- Do events define clear delivery, duplicate, ordering, and replay rules?
- Who owns the source of truth and consistency model?
- Do consumers depend on the other party's internal tables, entities, or SDKs?
- Do schemas/APIs have versioning and deprecation strategies?
- Are critical assumptions backed by contract tests or automated validation?
- Do adapters centralize external mapping and error translation?
- Do metrics detect broken operational assumptions?
- If one assumption shifts, how broad is the impact across consumers and releases?
- Do abstractions reflect genuine consumer needs?

## Conclusion

Coupling between parties depends on the amount of knowledge and assumptions they must share, not merely call counts. A single call can carry deep assumptions about data, order, timing, errors, state, and versions; multiple calls across small, stable contracts can still maintain loose coupling. Inventory assumptions, determine owners, scope, and blast radius if broken, and make commitments explicit in ports, APIs, or event schemas. Contract tests, adapters, versioning, and runtime observability turn implicit expectations into verifiable guarantees. When evaluating a change, look at how many consumers must learn new implementation details and how many assumptions stay contained at their owning boundary.
