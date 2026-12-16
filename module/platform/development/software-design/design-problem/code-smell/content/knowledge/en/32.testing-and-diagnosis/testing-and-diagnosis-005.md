# Recognizing Excessive Collaborator Mocking as a Signal to Re-examine Responsibilities

A test for `LoyaltyDiscountService` has to create eight mocks: customer repository, purchase history, campaign reader, feature flag, clock, audit writer, email sender, and logger. To verify a single discount calculation, the test also configures dozens of `mockResolvedValue` calls, asserts the exact call order of each collaborator, and constructs a huge customer object. When the discount formula changes, the test fails because a logger call shifted position, even though business results did not change.

This can be a sign that **production code is carrying too many responsibilities or coupling too deeply to collaborators**. However, a high mock count does not automatically prove bad design. An application service genuinely orchestrating multiple external systems may require multiple test doubles. What needs diagnosing is **why the test must mock so many things, which behavior the test is verifying, and whether those collaborators truly belong to the responsibilities of the object under test**.

This lesson belongs to the **Testing and Diagnosis** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to detect risks in responsibility and maintainability; it trains learners to verify using context, tests, and metrics before selecting an appropriate refactoring.

Core focus of this lesson:

> **A test with too many mocks is a signal to investigate collaboration structure, not a formula demanding fewer mocks. Check whether the test has to know too many internal details or whether the production object is coordinating responsibilities that do not share the same reason to change.**

We will distinguish justified mocking from over-mocking, read test setup as a dependency map, refactor a loyalty discount example by separating pure policies from data fetching, and select the right test types: unit, contract, integration, or end-to-end.

## 1. Why Must Tests Mock Collaborators?

An object rarely does everything on its own. It collaborates with repositories, clocks, gateways, event publishers, loggers, or other policies. When writing tests, we can substitute collaborators with **test doubles** to control inputs, outcomes, and failures.

For instance, an order placement use case may need to:

- Read the order;
- Check inventory;
- Fetch tax quotes;
- Authorize payment;
- Persist state;
- Write to the outbox.

Testing the application workflow may require a fake repository, a stub tax policy, a mock payment port, and a fake transaction. These are meaningful dependencies for the use case.

However, if a class tasked with **computing a pure discount** needs to mock an email sender, logger, audit writer, and payment gateway, ask why a calculation needs to know about those systems.

### 1.1. What Are Test Doubles?

A test double is an object that replaces a real collaborator in tests. Common kinds:

| Kind | Purpose | Example |
| --- | --- | --- |
| **Dummy** | Present to fill a parameter, never used | A context unrelated to the branch under test |
| **Stub** | Supplies predefined answers | Reader returning a Gold tier customer |
| **Fake** | Simple implementation with real behavior | In-memory `Map`-backed repository |
| **Spy** | Records how it was called for later inspection | Spy confirming a command called the gateway once |
| **Mock** | Defines interaction expectations and fails if unmet | Payment port must receive exact amount and idempotency key |

Frameworks like Vitest can create mocks/spies, yet **a `vi.fn()` function alone does not declare which technique the test is using**. Its role depends on how we configure and assert behavior.

### 1.2. Why Use Test Doubles?

- Isolate tests from the network, time, databases, and unstable providers;
- Reproduce rare or hard-to-trigger error conditions;
- Verify that a boundary receives the right data;
- Keep tests fast and repeatable;
- Verify that a workflow executes critical actions the right number of times.

### 1.3. When Do Test Doubles Become a Problem?

A test may be over-mocking when:

- It must mock numerous collaborators just to verify a simple calculation or decision;
- It must construct a deep object graph matching the production class's internal structure;
- The test asserts helper call ordering rather than outcomes consumers care about;
- Changing internal implementation breaks tests even though public behavior is unchanged;
- One test must know too many method names, fields, callbacks, and coordination sequences;
- Mocks return large objects, forcing the test to mock repositories nested inside those objects;
- Tests duplicate the same long setup across multiple files.

These are **diagnostic signals**, not quantitative thresholds. A test with six mocks can be completely reasonable; a test with only two mocks can still be overly coupled if they mock internal details.

## 2. What Is the Test Saying About Production Code Structure?

Tests are consumers of the production API. If a test must know every collaborator a class uses, it exposes part of that class's **dependency graph**.

### 2.1. Reading Arrange as a Responsibility Map

Example:

~~~ts
const customerRepo = { findById: vi.fn() };
const historyRepo = { listByCustomer: vi.fn() };
const campaignRepo = { getCurrent: vi.fn() };
const flags = { isEnabled: vi.fn() };
const clock = { now: vi.fn() };
const audit = { record: vi.fn() };
const email = { send: vi.fn() };
const logger = { info: vi.fn() };

const service = new LoyaltyDiscountService(
  customerRepo,
  historyRepo,
  campaignRepo,
  flags,
  clock,
  audit,
  email,
  logger
);
~~~

This setup reveals that the test must know the class requires eight dependencies. The next question is not "how do I shrink eight down to three?" but rather:

- Does the loyalty calculation need email?
- Does a quote calculation query need to record business audits?
- Is the logger part of a contract that tests must verify?
- Is `clock` needed for the policy, or only to look up campaign data?
- Can customer and history be fetched together as one consistent context?
- Which dependencies are genuinely essential to orchestrate the use case?

### 2.2. A Long Constructor Is Evidence, Not a Verdict

A constructor with many dependencies can indicate:

- A class carrying multiple responsibilities;
- A use case legitimately orchestrating multiple ports;
- Overly broad interfaces or a dependency acting as a façade;
- Dependency injection registering too many implementations;
- A complex workflow that needs clearer expression.

There is no rule saying "more than five dependencies is wrong". Examine **which reason to change each dependency represents**, and whether the class coheres around a single use case.

### 2.3. Is Breaking Tests During Refactoring a Problem?

Tests should break when **important behavior changes**. Tests should not break simply because:

- A private helper was extracted into a function;
- Logger call order changed when logging is not a contract;
- A repository was replaced with an equivalent query projection;
- An implementation changed from a class to a pure function;
- Internal structures no longer match an old fixture.

If a test verifies every method call of the implementation, it may lock code structure rather than protect behavior. Still, interaction verification remains essential when interaction itself is critical behavior, such as **never capturing payment twice** or **writing events after commit**.

## 3. Distinguishing Over-Mocking from Purposeful Interaction Verification

| Scenario | Can many mocks be reasonable? | Why |
| --- | --- | --- |
| Application service orchestrating payment, inventory, repository, and outbox | Yes | Side-effect boundaries must be controlled |
| Pure function computing a discount | Usually no | Inputs can be passed directly without collaborators |
| Adapter translating requests to an SDK | Possibly | Must verify mapping and boundary errors |
| Domain entity protecting invariants | Usually no | Use real objects and assert state/result |
| Saga coordinating multiple remote services | Yes | Must verify ordering, retries, compensation, and state |
| Getter computing a value from fields | Should not need mocks | Many mocks suggest logic was placed in the wrong object |
| Controller test verifying HTTP response | Possibly | Application handler can be stubbed to isolate the boundary |
| Integration test for repository + database | Usually do not mock the repository being tested | Needs real database/test container or equivalent adapter |

### 3.1. When Is Interaction a Contract?

Payment example:

~~~ts
expect(payment.authorize).toHaveBeenCalledTimes(1);
expect(payment.authorize).toHaveBeenCalledWith({
  orderId: "order-1",
  amount: { amountMinor: 150_000, currency: "VND" },
  idempotencyKey: "request-1",
});
~~~

This can be a vital check: the application must send the exact amount and idempotency key, and must not authorize repeatedly during one processing attempt.

Conversely:

~~~ts
expect(logger.info).toHaveBeenCalledBefore(audit.record);
expect(formatter.normalize).toHaveBeenCalledTimes(1);
expect(internalMapper.mapLine).toHaveBeenCalledWith(expect.anything());
~~~

These assertions have value only if call order or call count is part of the contract. Otherwise, they couple tests to implementation choices consumers do not care about.

### 3.2. State-Based Tests vs. Interaction-Based Tests

- **State/result-based tests:** verify the final state or return value.
- **Interaction-based tests:** verify that a collaborator was called with specific data, counts, or order.

The two approaches are not mutually exclusive. Favor state/result assertions for domain logic; use interaction assertions when side effects or protocols between boundaries need protection.

## 4. Before Refactoring: LoyaltyDiscountService Doing Too Much

Suppose a loyalty program has the following rules:

- Customer is in the `gold` tier;
- Has at least 5 completed orders;
- Campaign is within its active time window;
- Minimum subtotal of 100,000 VND;
- Discount is 5% of subtotal, rounded down to VND;
- Maximum discount is 20,000 VND.

These are illustrative rules, not the policy of any specific commercial system.

### 4.1. Multiple Collaborators Mixed Inside One Service

~~~ts
// loyalty-before.ts
export type Customer = Readonly<{
  id: string;
  tier: "basic" | "silver" | "gold";
}>;

export type Campaign = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
  minimumSubtotalVnd: number;
  discountBasisPoints: number;
  maximumDiscountVnd: number;
}>;

export interface CustomerRepository {
  findById(id: string): Promise<Customer | undefined>;
}

export interface PurchaseHistoryRepository {
  completedOrderCount(customerId: string): Promise<number>;
}

export interface CampaignRepository {
  currentCampaign(): Promise<Campaign | undefined>;
}

export interface FeatureFlags {
  enabled(name: string): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}

export interface AuditWriter {
  record(entry: {
    customerId: string;
    discountVnd: number;
  }): Promise<void>;
}

export interface EmailSender {
  send(message: {
    customerId: string;
    discountVnd: number;
  }): Promise<void>;
}

export interface AppLogger {
  info(message: string): void;
}

export class LoyaltyDiscountService {
  constructor(
    private readonly customers: CustomerRepository,
    private readonly history: PurchaseHistoryRepository,
    private readonly campaigns: CampaignRepository,
    private readonly flags: FeatureFlags,
    private readonly clock: Clock,
    private readonly audit: AuditWriter,
    private readonly email: EmailSender,
    private readonly logger: AppLogger
  ) {}

  async calculate(
    customerId: string,
    subtotalVnd: number
  ): Promise<number> {
    const enabled = await this.flags.enabled("loyalty-discount");
    if (!enabled) return 0;

    const customer = await this.customers.findById(customerId);
    if (!customer || customer.tier !== "gold") return 0;

    const completedOrders =
      await this.history.completedOrderCount(customerId);
    if (completedOrders < 5) return 0;

    const campaign = await this.campaigns.currentCampaign();
    if (!campaign) return 0;

    const now = this.clock.nowMs();
    if (now < campaign.startsAtMs || now >= campaign.endsAtMs) {
      return 0;
    }
    if (subtotalVnd < campaign.minimumSubtotalVnd) return 0;

    const calculated = Math.floor(
      subtotalVnd * campaign.discountBasisPoints / 10_000
    );
    const discountVnd = Math.min(
      calculated,
      campaign.maximumDiscountVnd
    );

    await this.audit.record({ customerId, discountVnd });
    this.logger.info("Loyalty discount calculated");
    await this.email.send({ customerId, discountVnd });

    return discountVnd;
  }
}
~~~

This class simultaneously:

- Fetches customer and purchase history;
- Fetches campaign and feature flag;
- Reads the clock;
- Performs the discount calculation;
- Writes audit entries;
- Writes logs;
- Sends emails.

The name `calculate` leads callers to think it is a calculation, yet the method also sends email and writes audit records. Tests must mock eight dependencies even though the **discount rule** needs only a context and a point in time.

### 4.2. Old Test Needing Many Mocks

~~~ts
// loyalty-before.test.ts
import { expect, it, vi } from "vitest";
import {
  LoyaltyDiscountService,
  type CustomerRepository,
  type PurchaseHistoryRepository,
  type CampaignRepository,
  type FeatureFlags,
  type Clock,
  type AuditWriter,
  type EmailSender,
  type AppLogger,
} from "./loyalty-before";

it("calculates discount and calls auxiliary collaborators", async () => {
  const customers: CustomerRepository = {
    findById: vi.fn(async () => ({
      id: "customer-1",
      tier: "gold" as const,
    })),
  };
  const history: PurchaseHistoryRepository = {
    completedOrderCount: vi.fn(async () => 8),
  };
  const campaigns: CampaignRepository = {
    currentCampaign: vi.fn(async () => ({
      startsAtMs: 1_000,
      endsAtMs: 5_000,
      minimumSubtotalVnd: 100_000,
      discountBasisPoints: 500,
      maximumDiscountVnd: 20_000,
    })),
  };
  const flags: FeatureFlags = {
    enabled: vi.fn(async () => true),
  };
  const clock: Clock = { nowMs: () => 2_000 };
  const audit: AuditWriter = {
    record: vi.fn(async () => {}),
  };
  const email: EmailSender = {
    send: vi.fn(async () => {}),
  };
  const logger: AppLogger = { info: vi.fn() };

  const service = new LoyaltyDiscountService(
    customers,
    history,
    campaigns,
    flags,
    clock,
    audit,
    email,
    logger
  );

  await expect(service.calculate("customer-1", 200_000))
    .resolves.toBe(10_000);

  expect(audit.record).toHaveBeenCalledWith({
    customerId: "customer-1",
    discountVnd: 10_000,
  });
  expect(email.send).toHaveBeenCalledOnce();
  expect(logger.info).toHaveBeenCalledOnce();
});
~~~

This test checks one return value and three side effects. If the goal is simply verifying the **formula**, setting up eight collaborators is excessive. If the use case genuinely has to send email and audit within the same workflow, interaction tests can make sense; still, the name `calculate` and the class's responsibilities obscure intent.

### 4.3. What Might the Test Be Protecting Wrongly?

If the test fails when the logger changes its message while the discount remains right, the test is likely coupled to an unimportant detail. If the test fails to catch sending email twice or missing an audit entry, it may be missing assertions for an important side effect.

Split the questions:

- Does the rule compute the right amount?
- Does the use case fetch the right facts and timestamp?
- Does the apply-discount command record the right state?
- Is the notification sent post-commit according to policy?

Do not force a single test to prove all of these at once.

## 5. Diagnosis: Which Collaborator Belongs to Which Responsibility?

Classify dependencies by role:

| Collaborator | Role | Belongs in pure calculation? |
| --- | --- | --- |
| Customer repository | Fetch tier/identity | No; only supplies data |
| Purchase history reader | Fetch completed order count | No; only supplies data |
| Campaign reader | Fetch rules and validity window | No; only supplies data |
| Feature flag reader | Decide whether feature is enabled | No; policy/use case handles this |
| Clock | Supply point in time | No; pass timestamp explicitly |
| Audit writer | Record trail | No; side effect |
| Email sender | Send notification | No; side effect |
| Logger | Telemetry | No; technical concern |

The discount calculation needs:

- Customer tier;
- Completed order count;
- Subtotal;
- Campaign snapshot;
- Evaluation timestamp.

It **does not need to know** how repositories read data, how emails are sent, or how audit and logging work.

### 5.1. Separate Input Data from Data Fetching

A pure policy can accept a single object:

~~~ts
type LoyaltyDiscountInput = Readonly<{
  tier: "basic" | "silver" | "gold";
  completedOrderCount: number;
  subtotalVnd: number;
  asOfMs: number;
  campaign: Campaign;
}>;
~~~

This object is a **snapshot of facts** already fetched and validated. The policy does not access repositories or clocks. This makes formula tests simple and deterministic.

### 5.2. Side Effects Belong in Another Use Case

If applying a discount actually mutates an order, that is a named command that can emit an event. Sending email should usually be a separate handler listening to the event after the transaction commits. Auditing can live in the command/workflow per policy. Do not bury those side effects inside a method named `calculate`.

### 5.3. Feature Flags May Belong at the Application Boundary

A feature flag is not necessarily a domain rule. A use case can check the flag before invoking the policy, or the policy can receive an already-resolved capability/decision. Avoid letting pure policies call remote flag services directly.

## 6. After Refactoring: Separating Pure Policy and Query Use Case

We keep discount calculation logic in a pure function, while a query use case loads facts into a context and calls the policy. Data reading is expressed by one meaningful port: **reading sufficient context for the loyalty decision**.

### 6.1. Data Types and Policy

~~~ts
// loyalty-policy.ts
export type LoyaltyTier = "basic" | "silver" | "gold";

export type LoyaltyCampaign = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
  minimumSubtotalVnd: number;
  discountBasisPoints: number;
  maximumDiscountVnd: number;
}>;

export type LoyaltyDiscountInput = Readonly<{
  tier: LoyaltyTier;
  completedOrderCount: number;
  subtotalVnd: number;
  asOfMs: number;
  campaign: LoyaltyCampaign;
}>;

export type LoyaltyDiscountDecision = Readonly<{
  eligible: boolean;
  discountVnd: number;
  reason:
    | "eligible"
    | "wrong-tier"
    | "insufficient-history"
    | "campaign-not-active"
    | "below-minimum";
}>;

function assertNonNegativeSafeInteger(
  value: number,
  label: string
): void {
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("Invalid " + label);
  }
}

export function calculateLoyaltyDiscount(
  input: LoyaltyDiscountInput
): LoyaltyDiscountDecision {
  assertNonNegativeSafeInteger(input.completedOrderCount, "completedOrderCount");
  assertNonNegativeSafeInteger(input.subtotalVnd, "subtotalVnd");
  if (!Number.isFinite(input.asOfMs)) {
    throw new Error("Invalid asOfMs");
  }
  assertNonNegativeSafeInteger(
    input.campaign.minimumSubtotalVnd,
    "minimumSubtotalVnd"
  );
  assertNonNegativeSafeInteger(
    input.campaign.maximumDiscountVnd,
    "maximumDiscountVnd"
  );
  if (
    !Number.isSafeInteger(input.campaign.discountBasisPoints) ||
    input.campaign.discountBasisPoints < 0 ||
    input.campaign.discountBasisPoints > 10_000
  ) {
    throw new Error("Invalid discountBasisPoints");
  }
  if (
    !Number.isFinite(input.campaign.startsAtMs) ||
    !Number.isFinite(input.campaign.endsAtMs) ||
    input.campaign.endsAtMs <= input.campaign.startsAtMs
  ) {
    throw new Error("Invalid campaign interval");
  }

  if (input.tier !== "gold") {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "wrong-tier",
    };
  }
  if (input.completedOrderCount < 5) {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "insufficient-history",
    };
  }
  if (
    input.asOfMs < input.campaign.startsAtMs ||
    input.asOfMs >= input.campaign.endsAtMs
  ) {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "campaign-not-active",
    };
  }
  if (input.subtotalVnd < input.campaign.minimumSubtotalVnd) {
    return {
      eligible: false,
      discountVnd: 0,
      reason: "below-minimum",
    };
  }

  const calculated = Math.floor(
    input.subtotalVnd *
    input.campaign.discountBasisPoints / 10_000
  );
  const discountVnd = Math.min(
    calculated,
    input.campaign.maximumDiscountVnd
  );

  return {
    eligible: true,
    discountVnd,
    reason: "eligible",
  };
}
~~~

This function has no collaborators. Given the same input, it returns the same output; the evaluation time is passed explicitly. It does not read a database, send emails, or write logs.

In systems with very large monetary limits, additionally check safe overflow for the multiplication `subtotalVnd * discountBasisPoints`; `bigint` or a decimal money type can be used. The example uses small VND amounts and safe integers to focus on responsibility structure.

### 6.2. Context Reader Port

~~~ts
// loyalty-context-reader.ts
import {
  type LoyaltyDiscountInput,
} from "./loyalty-policy";

export interface LoyaltyContextReader {
  load(
    customerId: string,
    subtotalVnd: number
  ): Promise<Omit<LoyaltyDiscountInput, "asOfMs"> | undefined>;
}
~~~

This port is not a façade invented just to hide eight mocks. It has **one concrete read contract**: load a snapshot of data sufficient for the loyalty decision. Its implementation may use a joined query, projection, or read model. If inside it merely calls eight services and merges their results, the real dependencies still exist and must be evaluated rather than pretending they disappeared.

### 6.3. Query Use Case

~~~ts
// get-loyalty-quote.ts
import {
  calculateLoyaltyDiscount,
  type LoyaltyDiscountDecision,
} from "./loyalty-policy";
import {
  type LoyaltyContextReader,
} from "./loyalty-context-reader";

export type LoyaltyQuoteResult =
  | { kind: "customer_not_found" }
  | {
      kind: "quote";
      decision: LoyaltyDiscountDecision;
    };

export class GetLoyaltyQuote {
  constructor(
    private readonly contexts: LoyaltyContextReader
  ) {}

  async execute(
    customerId: string,
    subtotalVnd: number,
    asOfMs: number
  ): Promise<LoyaltyQuoteResult> {
    const context = await this.contexts.load(
      customerId,
      subtotalVnd
    );
    if (!context) return { kind: "customer_not_found" };

    return {
      kind: "quote",
      decision: calculateLoyaltyDiscount({
        ...context,
        asOfMs,
      }),
    };
  }
}
~~~

The query use case has one meaningful collaborator and invokes the pure policy. It does not send emails, write audits, or mutate orders. If auditing **quote reads** is required by security policy, an intentional audit boundary can be added; do not bake email/logger into the policy by default.

### 6.4. Who Performs Side Effects When Applied?

A command like `ApplyLoyaltyDiscount` can:

1. Check that the order is still in an applicable state;
2. Fetch the appropriate quote/version;
3. Persist the discount onto the order;
4. Record the `LoyaltyDiscountApplied` event within the same transaction/outbox;
5. Return the command result.

A notification handler receives the event after commit and sends the email according to retry/idempotency policy. Audits are recorded according to security/business rules. **Do not push those side effects back into the calculation function** just to reduce class count.

## 7. Testing After Refactoring: Mocking at the Right Boundary

After separating, we have three distinct test groups:

1. Pure policy tests: **no mocks needed**.
2. Query use case tests: one reader stub/fake.
3. Command/notification tests if present: mock only the side-effect ports owned by that workflow.

The **Vitest** snippets below are illustrative examples and have not been executed on this codebase. When applying them, use the project's exact library versions, implementations, and fixtures.

### 7.1. Unit Testing the Policy Without Mocks

~~~ts
// loyalty-policy.test.ts
import { describe, expect, it } from "vitest";
import {
  calculateLoyaltyDiscount,
  type LoyaltyDiscountInput,
} from "./loyalty-policy";

const campaign = {
  startsAtMs: 1_000,
  endsAtMs: 5_000,
  minimumSubtotalVnd: 100_000,
  discountBasisPoints: 500,
  maximumDiscountVnd: 20_000,
};

function input(
  overrides: Partial<LoyaltyDiscountInput> = {}
): LoyaltyDiscountInput {
  return {
    tier: "gold",
    completedOrderCount: 8,
    subtotalVnd: 200_000,
    asOfMs: 2_000,
    campaign,
    ...overrides,
  };
}

describe("calculateLoyaltyDiscount", () => {
  it("calculates 5% when Gold customer is eligible", () => {
    expect(calculateLoyaltyDiscount(input())).toEqual({
      eligible: true,
      discountVnd: 10_000,
      reason: "eligible",
    });
  });

  it("caps at maximum discount", () => {
    expect(calculateLoyaltyDiscount(
      input({ subtotalVnd: 1_000_000 })
    ).discountVnd).toBe(20_000);
  });

  it("rejects non-Gold customer", () => {
    expect(calculateLoyaltyDiscount(
      input({ tier: "silver" })
    )).toMatchObject({
      eligible: false,
      discountVnd: 0,
      reason: "wrong-tier",
    });
  });

  it("rejects insufficient purchase history", () => {
    expect(calculateLoyaltyDiscount(
      input({ completedOrderCount: 4 })
    ).reason).toBe("insufficient-history");
  });

  it("does not apply before campaign window", () => {
    expect(calculateLoyaltyDiscount(
      input({ asOfMs: 999 })
    ).reason).toBe("campaign-not-active");
  });

  it("does not apply at campaign end timestamp", () => {
    expect(calculateLoyaltyDiscount(
      input({ asOfMs: 5_000 })
    ).reason).toBe("campaign-not-active");
  });

  it("checks minimum subtotal threshold", () => {
    expect(calculateLoyaltyDiscount(
      input({ subtotalVnd: 99_999 })
    ).reason).toBe("below-minimum");
  });

  it("rejects basis points outside valid range", () => {
    expect(() => calculateLoyaltyDiscount(input({
      campaign: { ...campaign, discountBasisPoints: 10_001 },
    }))).toThrow("Invalid discountBasisPoints");
  });
});
~~~

Policy tests do not need to mock customer repository, email, logger, or audit. They simply verify **rules** via inputs and outputs.

### 7.2. Testing Query Use Case with One Reader Stub

~~~ts
// get-loyalty-quote.test.ts
import { expect, it, vi } from "vitest";
import {
  GetLoyaltyQuote,
} from "./get-loyalty-quote";
import {
  type LoyaltyContextReader,
} from "./loyalty-context-reader";

it("reads context and returns quote at the provided timestamp", async () => {
  const load = vi.fn(async () => ({
    tier: "gold" as const,
    completedOrderCount: 8,
    subtotalVnd: 200_000,
    campaign: {
      startsAtMs: 1_000,
      endsAtMs: 5_000,
      minimumSubtotalVnd: 100_000,
      discountBasisPoints: 500,
      maximumDiscountVnd: 20_000,
    },
  }));
  const reader: LoyaltyContextReader = { load };
  const query = new GetLoyaltyQuote(reader);

  await expect(query.execute("customer-1", 200_000, 2_000))
    .resolves.toEqual({
      kind: "quote",
      decision: {
        eligible: true,
        discountVnd: 10_000,
        reason: "eligible",
      },
    });

  expect(load).toHaveBeenCalledWith("customer-1", 200_000);
  expect(load).toHaveBeenCalledOnce();
});
~~~

This test does not need to mock the internals of how the reader queries the database. A separate contract test for the reader protects mapping and snapshots. One mock suffices here because the query use case has only one boundary.

### 7.3. Testing Not Found

~~~ts
import { expect, it } from "vitest";
import {
  GetLoyaltyQuote,
} from "./get-loyalty-quote";
import {
  type LoyaltyContextReader,
} from "./loyalty-context-reader";

it("returns not found when loyalty context is missing", async () => {
  const reader: LoyaltyContextReader = {
    async load() { return undefined; },
  };
  const query = new GetLoyaltyQuote(reader);

  await expect(query.execute("missing", 200_000, 2_000))
    .resolves.toEqual({ kind: "customer_not_found" });
});
~~~

### 7.4. Contract Tests for the Real Reader

A `LoyaltyContextReader` implementation must guarantee:

- Missing customers are represented properly;
- Tier and completed order count come from authoritative sources;
- Campaign snapshot has consistent start/end/version;
- Subtotal units are not altered;
- Data belongs to the right customer/tenant;
- Querying does not consume campaigns or mutate order state;
- A single `load` produces a consistent context per contract.

Contract tests should run against the real repository/adapter implementation or an appropriate test database. If the context is built from multiple tables that can change concurrently, define transaction/isolation or versioning semantics.

## 8. Which Test Doubles Fit Each Layer?

| Layer under test | Suggested test double | Reason |
| --- | --- | --- |
| Pure policy/function | No doubles | Pass real inputs, assert outputs |
| Domain entity/value object | Real objects | Protect real invariants |
| Query handler | Stub or fake reader | Control returned projection |
| Application command | Mock payment/outbox when interaction is contract; fake repository if state needed | Verify workflow and side effects |
| Repository adapter | Test database container/fake storage depending on contract | Must verify mapping and transactions |
| SDK adapter | Mock SDK client or provider sandbox | Verify mapping, errors, and retries |
| HTTP controller | Stub use case | Focus on status codes, schemas, and authorization |
| End-to-end | Real integrated system to required extent | Verify wiring and cross-boundary behavior |

### 8.1. Fakes Can Be Better Than Mocks for Stateful Behavior

If you need to check order state across multiple commands, a `Map`-based fake repository can be clearer than mocking dozens of `find`, `save`, and `updateStatus` calls. Fakes hold state and let tests inspect the final outcome.

However, fakes must uphold key contract semantics. A fake that does not simulate transactions, concurrency, or unique constraints cannot replace database integration tests for those properties.

### 8.2. Stubs for Data, Mocks for Critical Side Effects

A practical rule of thumb:

- Use a **stub** when you only need to supply data so the test enters a branch;
- Use a **mock/spy** when call counts, payloads, or interaction ordering are contracts;
- Use a **fake** when mutable state across multiple steps is needed;
- Use the **real implementation** when that implementation itself is what needs verification.

There is no need to verify every `get`, `map`, `format`, and `log` call.

## 9. When Many Mocks Are Entirely Justified

An application service can be a true **orchestrator**. For example, a `PlaceOrder` command orchestrates:

- Payment authorization;
- Inventory reservation;
- Order repository;
- Outbox;
- Idempotency store.

Its tests may need five doubles to verify:

1. No authorization occurs if inventory cannot be reserved per workflow;
2. Exact amount and idempotency key are sent;
3. State and outbox are saved within a transaction;
4. Compensation runs when a later step fails;
5. Retries do not create duplicate side effects.

These interactions belong to the use case itself. Reducing mocks by inventing an `EverythingGateway` wrapping all five dependencies and mocking one gateway **does not simplify the architecture**.

### 9.1. Do Not Bundle Dependencies Just to Make Tests Look Shorter

~~~ts
interface EverythingGateway {
  loadCustomer(id: string): Promise<Customer>;
  getHistory(id: string): Promise<number>;
  getCampaign(): Promise<Campaign>;
  isEnabled(flag: string): Promise<boolean>;
  recordAudit(entry: unknown): Promise<void>;
  sendEmail(message: unknown): Promise<void>;
  log(message: string): void;
}
~~~

If this interface merely wraps seven distinct collaborators, it is a **dependency-hiding façade**, not a cohesive abstraction. Tests drop from seven mocks to one, yet still have to configure every method and suffer the same reasons to change.

A façade has value when it offers **one meaningful capability** or a read projection with clear consistency semantics. Never create a façade merely to lower the count in a constructor or test.

### 9.2. Saga Tests Must Verify Interactions

In distributed workflows, ordering and compensation can be contracts. For example:

~~~text
reserve inventory
  → authorize payment
  → persist confirmation + outbox

If authorize declines:
  → release inventory

If persist fails after authorize:
  → keep operation pending for reconciliation or void authorization
~~~

A saga test must verify those branches and may require multiple mocks. The issue is never raw count, but whether **dependencies reflect real boundaries and tests verify meaningful behavior**.

## 10. Signs of Over-Mocking Inside Test Bodies

### 10.1. Tests Must Mock Deep Object Graphs

~~~ts
const order = {
  customer: {
    profile: {
      membership: {
        tier: "gold",
        campaign: {
          policy: {
            discountRate: 0.05,
          },
        },
      },
    },
  },
};
~~~

If a test has to build a deep object graph just to call `service.calculate(order)`, the class may depend on **internal structures of multiple objects** instead of a small contract. A meaningful projection or value object may be needed.

### 10.2. Mocks Returning Mocks

A mock customer returns a mock profile; profile returns a mock campaign; campaign returns a mock policy. The test has to control every nested level. This usually indicates the API lacks a clean boundary for the data the use case needs.

### 10.3. Assertions on Private Helpers

Tests verify `calculateBase`, `normalizeTier`, `loadCampaignInternal`, or private methods through spies. If a helper changes while output remains right, tests should not fail just because the helper was removed.

Test through the module's public API, unless a pure function is exported as an independent meaningful contract.

### 10.4. Tests Asserting Only Implementation Ordering

~~~ts
expect(customerRepo.findById).toHaveBeenCalledBefore(historyRepo.get);
expect(historyRepo.get).toHaveBeenCalledBefore(campaignRepo.get);
expect(logger.info).toHaveBeenCalledBefore(audit.record);
~~~

Ordering can matter when protecting consistency, security, or preventing side effects prior to validation. When it is merely the current code order, however, the test becomes very brittle.

### 10.5. Setup Longer Than the Behavior Under Test

If a test has 70 lines of setup and a single assertion `expect(result.discount).toBe(10000)`, it may be testing at the wrong layer. Move the calculation into a pure policy and test the use case separately.

### 10.6. Overly Clever Reusable Test Helpers

A test factory taking 20 optional arguments, building multiple mocks, and branching on test names can be harder to read than explicit fixtures. Use builders when they reduce repetition while still letting the test state **key conditions** clearly.

## 11. Other Causes Behind Tests Needing Many Mocks

Production code having too many responsibilities is not always the cause. A test may be picking the wrong layer or missing fixtures.

| Cause | Symptom | How to investigate |
| --- | --- | --- |
| Unit-testing an integration workflow | Mocking every external boundary | Consider adding integration tests instead of deep mocks |
| API missing projections | Building huge object graphs | Create tailored read models/DTOs |
| Missing test data builders | Repeating long setup | Create simple builders with clear defaults |
| Test asserting private details | Mocking internal helpers | Verify public outputs/contracts |
| Hard-to-construct collaborators | Mocking complex classes | Inspect collaborator constructors and ownership |
| Hard-to-control external SDKs | Deep-mocking SDK types | Create small adapter ports and test mapping separately |
| Complex dependency injection | Tests building large containers | Build dedicated composition roots for integration tests |
| Code with many time branches | Mocking `Date`/global timers | Inject `Clock` or pass timestamps |
| Logic living inside controllers | Tests mocking repos, gateways, formatters | Extract application/domain logic by responsibility |
| Truly complex orchestration use case | Many meaningful ports | Keep orchestration and test critical boundaries |

## 12. Refactoring the Right Root Cause

| Confirmed cause | Technique to consider | What to preserve |
| --- | --- | --- |
| Pure calculation logic inside multi-dependency class | **Extract Function / Extract Method** | Test formulas via inputs/outputs |
| Domain rules placed in application service | **Move Method** into domain policy/value object | Invariants and ownership |
| Class coordinates both queries and side effects | **Separate Query from Modifier / CQS** | Queries do not mutate domain; commands have clear names |
| Callers must mock deep object graphs | **Introduce Parameter Object / Projection** | Snapshots with clear semantics and versions |
| Constructor mixes dependencies from multiple responsibilities | **Extract Class / Split Service** | Boundaries aligned with reasons to change |
| Tests mock many SDK types | **Introduce Port + Adapter** | Keep SDK types from leaking to consumers |
| Tests need state across multiple steps | **Use Fake / In-memory implementation** | Fakes must respect tested contracts |
| Orchestrator coordinates multiple external systems | **Keep application workflow, test critical interactions** | Idempotency, compensation, ordering |
| Tests repeat long setups | **Test Data Builder** | Simple builders without hiding key facts |
| Over-mocking internal details | **Test via public behavior/contracts** | Do not lose assertions on real side effects |

### 12.1. Do Not Refactor Merely to Reduce Mock Counts

If a use case genuinely must call three independent providers, splitting it into three classes behind one façade does not remove coupling. Keep orchestration if that is its responsibility, while clarifying ports and testing the right contracts.

### 12.2. Do Not Move All Logic into Domain Objects

Email, databases, SDKs, and HTTP do not belong on every entity. Move Method is appropriate only when behavior ties to an object's data/invariants. Pure policies can be standalone functions/modules; application services orchestrate; adapters perform I/O.

### 12.3. Do Not Mock Domain Objects

To verify `Order` invariants, construct a real `Order` and call its real methods. Mocking domain entities risks verifying behavior defined by mocks rather than real domain behavior.

## 13. Measuring Coupling and Test Maintainability

There is no universal mock-count threshold across codebases. You can track several signals:

| Evidence/Metric | What to observe | Limitations |
| --- | --- | --- |
| **Number of mocked collaborators per test** | Must the test simulate many boundaries? | Many mocks can be reasonable for an orchestrator |
| **Constructor dependency count** | Does the class have multiple reasons to change? | No hard threshold |
| **Depth of constructed object graph** | Do consumers depend on internal structure? | Domain graphs may still require real fixtures |
| **Ratio of interaction assertions** | Is the test verifying behavior or implementation? | Interactions can be critical contracts |
| **Tests broken by private refactors** | Are tests coupled to internal details? | Public contract refactors should update tests |
| **Arrange length vs. Act/Assert** | Does setup overshadow behavior? | Integration tests require provisioning resources |
| **Number of test helpers/builders** | Excessive fixture repetition or test abstraction? | Good helpers improve readability |
| **Share of tests using real implementations** | Sufficient contract/integration coverage? | No need to replace every mock with a real DB |
| **Collaborators used solely for logging/formatting** | Is the class carrying technical concerns? | Logger can be a valid dependency |
| **Number of reasons for class change** | Does constructor reflect multiple owners? | Orchestrators coordinate multiple boundaries |
| **Mutation score/defect detection** | Do tests catch critical logic bugs? | Does not replace semantic review |
| **Time to update tests after refactoring** | Are tests resilient to internal changes? | Check whether the change touched public contracts |

### 13.1. Use Test Failures as Evidence

When an internal refactor breaks 30 tests, classify every failure:

- Public behavior actually changed;
- Mock expectations relied on private ordering;
- Fixtures became stale;
- Contract types changed;
- Integration wiring broke;
- Tests used fakes that drifted from real implementations.

Do not delete assertions en masse to make CI green. Preserve assertions protecting business behavior, side effects, and boundaries.

### 13.2. Observe Change History

If every discount rule change forces updates to:

- Policy implementation;
- Six mock setups;
- Three test helpers;
- Email tests;
- Logger tests;

check which tests belong to calculation logic and which genuinely protect notification/auditing. Tests should align with responsibilities so policy changes do not break unrelated tests.

## 14. Diagnostic Workflow from Tests to Production Design

~~~mermaid
flowchart TD
    A["Test needs many mocks or long setup"] --> B["List each collaborator and assertion"]
    B --> C["Classify: data, logic, I/O, telemetry, side effect"]
    C --> D{"Do collaborators belong to the same use case?"}
    D -- "Yes" --> E["Check whether interaction is a contract"]
    E --> F{"Is the test verifying behavior or implementation?"}
    F -- "Behavior" --> G["Keep appropriate mocks/fakes"]
    F -- "Implementation" --> H["Switch to public behavior/contract tests"]
    D -- "No" --> I["Split policy, query, command, or adapter"]
    I --> J["Write unit tests for pure logic"]
    J --> K["Write workflow/contract/integration tests for boundaries"]
    G --> L["Observe test resilience during refactoring"]
    H --> L
    K --> L
~~~

### Step 1 — Read the Test First, Do Not Rush to Edit the Class

Inspect Arrange, Act, Assert. Note which mocks supply data, which verify side effects, and which were constructed solely because the implementation calls them.

### Step 2 — Trace Back to Production Responsibilities

Inspect public methods, constructors, call graphs, and callers. Identify which dependencies are input data, which perform I/O, and which own policies.

### Step 3 — Separate Essential Collaborators from Internal Details

A payment gateway in a payment workflow may be essential. A logger inside a discount formula is usually unnecessary. A fact-reading repository may belong in a query use case, not a pure calculation.

### Step 4 — Choose the Right Test Layer

- Pure logic: mock-free unit tests;
- Port consumers: targeted stubs/fakes/mocks;
- Adapters: contract/integration tests;
- Wiring and cross-boundary workflows: integration or end-to-end tests.

### Step 5 — Refactor by Ownership

Separate pure policies from I/O; move invariants into domain objects; separate queries/commands; introduce small DTOs/projections; preserve orchestrators where genuinely responsible.

### Step 6 — Rewrite Tests Around Behavior

Test outcomes, state transitions, errors, critical side effects, and idempotency. Do not assert logger/helper/private calls unless they are contracts.

### Step 7 — Verify Test Doubles Stay Honest

Fakes must uphold required semantics; mocks must reflect ports; contract tests must run against real implementations. Never treat green unit tests as proof of transaction or concurrency correctness.

## 15. Common Pitfalls When Reducing Mocks

### 15.1. Bundling All Dependencies into One Context Object

~~~ts
type Dependencies = {
  customerRepo: CustomerRepository;
  historyRepo: PurchaseHistoryRepository;
  campaignRepo: CampaignRepository;
  flags: FeatureFlags;
  clock: Clock;
  audit: AuditWriter;
  email: EmailSender;
  logger: AppLogger;
};
~~~

The constructor now accepts a single `dependencies` parameter, yet the class still depends on eight collaborators. **Parameter count dropped; coupling did not.** A parameter object makes sense when it represents a concept or snapshot; do not use it to conceal a dependency graph.

### 15.2. Creating a Façade Just to Mock One Object

A `LoyaltyFacade` that only forwards to eight services makes tests shorter while adding an orchestration layer with no ownership of its own. If a façade builds a consistent projection or offers a meaningful capability, it adds value. If it merely wraps dependencies, it is a Middle Man.

### 15.3. Mocking Everything Including Value Objects

Mocking `Money`, `OrderId`, `LoyaltyDecision`, or domain entities makes tests hard to read and skips invariants. Use real value objects, real constructors, and small data.

### 15.4. Replacing Mocks with a Real Database for Every Unit Test

This is an overcorrection in the opposite direction. If a pure discount formula can be tested with inputs and outputs, booting a database only slows tests and complicates diagnosis. Use a real database only when verifying mapping, transactions, queries, or consistency.

### 15.5. Deleting Critical Interaction Assertions

If a payment test drops assertions on `authorize` call count, duplicate charges can slip through. If an outbox test drops assertions that events are recorded in the same transaction, workflow guarantees are lost. Drop implementation-only assertions, never contract assertions.

### 15.6. Using Mock Implementations Instead of Contract Tests

Mocking `OrderRepository` to return expected data does not prove the SQL adapter maps enums or transactions properly. Adapters require contract/integration tests.

### 15.7. Pure-Looking Functions Still Reading Global State

~~~ts
function calculateDiscount(subtotalVnd: number): number {
  return subtotalVnd * globalCampaign.discountRate;
}
~~~

The function looks pure yet depends on global mutable state. Tests must mock or mutate `globalCampaign`. Pass the campaign snapshot as input so the function is genuinely deterministic.

### 15.8. Test Builders Hiding Critical Facts

~~~ts
const customer = customerBuilder().eligible().build();
~~~

The test fails to explain why the customer is eligible. Builders can help, yet should expose explicit APIs:

~~~ts
const customer = customerBuilder()
  .withTier("gold")
  .withCompletedOrders(8)
  .build();
~~~

Conditions determining the outcome must be visible in the test.

### 15.9. Creating a Policy Class Just to Avoid a Function

If a policy has no state, no lifecycle, and is merely a pure computation, a function/module may be simpler. There is no need for `LoyaltyPolicyFactory`, `ILoyaltyPolicyProvider`, and DI registration if no substitution is required.

## 16. When Should You Keep Many Collaborators and Many Mocks?

Keep them when:

- The class is truly an application orchestrator for a use case;
- Collaborators are independent boundaries with side effects requiring control;
- Tests verify ordering, idempotency, compensation, or transaction behavior;
- Further splitting would create forwarding layers with no real responsibility;
- The workflow contract must protect how external systems coordinate.

For instance, `RefundOrder` may require:

1. Order repository to inspect status;
2. Payment port to refund;
3. Inventory policy to handle returned stock;
4. Transaction/outbox to persist state and events.

Tests for this command may require four doubles. That is not over-mocking if each dependency represents a meaningful boundary and tests verify important outcomes/interactions.

### 16.1. Signs an Orchestrator Is Becoming a God Object

Even an orchestrator warrants review if:

- It computes all domain rules itself;
- It knows schema/provider-specific details;
- It handles too many unrelated use cases;
- Changes in tax, payment, receipts, and email all modify the same class;
- Its constructor keeps growing with dependencies from unrelated workflows;
- Testing one branch requires assembling the entire system.

Extract policies or sub-workflows when ownership is clear; never split solely because of mock count.

## 17. Combining Test Levels

| Level | What must be proven | Doubles typically used |
| --- | --- | --- |
| Policy unit | Formulas, invariants, edge cases | No mocks needed |
| Entity unit | State transitions and invariants | Real objects |
| Application unit | Orchestration via ports | Stubs/mocks/fakes |
| Contract test | Implementations uphold contracts | Contract suite run on adapters |
| Integration | Database, transactions, outbox, SDK mapping | Some fake services or test containers |
| End-to-end | Behavior from API/UI through the system | Fewer mocks at key boundaries |

Not every project needs all six levels. Select based on risk and cost. Never **try to prove transactions in a unit test using a fake transaction that merely invokes a callback**; fakes do not simulate rollback.

### 17.1. Test Pyramid and Feedback

Pure unit tests are typically fast and numerous; integration tests are fewer yet verify real boundaries; end-to-end tests are fewer still due to runtime cost and environment sensitivity. Specific proportions depend on the system.

An all-mock suite may be fast yet miss wrong DB mappings. An all-E2E suite may cover flows yet be slow and hard to diagnose. Balance so **logic is tested simply at the unit level, and boundaries are tested at contract/integration levels**.

### 17.2. Consumer-Driven Contract Tests

If multiple implementations of `LoyaltyContextReader` must return the same context:

- Accurate customer tier;
- Accurate completed order count;
- Consistent campaign interval/version;
- Unaltered subtotal units;
- Accurate customer/tenant scope;
- No command side effects.

Run the same contract suite against every implementation. A mock cannot prove any of these.

## 18. Practice Scenarios

### Scenario A — Formula Test Must Mock Email and Logger

`calculateDiscount` sends email and logs after computing. A test wanting to verify a 5% discount must mock four repositories and two notifiers.

**Hint:** Extract a pure policy accepting a context; move notification/auditing to a command/event handler. Formula tests require no mocks; test notifications separately.

### Scenario B — Saga Test Has Six Mocks

An order placement workflow coordinates inventory, payment, repository, outbox, clock, and idempotency store. Tests verify compensation and retries.

**Hint:** Six mocks may be justified because they represent real boundaries. Keep critical interaction tests; add integration tests for transactions/outbox.

### Scenario C — Mock Returns Deep Object Graph

A test mocks nested customer, profile, membership, campaign, and policy to calculate a discount.

**Hint:** Identify the minimal facts needed by the policy and construct a meaningful input snapshot. If a reader builds the projection, test the reader contract separately.

### Scenario D — One Mock Façade Wrapping Eight Dependencies

A test mocks only `LoyaltyFacade`, yet the façade forwards every call to eight services.

**Hint:** Mock count dropped, coupling did not. Check whether the façade represents a real capability/read model or merely hides the dependency graph.

### Scenario E — Test Breaks Because Logger Changed Message

The business result is right, yet the test fails because `logger.info("discount calculated")` changed to `logger.debug(...)`.

**Hint:** If log messages are not a contract, remove that assertion or test telemetry at the right layer. Policy tests do not need to mock loggers.

### Scenario F — Payment Test Needs to Verify One Authorize Call

A retry could create a duplicate payment authorization. The test verifies idempotency key and request count.

**Hint:** Interaction is a critical contract. Keep the mock assertion and add contract/integration tests for provider idempotency.

### Scenario G — Fake Repository Does Not Enforce Transactions

Fake unit tests mutate state directly and pass, yet production transactions roll back incorrectly.

**Hint:** Fakes only support sequential logic/workflow tests. Integration tests with real databases/transactions are needed for rollback, locks, and isolation.

### Scenario H — Test Has Few Mocks Yet Production Class Is Huge

A `PricingManager` takes only one `PricingFacade`, yet the façade holds 12 services and every policy.

**Hint:** Few mocks do not prove low coupling. Trace the dependency graph and ownership behind the façade; check for God Object or Middle Man.

### Scenario I — Query Fetches Campaign Then Marks It Redeemed

`getCampaignEligibility` both returns a result and marks the coupon redeemed. Tests have to mock repositories, audits, and notifications.

**Hint:** Separate the eligibility query from the redeem command. Test that the query never calls writers; test atomicity/idempotency on the command.

### Scenario J — Pure Policy Needs Time

A policy uses `Date.now()` to check whether a campaign is active; tests have to mock global timers.

**Hint:** Pass `asOfMs` or inject `Clock` at the application boundary. Pure policies take explicit timestamps, making start/end boundary tests easy.

### Scenario K — Test Verifies Private Helper

A test spies on `normalizeTier` to ensure it is called once even when the quote output is right.

**Hint:** If the helper is not a contract, test policy output. If normalization has its own contract, extract a meaningful function/module and test it independently.

## 19. Checklist for Diagnosing Tests with Too Many Mocks

- [ ] Recorded every collaborator and why the test needs it.
- [ ] Classified collaborators as data, policy, I/O, side effect, or telemetry.
- [ ] Determined whether the test verifies public behavior or private implementation.
- [ ] Checked whether constructor dependencies belong to multiple reasons to change.
- [ ] Checked whether the test builds deep object graphs or has mocks returning mocks.
- [ ] Considered pure functions/value objects for logic needing no I/O.
- [ ] Separated queries from commands if a read conceals side effects.
- [ ] Used small DTOs/projections instead of passing large aggregates where appropriate.
- [ ] Used stubs for data, fakes for stateful behavior, and mocks for contract interactions.
- [ ] Preserved critical assertions on payments, events, idempotency, and transactions.
- [ ] Removed assertions on loggers/private helpers if they are not contracts.
- [ ] Avoided bundling dependencies into façades/contexts just to shrink parameter or mock counts.
- [ ] Verified fakes simulate sufficient semantics for the test's goal.
- [ ] Covered adapters, databases, and external providers with contract/integration tests where needed.
- [ ] Avoided using fake-transaction unit tests to conclude rollback/concurrency correctness.
- [ ] Measured test resilience across real implementation changes.

### Key Takeaways

**Many mocks are a signal to review collaboration and responsibilities, not automatic proof that a class is wrong.** If testing a calculation requires mocking repositories, clock, feature flags, audit, email, and logger, check whether pure logic is mixed with data fetching and side effects. Extract policies into functions accepting explicit contexts; keep application use cases to load facts; move notifications/audits to intentional workflows or boundaries. Conversely, for a true orchestrator coordinating payment, inventory, and outbox, multiple test doubles may be necessary because interaction itself is the contract. **Reduce coupling by placing responsibilities properly and testing at the right level, not by hiding dependencies inside a façade or deleting assertions that protect critical behavior.**
