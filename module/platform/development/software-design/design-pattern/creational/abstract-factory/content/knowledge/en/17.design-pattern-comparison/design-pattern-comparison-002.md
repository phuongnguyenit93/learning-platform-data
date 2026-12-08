# Abstract Factory vs. Simple Factory When Selecting One Class from a Group

When a program has multiple classes implementing the same interface, we often need to **choose an appropriate class at runtime**. For example, a payment system has `AcmeChargeProcessor` and `NovaChargeProcessor`, while order processing only wants to work with `ChargeProcessor`. This situation is usually handled cleanly by **Simple Factory**.

**Abstract Factory** also allows swapping implementation classes, but targets a different problem: selecting **a family of multiple related product types** and creating objects belonging to that same family. If the system also needs a `RefundProcessor` from the exact provider used to charge the payment, we start having a reason to use Abstract Factory.

This lesson belongs to the **Design Pattern Comparison** chapter of the Abstract Factory module: the goal is to recognize when "selecting one class from a group" only needs Simple Factory, and when the requirement to select **an entire suite of compatible classes** makes Abstract Factory a better fit.

## 1. The Difference Starts with the Unit of Selection

| Criterion | Simple Factory | Abstract Factory |
| --- | --- | --- |
| Primary question | **Which implementation object should be created for one role?** | **Which entire product suite should be created for a family?** |
| Typical input | Type code, configuration, selection parameter | A concrete factory already selected for a family |
| Contract output | Usually **one product type** via a shared interface/abstract class | **Multiple product types** via their respective interfaces |
| Common structure | A creation class/function using `if`, `switch`, or a registry to pick a class | A factory interface and concrete factories implementing multiple creation methods |
| Relationship to guarantee | The chosen class satisfies the contract of **one** interface | Products from the same factory must be **compatible when working together** |
| Adding a new variant | Add an implementation class and update the selection point or registry | Add a concrete factory providing all required product types |
| Adding a new product type | Can use a separate factory if the role is independent | Usually requires adding a method to the abstract factory and updating **every** concrete factory |
| Complexity | Typically low, fewer classes | Higher, useful when managing relationships among multiple products |

**Terminology note:** *Simple Factory* is a common name for a technique that centralizes instantiation logic, not one of the 23 official GoF design patterns. *Factory Method* is a separate GoF pattern that leverages subclass overriding of a creation method. Do not conflate these three concepts just because they all contain the word "Factory".

## 2. When Selecting Only One Class: Simple Factory Is Enough

Suppose an application reads configuration `ACME` or `NOVA` and needs a charge-processing object. The processors share an interface:

```java
interface ChargeProcessor {
    PaymentReference charge(int amount);
}
```

At this point, **the client only asks for `ChargeProcessor`**. A simple factory takes the provider code and returns the appropriate implementation:

```java
final class SimpleChargeFactory {
    static ChargeProcessor create(Provider provider) {
        if (provider == null) {
            throw new IllegalArgumentException("Missing provider");
        }
        switch (provider) {
            case ACME: return new AcmeChargeProcessor();
            case NOVA: return new NovaChargeProcessor();
            default: throw new IllegalArgumentException("Unsupported: " + provider);
        }
    }
}
```

Order processing uses `ChargeProcessor` without needing to know whether `AcmeChargeProcessor` or `NovaChargeProcessor` was created:

```java
ChargeProcessor processor = SimpleChargeFactory.create(Provider.ACME);
PaymentReference reference = processor.charge(100);
```

<small>These are structural excerpts; section 4 provides a complete Java program with `Provider`, `PaymentReference`, and implementation classes.</small>

Simple Factory brings three practical benefits:

1. **Centralizes selection decisions** instead of letting many clients write their own `if`/`switch` statements to instantiate concrete classes.
2. **Hides concrete implementation class names** behind a stable interface; clients use the shared contract.
3. **Keeps design overhead proportional** when the requirement is simply to create one object kind with multiple variants.

Here, even though there are **two concrete classes**, there is still only **one abstract product type**, `ChargeProcessor`. Creating a `PaymentFactory` interface containing only `createChargeProcessor()` and adding multiple concrete factories could introduce extra structural layers without commensurate benefit.

## 3. When One Choice Governs Multiple Products: Switch to Abstract Factory

Suppose the system adds refund handling. Each provider has its own way of handling charges and refunds. A refund must go through the exact same system that created the charge transaction.

The matrix of product types and families looks like this:

| Product type ↓ / Family → | ACME | NOVA |
| --- | --- | --- |
| `ChargeProcessor` | `AcmeChargeProcessor` | `NovaChargeProcessor` |
| `RefundProcessor` | `AcmeRefundProcessor` | `NovaRefundProcessor` |

The key difference lies in the **columns**: the client needs to select **ACME as a bundle**, rather than making two independent choices for `ChargeProcessor` and `RefundProcessor`.

If two separate Simple Factory calls are used independently, a developer could accidentally write:

```java
ChargeProcessor charge = SimpleChargeFactory.create(Provider.ACME);
RefundProcessor refund = SimpleRefundFactory.create(Provider.NOVA);
// Charge and refund now belong to two different providers.
```

Both objects may be valid according to their individual interfaces, yet **incompatible with each other within the same transaction**. Abstract Factory establishes a clear boundary:

```java
interface PaymentFactory {
    ChargeProcessor createChargeProcessor();
    RefundProcessor createRefundProcessor();
}
```

Each concrete factory is responsible for an entire column:

```java
final class AcmePaymentFactory implements PaymentFactory {
    public ChargeProcessor createChargeProcessor() {
        return new AcmeChargeProcessor();
    }

    public RefundProcessor createRefundProcessor() {
        return new AcmeRefundProcessor();
    }
}
```

The client receives only **one** `PaymentFactory` and creates both product types through that factory. This consolidates the provider selection decision into a single configuration point, reducing the risk of mixing products from two families.

```mermaid
flowchart TB
    A[Read provider configuration] --> B{Provider?}
    B -->|ACME| C[AcmePaymentFactory]
    B -->|NOVA| D[NovaPaymentFactory]
    C --> E[AcmeChargeProcessor]
    C --> F[AcmeRefundProcessor]
    D --> G[NovaChargeProcessor]
    D --> H[NovaRefundProcessor]
    E --> I[ACME payment flow]
    F --> I
    G --> J[NOVA payment flow]
    H --> J
```

Abstract Factory does not automatically forbid every cross-family mix at the compiler level. A client could still deliberately obtain products from two different factories. The pattern's benefit is providing an **intentional protocol for creating a product suite**; correctness also depends on concrete factories, usage scope, and contract testing.

## 4. Complete Java Example: One Problem, Two Ways to Use Factories

The following example combines both scenarios in a single file `FactoryComparisonDemo.java`. The Simple Factory part creates only a **charge** processor; the Abstract Factory part supplies a **charge and refund suite** from the same provider.

`PaymentReference` carries the provider code to illustrate the compatibility requirement during refunds. This is an in-memory example and **does not connect to a real payment API**; transaction IDs are kept simple for easy observation and do not represent production-system identification rules.

```java
public class FactoryComparisonDemo {
    enum Provider { ACME, NOVA }

    static final class PaymentReference {
        final Provider provider;
        final String id;

        PaymentReference(Provider provider, String id) {
            this.provider = provider;
            this.id = id;
        }
    }

    // Abstract products: two different product types.
    interface ChargeProcessor {
        PaymentReference charge(int amount);
    }

    interface RefundProcessor {
        void refund(PaymentReference reference);
    }

    static final class AcmeChargeProcessor implements ChargeProcessor {
        public PaymentReference charge(int amount) {
            System.out.println("ACME charges " + amount);
            return new PaymentReference(Provider.ACME, "ACME-DEMO-1");
        }
    }

    static final class NovaChargeProcessor implements ChargeProcessor {
        public PaymentReference charge(int amount) {
            System.out.println("NOVA charges " + amount);
            return new PaymentReference(Provider.NOVA, "NOVA-DEMO-1");
        }
    }

    static final class AcmeRefundProcessor implements RefundProcessor {
        public void refund(PaymentReference reference) {
            requireProvider(reference, Provider.ACME);
            System.out.println("ACME refunds " + reference.id);
        }
    }

    static final class NovaRefundProcessor implements RefundProcessor {
        public void refund(PaymentReference reference) {
            requireProvider(reference, Provider.NOVA);
            System.out.println("NOVA refunds " + reference.id);
        }
    }

    private static void requireProvider(
            PaymentReference reference, Provider expected) {
        if (reference == null || reference.provider != expected) {
            throw new IllegalArgumentException(
                "Transaction does not belong to provider " + expected);
        }
    }

    // Simple Factory: selects ONE implementation of ChargeProcessor.
    static final class SimpleChargeFactory {
        static ChargeProcessor create(Provider provider) {
            if (provider == null) {
                throw new IllegalArgumentException("Missing provider");
            }
            switch (provider) {
                case ACME: return new AcmeChargeProcessor();
                case NOVA: return new NovaChargeProcessor();
                default: throw new IllegalArgumentException("Unsupported: " + provider);
            }
        }
    }

    // Abstract Factory: creates multiple product types of the SAME FAMILY.
    interface PaymentFactory {
        ChargeProcessor createChargeProcessor();
        RefundProcessor createRefundProcessor();
    }

    static final class AcmePaymentFactory implements PaymentFactory {
        public ChargeProcessor createChargeProcessor() {
            return new AcmeChargeProcessor();
        }

        public RefundProcessor createRefundProcessor() {
            return new AcmeRefundProcessor();
        }
    }

    static final class NovaPaymentFactory implements PaymentFactory {
        public ChargeProcessor createChargeProcessor() {
            return new NovaChargeProcessor();
        }

        public RefundProcessor createRefundProcessor() {
            return new NovaRefundProcessor();
        }
    }

    // A Simple Factory can also select the CONCRETE ABSTRACT FACTORY.
    static final class PaymentFactorySelector {
        static PaymentFactory select(Provider provider) {
            if (provider == null) {
                throw new IllegalArgumentException("Missing provider");
            }
            switch (provider) {
                case ACME: return new AcmePaymentFactory();
                case NOVA: return new NovaPaymentFactory();
                default: throw new IllegalArgumentException("Unsupported: " + provider);
            }
        }
    }

    // Client uses the full product suite from a single PaymentFactory.
    static final class CheckoutService {
        private final PaymentFactory factory;

        CheckoutService(PaymentFactory factory) {
            this.factory = java.util.Objects.requireNonNull(factory);
        }

        void simulatePaymentAndRefund(int amount) {
            ChargeProcessor charge = factory.createChargeProcessor();
            RefundProcessor refund = factory.createRefundProcessor();

            PaymentReference reference = charge.charge(amount);
            refund.refund(reference);
        }
    }

    public static void main(String[] args) {
        Provider provider = args.length == 0
            ? Provider.ACME
            : Provider.valueOf(args[0].toUpperCase(java.util.Locale.ROOT));

        System.out.println("=== Charge only: Simple Factory ===");
        ChargeProcessor charge = SimpleChargeFactory.create(provider);
        PaymentReference reference = charge.charge(100);
        System.out.println("Reference ID: " + reference.id);

        System.out.println("=== Charge and refund: Abstract Factory ===");
        PaymentFactory family = PaymentFactorySelector.select(provider);
        new CheckoutService(family).simulatePaymentAndRefund(200);
    }
}
```

Compile and run with the JDK:

```bash
javac -encoding UTF-8 FactoryComparisonDemo.java
java FactoryComparisonDemo ACME
```

Sample output:

```text
=== Charge only: Simple Factory ===
ACME charges 100
Reference ID: ACME-DEMO-1
=== Charge and refund: Abstract Factory ===
ACME charges 200
ACME refunds ACME-DEMO-1
```

With `java FactoryComparisonDemo NOVA`, the selected objects will belong to NOVA.

**Key observation:** `PaymentFactorySelector.select(provider)` itself still uses Simple Factory-style logic to **select a concrete factory**. The two techniques can work together: Simple Factory picks the *family's factory*; Abstract Factory then creates the *products within that family*. Using Abstract Factory does not mean `switch` is strictly forbidden at the configuration point.

## 5. When Should You Choose Which?

Base your decision on **the number of product types that must be selected consistently together**, not merely on how many classes exist:

| Need | Recommended choice | Reason |
| --- | --- | --- |
| Select `JsonParser` or `XmlParser` for the same `Parser` interface | Simple Factory | Only one object role needs to be created |
| Select `EmailSender` or `SmsSender` for the `Notifier` interface | Simple Factory | Variants substitute for one another without forming a multi-product suite |
| Select a `Button` + `Dialog` pair for the same Light/Dark theme | Abstract Factory | Two product types from the same family must be created consistently |
| Select `ChargeProcessor` + `RefundProcessor` by provider | Abstract Factory | Both product types must match the same payment system |
| Only need a single pre-configured object injected | A factory may not be needed yet | Client has no need to select or create additional objects |
| Multiple classes each supporting an unrelated business task | Small factories or separate injection | There is no shared product family to swap |

A concise question to ask is: **"When replacing variant A with B, must the client swap one object or an entire set of related objects?"** If it is just one object behind one interface, Simple Factory is usually enough. If an entire suite of related product types must be swapped, Abstract Factory becomes a strong candidate.

```mermaid
flowchart TD
    A[Need to choose an implementation when creating objects] --> B{Multiple product types to create in the same family?}
    B -->|No| C{Only need one pre-configured object?}
    C -->|Yes| D[Inject the object directly]
    C -->|No| E[Simple Factory]
    B -->|Yes| F{Must the types coordinate consistently?}
    F -->|Yes| G[Abstract Factory]
    F -->|No| H[Independent factories per role]
```

This diagram is a **selection guide for common requirements**, not a rigid rule. You also need to consider object lifecycle, configuration state, dependency management, and system extensibility.

## 6. Cost of Change as the System Evolves

The two techniques optimize for different directions of change:

### Adding a New Variant

Suppose we add provider `ORBIT`:

- With **Simple Factory**, create `OrbitChargeProcessor` and add mapping logic from `ORBIT` to this class, or register it in a registry.
- With **Abstract Factory**, create `OrbitPaymentFactory` and all required products: `OrbitChargeProcessor`, `OrbitRefundProcessor`. Then add or register the new factory choice at the configuration point.

Abstract Factory keeps the client unchanged when receiving a different factory, but **does not eliminate** updating the factory-selection point or variant registration mechanism.

### Adding a New Product Type

Suppose the system needs a `WebhookVerifier` to validate events sent by the provider:

- If this capability is **independent** of the payment flow under consideration, you can build a separate abstraction.
- If `WebhookVerifier` must belong to the same bundle as `ChargeProcessor` and `RefundProcessor`, add `createWebhookVerifier()` to `PaymentFactory`; **every** concrete factory must then implement the new product type.

This is the prominent trade-off of Abstract Factory: **adding a new family** is quite natural when product types are stable; **adding a new product type to the shared contract** typically impacts all concrete factories and related clients at once. Avoid expanding the factory under the mindset of "every payment-related service goes in here"; keep the boundary aligned with products that must be swapped as a suite.

## 7. Common Confusions

### "Having many concrete classes means you must use Abstract Factory"

False. Ten classes implementing `Parser` can still be ten choices for **one product type**. Simple Factory (or dependency injection) can solve that problem completely.

### "Simple Factory is always bad because it uses `switch`"

Not necessarily. A `switch` centralized at the object-creation point is often clear and easy to control. Problems arise when selection logic is duplicated across clients, when a factory takes on too many responsibilities, or when requirements have shifted to managing an entire product family.

### "Abstract Factory always needs to instantiate all objects up front"

No. A concrete factory can create each product **when the client calls the method**. The core requirement is that methods in the same factory supply variants of the same family; it does not mean products must be created simultaneously or that the factory must pre-store all instances.

### "Putting two creation methods in one interface guarantees compatibility"

Not enough. A buggy factory can still return `AcmeChargeProcessor` alongside `NovaRefundProcessor`. The interface only specifies return types; it does not enforce provider conventions. You must define contracts around configuration, processing sessions, or reference IDs and verify them with realistic collaboration scenarios.

### "Splitting processors into factories always solves every context"

Not necessarily. The same provider with different merchant accounts or sandbox/production environments can still be incompatible. In real systems, a factory must hold or receive **configuration context matching the transaction scope** to avoid mixing products across sessions.

## 8. Verifying the Design Choice

For **Simple Factory**, key tests include:

1. Every valid input returns the right **implementation type** satisfying the shared interface.
2. Unsupported inputs produce a clear error or contract-defined outcome.
3. Clients work through the interface without casting to concrete classes.

For **Abstract Factory**, in addition to checking the right implementations, verify that:

1. Each concrete factory supplies **all product types** required by the contract.
2. Products created from the **same factory** collaborate successfully in the same context.
3. Constraints such as provider, merchant account, environment, protocol, and version remain consistent.
4. When replacing one concrete factory with another, client logic still operates via the shared interfaces and preserves promised behavior.

For example, in the code in section 4, creating a `PaymentReference` belonging to `ACME` and passing it to `NovaRefundProcessor.refund(...)` throws `IllegalArgumentException`. This is just a simple check to illustrate detecting mixed families; real business tests must cover both protocol and transaction data.

## 9. Classification Exercise

Consider three requirements:

1. An application reads `.csv`, `.json`, and `.xml` files, selecting **one** `DataReader` per extension each time.
2. An application supports Light/Dark themes; each screen needs a consistent `Button`, `Dialog`, and `Menu`.
3. An application simply receives a `Logger` pre-instantiated by the dependency injection system.

**Suggested answers:** (1) prefer Simple Factory if you need to create objects yourself by extension; (2) Abstract Factory because the theme choice governs **multiple product types that must belong to the same family**; (3) inject `Logger` directly without adding a factory yet. As requirements evolve, the design can evolve accordingly.

## Summary

When you need to **select one class from a group of classes serving the same role**, start with **Simple Factory** if creating a single product suffices. When one choice simultaneously determines **multiple product types that must work together compatibly**, use **Abstract Factory** to model each choice as a family and let the client obtain the entire suite from the same concrete factory.

The two techniques are not mutually exclusive: a Simple Factory can select the concrete abstract factory, while Abstract Factory handles creating the products of the chosen family. The key to the decision is **the relationship among products and the scope that must stay consistent**, not simply counting implementation classes.
