# Avoiding Replacing Parallel Structure with Harder-to-Verify Implicit Configuration

A notification system has **EmailNotification** and **SmsNotification** alongside matching classes **EmailTemplate**, **SmsTemplate**, **EmailSender**, and **SmsSender**. Whenever a **push** channel is added, developers must extend several class trees along the same variant, update factories in multiple places, and verify whether the new classes are paired properly. This is a sign of **Parallel Inheritance Hierarchies**: multiple hierarchies must evolve nearly simultaneously because of a single variant concept.

The team decides to drop the class trees and replace them with a configuration table: **channel = "sms"**, **formatter = "email"**, **sender = "sms"**. The code has fewer classes, yet the compiler has no idea the configuration is pairing email content with an SMS gateway. The system detects this only at runtime, or might even silently pick a default value. **One code smell was traded for an implicit contract that is harder to verify.**

This lesson belongs to the **Parallel Inheritance Hierarchies** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module—where learners recognize Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery using context, tests, and metrics, then select appropriate refactorings instead of making mechanical edits. The focus is not only removing parallel inheritance, but **keeping compatibility among variants as an explicit, typed, clearly owned, and testable relationship**. We will walk through before/after TypeScript examples, legitimate runtime-config cases, migration techniques, and tests that prevent mispairing bugs.

## 1. Learning Objectives

After this lesson, you can:

1. Explain **Parallel Inheritance Hierarchies** and recognize when two or more class families require adding subclasses in pairs.
2. Distinguish **parallel hierarchies with real coupling** from independent hierarchies that merely happen to share similar names.
3. Analyze why moving everything to **string keys**, **`Record<string, any>`**, silent fallbacks, or configurations with many optional fields forfeits type checking and pairing control.
4. Design a **notification channel contract** using discriminated unions, typed handlers, composition, and an exhaustive registry.
5. Recognize **TypeScript's runtime limits**: JSON data, environment variables, and dynamic plugins still need validation.
6. Write tests for accurate renderer/transport pairing, missing or extra config, unsupported channels, failure behavior, and compatibility.
7. Pick the smallest refactoring that lowers coupling without introducing new **Speculative Generality**, **Middle Man**, or **Large Class** smells.

## 2. What Do Parallel Hierarchies Actually Mean?

A system may use inherited classes to represent variants of the same kind. Problems surface when **adding a subclass to the first hierarchy almost always forces adding a corresponding subclass to the second hierarchy**, then pairing them via a naming convention or switch.

For example:

| Notification model family | Content-building family | Sending family |
| --- | --- | --- |
| **EmailNotification** | **EmailTemplate** | **EmailSender** |
| **SmsNotification** | **SmsTemplate** | **SmsSender** |
| **PushNotification** | **PushTemplate** | **PushSender** |

Each column can make sense if it owns a real responsibility. **The design smell is not having three columns**, but every new variant forcing all columns to change in lockstep, pairing rules repeating in many places, and code relying on the assumption that "a class named Email must go with a class named Email."

### 2.1. Recognition Pattern in Code

~~~ts
abstract class NotificationKind {
  abstract readonly channel: "email" | "sms";
}

class EmailNotification extends NotificationKind {
  readonly channel = "email" as const;
}

class SmsNotification extends NotificationKind {
  readonly channel = "sms" as const;
}

abstract class NotificationPresenter {
  abstract render(orderId: string): string;
}

class EmailPresenter extends NotificationPresenter {
  render(orderId: string): string {
    return "Tiêu đề: Đơn " + orderId + " sẵn sàng";
  }
}

class SmsPresenter extends NotificationPresenter {
  render(orderId: string): string {
    return "Đơn " + orderId + " đã sẵn sàng";
  }
}
~~~

This is a **slice** of two class trees, not a complete notification program. When adding push, you will likely have to add **PushNotification** and **PushPresenter**, while also updating a factory or selection mapping. If a matching Sender tree also exists, the change volume grows further.

### 2.2. Coupling Between Hierarchies

~~~mermaid
flowchart TD
    subgraph N["Notification hierarchy"]
      N0["NotificationKind"]
      N0 --> N1["EmailNotification"]
      N0 --> N2["SmsNotification"]
    end
    subgraph F["Presenter hierarchy"]
      F0["NotificationPresenter"]
      F0 --> F1["EmailPresenter"]
      F0 --> F2["SmsPresenter"]
    end
    subgraph S["Sender hierarchy"]
      S0["NotificationSender"]
      S0 --> S1["EmailSender"]
      S0 --> S2["SmsSender"]
    end
    N1 -. "Must pair accurately" .-> F1
    F1 -. "Must pair accurately" .-> S1
    N2 -. "Must pair accurately" .-> F2
    F2 -. "Must pair accurately" .-> S2
~~~

Dashed lines represent **compatibility rules** across trees, not inheritance relationships. When these links are enforced solely by class names and developer memory, the design risks breaking when adding variants.

### 2.3. Do Not Confuse "Parallel" with "Similar"

One library having **CsvExporter** and **JsonExporter** while another library has **CsvImporter** and **JsonImporter** does not automatically mean a code smell exists. If both sides evolve independently, serve different consumers, and do not require adding matching subclasses per policy, similar names can be completely natural. You must prove **change dependency**, not just look at class diagrams.

## 3. Signals Worth Investigating Before Refactoring

| Signal | Question to answer |
| --- | --- |
| Adding a kind forces creating same-suffixed subclasses | Is this a shared variant with a mandatory pairing contract? |
| Multiple factories switch on the same **kind** or **channel** | Can they share one explicit composition site instead of separate lookup tables? |
| Call sites use **instanceof** and then cast | Can current hierarchies express compatibility across types? |
| Senders and presenters are instantiated separately by string | How do you know **SmsSender** does not receive **EmailMessage**? |
| Adding a subclass edits numerous unrelated files | Is that a real functional requirement or mechanical structural duplication? |
| Many constructors/parameters differ only by concrete class | Can composition at an explicit configuration point work? |
| Planning to replace inheritance with a JSON-driven registry | Does runtime thoroughly validate and reject invalid configurations? |

**There is no rule like "two class trees is wrong."** Some independent hierarchies belong to plugin SDKs or frameworks. Refactor only when coupling raises bug risk, change cost, or makes finding the right configuration hard.

## 4. Why Parallel Classes Easily Breed Bugs

### 4.1. Adding a Variant Has Too Many Things to Remember

Suppose the team adds push notifications. It needs a push representation, renderer, sender, factory, and tests. If one mapping is forgotten, the app may fail **only on the push branch**. Email/SMS tests stay green, so the bug easily slips past review.

### 4.2. Pairing Relationships Are Not Expressed in Types

If a factory returns generic **NotificationPresenter** and generic **NotificationSender**, subsequent calls can compile even when an email renderer produces content unsuitable for SMS. The general type only says "this is a presenter," not "this presenter outputs data accepted by that sender."

### 4.3. Class Trees Have Different Reasons to Change

Message copy may change for language or branding, while senders change for carrier providers. Forcing both to evolve along the same inheritance tree can glue **two independent axes of variation** together. This is where composition helps, provided the contract between axes is accurately defined.

### 4.4. A Rushed "Fix" Can Be Worse

Replacing subclasses with **one generic class having 15 optional fields, 8 modes, and string name tables** may shrink file count while pushing errors from compile time to runtime. The goal is not cutting class count at all costs, but **lowering the cost of understanding and verifying compatibility**.

## 5. Before Fixing: Identify Axes of Variation and Invariants

In the order-ready-for-pickup notification scenario, the core concepts are:

- **Business event:** `OrderReady` containing order ID, customer name, and pickup code, independent of email/SMS.
- **Channel:** email or SMS.
- **Recipient:** email requires an email address; SMS requires an E.164 phone number.
- **Payload:** email requires **subject/body**; SMS requires **text**.
- **Transport:** email adapter accepts only `EmailMessage`; SMS adapter accepts only `SmsMessage`.
- **Outcome/errors:** invalid commands are rejected, never silently sent over another channel.

This is an **example contract**. Real systems may involve multiple locales, template versions, marketing consent, customer segments, SMS length limits, and idempotency. Those policies must be specified separately; this lesson does not assume every notification is legally sendable merely because an address is syntactically valid.

### 5.1. Distinguish Real Variations from Speculative Ones

**Email and SMS already exist** as two real variants, so their compatibility must be handled. **Push might come someday** is not enough reason to build a generic plugin engine with dynamic imports, service discovery, and 20 hook types. You can design a clear extension point for push without pre-building an entire future mechanism.

### 5.2. State Clearly What May Vary Independently

You can swap **email copy translations** without changing the email transport adapter. You can swap **SMS providers** without altering the `OrderReady` event structure. Yet you must not pair **EmailMessage** directly with **SmsGateway** just because both expose a method named **send**. Sound design separates **swapping compatible implementations** from **pairing two different contracts**.

## 6. Counterexample: Removing Hierarchies Yet Replacing Them with Implicit String Config

A quick "fix" drops subclasses and wires factories from multiple configuration tables. The snippet below is **intentionally unsafe**:

~~~ts
type OrderReady = Readonly<{
  orderId: string;
  customerName: string;
  pickupCode: string;
}>;

type LegacyRendered = Readonly<{
  subject?: string;
  body?: string;
  text?: string;
}>;

type LegacyFormatter = (event: OrderReady) => LegacyRendered;
type LegacySender = (
  destination: string,
  message: LegacyRendered
) => Promise<void>;

const formatters: Record<string, LegacyFormatter> = {
  email: event => ({
    subject: "Đơn " + event.orderId + " sẵn sàng",
    body: "Mã nhận hàng: " + event.pickupCode
  }),
  sms: event => ({
    text: "Nhận đơn " + event.orderId +
      " bằng mã " + event.pickupCode
  })
};

const senders: Record<string, LegacySender> = {
  email: async (_destination, message) => {
    if (!message.subject || !message.body) {
      throw new Error("INVALID_EMAIL_MESSAGE");
    }
    // Call real email provider in production.
  },
  sms: async (_destination, message) => {
    if (!message.text) {
      throw new Error("INVALID_SMS_MESSAGE");
    }
    // Call real SMS provider in production.
  }
};

type LegacyRoute = Readonly<{
  formatterKey: string;
  senderKey: string;
}>;

const routes: Record<string, LegacyRoute> = {
  email: { formatterKey: "email", senderKey: "email" },
  sms: { formatterKey: "email", senderKey: "sms" } // Mismatched pair!
};

async function deliverLegacy(
  channel: string,
  destination: string,
  event: OrderReady
): Promise<void> {
  const route = routes[channel] ?? routes.email;
  const formatter = formatters[route.formatterKey] ??
    formatters.email;
  const sender = senders[route.senderKey] ?? senders.sms;
  await sender(destination, formatter(event));
}
~~~

In the **routes** table, the SMS entry pairs **EmailFormatter** with **SmsSender**. TypeScript compiles cleanly because every formatter returns **LegacyRendered** with optional fields, and every sender accepts that type. The **INVALID_SMS_MESSAGE** error surfaces only when running the SMS path.

### 6.1. Silent Fallbacks Hide Configuration Errors

When **channel = "push"** is missing from the table, the code falls back to the default **email** route. If the recipient is actually a device token, a notification could be routed to the wrong channel. When tables also use different fallbacks, the formatter/sender pair may not even match.

**Do not fall back to another channel** just to "keep the app running" when policy does not allow it. Unsupported channels should fail with named, observable errors unless the business **explicitly defined** an acceptable, authorized, and tested fallback.

### 6.2. Why Could TypeScript Not Catch It?

- **`Record<string, ...>`** accepts any string key without enforcing coverage of valid channels.
- **`formatterKey/senderKey: string`** encodes no relationship between output payload and transport.
- **`LegacyRendered`** makes every field optional, so states with **neither subject nor text** remain type-valid.
- **`?? default`** turns missing config into another runtime choice instead of failing early.
- **JSON data or environment variables are not type-checked by TypeScript at runtime**, even when source code declares types.

This is a classic case of **trading visible coupling in class structures for hidden coupling in configuration strings**. IDE tooling struggles to locate every place depending on `"email"` and `"sms"`, while the compiler cannot guarantee the pairing table is valid.

### 6.3. Is Every Use of Configuration Wrong?

No. Using configuration for **provider URLs, timeouts, length limits, template versions, and feature flags** can be sound when backed by schemas, approved defaults, and validation. What is dangerous is using unvalidated config to replace **compatibility relationships among behavioral types** and assuming deleting subclasses fixed the design.

## 7. Capturing the Bug in Tests Before Refactoring

In the snippet below, **deliverLegacy** is the counterexample from section 6:

~~~ts
import assert from "node:assert/strict";

const ready: OrderReady = {
  orderId: "ORD-A1B2C3",
  customerName: "Lan",
  pickupCode: "4821"
};

await assert.rejects(
  () => deliverLegacy("sms", "+84912345678", ready),
  /INVALID_SMS_MESSAGE/
);

// Note: deliverLegacy("push", ...) may enter the default
// email branch without reporting UNSUPPORTED_CHANNEL.
~~~

This is a **characterization test documenting the bug**, not an acceptance test for desired behavior. After fixing, tests must confirm **SMS actually receives an SmsMessage**, and unsupported channels are rejected per contract. A test checking only **that email does not throw** cannot catch the broken SMS configuration.

## 8. Design Goals After Refactoring

Instead of trying to build one factory that takes any string and guesses everything, we adopt these principles:

1. **Supported channels are declared finitely and explicitly.**
2. **Each channel has its own command shape and content shape**, rather than one object with all optional fields.
3. **Renderer and sender are composed inside a typed handler/configuration unit.**
4. **Assembly points are exhaustively checked**, with no silent fallbacks when a channel is missing.
5. **Runtime inputs are parsed and validated** before entering typed functions.
6. **Adding a new channel triggers intentional check errors** where extension is needed.
7. **Domain events know nothing about SMTP/SMS SDKs**; adapters and use cases own integration.

We will use **composition**, **discriminated unions**, and a **typed explicit registry**, without needing Notification/Template/Sender inheritance trees to grow in lockstep.

### 8.1. New Responsibility Model

~~~mermaid
flowchart TB
    C["Validated NotificationCommand"] --> D["NotificationDispatcher"]
    D --> E["EmailHandler"]
    D --> S["SmsHandler"]
    E --> ER["EmailRenderer"]
    E --> EG["EmailGateway port"]
    S --> SR["SmsRenderer"]
    S --> SG["SmsGateway port"]
    EG --> EA["Email SDK adapter"]
    SG --> SA["SMS SDK adapter"]
~~~

Each handler **encapsulates a compatible pair**. Callers of the dispatcher do not individually pick renderers and senders; they choose a channel and provide matching typed data. The system still has classes with independent responsibilities, without forcing one subclass tree to know another tree's structure.

## 9. Defining Channels and Data with Discriminated Unions

### 9.1. Shared Event, Channel-Specific Recipients

~~~ts
type OrderReady = Readonly<{
  orderId: string;
  customerName: string;
  pickupCode: string;
}>;

type EmailCommand = Readonly<{
  channel: "email";
  to: Readonly<{ emailAddress: string }>;
  event: OrderReady;
}>;

type SmsCommand = Readonly<{
  channel: "sms";
  to: Readonly<{ phoneE164: string }>;
  event: OrderReady;
}>;

type NotificationCommand = EmailCommand | SmsCommand;
type Channel = NotificationCommand["channel"];
~~~

**channel** is the discriminant, so TypeScript knows:

- An **email** command must carry **to.emailAddress**.
- An **sms** command must carry **to.phoneE164**.
- You cannot construct **channel: "sms"** with **emailAddress** and treat it as a valid **NotificationCommand** under strict type-checking.

This is a **compile-time guarantee for checked TypeScript code**; it does not automatically guard unparsed JSON, external JavaScript, or **`as any`** casts.

### 9.2. Separate Output Content Definitions

~~~ts
type EmailMessage = Readonly<{
  subject: string;
  body: string;
}>;

type SmsMessage = Readonly<{
  text: string;
}>;

interface EmailGateway {
  sendEmail(to: string, message: EmailMessage): Promise<void>;
}

interface SmsGateway {
  sendSms(to: string, message: SmsMessage): Promise<void>;
}
~~~

Instead of all transports taking **LegacyRendered** with optional fields, the email gateway **requires** subject/body, and the SMS gateway **requires** text. Structures can still hold empty strings while matching the type, so validation and business rules remain necessary; types do not replace all runtime checks.

## 10. Renderers with Concrete Output Contracts

Renderers can be pure functions or objects; classes are used here to illustrate swapping templates without changing transport.

~~~ts
interface EmailRenderer {
  render(event: OrderReady): EmailMessage;
}

interface SmsRenderer {
  render(event: OrderReady): SmsMessage;
}

class DefaultEmailRenderer implements EmailRenderer {
  render(event: OrderReady): EmailMessage {
    return {
      subject: "Đơn " + event.orderId + " đã sẵn sàng",
      body: "Xin chào " + event.customerName +
        ". Mã nhận hàng: " + event.pickupCode
    };
  }
}

class DefaultSmsRenderer implements SmsRenderer {
  render(event: OrderReady): SmsMessage {
    return {
      text: "Đơn " + event.orderId +
        " sẵn sàng. Mã: " + event.pickupCode
    };
  }
}
~~~

This content is an **illustrative sample**, not handling localization, escaping, marketing consent, or SMS segment lengths. An SMS provider may count lengths by character encoding, so a fixed 160-character Unicode limit cannot be assumed everywhere.

The design point is that **EmailRenderer cannot be mistaken for SmsRenderer just because both have a `render` method**: their outputs have different shapes.

## 11. Handlers Composing Compatible Renderers and Transports

### 11.1. Handler Contract Using Typed Function Properties

~~~ts
type Handler<C extends NotificationCommand> = Readonly<{
  handle: (command: C) => Promise<void>;
}>;

function assertValidOrderReady(event: OrderReady): void {
  if (
    !/^ORD-[A-Z0-9]{6}$/.test(event.orderId) ||
    !event.customerName.trim() ||
    !event.pickupCode.trim()
  ) {
    throw new Error("INVALID_ORDER_READY");
  }
}
~~~

**`Handler<C>`** uses a function property accepting **C**, rather than a generic method taking **NotificationCommand**. Under **`strictFunctionTypes`**, this signature helps the registry distinguish handlers accepting only `EmailCommand` from handlers accepting only `SmsCommand`. Throughout the remaining examples, **neither `any` nor casts are used to bypass the compiler**.

### 11.2. EmailHandler Knows Nothing About SMS SDKs

~~~ts
class EmailNotificationHandler implements Handler<EmailCommand> {
  constructor(
    private readonly renderer: EmailRenderer,
    private readonly gateway: EmailGateway
  ) {}

  readonly handle = async (command: EmailCommand): Promise<void> => {
    if (
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(
        command.to.emailAddress
      )
    ) {
      throw new Error("INVALID_EMAIL_ADDRESS");
    }

    const message = this.renderer.render(command.event);
    if (!message.subject.trim() || !message.body.trim()) {
      throw new Error("INVALID_EMAIL_MESSAGE");
    }
    await this.gateway.sendEmail(command.to.emailAddress, message);
  };
}
~~~

The email regex is only a **simple syntax check for the example**; it does not verify address existence or cover all valid email forms. Production systems need proper parsers and policies.

### 11.3. SmsHandler Knows Nothing About Email Templates

~~~ts
class SmsNotificationHandler implements Handler<SmsCommand> {
  constructor(
    private readonly renderer: SmsRenderer,
    private readonly gateway: SmsGateway
  ) {}

  readonly handle = async (command: SmsCommand): Promise<void> => {
    if (!/^\+[1-9]\d{7,14}$/.test(command.to.phoneE164)) {
      throw new Error("INVALID_PHONE");
    }

    const message = this.renderer.render(command.event);
    if (!message.text.trim()) {
      throw new Error("INVALID_SMS_MESSAGE");
    }
    await this.gateway.sendSms(command.to.phoneE164, message);
  };
}
~~~

Both handlers differ **in input data and sending ports**, while sharing the conceptual interface **handle(command)**. They do not need to inherit a superclass and override dozens of methods; **composition** creates two meaningful pairs.

**Note:** handlers check addresses and payloads, while send permissions, deduplication, rate limits, and business decisions may need checking earlier in use cases or policies. Having typed handlers does not automatically guarantee compliance or idempotency.

## 12. Explicit Registry and Exhaustively Checked Dispatcher

### 12.1. Mapped Type Binding Each Channel to Its Matching Handler

~~~ts
type HandlerRegistry = {
  [K in Channel]: Handler<
    Extract<NotificationCommand, { channel: K }>
  >;
};

function assertNever(value: never): never {
  throw new Error("UNSUPPORTED_CHANNEL");
}

class NotificationDispatcher {
  constructor(private readonly handlers: HandlerRegistry) {}

  async dispatch(command: NotificationCommand): Promise<void> {
    assertValidOrderReady(command.event);

    switch (command.channel) {
      case "email":
        return this.handlers.email.handle(command);
      case "sms":
        return this.handlers.sms.handle(command);
      default:
        return assertNever(command);
    }
  }
}
~~~

The registry uses **each key in `Channel`**, not **`Record<string, any>`**. For the current union, **email** must have a handler taking `EmailCommand`, and **sms** must have a handler taking `SmsCommand`. The dispatcher uses an **explicit switch** so TypeScript preserves correlation between discriminant and payload, instead of dynamic registry lookup erasing type info.

### 12.2. Wiring Visible in One Place

~~~ts
function buildDispatcher(
  emailGateway: EmailGateway,
  smsGateway: SmsGateway
): NotificationDispatcher {
  const handlers: HandlerRegistry = {
    email: new EmailNotificationHandler(
      new DefaultEmailRenderer(),
      emailGateway
    ),
    sms: new SmsNotificationHandler(
      new DefaultSmsRenderer(),
      smsGateway
    )
  };

  return new NotificationDispatcher(handlers);
}
~~~

If a developer accidentally assigns **SmsNotificationHandler** to the **email** key, TypeScript under **strict** flags a type mismatch because that handler takes only **SmsCommand**, not **EmailCommand**. Adding a new channel to the union without updating the registry makes the compiler flag the missing key; omitting a switch branch causes **assertNever(command)** to surface an exhaustiveness error during type-checking.

### 12.3. A Note on TypeScript and Structural Typing

TypeScript's type system is mainly **structural**. If two handlers had identical signatures, the compiler could treat them as compatible despite different class names. Here **EmailCommand** and **SmsCommand** differ in discriminant and recipient shapes, expressing the relationship clearly. When distinguishing structurally identical values with different units or meanings, use **branded types** or factories/value objects with appropriate invariants.

### 12.4. Why an Explicit Switch Is Not a Failure

A single switch at the **wiring point** can be **easier to test** than scattered dynamic factories. Refactoring's goal is not "zero switches remaining." Sometimes an exhaustive switch is a design asset: editors immediately see where to extend when adding a channel.

## 13. Runtime Must Still Validate Config and Request Data

**TypeScript does not validate JSON from HTTP, config files, or environment variables.** The line below can fool the compiler:

~~~ts
// DO NOT cast unknown data to bypass validation:
// const command = JSON.parse(rawJson) as NotificationCommand;
~~~

Instead, at the boundary, **parse from `unknown`**:

~~~ts
function parseNotificationCommand(raw: unknown): NotificationCommand {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    throw new Error("INVALID_NOTIFICATION_COMMAND");
  }

  const data = raw as Record<string, unknown>;
  const rawEvent = data.event;
  const rawTo = data.to;

  if (
    typeof rawEvent !== "object" ||
    rawEvent === null ||
    Array.isArray(rawEvent) ||
    typeof rawTo !== "object" ||
    rawTo === null ||
    Array.isArray(rawTo)
  ) {
    throw new Error("INVALID_NOTIFICATION_COMMAND");
  }

  const eventData = rawEvent as Record<string, unknown>;
  const to = rawTo as Record<string, unknown>;

  if (
    typeof eventData.orderId !== "string" ||
    typeof eventData.customerName !== "string" ||
    typeof eventData.pickupCode !== "string"
  ) {
    throw new Error("INVALID_NOTIFICATION_COMMAND");
  }

  const event: OrderReady = {
    orderId: eventData.orderId,
    customerName: eventData.customerName,
    pickupCode: eventData.pickupCode
  };
  assertValidOrderReady(event);

  if (
    data.channel === "email" &&
    typeof to.emailAddress === "string"
  ) {
    return {
      channel: "email",
      to: { emailAddress: to.emailAddress },
      event
    };
  }

  if (
    data.channel === "sms" &&
    typeof to.phoneE164 === "string"
  ) {
    return {
      channel: "sms",
      to: { phoneE164: to.phoneE164 },
      event
    };
  }

  throw new Error("UNSUPPORTED_OR_INVALID_CHANNEL");
}
~~~

The example parses only **fields needed for the two channels**; it does not replace full production schema validation. Handlers continue checking emails/phone numbers appropriately, while identity, consent, tenant, and permissions must be enforced by responsible components.

### 13.1. Distinguishing Missing Configuration from Unsupported Channels

- **Unsupported channel:** HTTP request asks for **push** while the system only supports email/SMS.
- **Missing configuration:** code declares SMS support, yet runtime lacks an SMS gateway or credentials.
- **Mismatched configuration:** SMS renderer is wired to `EmailGateway`.
- **Invalid data:** an SMS command carries an email address instead of a phone number.

These four cases have different root causes and fixes. Never use one silent fallback to mask all four; **detect them at the right boundary** with named, observable errors.

### 13.2. Static and Runtime Guarantees Complement Each Other

**Discriminated unions + mapped registries** catch mistakes in typed code. **Parsers + startup validation** catch bad runtime data and configuration. **Contract tests and integration tests** check real providers, permissions, timeouts, and operational errors. No single layer replaces the others.

## 14. Testing the Typed and Explicitly Paired Version

### 14.1. Both Channels Receive the Right Payload Shape

~~~ts
import assert from "node:assert/strict";

const sentEmails: Array<{
  to: string;
  message: EmailMessage;
}> = [];
const sentSms: Array<{
  to: string;
  message: SmsMessage;
}> = [];

const fakeEmail: EmailGateway = {
  async sendEmail(to, message) {
    sentEmails.push({ to, message });
  }
};
const fakeSms: SmsGateway = {
  async sendSms(to, message) {
    sentSms.push({ to, message });
  }
};

const dispatcher = buildDispatcher(fakeEmail, fakeSms);
const ready: OrderReady = {
  orderId: "ORD-A1B2C3",
  customerName: "Lan",
  pickupCode: "4821"
};

await dispatcher.dispatch({
  channel: "email",
  to: { emailAddress: "lan@example.com" },
  event: ready
});
await dispatcher.dispatch({
  channel: "sms",
  to: { phoneE164: "+84912345678" },
  event: ready
});

assert.equal(sentEmails.length, 1);
assert.equal(sentSms.length, 1);
assert.equal(sentEmails[0].to, "lan@example.com");
assert.equal(
  sentEmails[0].message.subject,
  "Đơn ORD-A1B2C3 đã sẵn sàng"
);
assert.equal(sentSms[0].to, "+84912345678");
assert.equal(
  sentSms[0].message.text,
  "Đơn ORD-A1B2C3 sẵn sàng. Mã: 4821"
);
~~~

Fake gateways help test **contracts and handler wiring**. They do not send real emails/SMS or check credentials, carriers, or provider delivery. Those require dedicated integration/contract tests.

### 14.2. Testing Rejection of Invalid Inputs

~~~ts
assert.throws(
  () => parseNotificationCommand({
    channel: "push",
    to: { deviceToken: "TOKEN-X" },
    event: ready
  }),
  /UNSUPPORTED_OR_INVALID_CHANNEL/
);

assert.throws(
  () => parseNotificationCommand({
    channel: "sms",
    to: { emailAddress: "lan@example.com" },
    event: ready
  }),
  /UNSUPPORTED_OR_INVALID_CHANNEL/
);

await assert.rejects(
  () => dispatcher.dispatch({
    channel: "sms",
    to: { phoneE164: "not-a-phone" },
    event: ready
  }),
  /INVALID_PHONE/
);

assert.equal(sentSms.length, 1);
~~~

The final check confirms the invalid SMS command never reached the gateway, as only the **one** valid SMS from the earlier test was recorded. In a real test suite, initialize fresh fixtures per test so tests stay independent and do not rely on execution order.

### 14.3. Testing Invariants Matters More Than Counting Classes

Tests should protect:

- Email goes only through `EmailGateway` with a valid `EmailMessage`.
- SMS goes only through `SmsGateway` with a valid `SmsMessage`.
- Missing channels or bad payloads never route to an out-of-contract default channel.
- Different channels can send the same event without mixing addresses.
- Renderer failures never trigger gateway sends.
- Provider failures are reported per policy without blind retries causing duplicate sends before idempotency exists.

Avoid writing tests asserting **class names must contain Email** or exactly three inheritance trees must exist; that locks into implementation details rather than protecting behavior.

## 15. When Adding the Push Channel, Where Must the System Change?

When a real requirement for push arrives, we add:

1. **PushCommand** with **channel: "push"**, **to.deviceToken**, and appropriate event.
2. **PushMessage** with an agreed title/body contract or provider format.
3. **PushRenderer** and **PushGateway**, or genuinely reusable existing components.
4. **PushNotificationHandler** pairing the right renderer and transport.
5. **HandlerRegistry.push**, dispatcher branch, and runtime parser branch.
6. Tests for valid push commands, invalid tokens, renderer failures, gateway failures, and security contracts.

### 15.1. Why Must Several Places Still Change?

Because **adding a new capability** genuinely changes input contracts, content structures, and operations. There is no goal of "extending a feature without touching any code." The goal is having change points be **meaningful and flagged by compiler or tests**, instead of adding synchronized subclasses and hoping string factories match names properly.

### 15.2. Exhaustive Checking Is a Feature

When **NotificationCommand** gains `PushCommand`, two intentional errors surface:

- **HandlerRegistry** needs a properly typed **push** entry.
- **assertNever(command)** in the default branch signals the dispatcher has not handled the new variant yet.

Thus the compiler reminds you where to edit at **wiring points**, rather than using a fallback to hide an unhandled variant.

### 15.3. Be Careful with Class-Name Configuration

Never simply add:

~~~yaml
# Unsafe configuration example, NOT a recommended schema.
channel: push
rendererClass: PushRenderer
senderClass: PushSender
~~~

and dynamically import those names assuming they are compatible. If real runtime plugins are used, you need explicit schemas, module contracts, validated startup registries, security policies, rollback support, and per-plugin tests.

## 16. When Runtime Configuration and Dynamic Plugins Are a Real Need

Some systems **genuinely must load external modules at runtime**, such as multi-tenant platforms letting tenants use custom providers without rebuilding the service on every change. In those cases, **dynamic configuration is not automatically a code smell**. Risks are managed through explicit runtime contracts.

### 16.1. Distinguishing Two Kinds of Configuration

| Data configuration | Structural/behavioral configuration |
| --- | --- |
| Timeouts, endpoint URLs, allowed retry counts | Choosing which renderer pairs with which sender |
| Template versions, locales, pricing parameters | Loading classes by string name / dynamic import |
| Schema-backed config rules with clear bounds | Deciding which channels a handler may support |
| Can validate types, limits, and defaults | Must validate compatibility and lifecycles |

Structural configuration can be necessary, yet carries **higher verification costs**. A JSON edit can alter execution paths invisibly to the compiler.

### 16.2. A Controlled Configuration-Loading Flow

~~~mermaid
flowchart TD
    A["Read untrusted config"] --> B["Parse schema + version"]
    B --> C["Verify channel, provider, permissions"]
    C --> D["Instantiate adapter/renderer per contract"]
    D --> E["Verify completeness + compatible pairs"]
    E --> F{"Startup validation passed?"}
    F -->|No| G["Fail fast + log config error"]
    F -->|Yes| H["Registry ready to serve"]
~~~

Important checks usually include:

- **Schema/version:** reject invalid fields or wrong types; provide clear migrations when schemas change.
- **Allowlisted channels/plugins:** never load arbitrary classes from user-supplied names.
- **Compatibility:** handlers/plugins explicitly declare supported messages, recipients, and capabilities.
- **Completeness:** every enabled channel has valid implementations, credentials, and dependencies.
- **No silent fallbacks:** if a plugin is missing, startup or requests fail per contract.
- **Observability:** config versions, channels, providers, and startup errors are traceable without leaking secrets.
- **Rollout/rollback:** pre-validated config changes, canaries, and safe rollback paths.

### 16.3. Schema Validation Alone Does Not Guarantee Full Compatibility

A schema may validate that **senderKey** is a string in an allowlist while still letting **formatter=email** pair with **sender=sms** if both keys are checked in isolation. To guarantee compatibility, schemas/validators must check **relationships between keys**, or registries must be constructed from approved pairs.

An explicit table like **`{ email: EmailHandler, sms: SmsHandler }`** is usually easier to verify than two separate tables for **rendererKey** and **senderKey**. If business rules legitimately permit one renderer across multiple transports, represent an intentional **compatibility matrix**, never assuming matching strings mean valid pairs.

### 16.4. Secrets and Plugin Permissions Are Not Minor Details

Dynamically loading plugins from unvalidated names in requests or configs creates security and authorization hazards. Plugins need source trust checks, versioning, and resource permissions. Typed contracts are necessary yet insufficient: **trustworthiness of plugin code and credentials** is a separate security/deployment problem.

## 17. Alternatives Beyond a Typed Registry

Not every system needs a registry. Choose based on **scale and actual axes of variation**:

| Approach | When suitable | What to watch out for |
| --- | --- | --- |
| **Pure functions + exhaustive switch** | Few variants, few dependencies, concise logic | Keep switch centralized, not scattered across modules |
| **Composition of handler and port** | Each channel has its own renderer/transport | Types must preserve valid pairing |
| **Explicitly wired typed registry** | Multiple handlers and DI to manage | Do not degrade into unvalidated string Records |
| **Strategy pattern** | Interchangeable algorithms for one stable contract | Strategies must truly be compatible, not just share method names |
| **Visitor / double dispatch** | Closed object family with many valid operations | Adding variants may touch every visitor |
| **Schema-backed runtime plugins** | Variants installed externally with independent lifecycles | Must validate startup, security, versions, compatibility |
| **Keep bounded inheritance** | Framework or API already defines stable extension points | Test pairing and watch change costs |

**Composition is not a cure-all.** If each handler merely calls one sender with no extra rules, well-named functions may suffice. If a hierarchy is a public API subclassed outside the system, deleting it can break contracts more than it helps.

### 17.1. Two Independent Variations: Avoid a Class Cartesian Product

Suppose there are **3 content types** and **4 email providers**. Creating a subclass per pair yields **12 classes** just to pair templates with providers. Composition lets **renderers** and **gateway adapters** vary separately, provided pairing goes through a **compatibility contract**—e.g., all email renderers produce `EmailMessage` accepted by every `EmailGateway`.

### 17.2. Two Dependent Variations: Must Bind by Channel

`EmailMessage` and `SmsMessage` **are not the same contract** just because both are notifications. Do not arbitrarily pair every renderer with every sender. That is why this lesson uses **`HandlerRegistry` bound to a discriminated union** instead of one generic string-accepting factory.

## 18. Step-by-Step Safe Refactoring Process

### Step 1. Map Class Trees and Co-Extending Relationships

List variant subclasses, factories, switches, configs, and tests. Record every place edited whenever a variant was added. Do not rely on class names alone; verify real reasons to change in PR history.

### Step 2. Identify Invariants Hidden Inside Pairing Relationships

For example: **EmailRenderer produces EmailMessage**, **SmsSender accepts only SmsMessage**; email has subject/body while SMS has text. Write invariants as contracts rather than matching filenames.

### Step 3. Create Characterization Tests for Current Behavior

Record outputs, errors, emitted events, and current fallback policies. If a fallback is a bug, confirm requirements and write target tests **forbidding wrong-channel fallback**; never treat bugs as long-term behavior to preserve.

### Step 4. Separate Axes with Independent Responsibilities

Distinguish **domain event**, **renderer**, **transport**, and **application dispatch**. Push SMTP/SMS SDK details into adapters; never drag infrastructure into events/entities.

### Step 5. Create Dedicated Contracts Per Payload Kind

Use channel-discriminated unions, message types, and matching handler input/output types. With multiple channels, use a mapped registry or an exhaustive factory to check completeness.

### Step 6. Wire at One Explicit Composition Root

Instantiate handlers via dependency injection or typed builder functions. Do not use free-form class-name strings to replace known pairs. When runtime config is real, parse/schema/validate and fail fast before serving requests.

### Step 7. Migrate Callers Incrementally with Planned Compatibility

Migrate one channel first, run contract tests, then migrate the next. If legacy APIs are public, keep adapters/deprecations until an agreed sunset. Never delete all subclasses at once while external consumers remain.

### Step 8. Test Misconfigurations and New Versions

Test missing handlers, mispairings, bad payloads, unsupported channels, provider failures, and runtime config changes. Verify the system **rejects properly** instead of running an unrequested default.

### Step 9. Evaluate Using a Real Feature Change

For instance, add an SMS template version or swap the email provider. Do editors know the **exact site** to modify? Can email adapters change without touching SMS? Are any mispairings still undetectable by compiler or runtime?

## 19. Tests Guaranteeing Configuration and Pairing Contracts

### 19.1. Minimum Test Matrix

| Scenario | Expectation |
| --- | --- |
| Valid email request | EmailRenderer and EmailGateway handle it; SMS is not called |
| Valid SMS request | SmsRenderer and SmsGateway handle it; email is not called |
| SMS request with emailAddress instead of phoneE164 | Parser rejects |
| Undeclared new channel | Parser rejects or compile-time warning when extending union |
| Missing enabled handler | Startup/build fails; no silent fallback |
| Renderer returns empty message | Handler rejects before calling gateway |
| Provider fails | Named error, retries per policy, never falls back blindly to another channel |
| Config schema version change | Schema migration/compatibility verified |
| Legacy callers during migration | Compatibility adapters preserve committed contracts |
| Two channels use the same event | No mixing of addresses, payloads, or temporary state |

### 19.2. Adapter Contract Tests

Handler unit tests prove only that handlers call the right interfaces. To verify providers receive valid payloads, run contract/integration tests with real adapters or provider sandboxes. For email/SMS, watch **size limits, Unicode, escaping, network errors, timeouts, rate limits, duplicate sends**, and applicable consent/regulatory rules.

### 19.3. Registry-Construction Tests

When a registry is wired in code, **strict type-checking** protects part of it while startup integration tests verify DI, credentials, decorators, and configured providers. When loaded from JSON, add **runtime tests with intentionally broken configs**: missing entries, duplicate keys, mismatched channels/providers, old schemas, and missing secrets.

### 19.4. Test Variant Changes Rather Than Class Counts

Try a small change such as editing **SMS text** without touching email; then swap the SMS provider while leaving renderers untouched. That proves **axes of variation are cleanly separated**. Fewer subclasses prove nothing if every edit still touches a giant generic dispatcher.

## 20. Relationship to Module Code Smells

| Code smell | Relation to parallel hierarchies and implicit config | What to verify |
| --- | --- | --- |
| **Long Method** | A generic dispatcher full of branches and option flags replaces all subclasses | Can handlers with clear responsibilities be extracted? |
| **Large Class** | A **UniversalNotificationEngine** holds templates, SMTP, SMS, push, and policies | Are axes independent and needing separate owners? |
| **Duplicate Code** | Multiple switch factories duplicate channel selection and pairing logic | Can one assembly point enforce the rules consistently? |
| **Feature Envy** | Dispatcher reads deep into renderer/sender fields to decide | Should decisions move to a handler with the right contract? |
| **Shotgun Surgery** | Adding push edits multiple class trees/factories/configs lacking independent duties | Are edits real requirements or mechanical repetition? |

This also connects to **Speculative Generality** when building a plugin engine for nonexistent channels, **Middle Man** when factories only forward, **Inappropriate Intimacy** when modules know internal class/field names of others, and **Data Class** when a config object full of optional fields replaces typed behavior. Related smells do not dictate one single technique; examine responsibilities and impact.

### 20.1. Intentional Similarity Is Not Inherently a Bug

`EmailHandler` and `SmsHandler` may both validate addresses and call gateways, looking structurally similar while having **different rules**. Forcing them into **`GenericHandler(channel, formatterKey, senderKey, options)`** can produce hard-to-test implicit config. Extract shared rules only when **business knowledge is genuinely shared**, not because two methods happen to be three lines long.

### 20.2. Implicit Config Can Obscure Accountability

When provider selection is scattered across YAML, env vars, reflection, and runtime fallbacks, maintainers struggle to tell **who decided which gateway SMS uses**. An explicit composition root or clearly owned config validator makes changes safer, even if total line count does not drop.

## 21. Measuring Refactoring Effectiveness with Evidence

| Metric or observation | What can it show? | Limitation |
| --- | --- | --- |
| Subclasses added alongside a variant | Degree of parallelism across trees | Some new classes serve real responsibilities |
| Factories/switches deciding channels | Whether pairing rules are scattered | One centralized exhaustive switch can be good |
| String keys routing at runtime | Risk of typos, missing schemas, or fallbacks | Schema-validated strings can still be safe |
| Optional fields and `any` types | Can meaningless states pass the compiler? | Optionals are valid when modeling real states |
| Bugs from config mis-mapping | Evidence of implicit config causing failures | Also depends on tests and operations |
| Files edited when adding a channel | Did extension cost drop meaningfully? | Real features still touch multiple contracts |
| Type-check errors on omitted variants | Does the compiler flag needed edits? | Runtime JSON still needs validation |
| Time to find wiring sites | Are ownership and config clear? | Depends on tooling and team familiarity |
| Integration failures and startup errors | Are bad configs caught earlier? | Fail-fast needs proper observability |
| Per-channel contract tests | Do they catch mispairing or wrong sends? | Fakes do not prove real providers |

There is no threshold like "more than two hierarchies must become config" or "under five channels must use switch." **Change characteristics and verifiability** matter more than class count. A system with fewer classes yet opaque string configs can cost more than one with more classes and clear contracts.

## 22. Common Mistakes

**"Two hierarchies with matching variant names are automatically a code smell."** Insufficient. You must prove they change in lockstep and pairing creates real cost.

**"Replacing inheritance with composition means any pair can combine."** False. Axes may be only partially independent; an email message cannot naturally route through an SMS gateway.

**"`Record<string, any>` is flexible and easier to extend."** It forfeits contracts and type checks. For finite channels, mapped types and exhaustive handling are usually clearer.

**"TypeScript declares a union, so JSON is guaranteed valid."** False. Types are erased at runtime; external inputs must be parsed and validated.

**"On bad config, just fall back to email to avoid downtime."** Can send on the wrong channel, to the wrong recipient, or violate consent. Fallbacks are justified only with explicit policies and tests.

**"We have an interface, so every provider is compatible."** False. An overly broad interface with optional fields or casts can hide incompatible payloads.

**"No switches left means a cleaner design."** Uncertain. An exhaustive switch can be safer and easier to test than runtime string lookups.

**"A plugin engine is always better than editing code to add a channel."** True only when dynamic plugins are a real need backed by matching validation, versioning, security, and ops.

**"Fewer classes means lower maintenance cost."** Not if replaced with cryptic config, many modes, or a bloated engine.

**"Type-checking passes means providers work properly."** False. Credentials, networking, quotas, API versions, idempotency, and permissions must be verified at real boundaries.

## 23. Case Study Exercises and Solution Hints

### Exercise 1. Two Class Trees Always Added Together

A module has **PdfReport**, **CsvReport**, **HtmlReport** alongside **PdfRenderer**, **CsvRenderer**, **HtmlRenderer**. Adding a format forces two subclasses and editing two factories.

**Hint:** Candidate for Parallel Inheritance Hierarchies. Check whether `Report` actually owns distinct state/identity or merely encodes format. You can use an export request plus a **contract-backed renderer** at one clear selection point. Avoid building runtime config if formats are a closed, rarely changing set.

### Exercise 2. Config Paired Wrongly

~~~yaml
channel: sms
formatterKey: email
senderKey: sms
~~~

**Hint:** Checking each key individually is not enough. Validate **valid pairs**, or directly wire a type-checked `SmsHandler` taking `SmsRenderer` and `SmsGateway`. Never fall back to email to mask the error.

### Exercise 3. One Formatter Works for Two Providers

`EmailRenderer` outputs **EmailMessage**; email providers **A** and **B** both accept the same contract. Do you need **EmailRendererForA** and **EmailRendererForB**?

**Hint:** Not necessarily. If content does not depend on provider, renderers and email gateways can vary independently; composition avoids two parallel subclass trees. If providers impose real template constraints, use suitable adapters or versioned contracts.

### Exercise 4. Registry Missing a Variant

The team adds **PushCommand** to the union yet forgets to add push to the dispatcher and wiring site.

**Hint:** Use the **`HandlerRegistry` mapped type** requiring the `push` key, and **`assertNever`** enforcing exhaustive union handling. Add runtime parsers, tests, and push adapters. Compile-time checks will not catch missing runtime JSON config without parsing/validation.

### Exercise 5. Configuration with Many Optional Fields

A **NotificationConfig** has **emailSubject?**, **smsText?**, **pushTitle?**, **smtpHost?**, **smsEndpoint?**, **deviceToken?**, and **mode?: string**.

**Hint:** Permits invalid states like SMS mode with only `smtpHost`. Split contracts by channel using discriminated unions and boundary validators; keep provider parameters in appropriate adapters/configs. Do not cram all config data into one engine with **`if (mode)`** checks.

### Exercise 6. Real Plugins Loaded at Runtime

A SaaS lets tenants install custom providers without rebuilding the service. The team wants a JSON file listing module names and channels.

**Hint:** Runtime config can be a real requirement. Enforce allowlists/trusted module sources, schemas/versions, capability declarations, startup validation, secret scoping, contract tests, observability, and rollbacks. Do not automatically treat runtime plugins as wrong, yet pay the verification cost in place of the compiler.

### Exercise 7. Two Similar Subclasses with Different Policies

Shipping-notification emails and marketing emails both render subject/body; someone wants to share `GenericEmailHandler` with an **isMarketing** flag.

**Hint:** Inspect purposes and policies for consent, retries, unsubscribing, and auditing. Same data shape does not mean same rules. When reasons to change differ, separating policies/use cases can be clearer even if both share `EmailGateway`.

### Exercise 8. Tests Pass Yet Production Breaks

Unit tests for `EmailHandler`/`SmsHandler` pass, yet runtime loads **`SMS_PROVIDER=smtp`** and the app boots successfully.

**Hint:** TypeScript does not check environment variables. Parse and validate at startup, reject incompatible providers, and integration-test the composition root/DI with real configs so it fails fast before serving traffic.

### Exercise 9. Risk of Breaking Public APIs

Subclasses **EmailNotification** and **SmsNotification** are inherited by SDK customers. The team wants to convert everything to a union type and delete the classes immediately.

**Hint:** Even if the new design is cleaner, deleting classes is a breaking change. Plan versioning, adapters/deprecation, contract tests, and migration; do not assume repo contents are all consumers. You can clean up internal wiring before removing public APIs.

### Exercise 10. Picking the Smallest Solution

An internal tool has exactly two export formats, each needing one function and no plugins. The team proposes **PluginRegistry + AbstractFactory + dynamic loading**.

**Hint:** **Two pure functions + an exhaustive switch** with tests may suffice, with less indirection and easy type-checking. Add registries/DI only when real dependencies or extension needs arise. Do not trade Parallel Inheritance Hierarchies for **Speculative Generality**.

## 24. Review Checklist Before Replacing Parallel Hierarchies

1. **Which hierarchies must change together?** Is there PR/feature history evidence?
2. **Are axes of variation genuinely independent?** At what contract level do renderers and transports swap separately?
3. **Where is pairing defined?** In types, at one composition root, or scattered across string names?
4. **What invalid states exist?** `EmailMessage` missing body, SMS with `emailAddress`, nonexistent keys?
5. **What errors will the compiler catch?** Unions, mapped registries, exhaustiveness, `strictFunctionTypes`?
6. **What must runtime validate?** JSON, env, plugins, credentials, schemas/versions, and capabilities?
7. **Do fallbacks have explicit contracts?** Or are they silently switching channels on bad config?
8. **Is the domain layer pulled into SDKs/infrastructure?** Who owns render, send, dispatch?
9. **Are public consumers affected?** Are migration plans and compatibility tests ready?
10. **Do tests guard against mispairing and bad configs?** Or do they only test each class in isolation?
11. **Are performance and operations observable?** Startup failures, p95, retries, provider errors, duplicate sends?
12. **Is the new option genuinely simpler?** Or did it trade visible classes for strings/`any` and one giant engine?

If you still cannot point out **who protects compatibility and where pairing happens**, do not rush to delete inheritance trees. Clarify invariants and contracts first, then pick the refactoring technique.

## 25. Summary

**Parallel Inheritance Hierarchies** signal that class families must extend along the same variant, driving up coupling and change costs. Composition, strategies, or typed registries can cut parallel growth, **only when they preserve explicit compatibility among data, renderers, and transports**.

Dropping subclasses in favor of **string keys, `Record<string, any>`, independent lookup tables, and silent fallbacks** can make designs harder to verify: bugs previously caught by types or structure now surface only when runtime executes that exact branch. For finite variants, favor **discriminated unions, per-channel handlers, explicit composition roots, exhaustive checking, and pairing tests**. For genuine runtime plugins, enforce **schemas/versions, validation, security, startup fail-fast, and contract tests**.

The goal of refactoring is not having the fewest class trees or zero switches. The goal is **every variant having an owner, incompatible pairs never being silently combined, misconfigurations failing early, and maintainers knowing exactly where to edit when new requirements arrive**—without replacing a visible parallel structure with an opaque implicit mechanism.
