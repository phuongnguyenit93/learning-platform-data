# Interpreting Line Counts, Parameter Counts, and Class Size in Context

A team reviews a pull request and notices that `OrderPricingService` is 620 lines long, its constructor takes 9 dependencies, and `calculateTotal` takes 11 parameters. One reviewer suggests splitting the class because it is "over 500 lines"; another suggests bundling the parameters into an object to cut the count from 11 down to 1. Both changes could be useful, yet **those numbers alone are not enough to draw a conclusion**. The class might contain a cohesive complex algorithm; 11 parameters might represent an explicit protocol; an object with 11 fields might simply hide an awkward API.

Line counts, parameter counts, and class sizes are **quantitative signals for asking questions**. They help locate code worth inspecting, track trends, and prioritize reviews. They do not directly measure responsibilities, understandability, coupling, or maintainability. To draw conclusions, you must place measurements alongside business context, dependency structure, change history, and tests.

This lesson belongs to the **Tools and Metrics** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibility and maintainability; verify with context, tests, and metrics; and choose appropriate refactorings instead of making mechanical changes.

Core takeaway of this lesson:

> **Do not refactor just because a number crosses an arbitrary threshold. Use line counts, parameter counts, and class size to find the right questions to investigate: how many jobs is the code doing, why do those jobs change, and do callers have to know too many details?**

We will distinguish counting methods, read these three metric groups in context, inspect a before-and-after TypeScript example, incorporate change history and tests, and select tools/metrics to track trends without turning numbers into formalistic targets.

## 1. Metrics Are Signals, Not Verdicts

A metric only measures a specifically defined property. For example:

- **Lines of Code (LOC):** number of lines under a specific counting rule;
- **Parameter count:** number of parameters in a function/method signature;
- **Class size:** may be line count, method count, field count, or another metric set;
- **Cyclomatic complexity:** estimated number of linearly independent paths from control flow;
- **Cohesion/coupling:** concepts describing internal relatedness and inter-component dependencies.

No single metric fully answers the question "does this class have a single responsibility?"

### 1.1. Three Layers of Interpreting Metrics

| Layer | Question | Example |
| --- | --- | --- |
| **Observation** | What did the tool measure? | The class has 620 lines under the current counter |
| **Hypothesis** | What might that indicate? | The class might hold multiple workflows or categories of logic |
| **Verification** | What evidence confirms or refutes it? | Methods, callers, co-change, tests, owners, and reasons to change |

Do not jump straight from observation to a refactoring decision. Form a hypothesis first, then gather evidence.

### 1.2. The Same Number Can Mean Different Things

| Observation | Likely a Problem When... | Potentially Reasonable When... |
| --- | --- | --- |
| 700-line file | Holds multiple responsibilities and independent change axes | Generated code, a data table, or a cohesive domain-specific parser |
| 90-line method | Mixes validation, I/O, policy, and formatting | Sequential algorithm with one clear purpose, good naming, and tests |
| 8-parameter function | Callers must coordinate multiple concepts and often swap order | Each parameter is an independent, clear, stable option |
| 25-method class | Methods serve unrelated business groups | Cohesive facade/aggregate with small, focused API methods |
| 10-dependency constructor | A single service carries multiple reasons to change | Application orchestrator genuinely coordinating a 10-boundary workflow |

### 1.3. Do Not Set a Universal Threshold

Thresholds like "methods under 20 lines," "classes under 200 lines," or "functions under 5 parameters" can serve as **initial warning conventions** for a team, but they are not design laws.

A threshold is only useful if it:

- Fits the language, framework, and code type;
- Is applied consistently;
- Has a clear exception-handling process;
- Provides a strong signal-to-noise ratio without too many useless warnings;
- Is revisited as the architecture or codebase evolves.

If a team optimizes purely to pass rules, code can get chopped into meaningless tiny functions/classes or wrapped in confusing parameter objects.

## 2. Understanding Line Counts Properly

"Line count" sounds simple, yet there are multiple ways to count. Before comparing two files or setting a threshold, know which type of line the tool counts.

### 2.1. Common Types of LOC

| Metric | What It Counts | Caveats |
| --- | --- | --- |
| **Physical LOC** | Total physical lines in a file | One statement can span multiple lines |
| **SLOC / Source LOC** | Lines containing source code per tool rules | May skip blank/comment lines; macro and line-continuation handling varies |
| **Comment LOC** | Comment lines | Long comments do not prove code is easy to understand |
| **Blank LOC** | Empty lines | Depends on formatting |
| **Logical statements** | Statements or logical units recognized by a parser | Hard to compare across languages |
| **Executable LOC** | Lines capable of executing per tool rules | Not synonymous with branch count or complexity |

A 100-physical-line file might contain 30 statements or 100 statements. A formatter can increase line count without changing any logic.

### 2.2. Example: Same Logic, Different Line Counts

~~~ts
// Compact formatting
export function total(items: readonly number[]): number {
  return items.reduce((sum, item) => sum + item, 0);
}
~~~

~~~ts
// Same logic, wrapped across more lines
export function total(
  items: readonly number[]
): number {
  return items.reduce(
    (sum, item) => {
      return sum + item;
    },
    0
  );
}
~~~

Both versions have different physical line counts, yet identical responsibilities. Do not use physical LOC to judge which version is easier to maintain without inspecting style and semantics.

### 2.3. Which Files Should Be Excluded From Measurement?

When measuring source code maintained by the engineering team, define the scope:

- Generated code and build outputs;
- Vendored/copied third-party dependencies;
- Snapshots, large fixtures, or data files;
- Schemas/generated clients;
- Migrations;
- Test code;
- Configuration and markup;
- Notebooks, SQL, or DSLs.

There is no single exclusion rule for every goal. For instance, if measuring **overall maintenance burden**, test code matters too. If measuring production source, you may separate tests/generated/vendor code. Always state the scope clearly to keep comparisons valid.

### 2.4. LOC Does Not Directly Measure Complexity

A 1,000-line file holding a static mapping table can have fewer branches than a 30-line function with deeply nested conditionals. A 200-line parser can be a cohesive unit; a 40-line method might calculate tax, send emails, update state, and render HTML.

Combine LOC with:

- Cyclomatic/cognitive complexity;
- Number of responsibilities and reasons to change;
- Call graph/dependency graph;
- Cohesion/coupling;
- Co-change history;
- Test coverage and ability to verify behavior.

## 3. Interpreting Method Size and Long Method

Method size is typically measured by lines, statements, or tokens. Large size is a cue to read carefully, yet **Long Method is a problem of focus and comprehensibility**, not pure counting.

### 3.1. Stronger Signals Than Line Count

- The method has multiple sections commented or named after distinct business phases;
- One block reads data, another evaluates policy, and another writes data;
- Multiple temporary variables stay alive across unrelated sections;
- Deep nesting forces readers to hold many conditions in working memory;
- The same method has multiple reasons to change;
- Callers only need part of the result yet must execute the entire workflow;
- Tests must set up many collaborators just to verify one small branch.

A 15-line method can still be a cognitive Long Method if every line packs dense expressions and multiple decisions. An 80-line method can remain easy to read if it is a sequential algorithm with clear steps and no mixed responsibilities.

### 3.2. Do Not Confuse Line Count With Control-Flow Complexity

A 40-line method might have a single simple branch. A 20-line method might contain 8 branches and compound conditions. Cyclomatic complexity is usually based on decision points; cognitive complexity tries to reflect reading difficulty from control flow and nesting. These two metrics serve a different purpose than LOC.

### 3.3. Example of a Long Method Mixing Multiple Jobs

~~~ts
export type CartLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type CheckoutRequest = Readonly<{
  customerId: string;
  lines: readonly CartLine[];
  couponCode?: string;
  deliveryZone: "local" | "remote";
}>;

type CheckoutResult = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
  shippingVnd: number;
  totalVnd: number;
}>;

class CheckoutService {
  async checkout(
    request: CheckoutRequest
  ): Promise<CheckoutResult> {
    // Input validation
    if (request.lines.length === 0) {
      throw new Error("Cart is empty");
    }
    for (const line of request.lines) {
      if (
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0
      ) {
        throw new Error("Invalid cart line");
      }
    }

    // Calculate subtotal
    let subtotalVnd = 0;
    for (const line of request.lines) {
      subtotalVnd += line.quantity * line.unitPriceVnd;
    }

    // Load and apply coupon
    let discountVnd = 0;
    if (request.couponCode) {
      const coupon = await this.coupons.find(request.couponCode);
      if (
        coupon &&
        coupon.customerId === request.customerId &&
        coupon.active
      ) {
        discountVnd = Math.min(
          Math.floor(subtotalVnd * coupon.rateBasisPoints / 10_000),
          coupon.maximumDiscountVnd
        );
      }
    }

    // Calculate shipping fee
    let shippingVnd = request.deliveryZone === "local"
      ? 15_000
      : 45_000;
    if (subtotalVnd - discountVnd >= 300_000) {
      shippingVnd = 0;
    }

    // Persist order and send notification
    const totalVnd = subtotalVnd - discountVnd + shippingVnd;
    await this.orders.create({
      customerId: request.customerId,
      subtotalVnd,
      discountVnd,
      shippingVnd,
      totalVnd,
    });
    await this.email.sendCheckoutConfirmation(request.customerId);

    return {
      subtotalVnd,
      discountVnd,
      shippingVnd,
      totalVnd,
    };
  }

  // Dependency declarations omitted from this example.
  private coupons!: {
    find(code: string): Promise<{
      customerId: string;
      active: boolean;
      rateBasisPoints: number;
      maximumDiscountVnd: number;
    } | undefined>;
  };
  private orders!: {
    create(input: unknown): Promise<void>;
  };
  private email!: {
    sendCheckoutConfirmation(customerId: string): Promise<void>;
  };
}
~~~

What needs investigating is not how many lines the method spans. This method contains at least these behavioral groups:

1. Cart validation;
2. Subtotal calculation;
3. Coupon lookup and application;
4. Shipping fee calculation;
5. Total calculation;
6. Order persistence;
7. Email sending.

These groups may have different owners and reasons to change. That is stronger evidence than the LOC number.

### 3.4. Refactoring Direction

- Keep validation at the boundary or in an appropriate value object;
- Extract subtotal/discount/shipping calculations into policies/functions with explicit inputs and outputs;
- Let the application use case orchestrate data and persistence;
- Send emails via an event/notification handler if synchronous execution inside the request is unnecessary;
- Test each policy independently and test the workflow at the application boundary.

You do not need to create a class for every extracted piece. A pure function can be a better abstraction.

## 4. Interpreting Parameter Counts

Parameter count helps evaluate **API usability cost**. A function with many parameters can make callers forget argument order, pass wrong units, or need to know too many concepts. Yet parameter count alone does not directly measure coupling or cohesion.

### 4.1. When Many Parameters Actually Create Risk

- Multiple parameters share the same primitive types such as `number`, `string`, `boolean`;
- Argument order is hard to remember;
- Certain parameters always appear together;
- Callers must read the implementation to understand how parameters interact;
- Many optional parameters create hard-to-test state combinations;
- Adding a new rule forces signatures to change repeatedly;
- A method needs only a small slice of a large object yet accepts the whole object;
- A boolean parameter switches between two distinct behaviors.

Example:

~~~ts
function createInvoice(
  customerId: string,
  subtotal: number,
  tax: number,
  discount: number,
  currency: string,
  country: string,
  dueDays: number,
  includePdf: boolean
): void {
  // ...
}
~~~

Callers can accidentally swap `tax` and `discount`, or pass `dueDays` where `country` belongs if types do not catch it. A long signature also ripples new fields across many callers.

### 4.2. Parameter Count Does Not Reflect Semantics

A function with 6 well-named, independent, and necessary parameters can be easier to use than one with 2 vague parameters:

~~~ts
calculate(a, b);
~~~

Therefore, count **how many concepts the caller must coordinate**, not just commas.

### 4.3. Primitive Obsession and Units

~~~ts
function charge(
  accountId: string,
  amount: number,
  currency: string,
  timeout: number,
  retry: number
): Promise<void> {
  // ...
}
~~~

`amount` might be VND, cents, or a float; `timeout` might be milliseconds or seconds; `retry` might be max attempts or attempts already made. This signature has few parameters, yet its semantics remain unclear.

Value objects or type aliases can clarify meaning:

~~~ts
type Money = Readonly<{
  amountMinor: number;
  currency: "VND";
}>;

type RetryPolicy = Readonly<{
  maxAttempts: number;
  timeoutMs: number;
}>;

function charge(
  accountId: string,
  amount: Money,
  retryPolicy: RetryPolicy
): Promise<void> {
  // ...
}
~~~

Objects help when they group data that belongs together meaningfully. However, if `RetryPolicy` merely bundles two values with no shared lifecycle and no related behavior, an object can be unnecessary ceremony.

## 5. Parameter Object: Grouping Concepts, Not Hiding Problems

**Introduce Parameter Object** fits when multiple parameters form a named concept, are used together, or share validation rules/invariants.

### 5.1. Before: Many Related Parameters

~~~ts
function calculateShipping(
  subtotalVnd: number,
  zone: "local" | "remote",
  speed: "standard" | "express",
  weightGrams: number,
  fragile: boolean
): number {
  // ...
  return 0;
}
~~~

### 5.2. After: Input Describing a Shipping Request

~~~ts
type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: "local" | "remote";
  speed: "standard" | "express";
  weightGrams: number;
  fragile: boolean;
}>;

function calculateShipping(
  request: ShippingRequest
): number {
  // ...
  return 0;
}
~~~

Callers now pass a single `ShippingRequest` concept. The type can be validated at the boundary and extended in a controlled way.

### 5.3. When a Parameter Object Does Not Help

~~~ts
type Everything = {
  customerId: string;
  emailTemplate: string;
  databaseTimeoutMs: number;
  taxRate: number;
  logLevel: string;
  shippingZone: string;
};

function processEverything(input: Everything): void {
  // ...
}
~~~

This object bundles unrelated data solely to give the method one parameter. It neither clarifies the API nor reduces coupling, and can become an unwieldy "parameter bag."

### 5.4. Signs of a Good Parameter Object

- Has a concept name understandable to API consumers;
- Fields are commonly used together;
- Shares validation/invariants;
- Has a coherent lifecycle or versioning story;
- Callers can construct it from a meaningful data source;
- Does not force consumers to know unrelated fields.

## 6. Optional Parameters, Boolean Flags, and Overloads

A method with few parameters can still be hard to use if multiple optional parameters allow invalid combinations.

### 6.1. Boolean Flags Make APIs Ambiguous

~~~ts
renderInvoice(invoice, true, false);
~~~

Callers cannot tell whether `true` means render PDF, send email, or include taxes. Use an options object with named fields:

~~~ts
renderInvoice(invoice, {
  format: "pdf",
  includeTaxBreakdown: false,
});
~~~

Or split actions if they have different side effects:

~~~ts
const pdf = renderInvoicePdf(invoice);
await sendInvoiceEmail(invoice, pdf);
~~~

### 6.2. Optional Parameters Can Create Invalid States

~~~ts
function schedule(
  date: Date,
  timezone?: string,
  recurrence?: string,
  endDate?: Date
): void {
  // ...
}
~~~

A caller might pass `endDate` without `recurrence`, or an incompatible timezone. A discriminated union can express valid variants:

~~~ts
type ScheduleRequest =
  | Readonly<{
      kind: "once";
      date: Date;
      timezone: string;
    }>
  | Readonly<{
      kind: "recurring";
      date: Date;
      timezone: string;
      recurrence: "daily" | "weekly";
      endDate?: Date;
    }>;
~~~

### 6.3. Overloads Can Help or Hinder

Overloads are useful when a single operation has distinct, well-defined input forms. If overloads exist solely to support sprawling combinations of optional parameters, the API likely needs a cleaner input model.

### 6.4. Rest Parameters Do Not Eliminate Responsibility

`fn(...args: unknown[])` makes the signature look shorter while pushing validation and semantics to runtime. Do not treat that as a fix for parameter smells.

## 7. Interpreting Class Size

"Class size" is not a single metric. You can measure:

- Physical LOC of the class;
- Method count;
- Field/property count;
- Public method count;
- Weighted Methods per Class (WMC);
- Response for a Class (RFC);
- Coupling Between Objects (CBO);
- Cohesion metrics such as LCOM;
- Number of callers and responsibility groups.

Each metric describes one aspect. A class with many small methods is not necessarily complex; a class with few methods might depend on many modules or own extensive state.

### 7.1. Method and Field Counts

Growing method/field counts can signal a class accumulating responsibilities. Check:

- Do methods share the same group of state?
- Do subsets of methods use separate subsets of fields?
- Do methods belong to different business domains?
- Do multiple public APIs serve different kinds of consumers?
- Does a small change often require editing multiple methods in the class?

### 7.2. Weighted Methods per Class (WMC)

WMC is usually defined as the sum of complexities of a class's methods. Calculation depends on the tool and metric configuration; some tools simply weight each method as 1 (method count), while others sum each method's complexity.

High WMC can suggest:

- Extensive behavior;
- Many paths needing tests;
- A class that may be hard to understand or change.

Yet WMC does not tell you whether methods share a single responsibility. An algorithmic class with many cohesive methods can still have high WMC.

### 7.3. Response for a Class (RFC)

RFC typically counts the set of methods that can potentially execute in response to a message sent to the class, including the class's own methods and directly/indirectly called methods as defined by the tool.

High RFC can reflect:

- Many behaviors triggered from the class;
- Many dependencies or interaction paths;
- A broader testing surface to consider.

RFC depends on how the tool constructs call graphs and handles dynamic dispatch, reflection, callbacks, and async execution. Do not compare RFC numbers across differently configured tools as if they were identical measurements.

### 7.4. Coupling Between Objects (CBO)

CBO measures how many other classes/components a class depends on or is linked to per the tool's rules. High CBO can cause changes in other modules to ripple into this class.

However, coupling is not always bad. An application orchestrator may need to call multiple ports. Check whether those dependencies:

- Serve a single cohesive use case together;
- Are abstracted behind appropriate contracts;
- Change independently or together;
- Are exposed through the public API or confined inside an adapter.

### 7.5. Lack of Cohesion in Methods (LCOM)

LCOM is a family of metrics estimating how little methods in a class share fields/state. Multiple variants and formulas exist. A class whose method groups touch disjoint field sets may have low cohesion, suggesting multiple responsibilities.

However:

- Pure services may have few fields yet remain cohesive around one policy;
- Getters/setters can skew the metric;
- Static methods, inheritance, and generated code affect results;
- A stateless class can still have one clear responsibility.

Use LCOM to locate method/field groupings worth reading, not to automatically split classes by score.

## 8. Large Class Example: One Class With Multiple Change Axes

Suppose `OrderOperations` contains:

- `calculateTax`;
- `calculateShipping`;
- `authorizePayment`;
- `capturePayment`;
- `renderInvoiceHtml`;
- `sendConfirmationEmail`;
- `loadOrder`;
- `saveOrder`;
- `cancelOrder`;
- `expireOrder`;
- `formatCurrency`;
- `writeAudit`.

This class may have many lines and many methods, yet what matters is that groups of methods have different reasons to change:

| Group | Reason to Change | Potential Appropriate Owner |
| --- | --- | --- |
| Tax/fees | Pricing policy, jurisdiction | Pricing/tax policy |
| Payment | Provider, authorize/capture/refund flow | Payment integration |
| Invoice/email | Branding, locale, format | Presentation/notification |
| Order lifecycle | Invariants, states, business rules | Order domain/application |
| Persistence | Schema, transactions, queries | Repository adapter |
| Audit | Traceability and security policies | Audit boundary |

This is evidence of **multiple reasons to change**. Counting methods alone is insufficient; examine co-change, callers, and ownership.

### 8.1. Cohesion Matters More Than Size

A 300-line class implementing a parser can be cohesive. An 80-line class combining payment, email, and tax likely holds multiple responsibilities. The goal is not to make every class small; the goal is to give each module a clear reason to change and an understandable boundary.

### 8.2. Over-Splitting Also Has Costs

Splitting 12 methods into 12 single-forwarding classes can create:

- Excessive indirection;
- Too many files to navigate;
- A more complex dependency graph;
- Interfaces without meaningful semantics;
- Harder debugging across many layers.

Refactoring should establish meaningful boundaries, not chase minimal size.

## 9. Combining All Three Metric Groups

Line counts, parameter counts, and class size are stronger when read together.

| LOC | Parameter Count | Class Size/Coupling | Hypothesis to Investigate |
| --- | --- | --- | --- |
| High | High | High | Method/class may coordinate too many concepts and workflows |
| High | Low | High | Large logic or many branches; inspect complexity and responsibilities |
| Low | High | Low | Awkward API to call; may need Parameter Object or value types |
| Low | Low | High | Many small methods/fields; inspect cohesion and coupling |
| High | Low | Low | Data file, generated code, or cohesive algorithm may be reasonable |
| Low | High | High | Class has a complex API despite little code; inspect callers and semantics |

Do not treat this table as a classification rule. Use it to generate hypotheses for reading the code.

### 9.1. Example of Combining Signals

Suppose a method has:

- 95 lines;
- 10 parameters;
- 7 conditional branches;
- Resides in a 480-line, 24-method class;
- 6 constructor dependencies.

This area is worth inspecting, yet still inconclusive. Look for:

- Do the 10 parameters belong to a single input concept?
- Do the 95 lines contain independent business steps?
- Do the 24 methods split across disjoint field/state groups?
- Do the 6 dependencies serve one cohesive use case?
- Have recent changes frequently touched this method alongside many modules?
- Must tests mock all 6 dependencies just to verify one calculation?

## 10. Reading Change History to Ground Metrics in Context

A large class that rarely changes can pose less risk than a small class that changes constantly and causes bugs. Git history pairs metrics with real-world behavior.

### 10.1. Code Churn

**Code churn** typically measures lines added/modified/deleted over a time window. It helps spot heavily edited areas.

High churn can stem from:

- Active feature development;
- Bug hotspots;
- Ongoing refactoring;
- Regenerated code updates;
- Bulk formatting or migrations.

Do not conclude a class is poorly designed merely from high churn. Distinguish business changes from mechanical changes.

### 10.2. Co-Change

Co-change looks at which files frequently change together in commits/PRs. If tax policy edits routinely require modifying `OrderOperations`, `InvoiceRenderer`, and `PaymentAdapter`, coupling or mixed responsibilities may exist.

However, co-change can be legitimate when files collaborate to implement a requirement. Inspect the reason for change, not correlation alone.

### 10.3. Hotspots

Hotspots typically combine a measure of change activity (churn) with size/complexity. An area that is both complex and frequently modified warrants higher review priority than one that is merely large and stable.

There is no single hotspot formula. Document the calculation, time window, file scope, and handling of generated/test code.

### 10.4. Review Prioritization Example

| Component | LOC | 90-Day Churn | Recent Incidents | Investigation Priority |
| --- | ---: | ---: | ---: | --- |
| `LegacyReportParser` | 900 | Low | None | Medium/low, inspect when changed |
| `OrderOperations` | 420 | High | Multiple regressions | High |
| `MoneyFormatter` | 70 | Low | None | Low |
| `CampaignRules` | 180 | High | Boundary bugs | High |

Numbers in this table are illustrative. The goal is to prioritize **complexity + change frequency + defect impact**, not simply the longest class.

## 11. Using Tests to Verify Metric Hypotheses

Metrics raise questions; tests and code review verify them. Before refactoring:

1. Identify critical behavior;
2. Write or run characterization tests for current behavior;
3. Add edge cases that metrics make you suspect;
4. Separate pure logic for isolated testing if needed;
5. Keep integration tests for transactions and side effects;
6. After refactoring, verify behavior remains unchanged outside intentionally modified requirements.

### 11.1. Testing Whether Many Parameters Actually Cause Bugs

Example function accepting values of the same type:

~~~ts
function createTransfer(
  fromAccountId: string,
  toAccountId: string,
  amountVnd: number,
  requestedAtMs: number
): void {
  // ...
}
~~~

Callers can swap the two account IDs without TypeScript catching it. Tests should include cases verifying source/destination, amount, and timestamp. Distinct types can help the compiler prevent mistakes:

~~~ts
type AccountId = string & { readonly __brand: "AccountId" };
type MoneyVnd = number & { readonly __brand: "MoneyVnd" };

type TransferRequest = Readonly<{
  from: AccountId;
  to: AccountId;
  amount: MoneyVnd;
  requestedAtMs: number;
}>;
~~~

Branded types only help when values are created through trusted constructors/validators; arbitrary type casts bypass the guarantee. A Parameter Object clarifies field names, yet still requires boundary validation.

### 11.2. Testing a Large Class With Multiple Responsibilities

If a class both calculates tax and sends emails, tests must verify two behavioral groups:

- Tax is calculated accurately according to policy and thresholds;
- Emails are sent properly when the workflow reaches the required state.

If both groups change independently, separate tests along policy and notification boundaries. Tests should not have to spin up a payment provider just to verify email formatting.

### 11.3. Tests Do Not Replace Inspecting Callers

A method can pass unit tests while callers misuse the API, pass wrong units, or rely on hidden side effects. Inspect call sites, contracts, integration behavior, and cross-layer interactions.

## 12. Choosing Refactoring Techniques Based on Evidence

| Evidence | Potentially Suitable Technique | When to Use |
| --- | --- | --- |
| Method long due to distinct steps | **Extract Function / Extract Method** | Steps can be named and tested independently |
| Method mixes queries with writes | **Separate Query from Modifier / CQS** | Callers need to distinguish reading from mutating |
| Related parameters routinely travel together | **Introduce Parameter Object** | They form a concept with shared invariants |
| Multiple primitives represent one concept | **Introduce Value Object** | Units, validation, or behavior are needed |
| Class has weakly related method/field groups | **Extract Class / Move Method** | Clear boundaries and owners exist |
| Class holds multiple reasons to change | **Split by Responsibility / Extract Class** | Groups change independently |
| Class only forwards calls | **Remove Middle Man** | Indirection adds neither contract nor policy |
| Multiple callers repeat the same rule | **Move Function / Extract Policy** | Shared semantics and ownership |
| API has confusing boolean/optional combinations | **Replace Parameter with Explicit Options / Discriminated Union** | Distinct behavioral variants exist |
| Large yet cohesive class | **Keep as-is; improve naming/tests/docs** | No evidence of multiple responsibilities |
| Constructor has many ports for one workflow | **Keep orchestrator or split sub-workflows** | Dependencies all serve the same use case |

### 12.1. Example: Splitting Methods by Responsibility

~~~ts
export type Coupon = Readonly<{
  customerId: string;
  active: boolean;
  rateBasisPoints: number;
  maximumDiscountVnd: number;
}>;

export function calculateSubtotal(lines: readonly CartLine[]): number {
  return lines.reduce(
    (sum, line) => sum + line.quantity * line.unitPriceVnd,
    0
  );
}

export function calculateCouponDiscount(
  subtotalVnd: number,
  coupon: Coupon | undefined,
  customerId: string
): number {
  if (
    !coupon ||
    !coupon.active ||
    coupon.customerId !== customerId
  ) {
    return 0;
  }

  const raw = Math.floor(
    subtotalVnd * coupon.rateBasisPoints / 10_000
  );
  return Math.min(raw, coupon.maximumDiscountVnd);
}
~~~

Both functions have explicit inputs/outputs and can be tested independently. There is no need to create `SubtotalCalculatorClass` and `CouponDiscountCalculatorClass` when pure functions suffice.

### 12.2. Example: Meaningful Parameter Object

~~~ts
type DeliveryRequest = Readonly<{
  zone: "local" | "remote";
  speed: "standard" | "express";
  weightGrams: number;
}>;

function quoteDelivery(request: DeliveryRequest): number {
  // ...
  return 0;
}
~~~

This object describes a delivery request. If you are only grouping unrelated parameters, do not create an object just to flatter a metric.

### 12.3. Example: Splitting Classes by Reason to Change

~~~ts
interface TaxPolicy {
  quote(subtotalVnd: number, countryCode: string): number;
}

interface ReceiptRenderer {
  render(input: ReceiptSnapshot): string;
}

interface OrderRepository {
  save(order: ConfirmedOrder): Promise<void>;
}

class PlaceOrder {
  constructor(
    private readonly tax: TaxPolicy,
    private readonly orders: OrderRepository
  ) {}

  async execute(input: PlaceOrderInput): Promise<ConfirmedOrder> {
    const taxVnd = this.tax.quote(
      input.subtotalVnd,
      input.countryCode
    );
    const order = buildConfirmedOrder(input, taxVnd);
    await this.orders.save(order);
    return order;
  }
}
~~~

This example shows a use case coordinating policy and persistence; the renderer resides at a separate boundary. Not every project needs an interface per class, and real contracts must fully define currency, errors, tax versions, and transactions.

### 12.4. Behavior Tests After Extracting Functions

The **Vitest** snippets below illustrate how to protect behavior after refactoring. They have not been executed in this repository; when applying them, place exported functions in real modules and match the project's test configuration.

~~~ts
// pricing-functions.test.ts
import { describe, expect, it } from "vitest";
import {
  calculateSubtotal,
  calculateCouponDiscount,
  type CartLine,
  type Coupon,
} from "./pricing-functions";

describe("pricing functions", () => {
  it("calculates subtotal from quantities and unit prices", () => {
    const lines: readonly CartLine[] = [
      { sku: "BOOK", quantity: 2, unitPriceVnd: 50_000 },
      { sku: "PEN", quantity: 3, unitPriceVnd: 10_000 },
    ];

    expect(calculateSubtotal(lines)).toBe(130_000);
  });

  it("applies coupon only to matching customer and caps at maximum discount", () => {
    const coupon: Coupon = {
      customerId: "customer-1",
      active: true,
      rateBasisPoints: 500,
      maximumDiscountVnd: 20_000,
    };

    expect(calculateCouponDiscount(
      1_000_000,
      coupon,
      "customer-1"
    )).toBe(20_000);

    expect(calculateCouponDiscount(
      200_000,
      coupon,
      "customer-2"
    )).toBe(0);
  });
});
~~~

These tests need not mock repositories, email, or loggers because they test pure functions. Tests do not prove a class has a single responsibility; they only protect the behavior of the two calculations. Responsibility partitioning still requires inspecting callers, owners, and change history.

## 13. Measurement Tools and How to Use Them

Tools help collect consistent numbers. Before adding a tool to CI, identify **which metric is needed to answer which question**.

### 13.1. LOC Counting Tools

Common tools include:

- **cloc:** counts source/comment/blank lines by language and supports path exclusions;
- **scc:** summarizes code by file/language with size data and additional metrics;
- **tokei:** counts LOC by language at high speed;
- IDE/editors: inspect line counts, symbols, and file structure;
- Repository analysis tools: summarize churn/co-change from Git history.

Illustrative commands:

~~~bash
# Count by language in the repository.
cloc .

# Exclude common build/dependency directories.
cloc . --exclude-dir=node_modules,dist,coverage,vendor

# View per-file breakdown (depends on tool version).
cloc . --by-file
~~~

Verify your environment's version and `cloc --help` before putting flags into CI scripts. Do not compare reports if one run included generated code and the next excluded it.

### 13.2. TypeScript/JavaScript Analysis Tools

- **ESLint:** can configure warning rules such as `max-lines`, `max-lines-per-function`, `max-params`, and `complexity`; rules and options must match your installed version.
- **SonarQube/SonarCloud:** analyzes maintainability, complexity, duplication, and language/config-specific rules.
- **IDE code metrics:** view symbols, methods, references, call hierarchies, and dependencies.
- **TypeScript compiler:** verifies type contracts; does not measure cohesion or responsibilities.

Lint rules are **warning mechanisms**, not proof that a specific refactoring is right. Start with warnings, observe false positives, and only then consider blocking CI.

### 13.3. Example ESLint Configuration

~~~js
// eslint.config.js — illustrative, adjust for your ESLint version.
export default [
  {
    rules: {
      "max-lines": ["warn", {
        max: 400,
        skipBlankLines: true,
        skipComments: true
      }],
      "max-lines-per-function": ["warn", {
        max: 60,
        skipBlankLines: true,
        skipComments: true
      }],
      "max-params": ["warn", 5],
      complexity: ["warn", 10]
    }
  }
];
~~~

The values 400, 60, 5, and 10 here are **illustrative configuration values**, not universal recommendations. Choose based on the actual codebase distribution, file type, and review goals. A project with specialized parsers or algorithms may need documented exceptions.

### 13.4. Class and Dependency Metrics

Static analysis tools can report:

- Method/field counts;
- Method complexity and total class complexity;
- CBO or dependency counts;
- LCOM/cohesion variants;
- Fan-in/fan-out;
- Duplication;
- Code hotspots.

Not every tool computes metrics with the same formula. When comparing dashboards or upgrading tools, record **the metric definition, version, and configuration**.

### 13.5. Git History Tools

You can use Git log or repository mining tools to find:

- Frequently modified files;
- Files frequently modified together;
- Authors/teams frequently touching an area;
- Bug-fix commits and regressions;
- Churn over time.

Example:

~~~bash
# View change history for a single file.
git log --oneline --follow -- path/to/OrderOperations.ts

# List file names touched within a commit range.
git log --name-only --pretty=format: BASE..HEAD
~~~

The commands above are only starting points. Computing meaningful co-change/churn requires scripts/tools to aggregate commits, filter merges/format-only edits where appropriate, and use consistent time windows. Never infer ownership or individual quality from commit counts.

## 14. Establishing Baselines and Tracking Trends

A metric is only useful if measurements can be compared over time.

### 14.1. Document the Measurement Scope

A baseline report should record:

- Repository/branch/commit;
- Measurement date and timestamp;
- Languages and paths included;
- Excluded directories;
- Tool and version;
- Metrics and formulas;
- Rule thresholds and exceptions;
- Whether tests, generated files, migrations, or configs are included.

### 14.2. Measure in Consistent Units

Do not compare the line count of a TypeScript file with generated JSON as if they were the same kind. Do not compare LOC across two branches if one includes a generated client and the other does not. Do not compare CBO from two tools if their formulas differ.

### 14.3. Track Trends Instead of Single Snapshots

| Period | Module LOC | Methods Over Rule | High-CBO Classes | Notes |
| --- | ---: | ---: | ---: | --- |
| Month 1 | 8,400 | 14 | 6 | Baseline |
| Month 2 | 8,750 | 15 | 7 | Added new workflow |
| Month 3 | 8,600 | 9 | 5 | Extracted pricing policy |
| Month 4 | 8,720 | 8 | 5 | Metrics stabilized |

These figures are illustrative. LOC can increase after refactoring because code is named and broken into clearer lines, while rule-exceeding methods/classes decrease. Never chase LOC reduction at all costs.

### 14.4. Hotspot Baselines

You can prioritize a module when it simultaneously exhibits:

- High complexity or coupling;
- High churn;
- Regressions/incidents;
- Multiple teams editing the same area;
- Difficult test setups and slow feedback.

This is a basis for prioritizing work, not an automated formula for identifying the "worst class."

## 15. Example of Interpreting a Metric Report

Suppose a tool reports:

| Component | LOC | Methods | Max Parameters | Max Complexity | CBO |
| --- | ---: | ---: | ---: | ---: | ---: |
| `OrderOperations` | 620 | 31 | 11 | 18 | 14 |
| `MoneyParser` | 340 | 8 | 2 | 16 | 3 |
| `ReceiptTemplate` | 510 | 4 | 1 | 2 | 2 |
| `CampaignPolicy` | 180 | 12 | 3 | 7 | 4 |

### 15.1. OrderOperations

Multiple signals are high simultaneously: LOC, method count, parameter count, complexity, and CBO. This is a hotspot worth investigating. Read the methods, field groupings, callers, co-change history, and tests. Multiple reasons to change—such as payment, order lifecycle, tax, and receipts—may be present.

### 15.2. MoneyParser

LOC and complexity are relatively high, yet CBO is low and it has only 8 methods. This may be a complex yet cohesive algorithm/parser. Inspect test cases, branch coverage, and input grammar before splitting.

### 15.3. ReceiptTemplate

LOC is high, yet methods, complexity, and CBO are low. The file likely contains markup or templates. If generated or static content, line count is not evidence of a Large Class.

### 15.4. CampaignPolicy

Lower numbers do not guarantee good design. If the policy relies on global state, reads a hidden clock, or changes often due to multiple owners, risk still exists. Metrics cannot replace semantic review.

## 16. Avoiding Metric Gaming and Wrong Conclusions

### 16.1. Splitting Functions Just to Pass max-lines

Breaking a method into 10 functions named `step1`, `step2` does not make logic easier to understand. Extract Function should introduce meaningful names and boundaries that can be understood and tested independently.

### 16.2. Dumping All Parameters Into One Object

Turning 12 parameters into `Options` with 12 fields does not automatically improve an API. If the object lacks semantics, it merely hides complexity.

### 16.3. Splitting a Class Into Many Single-Method Classes

Creating numerous classes that just forward calls can complicate the dependency graph and introduce Middle Man. Split when distinct responsibilities and ownership exist.

### 16.4. Deleting Comments to Reduce LOC

Comments can explain rationale, constraints, or non-obvious decisions. Never delete helpful comments to lower line counts. Conversely, comments that merely restate code can be replaced by clearer names.

### 16.5. Shortening Code With Unreadable Expressions

A single line of nested ternaries can reduce LOC while raising cognitive complexity. Minimizing lines is not synonymous with improving readability.

### 16.6. Optimizing Class Size While Introducing New Coupling

Moving a method to another class while passing mutable state back and forth can increase coupling. Evaluate contracts and dependency direction after refactoring.

### 16.7. Targeting Constructor Parameter Counts

Bundling 10 dependencies into `Dependencies` does not reduce actual dependencies. If an orchestrator legitimately needs many ports, keeping a long constructor or splitting cohesive sub-workflows is fine. Do not obscure the dependency graph just to make metrics look pretty.

### 16.8. Comparing Metrics Across Non-Equivalent Languages

A TypeScript class, a Python module, and a Rust struct have different notions of methods, fields, and visibility. Never apply identical thresholds without adjusting definitions.

### 16.9. Treating High Coverage as Proof of a Compact/Clean Class

Coverage measures code executed by tests, not responsibility boundaries or readability. A large class with 100% coverage can still be hard to change; a small module with low coverage can still pose risk.

## 17. Context-Driven Diagnosis: Questions Before Refactoring

When a metric exceeds a threshold, ask in turn:

### 17.1. Regarding LOC

- Does the count include comments, blank lines, generated code, tests, or templates?
- Is the file long due to behavior or data/markup?
- Are any methods long because they span phases with different responsibilities?
- Are there many branches or deeply nested control flows?
- Can blocks be given distinct business names?

### 17.2. Regarding Parameter Count

- Do parameters share the same primitive types?
- Do certain parameters routinely appear together?
- Can callers easily pass arguments in the wrong order or unit?
- Do optional/boolean parameters permit invalid combinations?
- Does a Parameter Object carry real semantics or act as a field bag?
- Do callers need all parameters or only a subset?

### 17.3. Regarding Class Size

- Do methods divide into groups touching different fields?
- Do those groups change under the same owner or different owners?
- Does the class serve multiple callers with differing needs?
- Which formulas are used for CBO/RFC/WMC/LCOM?
- Does co-change suggest groups should be split?
- Would splitting the class create meaningful boundaries?

### 17.4. Regarding Tests and History

- Which tests must mock many dependencies?
- Do tests verify behavior or implementation?
- Which files frequently change together?
- Does churn come from formatting or generated code?
- Are bugs/regressions concentrated in the hotspot?
- Can refactoring be safeguarded by characterization tests?

## 18. Practice Scenarios

### Scenario A — 900-Line File That Is a Mapping Table

A file holds 900 lines of region codes and display names, with no complex methods.

**Hint:** check whether the file is generated/data-driven, along with ownership and update workflow. High LOC alone is not enough to conclude Large Class; data management may be more appropriate than Extract Class.

### Scenario B — 25-Line Method With 12 Branches

The method is short, yet packs nested conditions across payment, tenant, and refund states.

**Hint:** check cyclomatic/cognitive complexity and state machines. You may need to extract a policy/decision table or explicit state model; LOC does not reflect reading difficulty.

### Scenario C — 100-Line Method Implementing an Algorithm

A grammar parser executes sequential steps, has full test coverage, and changes only when the grammar changes.

**Hint:** check cohesion, phase naming, and tests. You can keep it as a cohesive module or extract functions for meaningful steps; do not split merely to hit 50 lines.

### Scenario D — 9-Parameter Function Representing a Shipping Request

Parameters for zone, speed, weight, dimensions, destination, and service date always travel together.

**Hint:** consider a `DeliveryRequest`/value object with explicit validation and units. Check callers and valid combinations before grouping.

### Scenario E — 3-Parameter Function That Is Hard to Call

`charge(accountId, amount, currency)` uses `amount` as an un-typed float with unclear units.

**Hint:** the issue is semantics, not count. Use a Money/value object and enforce currency and bounds.

### Scenario F — 700-Line Class, 35 Methods, 4 Owner Groups

Methods for tax, payment, invoicing, and order lifecycle are routinely edited by separate teams.

**Hint:** this is strong evidence of multiple reasons to change. Group by invariants and owners; separate policies, adapters, and domain workflows behind clear contracts.

### Scenario G — 11-Dependency Constructor in an Orchestrator

A use case coordinates 11 external steps with idempotency and compensation; tests verify the workflow.

**Hint:** do not split automatically. Verify whether the dependencies serve one cohesive use case; keep the orchestrator, group sub-workflows, or use a state machine if that clarifies control flow.

### Scenario H — LOC Drops After Collapsing Code Into One-Liners

The team uses nested ternaries and chained expressions to cut line counts by 30%; reviewers struggle to follow conditions.

**Hint:** the metric was gamed. Evaluate cognitive complexity, variable naming, readability, and tests; format code around meaningful logic.

### Scenario I — Small Class Frequently Causing Regressions

An 80-line, 5-method class changes often, with bugs clustering around one state.

**Hint:** inspect churn, co-change, state transitions, and tests. Invariants or contracts may be missing despite small class size.

### Scenario J — Linter Flags max-params

A method has 7 parameters, yet all are independent options with clear names, called by only two consumers.

**Hint:** a warning is not a refactoring mandate. Inspect API usability and real caller errors; you can keep it as-is and document an exception if appropriate.

### Scenario K — High LCOM on a Static Utility Class

A static class holds date formatting, currency parsing, and postal code normalization functions.

**Hint:** methods sharing no instance state can cause LCOM to report low cohesion; in practice, the class bundles unrelated domain utilities. Split modules by semantics if helpful, but do not rely on the metric alone.

### Scenario L — High CBO Because an Application Service Calls Many Ports

A service coordinates repository, payment, inventory, and outbox ports. Those dependencies form the boundaries of one workflow.

**Hint:** inspect use case cohesion, error/transaction semantics, and tests. High CBO may reflect legitimate orchestration; split only when independent responsibility groups or sub-workflows exist.

## 19. Workflow for Integrating Metrics Into Review and CI

~~~mermaid
flowchart TD
    A["Collect LOC, parameter count, class metrics"] --> B["Verify scope and measurement formulas"]
    B --> C["Compare against baseline with same config"]
    C --> D["Find hotspots and co-change patterns"]
    D --> E["Read methods, callers, owners, and dependencies"]
    E --> F["Form smell hypothesis"]
    F --> G["Verify with tests and defect history"]
    G --> H{"Evidence of a responsibility issue?"}
    H -- "No" --> I["Keep code, record exception if needed"]
    H -- "Yes" --> J["Choose small refactoring by root cause"]
    J --> K["Run tests and re-measure with same config"]
    K --> L["Track trends, churn, and regressions"]
    I --> L
~~~

### Step 1 — Select Metrics That Serve a Question

For example:

- LOC to find long files worth reviewing;
- Parameter count to spot awkward APIs;
- CBO/RFC to identify wide dependency fan-out;
- Churn/co-change to locate hotspots;
- Complexity to locate hard-to-test logic.

Do not collect 30 metrics just because a dashboard can display them.

### Step 2 — Establish a Baseline

Record commit, tool version, configuration, and scope. Do not change counting methods between periods without noting it.

### Step 3 — Prioritize Hotspots

Combine complexity, churn, incidents, and business impact. Review areas with risk evidence first.

### Step 4 — Verify Ownership

Read methods, classes, callers, tests, and change history. Determine whether code groups share the same reason to change.

### Step 5 — Choose a Small Refactoring

Apply Extract Function, Introduce Parameter Object, Move Method, Extract Class, or keep as-is when no issue is proven.

### Step 6 — Test and Re-Measure

Run appropriate tests and inspect behavior, complexity, and dependencies after the change. LOC may increase; evaluate against the original design goal.

### Step 7 — Track Impact

Monitor review duration, bugs/regressions, co-change, churn, and ease of adding requirements. Never use metrics to rank individuals.

## 20. Checklist for Interpreting Line Counts, Parameters, and Class Size

- [ ] Identified whether the metric measures physical LOC, SLOC, logical statements, or another type.
- [ ] Recorded file scope and rules excluding generated/vendor/test/data files.
- [ ] Used the same tool version and configuration when comparing measurements.
- [ ] Evaluated LOC alongside complexity, cohesion, coupling, and change history.
- [ ] Checked whether the method has multiple phases or multiple reasons to change.
- [ ] Evaluated parameter count alongside semantics, data types, units, and optional combinations.
- [ ] Confirmed whether a Parameter Object carries business meaning or shared invariants.
- [ ] Inspected class size via methods, fields, public API, and CBO/RFC/WMC/LCOM where appropriate.
- [ ] Understood the metric formula and tool limitations.
- [ ] Inspected callers, dependency graph, owners, and co-change.
- [ ] Checked whether test setups must mock too many collaborators.
- [ ] Wrote/checked tests for critical behavior before refactoring.
- [ ] Selected techniques by root cause rather than a single threshold.
- [ ] Avoided splitting solely to lower LOC or bundling parameters solely to pass lint.
- [ ] Considered new indirection and coupling costs after splitting.
- [ ] Re-measured under the same scope and documented any measurement changes.
- [ ] Tracked regressions, churn, and maintenance effort after refactoring.

### Key Takeaways

**Line counts, parameter counts, and class size only make sense when you know what they measure and which responsibility the code serves.** High LOC can represent data or a cohesive algorithm; a long method can mix multiple workflows; many parameters can create an awkward API, yet a Parameter Object only helps when fields form a single concept; a large class can be a Large Class or a cohesive unit. Combine metrics with complexity, dependencies, callers, owners, co-change, churn, and tests to verify hypotheses. Use tools such as cloc, ESLint, or Sonar to locate areas to inspect, keep baselines consistent, and choose refactorings by root cause. **The goal is to make responsibilities and changes easier to understand, not to make dashboard numbers look prettier.**
