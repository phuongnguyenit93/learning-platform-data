# Balancing Contract Stability with Specific Expressiveness

A good collaboration contract must be stable enough for consumers to rely on long term, while remaining clear enough to express the real needs of each context. If a contract changes for every individual request, each consumer can force other components to upgrade and coordinate releases. If a contract is over-generalized to serve every case, it can turn into a bloated API with many optional fields, control flags, and implicit rules that are hard to understand.

This is a central trade-off in loosely coupled design. The goal is neither to create a single contract for every need nor to create a separate interface for every minor case. You need to identify the semantics that are genuinely shared, keep that part stable, and express differences through extension points, capability interfaces, adapters, or specialized contracts with clear ownership.

This lesson guides you on how to distinguish stable parts from volatile parts, choose the right level of abstraction, manage versions and compatibility, and avoid the two extremes: generic yet vague APIs and overly specific APIs that create tight dependencies.

## 1. What Does a Stable Contract Mean?

A contract is what two components agree on when collaborating. It can include:

- API or interface signatures.
- Data structures, schemas, and message formats.
- Semantics of fields and outcomes.
- Rules for errors, timeouts, retries, and idempotency.
- Data invariants and preconditions/postconditions.
- Ordering or atomicity of side effects.
- Compatibility commitments and support lifecycle.

A stable contract does not mean it never changes. It means changes are controlled, justified, planned, and do not surprise consumers. Consumers can evolve independently because they know precisely what is guaranteed and what may change.

For example, `PaymentPort` might commit to:

- Accepting a payment request containing an order identifier, amount, and idempotency key.
- Returning clearly categorized outcomes: approved, declined, or indeterminate state.
- Not interpreting a timeout as a definite transaction failure.
- Ensuring the same idempotency key does not create unintended multiple charges.

These guarantees are meaningful to every consumer of the payment capability. Specific details such as installments, tokenization, or recurring billing may not be shared needs across all consumers.

## 2. Distinguishing Shared Core from Specific Needs

Before designing an interface or schema, list the consumers and why they need the contract. Then classify each requirement:

| Requirement type | Characteristics | Design direction |
| --- | --- | --- |
| Shared semantics needed by many consumers | Stable and interpreted the same way | Include in the core contract |
| Implementation differences | Consumer does not need to know | Keep behind an adapter |
| Capability needed by only some consumers | Has distinct meaning, not universal | Extension contract or specialized port |
| Business rules of a single bounded context | Has local owner and semantics | Keep in its own model/domain |
| Technical adapter options | Not a consumer decision | Adapter configuration |
| Cases with unclear semantics | Easily turns into vague optional flags | Clarify before adding to the contract |

For instance, many services need to request a payment and receive an outcome. Only some flows need to split the amount into installments. You should not add fields like `installmentCount`, `firstPaymentDate`, `financingPlan`, and `creditScore` to every `PaymentRequest` if those fields have no meaning for standard payments.

Keep the core contract focused on shared capabilities. Express installment needs through a separate capability that can be tested and managed independently.

## 3. Start from Consumers and Usage Contexts

A contract only makes sense when you know who uses it and for what purpose. The same term like `Customer`, `Order`, or `Payment` can carry different meanings across bounded contexts.

For example:

- Checkout needs to know the buyer, the amount payable, and the payment outcome.
- Risk needs to know risk signals and the decision to allow or reject.
- Accounting needs to know journal entries, accounts, and recognition timing.
- Refund needs to know the original payment, refund amount, and refund status.

If a giant `PaymentContext` holds all fields from all four flows, every change in Accounting can force Checkout to update its dependency even though it never uses that information.

A better approach:

1. Identify the consumer and the decision the consumer needs to make.
2. Identify the minimal data with clear semantics needed to make that decision.
3. Identify the invariants of the contract.
4. Place specific data in a contract or model belonging to the appropriate bounded context.
5. Use adapters to translate between external models and internal models.

A consumer should depend on concepts it understands, not on an aggregated model simply because that model already exists.

## 4. Keep the Core Contract Small Yet Semantically Complete

A stable interface usually has few operations, but each operation must convey enough meaning so consumers do not have to guess.

For example:

~~~java
public interface PaymentPort {
    PaymentOutcome charge(PaymentRequest request);
}

public record PaymentRequest(
        OrderId orderId,
        Money amount,
        IdempotencyKey idempotencyKey
) {}

public sealed interface PaymentOutcome
        permits PaymentAuthorized, PaymentCaptured,
                PaymentDeclined, PaymentPending, PaymentUnknown {}
~~~

The core contract states the payment request and the important outcome categories. It does not need to expose provider SDKs, HTTP responses, database entities, or internal adapter structures.

A small yet ambiguous contract is still problematic. For example, `boolean charge(...)` does not tell whether `false` means declined, timed out, or a technical error. The consumer could mishandle a case where the provider received the transaction but the response was lost.

Therefore, optimize for **few concepts with sufficient semantics**, rather than fewer lines of code or fewer parameters at any cost.

## 5. Extending via Capability Interfaces

When some consumers need specialized capabilities, you can define a separate interface for that capability. Standard consumers only depend on the core contract; specialized consumers additionally depend on the corresponding capability.

For example:

~~~java
public interface PaymentPort {
    PaymentOutcome charge(PaymentRequest request);
}

public interface InstallmentPaymentPort {
    InstallmentPlan createPlan(InstallmentRequest request);
}
~~~

Standard checkout only needs `PaymentPort`:

~~~java
public final class StandardCheckout {
    private final PaymentPort payments;

    public StandardCheckout(PaymentPort payments) {
        this.payments = payments;
    }
}
~~~

The installment flow depends on the specialized capability:

~~~java
public final class InstallmentCheckout {
    private final PaymentPort payments;
    private final InstallmentPaymentPort installments;

    public InstallmentCheckout(
            PaymentPort payments,
            InstallmentPaymentPort installments
    ) {
        this.payments = payments;
        this.installments = installments;
    }
}
~~~

Splitting capabilities prevents consumers from having to know unrelated methods. An adapter or provider can implement both interfaces if it genuinely supports both.

Do not create a new interface for every single method or every consumer if they share the same capability and change lifecycle. Split when there are differences in semantics, permissions, ownership, or supportability.

## 6. Extending via Strategy or Policy When Differences Are Rules

Not every specific need requires changing the service contract. If the difference is a swappable rule, use a strategy or policy:

~~~java
public interface ShippingEligibilityPolicy {
    EligibilityResult evaluate(ShippingRequest request);
}
~~~

Different bounded contexts or markets can provide appropriate policies:

~~~java
public final class DomesticShippingPolicy
        implements ShippingEligibilityPolicy {
    @Override
    public EligibilityResult evaluate(ShippingRequest request) {
        // Domestic shipping rules
        ...
    }
}
~~~

~~~java
public final class CrossBorderShippingPolicy
        implements ShippingEligibilityPolicy {
    @Override
    public EligibilityResult evaluate(ShippingRequest request) {
        // Cross-border shipping rules
        ...
    }
}
~~~

The application service depends on the policy interface. Specific rules reside in implementations with appropriate ownership. This keeps the core flow stable without turning a method into a collection of flags like `isDomestic`, `requiresCustoms`, `usePartnerRate`, and `specialHandling`.

Strategy fits when the difference is swappable behavior. If the difference is a new business concept with its own data and lifecycle, consider a specialized model or port instead of forcing it into a generic strategy.

## 7. Adapters Translate Between Common Contracts and Specific Models

An external system may provide very broad data or carry its own semantics. An adapter helps isolate those details:

~~~mermaid
flowchart LR
    U[Application use case]
    P[Stable port]
    A[Provider adapter]
    X[External provider API]
    U --> P
    P --> A
    A --> X
    A -. "Mapping / translation" .-> M[Internal model]
~~~

For example, a provider returns multiple statuses:

~~~java
enum ProviderPaymentStatus {
    ACCEPTED,
    CAPTURED,
    REJECTED,
    REVIEW,
    UNKNOWN_PROVIDER_STATE
}
~~~

The adapter maps provider statuses to internal semantics:

~~~java
PaymentOutcome map(ProviderPaymentResponse response) {
    return switch (response.status()) {
        case ACCEPTED ->
                new PaymentAuthorized(response.reference());
        case CAPTURED ->
                new PaymentCaptured(response.reference());
        case REJECTED ->
                new PaymentDeclined(response.reasonCode());
        case REVIEW ->
                new PaymentPending(response.reference());
        case UNKNOWN_PROVIDER_STATE ->
                new PaymentUnknown(response.reference());
    };
}
~~~

The example must match the provider's actual semantics. `ACCEPTED` is mapped to authorized, while `CAPTURED` means funds have been collected; `REVIEW` is still pending, and an unrecognized state should be preserved as unknown for handling or reconciliation. Do not merge statuses merely to keep the interface smaller if consumers need to distinguish them to make the right decision.

An adapter protects the core from provider data types and terminology, but must not lose important business information. If the core needs to distinguish an outcome, represent it explicitly in the internal contract.

## 8. When Should You Create a Specialized Contract?

A specialized contract may be justified when:

- Only one bounded context owns that concept.
- The consumer needs behavior or data that lacks shared semantics.
- The need has a different change lifecycle from the core contract.
- Access permissions or risk of the capability differ significantly.
- Adding it to the shared contract would create many optional fields or invalid states.
- Specific owners and consumers can be identified.

For example, `RefundPort` can be a separate contract instead of adding `refund()` to every payment interface if refunds have their own workflow, states, permissions, and semantics.

Conversely, do not create a separate interface solely because one consumer wants to rename a method or pass an extra technical parameter without semantic meaning. In that case, an adapter, method overload, or internal configuration can be used without changing the public contract.

## 9. Avoid Generic Contracts with Too Many Optional Fields

A generic API may look flexible:

~~~java
public record PaymentRequest(
        OrderId orderId,
        Money amount,
        boolean installment,
        Integer installmentCount,
        LocalDate firstDueDate,
        String financingPlan,
        String walletToken,
        String bankCode,
        String recurringSchedule,
        String merchantSpecificData
) {}
~~~

However, it creates many combinatorial states:

- `installment = false` yet `installmentCount` still has a value.
- `financingPlan` may be invalid alongside `walletToken`.
- `bankCode` is required by one provider but unused by another.
- `recurringSchedule` may carry different semantics across consumers.
- `merchantSpecificData` lacks an explicit schema or owner.

Consumers must understand implicit rules and validate field combinations. A change in the installment capability can affect every consumer of `PaymentRequest`.

You can separate the shared part from the specialized part:

~~~java
public record PaymentRequest(
        OrderId orderId,
        Money amount,
        IdempotencyKey idempotencyKey
) {}

public record InstallmentRequest(
        PaymentRequest payment,
        int installmentCount,
        LocalDate firstDueDate,
        FinancingPlanId planId
) {}
~~~

`InstallmentRequest` is only used by the installment capability. If a provider needs specific data, the adapter can hold internal configuration or use a provider-specific contract at the adapter boundary. Avoid turning `Map<String, Object>` into a dumping ground for unmanaged fields.

## 10. Do Not Generalize Just to Avoid Duplication

Two consumers may have similar code yet different reasons to change. If you merge them into one shared interface, a change in consumer A can impact consumer B.

For example, `CustomerAddress` in checkout and `CustomerAddress` in tax calculation may share some overlapping fields, yet:

- Checkout cares about the delivery address and delivery instructions.
- Tax calculation cares about jurisdiction, region codes, and rules determining tax nexus.

A single shared type with dozens of optional fields can conflate two models with different semantics. It can be split into:

~~~java
public record DeliveryAddress(
        String recipient,
        String street,
        String district,
        String postalCode
) {}

public record TaxLocation(
        CountryCode country,
        RegionCode region,
        PostalCode postalCode
) {}
~~~

If there is genuinely shared data, you can create small value objects like `PostalCode` or `CountryCode`. There is no need to create a generic `CustomerAddress` just to avoid repeating a few fields.

The principle is to share concepts when semantics are truly identical, not merely because names or data structures look alike.

## 11. Preserve Stability Through Versioning and Compatible Changes

When a contract needs to evolve, prefer changes that allow consumers to upgrade at their own pace:

- Add optional fields with clear default semantics.
- Add new endpoints or operations while retaining old ones.
- Deprecate old APIs before removing them.
- Use expand-contract for schemas.
- Run contract tests across critical consumers.
- Publish support timelines and migration guides.

Example of adding a new search method:

~~~java
public interface CustomerDirectory {
    Optional<CustomerSummary> findById(CustomerId id);

    default List<CustomerSummary> findByEmail(EmailAddress email) {
        throw new UnsupportedOperationException(
                "Email search is not supported"
        );
    }
}
~~~

This is only an illustrative example and not the default way to add capabilities. A default method throwing `UnsupportedOperationException` can mislead consumers into thinking every implementation supports it. If a capability is not guaranteed for all providers, a separate interface like `CustomerSearchByEmail` usually expresses it more accurately.

SemVer can help classify changes:

| Change | Typical version | What to verify |
| --- | --- | --- |
| Bug fix preserving the contract | PATCH | No unintended semantic changes |
| Adding a compatible capability | MINOR | Existing consumers continue working |
| Removing a method or incompatible semantic change | MAJOR | Migration and consumer impact |
| Adding an optional field | Usually MINOR | Serializers, defaults, and unknown fields |
| Changing an optional field to required | Potentially MAJOR | Consumers and legacy data |

Bumping a version does not automatically make a change safe. You must test source/binary compatibility, schema compatibility, and semantics as used by consumers.

## 12. Managing Extension Fields and Extension Points

Some contracts need room for future expansion. Extension points can be used, but clear limits must be set.

### Extension interface

When an independent capability is needed, consumers can depend on a specialized interface.

### Strategy registry

When behavior needs to be selected by type or key, a narrow registry can return the corresponding strategy. A registry should only manage one family of capabilities with unified semantics.

### Typed extension data

When an operation has extended data belonging to known variants, use concrete types instead of an arbitrary map:

~~~java
public sealed interface DeliveryPreference
        permits StandardDelivery, ScheduledDelivery {}

public record StandardDelivery() implements DeliveryPreference {}

public record ScheduledDelivery(
        LocalDate date,
        TimeWindow window
) implements DeliveryPreference {}
~~~

Consumers can handle the defined variants, and the compiler helps catch unhandled cases. If extensions come from external plugins and cannot be enumerated upfront, explicit schemas/versions/validation are required, with decoding kept in adapters.

### Arbitrary maps or metadata

An open map like `Map<String, Object>` is only appropriate at boundaries that genuinely need open metadata, such as headers or third-party-defined extensions. It requires namespacing, schemas, size limits, unknown-key rules, and validation. Do not use an open map as the primary domain model because the contract becomes non-discoverable by types.

## 13. Draw Boundaries by Reasons to Change

One way to check whether a contract is over-generalized is to see if its parts change for the same reason.

If `installmentCount` only changes when financial products change, while `idempotencyKey` changes with general payment processing rules, they likely belong to different capabilities.

Consider:

- Do consumers interpret the fields the same way?
- Do the parts share the same owner?
- Do the parts share the same pace of change and versioning policy?
- Does a change frequently force unrelated consumers to upgrade?
- Do some consumers only use a tiny portion of a large contract?
- Do optional fields create invalid combinations?

If parts have independent reasons to change, split them into separate capabilities or contracts. If they always change together and share the same semantics, keeping them together may be simpler.

## 14. Using Adapters to Protect Specific Consumer Needs

Consumers sometimes need a model that is easier to use than an external API. An adapter can translate a shared contract into an internal specialized model:

~~~java
public interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}

public record ShippingRequest(
        DeliveryAddress destination,
        List<Parcel> parcels
) {}
~~~

A scheduled delivery use case can hold scheduling data in its own model, convert it to the common request, and use a separate capability to reserve the schedule:

~~~java
public interface ScheduledDeliveryPort {
    ScheduleResult schedule(
            ShippingQuoteId quoteId,
            DeliverySchedule schedule
    );
}
~~~

The use case depends on two contracts because it genuinely needs two capabilities. Standard delivery consumers only need `ShippingQuotePort`. A provider adapter can implement `ScheduledDeliveryPort` when delivery scheduling is supported.

Do not put `DeliverySchedule` into every `ShippingRequest` if many consumers have no such concept. Nor should an adapter infer delivery dates from an arbitrary string. Specific data must be passed through a contract with clear types and semantics.

## 15. Evaluating the Costs of Both Design Extremes

| Option | Benefits | Costs/risks |
| --- | --- | --- |
| One generic contract for all consumers | Fewer interfaces, easy to share initially | Many optional fields, vague semantics, cascading changes |
| Separate interface for every case | Consumer gets an API tailored closely to its needs | Duplication, many versions, and many adapters to maintain |
| Core contract + capability extensions | Keeps shared core stable and separates specific needs | Requires accurate boundary definition and capability management |
| Consumer-specific adapter | Protects internal model and isolates providers | Adds mapping and requires mapping tests |
| Generic context object | Easy to pass data and dependencies | Can turn into a service locator or data bag |
| Business-typed requests | Clear semantics, compiler support | May require multiple types across different use cases |

No single option is optimal in every case. Compare change costs, operational costs, testability, and the number of affected consumers across multiple iterations rather than merely counting interfaces.

## 16. Decision Example: One API or Two Capabilities?

Suppose a shipping system has two requirements:

- Calculate standard shipping rates and delivery times.
- Book a specific delivery time slot and reserve capacity.

Option A: one generic interface:

~~~java
public interface ShippingService {
    ShippingResult execute(
            ShippingRequest request,
            boolean schedule,
            LocalDate date,
            TimeWindow window,
            boolean reserveSlot
    );
}
~~~

Consumers must know which parameter combinations are valid. The implementation may have many branches and invalid states such as `schedule = false` while still passing `date`/`window`.

Option B: two capabilities:

~~~java
public interface ShippingQuotePort {
    ShippingQuote quote(ShippingRequest request);
}

public interface DeliverySchedulingPort {
    ScheduleResult reserve(
            ShippingQuoteId quoteId,
            DeliverySchedule schedule
    );
}
~~~

Standard consumers only need `quote`. Consumers needing scheduling additionally depend on `DeliverySchedulingPort`. The contracts clearly express actions and data with distinct semantics.

Option B is usually better if quoting and scheduling have different owners, permissions, lifecycles, or semantics. If every quote must always be scheduled in the same operation and the two actions cannot be separated, a use case facade can coordinate both. The decision should rest on actual business needs, not method count.

## 17. Testing to Protect Both Shared and Specific Parts

When you have a core contract and extensions, test both:

- Core contract tests run against every supported implementation.
- Dedicated tests for specialized capabilities.
- Adapter tests verifying mapping between provider models and internal models.
- Consumer tests verifying that use cases depend only on the capabilities they need.
- Compatibility tests confirming existing consumers continue working when extensions are added.

For example, if `PaymentPort` has two adapters, the contract suite should run against both. If only one adapter supports `InstallmentPaymentPort`, installment capability tests run only on that adapter and its specialized consumers.

Do not assume a fake implementation fully represents a real provider. Contract tests allow sharing behavioral assertions; integration tests are still required to verify actual protocols, transactions, and error mappings.

## 18. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Putting every need into one interface | Bloated API and consumers depend on unused parts | Keep a core contract and split capabilities |
| Adding many optional fields | Invalid data combinations and hard-to-understand semantics | Typed requests per use case |
| Creating separate interfaces for every minor consumer | Duplication and higher maintenance cost | Share when semantics and reasons to change are truly common |
| Using arbitrary maps as domain models | No type checking, hard to discover and version | Use explicit types; confine maps to adapters |
| Adapters losing business distinctions | Consumers make wrong decisions | Preserve sufficient semantics in internal contracts |
| Merging statuses just to keep contracts small | Ambiguity among pending, declined, authorized, and captured | Represent outcomes according to real meaning |
| Using default methods to fake capability support | Consumers can call the API but fail at runtime | Separate capability interfaces or explicit capability discovery |
| Sharing DTOs across bounded contexts with different meanings | Changes in one team leak to another | Separate internal models and adapter mappings |
| Versioning without testing consumers | May preserve binary compatibility while breaking semantics | Contract, compatibility, and consumer tests |

## 19. Process for Designing or Modifying a Contract

When a consumer requests a new capability or specific expressiveness, follow these steps:

1. **Identify consumers.** Who needs this capability and what decision are they solving?
2. **Write the semantics.** Describe inputs, outputs, errors, side effects, and invariants in business language.
3. **Separate the shared part.** What is understood by all consumers and needs to stay stable?
4. **Identify differences.** Which parts belong to only one bounded context, provider, or capability?
5. **Choose the extension mechanism.** Capability interface, strategy, adapter, typed extension, or separate contract.
6. **Check cohesion.** Do fields and operations within a contract share the same reason to change?
7. **Assess consumer impact.** Does the change force consumers that do not use the capability to upgrade?
8. **Define compatibility.** To what extent must source, binary, schema, and semantic compatibility be guaranteed?
9. **Write contract tests.** Verify shared and specific behaviors across relevant implementations.
10. **Publish migration.** Version, deprecation, support window, and rollback plan.

Review checklist:

- Can the contract be interpreted clearly without reading the implementation?
- Does the core contract contain only genuinely shared semantics?
- Do specific needs have clear owners and consumers?
- Do any optional fields create invalid combinations?
- Can capability interfaces be used instead of control flags?
- Do adapters preserve sufficient business information during mapping?
- Are consumers forced to depend on unused extensions?
- Are versioning and deprecation policies clear?
- Do contract tests cover all supported implementations?
- Is there a migration path for existing consumers?

## 20. Conclusion

A stable contract must protect the shared semantics that many consumers rely on, while specific needs must be expressed at the right boundary with the right owner. A single generic contract containing every case creates vague APIs and drags unrelated consumers into the same change lifecycle. Too many separate interfaces increase duplication and management overhead.

Start from the consumer, identify shared semantics, keep the core contract small yet complete, and then extend through capability interfaces, strategies, adapters, or specialized contracts when there are independent reasons to change. Use versioning, contract tests, and controlled migrations so consumers can upgrade at their own pace. A good balance makes contracts both stable and expressive, reducing unnecessary coordination while keeping the design clear.
