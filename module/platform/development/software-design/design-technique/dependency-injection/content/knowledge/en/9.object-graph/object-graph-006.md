# Detecting Cycles as a Signal to Revisit Responsibility Boundaries

In the **Object Graph** chapter of the **Dependency Injection (DI)** module, a notable situation is a **circular dependency**: component A needs B to function, while B directly or indirectly needs A. If each component demands the other right inside its constructor, wiring can hit a design deadlock: neither object is finished building to be supplied to the other.

A dependency cycle is often a **signal to revisit responsibility boundaries**. It can indicate that two services are orchestrating each other, a module knows too many details of another module, or a shared workflow lacks a clear owner. Still, **not every bidirectional relationship is wrong**: you must identify the graph type, the nature of the edges, and the context before changing it.

Examining the dependency graph makes **constructor injection**, **Inversion of Control (IoC)**, and the **composition root** clear. With plain Java, we can analyze the graph, fix the design, test it, and manage lifecycles without needing a DI container. When using Spring/CDI later, the same principles for determining responsibilities still apply.

After this lesson, you will be able to:

- Distinguish an object graph, a source-code dependency graph, and a call graph.
- Detect direct or indirect cycles; explain the meaning of a **strongly connected component** (SCC).
- Understand why constructor cycles create difficulties and why `lazy`, providers, or proxies do not fix the underlying design issue.
- Diagnose misplaced responsibilities and fix them with a **coordinator**, **port**, or by extracting a meaningful shared component.
- Wire an acyclic graph at the composition root, test it in plain Java, and evaluate instance scopes/lifecycles.

## 1. What Does a Dependency Graph Represent?

A graph has **vertices** representing components and **directed edges** representing dependency relationships. With the notation `A → B`, we say A **needs B** under a chosen convention. Always specify what an edge means because the same diagram can describe different things:

| Graph type | Vertices | Edge `A → B` means | Example |
| --- | --- | --- | --- |
| **Type/source graph** | Classes, interfaces, packages, or modules | Code in A references/compiles against type B | `BookingService` declares a field of type `PaymentService` |
| **Runtime object graph** | Concrete **instances** | Instance A holds a reference to instance B, or needs B to be constructed | Instance `bookingService` receives instance `paymentService` via constructor |
| **Call graph** | Methods/functions | A can invoke B along an execution branch | `checkout()` calls `charge()`, `charge()` calls `confirm()` |
| **Module-level graph** | Modules or subsystems | Module A depends on APIs, types, or implementations of module B | Booking module imports Payment infrastructure classes |

**Do not conflate these graphs.** Two objects can hold mutual references without calling each other recursively. Two methods can recurse without needing a constructor cycle. A package cycle in source code does not automatically prove that instances hold cyclic references at runtime.

To catch wiring issues, start with **dependencies required at instance construction time**. Then inspect the class/module graph to check responsibilities and dependency directions. A sound diagram must state which relationship its edges describe.

### 1.1. Direct and Indirect Cycles

```mermaid
flowchart LR
    subgraph Direct["Direct cycle"]
        A["BookingService"] --> B["PaymentService"]
        B --> A
    end
    subgraph Indirect["Indirect cycle"]
        X["OrderService"] --> Y["InvoiceService"]
        Y --> Z["CustomerService"]
        Z --> X
    end
```

A direct cycle consists of two opposing edges, such as `BookingService → PaymentService → BookingService`. An indirect cycle spans multiple steps: `OrderService → InvoiceService → CustomerService → OrderService`. For each cycle, the goal is not simply to "delete an arrow"; the goal is to find **which responsibilities truly need coupling** and who should orchestrate the flow.

### 1.2. When Is a Cycle a Real Problem?

In a **constructor-injection graph**, every instance must receive its required parameters before construction finishes. If `A` requires `B` and `B` requires `A`, the two instances cannot be created with a straightforward `new` sequence without using partially constructed objects, deferral mechanisms, or a later hookup. Such "workarounds" may let code compile and run, but they often make invariants and lifecycles hard to reason about.

At the module level, reference cycles make it hard for teams to evolve a module independently and blur APIs and initialization timing. At the method level, a call cycle only becomes infinite recursion if execution lacks a termination condition; two methods being able to call each other does not always cause a `StackOverflowError`.

## 2. A Design-Smell Example: Two Services Orchestrating Each Other

Suppose a car-rental booking flow consists of **creating a booking**, **charging payment**, and **marking it paid**. Initial design:

```java
final class BookingService {
    private final PaymentService payments;

    BookingService(PaymentService payments) {
        this.payments = payments;
    }

    // Create booking then call payments.charge(...).
}

final class PaymentService {
    private final BookingService bookings;

    PaymentService(BookingService bookings) {
        this.bookings = bookings;
    }

    // After charging, call bookings.confirmPaid(...).
}
```

This is a standalone snippet, **not a complete Java file**. Both constructors need the other object. Try wiring them:

```java
// No valid direct initialization exists from these two constructors:
// BookingService bookings = new BookingService(??? payments ???);
// PaymentService payments = new PaymentService(??? bookings ???);
```

It is not just hard to `new`. Look at the responsibilities:

- `BookingService` both manages booking data and actively orchestrates payment.
- `PaymentService` both processes payment and decides to update booking status.
- Both know and call each other, so workflow changes (refunds, confirmations, error handling) easily ripple across both sides.

**Core question:** *Which service owns connecting "booking → payment → confirmation"?* Usually that belongs to **a separate orchestration use case**, not an internal detail split across both services.

## 3. How to Read and Detect Cycles

### 3.1. List the True Edges

With constructor injection, list the parameters each service must have. For example:

| Vertex | Required constructor dependencies |
| --- | --- |
| `BookingService` | `PaymentService`, `BookingRepository` |
| `PaymentService` | `BookingService`, `PaymentGateway` |
| `BookingRepository` | None in this abstract example |
| `PaymentGateway` | None in this abstract example |

Following the edges from `BookingService` leads back to itself. That is a cycle. When auditing a real project, remember that references can be **hidden** behind factories, service locators, providers, or startup-registered callbacks. Inspect both construction behavior and deferred dependencies, not just constructor parameter counts.

### 3.2. Traverse the Graph with Three States

One way to detect cycles in a **directed graph** is Depth-First Search (**DFS**) with three markers:

1. **Unvisited:** vertex has not been visited yet.
2. **Visiting** (often colored gray): vertex is currently on the active recursion stack.
3. **Visited** (often colored black): all outgoing edges have been explored.

If from a vertex we encounter another vertex that is currently **visiting**, we have found a directed cycle. Merely encountering an already **visited** vertex does not prove a cycle. Distinguishing these two states avoids false positives when two independent services share a dependency on the same repository.

Example without a cycle:

```mermaid
flowchart TD
    Checkout["CheckoutCoordinator"] --> Booking["BookingService"]
    Checkout --> Payment["PaymentService"]
    Booking --> Repo["BookingRepository"]
    Payment --> Gateway["PaymentGateway"]
    Booking --> Pricing["PricingPolicy"]
```

`CheckoutCoordinator` has two branches to Booking and Payment; multiple branches can point to the same port or singleton instance **without forming a cycle**. What matters is whether there is a **directed path back to the starting vertex**.

### 3.3. Strongly Connected Components (SCC) and Multiple Cycles

In a large graph, a **strongly connected component** (SCC) is a subset of vertices where every vertex has a directed path to every other vertex in the subset. Any SCC with **more than one vertex** necessarily contains at least one cycle; a single-vertex SCC forms a cycle only if that vertex has a self-loop. Tarjan's or Kosaraju's algorithm can find all SCCs in `O(V + E)` time.

For small exercises, DFS suffices to pinpoint **a specific cycle path**. For large systems, grouping SCCs reveals which services are tightly coupled and need to be reviewed together. A class/package graphing tool alone does not prove an architectural flaw; designers still must verify edge semantics and contracts.

## 4. Preferred Fix: Move Orchestration into a Dedicated Use Case

For the booking and payment flow, we can split it as follows:

```mermaid
flowchart TD
    Root["main / composition root"]
    Flow["CheckoutCoordinator<br/>use-case orchestration"]
    Booking["BookingService<br/>create & confirm booking"]
    Payment["PaymentService<br/>collect payment"]
    Notify["BookingNotifier<br/>send confirmation"]
    Repo["BookingRepository<br/>persistence port"]
    Policy["PricingPolicy<br/>calculate price"]
    Gateway["PaymentGateway<br/>payment port"]

    Root --> Flow
    Root --> Booking
    Root --> Payment
    Root --> Notify
    Flow --> Booking
    Flow --> Payment
    Flow --> Notify
    Booking --> Repo
    Booking --> Policy
    Payment --> Gateway
```

Here:

- `BookingService` manages booking operations and **does not know `PaymentService`**.
- `PaymentService` performs charge requests through `PaymentGateway` and **does not know `BookingService`**.
- `CheckoutCoordinator` knows the **use-case sequence**: create a pending booking, request payment, confirm the booking, and notify.
- The composition root creates components externally, passes them through constructors, and decides their concrete implementations and lifecycles.

The result is a directed graph from the coordinator to its collaborators, **with no backward edges**. When the workflow changes, there is a single clear owner. This is an example of an **application service/coordinator**, not a "god orchestrator" cramming all business rules into one class.

**Reliability note:** breaking the cycle **does not automatically solve atomicity** between the database and the payment gateway. If charging succeeds but persisting the state fails, the application needs an appropriate confirmation workflow, retry/compensation, or saga. In the plain Java example below, the pending state is preserved when the gateway fails so the handling boundary is clear.

## 5. Complete Java 11 Example: Detecting a Cycle, Fixing the Graph, and Testing

The example uses a single file `ObjectGraphCycleDemo.java` runnable on **Java 11 or later**. It demonstrates two parts: a DFS cycle detector over a dependency description, and a checkout flow wired via **constructor injection** at the **composition root**. Adapters use memory and a fake gateway so you can study in plain Java without a DI container.

```bash
javac ObjectGraphCycleDemo.java
java ObjectGraphCycleDemo
```

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ObjectGraphCycleDemo {
    // 1. Detect a cycle in an explicitly declared directed graph.
    static final class CycleDetector {
        static List<String> findCycle(Map<String, List<String>> graph) {
            Set<String> visited = new HashSet<>();
            Set<String> active = new HashSet<>();
            List<String> path = new ArrayList<>();

            for (String node : graph.keySet()) {
                List<String> cycle = visit(node, graph, visited, active, path);
                if (!cycle.isEmpty()) {
                    return cycle;
                }
            }
            return List.of();
        }

        private static List<String> visit(
                String node,
                Map<String, List<String>> graph,
                Set<String> visited,
                Set<String> active,
                List<String> path) {
            if (active.contains(node)) {
                int from = path.indexOf(node);
                List<String> cycle =
                        new ArrayList<>(path.subList(from, path.size()));
                cycle.add(node);
                return cycle;
            }
            if (!visited.add(node)) {
                return List.of();
            }

            active.add(node);
            path.add(node);
            try {
                for (String next : graph.getOrDefault(node, List.of())) {
                    List<String> cycle =
                            visit(next, graph, visited, active, path);
                    if (!cycle.isEmpty()) {
                        return cycle;
                    }
                }
                return List.of();
            } finally {
                active.remove(node);
                path.remove(path.size() - 1);
            }
        }
    }

    // 2. Configuration value and business entity.
    static final class BookingSettings {
        final long dailyRate;
        final int maxDays;

        BookingSettings(long dailyRate, int maxDays) {
            if (dailyRate <= 0 || maxDays < 1) {
                throw new IllegalArgumentException("Invalid settings");
            }
            this.dailyRate = dailyRate;
            this.maxDays = maxDays;
        }
    }

    static final class Booking {
        final String id;
        final String customerId;
        final int days;
        final long totalPrice;
        final boolean paid;

        Booking(String id, String customerId,
                int days, long totalPrice, boolean paid) {
            this.id = Objects.requireNonNull(id);
            this.customerId = Objects.requireNonNull(customerId);
            this.days = days;
            this.totalPrice = totalPrice;
            this.paid = paid;
        }

        Booking asPaid() {
            return new Booking(id, customerId, days, totalPrice, true);
        }
    }

    // 3. Small ports tailored to the use case's needs.
    interface PricingPolicy {
        long quote(int days);
    }

    interface BookingRepository {
        void save(Booking booking);
        Booking markPaid(String bookingId);
        Booking find(String bookingId);
    }

    interface PaymentGateway {
        String charge(String bookingId, long amount);
    }

    interface BookingNotifier {
        void paymentConfirmed(Booking booking, String paymentId);
    }

    // 4. Independent business components.
    static final class WeeklyPricing implements PricingPolicy {
        private final long dailyRate;

        WeeklyPricing(long dailyRate) {
            if (dailyRate <= 0) {
                throw new IllegalArgumentException("Invalid daily rate");
            }
            this.dailyRate = dailyRate;
        }

        @Override
        public long quote(int days) {
            if (days < 1) {
                throw new IllegalArgumentException("Invalid days");
            }
            long gross = Math.multiplyExact(dailyRate, days);
            return days >= 7 ? gross - gross / 10 : gross;
        }
    }

    static final class BookingService {
        private final BookingRepository repository;
        private final PricingPolicy pricing;
        private final BookingSettings settings;

        BookingService(
                BookingRepository repository,
                PricingPolicy pricing,
                BookingSettings settings) {
            this.repository = Objects.requireNonNull(repository);
            this.pricing = Objects.requireNonNull(pricing);
            this.settings = Objects.requireNonNull(settings);
        }

        Booking createPending(String bookingId, String customerId, int days) {
            if (bookingId == null || bookingId.isBlank()
                    || customerId == null || customerId.isBlank()) {
                throw new IllegalArgumentException("IDs must not be blank");
            }
            if (days < 1 || days > settings.maxDays) {
                throw new IllegalArgumentException("Days out of range");
            }
            Booking booking = new Booking(
                    bookingId, customerId, days, pricing.quote(days), false);
            repository.save(booking);
            return booking;
        }

        Booking confirmPaid(String bookingId) {
            return repository.markPaid(bookingId);
        }
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway);
        }

        String charge(String bookingId, long amount) {
            if (bookingId == null || bookingId.isBlank() || amount <= 0) {
                throw new IllegalArgumentException("Invalid payment");
            }
            return Objects.requireNonNull(
                    gateway.charge(bookingId, amount), "paymentId");
        }
    }

    // 5. Shared coordinator: Booking and Payment do not depend on each other.
    static final class CheckoutCoordinator {
        private final BookingService bookings;
        private final PaymentService payments;
        private final BookingNotifier notifier;

        CheckoutCoordinator(
                BookingService bookings,
                PaymentService payments,
                BookingNotifier notifier) {
            this.bookings = Objects.requireNonNull(bookings);
            this.payments = Objects.requireNonNull(payments);
            this.notifier = Objects.requireNonNull(notifier);
        }

        Booking checkout(String bookingId, String customerId, int days) {
            Booking pending = bookings.createPending(bookingId, customerId, days);
            String paymentId = payments.charge(pending.id, pending.totalPrice);
            Booking paid = bookings.confirmPaid(pending.id);
            notifier.paymentConfirmed(paid, paymentId);
            return paid;
        }
    }

    // 6. Simple in-memory adapter for single-threaded demos and tests.
    static final class MemoryBookingRepository implements BookingRepository {
        private final Map<String, Booking> data = new HashMap<>();

        @Override
        public void save(Booking booking) {
            Objects.requireNonNull(booking);
            if (data.putIfAbsent(booking.id, booking) != null) {
                throw new IllegalArgumentException("Duplicate booking ID");
            }
        }

        @Override
        public Booking markPaid(String bookingId) {
            Booking current = find(bookingId);
            if (current.paid) {
                throw new IllegalStateException("Already paid");
            }
            Booking updated = current.asPaid();
            data.put(bookingId, updated);
            return updated;
        }

        @Override
        public Booking find(String bookingId) {
            Booking booking = data.get(bookingId);
            if (booking == null) {
                throw new IllegalArgumentException("Unknown booking ID");
            }
            return booking;
        }
    }

    public static void main(String[] args) {
        // 7. Detect a cycle in the initial constructor model.
        Map<String, List<String>> broken = new LinkedHashMap<>();
        broken.put("BookingService", List.of("PaymentService"));
        broken.put("PaymentService", List.of("BookingService"));
        List<String> cycle = CycleDetector.findCycle(broken);
        if (!cycle.equals(
                List.of("BookingService", "PaymentService", "BookingService"))) {
            throw new AssertionError("Cycle was not detected");
        }
        System.out.println("Dependency cycle: " + String.join(" -> ", cycle));

        // After extracting the coordinator, dependency direction no longer loops back.
        Map<String, List<String>> fixed = Map.of(
                "CheckoutCoordinator",
                List.of("BookingService", "PaymentService", "BookingNotifier"),
                "BookingService",
                List.of("BookingRepository", "PricingPolicy", "BookingSettings"),
                "PaymentService", List.of("PaymentGateway"));
        if (!CycleDetector.findCycle(fixed).isEmpty()) {
            throw new AssertionError("Unexpected dependency cycle");
        }

        // 8. Composition root supplies instances via constructors.
        BookingSettings settings = new BookingSettings(100_000L, 30);
        MemoryBookingRepository repository = new MemoryBookingRepository();
        PricingPolicy pricing = new WeeklyPricing(settings.dailyRate);
        BookingService bookingService =
                new BookingService(repository, pricing, settings);
        PaymentGateway fakeGateway =
                (id, amount) -> "PAY-" + id;
        PaymentService paymentService = new PaymentService(fakeGateway);
        BookingNotifier notifier = (booking, paymentId) ->
                System.out.println("Confirmed " + booking.id + " / " + paymentId);
        CheckoutCoordinator checkout =
                new CheckoutCoordinator(bookingService, paymentService, notifier);

        Booking paid = checkout.checkout("BK-001", "KH-01", 7);
        if (!paid.paid
                || paid.totalPrice != 630_000L
                || !repository.find("BK-001").paid) {
            throw new AssertionError("Incorrect checkout result");
        }
        System.out.println("Total price: " + paid.totalPrice + " VND");
        verifyFailureWithoutContainer();
        System.out.println("Plain Java check: PASS");
    }

    static void verifyFailureWithoutContainer() {
        // Build a dedicated test graph; failing gateway needs no real network call.
        MemoryBookingRepository repository = new MemoryBookingRepository();
        BookingSettings settings = new BookingSettings(100_000L, 30);
        BookingService bookings = new BookingService(
                repository, new WeeklyPricing(settings.dailyRate), settings);
        PaymentGateway failingGateway = (id, amount) -> {
            throw new IllegalStateException("Gateway unavailable");
        };
        PaymentService payments = new PaymentService(failingGateway);
        List<Booking> notifications = new ArrayList<>();
        BookingNotifier notifier = (booking, paymentId) ->
                notifications.add(booking);
        CheckoutCoordinator checkout =
                new CheckoutCoordinator(bookings, payments, notifier);

        try {
            checkout.checkout("BK-FAILED", "KH-02", 2);
            throw new AssertionError("Expected payment failure");
        } catch (IllegalStateException expected) {
            if (!"Gateway unavailable".equals(expected.getMessage())) {
                throw expected;
            }
        }
        // Booking stays pending, and no success notification is sent.
        if (repository.find("BK-FAILED").paid || !notifications.isEmpty()) {
            throw new AssertionError("Failed payment changed the state");
        }
    }
}
```

Expected output:

```text
Dependency cycle: BookingService -> PaymentService -> BookingService
Confirmed BK-001 / PAY-BK-001
Total price: 630000 VND
Plain Java check: PASS
```

At `100_000` VND/day, 7 days cost `700_000` VND before discount; a 10% discount leaves **630_000 VND**. The program verifies both the described graph and the use-case behavior. `CycleDetector` only detects cycles in **the edge list we provide**; it **does not automatically scan source code or the entire JVM object graph**.

### Notable Aspects of This Wiring

| Component | Where does it get dependencies? | Needs back-reference? |
| --- | --- | --- |
| `CheckoutCoordinator` | Constructor receives `BookingService`, `PaymentService`, `BookingNotifier` | No |
| `BookingService` | Constructor receives repository, pricing policy, and settings | Does not know `PaymentService` |
| `PaymentService` | Constructor receives `PaymentGateway` | Does not know `BookingService` |
| `MemoryBookingRepository` | Adapter created by composition root | Does not know the orchestrating use case |
| `BookingSettings` | Created at startup, provides validated values | Does not depend on services |

In the failure check, the fake gateway throws an exception before updating `paid`. The booking remains pending and no payment confirmation notification is sent. In a real system, a transaction may **succeed externally while returning a network error**; you need idempotency keys, result queries, retry/compensation mechanisms, state persistence, and proper distributed handling. The example intentionally keeps the fake gateway simple to focus on **dependency cycles**.

## 6. Not Every Cycle Is Fixed with a Coordinator

Extracting a coordinator makes sense when two services are **coordinating steps of the same use case**. Other cycles may call for different fixes:

| Symptom | Diagnostic question | Potentially suitable design direction |
| --- | --- | --- |
| `OrderService` and `InvoiceService` repeatedly call each other to complete one transaction | Who owns the end-to-end flow? | Extract an application-level `CheckoutWorkflow` / coordinator |
| Both services contain validation rules and each calls back into the other | Is a shared policy in the wrong place? | Extract an independent `EligibilityPolicy` / domain service and let both depend on it |
| A business module needs an infrastructure adapter, and the adapter calls the business service directly | What behavior does the adapter need, and through what contract? | Define a port at the right boundary and move wiring back to the composition root |
| Notification needs to report back to Booking once sent | Is this a result callback or a synchronous call requirement? | Consider a coordinator, callback contract, or intentional event with clear semantics |
| Two domain objects have bidirectional links (parent/child, data graph) | Is that data link a **required constructor** relationship? | Keep if needed by the model, while controlling ownership, serialization, equality, and lifecycle |
| A singleton directly depends on a per-request object | Is this a cycle or a scope error? | Separate request data, use an appropriately scoped provider/factory; check for captive dependencies |

Extracting an interface also **does not automatically eliminate a cycle**. If A needs interface `IB`, and B implements `IB` while still needing A, the object graph can still be `A → B → A`. Interfaces can improve **source-code** dependency direction, but removing a startup cycle requires changing how **instances** are wired or who is responsible for calling whom.

### 6.1. Extracting a Shared Component

Suppose both `BookingService` and `PaymentService` need to check payment limits, so one service calls back into the other. If the rule is genuinely shared, create a standalone `PaymentLimitPolicy` for both to use:

```text
Before: BookingService -> PaymentService -> BookingService

After:  BookingService -> PaymentLimitPolicy
        PaymentService -> PaymentLimitPolicy
```

This **places shared knowledge in its proper home**, rather than adding a class just to "make the diagram pretty." Ensure the policy accepts only the input data it needs and does not call back into the larger services.

### 6.2. Separating Ports and Reorganizing Dependency Direction

If `PaymentService` needs to update booking status, you might consider a use-case-tailored port such as `BookingStatusUpdater`. However, **a port does not remove a runtime cycle** if its implementation is still `BookingService` holding a reference to `PaymentService`. The change only helps when you rearrange responsibilities and call relationships so the wiring graph no longer loops back.

For our checkout example, having the coordinator explicitly call `BookingService.confirmPaid` after Payment returns a result is an easier boundary to understand.

### 6.3. Using Events When Semantics Allow Asynchrony

A service can publish a `PaymentCompleted` event so a handler updates the booking or sends notifications. Events can reduce direct coupling between services, which helps when consumers do not require synchronous responses. Still, you must decide:

- Who guarantees the event is published when the transaction succeeds?
- Can handlers receive duplicate or late events?
- What happens if the broker is unavailable?
- Does the use case need immediate consistency or accept **eventual consistency**?

Thus, events are not a default choice just to hide a constructor cycle. They change the interaction model and demand appropriate reliability mechanisms.

### 6.4. Lazy, `Supplier`, and Proxies Only Change Access Timing

Suppose a factory supplies `Supplier<PaymentService>` to Booking instead of `PaymentService` directly. Creating `PaymentService` can be deferred, yet if `PaymentService` still holds a back-reference to Booking, **the conceptual relationship still exists**. A container proxy can sometimes get past a specific wiring cycle, but it does not improve responsibility boundaries.

Use lazy/providers only when **lifecycle or initialization timing genuinely requires it**, with clear contracts for when a provider is unready, closed, or called concurrently. Do not treat proxy/lazy as the standard fix for an unanalyzed business cycle.

## 7. Cases Where a Cycle Is Not a Design Error

Java permits object graphs containing bidirectional references. For instance, a tree structure where child nodes point to their parent node to support upward traversal, or a data relationship graph with bidirectional links. These relationships can be valid if:

- The data model genuinely requires traversing in both directions.
- Initialization is structured so partially constructed objects are not published to other threads.
- Responsibility scope, ownership, and update policies are defined.
- `equals`, `hashCode`, `toString`, serializers, or recursive operations guard against infinite traversal when needed.

**Java's garbage collector reclaims groups of cyclically referencing objects once the entire group is no longer reachable from GC roots.** A reference cycle by itself is insufficient to cause a memory leak. A leak can occur if a listener, static field, cache, or long-lived object keeps the unneeded group reachable.

Most importantly, **data reference cycles** differ from **required constructor dependency cycles between services**. This lesson focuses on the second kind because it usually signals unclear behavioral ownership and wiring order.

## 8. Composition Root, Scope, and Lifecycle When Cycles Appear

An effective composition root makes clear the **instance graph** to build, adapter choices, and resource-closing responsibilities:

```text
main / composition root
  ├── BookingSettings
  ├── WeeklyPricing
  ├── BookingRepository (adapter)
  ├── BookingService(repository, pricing, settings)
  ├── PaymentGateway (adapter)
  ├── PaymentService(gateway)
  ├── BookingNotifier (adapter)
  └── CheckoutCoordinator(bookings, payments, notifier)
```

The graph above is built from foundational dependencies up to the coordinating object. With constructors requiring full arguments and no cycles, we can topologically sort the vertices to determine creation order. When the graph contains a cycle, no topological order exists for that **entire** graph; that is a very concrete technical symptom of a constructor injection issue.

### Scope Does Not Fix a Responsibility Cycle

If `BookingService` is a singleton yet depends on an object holding per-request state, we hit a scope problem even without a cycle. Likewise, changing `PaymentService` from singleton to prototype will not remove a `BookingService ↔ PaymentService` cycle if both constructors still require each other.

| Object | Suggested scope for the example | Considerations |
| --- | --- | --- |
| Immutable `BookingSettings` | Created at startup, shared | Refreshing config requires an explicit snapshot or provider policy |
| Stateless `WeeklyPricing` | Shareable | Safe as long as behavior holds no mutable state |
| `BookingService` and `PaymentService` | Reusable | All shared dependencies must provide appropriate thread safety |
| `CheckoutCoordinator` holding no request data | Reusable | `bookingId` and `customerId` arrive as method arguments |
| `MemoryBookingRepository` with `HashMap` | Only for single-threaded demo/tests | Unsafe under concurrent multi-thread updates |
| Database connection/transaction | Per transaction or request | Never share a short-lived connection as an application-wide singleton |

When adapters open connections, thread pools, or files, the composition root or a runtime handle is responsible for closing them in proper order, including when startup fails. Passing references through interfaces does not automatically manage lifecycles. A reference cycle can make determining *who owns the resource and who closes it* harder; resolving ownership is part of fixing boundaries.

## 9. Catching Cycles Early in Development

You do not have to wait for a DI container to throw an error before checking for cycles. A solid workflow:

1. **Read constructors** of core services and list required edges, starting from the application's entry points.
2. **Inspect package/module structure** to spot unusual reverse imports and calls, not just runtime instance dependencies.
3. **Draw the graph** and run DFS/SCC to find cycles worth examining. For small graphs, hand sketches or Mermaid suffice.
4. **Analyze each edge's role:** what behavior does the consumer truly need? Is one service handling another service's workflow? Is a shared component or coordinator missing?
5. **Adjust boundaries**, update constructors, and update wiring at the composition root. Avoid patching with setters, static variables, lookups, or proxies just to make the app start.
6. **Test success and failure paths** in plain Java with fake/in-memory adapters; then add integration tests with real infrastructure as needed.

For automated checks at scale, you can extract edge sets via source analysis, package/module dependency rules, or architecture tools. **Do not confuse class-level cycles with module-level cycles**: one module pointing to another module's contract does not imply an instance cycle. Conclusions must match the graph the tool actually measures.

### Easy-to-Spot Signs in Code Review

| Sign | Risk | What to check |
| --- | --- | --- |
| Two constructors declare parameters typed as each other's service | Mandatory cycle cannot be built directly | Is there a shared workflow or misplaced policy? |
| `ServiceA` calls `ServiceB`, then B calls back A to finish the same operation | Fragmented orchestration ownership | Should there be an application-layer coordinator? |
| A module must import another module's concrete implementation class | Hard to evolve independently | Is there a proper port/contract to invert the dependency direction? |
| Using `Provider<A>` and `Provider<B>` to bypass a startup error | Logical cycle is deferred | Can an edge be removed by reassigning responsibilities? |
| DI configuration enables circular references to boot the app | Startup contract becomes opaque | Why do the constructors depend on each other? |
| Multiple required setters must be called in a tricky sequence | Object may be unready | Can you design full constructors and an acyclic graph? |
| A singleton service holds a request object or short-lived resource | Scope mismatch and state leakage | Who creates, holds, and closes the resource? |

## 10. Common Misconceptions

**"Creating interfaces for A and B eliminates the cycle."** False if each implementation still needs an instance of the other side. Interfaces can decouple source-code details, but the instance graph remains cyclic if constructor relationships stay unchanged.

**"Switching to field/setter injection fixes it."** Not necessarily. Supplying dependencies after object creation can get past object-construction limits while leaving an interval with incomplete invariants, causing runtime failures or dangerous call loops.

**"Two objects referencing each other definitely cause a memory leak."** False in Java: the collector traces from GC roots and reclaims unreachable object clusters. Look for what is keeping the cluster reachable longer than intended.

**"If the container can build it, the architecture is sound."** Automated wiring only proves certain initialization steps succeeded; it does not confirm responsibilities are split properly, contracts are sound, or scopes are safe.

**"Finding a cycle means every bidirectional relationship must be eliminated."** False. Bidirectional data relationships can be meaningful. Fix the cycles that actually cause constructor dependencies, module coupling, or fragmented orchestration.

**"Adding an event always solves a cycle."** Events can turn direct coupling into asynchronous communication, but they also introduce delivery, ordering, duplication, and consistency concerns. Choose them only if the use case supports that model.

## 11. Self-Assessment Exercises

**Exercise 1 — Identify the cycle.** Given edges `A → B`, `B → C`, `C → D`, `D → B`, `A → E`. Is there a cycle? Which vertices belong to an SCC with more than one element?

*Hint:* There is a cycle `B → C → D → B`. `B`, `C`, and `D` belong to one SCC; `A` and `E` are outside this cycle.

**Exercise 2 — Avoid false alarms.** `CheckoutCoordinator` depends on `BookingService` and `PaymentService`; both depend on `AuditLogger`. Is there a cycle just because they share one logger?

*Hint:* No. Two branches pointing to the same vertex do not create a return path. There would need to be an edge or directed path from the logger (or elsewhere) back to the upper vertices for a cycle to appear.

**Exercise 3 — Reassign responsibilities.** `InvoiceService` calls `PaymentService.charge`; `PaymentService` calls `InvoiceService.markPaid`. Propose a fix.

*Hint:* Extract `InvoicePaymentCoordinator` to call invoice creation, payment collection, and invoice update in order. `InvoiceService` and `PaymentService` keep only their own responsibilities; the root supplies both to the coordinator. Failure handling must be designed if the external payment service is asynchronous or fails mid-flow.

**Exercise 4 — Is a port enough?** `A` receives `IB` via constructor; `B implements IB` receives `A` via constructor. Has the cycle disappeared?

*Hint:* Not if runtime still creates `A → B → A`. You must change responsibilities, wiring, or remove an actual dependency.

**Exercise 5 — Cycles in data.** `Parent` holds a list of `Child`, and each `Child` has a `parent` reference. Must this relationship be removed to avoid a Java memory leak?

*Hint:* No. Bidirectional relationships can be intentional. Ensure invariants, serialization, avoiding infinite recursion, and clearing GC roots holding the objects when no longer needed.

**Exercise 6 — Plain Java experiment.** In the `ObjectGraphCycleDemo` example, add a vertex `PricingPolicy` pointing to `BookingSettings`, while `BookingService` also points to `BookingSettings`. Should `CycleDetector.findCycle` report a cycle?

*Hint:* No, as long as `BookingSettings` has no path back. Multiple edges pointing to an immutable configuration only create a shared dependency.

## 12. Checklist When Facing a Dependency Cycle

- Have you identified the **graph type** under analysis: class, module, instance, or call graph?
- Have you recorded the **exact cycle path** (e.g., `A → B → C → A`) and where the edges are created?
- Are constructors forcing two objects to need each other before either finishes building?
- Are two services co-owning **a shared workflow** or mixing business logic with infrastructure integration?
- Can you extract a **coordinator**, a shared policy, or a consumer-tailored port?
- If using events, callbacks, lazy, or providers, is the reason clear and are error/lifecycle guarantees in place?
- Can the composition root construct an acyclic graph in dependency order, supply instances, and close resources cleanly?
- Have you tested the use case, failure paths, and scope/thread-safety in plain Java before delegating wiring to a DI container?

**Cycle detection is a diagnostic step, not a formalistic quest to erase every bidirectional arrow.** For constructor cycles and cross-service orchestration cycles, use the graph to ask *who truly owns this work?*, then rearrange boundaries. Constructor injection keeps dependencies visible, the composition root wires components in a sound order, and plain Java tests confirm that removing the cycle improved both **structure** and **behavior** before scaling to a DI container.
