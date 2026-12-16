# Evaluating the Real Value of an Intermediary Class for Its Consumers

An application may have the chain `ReceiptController → ReceiptFacade → OrderManager → OrderService → OrderRepository`. Upon inspecting the code, we find that `ReceiptFacade.getOrder(id)` simply calls `OrderManager.getOrder(id)`, and `OrderManager.getOrder(id)` simply forwards to `OrderService.getOrder(id)`. Adding layers can help structure layering, yet here a small change forces readers to traverse multiple files while still not knowing **which layer actually owns the responsibility**.

This is a candidate for the **Middle Man** (*redundant intermediary*) code smell: a component that primarily forwards requests to another component without providing value commensurate with its cost. However, **not every thin wrapper is bad**. An adapter of just a few lines can shield the application from an external SDK, keep a public API stable, or prevent consumers from knowing sensitive data structures.

This lesson belongs to the **Middle Man** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module helps learners identify code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, verify them using context, tests, and metrics, and choose an appropriate refactoring instead of making mechanical edits. The central question of this lesson is:

> **Does the intermediary class make things easier to use, easier to test, less coupled, and safer against changes for its consumers, or does it merely force consumers to take an extra step to reach the exact same underlying object?**

The goal is not to delete as many classes as possible. The goal is to evaluate **the real benefit a consumer receives**, distinguish a meaningful contract from a nominal forwarding layer, and then choose to keep, condense, change, or remove the intermediary class within the proper scope.

## 1. What Is a Middle Man?

A Middle Man often manifests as a class with many methods where most simply forward calls to a collaborator:

~~~ts
class OrderFacade {
  constructor(private readonly service: OrderService) {}

  findById(id: string) {
    return this.service.findById(id);
  }

  listRecent() {
    return this.service.listRecent();
  }

  countActive() {
    return this.service.countActive();
  }
}
~~~

In this snippet, `OrderService` is a hypothetical service that already has the same three methods. No data transformation, validation, permission policy, compatibility boundary, or error handling is visible. The reader must ask: **Why does `OrderFacade` exist?**

Do not answer hastily by counting forwarding methods. A wrapper may be enforcing guarantees **in system configuration** (such as transactions, runtime proxies, tracing, or dependency-injection container policies) that are not obvious from the code body. Conversely, a class with only one method can still be a Middle Man if it hides no details and does not help consumers.

### 1.1. Signals Worth Investigating

- Many methods have signatures nearly identical to the collaborator and bodies consisting solely of `return delegate.method(...)`.
- A caller must open three to five files to locate a calculation or business decision.
- The intermediary class exports internal objects as well, so callers still access `result.customer.profile.address`.
- A new interface merely repeats the public API of the original class without expressing a different need.
- When the underlying class changes a signature, both the wrapper and all callers still have to be edited.
- Mocks in unit tests are primarily forwarding proxy mocks chained together.
- The intermediary class holds unnecessary state or distorts dependency lifetimes.
- No consumers still need the compatibility contract the class once provided.

**Signals are hypotheses**, not conclusions. Determine why the class exists and how it is used at runtime before deleting it.

### 1.2. What You Evaluate Is a **Boundary**, Not Just a Class

There may be a framework-generated delegating class, a decorator, or a thin adapter. If it holds an important contract, it is not necessarily a smell. Conversely, a chain of pure forwarding functions or middleware spanning multiple hops can still create "Middle Man" costs even without any class.

Here, a **consumer** can be a controller, a module, another package, a client application, or a test. Each group has different expectations; a boundary valuable for a public API does not necessarily add value for a single-call internal helper.

## 2. Evaluating an Intermediary Class's Value from the Consumer's Perspective

Before making changes, pick a specific consumer and ask **what benefit it receives**.

| Value type | Consumer's question | Example of real value | Signal of no added value yet |
| --- | --- | --- | --- |
| **Stable contract** | Will swapping the implementation force me to change? | `PaymentPort.charge()` keeps its own types when the SDK changes | Returns `SdkChargeResponse` directly |
| **Representation hiding** | Do I need to know internal structure? | `ReceiptView` contains only facts needed for display | `getOrder().customer.profile` |
| **Domain intent** | Does the API clearly express my task? | `order.confirm()`, `quoteShipping()` | `manager.execute(action, args)` merely forwards |
| **Properly scoped policy** | Does something enforce auth/transaction/versioning? | Application use case enforces authorization at the right boundary | Wrapper calls service without checking anything |
| **Meaningful orchestration** | Do I have to know the order of steps? | Use case orchestrates load → decide → save | Wrapper calls a single function with the same name |
| **Substitutability/testability** | Can I use a fake without spinning up infrastructure? | Small, stable interface on the consumer's side | Interface depends on the raw SDK or ORM entities |
| **Compatibility** | Do old call sites keep working? | Adapter maintains old API during migration | Wrapper has no remaining dependent callers |
| **Operations** | Does it serve necessary tracing, retry, or caching? | Adapter owns verified timeout and retry policies | A layer only logs redundantly without adding information |

To draw a conclusion, a class does not need to satisfy every criterion. **One proven important value** can be enough to keep a thin layer. Conversely, a name like `Facade` or `Service` is not proof of value.

### 2.1. Three Short Questions for Code Review

1. **If this class is removed, what capability does the consumer lose?** A contract, detail hiding, authorization, caching, telemetry, or an error guarantee?
2. **If the underlying dependency changes, must the consumer change?** If it still has to update the exact same old fields and types, the intermediary has not isolated that volatility.
3. **If the class is kept, who has to read and maintain it?** Does it add mapping, dependency injection, tests, tracing, and signature edit points without shifting the benefit?

These questions focus on **value under a change scenario**, not just a formula counting lines.

## 3. Distinguishing Middle Man from Legitimate Design Patterns

| Pattern or role | Real value it can create | When it turns into a Middle Man |
| --- | --- | --- |
| **Facade** | Provides a simplified interface for a complex subsystem | The interface simply returns the raw subsystem and forces the consumer to orchestrate |
| **Adapter / Anti-corruption layer** | Translates an external contract into application types, errors, and semantics | Returns raw SDK types, preserving every external detail |
| **Application service** | Orchestrates use cases, transactions, permissions, and side effects | No use case remains; it merely calls another service with the same meaning |
| **Decorator** | Adds caching, tracing, validation, or policy-driven retries | The added layer has no real effect or duplicates behavior |
| **Proxy** | Controls access, lazy loading, remote invocation, or lifecycle | Just adds an object to forward the same reference with no guarantees |
| **Repository/Port** | Hides persistence, enables testing and DB swapping | Exports the entire ORM query builder/connection to every caller |
| **Compatibility layer** | Maintains an old contract during migration | Migration is over with no reason to keep it, creating pure indirection |
| **Value object / projection** | Provides use-case-specific facts without exposing internal sources | Merely wraps a mutable entity and returns the raw entity via a getter |

A class does not need "an algorithm" to be useful. **Protecting dependency direction** is an important architectural value: the core depends on `PaymentPort` owned by the application, while the adapter knows the SDK. Even if the adapter only forwards one request, it can protect the contract from provider changes.

Conversely, a `PaymentFacade` and `PaymentManager` sharing the same public `charge` method, throwing the same SDK errors, and returning the same SDK DTO may only add access hops.

## 4. Before Refactoring Example: A Forwarding Class Adding No Meaning

Suppose an application has a feature to **preview the receipt content** of a confirmed order. Data in the example:

- Order status: `draft` or `confirmed`.
- Each line has a unit price in cents and a quantity.
- Payable total equals the sum of line items plus shipping fee, following a **fixed illustrative policy**.
- Only confirmed orders are displayed; non-existent orders raise an error.
- Data is already validated before entering the functions: quantities are positive integers, unit prices/fees are non-negative, and additions/multiplications stay within the safe integer range.

The example does not model taxes, discounts, exchange rates, refunds, or pricing for real paid invoices. For transaction history, you must read **finalized amounts** from an authoritative source, rather than recomputing them with today's formula.

### 4.1. Order Reading Contract and Data Types

~~~ts
// order-contracts.ts
export type OrderRow = Readonly<{
  orderId: string;
  status: "draft" | "confirmed";
  customer: Readonly<{
    profile: Readonly<{ displayName: string }>;
  }>;
  pricing: Readonly<{
    lines: readonly Readonly<{
      unitPriceCents: number;
      quantity: number;
    }>[];
  }>;
  shippingFeeCents: number;
}>;

export interface OrderReader {
  findById(orderId: string): Promise<OrderRow | undefined>;
}
~~~

`OrderReader` is a data-reading port assumed by the example to already exist. Its implementation could be a repository, a test fixture, or another adapter. It does not yet define tenant-based authorization, so **it must not be interpreted as a safe API for serving unauthenticated/unauthorized users**.

### 4.2. Intermediary Class That Only Forwards Calls

~~~ts
// order-lookup-facade.ts
import {
  type OrderReader,
  type OrderRow,
} from "./order-contracts";

export class OrderLookupFacade implements OrderReader {
  constructor(private readonly delegate: OrderReader) {}

  findById(orderId: string): Promise<OrderRow | undefined> {
    return this.delegate.findById(orderId);
  }
}
~~~

`OrderLookupFacade` does not alter inputs, outputs, exceptions, authorization, or data. It does not hide the internal `OrderRow` type. Therefore, within the example's scope, it **provides no apparent value to consumers**.

### 4.3. Receipt Formatting Rule

~~~ts
// receipt-format.ts
import { type OrderRow } from "./order-contracts";

export function formatReceiptPreview(order: OrderRow): string {
  if (order.status !== "confirmed") {
    throw new Error("Receipt requires confirmed order");
  }

  const itemsCents = order.pricing.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity,
    0
  );
  const payableCents = itemsCents + order.shippingFeeCents;

  return (
    "Receipt " + order.orderId + " for " +
    order.customer.profile.displayName +
    ": " + payableCents + " cents"
  );
}
~~~

`formatReceiptPreview` is a concrete function shared across **both options** to focus on evaluating the forwarding layer. The function still depends on the `OrderRow` schema—that is a separate issue to examine if the next goal is **reducing Inappropriate Intimacy**, not a reason to keep `OrderLookupFacade`.

### 4.4. Consumer Going Through the Forwarding Class

~~~ts
// receipt-preview-before.ts
import { OrderLookupFacade } from "./order-lookup-facade";
import { formatReceiptPreview } from "./receipt-format";

export class ReceiptPreviewBefore {
  constructor(private readonly orders: OrderLookupFacade) {}

  async preview(orderId: string): Promise<string> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");
    return formatReceiptPreview(order);
  }
}
~~~

Call path:

~~~text
ReceiptPreviewBefore.preview(id)
  → OrderLookupFacade.findById(id)
    → OrderReader.findById(id)
  → formatReceiptPreview(order)
~~~

`OrderLookupFacade` does not change results or protection boundaries, yet it must be instantiated, registered in DI, and mocked/tested if the test architecture requires mocking middle layers. If a function on `OrderReader` changes signature, the facade will likely have to change too.

### 4.5. What Still Needs Verification Before Deleting?

Do not delete immediately just because you see a one-line method body. In a real system, you must check:

- Is the facade a **public API** published to other packages?
- Are decorators/AOP interceptors attached to the class for permission checks, transactions, or tracing?
- Does the constructor manage scope/lifecycle, lazy init, or cleanup?
- Does the runtime use metadata reflection or the exact DI token of the class?
- Do any tests or plugins depend on identity and call ordering through the facade?
- Is this class serving as a **contract transition point on the roadmap** with a compatibility version that must be kept?

If none of those values exist, removing the forwarding layer is a good candidate. If they do, evaluate their actual effect before editing.

## 5. After Refactoring: Consumer Depends Directly on the Existing Contract

Because `OrderReader` is already a clear interface and `OrderLookupFacade` adds no behavior, we can accept `OrderReader` directly.

~~~ts
// receipt-preview-after.ts
import { type OrderReader } from "./order-contracts";
import { formatReceiptPreview } from "./receipt-format";

export class ReceiptPreviewAfter {
  constructor(private readonly orders: OrderReader) {}

  async preview(orderId: string): Promise<string> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");
    return formatReceiptPreview(order);
  }
}
~~~

Within this scope, **the `preview` function keeps the exact same behavior**:

- Accepts exactly one `orderId`.
- Calls `findById` once.
- Returns the same string for a confirmed order.
- Throws `Order not found` for a missing order.
- Throws `Receipt requires confirmed order` for a draft order.
- Adds no new side effects.

Shorter path:

~~~mermaid
flowchart LR
    subgraph Before["Before: forwarding"]
      A["ReceiptPreviewBefore"] --> B["OrderLookupFacade"]
      B --> C["OrderReader"]
      A --> D["formatReceiptPreview"]
    end
    subgraph After["After: using existing port"]
      E["ReceiptPreviewAfter"] --> F["OrderReader"]
      E --> G["formatReceiptPreview"]
    end
~~~

**Scope of benefit:** we removed **one forwarding layer in the order reading flow**. We have **not yet** solved `formatReceiptPreview` knowing the internal schema, nor added authorization or historical pricing policies. This limit must be clearly noted to avoid claiming "all coupling has been reduced" simply because there are fewer classes.

### 5.1. Be Careful When Deleting the Real `OrderLookupFacade`

The `*-before.ts` and `*-after.ts` files in this lesson are two illustrative versions for comparison; in a real system, you should **swap the implementation at the existing public entry** rather than necessarily renaming classes/modules that external callers import.

If `OrderLookupFacade` is genuinely a public entry, you can temporarily keep a compatibility facade while migrating internal consumers to `OrderReader`. Do not delete or rename public types in the same PR without reviewing contract versioning and consumers.

### 5.2. Another Note: An Interface Does Not Solve Access Control on Its Own

`OrderReader` only describes reading an order by ID. If `ReceiptPreviewAfter` sits behind a multi-tenant API, an **authentication/authorization** boundary must be defined so tenant A users cannot read tenant B orders. Removing a facade must not drop permission checks that lived in configuration or interceptors; and this example must not be used as-is as a public endpoint.

## 6. Testing: Does Removing the Intermediary Preserve Observable Behavior?

A safe refactoring requires tests **at the consumer entry**, not just tests asserting that `OrderFacade.findById` calls `delegate.findById`.

### 6.1. Testing Values, Errors, and Read Count

Assume the TypeScript files from sections 4 and 5 sit side by side. Vitest example:

~~~ts
// receipt-preview.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  type OrderReader,
  type OrderRow,
} from "./order-contracts";
import { OrderLookupFacade } from "./order-lookup-facade";
import { ReceiptPreviewBefore } from "./receipt-preview-before";
import { ReceiptPreviewAfter } from "./receipt-preview-after";

const confirmed: OrderRow = {
  orderId: "ord-1",
  status: "confirmed",
  customer: { profile: { displayName: "Lan" } },
  pricing: {
    lines: [
      { unitPriceCents: 1_000, quantity: 2 },
      { unitPriceCents: 500, quantity: 1 },
    ],
  },
  shippingFeeCents: 300,
};

function makeReader() {
  return {
    findById: vi.fn(async (id: string) =>
      id === "ord-1" ? confirmed : undefined
    ),
  } satisfies OrderReader;
}

describe("Remove Middle Man: receipt preview", () => {
  it("preserves content and reads only once", async () => {
    const oldReader = makeReader();
    const oldConsumer = new ReceiptPreviewBefore(
      new OrderLookupFacade(oldReader)
    );
    const newReader = makeReader();
    const newConsumer = new ReceiptPreviewAfter(newReader);

    const before = await oldConsumer.preview("ord-1");
    const after = await newConsumer.preview("ord-1");

    expect(before).toBe(
      "Receipt ord-1 for Lan: 2800 cents"
    );
    expect(after).toBe(before);
    expect(oldReader.findById).toHaveBeenCalledExactlyOnceWith(
      "ord-1"
    );
    expect(newReader.findById).toHaveBeenCalledExactlyOnceWith(
      "ord-1"
    );
  });

  it("preserves error when not found", async () => {
    const old = new ReceiptPreviewBefore(
      new OrderLookupFacade(makeReader())
    );
    const next = new ReceiptPreviewAfter(makeReader());

    await expect(old.preview("missing"))
      .rejects.toThrow("Order not found");
    await expect(next.preview("missing"))
      .rejects.toThrow("Order not found");
  });

  it("preserves error for unconfirmed order", async () => {
    const draft: OrderRow = {
      ...confirmed,
      status: "draft",
    };
    const reader: OrderReader = {
      async findById() {
        return draft;
      },
    };

    await expect(new ReceiptPreviewBefore(
      new OrderLookupFacade(reader)
    ).preview("ord-1")).rejects.toThrow(
      "Receipt requires confirmed order"
    );

    await expect(new ReceiptPreviewAfter(reader).preview("ord-1"))
      .rejects.toThrow("Receipt requires confirmed order");
  });
});
~~~

`toHaveBeenCalledExactlyOnceWith` is provided in Vitest versions that support this matcher. If the project uses a Vitest version without that matcher, replace it with `toHaveBeenCalledTimes(1)` combined with `toHaveBeenCalledWith("ord-1")`; **do not alter test intent just because of library version differences**.

Here, the test uses the same `formatReceiptPreview` function, proving that **removing the forwarding layer does not alter values/errors within the tested scope**. Do not infer that this test proves authorization or storage transactions of a real application.

### 6.2. Equivalence Testing Is Not the Only Safety Net

If both the before and after versions call **the exact same buggy formula**, comparison tests can still pass. You need **independent business tests** with expected outcomes—for example 1,000 × 2 + 500 × 1 + 300 = 2,800 cents—and status tests based on the confirmed contract.

Additionally, distinguish between:

- **Characterization tests:** document existing behavior, including questionable quirks.
- **Contract tests:** verify the public entry relied upon by consumers.
- **Unit tests:** test the logic and collaboration of the class being modified.
- **Integration tests:** test DI wiring, interceptors, repositories, authorization, and runtime boundaries.

A refactoring tool or a fake test cannot prove that every real runtime configuration preserves behavior.

### 6.3. Runtime Paths Are Also Contracts in Some Systems

If a wrapper previously carried decorators or instrumentation:

~~~text
ReceiptPreview
    ↓
@RequiresPermission + @Transactional
OrderLookupFacade
    ↓
Repository
~~~

deleting the wrapper may lose **permission checks, transactions, or tracing spans**, even if `findById` still returns the exact same object in unit tests. Configuration and integration tests must be checked. If that policy has value, you can **keep the wrapper** or **move the policy to a better boundary**, but never silently drop it.

## 7. When Is a Thin Class a Good Contract Rather Than a Middle Man?

The second example focuses on **consumer value**: a receipt screen wants stable facts and does not want to know how order data is stored.

In the previous example, `ReceiptPreviewAfter` removed `OrderLookupFacade`, yet `formatReceiptPreview` still reads:

~~~ts
order.customer.profile.displayName
order.pricing.lines
order.shippingFeeCents
~~~

If the repository schema changes, the formatter still has to be edited. This situation may call for a **query/projection layer with a real responsibility**; this is **a separate refactoring goal**, not a prerequisite for removing forwarding.

### 7.1. The Contract the Consumer Actually Needs

~~~ts
// receipt-view.ts
export type ReceiptView = Readonly<{
  orderId: string;
  recipientName: string;
  payableCents: number;
}>;

export interface ReceiptViewReader {
  getReceiptView(orderId: string): Promise<ReceiptView>;
}

export function renderReceiptView(view: ReceiptView): string {
  return (
    "Receipt " + view.orderId + " for " +
    view.recipientName + ": " +
    view.payableCents + " cents"
  );
}
~~~

A consumer using `ReceiptView` does not need to know `customer.profile`, `pricing.lines`, or `shippingFeeCents`. What it knows is **the display facts contract**. Reading and formatting can evolve independently.

### 7.2. A Query Service with a Concrete Job

~~~ts
// receipt-query.ts
import { type OrderReader } from "./order-contracts";
import {
  type ReceiptView,
  type ReceiptViewReader,
} from "./receipt-view";

export class ReceiptQuery implements ReceiptViewReader {
  constructor(private readonly orders: OrderReader) {}

  async getReceiptView(orderId: string): Promise<ReceiptView> {
    const order = await this.orders.findById(orderId);
    if (!order) throw new Error("Order not found");
    if (order.status !== "confirmed") {
      throw new Error("Receipt requires confirmed order");
    }

    const itemsCents = order.pricing.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );

    // Small view with primitive fields: does not expose OrderRow.
    return Object.freeze({
      orderId: order.orderId,
      recipientName: order.customer.profile.displayName,
      payableCents: itemsCents + order.shippingFeeCents,
    });
  }
}
~~~

`ReceiptQuery` still **delegates the read operation** to `OrderReader`, yet it adds clear behavior:

1. Defines the condition for generating a receipt from a confirmed order.
2. Transforms internal data into the published `ReceiptView`.
3. Hides the `OrderRow` structure and clarifies monetary units.
4. Centralizes the illustrative formula instead of letting multiple renderers sum it themselves.
5. Preserves well-defined errors for missing/unconfirmed cases.

That is **verifiable value from the consumer side**: renderers/tests do not need to construct an entire order object and are insulated from changes to where the recipient name is stored.

### 7.3. The New Consumer Does Not Need to Know the Schema

~~~ts
// receipt-preview-view.ts
import {
  type ReceiptViewReader,
  renderReceiptView,
} from "./receipt-view";

export class ReceiptPreviewFromView {
  constructor(private readonly receipts: ReceiptViewReader) {}

  async preview(orderId: string): Promise<string> {
    const view = await this.receipts.getReceiptView(orderId);
    return renderReceiptView(view);
  }
}
~~~

If the goal is solely the receipt screen, `ReceiptPreviewFromView` also warrants evaluation: could a controller/handler call `ReceiptViewReader` and `renderReceiptView` directly without needing a separate class? **Do not create a new Middle Man right while introducing a useful boundary.** Keep it if it retains a distinct responsibility such as routing/use-case orchestration or a public contract; if it merely forwards, it can be inlined.

### 7.4. A Meaningful Dependency Path

~~~mermaid
flowchart TD
    A["Receipt consumer"] --> B["ReceiptViewReader + ReceiptView"]
    C["ReceiptQuery"] -. "implements" .-> B
    C --> D["OrderReader"]
    D --> E["Internal OrderRow"]
    F["Renderer"] --> B
~~~

In this structure, **the consumer does not import `OrderRow`**. If `OrderRow` changes from `customer.profile.displayName` to `recipient.label`, only the appropriate mapping component needs editing, provided recipient name semantics stay unchanged.

`ReceiptQuery` may be only a few dozen lines long, yet it **shields against real volatility**. This is why "how many forwarding lines a class has" is insufficient to decide whether it is a Middle Man.

### 7.5. Test Demonstrating Value for the Consumer

~~~ts
// receipt-view.test.ts
import { describe, expect, it, vi } from "vitest";
import {
  type ReceiptView,
  type ReceiptViewReader,
} from "./receipt-view";
import { ReceiptPreviewFromView } from "./receipt-preview-view";

describe("receipt consumer knows only its own contract", () => {
  it("uses a small fake without building an OrderRow graph", async () => {
    const view: ReceiptView = {
      orderId: "ord-1",
      recipientName: "Lan",
      payableCents: 2_800,
    };
    const getReceiptView = vi.fn(async (_id: string) => view);
    const reader: ReceiptViewReader = { getReceiptView };
    const preview = new ReceiptPreviewFromView(reader);

    expect(await preview.preview("ord-1")).toBe(
      "Receipt ord-1 for Lan: 2800 cents"
    );
    expect(getReceiptView).toHaveBeenCalledWith("ord-1");
  });
});
~~~

This test proves **dependency smallness at the consumer**; it does not by itself guarantee the projector is correct or data is authorized. `ReceiptQuery` and the repository adapter must be tested separately, along with integration tests for access control at the real boundary.

## 8. The Change Test: A Very Practical Value Verification

Suppose the storage team decides to change how orders are represented:

~~~text
OrderRow v1:
  customer.profile.displayName
  pricing.lines
  shippingFeeCents

OrderRow v2:
  recipient.label
  amounts.itemsCents
  amounts.deliveryCents
~~~

With `OrderLookupFacade` returning raw `OrderRow`, the formatter still must know the v2 structure. The facade **does not help consumers** avoid changes.

With `ReceiptQuery` returning `ReceiptView`, the renderer still reads `recipientName` and `payableCents`; the converter in the query/adapter is updated to understand v2. The benefit is observable in **the scope of files and tests requiring edits**.

| What changes | Forwarding-only facade | Contracted query/projection |
| --- | --- | --- |
| Storage renames `profile.displayName` | Renderer must update | Query/adapter updates; renderer can stay unchanged |
| Data adopts different nesting structure | Callers keep knowing new details | Callers only know `ReceiptView` |
| Renderer tests | Still construct `OrderRow` | Use a small view |
| Changing sum formula duplicated across renderers | Many places may need edits | One authoritative conversion point within example scope |
| Adding screen-specific presentation logic | Uses each renderer's code | Still decided per renderer |
| Boundary value | Mostly a longer call path | Reduces representation dependence and fixture coupling |

This is **an illustrative design test**, not metrics collected from a real repository. When applying it, measure via a PR or a small schema test branch and verify no out-of-scope consumers still import internal types.

### 8.1. Caution Regarding Finalized Money and Historical Data

If `OrderRow v2` has a finalized `amounts.itemsCents`, changing the calculation from summing lines to reading the finalized total **only preserves behavior when both sources share equivalent semantics and point in time**. If there are discounts, taxes, or adjustments, the two numbers may differ. That requires business tests, migration, or policy versioning, and must not be called a pure representation refactoring.

### 8.2. A New Contract Can Become a Middle Man Later

`ReceiptQuery` has value today because it translates an independently changing internal structure. If later `OrderReader` directly returns a stable `ReceiptView` and all status logic lives in the proper place, `ReceiptQuery` might be reduced to `return reader.getReceiptView(id)`. At that point, **reevaluate** the class's value; patterns do not grant permanent tenure.

## 9. A Thin Class Can Still Be an Important Boundary

Do not delete a class just because most of its code is delegation. Consider the following cases.

### 9.1. Adapter Isolating an External SDK

~~~ts
// Application-owned contract.
export type ChargeResult = Readonly<{
  transactionId: string;
  state: "accepted" | "declined";
}>;

export interface PaymentPort {
  charge(
    amountCents: number,
    idempotencyKey: string
  ): Promise<ChargeResult>;
}
~~~

An adapter can implement:

~~~ts
// Hypothetical SDK types to illustrate the boundary.
type SdkCharge = Readonly<{
  ref: string;
  outcome: "ok" | "no";
}>;

interface PaymentSdkClient {
  createCharge(input: {
    amountMinor: number;
    key: string;
  }): Promise<SdkCharge>;
}

export class SdkPaymentAdapter implements PaymentPort {
  constructor(private readonly sdk: PaymentSdkClient) {}

  async charge(
    amountCents: number,
    idempotencyKey: string
  ): Promise<ChargeResult> {
    const sdkResult = await this.sdk.createCharge({
      amountMinor: amountCents,
      key: idempotencyKey,
    });
    return {
      transactionId: sdkResult.ref,
      state: sdkResult.outcome === "ok"
        ? "accepted"
        : "declined",
    };
  }
}
~~~

This is an adapter with **real value**: consumers depend on `ChargeResult` and `PaymentPort`, not on `SdkCharge`. If the provider renames `ref` to `transactionReference`, only the adapter owns the mapping.

The snippet is a **structural example**, not yet covering currency unit/limit validation, timeout handling, errors, retries, or real idempotency guarantees. Those requirements must be designed/tested against the provider contract; do not treat this adapter as a complete production payment implementation.

### 9.2. Wrapper Controlling Permissions or Transactions

If a receipt-reading API verifies the authenticated tenant and permission status before returning data, the wrapper can act as an **authoritative application boundary**, even if it subsequently only calls a repository. Deleting it to call the repository directly can bypass authorization.

Conversely, simply naming it `AuthorizedOrderFacade` does not prove authorization exists: you need tests showing that **unauthorized** users cannot retrieve data and that the tenant source does not come from an arbitrary client parameter.

### 9.3. Compatibility Adapter During Migration

A wrapper can temporarily translate `oldCharge(amount, customerId)` to `PaymentPort.charge(amount, idempotencyKey)` with properly prepared data. Its value is **keeping old callers working** while packages migrate. It can be removed **once consumers are gone** and the deprecation period has passed.

Do not remove a wrapper before knowing which external applications or plugins use it; nor should legacy code be kept indefinitely without knowing maintenance costs and a removal plan.

### 9.4. Decorator for Caching, Tracing, or Resilience

A `CachedCatalogReader` can implement the same `CatalogReader` interface and forward to the delegate on a cache miss. This class has **explicit caching rules**; consumers benefit from different behavior without knowing about the cache.

However, stale data, invalidation, tenant partitioning, keys, and concurrency must be considered. A decorator that logs every call yet completely duplicates platform tracing may be unnecessary overhead—measure observability value rather than guessing.

## 10. Middle Man and Related Code Smells

| Code smell | Relationship | How to distinguish |
| --- | --- | --- |
| **Middle Man** | Component mostly forwards without adding a valuable boundary | Ask what the consumer loses if it is removed |
| **Inappropriate Intimacy** | Caller knows too many details of another component | Adding forwarding getters may **not** fix intimacy |
| **Message Chains** | `a.getB().getC().getD()` exposes internal traversal paths | A named query or projection can hide the traversal |
| **Feature Envy** | External method uses another entity's state more than its own | Consider Move Method if invariant-related, or separate policy if independent |
| **Data Class** | Entity only holds fields/getters while behavior is pushed outside | Do not fix by adding forwarding facades between setters |
| **Large Class** | A manager does too much so the team creates proxies for every method | Proxies do not split the manager's responsibilities on their own |
| **Long Method** | Long path through many layers may hide a complex workflow | Inspect responsibilities, not just step count |
| **Duplicate Code** | Multiple wrappers repeat the same mapping or guards | Consolidate shared rules when semantics match; do not mix distinct policies |
| **Shotgun Surgery** | Changing one signature requires editing an entire chain of facades/services/managers | Reduce forwarding layers or establish a stable contract |
| **Speculative Generality** | Creating interfaces/factories/proxies for nonexistent variants | Ask whether real change requirements and consumers exist |

Do not view **Remove Middle Man** and **Hide Delegate** as contradictory commands. Once callers know internal structures too deeply, *Hide Delegate* can add a semantic API and reduce coupling. When a wrapper merely repeats every method of a delegate, *Remove Middle Man* can reduce overhead. The two techniques solve **different situations**.

## 11. Evaluating the Costs of Intermediary Classes Too

### 11.1. Comprehension and Navigation Cost

Each layer can add a file to open, a breakpoint location, and similar confusing names: `OrderFacade`, `OrderManager`, `OrderService`. Without distinct contracts or responsibilities, tracing the root cause of bugs takes longer.

### 11.2. API Change Cost

When `findById(id)` changes to `findById(id, includeArchived)`, every forwarding method must be updated. If six layers all just forward, a small change increases the number of files and tests requiring edits. That can be **Shotgun Surgery** induced by intermediary layers.

### 11.3. Runtime and Allocation Cost

An extra function call is rarely a major issue in typical business applications. Do not invoke performance without measuring. However, dynamic proxies, serialization, remote hops, chained promise wrappers, or duplicate tracing can create noticeable overhead on hot paths.

If an intermediary layer makes another network request instead of calling a local function, it **is no longer a "free" layer**. Check latency, retries, timeouts, and failure boundaries before modifying it.

### 11.4. Test and Configuration Cost

Many layers force tests to assemble deep mock chains or DI containers, shifting test focus toward wiring rather than behavior. Conversely, a well-placed consumer-side interface can **reduce** fixture cost. Counting mocks is not enough; check whether **mocks represent a valuable contract or merely forward calls**.

### 11.5. Safety Risk When Removing the Wrong Boundary

A thin class can be the sole place enforcing permission checks, holding transactions, translating errors, or ensuring idempotency. Deleting it by a "methods are one line" rule can break behavior while ordinary unit tests stay green.

**Conclusion:** weigh both **maintenance cost** and **guarantee value**. Do not delete a layer just to save a few microseconds without measurements and contract checks.

## 12. Decision Process: Keep, Condense, or Remove an Intermediary Class

~~~mermaid
flowchart TD
    A["Suspect Middle Man"] --> B["List consumers and forward-only methods"]
    B --> C["Find contracts, policies, lifecycles, and interceptors"]
    C --> D{"Does consumer get real value from boundary?"}
    D -- "Yes" --> E["Keep or clarify contract; test that value"]
    D -- "Unclear" --> F["Pick a change scenario to verify"]
    F --> G{"When delegate changes, does wrapper shield it?"}
    G -- "Yes" --> E
    G -- "No" --> H["Consider Remove Middle Man / Inline"]
    D -- "No" --> H
    H --> I["Check public API, DI, auth, transaction, tracing"]
    I --> J{"Does removing layer alter observable behavior?"}
    J -- "Yes" --> K["Keep adapter or plan deliberate migration"]
    J -- "No" --> L["Point callers directly to appropriate contract"]
    L --> M["Unit, contract, and integration tests"]
    E --> M
    K --> M
    M --> N["Measure change scope and reading/testing cost"]
~~~

### Step 1 — List Actual Callers

Note internal services, controllers, external packages, SDK adapters, jobs, plugins, and tests using the wrapper. Do not search for instantiation in only one folder: DI containers, reflection, or plugins may instantiate it indirectly.

### Step 2 — Confirm the Wrapper's Responsibilities

Read contracts, methods, and runtime configuration. Ask whether the wrapper **transforms data, controls permissions, protects contracts, orchestrates use cases, caches, retries, logs, manages transactions, or handles lifecycle**. Many functions may sit outside the method body via decorators/config.

### Step 3 — Describe a Representative Change

For example, `OrderReader.findById` changes storage or field names; if the facade returns raw `OrderRow`, the renderer still must change. Or swapping the payment SDK; if the adapter returns application domain types, callers do not need edits. Compare **consumer impact scope** across the two options.

### Step 4 — Document the Current Contract

Test return values, errors, ordering, call counts, side effects, public APIs, timeouts, and scopes. If the old wrapper has a bug, distinguish **characterization tests** from true requirements; fixing a bug must be reviewed as a deliberate behavior change.

### Step 5 — Choose the Smallest Level of Simplification

- **Remove Middle Man:** consumers directly call a collaborator with a clear contract.
- **Inline Method:** remove a forwarding-only method when it adds no meaning and is not a public contract.
- **Remove unnecessary abstraction:** drop interfaces/factories/proxies without needed variants, policies, or consumers.
- **Keep compatibility facade:** when the old API still has consumers needing gradual migration.
- **Clarify adapter/projection:** when the real issue is coupling to implementation, not layer count.

Avoid stuffing every method into a `God Service` just to delete more classes. **Fewer layers do not guarantee better responsibility separation.**

### Step 6 — Migrate Consumers Controlledly

Update constructors/DI bindings, imports, and tests in groups. If the old interface was published, use a temporary adapter with clear deadlines/removal criteria. Do not simultaneously change multiple contracts from sync to async or alter currency units just because you are editing a wrapper.

### Step 7 — Verify, Observe, and Stop at the Right Time

Run consumer unit tests, contract tests at public entries, and integration tests for DI/interceptors/repositories as needed. On hot paths, measure latency/allocations. Revisit the initial question: **is it easier for consumers to use, and are dependencies pointing in a better direction?**

## 13. Pragmatic Metrics and Evidence

| Evidence or metric | What does it help answer? | Limitations |
| --- | --- | --- |
| **Ratio of forward-only methods** | Does the class mainly forward calls? | A 100% delegating adapter can still uphold a necessary contract |
| **Navigation depth for a use case** | How many classes must be traversed to find logic? | Some thin classes separate important responsibilities |
| **Actual consumer count** | Is anyone still using the facade/public API? | Dynamic uses or plugins do not always appear in static searches |
| **Coupling to internal/SDK types** | Are consumers truly isolated? | Counting imports does not replace contract analysis |
| **Edit count when delegate signature changes** | Does the wrapper cause extra Shotgun Surgery? | Some edits are valid to preserve backward compatibility |
| **Co-change between wrapper and delegate** | Do two classes always change for the same reason? | Co-change does not prove a wrapper is useless |
| **Number of middle-layer tests/mocks** | Are tests describing behavior or just wiring? | Integration tests are still needed to check real wiring |
| **Bugs from missing auth/transactions** | Does the wrapper enforce important guarantees? | Must identify root causes, not just count bugs |
| **Result of schema/SDK swap trial** | Do consumers require fewer edits when implementation changes? | Must choose representative scenarios with real data |
| **Latency, memory, tracing spans** | Is there significant operational cost? | Does not prove architectural boundaries are right |

A concise way to evaluate is **before/after a change scenario**:

| Goal | Before | After removing forwarding |
| --- | --- | --- |
| Layers traversed to read order | `ReceiptPreview → OrderLookupFacade → OrderReader` | `ReceiptPreview → OrderReader` |
| Receipt decision point | `formatReceiptPreview` | Still `formatReceiptPreview` |
| Errors and outputs in example | Per old logic | Preserved in tests |
| Changing `findById` signature | Extra facade needs editing | That facade no longer exists |
| Dependence on `OrderRow` schema | Renderer still knows it | Renderer **still knows it** — a separate issue |
| Public compatibility | Must check facade consumers | Needs adapter if already published |

An honest evaluation must list **achieved benefits and unachieved benefits**. Removing a forwarding layer is not proof that the entire system reduced data coupling.

## 14. Case-Study Exercises

### Scenario A — Three Managers All Forwarding

`CustomerController → CustomerFacade → CustomerManager → CustomerService`. The middle two classes only have `findById`, `updateName`, and `delete`, all calling the identically named methods.

**Question:** which layers should be kept?

**Hint:** check whether each layer has a public contract, authorization, transactions, or clear application role. If none do, consider removing forwarding and having callers depend on a useful interface. However, do not move business validation checks from the service to the controller just to reduce layers.

### Scenario B — Wrapper Hiding a Payment SDK

`PaymentPort.charge()` takes cents and an idempotency key; the adapter translates to an SDK request and returns the application's `ChargeResult`. The adapter body is only about 15 lines.

**Hint:** few lines do not make it redundant. It hides provider types, normalizes semantics, and shields consumers from SDK changes. Test mappings, errors, currency units, and provider change contracts.

### Scenario C — A Facade Returning the Raw Entity

`OrderFacade.getOrder()` returns `OrderEntity`. Every screen continues reading `order.customer.profile.displayName` and summing amounts from `order.pricing.lines`.

**Hint:** the facade does not hide representation. You can remove forwarding if there is no other value, but reducing Inappropriate Intimacy requires a meaningful contract/projection like `ReceiptView`, not simply adding `OrderFacade.getCustomer()`.

### Scenario D — One-Line Application Service with a Transaction

`ConfirmOrderUseCase.execute()` calls `orderService.confirm()`; transaction and authorization are attached via interceptors on `execute`. A developer wants to delete the class because the method is too short.

**Hint:** before deleting, verify that interceptors, permissions, and transactions will be preserved in the new location. A one-line body is insufficient to diagnose Middle Man; integration tests are mandatory when changing boundaries.

### Scenario E — Legacy Facade Still Used by One Partner

A library changed its API from `findOrder(id)` to `OrderReader.findById(id)`, but one partner still imports `LegacyOrderFacade.findOrder`.

**Hint:** the facade is a valuable compatibility boundary until the contract version bumps and the partner migrates. You can keep a thin adapter, mark it deprecated, measure usage, and schedule removal; do not suddenly break the public API.

### Scenario F — Every Layer Adds the Same Log

`OrderFacade`, `OrderManager`, and `OrderService` all log `"findById called"`, creating three identical lines with no trace ID or differing context.

**Hint:** inspect whether the logs aid diagnosis. If not, this may be operational cost and noise. Consider unified tracing at a meaningful boundary. Do not unilaterally strip mandatory audit or compliance logs without confirming their owner.

### Scenario G — Wrapper for Caching

`CachedCatalogReader` calls the repository on a cache miss and returns the cached record on a hit. There is no new computation outside those two cache branches.

**Hint:** it has important behavior: reducing I/O. Do not delete it for "just calling the repository." Check keys, invalidation, permissions/tenants, stale data, and thread/request safety. Test hit/miss and post-update consistency.

### Scenario H — Facade Adds Indirection Yet Reduces Coupling

A `ReceiptQuery` takes a complex entity from the repository and returns a `ReceiptView` containing three primitives. Screens no longer import ORM entities.

**Hint:** this is a valuable boundary even though the call graph is longer. Try changing the entity schema to verify the renderer needs no edits. Revisit if the query later merely forwards an already stabilized view; any abstraction may need reevaluation over time.

### Scenario I — Faster Tests After Removing a Wrapper

Previously, `ReceiptPreview` tests needed three mocks and a DI container; after the change, they pass a single `OrderReader` fake. Output, error, and read-count tests stay green.

**Hint:** this is evidence of **reduced fixture/wiring coupling within unit test scope**. You still must verify DI and interception at the integration level if present. Do not claim the whole system is safe based solely on fake tests.

### Scenario J — A Class with Only Getters for a Domain Entity

`UserInfoFacade` only forwards `getName()`, `getEmail()`, `getRoles()`. Some consumers need names, others check permissions, and a few export data.

**Hint:** do not replace it with a `getUser()` returning the whole entity and exposing every field. Separate read models, permission queries, and export data by use case. You can remove the Middle Man while still preserving proper data contracts/restrictions.

## 15. Common Pitfalls When Handling Middle Man

**"The method is only one line so it must be redundant."** False: it might hold a public contract or enforce policies via interceptors.

**"Deleting the intermediary class has already reduced coupling."** Not necessarily: callers might shift from depending on a stable facade to depending directly on an unstable ORM or SDK.

**"Adding an interface automatically reduces coupling."** No, if the interface still returns SDK types or merely echoes the original API without meaning for consumers.

**"The adapter has very little conversion code so it is not worth keeping."** No; a single application-type mapping can protect dozens of consumers from provider changes.

**"Creating one `GenericManager` to replace many intermediaries is good."** It can create a **Large Class/God Object** with multiple reasons to change.

**"Unit tests with correct output are enough to delete a wrapper."** Not when the wrapper holds runtime auth, transactions, tracing, lifecycle, or public versioning.

**"A public API has only one internal consumer so it can be deleted immediately."** Not necessarily; there may be out-of-package consumers, plugins, reflection, or maintained contracts.

**"Every facade is a Middle Man."** No. A real facade hides a complex system and provides a simple, stable entry point.

**"Keep the layer because we *might* need to add logic later."** Without concrete variants, contracts, or change scenarios, that may be Speculative Generality. However, a boundary confirmed by a compatibility/architecture plan still has value even if today's implementation is thin.

## 16. Checklist for Evaluating Intermediary Class Value

- [ ] Identified **actual consumers** and the needs of each group.
- [ ] Listed forwarding methods, without **concluding solely from forwarding ratio**.
- [ ] Checked whether the wrapper converts **data, errors, units, versions, or contracts**.
- [ ] Verified runtime authorization, transactions, tracing, caching, retries, lifecycle, or interceptors.
- [ ] Distinguished **consumer-side interfaces** from interfaces merely mirroring an SDK/ORM.
- [ ] Asked what **additional internal details the consumer would learn** if the class is removed.
- [ ] Trialed a schema or SDK change scenario to evaluate **impact scope**.
- [ ] Checked whether the class is a **public API/compatibility boundary** or serves plugins.
- [ ] Identified causes of Shotgun Surgery or simultaneous wrapper–delegate edits.
- [ ] Verified that after removing the layer, **invariants, errors, side effects, and ordering** are preserved.
- [ ] Ran consumer tests with independent business outcomes and checked failure cases.
- [ ] Added integration/contract tests for DI, interceptors, storage, and package boundaries as needed.
- [ ] Avoided replacing the wrapper with `getInternalObject()` and letting callers reach deeper.
- [ ] Weighed the value of meaningful adapters/projections instead of deleting every thin layer.
- [ ] Measured latency, memory, or logs/tracing if the class sits on a hot path, instead of guessing.
- [ ] Documented **benefits achieved, remaining risks, and removal plan for compatibility layers** if any.

### Remember

**Middle Man is a question of a boundary's value to its consumers, not a question of class count.** If a class merely forwards calls without protecting a contract, hiding details, enforcing policy, or preserving compatibility, it can increase clutter and change scope. Yet a thin facade, adapter, or projection remains worth keeping when it creates **stability and semantics that users actually benefit from**. Formulate testable hypotheses, trial underlying dependency changes, verify behavior/DI/side effects, and compare maintenance cost before and after; do not delete classes just to make diagrams look tidy.
