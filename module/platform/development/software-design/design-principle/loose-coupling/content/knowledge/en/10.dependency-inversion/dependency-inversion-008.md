# Evaluating Single-Implementation Interfaces by Change-Isolation Need

## Objectives

When a component has only one implementation, introducing an interface may be either the right call or unnecessary overhead that increases the number of classes to read and maintain. Current implementation count alone is insufficient to decide. What must be evaluated is **whether the interface establishes a useful boundary to isolate change, protect policy, or test behavior**.

In loosely coupled design, an interface is a form of contract: the consumer depends on published capabilities while implementation details can vary behind that contract. An interface adds value when it expresses the consumer's needs and limits what the consumer has to know. If an interface simply copies a concrete class's API verbatim or routes calls through a pointless forwarding layer, it can make the design unnecessarily complex.

This lesson helps you evaluate interfaces based on change isolation, volatility, ownership, replacement needs, and testability. You will distinguish cases where creating an interface is worthwhile despite having only one implementation from cases where using a concrete class directly is appropriate.

After this lesson, you will be able to:

- Explain why "only one implementation" is not the sole criterion for deciding on an interface.
- Identify which changes an interface needs to isolate and which party needs protection.
- Evaluate contract quality, dependency surface, and abstraction maintenance cost.
- Choose appropriately among interfaces, concrete classes, function types, or data contracts.
- Validate interfaces through change scenarios, dependency injection, and boundary tests.

## 1. Interfaces Are Valuable When They Create a Meaningful Boundary

An interface describes capabilities required by a consumer. It tells callers which operations are available and what outcomes are guaranteed without exposing which class executes the work.

For instance, a checkout service needs the ability to charge payments. It does not necessarily need to know which payment SDK is used, how HTTP requests are sent, or where transaction IDs are persisted.

~~~java
public interface PaymentPort {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

`CheckoutService` can depend on that contract:

~~~java
final class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    Receipt checkout(Order order) {
        PaymentResult result = payments.charge(
            order.total(),
            order.paymentMethod()
        );

        if (!result.approved()) {
            throw new PaymentRejectedException(result.reason());
        }

        return Receipt.from(order, result.reference());
    }
}
~~~

The current implementation class may be an adapter for a single provider:

~~~java
final class AcmePayAdapter implements PaymentPort {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        AcmePayResponse response = client.createPayment(
            amount.minorUnits(),
            method.providerToken()
        );

        return mapToPaymentResult(response);
    }
}
~~~

This interface establishes a meaningful boundary because:

- `CheckoutService` knows only the payment capability needed by the business.
- Provider-specific data types and error codes remain encapsulated in the adapter.
- The adapter can be replaced when switching providers without modifying checkout policy, provided the contract still meets business needs.
- A simulated implementation can be passed in to test checkout flows without calling external services.

The interface's value lies in the protected boundary and contract. Having only `AcmePayAdapter` implementing it today does not negate that benefit if provider changes, testing, or ownership genuinely require this boundary.

## 2. Do Not Decide Solely on Implementation Count

A rigid rule like "every interface must have at least two implementations" frequently leads to two misguided extremes. One team might create needless interfaces just in anticipation of a hypothetical second implementation. Another team might avoid interfaces even while coupling directly to a volatile SDK simply because only one provider is integrated right now.

Implementation count is merely a fact, not a decision criterion. Consider instead:

- **Volatility:** does the class depend on SDKs, frameworks, external APIs, or technologies likely to change?
- **Blast radius:** if the class changes, how many components or teams must update?
- **Ownership:** does the consumer control the provider's change schedule?
- **Substitution needs:** do different environments, providers, or policies need to satisfy the same capability?
- **Testing needs:** must real connections be swapped for fakes to test policies independently?
- **Contract stability:** can the capability be expressed with types and semantics more stable than the concrete class's API?
- **Abstraction cost:** do the interface and adapter add extra concepts, wiring, navigation, and tests to maintain?

An interface with one implementation can be worthwhile when it isolates an external boundary. Conversely, a class with multiple implementations might not require a new interface if an existing abstraction suffices or if the implementations are not genuinely interchangeable.

## 3. Identify Which Changes Need Isolation

Before introducing an interface, state a concrete change scenario. If you cannot identify what needs isolation and who benefits, the interface may be mere indirection.

For example, in payments:

| Change Scenario | What May Change | Party That Should Be Isolated |
|---|---|---|
| Switch payment providers | SDK, endpoints, auth, error codes | Checkout policy |
| Change request signing or retry mechanism | Integration adapter | Order placement business flow |
| Use a fake in unit tests | Test implementation | Checkout policy needing outcome verification |
| Add deferred payment rules | Business policy | May require extending the contract for new needs |
| Rename an internal method not affecting callers | Internal detail within same module | Interface not necessarily needed |

Interfaces deliver the most value when placed along lines separating components with different reasons to change. If `CheckoutService` and `DefaultTaxCalculator` live in the same module, share the same owning team, change together, and need neither swapping nor isolated testing, adding an interface may not reduce change impact.

Try completing this sentence before deciding:

> When [a specific change] occurs in [the implementation], [the consumer] can continue operating through [the stable contract] without knowing those details.

If you cannot finish that sentence with a realistic scenario, consider keeping the concrete class until an actual isolation need emerges.

## 4. When Is a Single-Implementation Interface Still Worthwhile?

An interface with a single implementation today often has sound justification in the following cases.

### 4.1. Isolating External Systems

Vendor APIs, SDKs, network protocols, and cloud services typically sit outside your team's control. An application-owned port prevents provider data types and rules from leaking into business policies.

For example, `NotificationPort` may currently be implemented using email. Later, an adapter may send via SMS or another notification service. The reason to create the interface is protecting the use case from delivery-channel details, not speculating with certainty that multiple providers will exist.

### 4.2. Boundaries Between Modules with Different Owners

When one module exposes a capability for another module to consume, a public interface or API defines precisely what callers are permitted to depend on. Owners can refactor internal structure while keeping the contract intact.

This boundary is especially valuable when modules are developed, tested, or released on independent schedules. Keep contracts small and prevent consumers from importing internal classes.

### 4.3. Testing Policies Without Booting Infrastructure

A use case may need to swap database connections, payment gateways, or inventory services for fakes to test business branches. Interfaces provide explicit dependency injection seams.

However, mockability alone does not justify giving every class an interface. Create seams only where tests must isolate a meaningful boundary. Pure, deterministic, cheap logic can be tested directly through concrete classes.

### 4.4. Multiple Deployment Configurations by Environment

A capability might have only one production implementation yet use a different implementation in test, offline, or local development environments. Interfaces let configurations switch without altering consuming policies.

Verify whether those variants are truly two implementations of the same contract or two non-equivalent behaviors. A fake supporting only half the rules should not be treated as a full implementation if it breaks contract guarantees.

## 5. When Is Using a Concrete Class Directly Better?

Using a concrete class directly is usually appropriate when:

- The class is internal to the same module and changes alongside its consumer.
- Behavior is stable, simple, and does not hide external technologies or services.
- There is no independent ownership boundary to protect.
- There is no meaningful need to swap implementations.
- Direct testing is easy and requires no hard-to-control infrastructure.
- An interface would merely mirror every method of the class without creating a clearer contract.

For example, a pure calculation class:

~~~java
final class DiscountRounding {
    Money round(Money amount, RoundingRule rule) {
        return amount.roundedAccordingTo(rule);
    }
}
~~~

If `DiscountRounding` is internal logic with no side effects, no provider dependencies, and only one way to perform rounding policy, direct usage is simpler. Creating `DiscountRoundingInterface` with one implementation merely so constructors take an interface forces readers to jump across files without reducing change risk.

This does not mean pure classes never need abstractions. If the system supports multiple interchangeable rounding policies or another module must depend on a stable contract, an abstraction can be introduced when that need arises.

## 6. Interfaces Must Express Consumer Needs

An interface fails to isolate well if it merely copies a library or provider's API.

For instance, the following interface still exposes `AcmePay` details:

~~~java
interface AcmePayService {
    AcmePayResponse createCharge(AcmePayRequest request);
}
~~~

Consumers still depend on `AcmePayRequest`, `AcmePayResponse`, and provider terminology. If the SDK changes, the contract must change too.

A business-needs abstraction might be:

~~~java
interface PaymentPort {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

The adapter handles type and semantic conversion:

~~~java
final class AcmePayAdapter implements PaymentPort {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        AcmePayResponse response = client.createCharge(
            toAcmePayAmount(amount),
            toAcmePayMethod(method)
        );

        return translateResponse(response);
    }
}
~~~

The contract belongs to the application and expresses what the application needs. The adapter belongs at the integration edge and knows how to map to the provider.

Avoid overly generic abstractions such as `ExternalService.execute(Object request)` where every consumer must already know request, response, and error shapes. A good interface reduces required knowledge rather than pushing interpretation onto callers.

## 7. Keep Interfaces Small by Usage Role

An overly broad interface forces consumers to depend on methods they do not need. It also causes changes in one functional group to impact every implementation.

Example:

~~~java
interface CustomerPlatform {
    Customer find(CustomerId id);
    void save(Customer customer);
    void delete(CustomerId id);
    void sendEmail(CustomerId id, String message);
    Invoice createInvoice(CustomerId id);
}
~~~

This interface bundles customer queries, persistence, notifications, and invoicing. Different consumers have different needs, and these capabilities have distinct reasons to change.

Split by role:

~~~java
interface CustomerReader {
    Optional<CustomerSummary> find(CustomerId id);
}

interface CustomerWriter {
    void save(CustomerUpdate update);
}

interface CustomerNotifier {
    void sendMessage(CustomerId id, Message message);
}
~~~

This applies the Interface Segregation Principle: consumers depend solely on operations they require. Do not split interfaces merely by method count; group by collaboration role and reason to change.

A single implementation class can still implement multiple interfaces if it genuinely provides those capabilities. Having one class implement multiple interfaces does not mean the contracts should be merged.

## 8. Dependency Inversion and Dependency Injection in Interface Decisions

The Dependency Inversion Principle (DIP) recommends that high-level policies do not depend directly on low-level details; both should depend on appropriate abstractions. An interface can serve as that abstraction when it reflects policy needs.

Dependency injection (DI) supplies implementations at initialization time:

~~~java
PaymentPort payments =
    new AcmePayAdapter(acmePayClient);

CheckoutService checkout =
    new CheckoutService(payments);
~~~

Through constructor injection, `CheckoutService` neither instantiates nor looks up the adapter. The composition root selects the proper implementation for the current environment.

However:

- DI does not turn a poor contract into a good one.
- An interface does not automatically ensure implementations are interchangeable.
- If an interface carries SDK-specific types, business logic remains bound to the SDK.
- If a constructor accepts an interface that has only a single stable implementation in the same module, isolation benefits may be minimal.

Separate three decisions: whether an abstraction is needed, who owns the abstraction, and what mechanism provides the implementation. DI addresses only providing the implementation.

## 9. Evaluating Abstraction Costs and Benefits

An interface introduces another contract to name, document, test, and maintain. It can also increase file counts, navigation hops, and configuration. Benefits must outweigh these costs.

Evaluate using this table:

| Criterion | Interface Benefits When | Low Benefit When |
|---|---|---|
| Implementation volatility | Technologies, SDKs, or providers are likely to change | Class is stable and changes together with consumers |
| Ownership | Two parties have different owners or release schedules | Same module and team control everything |
| Substitutability | Needs swapping providers, environments, or valid fakes | No meaningful alternative implementation exists |
| Testing | Real dependency is hard to spin up or has side effects | Pure class, easy to test directly |
| Contract | Capability can be expressed with small, stable types | Interface merely repeats implementation's API |
| Blast radius | Prevents volatile details from rippling across consumers | No additional consumers are protected |
| Maintenance cost | Boundary reduces coordination and cascading edits | New layer merely forwards calls |

A practical approach is assessing change risk: likelihood the detail changes, blast radius if unisolated, and the cost of creating and maintaining the boundary. This is a discussion tool, not an exact formula. High, identifiable risk generally justifies a good abstraction; low risk and high indirection cost generally favor a concrete class.

## 10. Testing Interfaces Against Change Scenarios

Before adding or keeping an interface, try answering these questions:

1. **Who needs isolation?** Which consumer should remain unaware of implementation details?
2. **Which change is isolated?** Swapping SDKs, databases, policies, providers, or environments?
3. **What does the contract express?** Which business capability is guaranteed?
4. **Are data types neutral?** Do ORM entities, exceptions, or provider-specific DTOs leak through?
5. **Are implementations genuinely interchangeable?** Do implementations follow the same preconditions, postconditions, and error semantics?
6. **Who owns the interface?** Should it live on the consumer side or in a clearly owned contracts module?
7. **What is the abstraction cost?** What extra wiring, mapping, and test layers are introduced?
8. **Is the benefit verifiable?** Can implementations be swapped without modifying policies or tests outside the boundary?

Scenario examples:

| Scenario | With a Good Interface | Without a Boundary |
|---|---|---|
| Switch AcmePay to another provider | Swap adapter and run integration tests | Edit everywhere old SDK types were used |
| Run checkout unit tests | Pass fake returning predefined outcomes | Must initialize SDK or mock deeply |
| Change provider request structure | Update mapping inside adapter | Request types can leak into business logic |
| Change internal rounding algorithm | Can swap implementation if policy is swappable | Can edit concrete class directly; interface not necessarily needed |
| Rename an internal method not affecting callers | Consumers unchanged | Consumers also unchanged if public API is stable |

The last scenario shows not every change demands an interface. If a class is well encapsulated and its public API is stable, a concrete class can isolate most internal details on its own.

## 11. Testing Contracts and Substitutability

Once an interface is chosen, verify that implementations truly honor the contract. Two classes declaring `implements PaymentPort` are not automatically interchangeable in behavior.

A contract should specify:

- Currency, units, and valid ranges for amounts.
- Meaning of approved and declined outcomes.
- How business errors and technical errors are represented.
- Timeout or retry behavior if consumers rely on it.
- Idempotency if operations can be retried.
- Rules for sensitive data and reference handling.

Appropriate test layers:

- **Consumer unit tests:** use simple fakes to verify consumer policies.
- **Implementation contract tests:** verify adapters honor identical input, outcome, and error rules.
- **Integration tests:** confirm adapters communicate accurately with real SDKs or systems.
- **Architecture tests:** verify business code does not import provider-specific types.

Avoid mocking every internal class just so every constructor takes an interface. Fakes or mocks help at boundaries where collaborators must be controlled. If tests must know intricate internal call sequences, the contract or boundary may be wrong.

## 12. Decision Process

Use this sequence when evaluating a concrete dependency:

1. **Identify responsibilities:** what capability does the class provide and what capability does the consumer need?
2. **Identify volatile details:** which SDKs, databases, protocols, policies, or configurations can change independently?
3. **Choose who to protect:** which consumer should remain unaware of those details?
4. **Propose a small contract:** include only operations, parameters, outcomes, and errors the consumer needs.
5. **Verify semantics:** does the contract reflect business needs rather than copying implementation APIs?
6. **Evaluate current implementation:** does the concrete class satisfy the contract, and can a fake/test implementation honor it?
7. **Compare costs:** which risks does the interface reduce and what extra work does it introduce?
8. **Test a change scenario:** swap the implementation or fake in tests and confirm the consumer needs no edits.
9. **Protect the boundary:** use access modifiers, module boundaries, and architecture tests where boundaries matter.

If there is no concrete isolation reason yet, keep the design simple and revisit when an actual change or testing need emerges. Conversely, when an external boundary is clear and implementation details can change independently, do not wait for a second implementation before defining the contract.

## 13. Common Mistakes

**Creating interfaces for every class.** This multiplies contracts without necessarily reducing coupling. Introduce interfaces when they protect a meaningful boundary or substitution need.

**Skipping interfaces solely because only one implementation exists.** An adapter for an external provider may still need a port to protect business policies and allow independent testing.

**Naming interfaces after implementations.** `AcmePayService` reflects the provider more than the need. `PaymentPort` or `PaymentGateway` expresses the capability the consumer requires.

**Copying SDK APIs into interfaces.** If SDK data types and errors remain in signatures, details are not isolated. Map them to business types.

**Creating overly wide interfaces.** Consumers are forced to depend on unneeded operations and distinct responsibility groups mix together. Split by usage role.

**Assuming all implementations are interchangeable.** A fake skipping rules or an adapter with different error semantics breaks consumer expectations. Define and test contracts.

**Treating DI as proof of loose coupling.** Injecting a concrete class from outside does not eliminate dependency on that class's types and API.

**Keeping abstractions with no remaining benefit.** If only a forwarding layer remains with no ownership boundary or independent change, simplify the design.

## Conclusion

Deciding whether to create an interface should be driven by change isolation, responsibilities, and contracts, not by implementation count alone. A single-implementation interface can be highly valuable when shielding business logic from SDKs, external providers, or modules with different lifecycles. Concrete classes work well when behavior is stable, sits inside the same boundary, and needs no independent replacement. Identify change scenarios, design contracts around consumer needs, weigh indirection costs, and verify substitutability. That way, every interface has a clear reason to exist and genuinely helps reduce cascading changes.
