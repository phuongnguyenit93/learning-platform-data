# Refactoring Legacy Code in Small Steps Protected by Tests

> **Chapter:** Scenarios and Practice  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — learn to identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery to uncover risks in responsibilities and maintainability; verify with context, tests, and metrics, then choose appropriate refactoring techniques instead of mechanical edits.

Legacy code often lacks sufficient tests, packs multiple responsibilities into one method, and directly depends on databases, clocks, networks, or global state. When changes are needed, rewriting everything from scratch can look tempting because the clean new structure seems clear. Yet legacy code often hides undocumented rules: rounding behavior, update ordering, returned errors, side effects, and edge cases that the rest of the system relies on.

The safe approach is **making one small structural change, proving behavior still holds, and only then moving to the next step**. You do not need to understand and fix an entire module at once. Pick one targeted path, build a solid safety net, create seams to control dependencies, extract one named decision, migrate one caller, run tests, and observe results. Each step must leave the code buildable, reviewable, and easy to roll back.

This lesson walks through refactoring a legacy checkout flow containing validation, monetary calculations, and side effects in one method. We will start with characterization tests, separate pure calculations from persistence and notification calls, then migrate callers and remove legacy logic. The same steps apply across Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery.

After this lesson, you will be able to:

- Scope a small refactoring around a describable, verifiable problem.
- Inspect callers, contracts, side effects, and history before editing code.
- Write characterization tests for existing behavior without rushing to change it.
- Distinguish tests recording legacy behavior from tests specifying desired behavior.
- Introduce seams to isolate clocks, repositories, networks, filesystems, or hard-to-control dependencies.
- Separate pure logic from I/O and shift one responsibility at a time.
- Maintain API/caller compatibility while migrating implementations.
- Apply layered testing—unit, integration, contract, and end-to-end—at the right boundaries.
- Structure commits into reviewable and rollback-friendly steps.
- Evaluate outcomes through ease of change, defects, diff scope, and test confidence.

## 1. Refactoring Legacy Code Slice by Slice

Refactoring means changing internal structure while preserving observable behavior under an established contract. With legacy code, the biggest hurdle is usually **not knowing the full contract yet**. The code may encode decisions nobody remembers why they were written that way.

For example, a checkout method might:
- Reject an empty cart.
- Validate item quantities and prices.
- Compute subtotal.
- Apply a VIP customer discount.
- Select a shipping fee by threshold.
- Save the invoice.
- Send an email or emit an event.
- Return a response to the controller.

That combines multiple reasons to change in one flow. Splitting every class immediately risks altering side-effect ordering or rounding without noticing.

### 1.1. Every Small Step Needs a Clear Boundary

A solid refactoring step can be stated as:

> Before this step, **[current structure]** makes **[one specific responsibility]** hard to test or change. After this step, **[new structure]** isolates that responsibility while **[contract to preserve]** stays unchanged.

Example:

> Discount and shipping calculations currently sit inside a method performing I/O. Extract them into a pure function **`calculateInvoice`**, keeping inputs/outputs and the save-invoice-then-send-receipt order unchanged.

That sentence defines scope and acceptance criteria. "Clean up `CheckoutService`" is far too broad to control.

### 1.2. Not Every Step Requires Adding Abstractions

Some small steps only need:
- Renaming local variables to express units.
- Extract Function for one business decision.
- Turning literals into named constants.
- Adding boundary tests.
- Turning a global dependency into a constructor parameter.
- Migrating one call site to a new API.

Only introduce classes or interfaces when a real responsibility, boundary, or variant exists. Splitting one method into ten one-line wrappers makes code harder to trace.

### 1.3. Separate Refactoring from Behavior Changes

If you spot a discount calculation bug in legacy code, do not quietly fix it inside a PR labeled "refactor." You have two choices:

1. Capture legacy behavior with characterization tests, refactor while preserving it, then fix the bug in a separate change.
2. If it must be fixed immediately, explicitly state which behavior changed, confirm the contract, add regression tests, and review the bug fix separately.

A test recording current behavior does not mean that behavior is correct. The business owner must confirm the intended rule.

## 2. Inspect Before Touching Code

The first step is not extracting a method. Understand the paths involved.

### 2.1. Find Callers and Contracts

Check:
- Which controllers, workers, commands, or scheduled jobs call this method?
- Do any callers depend on specific exceptions or side-effect ordering?
- Can inputs be null, omit fields, or carry historical data?
- Are outputs serialized into API responses or events?
- Are there transaction, retry, or idempotency boundaries?
- Do existing tests describe the behavior?
- Are there feature flags or compatibility paths?

Illustrative search commands:

```bash
rg -n "checkout\(" src/
rg -n "CheckoutService|calculateInvoice|sendReceipt" src/ tests/
rg -n "discount|shipping|subtotal" src/ tests/
```

Searching aids discovery. Next, read the method, callers, dependencies, and related tests; never assume every caller lives in one directory.

### 2.2. Map the Current Flow

Example:

```mermaid
flowchart TD
    A["HTTP Controller"] --> B["CheckoutService.checkout"]
    B --> C["Validate cart"]
    C --> D["Calculate subtotal and discount"]
    D --> E["Calculate shipping and total"]
    E --> F["InvoiceRepository.save"]
    F --> G["ReceiptNotifier.send"]
    G --> H["Return Invoice"]
```

The diagram helps reveal:
- Business decisions live inside the service.
- Repository and notifier are side effects.
- Saving before sending may be an important behavioral contract.
- If the notifier fails, the invoice may already be persisted.

Do not swap the order of F and G when you only intended to extract calculations.

### 2.3. List Behaviors and Side Effects

| Component | Current Behavior | Preserve During Refactor? |
| --- | --- | --- |
| Cart validation | Empty cart is rejected | Yes |
| Item validation | Quantity must be a positive integer; price non-negative | Yes |
| Discount | VIP gets 10% off when subtotal meets threshold | Yes |
| Rounding | Discount uses `Math.floor` | Yes |
| Shipping | Free above subtotal threshold | Yes |
| Persistence | Save invoice before sending receipt | Yes |
| Notification | Send receipt after saving | Yes |
| Error propagation | Save/notifier errors propagate to caller | Verify and preserve |

This table serves as the example's working contract. Real systems may also have tax, currencies, coupons, inventory reservation, payment authorization, or event publishing.

### 2.4. Inspect Real Data and History

Where available, examine:
- Sample invoices generated in test/staging environments.
- Inputs near thresholds.
- Commits that previously edited discounts or shipping.
- Incidents involving totals or notifications.
- Monetary schema and precision.
- How different currencies are handled.

Never place sensitive production data in test fixtures. Build synthetic data with explicit structure and units.

## 3. Building a Safety Net with Characterization Tests

Characterization tests record the observed behavior of existing code. They are especially valuable when complete specifications are missing.

The goal is catching accidental changes to outputs, errors, or side effects during refactoring.

### 3.1. Legacy Code Example

Suppose the legacy service looks like this:

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type CheckoutInput = Readonly<{
  customer: Readonly<{ isVip: boolean }>;
  items: readonly CartItem[];
}>;

type Invoice = Readonly<{
  subtotalCents: number;
  discountCents: number;
  shippingCents: number;
  totalCents: number;
}>;

interface InvoiceRepository {
  save(invoice: Invoice): Promise<void>;
}

interface ReceiptNotifier {
  send(invoice: Invoice): Promise<void>;
}

class LegacyCheckoutService {
  constructor(
    private readonly repository: InvoiceRepository,
    private readonly notifier: ReceiptNotifier
  ) {}

  async checkout(input: CheckoutInput): Promise<Invoice> {
    if (input.items.length === 0) {
      throw new Error("Cart is empty");
    }

    let subtotalCents = 0;

    for (const item of input.items) {
      if (!Number.isSafeInteger(item.unitPriceCents)
          || item.unitPriceCents < 0
          || !Number.isSafeInteger(item.quantity)
          || item.quantity <= 0) {
        throw new Error("Invalid cart item");
      }

      subtotalCents += item.unitPriceCents * item.quantity;

      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Invoice amount is too large");
      }
    }

    const discountCents =
      input.customer.isVip && subtotalCents >= 50_000
        ? Math.floor(subtotalCents * 0.10)
        : 0;

    const shippingCents =
      subtotalCents >= 100_000 ? 0 : 5_000;

    const invoice: Invoice = {
      subtotalCents,
      discountCents,
      shippingCents,
      totalCents: subtotalCents - discountCents + shippingCents
    };

    await this.repository.save(invoice);
    await this.notifier.send(invoice);

    return invoice;
  }
}
```

The method validates, calculates, and orchestrates I/O. Yet the service already accepts `repository` and `notifier` via constructor, allowing us to observe side effects without real infrastructure.

### 3.2. Fake Dependencies to Observe Behavior

```ts
class RecordingInvoiceRepository implements InvoiceRepository {
  readonly saved: Invoice[] = [];

  async save(invoice: Invoice): Promise<void> {
    this.saved.push(invoice);
  }
}

class RecordingReceiptNotifier implements ReceiptNotifier {
  readonly sent: Invoice[] = [];

  async send(invoice: Invoice): Promise<void> {
    this.sent.push(invoice);
  }
}
```

These fakes record calls for assertions. More complex tests may use spies or mocking frameworks, though never mock pure functions; testing outputs directly is simpler.

### 3.3. Characterization Tests for Outcomes

```ts
import { describe, expect, it } from "vitest";

describe("LegacyCheckoutService", () => {
  it("calculates a regular invoice and sends a receipt after saving", async () => {
    const repository = new RecordingInvoiceRepository();
    const notifier = new RecordingReceiptNotifier();
    const service = new LegacyCheckoutService(repository, notifier);

    const invoice = await service.checkout({
      customer: { isVip: false },
      items: [
        { sku: "A", unitPriceCents: 2_000, quantity: 2 },
        { sku: "B", unitPriceCents: 1_000, quantity: 1 }
      ]
    });

    expect(invoice).toEqual({
      subtotalCents: 5_000,
      discountCents: 0,
      shippingCents: 5_000,
      totalCents: 10_000
    });
    expect(repository.saved).toEqual([invoice]);
    expect(notifier.sent).toEqual([invoice]);
  });

  it("applies the existing VIP discount at its threshold", async () => {
    const repository = new RecordingInvoiceRepository();
    const notifier = new RecordingReceiptNotifier();
    const service = new LegacyCheckoutService(repository, notifier);

    const invoice = await service.checkout({
      customer: { isVip: true },
      items: [{ sku: "A", unitPriceCents: 50_000, quantity: 1 }]
    });

    expect(invoice.discountCents).toBe(5_000);
    expect(invoice.shippingCents).toBe(5_000);
    expect(invoice.totalCents).toBe(50_000);
  });

  it("uses the existing free-shipping threshold", async () => {
    const service = new LegacyCheckoutService(
      new RecordingInvoiceRepository(),
      new RecordingReceiptNotifier()
    );

    const invoice = await service.checkout({
      customer: { isVip: false },
      items: [{ sku: "A", unitPriceCents: 100_000, quantity: 1 }]
    });

    expect(invoice.shippingCents).toBe(0);
    expect(invoice.totalCents).toBe(100_000);
  });

  it("rejects an empty cart before performing side effects", async () => {
    const repository = new RecordingInvoiceRepository();
    const notifier = new RecordingReceiptNotifier();
    const service = new LegacyCheckoutService(repository, notifier);

    await expect(service.checkout({
      customer: { isVip: false },
      items: []
    })).rejects.toThrow("Cart is empty");

    expect(repository.saved).toEqual([]);
    expect(notifier.sent).toEqual([]);
  });
});
```

These tests illustrate the observed contract. You should also add cases for:
- Subtotal just below and right at the discount threshold.
- Fractional discount amounts to pin rounding behavior.
- Quantities of 0, negative, or decimal values.
- Negative or unsafe unit prices.
- Totals exceeding safe integer limits.
- Repository save failure.
- Notifier send failure after save.
- Verifying save-before-send ordering if that is part of the contract.

### 3.4. Characterization Tests Do Not Confirm Business Correctness

Suppose tests reveal the discount rounds down, while the specification requires a different currency rounding rule. You should not keep buggy behavior forever just because legacy tests pass.

Classify clearly:
- **Behavior to preserve:** matches current contract.
- **Behavior to change:** confirmed bug or new requirement.
- **Unclear behavior:** awaits owner or product/domain decision.

When behavior must change, write tests representing the target behavior and state it explicitly in the PR. Never rewrite test expectations solely to make failing tests turn green.

## 4. Choosing the First Refactoring Step

In the checkout example, invoice calculation is pure math: identical valid inputs yield identical outputs with no database or network calls. That makes it a clean seam to extract.

There is no need to wrap repository and notifier again since they are already injected dependencies. Nor do you need an interface for `calculateInvoice` when a pure function suffices.

### 4.1. Extracting Calculation into a Pure Function

```ts
type InvoiceCalculation = Readonly<{
  subtotalCents: number;
  discountCents: number;
  shippingCents: number;
  totalCents: number;
}>;

function calculateInvoice(input: CheckoutInput): InvoiceCalculation {
  if (input.items.length === 0) {
    throw new Error("Cart is empty");
  }

  let subtotalCents = 0;

  for (const item of input.items) {
    if (!Number.isSafeInteger(item.unitPriceCents)
        || item.unitPriceCents < 0
        || !Number.isSafeInteger(item.quantity)
        || item.quantity <= 0) {
      throw new Error("Invalid cart item");
    }

    subtotalCents += item.unitPriceCents * item.quantity;

    if (!Number.isSafeInteger(subtotalCents)) {
      throw new Error("Invoice amount is too large");
    }
  }

  const discountCents =
    input.customer.isVip && subtotalCents >= 50_000
      ? Math.floor(subtotalCents * 0.10)
      : 0;

  const shippingCents =
    subtotalCents >= 100_000 ? 0 : 5_000;

  return {
    subtotalCents,
    discountCents,
    shippingCents,
    totalCents: subtotalCents - discountCents + shippingCents
  };
}
```

At this step, intentionally preserve:
- Validation conditions.
- Discount thresholds.
- Rounding formulas.
- Free-shipping thresholds.
- Error messages.
- Total calculation.

You can improve naming or split smaller policies in subsequent steps. Avoid doing everything at once.

### 4.2. The Service Only Orchestrates

```ts
class CheckoutService {
  constructor(
    private readonly repository: InvoiceRepository,
    private readonly notifier: ReceiptNotifier
  ) {}

  async checkout(input: CheckoutInput): Promise<Invoice> {
    const invoice = calculateInvoice(input);

    await this.repository.save(invoice);
    await this.notifier.send(invoice);

    return invoice;
  }
}
```

The service retains orchestration responsibilities:
- Calling the policy.
- Persisting the result.
- Sending the receipt.
- Returning the result.

One class can coordinate multiple dependencies when it represents a cohesive use case. Do not split into `SaveInvoiceService` and `SendReceiptService` just so every class has one method.

### 4.3. Re-Run Characterization Tests

All existing service tests must still pass. Next, add unit tests directly targeting `calculateInvoice` to verify boundaries without setting up fake repositories or notifiers.

```ts
describe("calculateInvoice", () => {
  it("calculates subtotal, VIP discount and shipping", () => {
    expect(calculateInvoice({
      customer: { isVip: true },
      items: [
        { sku: "A", unitPriceCents: 30_000, quantity: 2 }
      ]
    })).toEqual({
      subtotalCents: 60_000,
      discountCents: 6_000,
      shippingCents: 5_000,
      totalCents: 59_000
    });
  });

  it("does not apply VIP discount below the threshold", () => {
    const invoice = calculateInvoice({
      customer: { isVip: true },
      items: [{ sku: "A", unitPriceCents: 49_999, quantity: 1 }]
    });

    expect(invoice.discountCents).toBe(0);
  });

  it("rejects a fractional quantity", () => {
    expect(() => calculateInvoice({
      customer: { isVip: false },
      items: [{ sku: "A", unitPriceCents: 100, quantity: 1.5 }]
    })).toThrow("Invalid cart item");
  });
});
```

If any test diverges from legacy outcomes after extraction, stop and investigate. Behavior may have shifted while moving code.

## 5. Breaking Into Smaller Steps When a Method Remains Complex

A pure function can still be long. Continue extracting named concepts when doing so clarifies policies.

### 5.1. Name Business Thresholds

```ts
const VIP_DISCOUNT_THRESHOLD_CENTS = 50_000;
const VIP_DISCOUNT_RATE = 0.10;
const FREE_SHIPPING_THRESHOLD_CENTS = 100_000;
const STANDARD_SHIPPING_CENTS = 5_000;
```

Constant names surface policy rules and units. Do not create a generic constant named `LIMIT` when multiple distinct thresholds exist.

### 5.2. Extract Meaningful Decisions

```ts
function calculateDiscountCents(
  subtotalCents: number,
  isVip: boolean
): number {
  if (!isVip || subtotalCents < VIP_DISCOUNT_THRESHOLD_CENTS) {
    return 0;
  }

  return Math.floor(subtotalCents * VIP_DISCOUNT_RATE);
}

function calculateShippingCents(subtotalCents: number): number {
  return subtotalCents >= FREE_SHIPPING_THRESHOLD_CENTS
    ? 0
    : STANDARD_SHIPPING_CENTS;
}
```

Function names answer "what decision is being made?" Helpers named after syntax like `checkCondition` or `doCalculation` fail to clarify intent.

### 5.3. Compose in the Pure Orchestrator Function

```ts
function calculateInvoice(input: CheckoutInput): InvoiceCalculation {
  const subtotalCents = calculateSubtotalCents(input.items);
  const discountCents = calculateDiscountCents(
    subtotalCents,
    input.customer.isVip
  );
  const shippingCents = calculateShippingCents(subtotalCents);

  return {
    subtotalCents,
    discountCents,
    shippingCents,
    totalCents: subtotalCents - discountCents + shippingCents
  };
}
```

Where needed, `calculateSubtotalCents` retains item validation and overflow checks. Test each small policy and the composite function to verify they work together accurately.

### 5.4. Avoid Premature Abstractions

There is no need for `DiscountEngineFactoryProvider` when there is only one stable discount rule. Once multiple promotional campaigns exist with independent owners, lifecycles, and conditions, consider Strategy or a rule engine. Wait until real variation appears and contracts are clear.

## 6. Creating Seams to Control Hard-to-Test Dependencies

Not all legacy code injects dependencies cleanly. A method might call `Date.now()`, read environment variables, use a database singleton, or fire HTTP requests directly.

A **seam** is a point where you can substitute or observe a dependency/behavior without rewriting the entire module.

### 6.1. Common Dependencies Requiring Isolation

| Dependency | Problem When Called Directly | Common Seam |
| --- | --- | --- |
| Clock/system time | Tests depend on wall-clock execution time | `Clock.now()` or passing a timestamp |
| Randomness | Non-deterministic tests | Injected random source |
| Database | Tests require infrastructure and data setup | Repository interface/adapter |
| HTTP/API | Tests depend on external network | Gateway/client adapter |
| Filesystem | Hard to isolate paths and permissions | File port or temporary directory |
| Environment/config | Tests depend on machine setup | Passed config object |
| Queue/event bus | Side effects hard to assert | Publisher interface/outbox |
| Global singletons | State leaks across tests | Composition root and dependency injection |

Not every dependency requires its own interface. For a small function, passing a value or callback suffices.

### 6.2. Example: Isolating the System Clock

Legacy code:

```ts
function isWithinCancellationWindow(createdAtMs: number): boolean {
  return Date.now() - createdAtMs < 24 * 60 * 60 * 1000;
}
```

This function is hard to test at boundaries because it reads live time. You can pass `nowMs`:

```ts
function isWithinCancellationWindow(
  createdAtMs: number,
  nowMs: number
): boolean {
  return nowMs - createdAtMs < 24 * 60 * 60 * 1000;
}
```

Callers read the clock; the policy takes pure values. When many use cases need consistent time access, introduce an interface:

```ts
interface Clock {
  nowMs(): number;
}

class SystemClock implements Clock {
  nowMs(): number {
    return Date.now();
  }
}

class FixedClock implements Clock {
  constructor(private readonly value: number) {}

  nowMs(): number {
    return this.value;
  }
}
```

Tests pass `FixedClock`. In production, the composition root supplies `SystemClock`.

### 6.3. Example: Wrapping a Global Dependency

When legacy code calls a singleton SDK, you do not have to update every call site at once. Create an adapter at the boundary, then migrate callers one by one. Keep the contract stable so the rest of the codebase remains insulated from the concrete SDK.

### 6.4. Avoid Over-Deep Mocking

Mocking every method on an object often results in tests that only assert mocks were called in a fixed order rather than verifying real behavior. Prefer:
- Testing pure functions with inputs and outputs.
- Testing adapters against fake servers/databases or contract tests.
- Testing orchestration across boundary ports.
- End-to-end tests for a few critical journeys.

## 7. Preserving Side Effects and Processing Order Safely

When splitting code, never accidentally reorder side-effecting operations.

In the checkout example, legacy code saves the invoice before sending the receipt. If the notifier fails, the invoice may already exist. Reversing to send-before-save changes the system's observable behavior.

### 7.1. Test Ordering When Ordering Is a Contract

```ts
class OrderedRepository implements InvoiceRepository {
  constructor(private readonly events: string[]) {}

  async save(): Promise<void> {
    this.events.push("save");
  }
}

class OrderedNotifier implements ReceiptNotifier {
  constructor(private readonly events: string[]) {}

  async send(): Promise<void> {
    this.events.push("send");
  }
}

it("saves the invoice before sending the receipt", async () => {
  const events: string[] = [];
  const service = new CheckoutService(
    new OrderedRepository(events),
    new OrderedNotifier(events)
  );

  await service.checkout({
    customer: { isVip: false },
    items: [{ sku: "A", unitPriceCents: 1_000, quantity: 1 }]
  });

  expect(events).toEqual(["save", "send"]);
});
```

This test illustrates ordering checks. If the real contract allows asynchronous notification via outbox, tests should verify the transaction writes invoice and outbox together rather than enforcing synchronous notification.

### 7.2. Failure Paths Are Behavior Too

Check:
- Repository save fails: should the notifier still be called?
- Notifier fails after save: what error does the caller receive?
- Does retrying checkout create duplicate invoices?
- Is there an idempotency key?
- Can events or emails be sent twice?
- Does the transaction roll back all related writes?

Do not alter error or retry semantics while merely extracting calculation functions.

### 7.3. When Side Effects Must Change, Make It an Intentional Separate Task

If synchronous notification causes latency, switching to an outbox can be a great improvement. Yet that is a separate architectural/behavioral change requiring transaction, worker, retry, deduplication, observability, and delivery-semantics design. Never sneak it into an Extract Function step.

## 8. Migrating Callers Incrementally

Once a new function or abstraction exists, you do not have to delete the legacy path immediately if multiple callers rely on it.

### 8.1. Migrate One Caller First

For instance, the controller moves to the new `CheckoutService` while a legacy worker stays on the old path. Migrate caller by caller:
1. Record the caller's contract.
2. Swap the underlying implementation behind the same API.
3. Run caller tests.
4. Monitor behavior in canary if risk is high.
5. Migrate the next caller.
6. Confirm zero remaining legacy call sites.

### 8.2. Adapters Preserving Legacy APIs

When multiple consumers exist, maintain an adapter with the old signature delegating to the new implementation:

```ts
class LegacyCheckoutAdapter {
  constructor(private readonly checkout: CheckoutService) {}

  async placeOrder(input: CheckoutInput): Promise<Invoice> {
    return this.checkout.checkout(input);
  }
}
```

Adapters help when consumers cannot update simultaneously. Attach deprecation notes, an owner, and a removal condition; never let compatibility adapters linger indefinitely unowned.

### 8.3. Branch by Abstraction

For large implementations, introduce a stable seam or interface and swap the implementation behind it gradually. Callers keep using the abstraction while the team replaces the internals. Once all callers have migrated and the new behavior is verified, delete the old implementation.

Do not invent an interface for a pure function if callers can call it directly. Pick abstractions matching real boundaries and substitution needs.

### 8.4. Strangler Pattern for Large Modules

When a legacy module serves many use cases, carve out one use case into a new module and place a facade/router dispatching requests to either the new or legacy path. Migrate use case by use case and track traffic. Delete the legacy module only once zero traffic remains and all data/contracts are handled.

## 9. Working with Unstable Legacy Tests

Sometimes existing tests are flaky or environment-dependent. Do not throw out all tests before refactoring.

### 9.1. Classify Existing Tests

- **Reliable:** runs deterministically with meaningful assertions.
- **Flaky:** passes and fails inconsistently on the same commit.
- **Slow:** runs slowly due to heavy integrated dependencies.
- **Brittle:** asserts implementation details; breaks on method renames.
- **Missing:** critical behaviors have no test coverage.

Keep reliable tests as your safety net. For flaky tests, pinpoint root causes and document them rather than trusting them as sole proof. For brittle tests, shift assertions to public contracts and outputs where appropriate.

### 9.2. Golden-Master Characterization Testing

For complex outputs, record snapshots/golden masters on representative inputs and compare before vs. after. Be sure to:
- Strip timestamps, random IDs, and non-deterministic fields.
- Normalize ordering when order is not part of the contract.
- Keep fixtures small with scenario-explanatory names.
- Have domain-knowledgeable reviewers inspect snapshot changes.
- Never auto-update snapshots just to make tests pass.

Golden masters detect behavioral changes, though they do not prove current outputs are right.

### 9.3. Test on Representative Data

Select fixtures covering:
- Normal values.
- Boundaries.
- Empty/null when valid.
- Historical data.
- Invalid inputs.
- Extreme large/small values.
- Multiple tenants/currencies/locales when applicable.

Avoid generating thousands of redundant fixtures. Pick cases that distinguish rules.

### 9.4. Guard Unknown Behavior

When you cannot determine a branch's semantics, do not guess:
- Check callers and commit history.
- Ask the domain owner.
- Write tests recording observed outcomes.
- Document assumptions explicitly.
- Defer changing that behavior until the contract is confirmed.

## 10. A Reviewable Commit Sequence

Grouping commits by goal helps reviewers and operators trace changes.

| Commit | Goal | Expected Outcome |
| --- | --- | --- |
| 1. Add characterization tests | Record critical behavior | Tests pass on legacy code |
| 2. Extract pure calculation | Separate logic without I/O | Outputs unchanged |
| 3. Delegate service to function | Service only orchestrates | Side effects and ordering preserved |
| 4. Add boundary tests | Lock thresholds and invalid inputs | New tests document contract |
| 5. Migrate one caller | Switch one path | Migrated caller uses new API |
| 6. Remove legacy path | Delete unreferenced code | No duplicate paths left |
| 7. Update docs/metrics | Update owners and follow-ups | Clear maintenance post-merge |

You do not have to force one table row per commit. If tiny commits fragment context or the repo squashes on merge, keep these logical steps distinct inside the diff and PR description.

### 10.1. Keep the Repository Green After Every Step

After each change:
- Build/compile.
- Run relevant unit tests.
- Run integration/contract tests when boundaries are touched.
- Run lint/typecheck if required by the project.
- Review the diff.
- Commit at meaningful, stable checkpoints.

If a step breaks a test, fix or roll back that step before piling on additional changes.

### 10.2. Do Not Rely on Commits to Hide Hard-to-Review Diffs

Squashing at the end does not replace readable working steps. A single 50-file diff mixing formatting, renames, and policy edits remains hard to review even as one commit.

## 11. Testing by Layer

Not every refactoring needs a full end-to-end suite. Pick test types based on which boundaries changed.

| Test Type | What It Verifies | When Useful |
| --- | --- | --- |
| **Unit** | Pure policies/functions, boundaries, errors | Extract Function, Move Method, splitting rules |
| **Integration** | Repositories, transactions, adapters, databases | Changing persistence boundaries or side effects |
| **Contract** | API/event input-output between consumer and provider | Changing DTOs, schemas, or adapters |
| **End-to-end** | Business workflows across components | Changing orchestration or critical user journeys |
| **Architecture** | Dependency direction and module boundaries | Moving classes, separating layers, reducing coupling |

### 11.1. Unit Tests Do Not Replace Integration Tests

`calculateInvoice` can pass every unit test while repository column mapping fails or transactions fail to commit. When touching adapters/persistence, run appropriate integration tests.

### 11.2. Integration Tests Need Not Cover Every Policy Branch

When a pure policy has many boundary branches, unit tests are faster and clearer. Integration tests should focus on contracts between components.

### 11.3. End-to-End Tests Cover Representative Flows

A few E2E scenarios covering successful checkout, validation failures, and critical failure paths can suffice. Do not replace unit tests with E2E tests, which are slow and hard to diagnose.

### 11.4. Architecture Tests After Shifting Dependencies

If the goal is keeping domain independent of the ORM, dependency rules or architecture tests can block importing persistence models into domain. Rules should reflect real boundaries rather than forcing every class into one rigid pattern.

## 12. Controlling Risk When Refactoring Production Code

A structural refactor can deploy normally when behavior is preserved and blast radius is small. Sensitive flows require extra guardrails.

### 12.1. Match Rollout Strategy to Risk

| Scope | Usually Appropriate Rollout |
| --- | --- |
| Pure, private, well-tested functions | Merge and deploy via standard pipeline |
| Internal use case | Migrate one caller, monitor errors |
| Multi-consumer API | Compatibility adapter, versioning/deprecation |
| Large database schema | Expand/backfill/verify/switch/contract |
| Payments or non-idempotent side effects | Canary, idempotency, reconciliation, and rollback plan |
| Multiple services/event consumers | Contract versioning, consumer-first when needed, telemetry |

### 12.2. Feature Flags Need Lifecycles

A flag should specify:
- Purpose and controlled path.
- Owner.
- Safe default.
- Evaluation metrics.
- Enable/disable conditions.
- Removal date.

Flags never replace tests or compatibility. If two paths differ in behavior, test both and compare outputs on representative inputs.

### 12.3. Shadow Comparison

You can run legacy and new paths on the same input, return the legacy output initially, and record mismatch metrics. Do this only when both paths are safe to execute and produce no duplicate side effects.

For pure functions:

```ts
function compareInvoiceCalculations(
  oldResult: InvoiceCalculation,
  newResult: InvoiceCalculation
): boolean {
  return oldResult.subtotalCents === newResult.subtotalCents
    && oldResult.discountCents === newResult.discountCents
    && oldResult.shippingCents === newResult.shippingCents
    && oldResult.totalCents === newResult.totalCents;
}
```

Never run two implementations concurrently if they write databases, send emails, or emit events. Shadow paths must be read/compute-only or execute inside isolated sandboxes.

### 12.4. Stop Conditions and Rollback

Define stop conditions before rollout:
- Output mismatches exceed threshold.
- Error rates spike.
- Latency breaches SLO.
- Duplicate notifications or duplicate charges occur.
- Data integrity checks fail.
- Consumer compatibility errors appear.
- Critical alerts stop reporting.

Rollback can switch callers back to the old adapter or toggle off a flag. However, if a refactor involved data migrations, rolling back code does not restore migrated data automatically; prepare a forward-fix or restore plan separately.

## 13. Applying Step-by-Step Refactoring to Specific Code Smells

### 13.1. Long Method

Approach:
1. Segment blocks by responsibility or decision.
2. Write characterization tests for outputs and side effects.
3. Extract one segment whose name expresses the policy.
4. Run tests after each extraction.
5. Continue only when names and boundaries are clear.
6. Stop once the orchestrating method reads clearly; do not force line counts below an arbitrary cap.

Early sign of progress: a policy can be tested on its own without instantiating the whole service.

### 13.2. Large Class

Approach:
1. List reasons to change and callers.
2. Identify groups of state/invariants sharing an owner.
3. Write characterization tests at public behavior boundaries.
4. Extract one responsibility with a stable boundary.
5. Migrate one caller.
6. Remove old state/methods once unused.

Do not split a class purely by field or method count. If parts always change together protecting one invariant, keeping them together may be right.

### 13.3. Duplicate Code

Approach:
1. Open each fragment in full, not just the lines flagged by a scanner.
2. Compare inputs, outputs, errors, side effects, and owners.
3. Write independent tests for the shared contract.
4. Extract only genuinely identical policies.
5. Keep named variations in callers or strategies.
6. Migrate call sites one by one and confirm unchanged semantics.

Do not merge two blocks solely because tokens look alike. If two bounded contexts evolve on separate cadences, keeping them separate lowers coupling.

### 13.4. Feature Envy

Approach:
1. Identify which object owns the data and invariants.
2. Check whether the method interrogates fields or merely builds a projection.
3. Write tests for behavior and state ownership.
4. Move Method or relocate the policy to the owning object when appropriate.
5. Keep adapters at boundaries if logic depends on frameworks.
6. Verify dependency direction after moving.

Do not move a method solely by counting accessed fields; verify ownership and contracts.

### 13.5. Shotgun Surgery

Approach:
1. Use PR history and code search to locate files routinely edited together for one policy.
2. Trace the decision source and owner.
3. Write tests for the shared invariant.
4. Create an owned policy/service if semantics are truly shared.
5. Migrate callers in batches.
6. Monitor usage and delete old paths once no callers remain.

If multiple files change because a feature legitimately has multiple adapters, do not force everything into one module.

## 14. Measuring Outcomes of Each Step

Do not track only lines removed or new classes added. Revisit the original problem.

| Goal | Before/After Evidence |
| --- | --- |
| Separate policy from I/O | Policy functions test cleanly without DB/network |
| Reduce Duplicate Code | Fewer places deciding the same rule without bad coupling |
| Reduce Feature Envy | Invariants enforced at the rightful owner |
| Reduce Shotgun Surgery | A policy change edits fewer callers |
| Improve testability | Fast, deterministic tests with boundary/failure coverage |
| Lower deploy risk | Compatibility matrix and rollback paths verified |
| Improve reviewability | Small, focused diffs with few unrelated files |

### 14.1. Metrics Do Not Replace Code Review

Metrics like LOC, cyclomatic complexity, duplication density, coverage, and test duration show trends. They never prove good design.

For example:
- Lower LOC with excessive abstractions can make flows harder to trace.
- Higher coverage with weak assertions adds little safety.
- Lower duplication density achieved by adding unrelated code does not mean clones were resolved.
- Lowering one method's complexity by scattering it across many helpers can yield zero net gain.

### 14.2. Track the Next Few Changes

A refactoring's real payoff shows up the next time the team ships a similar feature. Track:
- Number of files/callers touched.
- Time from start to passing tests.
- Review/rework cycles.
- Related regressions.
- Required test execution time.
- How quickly newcomers grasp the contract.

Never declare success from one PR alone. Record a baseline and evaluate after several representative changes.

## 15. Workflow for Refactoring Legacy Code in Small Steps

```mermaid
flowchart TD
    A["Pick one concrete problem and small scope"] --> B["Inspect callers, contracts, data, and side effects"]
    B --> C["Write characterization and boundary tests"]
    C --> D{"Is behavior clear enough?"}
    D -- "No" --> E["Check history, ask owner, add fixtures"]
    E --> C
    D -- "Yes" --> F["Create seams for hard-to-control dependencies"]
    F --> G["Extract one policy or responsibility"]
    G --> H["Run tests and review diff"]
    H --> I{"Behavior preserved and step useful?"}
    I -- "No" --> J["Investigate, fix, or roll back this step"]
    J --> F
    I -- "Yes" --> K["Migrate one caller and verify"]
    K --> L{"Legacy paths remain?"}
    L -- "Yes" --> K
    L -- "No" --> M["Delete legacy code and measure outcomes"]
    M --> N["Record follow-ups and owners for remaining debt"]
```

### Step 1 — Pick a Verifiable Goal

Do not choose "clean up the whole module." Pick one policy, one caller, or one responsibility causing concrete friction.

### Step 2 — Inspect the Contract

Read code, callers, tests, data, errors, and side effects. List what must remain unchanged.

### Step 3 — Build the Safety Net

Write appropriate characterization, boundary, and failure-path tests. When behavior is unclear, pause to confirm rather than guessing.

### Step 4 — Create Seams

Isolate global or infrastructure dependencies only where they block testing or substitution. Use injection, adapters, or value passing.

### Step 5 — Perform One Small Refactoring

Apply Extract Function, Move Method, Introduce Parameter Object, Replace Conditional with Polymorphism, or another technique only when it solves the actual problem.

### Step 6 — Verify Immediately

Run relevant tests, build/typecheck, and inspect the diff. If behavior shifts unexpectedly, stop and investigate.

### Step 7 — Migrate Callers

Switch one caller, verify the contract, and proceed. Use adapters/flags when version overlap exists or consumers cannot update simultaneously.

### Step 8 — Remove Legacy Paths

Delete old code only after search and telemetry confirm zero remaining callers. Avoid keeping two live implementations uncontrolled.

### Step 9 — Re-Measure

Check against original criteria: testability, change amplification, defect risk, review effort, or deployment safety.

### Step 10 — Record Remaining Debt

Follow-ups must carry owners, triggers, and acceptance criteria. Do not expand refactoring endlessly just because imperfect code remains.

## 16. Applied Exercises

### Exercise A — One Method Mixing Calculation and I/O

A 150-line method queries the database, calculates discounts, and sends emails. What should the first step be?

*Hint:* Inspect callers, contracts, and side effects, then write characterization tests. Next, extract pure calculation while preserving the database-then-email order.

### Exercise B — Zero Tests on Legacy Code

You need to modify an untested method. Should you rewrite it immediately?

*Hint:* Choose representative inputs and record outputs, errors, and side effects using characterization tests. Where behavior is unclear, ask the owner and isolate behavior changes separately.

### Exercise C — Tests Capture Wrong Behavior

Characterization tests show discounts rounding differently from the approved policy. Should you keep that test?

*Hint:* Keep the test to guard current state during refactoring if needed; add target tests for the right policy and document the bug fix separately. Do not treat buggy legacy output as the intended contract.

### Exercise D — Extract Function to Simplify Testing

A validation method has three independent branches. Should all three be extracted?

*Hint:* Extract parts with distinct concepts and contracts, running tests after each step. Stop once the orchestrating method reads clearly; do not chase helper count.

### Exercise E — Global Clock Causes Flaky Tests

A policy calls `Date.now()` and tests only pass at certain times of day. How do you introduce a seam?

*Hint:* Pass `nowMs` or inject a `Clock`. Test boundaries with `FixedClock`; wire `SystemClock` at the composition root in production.

### Exercise F — Repository Singleton

A class calls static `Database.current()` across many methods. Should all of them be replaced at once?

*Hint:* Introduce a repository adapter or constructor dependency at the boundary, migrate one use case at a time, and keep APIs stable. Do not touch unrelated callers unnecessarily.

### Exercise G — Duplicate Code Across Two Domains

Two modules have similar fee logic yet differ in currency rounding and owners. Should you build a shared helper?

*Hint:* Compare semantics, units, rounding, change history, and ownership. Share only genuinely common invariants; keep differing policies separate.

### Exercise H — Refactor Alters Side-Effect Ordering

Previously invoices saved before sending email; after extracting a service, email sends before saving. What tests are needed?

*Hint:* Test orchestration order and failure paths. If switching to an outbox, treat it as a separate behavior/architecture change with transaction and retry design.

### Exercise I — A Class with Many Responsibilities

A 400-line class holds persistence, mapping, validation, and policy. Split into four classes immediately?

*Hint:* List reasons to change, callers, and invariants; extract one responsibility with a clear boundary, add tests, and migrate callers incrementally.

### Exercise J — Snapshot Tests Shift

After refactoring, snapshot outputs differ due to timestamps and random IDs. Can you auto-update snapshots?

*Hint:* Normalize non-deterministic fields, verify whether differences belong to the contract, and review fixtures manually. Never auto-accept snapshot diffs.

### Exercise K — Callers Outside the Repository

A legacy API field has mobile consumers that cannot deploy simultaneously. Can you delete the field right after the server switches models?

*Hint:* Keep an adapter/alias, monitor usage by client version, follow a deprecation window, and confirm with contract owners first.

### Exercise L — Unit Tests Pass While Production Fails

Unit tests pass after extracting a policy, yet integration tests reveal transactions fail to commit. What does that indicate?

*Hint:* Unit tests verify pure logic within their scope; integration tests verify adapter/transaction boundaries. Add tests at the right layer and inspect wiring.

### Exercise M — Refactoring Creep

A task started as extracting one policy, then ballooned into proposals to swap frameworks, reformat every directory, and migrate databases. What should you do?

*Hint:* Return to the original goal. Split independent proposals into evidence-backed follow-ups; keep PRs small and reviewable.

### Exercise N — Deleting a Legacy Path

An old adapter has zero callers in unit tests, yet lacks production telemetry. Safe to delete?

*Hint:* Check external callers, scheduled jobs, reflection/config wiring, and runtime traffic. Never rely on unit tests or a single search alone to assume zero consumers.

### Step-by-Step Refactoring Plan Sheet

```text
Goal:                         Concrete friction to reduce
Scope:                        Method, policy, caller, or adapter
Evidence:                     Bugs, PR history, callers, metrics, tests
Behavior to preserve:         Inputs, outputs, errors, side effects
Behavior to change:           New rules confirmed by owner
Dependencies:                 DB, clock, network, filesystem, globals
Characterization tests:       Fixtures, boundaries, failure paths
Seam:                         Parameters, ports, adapters, or fakes
Refactoring step:             One named structural change
Caller migration:             Which callers move in this step
Verification:                 Unit, integration, contract, E2E
Rollback:                     How to revert to a safe state
Acceptance:                   Evidence the goal was achieved
Remaining debt:               Follow-ups, owners, and triggers
```

## Key Takeaways

**Refactor legacy code safely by locking behavior, creating necessary seams, changing one responsibility at a time, and verifying immediately after every step.** Start with a concrete problem; inspect callers, contracts, data, and side effects; write characterization tests before moving logic; separate pure calculations from I/O; migrate callers incrementally; preserve ordering and semantics; and delete legacy paths only once zero consumers are confirmed. Apply unit, integration, contract, and end-to-end tests at their proper layers. Structure diffs and commits so every step is reviewable and reversible. Success is not a quick rewrite or fewer lines of code, but **having evidence on every small change that behavior is protected and the structure is easier to evolve**.
