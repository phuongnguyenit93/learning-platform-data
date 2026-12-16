# Aligning Module Boundaries with Business Capabilities and Ownership

An e-commerce system has folders named **orders**, **payments**, and **inventory**, yet the order-cancellation service directly reads all three table groups, computes the refund amount itself, updates inventory stock, and changes order status. The development team might call this "modularized" because the code sits in separate folders. However, the actual boundaries remain unclear: multiple components jointly decide which data is valid, who may mutate state, and which rules belong to whom.

**Module boundaries** should represent a meaningful group of responsibilities, an owner authorized to protect internal rules, and an explicit interface for the rest of the system to use. One effective way to find good boundaries is to align them with **business capabilities**, **models and vocabulary within bounded contexts**, **data ownership**, and **reasons code changes**.

The right boundary does not have to be a microservice, a separate repository, or a folder. A modular monolith can have modules independent in code and data while still deploying as a single application. Conversely, multiple separate services can still be tightly coupled if they edit the same tables, call unstable internal APIs, or co-own the same policies.

This lesson belongs to the **Module Boundaries** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module's goal is to recognize code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery**, verify them with context, tests, and metrics, and select an appropriate refactoring. This lesson focuses on the question: **do our current boundaries match real business capabilities and owners?**

## 1. What Does a Module Boundary Encompass?

A module is more than a well-named folder. Its boundaries reflect at least five dimensions:

| Dimension | Question to Answer | Example |
| --- | --- | --- |
| **Business responsibility** | Which decisions or capabilities is the module accountable for? | Orders manages the order lifecycle |
| **Data and invariants** | Who is the sole authority allowed to mutate data and guard invariants? | Payments owns the payment ledger and refund status |
| **Usage interface** | Which behaviors are other modules allowed to request? | Inventory exposes a command to release reservations |
| **Dependencies** | Which modules may call which modules, and via which contracts? | Application workflows call public APIs of Orders, Payments, and Inventory |
| **Ownership** | Who decides changes, reviews PRs, and owns operations? | One team holds clear accountability for the Payments module |

Good boundaries keep changes belonging to a capability primarily within that capability owner's scope. Other modules may need to update adapters or integrations when contracts evolve, but should not have to edit internal details just to keep running.

### 1.1. Module Boundaries Are Not Deployment Boundaries

- **Code module:** unit encapsulating responsibilities, APIs, and dependencies.
- **Package/library:** unit of distribution or compilation; may hold one or more modules.
- **Service/process:** unit of independent runtime execution and deployment.
- **Team ownership:** organizational unit accountable for changes and operations.

These boundaries can align, though they do not have to. Establishing code modules first makes a monolithic application more maintainable; only when operational, scaling, or independent deployment needs arise should you consider splitting processes. **Never use microservice count as a measure of module quality.**

## 2. What Is a Business Capability?

A **business capability** describes what an organization needs to be able to do to deliver value, rather than describing the technology used to do it. For example:

- **Order Management:** accepting orders, validating conditions, tracking status, and handling cancellations.
- **Payment Management:** capturing funds, reconciling, refunding, and managing transactions.
- **Inventory Management:** tracking available stock, reserving stock, and releasing holds.
- **Fulfillment:** preparing, packing, and handing parcels over to carriers.
- **Customer Support:** handling inquiries, lookups, and customer assistance.

These capabilities usually outlive any specific framework or code layout. A system may migrate from REST to messaging or from one ORM to another, yet the capability of **managing payments** remains a meaningful business responsibility.

### 2.1. Do Not Slice Modules Solely by Technical Layer

A layout like this can force every business change across multiple folders:

~~~text
src/
  controllers/
    order-controller.ts
    payment-controller.ts
  services/
    order-service.ts
    payment-service.ts
  repositories/
    order-repository.ts
    payment-repository.ts
  models/
    order.ts
    payment.ts
~~~

This structure is **not automatically wrong**: technical layers can be a sensible internal organization inside a module. The problem appears when one Order rule ends up scattered across system-wide controllers, services, repositories, and models; anyone making a change must understand every layer just to grasp one capability.

A capability-oriented layout:

~~~text
src/
  orders/
    api/
    application/
    domain/
    infrastructure/
  payments/
    api/
    application/
    domain/
    infrastructure/
  inventory/
    api/
    application/
    domain/
    infrastructure/
~~~

Here, each capability can retain its own technical layers. Folder layout is only the **surface expression**; import rules, public APIs, and data ownership are needed to make the boundary real.

## 3. How Do Bounded Contexts and Business Capabilities Relate?

A **business capability** answers "what must the organization do?" A **bounded context** answers "which models, terms, and rules share the same meaning inside one boundary?" One capability can span multiple bounded contexts; one bounded context can support part of one or multiple related capabilities.

For example, the word "Customer" does not necessarily represent the same model everywhere:

| Context | What "Customer" May Represent | Specific Rules |
| --- | --- | --- |
| **Sales** | Buyer and ordering details | Cart, purchasing eligibility |
| **Billing** | Entity receiving invoices | Tax ID, billing address |
| **Support** | Person requesting assistance | Ticket access rights, conversation history |
| **Identity** | Login account | Credentials, authentication, account lock |

If every context shares a **`UniversalCustomer`** class with dozens of nullable fields and methods for every use case, the model obscures these differences. One context may use an internal **`CustomerId`**, while another needs **`BillingPartyId`** or **`AccountId`**; mappings between them should have clear owners and contracts.

### 3.1. When Should Something Have Its Own Module?

A boundary is worth considering when one or more pieces of evidence hold:

- It has its own language, rules, and invariants that need protection.
- It has data that one capability is accountable for updating.
- It serves a group of consumers relying on a stable set of behaviors.
- It has different reasons to change and a different roadmap from the rest.
- An owner can decide and review changes without needing sign-off from multiple co-owning groups.
- Interactions can be expressed through a small, explicit, testable contract.

You do not need a separate module for every noun in the domain. An entity or a table does not automatically make a module; boundaries must reflect **groups of behaviors and decision authority**.

## 4. Ownership Is What Makes Boundaries Real

A module can hold business code yet still lack an owner if multiple modules write to its data. **Data ownership** is not merely "which schema holds this table"; it is the authority to preserve valid state and decide how changes happen.

For example:

| Data | Appropriate Owner in Example | What Other Modules Should Do |
| --- | --- | --- |
| Order lifecycle status | Orders | Send commands requesting state transitions |
| Payment ledger, refund status | Payments | Submit refund requests and read results per contract |
| Reservations and held quantities | Inventory | Send requests to release reservations |
| Shipping details | Fulfillment | Send update commands per fulfillment contract |

If Orders directly runs SQL `UPDATE payments` and `UPDATE inventory`, Payments and Inventory lose the ability to protect their invariants. A schema or policy change inside Payments can break Orders without the compiler catching it.

### 4.1. Use APIs to Protect Invariants

The Payments module should expose a behavior such as **`refundForCancellation(...)`** instead of letting callers themselves:

1. Read the payment record.
2. Compute the refundable amount.
3. Set the refund status directly.
4. Write the ledger entry.
5. Emit the event.

Those steps may involve rules against duplicate refunds, amount caps, reconciliation, and auditing. Payments must own them. Callers only request **business intent**; the owning module decides how to execute it validly.

### 4.2. Not Every Piece of Data Needs a Separate Database

In a modular monolith, multiple modules can share one database server. What matters is **one owner per data group and a controlled write path**. You can use separate schemas/tables, internal repositories, and application-workflow transactions. Splitting physical databases is a separate deployment decision.

Another module can read a published projection or view if warranted; however, directly querying internal tables and relying on uncommitted columns creates coupling. For data needing cross-module queries, consider query APIs, read models, or owner-backed event-driven projections.

## 5. Signs That Boundaries Do Not Match Business Capabilities

| Sign | Hypothesis About Boundaries | Evidence to Collect |
| --- | --- | --- |
| Multiple modules write to the same table | Shared data ownership | SQL, repositories, migrations, and transactions |
| One service imports internal entities/repositories of multiple capabilities | Modules depend on each other's internals | Import graph, call graph, tests |
| A rule is duplicated in controllers and jobs | Policy has no clear owner | Compare conditions, commit history, and bugs |
| Every order change requires editing Payments and Inventory | Unclear orchestration or domain ownership | Which decisions belong to Orders, Payments, Inventory |
| One module mixes conflicting terminology | Multiple bounded contexts may be tangled | Language across use cases, stakeholders, and rules |
| A `Common` module holds many domain services | Shared abstraction is absorbing responsibilities | Who owns each rule, who can alter APIs |
| One team waits on several other teams for a tiny rule change | Unclear ownership/decision rights | Review history, dependencies, and permissions |
| Module tests require booting the entire system | Boundary is hard to isolate or over-coupled | Test setup, test doubles, external dependencies |
| One public API has too many endpoints across capabilities | Module may bundle unrelated reasons to change | Consumers, contracts, and roadmaps |

**A single signal is not conclusive.** For example, an order-placement use case may need to call Payments and Inventory. That is valid business orchestration if each module retains ownership of its data and APIs. The smell occurs when the coordinator must know or modify each module's **internal details**.

## 6. Before Refactoring Example: Cancellation Use Case Cutting Across Every Table

Suppose an application has one database and a cancellation service that does everything:

~~~ts
type OrderRow = {
  id: string;
  status: string;
  paymentId: string;
  reservationId: string;
  paidAmountVnd: number;
  hoursUntilDispatch: number;
};

interface Database {
  orders: {
    findById(id: string): Promise<OrderRow | null>;
    updateStatus(id: string, status: string): Promise<void>;
  };
  payments: {
    updateRefund(
      paymentId: string,
      amountVnd: number,
      status: string
    ): Promise<void>;
  };
  inventory: {
    release(reservationId: string): Promise<void>;
  };
}

export class CancelOrderService {
  constructor(private readonly db: Database) {}

  async execute(orderId: string) {
    const order = await this.db.orders.findById(orderId);
    if (order === null) {
      throw new Error("ORDER_NOT_FOUND");
    }
    if (order.status !== "PAID") {
      throw new Error("ORDER_NOT_CANCELLABLE");
    }

    const rateBps = order.hoursUntilDispatch >= 48
      ? 0
      : order.hoursUntilDispatch >= 24 ? 500 : 1_000;
    const refundFeeVnd = Number(
      (BigInt(order.paidAmountVnd) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );
    const refundVnd = order.paidAmountVnd - refundFeeVnd;

    await this.db.payments.updateRefund(
      order.paymentId,
      refundVnd,
      "REFUNDED"
    );
    await this.db.inventory.release(order.reservationId);
    await this.db.orders.updateStatus(order.id, "CANCELLED");

    return { orderId: order.id, refundVnd };
  }
}
~~~

This snippet is short and easy to read at small scale, yet it mixes several responsibilities:

- **Orders:** checking status and deciding whether the order can be cancelled.
- **Payments:** deciding and recording refund status.
- **Inventory:** releasing reservations according to stock invariants.
- **Cancellation policy:** deciding fees and refund amounts.
- **Workflow:** orchestrating step order and handling cross-module failures.

The service reads an **`OrderRow`** containing both payment and reservation details, then calls internal repositories directly. If Payments changes how refunds are stored or Inventory changes its reservation schema, `CancelOrderService` may have to change. If a partner API is added later, the fee formula might be copied again.

### 6.1. A Hidden Operational Bug in the Sequence

If the refund succeeds yet Inventory release fails, the code can leave the order uncancelled while money has already been refunded. If updating Order fails after the previous two steps succeeded, a retry may refund twice without idempotency.

This is not only about organizing files. **Data boundaries, atomicity, retryability, and side-effect ownership** must be designed together. Clear module boundaries do not create a distributed transaction by themselves; workflows must handle failures explicitly.

## 7. Defining Boundaries and Owners for the Use Case

In this example, we establish:

| Capability | Decision Belonging to Owner | Internal API It Should Provide |
| --- | --- | --- |
| **Orders** | Is the order eligible to cancel? What state is it in? | Request cancellation, return context, transition status |
| **Payments** | Which payments are refundable? How are refunds recorded? | Execute idempotent refund, return result |
| **Inventory** | Which reservations can be released? | Idempotent reservation release |
| **Cancellation workflow** | Which steps run, in what order, and how is progress tracked? | Coordinate via public APIs, retry, and complete the use case |

Under this lesson's assumptions, **Orders owns the cancellation decision and proposed refund amount under order policy**; **Payments owns executing and recording the refund**; **Inventory owns releasing the reservation**. If a real organization assigns fee decisions to Payments or another capability, place the policy with the true owner. No single ownership map fits every business.

### 7.1. Small, Intent-Expressing Module APIs

~~~ts
export type CancellationContext = Readonly<{
  cancellationId: string;
  orderId: string;
  paymentId: string;
  reservationId: string;
  refundAmountVnd: number;
}>;

export interface OrdersModule {
  requestCancellation(input: {
    orderId: string;
    requestId: string;
    reason: string;
  }): Promise<CancellationContext>;

  completeCancellation(input: {
    cancellationId: string;
  }): Promise<void>;
}

export interface PaymentsModule {
  refundForCancellation(input: {
    cancellationId: string;
    paymentId: string;
    amountVnd: number;
  }): Promise<{ refundId: string; amountVnd: number }>;
}

export interface InventoryModule {
  releaseReservation(input: {
    cancellationId: string;
    reservationId: string;
  }): Promise<void>;
}
~~~

These interfaces express **module contracts**, without exposing `OrderRow`, `PaymentRow`, repositories, or table names. Other modules request behaviors; owners protect invariants themselves.

`requestId` and `cancellationId` identify requests and repeated steps. Real implementations must define uniqueness scopes, retention periods, and how to handle the same key with a different payload; simply adding a string does not solve idempotency by itself.

## 8. After Refactoring: Application Workflow Coordinates the Modules

The application workflow can coordinate without directly writing to the repositories of Orders, Payments, or Inventory:

~~~ts
export type CancelOrderCommand = Readonly<{
  orderId: string;
  requestId: string;
  reason: string;
}>;

export class CancelOrderUseCase {
  constructor(
    private readonly orders: OrdersModule,
    private readonly payments: PaymentsModule,
    private readonly inventory: InventoryModule
  ) {}

  async execute(command: CancelOrderCommand) {
    const cancellation =
      await this.orders.requestCancellation(command);

    const refund = await this.payments.refundForCancellation({
      cancellationId: cancellation.cancellationId,
      paymentId: cancellation.paymentId,
      amountVnd: cancellation.refundAmountVnd,
    });

    await this.inventory.releaseReservation({
      cancellationId: cancellation.cancellationId,
      reservationId: cancellation.reservationId,
    });

    await this.orders.completeCancellation({
      cancellationId: cancellation.cancellationId,
    });

    return {
      orderId: cancellation.orderId,
      cancellationId: cancellation.cancellationId,
      refundAmountVnd: refund.amountVnd,
      status: "CANCELLED" as const,
    };
  }
}
~~~

**What improved:**

- The workflow depends on three **business contracts**, not on internal entities/repositories.
- Orders decides cancellation eligibility and returns needed context; Payments records the refund; Inventory manages reservations.
- Each module can change internal storage without forcing the workflow to know new schemas.
- Fee-calculation rules do not live inside the coordinator. The coordinator orchestrates actions.
- The workflow can be tested with fake modules, and each module's contract can be tested separately.

**Very important limitation:** this snippet is a **sequential orchestration sketch**, not a durable production implementation. If the process stops after Payments refunds yet before Inventory releases, calling `execute` again must be safe. Real systems need persisted workflow state, per-step idempotency, controlled retries, and outbox/inbox or equivalent mechanisms. Do not assume three sequential `Promise`s form an atomic transaction.

### 8.1. What Does a Durable Workflow Need?

A common approach in multi-owner systems:

1. Orders writes **`CANCELLATION_PENDING`** state and an outbox event within its own owned transaction.
2. The workflow consumes the event, persists progress, and calls Payments using **`cancellationId`** as the idempotency key.
3. After getting the refund result, the workflow calls Inventory to release the reservation; that operation must also be idempotent by `cancellationId`.
4. Once all steps succeed, the workflow asks Orders to transition to the final status.
5. If a step hits a transient failure, the workflow retries with the same identifier. For unrecoverable errors, apply business policy: hold pending, escalate for intervention, or execute defined compensation.

**Outbox** prevents updating Orders status without publishing the event. **Inbox/deduplication** lets consumers handle duplicate events safely. A **Saga** coordinates steps with separate transactions and defines compensating actions where needed. Not every use case needs a saga; in a modular monolith with a controlled transaction boundary, a simpler solution may suffice.

### 8.2. Testing Workflow Across Module Contracts

The test below checks that the coordinator passes the right identifiers and calls steps in the right order. Modules are replaced by fakes implementing contracts; the test needs no knowledge of internal tables or repositories:

~~~ts
import { describe, expect, it } from "vitest";

describe("CancelOrderUseCase module contracts", () => {
  it("coordinates through owner APIs and passes cancellationId correctly", async () => {
    const calls: string[] = [];
    let paymentCommand:
      Parameters<PaymentsModule["refundForCancellation"]>[0] | undefined;
    let inventoryCommand:
      Parameters<InventoryModule["releaseReservation"]>[0] | undefined;

    const orders: OrdersModule = {
      async requestCancellation(input) {
        calls.push("orders.request");
        expect(input).toEqual({
          orderId: "ORD-1",
          requestId: "REQ-1",
          reason: "CUSTOMER_REQUEST",
        });
        return {
          cancellationId: "CAN-1",
          orderId: "ORD-1",
          paymentId: "PAY-1",
          reservationId: "RES-1",
          refundAmountVnd: 90_000,
        };
      },
      async completeCancellation(input) {
        calls.push("orders.complete");
        expect(input).toEqual({ cancellationId: "CAN-1" });
      },
    };

    const payments: PaymentsModule = {
      async refundForCancellation(input) {
        calls.push("payments.refund");
        paymentCommand = input;
        return { refundId: "REF-1", amountVnd: 90_000 };
      },
    };

    const inventory: InventoryModule = {
      async releaseReservation(input) {
        calls.push("inventory.release");
        inventoryCommand = input;
      },
    };

    const useCase = new CancelOrderUseCase(
      orders,
      payments,
      inventory
    );
    const result = await useCase.execute({
      orderId: "ORD-1",
      requestId: "REQ-1",
      reason: "CUSTOMER_REQUEST",
    });

    expect(calls).toEqual([
      "orders.request",
      "payments.refund",
      "inventory.release",
      "orders.complete",
    ]);
    expect(paymentCommand).toEqual({
      cancellationId: "CAN-1",
      paymentId: "PAY-1",
      amountVnd: 90_000,
    });
    expect(inventoryCommand).toEqual({
      cancellationId: "CAN-1",
      reservationId: "RES-1",
    });
    expect(result).toEqual({
      orderId: "ORD-1",
      cancellationId: "CAN-1",
      refundAmountVnd: 90_000,
      status: "CANCELLED",
    });
  });
});
~~~

This test protects **coordination behavior**, not replacing standalone tests for Orders, Payments, or Inventory. Each module still needs tests for its own invariants and contracts. If the workflow runs asynchronously via outbox, also test duplicate messages, retries after each failure point, and completion ordering. The test above covers only the basic sequential flow in the example.

## 9. Preserving External Contracts While Changing Internals

A good module boundary usually keeps **public APIs small and stable** while allowing internals to change. When refactoring, identify external contracts that remain out of scope for breaking changes:

| Contract | Example | How to Protect |
| --- | --- | --- |
| **HTTP API** | Route, method, status, body | Contract tests at controller/gateway |
| **SDK/code API** | Method names, constructors, return types | Compatibility tests and deprecation |
| **Event schema** | Event name, version, fields | Schema compatibility and consumer tests |
| **Shared database schema** | Columns/tables read directly by other consumers | Planned migrations; gradual migration to APIs/projections |
| **Error contract** | Error codes, types, mappings | Tests per boundary |
| **Authorization** | Tenant and view/edit permissions | Access-control tests, without shifting auth into callers |
| **Timing/side effects** | Retries, idempotency, event ordering | Integration tests and operational observability |

You do not need to unify every external DTO just so inner modules use one canonical type. An adapter can translate `PartnerCancellationRequest` into an internal command, and convert the response back to the partner's contract.

### 9.1. Anti-Corruption Layer When Two Contexts Use Different Languages

If a partner uses **`merchantReference`** while Orders uses **`orderId`**, an adapter can map between the two concepts. Do not let Orders import types from the partner's SDK out of convenience. Integration boundaries should keep external language and churn on the adapter side.

## 10. Module Boundaries in Modular Monoliths vs. Microservices

| Decision | Modular Monolith | Microservices |
| --- | --- | --- |
| Deployment unit | Shared process/app | Each service can deploy independently |
| Communication | Internal APIs, function calls, in-process events | Network APIs, messaging, events |
| Database | Can share server while logical ownership stays separated | Usually each service owns its own data |
| Failures | In-process exceptions/transactions, still subject to resource errors | Timeouts, network partitions, retries, duplicate messages |
| Versioning | Can coordinate per build, yet contracts still matter | Contract versioning is usually more critical |
| Observability | In-process logs/traces | Distributed tracing and correlation IDs |
| Operational cost | Usually lower | Higher due to deploys, networking, and reliability |

**Good module boundaries can exist before extracting microservices.** If code boundaries remain blurry, splitting processes can turn hidden coupling into brittle network calls. Before splitting, verify data ownership, APIs, change frequency, scaling needs, and independent fault isolation.

## 11. When Is a Shared Module Appropriate?

A **Shared Kernel/Common** module can hold genuinely stable concepts co-owned by multiple contexts under an explicit process. For example:

- Neutral primitives or value objects such as **`CurrencyCode`** or **`CountryCode`** with agreed semantics.
- Versioned technical contracts such as correlation IDs or event envelopes.
- Pure utilities containing no policy belonging to a specific capability.

However, if **`Common`** holds `calculateRefund`, `validateOrder`, `updateInventory`, or a `CustomerService` for every use case, it is absorbing business logic. When every module can edit it, ownership blurs and dependencies grow.

### 11.1. Criteria for Shared Code

Ask:

1. Does the concept carry the exact same meaning across all consumers?
2. Who owns its semantics and versioning?
3. Could a change force multiple capabilities to deploy together?
4. Can adapters remain local if only a few consumers need conversion?
5. Does the shared code depend on any specific module's domain?

Without clear ownership and compatibility governance, **do not put business logic into Common just to save a few lines of duplication**.

## 12. Distinguishing Module Boundaries from Transaction Boundaries

A use case may require several modules to collaborate, yet that does not permit one module to directly edit another module's data.

| Need | Possible Approach | What Must Be Clarified |
| --- | --- | --- |
| Multiple updates in one transaction inside a modular monolith | Application transaction boundary calling transaction-capable module APIs | Who owns invariants, rollbacks, and ordering |
| Modules with separate transactions | Workflows/sagas and idempotent commands | Retries, duplicates, timeouts, compensation |
| Aggregated read data | Query APIs or read models/projections | Latency, freshness, and access rights |
| Events published alongside owner data updates | Transactional outbox | Duplicate delivery, ordering, schema versions |

If the business requires **all-or-nothing** on one database with an explicitly designed transaction boundary, an application-coordinated transaction can be used. Still, transactions must not become an excuse to expose internal repositories and let every module write every table.

With microservices, do not promise cross-service ACID transactions if the architecture does not provide them. Instead, model intermediate states, retries, idempotency, and user-facing recovery.

## 13. How to Evaluate Module Boundary Quality

No single metric determines the right boundary. Use multiple signals:

| Signal | Question | Limitations |
| --- | --- | --- |
| **Cohesion** | Do elements inside the module serve one capability or related group of decisions? | Cannot be measured by file count alone |
| **Afferent coupling** | How many modules depend on this module's API? | Many consumers are not automatically bad if contracts are stable |
| **Efferent coupling** | How many other modules must this module know to fulfill its role? | A valid coordinating workflow may legitimately call several owners |
| **Change amplification** | How many places must change for one policy update? | Valid cross-layer changes may still touch multiple adapters |
| **Shared writes** | How many modules write to the same data? | Distinguish API owners from DB access permissions |
| **Contract size** | Does the public API have too many unrelated methods or types? | Large APIs may be necessary for genuinely broad capabilities |
| **Test isolation** | Can the module be tested through contracts without booting the whole system? | System-wide integration tests remain necessary for workflows |
| **Ownership clarity** | Who has authority over schemas, rules, and releases? | In small organizations one team may own multiple modules |
| **Deployment coupling** | Must multiple services release together for internal changes? | May reflect product release policy rather than boundaries alone |
| **Failure propagation** | Does one module failing bring down unrelated capabilities? | Weigh real reliability needs and true dependencies |

A boundary is generally healthier when **internals are cohesive, data has an owner, APIs express behavior, dependencies have clear direction, and consumers need no knowledge of internal details**.

## 14. Investigating Boundaries from Code and Change History

### 14.1. Finding Cross-Module Dependencies

The commands below are TypeScript repository examples only:

~~~bash
rg -n "from [\"']\\.\\./(orders|payments|inventory)/.*(internal|repository|entity)" src
rg -n "UPDATE (orders|payments|inventory)|INSERT INTO (orders|payments|inventory)" src
rg -n "ordersRepository|paymentsRepository|inventoryRepository" src
rg -n "class .*Service|class .*Manager" src
~~~

Results must be read in context. Importing a public type is valid; one module calling another module's private repository is worth investigating. SQL might live in migrations or read-only reports; not every query violates ownership.

### 14.2. Using Commit History and Bug Reports

Look for changes where:

- One business rule changed and multiple modules edited the same formula.
- A schema migration forced fixes in consumers querying internal tables directly.
- One team had to wait on another because API decision rights were unclear.
- A bug appeared on only one channel because a duplicated policy copy was missed.
- An internal refactor forced multiple modules to change together because private types had leaked.

Cross-check issues, diffs, reviewers, and tests. **A commit editing many files does not prove bad boundaries**; stronger evidence is multiple files editing a single decision that ought to have one owner.

### 14.3. Dependency Map

~~~text
                  Application Workflow
                    /      |      \
                   v       v       v
                Orders  Payments  Inventory
                   |       |         |
                   v       v         v
               Order DB Payment DB Inventory DB

Each module:
- owns its data and invariants
- publishes small contracts
- prevents consumers from writing directly to internal storage
~~~

This diagram shows an illustrative target design. In a modular monolith, logical databases may be schemas/tables inside one physical database; the arrows depict ownership and dependencies, not mandatory separate physical infrastructure.

## 15. Step-by-Step Boundary Refactoring Process

1. **Pick a real change:** use a recent bug or feature request to see which modules had to change and why.
2. **List capabilities:** describe what the system needs to do in business language, avoiding starting from folder names.
3. **Find bounded contexts:** record terms whose meanings differ and their specific rules.
4. **Identify data owners:** who may write, who guards invariants, who owns migrations?
5. **Map current dependencies and APIs:** separate public contracts from internal repositories/entities/helpers.
6. **Choose small boundaries:** group related behaviors, separating distinct contexts via adapters/ACLs.
7. **Define contracts:** commands, queries, events, or APIs; specify validation, errors, versions, idempotency, and side effects.
8. **Protect legacy behavior:** characterization/contract tests for critical consumers, data, and errors.
9. **Migrate in thin slices:** build facades/module APIs, migrate one caller, gradually remove direct access and duplicated rules.
10. **Design consistency:** transactions, outbox, retries, idempotency, or compensation as genuinely needed.
11. **Transfer ownership:** update review rules, CODEOWNERS, or approval processes where applicable.
12. **Re-measure:** did edit points per policy, shared writes, dependencies, test setup, and review times improve?

### 15.1. Do Not Start by Splitting Microservices

If modules currently share a process, first apply:

- Explicit public entrypoints or package exports.
- Disallow imports into `internal` folders.
- Do not export internal repositories and entities.
- Dependency rules/linters blocking wrong-direction imports.
- Contract tests and ownership tests.
- Schema migration conventions and owner reviews.

Once code boundaries stabilize and clear operational needs emerge, evaluate splitting deployment units.

## 16. Common Refactoring Techniques

| Technique | When Appropriate | Risks to Check |
| --- | --- | --- |
| **Move Function/Move Method** | Behavior sits in a module that does not own the policy | Do not move to an owner solely because it holds related data |
| **Extract Module/Package** | A capability has distinct APIs and data | Circular dependencies and overly broad exports |
| **Facade** | Consumers need a stable API while internals change | Facade turning into a God API |
| **Adapter** | Preserving legacy contracts or mapping bounded contexts | Mapping errors, units, nulls, and versions |
| **Anti-Corruption Layer** | Integrating external models with different vocabulary | Letting partner logic leak into the owning domain |
| **Encapsulate Collection/Repository** | Multiple modules write directly to owner's data | New write paths must preserve invariants |
| **Extract Service/Policy** | Rules have a clear owner and are duplicated | Avoid creating shared services for merely syntactically similar rules |
| **Replace Conditional with Polymorphism/Strategy** | Policies truly substitute behind one contract | Avoid building hierarchies just to dodge a small switch |
| **Introduce Event/Outbox** | Modules must announce changes and consumers react asynchronously | Duplicate delivery, ordering, schema evolution |
| **Strangler migration** | Replacing legacy boundaries/APIs incrementally | Coexisting implementations must keep a clear source of truth |

## 17. Common Mistakes

**Splitting by technical layer and calling them modules.** Controllers, services, and repositories sit in separate folders yet capabilities still lack clear owners.

**Turning every entity into a module.** A single table does not automatically form a business capability; modules group related behaviors, data, and decisions.

**One module per team.** Organizational boundaries inform architecture, yet team structure is not the sole reason to create modules. One team may own several modules; one large capability may span multiple sub-contexts.

**Splitting microservices too early.** Unclear coupling turns into network calls, timeouts, and distributed operational burden.

**Using one `Common` module for everything.** Domain policies, DTOs, and services pile into one place lacking a single owner.

**Letting every module share repositories.** Sharing a database does not mean every module may write to every other module's tables.

**Sharing entities across distinct bounded contexts.** Matching names do not guarantee matching semantics, lifecycles, or permissions.

**Pushing an entire workflow into one domain module.** Coordinators may belong in the application layer; owning domains still enforce their own invariants and decisions.

**Assuming calling a module API guarantees consistency.** You still need idempotency, transactions, retries, outbox, and intermediate states.

**Extracting events without schema governance.** Events are contracts; changing fields or semantics can break asynchronous consumers.

**Leaving ownership as just a name in docs.** Without authority to review schemas, APIs, and policies, ownership has no teeth.

**Refactoring everything at once.** Changing boundaries, DTOs, DBs, and deployments simultaneously makes root-causing failures hard.

## 18. Practice Scenarios

### Scenario A — One Service Editing Three Tables

`CancelOrderService` reads order, payment, and reservation, computes the refund itself, and writes to all three tables. Three teams own those respective tables.

**Question:** What should be placed inside which boundaries?

**Hint:** Orders keeps cancellation decisions and status; Payments keeps the refund ledger; Inventory keeps reservations. An application workflow calls each module's contract and tracks progress. Never let the coordinator write directly to internal repositories.

### Scenario B — One Capability with Multiple Contexts

The Billing capability handles sales invoices, credit notes, and tax certificates. Every use case shares `Invoice` with nullable fields for all of them.

**Question:** Should there be a single Billing module?

**Hint:** A capability can be large and contain multiple bounded contexts/submodules. Inspect the language, invariants, workflows, and owners of each document type; do not merge them solely because they share the word `Invoice`.

### Scenario C — Common Module Holding Refund Policy

The `Common` module contains `calculateRefund`, called by Orders, Payments, and Support. All three teams edit the function when changes happen.

**Question:** What role is `Common` playing?

**Hint:** It likely holds a business policy without an owner. Identify the bounded context and decision maker; move the policy to its proper owner and keep adapters for consumers if contracts differ.

### Scenario D — Shared Database

Orders and Payments share a PostgreSQL database. Orders wants to update `payments.refund_status` directly to finish the use case quickly.

**Question:** Does sharing a database make direct access valid?

**Hint:** No. Payments owns refund status and invariants. Orders sends a command through the module API. Coordinated transactions can be used if the architecture supports them, without exposing internal write access.

### Scenario E — Many Files Changed Without Being a Smell

Adding a new shipping step requires updating Order UI, API, database migration, event schema, and monitoring.

**Question:** Is this Shotgun Surgery?

**Hint:** Not enough evidence. This may be a legitimate cross-layer feature. Check whether multiple copies of the same policy exist or whether each change serves a distinct responsibility.

### Scenario F — Ownerless Module

Multiple teams modify `CustomerProfile`, with no team holding schema decision rights. Reviews regularly stall because each team demands different fields.

**Question:** Should code or ownership change first?

**Hint:** Clarify bounded contexts, consumers, and decision rights. Models may need splitting by context with explicit schema/API owners and adapters; moving folders alone will not resolve disputes.

### Scenario G — A Module Depending on a Private Entity

The Support module imports `orders/internal/OrderEntity` to display history. When Orders swaps its ORM, Support's build breaks.

**Question:** Which boundary is broken?

**Hint:** Support depends on implementation details. Orders should provide a contracted query/read model or projection; do not export persistence entities for shared use across modules.

### Scenario H — Asynchronous Workflow

Orders transitioned to `CANCELLATION_PENDING`, Payments succeeded in refunding, yet the worker crashed before Inventory released the reservation.

**Question:** What is needed for safe retries?

**Hint:** Durable workflow state, idempotency keys keyed by `cancellationId`, outbox/inbox or equivalent delivery guarantees, retries, and completion states. Never treat multiple `Promise`s as an atomic transaction.

## 19. Checklist Before Establishing or Changing Module Boundaries

1. **Capability:** Which business capability does the module support, phrased in user/business terms?
2. **Context:** Do terms and invariants inside share one meaning? Does another context need its own model?
3. **Owner:** Who decides policies, schemas, APIs, and releases? Is there one ultimately accountable owner?
4. **Data:** Which data belongs to the module? Who writes and protects invariants?
5. **API:** Which behaviors do consumers need? Are internal entities, repositories, or helpers exposed?
6. **Dependencies:** Is dependency direction clear and cycle-free? Do any imports bypass public entrypoints?
7. **Change reasons:** Does changing one policy require editing multiple copies? Do multi-file edits reflect distinct responsibilities?
8. **Contracts:** Which DTOs, events, routes, errors, versions, nulls, units, and authorization rules must hold?
9. **Consistency:** Are transactions, outbox, retries, idempotency, and compensation appropriate?
10. **Testing:** Can the module be tested via contracts? Are characterization, integration, and consumer tests placed at the right boundaries?
11. **Operations:** Is there a strong enough need for independent deployment, scaling, or fault isolation to split processes?
12. **Shared code:** Do common/shared kernels have clear semantics and owners, or are they accumulating policies from multiple contexts?
13. **Migration:** Can callers migrate incrementally while preserving facades/adapters and deprecating old APIs by version?
14. **Evidence:** Is the decision grounded in change history, bugs, import graphs, shared writes, and owner needs rather than just a pretty diagram?

## Takeaways

- **Module boundaries should reflect business capabilities, bounded contexts, data ownership, and reasons to change**, not merely folders or technical layers.
- **One owner must protect invariants and publish behavior through stable APIs**; other modules should not write data directly or rely on internal entities/repositories.
- **Workflows can coordinate multiple modules without usurping their ownership**; failures, transactions, retries, and idempotency must be designed explicitly.
- **Modular monoliths can have strong boundaries without microservices**; deployment boundaries should be split only when clear operational needs demand it.
- **Verify boundaries with context, contract tests, change history, and ownership evidence** to reduce coupling and Shotgun Surgery without creating a giant `Common` module or central hub service.
