# Identifying Large Class Through Responsibilities and Reasons to Change

A class with 1,000 lines of code does not necessarily suffer from *Large Class*. Conversely, a class of only 150 lines that simultaneously decides pricing policies, calls payment gateways, formats emails, and generates revenue reports can still be a serious problem. What needs to be diagnosed is not merely **class size**, but rather: **how many independently changeable responsibilities is the class carrying, and what maintenance risks does combining them create?**

In the **Large Class** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson guides you on how to identify **Large Class** using business context, usage flows, change history, and supporting metrics. This perspective also helps distinguish Large Class from related smells such as **Long Method, Duplicate Code, Feature Envy, and Shotgun Surgery**, thereby choosing evidence-based refactorings instead of splitting classes simply because line counts exceed an arbitrary threshold.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain Large Class as a **design smell requiring investigation**, not a defect that can be concluded from size alone.
- Inspect methods, data, and dependencies to identify **distinct clusters of responsibilities** within the same class.
- Analyze **reasons to change**: who requests changes, which rules change, which parts of the class must be modified, and which parts face unintended side-effect risks.
- Distinguish an overloaded class from a **use-case orchestrator object**, an **aggregate with shared invariants**, or an auto-generated class that is large but has a clear purpose.
- Gather evidence from callers, tests, Git history, change coupling, dependency counts, LCOM, and complexity; understand the limitations of each metric.
- Propose steps for `Extract Class`, `Move Function/Method`, `Extract Function`, or splitting by policy/use case with tests protecting existing behavior, transactions, and contracts.

## 2. What Is a Large Class?

**Large Class** is the name of a code smell when a class has accumulated too much data, too many methods, or too much behavior, often making it hard to understand, hard to test, subject to multiple reasons to change, or creating unnecessary coupling. "Large" can manifest across several dimensions:

| Observation dimension | Initial sign | More important question |
| --- | --- | --- |
| **Size** | Many lines, many methods, many fields | Do those parts serve the same responsibility? |
| **Business coverage** | One class handles pricing, payments, inventory, and email | Do those rules change due to independent requirements? |
| **Data usage** | Method group A only uses fields A; group B only uses fields B | Is there an invariant relationship forcing those groups to stay in the same class? |
| **External dependencies** | Imports many gateways, repositories, clients | Are the dependencies necessary collaborations or leaking implementation details? |
| **Impact of edits** | A small change requires rebuilding setup for many unrelated tests | Is there a way to clarify responsibility boundaries and impact scope? |
| **Cognitive load** | Reading one use case requires skimming past many other features | Can the class's role be explained in one clear idea? |

A class may be large because it holds a lot of valid data, contains a complex yet cohesive algorithm, or consists of auto-generated code. Those cases require separate evaluation. There is no universal rule stating "above N lines or M methods, you must split."

### 2.1. Responsibility Is Not Synonymous with Method

A responsibility is **a role or business reason that causes a component to change**. Multiple methods can work together to serve a single responsibility: for example, a `ShoppingCart` object with `addItem`, `removeItem`, `changeQuantity`, and `calculateSubtotal` to maintain shopping cart behavior and invariants.

Conversely, a single `processOrder` method can contain multiple unrelated responsibilities: calculating promotions, accessing inventory, processing payments, exporting PDFs, and sending marketing campaigns.

Therefore:

- **Many methods ≠ many responsibilities.**
- **Few methods ≠ a single responsibility.**
- **A class with many dependencies ≠ automatically a Large Class.**

### 2.2. Single Responsibility Principle and "Reasons to Change"

The Single Responsibility Principle (SRP) is often interpreted as meaning a module/class should have **one reason to change**. A useful way to apply it is to ask: *"Which business stakeholder groups or independent rules require this class to change?"*

For example, discount policies are updated by the commercial team, inventory reservation timing is decided by warehouse operations, payment gateway protocols are changed by partners, and email content is decided by customer support. If all of those changes require directly modifying the same class because the class holds the details of all of them, this is stronger evidence than line count.

However, SRP should not be interpreted as "each stakeholder group must have one class" or "each method must be extracted into its own class." Boundaries should reflect **real concepts and invariants in the business domain**.

## 3. Running Scenario: OrderService Accumulates Too Many Jobs

Suppose in an e-commerce system, the `OrderService` class initially only accepted order placement commands. Over several iterations, the team added total calculation, invoice email sending, and revenue report generation directly into that class.

The following TypeScript snippet **illustrates shape and responsibilities**; external interfaces such as `OrderRepository`, `PaymentGateway`, or `DraftOrder` are hypothetical application contracts:

~~~typescript
class OrderService {
  constructor(
    private readonly orders: OrderRepository,
    private readonly inventory: InventoryGateway,
    private readonly payments: PaymentGateway,
    private readonly email: EmailGateway,
    private readonly reports: RevenueDataSource
  ) {}

  calculatePayableTotalVnd(draft: DraftOrder): number {
    // Discount, shipping fee, and tax policies.
    return draft.itemsSubtotalVnd
      - draft.discountVnd
      + draft.shippingFeeVnd
      + draft.taxVnd;
  }

  async placeOrder(draft: DraftOrder): Promise<OrderId> {
    // Validate and finalize the order amount.
    // Reserve inventory, capture payment, save order; includes error handling and retry.
    // Detailed implementation is omitted in this example.
    throw new Error("Illustrative method only");
  }

  async emailReceipt(orderId: OrderId): Promise<void> {
    // Select email template, localize content, and send notification.
    throw new Error("Illustrative method only");
  }

  async exportMonthlyRevenue(month: YearMonth): Promise<CsvFile> {
    // Read reporting data and convert to CSV.
    throw new Error("Illustrative method only");
  }
}
~~~

The `throw` statements only mark omitted code, not production implementation practice. The lesson focuses on responsibility analysis. Even if fully implemented, the core issue does not lie in line counts, but in the fact that **changes for unrelated reasons are all performed inside `OrderService`**.

### 3.1. Analysis by Change Requests

Suppose the team receives the following requests:

| Ticket / requesting stakeholder | Reason to change | Actually affected area in `OrderService` |
| --- | --- | --- |
| Business adjusts free-shipping threshold | Pricing policy | `calculatePayableTotalVnd` and price-finalization flow |
| Operations changes inventory hold duration | Inventory allocation process | Part of `placeOrder` |
| Payment partner adds error codes and retry flow | Payment integration and handling | Part of `placeOrder` |
| Customer support changes email template | Notification content | `emailReceipt` |
| Finance changes how revenue is grouped in reports | Reporting rules | `exportMonthlyRevenue` |

If these change groups frequently touch **separate** methods and dependencies, we have a hypothesis: `OrderService` is becoming a container for multiple independent roles.

But note an important distinction: `placeOrder` may need to invoke pricing, inventory, payment, and persistence to **orchestrate a single use case**. Collaborating with four components is not enough to conclude it must be split into four small services. We need to investigate the **policy decisions embedded inside** each step and the **orchestration** responsibility of the class.

### 3.2. Responsibility Group Diagram

~~~mermaid
flowchart TB
    O["Current OrderService"]
    O --> P["Quoting rules"]
    O --> W["Order placement orchestration"]
    O --> E["Email content and sending"]
    O --> R["Revenue reporting"]
    P -. "Business changes policy" .-> CP["Request A"]
    W -. "Inventory / payment changes contract" .-> CW["Request B"]
    E -. "Support changes template" .-> CE["Request C"]
    R -. "Finance changes report" .-> CR["Request D"]
~~~

The diagram shows four different axes of change. **This should not yet be treated as a definitive conclusion** without inspecting callers, shared data, and business invariants. It is a map for asking questions.

## 4. Evidence One: Multiple Independent Reasons to Change

A practical diagnostic technique is to build a **change–responsibility matrix**. Each column is a cluster of methods/behaviors; each row is a valid type of request.

| Request type | Quoting | Order placement | Email | Reporting |
| --- | :---: | :---: | :---: | :---: |
| Change fee rules | **Edit** | Verify output | — | Possibly verify |
| Change inventory hold flow | — | **Edit** | — | — |
| Change payment protocol | — | **Edit** | — | — |
| Change email template | — | — | **Edit** | — |
| Change report calculation | — | — | — | **Edit** |

**Edit** indicates places where logic must be modified for the request; **Verify** indicates flows needing tests to protect behavior. Do not equate "must run tests" with "must edit code."

Looking at the matrix:

- The email and reporting clusters have reasons to change almost completely independent of order placement.
- Quoting rules and price finalization are business-related, so sharing a policy may be intentional.
- The order placement flow may be a legitimate orchestration point; the main question is **whether it owns inventory/payment logic itself or merely invokes their contracts**.

### 4.1. "Who Requests the Change?" Is a Clue, Not an Absolute Rule

Saying "a class should only change for one actor" is a memorable rule of thumb, but it can be applied mechanically. For instance, the same business team might request changes to two independent policies. Conversely, multiple operations teams might jointly alter a single **order-placement invariant**.

Ask more precisely:

> "If rule X changes while rule Y stays the same, does the class require edits in an area completely unrelated to X? If so, does that dependency have a real business reason or does it merely stem from how code was grouped?"

Commit history helps find signals, but it does not replace analyzing contracts and data.

### 4.2. Questions That Cannot Be Answered from Static Code Alone

- Are discount rules and shipping fees part of **the same price-finalization policy**?
- Is the confirmation email a mandatory step for an order to succeed, or just an asynchronous side effect?
- Does the revenue report access current order data, or does it need a snapshot at payment time?
- When payment succeeds but saving the order fails, who is responsible for recovery?
- Do seemingly independent code regions jointly uphold an important invariant?

Answering these questions helps avoid splitting a class in a way that breaks system consistency.

## 5. Evidence Two: Weakly Related Clusters of Methods and Data

A class is often worth investigating when its methods use **different groups of state or dependencies**.

For example, imagine the class has these members:

~~~text
OrderService
├── pricingRules, taxRules
│   ├── calculatePayableTotalVnd()
│   └── previewQuote()
├── orders, inventory, payments
│   ├── placeOrder()
│   └── cancelOrder()
├── email, templates
│   ├── emailReceipt()
│   └── sendDeliveryNotice()
└── reports, reportFormatter
    ├── exportMonthlyRevenue()
    └── summarizeRevenueByChannel()
~~~

If the pricing group does not use email data, the email group does not participate in order-placement invariants, and the reporting group only reads already-written data, relatively clear **responsibility clusters** may emerge.

### 5.1. Reading Cohesion Instead of Just Counting Methods

**Cohesion** describes the degree of relatedness between data and behavior within the same component. To evaluate it practically:

1. List public methods and the responsibilities callers expect.
2. List fields, gateways, repositories, and shared state.
3. Mark which methods actually read/write which pieces of data.
4. Find groups of methods that share invariants and tend to change for the same reason.
5. Check whether there is a mandatory business relationship between seemingly separate groups.

Example of a simple matrix:

| Method | Pricing rules | Inventory/payment | Email/templates | Reporting |
| --- | :---: | :---: | :---: | :---: |
| `previewQuote` | ✓ | | | |
| `placeOrder` | ✓ | ✓ | | |
| `emailReceipt` | | | ✓ | |
| `exportMonthlyRevenue` | | | | ✓ |

This matrix suggests email and reporting might be separated from the class. `placeOrder` intersects with pricing and inventory/payment because it orchestrates a related business action. This is a **connecting edge to analyze**, not automatic proof that it must be split.

### 5.2. Do Not Split Parts That Jointly Uphold an Invariant

A `ShoppingCart` object might contain multiple checks:

- Reject negative quantities.
- Total amount accurately reflects current line items.
- Only apply eligible vouchers.
- Products cannot be duplicated against rules.

These invariant-managing methods may be tightly related. Extracting every setter, validator, and calculator into separate services just to reduce line counts can cause the system to lose its consistency control point. Evaluate **invariant relationships** before splitting along field groups.

## 6. Evidence Three: Cost of Change, Testing, and Coordination

Having multiple roles in one class can incur costs at multiple stages:

### 6.1. Reading and Editing

A developer wanting to change an email must understand a constructor containing payment/inventory dependencies; someone modifying pricing must avoid touching reporting. Unrelated areas create noise during reading and review.

### 6.2. Testing

A unit test for a pure calculation might have to instantiate `OrderService` with a database, payment gateway, and email client even though the test does not use them. Being forced to mock all dependencies just to call one small method is a sign of **inappropriate test boundaries**.

However, having many dependencies in a test for an **orchestrating use case** can be completely normal. The problem is unrelated dependencies appearing in the test of a different responsibility.

### 6.3. Change History and Conflicts

If someone working on reports and someone working on payments frequently edit the same class, merge conflicts become likely or reviews must inspect distant code regions. A few conflicts do not prove a smell, but a recurring pattern can raise investigation priority.

### 6.4. Side-Effect Risk

A change intended only to edit an email template could touch shared mutable state, initialization lifecycle, transactions, or exception handling for order placement. Impact is amplified when responsibility boundaries are unclear.

### 6.5. Coupling and Implementation Dependencies

A class holding many gateways can pull partner API details into business decisions. When a partner changes a schema, many other features may require edits or suffer build impacts. Distinguish **dependencies needed for orchestration** from **deep coupling to implementation details**.

## 7. Diagnostic Workflow from a Real Change Request

Suppose a ticket states:

> "Finance wants to change how revenue is categorized by sales channel. This must not alter order placement logic or the amount charged to customers."

This is a favorable request for diagnosing Large Class because it clearly states what must change and what must be preserved.

### Step 1: Identify Behavior and Scope

Clarify:

- Does the revenue report read finalized data or must it recalculate?
- Is the categorization date the order date, payment date, or refund date?
- Do schemas, grouping rules, access permissions, or export files need to change?
- How must existing payment flows and order data be preserved?

### Step 2: Trace from Entry Point to the Class

Follow the execution path: report export action → API/controller → `OrderService.exportMonthlyRevenue` → query/CSV formatting. Then inspect other methods sharing state or helpers with reporting.

### Step 3: Find Other Reasons to Change

Tabulate recent changes to `OrderService`: fee policy changes, payment API changes, email changes, and report changes. Avoid rushing to label all of them "multiple actors"; identify **rules that can change independently**.

### Step 4: Record Evidence and Hypothesis

| Item | Example |
| --- | --- |
| Suspect class | `OrderService` |
| Request under review | Change revenue grouping by channel |
| Functionality to edit | `exportMonthlyRevenue` |
| Functionality to protect | `placeOrder`, payable price, and order data |
| Responsibility cluster signal | Reporting method uses `RevenueDataSource`, does not use inventory/payment |
| Evidence to verify | Reporting callers; tests; PR history; data schema |
| Hypothesis | Reporting responsibility can be separated from order placement orchestration |
| Scope limitation of conclusion | Unknown whether reconciliation rules tied to order transactions exist |

### Step 5: Decide the Direction of Change

If reporting truly only reads finalized snapshots and aggregation rules are independent, extracting a `RevenueReportQuery` can reduce the risk of affecting the ordering flow. If reporting needs to reuse price-recalculation logic currently inside `OrderService`, determine whether that data should be a **shared pricing policy**, a **historical snapshot**, or a **separate accounting rule** before moving code.

### Step 6: Experiment and Verify

Create tests confirming report output before moving code; ensure order placement tests preserve behavior; compare API schemas and integration tests. In a pure `Extract Class` operation, avoid simultaneously altering revenue calculation rules unless there is a separate requirement and test.

## 8. Metrics to Help Prioritize Investigation

Metrics help locate areas worth reading; they do not replace evidence from reasons to change.

| Metric / signal | What can it suggest? | Limitations when drawing conclusions |
| --- | --- | --- |
| **Lines of Code (LOC)** | The class has a lot of content to read | Auto-generated classes or aggregates can legitimately be large |
| **Method / field count** | May have accumulated many behaviors and state | Many methods may together serve one responsibility |
| **Public method count** | Wide contract surface, hard to express a single role | A facade may intentionally provide multiple entry points |
| **Dependency count / fan-out** | The class knows about many external components | A use-case orchestrator may need many dependencies |
| **LCOM (Lack of Cohesion of Methods)** | Methods share little data | Multiple formula variants exist; no universal threshold |
| **Cyclomatic/cognitive complexity** | Branches are hard to read and maintain | Usually measured cleanly at method level; does not directly prove multiple responsibilities |
| **Churn / commit frequency** | The class is frequently modified | Could be because it plays a central role in the domain |
| **Change coupling** | The class and other files often change together | Large commits, formatting, and renames can create noise |
| **Number of tests/mocks needed** | Isolation for testing is difficult | Depends on test goals and system architecture |

### 8.1. LCOM Must Be Interpreted Carefully

LCOM is a family of metrics attempting to measure **lack of cohesion among methods**, usually based on whether they share instance state. Multiple variants exist (e.g., LCOM1, LCOM4), and their values and interpretations are not completely equivalent.

If `emailReceipt` only uses `email` and `templates`, while `exportMonthlyRevenue` only uses `reports`, the measurement can detect two disjoint groups. However, **stateless** classes, classes orchestrating via dependencies, or services using many pure functions may exhibit poor-looking LCOM despite having clear responsibilities. Therefore, you must inspect contracts, use cases, and reasons to change.

### 8.2. Change History Is Evidence Over Time

Steps for using Git history selectively:

1. Group tickets/PRs by **type of business change**.
2. Inspect which methods or data regions each change type touches.
3. Distinguish mandatory logic edits from tests, renames, formatting, and bulk updates.
4. Note method groups that frequently change for **independent** reasons.
5. Cross-check against the current structure, as old history may not reflect currently running code.

For example: if five recent reporting requests only touched the `exportRevenue...` group and had nothing to do with `placeOrder`, this is useful evidence that reporting has its own axis of change. Do not apply a threshold like "churn above X commits means Large Class."

### 8.3. Prioritization Based on Real Risk

A large class that is rarely modified and well tested may not be a priority. A medium-sized class that repeatedly causes bugs when editing pricing and reporting may deserve earlier attention.

Prioritize investigation based on the combination: **change frequency × cost of editing × defect impact × difficulty of testing**, while also considering the cost and risk of refactoring.

## 9. Distinguishing Large Class from Easily Confused Phenomena

### 9.1. Class Orchestrating Multiple Steps of a Single Use Case

~~~typescript
class PlaceOrderUseCase {
  constructor(
    private readonly pricing: OrderPricingPolicy,
    private readonly inventory: InventoryPort,
    private readonly payments: PaymentPort,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrderCommand): Promise<PlaceOrderResult> {
    // Orchestrate pricing, inventory, payment, and order saving per contract.
    // Needs dedicated transaction, idempotency, and error recovery handling.
    throw new Error("Illustrative method only");
  }
}
~~~

The four dependencies here serve **a single order-placement business flow**. What is worth checking is whether the method sneaks in implementations of the entire pricing table, tax formulas, and payment protocol. If it only orchestrates steps through clear contracts, a high dependency count is not enough to call it a Large Class.

### 9.2. Behavior-Rich Aggregate and Invariants

A domain object like `Order` may contain significant state and methods such as `addItem`, `applyDiscount`, `confirm`, and `cancel` to uphold invariants of **the same order**. Over-splitting it can scatter constraints previously protected in one place, making state bugs hard to control.

The question to ask: do the methods jointly protect one lifecycle and related invariants? If yes, a relatively large class can still be reasonable.

### 9.3. Auto-Generated Class or Mechanical Mapping

Code generated from schemas, protobufs, ORMs, or compilers can have many lines and fields. The primary maintenance issue may lie in the schema and generator, not in manually splitting generated files. Do not use LOC metrics to force refactoring of generated code.

### 9.4. Public Facade

A facade may intentionally bundle many commands to simplify usage, while **detailed implementations are delegated** to separate components. A facade with many methods is not necessarily a Large Class. If it begins owning independent rules itself, the design smell becomes clearer.

### 9.5. Data Class and God Object

**Data Class** primarily holds data and accessors, lacking meaningful behavior; it differs from Large Class though they can co-occur. **God Object** usually refers to an object that knows or controls too many parts of a system; this can be a severe manifestation of responsibility accumulation. These labels aid discussion; they do not replace describing concrete evidence.

## 10. How Does Large Class Relate to Other Code Smells?

| Code smell | Relationship with Large Class | Distinction during diagnosis |
| --- | --- | --- |
| **Long Method** | A large class may contain multiple long methods | Long Method is an issue within one method; Large Class focuses on class-wide responsibility boundaries |
| **Duplicate Code** | Duplicated rules may exist across methods in the class or across multiple classes | Verify duplicates share semantics and change together before consolidating |
| **Feature Envy** | Part of the class deeply reads data belonging to another object | Moving just that behavior may suffice without splitting the entire class |
| **Shotgun Surgery** | A small change requires editing many areas or classes due to scattered logic | Large Class can also exhibit **Divergent Change**: one class is edited for many independent reasons |
| **Large Class** | A class carries too many roles or an unwieldy scope | Requires evidence of responsibility boundaries, not just line count |

### 10.1. Divergent Change and Shotgun Surgery

These two concepts help view the problem from opposite directions:

- **Divergent Change**: *one class* is edited for **many different types of requests**. For example, `OrderService` is edited for quoting, email, and reporting. This is evidence closely tied to Large Class.
- **Shotgun Surgery**: *one type of request* forces edits across **many classes/locations**. For example, editing fee policies in `QuoteService`, `CheckoutService`, `SupportService`, and multiple workers because each place has a copy of the rule.

A design can exhibit both. However, **number of files changed during a rename**, or multiple tests updating to match a contract, is not enough to conclude Shotgun Surgery.

### 10.2. Why Renaming or Splitting Methods Is Not Enough

Renaming `OrderService` to `BusinessManager` does not change responsibilities. `Extract Function` can make one method easier to read while still keeping every policy in the same class. If the root cause is multiple independent request types, you must examine **responsibility ownership**, not just code formatting.

## 11. Proposing Class-Splitting Boundaries from Evidence

For `OrderService` in the example, a candidate design is:

~~~mermaid
flowchart TD
    P["OrderPricingPolicy<br/>Quoting rules"] --> O["PlaceOrderUseCase<br/>Order placement orchestration"]
    I["InventoryPort"] --> O
    G["PaymentPort"] --> O
    R["OrderRepository"] --> O
    N["ReceiptNotificationService<br/>Notification content and delivery"]
    Q["RevenueReportQuery<br/>Finalized reporting"]
    O -. "Order completed event" .-> N
    R --> Q
~~~

The diagram is only a **candidate set of responsibility boundaries**. The event arrow is an option if the system already has suitable infrastructure and contracts; there is no mandatory requirement to turn email sending asynchronous.

### 11.1. Extracting Pricing Policy into an Easily Verifiable Pure Function

Full code example of a narrow responsibility:

~~~typescript
type DraftOrder = {
  itemsSubtotalVnd: number;
  discountVnd: number;
  shippingFeeVnd: number;
  taxVnd: number;
};

type OrderQuote = {
  payableTotalVnd: number;
};

class OrderPricingPolicy {
  quote(draft: DraftOrder): OrderQuote {
    const total = draft.itemsSubtotalVnd
      - draft.discountVnd
      + draft.shippingFeeVnd
      + draft.taxVnd;

    return { payableTotalVnd: Math.max(0, total) };
  }
}
~~~

The simple formula only illustrates the placement of a pure decision; real product rules for tax, discounts, rounding, and negative amounts must be confirmed via requirements and tests. Separating the policy from `OrderService` allows quote previews and price finalization to invoke **the same calculation**, if they truly share the same semantics and policy version.

### 11.2. Keeping Orchestration Responsibility in the Right Place

An order-placement use case can receive `OrderPricingPolicy`, `InventoryPort`, `PaymentPort`, and `OrderRepository`. Its responsibility is orchestrating business steps and managing outcomes, not containing every promotional algorithm or payment protocol itself.

Do not push transactional errors out of sight just to keep a class short. For the flow reserve inventory → capture payment → save order, you must inspect ordering, idempotency, transaction boundaries, and recovery mechanisms when one step succeeds and a subsequent step fails. Moving code into multiple classes while ignoring these concerns can make the system more fragile.

### 11.3. Separating Reporting That Reads Finalized Data

If reporting only queries already-saved order data, `RevenueReportQuery` can serve finance users without depending on payment or inventory gateways. You must check how reporting handles refunds, historical adjustments, and revenue recognition timing. These are separate **reporting rules**, not automatically identical to checkout pricing rules.

### 11.4. Separating Notifications by Business Contract

If email needs to be sent after an order completes, create `ReceiptNotificationService` with templates and the email gateway. Choosing between synchronous calls or events depends on reliability requirements. If using events, you must design idempotency and failure handling so notifications are neither duplicated nor lost.

## 12. Step-by-Step Refactoring to Reduce Risk

Splitting a long-lived class often touches many callers. Small changes, paired with reviews and tests, help catch defects earlier.

### Step 1 — Pick One Concrete Reason to Change

For example, a ticket only modifies revenue reporting. Prioritize verifying and moving the reporting area if its separation is clear, rather than redesigning all of payments and inventory at the same time.

### Step 2 — Record External Behavior

Write characterization tests (*characterization tests*) for currently running outputs, including edge cases and legacy data. If the ticket requires changing behavior, clearly mark which tests preserve old behavior and which describe new behavior.

### Step 3 — First Extraction Slice with Clear Boundaries

Perform `Extract Class` for `RevenueReportQuery` or `OrderPricingPolicy`; move the required dependencies to the new component. Do not pass a giant `SystemContext` object if the new component only needs one repository.

### Step 4 — Preserve Caller Compatibility When Needed

If `OrderService` is an API used in many places, you can keep a delegating method during the transition period:

~~~typescript
class OrderService {
  constructor(
    private readonly revenueReports: RevenueReportQuery
  ) {}

  /** @deprecated Use RevenueReportQuery directly. */
  exportMonthlyRevenue(month: YearMonth): Promise<CsvFile> {
    return this.revenueReports.exportMonthlyRevenue(month);
  }
}
~~~

The example assumes `RevenueReportQuery` has the exact equivalent contract as the old method. Delegating methods should only exist to serve a compatibility plan; callers should be updated and the old path removed according to project policy. Avoid letting two execution paths with diverging logic coexist.

### Step 5 — Check Transactions, Data, and Side Effects

Watch out for cases where refactoring might accidentally change behavior:

- Pricing rules used during preview differ from those at order finalization.
- A transaction is split between saving the order and updating inventory.
- Email is sent before the transaction is guaranteed to succeed.
- Payment capture retry creates duplicate transactions.
- Reporting reads live data instead of a finalized snapshot.
- Exceptions move into the new class but are not handled by callers.

### Step 6 — Test and Review the Diff Within Scope

Run appropriate tests for the newly moved part and flows potentially impacted. Check whether the old class has fewer **reasons to be edited** or merely fewer lines. Only then consider extracting another part if evidence supports it.

## 13. Designing Tests for a Large Class Before and After Splitting

### 13.1. Unit Tests for an Independent Pricing Policy

Example using Jest:

~~~typescript
describe("OrderPricingPolicy", () => {
  const policy = new OrderPricingPolicy();

  it.each([
    [
      "no discount",
      {
        itemsSubtotalVnd: 100_000,
        discountVnd: 0,
        shippingFeeVnd: 25_000,
        taxVnd: 0
      },
      125_000
    ],
    [
      "with discount",
      {
        itemsSubtotalVnd: 500_000,
        discountVnd: 50_000,
        shippingFeeVnd: 25_000,
        taxVnd: 0
      },
      475_000
    ],
    [
      "clamps value per example formula",
      {
        itemsSubtotalVnd: 100_000,
        discountVnd: 200_000,
        shippingFeeVnd: 0,
        taxVnd: 0
      },
      0
    ]
  ] as const)("%s", (_name, draft, expected) => {
    expect(policy.quote(draft)).toEqual({
      payableTotalVnd: expected
    });
  });
});
~~~

This test illustrates that the policy can be verified **without setting up inventory, payment, email, or reporting**. A real system must also test input validity, rounding rules, tax conditions, and finalized price snapshots. Do not take the illustrative formula as a general pricing policy.

### 13.2. Testing the Use Case at Its Boundary

Tests for `PlaceOrderUseCase` should verify:

- The pricing policy is used consistently with finalized order data.
- Inventory reservation and payment capture follow the agreed conditions, ordering, or coordination mechanism.
- When payment fails, results and side effects match the contract.
- When a request is retried, no duplicate orders or duplicate charges occur if the use case requires idempotency.
- No success notification is emitted for unconfirmed orders.
- Historical orders are not accidentally recalculated with new pricing rules.

These belong in use-case/integration tests, not stuffed into unit tests of `OrderPricingPolicy`.

### 13.3. Tests for the Extracted Reporting Part

Test `RevenueReportQuery` with datasets containing paid orders, refunded orders, cancelled orders, and historical data if business-relevant. Verify that the post-refactoring report produces the same results as before for cases outside the change scope. If a ticket changes the **definition of revenue**, new tests must reflect the intentional change.

### 13.4. From Hard-to-Test Code to Architectural Evidence

If previously testing a pricing formula required initializing four unrelated gateways, whereas after splitting you only need to instantiate `OrderPricingPolicy` and pass data, that is a good signal about boundaries. However, do not judge success solely by fewer mocks; ensure tests still protect real usage paths.

## 14. Weighing Trade-Offs Before Splitting

| Expected benefit | Potential cost / risk | Decision question |
| --- | --- | --- |
| Clear rule ownership | More interfaces, class names, and code navigation | Can readers find the right place to edit faster? |
| Independent tests | Extra wiring or DI configuration needed | Do tests eliminate unrelated dependencies? |
| Narrower edit scope | May require updating many callers | Have independent reasons to change truly been separated? |
| Reduced implementation leakage | May increase forwarding/delegation | Is the new contract stable and domain-meaningful? |
| Easier review and task allocation | Risk of creating very thin "shell" classes | Does the split reflect responsibility boundaries? |
| Better invariant protection if placed well | Risk of breaking invariants by scattering state | Must any operations remain atomic inside the same object/transaction? |

If refactoring cost is high while the class rarely changes, has stable behavior, and carries low risk, concluding **do not split yet** can be reasonable. What matters is stating the rationale, evidence, and conditions to revisit later.

## 15. Common Mistakes When Handling Large Class

### Mistake 1: "A Class Over N Lines Is Wrong"

Line count is only a signal to prioritize reading. An algorithm with many cases serving a single responsibility can be long; a short class can still violate boundaries. Do not use static thresholds as architectural decisions.

### Mistake 2: "Every Method Should Be a Service"

This increases the number of components, dependencies, and navigation hops. Multiple methods may jointly uphold business invariants; mechanical splitting makes consistency hard to guarantee.

### Mistake 3: Moving All Data into a Shared DTO

An `OrderContext` object containing pricing, inventory, payment, email, and reporting passed to every new class leaves semantic coupling intact. Contracts should only provide what a component actually needs.

### Mistake 4: Splitting Constructors Just for Neatness

Turning a 12-dependency constructor into a `Dependencies` object containing 12 fields does not clarify responsibilities. You must identify which groups belong to the use case and which are details to isolate.

### Mistake 5: Using a New Name to Hide the Old Problem

Renaming `OrderService` to `CommerceOrchestrator` while the class still calculates prices, writes report data, and formats emails merely changes the label. Names are valuable when they reflect verified responsibilities.

### Mistake 6: Splitting Transactions Without Considering Failures

Moving inventory reservation, payment capture, and order persistence into separate classes may be right, but you must not ignore distributed transactions, retries, idempotency, compensation, and recovery. Class boundaries do not automatically become safe transaction boundaries.

### Mistake 7: Confusing Number of Changed Tests with Logic Scope

Refactoring may force many tests to update how objects are constructed. What needs checking is **whether behavioral assertions were wrongly altered**, rather than treating many changed test files as automatic evidence of Shotgun Surgery.

### Mistake 8: Splitting Multiple Roles in an Unrelated PR

A ticket changing reporting is not necessarily the right time to rewrite payments. Build boundaries with clear evidence first, keeping other parts in a verifiable state.

## 16. Case Study Exercises

### Exercise 1 — Long Class, Single Reason to Change?

`TaxCalculationPolicy` is 800 lines long, has many functions for different invoice types, and is edited whenever tax laws change. Methods share rule tables and are tightly tested. Can we assert it is a Large Class based on LOC alone?

**Hint:** No. Check whether the parts share the tax-calculation responsibility and invariants, readability/testability, and whether independent changes actually occur. Splitting by rule group might be needed, but you cannot conclude that from line count alone.

### Exercise 2 — Few Lines, Multiple Responsibilities

A 120-line `CustomerService` has three methods: create customer, send campaign email, and export revenue report per customer. Each method uses its own dependency and is affected by three different ticket types.

**Hint:** Shows signs of Large Class due to multiple **independent reasons to change** and separate dependency clusters, despite low LOC. Check business scope and contracts before splitting.

### Exercise 3 — Orchestrator with Many Dependencies

`PlaceOrderUseCase` calls pricing, inventory, payment, order repository, and event publisher, but only contains orchestration ordering; detailed policies already reside in separate components.

**Hint:** Not enough evidence for Large Class. High fan-out can be acceptable in an orchestrating use case. Check error handling, contracts, and ordering rather than splitting by dependency count.

### Exercise 4 — Choosing Methods to Move

`OrderService` has `previewQuote`, `placeOrder`, `emailReceipt`, and `exportMonthlyRevenue`. A new ticket only changes the email template. Describe the evidence to gather to decide on `Extract Class` for notifications.

**Hint:** Inspect callers, template/email dependencies, side-effect potential, notification tests, execution paths when orders fail, and change history. If notifications have their own reason to change and data, a `ReceiptNotificationService` is a candidate; do not switch to async without a contract.

### Exercise 5 — Two Smells Pointing in Different Directions

When the free-shipping policy changes, the team must edit `QuoteService`, `CheckoutService`, and `SupportService`. At the same time, `CheckoutService` is frequently edited for payments, inventory, and email.

**Hint:** Multiple places duplicating fee rules suggest **Shotgun Surgery** or **Duplicate Code** for one change; `CheckoutService` changing for many reasons may manifest **Divergent Change** linked to Large Class. Find the true root causes and choose each refactoring by boundary.

### Exercise 6 — Can Splitting a Class Break Invariants?

A `Wallet` class contains many methods for deposit, withdrawal, transfer, and locking the wallet; all must jointly protect a non-negative balance and prevent duplicate transaction processing.

**Hint:** Do not split by method name before understanding invariants and transactions. The class may be large yet cohesive. If payment gateway integration must be separated, keep balance decisions where invariants are protected.

## 17. Large Class Diagnostic Checklist

- [ ] I clearly identified the **usage flow or ticket** driving the inspection of the class.
- [ ] I can describe the class's role and know its distinct **reasons to change**.
- [ ] I distinguished method/line counts from the **actual number of responsibilities**.
- [ ] I grouped methods by data, dependencies, invariants, and business stakeholders.
- [ ] I checked at least one sample change in **policy, integration, or operations** to see impact scope.
- [ ] I distinguished logic that needs **editing** from flows that only need **verification**.
- [ ] I considered the possibility that the class is an intentional orchestrator, aggregate, or facade.
- [ ] I used metrics such as LOC, LCOM, churn, and fan-out as **supporting signals**, not the sole conclusion.
- [ ] I examined related smells: Long Method, Duplicate Code, Feature Envy, Shotgun Surgery.
- [ ] I chose a refactoring boundary with a clear name and business owner.
- [ ] I have tests protecting behavior, side effects, errors, transactions, and historical data if relevant.
- [ ] I checked after refactoring: does the old class have fewer **reasons to change**, or merely fewer lines?
- [ ] I am prepared to conclude **do not split** when evidence is insufficient or risk outweighs benefit.

## 18. Conclusion

**Large Class is best identified by the reasons forcing a class to change and by unrelated responsibilities coexisting unnecessarily.** Line counts, method counts, dependency counts, or an LCOM score can help locate places to investigate, but they do not answer design questions on their own.

When one class handles quoting, payment integration management, email sending, and report generation for independent request types, splitting by responsibility can help isolate risk and make tests easier to understand. Conversely, a large object that upholds shared invariants or orchestrates a clear use case can still be reasonable.

Before applying `Extract Class`, state clearly: **which responsibility is misplaced, which real changes prove it, what behavior must be preserved, and how to verify that the refactoring reduces maintenance cost.** That is the difference between diagnosing a code smell and modifying code merely for appearances.
