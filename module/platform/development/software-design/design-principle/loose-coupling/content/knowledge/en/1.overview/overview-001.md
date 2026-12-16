# What is loose coupling in software design

## Learning objectives

After this lesson, you can:

- Explain loose coupling and distinguish it from completely eliminating dependencies.
- Recognize signs that components are tightly coupled to one another.
- Explain the role of encapsulation, Dependency Inversion, and dependency injection.
- Design a clear collaboration contract and test a component at its boundary.

## 1. The concept of loose coupling

In software, one component often needs to collaborate with another component to complete its work. For example, an order processing service needs to store data, calculate shipping fees, or send notifications to customers. **Coupling** describes the degree to which one component depends on the structure, behavior, or implementation decisions of another component.

Two components have **tight coupling** when an internal change in one component often forces the other component to change as well. The dependency may lie in a concrete class, object instantiation, internal data structure, communication protocol, or assumptions not expressed in the contract.

Two components have **loose coupling** when they collaborate through a stable, clearly bounded contract. Each component can change its internal implementation with minimal impact on the other, provided it continues to honor that contract.

Loose coupling does not mean that components do not depend on one another. A function call, a message, or an interface all represent a form of dependency. The goal is to make that dependency **explicit, small, intentional, and directed toward something stable**. As a result, changing one part of the system is less likely to cause a ripple effect.

A design principle that often accompanies loose coupling is **high cohesion, low coupling**:

- *Cohesion* refers to how well the responsibilities inside a component focus around a clear purpose. A component with high cohesion performs a closely related set of tasks.
- *Coupling* refers to how much that component depends on other components. Low coupling helps parts be understood, changed, and tested more independently.

You should not optimize a coupling metric at all costs. A good design still requires components to collaborate; what matters is that each dependency has a reason and is expressed across an appropriate boundary.

## 2. Why is loose coupling important?

Imagine a sales system that initially only sends order confirmation emails. Later, the product needs to support mobile push notifications as well. If the order processing rules directly call an SMTP library, the change may force the team to modify the order logic, email server configuration, and tests. If the business rules only require a notification capability through a shared contract, the system can replace the email adapter with a push notification adapter or select the adapter via configuration.

Loose coupling brings several practical benefits:

| Benefit | Meaning in development work |
| --- | --- |
| Reduced blast radius when changing | You can replace a library, provider, or storage mechanism without modifying every place that uses that functionality. |
| Easier testing | You can replace external services with fakes or stubs to verify the caller's rules. |
| Easier maintenance | A clear contract helps readers understand what a component needs without having to know every implementation detail. |
| Support for parallel development | Teams can work independently once they agree on the contract upfront. |
| Increased replaceability | Another implementation can be plugged in if it satisfies the same contract and operational requirements. |

These benefits are especially useful when a system integrates with databases, payment gateways, messaging services, partner APIs, or libraries that may change over time.

## 3. Signs of tight coupling

A component may be too tightly coupled when the following signs appear:

1. **Instantiating concrete dependencies internally:** a business class directly instantiates an email sender class, database connection, or vendor SDK call. The calling component decides both what work needs to be done and how that work is carried out.
2. **Knowing too much about another component's internals:** calling code has to read many internal fields, follow a special call order, or manually coordinate multiple steps that should be hidden behind a meaningful operation.
3. **Sharing mutable state or data structures:** multiple components mutate the same mutable object or depend directly on each other's internal schema.
4. **Relying on global state:** a component's behavior depends on global variables, singletons, or hidden configuration that is hard to observe through its inputs.
5. **Tests requiring real infrastructure for a simple rule:** testing a calculation or business decision requires starting a database, making network calls, or setting up a vendor account.

Not every concrete dependency is bad. A small application can call a stable library directly without creating significant risk. You should evaluate change frequency, blast radius, replacement cost, and testing needs before adding an abstraction layer.

## 4. Example: separating business rules from the notification service

Suppose `OrderService` is responsible for confirming orders. In the tightly coupled version, this class creates a concrete email sender object itself:

```ts
class SmtpMailer {
  async send(to: string, subject: string, body: string): Promise<void> {
    // Send email via SMTP server.
  }
}

class OrderService {
  private readonly mailer = new SmtpMailer();

  async confirm(order: Order): Promise<void> {
    // Execute order confirmation rules.
    await this.mailer.send(
      order.customerEmail,
      "Order confirmed",
      `Order ${order.id} has been confirmed.`,
    );
  }
}
```

`OrderService` depends directly on `SmtpMailer`. When you want to switch to another email provider, send push notifications, or test without sending real emails, the business class is tied to SMTP details. Creating `SmtpMailer` internally also makes it hard for tests to replace the dependency.

We can introduce a contract describing the exact capability that `OrderService` needs:

```ts
type NotificationMessage = {
  recipient: string;
  subject: string;
  body: string;
};

interface NotificationPort {
  send(message: NotificationMessage): Promise<void>;
}

type Order = {
  id: string;
  customerEmail: string;
};

class OrderService {
  constructor(private readonly notifications: NotificationPort) {}

  async confirm(order: Order): Promise<void> {
    // Execute order confirmation rules.
    await this.notifications.send({
      recipient: order.customerEmail,
      subject: "Order confirmed",
      body: `Order ${order.id} has been confirmed.`,
    });
  }
}
```

A concrete adapter implements that contract. For example, an SMTP adapter can translate `NotificationMessage` into a call to the provider's SDK:

```ts
class SmtpNotificationAdapter implements NotificationPort {
  constructor(private readonly smtpClient: SmtpClient) {}

  async send(message: NotificationMessage): Promise<void> {
    await this.smtpClient.sendMail({
      to: message.recipient,
      subject: message.subject,
      text: message.body,
    });
  }
}
```

Here, `SmtpClient` represents the client of the SMTP library in use. `OrderService` does not need to know that the client has a `sendMail` method, how the server is configured, or what protocol it uses. If another adapter is added later, as long as it adheres to `NotificationPort`, the order confirmation rules can remain unchanged.

The dependency flow after separation can be visualized as follows:

```mermaid
flowchart LR
    O[OrderService\nBusiness rules] -->|calls by contract| P[NotificationPort\nNotification contract]
    S[SmtpNotificationAdapter\nSMTP implementation] -.->|implements| P
    N[PushNotificationAdapter\nPush notification implementation] -.->|implements| P
    C[Composition root\nApplication wiring point] --> O
    C --> S
```

The key point is that `OrderService` knows **what capability it needs**, while the adapter is responsible for **how that capability is carried out**.

## 5. Techniques that help reduce coupling

### Encapsulation: hiding internal details

Encapsulation restricts what other components can see and use. A component should expose the operations needed for collaboration while keeping internal data and processes inside.

For example, instead of letting external code individually modify an order's `status`, `paidAt`, and `inventoryReserved` fields, the `Order` object can provide a `confirmPayment()` operation. This operation enforces valid invariants and keeps the rest of the system independent of how state is stored.

Good encapsulation lets you change internal data structures without forcing every call site to change. However, merely adding getters and setters or marking fields `private` does not necessarily create useful encapsulation. The boundary must protect a real rule or design decision.

### Dependency Inversion Principle: depending on what is stable

The Dependency Inversion Principle (DIP) is one of the SOLID principles. It can be stated briefly as:

- High-level components containing important policies or rules should not depend directly on low-level details.
- Both should depend on an appropriate abstraction.
- Abstractions should not depend on details; details should implement abstractions.

In the example above, `OrderService` is the high-level component because it orchestrates the order confirmation rules. `SmtpNotificationAdapter` is a low-level detail because it handles how email is sent via SMTP. The `NotificationPort` contract creates a boundary that both sides follow.

DIP is about the direction of dependencies in a design. It does not require creating an interface for every class. You should only introduce an abstraction when there is a meaningful boundary, such as an external capability, a policy that may have multiple implementations, or a dependency that needs to be substituted during testing.

### Dependency injection: providing dependencies from the outside

Dependency Injection (DI) is the technique of providing dependencies to a component from the outside, instead of letting the component create them itself. DI helps enforce the designed boundary and makes dependencies observable.

Three common approaches:

| Injection approach | How it works | When appropriate |
| --- | --- | --- |
| Constructor injection | Passes dependencies through the constructor. | Dependencies required for the object to work; usually the default choice. |
| Setter or property injection | Assigns dependencies after the object is created. | Dependencies that are genuinely optional or changed in a controlled way during the object's lifecycle. |
| Method injection | Passes a dependency into a specific method. | Only one operation needs that dependency and there is no need to retain it across the whole object. |

The example above uses constructor injection:

```ts
const smtpClient = createSmtpClient(configuration);
const notificationAdapter = new SmtpNotificationAdapter(smtpClient);
const orderService = new OrderService(notificationAdapter);
```

The object-wiring code typically lives in the **composition root**, such as the application startup function or framework dependency injection configuration. By centralizing wiring in one place, business logic does not have to know how to instantiate databases, SDKs, or network clients.

DI is a mechanism for passing dependencies; DIP is a principle for directing dependencies. You can use DI and still have a poor design if you inject an overly large concrete class or create too many unnecessary abstractions.

## 6. Collaboration contracts must be clear

A well-named interface alone is not enough to create a stable boundary. The parties need a shared understanding of the contract's behavior. When designing a contract, define:

- **Responsibilities:** what capability does the component provide and what is it not responsible for?
- **Inputs and outputs:** what data is accepted, what do the returned values mean, and which fields are required?
- **Preconditions and errors:** which cases are rejected, what errors can occur, and how should the caller handle them?
- **Timing and side effects:** is the operation synchronous or asynchronous, and can it time out, retry, or produce repeated side effects?
- **Compatibility:** when extending or changing the contract, can existing consumers continue working?

For example, the `NotificationPort.send()` contract needs to clarify whether the function returns as soon as the provider accepts the message or only after the message has been delivered to the recipient. These two meanings are different. Without agreement, an adapter may work correctly according to its own interpretation yet still cause bugs for the caller.

Contracts should be small and oriented around the consumer's needs. An interface bundling dozens of unrelated operations forces components to depend on capabilities they do not use. Conversely, splitting a simple operation into too many tiny interfaces also makes the design hard to follow. Choose a boundary that reflects a meaningful collaborative responsibility.

## 7. Testing at the boundary

When a component depends on a contract, its rules can be tested using a fake implementation that adheres to the contract. For example:

```ts
class RecordingNotifier implements NotificationPort {
  readonly messages: NotificationMessage[] = [];

  async send(message: NotificationMessage): Promise<void> {
    this.messages.push(message);
  }
}

const notifier = new RecordingNotifier();
const service = new OrderService(notifier);

await service.confirm({ id: "ORD-42", customerEmail: "customer@example.com" });

// Verify that the confirmation rule requested sending the expected notification.
expect(notifier.messages).toHaveLength(1);
expect(notifier.messages[0].recipient).toBe("customer@example.com");
expect(notifier.messages[0].subject).toBe("Order confirmed");
```

This test focuses on the behavior of `OrderService`: when confirming an order, the service sends a notification request with the appropriate content. It does not need an SMTP connection or to send real emails. As a result, bugs in business rules can be caught quickly and reliably.

However, a fake only proves that the calling component interacts properly with the fake. It does not prove that the SMTP adapter actually complies with the contract. Therefore, appropriate tests should be added at the boundary:

1. **Unit tests with fakes or stubs:** verify the caller's rules along with success and failure cases.
2. **Contract tests:** verify that each adapter adheres to the same understanding of the contract's inputs, outputs, and error behavior.
3. **Integration tests:** verify connectivity with the real system or a compatible environment, focusing on configuration, protocols, and key integration assumptions.

You should not let a mock suite simulate the entire internal implementation of an adapter. When mocks reach too deeply into internal details, tests may stay green even though real behavior has changed. Test what the component commits to at its public boundary.

## 8. Common misconceptions and trade-offs

**"The more interfaces, the better."** Incorrect. Abstractions without a clear purpose increase the number of concepts a reader must track. Create an interface when it protects a boundary, expresses a role, or enables replacing a dependency for a sound reason.

**"Using dependency injection automatically gives you loose coupling."** Incorrect. If `OrderService` is directly injected with a concrete `SmtpMailer` and calls its proprietary details, coupling remains high. DI only provides the mechanism for passing dependencies; design determines dependency quality.

**"Components should know nothing about each other."** Unrealistic. The caller needs to understand the contract the provider commits to. The goal is to limit that knowledge to what is stable and necessary.

**"You can swap any implementation without testing."** Incorrect. Two adapters implementing the same interface can still differ in timeouts, processing order, reliability, or side effects. You need a sufficiently clear contract and tests to ensure compatible behavior.

Loose coupling also has costs: additional interfaces, adapters, wiring steps, and indirection when tracing execution flow. For a small pure function or a stable library used in only one place, an abstraction may not pay off yet. Prioritize boundaries that are likely to change, have high impact, or require independent testing.

## 9. How to improve a tightly coupled design

When encountering a component that is hard to change or hard to test, you can proceed through the following steps:

1. **Identify change points and impact:** find which concrete dependency is causing changes to spread across multiple components or forcing tests to use real infrastructure.
2. **Clarify responsibilities:** determine what capability the high-level component truly needs. Avoid bringing vendor details into the business contract.
3. **Create a small contract:** describe the operations, data, and error behavior needed at the boundary.
4. **Provide dependencies from outside:** use constructor injection or an appropriate injection mechanism; wire implementations at the composition root.
5. **Encapsulate details:** move SDK, protocol, or database code into an adapter, keeping it behind the chosen boundary.
6. **Test both sides:** test the caller's rules with a fake, then test the adapter against the contract and necessary integrations.
7. **Re-evaluate the cost:** confirm that the new boundary reduces blast radius and improves testability without introducing excessive indirection layers.

For example, if switching payment providers forces edits across multiple business classes, locate where the SDK is being called directly. Define a payment contract reflecting business needs, move the SDK calls into an adapter, inject the adapter into the consuming components, and contract-test the adapter. This keeps business rules more stable when integration details change.

## 10. Component design checklist

Before finalizing a collaboration boundary, ask yourself:

- Does this component have a single responsibility that is easy to explain?
- Does it depend on a contract or on another component's implementation details?
- Can the contract be understood and tested without knowing the adapter's internals?
- Are required dependencies explicitly expressed through inputs or constructors?
- Have errors, timeouts, side effects, and result semantics been agreed upon?
- Can one implementation be replaced with a fake or another adapter without editing business rules?
- Do tests verify behavior at the boundary rather than depending on internal details?

Loose coupling is a decision about how dependencies are managed throughout the software lifecycle. When components have clear responsibilities, hide internal details, and collaborate through stable contracts, development teams can change individual parts with a more predictable blast radius while preserving the system's testability and maintainability.
