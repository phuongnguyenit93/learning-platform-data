# Designing Additive Changes While Preserving Committed Behavior

A good API or collaboration contract should allow a system to evolve without forcing all consumers to change simultaneously. When adding new capabilities, the provider should preserve the meaning of previously promised operations, data, and outcomes. Existing consumers continue working the way they have relied on; new consumers can opt into the additional capabilities.

This is **backward compatibility** from the perspective of existing consumers. A change is considered compatible when previously valid requests remain accepted and the behavior promised by the contract is preserved. Merely adding a field, parameter, or method does not automatically guarantee compatibility: it also depends on how clients parse data, how interfaces are implemented, and what behavioral guarantees exist.

In loosely coupled design, the contract is the boundary that enables components to change independently. Extending a contract therefore requires deliberate care: add new choices as optional, define default values, preserve old meanings, test existing consumers, and establish a separate migration path for breaking changes.

## 1. What Does a Contract Guarantee?

An API contract is not just a list of method names or a JSON structure. It describes what the provider guarantees to consumers, including:

- **Operations:** the name, purpose, inputs, and outcome of each operation.
- **Data rules:** types, units, value ranges, required fields, and optional fields.
- **Behavior:** success conditions, rejection conditions, side effects, and post-operation state.
- **Errors:** error types, error codes, or error representations that callers can handle.
- **Collaboration rules:** processing order, *idempotency*, access rights, and usage limits when they are part of the guarantee.
- **Business meaning:** what the result signifies—for example, whether a total includes tax, or whether a timestamp is an estimated delivery time or a guaranteed delivery time.

A change can preserve structure yet still break the contract behaviorally. For example, an API may still accept `quantity` as an integer while starting to reject previously valid values, changing price rounding rules, or reinterpreting currency units. Conversely, structure can be extended while keeping old behavior intact if the new parts are optional and have clear default rules.

Four dimensions of compatibility can be distinguished:

| Dimension | Question to Check |
|---|---|
| Source compatibility | Does client source code still compile against the new contract version? |
| Binary compatibility | Does an already-compiled program still link and run with the new library? |
| Wire/data compatibility | Can both sides still exchange and parse messages over the network or files? |
| Behavioral compatibility | Does the client still receive the outcomes and effects promised by the previous contract? |

A change can be compatible in one dimension while incompatible in another. Assessment must account for client types, protocols, and actual usage.

## 2. Principles for Extending Without Altering Old Behavior

When adding capabilities, uphold the following conditions:

1. **Keep existing operations intact:** do not alter the meaning of published parameters, units, outcomes, or error codes.
2. **Prefer optional additions:** old clients must not be required to send new fields or call new operations.
3. **Set defaults equivalent to old behavior:** when a client omits the new choice, the system continues processing as before.
4. **Do not silently tighten old rules:** previously valid inputs must continue to be accepted unless there is an explicit contract-change plan.
5. **Do not leak implementation details:** extensions express new business capabilities without requiring clients to know internal structures.
6. **Verify how clients handle new data:** especially with responses, enums, strict schemas, and generated deserializers.

High-level diagram of a safe change:

```mermaid
flowchart TD
    A[Current contract] --> B[Preserve committed behavior]
    B --> C[Add optional capability]
    C --> D[Define compatible defaults]
    D --> E[Test old and new clients]
    E --> F[Deploy extension]
    F --> G[Monitor and maintain contract]
```

Compatible defaults are critical. If a new field is not sent, the provider must know precisely how to behave. Never leave each implementation to guess or use a default that alters previous outcomes.

## 3. Example: Adding a Gift-Wrap Option to an Order API

Suppose the current order creation API accepts requests like:

```http
POST /v1/orders
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2
}
```

The current contract states that the system creates a regular order without gift-wrapping service. Many applications already call this API with exactly these two fields.

A new requirement wants to support gift wrapping. The request can be extended with an optional `giftWrap` field:

```json
{
  "sku": "BOOK-01",
  "quantity": 2,
  "giftWrap": true
}
```

Compatibility rules must be defined explicitly:

| Case | Behavior |
|---|---|
| Old client omits `giftWrap` | Defaults to `false`; creates order as before |
| New client sends `giftWrap: false` | Creates order without gift wrap |
| New client sends `giftWrap: true` | Adds gift-wrap service per new rules |
| Client sends invalid value | Returns error per published validation rules |

Example handling in the application layer:

```java
record CreateOrderRequest(
        String sku,
        int quantity,
        Boolean giftWrap) {
}

class OrderApplicationService {
    Order create(CreateOrderRequest request) {
        boolean shouldGiftWrap =
                Boolean.TRUE.equals(request.giftWrap());

        Order order = Order.create(
                request.sku(),
                request.quantity());

        if (shouldGiftWrap) {
            order.addGiftWrap();
        }

        return order;
    }
}
```

In this example, `null` is treated as not requesting gift wrapping for compatibility with old clients. In a real system, normalize defaults at the request-receiving boundary and pass an explicit internal type such as `boolean` or a named choice inward. If an omitted field and a field explicitly sent as `null` have different meanings, the contract must specify those two cases separately.

Crucially, old requests still create orders with the committed behavior. The new feature activates only when the client actively requests it. Never change the default to `true`, as that would alter behavior for all un-updated clients.

## 4. Extending Responses Requires Checking Client Parsing Behavior

The provider may want to return additional info such as gift-wrap fees or gift-wrap status. A new response might look like:

```json
{
  "orderId": "ORD-1001",
  "status": "CREATED",
  "total": 25.00,
  "giftWrap": {
    "enabled": true,
    "fee": 3.00
  }
}
```

From a business standpoint, the new fields are purely informational. However, adding fields to a response is not always compatible. A tolerant client typically ignores unknown fields; a client using a strict schema or JSON mapping requiring exact field matching may reject the new response.

Before adding response fields, determine:

- Do clients ignore unknown properties?
- Do client schemas allow additional properties?
- Are any generated clients enforcing strict response structure validation?
- Does the new field change the meaning or calculation of existing fields?
- Can the new field be exposed via a separate endpoint or representation if old clients cannot tolerate the change?

If the contract requires clients to ignore unknown fields, document that requirement clearly and test against representative clients. If it cannot be guaranteed, provide a new endpoint, media-type-negotiated representation, or separate API version. Never assume every property-addition change is automatically safe.

## 5. Typically Safe Additions vs. High-Risk Breaking Changes

No single list holds across every technology. The table below is a guide for evaluation; cross-check against protocols, code-generation tools, and how clients actually consume the contract.

| Change | Typical Risk Level | Conditions to Check |
|---|---|---|
| Adding an independent endpoint or operation | Usually low | Does not alter existing flows; permissions and errors are clear |
| Adding an optional request field | Usually low to medium | Old clients remain accepted; default preserves old behavior |
| Adding a response field | Medium | Whether clients tolerate unknown properties |
| Adding an enum value | Medium to high | Whether clients handle unknown values or use exhaustive branching |
| Adding a required parameter | High | Old clients cannot send the new parameter |
| Changing field type, unit, or meaning | High | Clients may parse or compute incorrectly |
| Changing error codes or failure conditions | High | Client error-handling flows may break |
| Changing defaults or result ordering | High | Observable client behavior changes |
| Removing or renaming fields/methods | High | Existing code or data may stop working |
| Tightening validation on previously valid data | High | Old requests may now be rejected |

A new field or value can break compatibility if clients use closed enums and assume a fixed set of values. For example, a client handling `CREATED` and `CANCELLED` with an exhaustive `switch` can fail when the server adds `ON_HOLD`. The contract must instruct clients to handle unknown values with an appropriate fallback branch.

Similarly, adding a syntactically optional parameter can still alter behavior if the new default yields different outcomes than before. Evaluate semantics, not just the count of added fields.

## 6. Extending Shared Interfaces and Libraries

For in-process APIs, adding a method to an interface also requires care. Classes implementing the interface may lack the new method, causing source compilation failures or linking errors depending on the language and runtime version.

For example, an existing interface:

```java
interface NotificationSender {
    void send(String recipient, String message);
}
```

If you add an abstract method directly:

```java
interface NotificationSender {
    void send(String recipient, String message);
    void sendWithPriority(String recipient, String message, int priority);
}
```

Every existing implementation must provide the new method. This can be a source-breaking change.

One option in Java is using a default method when a sensible default behavior exists:

```java
interface NotificationSender {
    void send(String recipient, String message);

    default void sendWithPriority(
            String recipient,
            String message,
            int priority) {
        send(recipient, message);
    }
}
```

Old implementations continue working with normal delivery behavior. New implementations can override the method to support true priority. However, use a default method only when the default behavior is meaningful and satisfies the contract. If high priority is a mandatory guarantee that old implementations cannot satisfy, silently sending normally can yield wrong results. In that case, introduce a separate abstraction or capability, or perform an intentional version change.

For public libraries, evaluate source, binary, and behavioral compatibility together. Check platform documentation and language rules before deciding how to extend an interface.

## 7. Extending Message and Event Schemas

Data contracts also appear in message queues, events, and persisted payloads processed later. Producers and consumers may be deployed and released at different times; therefore, schemas must support asynchronous upgrades.

For example, an `OrderCreated` event initially has:

```json
{
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "total": 25.00
}
```

An optional `salesChannel` field can be added:

```json
{
  "eventType": "OrderCreated",
  "orderId": "ORD-1001",
  "total": 25.00,
  "salesChannel": "MOBILE"
}
```

To keep old consumers working, producers must ensure new messages still contain old fields with the same meaning; old consumers must ignore unknown fields where protocol and schema allow. New consumers must also handle old messages lacking `salesChannel`, such as treating it as `UNKNOWN` or a clearly defined default.

When evolving schemas, pay special attention to:

- Never changing the meaning or unit of a field currently in use.
- Never reusing the name or field ID of a removed field if the format requires historical compatibility.
- Never assuming all consumers upgrade simultaneously.
- Designing consumers to tolerate missing fields and unknown values.
- Verifying old messages remain readable after deploying new producers and schemas.

A schema can be valid for the new producer yet incompatible with old consumers. Tests must therefore cover both directions: new data reaching old consumers and old data reaching new consumers.

## 8. Contract Tests Protect Promises

Provider unit tests alone are usually insufficient to prove a contract remains compatible. You must test what consumers observe.

Tests can be organized into three groups:

### Testing Old Behavior

Replay valid requests under the prior contract and verify:

- Requests are still accepted.
- Old outcomes retain the same meaning.
- Committed error codes and failure conditions are unchanged.
- Business effects still execute as before.

Example: an order creation request without `giftWrap` still creates an order without gift wrapping.

### Testing New Capabilities

Verify cases where clients actively use the extension:

- New fields are parsed and validated properly.
- New behavior occurs only when requested.
- New outcomes are meaningful and errors are clearly described.

Example: a request with `giftWrap: true` creates an order with gift-wrap service and computes fees per the rules.

### Testing Interaction Between Provider and Consumer

Consumer-driven contract tests capture how clients call the API and the outcomes clients rely on. The provider runs verification against those expectations before releasing. For messages/events, also test old consumers with new messages and new consumers with old messages.

Illustrative test for default behavior:

```java
@Test
void oldRequestKeepsTheOriginalOrderBehavior() {
    CreateOrderRequest request =
            new CreateOrderRequest("BOOK-01", 2, null);

    Order order = applicationService.create(request);

    assertFalse(order.isGiftWrapped());
    assertEquals(2, order.quantity());
}
```

This test checks the most important part of an additive change: a request without the new field preserves old behavior. Add tests for `giftWrap: true`, invalid inputs, and response serialization under client compatibility rules.

## 9. Ordered Rollout and Contract Lifecycle Management

In multi-service systems, components are rarely released at the same time. Deployment order can determine whether a change is safe.

A common rollout sequence for compatible extensions:

1. **Publish the extended contract:** define new fields or operations, defaults, errors, and unknown-field handling.
2. **Deploy compatible provider:** the provider accepts both old and new requests; old behavior is preserved.
3. **Test and release provider:** verify contract tests against supported consumers.
4. **Upgrade consumers:** new consumers can begin using the added capability.
5. **Monitor usage and errors:** observe old requests, new requests, and parsing errors across stakeholders.
6. **Deprecate old parts if applicable:** announce support windows, replacements, and migration guides.
7. **Remove only after the announced schedule:** ensure consumers have had time to upgrade and have a suitable versioning or migration plan.

Not every change needs a new API version. If the extension preserves the current contract, it can remain in the same version. If you must change field meaning, remove an operation, or alter behavior that existing clients rely on, treat it as a *breaking change*. In that case, consider a new version or an explicit migration path.

A new version does not solve everything on its own. Publish support timelines, changelogs, migration guides, usage telemetry, and sunset dates for old versions. When two versions run side by side, clearly assign who maintains each contract.

## 10. Common Mistakes

- **Assuming adding a field is always compatible:** strict-parsing clients may reject responses or messages containing new fields.
- **Adding required fields to old requests:** un-updated clients cannot send the new data.
- **Changing defaults silently:** old requests stay syntactically valid yet produce different outcomes.
- **Changing field meaning while keeping the same name:** clients still parse the data yet misinterpret the business meaning.
- **Adding enum values without handling guidance:** consumers can fail on unknown values.
- **Changing validation or errors:** clients can no longer handle previous situations properly.
- **Deploying consumers before the provider supports the change:** new clients send fields the old server does not understand or rejects.
- **Deleting old endpoints immediately after publishing replacements:** unmigrated consumers suffer outages.
- **Testing only the new implementation:** failing to verify old requests, old clients, or previously stored messages.

## 11. Process for Evaluating a Contract Change

Before extending an API or interface, walk through these questions:

1. **Identify existing commitments:** which requests, responses, errors, and effects are already used by clients?
2. **Describe the addition:** what need does the new capability solve and where is it expressed?
3. **Define optionality:** can old clients omit the new part? Does the default preserve old behavior?
4. **Assess all compatibility dimensions:** are source, binary, wire, and behavioral compatibility affected?
5. **Check real clients:** do clients ignore new fields, handle unknown enums, and accept extended schemas?
6. **Verify the contract:** write contract tests for both old and new usage.
7. **Plan deployment order:** ensure provider and consumer can upgrade step by step.
8. **Define a breaking-change roadmap if needed:** version, support window, migration path, and sunset date.

## 12. Compatibility Maintenance Checklist

- [ ] Old requests remain valid and are processed with the same meaning.
- [ ] New fields are optional when compatibility with old clients is needed.
- [ ] Defaults for the extension preserve committed behavior.
- [ ] New responses or messages are tested against old client parsers and schemas.
- [ ] Clients have a way to handle unknown enum values or fields.
- [ ] Data types, units, validation, error codes, or result ordering are not silently altered.
- [ ] Contract tests cover both old requests and new usage.
- [ ] Provider/consumer deployment order is defined.
- [ ] Breaking changes have a published version or migration roadmap.
- [ ] Old contract elements are removed only after completing the promised support window.

Designing additive changes while preserving committed behavior lets components evolve at their own pace. By keeping old contract meanings intact, adding capabilities optionally, defining defaults, and testing both providers and consumers, systems reduce deployment-order coupling. This is a practical way to preserve loose coupling while APIs and business requirements continue to grow.
