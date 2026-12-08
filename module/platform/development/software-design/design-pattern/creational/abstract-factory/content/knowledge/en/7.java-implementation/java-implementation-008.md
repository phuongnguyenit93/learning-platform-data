# Organizing Packages, Access Modifiers, and Constructors to Prevent Invalid Dependencies

When implementing **Abstract Factory in Java**, merely declaring a factory interface and a few concrete factories is not enough to protect the architecture. If business classes can arbitrarily `new` a concrete product, import a vendor-specific implementation, or mix products created in different places, the system remains prone to **wrong-layer dependencies** and **mixing incompatible product families**.

Three familiar Java tools help narrow that risk:

1. **Packages:** place public interfaces, implementation classes, and the wiring point in deliberate locations.
2. **Access modifiers:** make only types needed by clients `public`; keep implementations and constructors package-private whenever possible.
3. **Constructors and dependency injection:** pass **abstractions** into application services instead of letting them instantiate concrete classes; keep family selection at one clear configuration point.

This lesson belongs to the **Java Implementation** chapter of Abstract Factory. The goal is knowing how to turn the idea "clients depend on abstract products and an abstract factory" into **concrete source-code structure**, not just a class diagram.

## 1. Desired architecture: dependencies pointing toward contracts

Consider a system supporting two payment providers, **ACME** and **NOVA**. A payment workflow may require:

- `ChargeGateway`: processes a charge.
- `RefundGateway`: refunds a transaction created by the charge gateway of the same provider.
- `PaymentFactory`: creates both products from the same family.
- `OrderService`: validates orders and coordinates when those products are used.

Product matrix:

| Product type / Family | ACME | NOVA |
| --- | --- | --- |
| `ChargeGateway` | `AcmeChargeGateway` | `NovaChargeGateway` |
| `RefundGateway` | `AcmeRefundGateway` | `NovaRefundGateway` |
| Concrete factory | `AcmePaymentFactory` | `NovaPaymentFactory` |

The client only needs to know the interfaces in the first two rows and `PaymentFactory`. Class names such as `AcmeChargeGateway` or `NovaRefundGateway` are **implementation details** confined to the provider layer.

```mermaid
flowchart TD
    App[Composition root] --> Facade[PaymentFactories]
    Facade --> Concrete[Concrete PaymentFactory]
    Concrete --> ChargeImpl[ChargeGateway implementation]
    Concrete --> RefundImpl[RefundGateway implementation]
    App --> Service[OrderService]
    Service --> Api[PaymentFactory interface]
    Api --> C[ChargeGateway interface]
    Api --> R[RefundGateway interface]
    Concrete -. implements .-> Api
    ChargeImpl -. implements .-> C
    RefundImpl -. implements .-> R
```

**Desired dependencies:** `OrderService → PaymentFactory / ChargeGateway / RefundGateway`. **Dependencies to avoid:** `OrderService → AcmeChargeGateway` or `OrderService → NovaPaymentFactory`.

The *composition root* is the one place permitted to know **how to select a specific family**. It typically lives in the application startup layer or dependency injection configuration, not scattered across use cases.

## 2. Organizing packages along API and implementation boundaries

A clean layout for this example:

```text
src/
└── com/
    └── example/
        ├── payment/
        │   ├── api/
        │   │   ├── PaymentFactory.java
        │   │   ├── ChargeGateway.java
        │   │   ├── RefundGateway.java
        │   │   └── PaymentReceipt.java
        │   └── PaymentFactories.java
        ├── order/
        │   └── OrderService.java
        └── app/
            └── Main.java
```

In this self-contained example, `PaymentFactories.java` holds one **`public` facade class** and several **package-private** top-level classes for ACME/NOVA to reduce the number of files to read. In larger projects, package-private classes can live in **separate files within the same `com.example.payment` package** rather than being grouped into one file.

| Area | What goes here? | Who should depend on it? |
| --- | --- | --- |
| `com.example.payment.api` | Abstract products, abstract factory, communication data types | Clients and implementations |
| `com.example.payment` | Public factory selector; non-public concrete factories/products | Composition root and internal code in the package |
| `com.example.order` | Order placement/cancellation rules, business orchestration | Depends on `payment.api`, never imports implementations |
| `com.example.app` | Reads configuration and wires dependencies | May call `PaymentFactories` to select a family |

**Important:** in Java, `com.example.payment` and `com.example.payment.internal` are **two completely separate packages**. A parent–child naming hierarchy **grants zero package-private access**. Moving concrete classes into `internal` means a facade in `com.example.payment` cannot call their package-private constructors merely because the package names share a prefix. If splitting packages further, redesign the instantiation boundary—for instance, keep the selector in the same package as the implementations or use an appropriate provider/registration interface.

## 3. Choosing access modifiers by responsibility

Java provides four standard access levels:

| Access level | Accessible from where? | Appropriate use here |
| --- | --- | --- |
| `public` | Code that can see the type/member under Java and module visibility rules | Product interfaces, `PaymentFactory`, the facade, and the service's injection constructor |
| `protected` | Same package plus permitted subclasses per Java rules | Rarely needed in composition-first designs; useful in abstractions designed for inheritance |
| *Package-private* (no modifier) | Only code in **the same package** | Concrete factories and products meant solely for internal infrastructure |
| `private` | Within the enclosing declaration scope (per Java nestmate rules) | Fields, helper methods, and utility/facade constructors not meant to be instantiated |

Example:

```java
// PaymentFactories.java, package com.example.payment
public final class PaymentFactories {
    private PaymentFactories() {
        throw new AssertionError("Do not instantiate facade");
    }
}

// Same file and same package; NO public modifier.
final class AcmePaymentFactory implements PaymentFactory {
    AcmePaymentFactory() { } // Package-private constructor.
    // ... interface methods ...
}
```

The goal is not to "hide every class" at all costs. We **expose the contracts that clients actually need**, while concrete class names and instantiation details sit behind a stable provider boundary. If external plugins must implement factories themselves, exposing a provider interface or registration contract may be necessary, and should be done **deliberately**.

### Why does package-private help prevent invalid dependencies?

Because `OrderService` resides in `com.example.order`, it **cannot import or directly instantiate** a package-private `AcmeChargeGateway` class in `com.example.payment` using normal Java source code. The compiler rejects the illegal access.

Thus, depending on implementations is discouraged not only by code-review conventions; part of the boundary is **enforced at compile time by Java's access control**. Still, this **does not replace security controls** and does not block every possible access path (such as other code in the same package or permitted reflection). Combine package design with dependency rules and architecture tests.

## 4. Constructors express dependency ownership

Pay attention to two distinct kinds of constructors:

**Application service constructors.** The service should receive `PaymentFactory` as a parameter:

```java
public OrderService(PaymentFactory factory) {
    this.factory = Objects.requireNonNull(factory);
}
```

This is **constructor injection**: required dependencies are declared explicitly rather than fetched from globals or a service locator. A `final` field also prevents silently swapping the factory after the service has been configured.

**Concrete product/factory constructors.** When only the factory and same-package classes need to instantiate concrete products, constructors should be **package-private** (or `private` if only used within one class alongside an appropriate factory method). Do not make constructors `public` for clients just for sample convenience.

| Component | Suggested constructor visibility | Why? |
| --- | --- | --- |
| `OrderService` | `public OrderService(PaymentFactory factory)` | Clients or wiring code are allowed to inject the abstraction |
| `PaymentFactories` (utility/facade) | `private PaymentFactories()` | Only `static` creation methods should be called |
| `AcmePaymentFactory` | Package-private | Only same-package family-selection code can instantiate it |
| `AcmeChargeGateway` | Package-private | Clients have no need to instantiate one family product directly |
| `PaymentReceipt` | `public` constructor with validation (in this example) | Communication value object allowed to be constructed, kept immutable |

Constructor visibility **does not guarantee semantic compatibility**. A buggy factory could still return a product from another family through the shared interface. Contract tests for each concrete factory and consistent configuration context remain essential.

## 5. Multi-file Java example: public API, restricted implementations

The example below uses **Java 8+** with no external libraries. Each code block is the full contents of the file named in its heading. To keep the focus on learning, ACME/NOVA adapters simply print messages rather than connecting to real payment gateways. Placing and immediately canceling an order serves only to illustrate using a same-family product pair.

### 5.1. Abstract product: `ChargeGateway.java`

**`src/com/example/payment/api/ChargeGateway.java`**

```java
package com.example.payment.api;

public interface ChargeGateway {
    PaymentReceipt charge(String orderId, long amountMinor);
}
```

### 5.2. Abstract product: `RefundGateway.java`

**`src/com/example/payment/api/RefundGateway.java`**

```java
package com.example.payment.api;

public interface RefundGateway {
    void refund(PaymentReceipt receipt);
}
```

Both interfaces describe **the business role of the products**, free of specific provider names.

### 5.3. Communication data type: `PaymentReceipt.java`

**`src/com/example/payment/api/PaymentReceipt.java`**

```java
package com.example.payment.api;

import java.util.Objects;

public final class PaymentReceipt {
    private final String providerId;
    private final String orderId;
    private final long amountMinor;

    public PaymentReceipt(
            String providerId, String orderId, long amountMinor) {
        this.providerId = requireNonBlank(providerId, "providerId");
        this.orderId = requireNonBlank(orderId, "orderId");
        if (amountMinor <= 0) {
            throw new IllegalArgumentException("amountMinor must be positive");
        }
        this.amountMinor = amountMinor;
    }

    private static String requireNonBlank(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }

    public String providerId() {
        return providerId;
    }

    public String orderId() {
        return orderId;
    }

    public long amountMinor() {
        return amountMinor;
    }
}
```

`private final` fields prevent clients from altering a receipt after creation. Carrying `providerId` illustrates **compatibility context** during refunds. In real systems, transaction records must be verified against an authoritative backend; **a public constructor does not make a receipt trustworthy proof of payment**.

### 5.4. Abstract factory: `PaymentFactory.java`

**`src/com/example/payment/api/PaymentFactory.java`**

```java
package com.example.payment.api;

public interface PaymentFactory {
    ChargeGateway createChargeGateway();
    RefundGateway createRefundGateway();
}
```

This is the only contract the service needs to **request an entire product family**. There is no `new Acme...` and no `placeOrder()` orchestration method in this interface.

### 5.5. Family-selection facade and implementations: `PaymentFactories.java`

**`src/com/example/payment/PaymentFactories.java`**

```java
package com.example.payment;

import com.example.payment.api.ChargeGateway;
import com.example.payment.api.PaymentFactory;
import com.example.payment.api.PaymentReceipt;
import com.example.payment.api.RefundGateway;
import java.util.Objects;

// Public facade: composition root only knows this class name.
public final class PaymentFactories {
    private PaymentFactories() {
        throw new AssertionError("Do not instantiate PaymentFactories");
    }

    public static PaymentFactory forProvider(String providerId) {
        if ("ACME".equalsIgnoreCase(providerId)) {
            return new AcmePaymentFactory();
        }
        if ("NOVA".equalsIgnoreCase(providerId)) {
            return new NovaPaymentFactory();
        }
        throw new IllegalArgumentException(
                "Unsupported provider: " + providerId);
    }
}

// All classes below are package-private.
final class AcmePaymentFactory implements PaymentFactory {
    AcmePaymentFactory() { }

    @Override
    public ChargeGateway createChargeGateway() {
        return new AcmeChargeGateway();
    }

    @Override
    public RefundGateway createRefundGateway() {
        return new AcmeRefundGateway();
    }
}

final class NovaPaymentFactory implements PaymentFactory {
    NovaPaymentFactory() { }

    @Override
    public ChargeGateway createChargeGateway() {
        return new NovaChargeGateway();
    }

    @Override
    public RefundGateway createRefundGateway() {
        return new NovaRefundGateway();
    }
}

final class AcmeChargeGateway implements ChargeGateway {
    AcmeChargeGateway() { }

    @Override
    public PaymentReceipt charge(String orderId, long amountMinor) {
        System.out.println("ACME thu " + amountMinor);
        return new PaymentReceipt("ACME", orderId, amountMinor);
    }
}

final class NovaChargeGateway implements ChargeGateway {
    NovaChargeGateway() { }

    @Override
    public PaymentReceipt charge(String orderId, long amountMinor) {
        System.out.println("NOVA thu " + amountMinor);
        return new PaymentReceipt("NOVA", orderId, amountMinor);
    }
}

final class AcmeRefundGateway implements RefundGateway {
    AcmeRefundGateway() { }

    @Override
    public void refund(PaymentReceipt receipt) {
        PaymentChecks.requireProvider(receipt, "ACME");
        System.out.println("ACME hoàn " + receipt.amountMinor());
    }
}

final class NovaRefundGateway implements RefundGateway {
    NovaRefundGateway() { }

    @Override
    public void refund(PaymentReceipt receipt) {
        PaymentChecks.requireProvider(receipt, "NOVA");
        System.out.println("NOVA hoàn " + receipt.amountMinor());
    }
}

final class PaymentChecks {
    private PaymentChecks() { }

    static void requireProvider(PaymentReceipt receipt, String expected) {
        Objects.requireNonNull(receipt, "receipt");
        if (!expected.equals(receipt.providerId())) {
            throw new IllegalArgumentException(
                    "Transaction does not belong to provider " + expected);
        }
    }
}
```

In Java, a `.java` file can contain **at most one `public` top-level class/interface**, and the file name must match that `public` type. The other top-level classes in this example can share the file because they have **no `public` modifier**. They still belong to package `com.example.payment`.

Notably:

- `PaymentFactories` is the **public entry point** for selecting a family.
- `AcmePaymentFactory` and `NovaPaymentFactory` are **non-public** concrete factories.
- Concrete gateways are also **non-public**, so code in `com.example.order` cannot invoke their constructors.
- Methods implementing a `public` interface must still be declared `public`, because an implementation cannot narrow the visibility of an interface method.
- `PaymentChecks` is an internal helper class; clients do not need to know it exists.

### 5.6. Service depending only on abstractions: `OrderService.java`

**`src/com/example/order/OrderService.java`**

```java
package com.example.order;

import com.example.payment.api.ChargeGateway;
import com.example.payment.api.PaymentFactory;
import com.example.payment.api.PaymentReceipt;
import com.example.payment.api.RefundGateway;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public final class OrderService {
    private final PaymentFactory factory;
    private final Map<String, PaymentReceipt> orders = new HashMap<>();

    public OrderService(PaymentFactory factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    public PaymentReceipt placeOrder(String orderId, long amountMinor) {
        if (orderId == null || orderId.trim().isEmpty()) {
            throw new IllegalArgumentException("Invalid order ID");
        }
        if (amountMinor <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        if (orders.containsKey(orderId)) {
            throw new IllegalStateException("Order already recorded");
        }

        ChargeGateway gateway = factory.createChargeGateway();
        PaymentReceipt receipt = gateway.charge(orderId, amountMinor);
        orders.put(orderId, receipt);
        return receipt;
    }

    public void cancelOrder(String orderId) {
        PaymentReceipt receipt = orders.get(orderId);
        if (receipt == null) {
            throw new IllegalStateException("Order not found");
        }

        RefundGateway gateway = factory.createRefundGateway();
        gateway.refund(receipt);
        orders.remove(orderId);
    }
}
```

`OrderService`'s imports point exclusively to `com.example.payment.api`. That gives a simple signal when reviewing dependency boundaries. When adding a new provider implementing `PaymentFactory`, the service logic needs no edits.

Storing orders in a `HashMap` keeps the example focused on architecture and **is not a safe design for real payment systems**. It lacks persistence, thread safety, and handling for cases where charging succeeds but saving the order fails.

### 5.7. Composition root: `Main.java`

**`src/com/example/app/Main.java`**

```java
package com.example.app;

import com.example.order.OrderService;
import com.example.payment.PaymentFactories;
import com.example.payment.api.PaymentFactory;

public final class Main {
    public static void main(String[] args) {
        String provider = args.length == 0 ? "ACME" : args[0];

        // The single place where the app chooses a concrete product family.
        PaymentFactory factory = PaymentFactories.forProvider(provider);

        // Service receives the abstraction via constructor.
        OrderService service = new OrderService(factory);
        service.placeOrder("ORDER-001", 120_000L);
        service.cancelOrder("ORDER-001");
    }
}
```

`Main` is allowed to know `PaymentFactories` because it handles **system assembly**. Meanwhile, `OrderService` has no knowledge of ACME or NOVA classes.

### 5.8. Compiling and running the example

Create all seven files at the paths given in sections 5.1–5.7, then run from the directory containing `src`:

```bash
javac -encoding UTF-8 -d out -sourcepath src src/com/example/app/Main.java
java -cp out com.example.app.Main
java -cp out com.example.app.Main NOVA
```

`javac` locates dependent source files via `-sourcepath src` and compiles what is needed. `-d out` places `.class` files in matching package directories. Run the example using the **fully qualified class name**, not `java Main`.

Expected output with ACME:

```text
ACME thu 120000
ACME hoàn 120000
```

With argument `NOVA`:

```text
NOVA thu 120000
NOVA hoàn 120000
```

The business-level outcome is identical, while the concrete factory and gateway pair swap according to configuration.

## 6. Checking whether the compiler actually blocks invalid dependencies

Suppose a developer inside package `com.example.order` tries to directly instantiate a product:

```java
// Illustrates code that WILL NOT compile outside com.example.payment.
import com.example.payment.AcmeChargeGateway;

class BadOrderService {
    // ...
}
```

Because `AcmeChargeGateway` is a **package-private** top-level class, Java forbids code in other packages from accessing it. Even writing the fully qualified `new com.example.payment.AcmeChargeGateway()` will not work.

However, distinguish three levels of assurance:

| Mechanism | What it helps prevent | What it does not automatically prevent |
| --- | --- | --- |
| Interfaces and constructor injection | Client does not need to know concrete classes; dependencies are explicit | Client can still instantiate another concrete class if that class is public |
| Package-private classes/constructors | Source code in other packages cannot directly instantiate implementations | Code in the same package; permitted reflection; buggy factories |
| Contract/integration tests | Detects cross-family products or behavioral incompatibility | Does not replace ownership design, authorization, or operational processes |

**Access modifiers are a source-structure control mechanism, not a security boundary for sensitive data.** Never rely on non-`public` classes to protect API keys, credentials, or data access rights.

## 7. Why not put everything in the same package?

If `OrderService`, `AcmeChargeGateway`, and `PaymentFactory` all sat in `com.example.payment`, code inside the service would **see** the package-private classes and could easily instantiate them directly. We would lose part of the guardrail provided by access modifiers.

Conversely, splitting packages too finely is inconvenient if implementations must collaborate internally. Choose boundaries reflecting **who is allowed to depend on whom**:

- Clients live in dedicated application or domain packages.
- APIs clients are allowed to use live in a public API package.
- Implementations have narrow visibility, accessible to factories and same-package helpers.
- The composition root has an appropriate entry point to select a family without making every implementation `public`.

Java packages do not form a strong module system on their own: `public` classes on the classpath can still be imported from anywhere allowed by Java rules. Therefore, **avoiding exporting concrete classes and avoiding importing implementations in clients** must still be maintained through reviews, architecture tests, and module design.

## 8. Java 9+ modules: stronger API control when needed

If a project uses the **Java Platform Module System (JPMS)**, `module-info.java` can declare which packages are exported to other modules. In an architecture with a separate payment module, an **illustrative** declaration could look like:

```java
module com.example.payment.module {
    exports com.example.payment.api;
    exports com.example.payment;
}
```

Both packages are exported because other modules need the interfaces and the `PaymentFactories` facade. Package-private concrete classes still **do not become public** simply because their package is exported.

In real applications, a provider registration mechanism or separate API package can narrow the exported surface even further. A module that does not export its implementation package reduces the chance that external modules statically depend on `public` types inside that package. Keep in mind:

- `exports` controls access to **public types and eligible public/protected members** of a package from other modules; it never makes package-private types public.
- `opens` is a separate mechanism for reflective access in JPMS; do not open packages broadly just to work around a poor dependency design.
- When running the Java 8/classpath example in section 5, `module-info.java` is **not needed**. This JPMS section is an advanced organizational step, not one of the seven files to compile for the example.

## 9. Constructor and DI variations to consider

### Constructor injection vs. service locator

Readable design:

```java
public OrderService(PaymentFactory factory) {
    this.factory = Objects.requireNonNull(factory);
}
```

Compared with letting the service fetch it itself:

```java
// Illustrative anti-pattern: the service selects and fetches its dependency.
// this.factory = GlobalServiceLocator.getPaymentFactory();
```

Constructor injection makes explicit what the service requires to work. During testing, you can supply a fake `PaymentFactory` or test-only implementation **without editing the service**.

### Is a public concrete factory constructor always wrong?

No. When a concrete factory is an **extension point** for plugins, external modules, or a DI framework that needs direct instantiation, a `public` constructor can be reasonable. What matters is that **business clients do not unnecessarily depend on that class**.

Even a `public` concrete factory can have restricted constructors and be created through a suitable provider API. The organization must fit the assembly mechanism, framework, JPMS, and operational requirements. **Do not force every class to be package-private if doing so breaks required configurability.**

### What configuration should product-creating constructors accept?

A provider factory may be initialized with `accountId`, `region`, `apiEndpoint`, or an HTTP client dependency. Such configuration should be validated early and stored **immutably** when consistency across the family is required. Avoid:

```java
// Illustrates a pattern to avoid if a factory is shared across requests.
// sharedFactory.setProvider("ACME");
// ... another request ...
// sharedFactory.setProvider("NOVA");
```

Shared mutable configuration can be modified between creating `ChargeGateway` and `RefundGateway`, causing a client to receive products from two different families. Instead of a mutable singleton factory, **select an immutable factory per scope** or pass an immutable context object per thread.

## 10. Blocking invalid dependencies without mixing business responsibilities

Do not treat the factory as a dumping ground for all provider-related logic. In this example:

- `PaymentFactories.forProvider(...)`: **selects the concrete factory** from configuration.
- `AcmePaymentFactory.createChargeGateway()`: **creates the product** with ACME configuration.
- `OrderService.placeOrder(...)`: **checks business rules**, invokes the gateway, and records the result.
- `OrderService.cancelOrder(...)`: **checks order state**, invokes the refund gateway, and updates state.

If a concrete factory starts handling discounts, order status, business retries, and database writes, re-examine whether **product creation** is being mixed with **use-case orchestration**.

Another service might need `PaymentFactory` without needing the entire order placement flow. When responsibilities are cleanly separated, the factory stays reusable across multiple use cases, while each service depends only on the contracts it actually uses.

## 11. Testing and architectural governance

Access modifiers let the compiler block **some** invalid dependencies. To verify both **architectural intent** and **semantic behavior**, combine several kinds of checks:

| Check | What to verify | Example |
| --- | --- | --- |
| Compilation / access checks | Clients cannot directly import package-private implementations | `AcmeChargeGateway` is inaccessible from `com.example.order` |
| Service unit tests | Service orchestrates strictly through abstractions | Inject a test factory and observe `charge` / `refund` calls |
| Factory contract tests | Each factory creates all product types from the same family | ACME charge produces a receipt accepted by ACME refund |
| Negative tests | Detects mixing incompatible products | NOVA refund rejects an ACME receipt per the example contract |
| Architecture tests | Business code does not depend on implementation packages | Dependency rules in reviews or tools like ArchUnit |
| Real integration tests | Same-provider adapters interoperate over real API/DB | Charging and refunding in sandbox with matching account/environment |

Example of a simple check that can live in a **separate test** with access to the API:

```java
PaymentFactory acme = PaymentFactories.forProvider("ACME");
PaymentReceipt receipt =
        acme.createChargeGateway().charge("CHECK-001", 100L);
acme.createRefundGateway().refund(receipt);

PaymentFactory nova = PaymentFactories.forProvider("NOVA");
try {
    nova.createRefundGateway().refund(receipt);
    throw new AssertionError("Accepted receipt from wrong provider");
} catch (IllegalArgumentException expected) {
    // Matches the example contract: providers do not share receipts.
}
```

In real systems, checking `providerId` alone **does not prove** products share the same merchant account, sandbox/production environment, or transaction permissions. Those constraints belong in **configuration contracts and integration tests**. Access modifiers also never substitute for authentication/authorization when calling external systems.

### Scenario to watch closely: adding a new provider

When adding provider ORBIT, the development team can:

1. Add implementations `OrbitChargeGateway`, `OrbitRefundGateway`, and `OrbitPaymentFactory` in the appropriate implementation package or module.
2. Add selection/registration for ORBIT at the assembly point.
3. Run the same contract test suite for ORBIT, checking semantic compatibility.
4. Keep `OrderService` unchanged if the `PaymentFactory` contract and shared business behavior stay unchanged.

If adding ORBIT forces editing imports in `OrderService` to point to `OrbitChargeGateway`, that is a sign **the abstraction is being bypassed**.

## 12. Common Java organization mistakes

### Putting interfaces and implementations in the same business package

This lets business classes see package-private implementations, increasing the chance of direct `new` calls and family mixing. Separate API and orchestration code into different packages when clear dependency boundaries exist.

### Making every class and constructor `public` "for convenience"

That widens the dependency surface. Later changes to concrete classes can break many clients that imported them. Expose only genuine extension or integration points.

### Moving implementations to a subpackage and assuming package-private still applies

`com.example.payment.internal` does **not** have package-private access to `com.example.payment`, and vice versa. To guard constructors within a package, classes must be in **the exact same package**, not just share a prefix.

### Having a service's public constructor instantiate implementations via `new`

A no-arg `OrderService()` that creates `AcmePaymentFactory` locks the service to ACME. Constructor injection of `PaymentFactory` keeps configuration explicit and testing straightforward.

### Using a mutable singleton factory across multiple tenants

If a factory has its provider or account mutated while serving another request, products created at two different moments may belong to different contexts. Use scoped factories and immutable configuration data.

### Over-hiding until configuration becomes impossible

When a system needs plugins or independent modules, a public provider/registration API may be necessary. Package-private is **a means**, not the end goal; design intentional extension paths rather than building an unwireable system.

## 13. Design exercise: report export system

An application supports **Cloud A** and **Cloud B**. When exporting a report, it needs a `ReportUploader` and a `ShareLinkGenerator` from the same provider. Business logic `ExportService` must check permissions, upload the report, generate a link, and record the outcome. Cloud implementation classes **must not be direct dependencies** of `ExportService`.

Answer the following:

1. Which packages would you organize for abstract products, the abstract factory, implementations, and the application service?
2. Which interfaces and facades should be `public`? Which concrete classes can be package-private?
3. What type should `ExportService`'s constructor accept? Should it take the string `"CloudA"` and instantiate adapters itself?
4. If a concrete factory holds `accountId` and `region`, how do you keep both created products in the same context?
5. If Cloud C is added, which parts of the system change and which should stay untouched?
6. If the project uses multiple Java 9+ modules, which packages would you export and why?
7. Which tests prove that `ExportService` never directly instantiates implementations and that the uploader/link generator pair is compatible?

**Hint:** build `StorageFactory` with `createUploader()` and `createLinkGenerator()`; keep abstract products in a public API package. Place concrete factories and products inside a controlled implementation scope, providing a factory selector for the composition root. Inject `StorageFactory` into `ExportService`; store `accountId`/`region` context immutably, pass it to both adapters, and verify with contract/integration tests. When adding Cloud C, add implementations, registration, and tests; orchestration logic never needs to know concrete class names.

## Summary

In Java, Abstract Factory works best when **package structure, access modifiers, and constructors all reinforce one clear dependency direction**. Clients use product interfaces and the factory interface; implementations have narrow visibility; one public assembly entry point selects the family; and services receive the factory via constructor injection instead of instantiating concrete classes directly.

Package-private visibility and restricted constructors let the compiler block part of invalid dependencies, yet they **do not automatically prove semantic compatibility, do not replace testing, and are not security mechanisms**. The overarching goal is keeping APIs small, instantiation intentional, family contexts consistent, and dependency rules clear enough for teams to maintain as providers are added or structures evolve.
