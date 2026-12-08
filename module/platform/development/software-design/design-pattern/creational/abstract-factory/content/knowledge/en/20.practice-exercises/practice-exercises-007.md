# Building Another Application Scenario and Explaining the Choice Alongside Alternatives

## 1. Exercise Objectives

In the **Abstract Factory** module under *Creational Design Patterns*, the goal is not merely memorizing interface diagrams. Learners need to recognize a real-world problem with **multiple related object families**, design the system themselves, verify behavior, and defend their architectural choice against simpler alternatives.

This exercise uses a new scenario: **integrating multiple shipping carriers for a sales system**. Each carrier supplies a related suite of capabilities consisting of:

- **Calculating shipping fees** based on weight and destination.
- **Generating a shipping label** containing a tracking code in the carrier's format.
- **Looking up status** using a tracking code issued by that same carrier.

The system supports two hypothetical carriers: **Lotus Delivery** and **Falcon Parcel**. These are illustrative names, not real SDKs or commercial services. The operations in the Java code only construct data and simulate lookups; they **do not submit shipments or make network calls**.

After this lesson, you should be able to do four things:

1. Identify the **abstract products**, **concrete products**, **abstract factory**, **concrete factories**, and **client**.
2. Implement Java code so the same business flow works across multiple carriers without `if/else` carrier branches inside the client.
3. Write tests catching **family-mixing bugs**, invalid arguments, and broken workflows.
4. Explain **why Abstract Factory was chosen**, and when to prefer **Strategy**, **Factory Method**, a simple factory, **Bridge**, or plain **dependency injection**.

## 2. Problem Statement and Mandatory Rules

A shipment has the following fields:

| Field | Meaning | Rule |
| --- | --- | --- |
| `orderId` | Order ID | Not `null` or blank |
| `weightGrams` | Weight in grams | Integer greater than 0 |
| `destination` | Internal destination code | Not `null` or blank |

Flow for processing one shipment:

1. Receive the shipment.
2. Ask the **pricing client** to compute a quote.
3. Use the quote to create a shipping label via the **label client**.
4. Use the label to look up initial status via the **tracking client**.
5. Return a `ShippingReceipt` containing the quote, label, and tracking status.

In this example, every result from a single processing run must carry **the same carrier code**. Both carriers have distinct illustrative rules:

| Attribute | Lotus Delivery | Falcon Parcel |
| --- | --- | --- |
| Carrier code | `LOTUS` | `FALCON` |
| Simulated fee | `15_000 + 12 × weightGrams` VND | `22_000 + 9 × weightGrams` VND |
| Tracking code prefix | `LT-` | `FC-` |
| Shipping label | Starts with `LOTUS`, fields separated by vertical bars | Starts with `FALCON`, fields separated by vertical bars |
| Initial status | `CREATED` | `CREATED` |

**Fee formulas are purely for the exercise.** Real systems also involve package dimensions, addresses, service zones, surcharges, taxes, quote expiration times, and carrier terms.

### Scope Boundaries

We design **one compatible adapter suite per carrier**. Label generation here only creates simulated data without registering a waybill with an external system. `TrackingClient` returns a simulated status to keep the example self-contained, making no claims about real delivery statuses. Do not assume quoting, waybill registration, and tracking lookups can be merged into an atomic transaction when integrating real APIs.

## 3. Starting from an Inflexible Design

An initial approach lets the client pick the carrier at each step:

```java
// Counter-example; these classes are purely illustrative.
Quote quote;
if ("lotus".equals(carrier)) {
    quote = new LotusPricingClient().quote(shipment);
} else {
    quote = new FalconPricingClient().quote(shipment);
}

Label label;
if ("lotus".equals(carrier)) {
    label = new LotusLabelClient().createLabel(shipment, quote);
} else {
    label = new FalconLabelClient().createLabel(shipment, quote);
}

// Other clients might pick TrackingClient separately yet again.
```

With this design, `ShippingService` both executes business logic and knows concrete class names. When a new carrier is added, multiple branches must be updated. If one branch is missed, a Lotus quote could be passed into the Falcon label generator.

The question to answer before writing code is:

> Are we only swapping a single fee-calculation algorithm, or are we swapping **an entire suite of pricing, labeling, and tracking together** per carrier?

Here, each carrier provides **three related product types** and a consistency invariant. That establishes a strong case for considering Abstract Factory.

## 4. Designing a Product Family

Define carrier-neutral application types:

- `PricingClient`: `Quote quote(Shipment shipment)`.
- `LabelClient`: `Label createLabel(Shipment shipment, Quote quote)`.
- `TrackingClient`: `TrackingInfo lookup(Label label)`.
- `ShippingFactory`: creates all three clients above and exposes the carrier code.
- `ShippingService`: receives `ShippingFactory` via its constructor and runs the workflow.

Data types like `Shipment`, `Quote`, `Label`, and `TrackingInfo` are simply **shared business result types**. They do not need to inherit or implement carrier-specific SDKs.

```mermaid
classDiagram
    class ShippingFactory {
        <<interface>>
        +carrier() String
        +createPricing() PricingClient
        +createLabeling() LabelClient
        +createTracking() TrackingClient
    }
    class LotusShippingFactory
    class FalconShippingFactory
    class PricingClient {
        <<interface>>
        +quote(shipment) Quote
    }
    class LabelClient {
        <<interface>>
        +createLabel(shipment, quote) Label
    }
    class TrackingClient {
        <<interface>>
        +lookup(label) TrackingInfo
    }
    class ShippingService {
        -pricing PricingClient
        -labeling LabelClient
        -tracking TrackingClient
        +prepare(shipment) ShippingReceipt
    }

    ShippingFactory <|.. LotusShippingFactory
    ShippingFactory <|.. FalconShippingFactory
    ShippingFactory ..> PricingClient : creates
    ShippingFactory ..> LabelClient : creates
    ShippingFactory ..> TrackingClient : creates
    ShippingService --> ShippingFactory : constructor
    ShippingService --> PricingClient
    ShippingService --> LabelClient
    ShippingService --> TrackingClient
```

A `LotusShippingFactory` must create a **complete Lotus suite**, and `FalconShippingFactory` must create a **complete Falcon suite**. The client never needs to know the constructors of the three concrete products.

### Invariant to Protect

Suppose `Quote.carrier()` is `LOTUS`. The `LabelClient` used in the next step must belong to the compatible family, and `Label.carrier()` must also be `LOTUS`. Likewise, when looking up a code prefixed with `LT-`, Lotus's tracking client accepts it. Checking shared values in code catches mismatches early, though **it does not replace testing adapters against real APIs**.

## 5. Java 17 Reference Solution

This is a sample solution to compare **after you have attempted designing it yourself**. Create `ShippingFactoryPractice.java`. The code uses nested types to run standalone and contain example scope; in real projects, interfaces and adapters typically reside in separate packages.

```java
import java.util.Locale;
import java.util.Objects;

public final class ShippingFactoryPractice {
    private ShippingFactoryPractice() {}

    // ===== Carrier-independent business data =====

    record Shipment(String orderId, int weightGrams, String destination) {
        Shipment {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException("Invalid orderId");
            }
            if (weightGrams <= 0) {
                throw new IllegalArgumentException(
                    "weightGrams must be greater than 0");
            }
            if (destination == null || destination.isBlank()) {
                throw new IllegalArgumentException("Invalid destination");
            }
        }
    }

    record Quote(String carrier, long feeVnd) {}
    record Label(String carrier, String trackingCode, String body) {}
    record TrackingInfo(String carrier, String trackingCode, String status) {}
    record ShippingReceipt(Quote quote, Label label, TrackingInfo tracking) {}

    // ===== Abstract products =====

    interface PricingClient {
        Quote quote(Shipment shipment);
    }

    interface LabelClient {
        Label createLabel(Shipment shipment, Quote quote);
    }

    interface TrackingClient {
        TrackingInfo lookup(Label label);
    }

    // ===== Abstract Factory =====

    interface ShippingFactory {
        String carrier();
        PricingClient createPricing();
        LabelClient createLabeling();
        TrackingClient createTracking();
    }

    // ===== LOTUS Family =====

    static final class LotusPricingClient implements PricingClient {
        @Override
        public Quote quote(Shipment shipment) {
            return new Quote(
                "LOTUS",
                15_000L + 12L * shipment.weightGrams()
            );
        }
    }

    static final class LotusLabelClient implements LabelClient {
        @Override
        public Label createLabel(Shipment shipment, Quote quote) {
            if (!"LOTUS".equals(quote.carrier())) {
                throw new IllegalArgumentException(
                    "Lotus does not accept quotes from another carrier"
                );
            }
            String trackingCode = "LT-" + shipment.orderId();
            String body = "LOTUS | " + shipment.orderId()
                + " | " + shipment.destination()
                + " | " + shipment.weightGrams() + "g";
            return new Label("LOTUS", trackingCode, body);
        }
    }

    static final class LotusTrackingClient implements TrackingClient {
        @Override
        public TrackingInfo lookup(Label label) {
            if (!"LOTUS".equals(label.carrier())
                    || !label.trackingCode().startsWith("LT-")) {
                throw new IllegalArgumentException(
                    "Tracking code does not belong to Lotus"
                );
            }
            return new TrackingInfo(
                "LOTUS", label.trackingCode(), "CREATED");
        }
    }

    static final class LotusShippingFactory implements ShippingFactory {
        @Override
        public String carrier() {
            return "LOTUS";
        }

        @Override
        public PricingClient createPricing() {
            return new LotusPricingClient();
        }

        @Override
        public LabelClient createLabeling() {
            return new LotusLabelClient();
        }

        @Override
        public TrackingClient createTracking() {
            return new LotusTrackingClient();
        }
    }

    // ===== FALCON Family =====

    static final class FalconPricingClient implements PricingClient {
        @Override
        public Quote quote(Shipment shipment) {
            return new Quote(
                "FALCON",
                22_000L + 9L * shipment.weightGrams()
            );
        }
    }

    static final class FalconLabelClient implements LabelClient {
        @Override
        public Label createLabel(Shipment shipment, Quote quote) {
            if (!"FALCON".equals(quote.carrier())) {
                throw new IllegalArgumentException(
                    "Falcon does not accept quotes from another carrier"
                );
            }
            String trackingCode = "FC-" + shipment.orderId();
            String body = "FALCON | " + shipment.orderId()
                + " | " + shipment.destination()
                + " | " + shipment.weightGrams() + "g";
            return new Label("FALCON", trackingCode, body);
        }
    }

    static final class FalconTrackingClient implements TrackingClient {
        @Override
        public TrackingInfo lookup(Label label) {
            if (!"FALCON".equals(label.carrier())
                    || !label.trackingCode().startsWith("FC-")) {
                throw new IllegalArgumentException(
                    "Tracking code does not belong to Falcon"
                );
            }
            return new TrackingInfo(
                "FALCON", label.trackingCode(), "CREATED");
        }
    }

    static final class FalconShippingFactory implements ShippingFactory {
        @Override
        public String carrier() {
            return "FALCON";
        }

        @Override
        public PricingClient createPricing() {
            return new FalconPricingClient();
        }

        @Override
        public LabelClient createLabeling() {
            return new FalconLabelClient();
        }

        @Override
        public TrackingClient createTracking() {
            return new FalconTrackingClient();
        }
    }

    // ===== Client consuming the product suite =====

    static final class ShippingService {
        private final String carrier;
        private final PricingClient pricing;
        private final LabelClient labeling;
        private final TrackingClient tracking;

        ShippingService(ShippingFactory factory) {
            Objects.requireNonNull(factory, "factory");
            this.carrier = Objects.requireNonNull(
                factory.carrier(), "carrier");
            this.pricing = Objects.requireNonNull(
                factory.createPricing(), "pricing");
            this.labeling = Objects.requireNonNull(
                factory.createLabeling(), "labeling");
            this.tracking = Objects.requireNonNull(
                factory.createTracking(), "tracking");
        }

        ShippingReceipt prepare(Shipment shipment) {
            Objects.requireNonNull(shipment, "shipment");

            Quote quote = Objects.requireNonNull(
                pricing.quote(shipment), "quote");
            if (!carrier.equals(quote.carrier())) {
                throw new IllegalStateException(
                    "Quote does not belong to selected carrier");
            }

            Label label = Objects.requireNonNull(
                labeling.createLabel(shipment, quote), "label");
            if (!carrier.equals(label.carrier())) {
                throw new IllegalStateException(
                    "Label does not belong to selected carrier");
            }

            TrackingInfo status = Objects.requireNonNull(
                tracking.lookup(label), "tracking");
            if (!carrier.equals(status.carrier())
                    || !label.trackingCode().equals(
                        status.trackingCode())) {
                throw new IllegalStateException(
                    "Tracking info does not match shipping label");
            }

            return new ShippingReceipt(quote, label, status);
        }
    }

    // ===== Initialization point: select one factory =====

    enum Carrier {
        LOTUS, FALCON;

        static Carrier parse(String raw) {
            if (raw == null || raw.isBlank()) {
                throw new IllegalArgumentException(
                    "carrier must be lotus or falcon");
            }
            return switch (raw.strip().toLowerCase(Locale.ROOT)) {
                case "lotus" -> LOTUS;
                case "falcon" -> FALCON;
                default -> throw new IllegalArgumentException(
                    "Unsupported carrier: " + raw);
            };
        }
    }

    static ShippingFactory selectFactory(Carrier carrier) {
        return switch (Objects.requireNonNull(carrier, "carrier")) {
            case LOTUS -> new LotusShippingFactory();
            case FALCON -> new FalconShippingFactory();
        };
    }

    public static void main(String[] args) {
        if (args.length > 1) {
            throw new IllegalArgumentException(
                "Usage: java ShippingFactoryPractice [lotus|falcon]");
        }

        Carrier carrier = args.length == 0
            ? Carrier.LOTUS : Carrier.parse(args[0]);

        ShippingService service = new ShippingService(
            selectFactory(carrier));

        ShippingReceipt receipt = service.prepare(
            new Shipment("ORDER-105", 1_250, "HN"));

        System.out.println("Carrier: " + receipt.quote().carrier());
        System.out.println(
            "Fee: " + receipt.quote().feeVnd() + " VND");
        System.out.println("Label: " + receipt.label().body());
        System.out.println(
            "Tracking: " + receipt.tracking().trackingCode()
                + " (" + receipt.tracking().status() + ")");
    }
}
```

### Trial Run

Compile with JDK 17 or newer:

```bash
javac -encoding UTF-8 ShippingFactoryPractice.java
java ShippingFactoryPractice lotus
```

Expected output:

```text
Carrier: LOTUS
Fee: 30000 VND
Label: LOTUS | ORDER-105 | HN | 1250g
Tracking: LT-ORDER-105 (CREATED)
```

Switch to Falcon:

```bash
java ShippingFactoryPractice falcon
```

```text
Carrier: FALCON
Fee: 33250 VND
Label: FALCON | ORDER-105 | HN | 1250g
Tracking: FC-ORDER-105 (CREATED)
```

With `java ShippingFactoryPractice unknown`, the program throws `IllegalArgumentException` for an unsupported carrier. **Do not silently fall back to a default to mask an invalid user-supplied value.** The `LOTUS` default applies only when no CLI argument is provided.

### Abstract Factory Concepts Demonstrated in Code

| Role | In This Example |
| --- | --- |
| Abstract factory | `ShippingFactory` |
| Concrete factories | `LotusShippingFactory`, `FalconShippingFactory` |
| Abstract products | `PricingClient`, `LabelClient`, `TrackingClient` |
| Concrete products | Six `Lotus*Client` and `Falcon*Client` classes |
| Client | `ShippingService` |
| Composition root | `main()` calling `selectFactory(Carrier)` |
| Business output | `ShippingReceipt` comprising `Quote`, `Label`, `TrackingInfo` |

Try searching `ShippingService` for `LotusPricingClient` or `FalconTrackingClient`: **neither appears**. The client uses abstractions only, while concrete product names appear solely in class definitions and concrete factories.

In the sample program, `ShippingService` checks carrier codes in results to **detect contract mismatches at runtime**. In real systems, also check version, region, account, permissions, and tracking-code compatibility; an identical `carrier` string alone does not guarantee external services belong to the same configuration.

## 6. Testing Shared Behavior and Family Consistency

Even with two factories, `ShippingService`'s business flow must remain unchanged. You can use **JUnit Jupiter 5** with `@ParameterizedTest` and `@MethodSource` to execute the same contract test across multiple concrete factories.

The example below goes in `ShippingFactoryPracticeTest.java` in the **same package** as `ShippingFactoryPractice`. The project requires the JUnit Jupiter dependency and an appropriate test runner. This is reference code for learners to implement, not something required to run during material authoring.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

class ShippingFactoryPracticeTest {

    static Stream<Arguments> factories() {
        return Stream.of(
            Arguments.of(
                "LOTUS",
                (Supplier<ShippingFactoryPractice.ShippingFactory>)
                    ShippingFactoryPractice.LotusShippingFactory::new,
                "LT-"
            ),
            Arguments.of(
                "FALCON",
                (Supplier<ShippingFactoryPractice.ShippingFactory>)
                    ShippingFactoryPractice.FalconShippingFactory::new,
                "FC-"
            )
        );
    }

    @ParameterizedTest(name = "{0}: shared business contract")
    @MethodSource("factories")
    void worksWithEveryFactory(
            String expectedCarrier,
            Supplier<ShippingFactoryPractice.ShippingFactory> supplier,
            String expectedPrefix) {

        var shipment = new ShippingFactoryPractice.Shipment(
            "ORDER-105", 1_250, "HN");
        var receipt = new ShippingFactoryPractice.ShippingService(
            supplier.get()).prepare(shipment);

        assertAll(
            () -> assertEquals(
                expectedCarrier, receipt.quote().carrier()),
            () -> assertTrue(receipt.quote().feeVnd() > 0),
            () -> assertEquals(
                expectedCarrier, receipt.label().carrier()),
            () -> assertTrue(
                receipt.label().trackingCode().startsWith(
                    expectedPrefix)),
            () -> assertEquals(
                expectedCarrier, receipt.tracking().carrier()),
            () -> assertEquals(
                receipt.label().trackingCode(),
                receipt.tracking().trackingCode()),
            () -> assertEquals(
                "CREATED", receipt.tracking().status())
        );
    }

    @Test
    void rejectsCrossCarrierQuote() {
        var shipment = new ShippingFactoryPractice.Shipment(
            "ORDER-105", 1_250, "HN");
        var quoteFromFalcon =
            new ShippingFactoryPractice.Quote("FALCON", 33_250);

        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingFactoryPractice.LotusLabelClient()
                .createLabel(shipment, quoteFromFalcon)
        );
    }

    @Test
    void rejectsUnknownCarrierAndInvalidShipment() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ShippingFactoryPractice.Carrier.parse("unknown")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new ShippingFactoryPractice.Shipment(
                "ORDER-105", 0, "HN")
        );
    }
}
```

With two factories in the parameter source, `worksWithEveryFactory` runs **twice**, alongside two independent `@Test` methods. Each run uses a `Supplier` to instantiate a fresh factory, avoiding unexpected shared state.

### Cases to Expand Testing

| Scenario | Expectation |
| --- | --- |
| Lotus creates all three products | All carry outputs compatible with `LOTUS` |
| Falcon creates all three products | All carry outputs compatible with `FALCON` |
| Lotus quote passed to Falcon label client | Rejected before creating label |
| Falcon label passed to Lotus tracker | Rejected because families differ |
| Empty `orderId` or `destination` | `IllegalArgumentException` |
| Zero or negative `weightGrams` | `IllegalArgumentException` |
| Non-existent carrier argument | Clear error, no fallback to Lotus |
| Add a third carrier | Shared behavior tests re-run for the new factory |
| Client receives factory returning `null` product | Fail-fast upon client construction |
| Network adapter fails in real application | Dedicated error/retry/cleanup policy, not misreported as “unsupported carrier” |

Do not merely compare products' `getClass().getName()`: what matters is **behavior and output data per contract**. If two adapters produce valid contract outputs using different internal structures, the test suite should still allow substituting them.

## 7. Explaining the Choice: Why Does Abstract Factory Fit?

This is a required part of the exercise and can be written as a short design decision:

> We chose Abstract Factory because each shipping carrier provides **three related client types that must be configured compatibly**: pricing, labeling, and tracking. `ShippingService` needs to execute the same workflow for every carrier while depending only on interfaces, whereas concrete factories assemble the matching product family. When adding a carrier, we add three adapters and a new factory and update the selection point; no carrier branches are needed inside each business step.

Evaluate this choice along the following dimensions:

| Criterion | Benefit in Exercise | Cost to Accept |
| --- | --- | --- |
| Reduce concrete class coupling | Client does not know carrier SDKs or constructors | Extra interfaces and factory classes |
| Product consistency | One factory groups all three same-carrier clients | Concrete factories must still be implemented properly and tested |
| Extensibility by carrier | Adding a new carrier barely touches client code | Must add adapters, configuration, and selection entry |
| Testability / substitution | Can supply a fake factory | Contract tests must protect the entire product set |
| Clear responsibilities | Carrier selected at composition root | Must manage lifecycle of created clients |

A decisive factor: **the most frequent expected change is adding or swapping carriers**, while the three client types (`Pricing`, `Label`, `Tracking`) are relatively stable. If a project frequently introduces brand-new service types across all carriers, the factory interface can bloat, triggering edits across every concrete factory.

## 8. Alternatives and When to Choose Them

Having two carriers does not automatically mandate Abstract Factory. Compare against the actual problem and identify **what changes will be costly**.

### 8.1. Strategy When Varying Only One Behavior

Suppose the application only needs **fee calculation**; every carrier uses the same labeling and tracking process. In that case, you can pass a `PricingStrategy` directly:

```java
interface PricingStrategy {
    long calculateFee(int weightGrams);
}

final class LotusPricing implements PricingStrategy {
    @Override
    public long calculateFee(int weightGrams) {
        return 15_000L + 12L * weightGrams;
    }
}

final class FalconPricing implements PricingStrategy {
    @Override
    public long calculateFee(int weightGrams) {
        return 22_000L + 9L * weightGrams;
    }
}
```

Here only **one algorithm** varies, with no trio of products needing synchronized assembly. `PricingStrategy` is simple, readable, and sufficient. If later labeling and tracking also vary by carrier, re-evaluate assembling **a family of adapters**.

### 8.2. Factory Method or Simple Factory When There Is Only One Product Type

If a service only needs to create a `TrackingClient` from a carrier name, a centralized selection function may suffice:

```java
static TrackingClient createTracking(String carrier) {
    return switch (carrier) {
        case "lotus" -> new LotusTrackingClient();
        case "falcon" -> new FalconTrackingClient();
        default -> throw new IllegalArgumentException(carrier);
    };
}
```

This is an example **simple factory function**, not strictly the *Factory Method* pattern as defined by GoF. Formal Factory Method typically lets **subclasses decide which object type** to create via a factory method. Abstract Factory adds value when selection must produce **multiple related product types**.

### 8.3. Pure Constructor Injection When Configuration Is Simple

If the application supports only one carrier and dependencies are wired at startup, the client can accept them directly:

```java
ShippingService(
    PricingClient pricing,
    LabelClient labeling,
    TrackingClient tracking
) {
    // Store dependencies, check for null.
}
```

Creating `ShippingFactory` is unnecessary. However, when multiple families exist and multiple places need a same-carrier trio, wiring them individually requires the composition root to strictly guard compatibility. **Dependency injection is a mechanism for supplying dependencies**, while Abstract Factory **encapsulates creation rules for a product family**; the two can work together.

### 8.4. Bridge When Two Independent Axes of Variation Exist

Suppose the shipping process has **two flow types**, `RetailShipment` and `WholesaleShipment`, while the **execution provider** is Lotus or Falcon. If the system ends up with `RetailLotusShipment`, `RetailFalconShipment`, `WholesaleLotusShipment`, and `WholesaleFalconShipment`, consider **Bridge**:

- Abstraction: `ShipmentFlow` and retail/wholesale flow subtypes.
- Implementation: `ShippingProvider` with Lotus/Falcon implementations.
- Each flow holds a reference to a `ShippingProvider` to delegate operations.

Bridge focuses on **decoupling the abstraction/implementation dimensions** to avoid subclass combinations. Abstract Factory focuses on **creating a Pricing/Label/Tracking client set per provider**. In a large enough system, Bridge may use an implementation assembled via Abstract Factory; the two patterns are not mutually exclusive.

### Quick Decision Table

| Situation | Consider First |
| --- | --- |
| Differs only in one pricing formula | **Strategy** |
| Creates only one `TrackingClient` from config | **Simple factory**, or Factory Method if a creator hierarchy exists |
| Single carrier and stable dependencies | Direct **Constructor injection** |
| Business flow and provider axes evolve independently | **Bridge** |
| Multiple client types must stay consistent per carrier | **Abstract Factory** |
| Two flow axes + complex multi-family adapters | **Bridge combined with Abstract Factory** if design cost is justified |

## 9. Extension Scenarios for Self-Practice

### Requirement A — Add a Third Carrier

Add a hypothetical carrier **Cedar Express**:

- Carrier code `CEDAR`.
- Quote `18_000 + 10 × weightGrams`.
- Tracking code prefix `CD-`.
- Supports pricing, labeling, and tracking.

Which classes must be added? Must `ShippingService` be edited? Update `Carrier`, `selectFactory`, and the test parameter source. If you still find yourself editing branches in `ShippingService`, locate where the client is depending on concrete classes.

### Requirement B — One Carrier Lacks Tracking

Suppose Cedar lacks a tracking API. Choose **one reasoned policy**:

1. Disallow configuring Cedar if tracking is mandatory for the business.
2. Define distinct contracts for providers with and without tracking.
3. Permit a valid tracking adapter from another source, but only if tracking codes and access permissions are truly compatible.

**Do not silently instantiate `LotusTrackingClient` inside `CedarShippingFactory`** just to satisfy the interface: that invites family mixing and corrupted data. Revisit system invariants if tracking is optional.

### Requirement C — Switching Providers After Issuing a Waybill

If order `ORDER-105` already has a Lotus label, the system cannot simply switch the factory to Falcon and assume `LT-ORDER-105` can be looked up in Falcon. Design how to persist the **carrier alongside each waybill**, pick the matching tracking adapter on lookup, and plan data migration if carrier switching exists. Abstract Factory selects an adapter suite at creation time, **not data migration or tracking-code conversion**.

### Requirement D — Infrastructure Errors and Idempotency

In a real integration, label creation may have side effects, registering a waybill immediately with the carrier. If a call times out after the carrier already created the waybill, blind retries can create duplicate waybills. Describe:

- An idempotency key based on `orderId` or equivalent business key.
- How to store status, request ID, and label creation results.
- Policies distinguishing argument errors, business errors, and network errors.
- Retry, reconciliation, and uncertain-outcome handling mechanisms.

These concerns **are not solved merely by choosing Abstract Factory**. Additional design is required for side effects, reliability, and observability.

## 10. Completion Criteria and Self-Assessment Rubric

A strong submission should include Java code, a diagram or role summary, meaningful tests, and a **design decision explanation**. You can use the reference rubric below:

| Criterion | Max Score | Passing Indicator |
| --- | ---: | --- |
| Correctly identify product family and compatibility invariants | 20 | Three abstract products, two concrete factories, no carrier mixing |
| Decouple client from instantiation | 25 | `ShippingService` does not know concrete product constructors |
| Run same business flow across multiple carriers | 15 | Both Lotus and Falcon yield valid results per convention |
| Contract and error-branch testing | 20 | Parameterized tests, cross-carrier errors, invalid inputs, and null checks |
| Analyze choice and alternatives | 15 | Identifies when to use Strategy, simple factory, Bridge, DI |
| Readability, maintainability, and explaining limits | 5 | Clear names, readable code, does not claim simulation is real integration |
| **Total** | **100** | Based on concrete evidence in code and test results |

### Critical Thinking Questions Before Submission

1. If Cedar is added, must pricing, labeling, or tracking logic inside `ShippingService` be edited?
2. If `FalconShippingFactory` accidentally returns `LotusTrackingClient`, which test fails?
3. Why are `Quote`/`Label` shared business data while `*Client` types are products created by the factory?
4. Why does a centralized `switch` at the composition root not violate Abstract Factory?
5. If a project only swaps a pricing algorithm, why might Abstract Factory be over-engineered?
6. When a carrier lacks tracking, where should the contract change instead of returning an incompatible product?
7. Which errors should be handled at the business boundary versus inside a carrier adapter?

You can write answers beneath each question, tying them to specific lines of code, tests, or scenarios. This trains **evidence-based design justification**, rather than reciting pattern definitions.

---

**Remember:** Abstract Factory is worth choosing when an application needs to create **multiple product types belonging to the same family**, and clients should not know how each variant is assembled. In this exercise, the shipping carrier is the **family axis of variation**, while pricing, labeling, and tracking are the **product types**. Prefer simpler options when only one algorithm, one product type, or a rarely changing configuration exists; always explain the trade-offs and boundaries of your choice.
