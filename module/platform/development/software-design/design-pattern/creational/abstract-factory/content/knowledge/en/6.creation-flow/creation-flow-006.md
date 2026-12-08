# Separating Product Creation Responsibility from Business Orchestration Responsibility

In **Abstract Factory**, a client can request multiple types of products belonging to the same family without depending on concrete implementation classes. However, an easily confused question is: **how far should the factory go, and where should business workflow orchestration live?**

For example, consider a payment system supporting two providers, ACME and NOVA. Each provider requires a compatible pair of **charge** and **refund** processors. Abstract Factory is responsible for providing both products from the same provider. Meanwhile, **validating orders, deciding when to charge, persisting results, and handling cancellation requests** are the job of the business orchestration layer.

This separation keeps the creation flow clear: **select a factory → request matching products → execute the business workflow using those products**. It also makes it possible to swap providers without rewriting the order-processing sequence.

## 1. Where Do the Two Responsibilities Differ?

| Question | **Product creation** responsibility | **Business orchestration** responsibility |
| --- | --- | --- |
| Central object | Abstract Factory and concrete factories | Application service, use case, or workflow |
| Goal | Provide the **right product types** and **right product family** | Execute in the **right order** with the **right business rules** |
| Key decisions | Use ACME or NOVA implementation? Which configuration goes into the adapter? | Is the order valid? When to charge, refund, or persist state? |
| What does it know? | Product interfaces, configuration needed for initialization, and how to wire them | Business rules and the interfaces the workflow needs to call |
| Returns | Product objects, possibly pre-configured | Task result, business state, or error |
| Typical changes | Adding a provider, adapter type, or how an adapter is constructed | Adding cancellation rules, refund policies, or processing step order |
| What to avoid | Running the entire order-placement workflow inside `createChargeGateway()` | Writing `new AcmeChargeGateway()` in the middle of order-processing logic |

A concrete factory **is allowed to perform the technical steps needed to create a product**, such as validating configuration, attaching dependencies, initializing a client, or borrowing an object from a pool. The boundary is not based on whether the factory "contains logic or not," but on the **nature of that logic**: creating and configuring products belongs to the factory; making business decisions and orchestrating multiple operations belongs to the orchestration layer.

For example:

- `PaymentFactory.createChargeGateway()` creates the charge adapter for the selected provider: **product creation**.
- `OrderService.placeOrder()` validates the amount, calls the adapter to charge, then records the order: **business orchestration**.
- `OrderService.cancelOrder()` looks up the charged transaction, calls the refund adapter, and updates state if successful: **business orchestration**.
- `PaymentFactory.createRefundGateway()` creates the refund adapter of the same family: **product creation**.

## 2. Reading a Creation Flow in the Right Order

Suppose the application selects ACME when starting a payment session. An appropriate flow might proceed as follows:

1. **The composition root** reads configuration and selects `AcmePaymentFactory`.
2. The composition root passes the factory into `OrderService` via its constructor.
3. When a user places an order, `OrderService` validates inputs and business rules.
4. `OrderService` calls `factory.createChargeGateway()` to obtain the charge product.
5. The concrete factory returns `AcmeChargeGateway`. The service calls `charge(...)` and handles the result.
6. When an order needs to be canceled, the service retrieves the saved payment receipt, calls `factory.createRefundGateway()`, and calls `refund(...)` according to business policy.

```mermaid
flowchart TB
    Config[Provider configuration] --> Root[Composition root]
    Root -->|selects one family| F[PaymentFactory]
    Root -->|injects| S[OrderService]
    F -. injects .-> S
    S -->|createChargeGateway| C[ChargeGateway of same family]
    S -->|createRefundGateway| R[RefundGateway of same family]
    S -->|orchestrates| O[Order rules and state persistence]
    C -->|charges as requested by service| O
    R -->|refunds as requested by service| O
```

The important point is that **the client can request products at the moment they are actually needed**. Abstract Factory does not require creating every product upfront as soon as the factory is selected. Eager creation, *lazy* creation, instance sharing, or creating fresh instances each time depends on each product's contract and lifecycle.

### Sequence Diagram of Order Placement

```mermaid
sequenceDiagram
    participant Main as Composition root
    participant Service as OrderService
    participant Factory as PaymentFactory
    participant Charge as ChargeGateway
    participant Repo as OrderRepository
    Main->>Service: new OrderService(factory, repository)
    Note over Main,Service: Factory already selected from config
    Main->>Service: placeOrder(id, amountMinor)
    Service->>Service: Validate business rules
    Service->>Factory: createChargeGateway()
    Factory-->>Service: ChargeGateway of matching family
    Service->>Charge: charge(id, amountMinor)
    Charge-->>Service: PaymentReceipt
    Service->>Repo: save(receipt)
    Service-->>Main: PaymentReceipt
```

The diagram shows that the factory **only participates in the adapter-creation step**. It does not decide whether the order is valid or when to persist state. Conversely, the service knows it must call `charge()` without knowing concrete adapter class names.

## 3. Defining a Product Family Before Writing Code

We use two abstract product types:

| Role | Interface | ACME | NOVA |
| --- | --- | --- | --- |
| Charging | `ChargeGateway` | `AcmeChargeGateway` | `NovaChargeGateway` |
| Refunding | `RefundGateway` | `AcmeRefundGateway` | `NovaRefundGateway` |

Both products must come from the same provider because **a receipt produced by the charge adapter is only accepted by the corresponding refund adapter** in this example.

From the matrix above, we derive:

```java
interface PaymentFactory {
    ChargeGateway createChargeGateway();
    RefundGateway createRefundGateway();
}
```

This is the **creation contract**. It does not contain `placeOrder()`, `cancelOrder()`, or `approveRefund()` methods because those operations describe **business workflows**, not product types to be created.

### Why Not Put All Business Logic Inside the Factory?

Imagine a factory with a `placeOrderAndCharge(...)` method that validates the shopping cart, calculates promotions, charges payment, and updates the database itself. When a requirement changes the promotion-calculation policy, the factory must change even though **how the two payment adapters are created has not changed**. When adding a new provider, each concrete factory also risks duplicating the order-placement workflow.

That organization mixes **two reasons to change**: adding/modifying a *product family* and adding/modifying *business rules*. A separate application service keeps the business workflow unified and swaps only the adapters through the factory.

## 4. Complete Java Example: Factory Creates, Service Orchestrates

The following program simulates ACME/NOVA using in-memory classes. It demonstrates **one order placement and one cancellation**. There are no network requests or real payment gateway connections; printed messages are solely for observing call order.

The example uses `long amountMinor` for amounts in the **smallest currency unit**, avoiding floating-point numbers in the illustration. `PaymentReceipt` records the provider that performed the charge so the refund gateway can check compatibility.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class CreationFlowDemo {
    enum Provider { ACME, NOVA }

    // Business data saved after a successful charge.
    static final class PaymentReceipt {
        final Provider provider;
        final String orderId;
        final long amountMinor;

        PaymentReceipt(Provider provider, String orderId, long amountMinor) {
            this.provider = Objects.requireNonNull(provider);
            this.orderId = Objects.requireNonNull(orderId);
            this.amountMinor = amountMinor;
        }
    }

    // Abstract products: how the service uses the adapters.
    interface ChargeGateway {
        PaymentReceipt charge(String orderId, long amountMinor);
    }

    interface RefundGateway {
        void refund(PaymentReceipt receipt);
    }

    // Abstract Factory: specifies only how to create the two products.
    interface PaymentFactory {
        ChargeGateway createChargeGateway();
        RefundGateway createRefundGateway();
    }

    // Products belonging to the ACME family.
    static final class AcmeChargeGateway implements ChargeGateway {
        public PaymentReceipt charge(String orderId, long amountMinor) {
            System.out.println("ACME charges " + amountMinor);
            return new PaymentReceipt(Provider.ACME, orderId, amountMinor);
        }
    }

    static final class AcmeRefundGateway implements RefundGateway {
        public void refund(PaymentReceipt receipt) {
            requireProvider(receipt, Provider.ACME);
            System.out.println("ACME refunds " + receipt.amountMinor);
        }
    }

    // Products belonging to the NOVA family.
    static final class NovaChargeGateway implements ChargeGateway {
        public PaymentReceipt charge(String orderId, long amountMinor) {
            System.out.println("NOVA charges " + amountMinor);
            return new PaymentReceipt(Provider.NOVA, orderId, amountMinor);
        }
    }

    static final class NovaRefundGateway implements RefundGateway {
        public void refund(PaymentReceipt receipt) {
            requireProvider(receipt, Provider.NOVA);
            System.out.println("NOVA refunds " + receipt.amountMinor);
        }
    }

    static void requireProvider(
            PaymentReceipt receipt, Provider expected) {
        if (receipt == null || receipt.provider != expected) {
            throw new IllegalArgumentException(
                    "Receipt does not belong to provider " + expected);
        }
    }

    // Concrete factories: each class provides one column of the matrix.
    static final class AcmePaymentFactory implements PaymentFactory {
        public ChargeGateway createChargeGateway() {
            return new AcmeChargeGateway();
        }

        public RefundGateway createRefundGateway() {
            return new AcmeRefundGateway();
        }
    }

    static final class NovaPaymentFactory implements PaymentFactory {
        public ChargeGateway createChargeGateway() {
            return new NovaChargeGateway();
        }

        public RefundGateway createRefundGateway() {
            return new NovaRefundGateway();
        }
    }

    // Order storage is another dependency, independent of the payment family.
    interface OrderRepository {
        PaymentReceipt find(String orderId);
        void save(PaymentReceipt receipt);
        void remove(String orderId);
    }

    static final class InMemoryOrderRepository implements OrderRepository {
        private final Map<String, PaymentReceipt> receipts = new HashMap<>();

        public PaymentReceipt find(String orderId) {
            return receipts.get(orderId);
        }

        public void save(PaymentReceipt receipt) {
            receipts.put(receipt.orderId, receipt);
        }

        public void remove(String orderId) {
            receipts.remove(orderId);
        }
    }

    // Business orchestration: depends on interfaces, unaware of concrete adapter names.
    static final class OrderService {
        private final PaymentFactory factory;
        private final OrderRepository repository;

        OrderService(PaymentFactory factory, OrderRepository repository) {
            this.factory = Objects.requireNonNull(factory);
            this.repository = Objects.requireNonNull(repository);
        }

        PaymentReceipt placeOrder(String orderId, long amountMinor) {
            // Business rules live in the service.
            if (orderId == null || orderId.trim().isEmpty()) {
                throw new IllegalArgumentException("Missing order ID");
            }
            if (amountMinor <= 0) {
                throw new IllegalArgumentException("Amount must be positive");
            }
            if (repository.find(orderId) != null) {
                throw new IllegalStateException("Order has already been recorded");
            }

            // Factory only creates the adapter; service decides when to call it.
            ChargeGateway charge = factory.createChargeGateway();
            PaymentReceipt receipt = charge.charge(orderId, amountMinor);

            repository.save(receipt);
            System.out.println("Saved order " + orderId);
            return receipt;
        }

        void cancelOrder(String orderId) {
            // Rule: only orders with an existing receipt can be canceled.
            PaymentReceipt receipt = repository.find(orderId);
            if (receipt == null) {
                throw new IllegalStateException("Order not found");
            }

            RefundGateway refund = factory.createRefundGateway();
            refund.refund(receipt);

            // Only remove after the refund call finishes successfully.
            repository.remove(orderId);
            System.out.println("Canceled order " + orderId);
        }
    }

    // Composition root: the only place in the example that knows concrete factories.
    static PaymentFactory selectPaymentFactory(String providerCode) {
        if ("ACME".equalsIgnoreCase(providerCode)) {
            return new AcmePaymentFactory();
        }
        if ("NOVA".equalsIgnoreCase(providerCode)) {
            return new NovaPaymentFactory();
        }
        throw new IllegalArgumentException(
                "Unsupported provider: " + providerCode);
    }

    public static void main(String[] args) {
        String providerCode = args.length == 0 ? "ACME" : args[0];
        PaymentFactory factory = selectPaymentFactory(providerCode);
        OrderRepository repository = new InMemoryOrderRepository();
        OrderService orders = new OrderService(factory, repository);

        orders.placeOrder("ORDER-001", 125_000L);
        orders.cancelOrder("ORDER-001");
    }
}
```

Save to `CreationFlowDemo.java` and run with the JDK:

```bash
javac -encoding UTF-8 CreationFlowDemo.java
java CreationFlowDemo
```

Illustrative output with ACME:

```text
ACME charges 125000
Saved order ORDER-001
ACME refunds 125000
Canceled order ORDER-001
```

Run `java CreationFlowDemo NOVA` to swap the entire charge/refund processor pair to NOVA. **Not a single line in `OrderService` needs to change**.

Key observations:

1. **Family selection** occurs in `selectPaymentFactory(...)`, before the service executes business logic.
2. **The concrete factory** only creates `ChargeGateway` and `RefundGateway` for the right provider.
3. **`OrderService`** validates the order ID, amount, and order existence before invoking products.
4. **`OrderService`** dictates the sequence **charge → save receipt** and **refund → update state**.
5. **`OrderRepository`** is an independent dependency; there is no reason to put it into `PaymentFactory` if choosing a payment provider does not change the repository type.

**Limitations of the example:** the in-memory `HashMap` is only for demonstration, not durable storage or concurrency-safe. Simulated payment calls do not execute network transactions. In a real system, succeeding on the charge while failing to save the order requires recovery or reconciliation mechanisms; three consecutive statements cannot be treated as an atomic transaction.

## 5. What Happens When Business Logic Is Mistakenly Put in the Factory?

Consider a design carrying multiple responsibilities:

```java
// Illustrating a design direction prone to mixing responsibilities.
interface OverloadedPaymentFactory {
    PaymentReceipt placeOrderAndCharge(
            String orderId, long amountMinor);
    void cancelOrderAndRefund(String orderId);
}
```

If both ACME and NOVA concrete factories must validate amounts, query orders, charge, save state, and apply cancellation policies, business logic gets **duplicated across providers**. When adding a rule like "allow cancellation only within 24 hours," you risk editing multiple factories and ending up with unintended behavioral differences.

In a design with separated responsibilities:

- **Swap provider:** add a concrete factory and matching adapters; `OrderService` keeps orchestrating via the existing interfaces.
- **Change cancellation rules:** update policy in `OrderService` or a policy component used by the service; no need to touch product creation methods.
- **Change how adapters are instantiated:** the factory can switch from `new` to DI, prototype, or pooling without altering the order-placement workflow.

This separation aligns with the **Single Responsibility Principle**: each component should have a clear primary reason to change. This is a guiding principle, not a rule that every class may only have one method.

## 6. What Happens When the Service Instantiates Concrete Classes Itself?

Another approach that also causes excessive coupling:

```java
// Anti-pattern example in the orchestration layer:
// if (provider.equals("ACME")) {
//     charge = new AcmeChargeGateway();
// } else {
//     charge = new NovaChargeGateway();
// }
// ... run business logic ...
// if (provider.equals("ACME")) {
//     refund = new AcmeRefundGateway();
// } else {
//     refund = new NovaRefundGateway();
// }
```

The orchestration layer has to know concrete class names and risks picking the wrong family in two places. When adding NOVA or a third provider, order-processing logic must be modified. When testing the service, it is also harder to swap adapters with interface-based test doubles.

Instead, **select one factory at the configuration point** and inject it into the service. Orchestration methods call `createChargeGateway()` and `createRefundGateway()` without branching on provider name.

### Does Having Multiple Creation Methods Make a Factory an Orchestrator?

No. Abstract Factory inherently can declare multiple product-creation methods. The fact that a factory provides both `createChargeGateway()` and `createRefundGateway()` **does not mean** it is orchestrating the charge-then-refund workflow. Only when it decides **when to perform each business action**, conditional rules, and state updates are responsibilities mixed.

A concrete factory might also need to build dependencies in a technical order—for example, creating an HTTP client first and passing that client into an adapter. That is **product assembly**, not order-workflow orchestration.

## 7. Factory Scope and Business State

There is no mandatory rule that every request must create a new factory or every application must have a singleton factory. The scope for selecting a factory should align with **the scope over which products must stay compatible**:

| Context | Appropriate factory-selection scope | Note |
| --- | --- | --- |
| A system uses only ACME | Select at application wiring | Factory can be reused if thread-safe and configuration does not change |
| Tenants use different providers | Select per tenant or per request | Do not overwrite a shared factory variable while concurrent requests run |
| One order must charge/refund via the same provider | Store provider in the receipt and use the matching family on refund | Do not re-read "current default provider" if it may have changed |
| Factory holds a shared connection pool or HTTP client | Tie to the lifecycle of the resource owner | Clearly define who closes the factory and when |
| Adapter holds per-transaction state | Create or manage adapter per transaction scope | Do not carelessly share a mutable instance across transactions |

In the sample program, `OrderService` uses the **same factory** when placing and canceling an order. In a real system, a cancellation request may happen days later, after the default provider configuration has changed. Therefore, **the receipt must record the provider that charged the payment**, and the cancellation flow's composition point must select the matching factory based on the stored data. That is a decision about **work context**, not a reason to stuff the entire refund workflow into the factory.

## 8. Successful Creation Is Not Enough: Who Handles Errors and State?

Abstract Factory provides matching-family products, **but does not decide how the service handles business errors**. In the example:

| Situation | Primary handler | Reason |
| --- | --- | --- |
| Missing adapter configuration or missing credentials during creation | Concrete factory / configuration component | Problem belongs to supplying a ready-to-use product |
| Empty order ID, invalid amount | `OrderService` or domain rule | It is a rule of the order-placement operation |
| Adapter returns a charge error | Gateway represents integration error; service decides next step | Adapter knows protocol details; service knows order state |
| Charge succeeds but saving order fails | Orchestrator / application recovery mechanism | Requires reconciliation, compensation, controlled retry, or distributed transaction handling |
| Refund fails | Gateway describes error; service retains state and decides retry/reconciliation | Cannot assume the order was canceled successfully |
| Two adapters are created from two different families | Concrete factory and contract tests | Factory must satisfy the family compatibility contract |

In particular, **do not automatically refund inside every `catch` block** without knowing the final outcome of the charge call. In real payment systems, a timeout can occur after the provider has already processed the transaction. The service needs a reliable workflow with **idempotency keys**, status queries, reconciliation, or compensation depending on the provider's specification.

A design might divide duties like this: the gateway translates protocol errors into structured integration errors; the service decides order state and retry policy; the repository persists state; a reconciliation job resolves uncertain outcomes. The factory is only responsible for creating gateways with consistent configuration.

## 9. Testing Each Responsibility Differently

Because the factory and the service have different goals, **tests also need to focus on different contracts**.

### Testing the Factory and Product Family

For each concrete factory, verify:

1. `createChargeGateway()` and `createRefundGateway()` return objects satisfying the required interfaces.
2. Products from the same factory use the right configuration context: provider, environment, merchant account, or protocol version.
3. The two products interoperate properly: a receipt created by the charge gateway is accepted by the refund gateway **of the same family**.
4. Mixed-family cases are detected, or have explicit conversion rules if the business actually supports them.

With `CreationFlowDemo`, you can test a mismatched-family case:

```java
// Illustrating a check that can be placed inside a method of CreationFlowDemo.
PaymentReceipt fromAcme =
        new AcmeChargeGateway().charge("DEMO", 100L);

try {
    new NovaRefundGateway().refund(fromAcme);
    throw new AssertionError("Accepted receipt from wrong provider");
} catch (IllegalArgumentException expected) {
    // Contract of the example: NOVA rejects ACME receipts.
}
```

### Testing `OrderService`

For the service, you can replace the factory and repository with **test doubles** to verify call order and business conditions:

- Invalid order IDs and amounts must be rejected **before calling charge**.
- If charging fails, the service does not record the order as paid.
- If refunding fails, the service does not delete state still needed for follow-up handling.
- When placement and cancellation succeed, the service calls the right gateways and repository in the designed order.
- Swapping `AcmePaymentFactory` for `NovaPaymentFactory` requires no changes to `OrderService` code.

These service tests **do not replace** integration tests of the real gateway pair. Test doubles verify **orchestration flow**, while testing real products verifies **compatibility and integration behavior**.

## 10. Common Misconceptions

**"If a factory can create a product, it should invoke the business method right away."** Just because a factory creates a `ChargeGateway` does not mean it should charge immediately. Charging should happen only when the workflow has satisfied business preconditions.

**"Every `new` must live inside Abstract Factory."** Not necessarily. DTOs, value objects, or independent dependencies can be created in whatever way fits their context. Abstract Factory is specifically useful when **multiple product types must be selected consistently as a family**.

**"Business orchestration is just chaining calls, so it can live anywhere."** Ordering, preconditions, errors, retries, and state updates are the core of a use case. Putting them inside the factory shifts its focus and makes maintenance harder.

**"Using Abstract Factory automatically handles transaction errors."** No. The factory creates suitable adapters; transactions, compensation, idempotency, and reconciliation are separate concerns that must be solved according to the system's contract.

**"A factory must create all products at the same time."** No. Creation methods can be called when needed. However, if products in the same transaction depend on shared configuration or a shared session, the factory must keep that context consistent.

**"Two instances of the same factory class are always compatible."** Not necessarily. Two factories of the same class configured with different merchant accounts, sandbox vs. production environments, or session info can still produce products that cannot work together. Configuration scope must be defined accurately.

## 11. Applied Exercise

An application supports exporting reports to two storage providers, **Cloud A** and **Cloud B**. Each provider requires a `FileUploader` and a `ShareLinkGenerator` capable of working against the same storage system. The business workflow requires checking export permissions, generating content, uploading the file, obtaining a share link, and writing an audit log.

Identify:

1. **Which product types** should belong in `StorageFactory`, and why must they belong to the same family?
2. Which component should own the steps **permission check, report generation, file upload, link creation, and audit logging**?
3. Why shouldn't `StorageFactory.createUploader()` automatically check user permissions and write an export audit log?
4. When uploading the file succeeds but generating the link fails, which component decides whether to retry, delete the file, or mark the report for follow-up?
5. If a report was uploaded to Cloud A but the default configuration later switches to Cloud B, what information should regenerating the link rely on?

**Solution guide:** `StorageFactory` provides `createUploader()` and `createShareLinkGenerator()` for the same provider; an `ExportReportService` orchestrates business conditions, upload order, link generation, and state updates. The upload result should store the **provider and file identifier** so subsequent processing selects the right family even if the default configuration has changed. Error recovery belongs to the workflow, while each adapter handles communicating with its concrete provider.

## Summary

In Abstract Factory, **product creation** and **business orchestration** are two related yet distinct responsibilities. Abstract Factory supplies products of the **right types, right family, and right configuration**; the application service decides **when to use products, in what order, under which business rules, and how to handle outcomes**.

A clear creation flow typically runs from the **composition root selecting a concrete factory**, to the **service receiving the factory via its abstraction**, and then the **service creating and using products in each business step**. Maintaining that boundary ensures adding a new product family primarily affects startup wiring and adapters, while changes to business workflows stay focused in the orchestration layer; both can be tested separately against appropriate contracts.
