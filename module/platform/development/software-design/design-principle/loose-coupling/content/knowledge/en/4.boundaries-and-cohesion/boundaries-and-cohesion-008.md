# Placing Public Interfaces at Meaningful Boundaries

A public interface is the part of a contract a component allows other components to use. It can be an interface or data type in source code, an HTTP API, an event schema, a public library, or a communication port between modules. Where you place the interface determines which components are allowed to know each other, what kinds of changes can cross the boundary, and what stays hidden inside.

A loosely coupled design requires placing interfaces at **meaningful boundaries of responsibility and change ownership**. Such a boundary typically sits between two parts with different reasons to change: for instance, business policies and infrastructure details, an orders module and a payment provider, or a service and its consumers. The interface should express the exact collaboration needs across the boundary while hiding unnecessary internal structure.

Not every class needs to be public. If a class only serves the internals of a module, exposing it in the public API increases the number of components depending on it and makes future changes harder. A good interface establishes a boundary that is small, easy to understand, semantically stable, and testable.

## 1. What Is a Meaningful Boundary?

A software boundary is where one component communicates with another or where ownership of a responsibility is defined. Boundaries can lie between:

- Two packages or modules within the same application.
- A business class and a database access adapter.
- A backend service and an external API.
- Two bounded contexts with different domain models.
- A shared library and the applications using it.
- A producer and consumer exchanging events via a message broker.

A meaningful boundary usually answers three questions:

1. **Who owns the responsibility and data?** Which component decides rules, maintains state, and guarantees consistency?
2. **Which capability does the other side genuinely need?** Does the consumer need to request an action, query data, or receive an event? Which data types does it need to know?
3. **What is allowed to change independently?** Can storage, libraries, providers, or internal structures change without forcing consumers to edit along?

For example, the Orders module owns the order lifecycle. The Payments module owns integrations with payment providers. Orders needs the capability to request a payment and receive results in the language of the ordering domain. It does not need to know SDK names, HTTP request structures, or Payments' internal database tables.

If the interface is placed at this boundary, each module can evolve within its own scope of responsibility. If instead the interface exposes the payment provider's internal classes, the boundary exists only on diagrams; actual coupling still bleeds into the consumer.

## 2. Public Interfaces Are Contracts, Not Lists of Every Method

A good public API describes what consumers may request and what they can expect. A contract must cover semantics, conditions, and error behavior—not merely method names and parameter types.

For example, a payment contract may need to clarify:

- When is a payment request considered accepted?
- Does an `APPROVED` result mean funds are settled or only authorized?
- Is a `PENDING` result resolved via webhook, polling, or another operation?
- Could retrying a request cause a double charge?
- Which domain errors do provider errors map to?
- Is the caller responsible for handling refunds, or does the adapter do so automatically?

If these conditions are unclear, two implementations can satisfy the exact same method signatures while producing different behaviors. Consumers then become coupled to implicit details of each implementation.

A public interface should have these characteristics:

- **Focused on consumer needs:** expose only operations consumers actually require.
- **Uses domain-appropriate language:** prevent SDK or database types and terminology from leaking across the boundary.
- **Has clear semantics:** specify outcomes, errors, preconditions, and postconditions.
- **Hides internal details:** do not require consumers to know table schemas, object graphs, or unnecessary internal call sequences.
- **Has a compatibility policy:** contract changes must be managed and tested with consumers.

The example below expresses a module-level contract:

~~~java
public interface PaymentPort {
    PaymentResult charge(
            Money amount,
            PaymentRequestId requestId
    );
}

public record PaymentResult(
        PaymentStatus status,
        PaymentTransactionId transactionId
) {}

public enum PaymentStatus {
    APPROVED,
    PENDING,
    REJECTED
}
~~~

`PaymentPort` expresses the capability Orders needs. Types `Money`, `PaymentRequestId`, and `PaymentTransactionId` belong to the application's domain language. The contract can be supplemented with documentation on idempotency, states, and errors. It does not expose `StripeClient` or provider JSON structures.

## 3. Placing the Interface on the Side That Owns the Need

In many designs, interfaces are placed alongside implementation classes because that is where developers begin writing code. However, under the dependency inversion principle, contracts should be shaped by the consumer's needs. The side requiring a capability defines the contract's semantics; infrastructure-side adapters fulfill that contract.

For example, `CheckoutService` in the Orders module needs to request payment:

~~~java
public final class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = Objects.requireNonNull(paymentPort);
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentPort.charge(
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );

        if (result.status() == PaymentStatus.REJECTED) {
            throw new PaymentRejectedException();
        }
        if (result.status() == PaymentStatus.PENDING) {
            return Receipt.pending(order.id());
        }
        return Receipt.paid(order.id(), result.transactionId());
    }
}
~~~

`PaymentPort` is placed in the contract area owned by Orders. The Payments adapter implements that port using a specific SDK:

~~~java
public final class StripePaymentAdapter implements PaymentPort {
    private final StripeClient stripeClient;

    public StripePaymentAdapter(StripeClient stripeClient) {
        this.stripeClient = stripeClient;
    }

    @Override
    public PaymentResult charge(
            Money amount,
            PaymentRequestId requestId
    ) {
        StripeResponse response = stripeClient.charge(
                amount.toMinorUnits(),
                requestId.value()
        );

        return mapToDomainResult(response);
    }

    private PaymentResult mapToDomainResult(StripeResponse response) {
        // Translate provider status and transaction ID
        // into the data types specified by the PaymentPort contract.
        return PaymentResultMapper.from(response);
    }
}
~~~

Translation inside the adapter handles differences in provider APIs, currency units, error codes, and data types. Orders only works with its own contract.

Dependency diagram:

~~~mermaid
flowchart LR
    subgraph O["Orders Module"]
        C[CheckoutService]
        P[PaymentPort]
        C --> P
    end
    subgraph A["Payments Integration Module"]
        S[StripePaymentAdapter]
        SDK[Stripe SDK]
        S --> SDK
    end
    S -. "implements" .-> P
~~~

Here, source-code dependency flows from `CheckoutService` to `PaymentPort`. The adapter depends on the contract in order to implement it. At application startup, the composition root connects both sides using Dependency Injection.

~~~java
PaymentPort paymentPort =
        new StripePaymentAdapter(stripeClient);

CheckoutService checkoutService =
        new CheckoutService(paymentPort);
~~~

When switching providers, the application can wire in a different adapter. `CheckoutService` does not need to know which concrete class is in use, provided the new adapter obeys the contract.

## 4. Keep Public APIs Small and Cohesive

An interface with too many unrelated methods often forces consumers to depend on capabilities they do not need. This indicates the boundary is shaped around implementation class structure rather than responsibility.

Suppose a payment integration interface exposes every operation:

~~~java
public interface PaymentSystem {
    PaymentResult charge(Money amount);
    RefundResult refund(PaymentTransactionId id);
    SettlementReport getSettlementReport(DateRange range);
    MerchantProfile loadMerchantProfile();
    void rotateApiKey(String newKey);
    byte[] downloadProviderStatement(DateRange range);
}
~~~

`CheckoutService` only needs `charge`, yet it must know an interface containing refunds, settlement reports, merchant profiles, and key rotation. If an implementation does not support certain capabilities, it may have to throw unsupported-operation errors or return dummy values. Other consumers are also tied to the same oversized contract.

You can split contracts by role:

~~~java
public interface PaymentCharger {
    PaymentResult charge(Money amount, PaymentRequestId requestId);
}

public interface PaymentRefunder {
    RefundResult refund(PaymentTransactionId transactionId);
}

public interface SettlementReporter {
    SettlementReport report(DateRange range);
}
~~~

Each consumer receives only the capability it needs. `CheckoutService` can depend on `PaymentCharger`; the refund workflow depends on `PaymentRefunder`. This organization aligns with the Interface Segregation Principle: clients should not be forced to depend on methods they do not use.

Still, splitting interfaces does not mean creating one interface per method. Group operations that share a responsibility, share semantics, and tend to change for the same reason. If overly tiny interfaces force consumers to coordinate many unnecessary objects, the boundary has become fragmented.

## 5. Expose the Right Data Types at Boundaries

Data types crossing an interface are also part of the contract. If a public API returns ORM entities, SDK objects, or internal table structures, consumers become coupled to implementation details even without calling infrastructure classes directly.

For example, a repository should not expose internal entities by default to every module:

~~~java
// Public contract tied to storage details
public interface OrderRepository {
    HibernateOrderEntity findById(UUID id);
}
~~~

Consumers can now become coupled to Hibernate annotations, lazy loading, table relationships, and session lifecycles. When changing ORMs or storage mechanisms, those consumers may also require updates.

A domain-focused contract can return a more stable data type:

~~~java
public interface OrderReader {
    Optional<OrderSummary> findSummary(OrderId orderId);
}

public record OrderSummary(
        OrderId id,
        OrderStatus status,
        Money total
) {}
~~~

The repository adapter translates stored data into `OrderSummary`. Consumers receive only the information required for the task. For network APIs, public DTOs or schemas should likewise be intentionally designed; avoid directly serializing entire internal objects.

When choosing public data types, consider:

- Is the data owned by the providing module?
- Which fields does the consumer need to read or modify?
- Does the data type carry framework, SDK, or storage details?
- How will changing fields or statuses affect consumers?
- Are schema versioning or backward-compatibility mechanisms needed?

Do not create duplicate DTOs for every internal class if they never cross a boundary. Create public data types where change lifecycles need separation, ownership needs clear definition, and semantics must be established.

## 6. Interfaces Between Bounded Contexts and Services

In large systems, two bounded contexts may use the same term with different meanings. For example, Sales understands `Customer` as a buyer with a shipping address; Billing understands `Customer` as a legal entity or account responsible for payment. Sharing a single `Customer` model can force both domains to change together and muddle policies.

Boundaries between contexts should expose contracts suited to the provider's and consumer's languages. When needed, consumers use an adapter or Anti-Corruption Layer to translate the external model into their own internal model.

~~~mermaid
flowchart LR
    A[Sales Context] -->|Customer order contract| B[Integration Boundary]
    B -->|Billing request model| C[Billing Context]
    C --> D[Billing Domain Model]
~~~

The Integration Boundary translates and protects each context's model. Sales does not need to know Billing's internal data structure; Billing does not have to adopt Sales' `Customer` model verbatim.

For service APIs, public interfaces must clearly specify:

- Endpoints, methods, request schemas, and response schemas.
- Meaning of statuses and error codes.
- Authentication, authorization, and sensitive data permitted to be exchanged.
- Timeouts, rate limits, retries, and idempotency.
- Versions, support windows, and deprecation processes for older versions.
- Compatibility guarantees and how breaking changes are announced.

For asynchronous communication, event schemas are public contracts. Producers must document what an event means, when it is emitted, identifiers, and schema versions. Consumers must tolerate late or duplicate events if the system allows those scenarios. Event names should reflect a business event that occurred rather than an internal command lacking clear semantics.

## 7. Managing Changes to Public Interfaces

When an interface is used by multiple consumers, each change can cause broad impact. Therefore, distinguish internal changes from contract changes.

| Change type | Example | Common handling |
| --- | --- | --- |
| Internal, contract unchanged | Swap algorithms, ORM, or SDK behind adapter | Run internal tests and contract tests |
| Compatible addition | Add optional response field or new operation | Verify older consumers can ignore new elements |
| Potentially breaking change | Rename required field, remove endpoint, or alter status meaning | New version, transition period, and migration plan |
| Semantic change | `APPROVED` shifts from "authorized" to "settled" | Treat as contract change; assess and update consumers |

A purely additive field change can still break consumers if schemas run in closed mode or generated clients reject unknown fields. Similarly, keeping the return type identical while changing status semantics can cause serious business bugs. Compatibility evaluation must consider both structure and semantics.

A contract change process can include:

1. Identify consumers and the interface owner.
2. Document the rationale, structural changes, and semantic changes.
3. Assess impact on known consumers and running versions.
4. Add contract tests on both provider and consumer sides.
5. If a breaking change is necessary, run a transition phase giving consumers time to migrate.
6. Monitor usage of old versions before ending support.

Not every internal API requires major version numbers. For modules deployed together within one application, a contract change can be updated synchronously within the same build. What matters is understanding consumer scope and coordinating changes deliberately.

## 8. Testing at Public Boundaries

A public interface is where components make agreements with each other, making it the right place to test. Tests can be organized around three goals:

**Consumer tests:** verify the consuming component calls the contract properly and reacts properly to defined outcomes. Fakes or stubs can simulate success, pending, rejection, and error states.

**Contract tests:** verify implementations fulfill the contract in signature, schema, and semantics. A single contract test suite can run against multiple adapters to ensure consistent behavior.

**Integration tests:** verify adapters communicate properly with real SDKs, databases, APIs, or brokers in appropriate test environments.

For example, the same contract test suite can run across implementations:

~~~java
static Stream<PaymentPort> paymentAdapters() {
    return Stream.of(
            new FakePaymentAdapter(),
            new StripePaymentAdapter(testStripeClient()),
            new BankPaymentAdapter(testBankClient())
    );
}

@ParameterizedTest
@MethodSource("paymentAdapters")
void approvedPaymentReturnsAValidTransaction(PaymentPort port) {
    PaymentResult result = port.charge(
            Money.of(100_000),
            PaymentRequestId.random()
    );

    assertEquals(PaymentStatus.APPROVED, result.status());
    assertNotNull(result.transactionId());
}
~~~

This is a skeleton example: each adapter must be configured in an appropriate test environment, and test fixtures must ensure an approved outcome. In practice, contract tests also need to cover pending states, rejections, errors, idempotency, and boundary conditions of the contract.

A fake only verifies behaviors it was programmed to simulate; it does not prove a real API satisfies the contract. Therefore, consumer unit tests do not replace adapter contract and integration tests.

## 9. Signs an Interface Is Placed at the Wrong Boundary

Signs that a public API exposes too many details or fails to reflect responsibilities:

- Consumers must import internal packages or the providing module's SDK.
- A database table change forces multiple modules to update queries or mappings.
- APIs return objects containing many fields consumers are not permitted to use.
- An interface has many methods belonging to different policies, forcing every implementation to support unrelated capabilities.
- Consumers must call multiple operations in an undocumented sequence to achieve valid results.
- Multiple consumers duplicate the same translation or provider-status interpretation logic.
- Trivial internal changes routinely force updates across many consumers.

When seeing these signs, ask whether the boundary sits between the right responsibilities. You may need to narrow the interface, change public data types, move an adapter into the right module, or redefine policy ownership. Avoid adding intermediary layers merely to disguise a concrete class name; an intermediary layer only adds value when it establishes a genuine contract and autonomy.

## 10. Process for Designing an Interface at a Boundary

Apply this sequence when creating or refactoring a boundary:

1. **Identify consumer and provider.** Who requires the capability, and who owns the data and policies?
2. **Express the need in domain language.** Describe the action or query the consumer needs without starting from an SDK API.
3. **Select the minimal sufficient contract.** Define methods, data types, outcomes, errors, and critical conditions.
4. **Keep implementation details behind adapters.** Translate infrastructure data types and errors at the boundary.
5. **Wire from the outside.** Use constructor injection or a composition root to choose implementations.
6. **Test the contract.** Verify the consumer and run the same contract test suite across implementations.
7. **Manage changes.** Document ownership, consumers, compatibility policies, and migration paths when needed.

Before making a class or interface public, ask yourself:

- Do external components actually need to use it?
- Does it express a meaningful responsibility or merely mirror internal structure?
- Can consumers understand and use it without knowing implementation details?
- Do its data types and errors belong to a stable contract?
- Can implementations be swapped while preserving the behavior consumers expect?
- Does making it public create unnecessary maintenance commitments?

## 11. Conclusion

Placing public interfaces at meaningful boundaries clarifies ownership and limits shared knowledge between components. Interfaces should reflect consumer needs, use appropriate domain language, expose only the necessary data types and semantics, and keep SDKs, ORMs, internal schemas, and algorithms behind adapters.

Combining encapsulation, Dependency Inversion, Dependency Injection, and contract testing helps components change more independently. Expose exactly what is needed for collaboration, keep the rest internal, and treat every public API as a contract to be designed, tested, and managed throughout the system's lifecycle.
