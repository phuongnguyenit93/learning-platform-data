# Goals of reducing knowledge of details and reducing change constraints

This lesson belongs to module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, in the **Overview** chapter. The module guides the design of loosely coupled components to limit ripple effects when implementations change, while keeping collaboration contracts clear. Learners will identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability.

## 1. Why reduce knowledge of details?

The more internal details a component must know about another component, the more easily it is affected when those details change. For instance, an order processing service might know the concrete email-sending class, how to initialize the SMTP SDK, server configuration names, the provider's request structure, and SDK-specific error codes. When the provider changes its API or the system switches to sending notifications through another channel, the order processing service must also change even though order placement rules have not changed.

That is a sign of tight coupling: one component depends on many implementation decisions of another component. The dependency lies not only in calling a method. It also resides in assumptions about data types, call order, object creation, communication protocols, error formats, and resource lifecycles.

Loosely coupled design aims for two related but distinct goals:

1. **Reducing knowledge of details:** a component only knows the information necessary to collaborate, such as a contract meaningful to the business. It does not need to know which library, database, or protocol its partner uses internally.
2. **Reducing change constraints:** when an implementation detail changes, the number of components needing edits and re-testing is confined to a reasonable scope. A change in an email-sending adapter should not force order total calculation rules to change.

The goal is not to erase every dependency. Components still need to collaborate and must agree on a contract. What must be reduced is the degree of dependency on volatile decisions and the propagation scope of those changes.

## 2. Distinguishing contract dependency from implementation dependency

Consider two ways to organize an ordering service tasked with sending receipts.

| Aspect | Tight coupling | Loose coupling |
| --- | --- | --- |
| Object used | Concrete SMTP class | Receipt notification contract |
| Dependency instantiation | Service instantiates the SDK and reads server configuration itself | Application startup component supplies the appropriate object |
| Data types | Provider-specific request and response types | Notification data defined by the application |
| Error handling | Business rules interpret SDK-specific error codes | Adapter translates errors into an agreed representation |
| Changing providers | May require editing the ordering service and its tests | Usually only requires swapping the adapter and wiring configuration |

An interface alone does not guarantee loose coupling. If the interface returns SDK data types, takes a provider-specific configuration object, or exposes proprietary exceptions, the caller still has to understand implementation details. A good contract must hide details that the caller does not need to know.

You can use the following question to evaluate a boundary: **If the internal technology changes while the business meaning stays the same, does the caller have to change?** If the answer is frequently yes, the boundary is leaking too many details or the contract is not yet stable.

## 3. Using clear contracts to limit knowledge

A collaboration contract describes what the caller can request and what the provider commits to perform. The contract should express business intent rather than copying a library's API.

A useful contract typically clarifies:

- **Responsibilities:** what the provider component is responsible for and what it is not responsible for.
- **Inputs and outputs:** what data is required, what data is returned, and the meaning of each field.
- **Preconditions and invariants:** conditions for the operation to be valid, and what state must be maintained.
- **Errors:** failure cases that the caller needs to handle and how they are represented.
- **Completion timing:** whether the operation completes immediately, asynchronously, or is merely accepted for later processing.
- **Idempotency:** whether repeating the same request creates duplicate side effects, if that matters to the business.

The contract does not need to describe every internal detail. It needs to be clear enough for both sides to be developed and tested independently. For example, a receipt notification contract can state that the system sends a notification to a recipient and reports an error if the request cannot be accepted. It does not need to expose the SMTP server hostname, packet structure, or SDK connection class.

```mermaid
flowchart LR
    A[OrderService] -->|calls contract| B[ReceiptNotifier]
    C[SmtpReceiptNotifier] -->|implements| B
    C --> D[SMTP SDK]
    E[Composition Root] -->|supplies dependency| A
    E -->|wires| C
```

In the diagram, `OrderService` knows the `ReceiptNotifier` contract. The `SmtpReceiptNotifier` adapter implements the contract and knows the SDK details. The application's startup component wires the concrete objects together. As a result, knowledge of SMTP is concentrated where SMTP handling belongs.

## 4. Applying Dependency Inversion and Dependency Injection

These two concepts often appear together, yet solve two different problems.

### 4.1. Dependency Inversion Principle (DIP)

The Dependency Inversion Principle requires that high-level policies do not depend directly on low-level details. Both sides should depend on an appropriate abstraction. The abstraction expresses the consumer's needs; the implementation details fulfill that abstraction.

The example below shows a business service depending directly on an email library:

```ts
import { SmtpClient } from "smtp-sdk";

class OrderService {
  private readonly mailer = new SmtpClient({
    host: process.env.SMTP_HOST,
    user: process.env.SMTP_USER,
    password: process.env.SMTP_PASSWORD,
  });

  async completeOrder(order: Order): Promise<void> {
    // Save the order's completed state.
    await this.mailer.sendMail({
      to: order.customerEmail,
      subject: "Order receipt",
      text: `Order ${order.id} is complete.`,
    });
  }
}
```

`OrderService` is handling both order completion policy and SMTP connection details. It knows how to initialize the SDK, the configuration source, and the email request structure. Replacing the SDK or switching to another notification channel can force the business class to change.

We can invert the dependency using a contract defined by what the business logic needs:

```ts
type ReceiptNotice = {
  orderId: string;
  recipient: string;
};

interface ReceiptNotifier {
  notifyReceipt(notice: ReceiptNotice): Promise<void>;
}

class OrderService {
  constructor(private readonly notifier: ReceiptNotifier) {}

  async completeOrder(order: Order): Promise<void> {
    // Save completed state and apply business rules.
    await this.notifier.notifyReceipt({
      orderId: order.id,
      recipient: order.customerEmail,
    });
  }
}
```

`OrderService` knows only `ReceiptNotifier` and notification data meaningful to the application. It does not need to know whether the notification is sent via SMTP, an HTTP API, or a message queue.

The concrete adapter implements the contract and keeps provider details on the infrastructure side:

```ts
class SmtpReceiptNotifier implements ReceiptNotifier {
  constructor(
    private readonly client: SmtpClient,
    private readonly sender: string,
  ) {}

  async notifyReceipt(notice: ReceiptNotice): Promise<void> {
    await this.client.sendMail({
      from: this.sender,
      to: notice.recipient,
      subject: "Order receipt",
      text: `Order ${notice.orderId} is complete.`,
    });
  }
}
```

If the application switches to another provider, a new adapter can be created implementing the same `ReceiptNotifier`. As long as the adapter honors the same contract, `OrderService` does not need to know about the change.

### 4.2. Dependency Injection (DI)

Dependency Injection is the practice of supplying dependencies from outside into the component that needs them. The example above uses constructor injection: `OrderService` receives `ReceiptNotifier` through its constructor.

Concrete object creation is centralized at the composition root, the place where application components are wired together:

```ts
const smtpClient = new SmtpClient(smtpConfig);
const notifier: ReceiptNotifier = new SmtpReceiptNotifier(
  smtpClient,
  mailConfig.sender,
);
const orderService = new OrderService(notifier);
```

The composition root can live in the application entry file, a factory, or a DI container configuration. A DI container is an optional tool; dependencies can be passed manually in small applications. What matters is that business components do not locate or instantiate all their concrete dependencies themselves.

Several common forms of DI:

- **Constructor injection:** passes dependencies when creating the object. This is usually the best option when dependencies are required, because the object cannot be instantiated in a state missing its dependencies.
- **Method injection:** passes a dependency into a method when only one specific operation needs it.
- **Property injection:** assigns dependencies via properties. This can be useful in certain frameworks, but easily produces objects in an incomplete state if the dependency is actually required.

DIP guides dependency structure; DI is the technique of supplying objects so that structure works. You can apply DIP without a DI container, and using a DI container alone does not guarantee the design follows DIP.

## 5. Encapsulation helps hide volatile decisions

Encapsulation organizes data and behavior together with the rules protecting them, while limiting how the rest of the system interacts. A well-encapsulated component offers a small, meaningful usage surface; internal implementation can change without forcing callers to know about that change.

For example, instead of letting other components directly access order storage structures, a module can expose operations such as `findOrder`, `completeOrder`, or `cancelOrder`. The module controls reading, writing, state validation, and invariant maintenance. Later, the module can switch from one database to another storage mechanism while callers continue using the same contract.

Encapsulation is not merely marking properties `private`. If a public API returns ORM objects, SDK objects, or internal data structures that outsiders can mutate directly, details are still leaking across the boundary. You must examine the data types, exceptions, events, and lifecycle rules that the API exposes.

A well-encapsulated boundary typically has these traits:

- Exposes precisely the operations callers need.
- Keeps internal data and invariants under the owning component's control.
- Converts external data types into types suitable for the application's contract.
- Does not force callers to manage resources or internal call ordering if that responsibility belongs to the provider component.
- Allows internal structures to change without altering the meaning of the public contract.

## 6. Testing at boundaries to confirm independence

Loosely coupled design makes testing components more independently possible. Each test type should focus on one responsibility and verify the contract at the right boundary.

### 6.1. Unit testing with a fake dependency

In testing `OrderService`, we care about order completion rules and whether the receipt request is formed properly. No real SMTP connection is needed. A fake implementing the contract can be passed in:

```ts
const notices: ReceiptNotice[] = [];

const fakeNotifier: ReceiptNotifier = {
  async notifyReceipt(notice) {
    notices.push(notice);
  },
};

const service = new OrderService(fakeNotifier);
await service.completeOrder(order);

assert.equal(notices.length, 1);
assert.deepEqual(notices[0], {
  orderId: order.id,
  recipient: order.customerEmail,
});
```

Here, a fake is an object that behaves according to the contract without calling an external provider. The test can verify data and collaboration timing without depending on the network, an SMTP account, or provider state. If business rules specify that notification errors must affect the order completion result, tests must also verify how that error is propagated or handled. Do not silently swallow errors just to make tests easier to run.

### 6.2. Testing adapters and contracts

The `SmtpReceiptNotifier` adapter needs separate testing to verify it translates business data into SDK requests properly, configures the sender accurately, and translates errors according to the published contract. A mock SMTP server or an integration test environment can be used.

Contract testing verifies that an implementation conforms to the behavior promised by the abstraction. For instance, if the contract specifies that a method completes only once the provider has accepted the notification, every adapter must preserve that meaning. Checking only that a class has a method of the same name is insufficient; behavior, errors, and completion conditions must also be consistent.

### 6.3. Testing architectural boundaries

For large systems, architecture tests can be added to prevent business modules from directly importing infrastructure SDKs or accessing another module's data tables. These checks help preserve dependency rules as the codebase grows and multiple people collaborate.

There is no need to mock every object. Use fakes or mocks at meaningful boundaries, such as external systems, clocks, queues, or storage ports. Pure, stable objects residing within the same business unit can usually be used directly. Excessive mocking couples tests to internal implementation details and makes them brittle during refactoring even when external behavior has not changed.

## 7. Signs of excessive change constraints

The following signs indicate a component may know too much about another component:

- Business classes instantiate SDKs, database connections, or HTTP clients themselves.
- Multiple modules read configuration or handle provider-specific error codes.
- ORM, framework, or SDK data types appear throughout multiple business layers.
- A small change in one module forces edits in multiple modules with unrelated responsibilities.
- Unit tests require a network, real accounts, or an external system simply because dependencies cannot be substituted.
- Developers must read another component's internal source code to know how to call its public API.
- Tests fail after an internal refactor even though the system's observable behavior did not change.

A single sign alone is not enough to conclude the design is wrong. Trace which assumptions are leaking across the boundary and determine which party genuinely needs to know those assumptions.

## 8. How to improve a tight dependency

Refactoring can proceed in the following sequence:

1. **Identify responsibilities and change points:** locate the business policy that needs protection and the volatile details likely to change, such as email providers, databases, or protocols.
2. **Determine what the caller actually needs:** list the operations, data, and results the caller uses. Remove information that only serves internal implementation.
3. **Define a small, clear contract:** use names in the business language, agree on data types, completion conditions, and error representation.
4. **Move details into an adapter:** let the adapter take responsibility for converting between the application's contract and the external technology's API.
5. **Supply dependencies from the composition root:** use constructor injection or an appropriate DI mechanism to wire concrete objects.
6. **Test each side:** test business rules with fakes; test the adapter against an integration environment or contract; verify dependency rules if needed.
7. **Evaluate change impact:** try changing an implementation detail or substituting a different fake. If the caller remains unchanged, the boundary has reduced knowledge of details.

Refactoring should proceed in small steps. You can preserve current behavior, move dependencies to the constructor first, and only then redesign the contract and move data conversions. Every step should keep the system in a testable state.

## 9. Practices that easily backfire

**Creating an interface for every class:** Abstractions carry a cost in concept count and indirection. Only create boundaries when there is a reason: a detail likely to change, a responsibility needing isolation, an external dependency, or a point requiring substitution in tests. A simple, stable class with a single implementation may not need its own interface.

**Overly generic contracts:** An interface like `IManager` or `IProcessor` does not clearly state its responsibility. Contracts should express the capability the caller needs, such as `ReceiptNotifier` or `OrderRepository`, instead of lumping unrelated tasks into one API.

**Exposing provider data types:** Placing an interface in the middle while still passing raw SDK objects or SDK exceptions across the boundary only creates an illusion of abstraction. The adapter must convert those types into data types and errors controlled by the application.

**Using a service locator or globals to hide dependency creation:** A component may look like it takes no dependencies, yet internally accesses a global container to look up concrete classes. This makes dependencies hard to see and tests difficult to set up. Constructor injection usually reveals an object's requirements more clearly.

**Creating too many intermediate layers:** A meaningless abstraction that merely forwards every call without protecting a contract or isolating change can make code harder to read. Each boundary should have a specific responsibility.

**Misunderstanding loose coupling as having no rules:** Components must still agree on data, behavior, and collaboration timing. A vague contract forces sides to guess each other's intent, increasing change risk rather than reducing it.

## 10. Self-assessment criteria

When reviewing a design, ask yourself:

- Does this component depend on a business need or a technical detail?
- Does it know how to create, configure, or manage the lifecycle of an object it only needs to use?
- Are library-specific data types, errors, or protocols leaking across the boundary?
- Does the contract clearly describe responsibilities, inputs, outputs, and failure conditions?
- Can the adapter be replaced with a fake in tests without editing business code?
- If internal technology changes, which components genuinely need to change?
- Are tests verifying behavior through the contract or depending on internal structure?

A design is loosely coupled when components know just enough to collaborate through stable contracts, while volatile implementation decisions stay inside the boundaries that own them. Then, changes tend to stay concentrated where the changing detail resides; business rules, callers, and their tests are less affected. This provides the foundation for a system that is easy to maintain and evolve over time.
