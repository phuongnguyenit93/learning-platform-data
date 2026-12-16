# Identifying Central Classes Handling Too Many Business Rules or Technical Details

In a sales system, a `CommerceManager` class can become the place every change passes through: changing discount rules requires editing it, changing email templates also edits it, adding a report format edits it again, and changing data persistence still edits it. Gradually, this class becomes a place many project teams must touch simultaneously, even though each team is doing different work. That is an expression worth investigating of **Large Class**, sometimes called **God Class/God Object**.

This lesson belongs to the **Large Class** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module aims to identify **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, evaluate responsibility and maintainability risks using context, tests, and metrics, and select appropriate refactorings. This lesson focuses on how to recognize a **central class holding too many business decisions or technical details**, while avoiding confusing it with an orchestrating component that has a clear responsibility.

After this lesson, you will be able to:

1. Distinguish **a class with many lines** from **a class with multiple independent reasons to change**.
2. Spot signs of a class simultaneously deciding pricing, permissions, inventory, and reporting while handling databases, formatting, and notifications.
3. Gather evidence from **method groups, dependencies, change history, and testing costs**.
4. Evaluate when an **application service, facade, or orchestrator** legitimately has many collaborators.
5. Formulate responsibility-splitting hypotheses and select **Extract Class, Move Method, Extract Function** in a verifiable way.

## 1. Large Class: The Problem Is Responsibility, Not Just Line Count

**Large Class** is a code smell that appears when a class holds too much data, too many methods, or **unrelated responsibilities**, making it hard for readers to understand and making each change prone to unexpected side effects. Large size is a **signal**; a more important cause is usually low **cohesion** (how tightly behaviors work together toward one purpose) and excessive multi-directional dependencies (**coupling**).

For example:

- An `Invoice` class of 300 lines all describing an invoice model, its invariants, and tightly related behaviors is **not necessarily** a Large Class.
- A `CommonService` class of only 120 lines that checks permissions, calculates discounts, exports CSV, and sends notifications has **multiple independent reasons to change** and is worth investigating.
- A `CheckoutCoordinator` class calling pricing, inventory, order persistence, and receipt sending to complete **one checkout use case** may have many dependencies, yet its orchestration behavior has one clear purpose; it is not automatically a Large Class.

There is no universal threshold like "over 500 lines is a God Class" or "having six dependencies is wrong." Ask:

> When business or technical requirements change, **which parts of the class must be edited and why**? Do those reasons belong to the same clearly describable responsibility?

### 1.1. From Large Class to God Class

`God Class` is a term commonly used when a class **knows and controls too many parts of the system**, serving as a concentration point for logic, state, or decisions that should be distributed along sensible boundaries. Not every Large Class is a God Class, and there is no absolute metric checklist for either label.

A class can be very large because it holds static lookup tables, specialized algorithms, or auto-generated code. Such classes are not necessarily responsibility-splitting problems. Conversely, a small central class that continuously reads/writes state across many subsystems and makes decisions not belonging to it can be more concerning.

### 1.2. Two Common Forms of "Taking On Too Much"

| Form of concentration | Manifestation | Why investigate? |
| --- | --- | --- |
| **Too many business concerns** | One class calculates prices, determines permissions, manages promotions, updates inventory, aggregates revenue | Rules change under different owners and schedules |
| **Too many technical details** | Same class writes SQL, formats CSV/HTML, calls APIs, handles retries, builds file paths, configures SMTP | Changing drivers, export formats, or delivery mechanisms can force edits to business logic |
| **Mixing business and technical concerns** | Checkout method decides discounts while building SQL queries and HTML emails | Testing one rule requires setting up many dependencies; easy to break unrelated things |

Both of the first two forms can appear in the **same class**. In that case, record multiple pieces of concrete evidence instead of concluding generically "this class is too big."

## 2. Diagnostic Signs When Reading a Central Class

### 2.1. Vague Class Name Paired with Broad Responsibilities

Names like `EverythingManager`, `CoreService`, `DataHelper`, or `SystemProcessor` can be a sign that the class lacks a clear scope. However, looking at the name alone is not enough to conclude; `PaymentService` or `OrderFacade` are reasonable names if the project has clear conventions about their responsibilities.

Read the **public methods**, the data types the class holds, and the dependencies it accepts:

~~~text
CommerceManager
  calculateDiscount()
  checkout()
  renderReceiptHtml()
  exportRevenueCsv()
  sendPromotionEmail()
  migrateLegacyOrders()
~~~

These methods may belong to different needs: pricing, order processing, receipt presentation, reporting, marketing campaigns, and data migration. If all truly live inside one class, ask why these capabilities must coexist.

### 2.2. A Small Change Touches Multiple Areas in the Class

When editing discount rules, a developer must also look at revenue reporting and email sending because they share state variables or hard-to-separate helpers. When changing an email template, pricing tests fail due to shared dependencies. This is a sign that responsibilities **are sticking together more than necessary**.

A class changing frequently **does not prove by itself** that it is too large. Important domain objects may legitimately change often. Categorize edits by **reason**, not just total commit count.

### 2.3. Method–Data Structure Splits into Clusters

For example, a class holds `discountRules`, `invoiceTemplate`, `databaseConnection`, and `csvColumnMappings`. One group of methods uses only `discountRules`, another uses only `invoiceTemplate`, and yet another uses only `csvColumnMappings`. These **nearly disjoint field-usage clusters** can be candidates for responsibility separation.

Conversely, in an invoice model class, most methods jointly protect the invariants of `lines`, `currency`, and `taxPolicy`. Sharing many fields can indicate good cohesion even when the method count is high.

### 2.4. Tests Must Set Up the Entire World

A simple test for a pricing formula that still has to mock an email gateway, database configuration, storage, queue, and HTTP client is a sign that pricing may be bound to an overly broad class or constructor. Check whether the calculation can be tested with input/output data, isolated from I/O.

However, **many mocks do not prove Large Class by themselves**. An integration test of a checkout use case has a legitimate reason to instantiate or replace many collaborators. Distinguish *whether you are testing a pricing policy or testing the entire checkout process*.

### 2.5. Dependency Level and Ripple Effects

A central class may import dozens of components from many areas; modifying the class's contract forces many call sites to change. A high dependency count is a signal to look closer:

- **Fan-out:** how many types of external systems or modules does the class directly depend on?
- **Fan-in:** how many components must go through this class to perform tasks?
- **Change coupling:** which components usually require edits together for the same request?
- **Responsibility cohesion:** do methods serve one clear goal together?

These metrics are useful for **locating hotspots**, not for automatically making class-splitting decisions.

## 3. Example: A CommerceManager Holding Many Responsibilities

Consider an abridged TypeScript example. The system needs to look up customers, calculate totals, reserve inventory, save orders, send receipts, and export revenue reports. The following interfaces are hypothetical contracts; they help focus on **class design**, not a complete commerce system.

~~~typescript
type OrderLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type Customer = {
  id: string;
  email: string;
  active: boolean;
  tier: "STANDARD" | "GOLD";
};

type CheckoutInput = {
  customerId: string;
  lines: OrderLine[];
  deliveryZone: "LOCAL" | "REMOTE";
};

type RevenueRow = { day: string; amountVnd: number };

interface Database {
  findCustomer(id: string): Promise<Customer | null>;
  saveOrder(order: {
    customerId: string;
    totalVnd: number;
  }): Promise<string>;
  getRevenueRows(month: string): Promise<RevenueRow[]>;
}

interface Inventory {
  reserve(lines: OrderLine[]): Promise<void>;
}

interface Mailer {
  send(to: string, subject: string, html: string): Promise<void>;
}
~~~

### 3.1. The Design Under Review

~~~typescript
class CommerceManager {
  constructor(
    private readonly db: Database,
    private readonly inventory: Inventory,
    private readonly mailer: Mailer
  ) {}

  // Business pricing rules.
  calculateTotalVnd(
    lines: OrderLine[],
    tier: Customer["tier"],
    zone: CheckoutInput["deliveryZone"]
  ): number {
    const subtotalVnd = lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    const discountedVnd =
      tier === "GOLD" ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
    return discountedVnd + (zone === "REMOTE" ? 50_000 : 0);
  }

  // Orchestrates order placement while also building receipt HTML directly.
  async checkout(input: CheckoutInput) {
    const customer = await this.db.findCustomer(input.customerId);
    if (!customer || !customer.active) {
      throw new Error("Customer unavailable");
    }
    if (input.lines.length === 0) {
      throw new Error("Cart is empty");
    }
    const totalVnd = this.calculateTotalVnd(
      input.lines, customer.tier, input.deliveryZone
    );

    await this.inventory.reserve(input.lines);
    const orderId = await this.db.saveOrder({
      customerId: customer.id,
      totalVnd
    });

    const receiptHtml = "<p>Total: " + totalVnd + " VND</p>";
    await this.mailer.send(
      customer.email, "Order receipt", receiptHtml
    );
    return { orderId, totalVnd };
  }

  // Another requirement: query and format CSV report.
  async exportRevenueCsv(month: string): Promise<string> {
    const rows = await this.db.getRevenueRows(month);
    return [
      "day,amountVnd",
      ...rows.map(row => row.day + "," + row.amountVnd)
    ].join("\n");
  }
}
~~~

The class only has three public methods in the snippet, yet it already interleaves multiple kinds of work:

| Code region | Responsibility type | Request types that cause it to change |
| --- | --- | --- |
| `calculateTotalVnd()` | Pricing policy: GOLD discount, remote delivery fee | Changing discounts, adding promo codes, editing fee tables |
| `checkout()` | Orchestrating order-placement use case | Changing checkout flow, failure handling, inventory reservation policy |
| `receiptHtml` string inside checkout | Formatting receipt content | Changing email template, localization, HTML design |
| `exportRevenueCsv()` | Querying and presenting reports | Changing CSV columns, export rules, report data source |

**Notable signal:** monthly report exports and email template updates can be completely independent of order pricing policies. When they coexist in `CommerceManager`, the class has **multiple reasons to change**, and the name `CommerceManager` does not communicate a clear boundary.

**What is not yet proven:** the example lacks commit history data, change frequency, or real conflict risks when multiple people edit the class. This is a **design-grounded Large Class candidate**, not proof that every project with a similar structure faces severe problems.

Because the exercise focuses on responsibilities, the example intentionally simplifies transactions, product price sources, and email delivery. In a real system, data validation, authorization checks, inventory guarantees, and dedicated error/recovery strategies are required. Refactoring a Large Class **does not automatically solve** those concerns.

## 4. Distinguishing a Legitimate Central Class from an Overloaded One

The same checkout feature may need to interact with pricing, inventory, order data, and email. Having many dependencies **does not mean** a class owns too many responsibilities. The key question is: **does the class orchestrate, or does it make decisions belonging to many different areas itself?**

### 4.1. When a Central Class Is a Purposeful Orchestrator

A `CheckoutService` can have a single responsibility: **completing the checkout use case in the right sequence and under contract**. It calls `PricingPolicy`, `Inventory`, `OrderRepository`, and `ReceiptSender`; each collaborator owns its own details. For example:

~~~typescript
class CheckoutService {
  constructor(
    private readonly pricing: PricingPolicy,
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender
  ) {}

  async checkout(input: CheckoutCommand): Promise<CheckoutResult> {
    const totalVnd = this.pricing.quoteTotalVnd(input);
    await this.inventory.reserve(input.lines);
    const orderId = await this.orders.save(input, totalVnd);
    await this.receipts.send(orderId, totalVnd);
    return { orderId, totalVnd };
  }
}
~~~

This is an **architectural sketch** where types `PricingPolicy`, `OrderRepository`, `ReceiptSender`, `CheckoutCommand`, and `CheckoutResult` act as hypothetical contracts. It is not a drop-in piece meant to compile directly with the example in Section 3. In a real system, customer validation and other business steps must still appear at an appropriate boundary; do not strip them out just to make the function shorter.

What makes `CheckoutService` potentially cohesive is **one primary reason to change**: the checkout orchestration sequence. Adding a promotion type ideally changes only `PricingPolicy`; changing HTML changes only `ReceiptSender` or the corresponding renderer. The orchestration flow only changes if the checkout contract itself changes.

### 4.2. Comparison Table

| Criterion | Well-scoped orchestrator | Overloaded central class |
| --- | --- | --- |
| **Purpose** | Complete one use case or provide a consistent facade interface | "Do everything commerce-related" |
| **Business decisions** | Calls rule owners; contains only needed orchestration logic | Holds multiple independent policies itself |
| **Technical details** | Delegates to contracted adapters/repositories/renderers | Directly handles SQL, HTML templates, CSV formatting, transport |
| **Reason to change** | Primarily when orchestration flow changes | Whenever pricing, reporting, email, persistence, and many other topics change |
| **Testing** | Tests collaboration order and outcomes; policies tested separately | Testing one rule requires setting up many unrelated dependencies |
| **Code structure** | Clear main flow, named steps | Multiple methods/fields belonging to disjoint clusters |

A facade may intentionally provide a unified API to consumers, and a composition root may intentionally know many components to **wire dependencies**. Evaluate according to **architectural role**: is the component the **owner of all rules**, or just the point connecting parts together?

## 5. Diagnosing Large Class via "Reasons to Change"

A simple technique is building a **responsibility map**. For each public method or behavior cluster, note: what knowledge it handles, what it depends on, who requests changes, and which tests must run. You do not need to understand the entire system on the first pass; start with common change flows.

### 5.1. Change Map for CommerceManager

| Hypothetical change | Code area currently touched | Logical owner of knowledge | Risk if kept centralized |
| --- | --- | --- | --- |
| GOLD discount 8% instead of 10% | `calculateTotalVnd` | Pricing/promotion policy | Editing pricing easily collides with checkout and receipt changes |
| Change REMOTE delivery fee | `calculateTotalVnd` | Shipping or pricing policy | Pricing and shipping fee rules tightly coupled |
| Receipt supports two languages | `checkout` building `receiptHtml` | Receipt content builder | Editing notification UI inside transactional flow |
| Revenue report adds a column | `exportRevenueCsv` | Reporting and data export | Changing report format forces editing checkout class |
| Need async receipt delivery | `checkout` and sending mechanism | Checkout workflow + notification system | Risk of altering retry, ordering, and consistency |

**These are hypotheses for analysis**, not actual repository history. For a real system, take a few representative PRs for each change type and verify **who edited what, why, and what was affected**.

### 5.2. Examining Method–Field Affinity

You can create a preliminary matrix: rows are methods, columns are data or dependencies. Mark usage:

| Method | Customer/order DB | Inventory | Mailer | Pricing rules | CSV formatting |
| --- | :---: | :---: | :---: | :---: | :---: |
| `calculateTotalVnd` |  |  |  | ✓ |  |
| `checkout` | ✓ | ✓ | ✓ | ✓ |  |
| `exportRevenueCsv` | ✓ |  |  |  | ✓ |

The matrix shows `checkout` communicates with many parts to complete the use case, whereas `calculateTotalVnd` and `exportRevenueCsv` pursue two different goals. If a class contains more method clusters like these that share very few **business invariants**, that is a cue to investigate cohesion.

However, **few shared fields does not automatically mean low cohesion** in stateless designs, and **many shared fields does not guarantee good cohesion** if every method accesses one giant `context`. This matrix is a tool for asking questions, not a theorem.

### 5.3. Tracing a Real Change Request

Take a recent change, such as "update receipt format." Check:

1. Which parts of `CommerceManager` were modified?
2. Did pricing or reporting tests need edits or fail because of shared boundaries?
3. Why did the renderer have to live inside checkout, or was it just convenient at the start?
4. How would extracting the renderer reduce **the code readers must read, understand, and review** in subsequent changes?

Repeat for a pricing change and a reporting change. If three independent requests consistently enter the same file/class and are hard to test in isolation, evidence of **multiple reasons to change** becomes far stronger than line counts alone.

## 6. Supporting Metrics for Finding Classes Worth Investigating

Metrics should be viewed as a **set of signals** and benchmarked against a suitable project baseline. They do not conclude on their own whether a design is right or wrong.

| Metric / observation | Question it helps answer | Common misinterpretation |
| --- | --- | --- |
| LOC, method and field counts | Is the class unusually large compared to peers in the same role? | Data-mapping classes or auto-generated code can legitimately be long |
| LCOM and cohesion measures | Do method clusters have little data connectivity? | LCOM variants differ; stateless classes can be hard to interpret |
| Fan-out and dependency types | How many subsystems must the class know? | Orchestrators/composition roots may need to know many collaborators |
| Fan-in, call site count | How many places depend on this class? | Widely used API facades may be good design intent |
| Method cyclomatic/cognitive complexity | Are there hard-to-follow methods inside the class? | Long Method and Large Class are two distinct questions |
| Change frequency, code churn | Does the class change often and suffer frequent conflicts? | Core actively developed code naturally has high churn |
| Co-change across PRs and topics | Are multiple responsibility groups dragged into changes together? | API-migration PRs can legitimately modify many files |
| Test setup cost, unrelated mocks | Does testing one rule rely on too much infrastructure? | Integration tests intentionally exercise multiple components |

**Good usage:** use metrics to pick where to read, then gather evidence from responsibilities and change needs. **Poor usage:** enforce `LOC > N` and mechanically extract every few methods into a new class.

You can record a "baseline" for a hotspot: number of independent responsibility clusters, number of places edited in the last two changes, number of unrelated mocks in policy tests, and number of direct dependent classes. After refactoring, compare whether change isolation and testability genuinely improved.

## 7. Example Responsibility Boundaries After Analysis

If pricing, report exporting, and receipt rendering are confirmed to have separate change lifecycles, one option is to reorganize as follows:

~~~mermaid
flowchart TD
  UI["API / Use case caller"] --> CHECKOUT["CheckoutService: order orchestration"]
  CHECKOUT --> PRICE["PricingPolicy: pricing calculation"]
  CHECKOUT --> INV["Inventory: stock reservation"]
  CHECKOUT --> ORD["OrderRepository: order persistence"]
  CHECKOUT --> REC["ReceiptSender: receipt delivery"]
  REC --> RENDER["ReceiptRenderer: content"]
  REPORT["RevenueReportService"] --> QUERY["RevenueQuery: report data"]
  REPORT --> CSV["RevenueCsvFormatter: CSV formatting"]
~~~

This is a **candidate diagram**, not an order to create seven classes. If `PricingPolicy` has no state, a pure function may suffice. If receipts are fixed strings, a simple renderer function may be enough. The choice depends on complexity, change lifecycle, and testability.

### 7.1. Extracting the Pricing Policy

Using the types from Section 3, pricing calculation can be extracted into a pure function:

~~~typescript
function calculateQuotedTotalVnd(
  lines: OrderLine[],
  tier: Customer["tier"],
  zone: CheckoutInput["deliveryZone"]
): number {
  const subtotalVnd = lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
  const discountedVnd =
    tier === "GOLD" ? Math.round(subtotalVnd * 0.9) : subtotalVnd;
  return discountedVnd + (zone === "REMOTE" ? 50_000 : 0);
}
~~~

The function above **preserves the formula** from the initial example. Naming it `QuotedTotal` must match the system's contract; if this is the finalized payable price, the name should reflect that. When pricing logic is shared across places, confirm that those places truly share **the same policy and pricing timestamp**.

### 7.2. Separating Formatting from Checkout Orchestration

~~~typescript
function renderReceiptHtml(totalVnd: number): string {
  return "<p>Total: " + totalVnd + " VND</p>";
}

class CheckoutService {
  constructor(
    private readonly db: Database,
    private readonly inventory: Inventory,
    private readonly mailer: Mailer
  ) {}

  async checkout(input: CheckoutInput) {
    const customer = await this.db.findCustomer(input.customerId);
    if (!customer || !customer.active) {
      throw new Error("Customer unavailable");
    }
    if (input.lines.length === 0) {
      throw new Error("Cart is empty");
    }

    const totalVnd = calculateQuotedTotalVnd(
      input.lines, customer.tier, input.deliveryZone
    );
    await this.inventory.reserve(input.lines);
    const orderId = await this.db.saveOrder({
      customerId: customer.id,
      totalVnd
    });
    await this.mailer.send(
      customer.email,
      "Order receipt",
      renderReceiptHtml(totalVnd)
    );
    return { orderId, totalVnd };
  }
}
~~~

The main point is that `CheckoutService` no longer defines pricing rules or HTML syntax itself. However, it still orchestrates inventory reservation, order saving, and receipt sending; that **may be the right responsibility** of the checkout use case.

### 7.3. Moving Report Export to Its Own Boundary

~~~typescript
function formatRevenueCsv(rows: RevenueRow[]): string {
  return [
    "day,amountVnd",
    ...rows.map(row => row.day + "," + row.amountVnd)
  ].join("\n");
}

class RevenueReportService {
  constructor(private readonly db: Database) {}

  async exportRevenueCsv(month: string): Promise<string> {
    const rows = await this.db.getRevenueRows(month);
    return formatRevenueCsv(rows);
  }
}
~~~

Now changing CSV column order has a clear edit point without opening the order orchestration class. Extracting `RevenueReportService` makes sense if reporting is a use case with its own lifecycle; if the system is very small and exports only one report, a simple function in an appropriate module may suffice.

**Preserving behavior:** post-refactor versions preserve the checkout sequence `findCustomer → validate → calculate → reserve → save → send`, along with the pricing formula, error messages, and CSV/HTML strings in the example. Do not simultaneously fix a bug discovered in legacy code and call the entire change a "behavior-preserving refactoring"; separate specification-driven bug fixes whenever feasible.

## 8. Testing to Ensure Responsibility Separation Does Not Break Business Behavior

An Extract Class or Move Method refactoring can alter **call order, exception behavior, data passed between classes, and side effects**. Therefore, lock down meaningful behavior before changing structure.

### 8.1. Testing Pricing Rules Isolated from I/O

Example with Vitest and the pure function from Section 7:

~~~typescript
import { describe, expect, it } from "vitest";

describe("calculateQuotedTotalVnd", () => {
  const lines: OrderLine[] = [
    { sku: "P-01", unitPriceVnd: 100_000, quantity: 2 }
  ];

  it("keeps item subtotal for STANDARD customer in LOCAL zone", () => {
    expect(calculateQuotedTotalVnd(
      lines, "STANDARD", "LOCAL"
    )).toBe(200_000);
  });

  it("applies 10% GOLD discount then adds REMOTE fee", () => {
    expect(calculateQuotedTotalVnd(
      lines, "GOLD", "REMOTE"
    )).toBe(230_000);
  });
});
~~~

In a real system, include tests for **rounding**, price sources, policy changes, currencies, invalid quantities, and edge cases required by specifications. Test assertions must come from the **business contract**, without assuming the current formula is always right.

### 8.2. Testing Checkout Side-Effect Ordering

An illustrative test can record dependency call order:

~~~typescript
const calls: string[] = [];

const db: Database = {
  findCustomer: async () => {
    calls.push("findCustomer");
    return {
      id: "C-1",
      email: "customer@example.test",
      active: true,
      tier: "GOLD"
    };
  },
  saveOrder: async () => {
    calls.push("saveOrder");
    return "O-1";
  },
  getRevenueRows: async () => []
};

const inventory: Inventory = {
  reserve: async () => { calls.push("reserve"); }
};
const mailer: Mailer = {
  send: async () => { calls.push("send"); }
};

const service = new CheckoutService(db, inventory, mailer);
const result = await service.checkout({
  customerId: "C-1",
  lines: [{ sku: "P-01", unitPriceVnd: 100_000, quantity: 2 }],
  deliveryZone: "REMOTE"
});

expect(result).toEqual({ orderId: "O-1", totalVnd: 230_000 });
expect(calls).toEqual([
  "findCustomer", "reserve", "saveOrder", "send"
]);
~~~

This snippet is an illustrative test body, assuming types, `CheckoutService`, and `expect` are already imported from the corresponding test environment. A complete test must also verify missing customers, empty carts, reserve/save/send errors, and the exact payloads passed to each dependency.

**Note on transactions:** succeeding at reserve while save or send fails may require compensation, an outbox, or retries in a real product. That is a separate design requirement, not automatically solved by splitting a Large Class. When the current goal is behavior-preserving refactoring, first record accurately what the system does and verify any out-of-scope changes if present.

### 8.3. Testing Reporting Independently

CSV export can be tested without setting up inventory and mailer:

~~~typescript
expect(formatRevenueCsv([
  { day: "2026-12-01", amountVnd: 200_000 },
  { day: "2026-12-02", amountVnd: 300_000 }
])).toBe(
  "day,amountVnd\n" +
  "2026-12-01,200000\n" +
  "2026-12-02,300000"
);
~~~

This is a positive signal: report formatting tests **do not need** to know how checkout operates. In a real system, also verify CSV conventions, escaping for special characters, timezones, and number formatting. The example only uses two columns with simple data.

## 9. Choosing Refactoring Approaches by Root Cause

There is no one-size-fits-all formula "one class per responsibility." Choose changes backed by evidence and concrete benefits:

| Finding after investigation | Potentially suitable technique | What to verify |
| --- | --- | --- |
| A cluster of fields and methods only handles reporting | **Extract Class** / move reporting to a separate module | Does this cluster truly have an independent lifecycle and contract? |
| Pricing method needs more policy data than order data | **Move Method** or extract **PricingPolicy** | Who owns pricing rules: order, customer, or promotion policy? |
| A large method inside the class mixes abstraction levels | **Extract Function/Method** | Does the extracted step have one clear intent and clean inputs/outputs? |
| Multiple methods share the same delivery-fee algorithm | Centralize the shared rule | Do flows truly share the same policy and effective timing? |
| Class only orchestrates multiple dependencies | Possibly **keep** the class and clarify names/contracts | Does the class already have one cohesive use case? |
| Class directly depends on SQL/HTTP/templates due to missing boundaries | Extract repository/adapter/renderer or define ports | Does it reduce overall coupling without creating empty abstraction layers? |

In particular, do not default to **Move Method** into `Customer` just because a method reads many `Customer` fields: that could also point to **Feature Envy**, requiring identification of the business owner. Likewise, do not dump everything into `CommonUtils` or create dozens of `Helper` classes with unclear responsibilities; that merely moves the "God Class" somewhere else.

### 9.1. Verifiable Step-by-Step Refactoring

1. **Document current state:** public APIs, business contracts, side-effect order, error behavior, and consumers of the class.
2. **Group responsibilities:** mark clusters such as pricing, order orchestration, receipt rendering, reporting, persistence, etc., based on code and change history.
3. **Pick the lowest-risk cluster to extract:** usually start with pure calculations or formatters that can be tested independently.
4. **Preserve behavior:** write characterization tests when tests are missing; run relevant tests and compare before/after inputs and outputs.
5. **Shift boundaries incrementally:** use Extract Function, Move Method, or Extract Class; update call sites and needed dependencies.
6. **Check coupling:** avoid circular imports, upward layer dependencies, overly broad context objects, and unintended public API changes.
7. **Re-evaluate:** does changing a pricing rule still require opening the reporting class? Do reporting tests still need to mock the mailer?

If changes touch public APIs, serialization, dependency injection, transactions, or concurrency, a compatibility plan and deeper verification are required. Splitting a class must not accidentally alter execution order or introduce data risks.

## 10. Pitfalls When Diagnosing and Splitting Classes

### Pitfall A — Measuring Only Lines or Dependency Counts

An 800-line class is not necessarily a God Class. A 30-line composition root may depend on 20 adapters because its job is wiring the application. Similarly, a 100-line class with five unrelated responsibilities is still worth inspecting.

### Pitfall B — Extracting Every Method into Its Own Class

~~~text
CommerceManager
  ├── CalculateTotalClass
  ├── SaveOrderClass
  ├── FormatCsvClass
  └── SendReceiptClass
~~~

Merely turning methods into generically named classes without establishing data ownership or change goals gives the system many small classes with tangled circular dependencies. **More classes** does not equal **better cohesion**.

### Pitfall C — Moving All Logic Behind a New Facade

~~~text
CommerceManager → CommerceFacade → CommerceCore → CommerceHelper
~~~

If every layer merely forwards calls while all decisions remain centralized and mutually dependent, maintenance risk has not decreased. A facade is useful when it provides a **stable interface** while underlying responsibilities have been sensibly separated.

### Pitfall D — Treating a Transaction-Managing Class as Wrong

A use case may have to guarantee update ordering across multiple data sources. A class orchestrating a transaction is not necessarily a God Class if it does not hoard policy details of every subsystem. Mechanical splitting can break data consistency boundaries.

### Pitfall E — Splitting Before Knowing Why Methods Coexist

Some behaviors must jointly protect **an invariant**. For instance, `reserve`, `release`, and `availableQuantity` on an inventory model may belong close together. Moving each method to a separate service can make invariants hard to maintain and increase chatter between objects.

### Pitfall F — Confusing Large Class with Functional Bugs or Security Flaws

Large Class describes structural risk. If checkout calculates totals incorrectly, that is a **bug** requiring tests and specification fixes. If permission checks are missing or untrusted input reaches sensitive operations, that may be a **security vulnerability**; renaming and splitting classes does not prove it is fixed. The same class can contain multiple kinds of issues, and each requires its own evidence.

## 11. Diagnostic Practice: Which Class Truly Has a Problem?

Evaluate the scenarios and note **available evidence / what still needs verification / possible direction**.

**Scenario A.** `OrderApplicationService` is 150 lines; its constructor receives `PricingPort`, `InventoryPort`, `OrderRepository`, and `EventPublisher`. It only has `checkout()` and `cancel()`, mainly orchestrating named steps.

**Scenario B.** `CustomerManager` is 600 lines: calculates discount eligibility, builds SQL queries, exports revenue CSVs, and sends marketing emails. In three recent PRs, changing email templates or changing reports both forced opening this class.

**Scenario C.** `CurrencyRateTable` contains 900 lines of auto-generated mapping data and only exposes lookup APIs by currency code.

**Scenario D.** `SubscriptionCoordinator` is 280 lines orchestrating renewals. Beyond orchestration, it applies tax formulas directly in three methods and manually constructs webhook JSON. A tax update once missed one of those spots.

**Scenario E.** `Invoice` is a domain entity with 30 short methods, all using `lines`, `currency`, and `status` and enforcing the rule "immutable once issued."

### Suggested Answers

| Scenario | Evidence-based assessment | Next step |
| --- | --- | --- |
| **A** | Insufficient evidence for Large Class; an orchestrator with many dependencies is reasonable | Review use-case scope, tests, transaction boundaries; do not split just for constructor length |
| **B** | Strong **Large Class** candidate: multiple responsibility clusters and independent change history | Map method–field usage, test policies, and extract reporting/email once boundaries are clear |
| **C** | High line count but no mixed responsibilities shown | Check data generation process, API contract, change cost; likely keep as-is |
| **D** | Suspect **Large Class**, plus **Duplicate Code** in tax logic and **Shotgun Surgery** risk | Verify shared tax policy, test renewal flows; extract formula/serializer by ownership |
| **E** | Many methods may still have **high cohesion** around one invariant | Inspect change history and cohesion; avoid splitting in ways that weaken invariant protection |

In Scenario D, the same location can contain multiple smells at once. However, each label must be verified separately: **Duplicate Code** requires two or more implementations of the same rule; **Shotgun Surgery** requires traces of scattered edits. Do not infer everything from line counts alone.

## 12. Checklist When Reviewing a Central Class

- [ ] Can I describe **one stable purpose** of the class in a single sentence?
- [ ] Do the methods jointly serve that purpose, or split into independent responsibility clusters?
- [ ] Is the class **orchestrating** components or **owning** multiple unrelated business decisions?
- [ ] Does the class directly handle SQL, templates, formatting, transport, or configuration despite dedicated boundaries existing?
- [ ] Do changes to pricing, reporting, notifications, and persistence frequently force edits to the same class?
- [ ] Do PR history, method–field affinity, coupling, and test costs corroborate the hypothesis?
- [ ] If it is a facade/composition root/application service, are many dependencies a consequence of a legitimate role?
- [ ] If splitting the class, who is the new **owner of data and invariants**; which direction will dependencies flow?
- [ ] Do tests protect behavior, side-effect order, error messages, and public contracts before/after the change?
- [ ] Does the new split actually reduce edit locations, unrelated mocks, and review scope, or merely increase class count?

**Key takeaway:** A central class deserves to be called a **Large Class** when it **concentrates multiple responsibilities, decisions, or details that change independently**, making maintenance and testing difficult. Examine **reasons to change, business ownership boundaries, and actual dependencies**, verify with tests and metrics, and then extract only what is genuinely beneficial. Line counts or collaborator counts only point the way; refactoring decisions must stem from the class's responsibility in the system.
