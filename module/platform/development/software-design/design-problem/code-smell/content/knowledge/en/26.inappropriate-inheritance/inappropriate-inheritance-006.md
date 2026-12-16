# Splitting Interfaces or Adjusting Responsibility Boundaries When Appropriate

A `NotificationChannel` class promises that every channel can **send immediately**, **schedule delivery**, **cancel a schedule**, and **preview content**. The email channel has provider-native scheduling, whereas the in-app inbox only supports sending immediately. To make inheritance work, `InAppChannel` implements `schedule()` and `cancelScheduled()` by throwing `"Not supported"`. A use case takes `NotificationChannel` and calls `schedule()`, matching TypeScript signatures yet failing simply because it received an in-app channel.

This signals **Inappropriate Inheritance**: an `extends` relationship or shared type contract forces child objects to carry **capabilities, preconditions, or responsibilities they cannot genuinely fulfill**. The problem is not just "the parent class is too big": sometimes a feature sits in the wrong layer. Scheduling notifications may belong to a **job system**, not each delivery adapter; previewing belongs to a **content composition layer**, not transport.

The lesson **"Splitting Interfaces or Adjusting Responsibility Boundaries When Appropriate"** belongs to the **Inappropriate Inheritance** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains you to recognize code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery* using context, tests, and maintenance signals, and choose appropriate refactorings instead of mechanical edits.

**Learning goal:** spot bloated inheritance contracts, apply substitution and interface segregation principles to find accurate boundaries, distinguish **splitting interfaces** from **moving responsibilities to another layer**, design composition around real capabilities, test substitutability, and plan API migrations without silently changing behavior.

## 1. Signs of a Forced Inheritance Relationship

Question a hierarchy when you observe:

1. **Unsupported methods:** a subclass implements them with `throw new Error("Not supported")`, returns fake values, or intentionally skips the operation.
2. **Subtype-specific conditionals:** callers check `instanceof`, `kind`, or `supportsX` before calling a method promised by the parent.
3. **Inherited unused data/behavior:** a subclass receives fields, lifecycles, dependencies, or methods meant only for another type.
4. **Overrides that weaken or change contract meaning:** sharing the name `save` while one subclass only logs, defers without guarantees, or adds stronger preconditions.
5. **Small change in one capability forces edits across unrelated subclasses:** adding a method to base forces every subclass to add stubs.
6. **Parent class mixes multiple reasons to change:** transport, scheduling, rendering, auditing, and persistence all declared on one type.

**Not every exception violates substitution.** An email send failing due to network error is an operational error allowed by the send contract. `"Scheduling unsupported"` on an object advertised as `NotificationChannel` **can** violate substitution if the base contract promises all channels can schedule.

A small subclass inheriting only a few methods is not necessarily wrong either. Inspect **observable contracts and callers**, rather than concluding from unused method counts.

## 2. Three Complementary Principles: LSP, ISP, and Responsibility

### 2.1. Liskov Substitution Principle (LSP)

If `S` is declared a subtype of `T`, code using `T` must be able to receive `S` while keeping **everything T promised**: preconditions, postconditions, invariants, errors, and relevant side effects.

```ts
abstract class Channel {
  abstract schedule(message: string, atIso: string): Promise<string>;
}

async function scheduleReminder(channel: Channel): Promise<string> {
  return channel.schedule("Remember to review", "2027-01-10T09:00:00Z");
}
```

If `Channel` promises every implementation can schedule, yet a subtype throws `Unsupported`, substituting that subtype breaks an otherwise valid caller. The fix is not necessarily forcing the subtype to "pretend" to schedule; it may be **fixing the shared type contract**.

### 2.2. Interface Segregation Principle (ISP)

Callers should not be forced to depend on **operations they do not need**. Instead of one `send + schedule + cancel + preview` contract, split meaningful capabilities: **send now**, **schedule**, **cancel pending**, **preview**.

Yet ISP **does not mean every method must have its own interface**. Two operations sharing an invariant and the same consumer group can belong to one unified capability. Over-splitting yields pointless interfaces and clutters DI.

### 2.3. Single Responsibility and Ownership

Splitting interfaces is insufficient if responsibilities **still sit in the wrong layer**. For example, creating scheduled jobs involves job persistence, execution timing, cancellation, retries, and durability; it does not naturally belong as a method on every notification delivery provider.

| Question | LSP | ISP | Responsibility Boundary |
| --- | --- | --- | --- |
| "Can the subclass substitute for the parent without breaking the contract?" | Primary focus | Related | Related |
| "Must callers see methods they never use?" | Possibly | **Primary focus** | Possibly |
| "Which entity/adapter/service properly owns this capability?" | Does not decide alone | Does not decide alone | **Primary focus** |
| "Should we use composition instead of `extends`?" | Possibly | Possibly | Decided by ownership and lifecycle |

**Main lesson:** splitting interfaces fixes the **capability contract**; adjusting boundaries decides **who must execute that capability**. Do not conflate the two steps.

## 3. Running Case Specification: Sending and Scheduling Notifications

Assume an application has two channels:

- **Email:** provider supports immediate sending, native email scheduling, and canceling unsent scheduled emails.
- **In-app inbox:** system stores notifications into the app inbox, **with no scheduling/cancellation API on the inbox adapter**.
- **Message:** has `recipientId`, `subject`, `body`; validated at the boundary. Email adapter looks up addresses from `RecipientDirectory`.
- **Receipt:** successful delivery returns `deliveryId` and `channel`; receiving a receipt does not mean the user read the email.
- **Scheduling:** if the product wants scheduling **across both channels**, jobs must be persisted and a worker runs at due time. This is a new requirement needing separate design from the email provider's native scheduling.
- **Cancellation:** applies only to jobs **still in pending state**. If already dispatched, return non-cancelable status; do not promise recalling already-sent notifications.

The TypeScript snippets below are self-contained per design version. **Do not put identically named classes/types from "before" and "after" in the same module.** Production operational rules (delivery guarantees, deduplication, timezones, retries, authorization) require their own contracts and integration tests.

### Contracts to Protect

| Behavior | Expectation |
| --- | --- |
| Send email immediately | Correct recipient, subject/body, receipt `channel: "email"` |
| Send in-app immediately | Writes to the right recipient's inbox, receipt `channel: "in_app"` |
| Legacy native email scheduling | Only the email provider has this capability |
| New cross-channel scheduling | Saves job, does not call sender at schedule time |
| Worker executes due job | Calls the matching channel's sender from the job |
| Cancel job | Deletes/marks unrunnable only if still pending |
| Preview | Prepares content for display without sending |

## 4. Before Design: Parent Class Promises Too Many Capabilities

### 4.1. Types and Base Class

```ts
type ChannelKind = "email" | "in_app";

type NotificationMessage = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

type DeliveryReceipt = Readonly<{
  deliveryId: string;
  channel: ChannelKind;
}>;

abstract class NotificationChannel {
  abstract send(message: NotificationMessage): Promise<DeliveryReceipt>;
  abstract schedule(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
  abstract cancelScheduled(scheduleId: string): Promise<void>;
  abstract preview(message: NotificationMessage): string;
}

type LegacyEmailProvider = {
  sendNow(message: NotificationMessage): Promise<string>;
  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
  cancelEmail(scheduleId: string): Promise<void>;
};

type LegacyInboxStore = {
  put(message: NotificationMessage): Promise<string>;
};
```

### 4.2. Email Supports All Base-Required Operations

```ts
class EmailChannel extends NotificationChannel {
  constructor(private readonly provider: LegacyEmailProvider) {
    super();
  }

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const deliveryId = await this.provider.sendNow(message);
    return { deliveryId, channel: "email" };
  }

  schedule(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string> {
    return this.provider.scheduleEmail(message, sendAtIso);
  }

  cancelScheduled(scheduleId: string): Promise<void> {
    return this.provider.cancelEmail(scheduleId);
  }

  preview(message: NotificationMessage): string {
    return message.subject + ": " + message.body;
  }
}
```

### 4.3. In-App Forced to Inherit Unsupported Methods

```ts
class InAppChannel extends NotificationChannel {
  constructor(private readonly inbox: LegacyInboxStore) {
    super();
  }

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const deliveryId = await this.inbox.put(message);
    return { deliveryId, channel: "in_app" };
  }

  async schedule(
    _message: NotificationMessage,
    _sendAtIso: string
  ): Promise<string> {
    throw new Error("In-app scheduling not supported");
  }

  async cancelScheduled(_scheduleId: string): Promise<void> {
    throw new Error("In-app cancellation not supported");
  }

  preview(message: NotificationMessage): string {
    return message.subject + ": " + message.body;
  }
}
```

**Valid TypeScript signatures do not mean a valid business contract.** `InAppChannel` has all methods required to extend `NotificationChannel`, yet fails the scheduling and cancellation promises. Sites using only `send` work fine; failures surface when callers rely on the unsuitable parts of the base.

### 4.4. Reproducing the Substitutability Violation

```ts
async function planReminder(
  channel: NotificationChannel,
  message: NotificationMessage,
  sendAtIso: string
): Promise<string> {
  return channel.schedule(message, sendAtIso);
}

// EmailChannel: can schedule via provider.
// InAppChannel: Promise rejects despite having the same NotificationChannel type.
```

Under the current contract, callers cannot tell from `NotificationChannel` alone whether `schedule` is supported. One could scatter `if (channel instanceof InAppChannel)` everywhere, yet that **spreads subtype knowledge across callers** instead of fixing the capability contract.

## 5. Verifying With Tests and a Substitution Matrix

### 5.1. Test Exposing the Base Class Weakness

```ts
import { expect, it } from "vitest";

it("in-app does not satisfy base scheduling promise", async () => {
  const inbox: LegacyInboxStore = {
    async put() {
      return "INBOX-01";
    },
  };
  const channel: NotificationChannel = new InAppChannel(inbox);

  const message: NotificationMessage = {
    recipientId: "U-01",
    subject: "Review",
    body: "Please check your order",
  };

  await expect(
    planReminder(channel, message, "2027-02-01T09:00:00Z")
  ).rejects.toThrow("In-app scheduling not supported");
});
```

This is a **characterization test** highlighting the flaw in the old design. Throwing `Unsupported` should not be treated as desirable long-term behavior with tests confirming it in every caller. After refactoring, send-only use cases **no longer see** `schedule`; scheduling use cases receive a dependency that truly has that capability.

### 5.2. Pre-Refactor Substitution Table

| Call via `NotificationChannel` | Email | In-app | Assessment |
| --- | --- | --- | --- |
| `send(message)` | Executes | Executes | Genuine shared capability. |
| `schedule(message, at)` | Provider supports | Throws unsupported | Base contract promises too broadly. |
| `cancelScheduled(id)` | Provider supports | Throws unsupported | Not substitutable in cancellation use cases. |
| `preview(message)` | Joins subject/body | Joins subject/body | Valid result, yet likely **wrong responsibility layer**. |

**One smell can have multiple root causes.** `schedule` and `cancel` expose LSP/ISP flaws; `preview` mixes presentation logic into transport even though every subclass can implement it.

### 5.3. What Is Not Evidence?

- **Not** every `throw` indicates wrong inheritance: network failures, invalid inputs, or permission denied may belong to the shared contract.
- **Not** every large interface is bad: if every implementation genuinely satisfies all capabilities and consumers need that bundle, it can fit.
- **Not** having multiple implementations already is not a prerequisite for an interface: a port isolating infrastructure can add value even with one current adapter.
- **Not** lacking a second implementation is no excuse to draw speculative hierarchies "for extensibility": that can be premature generalization.

## 6. Responsibility Map: Which Capability Belongs to Whom?

Before turning `extends` into `implements`, build an ownership table:

| Operation | Knowledge/Data Sources Needed | Reasonable Owner |
| --- | --- | --- |
| Send email now | Recipient directory, email provider, message | **Email sender adapter** |
| Write notification to inbox | Recipient ID, inbox store | **In-app sender adapter** |
| Schedule **native** email | Email provider's schedule API | **Dedicated email adapter capability** |
| Schedule **multi-channel** notification | Job queue, due time, channel, payload | **Scheduling service/application boundary** |
| Cancel unrun shared job | Pending job state and cancel permission | **Job scheduler** |
| Execute due job | Job, sender registry, retry/ack | **Worker/dispatcher** |
| Preview text | Rendering/template/locale rules | **Renderer/presentation service** |
| Verify user may send | Access permissions and use-case rules | **Use case/authorization boundary** |

Diagram:

```mermaid
flowchart TD
    U["Send-now use case"] --> S["NotificationSender"]
    S --> EM["EmailSender"]
    S --> IA["InAppSender"]
    EM --> EP["Email provider"]
    IA --> IP["Inbox store"]
    Q["Schedule use case"] --> SQ["NotificationScheduler"]
    SQ --> J["Job queue"]
    J --> W["Worker when due"]
    W --> S
    V["Preview UI"] --> R["NotificationPreviewRenderer"]
```

**Do not put every box in the diagram into production immediately just for "clean architecture."** If the app only sends immediately, two senders suffice. Scheduling and workers appear only when the requirement is confirmed; durability, versioning, and delivery semantics must be designed first.

## 7. Refactor Step One: Extract the Shared Sending Interface

First, keep **the behavior actually shared by both email and in-app**. Callers needing immediate sending accept a small port.

### 7.1. Shared Contract and Specialized Infrastructure

```ts
export type ChannelKind = "email" | "in_app";

export type NotificationMessage = Readonly<{
  recipientId: string;
  subject: string;
  body: string;
}>;

export type DeliveryReceipt = Readonly<{
  deliveryId: string;
  channel: ChannelKind;
}>;

export interface NotificationSender {
  send(message: NotificationMessage): Promise<DeliveryReceipt>;
}

export type RecipientDirectory = {
  emailOf(recipientId: string): Promise<string>;
};

export type EmailTransport = {
  sendEmail(
    address: string,
    subject: string,
    body: string
  ): Promise<string>;
};

export type InboxWriter = {
  put(
    recipientId: string,
    subject: string,
    body: string
  ): Promise<string>;
};
```

**Note:** this is the **new version** replacing the types in Section 4, not co-located in the same module as the old code. `NotificationSender` promises no scheduler, cancellation, or preview; it describes only what every sender in this case can do.

### 7.2. Two Implementations Accepting Only Needed Dependencies

```ts
export class EmailSender implements NotificationSender {
  constructor(
    private readonly recipients: RecipientDirectory,
    private readonly transport: EmailTransport
  ) {}

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const address = await this.recipients.emailOf(message.recipientId);
    const deliveryId = await this.transport.sendEmail(
      address, message.subject, message.body
    );
    return { deliveryId, channel: "email" };
  }
}

export class InAppSender implements NotificationSender {
  constructor(private readonly inbox: InboxWriter) {}

  async send(message: NotificationMessage): Promise<DeliveryReceipt> {
    const deliveryId = await this.inbox.put(
      message.recipientId, message.subject, message.body
    );
    return { deliveryId, channel: "in_app" };
  }
}
```

Both senders have **different dependencies**, rather than subclasses forced to inherit a shared provider, queue, and renderer. No `instanceof` is needed to know whether `send` works: every instance received via `NotificationSender` promises that operation.

In a real application, the Email adapter needs provider error mapping, email address validation, sensitive-data handling, and retries per contract. The example stays scoped to **separation of capabilities** rather than modeling a full mail system.

### 7.3. Consumer Code Knows Only What It Needs

```ts
export async function sendWelcomeMessage(
  sender: NotificationSender,
  recipientId: string
): Promise<DeliveryReceipt> {
  return sender.send({
    recipientId,
    subject: "Welcome",
    body: "Your account is ready",
  });
}
```

This use case does not care whether the channel is email or in-app. More importantly, it has no access to call `schedule` or `cancelScheduled` on `sender`. Capabilities outside the caller's needs **no longer sit on the interface it depends on**.

## 8. Refactor Step Two: Separate Capability, Without Pretending All Channels Have It

Suppose a legacy consumer **genuinely needs native email scheduling via the provider API**. Keep that capability via a dedicated port:

```ts
export interface NativeEmailScheduling {
  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;

  cancelEmailSchedule(scheduleId: string): Promise<void>;
}

export type EmailSchedulingTransport = {
  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
  cancelEmail(scheduleId: string): Promise<void>;
};

export class NativeEmailScheduler implements NativeEmailScheduling {
  constructor(private readonly provider: EmailSchedulingTransport) {}

  scheduleEmail(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string> {
    return this.provider.scheduleEmail(message, sendAtIso);
  }

  cancelEmailSchedule(scheduleId: string): Promise<void> {
    return this.provider.cancelEmail(scheduleId);
  }
}
```

**Why not put `NativeEmailScheduling` on `InAppSender`?** Because no corresponding capability exists in the inbox adapter. Consumers needing immediate delivery take `NotificationSender`; consumers needing native email scheduling take `NativeEmailScheduling`. If an adapter genuinely implements multiple capabilities, TypeScript allows `implements` on multiple interfaces without forcing other adapters to follow.

An intersection of capabilities can also be valid when a real caller needs both:

```ts
type EmailSendAndSchedule =
  NotificationSender & NativeEmailScheduling;
```

Use an intersection type like this only if an object genuinely implements **both contracts** with matching semantics. Do not introduce an intersection type merely to mimic an old bloated hierarchy.

### Common Pitfall: Using Capability Flags Instead of Contracts

```ts
// Signal worth investigating if spread across many callers:
if (channel.kind === "email") {
  await channel.schedule(message, sendAtIso);
} else {
  // Skip or throw Unsupported.
}
```

This snippet **sketches the old API**, not recommended code. A capability flag can make sense at a **strategy-selection boundary**, yet if many callers branch on subtype to dodge base methods, the abstraction has lost its point. Prefer delivering **the right-capability dependency** to the use case and placing channel selection in the layer that owns selection.

## 9. Refactor Step Three: Move Multi-Channel Scheduling to the Right Boundary

Suppose the product confirms a requirement for **scheduled notifications across both email and in-app**. There is no need to add `schedule()` to every sender: the system can persist a **job** and have a worker call `send()` when due.

**This is a functional/operational extension**, not a pure refactor. Email provider native scheduling and application job scheduling may differ in timing, durability, cancellation, retries, and observability. Design and accept them separately.

### 9.1. Job and Queue Contracts

```ts
export type ScheduledNotificationJob = Readonly<{
  channel: ChannelKind;
  message: NotificationMessage;
  sendAtIso: string;
}>;

export interface PendingNotificationQueue {
  enqueue(job: ScheduledNotificationJob): Promise<string>;
  cancelIfPending(jobId: string): Promise<boolean>;
}

export class NotificationScheduler {
  constructor(private readonly queue: PendingNotificationQueue) {}

  schedule(job: ScheduledNotificationJob): Promise<string> {
    // Outer boundary must validate ISO time, permissions, and policies.
    return this.queue.enqueue(job);
  }

  cancel(jobId: string): Promise<boolean> {
    // false: job is no longer pending or does not exist per queue contract.
    return this.queue.cancelIfPending(jobId);
  }
}
```

`schedule` does not invoke email/inbox senders immediately. It delegates **recording a scheduled intent** to the queue. `cancel` cancels only if the job remains pending under the queue contract. Never treat `cancelIfPending() === true` as recalling an already-sent email.

In production, the queue needs **durable persistence**, pending/leased/completed states, worker crash handling, authorization, and timezone handling; this example illustrates the **design boundary**, not a complete job scheduler.

### 9.2. Worker Relies Only on the Shared Send Capability

```ts
export type SenderRegistry = Readonly<
  Record<ChannelKind, NotificationSender>
>;

export function dispatchScheduledJob(
  job: ScheduledNotificationJob,
  senders: SenderRegistry
): Promise<DeliveryReceipt> {
  return senders[job.channel].send(job.message);
}
```

A worker calls this **only after the job is due and claimed under the queue contract**. The code intentionally omits ack/retry/lease: those belong to worker operations. If the queue delivers the same job twice, calling `dispatchScheduledJob` twice can send duplicates. **Splitting interfaces does not create exactly-once delivery.**

### 9.3. Place Preview Where Presentation Is Owned

```ts
export function previewPlainText(message: NotificationMessage): string {
  return message.subject + ": " + message.body;
}
```

A pure function like this fits better if screens need plain-text previews regardless of channel. If email previews require HTML with custom templates and CSS, place that in an **email renderer/template service** or preview adapter with an explicit contract, rather than placing everything on the base sender just because email and in-app both have a subject.

## 10. Tests After Refactoring: Which Capabilities Are Real?

### 10.1. Immediate Sending Through One Shared Contract

```ts
import { expect, it } from "vitest";
import {
  EmailSender, InAppSender, sendWelcomeMessage,
} from "./notification-sending";

it("email sender uses directory and transport, returns email receipt", async () => {
  const calls: string[] = [];

  const sender = new EmailSender(
    {
      async emailOf(recipientId) {
        calls.push("lookup:" + recipientId);
        return "reader@example.test";
      },
    },
    {
      async sendEmail(address, subject, body) {
        calls.push("send:" + address);
        expect(subject).toBe("Welcome");
        expect(body).toBe("Your account is ready");
        return "EMAIL-01";
      },
    }
  );

  const result = await sendWelcomeMessage(sender, "U-01");

  expect(result).toEqual({
    deliveryId: "EMAIL-01",
    channel: "email",
  });
  expect(calls).toEqual([
    "lookup:U-01", "send:reader@example.test",
  ]);
});

it("in-app sender writes to inbox without needing email directory", async () => {
  const written: string[] = [];

  const sender = new InAppSender({
    async put(recipientId, subject, body) {
      written.push(recipientId + "/" + subject + "/" + body);
      return "INBOX-01";
    },
  });

  const result = await sendWelcomeMessage(sender, "U-02");

  expect(result).toEqual({
    deliveryId: "INBOX-01",
    channel: "in_app",
  });
  expect(written).toEqual([
    "U-02/Welcome/Your account is ready",
  ]);
});
```

Both tests exercise **the same `sendWelcomeMessage` use case**, without `instanceof` and without ever assuming in-app has a scheduler. When adopting in a project, export/import Section 7's interfaces/types appropriately; the code is the **after** implementation independent of Section 4's parent class.

### 10.2. Scheduling Does Not Send Before Due Time

```ts
import { expect, it, vi } from "vitest";
import {
  NotificationScheduler,
  dispatchScheduledJob,
} from "./notification-scheduling";

it("schedule only enqueues job; worker performs send", async () => {
  const queued: ScheduledNotificationJob[] = [];
  const send = vi.fn(async (_message: NotificationMessage) => ({
    deliveryId: "INBOX-02",
    channel: "in_app" as const,
  }));

  const scheduler = new NotificationScheduler({
    async enqueue(job) {
      queued.push(job);
      return "JOB-01";
    },
    async cancelIfPending() {
      return false;
    },
  });

  const message: NotificationMessage = {
    recipientId: "U-02",
    subject: "Check order",
    body: "Your shipment is ready",
  };

  const job: ScheduledNotificationJob = {
    channel: "in_app",
    message,
    sendAtIso: "2027-02-01T09:00:00Z",
  };

  const id = await scheduler.schedule(job);
  expect(id).toBe("JOB-01");
  expect(queued).toEqual([job]);
  expect(send).not.toHaveBeenCalled();

  // Simulates worker having claimed the job when due.
  const receipt = await dispatchScheduledJob(queued[0], {
    email: {
      async send() {
        throw new Error("Wrong channel selected");
      },
    },
    in_app: { send },
  });

  expect(receipt).toEqual({
    deliveryId: "INBOX-02", channel: "in_app",
  });
  expect(send).toHaveBeenCalledOnce();
  expect(send).toHaveBeenCalledWith(message);
});
```

This test does not wait in real time: it confirms **scheduler and dispatcher hold distinct responsibilities**. It **does not test durability, due-time precision, retries, or exactly-once**—those need integration/contract tests against a real queue.

### 10.3. Cancellation Applies Only to Pending Jobs

```ts
it("cancel returns false when job is no longer pending", async () => {
  const canceled: string[] = [];
  const scheduler = new NotificationScheduler({
    async enqueue() {
      return "JOB-02";
    },
    async cancelIfPending(jobId) {
      canceled.push(jobId);
      return false;
    },
  });

  const result = await scheduler.cancel("JOB-02");
  expect(result).toBe(false);
  expect(canceled).toEqual(["JOB-02"]);
});
```

To test that cancellation genuinely stops dispatch, build a fake queue with pending/claimed states and verify the worker never receives canceled jobs. A standalone `cancel` returning `true` does not prove a distributed system canceled before sending.

## 11. When Is Splitting Interfaces Enough? When Must Ownership Change?

| Context | Preferred Direction | Why |
| --- | --- | --- |
| A parent class has `read` and `write`; read-only consumers exist | Split `Reader` / `Writer` if contracts truly differ | Callers are not forced to depend on write operations. |
| An adapter can send but lacks native scheduling | Keep `NotificationSender` separate from `NativeEmailScheduling` | Does not advertise capabilities a subtype lacks. |
| All channels need scheduling under one product rule | Put scheduler at application/job boundary | Scheduling is orchestration/time management, not a mandatory sender API. |
| Preview depends on templates and locales | Renderer/presentation service | Do not mix presentation with delivery I/O. |
| Two subtypes share a stable algorithm with shared invariants | Can keep abstract base/Template Method | Inheritance fits when substitutability is real and variation is intentional. |
| Only want to reuse a few utility lines | Composition or pure functions, not necessarily `extends` | "Sharing code" is not "being a kind of." |
| External clients still rely on old base | Compatibility adapter/deprecation | Avoid unexpectedly deleting or changing method meanings. |
| A domain class inherits repository/gateway/I/O | Move I/O to application/adapters; inject suitable ports | Entities should not become hubs of external systems. |

**Splitting interfaces fits when the issue is an overly wide contract surface.** **Adjusting boundaries fits when a capability belongs to a different object or layer.** Both can be combined, or **either one** chosen based on evidence.

## 12. Migration Plan Without Breaking Consumers

A real refactor may span multiple steps:

1. **Inventory callers of each method.** Who only calls `send`? Who uses native `schedule`? Who calls `cancel`? Who relies on `preview`? Are there external consumers outside the repository?
2. **Write characterization tests** for outputs and errors published by the contract, especially active callers of EmailChannel.
3. **Introduce the small `NotificationSender` contract first**, migrating send-only callers to the new port without altering native scheduling yet.
4. **Extract email scheduling into an actual capability.** Keep compatibility adapters for legacy consumers if needed; never force InAppSender to throw Unsupported.
5. **If multi-channel scheduling is requested**, design the job queue and worker as a distinct feature with acceptance tests for due times, cancel authority, retries, and operations.
6. **Move preview to a renderer** if display rules belong there; preserve the old format during structure-only steps.
7. **Migrate public APIs deliberately:** deprecation notices, versioning, docs, contract tests, and an approved end-of-support date.
8. **Remove the old hierarchy only after callers have migrated**, avoiding a wrapper layer that never gets retired.

### Do Not Call Every Change Here a "Pure Refactoring"

| Change | Behavior-Preserving? | Must Verify |
| --- | --- | --- |
| Send-only callers move to `NotificationSender` | Potentially, if adapters preserve input/output/errors | Sending tests and receipt mapping. |
| Move `preview` to pure function keeping format | Potentially | Output strings, encoding, and side effects. |
| Email switches from native scheduling to app queue | **Not automatically** | Timing, durability, cancel, retries, legacy job migration. |
| Replace Unsupported exception with immediate-send fallback | **No** | Could send prematurely against user intent. |
| Remove method from public abstract class | **API change** | Consumers/versioning/compatibility. |
| Provide forwarding legacy adapter for unmigrated clients | May be a needed interim contract | Sunset timeline, errors, telemetry, Middle Man risk. |

The aim is **gradual migration** that removes wrong capabilities without secretly altering the sending or cancellation rules of a live system.

## 13. Substitutability and Interfaces in TypeScript: Limitations

TypeScript uses **structural typing** for interfaces: an object matching the method shape satisfies the interface even without explicitly declaring `implements`.

```ts
interface Sender {
  send(text: string): Promise<void>;
}

const sender: Sender = {
  async send(text) {
    // Perform operation with text.
    void text;
  },
};
```

Types allow callers to invoke `send`, yet **do not verify runtime semantics**. A method implemented as `throw new Error("not supported")` still type-checks; contracts must be verified by tests and design.

### Does Adding a Question Mark `?` to Methods Solve It?

```ts
interface TooBroadChannel {
  send(message: NotificationMessage): Promise<DeliveryReceipt>;
  schedule?(
    message: NotificationMessage,
    sendAtIso: string
  ): Promise<string>;
}
```

Optional properties can **accurately describe presence/absence** at a dynamic plugin boundary, yet:

- Callers needing `schedule` must check its existence.
- The "schedulable" promise is no longer guaranteed by `TooBroadChannel` alone.
- When most use cases require a definite capability, **injecting a dedicated port** is usually clearer.
- If capability discovery is a genuine product trait, define selection/display rules at the proper boundary; do not treat optional methods as the default cure for every hierarchy.

### Preconditions and Postconditions Matter Too

A subtype must not secretly **strengthen preconditions** compared to its base. For instance, if `Sender.send` accepts any `NotificationMessage` validated under the shared contract, an implementation that silently accepts only `recipientId` starting with `"VIP-"` breaks callers using `Sender` unexpectedly. Or if the base promises returning a receipt after provider acceptance, a subtype returning a fake ID before recording it fails the postcondition.

**Distinguish domain responsibility from infrastructure quirks:** a sender may fail from contract-covered operational errors, yet must not **silently redefine `send`** just to satisfy an interface.

## 14. When Inheritance Remains Appropriate

Do not turn this lesson into "composition is always better than inheritance." Inheritance makes sense when:

- There is a meaningful **is-a** relationship, not merely code reuse.
- The parent class models **a genuinely shared contract** met by every subtype.
- Variants replace only a **step designed for overriding**; shared invariants and algorithm ordering remain protected.
- There are no "unsupported" methods on valid usage paths.
- Contract tests written against the base pass across all subtypes.
- Adding subtypes or editing the base does not force swarms of subclasses to write meaningless stubs.

For example, a base class providing **shared validation rules** for senders that already share behavior can be reasonable if dependencies and invariants are genuinely shared. Yet two senders both needing `trimSubject` is insufficient reason to build a hierarchy; a **shared pure function** may be simpler.

### The "Refused Bequest" Code Smell

*Refused Bequest* occurs when a subclass inherits assets from a superclass and refuses to use a major portion. It often accompanies inappropriate inheritance: overriding to throw, disabling methods, or carrying unused state. **Do not merely delete unused methods** if the subtype has a flawed "is-a" model; re-evaluate hierarchy boundaries as well.

### Do Not Turn Composition Into a New Middle Man

```ts
class NotificationService {
  constructor(private readonly sender: NotificationSender) {}

  send(message: NotificationMessage): Promise<DeliveryReceipt> {
    return this.sender.send(message);
  }
}
```

This wrapper **can be redundant** if it only forwards calls and no consumer needs a separate contract. Yet if `NotificationService` genuinely serves as a boundary enforcing authorization, audit policies, or a stable API, it has value. Even after removing inheritance, ask **what each class in the new structure actually owns**.

## 15. Diagnostic and Decision Flow

```mermaid
flowchart TD
    A["Subclass must stub, throw Unsupported, or alter base meaning"] --> B["Write down base contract and use cases"]
    B --> C["Build subtype × capability matrix"]
    C --> D{"Do all subtypes meet one shared contract?"}
    D -- "Yes" --> E["Keep base if is-a and invariants are genuine"]
    D -- "No" --> F{"Does capability belong to the same object?"}
    F -- "Yes, for only some subtypes" --> G["Split interfaces by capability, use composition"]
    F -- "No, belongs to another workflow/infra" --> H["Move to service/port with proper owner"]
    E --> I["Test contracts, errors, and side effects"]
    G --> I
    H --> I
    I --> J{"Do consumers/APIs and behavior stay right?"}
    J -- "Not yet" --> K["Investigate discrepancies, migrate, or revert"]
    K --> B
    J -- "Yes" --> L["Review diff, document boundaries, and stop"]
```

### Step-by-Step Operational Checklist

1. **List methods of the base and all relevant subclasses**; mark implemented, stubbed, throwing Unsupported, or semantically altered methods.
2. **Identify which capabilities callers need.** Are send-only use cases forced to see scheduling?
3. **Write the contract in plain sentences.** When does `send` finish, what does it return, what side effects occur, what errors are valid?
4. **Verify substitutability.** Run the exact same contract tests across subtypes rather than loosening assertions per subtype to hide bugs.
5. **Determine ownership and lifecycle.** Sending belongs to transport; multi-channel scheduling belongs to the job system; preview belongs to renderer?
6. **Pick the smallest refactor.** Split one shared send port, one specialized capability, or move one responsibility. You do not have to delete every class.
7. **Inspect dependency direction afterward.** Must the domain import email SDKs or queue vendors? Did circular imports or Long Parameter Lists appear?
8. **Preserve public APIs while unmigrated.** Consider a compatibility adapter with a clear sunset timeline.
9. **Check operational failures and consequences.** Do provider errors, pending jobs, cancellation, retries, and I/O ordering preserve contracts?
10. **Reassess complexity.** Do new interfaces have real consumers? Is one class sufficient or are we generalizing prematurely?
11. **Stop at clear boundaries.** Do not build an entire plugin platform when the product sends only one kind of notification.

## 16. Signals and Metrics Not to Use Mechanically

| Signal | Helps Detect | Cannot Prove |
| --- | --- | --- |
| Count of `throw Unsupported` methods in subtypes | Overly wide base contract or forced subtype. | Which layer owns the capability. |
| Count of overrides not calling base | Possible unsuitable inherited algorithm. | Overrides are normal in Template Method. |
| Count of unused subclass dependencies | Base may mix incompatible lifecycles/ports. | Dependencies used via base can still be valid. |
| Count of callers checking `instanceof` | Polymorphism fails real consumer needs. | One boundary dispatch point may be intentional. |
| Files edited when adding a subtype | Hard-to-extend base/interfaces. | Valid new APIs also require intentional integration edits. |
| Method count in an interface | Suggests reviewing ISP. | There is no threshold "over 5 methods is wrong." |
| Interface count after refactoring | Risk of over-fragmentation. | Real plugin systems may need many explicit contracts. |
| Bugs from unsupported capabilities or wrong ordering | Concrete evidence of harm. | Zero reported bugs does not prove design safety. |
| Shared contract tests across subtypes | Proves behavior on tested scenarios. | Does not guarantee all runtime/infrastructure scenarios. |

**The primary measure is responsibility and substitutability**, not class count. A system with few classes and wrong interfaces remains hard to maintain; a system with multiple well-scoped ports can be easy to verify, or conversely noisy if filled with speculative abstractions.

## 17. Common Mistakes When "Fixing" Inheritance

**Changing `extends` to `implements` while keeping the giant interface.** Classes no longer inherit implementation, yet are still forced to carry unsupported `schedule` and `cancel`. The capability issue remains unsolved.

**Turning unsupported methods into no-ops.** Callers think a schedule was canceled when nothing happened; this silent semantic bug is worse than a clear exception.

**Returning fake IDs for an unexecuted operation.** A success receipt must carry a defined meaning, never faked just to make tests pass.

**Adding `instanceof` to every caller.** This scatters subtype knowledge and increases coupling. If subtype selection is real domain logic, put it at one clear strategy-selection boundary.

**Making every sender manage its own job queue.** That duplicates deadline/retry/cancel logic across adapters and fragments operational responsibility.

**Using optional methods for everything.** Callers must probe capabilities and error paths; acceptable for plugin discovery, poor substitute for dedicated ports.

**Forcing every subtype to support every capability for "uniformity."** Fake uniformity breaks LSP; unifying around the **smallest genuine shared interface** actually helps.

**Moving logic to an unowned intermediary service.** Dropping the hierarchy only to build a forwarding `CommonManager` holding many dependencies breeds *Middle Man*.

**Swapping native scheduling for a job queue and calling it a safe refactor.** Timing, cancellation, durability, and retries can change dramatically.

**Forgetting out-of-codebase consumers.** Removing public methods, altering constructors, or changing DTOs can break external SDKs/clients even when internal unit tests pass.

**Testing only the happy path.** Tests for successful sends fail to verify network errors, unsupported capabilities, claimed jobs, or cancel races with workers.

**Prematurely generalizing into a plugin framework.** With two senders and one job queue, small ports and scoped factories/contexts suffice; no need for service locators, dynamic registries, and consumerless abstract layers.

## 18. Exercise: A ReportOutput That Must Both Format and Publish

An application currently has this hierarchy:

```ts
type ReportRow = Readonly<{
  orderId: string;
  amountVnd: number;
}>;

abstract class ReportOutput {
  abstract render(rows: readonly ReportRow[]): string;
  abstract upload(content: string): Promise<string>;
  abstract revoke(publicationId: string): Promise<void>;
}

class LocalCsvPreview extends ReportOutput {
  render(rows: readonly ReportRow[]): string {
    return rows.map(row =>
      row.orderId + "," + row.amountVnd
    ).join("\n");
  }

  async upload(_content: string): Promise<string> {
    throw new Error("Local preview cannot upload");
  }

  async revoke(_publicationId: string): Promise<void> {
    throw new Error("Local preview cannot revoke");
  }
}

type ReportPublisherGateway = {
  upload(content: string): Promise<string>;
  revoke(publicationId: string): Promise<void>;
};

class CloudCsvOutput extends ReportOutput {
  constructor(private readonly gateway: ReportPublisherGateway) {
    super();
  }

  render(rows: readonly ReportRow[]): string {
    return rows.map(row =>
      row.orderId + "," + row.amountVnd
    ).join("\n");
  }

  upload(content: string): Promise<string> {
    return this.gateway.upload(content);
  }

  revoke(publicationId: string): Promise<void> {
    return this.gateway.revoke(publicationId);
  }
}
```

**Assumptions:** `render` produces simple CSV; demo data has no commas, quotes, or newlines in IDs. This is a **responsibility-boundary exercise**, not a production CSV encoder. Local preview needs only formatting; cloud workflow needs formatting and publishing; revoking a published report is a separate capability.

### Practice Questions

1. Which methods of `LocalCsvPreview` show LSP/ISP symptoms? Is every exception in `upload` a violation?
2. Distinguish two reasons to change: **CSV rendering format** and **cloud upload/revoke API**. Are they one responsibility?
3. Should `render` be moved into `ReportPublisherGateway` to keep things "tidy"? Why or why not?
4. Propose **just-enough** interfaces for a preview-only use case and a cloud-publishing use case.
5. Write an orchestration function that renders content then uploads without making the formatter aware of the gateway.
6. Test that generating a preview **does not upload**, while publishing sends the exact content once and returns the ID.
7. If revoking publications is needed, should every formatter be forced to have `revoke`?
8. If the cloud upload succeeds yet the service throws before returning the ID, does splitting interfaces alone solve idempotency/transactions?

### Suggested Solution: Split Contracts, Assign Right Owners

```ts
type ReportFormatter = {
  render(rows: readonly ReportRow[]): string;
};

type PublicationWriter = {
  upload(content: string): Promise<string>;
};

type PublicationRevoker = {
  revoke(publicationId: string): Promise<void>;
};

class CsvFormatter implements ReportFormatter {
  render(rows: readonly ReportRow[]): string {
    return rows.map(row =>
      row.orderId + "," + row.amountVnd
    ).join("\n");
  }
}

async function publishReport(
  rows: readonly ReportRow[],
  formatter: ReportFormatter,
  publisher: PublicationWriter
): Promise<string> {
  const content = formatter.render(rows);
  return publisher.upload(content);
}
```

In this version:

- Preview UI takes only `ReportFormatter` and calls `render(rows)`.
- Publish use case takes `ReportFormatter` **and** `PublicationWriter`, choosing when to upload.
- Revoke sits on `PublicationRevoker` for callers genuinely authorized to revoke.
- `CsvFormatter` takes no gateway dependency, carries no unsupported methods, and never pretends to upload.
- The cloud adapter can implement `PublicationWriter` and `PublicationRevoker` where capabilities match; no need to subclass `CsvFormatter`.

### Illustrative Tests

```ts
import { expect, it, vi } from "vitest";

it("preview only formats without depending on upload", () => {
  const formatter = new CsvFormatter();
  const rows: ReportRow[] = [
    { orderId: "ORD-01", amountVnd: 125_000 },
    { orderId: "ORD-02", amountVnd: 75_000 },
  ];

  expect(formatter.render(rows)).toBe(
    "ORD-01,125000\nORD-02,75000"
  );
});

it("publish uploads exactly once after formatting", async () => {
  const upload = vi.fn(async (_content: string) => "PUB-01");
  const formatter = new CsvFormatter();

  const id = await publishReport(
    [{ orderId: "ORD-03", amountVnd: 100_000 }],
    formatter,
    { upload }
  );

  expect(id).toBe("PUB-01");
  expect(upload).toHaveBeenCalledOnce();
  expect(upload).toHaveBeenCalledWith("ORD-03,100000");
});
```

Tests assume `ReportRow` and implementations are in scope or properly exported/imported. If a real system requires CSV escaping, encoding, and security, add dedicated tests; this lesson does not turn `join("\n")` into a complete CSV export solution.

**Questions 7–8:** `revoke` belongs to the publication store's capability, not the formatter. Splitting interfaces does not guarantee an upload is recorded properly under timeouts or when the server processed the request before the client dropped the response. You need idempotency keys, business states, and retry/compensation under the real contract.

## 19. Checklist: Split Interfaces or Adjust Boundaries?

1. **What does the parent promise?** List every method, precondition, postcondition, and permitted error clearly.
2. **Must any subtype `throw Unsupported` or no-op?** Why is it still treated as a subtype?
3. **Which capabilities do callers actually need?** Are they forced to depend on unused operations?
4. **Is LSP preserved?** Can one implementation substitute for another through the base contract without changing caller logic?
5. **Is the issue an overly broad interface or misplaced ownership?** Does splitting interfaces actually put responsibilities in the right place?
6. **Does the behavior belong to an entity, domain policy, application service, adapter, or worker?** Is timing/I/O logic mixed into transport?
7. **Can composition or pure functions replace inheritance?** Are needed shared invariants still preserved?
8. **Is this a real capability or a guess about future variants?** Are we creating consumerless interfaces/registries?
9. **Does an object truly satisfy every interface it implements?** Not just type-check, also runtime semantics.
10. **Must callers use `instanceof`/flags everywhere?** Can capabilities be chosen at the proper boundary?
11. **Is there a difference between native scheduling and a job scheduler?** Are timing, cancel, durability, retries, and cancel permissions clear?
12. **Are committed errors and side effects preserved?** Never swap Unsupported into immediate send or unintended no-ops.
13. **Does the public API have external consumers?** Are migration/versioning/deprecation/compatibility adapters planned?
14. **Do tests cover shared subtypes and dedicated capabilities?** Outputs, errors, ordering, and failure cases.
15. **After removing inheritance, did a new Middle Man, Large Class, or Long Parameter List appear?** Did dependency direction improve?
16. **Do you know when to stop?** Once every caller gets the exact capability and ownership is clear, stop creating extra abstractions just to look "cleaner."

**Conclusion:** *Inappropriate Inheritance* arises when **a shared type advertises capabilities that some subtypes cannot properly perform**, or when a hierarchy mixes responsibilities lacking a common owner. **Splitting interfaces** lets callers depend only on the capabilities they truly need; **adjusting boundaries** moves scheduling, preview, or I/O to whoever owns their lifecycle and contract. Verify LSP, ISP, side effects, error semantics, and API consumers, then make a minimal, test-protected change. The goal is not deleting every `extends` or splitting every method into its own interface, but building **substitutable contracts, clear responsibilities, and controllable cost of change**.
