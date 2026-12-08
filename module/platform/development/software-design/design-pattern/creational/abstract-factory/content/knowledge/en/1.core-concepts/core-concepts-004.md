# Benefits of Separating Business Logic from Variant Selection Decisions

In an application, **business logic** answers the question *what does the system need to do according to the rules of the problem domain?*; whereas **variant selection decisions** answer the question *which suite of implementations should be used to perform that work?* When these two responsibilities are mixed together, every time a new platform, provider, or implementation is added, developers risk having to modify business classes whose rules have not changed at all.

**Abstract Factory** is one solution when an application needs to create **multiple related object types within the same product family**. Instead of letting business code choose individual concrete classes, the application picks a concrete factory at the initialization boundary and supplies that factory to the part that uses the products. Business logic works with **product interfaces**; concrete factories are responsible for creating the suite of products matching the selected variant.

This lesson belongs to the **Overview** section of module `SOFTWARE_DESIGN_DESIGN_PATTERN_CREATIONAL_ABSTRACT_FACTORY` in the **Learning About Abstract Factory in Design Patterns** track. The focus is on understanding the **benefits and limitations** of separating these two responsibilities, not merely learning how to write classes ending with `Factory`.

After this lesson, you will be able to:

- Identify which parts are business rules and which parts are implementation selection logic.
- Explain the impact of concrete class dependencies on maintenance, extensibility, and testing.
- Describe how Abstract Factory centralizes the selection of a product family at the configuration point.
- Read a Java example before and after separating responsibilities, pointing out where changes occur when adding a variant.
- Recognize when Abstract Factory is helpful and when a simpler mechanism suffices.

## 1. Distinguishing Two Types of Decisions

Suppose a sales system sends a notification when an order is handed over to a shipping carrier. There are two delivery channels: **Email** and **SMS**.

To send a notification, the application needs to perform three tasks:

1. Identify the **business event**: the order has been handed over and the customer needs to be notified.
2. Compose the **business content**: the order ID and status information to report.
3. **Format and deliver** the content according to the selected channel: Email needs Email formatting and an Email sender; SMS needs SMS formatting and an SMS sender.

The first two tasks answer *what information must be notified and when*. The third task answers *which technology suite performs the notification*. A change such as "also include the tracking number in the notification" affects business content; whereas "switching from SMS to Email" mainly changes formatting, sending, and channel selection.

| Question to resolve | Primary responsibility | Example |
| --- | --- | --- |
| When is the customer notified? | Business logic / use-case orchestration | When the order transitions to the handed-over status |
| What information does the customer need to know? | Business logic | Order ID, status, tracking number if any |
| In what format is the content displayed? | Product of a variant | Email subject and body, or SMS message |
| Through what is the content delivered? | Product of a variant | Email transport or SMS gateway |
| Use the Email or SMS suite for this send? | Configuration / orchestration boundary | System configuration or customer preference |

The example has **two related product types**: formatter (`MessageFormatter`) and sender (`MessageSender`). They must belong to the same channel to avoid formatting as an Email and then delivering over SMS.

> Selecting a product family is not always a fixed decision made at startup: if the channel is chosen by each customer, the application can select the factory at the boundary of **each request**. What matters is that the implementation selection decision lives in an appropriate place, rather than being duplicated across every business class.

## 2. Before Separation: Business Code Picks Each Implementation Directly

An initial implementation might both compose the content and instantiate concrete components:

~~~java
final class OrderNotificationService {

    void notifyShipped(Order order, Recipient recipient, Channel channel) {
        String content = "Order " + order.id() + " has been handed over.";

        if (channel == Channel.EMAIL) {
            MessageFormatter formatter = new EmailFormatter();
            MessageSender sender = new EmailSender();
            sender.send(recipient, formatter.format(content));
        } else if (channel == Channel.SMS) {
            MessageFormatter formatter = new SmsFormatter();
            MessageSender sender = new SmsSender();
            sender.send(recipient, formatter.format(content));
        } else {
            throw new IllegalArgumentException("Unsupported channel");
        }
    }
}
~~~

The snippet above is **part of the example**: `Order`, `Recipient`, `Channel`, the interfaces, and implementations will be declared in later sections.

Looking at a single method, you can see it simultaneously carries two groups of responsibilities:

- **Business logic:** building the notification content for a newly handed-over order.
- **Selecting and instantiating variants:** branching on `channel`, knowing the class names `EmailFormatter`, `EmailSender`, `SmsFormatter`, `SmsSender`.

When adding a third channel, such as push notifications (Push), a developer must update the implementation-selection branch directly inside `OrderNotificationService`. If the system also has use cases like *order cancelled*, *order delivered*, or *confirmation requested*, the exact same channel selection logic can easily reappear in multiple places.

What stands out is not merely having an `if` statement. The issue is that **the business class knows which concrete infrastructure classes must go together**. As the application structure grows, that knowledge can get duplicated and introduce variant-mixing bugs.

~~~java
// Compilation may still succeed because both objects
// satisfy their respective interfaces:
MessageFormatter formatter = new EmailFormatter();
MessageSender sender = new SmsSender(); // Not in the same family
~~~

The example above is a bug regarding **product family consistency**. The Java compiler does not know that `EmailFormatter` and `SmsSender` should not be paired together; that is a design rule that must be made explicit in the architecture and tests.

## 3. How Does the Abstract Factory Structure Separate the Selection Decision?

First, define the two **product interfaces** that the business logic needs to use:

~~~java
interface MessageFormatter {
    String format(String businessContent);
}

interface MessageSender {
    void send(Recipient recipient, String formattedContent);
}
~~~

Then declare the **Abstract Factory** for both product types:

~~~java
interface NotificationFactory {
    MessageFormatter createFormatter();
    MessageSender createSender();
}
~~~

Each **Concrete Factory** creates a matching set of implementations:

~~~java
final class EmailNotificationFactory implements NotificationFactory {
    @Override
    public MessageFormatter createFormatter() {
        return new EmailFormatter();
    }

    @Override
    public MessageSender createSender() {
        return new EmailSender();
    }
}

final class SmsNotificationFactory implements NotificationFactory {
    @Override
    public MessageFormatter createFormatter() {
        return new SmsFormatter();
    }

    @Override
    public MessageSender createSender() {
        return new SmsSender();
    }
}
~~~

Relationship diagram:

~~~mermaid
classDiagram
    class NotificationFactory {
        <<interface>>
        +createFormatter() MessageFormatter
        +createSender() MessageSender
    }
    class EmailNotificationFactory
    class SmsNotificationFactory
    class MessageFormatter {
        <<interface>>
        +format(String) String
    }
    class MessageSender {
        <<interface>>
        +send(Recipient, String) void
    }
    class EmailFormatter
    class SmsFormatter
    class EmailSender
    class SmsSender
    NotificationFactory <|.. EmailNotificationFactory
    NotificationFactory <|.. SmsNotificationFactory
    MessageFormatter <|.. EmailFormatter
    MessageFormatter <|.. SmsFormatter
    MessageSender <|.. EmailSender
    MessageSender <|.. SmsSender
    EmailNotificationFactory ..> EmailFormatter : creates
    EmailNotificationFactory ..> EmailSender : creates
    SmsNotificationFactory ..> SmsFormatter : creates
    SmsNotificationFactory ..> SmsSender : creates
~~~

`NotificationFactory` describes **which product types need to be created**, while `EmailNotificationFactory` and `SmsNotificationFactory` decide **which version of each type to create**.

Business code can receive a factory from the outside and use it through abstractions:

~~~java
final class OrderNotificationService {
    private final MessageFormatter formatter;
    private final MessageSender sender;

    OrderNotificationService(NotificationFactory factory) {
        this.formatter = factory.createFormatter();
        this.sender = factory.createSender();
    }

    void notifyShipped(Order order, Recipient recipient) {
        String content = "Order " + order.id() + " has been handed over.";
        sender.send(recipient, formatter.format(content));
    }
}
~~~

The business logic now **does not know Email or SMS class names**, nor does it inspect `channel` to pick implementations. It only knows the content to notify and two abstract operations: formatting and delivering.

In this way of writing, products are created in the constructor and used throughout the lifecycle of `OrderNotificationService`. This is a suitable choice if each instance is bound to **a stable channel**. If the channel varies between calls, create the corresponding service/factory per request or redesign the boundary to accept that request's factory.

## 4. Self-Contained Java Example: Selecting Variants at the Initialization Point

The following example includes all necessary types in **a single `Demo.java` file** so you can read the entire flow. Helper classes are declared package-private; only `Demo` is `public`. The example uses syntax available in Java 8+ and simulates sending with `System.out.println` so no network service is needed.

~~~java
import java.util.Objects;

enum Channel {
    EMAIL, SMS
}

final class Order {
    private final String id;

    Order(String id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    String id() {
        return id;
    }
}

final class Recipient {
    private final String email;
    private final String phone;

    Recipient(String email, String phone) {
        this.email = email;
        this.phone = phone;
    }

    String email() {
        return email;
    }

    String phone() {
        return phone;
    }
}

interface MessageFormatter {
    String format(String businessContent);
}

interface MessageSender {
    void send(Recipient recipient, String formattedContent);
}

interface NotificationFactory {
    MessageFormatter createFormatter();
    MessageSender createSender();
}

final class EmailFormatter implements MessageFormatter {
    @Override
    public String format(String businessContent) {
        return "Subject: Order update\n\n" + businessContent;
    }
}

final class SmsFormatter implements MessageFormatter {
    @Override
    public String format(String businessContent) {
        return "SMS: " + businessContent;
    }
}

final class EmailSender implements MessageSender {
    @Override
    public void send(Recipient recipient, String formattedContent) {
        System.out.println("EMAIL to " + recipient.email()
                + ": " + formattedContent);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(Recipient recipient, String formattedContent) {
        System.out.println("SMS to " + recipient.phone()
                + ": " + formattedContent);
    }
}

final class EmailNotificationFactory implements NotificationFactory {
    @Override
    public MessageFormatter createFormatter() {
        return new EmailFormatter();
    }

    @Override
    public MessageSender createSender() {
        return new EmailSender();
    }
}

final class SmsNotificationFactory implements NotificationFactory {
    @Override
    public MessageFormatter createFormatter() {
        return new SmsFormatter();
    }

    @Override
    public MessageSender createSender() {
        return new SmsSender();
    }
}

final class NotificationFactorySelector {
    private NotificationFactorySelector() {}

    static NotificationFactory forChannel(Channel channel) {
        Objects.requireNonNull(channel, "channel");
        switch (channel) {
            case EMAIL:
                return new EmailNotificationFactory();
            case SMS:
                return new SmsNotificationFactory();
            default:
                throw new IllegalArgumentException("Unsupported channel");
        }
    }
}

final class OrderNotificationService {
    private final MessageFormatter formatter;
    private final MessageSender sender;

    OrderNotificationService(NotificationFactory factory) {
        Objects.requireNonNull(factory, "factory");
        this.formatter = Objects.requireNonNull(
                factory.createFormatter(), "formatter");
        this.sender = Objects.requireNonNull(
                factory.createSender(), "sender");
    }

    void notifyShipped(Order order, Recipient recipient) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(recipient, "recipient");

        String content = "Order " + order.id() + " has been handed over.";
        sender.send(recipient, formatter.format(content));
    }
}

public final class Demo {
    public static void main(String[] args) {
        Order order = new Order("A-123");
        Recipient recipient = new Recipient(
                "customer@example.test", "+84900000000");

        Channel selectedChannel = Channel.EMAIL;
        NotificationFactory factory =
                NotificationFactorySelector.forChannel(selectedChannel);

        OrderNotificationService service =
                new OrderNotificationService(factory);
        service.notifyShipped(order, recipient);
    }
}
~~~

With `Channel.EMAIL`, expected simulated output:

~~~text
EMAIL to customer@example.test: Subject: Order update

Order A-123 has been handed over.
~~~

Changing only `selectedChannel` to `Channel.SMS` in `Demo.main()`, the expected output becomes:

~~~text
SMS to +84900000000: SMS: Order A-123 has been handed over.
~~~

The important observation is that **the `notifyShipped()` method does not change** between the two runs. It still builds the business message and calls the two interfaces as before. Switching the channel is handled at the factory selection site.

In a real system, `EmailSender` and `SmsSender` might use SMTP, third-party APIs, or queues. If content must support accented Vietnamese, internationalization, SMS length limits, or retry policies, you need to determine whether those belong to the formatter/sender contract or shared business rules before implementing. `System.out.println` is only a simulation mechanism.

## 5. Dependency Flow Before and After Separation

Before refactoring, the business class usually depends directly on implementations:

~~~mermaid
flowchart TD
    A["OrderNotificationService"] --> B{"Select Channel"}
    B --> C["EmailFormatter + EmailSender"]
    B --> D["SmsFormatter + SmsSender"]
~~~

After refactoring, the channel selection decision is moved outside `OrderNotificationService`:

~~~mermaid
flowchart TD
    A["Configuration / use case"] --> B["NotificationFactorySelector"]
    B --> C["Concrete NotificationFactory"]
    C --> D["OrderNotificationService"]
    D --> E["MessageFormatter"]
    D --> F["MessageSender"]
    C -.-> G["Same-family product suite"]
    G -.-> E
    G -.-> F
~~~

From the source-code dependency perspective:

- `OrderNotificationService` only **references the interfaces** `NotificationFactory`, `MessageFormatter`, and `MessageSender`.
- `EmailNotificationFactory` and `SmsNotificationFactory` know **the concrete classes** to assemble the product suite.
- `NotificationFactorySelector` is where the mapping `Channel.EMAIL -> EmailNotificationFactory` and `Channel.SMS -> SmsNotificationFactory` is known.
- The service creation point supplies a chosen concrete factory; the service uses it without containing variant-selection branches.

This applies **depending on abstractions** and **the Dependency Inversion Principle**: high-level logic does not need to import concrete infrastructure class names, while implementations conform to the contracts that high-level logic uses.

Note: **runtime object relationships** and **source-code dependencies** are two different things. At runtime, the service still uses a concrete `EmailSender` or `SmsSender`; the difference is that **the service's source code does not directly depend on that class name**.

## 6. Practical Benefits of Separating Responsibilities

### 6.1. Reducing Coupling Between Business Logic and Infrastructure

If business code contains `new EmailSender()`, it must know the implementation class, possibly constructor parameters, and the infrastructure library. A change in the Email sending SDK can force edits to business code.

When switching to `MessageSender` and `NotificationFactory`, changes regarding connection configuration and constructors stay primarily in the factory or sender implementation. The business class is only affected if **the product contract or business rules genuinely change**.

This reduces how much classes know about one another, though it does not erase all dependencies: components still depend on **the shared contracts**. Changing the `MessageSender` interface can still require changes in many places that use it.

### 6.2. Easier Extension by **Product Family**

If adding a `PUSH` variant with `PushFormatter` and `PushSender`, you can:

1. Create two product classes implementing `MessageFormatter` and `MessageSender`.
2. Create `PushNotificationFactory implements NotificationFactory` returning that product pair.
3. Add the `Channel.PUSH` mapping at the factory selection point, along with related configuration.

`OrderNotificationService.notifyShipped()` can remain unchanged if the business requirement is still "create and send a notification that the order was handed over".

This benefit is often associated with the **Open/Closed Principle**: extending for new variants while reducing the need to modify classes that use the products. However, **it does not mean the entire system requires zero edits**. The `Channel` enum, factory selector class, configuration, documentation, and test suites may still need updates.

### 6.3. Limiting Scattered Variant Selection Conditionals

If multiple places use the same channel configuration, repeating `if (channel == ...)` branches forces you to hunt down and edit many locations whenever adding a variant. A factory selected at an appropriate boundary helps **centralize the variant -> product suite mapping rule**.

The benefit does not come from eliminating every `if` or `switch` statement. A `switch` inside `NotificationFactorySelector` is reasonable, because **selecting the implementation is precisely that component's responsibility**.

### 6.4. Reducing the Risk of Mixing Incompatible Products

When a request selects `EmailNotificationFactory`, both `createFormatter()` and `createSender()` are defined for the Email family. Business code does not have to remember on its own "if using `EmailFormatter`, you must use `EmailSender`".

This **reduces failure points**, though it is not an absolute guarantee: a developer could still mistakenly write `EmailNotificationFactory.createSender()` to return `new SmsSender()`. The `MessageSender` return type does not prevent that bug. You need to test **each concrete factory** and verify actual compatibility between products.

### 6.5. Easier Implementation Swapping and Unit Testing

A business class that knows interfaces can receive **test doubles** instead of real infrastructure. For example, you can observe the content that `OrderNotificationService` sends without needing an Email or SMS account.

The illustrative example below uses JUnit Jupiter (JUnit 5); the `Order`, `Recipient`, `NotificationFactory`, and `OrderNotificationService` classes were already defined in the example above. Place the test in the same project as the main code and configure JUnit Jupiter accordingly:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderNotificationServiceTest {

    static final class CapturingSender implements MessageSender {
        String sentContent;

        @Override
        public void send(Recipient recipient, String content) {
            this.sentContent = content;
        }
    }

    @Test
    void createsBusinessMessageWithoutKnowingConcreteChannel() {
        CapturingSender sender = new CapturingSender();

        NotificationFactory fakeFactory = new NotificationFactory() {
            @Override
            public MessageFormatter createFormatter() {
                return content -> content;
            }

            @Override
            public MessageSender createSender() {
                return sender;
            }
        };

        OrderNotificationService service =
                new OrderNotificationService(fakeFactory);

        service.notifyShipped(
                new Order("A-123"),
                new Recipient("customer@example.test", "+84900000000"));

        assertEquals("Order A-123 has been handed over.",
                sender.sentContent);
    }
}
~~~

The test focuses solely on **the business message to be sent**. It does not invoke Email or SMS APIs, nor does it need to modify the business class to attach `CapturingSender`.

There should be a **second group of tests** for each concrete factory: checking that the factory returns non-`null` products, creates the right family, and that the formatter and sender are compatible as required. Service unit tests and factory unit tests verify **two different responsibilities**.

### 6.6. Greater Clarity When Making Changes and Assigning Work

When dividing work, the business team can focus on notification conditions, content, and ordering workflows; the integration team handles providers, timeouts, retries, and delivery mechanisms. The `MessageFormatter`, `MessageSender`, and `NotificationFactory` contracts allow the pieces to meet at a clear boundary.

This is not an automatic guarantee of better team organization; the benefit emerges when technical boundaries accurately reflect **responsibilities with different reasons to change**.

## 7. Comparing Impact When Requirements Change

| Change scenario | When business class chooses concrete classes itself | When selecting Abstract Factory at the boundary |
| --- | --- | --- |
| Add Push channel | May have to edit selection branches in multiple services | Add product family and concrete factory; edit factory selection point |
| Replace SMS sending SDK | Places instantiating `SmsSender` may be affected | Usually isolated to `SmsSender` and `SmsNotificationFactory` |
| Change "order handed over" message | Edit business content composition logic | Still edit business content composition logic |
| Change Email formatting | Formatting logic may be mixed into the service | Edit `EmailFormatter` if the contract stays unchanged |
| Test notification content without real sending | Hard to isolate if service directly `new`s senders | Inject fake factory/test double to capture content |
| Keep formatter and sender on the same channel | Every creation site must maintain the pairing rule itself | Concrete factory manages the pairing rule; still needs tests |
| Add a third product type, e.g. `DeliveryReceipt` | May have to adjust self-instantiation branches | Must add method to Abstract Factory and update **every** concrete factory |

The last row is an **important trade-off**: Abstract Factory is convenient for **adding new variants of a stable set of product types**, but not necessarily convenient when **adding an entirely new product type** to that set.

## 8. Where Should the Variant Selection Boundary Be Placed?

"Separating business logic from variant selection decisions" does not mean every application must pick a factory **once at startup**.

**Case 1: variant fixed for the entire application.** For example, a desktop program running on Windows or macOS. The application startup component can choose `WindowsGUIFactory` or `MacGUIFactory` once and pass that factory into the screens.

**Case 2: variant fixed for a session or tenant.** For example, an organization using a configured payment provider. At the request-scope/tenant-scope creation point, the application chooses an appropriate factory for that session or tenant.

**Case 3: variant changes per request.** For example, a user chooses Email for one notification and SMS for another. The orchestration class at the **use-case boundary** reads the preference, selects the concrete factory, and creates or invokes the service supplied with the appropriate factory. Avoid holding a global factory if doing so causes one user's request to affect another's.

Example diagram for per-request selection:

~~~mermaid
sequenceDiagram
    participant R as Request handler
    participant S as Factory selector
    participant N as OrderNotificationService
    participant F as MessageFormatter
    participant M as MessageSender
    R->>S: select(channel)
    S-->>R: NotificationFactory
    R->>N: new Service(factory)
    R->>N: notifyShipped(order, recipient)
    N->>F: format(businessContent)
    F-->>N: formattedContent
    N->>M: send(recipient, formattedContent)
~~~

The selection point sits outside business code, yet the **source of the decision** may still be business data (for instance, the customer opted into SMS). If the channel selection rule depends on priority, cost, or privacy, **that selection rule itself may be a business policy**; an appropriate abstraction or policy is needed, rather than automatically pushing all rules down into infrastructure.

## 9. Do Not Confuse "Separating Responsibilities" with "Adding a Factory for Every Object"

Not every system with many `new` calls or many `if` statements needs Abstract Factory.

| Scenario | Direction to consider |
| --- | --- |
| There are **multiple product types** that must be selected synchronously by the same variant | Abstract Factory is usually fitting |
| Only **one object type** varies, such as a fee calculation method | Simple factory, Dependency Injection, or Strategy may suffice |
| The branching condition is actually a **business rule** | Keep it in an appropriate business/policy class; do not misplace it into a factory |
| A DI mechanism already wires the right product suite at the composition root | You can use DI directly; only add Abstract Factory if it clarifies responsibilities or supports runtime needs |
| The system has only one variant and no constraints among products | Adding multiple interfaces/concrete factories may not be needed yet |

A **Factory Method** typically focuses on how to pick one object to create (often via subclass overriding); **Abstract Factory** expresses a contract for creating **an entire group of related product types**. Choose the pattern based on **variant structure and system requirements**, not on the mere presence of the `new` keyword.

Creating too many abstractions has a cost: more classes, more places to look up, and extra work when adding a new product type. The goal is **reducing overall cost of change**, not maximizing the number of interfaces.

## 10. Limitations and Things to Preserve When Refactoring

Separating dependency structures is an architectural change; when performing it on running code, keep in mind:

1. **Product compatibility:** verify that all concrete factories create the right product suite. Java only checks interface types, not family membership.
2. **Contracts for `null` and exceptions:** declaring `MessageSender createSender()` does not stop an implementation from returning `null`. Document and test the handling policy.
3. **Object lifecycle:** a factory can create new products or reuse them. If a sender has mutable state or is not thread-safe, sharing an instance across requests can cause bugs.
4. **Instantiation timing:** moving construction from every send call to service creation time can change when connections are opened, resources are allocated, and exceptions are thrown. Only cache products if the lifecycle fits.
5. **Configuration changing at runtime:** choosing a factory at startup does not support users changing channels per notification; the selection decision must be moved to the proper scope.
6. **Interface stability:** if every variant needs a new product type added, all concrete factories must be updated. Avoid rushing unrelated methods into a factory outside its responsibility family.
7. **Practical specifics:** Email and SMS formatting may have different needs (subject, encoding, SMS segments, retries). Keep shared contracts meaningful without obscuring important differences. If two product types do not truly form a compatible suite, do not force them into an Abstract Factory.

A simple counter-example:

~~~java
if (order.total() >= 1_000_000) {
    discount = 0.10;
} else {
    discount = 0.05;
}
~~~

This is a **business rule about discounts**. It creates no product family and does not become an Abstract Factory candidate merely because it has `if/else`. If the rule grows complex, consider extracting it into a `DiscountPolicy` or Strategy aligned with its actual purpose.

## 11. Analysis Exercises

### Scenario A: Cross-Platform UI

A screen has:

~~~java
if (os == OS.WINDOWS) {
    button = new WindowsButton();
    checkbox = new WindowsCheckbox();
} else {
    button = new MacButton();
    checkbox = new MacCheckbox();
}
~~~

**Identify:** what is the screen's business rule; where does variant selection belong; should both product types share one factory; if Linux is added, which parts need edits after separating responsibilities?

*Hint:* the screen needs the behavior of `Button` and `Checkbox`; a `GUIFactory` with `createButton()` and `createCheckbox()` can create the platform-consistent product suite, while the screen only uses interfaces.

### Scenario B: Payments with Two Providers

A system needs to create compatible `PaymentClient` and `RefundClient` for provider A or B. `CheckoutService` currently contains `switch(provider)` to instantiate both clients itself.

**Answer:** when moving to `PaymentFactory`, which rules still belong to `CheckoutService` (for example, determining when to refund), and which rules belong to `PaymentFactory` (for example, pairing payment and refund clients of the same provider)? Where should provider selection be placed if each merchant uses its own provider?

### Scenario C: A Single Product Type

A system only needs to create `PdfExporter` **or** `CsvExporter`, with no other related product types.

**Evaluate:** does a multi-method Abstract Factory bring benefits, or would an `Exporter` interface with a simple factory or DI suffice?

### Scenario D: Critiquing the Benefit

Someone claims: "After applying Abstract Factory, adding a new variant will not require modifying any existing line of code."

**Critique:** besides the new concrete factory/products, you may still need to update the factory selection point, enums/configuration, test suites, dependency mappings, and documentation. The main benefit is **keeping business classes unrelated to implementation selection stable**.

## 12. Checklist Before Choosing How to Separate

- [ ] Distinguished business rules from implementation creation decisions.
- [ ] Confirmed there are **at least two related product types** that must be selected consistently according to the same variant.
- [ ] Identified that business code currently depends on concrete classes or repeats variant selection conditionals in multiple places.
- [ ] Confirmed stable product interfaces can be written for business classes to use.
- [ ] Identified an appropriate boundary to select the concrete factory by application/request/tenant scope.
- [ ] Ensured concrete factories are responsible for creating the right product family and have tests guarding that rule.
- [ ] Considered the impact of instantiation timing, lifecycle, resources, and thread safety.
- [ ] Identified any channel selection rules that actually belong to business logic so responsibilities are not misplaced.
- [ ] Compared the cost of adding abstractions against simpler solutions like DI, regular factories, or Strategy.

**Remember:** Separating business logic from variant selection decisions helps **reduce coupling, centralize the assembly of same-family products, clarify points of change, and increase independent testability**. Abstract Factory shines brightest when an application must switch between **families of multiple related product types**, while the business logic using those products can keep working through the same set of interfaces.
