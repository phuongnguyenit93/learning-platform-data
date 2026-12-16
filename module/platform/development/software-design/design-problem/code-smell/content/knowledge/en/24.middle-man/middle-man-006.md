# Distinguishing Middle Man from Facade, Adapter, Proxy, and Decorator

A system has a **NotificationManager** class with five methods. Each method receives arguments from the caller, invokes a nearly identically named method on **NotificationService**, and returns the result verbatim. When adding a new rule, developers must step through an intermediary layer just to find where the behavior is actually implemented. A reviewer remarks: “This is a **Middle Man**; we should remove this class.”

The suggestion sounds reasonable, yet the codebase also contains **SmsGatewayAdapter**, **AuthorizedSenderProxy**, **MeasuredSenderDecorator**, and **WelcomeNotificationFacade**. Many methods in those four classes also *delegate calls* to another object. Are they also Middle Men, or are they protecting valuable contracts and responsibilities?

The answer does not lie in **method line count**, whether the class name contains **Facade/Proxy**, or how many delegate calls exist. You must check **what would be lost if the intermediary layer were removed**: API simplification, protocol translation, access control, non-invasive behavior augmentation, a compatibility boundary, or merely an unnecessary hop.

This lesson belongs to the **Middle Man** chapter of the Code Smell module. The focus is on distinguishing **Middle Man** from the four patterns **Facade, Adapter, Proxy, and Decorator**; diagnosing via context, tests, dependencies, and maintenance cost; and choosing a safe refactoring instead of deleting every class with one-line methods.

## Learning Objectives

After this lesson, you can:

1. Identify **Middle Man** as a sign that an object forwards too much responsibility without providing commensurate value.
2. Accurately explain the purpose of **Facade**, **Adapter**, **Proxy**, and **Decorator**, even though all of them can use delegation.
3. Evaluate an intermediary class by **contract, semantics, dependencies, timing of effect, and isolated volatility**, not just code length.
4. Distinguish **Remove Middle Man**, **Inline Method**, **Hide Delegate**, **Extract Facade**, **Introduce Adapter**, **Proxy**, and **Decorator** in different situations.
5. Write before–after tests protecting transmitted data, errors, access permissions, side effects, and compatibility when removing an intermediary class.
6. Recognize cases where **keeping a thin delegate** makes sense because public contracts, module boundaries, or integration lifecycles retain value.

## 1. Delegation Is Not a Code Smell

**Delegation** is when one component hands off work to another component instead of implementing it itself. It is a common design technique.

~~~typescript
interface NotificationSender {
  send(request: NotificationRequest): Promise<DeliveryReceipt>;
}

class SenderManager implements NotificationSender {
  constructor(private readonly sender: NotificationSender) {}

  send(request: NotificationRequest): Promise<DeliveryReceipt> {
    return this.sender.send(request);
  }
}
~~~

The method in **SenderManager** merely forwards **the exact same parameters, result, and errors**. This is a Middle Man candidate if the class provides no other needed contract or boundary.

However, from the snippet alone **you cannot yet conclude it must be deleted**. **SenderManager** could be a published SDK API, a compatibility port between two modules with independent lifecycles, or a domain name committed to external consumers. Those values do not necessarily show up inside the method body.

### 1.1. Middle Man Is a Diagnosis of an Intermediary Layer's Value

A class is suspicious when:

- Most of its API forwards **without transformation**.
- It protects no invariants, translates no contracts, and controls neither permissions nor lifecycles.
- It does not make the caller's API **measurably simpler or more stable**.
- Every change to the delegate forces editing the intermediary class and many nominal forwarding tests.
- Readers must trace through the intermediary class to find actual execution, yet the class carries no meaningful concept.
- Callers still have to understand the delegate's details, so the intermediary hides no significant dependency.

**Conversely:** a class with heavy delegation can still be sound design if it **isolates dependencies, protects contracts, or adds real policies**.

### 1.2. Example of a Class Forwarding Multiple Methods

~~~typescript
class CustomerServiceMiddleMan {
  constructor(private readonly customerRepo: CustomerRepository) {}

  findById(id: string) {
    return this.customerRepo.findById(id);
  }

  findByEmail(email: string) {
    return this.customerRepo.findByEmail(email);
  }

  countActive() {
    return this.customerRepo.countActive();
  }
}
~~~

In the example, **CustomerServiceMiddleMan** may merely duplicate the API surface of **CustomerRepository**. If callers are permitted to use the repository port directly within the same boundary and no other obligations exist, removing the intermediary class is worth considering.

Yet if the domain must not depend on the repository, or this is an application-level API for a specific consumer group, **dependency direction** and **public contracts** must be revisited. Do not delete before clarifying them.

## 2. Five Easily Confused Concepts

| Concept | Responsibility question | Signal of practical value | Risk when overused |
| --- | --- | --- | --- |
| **Middle Man** | “What am I adding besides an extra hop?” | Usually no confirmed benefit, or benefit not worth the cost. | Stacked forwarding layers, more edit points, hard to locate logic. |
| **Facade** | “Do I help callers use a **group of subsystems** through a simpler interface?” | Consolidates orchestration, hides ordering or coordination of underlying parts. | Turns into a God Object; bundles unrelated use cases. |
| **Adapter** | “Do I translate **one contract/protocol** into another?” | Translates field names, types, errors, units, or API versions. | Masks semantic mismatches; adapter becomes home to out-of-scope business logic. |
| **Proxy** | “Do I stand in for a real object to **control how or when access happens**?” | Authorization, lazy loading, remote access, contracted caching, protecting the subject. | Hides side effects, stale data, checks permissions at the wrong spot, unneeded complexity. |
| **Decorator** | “Do I keep **the same interface** while adding responsibilities around the call?” | Metrics, tracing, policy-driven retries, auditing, or non-invasive auxiliary handling. | Alters result/error meaning, duplicates side effects, hard-to-trace wrapper stacks. |

What they share is that **a call can be forwarded**. What sets them apart is **the intent and contract enforced at the intermediary layer**. Two patterns can share identical code structure while serving different responsibilities.

### 2.1. A Practical Test

Ask:

> If every call to the intermediary class is replaced by a direct call to the underlying object, is anything lost regarding behavior, contracts, policies, security, versioning, or dependencies?

- **Nothing significant lost, after verifying consumers:** candidate for **Remove Middle Man**.
- **Loss of a simple API over multiple subsystems:** likely a **Facade**.
- **Loss of contract translation between two incompatible APIs:** likely an **Adapter**.
- **Loss of permission control, remote access, or lifecycle control:** likely a **Proxy**.
- **Loss of added behavior while keeping the same interface:** likely a **Decorator**.

This test **is not a formal definition sufficient to decide automatically**. A public API that delegates in one line may still be a contract that must be kept.

## 3. Running Example: Sending a Welcome Notification

To compare consistently, we use a **welcome SMS notification** system. Problem assumptions:

- The application sends a welcome message to a customer by **customerId**.
- **ContactDirectory** looks up the phone number and whether the recipient permits this notification type.
- **WelcomeTemplate** renders the message body.
- **NotificationSender** is an internal, provider-independent messaging port.
- A legacy SMS provider takes fields **recipient/content/dedupKey** and returns **accepted/refId/errorCode**.
- The application must control permission to send notifications and track delivery outcomes.
- **Idempotency key** is passed down to the provider per the assumed contract; passing the key does not by itself guarantee exactly-once delivery.

This is an **illustrative context**, not a specification of a real-world SMS system. A production system must comply with opt-in regulations, quotas, personal data protection, retry policies, and provider confirmations.

### 3.1. Shared Data Types

~~~typescript
type NotificationRequest = Readonly<{
  actorId: string;
  destination: string;
  body: string;
  idempotencyKey: string;
}>;

type DeliveryReceipt = Readonly<{
  providerMessageId: string;
}>;

interface NotificationSender {
  send(request: NotificationRequest): Promise<DeliveryReceipt>;
}

function requireNonBlank(
  value: unknown,
  errorCode: string
): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error(errorCode);
  }
  return value;
}
~~~

**actorId** is the identifier of an actor already authenticated by the system at the appropriate boundary; never trust a client-supplied actorId string. **destination** is assumed to be a normalized recipient number, though the example only checks non-blank at point of use; real applications need validation per provider contract.

A **DeliveryReceipt** represents the reference code returned by the provider upon acceptance. It **does not prove** the message was delivered to the recipient's device. Distinguishing **accepted/sent/delivered/failed** states in a real system is critical.

### 3.2. A Directed Dependency Model

~~~mermaid
flowchart TD
  API["HTTP / Job / UI"] --> FACADE["WelcomeNotificationFacade"]
  FACADE --> CONTACT["ContactDirectory"]
  FACADE --> TEMPLATE["WelcomeTemplate"]
  FACADE --> SENDER["NotificationSender"]
  SENDER --> DECORATOR["MeasuredSenderDecorator"]
  DECORATOR --> PROXY["AuthorizedSenderProxy"]
  PROXY --> ADAPTER["LegacySmsAdapter"]
  ADAPTER --> LEGACY["LegacySmsApi"]
~~~

In this diagram, every layer has **a verifiable reason to exist**: bundling the use case, measuring results, controlling permissions, and translating contracts. A forward-only class can be cleanly removed from the chain without losing any of those responsibilities.

Not every system needs all four patterns. The diagram is a **comparison model**, not a mandatory architecture.

## 4. Middle Man: Forwards Without Adding Value

Consider the class:

~~~typescript
class SenderManager implements NotificationSender {
  constructor(
    private readonly inner: NotificationSender
  ) {}

  send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    return this.inner.send(request);
  }
}
~~~

If this class is used only inside the application, has no separate contract, transforms no data, handles no errors, and protects no module boundary, a caller can use **NotificationSender** directly:

~~~typescript
async function notifyCustomer(
  sender: NotificationSender,
  request: NotificationRequest
): Promise<DeliveryReceipt> {
  return sender.send(request);
}
~~~

This is **removing an unnecessary delegation layer**. When **SenderManager** is removed, **NotificationSender** itself can still remain because it is a **contracted port**; do not infer that “removing Middle Man” means “deleting every interface.”

### 4.1. Signs of Nominal Forwarding

~~~text
Caller
  ↓
SenderManager.send(request)
  ↓
NotificationService.send(request)
  ↓
SmsGateway.send(request)
  ↓
LegacySmsAdapter.send(request)
~~~

In this chain, inspect **each layer**:

- Does SenderManager have an independent contract?
- Does NotificationService orchestrate or just call Gateway?
- Does SmsGateway control permissions, lifecycle, or policies?
- Does LegacySmsAdapter genuinely translate the provider protocol?

You cannot delete all four layers at once based purely on hop count. Some layers may be redundant; some may be **essential boundaries**.

### 4.2. Reasons a One-Line Class May Still Be Worth Keeping

- **Published API** still called by external consumers.
- **Module port** keeping callers from directly importing a dependency in another layer.
- **Version compatibility boundary** separating a stable interface from a changing implementation.
- **Lifecycle/dependency creation** managed by a framework or container even if the method looks simple.
- **Committed extension point** for plugins/SDKs or out-of-repository implementations.
- **Technical access boundary** forcing consumers through a boundary even if the body merely delegates.

These reasons require **evidence**, not merely saying “we might use it later.” Without clear consumers, obligations, or boundaries, keeping a class for an imagined future can be **Premature Generalization**.

## 5. Adapter: Changes the Contract, Not Just the Class Name

An **Adapter** lets callers use an interface that the underlying system **does not provide directly**. It can translate parameter types, field names, units, protocol versions, and errors.

Assume the legacy SMS provider has the API:

~~~typescript
type LegacySmsCommand = Readonly<{
  recipient: string;
  content: string;
  dedupKey: string;
}>;

type LegacySmsReply = Readonly<{
  accepted: boolean;
  refId?: string;
  errorCode?: string;
}>;

interface LegacySmsApi {
  pushSms(command: LegacySmsCommand): Promise<LegacySmsReply>;
}
~~~

The application should not force every use case to manually build **recipient/content/dedupKey** and interpret **accepted/refId**. An adapter implements the internal port:

~~~typescript
class LegacySmsAdapter implements NotificationSender {
  constructor(
    private readonly legacy: LegacySmsApi
  ) {}

  async send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    const destination = requireNonBlank(
      request.destination,
      "INVALID_DESTINATION"
    );

    const body = requireNonBlank(
      request.body,
      "INVALID_MESSAGE_BODY"
    );

    const idempotencyKey = requireNonBlank(
      request.idempotencyKey,
      "INVALID_IDEMPOTENCY_KEY"
    );

    const reply = await this.legacy.pushSms({
      recipient: destination,
      content: body,
      dedupKey: idempotencyKey
    });

    if (reply.accepted !== true) {
      const reason =
        typeof reply.errorCode === "string" &&
        reply.errorCode.trim() !== ""
          ? reply.errorCode
          : "UNKNOWN";

      throw new Error("SMS_PROVIDER_REJECTED:" + reason);
    }

    const refId = requireNonBlank(
      reply.refId,
      "INVALID_PROVIDER_RECEIPT"
    );

    return Object.freeze({
      providerMessageId: refId
    });
  }
}
~~~

**LegacySmsAdapter** is not a Middle Man just because it ultimately calls **pushSms**. It performs meaningful work:

1. Isolates consumers from **the provider's proprietary contract**.
2. Translates **NotificationRequest** into **LegacySmsCommand**.
3. Converts replies **accepted/errorCode/refId** into application-meaningful errors or **DeliveryReceipt**.
4. Validates required fields at the integration boundary.
5. When the provider changes APIs, internal callers can keep using **NotificationSender**.

### 5.1. An Adapter Can Be Just One Line Long

If two APIs have nearly identical shapes, an adapter may contain only a single call. Yet if it **protects a public contract version**, allows swapping providers, or prevents the domain layer from importing a concrete SDK, its value can still be real.

Example:

~~~typescript
class SmsAdapterWithMatchingSignature
  implements NotificationSender {
  constructor(private readonly sdk: NotificationSender) {}

  send(request: NotificationRequest) {
    return this.sdk.send(request);
  }
}
~~~

In this snippet, the adapter **shows no transformation yet**; to justify it, you must verify module/SDK boundaries and the protected contract. **Putting Adapter in the class name does not make it a useful adapter.**

### 5.2. Do Not Mask Semantic Mismatches in an Adapter

If the provider returning **accepted: true** means *request accepted for processing*, do not translate it to **DELIVERED** and tell the user the message arrived. If the provider uses different monetary units, timestamps, or status codes, conversions must follow **confirmed specifications** and have boundary tests.

An adapter should not silently use a fake default to turn a reply missing **refId** into a success. In the example, it rejects a reply without a reference ID.

### 5.3. Where Does an Adapter Belong?

- Boundary with **provider APIs** or legacy libraries.
- Translating **DTOs**, field names, error codes, and units.
- Hiding partner **V1/V2** version changes.
- Implementing an internal port via a different interface.

If the logic is “can the customer receive marketing SMS?”, that is **business policy/consent**, not mere protocol translation. Place it in the proper owner, rather than stuffing it into an adapter by default.

## 6. Proxy: Stands In for the Real Object to Control Access

A **Proxy** usually provides **the same interface** as the real object, while controlling **whether, when, or how** requests reach it. A proxy can check permissions, defer instantiating expensive objects, control remote access, or apply contracted caching.

In the example, the system must reject actors not permitted to send notifications to a recipient.

~~~typescript
interface NotificationPermission {
  canSend(
    actorId: string,
    destination: string
  ): Promise<boolean>;
}

class AuthorizedSenderProxy implements NotificationSender {
  constructor(
    private readonly inner: NotificationSender,
    private readonly permission: NotificationPermission
  ) {}

  async send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    const allowed = await this.permission.canSend(
      request.actorId,
      request.destination
    );

    if (!allowed) {
      throw new Error("NOTIFICATION_FORBIDDEN");
    }

    return this.inner.send(request);
  }
}
~~~

This proxy is responsible for **blocking the call before the SMS-sending side effect occurs**. Removing it without equivalent controls at an authoritative boundary lets callers bypass the notification policy.

### 6.1. Why Is This Not a Middle Man?

- It enforces an **observable access policy**.
- It has a **rejection branch** shielding the real object from invalid calls.
- It preserves **the same interface** so callers use it like any NotificationSender.
- Inner can be swapped for a new implementation while keeping the protective layer.

**Important security note:** a client-supplied **actorId** does not prove identity. Application boundaries must authenticate sessions/tokens and supply a trusted actor. If direct call paths to **inner** exist, ensure they do not create permission-check bypasses. Where authorization sits must match the threat model and have appropriate integration tests.

### 6.2. Common Types of Proxies

| Proxy type | Purpose | Example of evidence it has value |
| --- | --- | --- |
| **Protection Proxy** | Controls permission to call the real object. | Callers are denied before side effects execute. |
| **Virtual/Lazy Proxy** | Creates/loads expensive objects only when needed. | Significant initialization cost and many paths never use the object. |
| **Remote Proxy** | Represents calls to an object or service elsewhere. | Callers need a stable contract hiding connection/serialization details. |
| **Caching Proxy** | Returns cached results while still valid. | Clear freshness/invalidation policy and measured benefit exist. |

A class making network calls can be both a **Remote Proxy** and exhibit **Adapter** traits if it also translates protocols. Pattern labels describe **roles**, not mutually exclusive taxonomies.

### 6.3. Risks of Proxy

- **Caching Proxy** can serve stale data without invalidation.
- **Retry Proxy** can trigger side effects multiple times if operations are non-idempotent.
- **Authorization Proxy** can be bypassed if direct references to the subject are still handed out.
- **Remote Proxy** can mask latency, network errors, and timeouts, making callers think it is a local function.
- **Lazy Proxy** can defer initialization failures until the first call.

Thus Proxy is valuable, yet **not exempt from testing and side-effect contract design**.

## 7. Decorator: Preserves Interface, Adds Surrounding Behavior

A **Decorator** lets you add behavior **before, after, or around** calls to another object, typically by implementing the same interface. A decorator does not need to know deep internals of the wrapped object.

For instance, the application wants to count successful and failed sends without making **LegacySmsAdapter** depend on the metrics system.

~~~typescript
type SendOutcome = "success" | "failure";

type SendMetric = Readonly<{
  outcome: SendOutcome;
  durationMs: number;
}>;

interface NotificationMetrics {
  record(metric: SendMetric): void;
}

class MeasuredSenderDecorator implements NotificationSender {
  constructor(
    private readonly inner: NotificationSender,
    private readonly metrics: NotificationMetrics,
    private readonly nowMs: () => number
  ) {}

  async send(
    request: NotificationRequest
  ): Promise<DeliveryReceipt> {
    const started = this.nowMs();
    let succeeded = false;

    try {
      const receipt = await this.inner.send(request);
      succeeded = true;
      return receipt;
    } finally {
      const durationMs = Math.max(
        0,
        this.nowMs() - started
      );

      // In the example, metrics are best-effort and must
      // not alter the send outcome.
      try {
        this.metrics.record({
          outcome: succeeded ? "success" : "failure",
          durationMs
        });
      } catch {
        // Do not alter the result or error from inner.
      }
    }
  }
}
~~~

The decorator keeps **NotificationSender.send** intact. It does not translate protocols or pick recipients. Its value lies in **consistently attached telemetry**, decoupled from adapters and use cases.

### 7.1. Why Is a Wrapping Decorator Not a Middle Man?

Try removing **MeasuredSenderDecorator** in an experiment:

- Sending SMS may still succeed.
- Yet the system loses **observability metrics on send outcomes/durations** relied upon by product/operations.

If metrics are a confirmed real requirement, the class has a clear responsibility. If nobody uses the metrics, the sink is always a no-op, and there is no observability commitment, the decorator could also be considered a candidate for removal. **A named pattern does not guarantee eternal value.**

### 7.2. Why Must Metrics Code Be Written Carefully?

In the example, **metrics** are **best-effort**: a metric-recording error must not report an already-succeeded send call as failed. If the metric were a **transactionally mandatory audit**, swallowing errors would be inappropriate; a different contract—such as an outbox or durable transaction—would be needed.

Decorators must also avoid logging **destination, body, or tokens** into metrics unless needed and properly PII-protected. The example records only **outcome/durationMs**.

**Here, “success” means the send promise returned a receipt**, not necessarily that the message was delivered. Do not use that label to assert final delivery.

### 7.3. Where Does Decorator Differ from Proxy?

Both patterns can look very similar in code:

~~~text
Caller → Wrapper (same interface) → Subject
~~~

They are usually distinguished by **primary responsibility**:

- **Proxy**: controls **access, representation, lifecycle, or location** of the subject.
- **Decorator**: **augments behavior/qualities** around the subject's work while keeping the same interface.

This is a distinction of **design intent**, not an absolute syntactic test. A **caching decorator** and **caching proxy** may be the exact same structure under two interpretations. Describe **the concrete contract** rather than arguing over pattern names once the design is clear.

## 8. Facade: One Simple Entryway for Multiple Subsystems

A **Facade** provides a **convenient, higher-abstraction interface** for one or more underlying subsystems. It can hide operation ordering, use-case-level input transformations, and component coordination.

In the example, callers just want to **send a greeting to a customerId**, without manually:

1. Looking up the phone number.
2. Checking consent for welcome notifications.
3. Rendering the message template.
4. Building a request with an idempotency key.
5. Calling NotificationSender and receiving a receipt.

### 8.1. Use Case Ports

~~~typescript
type CustomerContact = Readonly<{
  destination: string;
  allowsWelcomeMessage: boolean;
}>;

interface ContactDirectory {
  findByCustomerId(
    customerId: string
  ): Promise<CustomerContact | null>;
}

interface WelcomeTemplate {
  render(customerId: string): string;
}

type WelcomeCommand = Readonly<{
  actorId: string;
  customerId: string;
  idempotencyKey: string;
}>;
~~~

**allowsWelcomeMessage** is an illustrative attribute for consent status for this notification type. In a real system, consent can change over time, the data source must be authoritative, and a single in-memory check may not protect the entire transaction window.

### 8.2. Facade Orchestrates, Rather Than Calling the SDK Directly

~~~typescript
class WelcomeNotificationFacade {
  constructor(
    private readonly contacts: ContactDirectory,
    private readonly template: WelcomeTemplate,
    private readonly sender: NotificationSender
  ) {}

  async sendWelcome(
    command: WelcomeCommand
  ): Promise<DeliveryReceipt> {
    const actorId = requireNonBlank(
      command.actorId,
      "INVALID_ACTOR_ID"
    );

    const customerId = requireNonBlank(
      command.customerId,
      "INVALID_CUSTOMER_ID"
    );

    const key = requireNonBlank(
      command.idempotencyKey,
      "INVALID_IDEMPOTENCY_KEY"
    );

    const contact = await this.contacts.findByCustomerId(
      customerId
    );

    if (contact === null) {
      throw new Error("CONTACT_NOT_FOUND");
    }

    if (!contact.allowsWelcomeMessage) {
      throw new Error("CONTACT_OPTED_OUT");
    }

    const destination = requireNonBlank(
      contact.destination,
      "INVALID_DESTINATION"
    );

    const body = requireNonBlank(
      this.template.render(customerId),
      "INVALID_MESSAGE_BODY"
    );

    return this.sender.send({
      actorId,
      destination,
      body,
      idempotencyKey: key
    });
  }
}
~~~

Callers now simply use:

~~~typescript
const receipt = await facade.sendWelcome({
  actorId: "USER-1",
  customerId: "CUSTOMER-42",
  idempotencyKey: "WELCOME-CUSTOMER-42-V1"
});
~~~

**The Facade has value because it hides coordination across multiple subsystems**, enforces check ordering before sending, and publishes a meaningful operation. It does not merely duplicate the **sender.send** signature.

### 8.3. Facade and Application Service Can Overlap

A **WelcomeNotificationFacade** orchestrating a use case can also be called an **application service** or **use-case service** depending on architecture. The **Facade** pattern emphasizes a **simplified interface over subsystems**; application service emphasizes **orchestrating an application operation**. The two descriptions are not mutually exclusive.

What must be kept is **responsibility boundaries**: domain policies have owners, provider adapters manage protocols, proxies manage permissions, decorators manage telemetry, and the facade orchestrates calls. Do not force the Facade to handle every notification channel, every template, every permission, and every provider in one oversized class.

### 8.4. A Thin Facade May Still Be Worth Keeping

If a Facade reduces to a single call after system simplification, it can still protect a **simple public API** or published use-case contract. Yet verify consumers, boundaries, and change benefits. Do not keep it forever solely because it once coordinated multiple subsystems.

### 8.5. A Facade Is Not a Generic Manager

An **EverythingFacade** containing order placement, tax calculation, invoicing, SMS sending, user creation, and report queries risks becoming a **Large Class**. A Facade should simplify **a well-bounded group of capabilities**, not become a dumping ground for homeless methods.

## 9. When Patterns Are Composed into One Flow

A sender can be configured in the application:

~~~typescript
const adapter: NotificationSender =
  new LegacySmsAdapter(legacySmsApi);

const protectedSender: NotificationSender =
  new AuthorizedSenderProxy(adapter, permission);

const measuredSender: NotificationSender =
  new MeasuredSenderDecorator(
    protectedSender,
    metrics,
    clockNowMs
  );

const facade = new WelcomeNotificationFacade(
  contacts,
  template,
  measuredSender
);
~~~

The values **legacySmsApi**, **permission**, **metrics**, **clockNowMs**, **contacts**, and **template** are dependencies supplied from the composition root; they are not declared inside the illustrative snippet. The **composition root** is allowed to know concrete implementations to wire the system, while callers of the Facade do not need to know them.

### 9.1. Success Flow

~~~mermaid
sequenceDiagram
  participant Client as Caller
  participant Facade as WelcomeFacade
  participant Contacts as ContactDirectory
  participant Meter as Decorator
  participant Guard as Proxy
  participant Adapt as Adapter
  participant Provider as Legacy SMS

  Client->>Facade: sendWelcome(command)
  Facade->>Contacts: findByCustomerId
  Contacts-->>Facade: destination + consent
  Note over Facade: Render template, validate input
  Facade->>Meter: send(request)
  Meter->>Guard: send(request)
  Guard->>Guard: canSend(actor,destination)
  Guard->>Adapt: send(request)
  Adapt->>Provider: pushSms(mapped command)
  Provider-->>Adapt: accepted + refId
  Adapt-->>Guard: DeliveryReceipt
  Guard-->>Meter: DeliveryReceipt
  Meter->>Meter: record success metric
  Meter-->>Facade: DeliveryReceipt
  Facade-->>Client: DeliveryReceipt
~~~

Each layer has an observable condition. Removing one layer risks losing **protocol translation**, **permission control**, **telemetry**, or **use-case simplification**. Meanwhile, a forward-only **SenderManager** can be removed from the chain without losing any of those responsibilities.

### 9.2. Wrapper Order Matters

These two configurations are not necessarily equivalent:

~~~text
A: MeasuredDecorator → AuthorizedProxy → Adapter
B: AuthorizedProxy → MeasuredDecorator → Adapter
~~~

In **A**, the decorator measures calls denied by the permission proxy too; in **B**, the decorator sees only requests that passed authorization. If metrics serve to audit denied request counts, A may fit better. If you only want provider latency after authorization, B may fit better.

**Wrapper order is a contract decision**, not just a refactoring detail. Tests should specify permitted, denied, and provider-failure cases.

### 9.3. Do Not Assume “More Patterns = Better Architecture”

A system sending only internal notifications may not need a separate proxy, separate decorator, and separate facade. If authorization is already reliably enforced in the use case, adding a proxy can duplicate responsibilities without increasing safety. If there is no metrics requirement, a decorator brings no benefit.

Add only layers that correspond to **confirmed risks needing control** or **contracts needing protection**.

## 10. Distinguishing by the Volatility Each Class Isolates

A very useful criterion is asking **which changes stay contained within a single component**.

| Change | Class that should carry primary responsibility | Classes that should not need edits solely for that change |
| --- | --- | --- |
| Provider renames **recipient → phoneNumber**. | **Adapter** | Facade, permission policy, callers of NotificationSender. |
| Provider changes meaning of **TEMP_UNAVAILABLE** error. | **Adapter**, alongside internal error contract. | Template, contact lookup. |
| Rules change for which actors may send. | **Proxy/Authorization Policy** at authoritative boundary. | SMS protocol adapter. |
| Need send latency statistics. | **Decorator** or appropriate instrumentation boundary. | Business template, provider DTO. |
| Welcome flow adds consent check. | **Facade/use case** or owned consent policy. | LegacySmsAdapter, unless provider protocol demands new field. |
| Ways to invoke multiple subsystems for welcome change. | **Facade/use case** | High-level callers only invoking sendWelcome. |
| Only renaming a delegate method with no added semantics. | May require editing an unnecessary **Middle Man**. | Removing redundant layer eliminates an edit point. |

The goal is **reducing propagation of changes lacking business reasons**, not forcing every change to touch only one file. Real contract changes legitimately touch multiple layers; that alone is not Shotgun Surgery.

## 11. Five Classes Share the Same Method, Yet Their Tests Differ

A **send** method can look quite similar across multiple classes. To distinguish responsibilities, write **tests protecting what makes each one different**.

| Class | Meaningful test |
| --- | --- |
| **SenderManager** suspected of Middle Man | If removed, request/receipt/errors/side effects stay identical and no committed contract or boundary is lost. |
| **LegacySmsAdapter** | Correctly maps recipient/content/dedupKey; translates provider errors; refuses success when refId is missing. |
| **AuthorizedSenderProxy** | When denied, **inner is not called**; when permitted, calls exactly once. |
| **MeasuredSenderDecorator** | Records accurate success/failure metrics without altering request/receipt/errors and without leaking PII. |
| **WelcomeNotificationFacade** | Looks up contact, checks consent, renders template, sends once, rejects invalid inputs before side effects. |

A test that merely says “mock verify method B was called” is rarely enough to prove an intermediary layer **is useful**. You must test **the contract owned by that layer**.

## 12. Testing the Adapter: Translating Both Success and Failure

### 12.1. Mapping from Internal Port to Provider

~~~typescript
it("maps notification request to legacy SMS contract", async () => {
  const captured: LegacySmsCommand[] = [];

  const legacy: LegacySmsApi = {
    pushSms: async command => {
      captured.push(command);
      return {
        accepted: true,
        refId: "PROVIDER-101"
      };
    }
  };

  const adapter = new LegacySmsAdapter(legacy);

  const receipt = await adapter.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Welcome",
    idempotencyKey: "KEY-101"
  });

  expect(captured).toEqual([{
    recipient: "TEST-RECIPIENT",
    content: "Welcome",
    dedupKey: "KEY-101"
  }]);

  expect(receipt).toEqual({
    providerMessageId: "PROVIDER-101"
  });
});
~~~

**TEST-RECIPIENT** is dummy data solely for unit tests, not a valid SMS address for real sending. What needs protecting is **exact mapping**, not a specific provider's formatting.

### 12.2. Do Not Normalize Provider Failures into Success

~~~typescript
it("translates provider rejection into application error", async () => {
  const legacy: LegacySmsApi = {
    pushSms: async () => ({
      accepted: false,
      errorCode: "RATE_LIMITED"
    })
  };

  const adapter = new LegacySmsAdapter(legacy);

  await expect(adapter.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-102"
  })).rejects.toThrow(
    "SMS_PROVIDER_REJECTED:RATE_LIMITED"
  );
});

it("rejects a successful reply without a reference", async () => {
  const legacy: LegacySmsApi = {
    pushSms: async () => ({
      accepted: true
    })
  };

  const adapter = new LegacySmsAdapter(legacy);

  await expect(adapter.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-103"
  })).rejects.toThrow("INVALID_PROVIDER_RECEIPT");
});
~~~

These tests prove a **meaningful contract translation**. Looking only at one call to pushSms would miss the responsibility for handling replies and errors.

## 13. Testing the Proxy: Rejecting Before Any Side Effect

~~~typescript
it("blocks unauthorized sending without calling inner", async () => {
  const calls: NotificationRequest[] = [];

  const inner: NotificationSender = {
    send: async request => {
      calls.push(request);
      return { providerMessageId: "UNEXPECTED" };
    }
  };

  const permission: NotificationPermission = {
    canSend: async () => false
  };

  const proxy = new AuthorizedSenderProxy(
    inner,
    permission
  );

  await expect(proxy.send({
    actorId: "USER-NO-ACCESS",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-201"
  })).rejects.toThrow("NOTIFICATION_FORBIDDEN");

  expect(calls).toEqual([]);
});
~~~

Another test must verify that with **allowed=true**, the proxy forwards the exact request and returns inner's receipt without modifying contents outside the contract. In a real system, check authorization across all call paths and TOCTOU scenarios (permissions changing between check and side effect) if applicable.

### 13.1. Why Are Proxy-Specific Tests Important?

If you remove the proxy and let callers invoke the adapter directly, successful-send tests may **still pass**. Only rejection-path tests verify the responsibility the proxy protects.

### 13.2. Do Not Automatically Treat Every Proxy as Security-Complete

A proxy works within a properly provisioned dependency chain. If the codebase still has a path obtaining **LegacySmsAdapter** directly without permission checks, the proxy does not guard that path. Inspect the composition root, instantiation permissions, and server-side policies—not just wrapper unit tests.

## 14. Testing the Decorator: Adding Observability Without Altering the Send Contract

~~~typescript
it("records a success metric and preserves the receipt", async () => {
  const recorded: SendMetric[] = [];

  const inner: NotificationSender = {
    send: async () => ({
      providerMessageId: "PROVIDER-301"
    })
  };

  const metrics: NotificationMetrics = {
    record: metric => {
      recorded.push(metric);
    }
  };

  const timestamps = [100, 118];
  const clock = () => timestamps.shift() ?? 118;

  const decorated = new MeasuredSenderDecorator(
    inner,
    metrics,
    clock
  );

  const result = await decorated.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-301"
  });

  expect(result).toEqual({
    providerMessageId: "PROVIDER-301"
  });

  expect(recorded).toEqual([{
    outcome: "success",
    durationMs: 18
  }]);
});
~~~

### 14.1. Failure Paths Must Also Preserve the Original Error

~~~typescript
it("records failure without replacing the original error", async () => {
  const original = new Error("PROVIDER_TIMEOUT");
  const recorded: SendMetric[] = [];

  const inner: NotificationSender = {
    send: async () => {
      throw original;
    }
  };

  const decorator = new MeasuredSenderDecorator(
    inner,
    { record: metric => recorded.push(metric) },
    () => 100
  );

  await expect(decorator.send({
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-302"
  })).rejects.toBe(original);

  expect(recorded).toEqual([{
    outcome: "failure",
    durationMs: 0
  }]);
});
~~~

If **metrics.record** can fail, also test that measurement errors do not alter the send outcome under the chosen **best-effort** policy. If business requirements demand **durable auditing**, pick a different mechanism and do not apply error-swallowing to audits.

## 15. Testing the Facade: Preserving Use-Case Simplification

A Facade test should verify **meaningful sequencing** and **not sending without consent**, rather than re-testing all underlying adapter/proxy/decorator implementations.

~~~typescript
it("looks up contact, renders, then sends welcome", async () => {
  const events: string[] = [];

  const contacts: ContactDirectory = {
    findByCustomerId: async id => {
      events.push("lookup:" + id);
      return {
        destination: "TEST-RECIPIENT",
        allowsWelcomeMessage: true
      };
    }
  };

  const template: WelcomeTemplate = {
    render: id => {
      events.push("render:" + id);
      return "Hello " + id;
    }
  };

  const sender: NotificationSender = {
    send: async request => {
      events.push("send:" + request.destination);
      return { providerMessageId: "PROVIDER-401" };
    }
  };

  const facade = new WelcomeNotificationFacade(
    contacts,
    template,
    sender
  );

  const result = await facade.sendWelcome({
    actorId: "USER-1",
    customerId: "CUSTOMER-1",
    idempotencyKey: "KEY-401"
  });

  expect(result.providerMessageId).toBe("PROVIDER-401");
  expect(events).toEqual([
    "lookup:CUSTOMER-1",
    "render:CUSTOMER-1",
    "send:TEST-RECIPIENT"
  ]);
});
~~~

### 15.1. Do Not Send When Opted Out

~~~typescript
it("does not send when contact opted out", async () => {
  let sent = 0;

  const contacts: ContactDirectory = {
    findByCustomerId: async () => ({
      destination: "TEST-RECIPIENT",
      allowsWelcomeMessage: false
    })
  };

  const template: WelcomeTemplate = {
    render: () => "Welcome"
  };

  const sender: NotificationSender = {
    send: async () => {
      sent += 1;
      return { providerMessageId: "UNEXPECTED" };
    }
  };

  const facade = new WelcomeNotificationFacade(
    contacts,
    template,
    sender
  );

  await expect(facade.sendWelcome({
    actorId: "USER-1",
    customerId: "CUSTOMER-1",
    idempotencyKey: "KEY-402"
  })).rejects.toThrow("CONTACT_OPTED_OUT");

  expect(sent).toBe(0);
});
~~~

These tests prove **the Facade holds application responsibility**: if contact is missing or recipient disallows, do not send; a valid request passes through steps in a meaningful order.

**Limitation:** this test does not prove consent was updated atomically with a send operation in a distributed system. Time consistency, retries, and auditing must be specified at the integration layer per real policy.

## 16. Testing Remove Middle Man: Preserving Behavior and Contracts

Suppose **SenderManager** is an internal class with no compatibility obligations or separate boundary. A migration can replace:

~~~typescript
const senderBefore: NotificationSender =
  new SenderManager(realSender);

const senderAfter: NotificationSender = realSender;
~~~

The exact same contract test suite must apply to both configurations.

### 16.1. What Should Be Cross-Checked

| Contract | Before | After | Must match? |
| --- | --- | --- | --- |
| Request passed to provider | Original NotificationRequest | Identical content | Yes |
| Receipt on success | providerMessageId | Identical value | Yes |
| Provider errors | Rejects with matching error | Preserved per contract | Yes |
| Side-effect count | One call to sender | One call to sender | Yes |
| Permission control | Proxy in chain when needed | Proxy still in chain | Yes |
| Metrics | Decorator still active | Decorator still active | Yes |
| Public API | If external callers exist | Must handle compatibility | Needs plan |

If while removing **SenderManager**, a developer accidentally replaces **protectedSender** with **adapter** directly, the authorization test suite must fail. Removing a redundant class **must not simultaneously remove a protective class**.

### 16.2. Verifying Removal of a Forwarding Call

~~~typescript
it("keeps the delegated sender contract", async () => {
  const calls: NotificationRequest[] = [];

  const realSender: NotificationSender = {
    send: async request => {
      calls.push(request);
      return { providerMessageId: "PROVIDER-501" };
    }
  };

  const request: NotificationRequest = {
    actorId: "USER-1",
    destination: "TEST-RECIPIENT",
    body: "Test",
    idempotencyKey: "KEY-501"
  };

  const withMiddleMan = new SenderManager(realSender);
  const oldResult = await withMiddleMan.send(request);
  const newResult = await realSender.send(request);

  expect(oldResult).toEqual({
    providerMessageId: "PROVIDER-501"
  });

  expect(newResult).toEqual(oldResult);
  expect(calls).toEqual([request, request]);
});
~~~

This test calls the same sender **twice** to compare results within unit test scope, which does not mean you should send the same real message twice in a production system. When testing against a real provider, do not compare by sending two SMS messages; use fakes, contracted staging, or safe characterization tests. **An idempotency key does not by itself guarantee** two real-world calls will be deduplicated.

Tests are only part of the decision: before deleting the class, verify **callers, public contracts, dependency injection configuration, and version boundaries**.

## 17. Tricky Cases: Pattern Names Can Overlap

### 17.1. Adapter and Facade

A Facade may **translate some data** for caller convenience; an Adapter may also provide a convenient API. To distinguish their focus:

- **Adapter:** specifically **a mismatch between two contracts**; when the provider changes fields, the adapter changes.
- **Facade:** specifically **complexity in coordinating subsystems**; when the workflow changes, the Facade changes.

One class can carry both responsibilities if scope is small, though as it grows consider splitting to reduce reasons to change.

### 17.2. Proxy and Decorator

Both can implement the same interface, hold a reference to **inner**, and execute behavior before/after delegation.

- Authorization/lazy/remote are commonly described as **Proxy**.
- Metrics/tracing/behavior augmentation are commonly described as **Decorator**.

A **caching** wrapper could be named after either pattern depending on whether it is viewed as controlling access to a subject or adding capability to it. What matters more is **testing freshness, invalidation, and cache contracts**.

### 17.3. Facade and Middle Man

A Facade often has some very thin delegating methods, especially after subsystems have been simplified. Do not conclude a Facade became a Middle Man merely because **one method** returns a result directly.

Ask: do consumers depend on the **stable Facade API**? Does the class hide call paths and needed coordination decisions? If those values are gone and it is merely an internal pass-through class, it may have become a Middle Man over time.

### 17.4. Proxy, Adapter, and Decorator Can Coexist

A **remote API** may need an Adapter to translate protocols, a Proxy to control access or lazy connections, and a Decorator to measure latency. Deleting layers just for “too many wrappers” can break different contracts. Yet if multiple layers perform **the exact same permission check** redundantly, identify the authoritative boundary and drop redundant mechanisms if safe.

### 17.5. Patterns Are Not Quality Certificates

A class named **PaymentFacade** that merely calls one service without added value still warrants review. A class named **NotificationProxy** that checks no permissions, manages no access, and hides neither remote calls nor caching may just be a Middle Man.

**Diagnosis beats design labels.**

## 18. When Does a Thin Class Still Protect an Important Contract?

A **stable port** may have only one production implementation. That does not automatically make it a Middle Man.

### 18.1. Module Boundaries with Different Rates of Change

The application uses **NotificationSender**, while provider integrations might change quarterly. The port is useful because use cases do not have to import provider SDKs. **LegacySmsAdapter** is useful because mapping changes independently.

Do not delete **NotificationSender** and make the Facade import **LegacySmsApi** directly just to reduce one interface; doing so introduces reverse coupling into the application.

### 18.2. Public APIs and Versioning

An SDK publishing **notifications.sendWelcome(...)** might make a single internal call. If external consumers still use it, that is a **committed contract**. Simplification requires considering versioning, deprecation, and a migration roadmap.

“Find Usages = 0” in one repository does not prove no other consumers exist; code may be invoked by partners, plugins, configs, or external scripts.

### 18.3. Security or Audit Boundaries

A Proxy might contain just a single check statement before delegating. Few lines do not shrink the risk of dropping the check. If it is a mandatory permission boundary, it may only be removed once replacement controls **proven equivalent** exist across every access path.

Similarly, mandatory auditing must not be treated as optional telemetry to delete just because the method body looks simple.

### 18.4. Composition Root and Dependency Injection

A wrapper class may be used by a container to manage **scope/lifecycle**. For instance, a lazy proxy creates a connection on first use. Removing it could instantiate the object too early or give it the wrong scope.

You must read dependency injection configuration **within the permitted scope of the real task** during code review, rather than judging solely from one class's source.

## 19. Consequences of Overzealously Deleting Middle Man

### 19.1. Exposing Subsystems to Callers

With the Facade deleted, callers must manually look up contacts, render templates, check consent, and invoke the sender. That can create new **Feature Envy** or **Duplicate Code**, even though class count dropped.

### 19.2. Making the Domain Layer Depend on External SDKs

Deleting the Adapter causes use cases to receive **accepted/refId** responses and translate provider error codes themselves. From one clean boundary, integration details leak across many places.

### 19.3. Dropping Access Control

Deleting the Proxy lets callers invoke the subject directly. Unit tests covering only the happy path remain green, while permission denials break.

### 19.4. Losing Operational Visibility

Deleting the Decorator removes metrics used to monitor provider quality or troubleshoot incidents. Core features keep running, so the gap may stay hidden until an incident occurs.

### 19.5. Breaking Public APIs

Older callers still import the Facade or Manager name and fail to compile after deletion. Even if internal code builds, external consumers can break. Evidence of support scope is required.

### 19.6. Creating Circular or Reversed Dependencies

If an intermediary holding a boundary is removed, the application module may import the adapter module directly, while the adapter imports the domain. Cycles may not arise in every case, yet **dependency direction** must be checked.

### 19.7. Silently Altering Error/Retry Behavior

A wrapper may translate **provider timeouts** into application error codes, add idempotency keys, or control retries. Removing it and calling directly can alter **errors, execution counts, timeouts, and side effects**. Inspect all decorator/proxy compositions before deleting.

## 20. Consequences of Keeping a Redundant Middle Man Too Long

Conversely, keeping too many valueless layers causes problems too.

- **Hard to trace:** getting from use case to actual behavior passes through multiple wrappers sharing similar names.
- **Propagating changes:** changing a signature forces updates across multiple forward-only classes.
- **Duplicate tests:** dozens of tests asserting “A calls B” protect no real policy.
- **Excess DI bindings:** adds configuration and startup failure modes without adding value.
- **Hides real ownership:** generic names like **Manager/Service/Facade** obscure which class runs the logic.
- **Blocks callers from using the right interface:** a wrapper forces callers through a bloated API when they only need a small port.
- **Cognitive cost:** reviewers must triage many abstractions before finding the real contract.

However, do not assume deleting wrappers always brings noticeable performance gains. The cost of an in-process call is usually negligible compared to network or database I/O. **The primary benefit of Remove Middle Man is usually lower coupling and maintenance cost**, not claiming latency gains without measuring.

## 21. Metrics to Use as Diagnostic Signals

| Signal | How to use it | Limitations |
| --- | --- | --- |
| **Ratio of delegate-only methods** | Suggests a class may hold little responsibility. | Valid Proxies/Decorators/Adapters also delegate. |
| **Hops from caller to real implementation** | Suggests code-comprehension cost. | Legitimate boundaries still add hops. |
| **Edit points when signature changes** | Detects pass-through layers causing churn. | Real public contract changes legitimately touch multiple spots. |
| **Tested independent behaviors** | Shows whether the layer holds its own contract. | An authorization check may be only a few lines yet critically important. |
| **Consumers outside module/repository** | Helps assess compatibility. | Static reference searches miss some plugins and external clients. |
| **Infrastructure dependencies exposed upon deletion** | Assesses whether boundary is still needed. | Adding a port can raise file count while lowering coupling. |
| **Ratio of mocks solely passing through wrappers** | May indicate tests overly coupled to structure. | Some contract tests genuinely need mocks. |
| **Operational bugs from wrapper order** | Surfaces misconfiguration or duplicate side effects. | Lack of incidents does not prove zero risk. |

Do not set a blanket threshold like “more than 70% delegation must be deleted.” Examine **why it exists, what obligations it carries, and the impact of removing it**.

### 21.1. Example Evaluation Sheet for a Forwarding Class

| Question | Desired evidence |
| --- | --- |
| Does the class have a **public contract**? | API docs, consumers, versions, and deprecation schedule. |
| Does it transform data/contracts? | Mapping tests, error codes, type/unit conversions. |
| Does it control access or lifecycle? | Policy tests, denied paths, initialization plan. |
| Does it add useful behavior? | Metrics/tracing/audit tests and consumers of the output. |
| Does it hide multiple subsystems? | Callers do not orchestrate steps themselves; use-case tests. |
| When deleted, which dependencies leak? | Before–after import/port diagram. |
| Can it be removed while preserving behavior? | Characterization + contract tests + migration. |

If no value is found after reasonable investigation and the class merely forwards, proposing Remove Middle Man is well-founded.

## 22. Workflow for Refactoring an Intermediary Layer

### Step 1 — Identify the Suspected Middle Man Class

Record which class, which methods, and which callers. Do not target an entire wrapper stack solely because the class names sound alike.

### Step 2 — List Real Responsibilities and Contracts

Look for mapping, validation, authorization, metrics, caching, transactions, policies, compatibility, or lifecycle. Are any responsibilities visible only in runtime config? Identify their owners.

### Step 3 — Draw Dependency Paths and Side-Effect Locations

Diagram from caller to implementation. Mark where network calls, SMS sending, DB writes, metrics, and permission checks happen. Never delete a class before knowing **who protects those side effects**.

### Step 4 — Verify Consumers and Compatibility Scope

Check direct callers, dependency injection, configs, plugins, public APIs, and external clients. For libraries/SDKs, do not assume zero source references means zero consumers.

### Step 5 — Record Behavior Before Changing

Ensure tests cover request/receipt/errors, denied permission paths, metrics, and facade orchestration. If old behavior violates specification, classify **bug fixing** separately instead of treating everything as behavior-preserving refactoring.

### Step 6 — Choose the Smallest Operation

- **Inline Method / Remove Middle Man:** when there is genuinely no independent responsibility.
- **Keep or streamline Facade:** when hiding multiple subsystems or protecting a public use case.
- **Keep Adapter:** when contract mismatch or integration boundary exists.
- **Keep Proxy:** when access, lazy, remote, or cache control has value.
- **Keep Decorator:** when added behavior is used and has a clear contract.

### Step 7 — Migrate Callers Along Boundaries

If removing SenderManager, inject NotificationSender in the right place rather than pointing every caller to LegacySmsApi. Ensure **Proxy/Decorator remain in the chain** if they protect behavior.

### Step 8 — Check Imports and Dependency Injection

Update constructors, composition roots, type references, and test setups within scope. Verify no dependency cycles arise, infrastructure does not leak into the domain, and key policies are not bypassed.

### Step 9 — Run the Test Net and Evaluate Side Effects

Include unit tests for each pattern's contract, integration tests for adapters/providers, and authorization tests matching real risk. Check wrapper order, thrown errors, and send counts.

### Step 10 — Evaluate Benefits After Refactoring

Is the path to implementation clearer? Is a provider change still isolated? Do caller contracts remain stable? Did pass-through layers drop without losing access control or observability? If yes, the refactoring achieved its goal.

## 23. Common Diagnostic Mistakes

### 23.1. Equating “One-Line Return” with Middle Man

~~~typescript
send(request) {
  return this.inner.send(request);
}
~~~

Identical bodies can appear in a wrapper protecting a **module contract** or a spot where the composition root attaches policy. Reading the method alone is insufficient.

### 23.2. Trusting Class Names Over Contracts

**OrderFacade** is not automatically a Facade if it merely echoes method names. **PaymentProxy** is not automatically a valuable Proxy if it controls nothing. Diagnose by duties and tests.

### 23.3. Deleting an Adapter Because the New Provider “Looks Similar”

Even if signatures currently match, the provider may differ in errors, units, or lifecycle. If callers are forced to import the provider SDK, weigh the long-term boundary. At the same time, avoid keeping an Adapter forever solely for the pattern name if the real boundary no longer exists.

### 23.4. Putting Authorization Inside a Logger Decorator

If the system treats logging/metrics as best-effort while putting permission checks in a wrapper that swallows errors, security boundaries are broken. Authorization needs a proper fail-closed policy—never turn policy failures into permission to send.

### 23.5. Calling Telemetry Mandatory Auditing

Best-effort metrics can ignore write errors; business auditing requires different reliability and transaction semantics. Using one decorator for both without separating obligations is risky.

### 23.6. Adding Retries in a Decorator Without Examining Idempotency

Retries can cause the provider to receive multiple send commands. Passing an idempotency key is not automatically sufficient; verify whether the provider truly supports it, key scope, timeout responses, and uncertain-state handling.

### 23.7. Merging Every Subsystem into a Facade

A Facade can gradually become a Large Class if it absorbs all use cases and business policies. Split by responsibility groups rather than bundling just because callers want “one single class.”

### 23.8. Deleting a Proxy While Keeping a Direct Reference to the Subject

Unit tests calling through the proxy stay green, yet a production branch might use the subject directly. Check all call paths, composition roots, instance-allocation permissions, and server-side boundaries.

### 23.9. Adding a Proxy Just to Hold One Forwarding Method

Without controlling access, lifecycle, remote calls, or caching, a class named **Proxy** may actually be a Middle Man. Lack of evidence does not justify keeping it to “future-proof.”

### 23.10. Ignoring Errors When Changing Interfaces

An adapter previously translated provider errors into application errors. Deleting it may give callers different codes or cause an error reply to be interpreted as success. Test failure paths, not just happy paths.

## 24. Connection to Other Code Smells

| Code smell | Relationship |
| --- | --- |
| **Message Chains** | Hide Delegate keeps callers from traversing deep object graphs; overusing Hide Delegate can create Middle Man. |
| **Feature Envy** | A forwarding class does not solve callers computing rules belonging to another object themselves. |
| **Misplaced Behavior** | Placing business logic in a Facade/Adapter/Proxy outside its responsibility can become misplaced behavior. |
| **Large Class** | A general Facade spanning many subsystems and use cases can gain too many reasons to change. |
| **Duplicate Code** | Pass-through layers and callers mapping providers themselves can duplicate logic; an Adapter can centralize mapping properly. |
| **Shotgun Surgery** | Changing delegate APIs forces editing every forwarding class lacking an independent contract. |
| **Premature Generalization** | Building interfaces, proxies, decorators, or registries with no consumers/demand. |
| **Lazy Class** | A small wrapper without independent obligations may have little value, yet a small class protecting a boundary stays worth keeping. |
| **Temporary Field** | A Proxy/Facade holding temporary state across requests can cause stale data or lifecycle bugs. |
| **Data Class** | A class holding only dependencies and delegating may be misjudged if judged solely by method count; inspect its role. |

Do not fix every named code smell in a single PR. Clearly document **the initial risk**, responsibility scope, and tests proving the change helps.

## 25. Case-Study Exercises with Analysis Guides

### Exercise A — Manager Forwarding Five Methods

**NotificationManager** has five methods, each passing exact arguments to **NotificationService**. No external API, policy, lifecycle, or dedicated mapping is confirmed.

**Analysis guide:** Strong candidate for **Remove Middle Man**. Verify composition root/callers and preserve any valid proxies/adapters. Test equivalence of requests, receipts, errors, and side effects.

### Exercise B — Adapter with Only One Implementation

The application uses internal **PaymentGateway**; **PartnerXAdapter** translates payment codes and error codes from the partner SDK. Currently only Partner X exists.

**Analysis guide:** Not automatically a Middle Man. The Adapter protects **contracts and API differences** even with one implementation. Test mappings, errors, currency units, and versioning before deciding to remove.

### Exercise C — Facade Orchestrating Three Subsystems

**ReportExportFacade.exportMonthlyReport()** loads data, applies permission rules, and renders the report; callers only pass reportId.

**Analysis guide:** The Facade provides workflow-simplification value if responsibilities fit. Do not move I/O into DTOs just to reduce class count; also avoid turning the facade into a bucket for unrelated policies.

### Exercise D — One-Line Permission-Checking Proxy

**ProtectedDocumentProxy.getDocument()** checks permissions and delegates, only a few lines long. A reviewer wants to delete it for being “too thin.”

**Analysis guide:** Permission checking is a meaningful contract. Removal is allowed only when all access paths remain equivalently protected. Test deny-no-side-effect and bypass paths; do not judge by line count.

### Exercise E — Decorator Only Recording Metrics

**MeasuredHttpClient** implements the same interface, measures latency, and calls the real client. Metrics are actively used for SLOs.

**Analysis guide:** The Decorator adds observability responsibility. Keep if useful; verify metrics do not alter HTTP request semantics or mask original errors. If removing, proven replacement instrumentation must exist.

### Exercise F — Caching Wrapper Returning Stale Data

A wrapper named **ProductProxy** caches pricing data without expiry/invalidation; after prices change, customers still see old prices.

**Analysis guide:** Even though called a Proxy, the design has a bug. It needs freshness contracts, keys, invalidation, and cache miss/hit/stale tests—or remove caching if it provides no benefit.

### Exercise G — Facade Down to One Call

After multiple simplifications, **BillingFacade.charge()** only delegates to **BillingService.charge()**. There is a public API used by partners.

**Analysis guide:** The compatibility boundary can stay even with a one-line body. Evaluate consumers, versions, deprecation plans, and coupling upon removal. If strictly internal with no obligations, it can be removed.

### Exercise H — Adapter and Decorator Mixed Together

A **MetricsSmsAdapter** class both translates provider fields and emits metrics. Two independent teams regularly edit separate parts, and tests are hard to set up.

**Analysis guide:** Consider splitting Adapter (provider contract) and Decorator (telemetry) to reduce reasons to change. Do not force a split if the system is tiny and splitting overhead outweighs benefits.

### Exercise I — Retries Placed in a Wrapper

**RetrySenderDecorator** retries any send error three times. The provider may have accepted a message and timed out, causing users to receive duplicate messages.

**Analysis guide:** Retries alter side-effect behavior, not a harmless decorator. Define idempotency, retryable error types, backoff, uncertain states, and business requirements before applying.

### Exercise J — Bypassed Proxy

The main application injects **AuthorizedSenderProxy**, yet a batch job calls **LegacySmsAdapter** directly because it can instantiate it.

**Analysis guide:** The Proxy no longer protects every execution path. Design an enforced boundary, check permissions in an authoritative service, or control call paths via composition; write integration tests for bypasses.

### Exercise K — Adding Many Facades Just for One Long Call Chain

A team creates **CustomerFacade → ProfileFacade → AddressFacade → PostalFacade** to avoid callers reading **customer.profile.address.postalCode**.

**Analysis guide:** May just create more Middle Men. Analyze which concept callers actually need, create a named query/projection on the right owner, and avoid wrapping every single link.

### Exercise L — Proxy and Decorator Sharing the Same Interface, Name Debate

A wrapper handles cache hits/misses and records metrics, delegating on a miss. The team debates whether it is a Proxy or Decorator.

**Analysis guide:** It can wear both roles. What matters is **the cache contract, how hits/misses are measured, freshness, errors, and side-effect scope**. If code is hard to test or has multiple reasons to change, consider splitting responsibilities; no need to win a naming debate.

### Exercise M — Performance Optimization by Deleting Wrappers

A developer wants to delete three forwarding layers believing they increase latency, without profiling. Two layers enforce permission checks and error mapping.

**Analysis guide:** Unfounded performance optimization. Profile real workloads, weigh network/DB costs, and preserve policies. You can remove truly useless pass-through layers to lower cognitive load, but do not claim speedups without verification.

### Exercise N — Forwarding Layer with an Out-of-Repo Contract

An SDK publishes **NotificationClient.send()**; its implementation currently calls **NotificationSender.send()** verbatim. Find Usages in main source shows zero results.

**Analysis guide:** External consumers may use the SDK. This is a version boundary that may need keeping. Gather documentation/consumer evidence and a compatibility plan before deleting, rather than relying solely on IDE references.

## 26. Code Review Checklist

Before proposing removal of a forwarding class, check:

- **Contract:** does the class have a committed public API/port or module boundary?
- **Value:** does the class simplify multiple subsystems, translate protocols, control access, or augment behavior?
- **Semantics:** are parameters/results/errors truly identical, or is there hidden validation/mapping?
- **Side effects:** are call order, send count, retries, metrics, audits, and idempotency preserved?
- **Security:** are there paths bypassing Proxy or trusting unauthenticated actors?
- **Encapsulation:** does removing the class expose SDKs, storage, or object internals directly to callers?
- **Versioning:** do external consumers, plugins, or SDKs rely on old names/constructors/signatures?
- **Lifecycle:** do scopes, lazy loading, caching, DI, and cleanup change when removing the wrapper?
- **Ownership:** does each class have one clear reason to change, or is the same policy duplicated?
- **Tests:** do dedicated Adapter/Proxy/Decorator/Facade tests prove distinct responsibilities?
- **Benefit:** after removing Middle Man, does code have fewer edit points and better readability while staying true to the contract?

A well-grounded pull request description:

> **Signals:** SenderManager merely forwards NotificationSender.send to the exact same method; no mapping, validation, policy, lifecycle, or external consumers confirmed.  
> **Value to preserve:** LegacySmsAdapter translates provider contracts; AuthorizedSenderProxy checks permissions; MeasuredSenderDecorator records outcomes; WelcomeNotificationFacade orchestrates contacts/templates.  
> **Plan:** remove SenderManager from the composition root and inject NotificationSender wrapped in the exact same order; leave internal APIs of valuable patterns untouched.  
> **Verification:** before–after request/receipt/error tests, denied requests do not call provider, success/failure metrics, consent checked before send.  
> **Compatibility:** verified no external callers require SenderManager; if any exist, keep wrapper/deprecation per plan.  
> **Criteria:** one non-responsible layer removed, no SDK exposed, no policy lost, and coupling not increased.

## Conclusion

**Middle Man** is a sign that a class **forwards without creating value commensurate** with comprehension and maintenance costs. Yet **delegation** is also the very technique implementing crucial patterns: **Facade** simplifies multiple subsystems, **Adapter** translates contracts, **Proxy** controls access or lifecycle, and **Decorator** augments behavior while preserving the interface.

Distinguish them by **actual responsibilities, observable contracts, isolated volatility, and what happens when the intermediary is removed**, not by class names, method counts, or line counts. A one-line class can guard an essential versioning or security boundary; a pattern-named class can still be just a Middle Man if it has no useful consumers or obligations.

**Remove truly unnecessary forwarding layers, keep boundaries backed by evidence, test both success and failure paths, and ensure the refactored system has less coupling without sacrificing behavior, access control, or compatibility.**
