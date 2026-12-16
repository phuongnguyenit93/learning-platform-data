# Verifying Benefits with a Real Post-Refactoring Change

Refactoring toward loose coupling is valuable only when it makes concrete changes easier to execute with fewer ripple effects. Therefore, after isolating dependencies and clarifying collaboration contracts, pick a real implementation change, carry it out, and inspect the scope of code and behavior affected.

In loosely coupled component design, the goal is reducing direct dependencies between components so the system stays maintainable when implementations change. Encapsulation keeps details inside adapters; Dependency Inversion lets business components depend on contracts; dependency injection supplies concrete implementations from outside. This lesson shows how to gather evidence of those benefits.

## 1. Define what needs verification

A real change should have a clear scope. Distinguish:

- **Business behavior to preserve:** orders are confirmed under the same rules and customers receive the same notification content.
- **Implementation detail to change:** the system switches from an SMTP email provider to an HTTP-API notification service.
- **Evidence to collect:** do business tests remain intact and pass; which files must change; do provider details leak into business components; do integration tests confirm the new connection works?

If you simultaneously alter business rules, the user interface, and the provider, it becomes hard to attribute where benefits came from. Pick a focused change so outcomes are easy to interpret.

## 2. Situation before refactoring

Suppose an e-commerce application has an order confirmation service. After confirming, it emails the customer. Initially, the business class calls an SMTP client directly:

```java
final class OrderService {
    private final SmtpClient smtpClient;

    OrderService(SmtpClient smtpClient) {
        this.smtpClient = smtpClient;
    }

    void confirm(Order order) {
        order.confirm();
        String subject = "Order confirmation " + order.id();
        String body = "Your order has been confirmed.";
        smtpClient.send(order.customerEmail(), subject, body);
    }
}
```

`OrderService` both coordinates order confirmation rules and knows the client type and how to send via SMTP. When the provider changes, this class may also have to learn HTTP request shapes, authentication, or API error mapping. Business tests easily get dragged into email connection details as well.

What matters is not whether the class uses constructor injection. Even when the client is passed via constructor, coupling remains tight if the dependency type is a concrete implementation and the business contract is mixed with the delivery protocol.

## 3. Establish a collaboration boundary before changing

Extract notification sending into a contract meaningful in the business domain. The contract describes only what `OrderService` needs: sending order confirmation details. It mentions neither SMTP, HTTP, nor any provider name.

```java
record OrderConfirmation(String orderId, String recipient, String message) {}

interface OrderConfirmationSender {
    void send(OrderConfirmation confirmation);
}

final class OrderService {
    private final OrderConfirmationSender sender;

    OrderService(OrderConfirmationSender sender) {
        this.sender = sender;
    }

    void confirm(Order order) {
        order.confirm();
        var confirmation = new OrderConfirmation(
            order.id(),
            order.customerEmail(),
            "Your order has been confirmed."
        );
        sender.send(confirmation);
    }
}
```

Adapters implement the contract and encapsulate each provider's details:

```java
final class SmtpOrderConfirmationSender implements OrderConfirmationSender {
    private final SmtpClient smtpClient;

    SmtpOrderConfirmationSender(SmtpClient smtpClient) {
        this.smtpClient = smtpClient;
    }

    @Override
    public void send(OrderConfirmation confirmation) {
        smtpClient.send(
            confirmation.recipient(),
            "Order confirmation " + confirmation.orderId(),
            confirmation.message()
        );
    }
}

final class ApiOrderConfirmationSender implements OrderConfirmationSender {
    private final NotificationApi api;

    ApiOrderConfirmationSender(NotificationApi api) {
        this.api = api;
    }

    @Override
    public void send(OrderConfirmation confirmation) {
        api.createMessage(
            confirmation.recipient(),
            "Order confirmation " + confirmation.orderId(),
            confirmation.message()
        );
    }
}
```

`OrderService` depends on `OrderConfirmationSender`. Both adapters depend on concrete clients and implement that shared contract. Application startup decides which adapter is injected:

```java
OrderConfirmationSender sender =
    new ApiOrderConfirmationSender(notificationApi);
OrderService orderService = new OrderService(sender);
```

This is Dependency Inversion at the notification boundary: business policy does not depend on provider details. Constructor injection delivers the chosen implementation to the service. Encapsulation places data conversion and protocol calls inside the adapter.

```mermaid
classDiagram
    class OrderService {
        -OrderConfirmationSender sender
        +confirm(Order)
    }
    class OrderConfirmationSender {
        <<interface>>
        +send(OrderConfirmation)
    }
    class SmtpOrderConfirmationSender
    class ApiOrderConfirmationSender
    OrderService --> OrderConfirmationSender
    SmtpOrderConfirmationSender ..|> OrderConfirmationSender
    ApiOrderConfirmationSender ..|> OrderConfirmationSender
```

The contract must be clear enough for adapters to substitute for one another in the same context. For instance, agree on recipient and message content, what counts as successful delivery, error representation, timeout bounds, and retry policies. If the new API can produce duplicate notifications on retries, define deduplication or idempotency keys at the right boundary. Do not let each adapter interpret these rules differently.

## 4. Perform the real change: switch from SMTP to an HTTP API

Once the boundary exists, the operational change can be executed by selecting `ApiOrderConfirmationSender` in application startup configuration. If the system no longer uses SMTP, the SMTP adapter can be removed in the same deployment change. `OrderService` still receives `OrderConfirmationSender` and needs no conditional branches checking the provider.

Inspecting the diff, expected outcomes are:

- The business component retains its order confirmation rules and how confirmation details are constructed.
- The new adapter houses HTTP API request mapping, authentication handling, and error translation.
- Startup configuration selects the new adapter.
- Business tests of `OrderService` continue using the same contract and need no edits just because of the new provider.

If you have to add a branch like "if using SMTP then..." inside `OrderService`, or introduce HTTP-API-specific data types into that class, the boundary has not been preserved. Check whether the contract was poorly designed or the adapter is leaking implementation details.

## 5. Tests proving behavior is preserved

Tests must verify both sides: the business component still does the right job, and the new adapter communicates properly with the external system.

**Unit tests for business logic:** use a test double recording calls instead of a real provider. For example:

```java
final class RecordingSender implements OrderConfirmationSender {
    final List<OrderConfirmation> sent = new ArrayList<>();

    @Override
    public void send(OrderConfirmation confirmation) {
        sent.add(confirmation);
    }
}

// In tests:
var sender = new RecordingSender();
var service = new OrderService(sender);

service.confirm(order);

assertEquals(1, sender.sent.size());
assertEquals(order.id(), sender.sent.get(0).orderId());
assertEquals(order.customerEmail(), sender.sent.get(0).recipient());
```

This test verifies `OrderService` builds and sends the expected information per contract without instantiating an SMTP or HTTP client. After swapping adapters, keep this test unchanged and re-run it. If the test requires edits due to provider class names or structures, re-examine coupling inside the tests.

**Contract tests for adapters:** run the same test cases across each adapter or via a shared test suite. Confirm adapters pass the right recipient and body, map success responses consistently, and handle errors per contract. For HTTP adapters, a fake HTTP server can verify paths, methods, payloads, authentication, and responses without calling a live service.

**Integration tests:** run against the new provider's test environment. Check credential configuration, timeouts, rate limits, transient failures, retries, and duplicate prevention. Finally, run an end-to-end order confirmation flow and observe the sent notification. Passing unit tests cannot replace this step because unit tests do not prove external connectivity works.

## 6. Compare before-and-after evidence

Record results from diffs and test reports rather than relying on a hunch that the new design "feels more flexible."

| Criterion | Before separating boundary | After separating boundary and swapping provider |
|---|---|---|
| `OrderService` dependency | Concrete `SmtpClient` type | `OrderConfirmationSender` contract |
| Location of delivery protocol | Mixed inside business service | Inside the corresponding adapter |
| Where implementation is chosen | Tied to `SmtpClient` inside `OrderService` | In startup configuration, via appropriate adapter |
| When swapping providers | Risks editing business logic and business tests | Primarily adding/swapping adapter and config |
| Business testing | May require fake client tied to SMTP details | Uses `RecordingSender` per contract |
| External system verification | Tied to SMTP client | Dedicated integration tests for HTTP API |

You can record the following metrics during a change:

| Metric | How to collect | Meaning |
|---|---|---|
| Business files modified | Inspect changed file list in diff | Shows whether implementation changes leaked into business logic |
| Business tests modified | Compare diff of test directory | Shows whether tests coupled to a concrete adapter |
| Provider-specific branches in business logic | Search for adapter-related references or conditions in business classes | Shows whether implementation details leaked across boundaries |
| Contract and integration test results | Test execution reports and test-environment logs | Confirms adapters honor the contract and the new connection works |
| Post-deployment errors | Monitor send failure rates, latency, and duplicate notifications | Checks real operational quality |

Do not set an improvement percentage upfront without data. Record the change scope and test outcomes of the specific transition, then compare against a similar pre-refactoring change if data exists. Without an old baseline, the current diff and unchanged test suite still provide useful evidence, though not enough to claim every future change will be cheaper.

## 7. Interpret results and recognize limits

There is strong evidence of loose coupling when swapping providers finishes while business rules and unit tests for `OrderService` stay untouched; new details reside inside the adapter; startup configuration selects implementations in one clear place; and contract plus integration tests confirm the new adapter meets requirements. This demonstrates a change in one component rarely ripples into collaborating components.

If a new requirement alters business policy—such as sending notifications only for a specific order type or changing confirmation timing—`OrderService` may need edits. That is a change within proper business scope, not evidence that loose coupling failed. The goal is isolating implementation changes, not freezing source code against all changes.

An interface does not automatically yield good design. If a contract is overly generic, contains unrelated methods, or leaks provider-specific data types, components remain implicitly coupled. Conversely, creating interfaces for every stable class multiplies components and maintenance cost without commensurate benefit. Create boundaries only where independent reasons to change exist or clear collaboration testing is required.

## 8. Applicable verification workflow

1. Document the business behavior to preserve and select a concrete implementation change.
2. Run the current test suite to establish a behavior baseline.
3. Extract the business contract, move concrete dependencies into adapters, and configure dependency injection.
4. Perform the real change, such as replacing the SMTP adapter with an HTTP API adapter.
5. Inspect the diff to see which business, adapter, configuration, and test files changed.
6. Re-run unchanged business tests, contract tests, and integration tests.
7. Run an end-to-end flow in an appropriate environment, monitoring errors and latency.
8. Record evidence, constraints, and any remaining edits required if a business contract genuinely changed.

When reporting results, clearly state what changed, which behaviors were preserved, which components had to be edited, and which tests passed. This evaluation turns refactoring benefits into reviewable outcomes: how well an implementation change was isolated, whether collaboration contracts are clear enough, and whether the system continues meeting requirements.
