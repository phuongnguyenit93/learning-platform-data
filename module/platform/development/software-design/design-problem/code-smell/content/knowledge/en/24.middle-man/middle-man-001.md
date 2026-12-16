# Identifying a Class That Only Forwards Calls (Middle Man)

A developer is tasked with renaming a column in a revenue report. Starting from the screen, they trace from `MonthlyReportScreen` to `RevenueReportRelay`, and then to `RevenueReportFormatter`. They discover that three methods in `RevenueReportRelay` simply call the corresponding methods on `RevenueReportFormatter`, keeping the exact same parameters, return values, and exception-throwing behavior. The intermediary class does not validate contracts, manage lifecycles, or select a different implementation. The reader has to take an extra step without learning any new concept.

That is a candidate for **Middle Man** (*redundant intermediary*): a class or component that dedicates most of its responsibility to **delegating/forwarding** to another object without creating sufficient design value. The problem is not the use of delegation; delegation is a sound technique for separating responsibilities. The problem is that **the forwarding layer no longer serves an explainable boundary, invariant, contract, or intent**.

Conversely, a class that has only a few lines yet enforces permissions, transforms a V1 API, wraps a transaction, or isolates an external library can be very worthwhile to keep. Therefore, **identifying a Middle Man must be based on the value of the intermediary layer**, not merely by counting methods or measuring class length.

This lesson belongs to the **Middle Man** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module trains you to identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them using context, tests, and metrics, and then choose a refactoring. This lesson focuses on **how to identify a class that only forwards calls**, gather evidence on whether that layer has its own responsibility or not, and choose a safe way to simplify it.

## Learning Objectives

After this lesson, you can:

1. Identify methods that merely **forward** the same parameters, return values, and errors to a collaborator.
2. Distinguish a **Middle Man** from a valuable **Facade, Adapter, Proxy, Decorator, infrastructure port, and application service**.
3. Trace a call path from the caller to the actual behavior, evaluating reading comprehension cost and points of change.
4. Use **Remove Middle Man, Inline Class, or Inline Function** when the contract allows, instead of mechanically deleting classes.
5. Verify outcomes, errors, side effects, ordering, and dependency scopes with tests; avoid exposing infrastructure or breaking public APIs.
6. Know when to **keep an intermediary layer** to protect responsibilities, and when to simply reduce forwarding while preserving the boundary.

## 1. What Is a Middle Man?

**Middle Man** is a code smell where an object has very little behavior of its own and primarily forwards requests to another object. A simple method:

~~~typescript
class ProductInfoRelay {
  constructor(private readonly catalog: ProductCatalog) {}

  getTitle(productId: string): string {
    return this.catalog.getTitle(productId);
  }
}
~~~

is not necessarily wrong. You need to ask: **Why does `ProductInfoRelay` exist?** Does it protect a stable API? Act as a port/adapter? Enforce permissions? Hide a volatile library? Configure dependencies? Or does it merely provide a different name for calling the exact same method?

A pragmatic definition:

> An intermediary layer is suspicious when the cost to read, modify, configure, and test it **exceeds the value of the boundary, contract, and stability it actually provides**.

There is no need for an absolute threshold such as "if 80% of methods delegate, it is a smell." A proper **Decorator** may delegate most methods while adding tracing or access restrictions at critical points. A **Facade** may mostly forward calls yet serve as a public contract relied upon by external clients. Conversely, a class with only **one method** that carries no responsibility can still be a redundant layer.

### 1.1. Example of a Pure Forwarding Method

~~~typescript
class AccountNameBridge {
  constructor(private readonly account: Account) {}

  getDisplayName(): string {
    return this.account.getDisplayName();
  }
}
~~~

Assuming `AccountNameBridge` is **for internal use only**, is not part of a public API, and neither hides a dependency nor holds a policy, the caller can call `account.getDisplayName()` directly. However, if `AccountNameBridge` is a contract that external plugins already depend on, deleting it would be a **breaking change**. Identical method structure alone is not enough to make a decision.

### 1.2. Middle Man Does Not Mean All Delegation Is Bad

Delegation allows an object to hand off a task to an object better suited for that responsibility. For example, `CheckoutService` calls `paymentGateway.charge()` to execute a payment transaction. A `PaymentGateway` layer can protect the domain from a vendor SDK even when there is currently only **one implementation**. That is a **real dependency boundary**, not automatically a Middle Man.

Meanwhile, a `PaymentProcessorManager` class with the exact same signature as `PaymentGateway`, merely forwarding calls and adding no value, might be the layer that warrants examination. Distinguish between a **necessary contract** and a **wrapper with a different name that adds no functionality**.

## 2. Signals for Identifying a Middle Man in Source Code

| Observation | Why is it worth investigating? | What must be verified |
| --- | --- | --- |
| Many methods have the form `return delegate.x(args)` | The class has almost no logic of its own | Does it hide a contract, manage errors, or control dependency scope? |
| Method names are nearly identical to the delegate's | The layer may only be renaming methods | Does the renaming establish domain language or provide compatibility value? |
| Constructor accepts only one collaborator and every method calls it | It may only add an extra step of indirection | Is the collaborator an infrastructure detail that needs to be hidden? |
| Every minor change requires updating signatures in two classes | Causes change propagation and extra tests/mocks | Is there a public contract that must be kept stable? |
| Caller has to wire factory → relay → delegate for a pure operation | Increases wiring and onboarding cost | Does the factory actually handle lifecycle, scope, or configuration? |
| Intermediary layer performs no validation, mapping, policy, or side effect | No visible independent responsibility | Is there cross-cutting behavior from annotations, decorators, or middleware? |
| Class exists only to "future proof" without any actual variants | May be Speculative Generality | Is there a committed extension point or external plugin? |
| Debug stack passes through many forward-only functions | Increases time spent tracing behavior | Is there tracing, metrics, or boundary value that needs to be kept? |

**Search for all execution paths**, not just a single method body. A class with a one-line forwarding method may use a runtime interceptor, be instantiated via a DI container with a special scope, or implement a stable API. Removing that layer without checking may erase a responsibility **not visible in a few lines of TypeScript**.

### 2.1. Tracing the Owner of Behavior

For each suspicious method, explicitly note:

1. **Who is the caller?** HTTP controller, CLI, job, batch, plugin, SDK, or internal module?
2. **Who does it delegate to?** Domain object, infrastructure service, adapter, cache, or external library?
3. **Is there any transformation?** Input, output, errors, authorization, logging, transaction, retry, null/default?
4. **Does it establish a necessary boundary?** Public API, layer boundary, anti-corruption layer, DI port?
5. **If it is removed, what new things will the caller know about?** Internal fields, ORM entities, SQL, vendor SDK, provider config?
6. **Who is responsible for maintaining it?** One shared owner, or multiple teams deploying/changing contracts independently?

If the answer is "internal callers will call the exact same collaborator as before, no new details will be exposed, and no contract or policy will be lost," the likelihood that the class is a **redundant Middle Man** is quite high.

## 3. A Running Example: A Revenue Report Forwarding Class

Suppose an internal application needs to generate report display content from an already validated list of revenues. The operations are **pure functions that write no data, make no network calls, and have no user-specific access control inside the formatter class**.

Illustrative contract:

- Each row has an ISO date `YYYY-MM-DD` and a non-negative integer VND amount.
- `renderCsv()` returns the header `day,total_vnd` and the rows in exact order.
- `summary()` returns the row count and total VND.
- `title()` returns a title based on the given month.
- Formatting operations are called by an internal report screen.

This is a deliberately narrow example to isolate the Middle Man problem. A real system needs to validate data at the boundary, apply CSV escaping for fields containing commas/quotes/newlines, handle report download permissions, and control overflow according to the contract. This lesson does not assume that removing a relay can replace those security layers.

### 3.1. The Formatter Holds the Actual Behavior

~~~typescript
type RevenueRow = Readonly<{
  dayIso: string;
  totalVnd: number;
}>;

type RevenueSummary = Readonly<{
  rowCount: number;
  totalVnd: number;
}>;

class RevenueReportFormatter {
  renderCsv(rows: readonly RevenueRow[]): string {
    const dataRows = rows.map(
      row => row.dayIso + "," + row.totalVnd
    );
    return ["day,total_vnd", ...dataRows].join("\n");
  }

  summary(rows: readonly RevenueRow[]): RevenueSummary {
    return {
      rowCount: rows.length,
      totalVnd: rows.reduce((sum, row) => sum + row.totalVnd, 0)
    };
  }

  title(monthIso: string): string {
    return "Monthly revenue " + monthIso;
  }
}
~~~

The `RevenueReportFormatter` class here is where the **necessary behavior** resides: formatting, summarizing, and generating the title. It has no infrastructure dependencies yet. Inputs are already validated under the lesson's assumptions; if VND can exceed `Number.MAX_SAFE_INTEGER`, an appropriate representation and precision verification are needed before summing.

### 3.2. The Relay Only Forwards the Same Parameters and Results

~~~typescript
class RevenueReportRelay {
  constructor(private readonly formatter: RevenueReportFormatter) {}

  csv(rows: readonly RevenueRow[]): string {
    return this.formatter.renderCsv(rows);
  }

  summary(rows: readonly RevenueRow[]): RevenueSummary {
    return this.formatter.summary(rows);
  }

  title(monthIso: string): string {
    return this.formatter.title(monthIso);
  }
}
~~~

The three methods of `RevenueReportRelay`:

- Do not transform data according to another contract.
- Do not perform permission checks, validation, or policy enforcement.
- Do not catch or re-map exceptions.
- Do not cache, retry, write audit logs, or manage transactions.
- Do not select a different delegate at runtime.
- Do not make formatting functions easier to test: the formatter already contains pure logic.

If this class is **used internally only, with no external consumers or active annotations**, it is a strong Middle Man candidate. It adds another place where method signatures must be maintained without protecting anything new.

### 3.3. The Caller Must Go Through the Relay

~~~typescript
type MonthlyReportView = Readonly<{
  title: string;
  csv: string;
  summary: RevenueSummary;
}>;

class MonthlyReportScreen {
  constructor(private readonly relay: RevenueReportRelay) {}

  build(
    monthIso: string,
    rows: readonly RevenueRow[]
  ): MonthlyReportView {
    return {
      title: this.relay.title(monthIso),
      csv: this.relay.csv(rows),
      summary: this.relay.summary(rows)
    };
  }
}

const formatter = new RevenueReportFormatter();
const relay = new RevenueReportRelay(formatter);
const screen = new MonthlyReportScreen(relay);
const view = screen.build("2026-12", [
  { dayIso: "2026-12-01", totalVnd: 250_000 },
  { dayIso: "2026-12-02", totalVnd: 350_000 }
]);
~~~

To find where to change the CSV header, the reader navigates:

~~~text
MonthlyReportScreen.build()
  -> RevenueReportRelay.csv()
     -> RevenueReportFormatter.renderCsv()
        -> data is actually formatted
~~~

The name `Relay` here accurately reflects that it only forwards; in real code, the class might be named `Service`, `Manager`, `Helper`, `Facade`, `Coordinator`, or `Provider`. **The name does not determine the smell.** You must read **the actual responsibility and contract of the class**.

### 3.4. Separating "Responsibility" from "Class Count"

| Component | Responsibility in the example | What it adds |
| --- | --- | --- |
| `RevenueReportFormatter` | Performs formatting and calculates summary | Needed behavior |
| `MonthlyReportScreen` | Assembles a view for the screen | Naming and shaping `MonthlyReportView` |
| `RevenueReportRelay` | Calls the exact same methods on formatter | One indirection step and one dependency wiring |

Assuming **there is no public API, policy, or lifecycle difference**, the relay creates no independent responsibility. Removing it can leave the system with **fewer concepts** while preserving the two meaningful responsibilities.

## 4. With Sufficient Evidence, How Simple Is Remove Middle Man?

One option is to have `MonthlyReportScreen` depend **directly** on `RevenueReportFormatter`:

~~~typescript
class MonthlyReportScreen {
  constructor(private readonly formatter: RevenueReportFormatter) {}

  build(
    monthIso: string,
    rows: readonly RevenueRow[]
  ): MonthlyReportView {
    return {
      title: this.formatter.title(monthIso),
      csv: this.formatter.renderCsv(rows),
      summary: this.formatter.summary(rows)
    };
  }
}

const formatter = new RevenueReportFormatter();
const screen = new MonthlyReportScreen(formatter);
const view = screen.build("2026-12", [
  { dayIso: "2026-12-01", totalVnd: 250_000 },
  { dayIso: "2026-12-02", totalVnd: 350_000 }
]);
~~~

**What changes** is the call path and wiring: the screen no longer needs a forward-only object. **What must not change** is the CSV content, summation, title, operation order, and error types from the formatter.

This does not mean `MonthlyReportScreen` should know the details of every formatting library or all database models. In the example, the formatter is already a **meaningful API at the same presentation boundary**. If removing the relay forces the screen to directly call SQL drivers or vendor SDKs, that is a sign you are **accidentally deleting a boundary**.

### 4.1. No Need to Delete the Class Immediately If There Are Multiple Consumers

If other callers still use `RevenueReportRelay` and need to migrate incrementally, you can:

1. Switch one internal caller to the formatter.
2. Run behavioral tests and verify wiring.
3. Switch the remaining callers.
4. Delete the relay only when **there are no consumers left and no public/dynamic lookup contracts**.

If the relay is already an **SDK API**, you may need to keep a compatibility adapter along with deprecation/versioning; in that case, immediate deletion is no longer a "structure-only refactoring."

### 4.2. Do Not Turn Relay Removal into a Policy Change

When changing `this.relay.csv(rows)` to `this.formatter.renderCsv(rows)`, do not simultaneously change row ordering, currency rounding, date formatting, or error mapping mechanisms. If the formatter previously had a bug, document the bug and test against the contract; do not mix bug fixes with removing a forwarding layer, as doing so makes root causes harder to trace.

## 5. Distinguishing Middle Man from Facade, Adapter, Proxy, and Decorator

Patterns can look very similar in certain methods. The distinguishing factor is **the verifiable reason the intermediary layer exists**.

| Role | Potential value created | Why you should not delete it just for forwarding |
| --- | --- | --- |
| **Facade** | Provides a stable, easy-to-use API for a complex subsystem | Reduces coupling to multiple collaborators and protects the public contract |
| **Adapter / Anti-corruption Layer** | Translates protocols, data types, errors, units, schemas, or vendor models | Prevents the domain from depending on external details |
| **Proxy** | Defers loading, controls permissions, caches, handles remote access, or manages lifecycle | Manages behavior at the access boundary |
| **Decorator** | Adds logging, metrics, tracing, or policy-driven retries | Adds purposeful cross-cutting concerns |
| **Port/interface** | Decouples business logic from storage, payment, or clock adapters | Preserves dependency direction and dependency substitutability |
| **Application service** | Orchestrates use cases, authorization, transactions, and repository calls | Governs the order and scope of business operations |
| **Redundant Middle Man** | Forwards the same calls without creating a separate contract or responsibility | Only increases call layers, places to edit signatures, and test doubles |

These are **design roles**, not a rule that "any class named Facade is right." A `SomethingFacade` that no longer hides a subsystem, lacks a stable API, or has no independent behavior can become a Middle Man after the system evolves.

### 5.1. A Facade Can Be Thin Yet Still Hide Complexity

~~~typescript
interface StockPort {
  isAvailable(sku: string, quantity: number): Promise<boolean>;
}

interface PricePort {
  totalVnd(sku: string, quantity: number): Promise<number>;
}

class ProductOfferFacade {
  constructor(
    private readonly stock: StockPort,
    private readonly prices: PricePort
  ) {}

  async availableOffer(
    sku: string,
    quantity: number
  ): Promise<{ available: boolean; totalVnd: number }> {
    const available = await this.stock.isAvailable(sku, quantity);
    const totalVnd = await this.prices.totalVnd(sku, quantity);
    return { available, totalVnd };
  }
}
~~~

`ProductOfferFacade` combines results from **two dependencies** into a single meaningful contract. Although short, it does not merely forward the same method. However, in a real system you must ask: must stock and price be snapshots from the same point in time, and do we need permission checks, caching, transactions, or failure handling when one service errors? Short length does not validate a facade if the semantics of the result are not yet defined.

### 5.2. An Adapter Is Thin Yet Protects an API Contract

~~~typescript
type InvoiceResponseV1 = Readonly<{
  invoice_id: string;
  total_vnd: number;
}>;

type InvoiceSnapshot = Readonly<{
  id: string;
  totalVnd: number;
}>;

function toInvoiceResponseV1(
  invoice: InvoiceSnapshot
): InvoiceResponseV1 {
  return {
    invoice_id: invoice.id,
    total_vnd: invoice.totalVnd
  };
}
~~~

The conversion function is only a few lines long, yet it preserves **the V1 public API field names**. Removing the adapter and returning `InvoiceSnapshot` directly would change `invoice_id` to `id` and `total_vnd` to `totalVnd`. That is a **breaking change** if clients depend on the old schema. A short mapper should not be equated with a Middle Man.

### 5.3. A Proxy Is Thin Yet Protects Access Permissions

~~~typescript
type UserContext = Readonly<{
  userId: string;
  tenantId: string;
}>;

interface InvoiceRepository {
  findById(invoiceId: string): Promise<InvoiceSnapshot | null>;
}

interface InvoiceAuthorizer {
  assertCanView(
    user: UserContext,
    invoiceId: string
  ): Promise<void>;
}

class AuthorizedInvoiceReader {
  constructor(
    private readonly auth: InvoiceAuthorizer,
    private readonly repo: InvoiceRepository
  ) {}

  async findById(
    user: UserContext,
    invoiceId: string
  ): Promise<InvoiceSnapshot | null> {
    await this.auth.assertCanView(user, invoiceId);
    return this.repo.findById(invoiceId);
  }
}
~~~

This layer has a short method whose end forwards to the repository, yet it **checks permissions before reading**. Removing it and letting callers use `repo.findById()` directly could bypass authorization. In a real application, permission checks must also bind properly to the **tenant, ownership relationship, returned record, and all queries**, and require tests protecting permissions at the data boundary; the example does not replace a complete security design.

**Principle:** A single forwarding call that adds **one mandatory control** can be more worth keeping than dozens of lines of other computations.

## 6. Detection Metric: Forwarding Ratio Is Useful but Not Decisive

A rough measurement:

\[
R_{\text{forward}} =
\frac{\text{number of call-forwarding-only methods}}
{\text{total number of behavioral methods}}
\]

In the `RevenueReportRelay` example, all three methods are pure forwarding, so `R_forward = 3/3 = 100\%`. This is a **signal**, not an automatic threshold requiring class deletion.

### 6.1. What Counts as "Pure Forwarding"?

A method is **pure forwarding within the scope of analysis** if it:

- Calls a corresponding delegate without making a new decision.
- Preserves the exact semantics of parameters and return values.
- Performs no error handling, required logging, transaction management, or authorization.
- Performs no transformation of units, DTOs, schemas, or policies.
- Does not hide an important public/DI boundary contract outside the method body.

A method that simply does:

~~~typescript
interface StatusReader {
  getStatus(id: string): string;
}

class StatusRelay {
  constructor(private readonly delegate: StatusReader) {}

  getStatus(id: string): string {
    return this.delegate.getStatus(id);
  }
}
~~~

may be forwarding, **but before counting it, you must check decorators, interceptors, dynamic proxies, middleware, and DI mechanisms** affecting the call if the framework uses them. Reading only the source body can miss design value.

### 6.2. Signals to Place Side by Side

| Signal | What does it suggest? | Does not prove on its own |
| --- | --- | --- |
| High ratio of forward-only methods | The class has little logic of its own | That the layer lacks a public contract or cross-cutting value |
| Constructor holds only one delegate | May be an unnecessary wrapper | That the delegate is not a vendor SDK needing isolation |
| Multiple files must be edited on signature changes | Cost of change propagation | That preserving the old API is unnecessary |
| Tests mainly assert "called the corresponding method" | Tests focus on wiring rather than behavior | That the wiring is not an important contract |
| Stack trace passes through multiple forwarding layers | Increased debugging/comprehension cost | That the layers have no tracing role |
| No external callers or registered plugins | Lower cost of internal deletion | That there are no undiscovered dynamic/reflection accesses |
| Exists on a domain → infrastructure boundary | Reason to keep a port/adapter | That every wrapper on a boundary is right |
| Has auth/transaction/versioning | The layer holds a responsibility to protect | That the current implementation is sufficiently accurate and safe |

To evaluate properly, pick a **real change**—such as changing the CSV title or adding a return field—and trace the number of places you have to open, the number of places to update, and the likelihood of breaking consumers. **Actual reading/editing time** matters more than simply reducing class count.

### 6.3. Do Not Count Getter/Setter Methods with a Rigid Formula

A class that only has accessors to protect invariants, or an immutable value object, can be a valid design. A class with one public method where that very method holds a major transaction also has value. The formula above only helps **prioritize review candidates**, not replace identifying the role.

## 7. Remove Middle Man and Hide Delegate: Both Directions Have Their Place

**Remove Middle Man** is the direction of letting the caller invoke the collaborator directly instead of going through unnecessary delegating methods. However, there is an almost opposite direction called **Hide Delegate**, in which an object deliberately hides the relationship between internal objects so the caller **does not have to navigate deep into the structure**.

### 7.1. Remove Middle Man When the Caller Can Know the Delegate

~~~typescript
// Before:
const reportCsv = relay.csv(rows);

// After, when formatter is the appropriate contract for the caller:
const reportCsv = formatter.renderCsv(rows);
~~~

This is fine when:

1. Caller and formatter belong to an **appropriate boundary**.
2. Relay adds no policy, side effect, or compatibility.
3. It does not expose implementation details or dependencies from another layer.
4. Callers and object construction paths have been fully identified.

### 7.2. Hide Delegate When Internal Relationships Need Protection

~~~typescript
class Customer {
  constructor(private readonly account: LoyaltyAccount) {}

  availablePoints(): number {
    return this.account.availablePoints();
  }
}
~~~

In this example, `Customer.availablePoints()` also forwards, yet it **can be valuable** if the goal is to prevent callers from depending on the fact that Customer holds a `LoyaltyAccount` internally. If `Customer` later changes its membership structure, callers only know the **available points concept**, not the `customer.getAccount().getPoints()` path.

Conversely, if `Customer` has 40 methods like `accountX()`, `accountY()` that only forward and callers actually need to operate directly on Account through a stable API, the class can become an excessive Middle Man. You must balance **hiding details that need hiding** and **not fruitlessly re-exporting the entire delegate API**.

### 7.3. Resolving the Tension by Responsibility, Not Slogans

| Question | Leans toward Remove Middle Man | Leans toward Hide Delegate / keep Facade |
| --- | --- | --- |
| Is the delegate a concept the caller should know? | Yes | No, it is a structural detail |
| Does the intermediary class have a public/consumer contract? | No | Yes |
| Does changing the delegate force caller edits if the class is removed? | Negligible | Yes, affects many consumers |
| Does the layer have policy, auth, mapping, or lifecycle? | No | Yes |
| Does the current call path force every change to edit multiple wrappers? | Yes | No, the facade is intentionally stable |
| Does the new layer make the call path harder or easier to understand? | Harder | Easier because it hides complexity |

There is no "standard template" that applies everywhere. **The exact same forwarding method** may be worth keeping in a public API yet redundant in an internal UI module. Use **contracts and reasons to change** to decide.

## 8. When Multiple Wrappers Are Chained Together, Where Do You Start?

A call path might look like this:

~~~text
HTTP Controller
  -> ReportControllerService
    -> ReportFacade
      -> RevenueReportRelay
        -> RevenueReportFormatter
~~~

If each layer simply forwards `renderCsv(rows)`, the reader has to open five files just to reach the logic. However, it may be that:

- `HTTP Controller` maps request/response and authenticates the caller.
- `ReportControllerService` controls authorization/transactions for the use case.
- `ReportFacade` is the public SDK contract.
- `RevenueReportRelay` does nothing.
- `RevenueReportFormatter` produces the content.

In that case, **only `RevenueReportRelay` is a strong candidate**. Deleting the entire chain "because all of them are thin" could push authentication into the formatter and force the domain to know about HTTP.

### 8.1. The "Value of Each Layer" Matrix

| Layer | Verifiable independent responsibility? | Suggested decision |
| --- | --- | --- |
| Controller | Parses request, returns proper HTTP schema/status | Keep HTTP boundary |
| Application service | Authorization, use case, transaction if any | Keep or simplify redundant forwarding parts |
| Public facade | Prevents breaking API for external clients | Keep until a migration/version plan exists |
| Internal relay | No policy, contract, or lifecycle | Consider removing |
| Formatter | Rules for generating CSV and summary | Keep behavior in the right place |

**Diagnose each layer independently.** Removing one relay does not mean every remaining forwarding layer must be deleted. A system can reduce its class count while increasing **coupling or risk** if it exposes external boundaries.

### 8.2. Avoid Replacing One Forwarding Class with Another

~~~typescript
// Before: ReportRelay just calls ReportFormatter.
// Wrong After: ReportDelegationManager again just calls ReportFormatter.
~~~

Renaming `Relay` to `Manager`, moving methods into a base class, or building a factory returning the same delegate does not solve the root cause. You must **remove steps that bring no value**, or add a real responsibility if the architecture requires keeping the boundary.

## 9. Testing: Protecting the Contract When Removing an Intermediary Layer

A **Remove Middle Man** refactoring usually does not change algorithms. However, when changing wiring, you can accidentally change inputs, call order, exceptions, scope, or consumer APIs. You need to test what could be affected, not just test that "the file was deleted."

### 9.1. Independent Fixture for Report Content

Vitest example, assuming the types and classes from sections 3–4 are imported:

~~~typescript
import { describe, expect, it } from "vitest";

describe("MonthlyReportScreen", () => {
  it("preserves the committed view", () => {
    const formatter = new RevenueReportFormatter();
    const screen = new MonthlyReportScreen(formatter);

    const result = screen.build("2026-12", [
      { dayIso: "2026-12-01", totalVnd: 250_000 },
      { dayIso: "2026-12-02", totalVnd: 350_000 }
    ]);

    expect(result).toEqual({
      title: "Monthly revenue 2026-12",
      csv:
        "day,total_vnd\n" +
        "2026-12-01,250000\n" +
        "2026-12-02,350000",
      summary: { rowCount: 2, totalVnd: 600_000 }
    });
  });

  it("preserves result for an empty list", () => {
    const screen = new MonthlyReportScreen(
      new RevenueReportFormatter()
    );

    expect(screen.build("2026-11", [])).toEqual({
      title: "Monthly revenue 2026-11",
      csv: "day,total_vnd",
      summary: { rowCount: 0, totalVnd: 0 }
    });
  });
});
~~~

Expected fixtures are written **independently based on the contract**, not taken from an old `MonthlyReportScreen` while assuming the old output is definitely right. Before/after comparison is also useful for characterization, but both call paths might share the same bug in a rule. Business fixtures are needed for critical results.

### 9.2. Preserving Collaborator Call Order and Count

An intermediary class is sometimes not as pure-forwarding as we think: it might reset default parameters, perform retries, or call a method an extra time. If the caller's contract depends on ordering, use a mock/spy to protect it.

~~~typescript
import { expect, it, vi } from "vitest";

it("calls formatter exactly once for each part of the view", () => {
  const formatter = new RevenueReportFormatter();
  const titleSpy = vi.spyOn(formatter, "title");
  const csvSpy = vi.spyOn(formatter, "renderCsv");
  const summarySpy = vi.spyOn(formatter, "summary");
  const rows: RevenueRow[] = [
    { dayIso: "2026-12-01", totalVnd: 250_000 }
  ];

  new MonthlyReportScreen(formatter).build("2026-12", rows);

  expect(titleSpy).toHaveBeenCalledOnce();
  expect(titleSpy).toHaveBeenCalledWith("2026-12");
  expect(csvSpy).toHaveBeenCalledOnce();
  expect(csvSpy).toHaveBeenCalledWith(rows);
  expect(summarySpy).toHaveBeenCalledOnce();
  expect(summarySpy).toHaveBeenCalledWith(rows);
});
~~~

This test protects the call count in the example, **not as a replacement for outcome tests**. When methods have no side effects and no ordering requirements, overly detailed wiring tests can make tests brittle; keep only valuable assertions when refactoring changes coordination.

### 9.3. Preserving Error Semantics

~~~typescript
it("does not swallow or alter formatter errors", () => {
  const formatter = new RevenueReportFormatter();
  const originalError = new Error("Formatter unavailable");

  vi.spyOn(formatter, "renderCsv").mockImplementation(() => {
    throw originalError;
  });

  const screen = new MonthlyReportScreen(formatter);
  let caught: unknown;
  try {
    screen.build("2026-12", []);
  } catch (error) {
    caught = error;
  }
  expect(caught).toBe(originalError);
});
~~~

In the example, the old relay only forwarded and did not catch, so the new version rethrows **the exact same Error object**; the test uses `toBe` to verify error identity rather than merely matching the message. However, a real adapter might translate a library error into a domain error, attach a retry policy, or mask sensitive details. If you delete it, the caller could expose SQL/vendor errors or return a different HTTP status. That **cannot be considered a contract-preserving refactoring** unless an equivalent mechanism is put in place.

### 9.4. System and Consumer Tests When Touching External Boundaries

| Affected area | Additional checks needed | Example |
| --- | --- | --- |
| Internal pure forwarding | Unit/contract tests, typecheck | Same CSV, title, summary, and exceptions |
| Public SDK or plugin | Consumer/compatibility tests, semver | Method names, imports, signatures still work |
| HTTP facade | Route/status/body/error contract | `snake_case`, `null`, Content-Type, auth |
| Repository adapter | ORM/DB integration tests | Same transactions, data, query permissions |
| Lifecycle/DI | Startup and scope integration tests | Do not hold a request-scoped transaction in a singleton |
| Caching layer | Invalidation, TTL, partition tests | Do not change stale-data semantics outside contract |
| Retry/idempotency | Failure-path and side-effect tests | Do not duplicate charge/save calls due to moved retry |
| Event/logging/audit | Tests/observability matching requirements | Do not drop mandatory audit records |

You do not need to automatically run the entire test suite of a huge repository just to delete a pure wrapper, but **you must never run only unit tests** if you are touching a public API, authorization, transactions, or runtime configuration.

## 10. Step-by-Step Safe Refactoring

A verifiable and rollback-friendly process:

1. **Identify candidates:** which class only forwards? Record each method, collaborator, and any renaming/parameter changes.
2. **Find all callers:** static usages, DI registrations, dynamic lookups, plugins, public exports, test doubles, and reflection if the tech stack involves it.
3. **Map secondary behaviors:** validation, policy, auth, tracing, error mapping, transactions, caching, scope, and config; check decorators/interceptors as well.
4. **Confirm boundaries:** does the caller directly using the delegate follow the right dependency direction? Does it expose ORM/SDK/vendor details?
5. **Capture the contract:** inputs/outputs, exceptions, side effects, ordering, call counts, HTTP/JSON/SQL contracts, and consumers.
6. **Write characterization/contract tests:** test against real requirements, covering both success and relevant error cases.
7. **Migrate one internal caller:** replace the wrapper with the delegate at an allowed boundary without changing the algorithm.
8. **Migrate remaining callers:** keep a compatibility adapter for public consumers if needed; do not delete everything at once without knowing who uses it.
9. **Simplify wiring:** remove bindings, factories, or mocks belonging only to the old class; leave other unrelated dependencies untouched.
10. **Review and measure outcomes:** is the call path clearer, are there fewer places to edit on signature changes, and are tests easier to read? Did any new message chain or coupling emerge?

### 10.1. Specific Refactoring Directions

| Finding | Technique | What must be protected |
| --- | --- | --- |
| Class only forwards all methods to an object of nearly the same responsibility | **Remove Middle Man** | Callers do not expose implementation details they should not know |
| Very thin wrapper class used in only one place | **Inline Class** | Do not turn the receiving class into a Large Class |
| Helper only calls another helper without adding meaning | **Inline Function** | Do not duplicate rules or change evaluation order |
| Wrapper base class holds no necessary contract | **Collapse Hierarchy** when conditions apply | Public/protected API, subclasses/plugins, and state |
| Thin class holds one important invariant/policy | **Keep the class or strip redundant forwarding** | Policy, authorization, transactions |
| Facade is a long-term public contract | **Keep compatibility adapter** and migration plan | Semver, consumers, and errors/serialization |
| Short class hides multiple infrastructure dependencies | **Keep Facade/Adapter** | Dependency direction, formats, lifecycle |

"Deleting the class" is not always the goal. If a class has **two useless forwarding methods and one method carrying real policy**, you can simply **remove the two delegating methods**, keep the meaningful policy part, and redesign how callers use it.

### 10.2. If the Intermediary Class Provides a Public Contract

For example, a library already exports `ReportRelay.csv(rows)` for external plugins. You can do:

~~~typescript
class ReportRelayV1 {
  constructor(private readonly formatter: RevenueReportFormatter) {}

  // Forwarding adapter is kept during the V1 compatibility period.
  csv(rows: readonly RevenueRow[]): string {
    return this.formatter.renderCsv(rows);
  }
}
~~~

In this case, the forwarding method **has compatibility value**. Keeping it so clients can upgrade gradually is a deliberate decision, not a failure to "clean up all Middle Men." Only when there are no consumers left, with a clear migration and deprecation plan, should you consider removing the public API.

## 11. Why Can Fixing a Middle Man Introduce New Bugs?

### 11.1. Exposing Infrastructure Details

~~~typescript
// The goal is not to inject a SQL repository directly into a controller
// if the old application service controlled permissions and transactions.
class InvoiceHttpController {
  constructor(private readonly repo: InvoiceRepository) {}
}
~~~

A controller receiving a repository directly may fit a small architecture **only when** permission boundaries and other use cases are already protected. In a multi-tenant system, removing the service/adapter could cause a route to read data without passing tenant checks. **Do not delete an important boundary just because the methods inside are short.**

### 11.2. Changing DI Scope or Resource Lifetime

A factory might return an object per request, transaction, or tenant. If replaced by a singleton of the delegate, you might hold an **entity manager/transaction** across multiple requests or reuse the wrong tenant's configuration. You must read the DI registrations/scopes of the involved parties within the permitted scope and test at runtime when changing wiring.

### 11.3. Losing Error Mapping

An adapter might translate `SqlUniqueConstraintError` into `DuplicateInvoiceError` so clients never see database details. If you look only at the happy path and remove the adapter, errors may change type/message and leak infrastructure details.

### 11.4. Losing Cache, Retry, Metrics, or Audit

A Decorator might call the delegate after checking the cache or writing an audit record. The end of the method looks like forwarding, yet the layer has **secondary behavior**. Some cross-cutting concerns are triggered by annotations/interceptors rather than appearing directly in the body, making verification even more critical.

### 11.5. Creating Message Chains and Feature Envy

~~~typescript
// After an improper refactoring: caller must know the object graph too deeply.
const city = order.getCustomer().getProfile().getAddress().getCity();
~~~

If a facade previously provided `order.shippingCity()` to hide structure, deleting it can create **Message Chains** or **Feature Envy**. You must keep meaningful APIs on the data owner or provide a reasonable snapshot; do not let callers reach deep into internals just to reduce one method.

### 11.6. Merging All Layers into a Single God Class

An "eliminate intermediaries" campaign might merge the formatter, controller, authorization, SQL, and logging into a single class. File count goes down, but **Large Class** and **Long Method** appear. Evaluate outcomes by **responsibilities and cost of change**, not by the smallest number of classes.

## 12. How Does Middle Man Relate to Other Code Smells?

| Smell | Relationship | Specific diagnostic question |
| --- | --- | --- |
| **Speculative Generality** | Factory/interface/relay built for an unrealized future | Do real consumers, variants, or contracts justify it? |
| **Lazy Element** | A class too small to create sufficient value | Does it have its own invariant, API boundary, or policy? |
| **Inappropriate Intimacy** | Removing the relay may make the caller depend deeply on delegate details | Which data boundary needs to be hidden? |
| **Feature Envy** | After removing the class, the caller may read many fields of another object | Should behavior move to the owner or just change the call path? |
| **Message Chains** | Caller has to traverse `a.b.c.d` to reach data | Is Hide Delegate or a meaningful API needed? |
| **Long Method** | Concentrating behavior in one place may make functions too long | Can helpers/classes with proper responsibilities be kept? |
| **Large Class** | Deleting wrappers and stuffing IO, policy, and formatting into one class | Does the new class have multiple reasons to change? |
| **Duplicate Code** | Improperly removing a relay may copy delegate logic into callers | Is a single real implementation being shared? |
| **Shotgun Surgery** | One signature must be edited across multiple forwarding layers | Is there historical evidence of mandatory multi-point edits? |
| **Data Class** | A data class has wrappers solely to read getters | Is there an invariant or real mapper that needs to exist? |

A class can be both a **Lazy Element** and a **Middle Man** if it does nothing but forward a call. However, you should not infer that every thin wrapper is a smell: distinguish technical responsibilities, business responsibilities, and external contracts.

### 12.1. The Difference Between Middle Man and Feature Envy

**Middle Man** focuses on **a class doing little beyond delegating**. **Feature Envy** focuses on **a method reading and processing too much data from another class**, potentially deciding a rule in the wrong owner.

Example:

~~~typescript
// Middle Man candidate:
return this.catalog.getPrice(productId);

// Feature Envy candidate:
if (account.active && account.points >= pointsToRedeem) {
  account.points -= pointsToRedeem;
}
~~~

The two examples may be related within an architecture, but **the diagnoses are not interchangeable**. Deleting a Middle Man does not automatically fix a rule placed in the wrong class.

## 13. Method for Evaluating a Forwarding-Only Class: Scenario A/B

Build an **evidence ledger** for two classes that both have one-line methods:

| Factor | Internal `RevenueReportRelay` | `AuthorizedInvoiceReader` |
| --- | --- | --- |
| Forwards methods? | Yes, all of them | One step calling repository after auth |
| Mandatory policy/invariant? | No under the assumptions | Yes, invoice view permission check |
| Contract transformation? | No | May have UserContext/authorization boundary |
| Can caller call delegate directly? | Yes, if in the same presentation layer | No if it bypasses the security boundary |
| Risk of breaking API on deletion? | No if no external consumers | Possibly, contract verification needed |
| Decision direction | Consider Remove Middle Man | Keep boundary, test permissions and side effects |

Diagnosis uses **conditional assumptions**. If you discover the relay is actually a plugin API, shift the evaluation to compatibility. If `AuthorizedInvoiceReader` only calls a dummy authorizer and does not constrain queries by tenant, keeping the class does not automatically make it safe—you must verify the **actual authorization mechanism**.

### 13.1. A Short Decision Template

~~~text
Candidate: RevenueReportRelay

Call path:
- MonthlyReportScreen -> RevenueReportRelay -> RevenueReportFormatter

Observations:
- 3/3 methods just forward the same arguments and return the same results
- No validation, policy, auth, cache, mapping, or transaction
- Internal use only and no public/dynamic consumers (verified)

Hypothesis:
- Relay adds no responsibility; adds one indirection step
- Signatures must be updated at two layers when changing the formatter

Plan:
- Have MonthlyReportScreen depend on RevenueReportFormatter
- Migrate call sites and remove relay registration/wiring

Verification:
- CSV, summary, title, and empty data fixtures
- Formatter errors and call counts unchanged
- Typecheck, build/wiring tests within scope

Do not do:
- Remove HTTP authorization, repository adapters, or V1 API
- Change formatting rules while migrating calls

Stop condition:
- No valid consumers of the relay remain
- No reverse dependencies or new message chains introduced
~~~

This template is useful because it records **evidence and responsibilities**, not just a comment saying "one extra class." If external consumer information is missing, explicitly record that removal conditions are not yet met.

## 14. Common Pitfalls When "Cleaning Up" Intermediary Classes

### Pitfall A — Counting Forwarding Ratio and Deleting Every Class Above 80%

The ratio only helps pick places to review. A facade with 90% forwarding that serves as a stable public SDK may be more worth keeping than a class with 40% forwarding whose remaining logic is also meaningless.

### Pitfall B — Renaming Instead of Changing Responsibility

Turning `UserManager` into `UserDelegate` or `UserProxy` while the body still just forwards does not solve the problem. You must clarify the layer's independent value or remove it when safe.

### Pitfall C — Pushing HTTP/SQL/SDK Directly into the Domain

A thin adapter can protect dependency and schema boundaries. Deleting it may cause entities to know HTTP statuses, SQL queries, or vendor SDKs.

### Pitfall D — Removing Authorization Because It Is Only One Line

`await auth.assertCanView(...)` may be the **most important security condition** in the method. If you remove the class, you must keep the same check at another designed and tested boundary so requests cannot bypass it.

### Pitfall E — Removing Hooks/Decorators Without Knowing What the Framework Does

Annotations for transactions, retries, caching, or tracing may execute at runtime. Reading a one-line body is not enough to assert the class has no function.

### Pitfall F — Removing a Factory and Creating a Wrong-Scoped Singleton

A factory might select a connection/transaction per request. Without understanding lifecycle, refactoring can cause one tenant's data to leak into another tenant.

### Pitfall G — Changing Exceptions During Inlining

If an intermediary class catches/normalizes errors, removing it may change error types, error codes, or leak information. You must test failure paths and protect the contract before migrating.

### Pitfall H — Confusing a Compatibility Adapter with a Redundant Class

Sometimes external users still call old methods. A thin adapter used during a migration period has **current value**, even if it can be removed later. Maintain a versioning and consumer migration plan.

### Pitfall I — Removing a Wrapper and Duplicating Logic Across Callers

Replacing `relay.csv(rows)` by having each caller format CSV itself can create **Duplicate Code**. Have callers call **the shared formatter itself**; do not copy the implementation.

### Pitfall J — Creating Longer Message Chains

If callers must call `order.getCustomer().getMembership().getPoints()` instead of a properly responsible API, deleting a forwarding method can increase coupling. Consider Hide Delegate or a named domain method.

### Pitfall K — Treating a Thin Class as a Bug Even Though It Holds Important Policy

A `BillingCommandHandler` class with a few lines that handles permissions, transactions, and idempotency may be the ideal place for coordination. **Brevity** and **class count** are not design quality.

### Pitfall L — Deleting a Layer Without Updating Consumers/Config

Not only source imports, but also DI bindings, plugin registrations, serializable types, reflection, route mappings, and test fixtures may reference the class. Deleting the file first will cause hard-to-find runtime errors.

## 15. Practice Exercises: Identify or Keep?

For each scenario, answer **(1)** what the layer forwards, **(2)** what boundary value exists, **(3)** the appropriate action, and **(4)** what tests prove it?

### Scenario A — Pure Relay for a Formatter

`ReportRelay` has `csv()`, `summary()`, and `title()`, and each method calls a corresponding method on `ReportFormatter`. Only one internal screen uses the relay; there is no special config/DI.

**Hint:** Clear Middle Man candidate. You can have the screen use the formatter directly and remove the relay and redundant registrations. Test payload, error propagation, and instantiation.

### Scenario B — Payment Port with One Implementation

`PaymentGateway` is an interface used by use cases; the single adapter integrates a vendor SDK. One adapter method merely calls `sdk.charge()` after mapping the request.

**Hint:** This may be a real **dependency boundary**. Having one implementation does not prove a Middle Man. Keep the port/adapter if it isolates the domain from the SDK, normalizes results/errors, or enables testing; verify charge and idempotency contracts.

### Scenario C — Controller Calls an Authorization-Checking Service

`InvoiceController` calls `AuthorizedInvoiceReader.findById(user, id)`. The reader checks permissions before calling the repository. A proposal suggests having the controller call the repository directly.

**Hint:** Do not remove the permission check. This is not pure forwarding. If you want to simplify, you must redesign the boundary and test cross-tenant/unauthorized cases first; do not apply a "thin classes must be deleted" rule.

### Scenario D — Public Facade of a Library

`LegacyCustomerFacade.getName(id)` only calls `CustomerDirectory.getName(id)`, but three external plugins use this public API.

**Hint:** The facade has **compatibility value**. You can keep it as a V1 adapter, mark it deprecated, and migrate consumers on a roadmap. Immediate deletion is a breaking change.

### Scenario E — Two Wrappers in the Call Path

`OrderController` → `OrderManager` → `OrderProxy` → `OrderService`; manager and proxy only forward and have no public contract. The service handles authorization and transactions.

**Hint:** Consider removing the manager/proxy and **keeping the service that protects the use case**. Test authorization, errors, transactions, and DI wiring; do not push the repository directly into the controller.

### Scenario F — Logger Decorator

`TracingPaymentGateway` measures duration, writes a trace with a correlation ID, and then calls `PaymentGateway.charge()`. Most remaining methods forward.

**Hint:** A decorator responsible for tracing may be worth keeping. Check sensitive-data policy, propagation, error/finally handling, and scope; do not judge from the forwarding ratio.

### Scenario G — Wrapper That Only Renames a Domain Method

`ShippingQuoteProxy.cost(weight)` calls `TariffCalculator.fee(weight)`, but the proxy is the published name for legacy plugins. New internal code already uses the calculator.

**Hint:** You can migrate internal callers to the calculator; keep the proxy as a compatibility adapter for plugins. Remove only after verified migration.

### Scenario H — Delegation to Hide the Customer Graph

`Customer.shippingCity()` calls `customer.address.city()` so screens do not know about internal address relationships. The method is widely used and the domain owner has committed to this API.

**Hint:** This may be a **valuable Hide Delegate**, not a redundant Middle Man just because it is one line. Determine whether `shippingCity` carries true domain meaning or needs a recipient snapshot; verify Address structural changes do not affect consumers.

### Scenario I — Factory Always Creates One Object Yet Holds Transaction Scope

`UnitOfWorkFactory.forRequest()` returns a per-request Unit of Work, which services then use to commit/rollback. Someone proposes replacing it with a singleton Unit of Work.

**Hint:** It has a necessary lifecycle; do not arbitrarily turn it into a singleton. Test transaction isolation between two requests, rollback, retry, and resource closing.

### Scenario J — Class with Three Forwarding Methods and One Policy Method

`ReportAccessService` has three methods forwarding straight to the formatter, but `download(user, reportId)` checks permissions and streams a file.

**Hint:** Do not delete the entire class. You can remove the three unnecessary forwarding methods, keep the download/authorization method at the boundary. Test that there are no bypass paths and verify any public contract.

### Scenario K — Wrapper Picks Tenant from Global Mutable State

`TenantOrderProxy.get(id)` reads `currentTenantId` from a singleton and calls the repository. The controller plans to call the repository directly to reduce layers.

**Hint:** The proxy carries its own risk of **Global Data/tenant bleed**. Do not simply delete the proxy and forget the tenant. Design tenant context from an authenticated source, pass it explicitly or scope it properly, enforce permissions at the repository, and test interleaving two tenants.

### Scenario L — One-Statement Facade That Translates Errors

`BillingFacade.charge()` calls the gateway and translates vendor exceptions into `PaymentDeclined` per the public contract. The rest is just forwarding.

**Hint:** Error mapping is **valuable behavior**. If you remove the facade, you must preserve the same error semantics at an appropriate adapter/port. Test success, decline, timeout, and ensure no sensitive messages leak.

## 16. Evidence-Based Review Process

When reading a suspicious class, you can use this template:

~~~text
Class name / call path:
- RevenueReportRelay, internal to presentation module
- MonthlyReportScreen -> Relay -> Formatter

Signals:
- 3/3 methods forward with identical parameters
- No result, error, policy, or side-effect transformation
- Constructor holds only RevenueReportFormatter

Boundaries to verify:
- Is Relay in a public SDK or plugin API?
- Are there DI scopes, decorators, interceptors, or dynamic consumers?
- Is a direct dependency on formatter appropriate within the same layer?

If all are no:
- Remove Middle Man
- Screen calls Formatter directly
- Remove relay and unused wiring

Behavior to preserve:
- CSV header/day/amount and row ordering
- Summary rowCount/totalVnd, empty input
- Title and error propagation
- No unintended IO, cache, retry, or auth added

Success criteria:
- Tests/contracts pass within affected scope
- No Message Chains, Feature Envy, or infrastructure coupling created
- Someone editing CSV only needs to locate logic in Formatter
~~~

For large systems, the ledger above should include a **verified list of public consumers and dependency registrations**; if that information is unavailable, record it as a blocker before deleting the class. Concluding "Middle Man" from reading a few lines of source is not enough for high-impact architectural changes.

## 17. End-of-Lesson Checklist

- [ ] Have I distinguished **true forwarding** from **delegation with design value**?
- [ ] Have I correctly identified the **caller, delegate, where behavior executes, and object creation path**?
- [ ] Do most methods in the class merely pass parameters/results without adding decisions?
- [ ] Is there any **authorization, transaction, retry, cache, logging/audit, error mapping, or validation** hidden in the class, decorators, or DI?
- [ ] Is it a **public Facade, Adapter, port, or compatibility layer** relied upon by consumers?
- [ ] If the class is removed, will callers have to know SQL, vendor SDKs, object graph structure, or internal details?
- [ ] Have I checked **dynamic imports, plugins, reflection, DI registrations, and resource lifecycles**?
- [ ] Is there evidence of **navigation cost or multiple edit points** when changing signatures?
- [ ] Is the decision based on **responsibilities and contracts**, rather than a fixed forwarding ratio?
- [ ] Can I remove only some forwarding methods while keeping valuable policies/boundaries?
- [ ] After refactoring, did I avoid introducing new **Message Chains, Feature Envy, Large Class, and Duplicate Code**?
- [ ] Are there tests for outcomes, empty cases, errors, ordering, or call counts at the required contract level?
- [ ] Do API/JSON/DB and public consumers still work as committed?
- [ ] Does dependency scope preserve request, tenant, and transaction boundaries properly?
- [ ] Does the removed class have **no remaining valid consumers**, and have wiring/test doubles been fully migrated?
- [ ] Does the refactored code help newcomers **find where behavior lives** faster?

**Key Takeaway:** **Middle Man** is not an indictment of every thin class or every delegated call. It is a sign that a layer **only forwards without retaining independent value**, lengthening call paths and maintenance. Identify **what a layer protects** before deleting it: public contract, access control, transactions, schema, dependency boundary, or just a redundant intermediate step. If there is no real value, **Remove Middle Man** brings callers directly to the responsible object; if there is a boundary to protect, **keep it or simplify only the redundant forwarding**. A good refactoring decision reduces reading comprehension cost without sacrificing correctness, security, or compatibility.
