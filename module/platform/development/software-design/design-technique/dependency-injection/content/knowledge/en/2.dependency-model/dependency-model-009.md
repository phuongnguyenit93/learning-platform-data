# Drawing Dependency Graphs to Identify Object Creation Sites and Usage Sites

## Learning Objectives

After this lesson, you will be able to:

- Draw a **dependency graph** from constructors, fields, and calls in Java code.
- Distinguish **dependent classes/types** from **concrete objects actually used** at runtime.
- Read a graph to answer: *Who needs whom? Who creates whom? Through where is the dependency passed?*
- Identify the **composition root** to wire objects with **constructor injection**, without a DI container.
- Spot pitfalls that hinder testability: consumers creating their own collaborators, hidden dependencies, dependency cycles, and unintended instance sharing.

Within the scope of **Dependency Injection (DI)** and **Inversion of Control (IoC)**, a dependency graph lets you see how objects are connected before deciding how to instantiate, share, or replace them in tests.

## 1. What Does a Dependency Graph Represent?

A graph consists of **nodes (vertices)** and **directed edges**:

- **Node**: a type/class at design level, or a specific *instance* at runtime.
- **Edge `A → B`**: by this lesson's convention, **A is the consumer and needs/uses B** to fulfill A's responsibility. The arrow points **from the consumer to the dependency**, not indicating execution order.

For example, if `OrderService` holds a `NotificationSender` and calls `sender.notifyPaid(...)`, we draw:

```mermaid
flowchart LR
    O["OrderService<br/>(consumer)"] -->|"needs to send notifications"| N["NotificationSender<br/>(dependency)"]
```

The graph above shows the **usage relationship**, yet **does not show who calls `new`**. Those two questions must be investigated separately:

| Question | Signals to look for in code |
| --- | --- |
| **Who uses the dependency?** | Constructor parameter types, stored fields, objects whose methods are invoked, parameters passed for collaboration. |
| **Who creates the dependency?** | `new` expressions, factory methods, configuration/bootstrap code, or a DI container's instantiation mechanism. |
| **Who delivers the dependency to the consumer?** | Constructor calls, setter methods, method parameters, or wiring code. |

A single class can be both a **consumer** of another object and a **provider** supplying behavior to an upper object. For example, `EmailNotificationSender` supplies notification functionality to `OrderService`, while needing an `EmailClient` to send email. These roles depend on **the edge under examination**, not permanent labels attached to class names.

## 2. Running Example: Order Payment Processing

Suppose an application needs to accept a payment request and send a confirmation email when payment succeeds. To focus on the object graph, the example uses a **simulated payment gateway** and **console-printed email**; it does not connect to external services.

We have these components:

| Component | Job | Which dependencies does it need? |
| --- | --- | --- |
| `OrderService` | Coordinates payment, sends confirmation if successful | `PaymentGateway`, `NotificationSender` |
| `DemoPaymentGateway` | Simulates successful payment | No injected collaborators |
| `EmailNotificationSender` | Formats content and sends notification | `EmailClient`, `ReceiptFormatter` |
| `ConsoleEmailClient` | Simulates sending email via console | No injected collaborators |
| `ReceiptFormatter` | Formats confirmation message | No injected collaborators |
| `Main` | Instantiates, selects implementations, and wires | Uses the objects during startup |

`PaymentGateway`, `NotificationSender`, and `EmailClient` are **interfaces** expressing needed capabilities. `DemoPaymentGateway`, `EmailNotificationSender`, and `ConsoleEmailClient` are **implementation classes**. Interfaces are not directly instantiated with `new`; at runtime, the consumer holds a reference to an instance of an implementation class.

### Standalone Java Code

Save the following program in `Main.java`:

```java
import java.util.Objects;

interface PaymentGateway {
    boolean charge(String orderId, long amountVnd);
}

interface NotificationSender {
    void notifyPaid(String recipient, String orderId);
}

interface EmailClient {
    void send(String recipient, String subject, String body);
}

// Simulates payment only; generates no real transactions.
final class DemoPaymentGateway implements PaymentGateway {
    @Override
    public boolean charge(String orderId, long amountVnd) {
        System.out.printf("[DEMO] Thanh toán %d VND cho %s%n", amountVnd, orderId);
        return true;
    }
}

// Simulates email only; calls no mail server.
final class ConsoleEmailClient implements EmailClient {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.printf("[DEMO] Email đến %s | %s | %s%n",
                recipient, subject, body);
    }
}

final class ReceiptFormatter {
    String format(String orderId) {
        return "Đơn " + orderId + " đã thanh toán.";
    }
}

// Both provides behavior to OrderService and uses two dependencies of its own.
final class EmailNotificationSender implements NotificationSender {
    private final EmailClient emailClient;
    private final ReceiptFormatter formatter;

    EmailNotificationSender(EmailClient emailClient, ReceiptFormatter formatter) {
        this.emailClient = Objects.requireNonNull(emailClient, "emailClient");
        this.formatter = Objects.requireNonNull(formatter, "formatter");
    }

    @Override
    public void notifyPaid(String recipient, String orderId) {
        emailClient.send(recipient, "Xác nhận đơn " + orderId,
                formatter.format(orderId));
    }
}

final class OrderService {
    private final PaymentGateway paymentGateway;
    private final NotificationSender sender;

    OrderService(PaymentGateway paymentGateway, NotificationSender sender) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway, "paymentGateway");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    boolean payOrder(String orderId, String recipient, long amountVnd) {
        if (amountVnd <= 0) {
            throw new IllegalArgumentException("amountVnd must be positive");
        }

        boolean paid = paymentGateway.charge(orderId, amountVnd);
        if (paid) {
            sender.notifyPaid(recipient, orderId);
        }
        return paid;
    }
}

// Composition root of the standalone Java program.
public class Main {
    public static void main(String[] args) {
        PaymentGateway gateway = new DemoPaymentGateway();
        EmailClient emailClient = new ConsoleEmailClient();
        ReceiptFormatter formatter = new ReceiptFormatter();

        NotificationSender sender = new EmailNotificationSender(emailClient, formatter);
        OrderService service = new OrderService(gateway, sender);

        boolean paid = service.payOrder("DH-101", "khach@example.com", 250_000);
        System.out.println("Kết quả thanh toán: " + paid);
    }
}
```

Compile and run with the JDK:

```bash
javac -encoding UTF-8 Main.java
java Main
```

Expected output (abbreviated representation, matching call order):

```text
[DEMO] Thanh toán 250000 VND cho DH-101
[DEMO] Email đến khach@example.com | Xác nhận đơn DH-101 | Đơn DH-101 đã thanh toán.
Kết quả thanh toán: true
```

## 3. Drawing the Dependency Graph From Code Step by Step

### Step 1: Choose the Node Level

First choose one of the two graph kinds, avoiding mixing them:

1. **Type-level dependency graph**: each node is a **class/interface**, used to see which *contracts* consumers are written against.
2. **Runtime object graph**: each node is an **instance**, used to see which *actual objects* are connected to which.

The two graphs are related, yet answer different questions. One type can have multiple instances; for instance, two `OrderService`s might share one `EmailClient`, or use two separate `EmailClient` instances.

### Step 2: Extract Edges From Constructors and Fields

Read each class to find **what the object needs from outside**:

```java
OrderService(PaymentGateway paymentGateway, NotificationSender sender)
EmailNotificationSender(EmailClient emailClient, ReceiptFormatter formatter)
```

Then cross-check with stored fields and method calls:

- `OrderService → PaymentGateway`: uses `paymentGateway.charge(...)`.
- `OrderService → NotificationSender`: uses `sender.notifyPaid(...)`.
- `EmailNotificationSender → EmailClient`: uses `emailClient.send(...)`.
- `EmailNotificationSender → ReceiptFormatter`: uses `formatter.format(...)`.

These are the **four direct dependency edges** of the example. `OrderService` also **indirectly depends** on `EmailClient` through `NotificationSender` and the implementation wired at runtime, yet holds no `EmailClient` field and needs to know nothing about concrete email sending.

### Step 3: Draw the Type-Level Graph

```mermaid
flowchart LR
    O["OrderService"] -->|"uses"| P["PaymentGateway"]
    O -->|"uses"| N["NotificationSender"]
    E["EmailNotificationSender"] -->|"uses"| C["EmailClient"]
    E -->|"uses"| F["ReceiptFormatter"]

    DP["DemoPaymentGateway"] -.->|"implements"| P
    E -.->|"implements"| N
    CE["ConsoleEmailClient"] -.->|"implements"| C
```

**How to read the diagram:** **solid** arrows represent usage/dependency relationships; **dashed** arrows represent a class *implementing* an interface. Dashed arrows are **not** method-call edges or object-creation edges. `ReceiptFormatter` is a concrete class because the example does not yet need multiple formatting strategies.

The type graph shows that `OrderService` does not depend directly on `DemoPaymentGateway` or `EmailNotificationSender`; it knows only the two interfaces `PaymentGateway` and `NotificationSender`. This is the basis for swapping implementations without editing the consumer.

### Step 4: Locate `new` and Identify Creation Sites

In the program above, all five `new` expressions live in `Main.main(...)`:

| Created instance | Creation expression | Passed to / used by |
| --- | --- | --- |
| `gateway` | `new DemoPaymentGateway()` | `OrderService` via constructor |
| `emailClient` | `new ConsoleEmailClient()` | `EmailNotificationSender` via constructor |
| `formatter` | `new ReceiptFormatter()` | `EmailNotificationSender` via constructor |
| `sender` | `new EmailNotificationSender(emailClient, formatter)` | `OrderService` via constructor |
| `service` | `new OrderService(gateway, sender)` | `Main` calls `service.payOrder(...)` |

Therefore, **`Main` is the creation and wiring site (composition root)**. `OrderService` and `EmailNotificationSender` **use** the dependencies passed to them, without being responsible for choosing or creating them.

Note that `Main` calling `new` and `OrderService` calling `paymentGateway.charge(...)` are **two different kinds of relationships**. You cannot determine where objects are created from type-dependency arrows alone; you must inspect **wiring code** or annotate creation edges separately.

### Step 5: Draw the Runtime Instance Graph

Here, each node is labeled with the **instance variable** name in `Main` and its actual type after the colon `:`:

```mermaid
flowchart LR
    O["service : OrderService"] -->|"paymentGateway"| P["gateway : DemoPaymentGateway"]
    O -->|"sender"| N["sender : EmailNotificationSender"]
    N -->|"emailClient"| C["emailClient : ConsoleEmailClient"]
    N -->|"formatter"| F["formatter : ReceiptFormatter"]
```

This graph shows **references retained** in object fields after constructors complete. It does not draw `Main` as a dependency of every instance: `Main` creates and connects them, while those objects hold no back-reference to `Main`.

**Reading left to right:** `service` uses `gateway` and `sender`; `sender` uses `emailClient` and `formatter`. Simply following the edges from `service` reveals which components support payment and notification functionality. If `ConsoleEmailClient` is replaced with another client, the type dependency graph **stays the same**, while the corresponding instance node in the runtime graph **changes**.

## 4. Why Drawing Graphs Helps Separate Creation From Usage

Consider a stripped-down version where the consumer instantiates the sender itself:

```java
final class BadOrderService {
    private final NotificationSender sender = new EmailNotificationSender(
            new ConsoleEmailClient(), new ReceiptFormatter());

    void confirm(String email, String orderId) {
        sender.notifyPaid(email, orderId);
    }
}
```

In this version, the **creation site** of `EmailNotificationSender` and its two sub-dependencies sits **inside `BadOrderService`**. The class must decide on a specific email-sending approach, making it hard to replace the sender in tests. The usage relationship is still `BadOrderService → NotificationSender`, yet **the authority over implementation selection and instantiation** is kept inside the consumer.

With constructor injection in the full version, the usage graph still has the `OrderService → NotificationSender` edge, while **the creation site moves to `Main`**:

```java
NotificationSender sender = new EmailNotificationSender(emailClient, formatter);
OrderService service = new OrderService(gateway, sender);
```

That is the essence of **Dependency Injection**: the consumer receives an already-prepared dependency from outside. It also illustrates an application of **Inversion of Control**: control over choosing and wiring collaborators is moved out of the consumer.

Not every `new` expression belongs in the composition root. Creating a short-lived data value such as `new OrderReceipt(...)` to return a result differs from instantiating a **collaborator** responsible for sending email, accessing data, or calling APIs. When analyzing a DI graph, focus on **the services/collaborators a class needs to do its work**, rather than treating every object as an injectable dependency.

## 5. Using the Graph to Determine Wiring Order

In the instance graph in Section 3, `gateway`, `emailClient`, and `formatter` need no other collaborators, so they can be created first. Next comes `sender` from `emailClient` and `formatter`; finally `service` is built from `gateway` and `sender`.

This is **bottom-up wiring order from leaf nodes to high-level consumers**, matching the code in `Main`:

```text
Step 1: create gateway, emailClient, formatter
Step 2: create sender(emailClient, formatter)
Step 3: create service(gateway, sender)
Step 4: call service.payOrder(...)
```

If a dependency in turn needs `OrderService` right in its constructor, a **dependency cycle** can appear:

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
```

For example, creating `A` requires `B`, creating `B` requires `C`, and creating `C` requires an already-created `A`. With pure constructor injection and eagerly required dependencies, this cycle cannot be wired directly in standard order. Revisit responsibility allocation or component boundaries rather than trying to hide a dependency cycle behind an unruly chain of `new` calls.

## 6. Using the Graph for Plain Java Testing

The graph shows that to test `OrderService`, we can swap instances at the **outer edges of the graph**: replace `PaymentGateway` with an always-succeeding gateway and replace `EmailClient` with an object recording calls. Neither `OrderService` nor `EmailNotificationSender` needs to be modified.

Save the following in `GraphCheck.java`, in the same directory as `Main.java`:

```java
public class GraphCheck {
    static final class ApprovedGateway implements PaymentGateway {
        int calls;

        @Override
        public boolean charge(String orderId, long amountVnd) {
            calls++;
            return true;
        }
    }

    static final class RecordingEmailClient implements EmailClient {
        int sends;
        String lastRecipient;

        @Override
        public void send(String recipient, String subject, String body) {
            sends++;
            lastRecipient = recipient;
        }
    }

    public static void main(String[] args) {
        ApprovedGateway gateway = new ApprovedGateway();
        RecordingEmailClient emailClient = new RecordingEmailClient();
        ReceiptFormatter formatter = new ReceiptFormatter();

        NotificationSender sender = new EmailNotificationSender(emailClient, formatter);
        OrderService service = new OrderService(gateway, sender);

        boolean paid = service.payOrder("DH-TEST", "test@example.com", 10_000);
        if (!paid || gateway.calls != 1 || emailClient.sends != 1
                || !"test@example.com".equals(emailClient.lastRecipient)) {
            throw new AssertionError("Sai kết quả hoặc sai lời gọi tới phụ thuộc");
        }

        System.out.println("PASS: các phụ thuộc được gọi đúng");
    }
}
```

Run:

```bash
javac -encoding UTF-8 Main.java GraphCheck.java
java GraphCheck
```

The graph in the test keeps **the exact same edge structure** `service → gateway`, `service → sender`, `sender → emailClient`, and `sender → formatter`. Only the concrete nodes `gateway : ApprovedGateway` and `emailClient : RecordingEmailClient` differ. Constructor injection makes this substitution explicit and controllable.

## 7. Graphs Also Reveal Scope and Lifecycle

Suppose two consumers are constructed with the same sender:

```java
NotificationSender sharedSender = new EmailNotificationSender(emailClient, formatter);
OrderService first = new OrderService(gateway, sharedSender);
OrderService second = new OrderService(gateway, sharedSender);
```

The instance graph then has **two nodes** `first` and `second`, yet **one node** `sharedSender`; two edges point to the same object. If two separate `EmailNotificationSender` instances are created, the graph must draw **two distinct sender nodes**, even though both share the `EmailNotificationSender` type.

**Sharing an instance** does not automatically equate to a DI container's `singleton` scope. In plain Java, the code creating and retaining references determines sharing, while memory reclamation timing depends on object reachability and garbage collection. For objects holding resources such as network connections, an appropriate resource-closing step must be designed; DI alone does not guarantee connections are closed.

When scaling up to a DI container, graphs remain useful: the container can automatically construct declared dependency edges, while scope configuration decides whether each edge receives a **shared instance** or a **new instance**.

## 8. Quick Workflow When Reading a Codebase

1. **Bound the scope:** pick a specific business flow, such as `payOrder(...)`.
2. **List consumers:** starting from the coordinating class, record collaborators obtained via constructors, fields, or method parameters.
3. **Draw arrows:** follow the `consumer → dependency` convention; if helpful, label edges with field or interface names.
4. **Trace each dependency:** check which collaborators its implementation needs; continue down to leaf nodes.
5. **Find creation and wiring sites:** locate `new`/factories/configuration and constructor call sites; record the **creator** beside each node or in a separate table.
6. **Inspect the graph:** flag edges depending on concrete classes, dependency cycles, dependencies hidden via `new` inside consumers, and unintentionally shared instances.
7. **Try swapping a leaf node:** supply a fake implementation from the composition root and verify that other consumers need no edits.

This workflow works on paper, in Markdown with Mermaid, or in diagramming tools. Regardless of the tool, the key is **keeping arrow direction consistent** and distinguishing **usage edges** from **creation/wiring actions**.

### Common Graph-Reading Mistakes

| Misconception | Correction |
| --- | --- |
| Drawing `PaymentGateway → OrderService` because the gateway is called first | Follow the `OrderService → PaymentGateway` convention: consumer depends on gateway, not call order. |
| Treating `NotificationSender` as a concrete runtime instance | It is an interface. The instance may be `EmailNotificationSender` or another implementation. |
| Assuming the site with a usage edge is also where `new` is called | Check instantiation code separately. In the example, `Main` creates the sender while `OrderService` uses it. |
| Merging instances into one node just because they share the same type | Two `new` calls create two distinct instances; draw two nodes in an object graph. |
| Thinking DI requires a framework or annotations | `new OrderService(gateway, sender)` is already constructor injection in plain Java. |
| Drawing every local variable as a DI dependency | Identify which variables are collaborators providing behavior; short-lived data does not necessarily require injection. |

## 9. Self-Check Exercise

Consider the following code (assuming the classes are defined as above):

```java
EmailClient email = new ConsoleEmailClient();
ReceiptFormatter formatter = new ReceiptFormatter();
NotificationSender senderA = new EmailNotificationSender(email, formatter);
NotificationSender senderB = new EmailNotificationSender(email, formatter);
```

Try answering:

1. How many `EmailNotificationSender` instances exist? How many `EmailClient` instances exist?
2. Which edges appear **twice from two different consumers to the same instance**?
3. If you want `senderB` to only record emails for testing, where should you swap the dependency?
4. If these four lines are moved into `OrderService`'s constructor, what changes regarding **creation site** and the ability to swap providers?

**Suggested answers:** (1) There are two sender instances and one email client instance. (2) Both `senderA` and `senderB` point to the same `email`; they also point to the same `formatter`. (3) Create a `RecordingEmailClient` and pass it separately into `senderB`'s constructor. (4) `OrderService` decides how to create the sender and its child dependencies itself; moving this step to the composition root and passing the sender via constructor makes swapping much easier.

A clear dependency graph should let a reader pinpoint **the object needing a capability**, **the object executing the capability**, **the creation site**, and **the path delivering the dependency to the consumer**. Mastering those four points provides the foundation for organizing constructor injection, composition roots, scope, lifecycle, and DI testing before learning DI containers.
