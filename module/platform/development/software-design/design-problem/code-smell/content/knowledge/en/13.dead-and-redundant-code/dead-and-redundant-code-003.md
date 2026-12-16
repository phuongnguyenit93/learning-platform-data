# Distinguishing Not Directly Called from Actually Unused

When searching for a function name in a project, you see **nowhere that writes a call `someFunction(...)`**. Is that function *dead code* and safe to delete? The answer is **not yet conclusive**: the function might be passed as a callback, registered in an event registry, invoked by a framework via routing, called by a plugin by name, or called by library users outside the repository.

Conversely, a function with many references can still have no practical effect if every path to it is impossible under supported product configurations. A piece of code can also be **executed yet redundant** because nobody uses its result and it has no observable side effects. To clean up properly, those cases must be distinguished.

In the **Dead and Redundant Code** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, this lesson focuses on evaluating **not directly called** versus **actually unused**, verifying with context, call graphs, tests, configurations, and runtime evidence. This is part of the diagnostic mindset for code smells such as *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy*, and *Shotgun Surgery*: identifying responsibility and maintainability risks and then choosing a verified refactoring step, rather than deleting mechanically based on name-search counts.

**Learning objective:** distinguish *unreferenced*, *unreachable*, *dead*, and *redundant*; recognize multiple forms of indirect usage; select appropriate evidence to confirm code is genuinely no longer needed; and delete or simplify code within safe bounds without breaking public contracts.

## 1. Four Concepts to Keep Separate

The terms "unused," "uncalled," and "dead code" are often mixed up in code reviews. Express them more precisely:

| Concept | Practical Meaning | Example | What **Cannot** Yet Be Inferred |
| --- | --- | --- | --- |
| **No direct calls** | No call by name, such as `calculateFee(...)`, found in the searched code area. | `handler` is passed to `register("paid", handler)`. | Cannot conclude the function never runs. |
| **No static references** | IDE/analyzer finds no usages of the symbol within its analyzed scope. | Exported function resolved by a framework via a string config. | Does not rule out dynamic calls or external clients. |
| **Unreachable** | A branch or statement cannot be executed under defined conditions/execution paths. | Statement placed after an unconditional `return` in the same branch. | Does not prove other functions in the same file are also unused. |
| **Dead / actually unused** | Through analysis of contracts, entry points, and supported environments, the code is no longer needed for behavior that must be maintained. | Old private function with no references, registrations, dynamic calls, API membership, or initialization side effects. | Should not assert with certainty without checking sufficient scope. |
| **Redundant** | Code can run, yet can be removed or simplified while keeping observable behavior. | `if/else` branches returning the exact same pure expression. | "Looking similar" does not prove two branches are equivalent. |

The key point is that **negative evidence is scoped**. Not seeing a call in the current file only proves what was searched in that file. Not seeing one across the whole repository only speaks to code the tool can observe: plugins, configs, reflection, external clients, and uninspected environments may sit outside that scope.

### Comparing Scenarios

- `function legacyFormat(...)` is not exported, referenced, or registered: **dead code candidate**, though boundaries and tests should still be checked before deleting.
- `function onOrderPaid(...)` is only passed to an event registry: **used indirectly**, not dead code.
- `export function parseLegacyPayload(...)` has no internal callers: may still be a **package API** used by other applications.
- An `if (false) { ... }` branch in a specific build: **cannot run in that build**, but other build/feature flag configurations must be considered.
- Two branches `if (valid) return price; else return price;`: both may run, yet **the conditional check may be redundant** if `valid` is a pure computation that does not throw errors or cause side effects and is not involved in another mechanism.

No direct call is **a signal to investigate**, not the definition of dead code.

## 2. By What Paths Can a Function Be Used?

To evaluate accurately, trace from **entry points**—where the system starts execution or where an external actor can call in—and follow usage relationships, including dynamic ones.

| Usage Path | Description | Common Example |
| --- | --- | --- |
| **Direct call** | A function is invoked by symbol name. | `calculateTotal(cart)`. |
| **Referenced as a value** | Function is passed, returned, placed in an object or list. | `items.map(normalizeItem)`, `button.onClick = submitOrder`. |
| **Callback/event registration** | System stores the reference and invokes it later on an event. | `bus.on("order.paid", handlePaid)`. |
| **Dependency injection** | Container instantiates or selects an implementation via token/config. | Registering `PaymentGateway` and resolving it when handling a request. |
| **Reflection/dynamic lookup** | Symbol, property, route, or action name is looked up at runtime. | `handlers[message.type](message)`. |
| **Framework convention** | Framework discovers classes, methods, annotations, or files by convention. | HTTP route, command handler, scheduled job, lifecycle hook. |
| **Module side effect** | Merely importing the module runs initialization/registration code. | `import "./registerMetrics"`. |
| **API/public contract** | Code is used by another library or service outside the search scope. | Function exported from a package, HTTP endpoint, message consumer. |
| **External config and data** | A key in a config file, database, or message leads to a handler. | Task name from a scheduler, template, or action selected by string. |

A project can use multiple mechanisms simultaneously. Thus, "Find All References" is a good starting point, yet **does not replace understanding how the application boots and registers capabilities**.

### Entry Points Must Be Identified First

In a web application, entry points may be HTTP routes, event consumers, cron jobs, or CLI commands; in a package, **public exports** are what outsiders can call. In a framework, a method named `execute` or `handle` may be invoked by convention with no direct calls in the repository.

Without knowing **the supported entry points and environments**, we do not know the domain required to assert a piece of code cannot be used.

## 3. Example: Nobody Calls `handlePaidOrder(...)` Directly, Yet It Still Runs

Suppose a service receives payment events from a queue. The event name arrives in the message; the dispatcher looks up a handler table at runtime.

### 3.1. Registering a Handler by Function Reference

```ts
type OrderEvent = Readonly<{
  orderId: string;
  customerEmail: string;
}>;

type OrderEventType = "order.paid" | "order.cancelled";
type OrderHandler = (event: OrderEvent) => Promise<void>;
type HandlerTable = Partial<Record<OrderEventType, OrderHandler>>;

type SendReceipt = (email: string, orderId: string) => Promise<void>;

export function createOrderHandlers(
  sendReceipt: SendReceipt
): HandlerTable {
  async function handlePaidOrder(event: OrderEvent): Promise<void> {
    await sendReceipt(event.customerEmail, event.orderId);
  }

  return {
    "order.paid": handlePaidOrder,
  };
}

export async function dispatchOrderEvent(
  handlers: HandlerTable,
  type: OrderEventType,
  event: OrderEvent
): Promise<void> {
  const handler = handlers[type];
  if (handler) {
    await handler(event);
  }
}
```

Searching for the string `handlePaidOrder(` may find only **the function declaration**. Nowhere directly calls `handlePaidOrder(event)`. However:

1. `createOrderHandlers` defines `handlePaidOrder` and places it as a **value** under the key `"order.paid"`.
2. The consumer receives the event type as `type`, such as `"order.paid"`.
3. `dispatchOrderEvent` looks up `handlers[type]`, then invokes it through the `handler` variable.
4. As a result, a receipt email is sent through the `sendReceipt` dependency.

The function **has no direct call by name**, yet **has a clear execution path**. Deleting the function would strip `"order.paid"` events of receipt-sending behavior; this is not caught simply by counting call-syntax strings.

### 3.2. Tests Proving the Indirect Usage Path

```ts
import { expect, it, vi } from "vitest";
import { createOrderHandlers, dispatchOrderEvent } from "./order-events";

it("order.paid event calls handler despite no direct call", async () => {
  const sendReceipt = vi.fn(async (_email: string, _orderId: string) => {});
  const handlers = createOrderHandlers(sendReceipt);

  await dispatchOrderEvent(handlers, "order.paid", {
    orderId: "ORD-42",
    customerEmail: "buyer@example.test",
  });

  expect(sendReceipt).toHaveBeenCalledOnce();
  expect(sendReceipt).toHaveBeenCalledWith(
    "buyer@example.test",
    "ORD-42"
  );
});

it("an unregistered event does not arbitrarily send a receipt", async () => {
  const sendReceipt = vi.fn(async (_email: string, _orderId: string) => {});

  await dispatchOrderEvent(
    createOrderHandlers(sendReceipt),
    "order.cancelled",
    { orderId: "ORD-43", customerEmail: "buyer@example.test" }
  );

  expect(sendReceipt).not.toHaveBeenCalled();
});
```

These tests use **Vitest** and assume both functions are exported from `order-events.ts`. This is a unit-level test of the dispatcher and handler, not a replacement for integration tests confirming the consumer actually receives messages from the broker and initializes the handler table as in production.

**Distinction to keep:** a static reference like `"order.paid": handlePaidOrder` can be found by an IDE if searching for **all references**, not just the call syntax `handlePaidOrder(`. But with reflection or function names appearing in external config, even "Find All References" can miss them. The right kind of evidence must be chosen.

## 4. Cases Without Direct Calls That Must Not Be Deleted

### 4.1. HTTP Routes and Framework Conventions

```ts
async function getOrderStatusRoute(request: Request): Promise<Response> {
  // Read order from request...
  return new Response("ok");
}

export const routes = {
  "GET /orders/:id/status": getOrderStatusRoute,
};
```

In this registry example, the router/framework can access `routes[routeKey]` when a request arrives. There is no direct `getOrderStatusRoute(request)` call in application code, yet the route remains **a valid entry point**. In other frameworks, routes may also be discovered via decorators, annotations, filenames, or metadata; how discovery works must be verified in the actual framework used by the system.

Do not delete a route just because internal tests do not call it. Inspect the routing table, API documentation, contract tests, traffic, and external clients.

### 4.2. Public Library Exports

```ts
// public-api.ts
export function parseReceiptId(raw: string): string {
  if (raw.trim().length === 0) {
    throw new Error("Receipt ID cannot be empty");
  }
  return raw.trim();
}
```

Finding no callers in the repository **does not prove an export is unused**. A package may be imported by many other projects. Deleting `parseReceiptId` can break backward API compatibility; review public exports, releases, users, deprecation plans, and versioning.

Even without recent traffic, an API rarely used for incident handling or historical data can still belong to the product contract. **Not observed** does not mean **nobody depends on it**.

### 4.3. Lifecycle Hooks, Scheduled Tasks, and Rarely Run Jobs

An `onShutdown` method is invoked by the runtime when stopping the process; a `reconcileYearEnd` job runs only at year-end. Coverage reports from a daily test suite or telemetry over a few days may show zero even when these pieces are critical.

When investigating, review **schedules, configs, deployment environments, triggers, and rare events**. Test failure paths and periodic operations separately if they belong to the contract.

### 4.4. Modules Imported for Side Effects

```ts
// entrypoint.ts
import "./register-metrics";
```

A module may register metrics, polyfills, or plugins upon import. Removing the import because no named symbol appears used can wipe out initialization behavior. When considering tree-shaking or removing imports, confirm **whether the module has side effects**, bundler settings, and actual build output. Do not assume every unnamed import is redundant.

### 4.5. Used at Compile Time Without Runtime Calls

A `type` or `interface` imported solely via `import type` does not exist as a runtime function, yet remains part of **the TypeScript contract**. Deleting a type because "there are no calls" is a conceptual mistake. If a type is genuinely unreferenced anywhere within maintained contracts, it can be cleaned up separately after checking.

## 5. Referenced Code Can Still Be Practically Unused

Finding references does not prove code is live either. The crux is whether there is a **feasible path from an entry point** across supported configurations and environments.

### 5.1. Branch Unreachable Under Fixed Configuration

```ts
function calculateHandlingFeeVnd(
  amountVnd: number,
  useOldRule: boolean
): number {
  if (useOldRule) {
    return amountVnd >= 300_000 ? 0 : 30_000;
  }
  return amountVnd >= 500_000 ? 0 : 30_000;
}

const feeVnd = calculateHandlingFeeVnd(420_000, false);
```

In the **specific call** above, the old rule branch does not run. Yet the function still permits `useOldRule = true`. If another caller, deployment config, or feature flag can enable the old branch, **it must not be deleted simply because current tests always pass `false`**.

Once it is verified that all supported entry points **always use the new policy**, no clients depend on the old parameter, and owners confirm the old branch is retired, we can plan to simplify:

```ts
function calculateHandlingFeeVnd(amountVnd: number): number {
  return amountVnd >= 500_000 ? 0 : 30_000;
}
```

This is a **function signature change**, so callers must be updated or compatibility maintained per the API scope. If the old branch is still permitted by contract, deletion is no longer a behavior-preserving refactoring.

### 5.2. Side Effects of Conditions and Calls

Do not optimize away a branch just because two `return` statements match while ignoring a condition with side effects:

```ts
function notifyAndCheck(): boolean {
  auditAttempt(); // Has an observable side effect.
  return true;
}

function decidePrice(priceVnd: number): number {
  if (notifyAndCheck()) {
    return priceVnd;
  }
  return priceVnd;
}
```

In `decidePrice`, both paths return the same value, yet the condition `notifyAndCheck()` also calls `auditAttempt()`. Replacing the entire function with `return priceVnd` would **drop the side effect** and alter the contract.

Only when the condition is **pure** and cannot throw errors or alter meaningful evaluation order is an `if/else` with identical branches a simplification candidate. **Redundant** code must be determined by **observable behavior**, not solely by final return value.

### 5.3. Unreachable Code, Yet Deletion Still Has Scope

```ts
function doubleIfPositive(value: number): number {
  if (value <= 0) return 0;
  return value * 2;
  // The line below cannot run in this synchronous flow:
  // console.log("processed", value);
}
```

Here the `console.log` line is **already commented out**, so it does not run for that reason, and should not be used as the sole example of unreachable code. A genuine example of code after `return` in the same path:

```ts
function amountWithFee(amountVnd: number): number {
  return amountVnd + 30_000;
  const diagnostic = "unreachable";
  // The statement initializing diagnostic cannot be executed.
}
```

Some TypeScript/linter configurations can report unreachable code. Cleaning up unreachable statements is typically straightforward, though you should check build tools, directives, or generators and ensure no other conditions/`return` statements are inadvertently changed during the edit.

## 6. Distinguishing Dead Code and Redundant Code

These two issues are often mentioned together, yet they are not the same:

| Situation | Does It Run? | When Can It Be Cleaned Up? |
| --- | --- | --- |
| Private function with no callers/registries/reflection paths and not part of API | Based on current evidence, no path exists | Once entry points, configs, tests, and required dependencies have been checked. |
| Branch always `false` in one build, yet enabled in another build | May run in other environments | Remove only if the branch falls outside all supported configurations/contracts. |
| Pure condition with two identical branches | Runs | Can simplify if it does not alter values, errors, or meaningful evaluation order. |
| Intermediate result computed but never used | Runs the computation | Must check whether computation has side effects, throws errors, or consumes resources. |
| Event handler function registered in a table | May run when the event arrives | **Do not delete** just because there is no call by name. |
| Exported function in a public package | May be called by external callers | Change/delete only per public compatibility strategy. |

### A Justified Simplification

```ts
type PaymentStatus = "pending" | "paid" | "failed";

function isPaid(status: PaymentStatus): boolean {
  if (status === "paid") {
    return true;
  }
  return false;
}
```

Here the condition only compares an existing string value and both branches return a boolean. It can be written as:

```ts
function isPaid(status: PaymentStatus): boolean {
  return status === "paid";
}
```

The latter still returns `true` only when `status` is `"paid"`. This is **simplifying redundant code**, not deleting a dead function. If the check were a call with I/O or side effects, the same reasoning must not be applied solely based on how the two branches look.

### Commented-Out Code Also Differs from Compiled Dead Code

`// oldCalculation()` is not executed by a normal runtime because it sits in a comment. It is a sign of *commented-out code*, which can rely on version history for traceability. A function that still compiles yet has no usage path is a *dead code* candidate. Handling both requires context, yet **execution evidence and deletion risk differ**; in particular, directive comments may still be read by tooling.

## 7. Diagnostic Method from Signal to Conclusion

### Step 1 — State the Suspicion and Scope Precisely

Instead of writing "this function is unused," record: "No **direct calls** found to `legacyReceiptFormatter` in the TypeScript source of the current service; APIs, reflection, and external consumers have not been checked yet." A clearly scoped statement shows reviewers where verification is still needed.

### Step 2 — Identify Entry Points and Related Systems

Specify sources that can trigger logic:

- HTTP/GraphQL/gRPC endpoints and public exports.
- Event buses, message queues, WebSockets, webhooks, and scheduled jobs.
- CLI commands, cron jobs, migrations, installers, lifecycle hooks, or callbacks.
- Dependency injection, plugins, reflection, dynamic imports, string-keyed registration tables.
- Frontends, other libraries, external clients, older versions, and per-environment configs.

List **only mechanisms that actually exist in the product being analyzed**; do not assume every system uses every mechanism.

### Step 3 — Search Both Calls and Value References

Search the entire symbol in the IDE using **Find All References**, including callback passes, property assignments, exports, and registrations. Search by string names used by frameworks, not just `symbol(` syntax. With TypeScript, the analyzer can spot many static references; if the app uses reflection, runtime registries, metadata, or external APIs, add corresponding checks.

**Be careful with unused-export detection tools.** Results depend on entry points, `tsconfig`, monorepo boundaries, package exports, the analyzed file set, and dynamic-call awareness. An "unused" warning is a helpful signal, **not a business verdict**.

### Step 4 — Read Callers, Configurations, and Change History

Inspect registration sites, initialization code, and build/deploy configurations. Look up PRs/issues explaining whether a feature was retired, what owners decided, and whether there is a deprecation schedule. If no source is found, explicitly record what remains uncertain rather than guessing the code is dead.

### Step 5 — Use Tests and Runtime Evidence Properly

Coverage and telemetry help evaluate observed execution paths, yet carry limits:

| Evidence | Conclusion It Can Support | What It Cannot Prove |
| --- | --- | --- |
| No references per IDE | No static users seen within the analyzed project scope. | Does not rule out dynamic calls, plugins, or external clients. |
| 0% coverage in unit tests | That test suite did not run the code snippet. | Does not prove production does not use it. |
| No hits in 7-day traces | No hits recorded in the observed system, environment, and window. | Does not rule out monthly jobs, rare error paths, or sampled telemetry. |
| Contract/API inventory does not list symbol | Not confirmed as part of documented APIs. | Does not rule out unmanaged consumers or old integrations. |
| Owner confirms feature is unsupported | Important business evidence for cleanup. | Does not replace checking all trigger paths and compatibility. |
| Contract, build, and integration tests pass after deletion | Tested behaviors within the defined scope remain unchanged. | Does not prove absolutely that every runtime scenario is covered. |

**Not measured does not mean non-existent.** A disconnect-recovery branch, a year-end procedure, or an API for low-activity clients may not show up in short-term observation data.

### Step 6 — Assess Deletability and Risk Level

If a function is private, pure, unexported, unreferenced, unregistered, and all entry points have been thoroughly surveyed, deletion risk is usually lower than for a handler callable from a message broker or a public API. For payments, permission checks, migrations, and historical data, raise verification rigor accordingly.

### Step 7 — Make a Small Step and Verify

Delete a function confirmed unused or simplify a redundant expression. Then run build/typecheck, relevant behavior and contract tests, review the diff, and confirm no unintended deletion of registrations, side effects, or public exports. **Do not casually alter other business rules during the same cleanup step**.

## 8. Reference Case: A Function That Truly Is a Dead Code Candidate

Suppose an order pricing module still holds a helper calculating shipping fees using an old threshold:

```ts
function legacyShippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 300_000 ? 0 : 30_000;
}

export function shippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}
```

Looking at this file alone, `legacyShippingFeeVnd` **appears unused**. Before deleting, however, check:

1. Is this private helper passed to callbacks, stored in a registry, or used via a special build/codegen path?
2. Does the file contain initialization logic or other side effects? Deleting an entire module differs from deleting a single helper.
3. Does any configuration/branch in still-supported product builds use the old threshold?
4. Do tests and current policies confirm the 500,000 VND threshold applies across relevant entry points?
5. Does removing the function affect typecheck, build, bundles, or public contracts?

Once confirmed that the helper is **not exported, not referenced/registered by any supported mechanism, and carries no remaining contract obligations**, `legacyShippingFeeVnd` can be deleted on its own:

```ts
export function shippingFeeVnd(
  amountAfterDiscountVnd: number
): number {
  return amountAfterDiscountVnd >= 500_000 ? 0 : 30_000;
}
```

This deletion does not alter the active formula. However, if clients once used **a similar export in a public package**, deleting carries different risk even if the current repository has no callers; that is why **private helpers** must be distinguished from **published APIs**.

### Behavior Tests Protecting the Active Path

```ts
import { expect, it } from "vitest";
import { shippingFeeVnd } from "./shipping";

it("preserves exact fee at the new boundary", () => {
  expect(shippingFeeVnd(499_999)).toBe(30_000);
  expect(shippingFeeVnd(500_000)).toBe(0);
  expect(shippingFeeVnd(500_001)).toBe(0);
});

it("preserves results for low values and zero", () => {
  expect(shippingFeeVnd(0)).toBe(30_000);
  expect(shippingFeeVnd(350_000)).toBe(30_000);
});
```

These tests protect **the current rule of the example**, rather than directly proving the old helper is unused. Proving usage requires combining references, entry points, and configuration; tests verify **the behavior to preserve after changes**.

If the 500,000 VND threshold is discovered to be a bug against the specification, changing it back to 300,000 VND is a **bug fix/requirement change**, which should not be mixed into a dead-code cleanup PR.

## 9. A Safe, Verifiable Deletion Workflow

```mermaid
flowchart TD
    A["No direct calls found"] --> B["Find all references, registrations, exports"]
    B --> C["Identify supported entry points and configs"]
    C --> D{"Valid usage path exists?"}
    D -- "Yes" --> E["Keep; clarify contract and test indirect path"]
    D -- "Unclear" --> F["Investigate framework, owners, and external clients"]
    F --> C
    D -- "No, with evidence" --> G["Classify dead vs redundant; assess side effects"]
    G --> H["Add tests/contracts and choose small diff"]
    H --> I["Delete or simplify"]
    I --> J["Typecheck, build, test, review diff"]
    J --> K{"Required behavior preserved?"}
    K -- "No" --> L["Revert and investigate root cause"]
    L --> C
    K -- "Yes" --> M["Record evidence scope and reason in PR"]
```

A short execution checklist:

1. **Describe the finding:** specify the function/branch, where searches ran, and what evidence is still missing.
2. **Define scope:** production, staging, mobile, batch, package consumers, flags, and supported versions.
3. **Trace direct/indirect usage:** call graphs, registries, configurations, public exports, lifecycle hooks.
4. **Confirm behavior to keep:** read contracts, ask owners, review bug history and tests.
5. **Protect behavior:** unit tests, integration/contract tests, and boundary checks proportional to risk.
6. **Make a minimal diff:** remove what is confirmed dead without altering rules currently in force.
7. **Verify:** typecheck/build/test, inspect side effects, cross-check public APIs, and read the diff.
8. **Maintain traceability:** commit/PR states rationale, checked scope, and real decision sources. Committed old code can be viewed via Git; do not keep it commented out in source.
9. **Stop when sufficient:** do not expand into architectural rewrites or clean up everything that "looks rarely run" without evidence.

In large systems, risk can be reduced by **deprecating public APIs first**, monitoring consumers over an appropriate period, and releasing changes per versioning policy. Still, telemetry only supports decisions and is bounded by its observation domain—it is not absolute proof.

## 10. Distinguishing Code Removal from Refactoring and Behavior Changes

| Planned Change | Appropriate Classification | What Needs Verification |
| --- | --- | --- |
| Delete private helper proven to have no usage paths | Dead-code cleanup/behavior-preserving refactoring | Entry points, exports, side effects, and outputs remain unchanged. |
| Merge two pure branches returning the same result | Redundant-code simplification | Condition has no side effects/exceptions worth keeping; identical output. |
| Remove handler solely due to 0% coverage | **Insufficient evidence** | Event registries, rare jobs, environments, external clients. |
| Remove a public export that still has old clients | **API contract change** | Deprecation plan, versioning, migration. |
| Change fee policy while deleting old helper | Bug fix or requirement change | Acceptance tests and approval of the new specification. |
| Remove feature flag branch after rollout ends | Possibly refactoring within a confirmed scope | All environment configs, rollback, callers, contracts. |

**Safe deletion must not lose behavior that needs to be maintained.** Occasionally, investigating "dead code" exposes a feature that was supposed to run yet failed to be registered. In that case, the right action is not deleting the feature, but addressing the **activation-path bug** with separate tests and contracts.

## 11. Common Diagnostic Mistakes

**Relying on string searches for `name(`.`** Misses functions used as values, exports/registries, and property lookups.

**Treating linter unused warnings as absolute verdicts.** Linters mostly see structures they are configured to analyze. A public API or convention-based entry point may have no internal callers.

**Treating 0% coverage as proof of dead code.** Test suites may not exercise error handlers, scheduled jobs, or rare events.

**Confusing "does not run in dev" with "does not run in any release."** Feature flags, per-tenant configs, migrations, and older products may enable different logic.

**Deleting side-effect imports just because there is no named import.** Modules may register plugins, metrics, polyfills, or listeners upon loading.

**Ignoring external contracts.** Deleting exports, routes, or event names can break other consumers even when all tests in the current repository pass.

**Simplifying expressions while dropping side effects.** A condition or intermediate variable may log, emit events, throw errors, or read data at a specific point.

**Mixing dead-code cleanup with bug fixes.** Deleting an old helper while simultaneously changing rounding/thresholds/rules makes it hard to verify which change caused behavioral differences.

**Keeping old code in comments "just in case."** If code is already committed, Git lets you retrieve its contents; if work is still live, track a ticket/branch with a clear owner. Comments are not a rollback strategy.

**Stopping investigation upon finding one reference.** That reference might live inside an unreachable branch or belong only to a test fixture; paths from entry points and real contracts must be examined.

## 12. Practice Exercise: Classifying Three "Uncalled" Functions

Consider code in a hypothetical application:

```ts
type Message = Readonly<{ orderId: string }>;
type AsyncHandler = (message: Message) => Promise<void>;

async function handleOrderCancelled(message: Message): Promise<void> {
  await restoreInventory(message.orderId);
}

export const eventHandlers: Record<string, AsyncHandler> = {
  "order.cancelled": handleOrderCancelled,
};

export function legacyCouponPercent(): number {
  return 5;
}

function unusedLocalFormatter(value: number): string {
  return "OLD:" + String(value);
}
```

Suppose the IDE finds no calls to `handleOrderCancelled(...)`, `legacyCouponPercent()`, or `unusedLocalFormatter(...)`. Yet they differ:

- `handleOrderCancelled` is stored in **eventHandlers**, making it a handler callable by a dispatcher by key.
- `legacyCouponPercent` is a **public export**; whether external consumers still call it is unknown.
- `unusedLocalFormatter` is a **dead-code candidate** once verified to have no references, registrations, side effects, or contracts to preserve.

### Questions

1. Why can we not conclude all three functions are dead code simply by searching for `name(`?
2. What additional sources should be inspected to verify `handleOrderCancelled` can run in production?
3. If the library has published `legacyCouponPercent` across multiple versions, how should potential removal be handled?
4. If `unusedLocalFormatter` is unexported and has no references within the application scope, what is the minimal deletion step?
5. If `restoreInventory` fails on rare events not covered by unit tests, what does 0% coverage on the handler say about whether to delete it?

### Solution Hints

**Question 1:** A function can be referenced without a direct call by name. `eventHandlers` holds a function value, while a public export can be called from another package. Only `unusedLocalFormatter` appears to be a lower-risk candidate, though scope still needs confirmation.

**Question 2:** Inspect consumers of `eventHandlers`, the source of `"order.cancelled"` events, broker/queue configs, how the service bootstraps, and integration tests. Also inspect retry/idempotency policies when `restoreInventory` fails to protect existing behavior.

**Question 3:** Check the public API, consumers, deprecation notices, and versioning. Do not delete a published export just because it is unused internally. If usage is unknown, record the missing data instead of claiming certainty.

**Question 4:** After confirming it is not part of any API, has no reflection/registry usage, and has no side effects, delete `unusedLocalFormatter` on its own, run typecheck/build/tests, and inspect the diff. Do not change handlers or coupon rules in the same step.

**Question 5:** 0% coverage only says **the observed test suite has not executed** this code. Order cancellations can still happen in production; rare failures may call for adding tests, not deleting logic.

### Self-Check Classification

| Finding | Most Justified Assessment |
| --- | --- |
| `handler` appears only as a value in a registry | Referenced indirectly; must inspect dispatch path. |
| Exported function has no callers in searched monorepo | External usage unknown; insufficient basis to delete. |
| Unreferenced, unregistered private function with no side effects | Stronger dead-code candidate; continue verifying scope. |
| Branch runs only when a flag is enabled for a rare tenant | Still a valid path if that tenant is supported. |
| Pure expression computing an unused value | Possibly redundant; check errors, cost, and dependencies before removing. |
| Statement after an unconditional `return` | Unreachable on that path; check scope then clean up. |

## 13. Review Checklist Before Deleting "Unused Code"

1. **Have I distinguished "no direct calls" from "no references at all"?**
2. **Are all supported entry-point types known?** Routes, events, jobs, CLIs, lifecycle hooks, plugins, callbacks, import side effects?
3. **Did static analysis tools inspect the full required scope?** Packages, exports, configurations, and dynamic lookups?
4. **Are there consumers outside the repository?** Public APIs, libraries, message schemas, or legacy configs?
5. **Does runtime evidence span enough time and environments?** Are there rare features or sampled telemetry?
6. **Have feature flag states and supported versions been reviewed?**
7. **Does code suspected of redundancy have side effects, errors, or evaluation-order changes?**
8. **Does deletion alter a contract?** If so, this may be a change/deprecation rather than mere refactoring.
9. **Which behaviors must tests preserve?** Unit, integration, contract, boundaries, errors, side effects?
10. **Is the diff small enough to isolate the cause?** Did I avoid casually changing other rules?
11. **Is there a decision source and traceability?** Owner, issue/PR, commit, tests, and surveyed scope?
12. **Do I know when not to delete?** If a usage path remains unverified, investigate further or document the risk instead of asserting dead code.

**Key takeaway:** **Not directly called does not mean unused.** A function can stay alive through callbacks, registries, frameworks, configurations, or external APIs. Conversely, referenced code can still be dead code if no valid execution path exists, and executable code can still be redundant if removing it does not alter observable behavior. Accurate diagnosis moves from **entry points → references/activation paths → contracts → tests and real evidence**, and only then chooses a small, verifiable cleanup step.
