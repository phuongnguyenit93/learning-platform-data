# Refactoring a Self-Instantiating Repository Service to Constructor Injection

In many Java applications, a service is written quickly by **self-instantiating its repository** inside a constructor or field:

~~~java
final class CustomerRegistrationService {
    private final InMemoryCustomerRepository repository =
            new InMemoryCustomerRepository();

    // register(...) uses the repository above.
}
~~~

This approach looks convenient: callers only need `new CustomerRegistrationService()`. However, the service is simultaneously deciding **how to create the storage infrastructure** and **how to execute the customer registration business logic**. When switching to JDBC, adding connection configuration, or writing unit tests without touching a database, you will have to modify the service itself.

This **practice** exercise walks through a small but complete refactoring in the **DEPENDENCY_INJECTION** module: from a class that creates its own repository to a class that **receives its repository via its constructor**, wired at the **composition root**. This is how **Dependency Injection (DI)** and **Inversion of Control (IoC)** are applied in **plain Java**, before considering a DI container.

What must remain unchanged throughout the process is the **business behavior**: names and emails are normalized, new customers are saved, and duplicate emails are rejected. What must change is the **dependency direction and where objects are created**, not the registration rules.

## 1. Objectives, Practice Conditions, and Completion Criteria

**Environment requirements:** Java 17 or later, a terminal capable of running `javac` and `java`, with no need for Maven, Gradle, Spring, or a database.

You have completed the exercise when you can demonstrate that:

1. `CustomerRegistrationService` **does not call `new InMemoryCustomerRepository()`** and does not look up a repository from a global registry.
2. The service constructor requires `CustomerRepository` and rejects `null`.
3. `CustomerRepository` describes the **needed behavior**, not concrete storage details.
4. `main` or the bootstrap **creates a repository** and passes that exact instance into the service.
5. The repository can be replaced with a **fake** to verify data normalization, execution order, and errors without starting infrastructure.
6. Two services passed the **same repository instance** can share data stored in that repository; two separate repositories do not automatically share data.
7. Owners of real storage resources have a clear **scope and lifecycle** policy.

**Scope:** The exercise uses an in-memory repository to make the object graph visible. It does not set up a real database, build a mini DI container, or cover the Content QA/specialized refactoring rounds of other lessons.

### Practice Files

We use three standalone files so you can easily compare them:

| File | Role | How to Run |
| --- | --- | --- |
| `Before.java` | Service version that creates its own repository | `javac Before.java` then `java Before` |
| `After.java` | Version with constructor injection applied | `javac After.java` then `java After` |
| `AfterTest.java` | Unit tests with a fake and a wiring smoke test | `javac After.java AfterTest.java` then `java AfterTest` |

The domain types in both versions are placed as **nested types** inside `Before` and `After` so you can save all three files in the **same directory** without class name collisions. In a real project, split them into files/packages according to their responsibilities.

## 2. Business Scenario to Preserve

The system accepts a name and email to register a customer:

~~~text
Input:
  name  = "  Mai  "
  email = "  MAI@EXAMPLE.TEST  "

Output on successful registration:
  Customer(name = "Mai", email = "mai@example.test")

When registering again with the same normalized email:
  Rejected with DuplicateCustomerException
~~~

To stay focused on DI, we use three simple rules:

- Name must not be `null` or whitespace-only; when saved, it must be `trim()`med.
- Email must not be `null` or blank; when saved, it must be `trim()`med and lowercased using `Locale.ROOT`; the example only performs a minimal check for the `@` character and is **not** a substitute for a production email validator.
- The repository does not add a second customer with the same **normalized email**; the insert operation returns `false` if the email already exists.

From these requirements, we have distinct responsibilities:

| Responsibility | Who Owns It? |
| --- | --- |
| Normalizing name/email and deciding the business error on duplicates | `CustomerRegistrationService` |
| Providing the customer save operation and detecting existing keys | `CustomerRepository` / storage adapter |
| Choosing which repository, creating instances, and passing them to the service | Composition root (`main`) |
| Creating and closing connections/pools/sessions when using real infrastructure | Resource owner at the application boundary or unit of work |

Separating the first three parts is the main goal of this exercise. The lifecycle part will be used to check whether the design still holds as the application grows.

## 3. Step 0 — Observing the Tightly Coupled Version

Save the following into `Before.java`. This is a **standalone program** that can be compiled with Java 17.

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

public class Before {
    record Customer(String name, String email) {}

    static final class InMemoryCustomerRepository {
        private final Map<String, Customer> byEmail =
                new ConcurrentHashMap<>();

        boolean insertIfAbsent(Customer customer) {
            Objects.requireNonNull(customer, "customer");
            return byEmail.putIfAbsent(
                    customer.email(), customer) == null;
        }
    }

    static final class CustomerRegistrationService {
        // Problem: the service decides and creates the concrete adapter itself.
        private final InMemoryCustomerRepository repository =
                new InMemoryCustomerRepository();

        Customer register(String name, String email) {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("Invalid name");
            }
            if (email == null || email.isBlank()) {
                throw new IllegalArgumentException("Invalid email");
            }

            String normalizedName = name.trim();
            String normalizedEmail =
                    email.trim().toLowerCase(Locale.ROOT);

            if (!normalizedEmail.contains("@")) {
                throw new IllegalArgumentException("Invalid email");
            }

            Customer customer =
                    new Customer(normalizedName, normalizedEmail);

            if (!repository.insertIfAbsent(customer)) {
                throw new IllegalStateException(
                        "Duplicate customer: " + normalizedEmail);
            }

            return customer;
        }
    }

    public static void main(String[] args) {
        CustomerRegistrationService first =
                new CustomerRegistrationService();
        CustomerRegistrationService second =
                new CustomerRegistrationService();

        // Two services create two separate stores.
        System.out.println(
                "First: " + first.register(
                        "  Mai  ", " MAI@EXAMPLE.TEST ").email());

        System.out.println(
                "Second: " + second.register(
                        "Mai", "mai@example.test").email());
    }
}
~~~

Run:

~~~bash
javac Before.java
java Before
~~~

Expected output:

~~~text
First: mai@example.test
Second: mai@example.test
~~~

### Analyzing the Result and Limitations of the Old Approach

Each service has `new InMemoryCustomerRepository()` in its field initializer, so `first` and `second` are writing to **two different maps**. Therefore, both can register the same email. This **is not automatically a bug** if the two services genuinely need two independent stores, but it is a **scope decision hidden** inside the service.

Larger problems appear when you want to:

- **Share a repository:** there is no parameter on `new CustomerRegistrationService()` to supply an existing instance.
- **Swap adapters:** you must edit the business class to replace `InMemoryCustomerRepository` with a JDBC/HTTP adapter.
- **Test repository failures:** it is very hard to supply a fake that lets you test cases where the repository returns `false` or throws an exception.
- **Manage resources:** if the repository creates connections itself, the service becomes the implicit owner of resources; who closes them and when is not expressed at the composition root.
- **Read the object graph:** looking at `main`, you cannot tell that the service is creating a new data store.

The code above still **compiles and runs**, but the business layer is doing **infrastructure wiring** on behalf of the application boundary.

~~~mermaid
flowchart LR
    Main["main"] -->|"new"| Service["CustomerRegistrationService"]
    Service -->|"self new"| Repo["InMemoryCustomerRepository"]
    Repo --> Map["ConcurrentHashMap"]
~~~

**Refactoring goal:** replace the edge `Service --new--> concrete Repository` with the edge `Service --needs--> CustomerRepository`. The composition root is responsible for creating the implementation and passing it into the constructor.

## 4. Step 1 — Extracting a Narrow Repository Contract

In the refactored version, we define an interface:

~~~java
interface CustomerRepository {
    /**
     * Inserts the customer if the email does not already exist.
     *
     * @return true if inserted; false if the email is a duplicate.
     */
    boolean insertIfAbsent(Customer customer);
}
~~~

**Contract semantics:**

1. The caller passes a valid `Customer`; the email has already been normalized according to application rules.
2. A `true` result means the adapter accepted and added the new customer.
3. A `false` result means it was not added because the email already exists.
4. Infrastructure exceptions (if any) are **not** converted into `false`, because `false` already has its own business meaning.
5. If the system handles concurrent requests, the production adapter must guarantee uniqueness appropriate to the storage scope; for example, a database can use a **unique constraint** and conflict-handling mechanism.

The interface above is the **port needed by the use case**, containing no `Map`, SQL, connection string, or container lookup mechanism.

### Why not inject `Map<String, Customer>` directly into the service?

~~~java
// Unclear: business logic is coupled to a storage structure choice.
CustomerRegistrationService(Map<String, Customer> customers) { ... }
~~~

A `Map` does not fully express the contract "insert if email does not exist", does not specify error/transaction guarantees, and makes switching to a database difficult. The `CustomerRepository` interface lets the adapter implement the storage policy within the business contract.

There is also no need to add `findAll()`, `deleteAll()`, or `openTransaction()` just because they are "commonly found in repositories." **Declare only the capabilities the service currently needs**, then expand when a real use case requires it.

## 5. Step 2 — Moving the Repository into the Constructor

The decisive change is **not creating the repository inside the service**.

~~~diff
 final class CustomerRegistrationService {
-    private final InMemoryCustomerRepository repository =
-            new InMemoryCustomerRepository();
+    private final CustomerRepository repository;
+
+    CustomerRegistrationService(CustomerRepository repository) {
+        this.repository =
+                Objects.requireNonNull(repository, "repository");
+    }
 }
~~~

Immediate benefits:

- The service depends on an **interface** instead of a concrete storage class.
- The constructor forces the caller to choose a repository before creating the service.
- `Objects.requireNonNull` makes missing-dependency errors appear immediately at the initialization boundary.
- The `final` field ensures the service keeps the provided dependency reference and cannot swap it afterward.
- No setter or dynamic lookup is needed just to finish constructing the object.

**This is constructor injection in plain Java.** It does not require `@Autowired`, a DI container, reflection, or a special testing library.

### How does DI differ from the Dependency Inversion Principle (DIP)?

- **DI** is the act of passing a repository object into the service from the outside.
- **DIP** is the decision to make the business service depend on the **abstraction `CustomerRepository`**, while the concrete adapter implements that abstraction.
- **IoC** is transferring the authority to choose, create, and wire dependencies out of the service.
- **Composition root** is where those decisions are expressed in running code.

You can do DI while still injecting a concrete class. However, combining constructor injection with a meaningful port usually makes swapping adapters and testing much clearer.

## 6. Step 3 — Moving Adapter Creation to the Composition Root

Startup code must decide **which instance is provided**:

~~~java
InMemoryCustomerRepository repository =
        new InMemoryCustomerRepository();

CustomerRegistrationService service =
        new CustomerRegistrationService(repository);
~~~

If two services belong to the same application and need to see the same data, the composition root can pass the **same instance**:

~~~java
InMemoryCustomerRepository repository =
        new InMemoryCustomerRepository();

CustomerRegistrationService first =
        new CustomerRegistrationService(repository);

CustomerRegistrationService second =
        new CustomerRegistrationService(repository);
~~~

Before refactoring, each service created its own store. After refactoring, the composition root can **deliberately choose to share or supply separate instances**. DI itself **does not force every dependency to be a singleton**: scope is an application decision, not a property of constructors.

~~~mermaid
flowchart LR
    Root["main / composition root"] -->|"new"| Adapter["InMemoryCustomerRepository"]
    Root -->|"new service(repository)"| One["RegistrationService A"]
    Root -->|"new service(repository)"| Two["RegistrationService B"]
    One --> Port["CustomerRepository"]
    Two --> Port
    Adapter -.->|"implements"| Port
~~~

### A common trap: still instantiating inside the service when the argument is missing

Do not keep a shortcut:

~~~java
CustomerRegistrationService(CustomerRepository repository) {
    this.repository = repository != null
            ? repository
            : new InMemoryCustomerRepository();
}
~~~

This turns `null` into a signal to "use a default repository" without making it visible at the composition root; wiring mistakes are hidden. If the application truly needs a default, the **composition root** can select the default adapter and pass it to the constructor.

## 7. Step 4 — Complete Version After Refactoring

Save the following into `After.java`. You can place it in the same directory as `Before.java` because the types are nested inside two different classes.

~~~java
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;

public class After {
    // Immutable business data.
    public record Customer(String name, String email) {
        public Customer {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("Invalid name");
            }
            if (email == null || email.isBlank()) {
                throw new IllegalArgumentException("Invalid email");
            }
        }
    }

    // Port required by business logic, leaking no infrastructure details.
    @FunctionalInterface
    public interface CustomerRepository {
        boolean insertIfAbsent(Customer customer);
    }

    // Replaceable adapter that only knows how to store in RAM.
    public static final class InMemoryCustomerRepository
            implements CustomerRepository {
        private final Map<String, Customer> byEmail =
                new ConcurrentHashMap<>();

        @Override
        public boolean insertIfAbsent(Customer customer) {
            Objects.requireNonNull(customer, "customer");
            return byEmail.putIfAbsent(
                    customer.email(), customer) == null;
        }

        public int count() {
            return byEmail.size();
        }
    }

    public static final class DuplicateCustomerException
            extends RuntimeException {
        public DuplicateCustomerException(String email) {
            super("Duplicate customer: " + email);
        }
    }

    // Service no longer knows the repository implementation.
    public static final class CustomerRegistrationService {
        private final CustomerRepository repository;

        public CustomerRegistrationService(CustomerRepository repository) {
            this.repository =
                    Objects.requireNonNull(repository, "repository");
        }

        public Customer register(String name, String email) {
            if (name == null || name.isBlank()) {
                throw new IllegalArgumentException("Invalid name");
            }
            if (email == null || email.isBlank()) {
                throw new IllegalArgumentException("Invalid email");
            }

            String normalizedName = name.trim();
            String normalizedEmail =
                    email.trim().toLowerCase(Locale.ROOT);

            if (!normalizedEmail.contains("@")) {
                throw new IllegalArgumentException("Invalid email");
            }

            Customer customer =
                    new Customer(normalizedName, normalizedEmail);

            if (!repository.insertIfAbsent(customer)) {
                throw new DuplicateCustomerException(normalizedEmail);
            }

            return customer;
        }
    }

    // Composition root: all wiring decisions live here.
    public static void main(String[] args) {
        InMemoryCustomerRepository repository =
                new InMemoryCustomerRepository();

        CustomerRegistrationService first =
                new CustomerRegistrationService(repository);
        CustomerRegistrationService second =
                new CustomerRegistrationService(repository);

        Customer saved =
                first.register("  Mai  ", " MAI@EXAMPLE.TEST ");
        System.out.println("Saved: " + saved.email());

        try {
            second.register("Mai", "mai@example.test");
        } catch (DuplicateCustomerException expected) {
            System.out.println("Duplicate detected");
        }

        System.out.println("Repository size: " + repository.count());
    }
}
~~~

Run:

~~~bash
javac After.java
java After
~~~

Expected output:

~~~text
Saved: mai@example.test
Duplicate detected
Repository size: 1
~~~

### Analyzing Why the Output Differs from `Before`

`Before` created two separate repositories inside two services, so each store could insert the same email. `After` creates **one repository** at the composition root and injects the same reference into both services. The second registration goes through the **same map** and is rejected because the key already exists.

The takeaway is not "constructor injection makes data automatically shared," but rather: **constructor injection lets the assembler choose and see the sharing decision**. If `main` deliberately creates two separate `InMemoryCustomerRepository` instances, the two services will still have independent data.

### Before/After Comparison

| Aspect | Before Refactoring | After Refactoring |
| --- | --- | --- |
| Service constructor | Does not require repository | Requires `CustomerRepository` |
| Class known by service | Concrete `InMemoryCustomerRepository` | `CustomerRepository` interface |
| Where `new Repository` is called | Inside the service | `main` / composition root |
| Testing without real storage | Hard to replace repository | Pass a fake or lambda |
| Repository scope | One store per service instance | Chosen by the composition root |
| Handling missing dependency | Not exposed at service construction | Constructor rejects `null` |
| Switching from RAM to DB | Must edit or extend service | Swap adapter/binding, keep contract |
| Resource closing management | Easily hidden inside service | Can be centralized at the owner |

**Note on exceptions:** `Before` throws `IllegalStateException` on duplicates, whereas `After` demonstrates with a dedicated `DuplicateCustomerException` (a subclass of `RuntimeException`). If the requirement is to **strictly preserve the observable exception type**, keep `IllegalStateException` during the DI refactoring step, then change the error taxonomy in a separate PR. In this practice exercise, both express duplicate rejection; the DI-related change is isolated for observation.

## 8. Step 5 — Unit Testing with a Fake Repository

Targeted testing means **not creating infrastructure repositories** to test `CustomerRegistrationService` logic. We supply a fake `CustomerRepository` that records calls and explicitly returns `true` or `false`.

Save the following into `AfterTest.java`:

~~~java
public class AfterTest {
    static final class FakeCustomerRepository
            implements After.CustomerRepository {
        int calls;
        After.Customer lastSaved;
        boolean acceptInsert = true;

        @Override
        public boolean insertIfAbsent(After.Customer customer) {
            calls++;
            lastSaved = customer;
            return acceptInsert;
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static void expectInvalid(Runnable operation, String scenario) {
        boolean rejected = false;
        try {
            operation.run();
        } catch (IllegalArgumentException expected) {
            rejected = true;
        }
        check(rejected, "Expected invalid input: " + scenario);
    }

    static void testNormalizeAndSave() {
        FakeCustomerRepository fake = new FakeCustomerRepository();
        After.CustomerRegistrationService service =
                new After.CustomerRegistrationService(fake);

        After.Customer actual =
                service.register("  Mai  ", " MAI@EXAMPLE.TEST ");

        check(actual.equals(new After.Customer(
                "Mai", "mai@example.test")),
                "Must normalize name and email");
        check(fake.calls == 1,
                "Repository must be called exactly once");
        check(fake.lastSaved == actual,
                "Repository must receive the returned customer");

        // Invalid input must be rejected before calling the repository.
        expectInvalid(
                () -> service.register("  ", "mai@example.test"),
                "Blank name");
        expectInvalid(
                () -> service.register("Mai", "invalid-email"),
                "Invalid email format");
        expectInvalid(
                () -> service.register("Mai", null),
                "Missing email");

        check(fake.calls == 1,
                "Invalid input must not reach repository");
    }

    static void testDuplicate() {
        FakeCustomerRepository fake = new FakeCustomerRepository();
        fake.acceptInsert = false;

        After.CustomerRegistrationService service =
                new After.CustomerRegistrationService(fake);

        boolean duplicateRejected = false;
        try {
            service.register("Mai", "mai@example.test");
        } catch (After.DuplicateCustomerException expected) {
            duplicateRejected = true;
        }

        check(duplicateRejected,
                "Duplicate customer must be rejected");
        check(fake.calls == 1,
                "Duplicate path must call repository exactly once");
    }

    static void testDependencyAndFailure() {
        boolean missingRejected = false;
        try {
            new After.CustomerRegistrationService(null);
        } catch (NullPointerException expected) {
            missingRejected = true;
        }
        check(missingRejected,
                "Null repository must fail at construction");

        // Adapter failure is an infrastructure error, not a duplicate email.
        After.CustomerRepository failing = customer -> {
            throw new IllegalStateException("Storage unavailable");
        };

        After.CustomerRegistrationService service =
                new After.CustomerRegistrationService(failing);

        boolean failureObserved = false;
        try {
            service.register("Mai", "mai@example.test");
        } catch (IllegalStateException expected) {
            failureObserved = true;
        }
        check(failureObserved,
                "Storage failure must not be swallowed");
    }

    static void testSharedWiring() {
        After.InMemoryCustomerRepository shared =
                new After.InMemoryCustomerRepository();

        After.CustomerRegistrationService first =
                new After.CustomerRegistrationService(shared);
        After.CustomerRegistrationService second =
                new After.CustomerRegistrationService(shared);

        first.register("Mai", "mai@example.test");

        boolean duplicateRejected = false;
        try {
            second.register("Another", "MAI@EXAMPLE.TEST");
        } catch (After.DuplicateCustomerException expected) {
            duplicateRejected = true;
        }

        check(duplicateRejected,
                "Two services must observe one shared repository");
        check(shared.count() == 1,
                "Shared repository must hold exactly one customer");

        // Another graph with a different repository remains intentionally independent.
        After.InMemoryCustomerRepository independent =
                new After.InMemoryCustomerRepository();
        After.CustomerRegistrationService other =
                new After.CustomerRegistrationService(independent);

        other.register("Mai", "mai@example.test");
        check(independent.count() == 1,
                "Independent graph must have its own data");
    }

    public static void main(String[] args) {
        testNormalizeAndSave();
        testDuplicate();
        testDependencyAndFailure();
        testSharedWiring();
        System.out.println("PASS");
    }
}
~~~

Run:

~~~bash
javac After.java AfterTest.java
java AfterTest
~~~

Expected output:

~~~text
PASS
~~~

### What Do These Tests Verify?

- **`testNormalizeAndSave`:** the service applies data processing rules and calls the repository exactly once.
- **`testDuplicate`:** when the port reports a duplicate, the service translates it into a business error.
- **`testDependencyAndFailure`:** the required repository is checked in the constructor; storage failures propagate to the caller rather than being disguised as duplicate emails.
- **`testSharedWiring`:** two services injected with the same repository can share data; a graph with its own repository stays independent.

Distinguish **unit tests** from **wiring smoke tests**: tests using `FakeCustomerRepository` verify the service in isolation from infrastructure; `testSharedWiring` uses the in-memory adapter to verify a specific wiring choice. This test does not prove that a real database works or that instances across separate processes share data.

## 9. Step 6 — Determining Scope and Lifecycle After Refactoring

Moving the repository out of the service makes lifecycle questions **explicit and decidable**. There is no rule saying "every repository must be a singleton."

| Need | Example Choice | What to Check |
| --- | --- | --- |
| Stateless, thread-safe adapter | One shared instance | Is the client/adapter truly thread-safe? |
| RAM store in a demo application | One instance holding a shared map | Do the map's scope and persistence needs match? |
| Unit of work holding mutable entities | Separate context per unit of work | Do all steps in the unit receive the same context? |
| Short-lived transaction/session | Created per request/job/transaction | Do not retain a closed session inside a singleton |
| Connection pool | Usually owned by the application runtime | Consumers do not close the pool after each call |
| JDBC-backed repository | Adapter can use a pool and open a connection per operation | Transactions, isolation, and ownership are designed explicitly |

If you later swap to a JDBC adapter, the overall model could look like this:

~~~mermaid
flowchart LR
    Root["Composition root"] -->|"creates/holds"| Pool["DataSource / pool"]
    Pool --> Adapter["JdbcCustomerRepository"]
    Root -->|"passes"| Service["CustomerRegistrationService"]
    Service --> Port["CustomerRepository"]
    Adapter -.->|"implements"| Port
    Adapter --> Pool
~~~

`CustomerRegistrationService` does not need to know how JDBC is configured, the database URL, the connection pool, or when to close the pool. It still calls `insertIfAbsent(customer)` through the interface.

**Ownership:** if the pool is created at the composition root, the runtime or container should manage shutdown. The service only **uses** the provided repository and does not call `close()` on a shared resource after each registration.

**Concurrency:** `ConcurrentHashMap.putIfAbsent` in the example guarantees key-based insertion within **one map of one JVM**. It **does not guarantee** system-wide uniqueness if you deploy multiple processes/instances. With a real database, use a database unique constraint and handle conflicts according to the contract. Do not replace `insertIfAbsent` with two separate "check existence" and "save" calls and assume they are atomic under concurrent requests.

**In-memory data is not durable:** restarting the application loses the map. DI helps swap storage adapters, but does not by itself provide persistence, transactions, or schema migrations.

## 10. Common Mistakes in This Practice Exercise

| Approach | Why It Misses the Goal | How to Fix It |
| --- | --- | --- |
| Keeping `new InMemoryCustomerRepository()` in the service constructor | The service still chooses and creates infrastructure | Move `new` out to the composition root |
| Adding `setRepository(...)` while allowing the service to run before assignment | Object can exist in an incomplete state | Use the constructor for required dependencies |
| Injecting `GlobalContainer` and calling `get(CustomerRepository.class)` | Real dependency is hidden behind a locator | Inject `CustomerRepository` directly |
| Constructor accepts concrete `InMemoryCustomerRepository` | Uses DI, but remains coupled to the implementation | Use the `CustomerRepository` port if adapters need to be swapped |
| Creating a new repository **on every `register()` call** | Loses in-memory state, wrong scope, wastes resources | Choose scope at bootstrap or via a factory with a clear reason |
| Letting the service close the injected repository/client itself | Consumer usurps resource ownership | Let the owner at the application runtime/container close it |
| Testing with a real DB just to check trim/lowercase | Slow, hard to isolate, hard to reproduce errors | Fake the repository and inspect the passed data |
| Fake always returns `true` and only the happy path is tested | Misses duplicate and infrastructure failure branches | Test `false`, exceptions, and invalid input |
| Changing business logic while refactoring for DI | Hard to tell whether a regression is wiring or behavior | Preserve existing behavior and make small, incremental changes |
| Treating `@Autowired` or `@Inject` as mandatory | Conflates DI with a framework | Constructor injection via `new Service(repository)` is valid DI |

### An Interface Is Not the Only Requirement for DI

You could write:

~~~java
CustomerRegistrationService(InMemoryCustomerRepository repository) {
    this.repository = repository;
}
~~~

This **is still DI** because the dependency is passed from outside. However, the service still knows the concrete implementation, making it harder to swap in another adapter that does not inherit from that type. In this exercise, we choose an interface to simultaneously practice the **Dependency Inversion Principle (DIP)** and enable swapping fakes/adapters.

### Should a Service Know About `DataSource`?

If the business service only needs to "insert a customer if the email does not exist," passing a `DataSource` leaks infrastructure details into the business API. Pass `CustomerRepository` instead. For a storage adapter, by contrast, receiving `DataSource` via its constructor **can be completely reasonable**, because the adapter is the layer that interacts with infrastructure.

## 11. Code Review Checklist for the Refactoring

Before marking the refactoring complete, review the code and confirm:

- [ ] The business class has a constructor requiring `CustomerRepository`.
- [ ] There is no `new InMemoryCustomerRepository()` or `GlobalServices.get(...)` inside the service.
- [ ] Every branch of `register()` uses the injected `repository` field.
- [ ] Validation and data normalization still work as before.
- [ ] The repository contract contains only the capabilities the use case needs.
- [ ] The composition root decides whether to create one shared instance or multiple independent instances.
- [ ] Unit tests can run using only fakes, without a container or DB.
- [ ] Tests cover success, duplicate, invalid input, and infrastructure failure.
- [ ] Real adapters are not closed by consumers while still shared.
- [ ] Concurrency/persistence assumptions are stated explicitly; transactions are not assumed from DI.

**Design evaluation criterion:** If tomorrow you replace `InMemoryCustomerRepository` with a `JdbcCustomerRepository` adhering to the same contract, the file containing `CustomerRegistrationService` **does not need to be edited**. Only the new adapter and wiring/configuration need to change.

## 12. Extension Exercises

### Exercise A — Write a Recording Adapter

Create `RecordingCustomerRepository` implementing `After.CustomerRepository` and storing the list of emails passed to it for saving. Supply it to `CustomerRegistrationService`.

**Requirement:** a successful registration must call `insertIfAbsent` exactly once with the lowercased email; invalid input must not call the repository.

*Hint:* you can use a `List<String>` in the fake; no database setup is needed.

### Exercise B — Verify Sharing Choices

In `main`, try creating two separate repositories, passing each to one of two services, and registering the same email. Then replace them with **one repository** passed to both.

**Question:** is the difference in outcome caused by constructor injection or by the **composition root's object graph decision**?

*Guiding answer:* constructor injection makes the choice explicit; the specific outcome depends on which instance was passed.

### Exercise C — Switch to a Failure-Simulating Adapter

Create a `CustomerRepository` implementation that always throws `IllegalStateException("Storage unavailable")`. Test whether the service accidentally converts the infrastructure failure into `DuplicateCustomerException`.

**Requirement:** infrastructure failures must remain distinguishable; `false` is what represents a duplicate email per the contract.

### Exercise D — Add a Clock Without Creating It in the Service

Suppose registration needs to attach a creation timestamp. Update `Customer` to include `Instant createdAt` and have the service receive a `Clock` via its constructor.

**Requirement:** the production composition root passes `Clock.systemUTC()`; unit tests use `Clock.fixed(...)` so they do not depend on runtime wall-clock time. Do not scatter `Instant.now()` calls inside business logic.

### Exercise E — Prepare for Real Storage

Sketch a `JdbcCustomerRepository` implementing `CustomerRepository`. Only describe:

1. Which infrastructure dependency does it receive via its constructor?
2. Where is email uniqueness guaranteed?
3. Who owns and closes the connection pool?
4. How is a duplicate-key error mapped to `false`?
5. How are DB errors unrelated to duplicate keys reported?

You do not need to write runnable SQL. The goal is to see that the **service does not change** when the storage technology changes.

## 13. Self-Check Questions

**1. Why isn't `private final Repository repo = new RepositoryImpl()` constructor injection?**

Because the class creates its collaborator itself rather than receiving it from outside. `final` only locks the reference after assignment; it does not transfer wiring authority to the composition root.

**2. Does using a constructor that accepts `CustomerRepository` require Spring?**

No. Calling `new CustomerRegistrationService(repository)` is complete constructor injection in plain Java. A DI container only helps automate registration and resolution steps when the graph grows larger.

**3. If two services receive two different fake repositories, can we conclude DI is broken because state isn't shared?**

No. DI does not promise that every dependency is shared. Scope/identity is decided by the composition root; two independent graphs can be intentional.

**4. Why does the fake repository need to model both returning `false` and throwing an exception?**

Because `false` represents a **duplicate email**, whereas an exception can represent an **infrastructure failure**. The service must handle the two cases under different contracts.

**5. If the injected repository is mutable and shared across threads, does constructor injection make it thread-safe?**

No. Thread safety depends on the implementation and how it is used; DI only supplies the dependency. In the RAM example, `ConcurrentHashMap` supports `putIfAbsent`, but multi-step invariants or distributed persistence still require other mechanisms.

**6. Why not pass a `ServiceLocator` or the entire DI container so the service can look up the repository itself?**

Because the real dependency becomes hidden; the service depends on the lookup mechanism and can fail late during lookup. Passing `CustomerRepository` directly makes the service's requirement explicit.

**7. When should you pass a factory instead of a repository instance?**

When an operation genuinely needs to **create a new repository/context per unit of work** or requires runtime parameters for creation. In that case, you must clearly specify the creation contract, scope, and ownership. Do not use a factory merely to avoid declaring required dependencies.

## Key Takeaways

**Refactoring to constructor injection is not just adding a parameter.** You are moving the authority to **choose and create the repository** out of the service, declaring a **narrow storage contract**, and letting the **composition root** decide the adapter and sharing scope. As a result, business logic can be tested with fakes, the dependency graph becomes explicit, and changing storage technology has minimal impact on the service. **IoC and DIP** support this separation of responsibilities; a DI container is an optional automation step depending on need, not a prerequisite for practicing DI properly.
