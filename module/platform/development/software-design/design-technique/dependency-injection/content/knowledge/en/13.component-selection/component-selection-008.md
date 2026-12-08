# Generic Types and Challenges in Distinguishing Similar Dependencies

When a Java application uses **Dependency Injection (DI)**, passing collaborators via constructor makes clear what a business class requires. However, when multiple dependencies share the same interface—especially a **generic** interface such as `Store<T>`—another question arises: **how do we pick the right instance for the right role?**

For example, `BookingService` needs a `Store<Booking>` to store active bookings; `CustomerService` needs a `Store<Customer>` to store customers. Both dependencies share the interface name `Store`, but differ in type arguments. Even trickier, if the app also needs **two `Store<Booking>` instances**—one for primary data and one for historical archives—both share the *exact same generic type* yet serve **different purposes**. Mixing them up still compiles and may only be caught when data ends up in the wrong place.

This lesson belongs to the **Component Selection** chapter of **Dependency Injection and Inversion of Control (IoC)**. We will distinguish Java generics' compile-time type safety from a composition root's or DI container's dependency selection capabilities; practice constructor injection, role-based naming, scope management, and plain Java testing before scaling to a container.

## 1. Two kinds of "similar" types to distinguish

Consider a general data storage contract:

```java
interface Store<T> {
    void save(T value);
    T findById(String id);
}
```

We might use:

```java
Store<Booking> bookingStore;
Store<Customer> customerStore;

Store<Booking> activeBookingStore;
Store<Booking> archivedBookingStore;
```

These two pairs differ fundamentally:

| Case | Declared types | Enough info to distinguish? | Main issue |
| --- | --- | --- | --- |
| Storing bookings vs. storing customers | `Store<Booking>`, `Store<Customer>` | **Yes** at Java source type-checking level | Container must understand generic signatures to select bindings automatically |
| Storing active bookings vs. archived bookings | `Store<Booking>`, `Store<Booking>` | **No**: identical type and generic argument | Must express **role** via separate contracts, qualifiers, or explicit wiring config |
| Two `PaymentGateway` instances for sandbox and production | `PaymentGateway`, `PaymentGateway` | **No**: identical non-generic interface | Select by environment at configuration time to avoid ambiguity |

Java generics prevent accidentally passing a `Store<Customer>` where `Store<Booking>` is expected:

```java
// Illustrates compile-time error, not standalone runnable code.
Store<Booking> bookings = new InMemoryStore<>(Booking::id);
Store<Customer> customers = new InMemoryStore<>(Customer::id);

bookings = customers; // Compile error: incompatible types.
```

However, Java **cannot** distinguish the business meaning of two variables both typed `Store<Booking>`. Given a constructor `BookingService(Store<Booking> active, Store<Booking> archive)`, swapping the two arguments still compiles. Selecting dependencies is therefore both a **type** problem and a **role** problem.

## 2. Type erasure: what does Java keep and what does it erase?

Java generics rely largely on **type erasure**: type parameters let the compiler check validity, while normal objects at runtime do not carry a distinct `Class` for each generic parameterization.

```java
Store<Booking> bookings = new InMemoryStore<>(Booking::id);
Store<Customer> customers = new InMemoryStore<>(Customer::id);

boolean sameRuntimeClass = bookings.getClass() == customers.getClass();
// true: both are instances of InMemoryStore at runtime.
```

The following syntax is invalid:

```java
// Example that DOES NOT compile:
Store<Booking>.class;                  // No such class literal.
Object item = bookings;
boolean ok = item instanceof Store<Booking>; // Cannot test T like this.
```

Instead, you can check raw types or unbounded wildcards:

```java
boolean someStore = bookings instanceof Store<?>;
// true, yet DOES NOT prove whether it is Store<Booking> or Store<Customer>.
```

One nuance must be stated accurately: **type erasure does not mean every piece of generic information disappears from bytecode**. For instance, when declaring a field `Store<Booking>` or constructor parameter `Store<Customer>`, Java Reflection can often inspect the **declared generic signature** via `Field.getGenericType()` or `Method.getGenericParameterTypes()`. That differs from distinguishing two instances `new InMemoryStore<Booking>(...)` and `new InMemoryStore<Customer>(...)` solely via `getClass()`.

```java
// Illustrative example using BookingService defined in Section 5:
java.lang.reflect.Field field =
    BookingService.class.getDeclaredField("activeStore");
java.lang.reflect.Type declaredType = field.getGenericType();
System.out.println(declaredType.getTypeName());
// Typically: Store<Booking>
```

Some DI containers use generic signatures at injection points and component metadata to filter candidates. **Capabilities and selection rules vary across containers and binding styles**. With unresolved type variables, raw types, proxies, or complex factories, never assume a container will always infer the right one.

In particular, when **two dependencies are both `Store<Booking>`**, even generic metadata cannot tell which is "active" and which is "archive." Extra role information is required.

## 3. Constructor injection shows dependencies, but not always roles

Consider this constructor:

```java
final class AmbiguousBookingService {
    private final Store<Booking> activeStore;
    private final Store<Booking> archiveStore;

    AmbiguousBookingService(
            Store<Booking> activeStore,
            Store<Booking> archiveStore) {
        this.activeStore = java.util.Objects.requireNonNull(activeStore);
        this.archiveStore = java.util.Objects.requireNonNull(archiveStore);
    }
}
```

To a developer writing the composition root, the two parameters have distinct names. Yet the compiler sees **the exact same type**; both calls below are valid:

```java
// Assuming active and archive are both typed Store<Booking>.
new AmbiguousBookingService(active, archive); // Intended.
new AmbiguousBookingService(archive, active); // Still compiles, but swaps roles!
```

If both use `InMemoryStore<Booking>`, checking `getClass()` will not catch the swap either. A DI container relying solely on type sees two candidates matching `Store<Booking>`; how ambiguity is handled is framework-specific. Relying purely on parameter position or variable names to prevent bugs is fragile.

A clearer design **encodes business roles into contracts**:

```java
interface BookingArchive {
    void record(Booking booking);
    Booking find(String bookingId);
}

final class BookingService {
    private final Store<Booking> activeStore;
    private final BookingArchive archive;

    BookingService(Store<Booking> activeStore, BookingArchive archive) {
        this.activeStore =
            java.util.Objects.requireNonNull(activeStore, "activeStore");
        this.archive = java.util.Objects.requireNonNull(archive, "archive");
    }
}
```

Now swapping `activeStore` and `archive` will not compile: `BookingArchive` is a distinct type from `Store<Booking>`. The composition root can still use a `Store<Booking>` as the storage layer beneath a `BookingArchive` adapter. This improves type safety on the service API while expressing domain language clearly.

You do not need a dedicated interface for every object. If two instances of the same type are genuinely just two configurations of one contract without distinct domain roles, **qualifiers or named bindings** may fit better.

## 4. Three ways to pick the right dependency

### 4.1. Use generic parameters when the type itself distinguishes enough

For instance, `Store<Booking>` and `Store<Customer>` have distinct data-type contracts. In **manual DI**, the composition root passes compiler-checked variables:

```java
Store<Booking> bookingStore = new InMemoryStore<>(Booking::id);
Store<Customer> customerStore = new InMemoryStore<>(Customer::id);

BookingService bookings = new BookingService(bookingStore, archive);
CustomerService customers = new CustomerService(customerStore);
```

When using a container, verify whether the container distinguishes generic bindings by `T` and how each binding must be registered. Never assume that because Java lets you declare `Store<Booking>`, every container automatically picks the right match.

### 4.2. Use distinct contracts when roles are domain concepts

If primary booking storage and historical archiving differ in behavior, rules, or ownership, designing `BookingArchive`, `BookingRepository`, `BookingSnapshotWriter`, or responsibility-focused contracts clarifies architectural boundaries.

```mermaid
flowchart TD
    Root["Composition root"]
    Root --> Active["InMemoryStore<Booking> — active"]
    Root --> ArchiveStore["InMemoryStore<Booking> — history"]
    ArchiveStore --> Adapter["StoreBackedBookingArchive"]
    Active --> Service["BookingService"]
    Adapter --> Service
    Service --> Endpoint["Booking entry point"]
```

The graph shows how **the same generic implementation** can sit behind two different roles. The signature `BookingService(Store<Booking>, BookingArchive)` exposes that distinction, while the composition root specifies exactly where each object is created and wired.

### 4.3. Use qualifiers when sharing a contract across multiple implementations

A container may support **qualifiers**, binding names, or framework annotations to distinguish two same-typed dependencies. Conceptual example:

```java
// Pseudocode illustrating DI container concepts, not standalone Java:
// @Qualifier("active")  Store<Booking> activeStore;
// @Qualifier("archive") Store<Booking> archiveStore;
```

Qualifiers carry **role or selection policy** metadata without changing type erasure. Do not invent custom annotations assuming any container will understand them: use mechanisms supported by your framework and verify its registration/resolution rules.

If multiple implementations share a contract and one must be chosen **once per environment** (such as sandbox vs. production), the composition root should read config and pick a valid implementation. If the choice **varies per request**, inject a strongly typed router or factory; avoid having services read config ad-hoc or query a global service locator on every call.

| Situation | Usually suitable approach | What to check |
| --- | --- | --- |
| `Store<Booking>` and `Store<Customer>` | Generic types + explicit bindings | Does the container understand generic signatures? |
| Two `Store<Booking>` instances with different domain roles | Distinct contract or explicit qualifier | Is there a risk of swapping instances or writing to the wrong place? |
| One `Gateway` with two environment options | Select implementation at composition root | Does invalid config fail fast? |
| Multiple `Handler<Booking>` instances in a pipeline | Collection/multibinding in container or manual wiring | Are ordering and the active handler set specified clearly? |

## 5. Plain Java example: same generic type, multiple roles

The example below runs without any framework. We use `Store<T>` for `Booking` and `Customer`, while distinguishing **active bookings** from **archived bookings** via the `BookingArchive` contract. Both booking stores have runtime class `InMemoryStore`; **wiring position and contracts** define their roles.

Create `GenericSelectionDemo.java`:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.function.Function;

final class Booking {
    private final String id;
    private final int nights;

    Booking(String id, int nights) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid bookingId");
        }
        if (nights <= 0) {
            throw new IllegalArgumentException("nights must be > 0");
        }
        this.id = id;
        this.nights = nights;
    }

    String id() {
        return id;
    }

    int nights() {
        return nights;
    }
}

final class Customer {
    private final String id;
    private final String name;

    Customer(String id, String name) {
        if (id == null || !id.matches("[A-Za-z0-9-]+")) {
            throw new IllegalArgumentException("Invalid customerId");
        }
        if (name == null || name.trim().isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        this.id = id;
        this.name = name.trim();
    }

    String id() {
        return id;
    }

    String name() {
        return name;
    }
}

interface Store<T> {
    void save(T value);
    T findById(String id);
}

final class InMemoryStore<T> implements Store<T> {
    private final Map<String, T> values = new HashMap<>();
    private final Function<T, String> idOf;

    InMemoryStore(Function<T, String> idOf) {
        this.idOf = Objects.requireNonNull(idOf, "idOf");
    }

    @Override
    public void save(T value) {
        Objects.requireNonNull(value, "value");
        values.put(idOf.apply(value), value);
    }

    @Override
    public T findById(String id) {
        return values.get(id);
    }
}

interface BookingArchive {
    void record(Booking booking);
    Booking find(String bookingId);
}

final class StoreBackedBookingArchive implements BookingArchive {
    private final Store<Booking> archiveStore;

    StoreBackedBookingArchive(Store<Booking> archiveStore) {
        this.archiveStore = Objects.requireNonNull(
            archiveStore, "archiveStore");
    }

    @Override
    public void record(Booking booking) {
        archiveStore.save(booking);
    }

    @Override
    public Booking find(String bookingId) {
        return archiveStore.findById(bookingId);
    }
}

final class BookingService {
    private final Store<Booking> activeStore;
    private final BookingArchive archive;

    BookingService(Store<Booking> activeStore, BookingArchive archive) {
        this.activeStore = Objects.requireNonNull(activeStore, "activeStore");
        this.archive = Objects.requireNonNull(archive, "archive");
    }

    Booking create(Booking booking) {
        Objects.requireNonNull(booking, "booking");
        activeStore.save(booking);
        archive.record(booking);
        return booking;
    }

    Booking findActive(String id) {
        return activeStore.findById(id);
    }
}

final class CustomerService {
    private final Store<Customer> customerStore;

    CustomerService(Store<Customer> customerStore) {
        this.customerStore = Objects.requireNonNull(
            customerStore, "customerStore");
    }

    Customer register(Customer customer) {
        customerStore.save(Objects.requireNonNull(customer, "customer"));
        return customer;
    }

    Customer find(String id) {
        return customerStore.findById(id);
    }
}

final class ApplicationGraph {
    private final BookingService bookings;
    private final CustomerService customers;
    private final BookingArchive bookingArchive;

    ApplicationGraph(BookingService bookings,
                     CustomerService customers,
                     BookingArchive bookingArchive) {
        this.bookings = Objects.requireNonNull(bookings, "bookings");
        this.customers = Objects.requireNonNull(customers, "customers");
        this.bookingArchive = Objects.requireNonNull(
            bookingArchive, "bookingArchive");
    }

    BookingService bookings() {
        return bookings;
    }

    CustomerService customers() {
        return customers;
    }

    BookingArchive bookingArchive() {
        return bookingArchive;
    }
}

final class CompositionRoot {
    private CompositionRoot() {
    }

    static ApplicationGraph build() {
        // Three instances of the same generic class, serving three clear roles.
        Store<Booking> activeBookings = new InMemoryStore<>(Booking::id);
        Store<Booking> historicalBookings = new InMemoryStore<>(Booking::id);
        Store<Customer> customers = new InMemoryStore<>(Customer::id);

        BookingArchive archive =
            new StoreBackedBookingArchive(historicalBookings);
        BookingService bookingService =
            new BookingService(activeBookings, archive);
        CustomerService customerService = new CustomerService(customers);

        return new ApplicationGraph(bookingService, customerService, archive);
    }
}

public class GenericSelectionDemo {
    public static void main(String[] args) {
        ApplicationGraph app = CompositionRoot.build();

        Booking booking = app.bookings().create(new Booking("BK-001", 3));
        Customer customer =
            app.customers().register(new Customer("CU-001", "An"));

        Booking active = app.bookings().findActive(booking.id());
        Booking archived = app.bookingArchive().find(booking.id());
        Customer savedCustomer = app.customers().find(customer.id());

        System.out.println("ACTIVE " + active.id()
            + " nights=" + active.nights());
        System.out.println("ARCHIVED " + archived.id());
        System.out.println("CUSTOMER " + savedCustomer.id()
            + " " + savedCustomer.name());
    }
}
```

Compile and run with JDK 8 or later:

```bash
javac GenericSelectionDemo.java
java GenericSelectionDemo
```

Expected output:

```text
ACTIVE BK-001 nights=3
ARCHIVED BK-001
CUSTOMER CU-001 An
```

Inside `CompositionRoot.build()`, there are three `new InMemoryStore<>(...)` calls, each with a **named role**. Two independent `Store<Booking>` instances are wired to active storage and `StoreBackedBookingArchive`; `Store<Customer>` is wired into `CustomerService`. `BookingService` and `CustomerService` remain unaware of concrete implementations.

At the Java type level, `Store<Customer>` cannot be passed to `BookingService`'s constructor where `Store<Booking>` is required. And for the two `Store<Booking>` roles, the `BookingArchive` contract lets the service express a specialized role and prevents signature ambiguity.

**Example limitations:** `InMemoryStore` uses `HashMap` and suits only sequential demonstration. When sharing instances across concurrent requests/threads, pick suitable data structures, synchronization protocols, and consistency rules. Both booking stores reference the same `Booking` object in the example; because `Booking` is immutable, field mutation bugs cannot occur. If independent snapshots or immutable history are needed, the archive adapter must implement an appropriate copy/storage policy.

## 6. Testing both type safety and wiring roles

A good unit test verifies **the service calls the right collaborators**; a composition root test verifies **each role receives the right instance and does not accidentally share state**.

Create `GenericSelectionDemoTest.java` in the same directory:

```java
import java.lang.reflect.ParameterizedType;
import java.lang.reflect.Type;

public class GenericSelectionDemoTest {
    static final class RecordingArchive implements BookingArchive {
        private Booking recorded;
        private int calls;

        @Override
        public void record(Booking booking) {
            recorded = booking;
            calls++;
        }

        @Override
        public Booking find(String bookingId) {
            return recorded != null && recorded.id().equals(bookingId)
                ? recorded : null;
        }
    }

    public static void main(String[] args) throws Exception {
        // Unit test: constructor lets us inject exact collaborators.
        Store<Booking> active = new InMemoryStore<>(Booking::id);
        RecordingArchive archive = new RecordingArchive();
        BookingService service = new BookingService(active, archive);
        Booking booking = service.create(new Booking("BK-TEST", 2));

        check(active.findById("BK-TEST") == booking,
            "Wrong instance in active store");
        check(archive.find("BK-TEST") == booking,
            "Wrong instance in archive store");
        check(archive.calls == 1, "Archive must be called once");

        // Wiring test: two booking stores have independent state.
        ApplicationGraph app = CompositionRoot.build();
        Booking archivedOnly = new Booking("BK-HISTORY", 4);
        app.bookingArchive().record(archivedOnly);
        check(app.bookingArchive().find("BK-HISTORY") == archivedOnly,
            "Archive must retain booking");
        check(app.bookings().findActive("BK-HISTORY") == null,
            "Active store must not share Map with archive");

        // Different generic parameters, same runtime class object.
        Store<Booking> bookingStore = new InMemoryStore<>(Booking::id);
        Store<Customer> customerStore = new InMemoryStore<>(Customer::id);
        check(bookingStore.getClass() == customerStore.getClass(),
            "Type erasure: must share the same runtime class");

        // Declared field's generic signature is still readable via Reflection.
        Type genericType =
            BookingService.class.getDeclaredField("activeStore")
                .getGenericType();
        check(genericType instanceof ParameterizedType,
            "Must observe field's generic signature");
        ParameterizedType parameterized = (ParameterizedType) genericType;
        check(parameterized.getRawType() == Store.class,
            "Raw type must be Store");
        check(parameterized.getActualTypeArguments()[0] == Booking.class,
            "Declared generic argument must be Booking");

        System.out.println("GenericSelectionDemoTest PASSED");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

Run:

```bash
javac GenericSelectionDemo.java GenericSelectionDemoTest.java
java GenericSelectionDemoTest
```

Expected output:

```text
GenericSelectionDemoTest PASSED
```

The Reflection check only illustrates reading a **declared field's generic signature**. It does not mean `bookingStore.getClass()` can recover the `Booking` type argument from the instance; that information is erased in ordinary runtime classes. The wiring test also confirms only that the two `InMemoryStore` instances maintain separate maps in the same process; it does not evaluate concurrent repositories, persistence, or multi-process behavior.

## 7. Registering generic components in a DI container

When moving from manual DI to a container, separate three concerns:

1. **Describe the injection point:** does the constructor ask for `Store<Booking>`, `Store<Customer>`, or a dedicated role such as `BookingArchive`?
2. **Register candidates/bindings:** how is the container configured to instantiate each implementation, and does it preserve binding generic metadata?
3. **Resolve multiple candidates:** if more than one candidate matches, use qualifiers, binding names, configuration conditions, or distinct role contracts per container rules.

A checklist avoids guesswork:

| Question | How to verify |
| --- | --- |
| Does the container treat `Store<Booking>` differently from `Store<Customer>` on injection? | Read your container's generic matching docs; write a startup test |
| If two beans satisfy `Store<Booking>`, which is chosen? | Declare explicit qualifiers/roles; test that misconfiguration is rejected |
| Does the container use constructor parameter names for selection? | Check conventions and metadata requirements; do not rely silently on parameter names |
| If a constructor is overloaded, how is one chosen? | Specify the injection path per framework rules |
| Do two instances of the same implementation share the same scope? | Verify scope, lifecycle, and identity upon injection |

Some containers throw **ambiguous dependency** when multiple candidates exist; others have defaults or priority mechanisms. No single rule applies across all Java DI libraries. Designing clear constructors and bindings ensures errors surface at startup rather than producing silent, hard-to-trace behavior.

For collection injection such as `List<Handler<Booking>>`, the question goes beyond element types: **which handlers are included, does order matter, and are duplicates permitted?** If a workflow requires order, enforce it via configuration or explicit contracts rather than assuming registration order is always fixed.

## 8. Do type tokens solve everything?

Sometimes a generic factory or store needs runtime type checking. You can pass a `Class<T>` as a **type token**:

```java
final class TypedValueReader<T> {
    private final Class<T> type;

    TypedValueReader(Class<T> type) {
        this.type = java.util.Objects.requireNonNull(type);
    }

    T read(Object value) {
        return type.cast(value); // May throw ClassCastException if wrong type.
    }
}

TypedValueReader<Booking> reader =
    new TypedValueReader<>(Booking.class);
```

`Class<Booking>` lets you check at runtime whether an object is a `Booking` and makes type information explicit. Yet it has two limits:

- Plain `Class<T>` type tokens cannot fully represent nested generics like `List<Booking>`; capturing complete parameterized types requires richer type representations, depending on libraries and design.
- **Two `Store<Booking>` instances for active and archive roles still share the same token `Booking.class`.** A type token cannot replace qualifiers or role contracts.

Do not build a generic registry taking `Class<?>` and returning `Object` with casts scattered across business logic to "solve" selection. When services query a registry themselves, dependencies are hidden from constructors again, working against **readable, testable DI/IoC**.

## 9. Scope and ownership: same type does not mean same instance

In the example, three `InMemoryStore` objects share the same class yet hold **three independent state maps**. Conversely, if the composition root passes the **same** `Store<Booking>` instance to both active and archive, those two roles share data:

```java
Store<Booking> shared = new InMemoryStore<>(Booking::id);
BookingArchive archive = new StoreBackedBookingArchive(shared);
BookingService service = new BookingService(shared, archive);
// Active and archive both operate on one map: risk of corrupting domain semantics.
```

That snippet is completely type-safe; the bug is **a state-sharing decision**. At the composition root, verify:

- **Identity:** are two roles receiving the same object or two separate objects?
- **State:** which data is shared, and which must remain isolated?
- **Concurrency:** is the implementation safe when shared across threads?
- **Scope:** one instance per application, per tenant, per request, or per operation?
- **Ownership:** if an adapter uses connections/files/streams, who closes the resource and when?

A singleton `Store<Booking>` can fit when it represents a shared data store designed to be thread-safe. A request-scoped instance fits per-request state. **Generic types do not dictate scope**, and having different generic types does not require different lifetimes.

If repositories share a connection pool, the composition root or a lifecycle manager usually owns closing that pool on shutdown; services should not close the pool after each call. If a request borrows its own connection/transaction, that resource should be returned or closed when the request finishes. Separating role, instance identity, and ownership avoids one branch closing a resource while another still uses it.

## 10. Common mistakes when selecting generic dependencies

| Mistake | Why it is dangerous | How to handle |
| --- | --- | --- |
| Assuming `Store<Booking>` and `Store<Customer>` are distinct runtime classes | Type erasure means both can be `InMemoryStore.class` | Rely on typed binding declarations and verify container behavior |
| Two `Store<Booking>` instances for different purposes without explicit roles | Active and archive can be swapped without compiler errors | Dedicated domain contracts or explicit qualifiers |
| Using raw type `Store` | Loses compile-time type-parameter checking and invites unchecked operations | Keep `Store<T>` parameterized across APIs |
| Using `Map<String, Object>` or service locator to fetch all dependencies | Hides dependencies, introduces casts and string keys | Constructor injection and specialized factories when needed |
| Assuming custom qualifiers are understood by every container | Each container recognizes its own annotations/bindings | Configure per docs and test real wiring |
| Creating two separate objects when one shared store is required | Two isolated state maps cause inconsistent reads/writes | Pick identity/scope intentionally at the composition root |
| Reusing one object for two roles that must stay isolated | Active and archived data bleed into each other | Separate instances or model distinct storage contracts |
| Skipping startup checks for multiple candidates | Silently picks the wrong implementation or fails late | Check ambiguity, qualifiers, bindings, and startup state |

## 11. Process for component selection with generics

1. **List injection points** and full types, e.g., `Store<Booking>`, `Store<Customer>`, and historical `Store<Booking>`.
2. **Separate type from role:** does type parameter `T` distinguish enough? If the same `T` serves distinct meanings, name the roles and consider separate interfaces or qualifiers.
3. **Decide implementations at the composition root:** choose which instances to create, name variables by role, and pass them to the right constructor slots.
4. **Verify generic metadata when using a container:** register complete bindings, confirm resolution respects `T`, and catch ambiguous candidates.
5. **Define scope, state, and ownership:** do two components share an instance, hold request state, and who closes resources?
6. **Test along boundaries:** unit-test services with fakes/recorders; test wiring to confirm roles and identity; integration-test real adapters as needed.
7. **Keep configuration traceable:** when adding a new implementation, readers should be able to trace from injection point to binding and selected instance.

## 12. Self-study exercises

**Exercise 1 — Distinguishing generic types.** You have `Cache<Booking>` and `Cache<Customer>`, both implemented by `InMemoryCache<T>`. Write constructors for two services, instantiate the corresponding caches at the composition root, and explain why `cache.getClass()` cannot tell which data type a cache holds.

**Exercise 2 — Two dependencies of the same type.** `PaymentService` takes `Gateway<Transaction> primaryGateway` and `Gateway<Transaction> fallbackGateway`. Swapping the two arguments still compiles. Propose role-specific interfaces or qualifiers; explain when to prefer each approach and how to test selection.

**Exercise 3 — Generic metadata.** Use Reflection to inspect `BookingService.activeStore` and `CustomerService.customerStore` via `getDeclaredField(...).getGenericType()`. Compare the declared generic parameters with `getClass()` of the two `InMemoryStore` instances.

**Exercise 4 — Identity test.** Modify `CompositionRoot.build()` to accidentally share one `Store<Booking>` for both active and archive. Use a test asserting "a booking recorded only in archive must not appear in active" to prove the wiring bug, then restore separate instances.

**Exercise 5 — When are generics unnecessary?** If a repository serves only `Booking` and needs no reusable generic contract, evaluate whether `BookingRepository` is clearer than `Store<Booking>`. Do not introduce generics just to shorten code.

**Exercise 6 — Choosing container bindings.** Suppose a container finds two beans of type `Store<Booking>`. Describe the qualifier or binding configuration needed and how to write a startup test ensuring `BookingService` receives the right instance. Do not assume the container matches by variable name unless verified.

**Core takeaway:** generics let Java distinguish `Store<Booking>` from `Store<Customer>` in source code, yet **type erasure limits what can be distinguished from runtime classes alone**. When two dependencies share the same generic type yet serve different roles, you need an **explicit role contract or selection rule**. A composition root and DI container wire accurately only when **type**, **role**, **scope**, and **instance identity** are all explicitly specified—the foundation for a testable, extensible DI design.
