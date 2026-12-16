# Choosing Between Composition and Inheritance When Sharing Behavior

Two classes containing near-identical code often tempt developers to "put it in one place." Yet **Duplicate Code** is only the signal to start investigating. Before choosing **composition** (object collaboration) or **inheritance** (subclassing), determine which parts truly express **the same rule or responsibility**, which parts merely share syntax, and which parts may evolve independently.

In the **Duplicate Code** chapter of the Code Smell course, the goal is not cutting line counts at any cost. What we need is: a clear home for any shared rule; room for variants to evolve independently; understandable dependency directions; and observable behavior verified by tests. A bad abstraction can turn Duplicate Code into Large Class, Feature Envy, or Shotgun Surgery.

After this lesson, you will be able to:

- Distinguish duplicated **statements** from duplicated **business knowledge**; evaluate both using change context.
- Identify shared responsibilities, varying responsibilities, and the contracts callers depend on.
- Compare composition and inheritance in terms of ownership, substitutability, extension points, testability, and cost of change.
- Consider Extract Function, Strategy, delegation, Template Method, or keeping two snippets independent depending on the situation.
- Write characterization tests to preserve outputs, check order, and side effects during refactoring.

## 1. Which duplicated code is worth sharing?

Compare these two snippets:

```ts
// Inside email notifier:
if (request.accountStatus !== "active" || !request.consent) {
  return { status: "skipped", reason: "NOT_ELIGIBLE" };
}

// Inside SMS notifier:
if (request.accountStatus !== "active" || !request.consent) {
  return { status: "skipped", reason: "NOT_ELIGIBLE" };
}
```

If product policy dictates that **all marketing notifications** are sent only to active accounts with explicit consent, the two snippets likely hold **duplicated business knowledge**. When the shared condition changes, updating one and missing the other is an obvious risk.

However, if email is a transactional receipt while SMS is a promotional blast, the two currently matching checks may be **coincidental**. Future rules may diverge due to legal regulations, user preferences, or message categories. Forcing them into one shared method prematurely could push the team into adding endless `if (channel === ...)` branches, making the abstraction brittle.

| Observation | Question before sharing | Evidence to seek |
| --- | --- | --- |
| Two blocks share identical statements | Do they share the same *reason to change*? | Specs, requirement history, rule owner |
| Multiple copies of the same predicate | Is there a confirmed shared policy? | Tests, past missed-edit bugs, product behavior |
| Classes share steps in the same order | Is the workflow stable; which steps vary? | Business flow, I/O dependencies, error handling |
| Each class has a few small exceptions | Are exceptions valid variants or signs of divergence? | Operational data and real usage cases |
| Editing one condition touches many spots | Is there a risk of Shotgun Surgery? | Diffs of past policy updates |

Duplicated code can be an **opportunity to reduce change cost**, yet does not prove inheritance is the right tool. Often naming a pure function or deduplicating a single check is enough. There are also matching snippets that should remain separate, especially when they belong to independently evolving domains.

## 2. Example: email and SMS sharing a sending policy

In our running example, a system has two services sending **marketing notifications**: email and SMS. Both enforce the same eligibility rules before handing off to a delivery channel; actual delivery is I/O and can fail.

Current contract in the example:

1. If `accountStatus !== "active"` or `consent === false`, return `{ status: "skipped", reason: "NOT_ELIGIBLE" }`, **do not deliver**, and do not validate message content.
2. If eligible, trim leading/trailing whitespace from `message`. If empty afterward, throw `EMPTY_MESSAGE` and **do not deliver**.
3. If valid, invoke `port.deliver(customerId, text)` **exactly once** with trimmed text, then return `{ status: "sent" }`.
4. If `deliver` throws, `send` must also throw; never turn it into `sent` or retry silently.

We assume `customerId` format was validated at the input boundary and `port` is an adapter sharing the same contract across channels. The example does **not** assume email and SMS in every product share length limits, send windows, or consent rules. Whenever those rules differ, re-evaluate the sharing boundary.

Shared types (TypeScript):

```ts
type AccountStatus = "active" | "suspended";

type NotificationRequest = Readonly<{
  customerId: string;
  accountStatus: AccountStatus;
  consent: boolean;
  message: string;
}>;

type DeliveryResult =
  | { status: "skipped"; reason: "NOT_ELIGIBLE" }
  | { status: "sent" };

type PreparedNotification = Readonly<{
  customerId: string;
  text: string;
}>;

interface DeliveryPort {
  deliver(customerId: string, text: string): Promise<void>;
}
```

`DeliveryPort` represents the capability to **deliver prepared content** to an adapter. Email and SMS adapters may talk to different providers, yet both can fulfill this contract. Resolving an email address or phone number from `customerId` is assumed to belong to the adapter or an earlier step; this lesson focuses on the duplicated code and collaboration choice.

## 3. Before refactoring: two classes duplicating one workflow

```ts
class EmailNotifierBefore {
  constructor(private readonly emailPort: DeliveryPort) {}

  async send(request: NotificationRequest): Promise<DeliveryResult> {
    if (request.accountStatus !== "active" || !request.consent) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    const text = request.message.trim();
    if (text.length === 0) {
      throw new Error("EMPTY_MESSAGE");
    }

    await this.emailPort.deliver(request.customerId, text);
    return { status: "sent" };
  }
}

class SmsNotifierBefore {
  constructor(private readonly smsPort: DeliveryPort) {}

  async send(request: NotificationRequest): Promise<DeliveryResult> {
    if (request.accountStatus !== "active" || !request.consent) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    const text = request.message.trim();
    if (text.length === 0) {
      throw new Error("EMPTY_MESSAGE");
    }

    await this.smsPort.deliver(request.customerId, text);
    return { status: "sent" };
  }
}
```

Both classes repeat eligibility filtering, content normalization, error throwing, and return shapes, differing only in the specific `DeliveryPort`. That points to **one shared orchestration flow and one pluggable delivery channel**.

Notice the check ordering in the before code: an ineligible request with an empty message is `skipped`, **not throwing** `EMPTY_MESSAGE`. If extraction checks message emptiness before `consent`, behavior changes. I/O call count and error propagation must also be protected.

| Duplicated responsibility | Shared or varying? | What must be preserved |
| --- | --- | --- |
| Checking status and consent | Shared policy if confirmed by business | Reject before any I/O or content check |
| `trim()` then empty check | Shared preparation rule in this example | Keep `EMPTY_MESSAGE` when eligible but empty |
| Calling `deliver` | Shared invocation form, varying channel delivery | Exactly one call when valid; I/O error propagates |
| Returning `sent` or `skipped` | Shared contract | Keep exact public outputs |

If only one condition were duplicated, Extract Function might suffice. When both workflow and delivery channel need independent configuration, composition can offer clearer boundaries.

## 4. Option A: composition to share rules and swap delivery channels

**Composition** lets an object collaborate with other objects via clear interfaces or APIs. Here, we separate preparation rules from I/O and let `NotificationService` coordinate them. This is often called **delegation**; injecting an implementation of `DeliveryPort` is also a form of contract-based Strategy/port usage.

```ts
class NotificationPolicy {
  prepare(request: NotificationRequest): PreparedNotification | null {
    if (request.accountStatus !== "active" || !request.consent) {
      return null;
    }

    const text = request.message.trim();
    if (text.length === 0) {
      throw new Error("EMPTY_MESSAGE");
    }

    return { customerId: request.customerId, text };
  }
}

class NotificationService {
  constructor(
    private readonly policy: NotificationPolicy,
    private readonly port: DeliveryPort
  ) {}

  async send(request: NotificationRequest): Promise<DeliveryResult> {
    const prepared = this.policy.prepare(request);
    if (prepared === null) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    await this.port.deliver(prepared.customerId, prepared.text);
    return { status: "sent" };
  }
}
```

Configuring both channels to share one stateless policy:

```ts
declare const emailPort: DeliveryPort;
declare const smsPort: DeliveryPort;

const policy = new NotificationPolicy();
const emailNotifier = new NotificationService(policy, emailPort);
const smsNotifier = new NotificationService(policy, smsPort);

// Callers use the exact same send(request) contract as before.
// await emailNotifier.send(request);
// await smsNotifier.send(request);
```

Here, **`NotificationPolicy` owns the rule**, `NotificationService` owns orchestration order, and `DeliveryPort` owns delivery mechanics. Email and SMS adapters no longer duplicate consent checks or whitespace trimming. When shared eligibility changes, there is one place to update and test; when switching SMS providers, swap only the `DeliveryPort` adapter.

```mermaid
flowchart LR
    Caller["Caller"] --> Service["NotificationService"]
    Service --> Policy["NotificationPolicy: prepare"]
    Service --> Port["DeliveryPort: deliver"]
    Port --> Email["Email adapter"]
    Port --> Sms["SMS adapter"]
```

The diagram shows adapters being **substitutable** at configuration time; within one `NotificationService` instance, `port` is **one** specific adapter. The two arrows from `DeliveryPort` represent two possible implementations, not one `send` calling both channels.

### Why does composition fit well here?

1. The two channels do not need an inheritance relationship just to share an `if` check; they share **a policy and collaboration contract**.
2. The policy can be unit-tested purely without fake email/SMS or databases. Orchestration is tested separately with a fake port.
3. Email and SMS can share a single policy instance when the policy holds no per-customer state; if stateful, evaluate lifecycle and sharing safety.
4. Delivery channels vary via `DeliveryPort`: a push adapter can be added without modifying `NotificationService.send`, provided the shared contract still holds.
5. Callers/DI can still register separate email and SMS services; swapping implementations does not force rewriting signatures everywhere.

If legacy code exposes `EmailNotifierBefore` / `SmsNotifierBefore` as public APIs relied on directly by a framework, keep forwarding wrappers during a transition period:

```ts
class EmailNotifierCompat {
  private readonly service: NotificationService;

  constructor(emailPort: DeliveryPort, policy: NotificationPolicy) {
    this.service = new NotificationService(policy, emailPort);
  }

  send(request: NotificationRequest): Promise<DeliveryResult> {
    return this.service.send(request);
  }
}
```

This wrapper illustrates **preserving API shape**; in real code, you may need to keep exact export names, dependency-injection tokens, constructors, error types, and legacy entry points. Do not leave forwarding classes around forever once all callers can use `NotificationService` directly.

### Considerations for the composition option

If every call passes through layers of wrappers, factories, and thin services with no real responsibility, code becomes harder to trace than two simple methods. Do not extract a `NotificationPolicy` solely because two classes call `trim()`, unless it genuinely represents **one rule expected to change together**. Composition is no substitute for verifying business boundaries.

## 5. Option B: inheritance and Template Method

**Inheritance** places a subclass in an **"is-a"** relationship with a parent class. The parent class can own the shared workflow, while subclasses specialize specific steps through well-defined *hooks*. That is the **Template Method** pattern. It fits when workflow order and contract are **stable**, and variation points are **intentionally constrained**.

For comparison, here is an alternative still reusing the defined `NotificationPolicy` and `DeliveryPort`. The base class holds `send`, while subclasses implement the delivery step:

```ts
abstract class NotifierTemplate {
  constructor(private readonly policy: NotificationPolicy) {}

  // Shared workflow controlled by the parent class.
  async send(request: NotificationRequest): Promise<DeliveryResult> {
    const prepared = this.policy.prepare(request);
    if (prepared === null) {
      return { status: "skipped", reason: "NOT_ELIGIBLE" };
    }

    await this.deliverPrepared(prepared);
    return { status: "sent" };
  }

  protected abstract deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void>;
}

class EmailNotifierViaInheritance extends NotifierTemplate {
  constructor(
    policy: NotificationPolicy,
    private readonly emailPort: DeliveryPort
  ) {
    super(policy);
  }

  protected deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void> {
    return this.emailPort.deliver(prepared.customerId, prepared.text);
  }
}

class SmsNotifierViaInheritance extends NotifierTemplate {
  constructor(
    policy: NotificationPolicy,
    private readonly smsPort: DeliveryPort
  ) {
    super(policy);
  }

  protected deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void> {
    return this.smsPort.deliver(prepared.customerId, prepared.text);
  }
}
```

In this design, `NotifierTemplate.send` is a fixed orchestration template, and `deliverPrepared` is the allowed variation **hook**. Subclasses must still honor the contract: once given `PreparedNotification`, deliver once using the channel protocol, without bypassing consent, altering normalization, or swallowing I/O errors.

Usage through the parent type:

```ts
const emailViaInheritance: NotifierTemplate =
  new EmailNotifierViaInheritance(new NotificationPolicy(), emailPort);

const smsViaInheritance: NotifierTemplate =
  new SmsNotifierViaInheritance(new NotificationPolicy(), smsPort);

// Both still provide send(request): Promise<DeliveryResult>.
```

However, this example also reveals a drawback: **both subclasses merely forward to a port**. When the variation already lives behind `DeliveryPort`, adding an inheritance hierarchy brings less value than pure composition. A base class with hooks is worth creating only when the **template contract** provides genuine design value, such as a framework requiring standard steps never to change while letting subclasses supply a specific formatting algorithm.

### A scenario where Template Method fits better

Suppose a team owns two report exporters following a mandatory pipeline: filter normalized records, format them, and return a string. Only **formatting** varies; the shared filter must remain consistent.

```ts
type ReportRow = Readonly<{ sku: string; quantity: number }>;

abstract class ReportTemplate {
  render(rows: ReadonlyArray<ReportRow>): string {
    // In this example, rows with non-positive quantity are filtered out.
    const accepted = rows.filter((row) => row.quantity > 0);
    return this.formatAccepted(accepted);
  }

  protected abstract formatAccepted(
    rows: ReadonlyArray<ReportRow>
  ): string;
}

class JsonReport extends ReportTemplate {
  protected formatAccepted(rows: ReadonlyArray<ReportRow>): string {
    return JSON.stringify(rows);
  }
}

class SimpleTextReport extends ReportTemplate {
  protected formatAccepted(rows: ReadonlyArray<ReportRow>): string {
    return rows.map((row) => row.sku + ": " + row.quantity).join("\n");
  }
}
```

This short example assumes `sku` is already normalized and needs no CSV escaping or access checks. Advantage of the template: all subclasses inherit the same filter and specify only formatting. A new subclass can be used via `ReportTemplate` without altering filtering logic. **Composition can also solve this** by passing a formatter into a service; inheritance suits cases where an organization deliberately wants a closed hierarchy with constrained hooks and a tightly governed substitution contract.

## 6. Comparing the two options by responsibility and changeability

| Criterion | Composition / delegation | Inheritance / Template Method |
| --- | --- | --- |
| **Sharing mechanism** | Object uses another component through a contract | Subclass inherits behavior and may implement hooks |
| **Domain relationship** | "Has-a / uses-a" capability; no is-a relationship needed | "Is-a" specialization of parent; must be substitutable in parent contexts |
| **Swapping variants** | Pass a different implementation via constructor/config | Typically pick a subclass or subclass factory |
| **Dependency direction** | Service depends on interfaces, policies, ports; parts stay relatively independent | Subclass depends on both parent API and protected implementation decisions |
| **Extension limits** | Interfaces allow swapping implementations per contract | Template restricts which hooks subclasses may override |
| **Fragility points** | Too many forwarding-only classes, misconfiguration, overly broad interfaces | Fragile base class, overrides breaking flow, exposed protected state, deep hierarchies |
| **Testing** | Pure unit tests for policy, service with fake port, separate adapters | Test base behavior through each subclass; verify every override honors contract |
| **Changing shared rule** | Edit policy owner; check all places using policy | Edit base/template; check all subclasses that could be affected |

When the difference is **an injectable strategy**, composition usually gives the needed flexibility with minimal constraints. When there is a **stable algorithmic skeleton**, a finite set of extension points, and every subclass genuinely satisfies an is-a contract, inheritance can work well. Both techniques can also be **combined**: `NotifierTemplate` above composes `NotificationPolicy` as a collaborator. What matters is clear justification at each boundary, rather than picking one "camp" everywhere.

### Substitutability (Liskov Substitution Principle)

Suppose a function accepts `NotifierTemplate` and relies on the guarantee: every ineligible notification returns `skipped` before delivery; every eligible, non-empty notification attempts delivery once. A subclass overriding `send` to **deliver before checking consent** breaks the contract, even though TypeScript allows the override syntactically.

```ts
// Counterexample: DO NOT use as a valid implementation.
class UnsafeSmsNotifier extends NotifierTemplate {
  constructor(
    policy: NotificationPolicy,
    private readonly smsPort: DeliveryPort
  ) {
    super(policy);
  }

  // This override can bypass the template's checks.
  override async send(
    request: NotificationRequest
  ): Promise<DeliveryResult> {
    await this.smsPort.deliver(request.customerId, request.message);
    return { status: "sent" };
  }

  protected deliverPrepared(
    prepared: PreparedNotification
  ): Promise<void> {
    return this.smsPort.deliver(prepared.customerId, prepared.text);
  }
}
```

`UnsafeSmsNotifier` satisfies the type signature yet **violates behavior**: it skips consent and content normalization. TypeScript has no standard `final` keyword to prevent overriding `send`. Thus inheritance demands careful extension API design, review discipline, and contract tests for every subtype. Properly typed interfaces **do not automatically guarantee** composition implementations obey every rule either; composition's benefit is centralizing orchestration inside one class that does not require subclassing.

### Thought experiment: adding a push channel

If push only changes the delivery mechanism while sharing **the exact same policy**, composition just needs a `PushDeliveryPort` implementing `DeliveryPort` wired into `NotificationService`. Inheritance requires a `PushNotifierViaInheritance` subclass, even if it only forwards one call.

If push requires channel-specific rules like a valid device token or a different character limit, determine whether that rule belongs to **shared policy**, **channel-specific policy**, or **integration adapter**. Do not add `if (channel === "push")` to the shared policy if the exception belongs to another domain and will evolve independently; nor push consent checks inside an adapter where channels could accidentally skip them. When channel policies genuinely differ, a `NotificationPolicy` interface with distinct implementations or composing shared policy + channel policy is worth considering.

## 7. Verifying before and after behavior with characterization tests

With Duplicate Code, "consolidating into one place" can accidentally alter branch conditions, task ordering, or error handling. *Characterization tests* record **currently delivered behavior** before restructuring. The Vitest example below runs the same test cases across all six implementation variants:

- `EmailNotifierBefore` and `SmsNotifierBefore`: original duplicated code.
- Two configured `NotificationService` instances for email/SMS: composition.
- `EmailNotifierViaInheritance` and `SmsNotifierViaInheritance`: Template Method.

To unify test setup, `build` receives a fake `DeliveryPort` and returns an object exposing `send` per contract:

```ts
import { describe, expect, it } from "vitest";

type Notifier = {
  send(request: NotificationRequest): Promise<DeliveryResult>;
};

const variants: Array<{
  name: string;
  build: (port: DeliveryPort) => Notifier;
}> = [
  {
    name: "email before",
    build: (port) => new EmailNotifierBefore(port),
  },
  {
    name: "sms before",
    build: (port) => new SmsNotifierBefore(port),
  },
  {
    name: "composition email",
    build: (port) =>
      new NotificationService(new NotificationPolicy(), port),
  },
  {
    name: "composition sms",
    build: (port) =>
      new NotificationService(new NotificationPolicy(), port),
  },
  {
    name: "inheritance email",
    build: (port) =>
      new EmailNotifierViaInheritance(new NotificationPolicy(), port),
  },
  {
    name: "inheritance sms",
    build: (port) =>
      new SmsNotifierViaInheritance(new NotificationPolicy(), port),
  },
];

const activeRequest: NotificationRequest = {
  customerId: "customer-1",
  accountStatus: "active",
  consent: true,
  message: "  Hello  ",
};

for (const variant of variants) {
  describe(variant.name, () => {
    it("delivers exactly once with trimmed message", async () => {
      const calls: Array<[string, string]> = [];
      const port: DeliveryPort = {
        async deliver(customerId, text) {
          calls.push([customerId, text]);
        },
      };

      const result = await variant.build(port).send(activeRequest);
      expect(result).toEqual({ status: "sent" });
      expect(calls).toEqual([["customer-1", "Hello"]]);
      expect(activeRequest.message).toBe("  Hello  ");
    });

    it("skips suspended accounts, even with blank message", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
        },
      };
      const result = await variant.build(port).send({
        ...activeRequest,
        accountStatus: "suspended",
        message: "   ",
      });

      expect(result).toEqual({
        status: "skipped",
        reason: "NOT_ELIGIBLE",
      });
      expect(calls).toEqual([]);
    });

    it("does not deliver without consent", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
        },
      };
      const result = await variant.build(port).send({
        ...activeRequest,
        consent: false,
      });
      expect(result).toEqual({
        status: "skipped",
        reason: "NOT_ELIGIBLE",
      });
      expect(calls).toEqual([]);
    });

    it("rejects empty message before sending", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
        },
      };
      await expect(
        variant.build(port).send({
          ...activeRequest,
          message: "  ",
        })
      ).rejects.toThrow("EMPTY_MESSAGE");
      expect(calls).toEqual([]);
    });

    it("propagates I/O error and never reports sent", async () => {
      const calls: string[] = [];
      const port: DeliveryPort = {
        async deliver(customerId) {
          calls.push(customerId);
          throw new Error("PROVIDER_DOWN");
        },
      };
      await expect(
        variant.build(port).send(activeRequest)
      ).rejects.toThrow("PROVIDER_DOWN");
      expect(calls).toEqual(["customer-1"]);
    });
  });
}
```

The test deliberately checks a **suspended request with an empty message**: if someone flips the order of content normalization/check and eligibility check, the test catches the shift from `skipped` to an error. The I/O error test guards against accidentally returning `sent` when the adapter throws. The trimmed-content test protects the outbound payload.

These cases cover the *chosen* contract; they do not prove equivalence for every malformed input or real provider integration. Add API, formatting, logging, retry, recipient mapping, consent storage, and provider integration tests when deploying real code. **Do not simultaneously alter consent rules, add retries, or switch to async queueing** when the task is purely removing Duplicate Code: those are behavioral and operational changes requiring separate specs and tests.

## 8. Process for choosing how to share behavior

During code review, walk through this sequence before settling on a design:

1. **Locate copies and call sites.** List functions, classes, or modules holding the same logic. Inspect callers, dependencies, and real data; do not rely solely on a tool's "clone detected" alert.
2. **Identify shared knowledge.** Ask business stakeholders: do both snippets share **the same reason to change**? If one channel changes policy while the other does not, sharing may draw the wrong boundary.
3. **Mark fixed vs. varying parts.** In our example, consent checks and result reporting are shared candidates; `deliver` is the variation point. Sharing must keep both types of responsibility distinct.
4. **Capture the contract before editing.** Return values, rejection rules, check ordering, errors, and I/O call counts need representative tests. For legacy code, treat characterization tests as a safety net against unintended changes.
5. **Try the smallest solution.** If only one predicate repeats, a clearly named function may suffice. If multiple steps collaborate around a swappable capability, consider composition. If there is an invariant algorithmic skeleton and valid subtypes, consider Template Method.
6. **Design contracts and lifecycles.** Who owns the data? Is the policy stateful? Can adapters be safely shared? Which steps may subclasses override? Where do non-bypassable rules live?
7. **Migrate call sites and remove old copies.** Keep critical public APIs/DI tokens when needed; delete duplicated checks, unused helpers, and dual sources of truth. Do not keep fallback paths indefinitely just to avoid updating callers.
8. **Compare and evaluate.** Test behavior, APIs, and integration within scope; inspect edit points when policies change, cost of adding variants, dependency counts, and readability. If the new structure needs special-case branches, revisit the "shared" assumption.

### Suggested decision tree

```mermaid
flowchart TD
    A["Code looks similar"] --> B{"Same knowledge and reason to change?"}
    B -- "Unclear" --> R["Inspect history, tests, and requirements"]
    B -- "No" --> K["Consider keeping separate"]
    B -- "Yes" --> C{"Only a small calculation/check?"}
    C -- "Yes" --> F["Extract Function or value object"]
    C -- "No" --> D{"Variants swappable through a contract?"}
    D -- "Yes" --> P["Composition / delegation / Strategy"]
    D -- "No" --> E{"True is-a hierarchy and stable algorithm skeleton?"}
    E -- "Yes" --> T["Consider Template Method"]
    E -- "No" --> S["Re-examine responsibilities; pick smaller boundary"]
```

This tree is a prompting aid, not an algorithm replacing design judgment. In a concrete system, you may combine composition with Template Method, or simply reuse a pure function without adding classes.

## 9. Designs that eliminate duplication on paper yet hurt maintainability

**1. Inheriting just to reuse a helper.** `EmailNotifier` and `InvoiceGenerator` both need string normalization, so both are forced to inherit from `CommonUtilitiesBase`. That is not an "is-a" relationship under a shared abstraction. A pure function or small focused component usually fits better.

**2. Parent class switching on subclass/channel type.**

```ts
// Example to avoid as a shared workflow:
function deliverBadly(channel: "email" | "sms", text: string) {
  if (channel === "email") {
    // Many email steps...
  } else {
    // Many SMS steps...
  }
}
```

Adding a new channel repeatedly modifies the shared coordinator; variants are not isolated. By contrast, a short `switch` inside a **composition root** to wire the right adapter is entirely fine; the problem is stuffing multi-channel business logic into a wrongly owned coordinator.

**3. Boolean flags standing in for distinct business actions.** `send(request, isSms, ignoreConsent, retryOnError)` enables nonsensical parameter combinations and obscures valid call patterns. Prefer intent-named APIs, explicit policies, or independent components when variations are real.

**4. Subclasses bypassing base conditions.** A subclass wanting to send without consent overrides `send` instead of using the `deliverPrepared` hook. This breaks preconditions, postconditions, or ordering; `NotifierTemplate`'s contract becomes untrustworthy. If a variant genuinely needs a different workflow, do not force it into an overly narrow template.

**5. Composition with too many pass-through layers.** A request traverses three wrappers, two managers, and a service just to invoke `String.trim()`. Saving a few lines does not pay for the added dependencies and tracing overhead. Use a small function in a shared module instead of a full Strategy setup when variants do not need swapping.

**6. Sharing mutable state across variants.** Two notifiers point to one policy holding a mutable counter or cache, causing email decisions to inadvertently affect SMS. If policy state depends on customer or channel, define its lifecycle and concurrency boundaries explicitly rather than defaulting to a singleton.

**7. Forcing all differences through a bloated interface.** An interface declaring `sendEmail`, `sendSms`, `schedulePush`, and `audit` forces adapters to stub unused methods or throw `NOT_IMPLEMENTED`. That violates substitutability and creates unneeded dependencies. Contracts should reflect **genuinely shared capabilities**.

**8. Merging similar code from independent business domains.** Two teams both write a 10% reduction formula, yet one is tax compliance and the other is marketing promos. Merging too early locks them onto one change schedule. Intentionally keeping two simple calculations can be cheaper and safer than one abstraction riddled with exceptions.

## 10. Evaluating with evidence and metrics

After refactoring, verify actual impact rather than reporting "removed 40 lines":

| Signal | What it may suggest | Limitations |
| --- | --- | --- |
| Fewer copies of the same rule | Shared knowledge may now be centralized | Does not prove the abstraction boundary is right |
| Recent policy changes touch fewer locations | Change scope may have narrowed | Must compare similar requirement types and impact |
| Adding a new adapter requires no changes to shared algorithm | Variants are well isolated | May still require updates to composition root, config, and tests |
| Deep inheritance hierarchies or frequent overrides of `send` | Possible fragile base class and LSP risk | Depth alone does not prove a bug |
| Policy unit tests run without I/O | Rule boundary is easy to verify | Integration still needs separate testing |
| Consent or validation bugs hit only one channel | Suggests copied rules diverged | Must inspect actual root cause |

In the email/SMS example, composition's payoff is measured by editing eligibility once in `NotificationPolicy` and testing each adapter independently. Conversely, if marketing soon keeps adding `if (channel)` into `NotificationPolicy`, that signals **the shared policy was over-generalized**.

For inheritance, watch how often overrides alter base sequencing, how many contract tests fail when editing the parent, and bugs from non-compliant subclasses. Static numbers—line counts, clone percentages, inheritance depth, or dependency counts—only guide attention; they **never replace** conclusions grounded in behavior and reasons to change.

## 11. Design analysis exercises

**Scenario A — duplicating a tiny check.** Three services all write `isValidAge(age)` checking `age >= 18`. The condition genuinely shares one policy, and each service has very little code. Must you introduce `BaseAgeService`?

Hint: no. If they share the policy, a clearly named function or an age value object suffices. Using inheritance just to reuse a single comparison adds pointless type coupling.

**Scenario B — channels with different policies.** Transactional customer-support emails may send even when marketing opt-in is off; marketing SMS requires explicit consent. Should both reuse `NotificationPolicy` from the example as-is?

Hint: never assume all notifications share conditions. Identify message category, legal/business contracts, and choose policy per use case. You may share content normalization if semantics match, while keeping consent decisions separate.

**Scenario C — stable report pipeline.** Every report format must filter positive quantities first and format second, never changing order; the team only allows JSON and plain-text formatters. What should you choose?

Hint: Template Method with a formatting hook is reasonable if subtypes respect the contract and framework lifecycle is controlled. Composition via a `Formatter` interface also fits when formatters swap at runtime or to avoid parent-class coupling.

**Scenario D — two matching classes changing independently.** A refund class and a voucher-cancellation class both have `validateReason()` with the same 5 statements. History shows each team changed its rules several times separately. Should both inherit from `BaseReasonValidator`?

Hint: not yet. Syntactic similarity does not guarantee shared knowledge; merging them could force use-case flags. Keep each owning its own policy, or share only a genuinely identical basic check.

**Scenario E — inheritance breaking the contract.** A subclass of `NotifierTemplate` overrides `send` and returns `sent` even when `port.deliver` threw an error. What is wrong, and which test catches it?

Hint: the subtype violates the base class's postcondition and error reporting. The "propagates I/O error" test in Section 7 catches it because it expects the Promise to reject. Enforce a shared error rule and guard overrides instead of altering tests to accept unintended behavior.

**Scenario F — performance and lifecycle.** A stateful policy is instantiated per send and loads large data from the DB in its constructor. Merging two notifiers increased DB reads. Should the policy become a singleton?

Hint: measure first and check whether policy data is mutable or user/request-scoped. Cache at the right boundary or separate immutable config; careless singletons leak state across customers. Removing Duplicate Code does not automatically guarantee performance.

## 12. Review checklist before choosing composition or inheritance

- Do the similar parts share the **same reason to change** and policy, or only syntax?
- Which behaviors must be shared, and which vary by channel/use case?
- Do variants need swapping via config/runtime, or is there a genuine, valid subtype hierarchy?
- With inheritance, can every subclass substitute for the base while preserving pre/postconditions, errors, and side-effect ordering?
- With composition, do policies/ports have clear owners, small interfaces, and acyclic dependencies?
- Were contracts, validation order, I/O counts, and outputs preserved for existing callers?
- Do tests cover happy paths, skipped cases, empty/invalid content, I/O errors, and key boundary cases?
- After refactoring, are any stale rule copies, duplicated state, or useless wrappers left behind?
- Do gains in edit scope, testability, and clarity justify the new abstractions?

**Key takeaway:** When facing Duplicate Code, first ask **"what is genuinely shared?"** When independent objects need to collaborate through swappable capabilities, composition is usually the more flexible and testable design. When subtypes genuinely follow a stable algorithmic skeleton with clear hooks, inheritance or Template Method can fit. Let **responsibilities, reasons to change, and behavioral tests** govern how behavior is shared, rather than reaching for inheritance just to make code look less repetitive.
