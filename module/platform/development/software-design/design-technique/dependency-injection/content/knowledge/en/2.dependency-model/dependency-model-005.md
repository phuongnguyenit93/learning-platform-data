# Distinguishing Collaborating Services From Per-Call Input Data

When designing a class in Java, you often see `CustomerRepository`, `PaymentGateway`, `customerId`, and `amount` all appearing in method or constructor signatures. They all relate to the class's work, yet **they do not play the same role**:

- A **collaborating service (collaborator)** provides a capability or behavior the object needs to perform its work: querying data, sending notifications, calculating prices by policy, getting the current time...
- **Per-call input data** describes *the specific work for this invocation*: the customer ID to look up, the amount to pay, the delivery address, the timestamp chosen by the user...

In Dependency Injection (DI), we typically **pass required collaborators into the constructor** and **pass operation data as method parameters**. This separation lets a single service object be reused across many requests, while creating and wiring collaborators is moved to the *composition root* in the spirit of Inversion of Control (IoC).

> The rule above is a design starting point, not a classification based on Java types: a `String` can be configuration living alongside the object, while an object implementing an interface may be chosen separately per call. You must examine the **actual role and lifecycle**.

## 1. Two Roles in One Call

Suppose the system needs to generate a shipping quote:

```text
                        Wired at startup
                  ┌─────────────────────────────┐
                  │ Composition root            │
                  │ new StandardRatePolicy()    │
                  │ new ShippingQuoteService(…) │
                  └──────────────┬──────────────┘
                                 │ injects collaborator
                                 ▼
                      ┌──────────────────────┐
QuoteRequest A ──────►│ ShippingQuoteService │──────► Quote A
QuoteRequest B ──────►│                      │──────► Quote B
                      └──────────┬───────────┘
                                 │ calls behavior
                                 ▼
                          RatePolicy
```

`ShippingQuoteService` needs a `RatePolicy` to calculate rates. That is a collaboration relationship: the service uses behavior provided by the policy, while deciding which implementation to use lies at the wiring site. By contrast, delivery zone and package weight change with each request; those are data for the `quote(...)` call.

| Question | Collaborating service | Per-call input data |
|---|---|---|
| What does it answer? | **How / using which capability should it be done?** | **For which case / with which values should it be done?** |
| Examples | `RatePolicy`, `OrderRepository`, `Clock` | `QuoteRequest`, `orderId`, `requestedAt` |
| Who usually provides it? | Composition root, factory, or an object-managing scope | Caller of the operation, usually from an upstream request or use case |
| Where is it usually placed? | `private final` field, received via constructor if needed across the object's lifecycle | Local variables and method parameters |
| Lifetime | Follows the lifecycle of the collaborator and the object using it | Within one specific invocation |
| How it varies in tests | Pass a different fake/stub to control behavior | Pass different input values to test cases |

The word "dependency" has two easily confused meanings: broadly, a function also depends on its input data to compute a result; however, when discussing **dependency injection between components**, we mainly talk about supplying required collaborators or resources from outside. Just because an object is a parameter does not mean it should by default be registered in a DI container.

## 2. Plain Java Example: Injecting Behavior, Passing Data

The following example uses Java 17 or later. Save everything in `ShippingQuoteDemo.java`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class ShippingQuoteDemo {

    // Data specific to each quote request.
    record QuoteRequest(String zone, int weightGrams) {
        QuoteRequest {
            Objects.requireNonNull(zone, "zone");
            if (zone.isBlank() || weightGrams <= 0) {
                throw new IllegalArgumentException("Invalid quote request");
            }
        }
    }

    record Quote(BigDecimal amount, String currency) {}

    // Collaborator contract: provides rate calculation behavior.
    @FunctionalInterface
    interface RatePolicy {
        BigDecimal calculate(String zone, int weightGrams);
    }

    static final class StandardRatePolicy implements RatePolicy {
        @Override
        public BigDecimal calculate(String zone, int weightGrams) {
            BigDecimal base = switch (zone) {
                case "LOCAL" -> new BigDecimal("10000");
                case "REMOTE" -> new BigDecimal("20000");
                default -> throw new IllegalArgumentException("Unknown zone");
            };
            return base.add(
                BigDecimal.valueOf(weightGrams).multiply(new BigDecimal("5"))
            );
        }
    }

    static final class ShippingQuoteService {
        private final RatePolicy ratePolicy;

        // Constructor injection: receives required collaborator once.
        ShippingQuoteService(RatePolicy ratePolicy) {
            this.ratePolicy = Objects.requireNonNull(ratePolicy, "ratePolicy");
        }

        // Data that changes per call.
        Quote quote(QuoteRequest request) {
            Objects.requireNonNull(request, "request");
            BigDecimal amount =
                ratePolicy.calculate(request.zone(), request.weightGrams());
            return new Quote(amount, "VND");
        }
    }

    public static void main(String[] args) {
        // Minimal composition root: creates and wires the objects.
        RatePolicy policy = new StandardRatePolicy();
        ShippingQuoteService service = new ShippingQuoteService(policy);

        System.out.println(service.quote(new QuoteRequest("LOCAL", 500)));
        System.out.println(service.quote(new QuoteRequest("REMOTE", 750)));
    }
}
```

Run:

```bash
javac ShippingQuoteDemo.java
java ShippingQuoteDemo
```

Output:

```text
Quote[amount=12500, currency=VND]
Quote[amount=23750, currency=VND]
```

To read the design intent accurately, trace the three boundaries:

1. **`main` chooses the policy implementation.** It creates `StandardRatePolicy` and passes it to the constructor. `ShippingQuoteService` knows only the `RatePolicy` contract and does not need to know how the policy is created.
2. **`quote(request)` receives the scenario to process.** Two calls use *the same* `ShippingQuoteService`, yet have different `QuoteRequest`s. The service does not store `zone` and `weightGrams` as object state.
3. **`Quote` is output data.** It is created separately for each call; the result does not need to be injected back into the service.

In this example, `StandardRatePolicy` holds no state and can be shared. That suits the current implementation, yet **"collaborator" does not mean "singleton"**: a repository, unit of work, or other resource may require a shorter scope. Scope must follow access safety and resource ownership.

## 3. Why Not Put Per-Call Data Into a Shared Service's Constructor?

A poorly suited design forces `ShippingQuoteService` to store the request currently being processed:

```java
// Pattern to avoid if the service is reused across multiple requests.
final class ProblematicQuoteService {
    private final RatePolicy ratePolicy;
    private QuoteRequest currentRequest;

    ProblematicQuoteService(RatePolicy ratePolicy) {
        this.ratePolicy = ratePolicy;
    }

    Quote quote(QuoteRequest request) {
        this.currentRequest = request;
        return new Quote(
            ratePolicy.calculate(
                currentRequest.zone(), currentRequest.weightGrams()
            ),
            "VND"
        );
    }
}
```

In a shared service, two threads can overwrite each other's `currentRequest`. Even when the program runs sequentially, this field introduces unnecessary state and makes it harder to reason about whether one call depends on the previous call.

Another variant is creating `ShippingQuoteService(policy, request)` for **each quote** and then calling `quote()`. That is not automatically wrong: it can fit a *command object* intentionally designed to live only once. However, if the goal is a **reusable business service**, passing `request` to `quote(request)` expresses the contract more clearly and avoids recreating the service.

Conversely, creating the collaborator inside each invocation also removes external control:

```java
Quote quote(QuoteRequest request) {
    RatePolicy policy = new StandardRatePolicy(); // Hardcoded implementation.
    return new Quote(
        policy.calculate(request.zone(), request.weightGrams()), "VND"
    );
}
```

This snippet still produces the right result for a simple requirement, but when the pricing formula changes or a stub is needed in tests, you have to modify or bypass production code. If `RatePolicy` is a required, stable dependency of the service, constructor injection is the clearer choice.

## 4. Testing Both Aspects Independently Without a DI Container

Because `ShippingQuoteService` receives `RatePolicy` via its constructor, the implementation can be replaced with a stub to verify *data flow*, independently of the real pricing formula.

Save the following in `ShippingQuoteServiceCheck.java` in the same directory as the example file:

```java
import java.math.BigDecimal;

public final class ShippingQuoteServiceCheck {
    public static void main(String[] args) {
        ShippingQuoteDemo.RatePolicy stub = (zone, weightGrams) -> {
            if (!"REMOTE".equals(zone) || weightGrams != 750) {
                throw new AssertionError("Wrong per-call input");
            }
            return new BigDecimal("35000");
        };

        var service = new ShippingQuoteDemo.ShippingQuoteService(stub);
        var request = new ShippingQuoteDemo.QuoteRequest("REMOTE", 750);

        var result = service.quote(request);

        if (result.amount().compareTo(new BigDecimal("35000")) != 0) {
            throw new AssertionError("Wrong amount");
        }
        if (!"VND".equals(result.currency())) {
            throw new AssertionError("Wrong currency");
        }
        System.out.println("PASS");
    }
}
```

```bash
javac ShippingQuoteDemo.java ShippingQuoteServiceCheck.java
java ShippingQuoteServiceCheck
```

This check verifies two distinct things:

- The stub is **injected** as a collaborator and determines the returned rate; the service does not silently instantiate a separate `StandardRatePolicy`.
- `zone` and `weightGrams` from the **current call** are forwarded properly to the collaborator, rather than being hardcoded in the constructor or taken from a prior call's state.

To test the actual shipping rate algorithm, test `StandardRatePolicy` separately with boundary zones and weights. When separating behavior from data this way, each test has a clear subject of responsibility.

## 5. Cases Commonly Misclassified

| Component | Role-based interpretation | Typically suitable way to pass |
|---|---|---|
| `CustomerRepository` querying customers | Collaborator providing query behavior | Constructor of the service using the repository |
| `customerId` of the customer being viewed | Data identifying the target of this operation | `findCustomer(customerId)` |
| `Clock` determining "now" | Collaborator providing a time source, swappable in tests | Constructor if the service needs a time source |
| `Instant requestedAt` sent by client | Timestamp data belonging to a specific request | Method parameter or DTO |
| `EmailSender` | Collaborator performing delivery | Constructor, or a scoped provisioning mechanism |
| `emailAddress`, `messageBody` | Data for a single send operation | `send(address, body)` |
| `Locale` selected per HTTP request | Contextual data of the call | Request DTO/parameter |
| `Locale` fixed for a specially configured service | Configuration value of the object | Constructor is reasonable, even though it is not a behavioral service |
| `Connection` or a unit of work | Collaborator/resource with bounded lifetime | Provided by scope or factory, closed by the proper owner |
| `Comparator` chosen by caller for a specific operation | Behavior supplied *per call* | Can be passed directly to the method |

**Do not rely on superficial cues** such as "interfaces are services, records are data", "objects are injected, primitives are parameters", or "anything mockable must always go into the constructor". A `Predicate` is behavior, yet it can be a per-query strategy; an immutable configuration is data, yet it may need to be passed at object creation.

A helpful question is: **Who has the authority to choose this value or implementation, and is that choice expected to change between two consecutive calls on the same service?**

- If the composition root chooses an implementation for the service to rely on long-term, constructor injection usually expresses that intent well.
- If the caller chooses information specific to the current operation, pass that information with the call.
- If the caller genuinely chooses a **behavioral strategy** per call, method injection (passing a collaborator as a method parameter) can also be right. There is no need to force every collaborator into the constructor.
- If a resource is only valid within a request or transaction, ensure the consuming service's lifetime does not exceed the resource's lifetime, or use a provider/factory to obtain the resource at the right moment.

## 6. Relation to IoC, Composition Root, and Scope

**Inversion of Control** here lies in the fact that `ShippingQuoteService` does not decide how to instantiate `RatePolicy`. In a small app, `main` acts as the composition root; in a larger app, the composition root may use a DI container to assemble the *object graph*. Using a container does not change the distinction between collaborators and per-request data.

You can picture two information flows:

```text
Wiring flow (usually changes infrequently)
  composition root ──► RatePolicy ──► ShippingQuoteService

Execution flow (repeats per request)
  caller ──► QuoteRequest ──► ShippingQuoteService.quote(…) ──► Quote
```

If each HTTP request provides a new `QuoteRequest`, **there is no need to register `QuoteRequest` as a singleton bean**. The request itself can be immutable data flowing through the relevant calls. Needing a request-scoped component is a separate infrastructure and lifecycle decision; it does not turn every request data field into a service.

In particular, avoid injecting a short-lived object into a long-lived service and storing it directly for use after its scope ends. For instance, a transaction-bound connection may no longer be valid on the next call. In that case, redesign the scope or inject a factory/provider to obtain the connection within the operation's boundary, while closing the resource according to its ownership rules. Scope mechanics differ between plain Java and specific containers, yet this lifecycle principle stays the same.

## 7. How to Decide Yourself When Designing an API

When a class needs a value `X`, answer in order:

1. **Does `X` provide behavior/a resource or describe a specific request?** If it is an ID, quantity, request payload, or caller-chosen filter, start with an operation parameter.
2. **Who chooses `X`?** If the wiring component chooses the implementation, prefer supplying it from outside; if the caller chooses per business invocation, keep the choice with the caller.
3. **Does `X` change between two calls on the same object?** If so, storing it in a field of a shared service usually complicates state and concurrency.
4. **How long does `X` live and who is responsible for releasing it?** If it is a short-lived resource, design a scope/factory or controlled parameter passing; do not default to singleton.
5. **What do tests need to vary?** To swap query/calculation/sending behavior, inject an appropriate fake. To test multiple business cases, vary input values.

### Short Exercise

Consider the signature:

```java
final class OrderService {
    // TODO: design the constructor and order placement method.
}
```

Placing an order needs `InventoryGateway` to check stock, `Clock` to record creation time, plus `customerId`, `sku`, and `quantity` from the current order. One reasonable design:

```java
final class OrderService {
    private final InventoryGateway inventory;
    private final Clock clock;

    OrderService(InventoryGateway inventory, Clock clock) {
        this.inventory = Objects.requireNonNull(inventory);
        this.clock = Objects.requireNonNull(clock);
    }

    OrderReceipt place(String customerId, String sku, int quantity) {
        // Validate input data and stock, create the order using clock.instant().
        // Return the details of the newly created order.
        throw new UnsupportedOperationException("Exercise");
    }
}
```

`InventoryGateway` and `Clock` are collaborators; `customerId`, `sku`, and `quantity` are per-call data. The snippet above illustrates only **the signature and placement of dependencies**, not the order-processing implementation. For a requirement that picks `InventoryGateway` per marketplace, you could also consider a factory or method injection instead of assuming one fixed gateway.

## Takeaways

- A **collaborator** answers "which capability is needed to process?"; **per-call input** answers "which specific request is being processed?".
- Constructor injection fits required collaborators chosen at wiring time; method parameters fit data that varies per call.
- Scope and lifecycle are independent decisions: a collaborator is not necessarily a singleton, and an input is not necessarily a primitive or DTO.
- You can verify the design in plain Java: replace collaborators with stubs, vary inputs per test case, and observe that the service remains reusable without holding unnecessary request state.
