# Coupling and Its Impact on Change Scope

A small requirement sometimes forces developers to edit dozens of classes, update multiple tests, and deploy several services simultaneously. Conversely, fairly large technological changes can require adjusting only a single component. The difference often lies in **how components depend on one another**: how many of each other's details they know, what assumptions they share, and how stable the contracts between them are.

This lesson belongs to the **Design Foundations** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, focusing on understanding **coupling** to uncover responsibility and maintainability risks. It provides the foundation for diagnosing **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery** using context, tests, and metrics, then selecting appropriate refactorings instead of editing code mechanically.

## 1. Learning Objectives

After this lesson, you can:

- Explain what coupling is, distinguishing **structural coupling**, **semantic coupling**, and **operational coupling**.
- Predict which change requirements will propagate across multiple components and why.
- Distinguish necessary business dependencies from dependencies caused by leaking implementation details, shared data, or hidden call ordering.
- Read dependency graphs and change history to **form hypotheses** about impact scope; understand the limits of fan-in, fan-out, Ca, Ce, and instability metrics.
- Connect coupling to code smells without equating "many dependencies" with "bad design."
- Select refactorings and tests that reduce change cost while preserving business contracts.

## 2. What Does Coupling Actually Measure?

**Coupling** is the degree to which one component needs to know about, use, or rely on another component to perform its responsibility. A "component" can be a function, class, package, module, service, or system; when measuring, always state the **level** under consideration.

Example:

~~~typescript
function formatPriceVnd(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " đ";
}
~~~

This function depends on the runtime's number formatting and a clear input contract, yet needs to know nothing about the database, payment provider, or internal order structure. If the way orders are fetched changes, this function has little reason to change.

Meanwhile:

~~~typescript
function formatOrderShippingFee(order: Order): string {
  return order.checkout.partnerXQuote.rawResponse.fee_vnd
    .toLocaleString("vi-VN") + " đ";
}
~~~

The second function must know a deep property path through `Order`, `checkout`, provider data, and the field name `fee_vnd`. Even a single partner schema change can break price display. This is a **symptom of depending on details outside the function's responsibility**.

A pragmatic interpretation:

> Component A is coupled to B when A must rely on a decision, structure, state, or behavior of B. Coupling becomes a maintenance risk when a legitimate change in B forces A to modify details A should not have to know.

### Coupling and Cohesion Are Two Different Questions

- **Cohesion (responsibility unity)**: do the things inside **one** component serve the same purpose?
- **Coupling (dependency level)**: what details must components know about **each other**, and how do they impact each other?

A class can be very cohesive because it only handles order creation, yet still have high coupling if it directly understands the HTTP structures of five partners. Conversely, splitting a class into dozens of tiny functions does not guarantee lower coupling; if every function must pass around ten complex objects, dependencies can become even harder to trace.

**The design goal is not zero coupling.** Software requires collaborating components. The goal is *intentional dependency, expressed via clear contracts and concentrated in the rightful owners of responsibility*.

## 3. Real-World Scenario: Changing a Shipping Partner's API

Suppose an e-commerce platform has three flows:

1. **Checkout** queries shipping fees to display when a customer previews an order.
2. **Fulfillment** creates a shipment after the order is confirmed.
3. **Support** looks up shipment status to answer customer inquiries.

The system integrates a hypothetical service `Partner X`. The partner is about to change field naming in its JSON and status code rules. This is primarily a **technical change at the integration boundary**; sales policies and what "delivered" means to the customer do not change.

### 3.1. A Design Where Partner Details Leak Everywhere

~~~typescript
// CheckoutService
const quote = await partnerX.getQuote(shipment);
const fee = quote.fee_vnd;
const etaDays = quote.days_to_deliver;

// FulfillmentService
const booked = await partnerX.createShipment(shipment);
await orders.saveTrackingCode(orderId, booked.partner_tracking_no);

// SupportService
const result = await partnerX.getTracking(trackingCode);
const delivered = result.partner_status === "D_DONE";
~~~

Each service directly knows `Partner X`'s field names and codes. If the carrier renames `fee_vnd` to `shipping_fee`, `partner_tracking_no` to `tracking_id`, and `D_DONE` to `DELIVERED`, the change leaks into three business scopes.

~~~mermaid
flowchart LR
    PX["Partner X API"] -. "Fields and status codes" .-> C["CheckoutService"]
    PX -. "Fields and status codes" .-> F["FulfillmentService"]
    PX -. "Fields and status codes" .-> S["SupportService"]
    C --> Q["Checkout price"]
    F --> O["Tracking code"]
    S --> T["Support status"]
~~~

Dashed arrows represent **dependencies on partner details**. When those details change, we must inspect many usage sites and likely edit multiple places. The problem is not that all three services need to communicate with shipping; the problem is that **all of them speak the partner's private language**.

### 3.2. A Design That Places Translation at the Boundary

Define shipping concepts in terms of application needs:

~~~typescript
type ShippingRequest = {
  destinationPostalCode: string;
  weightGrams: number;
};

type ShippingQuote = {
  feeVnd: number;
  estimatedDays: number;
};

type ShipmentBooking = {
  trackingCode: string;
};

type ShipmentStatus = "CREATED" | "IN_TRANSIT" | "DELIVERED";

interface ShippingGateway {
  quote(request: ShippingRequest): Promise<ShippingQuote>;
  book(request: ShippingRequest): Promise<ShipmentBooking>;
  status(trackingCode: string): Promise<ShipmentStatus>;
}
~~~

An adapter translates partner data into the application's contract:

~~~typescript
class PartnerXShippingAdapter implements ShippingGateway {
  constructor(private readonly api: PartnerXApi) {}

  async quote(request: ShippingRequest): Promise<ShippingQuote> {
    const raw = await this.api.getQuote({
      postal_code: request.destinationPostalCode,
      grams: request.weightGrams,
    });

    return {
      feeVnd: raw.fee_vnd,
      estimatedDays: raw.days_to_deliver,
    };
  }

  async book(request: ShippingRequest): Promise<ShipmentBooking> {
    const raw = await this.api.createShipment({
      postal_code: request.destinationPostalCode,
      grams: request.weightGrams,
    });

    return { trackingCode: raw.partner_tracking_no };
  }

  async status(trackingCode: string): Promise<ShipmentStatus> {
    const raw = await this.api.getTracking(trackingCode);

    switch (raw.partner_status) {
      case "D_DONE": return "DELIVERED";
      case "D_TRAVEL": return "IN_TRANSIT";
      case "D_NEW": return "CREATED";
      default: throw new Error("Unknown partner status");
    }
  }
}
~~~

This is an illustrative example; `PartnerXApi` and the status codes are hypothetical, not a real API. In a real system, the adapter must also validate data, currency codes, network errors, timeouts, retries, and the possibility that the partner returns new statuses. Never silently map an unknown status to "delivered."

Business services receive `ShippingGateway` via constructor and only understand application concepts:

~~~typescript
class CheckoutService {
  constructor(private readonly shipping: ShippingGateway) {}

  async previewShipping(request: ShippingRequest): Promise<ShippingQuote> {
    return this.shipping.quote(request);
  }
}

class SupportService {
  constructor(private readonly shipping: ShippingGateway) {}

  async isDelivered(trackingCode: string): Promise<boolean> {
    return (await this.shipping.status(trackingCode)) === "DELIVERED";
  }
}
~~~

The dependency diagram now looks like this:

~~~mermaid
flowchart LR
    C["CheckoutService"] --> G["ShippingGateway"]
    F["FulfillmentService"] --> G
    S["SupportService"] --> G
    X["PartnerXShippingAdapter"] -. "Implements" .-> G
    X --> PX["Partner X API"]
~~~

Changing `Partner X`'s schema now **typically only requires editing the adapter** and related contract tests, provided `ShippingGateway`'s semantics still meet application needs. If the partner's change actually introduces a new capability that the business needs to use, the contract and relevant callers may still need to change. An adapter cannot eliminate **real business changes**.

### 3.3. Comparing Impact Scope

| Change | When Services Understand Partner JSON | With `ShippingGateway` Boundary |
| --- | --- | --- |
| Partner renames fee field | Inspect/edit every place reading the fee field | Primarily update mapper in the adapter |
| Partner changes status codes | Inspect/edit every place comparing codes | Update status mapping in the adapter |
| App adds scheduled delivery-slot option | Business flows and partner capabilities must both be evaluated | Contract, relevant flows, and adapter may all change due to new requirement |
| Free-shipping rule for member tiers changes | Owner of pricing policy must change | Adapter may not need changes if data contract remains sufficient |

The table above is a **design-based prediction**; actual scope must be verified via callers, tests, and data diffs. In practice, JSON changes can also affect raw data storage or observability; those areas must also have clear ownership contracts.

## 4. Coupling Exists at Many Layers, Even Without Direct Calls

A call graph shows only part of the dependencies. When diagnosing, examine at least these dimensions:

| Dependency Dimension | Example | Propagation Risk on Change |
| --- | --- | --- |
| **Structural / compile-time** | `OrderService` imports a class and calls a concrete method of `PartnerXClient` | Changing signature, return type, or class location forces callers to update |
| **Semantic / business contract** | "`subtotal` is total after promotions" without being expressed in the name or contract | One side changes calculation, causing the other to misinterpret even while code compiles |
| **Data / schema** | Multiple modules directly read JSON fields, shared tables, or database enums | Schema changes affect producers, consumers, migrations, and reports |
| **Shared state** | Two services write to the same cache key or global variable | Changes in update order or invalidation can cause hard-to-reproduce bugs |
| **Temporal / ordering** | Must call `reserveStock` before `capturePayment`, yet the API does not make this explicit | Changing order can break correctness while signatures stay identical |
| **Operational / deployment** | Two services must deploy simultaneously due to incompatible message schemas | A change in one service requires coordinated releases |
| **Error / retry behavior** | Consumer assumes producer emits once, while platform may redeliver | Changing retry behavior causes duplicate processing |

### Visible vs. Hidden Dependencies

Dependencies exposed via interfaces, types, constructors, and public schemas are usually **easier to control** than assumptions buried in comments or team memory. Yet "having an interface" does not automatically mean low coupling: an interface full of vendor-specific details still forces many callers to know about the vendor.

A static dependency may disappear from an import graph yet remain intact as an **event chain**, cache key, JSON field name, error-code convention, or configuration. Therefore, do not infer "no imports between them" means "no coupling between them."

## 5. Common Forms of Coupling Seen When Reading Code

The terms below come from classic coupling taxonomies and modern design practice. Names and rankings vary across literature; what matters is the dependency mechanism and the consequences when editing.

| Form | Illustration | Diagnostic Question |
| --- | --- | --- |
| **Data coupling** | Passing `weightGrams`, `postalCode` via clearly defined parameters | Is the data contract stable and aligned with actual needs? |
| **Stamp coupling** | Passing an entire `Order` just to read `postalCode` | Does the caller need deep structural knowledge or receive excessive unrelated data? |
| **Control coupling** | Calling `processOrder(order, true, false)` to steer internal branches | Is one side choosing internal execution steps of the other? |
| **Common coupling** | Multiple modules reading/writing mutable config variables or shared state | Who owns write ordering, synchronization, and schema changes? |
| **Content coupling** | Component directly mutates another's internal data or relies on private implementation details | Will an internal change break callers? |
| **Temporal coupling** | Must call `initialize`, then `load`, then `execute` | Is the required order enforced by the API/state machine? |
| **Contract / event coupling** | Consumer reads `ShipmentDelivered` event | Are versioning, idempotency, and message compatibility managed? |

One cannot conclude "passing a whole object is always bad" or "events always have less coupling than direct calls." For example, passing a small, immutable, domain-meaningful `ShippingRequest` is a good contract; passing an 80-property `Order` object and reaching through internal fields usually creates unnecessary coupling.

In particular, **control coupling** must be distinguished from an explicitly modeled business choice. `calculateFee({ deliveryType: "EXPRESS" })` is meaningful domain data. `doWork(true, false, 3)` to toggle hidden branches is a confusing API signal.

## 6. From Coupling to "Change Impact"

**Change impact** is the set of components, data, contracts, and tests that must be reviewed when fulfilling a request. Separate three sets:

1. **Must modify**: places whose behavior or structure actually changes.
2. **Must verify**: places that might be affected and need tests/review, even without code edits.
3. **Must coordinate**: services, teams, data, and versions needing release or migration coordination.

These three sets may overlap yet are **not identical**. A change in a shared interface might edit only two code files while requiring tests across dozens of consumers. Conversely, a UI change might edit many presentation files without creating worrisome business coupling.

### 6.1. Dependency Graphs Show Possible Propagation Paths

Suppose A calls B, B calls C:

~~~mermaid
flowchart LR
    A["Checkout UI"] --> B["Checkout API"]
    B --> C["Pricing Policy"]
    C --> D["Tax Rules"]
~~~

- If **Tax Rules** changes its internal algorithm while preserving contract semantics, A and B may need no edits.
- If **Tax Rules** changes its data type or the meaning of "tax-inclusive price," the change can propagate through C, B, and up to A.
- If A needs to display new information even though the old API still works, A and B may change due to a **new requirement**, not necessarily poor coupling design.

Import/call graphs help locate **potentially impacted areas**, without proving those areas must be edited. Contract boundaries and semantics determine actual propagation paths.

### 6.2. One Change, Multiple Reasons Why Things Must Change Together

Ask of each dependency edge: "If the other component changes within its own responsibility, must this edge change too?"

| Cause | Example | Improvement Direction |
| --- | --- | --- |
| **Leaked integration details** | Every service knows `partner_status` | Translate external JSON/codes at an adapter |
| **Duplicated business policy** | Three services contain the same fee-waiver condition | Verify shared semantics, then centralize the rule |
| **Overly broad objects** | Caller reaches deep into `order.customer.membership.level` | Create a contract/operation named for the right responsibility |
| **Hidden state or ordering** | Order flow must remember to call lock, update, unlock | Encapsulate workflow, express invariants and transactions |
| **Version-incompatible contracts** | Old consumer cannot read new event | Design compatibility, versioning, and safe rollout |

Here, "reducing change impact" usually means **blocking propagation paths of legitimate changes**, not simply reducing arrow counts in a diagram.

## 7. How to Measure Coupling and Change Impact

No single metric captures every dimension of coupling. Combine evidence at code, architecture, change-history, and runtime levels.

### 7.1. Fan-out and Fan-in

- **Fan-out**: number of outgoing dependencies from a component. For example, `CheckoutService` calls pricing, inventory, payment, and order persistence. A high value can be reasonable for an orchestrator.
- **Fan-in**: number of other components depending on a component. For example, many use cases use `Money` or `ShippingGateway`. A high value signals that contract changes require care; at the same time, it may prove the abstraction is useful.

Define **what unit is being counted**: classes, packages, functions, endpoints, or services; and whether counting direct dependencies only or transitive ones as well. Numbers across different levels cannot be compared directly.

### 7.2. Ca, Ce, and Instability at Package Level

In a common package/module-level coupling measurement:

- **Ca (afferent coupling)**: number of other packages depending **into** the package under review.
- **Ce (efferent coupling)**: number of other packages that the package under review depends **outward** on.
- **Instability** is calculated by the formula:

\[
I = \frac{Ce}{Ca + Ce}
\]

When `Ca + Ce = 0`, the formula is undefined; do not assign a meaning of "absolute stability" when there are no dependency edges.

Illustrative example:

| Package | Ca | Ce | I | Hints for Further Reading |
| --- | ---: | ---: | ---: | --- |
| `shipping-domain` | 6 | 1 | 1/7 ≈ 0.14 | Many components rely on its contracts; change carefully |
| `shipping-partner-x` | 1 | 4 | 4/5 = 0.80 | Depends heavily on externals; keep impacts at the edge |
| `checkout-application` | 3 | 4 | 4/7 ≈ 0.57 | Orchestrates multiple components; inspect concrete responsibilities |

**Low I does not mean high quality**, and **high I does not mean bad design**. "Instability" here is a structural property of the dependency graph, not production defect rate or service crash probability. Edge counts also do not reflect semantic volatility, contract stability, or business risk.

If a package has many consumers, even a small public API change requires compatibility testing. Yet wide usage may simply reflect a good abstraction.

### 7.3. Change Coupling from Git History

**Change coupling** (also called logical/temporal change coupling in some literature) describes files that tend to change together over time. For example, across several tickets changing the shipping API, `CheckoutService`, `FulfillmentService`, and `SupportService` often had to be edited together. That is a clue about scattered rules or details.

A useful investigation approach:

1. Select a group of commits or PRs tied to the **same type of requirement**.
2. List files that truly had to change due to the same rule or contract.
3. Filter out changes from formatting, renames, dependency bumps, or commits bundling unrelated tasks.
4. Check code reviews, tickets, or tests to confirm **why** those files changed together.
5. Compare against current structure, as old history may not reflect newer architecture.

Two files appearing together in many commits **does not prove** improper coupling; it may simply happen because one team routinely bundles changes in a single PR.

### 7.4. Other Signals

| Signal | What It Helps Detect | Limitations |
| --- | --- | --- |
| Call sites to an API or reads of a raw field | Impact zone when a contract changes | Does not tell whether every caller must be modified |
| Number of mocks needed for a unit test | Function/class with excessive interactions | May stem from legitimate orchestration or test design |
| Edit duration, files changed per ticket type | Incurred cost of change | Depends on requirement size and team skill |
| Traces/logs and integration errors | Execution paths, runtime dependencies, cascading failures | Reflects only observed scenarios |
| Test coverage | Code executed during tests | Does not verify contract correctness or side effects |
| Services needing simultaneous deployment | Operational compatibility dependencies | Also depends on organizational release processes |

Never use an arbitrary threshold like "fan-out above 5 is bad" to decide refactoring. Ask **which change conditions make these dependency edges costly**.

## 8. How Does Coupling Relate to the Five Common Code Smells?

Coupling can create, amplify, or explain the harm of a code smell. Yet one cannot deduce from a coupling metric that a smell definitely exists.

| Code Smell | Relationship to Coupling | What to Verify Before Fixing |
| --- | --- | --- |
| **Long Method** | A method may manipulate many systems and rely on complex call ordering | Does the method hold different business decisions or merely orchestrate one use case? |
| **Large Class** | A class knows too many protocols, schemas, and policies; many change types funnel into one spot | Does the class have multiple **independent reasons** to change, or one clear orchestration responsibility? |
| **Duplicate Code** | A duplicated rule makes usage sites implicitly coupled to synchronized edits | Do the copies share meaning, effective dates, and reasons to change? |
| **Feature Envy** | One component repeatedly digs into another's structure and data to make decisions | Who genuinely owns the rule; should we move the method or introduce a policy object? |
| **Shotgun Surgery** | A small conceptual change spreads across many mandatory edit points | Do those mandatory edit points share one reason and belong together? |

### 8.1. Long Method and Sequencing Coupling

For example, `placeOrder()` calls validation, inventory reservation, payment capture, order saving, and event publishing in a required order. Length can obscure **temporal coupling**. When splitting, preserve ordering, transaction boundaries, and compensation/retry; breaking into small functions does not automatically remove sequencing risks.

### 8.2. Large Class and Unrelated Reasons to Change

An `OrderManager` that understands legacy payment-gateway XML, carrier JSON, and email content has multiple independent sources of change. Extracting adapters and policies at each boundary can reduce coupling in the business core. Still, an overall orchestrator class may legitimately need to know several **abstract contracts**; that is valid collaboration.

### 8.3. Duplicate Code and Hidden Coupling

Two services share the same fee formula without importing each other. Nevertheless, they have **semantic coupling**: when policy changes, both must change together to stay consistent. With evidence of a shared rule, one policy owner reduces propagation. If one service calculates under a historical policy, merging them can introduce business bugs.

### 8.4. Feature Envy and Data Structure Leakage

A `DiscountService` calling `order.getCustomer().getLoyalty().getTier()` may be coupled to `Order`'s deep structure. A good solution is not necessarily "move all logic into Order": a value object or contract supplying just what the discount policy needs may be better. Base the choice on decision ownership and direction of change.

### 8.5. Shotgun Surgery as a Symptom of Wide Edit Scope

If a request to "change carrier delivery status codes" forces editing checkout, fulfillment, support, reporting, and notifications, look for **leaking partner details**. By contrast, if a genuinely new business state impacts every flow, multiple edits can be necessary even in a good design.

## 9. A Method to Diagnose Coupling from a Concrete Ticket

Use the "shipping partner changes JSON" scenario to practice a repeatable process.

### Step 1: Rewrite the Requirement in Behavioral Terms

For example:

> After upgrading the partner API, customers can still view fees, the system can still book shipments, and support staff can still read statuses. Current business status meanings do not change.

Explicitly state what **may change** (communication details) and what **must be preserved** (business behavior). If the partner also changed fee formulas or added new meaningful statuses, clarify requirements before deciding scope.

### Step 2: Map Detailed Consumption

From entry points, trace callers, data types, mappers, persistence sites, and event consumers. Record specific field names or statuses being used.

| Component | Current Dependency | Any Reason to Know Partner X Details? |
| --- | --- | --- |
| `CheckoutService` | `fee_vnd`, `days_to_deliver` | No; needs domain fee and estimated delivery days |
| `FulfillmentService` | `partner_tracking_no` | No; needs a valid tracking code |
| `SupportService` | `partner_status` | No; needs status meaning |
| `PartnerXShippingAdapter` | Entire partner schema | Yes; it owns translating the integration contract |
| Raw response store for audit | May store full payload with version | Possibly; depends on audit and data governance needs |

### Step 3: Identify **Which Edges** Propagate Change

Mark:

- Dependency edges from **external schemas**.
- Dependency edges from **internal contracts**.
- Dependency edges from **shared business rules**.
- Dependency edges from **data / state / ordering**.

The edges to address are those forcing a component to know details **outside its responsibility**. Do not delete necessary edges merely to make a diagram have fewer arrows.

### Step 4: Gather Evidence

Trace code paths, read relevant tests, replay simulated partner responses, and review past API-change PRs (if any). Contract tests should confirm standard JSON responses map properly into `ShippingQuote` or `ShipmentStatus`; checkout flow tests continue relying on those semantics.

### Step 5: Propose the Minimal Change and Verify Impact

For this ticket, a feasible refactoring is placing the mapper in an adapter and replacing raw field reads with `ShippingGateway`. Before rolling out broadly, check whether all flows truly share the same semantics, currency units, and status handling.

A diagnostic conclusion should be structured like:

> "Three business services directly depend on Partner X's schema; schema changes require editing all three. Moving JSON mapping into a shared adapter localizes schema updates to one boundary. We need adapter contract tests plus flow tests for quoting, booking, and status lookup."

This conclusion cites behavior, evidence, and verification. "High coupling, apply SOLID" is not sufficient for technical decision-making.

## 10. Refactoring to Reduce Coupling: Choose by Dependency Mechanism

Not every case warrants adding interfaces or splitting microservices. Choose techniques by the mechanism causing change propagation.

| Verified Problem | Technique to Consider | Limits / What Must Be Preserved |
| --- | --- | --- |
| Service knows external API schema | **Adapter / Anti-corruption layer** | Mapper must protect units, error states, versions |
| Shared logic with same semantics is duplicated | **Extract Function**, **Extract Class**, domain policy/service | Do not merge rules with different effective dates |
| One class holds multiple independent responsibilities | **Extract Class**, split modules by responsibility | Avoid splitting into classes that merely forward calls pointlessly |
| Logic reads deep into another's data | **Move Function**, introduce value object or domain operation | Place decisions where business authority belongs |
| Caller depends on hard-to-replace implementation | **Dependency Inversion**, inject required interface | Abstraction must reflect the caller's actual needs |
| Multiple parties mutate shared state | **Encapsulate Variable**, assign owner, transaction or message contract | Watch consistency, concurrency, and data durability |
| Multiple steps must run in hidden order | Encapsulate workflow, state machine, explicit command/use case | Protect ordering, failure handling, and retries |
| Consumer depends on event implementation schema | Versioned event schemas, edge translation, compatible contracts | Events do not erase coupling; they can increase temporal coupling and debugging effort |

### When Should You Add an Interface?

An interface is useful when it describes **a contract owned by the consumer side** and hides volatile provider details. For example, `ShippingGateway.quote(...)` returning `ShippingQuote` is the contract checkout actually needs.

An interface is of little use if it merely copies all of `PartnerXClient` into `IPartnerXClient` with the same method names, raw JSON, and error codes. Semantic coupling remains intact.

### When Is Dependency Reasonable?

- A use-case orchestrator often must call multiple components; that can be necessary fan-out.
- A widely used stable value type like `Money` has high fan-in yet is beneficial.
- A cross-cutting business requirement **must** update UI, domain logic, contracts, and storage. No abstraction makes real requirements disappear.
- A small, rarely repeated change may not justify added indirection and comprehension overhead.

The question for choosing a refactoring is: **Is the new complexity lower than the change cost and risk it removes?**

## 11. Tests to Protect Dependency Boundaries

Coupling-reducing refactorings must prove callers keep their behavior and adapters map partner data accurately.

### 11.1. Mapping Tests at the Boundary

Example verifying a valid response:

~~~typescript
it("maps Partner X quote into domain shipping quote", async () => {
  const api = {
    getQuote: jest.fn().mockResolvedValue({
      fee_vnd: 25_000,
      days_to_deliver: 3,
    }),
  } as unknown as PartnerXApi;

  const gateway = new PartnerXShippingAdapter(api);

  await expect(gateway.quote({
    destinationPostalCode: "700000",
    weightGrams: 800,
  })).resolves.toEqual({
    feeVnd: 25_000,
    estimatedDays: 3,
  });

  expect(api.getQuote).toHaveBeenCalledWith({
    postal_code: "700000",
    grams: 800,
  });
});
~~~

This test verifies mapping **in the example**; additional tests are needed for unknown statuses, partner errors, missing fields, wrong currency units, and timeouts per the real contract. Mocks here do not replace integration tests against the real API or schema-versioned fixtures.

### 11.2. Caller Tests Focus Only on Business Meaning

In `CheckoutService` tests, use a fake `ShippingGateway` returning `ShippingQuote`. Assert displayed fee and estimated days; the test needs no knowledge of Partner X's JSON. This demonstrates the boundary is separated: changing partner format does not force checkout tests to fix raw JSON fixtures.

In `SupportService` tests, the fake gateway returns `DELIVERED`; assert the system shows the order as delivered. Then test the adapter separately with code `D_DONE`. If the partner code changes someday, adapter tests can update while `DELIVERED` semantics in the business layer remain untouched.

### 11.3. Checkpoints to Consider

- **Contract tests:** adapter reads/writes schemas, units, error codes, and versions accurately.
- **Use-case tests:** quoting, booking shipments, and customer support retain expected outcomes.
- **Failure tests:** timeouts, retries, unlisted errors, and missing data are never misinterpreted as success.
- **Deployment compatibility:** with multiple services, can old and new consumers read contracts during rollout?
- **Side-effect control:** never double-book shipments or double-charge on unexpected retries.

Coverage helps find untested code; it **does not prove** integration contracts are safe. Test results must be read alongside assertions and meaningful failure scenarios.

## 12. Common Pitfalls

### 12.1. Replacing Every Direct Call with an Interface

Adding `IUserService`, `IOrderService`, and `IPriceService` for every class without clear substitution needs increases file counts and makes code harder to read. A meaningless interface only adds another layer of indirection.

### 12.2. Treating Few Dependencies as Automatically Good Design

A class with few imports that reads global variables or undeclared JSON can have very high semantic coupling. An orchestrator class with many injected dependencies, each with a clear contract, can be much easier to maintain.

### 12.3. Stuffing All Data into One Large "Context"

Passing a `SystemContext` holding database, cache, API clients, user, and config into every function reduces surface parameter count while expanding the data and capabilities every function can touch. Prefer contracts tailored to each responsibility, avoiding unbounded "grab-bag" objects.

### 12.4. Replacing Synchronous Calls with Events and Assuming Coupling Is Gone

Producers and consumers still depend on event semantics and schemas. Asynchrony adds unordered delivery, redelivery, eventual consistency, and harder debugging. Use it only when temporal decoupling, scaling, or organizational separation warrants it.

### 12.5. Counting Changed Files and Concluding Shotgun Surgery

A requirement adding a new user profile field can legitimately touch DTOs, forms, APIs, persistence, and tests. Look for **duplicated decision points** or **details outside a component's responsibility** being copied. File count is an investigation signal, not a conviction criterion.

### 12.6. Overhauling the Entire Architecture for a Minor Change

Moving everything into a plugin engine or splitting out microservices just to handle an API field rename usually incurs higher operational cost than benefit. A small, tested adapter may suffice.

## 13. Self-Practice Exercises

### Scenario A: Few Imports, Many Edits

Three services do not import each other, yet all use the string literal `"D_DONE"` to identify delivered orders. When the partner changes the code, all three must be edited. Where is the coupling?

**Suggested answer:** There is **semantic coupling to the same external contract**, despite no import edges between services. Identify the status ownership boundary and consider translating partner codes into a domain status enum at an adapter.

### Scenario B: A Service with High Fan-out

`CheckoutOrchestrator` calls inventory, pricing, payment, shipping, and order persistence. Its fan-out is high. Can we conclude it is a Large Class and split it immediately?

**Suggested answer:** Not yet. Coordinating the steps of a use case can be a reasonable responsibility. Inspect whether it contains detailed subsystem logic, multiple independent reasons to change, or untestable error handling.

### Scenario C: Instability Metrics

Package `A` has `Ca = 8`, `Ce = 2`; package `B` has `Ca = 1`, `Ce = 5`. Calculate I and explain what **cannot** be concluded from the numbers.

**Answer:** `I(A) = 2/(8+2) = 0.20`; `I(B) = 5/(1+5) ≈ 0.83`. A is depended upon by more packages than it depends on; B is the reverse. You cannot conclude A has fewer bugs, B has more bugs, or B must be refactored. You must examine roles and contract stability.

### Scenario D: Two Requirements, Two Different Scopes

Requirement 1: "Shipping partner renames JSON fields without changing meaning." Requirement 2: "Customers can pick a specific delivery time slot and confirm it on the checkout page." Why do their reasonable change scopes differ?

**Suggested answer:** Requirement 1 is primarily an integration-boundary change if an appropriate adapter exists. Requirement 2 introduces a new business concept, reasonably updating UI, request/response, validation, storage, shipping contracts, and tests. Many components changing in Requirement 2 does not prove bad coupling.

### Scenario E: Interface Design

A team proposes `interface IPartnerXClient` with method `getQuote(): Promise<PartnerXRawQuote>` and has every service depend on it. Does this design reduce the impact scope of partner schema changes?

**Suggested answer:** It only reduces dependency on the **concrete implementation class**, without hiding the raw schema. If `PartnerXRawQuote` changes, callers are still affected. An application-side contract like `ShippingGateway.quote(): Promise<ShippingQuote>` isolates changes better if it accurately reflects business needs.

## 14. Checklist for Evaluating Coupling Before Refactoring

- [ ] I have clearly identified the **component level** under analysis: function, class, module, package, or service.
- [ ] I have described a **specific change request** and what behavior must remain unchanged.
- [ ] I have checked relevant static, schema, semantic, shared-state, ordering, and runtime contract dependencies.
- [ ] I distinguish what **must be modified**, **must be verified**, and **must be coordinated**.
- [ ] I have evidence that a component knows details **outside its responsibility**.
- [ ] I do not use fan-in, fan-out, Ca, Ce, instability, or changed file count as sole proof.
- [ ] I consider necessary use-case coupling versus leaked implementation details.
- [ ] I choose clear rule ownership boundaries; new abstractions make sense from the consumer's side.
- [ ] I verify error flows, retries, historical data, and compatibility where relevant.
- [ ] I have tests protecting boundary contracts and the behavior of affected flows.

**Core takeaway:** Coupling matters because it determines **how far a legitimate change must propagate, who must coordinate, and how much behavior is at risk**. Good diagnosis does not stop at counting dependencies; it pinpoints *which dependency edge drives change cost, why that edge exists, what evidence confirms the risk, and what minimal refactoring can be verified*.
