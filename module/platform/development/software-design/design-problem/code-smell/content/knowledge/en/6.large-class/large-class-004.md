# Splitting Classes Along Cohesive Responsibilities

A 1,000-line class is not necessarily a worse design than a 100-line class. What matters more is **whether the data and behavior inside serve a single clear purpose together, and when one rule changes, how much of the class is affected**. A class that simultaneously calculates prices, writes to a database, sends emails, and formats reports usually has multiple independent reasons to change. This is a signal worth investigating for **Large Class** and low responsibility cohesion.

This lesson belongs to the **Large Class** chapter in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module's overall goal is to identify code smells such as **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy**, and **Shotgun Surgery**, validate findings with context, tests, and metrics, and then choose an appropriate refactoring technique. In this lesson, the focus is **splitting classes along cohesive responsibilities**: finding groups of data and behavior that truly belong together, defining boundaries, and moving them to appropriate owners while preserving external contracts.

## 1. Understanding Cohesion Inside a Class

**Cohesion** describes how closely the members inside a module/class work together to serve a unified purpose. A class has high cohesion when a reader can clearly explain **what the class is responsible for**, methods operate on related invariants, and changes of the same kind concentrate in that class.

For example:

- `OrderPricing` centralizes payable amount calculations and active pricing policies.
- `ReceiptRepository` handles saving and retrieving receipts under a persistence contract.
- `ReceiptSender` is responsible for delivering receipts to recipients through a channel.
- `CheckoutService` orchestrates the checkout completion sequence using the capabilities above.

Those are distinct responsibilities. They **can collaborate within a single use case** without having to live in the same class.

### 1.1. Distinguishing Cohesion and Coupling

Two concepts are typically examined together:

| Concept | Core question | Good signal |
| --- | --- | --- |
| **Cohesion — internal relatedness** | Do members inside a class jointly serve one concept or set of invariants? | Methods share meaningful data and have the same reason to change |
| **Coupling — dependency level** | How many details of another class must a class know and depend on? | Depends via necessary contracts, knows little internal structure, few cascading edits |

Splitting one class into five classes **does not automatically improve quality**. If the new classes constantly mutate each other's internal state, must be called in a hard-to-remember order, or form dependency cycles, overall coupling between classes can increase to the point of being harder to maintain than before.

Good cohesion also **does not mean every method must share every field**. A class can manage a business invariant across multiple methods even if each method reads only part of the data. Conversely, multiple methods accessing a shared `logger`, `config`, or giant `context` object do not necessarily share a responsibility.

### 1.2. Single Responsibility Principle: One Meaningful Reason to Change

The **Single Responsibility Principle (SRP)** is often explained as: a module should have one reason to change. This does **not** mean "a class may only have one method" or "each class only manages one line of code."

At the design level, identify **which group of requirements or stakeholders has the authority to make the class change**. For example:

- The pricing policy team changes discount rates for VIP customers;
- The data team changes the receipt table structure;
- The communications team changes email templates;
- The product team changes the order of checkout steps.

If one class must be edited for all four independent types of decisions, there is a basis to consider splitting responsibilities. If two methods both serve pricing rules and usually change together, merely being long or having many lines is not a good reason to split them into two classes.

## 2. Identifying Responsibility Groups in a Large Class

A Large Class often reveals itself through **clusters of data and methods** with strong internal relatedness within each cluster and weak relatedness between clusters.

Consider a hypothetical class with the following method groups:

| Group | Primary fields / dependencies | Methods | Possible reason to change |
| --- | --- | --- | --- |
| **Pricing** | Pricing policy, item list, discount rates | `subtotal`, `calculateDiscount`, `payableCents` | Changing calculation rules |
| **Persistence** | Database client, column mapping, transactions | `insertReceipt`, `findReceipt`, `mapDbRow` | Changing schema, SQL, data access strategy |
| **Notifications** | Mail client, templates, recipient address | `buildEmailBody`, `sendReceipt` | Changing content / delivery channel |
| **Orchestration** | Call order of the capabilities above | `checkout` | Changing use case and error handling |

The diagram below illustrates partitioning by responsibility:

~~~mermaid
flowchart LR
    subgraph Before["Before: OrderManager"]
      P["Pricing"]
      D["Save receipt"]
      E["Compose and send email"]
      O["Orchestrate checkout"]
      O --> P
      O --> D
      O --> E
    end
    subgraph After["After: clear responsibilities"]
      S["CheckoutService"]
      Q["OrderPricing"]
      R["ReceiptRepository"]
      N["ReceiptSender"]
      S --> Q
      S --> R
      S --> N
    end
~~~

The goal is not to reach a fixed number of classes, but to establish **boundaries aligned with how business rules and dependencies change**.

### 2.1. Ask About Reasons to Change, Not Just Method Names

When encountering a large class, pick two or three recent requests or PRs and ask:

1. Does the same type of change frequently modify methods inside **one cluster**?
2. Do **unrelated** requirements repeatedly touch different regions of the same class?
3. Is a field used to maintain a shared invariant, or is it just an infrastructure dependency conveniently placed on this class?
4. Does modifying an algorithm in one cluster force signature or data changes in another cluster?
5. Is logic being peeked at or directly manipulated by outside classes, suggesting **Feature Envy** or responsibility leakage?

Method counts, field counts, and line counts help **narrow down** where to read, while how parts change together is stronger evidence of responsibility boundaries.

### 2.2. Analyzing Relationships Between Methods and Data

A helpful manual technique is building a matrix: which method reads/writes which field, calls which dependency, and belongs to which business rule.

| Method | Pricing rules | DB client | Email client | Business topic |
| --- | :---: | :---: | :---: | --- |
| `calculateSubtotal` | ✓ |  |  | Line subtotal |
| `calculateDiscount` | ✓ |  |  | Discount policy |
| `saveReceipt` |  | ✓ |  | Receipt persistence |
| `composeReceiptEmail` |  |  | ✓ | Notification content |
| `sendReceiptEmail` |  |  | ✓ | Channel communication |
| `checkout` | ✓ | ✓ | ✓ | Use-case orchestration |

The matrix may reveal three distinct clusters and one orchestrating method sitting above them. Do not rely solely on checkmarks: methods using the same shared configuration do not necessarily share a responsibility, and `checkout` calling all three groups **does not mean** it must contain all of their detailed implementations.

## 3. Example Before Refactoring: One Class Carrying Multiple Responsibilities

Suppose a retail application has a simple checkout operation: sum item line totals, apply a 10% discount for VIP customers, save a receipt, and send an email. Inputs have already been validated at the system boundary; unit prices and quantities are non-negative, totals fall within the safe integer range, and the example supports only one currency.

~~~ts
type Order = {
  id: string;
  customerEmail: string;
  tier: "regular" | "vip";
  lines: readonly {
    unitPriceCents: number;
    quantity: number;
  }[];
};

type ReceiptRecord = {
  orderId: string;
  payableCents: number;
  itemCount: number;
};

interface SqlClient {
  insertReceipt(receipt: ReceiptRecord): Promise<void>;
}

interface MailClient {
  send(
    to: string,
    subject: string,
    body: string
  ): Promise<void>;
}

class OrderManager {
  constructor(
    private readonly db: SqlClient,
    private readonly mail: MailClient
  ) {}

  async checkout(order: Order): Promise<ReceiptRecord> {
    // Responsibility A: pricing calculation.
    let subtotalCents = 0;
    let itemCount = 0;
    for (const line of order.lines) {
      subtotalCents += line.unitPriceCents * line.quantity;
      itemCount += line.quantity;
    }
    const discountBps = order.tier === "vip" ? 1_000 : 0;
    const payableCents = Math.round(
      subtotalCents * (10_000 - discountBps) / 10_000
    );

    const receipt: ReceiptRecord = {
      orderId: order.id,
      payableCents,
      itemCount,
    };

    // Responsibility B: persistence.
    await this.db.insertReceipt(receipt);

    // Responsibility C: compose and send email.
    const subject = "Receipt for order " + receipt.orderId;
    const body = "Payable (cents): " + receipt.payableCents;
    await this.mail.send(order.customerEmail, subject, body);

    // Responsibility D: orchestrate checkout sequence.
    return receipt;
  }
}
~~~

The illustrative class is not very long yet, but **the same structural problem can become severe as the system grows**: pricing gains taxes/promotions; SQL expands; emails gain templates and translations; checkout gains more steps. At that point, every change converges on `OrderManager`.

Diagnostic points:

- Pricing rules are bound together with database and email operations, making isolated calculation tests harder.
- Changing an email template may require editing the class responsible for checkout.
- The orchestrating class knows too many details about calculation formulas and notification content.
- Adding SMS channels, emails, or new data tables risks increasing branches and dependencies in the class.

**Intentional limitation of the example:** the "write data then send email" flow has a partial-failure state: email fails after persistence succeeds. Both before and after the refactoring below preserve this ordering and behavior. In a real system, decisions about idempotency, retries, and consistency (such as using a transactional outbox) are needed as **a separate business/operational design**, rather than silently changing semantics during a refactoring.

## 4. After Refactoring: Moving Behavior to the Right Owner

We identify three boundaries from independent reasons to change:

1. **`OrderPricing`**: computes amounts and item counts from the order; knows nothing about the database or email.
2. **`ReceiptSender`**: represents sending receipts; email composition is encapsulated in the corresponding implementation.
3. **`CheckoutService`**: orchestrates the sequence calculate → save → send based on clear contracts.

`SqlClient` remains the data port of the example. If the real application has complex SQL and mapping, a **`ReceiptRepository`** with its own implementation can be introduced; there is no need to add extra layers just to increase class counts.

~~~ts
export type Order = {
  id: string;
  customerEmail: string;
  tier: "regular" | "vip";
  lines: readonly {
    unitPriceCents: number;
    quantity: number;
  }[];
};

export type ReceiptRecord = {
  orderId: string;
  payableCents: number;
  itemCount: number;
};

export interface SqlClient {
  insertReceipt(receipt: ReceiptRecord): Promise<void>;
}

export interface MailClient {
  send(
    to: string,
    subject: string,
    body: string
  ): Promise<void>;
}

export class OrderPricing {
  calculate(order: Order): ReceiptRecord {
    let subtotalCents = 0;
    let itemCount = 0;

    for (const line of order.lines) {
      subtotalCents += line.unitPriceCents * line.quantity;
      itemCount += line.quantity;
    }

    const discountBps = order.tier === "vip" ? 1_000 : 0;
    const payableCents = Math.round(
      subtotalCents * (10_000 - discountBps) / 10_000
    );

    return { orderId: order.id, payableCents, itemCount };
  }
}

export interface ReceiptSender {
  sendReceipt(
    email: string,
    receipt: ReceiptRecord
  ): Promise<void>;
}

export class EmailReceiptSender implements ReceiptSender {
  constructor(private readonly mail: MailClient) {}

  async sendReceipt(
    email: string,
    receipt: ReceiptRecord
  ): Promise<void> {
    const subject = "Receipt for order " + receipt.orderId;
    const body = "Payable (cents): " + receipt.payableCents;
    await this.mail.send(email, subject, body);
  }
}

export class CheckoutService {
  constructor(
    private readonly pricing: OrderPricing,
    private readonly db: SqlClient,
    private readonly receiptSender: ReceiptSender
  ) {}

  async checkout(order: Order): Promise<ReceiptRecord> {
    const receipt = this.pricing.calculate(order);
    await this.db.insertReceipt(receipt);
    await this.receiptSender.sendReceipt(
      order.customerEmail,
      receipt
    );
    return receipt;
  }
}
~~~

### 4.1. Why Are the New Boundaries More Cohesive?

**`OrderPricing`** contains steps sharing one purpose and affected together when pricing policies change. **`EmailReceiptSender`** knows formatting and the delivery channel, without recalculating discount rules. **`CheckoutService`** only describes the business sequence and interaction points, needing no knowledge of formulas or email content.

This can improve maintainability because:

- Changing the VIP rate: localized in `OrderPricing` and pricing tests.
- Changing email subject/body: localized in `EmailReceiptSender` and content tests.
- Changing checkout sequence or failure policy on send failure: examined at `CheckoutService` and integration tests.
- Changing storage: reimplemented behind `SqlClient` or by moving complex mapping into a repository.

However, the new structure also carries **costs**: additional types/interfaces, forwarding steps, and dependencies across collaborator objects. If the entire application has only one very small flow that rarely changes and is easy to test in one function, splitting into multiple classes may not yield commensurate benefit. Choose scope based on real needs.

### 4.2. What Is **Preserved** During Refactoring

- Total calculation: summing `unitPriceCents * quantity`.
- VIP 10% rule, `regular` 0%, and rounding with `Math.round`.
- `itemCount` is the total item quantity, not the number of line items.
- Operation order: **save receipt first**, then send email.
- Email subject/body content and the return value of `checkout`.
- If saving fails, no email is sent; if email fails after saving, the checkout call still throws/rejects.

Changing the discount rate, modifying email copy, or introducing outbox/retry must be treated as **separate functional changes** with new tests. When an old API must be maintained, a facade class `OrderManager` can delegate to `CheckoutService` while migrating consumers; it is not mandatory to update all callers in one shot if compatibility constraints exist.

### 4.3. Tests After Splitting the Class

Assume the snippet above resides in `checkout.ts`. Before refactoring, you should have characterization tests for outputs, I/O ordering, and error behavior. Afterward, keep running them. Example with Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  CheckoutService,
  OrderPricing,
  type ReceiptRecord,
  type SqlClient,
  type ReceiptSender,
} from "./checkout";

describe("CheckoutService", () => {
  it("calculates VIP price and saves then sends the same receipt", async () => {
    const events: string[] = [];
    const saved: ReceiptRecord[] = [];
    const sent: ReceiptRecord[] = [];

    const db: SqlClient = {
      async insertReceipt(receipt) {
        events.push("save");
        saved.push(receipt);
      },
    };
    const sender: ReceiptSender = {
      async sendReceipt(email, receipt) {
        events.push("send:" + email);
        sent.push(receipt);
      },
    };

    const checkout = new CheckoutService(
      new OrderPricing(),
      db,
      sender
    );
    const order = {
      id: "o-1",
      customerEmail: "example@example.test",
      tier: "vip",
      lines: [
        { unitPriceCents: 1_000, quantity: 2 },
        { unitPriceCents: 500, quantity: 1 },
      ],
    } as const;

    const receipt = await checkout.checkout(order);
    expect(receipt).toEqual({
      orderId: "o-1",
      payableCents: 2_250, // 2_500 minus 10%
      itemCount: 3,
    });
    expect(saved).toEqual([receipt]);
    expect(sent).toEqual([receipt]);
    expect(events).toEqual(["save", "send:example@example.test"]);
  });

  it("does not send email when save step fails", async () => {
    let sendCount = 0;
    const db: SqlClient = {
      async insertReceipt() {
        throw new Error("storage unavailable");
      },
    };
    const sender: ReceiptSender = {
      async sendReceipt() {
        sendCount++;
      },
    };
    const checkout = new CheckoutService(
      new OrderPricing(),
      db,
      sender
    );

    await expect(
      checkout.checkout({
        id: "o-2",
        customerEmail: "example@example.test",
        tier: "regular",
        lines: [],
      })
    ).rejects.toThrow("storage unavailable");
    expect(sendCount).toBe(0);
  });
});
~~~

These tests verify **observable workflow behavior**. Dedicated tests for `OrderPricing` can exercise boundary calculation cases (empty cart, fractional rounding, multiple lines, both customer tiers). Dedicated tests for `EmailReceiptSender` can verify email formatting and mail client errors. Real integration tests with the database and delivery service are needed if contracts involve I/O; simple fakes do not replace those verifications.

## 5. Choosing Splitting Boundaries: Cohesive by **Invariants**, **Data**, and **Reasons to Change**

Looking at a class with many methods and dividing it evenly into three parts is prone to failure. Evaluate new boundaries against three questions:

### 5.1. Which Invariants Must Be Guaranteed Together?

An **invariant** is something that must always hold true after valid operations. For example:

- Order totals must be calculated consistently according to rounding rules and currency units.
- Item quantities must be non-negative and inventory updates must follow defined business rules.
- An issued invoice must preserve historical data per contract.

If two methods must coordinate to uphold an invariant, splitting them into two independent classes without clear communication boundaries can increase the risk of invalid states. Sometimes the group should **stay within the same aggregate or domain object**, extracting only email sending or read queries that do not belong to that invariant.

### 5.2. Which Data Is Truly Owned?

A class owns data when it is responsible for guarding rules around changes and validity of that data. Methods can read the same DTO without sharing ownership of it. For example, `ReceiptSender` reads a receipt to send an email, while `OrderPricing` computes the receipt from an order; both use `ReceiptRecord` yet have **different reasons to change**.

When encountering Feature Envy, consider moving the method closer to the owner of the data and invariants. However, if the code is an adapter mapping a DTO from an external system, it has a legitimate reason to read many fields; moving it into an auto-generated DTO can blur architectural boundaries.

### 5.3. Which Changes Tend to Appear Together?

In commit/PR history:

- If `calculateTax`, `calculateDiscount`, and `calculatePayable` routinely change under the same pricing policy, they may belong in the same business module.
- If `buildEmailTemplate` changes with marketing messaging, it should not force rebuilding pricing code just because they share a class.
- If multiple different files must be edited to change a single business condition, that may be **Shotgun Surgery** resulting from splitting along the wrong boundaries.

**Changing together does not always mean things should be merged:** a protocol change may legitimately require updating server and client at the same time. Understand the *cause* of change before concluding from file counts.

## 6. Safe Roadmap for Extract Class and Move Method

Splitting a Large Class should be a **sequence of small, verifiable changes**, not a bulk migration of every method at once.

~~~mermaid
flowchart TD
    A["Identify Large Class or multiple reasons to change"] --> B["List behaviors, data fields, and callers"]
    B --> C["Group by invariants, responsibilities, and change history"]
    C --> D["Pick cluster with clear boundary and few dependencies"]
    D --> E["Add tests for existing behavior and contracts"]
    E --> F["Extract Class / Move Method one cluster at a time"]
    F --> G["Keep facade if legacy API compatibility is needed"]
    G --> H["Run tests, measure dependency impact and behavior"]
    H --> I{"Responsibilities clearer, contracts preserved?"}
    I -- "Yes" --> J["Continue next cluster or stop when sufficient"]
    I -- "Not yet" --> K["Adjust boundaries or revert"]
~~~

**Step 1 — Identify the design smell with a concrete scenario.** Instead of "the class has 800 lines," describe: "Changing an email template forces editing the checkout class and initializing the pricing system in email tests."

**Step 2 — List responsibilities and dependencies.** Read method clusters, the data they use, external clients, and co-change history. Check state writes to avoid splitting invariants apart.

**Step 3 — Pick the lowest-risk cluster to extract first.** Pure calculations or formatters are usually easier to extract than a transactional data flow. Name abstractions after real concepts, not just `Helper1` or `NewManager`.

**Step 4 — Write characterization tests before moving.** Include outputs and side effects such as I/O ordering, event emission conditions, errors, and retries if relevant. Tests should reflect contracts and avoid coupling to internal method structure.

**Step 5 — Perform Extract Class/Move Method sequentially.** Move both data and behavior genuinely belonging to the new responsibility, update call sites, and preserve old behavior. For public APIs, consider a facade for gradual migration.

**Step 6 — Check dependency direction and understandability.** A good `OrderPricing` usually does not need to import the database or email. If the new class constantly accesses private fields of the old class via getters/setters just to work, the boundary may be wrong.

**Step 7 — Evaluate the new cost.** If a simple use case now requires instantiating 12 objects or passing state through 7 layers, you may have over-split. Stop once responsibilities are sufficiently clear; there is no need to turn every method into a class.

### 6.1. Signs of Poor Splitting Boundaries

| Sign after splitting | Possible cause | What to revisit |
| --- | --- | --- |
| Two classes constantly call back and forth | Responsibilities or invariants were split inappropriately | Should critical state and behavior be kept together in one place? |
| Most methods take the same "god context" | Data ownership is still unresolved | Should input data be narrowed per contract? |
| Class A merely forwards calls to class B | Indirection layer adds no clear value | Is the facade needed for compatibility, or can it be removed? |
| Adding a rule requires editing many new classes | Boundaries created Shotgun Surgery | Is a single rule scattered across multiple classes? |
| Tests must mock everything just to check a calculation | I/O dependencies leaked into business logic | Can a pure calculation be extracted or dependencies inverted? |
| Multiple new classes share mutable state | Invariant lacks a single owner | Should a domain object coordinate state transitions? |

## 7. When **Not** to Split a Class Just for Size

### 7.1. A Large Class with a Single Coherent Responsibility

For example, a parser class for a protocol format consisting of many syntax rules, or a model class handling an aggregate with many interacting invariants. It may be very long, yet all behaviors serve the same contract and change for the same type of requirement. Examine **true comprehension difficulty**, testability, and dependencies. Over-splitting can make readers lose track of flow or scatter invariant enforcement.

**Auto-generated** code can also produce very large classes from a schema. If regenerated on every build, directly editing output files is usually unsustainable; inspect the generation source and evaluate where long-term changes belong.

### 7.2. Dumping Everything into "Utility" Does Not Solve Responsibilities

Moving `calculatePrice`, `composeEmail`, and `saveReceipt` from `OrderManager` into `CommonUtils` merely relocates the Large Class elsewhere. Overly generic names like `Utility`, `Helper`, or `Manager` can mask the fact that the team has not yet defined proper boundaries.

### 7.3. Interfaces and Services Just to Hit a Target Class Count

Not every class needs an interface. Interfaces are useful when describing capabilities at dependency boundaries, allowing implementation swapping or isolating I/O cleanly. A pure pricing function can be tested easily without `IPriceCalculatorFactory`, `DefaultPriceCalculatorImpl`, and a registry.

### 7.4. Splitting Transactions and Invariants Apart

If two steps must succeed together by business contract, separating them into two services communicating over a network can make consistency harder to guarantee. You must design transactions, messaging, idempotency, and failure recovery before deciding deployment boundaries. **In-process Extract Class** is completely different from **splitting into microservices**.

## 8. Evaluating with Tests, Change History, and Metrics

Static analysis tools often suggest Large Class via **line counts, method counts, field counts, complexity, or LCOM** (*Lack of Cohesion of Methods*). They are helpful for prioritizing code reading, but cannot determine business responsibilities by themselves.

| Evidence | Helps answer | Caveat |
| --- | --- | --- |
| **LOC, method count, field count** | Which classes have a large code footprint worth reviewing? | Affected by codegen, DTOs, formatting; large is not automatically wrong |
| **LCOM and method–field relations** | Do methods form clusters sharing little state? | Many LCOM formula variants exist; static analysis may miss domain invariants |
| **Cognitive/cyclomatic complexity** | Are control branches inside methods hard to follow? | Measures methods or blocks, does not prove which boundaries to split along |
| **Co-change history, code churn** | Are areas changing for independent reasons or constantly edited together? | Must read PRs to distinguish same reason from legitimate broad changes |
| **Bugs, regressions, review time** | Does combining responsibilities incur real maintenance cost? | Influenced by team process and requirement difficulty |
| **Dependency breadth / setup complexity** | How many dependencies must be supplied just to use or test one feature? | Dependency counts do not tell the whole story; do not minimize at all costs |
| **Behavioral and integration tests** | Did splitting preserve outputs and side effects? | High coverage does not equate to testing the right business cases |

### 8.1. Example Before/After Evaluation

A team editing billing code notes:

| Observation | Before splitting | Desired after splitting |
| --- | --- | --- |
| Changing VIP policy | Had to open a class containing SQL and email templates | Localized in `OrderPricing` and policy tests |
| Testing calculations | Had to initialize mock database and mailer | Directly test a pure calculation function/method |
| Changing email template | Risked affecting checkout code | Only edit receipt-sending implementation and content tests |
| Code review | PR contained both pricing and notification edits | Clear responsibility boundaries make scope easy to inspect |
| Failures on save/send | Failure states were unclear | Workflow tested with explicit error-handling decisions |

These are **observable goals**, not guaranteed outcomes after every refactoring. To conclude, the team must compare real PRs, tests, and incidents after the change. A class shrinking from 700 to 200 lines is a data point, but **does not prove by itself** that the design improved.

### 8.2. Cohesion Is Not an Absolute Number

LCOM has multiple definitions and calculation methods depending on the tool; do not directly compare LCOM numbers across tools without understanding the formula. A class composed purely of pure functions using no instance fields can still be a very **conceptually** cohesive module. A class where every method touches a shared `context` can still harbor multiple reasons to change.

Combine metrics with a business question: *"Should these behaviors change together, and who owns the invariants they protect?"*

## 9. How Does Large Class Relate to Other Code Smells?

A Large Class can be the intersection of multiple design smells:

| Smell | Common relationship with Large Class | Diagnostic approach |
| --- | --- | --- |
| **Long Method** | Orchestrating method inside a large class also holds many detailed steps | Extract behavior with clear intent, check whether it forms a new class boundary |
| **Duplicate Code** | Rules are duplicated across functional groups inside the class | Verify identical semantics and reasons to change before consolidating |
| **Feature Envy** | Large class repeatedly manipulates another object's data | Determine who truly owns the data and invariants; consider Move Method/adapter |
| **Shotgun Surgery** | A single change requires editing multiple methods scattered within a class or across classes | Centralize the reason to change in the right component; avoid bad splits that worsen the smell |
| **Large Class** | Too many roles, data, and dependencies in one class | Find cohesive clusters, prioritize boundaries by responsibility |

Do not apply the mechanical rule "Large Class → Extract Class." Sometimes all that is needed is **Extract Function**, renaming, tightening access modifiers, moving one misplaced behavior, or removing a redundant dependency. Choose the technique with the **lowest cost that addresses the true root cause**.

## 10. Three Scenarios for Diagnostic Practice

### Scenario A — A `UserManager` Containing 60 Methods

`UserManager` has methods to verify passwords, compute membership tiers, send welcome emails, export CSVs, and delete user data. Each method group has its own tests, yet when adding a report-export requirement, developers frequently have to edit the constructor and mock unrelated mail services.

**Question:** should it be split into six classes because there are six method-group names?

**Analysis direction:** evaluate reasons to change and dependencies first. Operations sharing user-identity invariants may belong in the same domain model/application component; CSV export may belong to reporting; email sending is a notification port; membership tier calculation is a business policy. Splitting should reduce unrelated dependencies, not follow a fixed method count.

### Scenario B — A `ProtocolParser` Class of 1,200 Lines

A parser has many methods reading tokens, checking syntax, and building a syntax tree per a protocol specification. The class rarely changes, has golden tests, and most methods collaborate to maintain parsing state.

**Question:** is a high line count enough to mandate Extract Class?

**Analysis direction:** not enough. Check whether the parser has one unified responsibility, whether state has invariants that must stay together, and whether tests verify behavior. If the parser for one grammar branch evolves independently, a specialized component might be extracted; if splitting forces state back and forth across many objects, keeping the current structure may be wiser.

### Scenario C — Already Split into Many Classes, Yet Changing One Rule Touches Seven Places

`OrderService` was split into `OrderValidator`, `OrderCalculator`, `OrderRuleMapper`, `OrderFormatter`, `OrderExecutor`, `OrderCoordinator`, and `OrderHelper`. Every change to delivery fee rules requires editing almost all of those classes.

**Question:** why did class count rise while maintainability dropped?

**Analysis direction:** boundaries may have been chosen by technical operation rather than **a unified business rule**. Check where delivery fees are truly owned and which intermediate layers merely forward or pointlessly transform data. Consider consolidating the rule into an appropriate `ShippingFeePolicy` and simplifying orchestration, rather than continuing to create new classes.

## 11. Checklist Before Splitting a Large Class

- [ ] Clearly stated the **independent reasons to change** coexisting in the class.
- [ ] Cross-checked method groups against **data, invariants, and business owners**.
- [ ] Reviewed PR/bug history to test the hypothesis, not just line or method counts.
- [ ] Identified **public contracts** and callers needing backward compatibility.
- [ ] Have characterization tests for critical outputs, operation ordering, and errors.
- [ ] Selected a small cluster with clear boundaries to trial **Extract Class** or **Move Method** first.
- [ ] Checked dependency direction post-split, avoiding circular dependencies and unnecessary shared mutable state.
- [ ] Considered whether **functions or modules** suffice, or if a new class/interface is genuinely needed.
- [ ] Accounted for transactions, data consistency, and performance where those constraints exist.
- [ ] Compared understandability, edit scope, tests, and regression defects after the change.

### Takeaways

**Splitting classes along cohesive responsibilities means bringing data and behavior that share invariants, purpose, and reasons to change under one clear owner.** Large Class is a signal to investigate, not an order to split classes by line count. Use business context, change history, tests, and supporting metrics to define boundaries; preserve contracts at every refactoring step and evaluate the cost of new dependencies after splitting.
