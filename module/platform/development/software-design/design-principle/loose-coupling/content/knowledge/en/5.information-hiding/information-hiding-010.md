# Avoiding Pass-Through Wrappers That Hide No Decisions

A wrapper class is often used to place a boundary between a consumer and another component. A wrapper can reshape an interface, convert data, validate preconditions, enforce policies, or hide how a service is provided. Yet if it merely accepts a call and forwards that call verbatim to another object—owning no decisions or rules of its own—it may add nothing more than an extra layer of indirection.

For example, CheckoutService calls PaymentService; PaymentService calls PaymentGateway with the exact same parameters, same return values, and same error handling. If PaymentService performs no validation, no orchestration, no semantic translation, and protects no change-prone decision, readers must step through one more class to find the real behavior. In that case, the wrapper increases the number of places to navigate and maintain without reducing coupling.

The principle of information hiding aims to place decisions likely to change behind a stable boundary. A boundary's value lies in the decisions it protects, not in the number of interfaces or intermediary classes created. Therefore, before adding a wrapper, clarify which decision it will hide and what it spares consumers from needing to know.

## 1. Distinguishing Useful Wrappers from Pass-Through Wrappers

A pass-through wrapper typically exhibits these signs:

- Every public method calls exactly one method on the wrapped object.
- Names, parameters, return types, and exceptions nearly mirror the wrapped object.
- It contains no business rules, data translation, validation, orchestration, or dedicated lifecycle management.
- Callers still must understand the concepts and limitations of the inner component.
- When the inner object's API changes, the wrapper and most consumers must still change too.

Example:

~~~java
public final class PaymentService {
    private final PaymentGateway gateway;

    public PaymentService(PaymentGateway gateway) {
        this.gateway = gateway;
    }

    public PaymentResult charge(Money amount, PaymentRequestId requestId) {
        return gateway.charge(amount, requestId);
    }

    public RefundResult refund(PaymentTransactionId transactionId) {
        return gateway.refund(transactionId);
    }
}
~~~

If PaymentService does nothing besides forwarding, this class creates no meaningful new contract. Consumers must still understand PaymentGateway and the data types the gateway uses. Unless there is another reason—such as access control, legacy API compatibility, or lifecycle management—CheckoutService can depend directly on PaymentGateway.

By contrast, a wrapper is valuable when it protects a decision or establishes a distinct responsibility. For example, PaymentAdapter might:

- Translate domain types into SDK formats and map responses back to domain types.
- Normalize errors from multiple providers into a set of errors understood by business logic.
- Enforce idempotency so duplicate requests do not trigger multiple charges.
- Check limits, permissions, or preconditions before sending a request.
- Coordinate multiple operations to fulfill a meaningful use case.
- Hide protocols, authentication mechanisms, storage structures, or provider selection.

The difference is that consumers can rely on the wrapper's contract without knowing how that internal decision is carried out.

## 2. Connection to the Information Hiding Principle

In modular design, a decision should be hidden if it is likely to change and other components do not need to know its details. For example:

| Change-Prone Decision | Information That Should Be Hidden |
| --- | --- |
| Payment provider | SDK, endpoints, authentication credentials, and response format |
| Order persistence | ORM, table schemas, queries, and storage strategy |
| Fee calculation policy | Formulas, rounding rules, thresholds, and application order |
| Notification delivery | Email provider, templates, retries, and delivery channels |
| Authorization resolution | Role sources, permission rules, and evaluation mechanics |

A wrapper is only meaningful if it keeps one or more such decisions inside. If it forwards the entire API of the underlying component, it may expose the very details the boundary was meant to hide.

Consider two questions:

1. If the internal decision changes, can the wrapper absorb that change without forcing consumers to edit?
2. Can consumers complete their work using only the wrapper's contract, without bypassing it or understanding the underlying component?

If the answer to both is no, the wrapper may not yet form a useful boundary. If the answer is yes, verify that the wrapper genuinely owns the decision and has tests protecting that behavior.

## 3. Example: A Wrapper That Merely Forwards a Payment API

Suppose the Orders module needs to collect payment for an order. Initially, the team creates a PaymentService as an intermediary layer:

~~~java
public final class CheckoutService {
    private final PaymentService paymentService;

    public CheckoutService(PaymentService paymentService) {
        this.paymentService = paymentService;
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentService.charge(
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );
        return Receipt.from(order, result);
    }
}
~~~

PaymentService simply calls PaymentGateway. If the team later switches from provider A to provider B, they still must edit or replace the underlying adapter. If the gateway API changes, the wrapper must also update signatures or forward new methods. Consumers remain affected by the gateway's data types and semantics.

There are two ways to address this depending on actual needs.

**First approach: remove the layer that has no distinct responsibility.** If PaymentService is merely another name for PaymentGateway, CheckoutService can accept PaymentGateway directly via its constructor. Class count drops, call paths become clearer, and no boundary actually protecting a decision is lost.

~~~java
public final class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = paymentGateway;
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentGateway.charge(
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );
        return Receipt.from(order, result);
    }
}
~~~

**Second approach: turn the wrapper into a responsible adapter.** If the goal is to shield Orders from the provider's API, define a domain contract on the Orders side and let the adapter translate provider details:

~~~java
public interface PaymentPort {
    PaymentOutcome collect(OrderId orderId, Money amount);
}

public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    public ProviderPaymentAdapter(ProviderClient client) {
        this.client = client;
    }

    @Override
    public PaymentOutcome collect(OrderId orderId, Money amount) {
        ProviderRequest request = ProviderRequest.from(orderId, amount);
        ProviderResponse response = client.submit(request);
        return PaymentOutcomeMapper.from(response);
    }
}
~~~

Here, the adapter owns a meaningful decision: mapping the provider's contract and data types into the application's domain language. If the provider changes its response structure, the change can be contained inside the adapter and mapper. CheckoutService continues working with PaymentPort and PaymentOutcome.

~~~mermaid
flowchart LR
    O[CheckoutService] --> P[PaymentPort]
    A[ProviderPaymentAdapter] -. implements .-> P
    A --> M[Provider response mapper]
    M --> SDK[Provider SDK]
~~~

Do not pick the second approach simply for the sake of having another class. It fits when there is a real need to isolate an external API or normalize semantics across multiple providers.

## 4. Responsibilities That Justify a Wrapper's Existence

A wrapper does not need complex new algorithms to be valuable. Even one well-placed decision can be enough. Responsibilities that commonly create useful boundaries include:

### Model and Protocol Translation

An adapter converts data between two different models or protocols. For example, it converts domain Money into minor currency units required by an SDK, maps provider error codes into PaymentFailure, and prevents SDK types from entering business classes.

### Policy Enforcement

A wrapper can enforce a stable policy for callers, such as checking limits, validating inputs, capping retry attempts, or enforcing access permissions. The policy must belong to the wrapper or its owning module; avoid dumping arbitrary business rules into classes vaguely named Manager or Helper.

### Use-Case Orchestration

A facade or application service can coordinate multiple components to complete a meaningful operation. For example, a user registration flow might create an account, generate a verification code, and schedule a notification. If the wrapper owns ordering, result handling, and compensation policy, it provides a high-level behavior.

### Lifecycle or Resource Management

A wrapper may be responsible for opening and closing resources, managing transactions, connection pools, or sessions. That responsibility establishes a clear contract around lifetimes and resource cleanup.

### Shielding Consumers from Change

A compatibility layer can preserve an old API while the internals migrate to a new implementation. Such a layer can exist during a migration period if it bridges differences and has a clear retirement plan. Keeping two forwarding layers indefinitely can accumulate costs that outweigh the benefits.

| Class Role | Typical Responsibility | When Useful |
| --- | --- | --- |
| Adapter | Translates APIs, data, or protocols | Integrating SDKs, external systems, or different models |
| Facade | Provides a simplified entry point for a group of operations | Consumers need a high-level use case without knowing multiple subsystems |
| Decorator | Adds behavior around a contract, such as caching or timing | Need to add behavior without modifying the original implementation |
| Proxy | Controls access to an object or resource | Need lazy loading, permission checks, or remote communication |
| Pass-through wrapper | Forwards calls almost verbatim | Should be kept only when there is a clear compatibility, lifecycle, or structural reason |

A pattern name does not prove a class is valuable. An Adapter that translates nothing, a Facade that simplifies nothing, or a Decorator that adds no behavior can still be a redundant wrapper.

## 5. When to Keep a Thin Wrapper

Not every class with few lines is redundant. A thin class can serve as a critical boundary if it hides a change-prone decision or provides a meaningful contract.

Consider keeping a wrapper when:

- It forms a stable boundary between business logic and infrastructure.
- It translates data types, errors, or protocols into language consumers understand.
- It owns policies or pre/postconditions that consumers should not implement themselves.
- It coordinates multiple dependencies and exposes a high-level operation.
- It shields consumers from an unstable API or multiple differing implementations.
- It manages lifecycles, access rights, or resources that require centralized control.
- It is a temporary compatibility layer with a clear purpose and exit criteria.

For instance, a logging Decorator may only be a few lines long yet carry a clear responsibility: recording invocations and outcomes of a contract. A proxy may forward calls only when the user is authorized. Such classes carry added behavior or hidden decisions and cannot be judged by line count alone.

## 6. When to Remove or Merge a Wrapper

Consider removing a wrapper when:

- It merely renames methods or forwards parameters and results verbatim.
- It has no independent contract that consumers can understand.
- Consumers still must know the underlying component's classes, data types, or exceptions.
- Every API change underneath must be mirrored onto the wrapper and propagated to consumers.
- The intermediary layer controls no access, lifecycle, policy, or orchestration.
- It makes reading stack traces and tracing call flows harder without proportional benefit.

Before deleting it, check whether the class serves as an extension point, compatibility API, or DI configuration point. If so, a migration plan may be needed instead of immediate deletion. When a wrapper is merely an alias for a useful abstraction, renaming or relocating that abstraction can remove ambiguity without an extra layer.

A practical question is: **if this class is deleted, which decision would be exposed externally or duplicated across consumers?** If no decision is exposed and consumers can safely use the underlying contract directly, the wrapper may be unnecessary.

## 7. Evaluating Costs and Benefits

Every intermediary layer carries cost:

- Adds another data type and another place to read and understand.
- Increases navigation steps when debugging or tracing calls.
- May duplicate signatures, forward exceptions, and require maintaining another API.
- Creates the illusion of abstraction while consumers remain tightly coupled to the implementation.
- Increases the number of update points if the wrapper fails to absorb changes.

Benefits should be measured by how well decisions are isolated:

- Do consumers need less knowledge about the implementation?
- Can an underlying change be absorbed inside the wrapper?
- Is there one clear place to enforce policies or perform translation?
- Can the implementation be swapped for a different adapter without editing consumers?
- Can behavior be tested at the boundary without booting all infrastructure?

| Criterion | Pass-Through Wrapper | Responsible Wrapper |
| --- | --- | --- |
| Contract | Copies the underlying API nearly verbatim | Describes consumer needs |
| Consumer knowledge | Still must understand implementation details | Only needs to understand a stable contract |
| When implementation changes | Often requires editing both wrapper and consumers | Changes can be contained inside the wrapper/adapter |
| Distinct behavior | None or negligible | Translation, policy, orchestration, or resource management |
| Testing value | Usually creates no new test boundary | Has distinct behavior and contract to verify |

No fixed ratio of lines or methods defines a wrapper as redundant. Judge it by the decisions it hides, the impact of changes, and the responsibilities it owns.

## 8. Testing a Meaningful Boundary

When a wrapper exists to hide a decision, tests should prove that decision is carried out correctly. There is no need to write a test suite solely verifying that a wrapper called the underlying method if forwarding involves no distinct behavior.

For instance, if ProviderPaymentAdapter maps provider statuses, tests should confirm:

- Settled responses map to the appropriate domain status.
- Pending responses are not treated as paid.
- Provider error codes are translated into domain error types consumers understand.
- Request IDs are forwarded accurately to preserve idempotency.
- Changes in response structure do not leak provider data types through the public contract.

An illustrative test:

~~~java
@Test
void providerPendingResponseRemainsPendingInDomain() {
    var client = new StubProviderClient(
            ProviderResponse.pending("provider-123")
    );
    var adapter = new ProviderPaymentAdapter(client);

    PaymentOutcome outcome = adapter.collect(
            OrderId.of("order-42"),
            Money.of(125_000)
    );

    assertEquals(PaymentStatus.PENDING, outcome.status());
    assertEquals("provider-123", outcome.providerReference());
}
~~~

This example tests the adapter's mapping decision. In a real system, the provider reference might stay internal or be converted into a domain identifier depending on the contract; what matters is preventing consumers from having to interpret provider responses themselves.

If a wrapper merely forwards calls and owns no decisions, dedicated wrapper tests usually duplicate tests of the underlying object. In that case, testing consumers directly against the real abstraction is more valuable.

## 9. Decision Process Before Adding a Wrapper

Before creating a wrapper, answer these questions in order:

1. **What is the concrete problem?** Do consumers know too much, duplicate policies, depend on an SDK, or need to coordinate multiple operations?
2. **Which decision needs hiding?** Name the algorithm, protocol, data structure, rule, or lifecycle that may change.
3. **Who owns that decision?** Place the class in the module responsible for the decision, not merely wherever it is convenient to add a file.
4. **How does the new contract differ from the underlying API?** Define the data types, semantics, errors, and behaviors consumers need.
5. **What change will the wrapper absorb?** State a concrete example such as swapping an SDK, switching an ORM, or changing a retry policy.
6. **Which tests prove its value?** Test translation, policies, orchestration, or contract protection.
7. **What if it owns no distinct decision?** Use the existing abstraction directly, or keep a time-boxed compatibility layer if there is a real migration need.

After implementation, review callers. If they still must access the inner object to finish the same task, the wrapper has not yet established a true boundary. If consumers can rely on the public contract while internal changes stay inside, the wrapper is doing its job.

## 10. Conclusion

A pass-through wrapper adds a layer of indirection without reducing the knowledge consumers need. It creates no information-hiding value if it merely copies the API, parameters, outcomes, and errors of the underlying component.

Keep a wrapper when it owns a change-prone decision: translating models, enforcing policies, orchestrating flows, managing resources, or protecting a contract. Without such responsibility, using the appropriate abstraction directly usually yields a clearer design. A good boundary is recognized by the decisions it hides and the changes it absorbs—not by the number of classes in the system.
