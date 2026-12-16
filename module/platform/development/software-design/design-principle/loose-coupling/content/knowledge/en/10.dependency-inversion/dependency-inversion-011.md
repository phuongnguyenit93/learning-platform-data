# Avoiding Dependency Inversion Purely for Formal Compliance

The Dependency Inversion Principle (DIP) keeps business-policy modules less vulnerable to volatile technical details. Applying DIP, however, does not mean creating an interface for every class, inserting an adapter between every call, or routing every dependency through a dependency injection container. When an abstraction protects no change boundary, expresses no real need, and merely forwards calls, it can make the design harder to understand.

The goal of loose coupling is controlling dependencies that can cause cascading changes. Therefore, apply DIP where dependency direction genuinely poses risk: between business policy and implementation details, between modules with distinct ownership, or at boundaries requiring independent replacement and testing. A small, stable class belonging to the same module can be used directly without adding an interface.

After this lesson, you will be able to:

- Explain the purpose of DIP and distinguish the principle from mechanical interface creation.
- Recognize valueless abstractions and intermediate layers that merely forward calls.
- Evaluate volatility, ownership, substitutability, and cost of a boundary.
- Choose when ports, adapters, and dependency injection are warranted versus when direct implementation usage is fine.
- Refactor toward simplicity while still shielding business policies from volatile details.

## 1. What Problem Does DIP Solve?

In a directly coupled design, a high-level business module may reference concrete classes from a library, database, or vendor. When those details change, the business module may also need edits even though business rules have not changed.

For example, `CheckoutService` instantiates a payment vendor's client itself:

```java
final class CheckoutService {
    private final VendorPaymentClient client = new VendorPaymentClient();

    Receipt pay(Order order) {
        VendorPaymentResponse response = client.charge(order.total());
        return new Receipt(response.transactionReference());
    }
}
```

The business class knows the SDK name, how it is instantiated, and the vendor's response type. If the SDK changes or a test substitute is needed, `CheckoutService` must accommodate those details.

DIP proposes two core ideas:

- High-level modules containing policies should not depend directly on low-level modules containing details. Both should depend on appropriate abstractions.
- Abstractions should not depend on details; details should depend on abstractions.

A common structure lets the business module define a port expressing what it needs; an adapter on the infrastructure side implements the port and connects to the SDK. Changing SDKs may then require updating only the adapter.

```mermaid
flowchart LR
    UseCase[CheckoutService] --> Port[PaymentGateway]
    Adapter[VendorPaymentAdapter] -. implements .-> Port
    Adapter --> SDK[Vendor SDK]
```

DIP is about **dependency direction and abstraction ownership**. It does not mandate that every class get its own interface, every call pass through an adapter, or every object be created by a DI framework.

## 2. Interfaces Do Not Automatically Create Loose Coupling

Consider a class whose interface was added solely to mirror the implementation:

```java
interface InvoiceFormatter {
    String format(Invoice invoice);
}

final class DefaultInvoiceFormatter implements InvoiceFormatter {
    public String format(Invoice invoice) {
        return invoice.number() + " - " + invoice.total();
    }
}
```

If `InvoiceFormatter` and `DefaultInvoiceFormatter` always reside in the same module, change together, and have no need for substitution or separate testing, the interface may merely add another symbol. Readers must jump from interface to implementation just to understand simple behavior.

An interface is also unhelpful if it exposes every detail of the implementation:

```java
interface VendorPaymentClientFacade {
    VendorPaymentResponse createVendorCharge(
        VendorChargeRequest request
    );
}
```

Names, parameters, and return types remain tightly bound to the vendor. Callers still depend on the SDK model despite going through an interface.

An abstraction has value when it describes a capability or contract the consumer requires while hiding implementation decisions the consumer does not need to know. Merely adding the `interface` keyword does not guarantee that.

## 3. Example Not Requiring Dependency Inversion: Stable In-Module Tax Calculation

Suppose an application has a simple, pure tax calculation used within the same module:

```java
final class VatCalculator {
    Money calculate(Money netAmount, Rate rate) {
        return netAmount.multiply(rate);
    }
}

final class InvoiceService {
    private final VatCalculator vatCalculator = new VatCalculator();

    Invoice createInvoice(Order order, Rate vatRate) {
        Money tax = vatCalculator.calculate(order.netAmount(), vatRate);
        return Invoice.create(order, tax);
    }
}
```

If `VatCalculator` is stable internal logic that accesses no infrastructure and changes alongside invoicing policies, direct usage can be the simplest choice. Both `InvoiceService` and `VatCalculator` remain easy to unit test. There is no need to add `VatCalculationPort`, `DefaultVatCalculatorAdapter`, and a DI binding purely for formal compliance.

This does not mean tax rules can never change. If the system grows to support multiple tax policies by country, dynamic configuration, or product-specific rules changing independently, an abstraction boundary may become useful. The decision depends on real needs and actual change vectors.

## 4. Example Requiring Dependency Inversion: Exchange Rates from an External Service

Suppose `InvoiceService` needs exchange rates from an external vendor. This is a detail subject to change across vendors, protocols, authentication, timeouts, or caching policies. The business module needs only the capability to "fetch an exchange rate between two currencies at a point in time."

Define a port around business needs:

```java
interface ExchangeRateProvider {
    ExchangeRate rate(Currency base, Currency quote, Instant at);
}
```

The business module depends on the port:

```java
final class InvoiceService {
    private final ExchangeRateProvider rates;

    InvoiceService(ExchangeRateProvider rates) {
        this.rates = rates;
    }

    Invoice createInvoice(Order order, Currency invoiceCurrency) {
        ExchangeRate rate = rates.rate(
            order.currency(),
            invoiceCurrency,
            Instant.now()
        );
        Money converted = rate.convert(order.total());
        return Invoice.withTotal(order, converted);
    }
}
```

The infrastructure adapter translates the external API to the application contract:

```java
final class PartnerExchangeRateAdapter implements ExchangeRateProvider {
    private final PartnerRateClient client;

    PartnerExchangeRateAdapter(PartnerRateClient client) {
        this.client = client;
    }

    public ExchangeRate rate(Currency base, Currency quote, Instant at) {
        PartnerRateResponse response = client.fetchRate(
            base.code(), quote.code(), at
        );
        return new ExchangeRate(
            base,
            quote,
            response.value(),
            response.timestamp()
        );
    }
}
```

If the vendor changes, `InvoiceService` keeps using `ExchangeRateProvider`. A new adapter handles translating the vendor's API, data types, and errors. This boundary adds genuine value because it isolates a volatile external detail from invoicing policy.

## 5. When Does an Abstraction Actually Add Value?

Do not merely ask "does this class have an interface?". Ask whether the abstraction protects a specific decision or ownership boundary.

| Signal | Likelihood an Abstraction Is Warranted |
|---|---|
| Business module depends on SDK, ORM, or external API | High: integration details need isolation |
| Multiple valid implementations must be swappable | High: contract keeps callers independent of concrete implementations |
| Business policy needs testing without booting infrastructure | Potentially high: port enables semantically accurate fakes |
| Modules have independent ownership or change cadences | High: contracts control cross-module changes |
| Small, pure, stable class inside the same module | Low: direct calls usually suffice |
| Interface merely repeats implementation names and types | Low: abstraction hides no decisions |
| Only one implementation exists today | Insufficient alone to decide; evaluate volatility, boundaries, and testing |

Implementation count is not the sole criterion. A port with a single adapter can still be valuable if it keeps a business module independent of a volatile provider. Conversely, having multiple classes implement an interface does not automatically prove the interface is a good abstraction.

## 6. Is a Single Implementation a Sign of Bad Design?

No. An abstraction may have only one implementation yet still protect a vital boundary. For example, `PaymentGateway` might have only `StripePaymentAdapter` in production, yet the port keeps business modules free of the SDK and enables fake-based testing.

Conversely, adding an interface to a stable class solely because "a second implementation might exist someday" is usually insufficient justification. Every abstraction carries cost: extra types, wiring, documentation, mapping, and navigation hops when reading code.

Weigh current evidence:

- Are provider or implementation changes planned or backed by historical precedent?
- Is the business module referencing implementation-specific types or errors?
- Does testing require spinning up real infrastructure just to verify one rule?
- Can implementations be swapped without altering business semantics?

If no practical need exists yet, keep the direct implementation and introduce an abstraction when a real change boundary appears. Future refactoring should rest on clear contracts, not vague speculation.

## 7. Distinguishing DIP from Dependency Injection

DIP and Dependency Injection (DI) are related but not identical concepts:

| Concept | Role |
|---|---|
| Dependency Inversion Principle | Design principle governing dependency direction between policies and details |
| Dependency Injection | Technique for supplying dependencies from outside instead of objects creating/locating them |
| Composition root | Place wiring concrete implementations to abstractions |
| Adapter | Component translating between internal contracts and external APIs/SDKs |

You can apply DIP without a DI framework: instantiate adapters in bootstrap and pass them via constructors. You can also use a DI container while keeping a tightly coupled design if services accept concrete classes or call a global service locator.

```java
ExchangeRateProvider provider = new PartnerExchangeRateAdapter(client);
InvoiceService invoices = new InvoiceService(provider);
```

This is already constructor injection even without a framework. DI is the wiring mechanism; abstraction quality and dependency direction still require deliberate design.

## 8. Signs of Inverting Dependencies Purely for Formality

Common warning signs include:

- Every class gets a matching interface and a single implementation despite having no change boundary or distinct ownership.
- Interfaces repeat class signatures verbatim without expressing caller needs.
- Adapters call one method and return results unchanged without translating, protecting, or isolating anything.
- Multiple wrapper layers lengthen call chains without distinct responsibilities.
- DI container and binding configs become more complex than the business logic itself.
- Tests must mock numerous internal interfaces just to verify a simple operation.
- Contracts live inside infrastructure modules yet carry business module policies or language.
- A tiny rule change forces updating interfaces, adapters, DTOs, and bindings even though no external boundary changed.

These are signals to inspect, not rigid laws. A short adapter can still be essential if it bridges two independent models. A single-implementation interface can still make sense if it hides a volatile SDK.

## 9. Evaluating the Cost of Abstraction

Before adding an abstraction, weigh both benefits and costs:

| Dimension | Potential Benefit | Potential Cost |
|---|---|---|
| Swapping implementations | Callers stay unchanged when details change | Must maintain extra adapters or bindings |
| Testing | Enables boundary fakes/stubs | Fakes must preserve semantics; over-mocking makes tests brittle |
| Ownership | Contracts clarify who needs and who supplies | Requires aligning versioning and contract changes |
| Readability | Clear boundaries and responsibilities | Must navigate across interfaces, adapters, and configs |
| Data | Converts to stable models | Introduces DTOs, mappers, and copying overhead |
| Architecture | Isolates policies from infrastructure | Can create unnecessary indirection and boilerplate |

A good abstraction lowers total change and comprehension cost. A ceremonial abstraction merely shifts cost from one place to another.

## 10. Deciding by Change Boundaries

When considering adding or keeping an interface, walk through these steps:

1. **Identify high-level policy.** Which component holds business rules needing protection?
2. **Locate volatile details.** Is it an SDK, database, filesystem, message broker, framework, or multi-variant algorithm?
3. **Identify who owns the need.** Which module needs the capability and possesses the language to express the contract?
4. **Write a minimal contract.** Include only operations, data, outcomes, and errors the caller requires.
5. **Check whether the abstraction hides details.** If SDK types or storage structures remain visible, the boundary is incomplete.
6. **Assess costs.** Consider mappers, adapters, configuration, tests, and call-tracing difficulty.
7. **Pick how dependencies are supplied.** Use constructor injection or a composition root when instantiating implementations must be separated from usage.
8. **Verify through change or tests.** Swap a hypothetical implementation and confirm business policy stays untouched.

If you cannot identify an isolated change or a meaningful need being expressed, there is no clear reason to add an abstraction yet. Keep the design simple and revisit when real system needs emerge.

## 11. Example: Interface Every Class or Only Protected Boundaries?

An invoicing module has three components:

- `InvoiceNumberFormatter`: formats invoice numbers using a stable internal rule.
- `InvoiceTotalCalculator`: computes totals from invoice line items.
- `ExchangeRateProvider`: fetches exchange rates from an external system.

There is no need to create `InvoiceNumberFormatterPort` and `InvoiceTotalCalculatorPort` when the first two are pure, stable logic changing together with the invoicing module. They can remain internal classes called directly and tested independently.

`ExchangeRateProvider` has a different rationale: it hides an external API, may swap providers, carries network timeouts and failures, and needs fakes for business testing. This abstraction protects a real boundary.

```mermaid
flowchart TD
    Invoice[InvoiceService]
    Formatter[InvoiceNumberFormatter]
    Calculator[InvoiceTotalCalculator]
    Port[ExchangeRateProvider]
    Adapter[PartnerRateAdapter]
    External[External rate API]
    Invoice --> Formatter
    Invoice --> Calculator
    Invoice --> Port
    Adapter -. implements .-> Port
    Adapter --> External
```

A design can combine direct calls for stable internal details with DIP at external boundaries. This avoids applying a uniform rule to dependencies of fundamentally different natures.

## 12. Testing to Confirm an Abstraction Adds Value

Tests should prove that contracts decouple callers from implementations, not merely that interfaces exist.

| Test Type | What to Verify | Example |
|---|---|---|
| Policy unit test | Business rules work properly against the contract | `InvoiceService` computes amounts using a fake `ExchangeRateProvider` |
| Contract test | Adapters obey the shared contract | Adapter maps exchange rates, timestamps, and errors accurately |
| Integration test | Adapter works with real/sandbox SDK or API | Requests and responses match provider compatibility |
| Architecture test | Dependency direction is preserved | Application module does not import infrastructure packages |
| Swapping exercise | Callers need no edits when swapping compatible adapters | Swap `PartnerRateAdapter` with `BackupRateAdapter` in test config |

If `InvoiceService` unit tests still construct provider response types or mock deep inside an SDK, the abstraction is not independent enough. If tests only verify that `InvoiceService` calls a wrapper without checking business outcomes, the tests may be locking down structure rather than protecting behavior.

## 13. Questions to Ask Before Adding an Interface

Before introducing an interface or adapter, ask:

- Which module needs this capability, and can the contract be phrased in that module's language?
- Which details can change independently?
- Without an abstraction, what specific change would ripple to callers?
- Does the interface hide implementation data types, errors, and conventions?
- Are multiple implementations, fakes, or isolated tests genuinely needed?
- Is the cost of adding the abstraction smaller than the benefit of isolating change?
- Could a simple internal class or function parameter satisfy the need with less indirection?

If answers regarding boundaries and change remain vague, avoid adding extra classes merely because a project convention says "every service must have an interface." Conventions help consistency, but they cannot replace design judgment.

## Takeaways

DIP shields high-level policy from implementation details by pointing source code dependencies toward appropriate abstractions. It neither requires interfaces for every class nor equates to using a dependency injection framework. Introduce abstractions when they express consumer needs, protect a change boundary, support substitution, or enable independent testing. For small, stable internal logic sharing ownership, direct calls can be clearer. Evaluate both the benefits and costs of ports, adapters, DTOs, configuration, and indirection; validate by confirming implementations can swap without altering business policy.
