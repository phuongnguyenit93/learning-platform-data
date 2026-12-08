# Direct, Indirect, and Multi-Layer Dependency Paths

In a Java application, a single class rarely does all the work itself. `BookingController` receives requests, `BookingService` handles business logic, `BookingRepository` persists data, and another component communicates with the database. Each component calls only a few neighboring components, yet the outcome of a request can depend on the entire chain behind them.

Understanding **direct dependencies**, **indirect dependencies**, and **multi-layer dependency paths** helps you design clear constructor injection, choose where to wire objects, isolate faults, and define proper test boundaries. This is part of Dependency Injection (DI) and Inversion of Control (IoC): an object receives the collaborators it needs from outside, while creating and connecting objects takes place at the application configuration site (composition root).

## 1. Viewing Dependencies as a Directed Graph

Consider a **dependency graph**: each node is an object or component role; an arrow `A → B` means **A needs B to fulfill A's responsibility**. The arrow points from the consumer to the used component; it does not represent call order in every scenario, nor does it mean B knows about A.

```mermaid
flowchart LR
    C["BookingController"] --> S["BookingService"]
    S --> R["DatabaseBookingRepository (BookingRepository)"]
    S --> P["PriceCalculator"]
    R --> D["DatabaseClient"]
    P --> F["FeePolicy"]
```

In this graph:

- `BookingController` **directly** depends on `BookingService`, because there is a `Controller → Service` edge.
- `BookingController` **indirectly** depends on `DatabaseBookingRepository`, `DatabaseClient`, `PriceCalculator`, and `FeePolicy`, because reaching those nodes from the controller requires traversing at least one intermediate node.
- `BookingService` directly depends on the repository and calculator, but indirectly depends on `DatabaseClient` and `FeePolicy`.
- `DatabaseClient` and `FeePolicy` lie on two different **branches**. A booking request may use both branches, but a node's presence in the graph does not mean every execution flow always calls it.

In Java, three perspectives should be distinguished: **source-code dependencies** (which types a class references), **runtime object dependencies** (which instances are actually passed to constructors), and **execution call flow** (which methods are called during a specific request). For example, `BookingService` can declare a field of interface type `BookingRepository`, while the composition root passes in a `DatabaseBookingRepository`. The graph above describes the objects wired at runtime; at the source-code level, the service only needs to know the `BookingRepository` contract.

> In this lesson, "indirect dependency" refers to relationships between components/objects within the application. It differs from a Maven or Gradle "transitive dependency", which refers to libraries pulled in through another library.

## 2. Direct and Indirect Are Defined From a Point of View

A **direct dependency** exists when A needs to work with B through a reference or contract that A uses. With constructor injection, an easy indicator is that B is passed through A's constructor:

```java
final class BookingController {
    private final BookingService service;

    BookingController(BookingService service) {
        this.service = java.util.Objects.requireNonNull(service);
    }

    void create(String bookingId, int price) {
        service.book(bookingId, price);
    }
}
```

The controller knows `BookingService` and calls `book(...)`. The controller does not need to know how the service saves data or which classes it uses to calculate prices.

An **indirect dependency** exists when there is a path from A to C through one or more intermediate components, such as `BookingController → BookingService → BookingRepository`. Path length is the number of edges:

| Starting point | Target component | Path | Length | Relationship |
| --- | --- | --- | ---: | --- |
| `BookingController` | `BookingService` | Controller → Service | 1 | Direct |
| `BookingController` | `PriceCalculator` | Controller → Service → Calculator | 2 | Indirect |
| `BookingController` | `DatabaseClient` | Controller → Service → Repository → DatabaseClient | 3 | Multi-layer indirect |
| `BookingService` | `FeePolicy` | Service → Calculator → FeePolicy | 2 | Indirect |

This relationship **depends on the starting node**: the repository is a direct dependency of the service, but an indirect dependency of the controller. If multiple paths exist from A to B, each path must be examined; A can simultaneously have a direct edge to B and another indirect path to B. Saying "B is a direct dependency of A" only means there is an edge `A → B`, without assuming it is the only path.

## 3. How Do Multi-Layer Paths Affect Design?

A dependency path describes **the chain of things that must be wired** so an entry object can use lower-level capabilities. With `Controller → Service → Repository → DatabaseClient`, the composition root needs to create or obtain `DatabaseClient`, provide it to the repository, pass the repository to the service, and only then wire the controller.

A dependency path does not automatically create a source-code dependency between the two ends of the path. The controller does not have to import `DatabaseClient`, know the connection string, or instantiate the repository itself. Still, in an execution flow that persists data, errors from `DatabaseClient` can propagate through the repository and service up to the controller if not handled in intermediate layers. **Decoupling source-code dependencies does not eliminate operational effects across the dependency path.**

When reading a design, pay attention to two additional characteristics:

- **Depth:** long chains increase the number of steps to trace when finding where objects are created, where errors originate, or where lifecycle issues arise. High depth is not necessarily wrong if each layer has a clear responsibility.
- **Breadth and reuse:** one service can depend on many collaborators (branching); one collaborator can be shared by many services (converging paths). You should examine instance sharing, cohesion, and responsibility boundaries rather than merely counting classes.

## 4. Plain Java Example: Wiring From Usage Site to Leaf Resources

The example below uses constructor injection and a `DatabaseClient` **simulated by printing to the screen** to focus on the dependency model, requiring no framework or real database. The entire example can be saved as `BookingExample.java` and run with Java:

```java
import java.util.Objects;

public class BookingExample {
    interface BookingRepository {
        void save(String bookingId, int total);
    }

    static final class DatabaseClient {
        void insertBooking(String bookingId, int total) {
            System.out.println("Luu " + bookingId + ", tong tien = " + total);
        }
    }

    static final class DatabaseBookingRepository implements BookingRepository {
        private final DatabaseClient databaseClient;

        DatabaseBookingRepository(DatabaseClient databaseClient) {
            this.databaseClient = Objects.requireNonNull(databaseClient);
        }

        @Override
        public void save(String bookingId, int total) {
            databaseClient.insertBooking(bookingId, total);
        }
    }

    static final class FeePolicy {
        int feeFor(int basePrice) {
            return basePrice / 10; // Illustrative rule: 10% fee.
        }
    }

    static final class PriceCalculator {
        private final FeePolicy feePolicy;

        PriceCalculator(FeePolicy feePolicy) {
            this.feePolicy = Objects.requireNonNull(feePolicy);
        }

        int totalFor(int basePrice) {
            return basePrice + feePolicy.feeFor(basePrice);
        }
    }

    static final class BookingService {
        private final BookingRepository repository;
        private final PriceCalculator calculator;

        BookingService(BookingRepository repository, PriceCalculator calculator) {
            this.repository = Objects.requireNonNull(repository);
            this.calculator = Objects.requireNonNull(calculator);
        }

        int book(String bookingId, int basePrice) {
            int total = calculator.totalFor(basePrice);
            repository.save(bookingId, total);
            return total;
        }
    }

    static final class BookingController {
        private final BookingService service;

        BookingController(BookingService service) {
            this.service = Objects.requireNonNull(service);
        }

        void create(String bookingId, int basePrice) {
            int total = service.book(bookingId, basePrice);
            System.out.println("Da tao booking voi tong tien = " + total);
        }
    }

    public static void main(String[] args) {
        // Composition root: build from leaf nodes up to upper layers.
        DatabaseClient databaseClient = new DatabaseClient();
        BookingRepository repository = new DatabaseBookingRepository(databaseClient);
        FeePolicy feePolicy = new FeePolicy();
        PriceCalculator calculator = new PriceCalculator(feePolicy);
        BookingService service = new BookingService(repository, calculator);
        BookingController controller = new BookingController(service);

        controller.create("BK-001", 200);
    }
}
```

Run with:

```bash
javac BookingExample.java
java BookingExample
```

Illustrative output:

```text
Luu BK-001, tong tien = 220
Da tao booking voi tong tien = 220
```

Here, `BookingController`'s constructor declares only one direct dependency: `BookingService`. `BookingService`'s constructor declares two direct dependencies: `BookingRepository` and `PriceCalculator`. `DatabaseClient` and `FeePolicy` **do not pass through** the controller's constructor: the composition root wires each segment of the graph right where it is needed.

This demonstrates IoC at the design level: the controller and service do not decide which concrete implementations to use. DI supplies objects from the outside, while the composition root retains responsibility for creating and wiring them. A DI container can automate the work at the composition root, but it does not change the nature of the dependency edges.

## 5. Testing at the Right Boundary of the Dependency Path

With this design, to test `BookingService` in isolation, you can replace the real repository with an object that records data. As a result, the business test does not have to create `DatabaseClient` or access a database.

The snippet below uses the nested classes in `BookingExample` above; you can place it in `main` to try in plain Java:

```java
BookingRepository recordingRepository = new BookingRepository() {
    @Override
    public void save(String bookingId, int total) {
        if (!bookingId.equals("BK-TEST") || total != 220) {
            throw new AssertionError("Du lieu luu khong dung");
        }
    }
};

BookingService serviceUnderTest = new BookingService(
    recordingRepository,
    new PriceCalculator(new FeePolicy())
);

int result = serviceUnderTest.book("BK-TEST", 200);
if (result != 220) {
    throw new AssertionError("Tong tien khong dung");
}
```

Replacing the `BookingRepository` instance **cuts off the execution branch leading to `DatabaseClient`** in this test. However, `BookingService → PriceCalculator → FeePolicy` still exists because the test uses the real calculator and policy. If you need to test the service's coordination logic alone without depending on fee rules, you can abstract the pricing role with an interface and provide a fake calculator through the constructor. Interfaces should only be added when there is a clear need for substitution, variation, or a design boundary.

Test scope should match what you want to prove:

| Test level | Dependency graph used | What is verified |
| --- | --- | --- |
| Unit test for service | Service + fake repository + chosen calculator/policy | Coordination rules, data sent to repository |
| Integration test for storage | Repository + database client + test database | Persistence communication, configuration, queries, and mapping |
| End-to-end flow test | Controller + service + real collaborators or test environment | Multi-layer processing path and how the system responds |

A unit test for the service **does not prove** that the real repository connects to the DB properly. Conversely, a DB integration test does not replace checking the service's business rules. Looking at dependency paths helps select which part of the graph should appear in each test.

## 6. Easy-to-Misunderstand Scenarios

### 6.1. Hiding Dependencies by Calling `new` Deep Inside a Class

```java
final class BadBookingService {
    void book(String id) {
        DatabaseClient db = new DatabaseClient();
        db.insertBooking(id, 100);
    }
}
```

`BadBookingService` still directly depends on `DatabaseClient` in source code, but its constructor does not show this; the code chooses the implementation itself and controls the object's lifecycle. During testing, replacing `DatabaseClient` becomes difficult. Constructor injection makes direct dependencies explicit and lets elsewhere manage object creation.

### 6.2. Passing Every Deepest Dependency All the Way Up to the Controller

There is no need to change `BookingController`'s constructor to `BookingController(BookingService, DatabaseClient, FeePolicy)` just because booking goes through two objects in lower layers. Doing so forces the controller to know details of layers it does not directly use. Each component should request **the direct collaborators required for its own responsibility**; the composition root is responsible for completing the rest of the dependency path.

### 6.3. Assuming an Interface Eliminates All Indirect Dependencies

`BookingService` depends on `BookingRepository` as an interface, so it is not forced to compile against a concrete DB storage class. However, when running with `DatabaseBookingRepository`, the `Service → Repository → DatabaseClient` path still exists. An interface reduces tight coupling between classes at a design boundary; it does not make the database disappear from the runtime architecture.

### 6.4. Ignoring Scope, Lifecycle, and Instance Sharing

When multiple dependency paths meet at the same object, you must decide whether the object is **shared** or **created separately**. For instance, a shared `DatabaseClient` may be appropriate if the implementation is designed to be safe for concurrent access and manages resources properly. Conversely, an application-scoped service holding a direct reference to a `RequestContext` valid only for one request can lead to wrong-context data. Depending on requirements, the composition root or container must manage scope, create per-request objects, or provide a context-appropriate lookup mechanism instead of retaining an expired instance.

### 6.5. Creating Dependency Cycles

A graph `A → B → C → A` forms a cycle. If all three constructors require the other instance immediately at initialization, normal wiring has no starting point. Constructor injection often makes such cycles obvious. You should revisit responsibilities: extract part of the logic into a third component, invert call direction through an appropriate contract, or use events if the business flow allows. Adding lazy creation just to hide a cycle can make the design harder to understand.

## 7. How to Trace a Dependency Path When Reading or Modifying Code

1. **Choose a starting node**, such as a failing endpoint or a service under test.
2. **List direct dependencies** from constructors, fields, and actually used collaborators; note interface types if present.
3. **Find the wiring site** to see which concrete implementation is passed to each interface and each instance's scope.
4. **Follow each edge** to the component under investigation. Note which branches can be invoked in the case being examined.
5. **Place test or error-handling boundaries** at the layer with enough context to act: fake a direct dependency in unit tests; test the whole path in integration tests; translate technical errors into business messages at the appropriate layer.

For example, if saving a booking fails, the path to inspect is `Controller → Service → Repository → DatabaseClient`. If the total price is wrong while saving succeeds, you should likely start on the `Service → PriceCalculator → FeePolicy` branch. This is a way to **narrow down where to investigate**, not to conclude the root cause from a diagram alone.

## 8. Self-Check

**Scenario A.** Given `A → B → C → D`, identify the direct and indirect dependencies of B. B directly depends on C and indirectly depends on D; A is in the opposite direction, so it is not a dependency of B along the arrow direction being examined.

**Scenario B.** If `DatabaseBookingRepository` is replaced with `InMemoryBookingRepository` without editing `BookingService`, which path changes? The edge from the service to the `BookingRepository` contract remains unchanged at the source-code level; the runtime object branch behind the repository changes and may no longer include `DatabaseClient`.

**Scenario C.** If the controller calls the service, but one processing branch only reads cached data and does not call the repository, can we say that request accessed the DB? No. The presence of a dependency path in the wiring graph does not guarantee every call traverses the entire path.

**Scenario D.** If a service's constructor takes 12 collaborators, should we move all of them to the controller to "simplify DI"? No. You should review the service's responsibilities and cohesion, split out logical parts, and let the composition root wire each class according to its responsibilities.

A good DI design does not mean indirect dependencies vanish. It makes **direct dependencies explicit**, keeps details in the right layer, and lets you observe and control **multi-layer dependency paths** when configuring lifecycles, testing, and troubleshooting.
