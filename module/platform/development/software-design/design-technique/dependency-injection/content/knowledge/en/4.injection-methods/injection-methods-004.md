# Direct Field Assignment and Its Impact on Explicitness

In Dependency Injection (DI), an object that **uses** another service should receive that service from the outside rather than deciding how to create and configure it itself. There are several ways to supply a dependency to an object: via constructor, via setter, or by **assigning directly to a field** (*field injection*). The third approach looks concise, but it can make required dependencies hard to spot, allow the object to exist in an unready state, and make testing more complicated.

This lesson in the **Injection Methods** chapter focuses on the meaning of direct field assignment in plain Java and in DI containers, compares it with constructor injection, and connects it to Inversion of Control (IoC), the composition root, scope, and object lifecycle.

After this lesson, you will be able to:

- Distinguish **field injection** from a class initializing its own field with `new`, and from field assignment **inside a constructor**.
- Explain why requiring dependencies via constructor is typically more explicit than implicit requirements via fields.
- Observe errors caused by an unassigned required field and rewrite the example in plain Java.
- Choose between constructor injection, setter injection, and field injection based on practical constraints.
- Understand the limitations of annotations and DI containers when managing fields, lifecycle, and testing.

## 1. What does "direct field assignment" mean?

A **field** is a member variable storing an object's state. In the context of DI, **field injection** is when an external component supplies a dependency by placing a value directly into an object's field, usually **after the object has been created**.

Three styles that look superficially similar must be distinguished because they carry different design meanings.

### 1.1. Class creates the dependency in place: not DI

~~~java
final class OrderService {
    private final NotificationSender sender =
            new ConsoleNotificationSender();
}
~~~

Here `OrderService` **chooses and creates** `ConsoleNotificationSender` itself. The field is initialized as soon as the object is created, but the dependency is not supplied by an external component. Therefore, this is **internal initialization**, not dependency injection. As a result, `OrderService` is tied to one concrete implementation.

### 1.2. External code assigns directly to a field: manual field injection

~~~java
final class OrderService {
    NotificationSender sender; // package-private: for illustration only
}

// Wiring code, in the same package:
OrderService service = new OrderService();
service.sender = new ConsoleNotificationSender();
~~~

The object is created first, and then the wiring code places the dependency into the field. This is **manual field injection**. Java allows such assignment when field access permits; `package-private` only allows code in the same package to access it. Using a `public` field lets any code assign to it, losing state control.

Using an externally assignable field in the example is solely to show the mechanism, **not a recommendation to make business fields public**.

### 1.3. Container assigns to a `private` field

In some DI frameworks, you can declare a field with an annotation; the container uses an internal mechanism, typically reflection, to inject the dependency. Example of Spring syntax:

~~~java
// Illustrates framework syntax only; does not compile in plain Java.
class OrderService {
    @Autowired
    private NotificationSender sender;
}
~~~

Application code does not directly assign `sender`; the container manages it. **Plain Java does not process `@Autowired` automatically.** If you call `new OrderService()` outside the container, this annotation does not automatically create or pass a `NotificationSender`.

With container-driven field injection, you need to know the exact injection phase in the framework's lifecycle. Do not assume the field is already assigned inside the constructor or when the object is instantiated manually.

### 1.4. Assigning a field inside a constructor is not field injection

~~~java
final class OrderService {
    private final NotificationSender sender;

    OrderService(NotificationSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }
}
~~~

The line `this.sender = sender` is still a field assignment, but **the dependency enters through a constructor parameter**. This is **constructor injection**, not field injection merely because an assignment occurs. The distinguishing factor is **the path by which the dependency enters the object**.

## 2. Why is explicitness important?

A dependency can be **required** when the object cannot complete its function without it. Readers of a class's API need to recognize that requirement right at the moment of object creation.

With field injection:

~~~java
OrderService service = new OrderService();
~~~

This line compiles successfully even though `service.sender` has not been assigned yet. Readers must inspect the inside of the class, annotations, or container configuration to know how to use the service properly.

With constructor injection:

~~~java
OrderService service = new OrderService(sender);
~~~

The instantiation line clearly expresses that the service needs a `NotificationSender`. Without a corresponding empty constructor, external code cannot omit the required parameter.

| Criterion | Direct field assignment | Constructor injection |
| --- | --- | --- |
| Can you see required dependencies from the constructor? | Usually **no**, if the constructor declares no dependencies | **Yes**, dependencies appear as parameters |
| Can the object be created without its dependencies? | **Possible**, since reference fields default to `null` | Not via the constructor requiring the dependency; still need to check `null` |
| Change dependency after creation? | Possible if the field remains writable | Not via a `private final` field |
| Verify invariants right at creation? | Harder due to the post-creation assignment step | Convenient to check inside the constructor |
| Manual creation in tests? | Must know about and perform the extra assignment step | Pass fake/mock directly at `new` |
| Coupling to container/reflection? | Typically yes if `private` fields are managed by a container | Plain Java can use it directly |
| Use the same interface per DIP? | Possible | Possible |

These observations concern **explicitness and state control**, not a claim that field injection is always broken. DI containers can detect unconfigured required dependencies and fail at application startup; however, the class's constructor still fails to communicate that requirement to callers in plain Java.

## 3. The "object exists but is not ready" problem

Java reference fields default to `null` if not explicitly initialized. Consequently, an object can be syntactically valid yet not satisfy the conditions to run business logic.

~~~mermaid
flowchart TD
    A["new OrderService()"] --> B["Object exists"]
    B --> C{"Is field sender assigned?"}
    C -->|"No"| D["Business call: risk of NullPointerException"]
    C -->|"Yes"| E["Business call"]
    F["Composition root or DI container"] -->|"Assigns field after creation"| C
~~~

The diagram shows a **time gap** between object creation and dependency injection. If the object is used too early, a required field may still be empty.

Beyond `NullPointerException`, creating first and assigning later causes other issues:

- **Intermediate state:** the object has already been returned to other code without having all collaborators.
- **Easy to omit wiring step:** especially in tests or when someone manually calls `new` outside the container.
- **Can be overwritten:** non-`final` fields can be altered after starting operation; active control is required if changing the dependency is unintended.
- **Hard to track requirements:** dependencies are expressed in fields, annotations, and configuration rather than in the constructor signature.

Frameworks have specific lifecycle rules to reduce the chance of handing out incompletely initialized objects. Even so, a class built with field injection is usually less safe when used standalone outside that lifecycle mechanism.

## 4. Practice: two ways to pass the same dependency in plain Java

The following program runs on **Java 17 or later**, requiring no libraries or DI container. We simulate an order needing to send a confirmation notification. Because this only illustrates the DI technique, notifications are sent to the console rather than real email.

Save the entire snippet into `Main.java`:

~~~java
import java.util.Objects;

record Order(String id) {}

// Contract used by the business logic.
interface NotificationSender {
    void sendConfirmation(String orderId);
}

final class ConsoleNotificationSender implements NotificationSender {
    @Override
    public void sendConfirmation(String orderId) {
        System.out.println("Da gui xac nhan: " + orderId);
    }
}

// Approach 1: manual field injection, only to observe the risk.
final class FieldInjectedOrderService {
    NotificationSender sender; // package-private for same-package example

    void place(Order order) {
        if (order == null || order.id() == null
                || order.id().isBlank()) {
            throw new IllegalArgumentException("Ma don khong hop le");
        }

        // May fail if the assembler has not assigned sender yet.
        sender.sendConfirmation(order.id());
    }
}

// Approach 2: constructor injection expresses the required dependency.
final class ConstructorInjectedOrderService {
    private final NotificationSender sender;

    ConstructorInjectedOrderService(NotificationSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void place(Order order) {
        if (order == null || order.id() == null
                || order.id().isBlank()) {
            throw new IllegalArgumentException("Ma don khong hop le");
        }

        sender.sendConfirmation(order.id());
    }
}

// Composition root: select and create dependencies at the entry point.
public class Main {
    public static void main(String[] args) {
        NotificationSender sender = new ConsoleNotificationSender();

        // A field-injected object can be used before it is ready.
        FieldInjectedOrderService incomplete =
                new FieldInjectedOrderService();

        try {
            incomplete.place(new Order("O-01"));
        } catch (NullPointerException expected) {
            System.out.println("Field injection: sender chua duoc gan");
        }

        // Must remember to perform the second assignment step.
        FieldInjectedOrderService fieldService =
                new FieldInjectedOrderService();
        fieldService.sender = sender;
        fieldService.place(new Order("O-02"));

        // A constructor-injected object receives its dependency at creation.
        ConstructorInjectedOrderService constructorService =
                new ConstructorInjectedOrderService(sender);
        constructorService.place(new Order("O-03"));
    }
}
~~~

Compile and run:

~~~bash
javac Main.java
java Main
~~~

Expected output:

~~~text
Field injection: sender chua duoc gan
Da gui xac nhan: O-02
Da gui xac nhan: O-03
~~~

The example intentionally catches a `NullPointerException` to illustrate the unassigned-dependency scenario. In a real program, **you should not use this exception as a normal step in business flow**.

Points to observe:

1. `new FieldInjectedOrderService()` succeeds in creating the object even though `sender` is `null`.
2. For the object to work, the composition root must remember to assign `fieldService.sender = sender`. This step is easy to omit or misplace in timing.
3. `new ConstructorInjectedOrderService(sender)` requires passing the dependency immediately at creation. The constructor also checks `null` to reject invalid configuration early.
4. Both services work against the `NotificationSender` interface. As a result, `ConsoleNotificationSender` can be replaced with another adapter without modifying the notification-calling logic. This aligns with the **Dependency Inversion Principle (DIP)**.

**Note on access:** the `sender` field was left package-private solely so `Main` in the same package can assign it. When moving classes across multiple packages, this no longer works from outside the package. Making a field `public` just to "inject" it makes protecting class state difficult; in standard design, keep fields `private` and choose an intentional dependency-passing channel.

## 5. Impact on testing: how do you know the dependencies?

Business tests often need fakes to observe calls and avoid starting infrastructure. With constructor injection, constructing the object under test immediately expresses which dependencies must be provided:

~~~java
RecordingSender fake = new RecordingSender();
ConstructorInjectedOrderService service =
        new ConstructorInjectedOrderService(fake);
~~~

With manual field injection, test code has an extra step that is easy to forget:

~~~java
RecordingSender fake = new RecordingSender();
FieldInjectedOrderService service =
        new FieldInjectedOrderService();
service.sender = fake; // if forgotten, only detected when place(...) is called
~~~

If the field is `private` and the container uses reflection to inject it, plain Java tests cannot assign it directly from an external class. Test authors may then have to start the container, use reflection utilities, or add test-only APIs. These workarounds are not always wrong, but they couple tests more tightly to the object-creation mechanism.

Try writing a small test in plain Java. Keep `Main.java` above and save the snippet below into `OrderServiceTest.java` in the same directory:

~~~java
final class RecordingSender implements NotificationSender {
    String lastOrderId;
    int callCount;

    @Override
    public void sendConfirmation(String orderId) {
        lastOrderId = orderId;
        callCount++;
    }
}

public class OrderServiceTest {
    public static void main(String[] args) {
        RecordingSender fake = new RecordingSender();
        ConstructorInjectedOrderService service =
                new ConstructorInjectedOrderService(fake);

        service.place(new Order("TEST-01"));

        if (fake.callCount != 1
                || !"TEST-01".equals(fake.lastOrderId)) {
            throw new AssertionError("Gui thong bao khong dung");
        }

        // Missing required dependency is rejected right at new.
        boolean rejectedNull = false;
        try {
            new ConstructorInjectedOrderService(null);
        } catch (NullPointerException expected) {
            rejectedNull = true;
        }

        if (!rejectedNull) {
            throw new AssertionError("Phai tu choi sender null");
        }

        System.out.println("PASS");
    }
}
~~~

Compile and run:

~~~bash
javac Main.java OrderServiceTest.java
java OrderServiceTest
~~~

Expected output: `PASS`.

The test verifies two things: the service uses the right `NotificationSender` and rejects an invalid required dependency immediately at initialization. This is the benefit of an **explicit API and early-checked invariants**; it is not yet a test of the real notification sender. Real adapters still require integration tests if they connect to networks or external systems.

## 6. Field injection in a DI container: what is hidden?

Some frameworks allow concise code like this:

~~~java
// Illustrating Spring-style usage; not part of the plain Java example.
@Component
class OrderService {
    @Autowired
    private NotificationSender sender;

    void place(String orderId) {
        sender.sendConfirmation(orderId);
    }
}
~~~

When the container manages the bean and injection is configured properly, the container can find a `NotificationSender` implementation and assign it to the field. This saves constructor boilerplate, yet creates **an implicit initialization contract**:

- The `OrderService()` signature does not clearly show that a `NotificationSender` is required.
- `new OrderService()` outside the container does not have the same injection behavior.
- Injection occurs at a lifecycle stage determined by the framework; calling a method that needs the dependency before that stage can fail.
- To fully understand how the class is created, a reader must know the annotations, configuration mechanism, and framework rules.

Do not conclude that a container **always** leaves a dependency missing until a business call occurs: many containers can report an error at startup if a required bean is missing. The issue with field injection remains that **dependency requirements are harder to spot when looking only at the class's API**.

Field injection via reflection is also not a good choice for constructing an immutable object whose required dependencies are `private final` fields. Constructor injection fits that invariant better because values are set at object creation time.

## 7. Comparison with setter injection and constructor injection

Not every dependency has the same requirements. Differences lie in **timing**, **validation**, and **who is allowed to swap the dependency**.

### Constructor injection: preferred for required dependencies

~~~java
final class PriceService {
    private final TaxPolicy policy;

    PriceService(TaxPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }
}
~~~

The object can only be created via a constructor requiring `TaxPolicy`; the `final` field expresses that the dependency reference will not be reassigned after initialization. **Constructor injection is generally a good default choice for required collaborators**. However, if `TaxPolicy` is a mutable object, the `final` keyword only fixes the reference, not making the entire object graph immutable.

### Setter injection: suitable when post-creation configuration or change is allowed

~~~java
final class ReportService {
    private AuditLogger auditLogger;

    void setAuditLogger(AuditLogger auditLogger) {
        this.auditLogger = auditLogger; // validation can be performed here
    }
}
~~~

A setter explicitly exposes a named configuration operation, allowing validation and override control. It fits when a dependency is genuinely **optional** or intentionally reconfigurable. If the dependency is required, a setter still risks creating an "unready" intermediate state; separate configuration-completion rules must be designed.

### Field injection: syntactically simple, less explicit in the creation contract

~~~java
final class ReportService {
    AuditLogger auditLogger; // expected to be assigned after new
}
~~~

Field injection may fit in environments tightly controlled by a framework where team conventions are clear, but in exchange, understanding dependencies often requires reading the entire class and container mechanics. For plain Java and learning DI fundamentals, constructor injection makes it clearer **who creates, who passes, and when the object is ready**.

| Scenario | Approach generally worth considering | Reason |
| --- | --- | --- |
| Service cannot function without a dependency | Constructor injection | Expresses the requirement right in the creation signature |
| Dependency is a configuration option that can be enabled/disabled | Constructor with explicit default or setter | Expresses optionality intentionally |
| Need to swap collaborator while the object is running | Setter or controlled configuration mechanism | Allows validation and synchronization during changes |
| Framework manages entire lifecycle and supports field injection | Can be used, understanding the trade-offs | Must be aware of the implicit API and how to test |
| Want to avoid coupling unit tests to a container | Constructor injection | Instantiate objects and fakes in plain Java |

## 8. Relationship to composition root, scope, and lifecycle

The **composition root** is where the application decides how to select, create, and wire dependencies. With constructor injection, wiring is often expressed in a single expression:

~~~java
NotificationSender sender = new ConsoleNotificationSender();
ConstructorInjectedOrderService service =
        new ConstructorInjectedOrderService(sender);
~~~

With field injection, the composition root or container must create the object first and then perform the subsequent assignment step:

~~~java
NotificationSender sender = new ConsoleNotificationSender();
FieldInjectedOrderService service =
        new FieldInjectedOrderService();
service.sender = sender;
~~~

In a simple example, both approaches end up providing the same `NotificationSender`. However, when the object graph has many branches, having to remember extra assignment steps makes the "wiring complete" moment harder to recognize.

**Scope** answers how long an object is used: application-wide, per request, or per operation. **Lifecycle** defines when it is created, receives dependencies, is used, and releases resources. Choosing field injection **does not determine scope**. A field can point to a shared dependency or a short-lived one, depending on configuration. If a short-scoped dependency is assigned to a long-lived service, scope management must be reviewed; neither field injection nor constructor injection automatically fixes this mismatch.

Another consequence of leaving dependencies writable after initialization is **changes across multiple threads**. If one thread is executing business logic while another thread reassigns the field, the application itself must guarantee thread safety and proper visibility rules. Avoid treating field-assignment swaps as a safe default dynamic-configuration solution.

Finally, injecting an object that holds resources (`AutoCloseable`, connections, network clients) does not mean the consumer has the right to close it. The place creating or managing the lifecycle must clearly specify who closes it and when, regardless of whether the injection path is a field or a constructor.

## 9. Signs to review in code

| Sign | Risk or confusion | Direction to address |
| --- | --- | --- |
| `new Service()` succeeds, yet service fails when field is missing | Required dependency is hidden from the API | Move to constructor parameter and validate |
| Using `public SomeRepository repository;` solely for injection | Arbitrary code can overwrite state | Preserve encapsulation; use constructor or controlled setter |
| Having `@Autowired private ...` and testing with `new` | Annotations are not processed by a container | Create via container for integration tests, or switch to constructor injection |
| Calling a method using a container-injected field inside the constructor | The field may not be injected yet at that time | Avoid using the field that way; pass required dependencies into the constructor |
| Multiple `@Autowired` fields with an empty constructor | Hard to notice dependency count when using the class | Consider an explicit parameterized constructor and review class responsibilities |
| Trying to break circular dependencies via post-creation field assignment | Hides coupling and creates confusing initialization states | Redesign responsibility boundaries and dependency directions |
| Mistaking a `final` field for a "completely immutable object" | The referenced object can still be mutable | Review thread safety and the dependency's internal state |

One point to clarify is that **DIP** and **DI** are not the same concept. Using field injection with appropriate interfaces can still comply with the Dependency Inversion Principle regarding source-code dependency direction. Yet complying with DIP **does not** solve the explicitness and initialization-timing drawbacks of field injection. Constructor injection presents dependencies more clearly even when both approaches depend on the exact same interface.

## 10. Reasoning and practice exercises

**Exercise 1 — Identifying the mechanism**

Examine the three snippets below:

~~~java
// A
private Logger logger = new ConsoleLogger();

// B
Logger logger; // composition root assigns after new

// C
private final Logger logger;
Service(Logger logger) { this.logger = logger; }
~~~

Classify them: A is **self-initialization of the dependency**, B is **manual field injection** if assigned from outside, and C is **constructor injection**. Snippet C contains a field assignment yet is not called field injection.

**Exercise 2 — Finding when errors are detected**

An object has an unassigned `NotificationSender sender` field. Which case detects the error earlier?

- Manual field injection: the error may only appear when calling a method that uses the field, unless the application checks it manually.
- Constructor injection with `Objects.requireNonNull(sender)`: the missing dependency is detected right at object creation time.
- DI container with required field injection: when the error is reported depends on the container's initialization and validation mechanism, potentially right at bootstrap.

**Exercise 3 — Refactor**

Starting from the snippet:

~~~java
final class InvoiceService {
    InvoiceRepository repository;
    PaymentGateway paymentGateway;

    void pay(Invoice invoice) {
        paymentGateway.charge(invoice);
        repository.save(invoice);
    }
}
~~~

Convert both collaborators into `private final` fields, add a constructor accepting `InvoiceRepository` and `PaymentGateway` with `null` checks, and create `InvoiceService` at the composition root. Try passing fakes into the constructor to verify `charge` and `save` calls in plain Java.

**Advanced question:** If `InvoiceService` has ten required dependencies, should half of them be moved to field injection to shorten the constructor?

Do not take that route just to hide parameter count. A long constructor may be a sign that `InvoiceService` holds too many responsibilities or that the use case scope is too broad. Review the design, split responsibilities, and group genuinely related capabilities before changing the injection mechanism.

## Summary

**Field injection is assigning a dependency directly to a field from the outside, usually after the object has been created.** It differs from `new`-ing a dependency on a field itself and differs from assigning `this.field` inside a constructor. The biggest trade-off is that **required dependencies are less explicit in the creation API**; the object can exist before it is ready.

In plain Java, prefer **constructor injection** for required dependencies: pass abstractions into the constructor, validate invariants, keep fields `private final` when appropriate, and wire the object graph at the composition root. Only choose setter or field injection when there is a specific reason regarding configuration, lifecycle, or framework requirements, while ensuring testing and scope management accurately reflect that mechanism.
