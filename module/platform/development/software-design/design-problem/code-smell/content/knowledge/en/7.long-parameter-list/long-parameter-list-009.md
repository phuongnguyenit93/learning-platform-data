# Migrating Callers Incrementally and Testing Signature Compatibility

> **Chapter:** Long Parameter List  
> **Module scope:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — identifying code smells, verifying with context, tests, and metrics, and choosing appropriate refactorings.

A function taking many parameters can make it hard for callers to remember positions, easy to swap two values of the same type, and costly to update many call sites when contracts evolve. That is a sign of **Long Parameter List**. A common refactoring is **Introduce Parameter Object**: grouping parameters that jointly describe a request into an object with clear field names. However, changing a function signature can break compilation for callers, break un-migrated JavaScript callers, or silently change default values and side effects.

Therefore, beyond picking boundaries for a parameter object, developers must know how to **migrate callers incrementally and prove signature compatibility**. This lesson uses TypeScript to illustrate gradually moving from positional parameters to a request object, placing an adapter for legacy calls, testing both static types and runtime behavior, and retiring the legacy path only once evidence warrants it. The same verification discipline helps when handling **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**.

After this lesson, you can:

- Diagnose Long Parameter List in business context rather than relying on a fixed parameter-count threshold.
- Inventory **callers, legacy signatures, defaults, data types, errors, and side effects** before altering an API.
- Design a request object with clear domain meaning while retaining a temporary adapter for the legacy signature.
- Migrate callers step by step without mis-mapping fields or altering evaluation order.
- Build compatibility tests spanning **type checking, runtime behavior, and integration contracts**.
- Decide when a legacy adapter can be removed safely, or when compatibility commitments require keeping it.

## 1. Long Parameter List Is a Signal, Not a Verdict

Examine this illustrative call:

```ts
await shipmentService.book(
  "O-42", "ADDR-9", "CT-1", "EXPRESS",
  "2026-12-15T09:00:00Z", 30000, "buyer@example.test"
);
```

Readers must memorize in order which string is the order ID, address ID, carrier code, and service level. Because both IDs are typed `string`, TypeScript allows swapping them. The number `30000` is also opaque if callers do not know whether it denotes insured value in **cents**, item quantity, or weight.

Long Parameter List warrants action when backed by further evidence:

| Signal | Potential risk | Evidence to check |
| --- | --- | --- |
| Multiple parameters typed `string` or `number` | Swapped positions still compile | Existing callers, past bugs, payload-checking tests |
| A group of values always passed together | Missing domain concept | Do the parameters share semantics and reasons to change? |
| Adding one parameter forces editing dozens of callers | Wide change blast radius, akin to Shotgun Surgery | Which call paths actually need the new value? |
| Multiple trailing `true`, `false`, `null`, `undefined` | Intent and default rules obscured | Are flags related or selecting distinct workflows? |
| Function mixes dependencies, domain data, and display options | Tangled responsibilities | Should a service, use case, or policy be split first? |

A math helper with a few clear, independent arguments or an established library convention may need no change. Conversely, stuffing every argument into a giant `Options` object can **hide tangled responsibilities** and even make building the request object harder than the original call.

## 2. "Signature Compatibility" Spans Multiple Layers

A **signature** typically covers function name, parameter list, types, required/optional flags, and return type. Real-world refactoring must distinguish multiple levels of compatibility:

| Layer | What must hold | Example check |
| --- | --- | --- |
| **Source compatibility** | Existing TypeScript callers still type-check when kept supported | `tsc --noEmit`, building dependent packages |
| **Runtime compatibility** | Existing JavaScript callers pass positional args and receive expected results/errors | Tests calling the built output with the legacy signature |
| **Behavioral compatibility** | Outbound payloads, defaults, call counts, errors, and side-effect ordering match | Unit/characterization tests with fake gateways |
| **External contract compatibility** | HTTP APIs, event schemas, DTOs, generated code, and deployed clients keep working | Contract/integration tests, consumer version checks |
| **Operational compatibility** | Deployments, observability, and rollback remain safe | Smoke tests, telemetry on legacy callers, release plan |

Successful compilation **does not prove** behavior stayed intact. Conversely, passing runtime tests while breaking TypeScript compilation in a downstream package still breaks compatibility if the API promised stability. TypeScript erases type info at compile time; overloads and request-object types do not enforce runtime validation by themselves.

### Ask about usage scope

- **Private function inside one repository:** you can migrate all callers in one controlled effort, still moving in small verifiable steps.
- **Public package function shared across apps:** you may need to keep the legacy signature temporarily, ship the new API alongside it, or wait for a major release to remove the old one.
- **HTTP endpoint / event:** clients deploy on independent schedules; internal parameter refactors must never silently alter external JSON or schemas.
- **JavaScript, reflection, plugins, and callbacks:** callers may sit outside type-checking scope; inventory and test them separately.

## 3. Before Refactoring: Booking Shipments with Seven Parameters

Assume a shipment-booking service backed by a gateway. Data types stay simple to keep focus on signature mechanics:

```ts
type ServiceLevel = "STANDARD" | "EXPRESS";

type BookingPayload = {
  orderId: string;
  deliveryAddressId: string;
  carrierCode: string;
  serviceLevel: ServiceLevel;
  pickupDateIso: string;
  insuredValueCents: number;
  notificationEmail?: string;
};

type BookingResult = { bookingId: string };

interface ShipmentGateway {
  create(payload: BookingPayload): Promise<BookingResult>;
}

class ShipmentService {
  constructor(private readonly gateway: ShipmentGateway) {}

  async book(
    orderId: string,
    deliveryAddressId: string,
    carrierCode: string,
    serviceLevel: ServiceLevel,
    pickupDateIso: string,
    insuredValueCents: number,
    notificationEmail?: string
  ): Promise<BookingResult> {
    if (!orderId || !deliveryAddressId) {
      throw new Error("Missing target");
    }
    if (!Number.isSafeInteger(insuredValueCents)
        || insuredValueCents < 0) {
      throw new Error("Invalid insurance");
    }

    return this.gateway.create({
      orderId,
      deliveryAddressId,
      carrierCode,
      serviceLevel,
      pickupDateIso,
      insuredValueCents,
      notificationEmail
    });
  }
}
```

Legacy caller:

```ts
await shipmentService.book(
  "O-42",
  "ADDR-9",
  "CT-1",
  "EXPRESS",
  "2026-12-15T09:00:00Z",
  30000,
  "buyer@example.test"
);
```

This example defines `insuredValueCents` as an **integer in the smallest currency unit** of an agreed currency; it omits multi-currency rules, exchange rates, and real carrier caps. The ISO date string passes through verbatim; the example **does not** parse timezones or reformat dates.

### Document the current contract before changing anything

| Case | Current behavior |
| --- | --- |
| Empty `orderId` or `deliveryAddressId` | Promise rejects with `Missing target`; gateway is never called |
| `insuredValueCents` not a safe integer or negative | Promise rejects with `Invalid insurance`; gateway is never called |
| Valid inputs | Calls `gateway.create` **exactly once** with matching values |
| Omitted `notificationEmail` | Payload sent to gateway still has key `notificationEmail` with value `undefined` in this code |
| Gateway rejects Promise | `book` rejects with gateway error; never turns into success |
| Gateway returns booking ID | `book` resolves with `BookingResult` containing that ID |

An often-overlooked detail: an **absent key** and a **key holding `undefined`** can be treated differently by some libraries, even though `JSON.stringify` omits `undefined` keys in objects. Here we preserve the exact creation of the `notificationEmail` key in the internal payload. If external contracts treat both equivalently, you can decide otherwise—with evidence.

## 4. Target Design: A Request Object with One Clear Purpose

Instead of seven positional parameters, pass an object representing a **shipment booking request**:

```ts
type BookShipmentRequest = {
  orderId: string;
  deliveryAddressId: string;
  carrierCode: string;
  serviceLevel: ServiceLevel;
  pickupDateIso: string;
  insuredValueCents: number;
  notificationEmail?: string;
};
```

New caller:

```ts
await shipmentService.bookWithRequest({
  orderId: "O-42",
  deliveryAddressId: "ADDR-9",
  carrierCode: "CT-1",
  serviceLevel: "EXPRESS",
  pickupDateIso: "2026-12-15T09:00:00Z",
  insuredValueCents: 30000,
  notificationEmail: "buyer@example.test"
});
```

Field names surface the role of every string, number, and option. Callers can supply only the six required fields and omit `notificationEmail`. Later, adding a **genuinely optional** field typically spares existing callers from positional signature edits.

Still, a request object **does not verify semantics on its own**: `orderId` and `deliveryAddressId` are still both `string`, so developers can still assign the wrong variable to a named field. Keep tests, and where warranted, consider branded types or value objects:

```ts
type OrderId = string & { readonly __brand: "OrderId" };
type DeliveryAddressId = string & {
  readonly __brand: "DeliveryAddressId"
};
```

That is a separate design decision—worth adopting only when risk justifies it and ID construction/validation is clear. TypeScript branded types do not block invalid JavaScript inputs or network payloads at runtime.

### When to group vs. when to split further

A good request object has **semantic unity**: every field describes one `book shipment` command. If the method also accepts an SMTP password, database handle, report formatter, and workflow-switching flags, the root issue is likely **responsibilities or dependency injection**, not just signature length. Never dump everything into `GlobalContext` and call Long Parameter List solved.

## 5. Build a Compatibility Adapter Before Migrating Callers

A controllable gradual migration **introduces the new API** `bookWithRequest` while keeping `book` with its legacy signature as an adapter. Both entry points must route through **one shared enforcement point** to avoid Duplicate Code.

This **replaces** the `ShipmentService` class from section 3 (do not declare two classes with the same name in one file):

```ts
class ShipmentService {
  constructor(private readonly gateway: ShipmentGateway) {}

  /** @deprecated Use bookWithRequest with BookShipmentRequest. */
  async book(
    orderId: string,
    deliveryAddressId: string,
    carrierCode: string,
    serviceLevel: ServiceLevel,
    pickupDateIso: string,
    insuredValueCents: number,
    notificationEmail?: string
  ): Promise<BookingResult> {
    return this.bookWithRequest({
      orderId,
      deliveryAddressId,
      carrierCode,
      serviceLevel,
      pickupDateIso,
      insuredValueCents,
      notificationEmail
    });
  }

  async bookWithRequest(
    request: Readonly<BookShipmentRequest>
  ): Promise<BookingResult> {
    if (!request.orderId || !request.deliveryAddressId) {
      throw new Error("Missing target");
    }
    if (!Number.isSafeInteger(request.insuredValueCents)
        || request.insuredValueCents < 0) {
      throw new Error("Invalid insurance");
    }

    return this.gateway.create({
      orderId: request.orderId,
      deliveryAddressId: request.deliveryAddressId,
      carrierCode: request.carrierCode,
      serviceLevel: request.serviceLevel,
      pickupDateIso: request.pickupDateIso,
      insuredValueCents: request.insuredValueCents,
      notificationEmail: request.notificationEmail
    });
  }
}
```

Intentional design choices in this version:

1. The `book` name, parameter order, optional last parameter, and `Promise<BookingResult>` return type **stay unchanged** for legacy callers.
2. `bookWithRequest` is the single place executing **both validations in exact order**, then calling the gateway once.
3. The adapter forwards values one-to-one—no new defaults, no email normalization, no date parsing or reformatting.
4. `notificationEmail` is still created as a key on the gateway payload even when the caller omits the optional parameter.
5. Validation and gateway failures still reject the Promise; the adapter neither swallows errors nor retries.
6. `Readonly<BookShipmentRequest>` blocks property reassignment at type-check time, though it is only **shallow readonly** and does not freeze objects at runtime.

A service should not mutate a request object in place if the caller retains a reference. Here the service **reads** fields and constructs a fresh payload, avoiding a whole class of bugs when callers reuse request objects across operations.

### Forwarding diagram

```mermaid
flowchart LR
    A["Legacy caller: book(a,b,c,...)"] --> B["Adapter book"]
    B --> D["bookWithRequest(request)"]
    C["New caller: bookWithRequest({...})"] --> D
    D --> E["Shared validation"]
    E --> F["ShipmentGateway.create"]
```

**Note:** both API paths coexist only during the compatibility window—or longer if a library guarantees backward compatibility. Having the adapter removes any requirement to convert all callers in one deployment.

## 6. Migrating Callers Incrementally in a Verifiable Sequence

### Step 1 — Inventory callers and dependency depth

Locate the declaration, direct calls, re-exports, wrappers, mocks, callbacks, and tests. In TypeScript/JavaScript, use IDE or language-server **Find References** for accurate symbol tracking; text search helps uncover dynamic or indirect calls.

Example candidate search commands (matching lines are candidates, not proof that every hit is a real call):

```bash
rg "shipmentService\.book\(" src test
rg "bookWithRequest|\.book\(" src test
```

In real codebases, folder layouts, aliases, and naming vary; inspect each call site before editing. Do not overlook **external consumers outside the repo**, released package versions, untyped JavaScript, or mocks matching the API signature.

Create a migration table:

| Caller | Relies on legacy signature? | Risk level | Verification method |
| --- | --- | --- | --- |
| `CheckoutUseCase` | Passes all seven arguments | High if creating real bookings | Unit + integration/contract tests |
| `AdminRetryHandler` | Omits optional email | High because it is a retry path | Test missing/`undefined` email and call counts |
| `OrderPreview` | Quote-only flow, if it actually calls booking | Confirm whether unintended side effects occur | Trace workflow and side effects |
| Other package | May call public API | Unknown until inventoried | Type-check consumer, version compatibility tests |
| Tests / mocks | May stub `book` | Medium | Update stubs to matching method and contract |

### Step 2 — Freeze existing behavior

Before migrating callers, document:

- Valid inputs, missing IDs, negative or non-safe-integer insurance values.
- Exact gateway payloads, including `undefined` optional fields, currency units, and verbatim date strings.
- Gateway call count, Promise resolution/rejection, and exact error types seen by callers.
- In production APIs with logging, metrics, retries, transactions, or callbacks: confirm which behaviors must stay unchanged.

Write characterization tests first, or run existing tests as a baseline. If current behavior has a domain bug, separate the bug fix from the signature refactor so changes remain attributable.

### Step 3 — Add the request object and adapter without moving any caller yet

Compile and run legacy-signature tests. At this stage, all existing callers remain working. Only the newly added API path is tested for equivalence.

Critical rule: **never duplicate validation across both APIs**, because subsequent rule changes easily update one path and miss the other. The adapter only adapts parameters; business checks live in one shared place.

### Step 4 — Migrate callers one by one, preserving field mapping

Example migrating the Checkout caller:

```ts
// Before:
await shipmentService.book(
  order.id,
  deliveryAddress.id,
  carrier.code,
  "EXPRESS",
  pickupDateIso,
  insuredValueCents,
  customer.email
);

// After:
await shipmentService.bookWithRequest({
  orderId: order.id,
  deliveryAddressId: deliveryAddress.id,
  carrierCode: carrier.code,
  serviceLevel: "EXPRESS",
  pickupDateIso,
  insuredValueCents,
  notificationEmail: customer.email
});
```

In this step, **do not** simultaneously change carrier selection, insurance pricing, retries, or email handling. The diff's sole goal is "same values expressed via the new syntax." Re-run tests for that caller, checking payloads and errors. Only once one caller is migrated and verified should you move to the next.

For a caller omitting email:

```ts
// Before: omits last parameter.
await shipmentService.book(
  order.id, address.id, carrier.code,
  "STANDARD", pickupDateIso, 0
);

// After: omit notificationEmail field.
await shipmentService.bookWithRequest({
  orderId: order.id,
  deliveryAddressId: address.id,
  carrierCode: carrier.code,
  serviceLevel: "STANDARD",
  pickupDateIso,
  insuredValueCents: 0
});
```

Because `bookWithRequest` builds the gateway payload explicitly, the payload still contains `notificationEmail: undefined`. Note that this is a **property of this implementation**, not guaranteed for every style. If you spread or serialize objects directly, verify whether absent keys vs. `undefined` keys behave identically.

### Step 5 — Audit remaining callers

After each small batch, run type checks, behavioral tests, and check un-migrated callers. For external public callers, the adapter may need to stay across multiple releases. Never delete `book` solely because searching a single repository returns zero matches.

### Step 6 — Remove the legacy path per compatibility policy

Once evidence shows every caller in scope has migrated, decide whether the legacy API can be deleted. If `book` is public, removing it can be a **breaking change** requiring deprecation notices and versioning. If internal, remove it only once tests and builds confirm zero remaining callers. Update documentation and official signature tests.

## 7. Testing Signature Compatibility with Vitest

Each test type catches a distinct bug class. The examples below assume an environment using `ShipmentService` **after adding the adapter**, with `BookingPayload`, `BookingResult`, and `ShipmentGateway` defined.

### 7.1. Comparing exact payloads of old and new calls

```ts
import { describe, expect, it } from "vitest";

function createFixture() {
  const calls: BookingPayload[] = [];
  const gateway: ShipmentGateway = {
    async create(payload) {
      calls.push(payload);
      return { bookingId: "B-100" };
    }
  };
  return { service: new ShipmentService(gateway), calls };
}

describe("ShipmentService signature migration", () => {
  it("both signatures send identical payload and return identical result", async () => {
    const { service, calls } = createFixture();
    const request: BookShipmentRequest = {
      orderId: "O-42",
      deliveryAddressId: "ADDR-9",
      carrierCode: "CT-1",
      serviceLevel: "EXPRESS",
      pickupDateIso: "2026-12-15T09:00:00Z",
      insuredValueCents: 30000,
      notificationEmail: "buyer@example.test"
    };

    const oldResult = await service.book(
      request.orderId,
      request.deliveryAddressId,
      request.carrierCode,
      request.serviceLevel,
      request.pickupDateIso,
      request.insuredValueCents,
      request.notificationEmail
    );
    const newResult = await service.bookWithRequest(request);

    expect(calls).toHaveLength(2); // One gateway call per request.
    expect(calls[0]).toStrictEqual(calls[1]);
    expect(oldResult).toStrictEqual(newResult);
    expect(oldResult).toEqual({ bookingId: "B-100" });
  });
});
```

This test catches swaps between `orderId` and `deliveryAddressId`, dropped fields, unit conversions, and payload mismatches. Because it runs two independent calls against a fake, it **does not prove** calling a real booking endpoint twice is safe; never issue duplicate calls against external shipping systems.

### 7.2. Optional values: omitted vs. `undefined`

```ts
it("omitting email preserves legacy API payload", async () => {
  const { service, calls } = createFixture();
  await service.book(
    "O-42", "ADDR-9", "CT-1", "STANDARD",
    "2026-12-15T09:00:00Z", 0
  );
  await service.bookWithRequest({
    orderId: "O-42",
    deliveryAddressId: "ADDR-9",
    carrierCode: "CT-1",
    serviceLevel: "STANDARD",
    pickupDateIso: "2026-12-15T09:00:00Z",
    insuredValueCents: 0
  });

  expect(calls[0]).toStrictEqual(calls[1]);
  expect(Object.prototype.hasOwnProperty.call(
    calls[0], "notificationEmail"
  )).toBe(true);
  expect(calls[0].notificationEmail).toBeUndefined();
});
```

For APIs with defaults, test **omitting the parameter**, **passing `undefined`**, and **passing `null` if the contract allows it**. They are not always equivalent. For instance, `function f(x = 5)` uses `5` when `x` is omitted or `undefined`, yet **does not** use `5` if `null` arrives at runtime. Refactoring to `x ?? 5` changes behavior for `null`.

### 7.3. Preserving error types and zero side effects on invalid inputs

```ts
it("both signatures reject missing orderId without calling gateway", async () => {
  const { service, calls } = createFixture();

  await expect(service.book(
    "", "ADDR-9", "CT-1", "EXPRESS",
    "2026-12-15T09:00:00Z", 30000
  )).rejects.toThrow("Missing target");

  await expect(service.bookWithRequest({
    orderId: "",
    deliveryAddressId: "ADDR-9",
    carrierCode: "CT-1",
    serviceLevel: "EXPRESS",
    pickupDateIso: "2026-12-15T09:00:00Z",
    insuredValueCents: 30000
  })).rejects.toThrow("Missing target");

  expect(calls).toHaveLength(0);
});
```

More thorough verification also checks `Invalid insurance`, gateway rejections, and any error codes or metadata callers inspect. Changing a `throw` into returning `null`, or catching errors to return `{ bookingId: "" }`, alters behavior even if callers find it convenient.

### 7.4. Static signature testing via the compiler

In TypeScript, runtime tests alone do not verify callers type-check properly. You can keep a **type-check-only** file that is never executed directly:

```ts
function checkSignatures(service: ShipmentService): void {
  void service.book(
    "O-1", "A-1", "CT-1", "STANDARD",
    "2026-12-15T09:00:00Z", 0
  );
  void service.bookWithRequest({
    orderId: "O-1",
    deliveryAddressId: "A-1",
    carrierCode: "CT-1",
    serviceLevel: "STANDARD",
    pickupDateIso: "2026-12-15T09:00:00Z",
    insuredValueCents: 0
  });

  // @ts-expect-error: missing required fields.
  void service.bookWithRequest({ orderId: "O-1" });

  // @ts-expect-error: "RUSH" is not a valid ServiceLevel.
  void service.bookWithRequest({ orderId: "O-1", deliveryAddressId: "A-1", carrierCode: "CT-1", serviceLevel: "RUSH", pickupDateIso: "2026-12-15T09:00:00Z", insuredValueCents: 0 });
}
```

With `@ts-expect-error`, TypeScript may report the error on the **offending property line** inside a multi-line object literal rather than on the function-call line. Put invalid test calls on **one line** as shown, or place the directive right above the line the compiler flags; otherwise builds fail with "Unused '@ts-expect-error' directive." Typically projects run `tsc --noEmit` with the project's `tsconfig`. Also verify emitted `.d.ts` declarations and consumer packages when publishing APIs externally, not just implementation code.

## 8. Compatibility Bugs Frequently Overlooked

### 8.1. Changing default rules while grouping parameters

Suppose the old signature defaulted `notify = true`. If the new object treats `notify: false` as default, or a code path uses `request.notify ?? false`, callers omitting it silently change behavior. Tabulate every case:

| Caller passes | Signature with default `true` | Code using `?? true` | Watch out for |
| --- | --- | --- | --- |
| Omitted / `undefined` | `true` | `true` | Usually equivalent |
| `false` | `false` | `false` | Must preserve explicit value |
| `null` at runtime | `null` | `true` | **Not equivalent** |

In `ShipmentService`, we deliberately **added no new defaults**. In real systems, test every input case supported by the contract rather than assuming object properties and positional defaults behave identically.

### 8.2. Reordering argument expression evaluation

In JavaScript, argument expressions evaluate left to right. Converting:

```ts
legacyBook(nextOrderId(), nextAddressId());
```

into an object:

```ts
newBook({
  deliveryAddressId: nextAddressId(),
  orderId: nextOrderId()
});
```

**reverses** the call order. If ID generators have side effects, depend on shared state, throw, or log, behavior changes. When migrating callers, preserve evaluation order or bind temporary variables explicitly before building the request. For pure values, property order carries lower risk, though needless reordering is still worth avoiding.

### 8.3. Shifting when data is read

If the old caller read `clock.now()` and `config.getLimit()` right before each call, yet refactored code builds a request early and reuses it across calls, timestamps or config can go stale. Clarify **which snapshot belongs to the contract**, when requests are constructed, when they are dispatched, and whether objects may be reused.

### 8.4. Introducing unexpected `await`, retries, or `catch` blocks

The new API must preserve Promise behavior, error propagation, and call counts. A wrapper like:

```ts
async function legacyBook(): Promise<BookingResult> {
  try {
    return await newBook();
  } catch {
    return { bookingId: "" };
  }
}
```

swallows errors and changes behavior. This shortened snippet only illustrates the mistake; a real API would forward parameters. Never opportunistically add retries or parallel execution when the task is strictly signature migration.

### 8.5. Dropping properties or mis-mapping transformations

An object with `pickupDateIso` and `insuredValueCents` must map fields faithfully. Destructuring and building a payload without `notificationEmail`, or converting cents to major currency units unasked, silently changes results while compiling cleanly. Watch `{ ...defaults, ...request }`: an explicit `undefined` value can overwrite defaults, while `{ ...request, ...defaults }` can overwrite valid caller choices.

### 8.6. Forgetting JavaScript callers, callbacks, or function identity

A TypeScript package may be called from plain JavaScript, plugins, or dynamic property lookups outside project type checking. Consumers inspecting `function.length`, method names, decorators, reflection, `bind`, or method-name mocks can also break when signatures change. Do not over-engineer for imaginary edge cases—simply **inventory real contracts** before retiring an old API.

### 8.7. Altering sharing of mutable objects

Previously callers passed primitive values; afterward they may pass a mutable object and reuse it. If the service or an intermediate layer stores references and mutates fields, one request can corrupt another. Copy and validate per contract when snapshots are needed; `Readonly<T>` only stops direct reassignment inside TypeScript's type system.

## 9. Adapter, Overload, or Versioned API?

No single strategy fits every scope.

| Approach | Fits best when | Trade-off |
| --- | --- | --- |
| **New name + legacy-named adapter** | Want gradual caller migration and easy tracking of remaining legacy uses | Two entry points coexist temporarily; needs adapter removal plan |
| **Same-name overloads** | Must support both positional and object calls under one public name | Implementation must branch at runtime; ambiguous if first arg types overlap |
| **Repo-wide atomic change** | One team owns all callers with strong tests and coordinated deployment | Large diff; misses dynamic call sites or untested paths |
| **New API version** | Public contract cannot drop old form immediately | Must maintain versions/adapters and migration schedule |
| **Intentionally keep legacy signature** | Stable API, few real issues, low migration payoff | Long Parameter List stays; improve docs/tests first |

### TypeScript overloads do not dispatch arguments at runtime

You can declare TypeScript overload signatures for both call styles on one method. However, **overload signatures are erased in JavaScript output**; the single implementation must inspect runtime values to distinguish a `string` from a request object and forward accurately to shared core logic. When input shapes cannot be cleanly distinguished, overloads create confusing APIs. Within this lesson's scope, distinct names `book` and `bookWithRequest` make tracking migration progress straightforward.

### Do not put new business logic in the adapter

Adapters should only map inputs and call one shared core. If you need different validation, date normalization, or policies for legacy callers, clarify whether that is a **business requirement** or a **compatibility discrepancy**, and protect it with dedicated tests. Never let two paths diverge into duplicate business logic, which introduces Duplicate Code and Shotgun Surgery.

## 10. Tracking Migration Progress and Retirement Criteria

A checklist helps reviewers and implementers avoid missing contract details:

| Milestone | Completion evidence |
| --- | --- |
| Legacy contract understood | Documented parameters, defaults, errors, return values, and side effects |
| Callers inventoried | List of in-repo callers, external consumers if any, mocks, and docs |
| New API introduced | Request object with clear field names/units; legacy adapter still works |
| Baseline tests written | Runtime tests for old, new, optional/default, error, payload, and call count |
| Callers migrated incrementally | Each diff only changes call syntax, backed by caller-level tests |
| Type checks verified | Current package and dependent TypeScript consumers compile cleanly |
| Runtime contracts verified | JS callers, external schemas, and key integrations checked |
| Legacy path removed when allowed | Zero dependent consumers remain; versioning/notice followed for public APIs |

Helpful metrics include **count of un-migrated callers, compatibility code paths still maintained, parameter-mapping bug count, and time to update a signature**. Never treat "fewer parameters" as the sole metric of success. If the request object keeps accumulating unrelated fields and forcing synchronized cross-layer edits, revisit responsibility boundaries.

### Multi-release rollout flow

```mermaid
flowchart TD
    A["Survey callers and legacy contract"] --> B["Add characterization tests"]
    B --> C["Introduce request object + new API"]
    C --> D["Keep legacy-signature adapter"]
    D --> E["Migrate callers incrementally and test"]
    E --> F{"Any consumer still on legacy signature?"}
    F -- "Yes" --> G["Continue support; track dependencies"]
    G --> E
    F -- "No" --> H["Check public API compatibility commitments"]
    H --> I{"Allowed to remove?"}
    I -- "Not yet" --> J["Keep adapter per version policy"]
    I -- "Yes" --> K["Delete adapter; test and release"]
```

A public API is not automatically safe to delete merely because a dashboard or single code search shows zero callers. Account for telemetry coverage gaps, shipped package versions, infrequent batch clients, and support policies.

## 11. Practice Exercises

### Exercise A — Two swapped strings

A legacy call `book(orderId, addressId, ...)` is migrated to an object, yet the author writes `{ orderId: address.id, deliveryAddressId: order.id, ... }`. Why might TypeScript miss this? What tests would you add?

**Hint:** Both fields are `string`; the compiler does not understand ID semantics. Test the gateway payload with distinct values for each ID, and consider value objects or branded types if risk warrants it. Trace the business flow to confirm field names match true meaning.

### Exercise B — Altered default

A legacy function `send(message, urgent = true)` is replaced by `send({ message, urgent = false })`. Callers passing only `message` suddenly stop sending urgently. Outline how to preserve compatibility and the minimum test cases.

**Hint:** Preserve default `true` in the shared core, and test omitted field, explicit `undefined`, and explicit `false`. Check `null` if the API can receive it in practice. Confirm changing the default as a separate business decision before altering it.

### Exercise C — Un-migrated JavaScript consumer

The TypeScript app now uses `bookWithRequest`, yet a previously deployed JavaScript job still calls seven-argument `book`. Is it safe to delete `book` once `tsc --noEmit` passes?

**Hint:** No. Type checking covers only compiled files in the configured project; inventory jobs, test the legacy signature at runtime, and plan upgrades or versioning.

### Exercise D — Changing multiple behaviors at once

In a caller-migration PR, the developer also switches `pickupDateIso` to `Date`, adds three gateway retries, and defaults `notificationEmail = ""`. What should a reviewer flag?

**Hint:** Those edits can alter the contract, evaluation timing, side-effect counts, and gateway payloads. Separate signature migration from business or data-type changes, and test each change independently.

### Exercise E — When a request object makes the API more complex

An `OrderOptions` object grows to 27 fields: shipping details, email settings, PDF export params, database handle, and discount rules. Should you keep adding parameters to it?

**Hint:** Group by responsibility and reasons to change. Consider splitting use cases, injecting dependencies, or introducing focused value objects and policies; a massive "parameter bag" only masks Long Parameter List and breeds Large Class or Feature Envy elsewhere.

### Signature migration review template

```text
Legacy function:   ShipmentService.book(7 positional parameters)
New function:      ShipmentService.bookWithRequest(BookShipmentRequest)
Scope:             Checkout, Admin callers, other packages (if any)
Reason:            Prevent ID position swaps and clarify units/meaning
Compatibility:     book(...) adapter forwards to shared core
Required fields:   orderId, deliveryAddressId, carrierCode,
                   serviceLevel, pickupDateIso, insuredValueCents
Optional fields:   notificationEmail; no new defaults added
Preserved rules:   Gateway payload, exactly one call, errors, Promise behavior
Tests:             Type-check, legacy/new payload, optional, error,
                   scoped integration/consumer checks
Migrated callers:  Track batched list with test evidence per batch
Removal criteria:  Zero dependent consumers and policy permits
Remaining risks:   JS callers, reflection, old releases, external schemas
```

## Key Takeaway

**Long Parameter List** signals that call intent is unclear or a group of data lacks modeling. When choosing **Introduce Parameter Object**, focus on **migrating callers step by step, preserving semantics, and testing signature compatibility**: document the legacy contract, add the new API with an adapter, keep one business core, migrate call sites incrementally, verify both TypeScript and runtime behavior, and retire the legacy path only with evidence and contract approval. Successful refactoring improves readability and lowers change risk **without silently altering data, errors, defaults, or side effects**.
