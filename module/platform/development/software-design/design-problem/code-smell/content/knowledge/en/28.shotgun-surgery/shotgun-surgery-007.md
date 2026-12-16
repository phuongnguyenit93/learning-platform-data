# Keeping Out-of-Scope Contracts Intact While Consolidating Responsibility

An order-cancellation fee rule may appear in the customer portal, support tool, and partner integration. Each place has its own function name, DTO, and return format, yet all compute the same policy themselves. When the business adjusts fee tiers, the team must edit multiple modules; missing a single copy causes customers to receive different refund amounts depending on the channel. This is a classic sign of **Shotgun Surgery**: a small business change forces developers to hunt down and edit many locations.

An appropriate refactoring may be to **consolidate rule ownership into one dedicated component**, while keeping boundary contracts intact. The customer portal can still return **cancellationFeeVnd**, the support tool can still use **fee**, and partners can still receive **feeVnd**. They do not need identical JSON shapes if each shape is already an established contract with its consumer.

The key is separating two concerns: **consolidating internal responsibility** and **changing external contracts**. A policy should have one source of truth only when use cases genuinely share the same business meaning. Preserving existing APIs, field names, error codes, and validation rules limits change scope; it does not mean internal classes must retain their old structure.

This lesson belongs to the **Shotgun Surgery** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The objective is identifying code smells such as **Long Method, Large Class, Duplicate Code, Feature Envy**, and **Shotgun Surgery** using context, tests, and metrics, then selecting suitable refactorings. The focus here is locating the proper owner of a rule while protecting contracts outside the scope of change.

## 1. What is Shotgun Surgery?

**Shotgun Surgery** appears when a change to a concept or policy forces developers to edit many scattered classes, modules, or call sites. The edits are usually small and similar, yet must be applied synchronously to preserve consistent behavior.

~~~text
Business requirement:
"Increase cancellation fee within 24 hours before dispatch"

       +-----------------------------+
       | Cancellation fee policy     |
       +-----------------------------+
           /          |          \
          v           v           v
   Customer API   Support Tool   Partner API
     formula       formula        formula
          |           |           |
          +-----------+-----------+
               same rule
~~~

If the formula is copied in three places, one change must touch all three. When each place has its own tests without tests proving they enforce the same policy, every suite can pass while channel outcomes have already diverged.

### Signals to investigate

- A policy change always requires editing multiple services or controllers across different modules.
- The same formula, condition, or threshold table appears in many places with different variable names.
- Pull requests often contain multiple edits to "the same line of logic" while reviewers struggle to verify equivalence.
- One channel updates to the new rule while another keeps running the old policy.
- Per-module tests only check isolated outcomes without contract tests comparing shared behavior.
- Developers must search the entire repository to remember every place holding a rule.
- A bug fix resolves only one channel because the author did not know other copies existed.

**Editing many files does not by itself prove Shotgun Surgery.** A cross-layer feature may legitimately update UI, API, persistence, telemetry, and migrations. The more concerning smell is when **a policy that should have one owner has been duplicated in many places**.

## 2. Distinguishing dispersed change from legitimate cross-layer change

| Scenario | Likely Shotgun Surgery when | Likely legitimate change when |
| --- | --- | --- |
| Changing cancellation fee | Multiple services calculate the same formula themselves | Multiple adapters only transform request/response around a shared policy |
| Renaming JSON fields | Multiple DTOs map one concept inconsistently | Different API versions must retain separate schemas |
| Changing access permissions | Multiple controllers write the same authorization rule | Each boundary needs its own policy by tenant or role |
| Adding an order status | Every service has its own switch copying the same transition | Each context genuinely has a distinct state machine |
| Changing display format | Multiple modules recalculate data before rendering | UI, exports, and partners have separate presentation contracts |
| Changing validation | The same data rule is duplicated and drifts | Each boundary needs custom error messages or normalization before calling domain |

Distinguish **the business rule** from **how each consumer observes that rule**. A policy can be shared while external APIs retain different DTOs, field names, HTTP statuses, or error codes.

### Four questions to verify

1. **Same meaning?** Do the snippets enforce the same policy within the same bounded context, or merely share syntax?
2. **Same reason to change?** When the policy changes, is there a single business owner responsible?
3. **Where do differences live?** Are DTOs, authorization, transport, error mapping, or persistence intentional boundary differences?
4. **Is one implementation substitutable for another?** If not, identify which contracts differ before merging.

Never merge code merely because two expressions match today. Two policies may happen to share a threshold today while belonging to different owners with independent roadmaps.

## 3. Finding the root: duplicated rule or misplaced responsibility?

A system can have many entry points while only one place executes the policy:

~~~text
Customer API ----\
Support Tool -----+----> CancellationFeePolicy
Partner API ------/              |
                                 v
                          fee calculation
~~~

That is not Shotgun Surgery if adapters merely convert data and preserve their own contracts. Conversely, if each adapter checks time windows, picks rates, and rounds itself, **one business decision has multiple sources of truth**.

| Component | Responsibility to consider | Should not own |
| --- | --- | --- |
| **Customer API** | Validate requests per customer contract; return customer DTO | Shared fee formula |
| **Support Tool** | Preserve support-tool inputs, errors, and responses | A duplicate of the cancellation policy |
| **Partner API** | Map field names and errors per partner protocol | A separate fee formula just because DTOs differ |
| **CancellationFeePolicy** | Verified shared fee-calculation rule | HTTP, JSON, authentication, or persistence |
| **Order Repository** | Fetch order snapshots per data contract | Fee rate decisions |
| **Application Service** | Orchestrate loading, calling policy, producing use-case results | Duplicating fee rules |

**Consolidating responsibility does not mean creating a service that does everything.** Putting HTTP, DTO mapping, permissions, DB, and formulas into a giant **CancellationManager** merely trades Shotgun Surgery for **Large Class**.

## 4. Defining the contract scope to preserve

Before touching code, document everything external consumers can observe. In this lesson, three channels have distinct contracts:

| Consumer | Method/operation | Request fields | Response fields |
| --- | --- | --- | --- |
| Customer | **CustomerCancellationApi.quote** | **orderId, amountPaidVnd, hoursUntilDispatch** | **orderId, cancellationFeeVnd, refundVnd** |
| Support | **SupportDeskCancellationService.preview** | **id, paidAmount, hoursToDispatch** | **id, fee, refundAmount** |
| Partner | **PartnerCancellationAdapter.quote** | **reference, amount, dispatchHours** | **reference, feeVnd, refundableVnd** |

Different names and shapes are **part of the assumed contracts**. If partners integrate against **reference/refundableVnd**, renaming them to **orderId/refundVnd** breaks consumers even if the math is right.

### Contract inventory to record

- Published route, method, class, function, and package names.
- Property names, data types, units, optionality/nullability, and nesting.
- Return values, rounding rules, and serialization formats.
- HTTP statuses or error codes, exception types/messages, and validation ordering.
- Authorization, tenant scope, data sources, and snapshot freshness.
- Side effects: DB writes, audits, events, retries, idempotency, and transactions.
- Sync/async behavior, timeouts, cancellation, and callback order.
- Out-of-repo consumers: SDKs, plugins, mobile apps, legacy jobs, and partners.

**Do not alter out-of-scope items just to make APIs look uniform.** If you uncover a flawed external contract, log it as a separate change with proper migration and tests.

## 5. Running example: one cancellation-fee policy, three distinct contracts

We use TypeScript and a simple order-cancellation fee policy to illustrate. The thresholds below are **hypothetical specifications for this lesson**, not any company's actual policy.

### 5.1. Verified business rules

1. **amountPaidVnd** must be a non-negative safe integer. Otherwise, throw **RangeError("INVALID_AMOUNT")**.
2. **hoursUntilDispatch** must be a non-negative finite number; fractional hours are allowed. Otherwise, throw **RangeError("INVALID_HOURS")**.
3. If **48 hours or more** remain before dispatch, cancellation fee is **0%**.
4. If **24 hours up to under 48 hours** remain, fee is **5%** of paid amount, rounded up to whole VND.
5. If **under 24 hours** remain, fee is **10%**, also rounded up.
6. Refund amount equals **amountPaidVnd - feeVnd**. With a max rate of 10%, the fee never exceeds the paid amount.
7. Every channel in the example is confirmed by the business owner to use **the same policy** and the same validation order (amount then hours).
8. Each channel retains its own identifier validation and response contract.
9. No request mutation, no I/O, no DB writes, no event emission; the example computes in-memory quotes only.
10. The public classes/methods of the three channels are active APIs; refactoring must preserve published names, signatures, response fields, and errors.

To avoid floating-point rounding drift, the example uses **basis points** and **BigInt** for integer multiplication. 5% is 500/10,000; 10% is 1,000/10,000.

### 5.2. Before: the same formula appears in three places

The types and three APIs below illustrate a module before refactoring:

~~~ts
export type CustomerQuoteInput = Readonly<{
  orderId: string;
  amountPaidVnd: number;
  hoursUntilDispatch: number;
}>;

export type SupportPreviewInput = Readonly<{
  id: string;
  paidAmount: number;
  hoursToDispatch: number;
}>;

export type PartnerQuoteInput = Readonly<{
  reference: string;
  amount: number;
  dispatchHours: number;
}>;

export class CustomerCancellationApi {
  quote(input: CustomerQuoteInput) {
    if (input.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }
    if (!Number.isSafeInteger(input.amountPaidVnd) ||
        input.amountPaidVnd < 0) {
      throw new RangeError("INVALID_AMOUNT");
    }
    if (!Number.isFinite(input.hoursUntilDispatch) ||
        input.hoursUntilDispatch < 0) {
      throw new RangeError("INVALID_HOURS");
    }

    const rateBps = input.hoursUntilDispatch >= 48
      ? 0
      : input.hoursUntilDispatch >= 24 ? 500 : 1_000;
    const feeVnd = Number(
      (BigInt(input.amountPaidVnd) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );

    return {
      orderId: input.orderId,
      cancellationFeeVnd: feeVnd,
      refundVnd: input.amountPaidVnd - feeVnd,
    };
  }
}

export class SupportDeskCancellationService {
  preview(input: SupportPreviewInput) {
    if (input.id.length === 0) {
      throw new Error("SUPPORT_ORDER_ID_REQUIRED");
    }
    if (!Number.isSafeInteger(input.paidAmount) ||
        input.paidAmount < 0) {
      throw new RangeError("INVALID_AMOUNT");
    }
    if (!Number.isFinite(input.hoursToDispatch) ||
        input.hoursToDispatch < 0) {
      throw new RangeError("INVALID_HOURS");
    }

    const rateBps = input.hoursToDispatch >= 48
      ? 0
      : input.hoursToDispatch >= 24 ? 500 : 1_000;
    const fee = Number(
      (BigInt(input.paidAmount) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );

    return {
      id: input.id,
      fee,
      refundAmount: input.paidAmount - fee,
    };
  }
}

export class PartnerCancellationAdapter {
  quote(input: PartnerQuoteInput) {
    if (input.reference.length === 0) {
      throw new TypeError("PARTNER_REFERENCE_REQUIRED");
    }
    if (!Number.isSafeInteger(input.amount) || input.amount < 0) {
      throw new RangeError("INVALID_AMOUNT");
    }
    if (!Number.isFinite(input.dispatchHours) ||
        input.dispatchHours < 0) {
      throw new RangeError("INVALID_HOURS");
    }

    const rateBps = input.dispatchHours >= 48
      ? 0
      : input.dispatchHours >= 24 ? 500 : 1_000;
    const feeVnd = Number(
      (BigInt(input.amount) * BigInt(rateBps) + 9_999n)
      / 10_000n
    );

    return {
      reference: input.reference,
      feeVnd,
      refundableVnd: input.amount - feeVnd,
    };
  }
}
~~~

Each class performs exactly two groups of work:

- Validating identifiers belonging to **its channel contract**: **INVALID_ORDER_ID**, **SUPPORT_ORDER_ID_REQUIRED**, or **PARTNER_REFERENCE_REQUIRED**.
- Repeating the same amount/hours validation and fee formula.

The first part is **an intentional boundary difference**. The second part is **a shared policy duplicated**. Merging both into a single function with one generic ID error and one DTO would break consumer contracts.

### 5.3. Proving duplication by comparing semantics

All three formulas compute:

~~~text
rateBps =
  0      if hours >= 48
  500    if 24 <= hours < 48
  1000   if hours < 24

feeVnd = ceil(amountPaidVnd * rateBps / 10000)
refund = amountPaidVnd - feeVnd
~~~

They use different field names yet share units and conditions. The business owner has confirmed one policy. This is sufficient evidence to treat fee calculation as **one responsibility deserving a single source of truth**.

If one partner has custom contract terms—such as zero fees when cancelling at least 12 hours ahead—never force that policy into the shared formula without a business decision. Use a differently named policy or owned configuration with its own tests.

## 6. After refactoring: consolidate the policy while preserving all three external APIs

We extract the shared calculation into an internal pure function **calculateCancellationFeeVnd**. Each facade keeps its legacy identifier check, maps its own field names to the canonical input, calls the policy, and builds its legacy response shape.

### 6.1. Module after refactoring

~~~ts
export type CustomerQuoteInput = Readonly<{
  orderId: string;
  amountPaidVnd: number;
  hoursUntilDispatch: number;
}>;

export type SupportPreviewInput = Readonly<{
  id: string;
  paidAmount: number;
  hoursToDispatch: number;
}>;

export type PartnerQuoteInput = Readonly<{
  reference: string;
  amount: number;
  dispatchHours: number;
}>;

type CancellationFeeInput = Readonly<{
  amountPaidVnd: number;
  hoursUntilDispatch: number;
}>;

export function calculateCancellationFeeVnd(
  input: CancellationFeeInput
): number {
  if (!Number.isSafeInteger(input.amountPaidVnd) ||
      input.amountPaidVnd < 0) {
    throw new RangeError("INVALID_AMOUNT");
  }
  if (!Number.isFinite(input.hoursUntilDispatch) ||
      input.hoursUntilDispatch < 0) {
    throw new RangeError("INVALID_HOURS");
  }

  const rateBps = input.hoursUntilDispatch >= 48
    ? 0
    : input.hoursUntilDispatch >= 24 ? 500 : 1_000;

  return Number(
    (BigInt(input.amountPaidVnd) * BigInt(rateBps) + 9_999n)
    / 10_000n
  );
}

export class CustomerCancellationApi {
  quote(input: CustomerQuoteInput) {
    if (input.orderId.length === 0) {
      throw new RangeError("INVALID_ORDER_ID");
    }

    const feeVnd = calculateCancellationFeeVnd({
      amountPaidVnd: input.amountPaidVnd,
      hoursUntilDispatch: input.hoursUntilDispatch,
    });

    return {
      orderId: input.orderId,
      cancellationFeeVnd: feeVnd,
      refundVnd: input.amountPaidVnd - feeVnd,
    };
  }
}

export class SupportDeskCancellationService {
  preview(input: SupportPreviewInput) {
    if (input.id.length === 0) {
      throw new Error("SUPPORT_ORDER_ID_REQUIRED");
    }

    const fee = calculateCancellationFeeVnd({
      amountPaidVnd: input.paidAmount,
      hoursUntilDispatch: input.hoursToDispatch,
    });

    return {
      id: input.id,
      fee,
      refundAmount: input.paidAmount - fee,
    };
  }
}

export class PartnerCancellationAdapter {
  quote(input: PartnerQuoteInput) {
    if (input.reference.length === 0) {
      throw new TypeError("PARTNER_REFERENCE_REQUIRED");
    }

    const feeVnd = calculateCancellationFeeVnd({
      amountPaidVnd: input.amount,
      hoursUntilDispatch: input.dispatchHours,
    });

    return {
      reference: input.reference,
      feeVnd,
      refundableVnd: input.amount - feeVnd,
    };
  }
}
~~~

**What was consolidated:** validation and the cancellation-fee formula live in one named function with a canonical input. When fee tiers change, the owner edits one place and tests the policy in one place.

**What stays at the boundary:** each facade preserves its method name, request type, response field names, identifier errors, and mapping. Callers need not know the internal policy function's name, nor are they forced onto a unified DTO.

**What not to do:** turn **calculateCancellationFeeVnd** into a new public API just so every module calls it directly and bypasses facades. If you publish the policy, define explicit versioning, access control, and its own contract. To test the policy directly, an internal module can export the function for sibling files within the package while omitting it from the public package entrypoint. Exact encapsulation depends on project packaging. The example uses `BigInt`, so the runtime and TypeScript target require ES2020 or higher.

### 6.2. Responsibility diagram after refactoring

~~~text
CustomerCancellationApi.quote(input)
          |
          | keeps customer request/response
          v
   calculateCancellationFeeVnd(canonical input)
          ^
          | keeps support request/response
SupportDeskCancellationService.preview(input)

PartnerCancellationAdapter.quote(input)
          |
          +----> same canonical policy

Each facade keeps its own contract; the policy has one owner.
~~~

In real code, facades may live in separate packages while the policy lives in a domain/application module all three may depend on. Ensure clean dependency direction so the domain never imports controllers or adapters. The diagram illustrates logical relationships; it does not mandate placing all classes in one file.

## 7. Testing to prove both consolidation and contract preservation

Do not test only the shared policy. You need at least three test layers:

1. **Policy tests:** 48/24-hour boundaries, rounding, validation, and boundary inputs.
2. **Adapter contract tests:** field names, methods, error codes, and return structures for each consumer stay intact.
3. **Before/after characterization tests:** representative inputs from legacy behavior; if legacy behavior had an approved bug fix, separate it from compatibility refactoring.

### 7.1. Tests for the canonical policy

~~~ts
import { describe, expect, it } from "vitest";
import { calculateCancellationFeeVnd } from "./cancellation-fee-policy";

describe("cancellation fee policy", () => {
  it("charges zero fee at exactly 48 hours", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 48,
    })).toBe(0);
  });

  it("uses 5 percent rate at exactly 24 hours", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 24,
    })).toBe(501);
  });

  it("uses 10 percent rate just under 24 hours", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 23.5,
    })).toBe(1_001);
  });

  it("rounds up to whole VND", () => {
    expect(calculateCancellationFeeVnd({
      amountPaidVnd: 1,
      hoursUntilDispatch: 23,
    })).toBe(1);
  });

  it("rejects negative, fractional, or unsafe amounts", () => {
    for (const amount of [-1, 1.5, Number.NaN, Infinity]) {
      expect(() => calculateCancellationFeeVnd({
        amountPaidVnd: amount,
        hoursUntilDispatch: 30,
      })).toThrow(new RangeError("INVALID_AMOUNT"));
    }
  });

  it("rejects negative or non-finite hours", () => {
    for (const hours of [-1, Number.NaN, Infinity]) {
      expect(() => calculateCancellationFeeVnd({
        amountPaidVnd: 10_000,
        hoursUntilDispatch: hours,
      })).toThrow(new RangeError("INVALID_HOURS"));
    }
  });
});
~~~

In a real project, policy tests can import the function from the **internal module** as shown, while the public package entrypoint hides it from consumers. If architecture rules forbid direct internal imports, test through public facades rather than widening public APIs solely for tests.

### 7.2. Contract tests for all three facades

~~~ts
import { describe, expect, it } from "vitest";
import {
  CustomerCancellationApi,
  SupportDeskCancellationService,
  PartnerCancellationAdapter,
} from "./cancellation-apis";

describe("external cancellation contracts", () => {
  it("preserves Customer API response", () => {
    const api = new CustomerCancellationApi();

    expect(api.quote({
      orderId: "ORD-1",
      amountPaidVnd: 10_001,
      hoursUntilDispatch: 24,
    })).toStrictEqual({
      orderId: "ORD-1",
      cancellationFeeVnd: 501,
      refundVnd: 9_500,
    });
  });

  it("preserves Support Tool response", () => {
    const service = new SupportDeskCancellationService();

    expect(service.preview({
      id: "ORD-1",
      paidAmount: 10_001,
      hoursToDispatch: 23.5,
    })).toStrictEqual({
      id: "ORD-1",
      fee: 1_001,
      refundAmount: 9_000,
    });
  });

  it("preserves Partner API response", () => {
    const adapter = new PartnerCancellationAdapter();

    expect(adapter.quote({
      reference: "EXT-1",
      amount: 10_001,
      dispatchHours: 48,
    })).toStrictEqual({
      reference: "EXT-1",
      feeVnd: 0,
      refundableVnd: 10_001,
    });
  });

  it("preserves boundary-specific identifier errors", () => {
    const customer = new CustomerCancellationApi();
    const support = new SupportDeskCancellationService();
    const partner = new PartnerCancellationAdapter();

    expect(() => customer.quote({
      orderId: "",
      amountPaidVnd: -1,
      hoursUntilDispatch: -1,
    })).toThrow(new RangeError("INVALID_ORDER_ID"));

    expect(() => support.preview({
      id: "",
      paidAmount: -1,
      hoursToDispatch: -1,
    })).toThrow(new Error("SUPPORT_ORDER_ID_REQUIRED"));

    expect(() => partner.quote({
      reference: "",
      amount: -1,
      dispatchHours: -1,
    })).toThrow(new TypeError("PARTNER_REFERENCE_REQUIRED"));
  });

  it("preserves shared validation errors after valid identifier", () => {
    const customer = new CustomerCancellationApi();

    expect(() => customer.quote({
      orderId: "ORD-2",
      amountPaidVnd: -1,
      hoursUntilDispatch: 30,
    })).toThrow(new RangeError("INVALID_AMOUNT"));

    expect(() => customer.quote({
      orderId: "ORD-2",
      amountPaidVnd: 10_000,
      hoursUntilDispatch: -1,
    })).toThrow(new RangeError("INVALID_HOURS"));
  });
});
~~~

**Contract tests do not force all three responses to share field names.** They verify each consumer still gets its exact contract while the shared policy yields the same business result. That is a crucial boundary in this lesson.

### 7.3. Before/after outcome comparison

For an amount of **10,001 VND**:

| Remaining time | Fee | Refund |
| ---: | ---: | ---: |
| 48 hours | 0 VND | 10,001 VND |
| 24 hours | 501 VND | 9,500 VND |
| 23.5 hours | 1,001 VND | 9,000 VND |

Before refactoring, all three functions must match this table. After refactoring, the shared policy produces these values; all three facades simply map them to their respective responses. If one channel truly needs a different table by contract, do not force it into the shared policy without an explicit decision.

**The test snippets in this lesson were not executed against a repository.** They illustrate the kinds of evidence required. In real implementation, run the test suite, type-checker, and contract/integration tests in your project environment.

## 8. Out-of-scope contracts encompass more than DTOs

Preserving response field names is necessary yet insufficient. An external facade may also commit to:

| Contract aspect | Example to preserve |
| --- | --- |
| **HTTP route/method** | **POST /orders/{id}/cancellation-quote** does not silently change route |
| **Status codes** | **400**, **404**, **409** returned under existing rules |
| **Error body** | **code**, **message**, **traceId** keep schema and meaning |
| **Request fields** | **paidAmount** stays integer VND, not switched to a decimal string |
| **Response fields** | **refundAmount** does not get renamed to **refundVnd** |
| **Auth scope** | Partners can view only their own orders |
| **Idempotency** | Quoting is a read operation and never accidentally creates a cancellation |
| **Timing** | Sync/async behavior, timeouts, and cancellation behave identically |
| **Side effects** | Preview emits no events and writes no DB rows if it did not before |
| **Versioning** | Legacy consumers keep working during committed support windows |

If the adapters in this lesson were real HTTP controllers, they could call a shared application service while preserving legacy routes, statuses, and DTOs. This lesson models methods/DTOs to focus on responsibility without assuming a specific web framework.

### 8.1. Keep the domain policy ignorant of HTTP

~~~text
Customer HTTP Controller ----\
Support Application Service ---+--> CancellationFeePolicy
Partner Protocol Adapter -----/

CancellationFeePolicy does not import:
- HTTP request/response
- framework controllers
- partner SDKs
- persistence entities
~~~

Dependencies should point inward from boundaries toward use cases/policies per project architecture. If **CancellationFeePolicy** starts returning **HttpStatusCode** or knowing **PartnerReferenceDto**, responsibilities mix again.

## 9. Handling legitimate differences inside adapters

An adapter is not boilerplate when it translates an external contract into internal inputs:

~~~ts
// Example mapping partner fields into policy input.
const policyInput = {
  amountPaidVnd: partnerRequest.amount,
  hoursUntilDispatch: partnerRequest.dispatchHours,
};
~~~

This is **boundary mapping**. It should be explicit, tested, and free of duplicated formulas. An adapter may also translate:

- External partner references to internal order IDs.
- Currency or time units per contract.
- Internal error codes to partner error codes.
- Null/undefined or external enums into internal representations.
- Protocol-mandated sequencing, retries, and idempotency.

**Never convert units by guessing.** If a partner sends cents or minutes, verify the contract and convert explicitly. This lesson's examples assume all three amounts are VND and all hours are hours.

### 9.1. Do not delete mappings just to make three DTOs identical

If all three APIs use different field names for historical reasons, renaming everything to **amountPaidVnd** can cause costly migrations for little gain. Keeping external names and mapping to **CancellationFeeInput** separates **boundary vocabulary** from **policy vocabulary**.

## 10. Distinguishing one source of truth from one giant central service

Consolidating responsibility is often misunderstood as building a **UniversalService**:

~~~ts
class CancellationManager {
  validateCustomerRequest() {}
  validatePartnerRequest() {}
  validateSupportRequest() {}
  parseHttpHeaders() {}
  loadOrderFromDatabase() {}
  calculateFee() {}
  writeAudit() {}
  publishEvent() {}
  formatPartnerResponse() {}
  formatCustomerResponse() {}
  retryPaymentProvider() {}
}
~~~

This class has far too many reasons to change. It mixes **boundaries, orchestration, policy, persistence, side effects, and formatting**. That becomes a **Large Class**, **God Object**, or a new coupling bottleneck.

Place the single source of truth at the right level:

- **Domain policy** for pure fee formulas.
- **Application service** for orchestrating data loading and calling the policy.
- **Adapters/controllers** for protocols and external contracts.
- **Repository** for persistence.
- **Event/audit components** for side effects if the use case needs them.

Not every project needs all five layers. A small module may use one policy function and three facades. Organize around **real reasons to change**, not a theoretical layer count.

## 11. When should you not merge rules?

Before merging two pieces of logic, check these differences:

| Difference | Example | How to handle |
| --- | --- | --- |
| **Contract-specific policy** | Partner A charges zero fee within 12 hours while internal customers use 24 hours | Separate named policy or owned configuration parameters |
| **Different bounded context** | Cancelling a retail order vs. cancelling a freight booking | Keep policies separate if meaning, risk, and decision-makers differ |
| **Different units** | VND fees vs. USD cents | Normalize units at boundary or use Money value objects |
| **Different data sources** | Estimated arrival time vs. committed delivery time | Verify semantics and sources of truth |
| **Different evaluation timing** | Quote at request time vs. final fee at commit time | Separate preview from execution decision |
| **Different side effects** | One use case only previews while another cancels and refunds | Share calculation policy if appropriate; keep orchestration separate |
| **Different rounding** | Accounting rounds per line, partners round on totals | Do not force together when rules genuinely differ |

**Matching formulas today is not enough.** Trace requirement sources and change history. If stakeholders have independent authority to alter policies, a shared helper creates false coupling: changing one breaks the other.

### 11.1. When parameterizing a policy makes sense

~~~ts
type CancellationRule = Readonly<{
  freeHours: number;
  reducedFeeHours: number;
  reducedRateBps: number;
  fullRateBps: number;
}>;
~~~

Parameterization works only when those values are truly **parameters of the same policy** with clear ownership, validation, and versioning. If each partner has its own workflow, giant configs with flags turn the policy into a tangled `if/else` engine.

## 12. What do characterization tests and contract tests protect?

When refactoring legacy code, documentation often fails to fully describe behavior. **Characterization tests** capture what the system currently does on representative inputs. **Contract tests** capture what consumers are entitled to rely on at boundaries.

| Test type | Purpose | Example in this lesson |
| --- | --- | --- |
| **Characterization** | Record outputs and errors before moving logic | Three facades at 48h, 24h, 23.5h |
| **Policy unit test** | Guard the single rule after consolidation | 0%, 5%, 10%, `ceil`, invalid inputs |
| **Adapter contract** | Preserve shapes and errors per consumer | **cancellationFeeVnd** vs **fee** vs **feeVnd** |
| **Integration** | Verify wiring between controller/use case/policy | Each endpoint invokes the policy and keeps HTTP response |
| **Compatibility** | Guard legacy consumers during transition | Versioned SDK or partner fixtures |
| **Regression** | Prevent previously seen bugs from returning | Support channel does not fall behind on threshold |

Tests should not lock internals to a specific class or private function name. Prefer **public behavior and boundaries**. If testing a private policy directly forces exporting internals just for tests, place tests at module level or run through public facades.

### 12.1. Testing error precedence

In the example, each facade validates IDs first, then the policy validates amount, then hours. Thus a request with both an empty ID and negative amount must receive the channel's ID error. Moving ID validation into the shared policy could alter error precedence. Tests should explicitly verify:

- Invalid ID and invalid amount together: boundary's ID error.
- Valid ID, invalid amount, and invalid hours: amount error.
- Valid ID and amount, invalid hours: hours error.

Error ordering can be an observable part of a contract, especially in public APIs. Do not alter precedence just because merging validation into one shared function feels convenient.

## 13. Migration: consolidating internals without forcing consumers to change simultaneously

A safe migration can proceed in phases:

1. **Measure baseline:** record outputs and errors across all three facades for representative inputs.
2. **Create internal shared policy:** keep the three classes and public methods untouched, moving only the formula into the policy.
3. **Migrate one facade at a time:** update one adapter and run its contract tests.
4. **Cross-check channels:** identical business inputs must yield identical fees/refunds under the verified policy.
5. **Roll out across boundaries:** if modules release independently, manage dependency versions and rollout order.
6. **Observe:** monitor mapping errors, outcome discrepancies, legacy API traffic, and unexpected failures.
7. **Keep legacy APIs intact:** do not rename fields or routes merely because internal policy logic was consolidated.
8. **Plan separate migrations if needed:** changing DTOs or removing public methods requires versioning/deprecation and support windows.

~~~text
Before:
Customer formula ----\
Support formula ------+---- multiple policy sources
Partner formula -----/

Phase 1:
Customer facade ------\
Support facade --------+----> Shared policy
Partner facade -------/
       (contracts unchanged)

Phase 2, if approved:
Legacy consumer -> legacy adapter/version --\
                                            +--> Shared use case/policy
New consumer -> new contract ---------------/
~~~

"Phase 2" is not mandatory. If external APIs are stable with no reason to change, **keeping them indefinitely** is a completely reasonable choice.

## 14. Metrics and evidence for evaluating Shotgun Surgery

Do not use "too many files" as the sole criterion. Collect evidence:

| Metric/evidence | Question answered | Limitation |
| --- | --- | --- |
| Copies of the formula or condition | How many execution sources exist for one policy? | Syntactic similarity does not guarantee identical meaning |
| Modules edited when one policy changes | Degree of responsibility dispersion | Legitimate cross-layer features also edit many modules |
| Incidents of copies producing different outputs | Are there policy-sync defects? | Needs comparable logs/inputs |
| Commits repeating the same logic edits | Is the same change made multiple times? | May reflect intentional multi-implementation fixes |
| Bugs missed on one channel | Real-world cost of dispersed truth | Depends on detection and bug reporting |
| Adapters strictly mapping fields | Are boundaries kept clean? | Adapters are not redundant if they guard contracts |
| Places validating the same policy independently | Is the rule duplicated? | Per-API identifier validation may legitimately differ |
| Difficulty testing policy changes | Can the policy be tested standalone? | Some policies depend on external data/systems |
| Review time and revision rounds | Did refactoring make changes easier to understand? | Requires comparing equivalent changes |
| Post-rollout error rate | Were boundary contracts broken? | Zero reported errors does not prove zero affected consumers |

A practical target is **one execution source per verified policy**, not a single class for the entire module.

## 15. Investigating the codebase systematically

### 15.1. Searching for copies using business vocabulary

In a real project, start by searching rule names, fields, constants, and error messages. Illustrative commands:

~~~bash
rg -n "cancellationFee|refundAmount|hoursUntilDispatch" src
rg -n "INVALID_AMOUNT|INVALID_HOURS|QUOTA_EXCEEDED" src
rg -n "0\\.05|0\\.1|500|1000" src
~~~

Search results are only candidate lists. A constant like `0.05` can belong to unrelated policies; conversely, the same formula can appear under varied names and forms. Inspect callers, input mappings, tests, and requirement sources.

### 15.2. Building an owner-and-contract matrix

| Location | What does it currently own? | Intentional difference? | Should it merge? |
| --- | --- | --- | --- |
| Customer API | Request/response fields, customer ID error | Yes | Keep facade |
| Support Service | Support tool fields and errors | Yes | Keep facade |
| Partner Adapter | Partner protocol vocabulary and errors | Yes | Keep adapter |
| Fee formula | Thresholds, rates, rounding | No, per assumption | Merge |
| Refund subtraction | Amount minus fee | No difference in example | Can share once verified |
| Load order | Data source, authorization, tenant | May differ by channel | Do not pull into pure policy |

### 15.3. Reading change history

A strong signal is commit history showing teams editing three near-identical snippets on every threshold change, sometimes missing one and shipping a follow-up hotfix. Inspect diffs, issues, and bug reports to confirm **the same reason to change**. Never conclude solely from three files appearing in the same commit if they are only boundary wiring.

## 16. Refactoring techniques that may fit

| Technique | When to use | What to protect |
| --- | --- | --- |
| **Extract Function** | A pure calculation repeats with identical semantics | Inputs, errors, validation order, and rounding |
| **Move Method** | A rule clearly belongs to another owner | Do not move I/O/transport into domain accidentally |
| **Extract Class** | Policy holds substantial data/rules and its own lifecycle | Avoid Large Class or superfluous abstraction layers |
| **Introduce Parameter Object** | Related parameters of matching types easily swapped | Do not alter defaults, nulls, or units |
| **Replace Conditional with Polymorphism/Strategy** | Policies are genuinely interchangeable | Shared contract and valid combinations |
| **Facade/Adapter** | External contracts must hold while internals change | Error mapping, response shapes, and versions |
| **Encapsulate Field** | Multiple places mutate data owned by one object | Write access and invariants |
| **Pull Up Method** | Subclasses share contractually identical behavior | Do not pull up semantically distinct policies |
| **Replace Inheritance with Delegation** | Wrong inheritance hierarchy used only for reuse | Subtype identity and extension APIs |

**Do not pick a technique before identifying responsibilities.** If a rule only needs a pure function, Extract Function suffices. If the policy carries state or collaborators, Extract Class fits better. If distinct policies share a contract, Strategy helps. Adapters preserve boundary contracts when needed.

## 17. Common mistakes

**Standardizing all DTOs.** Renaming **cancellationFeeVnd**, **fee**, and **feeVnd** to one name can break published APIs without reducing formula copies.

**Merging all validations.** **orderId**, **id**, and **reference** may follow different rules. Centralize validation in the policy only when contracts truly match.

**Creating a UniversalManager.** A class doing HTTP, DB, authorization, policy, mapping, and events acquires too many reasons to change.

**Merging two policies solely because today's formula matches.** If owners, effective times, or data sources differ, a shared abstraction creates false coupling.

**Changing error codes when moving validation.** Callers may distinguish ID, amount, hours, and eligibility errors; keep boundary mappings intact.

**Changing validation order.** Requests with multiple invalid fields may receive a different error after refactoring; write tests for precedence when part of the contract.

**Exposing the policy as a public API without versioning.** New consumers may couple to internal functions, making future policy evolution difficult.

**Deleting adapters because they look like boilerplate.** Adapters protect external contracts and house intentional translations.

**Testing the policy while skipping adapter tests.** A right formula does not prove each consumer's JSON, fields, and error codes remain intact.

**Testing each facade separately without verifying shared policy alignment.** All three suites can pass with three different formulas; test shared thresholds or one single policy.

**Mixing business edits into refactoring.** Changing thresholds, rounding, or fee-lock timing is a policy change needing separate requirements and tests.

**Measuring success by reduced file count.** The goal is one rule owner, clear boundaries, and compatible consumers; adapters may rightly remain.

## 18. Practice scenarios

### Scenario A — Same rule across three channels

Customer portal, support tool, and partner API all charge a 5% cancellation fee over the same time window. Each uses different field names yet identical VND amounts, hours until dispatch, and rounding.

**Question:** Which parts should be consolidated and which preserved?

**Hint:** consolidate the fee-calculation policy and threshold tests; preserve adapters, request/response shapes, and channel-specific errors if they are committed external contracts.

### Scenario B — Two policies sharing only a formula

Internal orders cancel free 24 hours ahead, while partners have a contract granting free cancellation 12 hours ahead. Currently both charge 10% below 12 hours.

**Question:** Should both use one shared policy with a fixed threshold?

**Hint:** not if both owners can change independently. Keep separate policies or explicitly owned configurations; do not assume identical formulas today mean identical policies.

### Scenario C — Different external DTOs

Customer API returns **refundVnd**; Partner API returns **refundableVnd**. The team wants to rename both to **refundVnd** during refactoring.

**Question:** Is renaming required to consolidate the policy?

**Hint:** no. The internal policy can return one canonical value; adapters map to each contract's field. Renaming responses is a separate API migration.

### Scenario D — One class with too many responsibilities

After refactoring, **CancellationManager** has 18 methods for loading orders, validating three request types, computing fees, writing audits, calling the payment provider, and formatting responses.

**Question:** Has Shotgun Surgery been resolved?

**Hint:** it may simply have turned into a Large Class. Separate pure policy, orchestration, repository, and adapters by actual reasons to change; no need for a layer per tiny method.

### Scenario E — Different error mappings

Customer API requires **INVALID_ORDER_ID**, Support Tool requires **SUPPORT_ORDER_ID_REQUIRED**, Partner API requires **PARTNER_REFERENCE_REQUIRED**. A shared helper throws **INVALID_ID** for all.

**Question:** Can external contracts be preserved?

**Hint:** boundaries must continue validating/mapping their own identifier errors before invoking the shared policy. Keep ID validation out of the policy helper if contracts differ.

### Scenario F — One missed copy

The team updates fee tiers in Customer API and Support Tool while Partner API keeps the old threshold. No runtime errors occur; partner customers simply receive different refund amounts.

**Question:** What evidence confirms Shotgun Surgery, and what tests are needed?

**Hint:** compare identical inputs across channels, read commit history and business rules. After consolidation, unit-test policy thresholds in one place and contract-test each adapter's mapping/response.

### Scenario G — Quoting vs. executing cancellation

One API only computes preview fees; another executes cancellation, persists to DB, and emits events. Both need the same formula.

**Question:** Can both use cases be merged into one service?

**Hint:** they can share the fee-calculation policy while keeping orchestration separate. Preview must never write data or emit events accidentally; execution needs transactions/idempotency and its own error contract.

### Scenario H — A published legacy API

The partner SDK calls **PartnerCancellationAdapter.quote** with field **reference**. The team created the new policy and wants to delete the adapter so everywhere calls **calculateCancellationFeeVnd**.

**Question:** What must happen before deletion?

**Hint:** check consumers, versions, error mappings, and schemas; retain the adapter throughout the support lifecycle with proper deprecation/migration if needed. Consolidating the policy does not render a public adapter obsolete.

## 19. Pre-consolidation checklist

1. **Concrete change:** Which sites must one business change edit? Are there duplicated rules or legitimate boundaries?
2. **Semantics:** Do snippets share policy, units, thresholds, rounding, and timing?
3. **Owner:** Who has authority over the rule? Is there one real owner or independent bounded contexts?
4. **Boundaries:** Which APIs, routes, DTOs, fields, statuses, errors, auth rules, and versions are out of scope?
5. **Validation:** Which shared rules can centralize? Which identifier/transport validations must stay separate?
6. **Side effects:** Is the policy pure? Which layers own DB, events, audits, retries, and transactions?
7. **Design:** What is the smallest fit among a pure function, domain policy, service, or Strategy?
8. **Contracts:** Are public methods, request/response shapes, nulls, errors, and validation order preserved?
9. **Tests:** Are characterization, policy unit, adapter contract, and integration tests in place?
10. **Migration:** Have external-repo consumers, SDKs, partners, and legacy jobs been inventoried?
11. **Trade-offs:** Have we avoided creating a Large Class, God Object, Premature Generalization, or new circular dependencies?
12. **Post-edit evidence:** How many places must edit for an equivalent policy change? Do adapters still honor their contracts?

## Key takeaways

- **Shotgun Surgery signals that a change to one policy forces editing many scattered copies**, usually because responsibility lacks a clear owner.
- **Consolidating internal responsibility does not require merging external contracts**: preserve method names, DTOs, fields, errors, routes, and versions promised to consumers.
- **One canonical policy can sit behind multiple facades/adapters**, with each boundary translating requests/responses and channel-specific validation without copying formulas.
- **Merge only when semantics, units, timing, authority, and reasons to change genuinely align**; matching syntax today is not enough to prove a single policy.
- **Use characterization tests, policy tests, contract tests, and change evidence** to verify outcomes; avoid turning Shotgun Surgery into a Large Class or overly broad abstraction.
