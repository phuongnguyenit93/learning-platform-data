# Keeping Business Selection Rules Separate from Container Registration Details

## Learning objectives

After this lesson, you can:

- Distinguish **business decisions selecting behavior** from **technical decisions selecting and registering implementations** in Dependency Injection (DI).
- Place per-request selection rules in a **policy/strategy with a clear contract**, while the composition root wires the corresponding implementations.
- Design a **business-typed mapping** rather than letting services call `container.resolve(...)`, `getBean(...)`, or know bean names.
- Use **constructor injection** to test both selection policy and dispatching to implementations using plain Java.
- Handle new options, fallbacks, runtime configuration, scope, and lifecycles without leaking DI container details into business classes.

This lesson belongs to the **Component Selection** chapter in the **Dependency Injection and Inversion of Control (IoC)** module. DI separates **using dependencies** from **creating and wiring objects**. When a system has multiple implementations of the same interface, that separation stays durable only if we define clearly **who makes the choice and by what criteria**.

## 1. Two distinct kinds of selection

Suppose an application supports two shipping methods:

- `STANDARD`: standard delivery.
- `EXPRESS`: express delivery.

The application may decide **express delivery applies when an order is marked urgent or its total reaches a priority threshold**. That is a **business rule**; it changes according to product policy and does not depend on Spring or any framework.

Meanwhile, at startup, the application needs to know:

- which implementation/adapter executes `STANDARD`;
- which implementation/adapter executes `EXPRESS`;
- what configuration, clients, and scopes each adapter uses.

These are **technical wiring decisions**, handled by the composition root or DI container configuration.

| Question | Business selection rule | Implementation selection/registration |
| --- | --- | --- |
| What does it decide? | Does this order need `STANDARD` or `EXPRESS`? | Which object implements `STANDARD` and `EXPRESS`? |
| Based on what? | Order attributes, urgent flag, priority policy, business conditions | Runtime environment, endpoints, credentials, infrastructure config, scope |
| When does it happen? | Usually **every time a request is processed** | Usually at **startup/wiring** or when a scope is created |
| Who should know? | Policy and business orchestration components | Composition root, adapters, DI container |
| How is the result represented? | A business concept such as `DeliveryMode.EXPRESS` | An instance typed `DeliveryGateway`, factory, or concrete adapter |
| How is it tested? | Business input/output test cases | Mapping and wiring checks; fakes for unit tests |

A number such as a **500,000 VND threshold** may come from a config file, yet **the rule using that threshold to choose express shipping** remains business logic. Where configuration is stored and where the rule executes are two separate concerns.

## 2. Why not use the container as a business selector?

A common pattern is letting a service both evaluate order conditions and ask a container for the implementation:

```java
// Illustrative counter-example: Container is a hypothetical API, not a standard Java class.
class WrongDispatchService {
    private final Container container;

    WrongDispatchService(Container container) {
        this.container = container;
    }

    String dispatch(Order order) {
        if (order.urgent || order.totalVnd >= 500_000L) {
            return container.resolve(ExpressDeliveryGateway.class).dispatch(order);
        }
        return container.resolve(StandardDeliveryGateway.class).dispatch(order);
    }
}
```

`WrongDispatchService` knows **three kinds of details** simultaneously: business conditions, concrete implementation class names, and the dependency-resolution API. Replacing `Container` with `ApplicationContext` or `ServiceProvider` still leaves a **Service Locator** inside business code.

This design causes several consequences:

- The constructor only says the service needs `Container`, **hiding the two delivery capabilities** actually used.
- Swapping the standard implementation for a different carrier forces editing service code or coupling the service to container registration details.
- Testing a business branch requires simulating the container and bean registration/lookup instead of passing two independent fakes.
- A request might hit a missing-bean error only when its branch executes, making missing startup configuration harder to spot early.
- Whether `resolve(...)` returns a new or shared object can depend on hidden scopes, making state and resource management unpredictable.

**The container itself is not the problem.** A container fits at the wiring boundary. The problem is pushing **technical object lookup mechanics** down into where **business decisions** are made.

Another superficial fix is putting `if (order.urgent)` inside bean registration code. If `urgent` exists **per order**, choosing **one fixed bean at startup** cannot replace per-request decisions. The rule must run when the data it needs is available.

## 3. Separating three responsibilities with narrow contracts

We divide delivery handling into three roles:

1. **`DeliverySelectionPolicy`** decides which *method* to use from order data, returning `DeliveryMode` in the domain language.
2. **`DeliveryRoutes`** maps a `DeliveryMode` to a **pre-wired `DeliveryGateway`**. This interface serves only delivery capabilities and cannot resolve arbitrary application services.
3. **`OrderDispatchService`** coordinates: calls the policy, fetches the corresponding gateway, and invokes it. It never creates, configures, or queries a container.

```mermaid
flowchart TB
    M["Main / composition root"] -->|"creates and injects"| S["OrderDispatchService"]
    M -->|"creates and injects"| P["DeliverySelectionPolicy"]
    M -->|"creates and injects"| R["DeliveryRoutes"]
    S -->|"select(order)"| P
    P -.->|"returns DeliveryMode"| S
    S -->|"forMode(mode)"| R
    R -->|"maps STANDARD"| G1["StandardDeliveryGateway"]
    R -->|"maps EXPRESS"| G2["ExpressDeliveryGateway"]
    S -.->|"calls dispatch on selected gateway"| G1
    S -.->|"calls dispatch on selected gateway"| G2
```

**How to read the diagram:** `OrderDispatchService` depends on **two stable contracts** (`DeliverySelectionPolicy`, `DeliveryRoutes`). It does not depend directly on `StandardDeliveryGateway` or `ExpressDeliveryGateway`. The dashed arrow from the policy indicates a **return value**, not a long-lived object reference. Concrete gateways are chosen and wired into routes at `Main`.

In practice, you could also use a `Map<DeliveryMode, DeliveryGateway>` constructed at the wiring point. This lesson uses the `DeliveryRoutes` interface to **make mapping responsibility and missing-option errors explicit**. Unlike a general container, it only resolves gateways by a **typed domain concept**, never accepting `Class<T>` or arbitrary bean names.

## 4. Complete plain Java example

The example below simulates dispatching orders to standard and express processors by printing to the console. It creates no real waybills and calls no external carriers. All implementations and policies are wired via **constructor injection**.

Save the entire code as **`Main.java`** (JDK 8 or later):

```java
import java.util.Objects;

// This is domain language, not framework bean names.
enum DeliveryMode {
    STANDARD, EXPRESS
}

// Information known when a specific order arrives.
final class Order {
    final String id;
    final long totalVnd;
    final boolean urgent;

    Order(String id, long totalVnd, boolean urgent) {
        this.id = Objects.requireNonNull(id, "id");
        if (id.trim().isEmpty() || totalVnd <= 0) {
            throw new IllegalArgumentException("id and totalVnd must be valid");
        }
        this.totalVnd = totalVnd;
        this.urgent = urgent;
    }
}

// Business rule decides ONLY THE MODE.
interface DeliverySelectionPolicy {
    DeliveryMode select(Order order);
}

final class ThresholdDeliveryPolicy implements DeliverySelectionPolicy {
    private final long expressFromVnd;

    ThresholdDeliveryPolicy(long expressFromVnd) {
        if (expressFromVnd <= 0) {
            throw new IllegalArgumentException("expressFromVnd must be positive");
        }
        this.expressFromVnd = expressFromVnd;
    }

    @Override
    public DeliveryMode select(Order order) {
        Objects.requireNonNull(order, "order");
        return order.urgent || order.totalVnd >= expressFromVnd
                ? DeliveryMode.EXPRESS : DeliveryMode.STANDARD;
    }
}

// Shared behavior the service needs, without requiring implementation classes.
interface DeliveryGateway {
    String dispatch(Order order);
}

// Simulated implementations; do not access real shipping services.
final class StandardDeliveryGateway implements DeliveryGateway {
    @Override
    public String dispatch(Order order) {
        System.out.println("[DEMO] Dispatching STANDARD for " + order.id);
        return "STD-" + order.id;
    }
}

final class ExpressDeliveryGateway implements DeliveryGateway {
    @Override
    public String dispatch(Order order) {
        System.out.println("[DEMO] Dispatching EXPRESS for " + order.id);
        return "EXP-" + order.id;
    }
}

// Typed mapping contract, dedicated to delivery capability.
interface DeliveryRoutes {
    DeliveryGateway forMode(DeliveryMode mode);
}

final class FixedDeliveryRoutes implements DeliveryRoutes {
    private final DeliveryGateway standard;
    private final DeliveryGateway express;

    FixedDeliveryRoutes(DeliveryGateway standard, DeliveryGateway express) {
        this.standard = Objects.requireNonNull(standard, "standard");
        this.express = Objects.requireNonNull(express, "express");
    }

    @Override
    public DeliveryGateway forMode(DeliveryMode mode) {
        Objects.requireNonNull(mode, "mode");
        switch (mode) {
            case STANDARD:
                return standard;
            case EXPRESS:
                return express;
            default:
                // Fail clearly if policy returns an unsupported mode.
                throw new IllegalArgumentException("Mode not configured: " + mode);
        }
    }
}

final class DispatchResult {
    final DeliveryMode mode;
    final String trackingCode;

    DispatchResult(DeliveryMode mode, String trackingCode) {
        this.mode = Objects.requireNonNull(mode, "mode");
        this.trackingCode = Objects.requireNonNull(trackingCode, "trackingCode");
    }
}

// Consumer orchestrates contracts without container or bean names.
final class OrderDispatchService {
    private final DeliverySelectionPolicy policy;
    private final DeliveryRoutes routes;

    OrderDispatchService(DeliverySelectionPolicy policy, DeliveryRoutes routes) {
        this.policy = Objects.requireNonNull(policy, "policy");
        this.routes = Objects.requireNonNull(routes, "routes");
    }

    DispatchResult dispatch(Order order) {
        Objects.requireNonNull(order, "order");
        DeliveryMode mode = Objects.requireNonNull(
                policy.select(order), "mode returned by policy");
        DeliveryGateway gateway = Objects.requireNonNull(
                routes.forMode(mode), "gateway for mode " + mode);
        String trackingCode = gateway.dispatch(order);
        return new DispatchResult(mode, trackingCode);
    }
}

// Wiring point: picks implementations and configures threshold.
public class Main {
    public static void main(String[] args) {
        long expressFromVnd = 500_000L;
        DeliverySelectionPolicy policy =
                new ThresholdDeliveryPolicy(expressFromVnd);

        DeliveryGateway standard = new StandardDeliveryGateway();
        DeliveryGateway express = new ExpressDeliveryGateway();
        DeliveryRoutes routes = new FixedDeliveryRoutes(standard, express);

        OrderDispatchService service = new OrderDispatchService(policy, routes);
        print(service.dispatch(new Order("DH-100", 200_000L, false)));
        print(service.dispatch(new Order("DH-200", 600_000L, false)));
        print(service.dispatch(new Order("DH-300", 80_000L, true)));
    }

    private static void print(DispatchResult result) {
        System.out.println(result.mode + " | tracking=" + result.trackingCode);
    }
}
```

Compile and run:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output:

```text
[DEMO] Dispatching STANDARD for DH-100
STANDARD | tracking=STD-DH-100
[DEMO] Dispatching EXPRESS for DH-200
EXPRESS | tracking=EXP-DH-200
[DEMO] Dispatching EXPRESS for DH-300
EXPRESS | tracking=EXP-DH-300
```

### Reading the processing flow by responsibility

1. `Main` chooses `ThresholdDeliveryPolicy` with threshold `500_000L`. **The threshold value** is the policy's configuration; **the mode-selection expression** lives inside `select(...)`.
2. `Main` creates `StandardDeliveryGateway` and `ExpressDeliveryGateway`, placing them into `FixedDeliveryRoutes`.
3. `Main` passes `policy` and `routes` to `OrderDispatchService`'s constructor. This is **constructor injection in plain Java**.
4. When an order arrives, `policy.select(order)` computes `DeliveryMode` from **that order's data**.
5. `routes.forMode(mode)` returns the **pre-wired gateway instance** for the mode. The service calls `gateway.dispatch(order)` without knowing gateway class names.
6. `DispatchResult` holds the chosen mode and returned tracking code. It is output data, not a dependency registered in a DI container.

Across all three calls, **the same `OrderDispatchService`** is reused while delivery methods vary per order. `Main` does not need to register new beans whenever an urgent order arrives. Conversely, the service never calls `new ExpressDeliveryGateway()` per request.

### Important boundary in the object graph

```mermaid
flowchart LR
    S["service : OrderDispatchService"] -->|"policy"| P["policy : ThresholdDeliveryPolicy"]
    S -->|"routes"| R["routes : FixedDeliveryRoutes"]
    R -->|"STANDARD"| A["standard : StandardDeliveryGateway"]
    R -->|"EXPRESS"| B["express : ExpressDeliveryGateway"]
```

These edges are **stable instance references** once wired. During processing, the policy returns a `DeliveryMode` value; the service uses the matching gateway **for that invocation**, without storing `currentMode` or `currentOrder` in shared fields. The instance graph does not need to be rebuilt on each mode selection.

## 5. Where are implementation names or bean names allowed?

**The composition root** may know `StandardDeliveryGateway` or `ExpressDeliveryGateway`, because it is responsible for creating and connecting instances. When moving to a DI container, that section becomes component registration and qualifier configuration.

The conceptual registration snippet below is **pseudocode**, not any specific framework's API:

```text
bootstrap:
    standardGateway = container.resolve("standard-delivery")
    expressGateway  = container.resolve("express-delivery")
    routes = FixedDeliveryRoutes(standardGateway, expressGateway)
    policy = ThresholdDeliveryPolicy(config.expressThreshold)
    service = OrderDispatchService(policy, routes)
```

Here the container is used **at the startup boundary**. Business logic still receives only `DeliverySelectionPolicy` and `DeliveryRoutes`. If the bean name changes from `"express-delivery"` to `"priority-shipping"`, we edit configuration/wiring without touching `OrderDispatchService` or priority threshold rules.

Annotations like `@Qualifier`, `@Named`, or profile-based component selection help **distinguish multiple beans sharing an interface** at wiring time. They do not express business selection rules depending on **per-order data**. A fixed `@Qualifier("express")` on a constructor normally means **this consumer always receives the express bean**, not that the framework switches beans automatically whenever `order.urgent` changes.

Some frameworks offer factories, providers, or dynamic scopes to supply implementations by context. Even with those features, the policy should still define *why an option is selected*, while adapters/containers handle *creating and providing the matching object*.

## 6. When business rules change, what changes?

Suppose the product changes its policy: only orders **marked urgent** get express shipping, removing the order-value threshold. We can write another policy:

```java
// Can be placed alongside classes in Main.java if experimenting.
final class UrgentOnlyDeliveryPolicy implements DeliverySelectionPolicy {
    @Override
    public DeliveryMode select(Order order) {
        Objects.requireNonNull(order, "order");
        return order.urgent ? DeliveryMode.EXPRESS : DeliveryMode.STANDARD;
    }
}
```

Then just select the new policy at the composition root:

```java
DeliverySelectionPolicy policy = new UrgentOnlyDeliveryPolicy();
OrderDispatchService service = new OrderDispatchService(policy, routes);
```

`routes` and both gateways remain unchanged. For a **non-urgent** `600_000 VND` order, the new policy returns `STANDARD` instead of `EXPRESS`. That is a **business rule** change, not a bean identity or container registration change.

If you need to switch the **express carrier** while keeping urgent/threshold rules, go the opposite direction: swap the implementation `FixedDeliveryRoutes` uses for `EXPRESS`, leaving the policy untouched.

| Type of change | Component to revisit | Components usually unchanged |
| --- | --- | --- |
| Lower priority threshold from 500,000 to 300,000 VND | Config value passed to policy; update boundary tests | `DeliveryRoutes`, gateway interface |
| Only urgent orders qualify for express | `DeliverySelectionPolicy` and rule tests | Mode-to-gateway mapping |
| Switch express delivery partner | Adapter/gateway wired under `EXPRESS` | `DeliveryMode` selection policy |
| Replace console demo with real API client | Gateway implementation, client config, close ownership | `OrderDispatchService`, policy |
| Add a new delivery mode | Domain model, policy, catalog/routes, adapter, and tests | Boundary between selection and wiring |

In systems whose rules vary by day, region, or tenant, a policy can accept **request data** and an explicit config source. That still does not justify calling `container.getBean(...)` inside the policy. Keep business decisions expressed in **testable, explainable conditions**.

## 7. Testing selection and forwarding in plain Java

To verify the service dispatches to **the right implementation** without real shipping, replace both gateways with call-recording objects. Tests use the real policy to verify the threshold and urgent flag, and fakes to confirm routes dispatch to the right object.

Save the following in **`SelectionCheck.java`** next to `Main.java`:

```java
public class SelectionCheck {
    static final class RecordingGateway implements DeliveryGateway {
        final String prefix;
        int calls;
        String lastOrderId;

        RecordingGateway(String prefix) {
            this.prefix = prefix;
        }

        @Override
        public String dispatch(Order order) {
            calls++;
            lastOrderId = order.id;
            return prefix + "-" + order.id;
        }
    }

    public static void main(String[] args) {
        RecordingGateway standard = new RecordingGateway("STD");
        RecordingGateway express = new RecordingGateway("EXP");

        DeliverySelectionPolicy policy = new ThresholdDeliveryPolicy(500_000L);
        DeliveryRoutes routes = new FixedDeliveryRoutes(standard, express);
        OrderDispatchService service = new OrderDispatchService(policy, routes);

        // Below threshold: only STANDARD is called.
        DispatchResult low = service.dispatch(new Order("LOW", 499_999L, false));
        if (low.mode != DeliveryMode.STANDARD
                || !"STD-LOW".equals(low.trackingCode)
                || standard.calls != 1 || express.calls != 0) {
            throw new AssertionError("Order below threshold must select STANDARD");
        }

        // At threshold: must select EXPRESS.
        DispatchResult atThreshold =
                service.dispatch(new Order("LIMIT", 500_000L, false));
        if (atThreshold.mode != DeliveryMode.EXPRESS
                || !"EXP-LIMIT".equals(atThreshold.trackingCode)
                || standard.calls != 1 || express.calls != 1) {
            throw new AssertionError("Order at threshold must select EXPRESS");
        }

        // Low value but urgent: still selects EXPRESS.
        DispatchResult urgent = service.dispatch(new Order("URGENT", 1L, true));
        if (urgent.mode != DeliveryMode.EXPRESS
                || !"EXP-URGENT".equals(urgent.trackingCode)
                || express.calls != 2 || !"URGENT".equals(express.lastOrderId)) {
            throw new AssertionError("Urgent order must select EXPRESS");
        }

        // Swap policy without editing mapping or business code.
        DeliverySelectionPolicy alwaysStandard = order -> DeliveryMode.STANDARD;
        OrderDispatchService alternative =
                new OrderDispatchService(alwaysStandard, routes);
        DispatchResult alternateResult =
                alternative.dispatch(new Order("ALTERNATE", 999_999L, true));
        if (alternateResult.mode != DeliveryMode.STANDARD
                || standard.calls != 2 || express.calls != 2) {
            throw new AssertionError("Replacement policy was not used properly");
        }

        System.out.println("PASS: business mode selection and gateway routing");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java SelectionCheck.java
java SelectionCheck
```

The four checks focus on **policy behavior**: below threshold, at threshold, urgent order, and swapping the entire policy. No DI container startup, bean registration, or real carrier call is needed. The test also proves `OrderDispatchService` relies solely on **injected contracts**, without choosing concrete implementation class names itself.

### Unit tests vs. wiring tests

The checks above confirm **selection logic and right-gateway invocation via fakes**. When deploying to a real environment, also run a separate wiring check: production config covers every `DeliveryMode`, each mode points to the right adapter, and adapters use the right endpoints. Never infer from business-logic tests that container configuration is correct.

A good design enables **two independent tests**: business policies can be tested without infrastructure, and infrastructure wiring can be verified without simulating every combination of order inputs.

## 8. Fallbacks, errors, and unsupported options

Suppose the `EXPRESS` gateway is unavailable. Someone might ask, "Can we try `STANDARD` instead?" The answer **depends on business rules**. If a customer paid extra for express shipping, silently downgrading to `STANDARD` may violate the agreement.

Therefore, `OrderDispatchService` in the example **does not automatically fall back** from `EXPRESS` to `STANDARD` when `gateway.dispatch(...)` throws an error. The error propagates to the caller. If the product allows fallback, encode that decision in an **explicit contract and policy** (such as asking the customer, returning a confirmation-needed state, or picking an alternative per region and SLA).

Similarly, `FixedDeliveryRoutes` throws on unsupported modes. That is safer than silently returning a default gateway: if a new policy starts returning `SAME_DAY` before config registers an adapter for it, the system needs to **detect the missing mapping** instead of pretending express shipping was provided.

If all modes form a fixed set known at startup, you can **validate route completeness at the composition root** and fail early. If a mode is available only per region or tenant, routes can return a typed "unsupported" result while the policy/workflow decides how to respond. Never confuse an **infrastructure missing-bean error** with a **business decision denying an option**.

## 9. Scope and lifecycle still belong to the wiring layer

The example uses two stateless gateways and reuses them across requests. Yet `DeliveryRoutes` **does not dictate singleton scope**: if the composition root creates new routes or gateways per scope, consumers can receive distinct instances. Scope is determined by how objects are **created and provided**, not by interface names or constructor injection.

| Component | Suitable lifecycle in example | Notes |
| --- | --- | --- |
| `ThresholdDeliveryPolicy` | One instance reused across requests | Holds only a fixed threshold; does not store `currentOrder` in a field. |
| `FixedDeliveryRoutes` | One instance holding two gateway references | Static mapping; not a general container. |
| `StandardDeliveryGateway`, `ExpressDeliveryGateway` | One instance each in the demo | Real adapters must specify thread safety and client ownership. |
| `OrderDispatchService` | Shareable if collaborators are safe | Never store per-request mode or order in mutable fields. |
| `Order`, `DispatchResult` | Created per operation | Data objects; no need to resolve from a container. |

If a real gateway needs a **new session per request**, you can keep the policy unchanged and replace the adapter with a **narrow factory**, e.g., `DeliverySessionFactory.open(mode, orderId)` with a session and `close()` contract. The adapter can share an underlying client while the consumer closes short-lived sessions per ownership rules. There is no need to inject a container into `OrderDispatchService` to fetch sessions.

This also relates to **Inversion of Control**: creation, configuration, and lifecycle management live at the wiring boundary; services drive business flows through interfaces. When adopting a DI container, the container automates building the object graph, yet **does not replace the policy picking the right service per order**.

## 10. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| "With two implementations, the service should inject the container." | The service can accept typed policy and routes/factory; the container appears only at the composition root. |
| "`@Qualifier("express")` automatically selects based on `order.urgent`." | Qualifiers normally pick a bean at injection time; per-request rules must be evaluated when data arrives. |
| "Changing a bean name changes the business rule." | Bean names are wiring details; policies use `DeliveryMode` and business conditions. |
| "If a rule uses a config file, it's no longer business logic." | Config data can be an input, yet the meaning of the selection condition remains a business policy. |
| "Putting all services into `Map<String, Object>` achieves decoupling." | A map of arbitrary services turns into a general locator. Use typed APIs with clear functional scope. |
| "Factories/routes always create new instances." | In the example, routes return pre-wired instances. Creating new vs. reusing requires an explicit contract. |
| "If the express gateway fails, always fall back to standard." | Fallback is a conditional business decision, not a technical default. |
| "With DI, container configuration doesn't need testing." | Policy tests and wiring tests answer two different questions; both are needed in production. |

## 11. Checklist when adding a component selection point

1. **Do selection criteria belong to business logic or the runtime environment?** For example, `order.urgent` is business data; production endpoints are infrastructure details.
2. **When is the choice made?** If it varies per order, you cannot rely solely on a fixed bean registered at startup.
3. **What does the policy return?** Prefer meaningful domain values like `DeliveryMode`; avoid returning class names, bean IDs, or `ApplicationContext`.
4. **What maps that value to an implementation?** Use narrow routes/registry/factory initialized from the composition root.
5. **Does the consumer need to know implementation names?** If so, consider pushing that knowledge back to the wiring boundary.
6. **Is every mode supported?** Check mapping completeness and behavior when a mode becomes unavailable.
7. **How are errors or fallbacks handled?** Specify acceptable business changes; never silently alter customer commitments.
8. **Are gateways shared or created fresh?** Determine scope, thread safety, and where and when resources close.
9. **Does changing the policy require editing adapters?** Changing thresholds/conditions should leave gateway registration untouched.
10. **Does changing an adapter require editing the policy?** Swapping infrastructure providers should leave business conditions untouched.
11. **Can policies and mappings be tested with fakes?** Run plain Java tests before testing container/framework configuration.

### Applied exercise

A payment application has two methods: `BANK_TRANSFER` and `CARD`. A policy chooses the method from **valid customer preference and transaction limit rules**. Production selects `RealCardGateway`, while the demo environment uses `FakeCardGateway`.

Determine:

1. Where should **the rule selecting bank transfer vs. card** live?
2. Where should **the rule selecting `RealCardGateway` vs. `FakeCardGateway`** live?
3. If the client selects `CARD` but does not qualify, should the app automatically switch to `BANK_TRANSFER`?
4. If e-wallets are added later, which parts must be updated and what needs testing?

**Hints:** (1) Inside a payment selection policy or equivalent domain component, using transaction data. (2) Inside the composition root / DI container configuration by environment. (3) Depends on policy and customer consent; return an invalid decision or ask the user to re-select if automatic switching is not authorized. (4) Add the option to the domain model, policy/validation, mapping to the e-wallet gateway, and adapter; test the new selection path plus configuration completeness.

When moving from plain Java to a DI container, preserve one consistent boundary: **policies explain why a business option is chosen; the composition root or adapter determines which object fulfills that option**. As a result, changes to business rules, technical providers, and scopes/lifecycles can be reviewed, tested, and deployed with clear ownership.
