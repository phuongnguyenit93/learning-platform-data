# Distinguishing Small Components With Clear Responsibilities From Unnecessary Classes

A class with only ten lines is not necessarily a *code smell*. Conversely, a class with hundreds of lines does not automatically need further splitting. When encountering a **low-value structure**, what needs evaluating is: **does it own a clear responsibility, protect a rule, establish a dependency boundary, or support a concrete change requirement?**

In the **Low-Value Structures** chapter of the Code Smell module, we practice identifying useful design boundaries and distinguishing them from classes that only forward calls, duplicate names unnecessarily, or introduce unused abstractions. The overarching concern remains maintainability: signals such as Long Method, Large Class, Duplicate Code, Feature Envy, or Shotgun Surgery must be verified through context, tests, change history, and change propagation; there is no formula stating "fewer classes is always better" or "more classes is always cleaner."

After this lesson, learners will be able to:

- Explain why **size is not synonymous with responsibility value**.
- Distinguish a small class with clear invariants/policies from a *Lazy Class* that merely adds a call layer.
- Check whether an intermediate layer protects a contract, hides infrastructure, coordinates I/O, or provides a real extension point.
- Choose **Inline Class**, **Inline Function**, or keep the existing structure while preserving behavior through testing.
- Know when not to delete a small adapter, facade, or wrapper even if its body is a single line.

## 1. "Small Class" and "Low-Value Class" Are Two Different Assessments

Both classes below are very short, yet they own different responsibilities:

```ts
// Small class, but enforces a domain invariant.
class CustomerId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static parse(raw: string): CustomerId {
    const value = raw.trim();
    if (value.length === 0) {
      throw new Error("EMPTY_CUSTOMER_ID");
    }
    return new CustomerId(value);
  }
}

// Class that merely forwards the call verbatim, expressing no rule yet.
class CustomerIdForwarder {
  constructor(private readonly parser: typeof CustomerId) {}

  parse(raw: string): CustomerId {
    return this.parser.parse(raw);
  }
}
```

`CustomerId` is short yet meaningful: code cannot create a valid instance through the factory if the string is empty after `trim()`, and the data stored in the object cannot be mutated arbitrarily by callers via the public API. It can help use cases standardize how identifiers are created. Meanwhile, `CustomerIdForwarder` currently only **changes the call path** from `CustomerId.parse(raw)` to `forwarder.parse(raw)` without adding invariants or behavior.

The word "currently" matters: if the forwarder is used to preserve a public compatibility contract, apply permission checks, record metrics, or hide a specific library, it **may carry a real responsibility**. You must not conclude from a one-line method alone.

| Perspective | Valuable Small Component | Potentially Low-Value Component |
| --- | --- | --- |
| **Responsibility** | Can be stated clearly in one business or architectural sentence | Description is merely "forwards to class X" |
| **Invariants / policy** | Enforces a rule callers cannot bypass | Does not validate, transform, or coordinate |
| **Dependencies** | Isolates an external mechanism or limits knowledge | Adds a hop without reducing required knowledge |
| **Change** | Has its own reason to change, reflected in history/requirements | Always changes with the wrapped class, duplicating API 1:1 |
| **Testing** | Has independent tests proving the contract to preserve | Tests only verify "calling method A calls B" |
| **Long-term benefit** | Narrows change scope and protects consistency | Adds extra files, constructors, DI, names, and indirection to trace |

A class does not need to satisfy every criterion in the left column to be kept; a stable API boundary or adapter can be worthwhile even without business conditionals. The table is an **investigation guide**, not an automated scoring sheet.

## 2. Signs Worth Inspecting in a Codebase

A structure may be suspect when:

1. **A wrapper forwards all methods** with the same names, parameters, and results without doing anything else.
2. **Two classes always change together**: changing a signature in the lower class forces matching edits in the upper class, with no separate API owner.
3. **The class name sounds organizational rather than responsibility-based**, such as `DataManager`, `GeneralHelper`, or `ServiceFacade`, without being able to explain concrete behavior.
4. **An abstraction has exactly one implementation and no confirmed expected variation**; it may have been created purely "just in case we need it later."
5. **A previously useful class lost its responsibility** after refactoring, leaving only a few forwarding calls with no contract, permissions, metrics, or lifecycle to preserve.
6. **Reading a single use case requires jumping through multiple forwarding classes**, while every layer still needs to know how the deepest layer works.

These signs can relate to *Lazy Class*, *Middle Man*, *Speculative Generality*, or *Message Chains*. However, many small classes with one implementation are completely legitimate: **ports/adapters shielding external dependencies**, small invariant-rich domain models, or components at security boundaries. A name ending in "Helper" does not itself prove bad design; examine the actual tasks the code owns.

A more practical question than "how many lines does the class have?" is: **If we remove this class, what extra rules or dependencies will the remaining code have to learn?** If removing it preserves behavior, boundaries, and modifiability with less code, it is a reasonable candidate to inline. If removing it forces callers to know SQL, provider JSON schemas, currency policies, or transaction setup, the class provides valuable encapsulation.

## 3. Before Refactoring: A Useful Rule and a Forwarding Layer

Consider a checkout service calculating the payable amount in VND. The **example contract**:

- `subtotalMinor`, `discountMinor`, and `shippingMinor` are non-negative integers within JavaScript's safe integer range. VND is represented in dong, the smallest unit in this example.
- `discountMinor` must not exceed `subtotalMinor`.
- `payableMinor = subtotalMinor - discountMinor + shippingMinor`, and the result must be a safe integer.
- Invalid data throws an error without mutating any external state. The calculation component does not call databases or payment gateways.

First, a shared input type:

```ts
type QuoteInput = Readonly<{
  subtotalMinor: number;
  discountMinor: number;
  shippingMinor: number;
}>;
```

The `VndQuoteCalculator` class is relatively small yet contains meaningful rules:

```ts
class VndQuoteCalculator {
  calculate(input: QuoteInput): number {
    const {
      subtotalMinor,
      discountMinor,
      shippingMinor,
    } = input;

    for (const amount of [
      subtotalMinor,
      discountMinor,
      shippingMinor,
    ]) {
      if (!Number.isSafeInteger(amount) || amount < 0) {
        throw new Error("INVALID_AMOUNT");
      }
    }

    if (discountMinor > subtotalMinor) {
      throw new Error("DISCOUNT_EXCEEDS_SUBTOTAL");
    }

    const payableMinor =
      subtotalMinor - discountMinor + shippingMinor;
    if (!Number.isSafeInteger(payableMinor)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
    return payableMinor;
  }
}
```

In the application under review, another class simply delegates to `VndQuoteCalculator`:

```ts
class QuoteFacadeBefore {
  constructor(
    private readonly calculator: VndQuoteCalculator
  ) {}

  calculate(input: QuoteInput): number {
    return this.calculator.calculate(input);
  }
}

function prepareCheckoutBefore(
  input: QuoteInput,
  facade: QuoteFacadeBefore
): number {
  return facade.calculate(input);
}

const calculator = new VndQuoteCalculator();
const facade = new QuoteFacadeBefore(calculator);
const total = prepareCheckoutBefore({
  subtotalMinor: 400_000,
  discountMinor: 40_000,
  shippingMinor: 30_000,
}, facade);

console.log(total); // 390000
```

To keep the scope clear, assume `QuoteFacadeBefore` is an **internal class**, not exported for an SDK, has no decorators/transactions attached, is not discovered by a framework via reflection, holds no cache/metrics, performs no authorization, and has no special runtime configuration. The checked callers in the example all invoke the same `calculate` method. This is contextual information that must be verified in a real system—it cannot be guessed from a one-line method.

Observations:

| Component | Observed Responsibility | Value When Rules Change |
| --- | --- | --- |
| `VndQuoteCalculator` | Validates amounts, discount constraints, computes payable total, guards against overflow | Modify and test the total calculation policy in one place |
| `QuoteFacadeBefore` | Forwards `calculate(input)` to calculator unchanged | No independent responsibility or public contract observed |
| `prepareCheckoutBefore` | Illustrates a caller needing the total | Can call calculator directly if the facade disappears |

Because the **rule** resides in `VndQuoteCalculator`, deleting this class and copying the formula directly into every caller would lose the shared point of ownership. Conversely, inlining `QuoteFacadeBefore` can remove one dependency layer without scattering the formula.

## 4. After Refactoring: Remove the Middle Layer, Keep the Rule Owner

Under the verified assumptions, we apply **Inline Class** to `QuoteFacadeBefore`: redirect call sites to the object doing the actual work, then remove the forwarding class. `VndQuoteCalculator` retains its content and contract.

```ts
function prepareCheckoutAfter(
  input: QuoteInput,
  calculator: VndQuoteCalculator
): number {
  return calculator.calculate(input);
}

const priceRules = new VndQuoteCalculator();
const payable = prepareCheckoutAfter({
  subtotalMinor: 400_000,
  discountMinor: 40_000,
  shippingMinor: 30_000,
}, priceRules);

console.log(payable); // 390000
```

Once all callers are migrated, no code remains for `QuoteFacadeBefore`. We keep only:

```text
Before
  prepareCheckoutBefore
       -> QuoteFacadeBefore.calculate
           -> VndQuoteCalculator.calculate
               -> validate and calculate price

After
  prepareCheckoutAfter
       -> VndQuoteCalculator.calculate
           -> validate and calculate price
```

This yields concrete benefits: one fewer internal constructor, DI registration, and public concept; when tracing a pricing bug, there is no need to open a pass-through file; the pricing rule remains in one place. **Reducing layer count is not an end in itself**: if the facade actually had duties, deleting it would drop those duties.

### Keeping a Valuable Small Class: No Need to Convert Everything to Functions

`VndQuoteCalculator` has no mutable state and *could* be expressed as a pure function `calculateVndQuote`. However, that decision is separate from removing `QuoteFacadeBefore`:

- A pricing class with its own contract is acceptable if the system uses dependency injection, configures implementations, or groups multiple consistent behaviors of the same policy together.
- A pure function can be simpler when only an isolated computation is needed, with no state and no need to swap implementations via an interface.
- Whether using a class or a function, **validation and calculation must have one clear owner**. Split or inline based on comprehension cost, testability, and real change requirements.

In particular, do not conclude "a single-method class has low value." A 15-line `TaxPolicy` holding the exact tax rule, a `Money` value object protecting currency, or a 12-line adapter hiding an SDK are examples that can be small yet remain valuable.

## 5. Preserving Behavior With Before-and-After Tests

When simplifying structure, preserve **observable inputs, outputs, errors, and side effects** within the protected scope. In the example, both pricing call paths return an integer VND value and throw the same errors on contract violations.

The following illustrative Vitest suite can sit alongside the declarations of `QuoteInput`, `VndQuoteCalculator`, `QuoteFacadeBefore`, `prepareCheckoutBefore`, and `prepareCheckoutAfter` above (or import them from their modules):

```ts
import { describe, expect, it } from "vitest";

type CalculateQuote = (input: QuoteInput) => number;

const calculatorForTest = new VndQuoteCalculator();
const facadeForTest = new QuoteFacadeBefore(calculatorForTest);
const variants: Array<{ name: string; calculate: CalculateQuote }> = [
  {
    name: "before: caller through facade",
    calculate: (input) => prepareCheckoutBefore(input, facadeForTest),
  },
  {
    name: "after: caller uses calculator directly",
    calculate: (input) => prepareCheckoutAfter(input, calculatorForTest),
  },
];

for (const variant of variants) {
  describe(variant.name, () => {
    it("preserves quote calculation result", () => {
      const input: QuoteInput = {
        subtotalMinor: 400_000,
        discountMinor: 40_000,
        shippingMinor: 30_000,
      };
      expect(variant.calculate(input)).toBe(390_000);
      expect(input).toEqual({
        subtotalMinor: 400_000,
        discountMinor: 40_000,
        shippingMinor: 30_000,
      });
    });

    it("allows full discount up to subtotal", () => {
      expect(variant.calculate({
        subtotalMinor: 100_000,
        discountMinor: 100_000,
        shippingMinor: 15_000,
      })).toBe(15_000);
    });

    it("rejects negative and fractional numbers", () => {
      expect(() => variant.calculate({
        subtotalMinor: -1,
        discountMinor: 0,
        shippingMinor: 0,
      })).toThrow("INVALID_AMOUNT");

      expect(() => variant.calculate({
        subtotalMinor: 100.5,
        discountMinor: 0,
        shippingMinor: 0,
      })).toThrow("INVALID_AMOUNT");
    });

    it("rejects discount greater than subtotal", () => {
      expect(() => variant.calculate({
        subtotalMinor: 100,
        discountMinor: 101,
        shippingMinor: 0,
      })).toThrow("DISCOUNT_EXCEEDS_SUBTOTAL");
    });

    it("rejects total exceeding safe integer", () => {
      expect(() => variant.calculate({
        subtotalMinor: Number.MAX_SAFE_INTEGER,
        discountMinor: 0,
        shippingMinor: 1,
      })).toThrow("AMOUNT_OVERFLOW");
    });

    it("accepts zero total", () => {
      expect(variant.calculate({
        subtotalMinor: 0,
        discountMinor: 0,
        shippingMinor: 0,
      })).toBe(0);
    });
  });
}
```

In this example, `calculate` has no side effects; if the facade previously logged, wrapped transactions, retried, or emitted events, tests must capture those effects as well. Similarly, if the facade returned a `Promise` or mapped errors into another domain error type, you must not alter the contract while inlining. **Remove a forwarding path only after verifying no responsibility remains on that path.**

This illustrative test does not cover every JavaScript edge case or real package compatibility. For production code, also check callers, DI config, public exports, reflection, serialization, instantiation, and scoped integration behaviors. `this`-binding bugs when passing a method as a callback must also be considered: do not pass `calculator.calculate` directly if the method uses instance state without ensuring binding.

## 6. Four Types of Small Classes Worth Keeping When Responsibilities Are Clear

### 6.1. Small Value Objects Protecting Invariants

A `DateRange` may be only a few lines, yet it owns the `start <= end` invariant and the logic for checking whether a point in time lies inside the range:

```ts
class DateRange {
  private constructor(
    readonly startEpochMs: number,
    readonly endEpochMs: number
  ) {
    Object.freeze(this);
  }

  static create(startEpochMs: number, endEpochMs: number): DateRange {
    if (
      !Number.isSafeInteger(startEpochMs) ||
      !Number.isSafeInteger(endEpochMs) ||
      startEpochMs > endEpochMs
    ) {
      throw new Error("INVALID_DATE_RANGE");
    }
    return new DateRange(startEpochMs, endEpochMs);
  }

  contains(epochMs: number): boolean {
    return (
      Number.isSafeInteger(epochMs) &&
      epochMs >= this.startEpochMs &&
      epochMs <= this.endEpochMs
    );
  }
}
```

In this example, the interval is inclusive at both ends, uses milliseconds since the Unix epoch, and allows negative values (times before 1970). `DateRange` has little code, yet it restricts constructible states and centralizes comparison rules. If a pair of dates is only used in a single simple calculation, adding a class may not be necessary; its value rises when the same rule must be enforced across many places.

### 6.2. Adapters Hiding an External Provider

```ts
type Receipt = Readonly<{ id: string; amountMinor: number }>;

interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}

interface VendorMailSdk {
  sendMessage(payload: {
    subject: string;
    body: string;
  }): Promise<void>;
}

class VendorReceiptAdapter implements ReceiptSender {
  constructor(private readonly vendor: VendorMailSdk) {}

  send(receipt: Receipt): Promise<void> {
    return this.vendor.sendMessage({
      subject: "Receipt " + receipt.id,
      body: "Amount (minor units): " + receipt.amountMinor,
    });
  }
}
```

The adapter class is very small, yet it **translates an internal contract** (`ReceiptSender`) into the vendor's contract. The application service does not need to know the SDK's payload shape. When the vendor changes, the adapter has an independent reason to change. Security, idempotency, retries, error handling, and currency delivery requirements must still be checked in a real system; the example illustrates only the dependency boundary.

### 6.3. A Small Policy With Its Own Decision

```ts
class MarketingMessagePolicy {
  canSend(accountActive: boolean, consent: boolean): boolean {
    return accountActive && consent;
  }
}
```

The method is one line, yet if multiple marketing channels **share a single consent policy**, it can be a centralized point of business knowledge. Conversely, if two channels must change rules independently, sharing this class may be the **wrong abstraction**. Line count does not give the answer: policy ownership and change history matter.

### 6.4. A Facade Preserving a Stable Public Contract

```ts
// An SDK may have exposed this method externally.
class LegacyPricingApi {
  constructor(private readonly calculator: VndQuoteCalculator) {}

  calculateV1(input: QuoteInput): number {
    return this.calculator.calculate(input);
  }
}
```

If `calculateV1` is an API actively called by clients outside the application, the forwarding class carries a **compatibility responsibility** even at one line. Deleting it without a migration plan can break callers. In the initial `QuoteFacadeBefore` example, we intentionally verified it was internal only with no such contract; the two cases must not be conflated.

## 7. When Is a Small Structure Truly a Burden?

An intermediate class can gradually lose value after design changes. For example, `QuoteFacadeBefore` may once have converted currency units or cached results, before those responsibilities moved into the calculator and a separate adapter. The class remained purely forwarding because the team never reviewed deleting it.

Then the following can appear:

- **Flow-tracing cost:** a newcomer must open `CheckoutController` → `QuoteFacadeBefore` → `VndQuoteCalculator` just to find one validation check.
- **API-change cost:** whenever `calculate` changes signature, two classes must change even though only one place owns the rule.
- **Configuration overhead:** redundant constructors, dependency injection registrations, and mocks make test setup harder.
- **Misleading names:** names like "Facade," "Coordinator," or "Manager" suggest policy or orchestration when the code does nothing besides forwarding.
- **Risk of editing the wrong layer:** a developer may add validation in the middle layer, while callers invoking the calculator directly bypass that validation.

If these costs are observed, **Inline Class** makes more sense than adding explanatory comments to each class. Conversely, a class establishing a transaction or audit boundary still has real value even with short method bodies; decisions must rest on runtime behavior, annotations, middleware, and deployment contracts.

### Do Not Confuse "One Implementation" With "No Interface Needed"

An interface with only one implementation today can be worth keeping when it marks an **external boundary of the application**: domain/services do not depend directly on a vendor API; fake adapters are used in tests; or implementations are selected per environment. However, if an interface was created solely "in case there is a second implementation someday" with no confirmed substitution need, it may add cost without yet delivering value.

For instance:

```text
Application sending receipts:
  CheckoutService -> ReceiptSender (application contract)
                     -> VendorReceiptAdapter -> Vendor SDK

Application computing internal prices only:
  prepareCheckoutAfter -> VndQuoteCalculator
```

The two diagrams have different layer counts because **responsibilities and dependencies differ**. Do not apply the same number of architectural layers to every call path.

## 8. Distinguishing Low-Value Structures From Neighboring Code Smells

| Related Signal | Core Issue | How to Investigate |
| --- | --- | --- |
| **Lazy Class** | Class currently lacks enough responsibility to justify its existence cost | Inspect callers, reasons to change, contracts, and removability |
| **Middle Man** | An object mainly delegates to another object | Ask whether delegation protects invariants, transactions, or boundaries |
| **Speculative Generality** | Abstraction built for an unverified variation | Look for real use cases, change history, and confirmed variations |
| **Data Class** | Class holds only data while processing behavior lives elsewhere | Check whether invariants are scattered or Feature Envy exists |
| **Large Class** | One class carries multiple groups of responsibilities | Look for independent reasons to change; do not judge by line count |
| **Feature Envy** | Behavior mainly reads/modifies another object's data | Identify the rule owner; consider Move Method or service boundaries |
| **Shotgun Surgery** | One business change forces edits across many places | Inspect change history and dependencies, including forwarding classes |

A `Middle Man` is not always a code smell: a facade isolating third-party APIs, an anti-corruption layer translating terms between two domains, or an adapter attaching observability may need to exist. A `Data Class` can also be completely appropriate if it is a DTO purely transferring data. **Read responsibilities before applying a smell label.**

## 9. Decision Workflow for Keeping, Inlining, or Combining

An ordered checklist:

1. **Describe the responsibility in one sentence.** For each class, write "this class is responsible for..." without simply repeating the name of the function it calls. If you cannot state it, investigate further.
2. **Find all callers and configuration.** Check direct call sites, DI, reflection, decorators, dynamic imports, serialization, public exports, and instantiation sites. Never conclude from a single file.
3. **Identify invariants and boundaries.** Does the component own state checks, permissions, formatting, transactions, logging, retries, caching, SDK isolation, or a stable contract?
4. **Capture existing behavior.** Write or select tests covering return values, exceptions, side effects, execution order, and compatibility before deleting or merging.
5. **Choose the smallest change.** If the class only forwards, consider Inline Class. If an unused single-method abstraction exists, you may remove the interface layer. If two classes each hold a small part of a task with the same reason to change, consider merging them into one clear owner.
6. **Migrate callers and remove the old path.** Update module imports/exports, DI registrations, and API names within allowed scope. Avoid keeping two parallel call paths long-term without a retirement plan.
7. **Verify and compare benefits.** Run appropriate tests in the real project; measure how many places need edits when a rule changes, test difficulty, and classes to trace. Re-evaluate after new requirements arrive.

### The Boundary Between "Inlining" and "Changing Business Rules"

In the example, `VndQuoteCalculator` currently rejects `discountMinor > subtotalMinor`. If you delete the facade and simultaneously allow discounts to exceed the subtotal on your own initiative, that is a **behavior change**, no longer pure refactoring. Similarly, deleting a wrapper that retries can change provider call counts and returned errors; deleting a wrapper with a transaction can change data consistency.

A good refactoring makes code easier to understand and change **while preserving the agreed contract**. If you discover old behavior is wrong, document it with tests, confirm the new rule, and handle it as a separately verified business change.

## 10. Evaluate With Data, Not Line-Count Thresholds

The signals below help prioritize where to investigate; none is an automatic threshold for deleting a class:

| Signal | May Indicate | Limitation to Remember |
| --- | --- | --- |
| Class has one method / few lines | Small role, potentially easy to understand | Value objects, adapters, and policies are also often very small |
| 100% of methods forward identical parameters | Possible Middle Man | Proxies, compatibility facades, and decorators with contracts still have value |
| Class always changes with its dependency | No independent reason to change | Two classes changing together can reflect a valid cross-layer rule |
| Every test setup adds a pointless mock | Rising test setup cost | One mock can represent an I/O boundary worth keeping |
| More files must be opened to trace a calculation | Call path is harder to read | Security or dependency isolation may require multiple layers |
| Bug history of bypassed checks via multiple entry points | Unclear rule boundary | Trace real root causes; do not infer from occurrence count alone |
| Swapping providers only edits the adapter | Useful dependency boundary | Adapter contract tests are still needed |

If your team tracks metrics like LCOM, fan-in/fan-out, dependency count, class count, or test coverage, treat them as **clues**. They cannot explain why a class is kept for compatibility, who owns a policy, or how independently business changes occur.

## 11. Self-Practice Through Five Scenarios

**Scenario A — Should a single-method class be deleted?** `Money` has a factory checking currency, minor units, and same-currency addition, yet currently only one function calls addition. A teammate wants to replace the class with `number` to reduce file count.

Hint: replacing it with `number` can lose units, invariants, and mismatched-currency guards. Current caller count is not the sole evidence; assess reliability needs and how widely the money concept is used.

**Scenario B — A proxy that "does nothing."** An `InvoiceRepository` class has `save(record)` that only calls `databaseClient.insert(record)`, yet it keeps the domain unaware of the SDK and enables testing with a fake repository. Can it be inlined?

Hint: the class forms a clear dependency boundary, especially if the repository contract belongs to application/domain and the SDK belongs only in infrastructure. It can be kept despite a one-line body; still verify whether the interface and methods reflect a real abstraction.

**Scenario C — An internal wrapper with no remaining responsibility.** `QuoteFacade` has moved caching and validation into the calculator, is not exported or discovered by a framework, and now only forwards `calculate`; all callers live in one app with existing tests.

Hint: consider Inline Class as shown in the example, update callers, remove extra DI registrations, run before/after tests, and ensure error-handling order remains unchanged.

**Scenario D — A compatibility layer.** `LegacyDiscountService` has 20 SDK clients calling `calculateV1`. The method only forwards to `NewDiscountPolicy`. Should it be deleted to clean up code?

Hint: not yet without a contract migration plan. This layer owns compatibility; you can mark deprecation, provide a migration path, and track remaining callers before removing it.

**Scenario E — Speculative abstractions for the future.** A project created `IUserNameFormatter`, `DefaultUserNameFormatter`, `UserNameFormatterFactory`, and `FormatterFacade`, all just to concatenate two strings in one use case with no requested variants.

Hint: consider keeping a well-named function in an appropriate module. When internationalization or locale formatting policies arise, redesign around real requirements; do not assume a whole hierarchy is mandatory from day one.

## 12. Checklist Before Deleting or Keeping a Small Class

- Does this component have **a describable responsibility** and its own reason to change?
- Does it protect an invariant, policy, access permission, transaction, contract, or SDK boundary?
- If inlined, will callers have to know details that were previously hidden?
- Does it have a public API, DI token, annotation, reflection hook, lifecycle, or state that must be preserved?
- Do tests exist protecting return values, errors, ordering, and observable side effects?
- Have all callers been checked before deleting the class or interface?
- When the rule changes, will the new structure have fewer edit sites while keeping responsibility focused?
- Do the benefits in clarity, testability, and maintainability outweigh the migration cost?

**Key takeaway:** A small component can be **well worth keeping** when it defines a responsibility, protects an invariant, or hides a useful dependency. A long class can also be **low value** if it merely duplicates an API and delegates work elsewhere. Examine reasons to change, dependency structure, and tests in real context; inline only when you know clearly which responsibilities stay where and behavior remains equivalent afterward.
