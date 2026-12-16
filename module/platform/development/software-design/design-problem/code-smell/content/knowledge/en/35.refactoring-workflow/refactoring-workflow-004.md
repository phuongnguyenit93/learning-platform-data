# Making Small Steps and Keeping Code in a Verifiable State

A team needs to extract pricing logic from `OrderService`. Their initial plan is a large pull request: rename classes, move methods, swap the repository, modify the API, and update many tests all at once. When tests fail, the team cannot tell whether the bug comes from a business rule change, data mapping, or side-effect ordering. Review and rollback are also difficult because many kinds of changes were mixed into one diff.

A safe refactoring workflow breaks work into **small steps with clear goals**, keeping the system in a buildable, testable, and reviewable state after each step. Each step produces an understandable change: protect behavior first, create a seam, move code, migrate callers, and finally remove the old path when no longer used.

This lesson belongs to the **Refactoring Workflow** chapter of the Code Smell module. We will practice slicing refactorings, identifying invariants to preserve, using tests and Git checkpoints, reading diffs, handling failures and rollbacks, and separating pure refactoring from behavior changes. The goal is for every step to be independently verifiable with a clear path back.

**Small steps do not mean creating lots of tiny broken commits or one-line methods.** A good step has a single design intent, a reasonable review scope, and a verifiable state.

## Learning Objectives

After this lesson, you can:

1. Identify behaviors and invariants to preserve before changing structure.
2. Break a large refactoring into small slices along dependencies and boundaries.
3. Use characterization tests, unit tests, and integration tests to protect behavior.
4. Keep code buildable and testable after every meaningful step.
5. Read diffs and catch unintended changes.
6. Use Git checkpoints, reverts, and controlled rollbacks.
7. Distinguish refactoring from bug fixes, feature changes, and migrations.
8. Decide to continue, stop, fix, or revert when a step fails verification.

## 1. Defining a Verifiable Refactoring Step

A refactoring step should have four parts:

- **Intent:** What structure needs to change and why?
- **Scope:** Which classes, methods, modules, and callers are affected?
- **Behavior to preserve:** Which outputs, invariants, errors, and side effects must not change?
- **Evidence:** Which tests, builds, diffs, or dependency checks confirm the result?

Example:

> Intent: decouple Payment SDK mapping from `PlaceOrder`.
>
> Scope: add `PaymentPort` and `LegacyPaymentAdapter`, migrate one existing call path.
>
> Behavior to preserve: same account, amount, idempotency key; decline still does not produce a success receipt.
>
> Evidence: adapter contract tests, use case tests, and a diff limited to the payment boundary.

This definition helps reviewers understand why the step exists and how to evaluate it.

### 1.1. One step does not necessarily equal one commit

One step might take several commits for easier review, or one commit might contain a small, complete structural change. What matters is that the post-step state can be understood, verified, and integrated.

Avoid slicing so finely that individual commits fail to build or leaving code in a prolonged half-migrated state.

### 1.2. A step should have completion criteria

Examples:

- code compiles;
- relevant tests pass;
- public behavior is unchanged;
- dependency direction is valid;
- no callers remain on the old path within the migrated scope;
- diff contains no formatting noise or unrelated file edits.

Not every step needs the full test suite; choose verification proportional to risk and affected dependencies.

## 2. Start with the Behavior to Protect

Before moving code, determine what the system currently commits to.

For an order placement use case, you may need to preserve:

1. Valid input produces the exact total amount.
2. Discount does not exceed subtotal.
3. Payment decline does not mark the order as paid.
4. Repository persists only states consistent with the payment outcome.
5. Notifications are sent under specified conditions.
6. Retries do not create duplicate charges under the existing idempotency contract.

Do not infer behavior solely from code if business requirements or API contracts document otherwise. If you spot an existing bug, record it separately rather than silently fixing it during refactoring.

### 2.1. Characterization tests

When legacy code lacks tests, characterization tests record current behavior for important cases. These tests help separate structural changes from behavioral changes.

~~~typescript
it("keeps the current total for a valid order", () => {
  const result = pricing.calculate({
    subtotal: 1000,
    taxRate: 0.1,
    discount: 50
  });

  expect(result.total).toBe(1050);
});
~~~

Expected values must be verified against contracts or accepted behavior. Do not copy results blindly from the implementation without checking, because tests could freeze a bug.

### 2.2. Cover critical error paths

Happy paths are not enough when use cases have side effects. Add cases for invalid input, payment decline, timeout, persistence failure, and notification failure when those scenarios are in scope.

You do not need to test every hypothetical combination. Pick cases that can alter state or cause significant consequences.

### 2.3. Identify invariants

An invariant is something that must always hold at a boundary. Examples:

- total is non-negative;
- discount does not exceed subtotal;
- `Paid` state is persisted only after payment confirmation;
- `NonBlankName` does not contain whitespace-only strings.

Document invariants before changing structure so reviewers know what must be preserved.

## 3. Slice Refactoring Along Dependencies

Suppose `OrderService` calculates pricing, calls a payment SDK, executes SQL, and sends email. You do not need to move everything at once.

~~~mermaid
flowchart TD
  A["Record behavior and tests"] --> B["Extract pricing policy"]
  B --> C["Create PaymentPort and adapter"]
  C --> D["Switch callers to port"]
  D --> E["Extract repository boundary"]
  E --> F["Extract notification if it has its own owner"]
  F --> G["Remove old path once no callers remain"]
  G --> H["Re-evaluate dependencies and metrics"]
~~~

This sequence is illustrative. The actual order depends on dependencies, risk, and how the application is wired.

### 3.1. Pick slices with clear boundaries

A good slice typically does one of the following:

- introduce a new contract without changing callers yet;
- switch one caller to the new contract;
- move one group of behaviors sharing an owner;
- replace one concrete dependency;
- delete an old path proven to be unused.

Do not bundle policy changes, database schemas, and public API changes into one slice if they can be handled separately.

### 3.2. Prefer reversible changes

Adding a compatibility adapter or wrapper is usually easier to roll back than deleting an old API immediately. Migrating one caller at a time also pinpoints errors faster than migrating dozens of callers simultaneously.

Temporary wrappers need a removal plan. Keeping both paths forever can leave the system with two contracts to maintain.

## 4. Before-Refactoring Example: Multiple Responsibilities in One Service

Suppose `OrderService` uses pricing logic and the SDK directly:

~~~typescript
interface PaymentSdk {
  charge(input: {
    account_ref: string;
    amount: number;
    request_key: string;
  }): Promise<{
    status: "accepted" | "declined";
    reference?: string;
  }>;
}

interface SqlClient {
  execute(sql: string, params: unknown[]): Promise<void>;
}

class OrderService {
  constructor(
    private readonly paymentSdk: PaymentSdk,
    private readonly sql: SqlClient
  ) {}

  async place(order: {
    id: string;
    accountRef: string;
    subtotal: number;
    discount: number;
  }, requestKey: string): Promise<void> {
    const total = order.subtotal - order.discount;

    const payment = await this.paymentSdk.charge({
      account_ref: order.accountRef,
      amount: total,
      request_key: requestKey
    });

    if (payment.status !== "accepted" || !payment.reference) {
      throw new Error("PAYMENT_NOT_ACCEPTED");
    }

    await this.sql.execute(
      "INSERT INTO orders (id, total, payment_ref) VALUES (?, ?, ?)",
      [order.id, total, payment.reference]
    );
  }
}
~~~

This example simplifies pricing and persistence. Real systems need to define currency/rounding, validation, transactions, idempotency, and failure handling. Do not treat this snippet as a complete production design.

## 5. Slice 1: Protect Behavior Before Moving Code

Write tests for payment requests, declines, missing-reference responses, and persistence:

~~~typescript
it("does not persist an order when payment is declined", async () => {
  const events: string[] = [];

  const paymentSdk: PaymentSdk = {
    charge: async () => ({ status: "declined" })
  };

  const sql: SqlClient = {
    execute: async () => {
      events.push("persist");
    }
  };

  const service = new OrderService(paymentSdk, sql);

  await expect(service.place({
    id: "O-1",
    accountRef: "A-1",
    subtotal: 100,
    discount: 0
  }, "REQ-1")).rejects.toThrow("PAYMENT_NOT_ACCEPTED");

  expect(events).toEqual([]);
});
~~~

The test protects side effects: a decline must not record an order as a successful payment. If the current contract allows persisting a `Pending` order, the expected result must reflect that state.

**Checkpoint 1:** key behavioral tests have run on the old implementation and expectations are verified.

## 6. Slice 2: Create a Port and Adapter Without Changing the Workflow

Create a contract using application terminology:

~~~typescript
type ChargeRequest = {
  accountRef: string;
  amount: number;
  idempotencyKey: string;
};

type ChargeReceipt = {
  reference: string;
};

interface PaymentPort {
  charge(request: ChargeRequest): Promise<ChargeReceipt>;
}
~~~

The adapter translates between the internal contract and the SDK:

~~~typescript
class LegacyPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: PaymentSdk) {}

  async charge(request: ChargeRequest): Promise<ChargeReceipt> {
    const response = await this.sdk.charge({
      account_ref: request.accountRef,
      amount: request.amount,
      request_key: request.idempotencyKey
    });

    if (
      response.status !== "accepted" ||
      typeof response.reference !== "string" ||
      response.reference.trim() === ""
    ) {
      throw new Error("PAYMENT_NOT_ACCEPTED");
    }

    return { reference: response.reference };
  }
}
~~~

In this slice, add the adapter and test mapping. You do not need to change all callers yet. This creates an independently verifiable boundary.

~~~typescript
it("maps the application request to the SDK contract", async () => {
  const received: unknown[] = [];

  const sdk: PaymentSdk = {
    charge: async input => {
      received.push(input);
      return { status: "accepted", reference: "PAY-1" };
    }
  };

  const adapter = new LegacyPaymentAdapter(sdk);

  await expect(adapter.charge({
    accountRef: "A-1",
    amount: 100,
    idempotencyKey: "REQ-1"
  })).resolves.toEqual({ reference: "PAY-1" });

  expect(received).toEqual([{
    account_ref: "A-1",
    amount: 100,
    request_key: "REQ-1"
  }]);
});
~~~

**Checkpoint 2:** adapter contract tests pass; decline and missing-reference responses are tested.

## 7. Slice 3: Switch One Caller to the Port

Update the use case constructor to accept `PaymentPort`. Keep the workflow and persistence data as before:

~~~typescript
class OrderServiceAfter {
  constructor(
    private readonly payment: PaymentPort,
    private readonly sql: SqlClient
  ) {}

  async place(order: {
    id: string;
    accountRef: string;
    subtotal: number;
    discount: number;
  }, requestKey: string): Promise<void> {
    const total = order.subtotal - order.discount;

    const receipt = await this.payment.charge({
      accountRef: order.accountRef,
      amount: total,
      idempotencyKey: requestKey
    });

    await this.sql.execute(
      "INSERT INTO orders (id, total, payment_ref) VALUES (?, ?, ?)",
      [order.id, total, receipt.reference]
    );
  }
}
~~~

The composition root wires up the adapter:

~~~typescript
const paymentPort = new LegacyPaymentAdapter(paymentSdk);
const orderService = new OrderServiceAfter(paymentPort, sqlClient);
~~~

The caller knows nothing about `account_ref`, `request_key`, or response `status`. The adapter owns that mapping.

**Checkpoint 3:** use case tests pass with a fake `PaymentPort`; adapter tests pass with a fake SDK; required integration tests still run against an appropriate provider environment.

## 8. Next Slice: Extract Repository If Supported by Evidence

If SQL is leaking into the use case and the schema changes independently, you can create:

~~~typescript
interface OrderRepository {
  save(order: {
    id: string;
    total: number;
    paymentReference: string;
  }): Promise<void>;
}
~~~

Then move SQL mapping into `SqlOrderRepository`. Do not create a repository abstraction just to rename a single call if there is no clear boundary or testability benefit.

Extracting the repository is a separate slice because it has its own contract and failure modes. Test the mapping with database integration tests when you need to verify schema, transactions, and constraints.

## 9. Keep Code Buildable and Testable

| Check | Purpose |
| --- | --- |
| Format/lint | Catch syntax/style issues per project rules |
| Type check/compile | Catch incompatible contracts and types |
| Unit tests | Protect policies and small logic |
| Contract tests | Protect ports/adapters |
| Integration tests | Protect database/provider wiring |
| Targeted regression tests | Protect affected flows |
| Full suite | Broad verification before merge/release |
| Static analysis | Check dependencies and metrics after changes |

Not every slice needs the full suite, but before integrating or releasing, run the check set required by project policy.

Avoid prolonged half-migrated states where some callers use the port, others call the SDK directly, the two paths have differing mappings, and tests only cover the new path. If migration spans multiple PRs, document migrated callers, remaining callers, owners, and removal criteria for the old path.

A green build proves compilation and configured checks ran and passed; it does not by itself prove all behavior is right. Inspect test results, diffs, contracts, and related side effects.

## 10. Use Git Checkpoints and Diffs to Preserve Reversibility

Before a refactoring slice:

1. Check the working tree and existing changes.
2. Do not overwrite or delete out-of-scope work.
3. Create commits/checkpoints per team workflow when appropriate.
4. Make one well-scoped change.
5. Inspect `git diff` and check for unintended files.
6. Run corresponding tests.
7. Commit when the step is meaningful and the state meets team criteria.

Illustrative commands:

~~~bash
git status --short
git diff --stat
git diff --check
git diff
git add path/to/changed-files
git commit -m "Extract payment adapter"
~~~

These commands are examples; follow repository branch, staging, and commit policies. Never run `git reset --hard`, `git clean`, or destructive working-tree commands to handle a failed refactor.

### 10.1. Revert vs. reset

- `git revert` creates a new commit reversing a recorded commit, suitable for shared history.
- `git reset` moves `HEAD` and may alter staging/working tree; use only when scope and team policy are clear.
- `git restore` discards file edits; do not run it on someone else's work.
- Stash is no substitute for understanding working tree state and can obscure where changes originated.

Choose Git operations according to repository state and collaboration workflow. Never use aggressive cleanup commands before identifying which files belong to you.

### 10.2. Rolling back code does not roll back data

If a refactor includes schema migrations or side-effect changes, reverting source code may not restore data. You need backward-compatible migrations, backup/restore plans, or forward fixes according to a confirmed strategy.

## 11. When a Checkpoint Fails

~~~mermaid
flowchart TD
  A["A step fails"] --> B["Classify failure"]
  B --> C{"Behavior contract broken?"}
  C -->|Yes| D["Fix regression or revert change slice"]
  C -->|No| E{"Test locks implementation?"}
  E -->|Yes| F["Rewrite test against contract"]
  E -->|No| G["Check environment, fixtures, tooling, and dependencies"]
  D --> H["Re-run tests and review diff"]
  F --> H
  G --> H
  H --> I{"Passing and root cause understood?"}
  I -->|Yes| J["Proceed to next slice"]
  I -->|No| K["Stop, narrow scope, or roll back"]
~~~

Failure classification:

- **Behavior regression:** output, invariant, error, or side effect changed unintentionally.
- **Brittle test:** assertions lock private methods or internal layout.
- **Contract mismatch:** adapter and caller disagree on request/response semantics.
- **Environment failure:** database, test service, or configuration unavailable.
- **Flaky test:** timing, randomness, or shared state causes non-deterministic results.
- **Build/config failure:** wrong imports, types, packages, or generated artifacts.

Only update expectations when the contract actually changes and that change is approved. Never label a regression as a brittle test just because it blocks a refactor.

Stop the current slice when the failure cause is not yet understood, the diff contains out-of-scope edits, critical behavior cannot be verified, a migration is incompatible, side effects may have occurred in an unclear state, or rollback is unsafe.

## 12. Distinguish Refactoring from Behavior Changes

| Change type | Example | How to handle |
| --- | --- | --- |
| Refactoring | Move SDK mapping into adapter, preserve request/response contract | Existing tests continue protecting behavior |
| Bug fix | Do not save order when payment declines | New tests describe correct behavior |
| Feature change | Add a new payment method | New contract and acceptance criteria |
| Migration | Change schema or persisted data format | Migration/compatibility tests |
| Operational change | Add retry or timeout policy | Retry, idempotency, and failure-window tests |

When combining them is unavoidable, split commits or review sections when possible. State clearly which behaviors are preserved and which ones change.

Characterization tests record the status quo, not turn every existing quirk into correct behavior. When finding a bug, verify expected behavior against requirements and create separate tests for the bug fix; do not freeze bugs with characterization tests.

## 13. Managing Side Effects and Failure Windows

Example:

1. Payment provider captures charge successfully.
2. Database save fails.
3. Use case throws an error.
4. Caller retries and risks charging a second time.

Extracting an adapter does not automatically solve consistency. You need to understand idempotency contracts, transaction states, reconciliation, compensation, or outbox patterns if the system requires them.

Similarly, if the order is saved but sending email fails, retrying the entire use case may duplicate payment or insert. Separating notification workflows may be a separate architectural change needing its own specification and tests.

Never declare transactions safe just because a port/repository was extracted.

## 14. Reviewing Each Change Slice

Reviewers should be able to answer:

- What root cause does this step address?
- Which behaviors must be preserved?
- Does any public contract change?
- Which callers migrated and which have not?
- Is dependency direction better?
- Which tests protect outputs, errors, and side effects?
- Are there unrelated files or formatting noise in the diff?
- Are there migration or rollback risks?
- What does the next step depend on?

Avoid mixing renames, repo-wide formatting, line-ending changes, and logic moves in the same diff when possible. Use rename detection, split commits, or separate PRs so reviewers can inspect structural moves and logic changes independently.

If you spot another smell along the way, file an issue or make a separate slice. Unrelated edits increase blast radius and make locating failure causes harder.

## 15. Checklist Before Moving to the Next Slice

- Are the step's intent and scope clear?
- Are the behaviors/invariants to preserve identified?
- Do test expectations come from independent, reliable sources?
- Does the diff contain only relevant changes?
- Does code compile and do appropriate checks pass?
- Are test failures classified and understood?
- Have public APIs and consumer compatibility been considered?
- Are side effects/failure windows protected?
- Is there an appropriate Git/checkpoint state?
- Is rollback safe for both code and data?
- Can this step be reviewed independently?
- Does the next step have clear dependencies without stacking unverified changes?

## 16. Case Exercises

### Case A — One PR modifying 30 files

A team splits pricing, swaps the payment SDK, migrates the schema, and updates email templates in one PR. Many tests fail and the root causes are hard to isolate.

**Analysis approach:** Split along boundaries and contracts. Protect behavior first, separate pricing/payment/persistence into distinct slices, and give the migration a compatibility plan.

### Case B — Extract Method breaks tests

A test calls private `calculateTax`. After moving the logic into a pure function in the pricing module, the test cannot find the method.

**Analysis approach:** If the contract is total/tax amounts, verify outputs and edge cases through the public policy. Do not keep a private API solely for tests to keep calling it.

### Case C — Tests pass yet payment is duplicated

Unit tests only assert the total amount. Refactoring accidentally calls `PaymentPort` twice.

**Analysis approach:** This is a side-effect regression. Add interaction assertions on `PaymentPort` for charge count per contract, and test idempotency/retry behavior.

### Case D — Build green yet migration incompatible

New code compiles, but older application instances cannot read the schema after migration.

**Analysis approach:** Building does not test compatibility. Separate migration steps, define deploy ordering, use an expand/contract strategy, and test read/write compatibility across versions.

### Case E — Rollback after email already sent

A refactor triggers notifications earlier. Code is later reverted, but the email has already been sent.

**Analysis approach:** Reverting source does not undo side effects. Specify timing, idempotency, and compensation; test event/notification ordering.

### Case F — Working tree contains someone else's edits

During refactoring, you discover a test file was already modified by another contributor.

**Analysis approach:** Do not reset or overwrite. Preserve those edits and coordinate through review; scope your patch strictly to your assigned area.

### Case G — A slice cannot build on its own

The team adds an interface without updating implementations, leaving all callers uncompilable for multiple commits.

**Analysis approach:** Pick a step that introduces a compatibility adapter/wrapper to stay integratable, or use appropriate branch/PR sequencing. Avoid leaving broken builds for long periods.

### Case H — Characterization test records an old bug

A test shows that a payment decline still saves the order as `Paid`. The team plans to keep the old expectation because the goal is refactoring.

**Analysis approach:** Distinguish current behavior from contract-correct behavior. Create an approved bug fix and separate expected-behavior test; do not freeze bugs in characterization tests.

### Case I — Refactor reduces method complexity

A 100-line method is split into ten helpers without changing ownership, dependencies, or testability.

**Analysis approach:** Examine the meaning of each helper. If it only shuffles code around and increases indirection, the refactor has not improved design. Evaluate the whole module, not just the original method's metrics.

### Case J — Out-of-scope smell spotted

While extracting `PaymentAdapter`, a reviewer spots an API returning an ambiguous empty string.

**Analysis approach:** File a separate issue unless it is a direct prerequisite. Do not expand the current slice so payment contracts and lookup APIs get tangled together.

## Conclusion

Safe refactoring is carried out in steps with clear intent, scope, behavior to preserve, and verification evidence. Testing before moving code, creating boundaries, switching callers incrementally, reading diffs, and keeping code buildable/testable shrink the blast radius and keep errors close to their cause.

Use checkpoints and Git to maintain reversibility, remembering that reverting code does not undo migrations or external side effects. When tests fail, classify regressions, brittle assertions, contract mismatches, and environment failures before deciding to fix, stop, or roll back.

**A good refactoring step is small enough to review, complete enough to verify, and safe enough to advance or turn back without losing control of behavior.**
