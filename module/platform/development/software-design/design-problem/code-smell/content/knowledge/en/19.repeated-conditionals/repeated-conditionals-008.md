# Handling Behavior-Controlling Flags and Hard-to-Test Conditional Combinations

A commerce system has three delivery methods: **store pickup**, **standard delivery**, and **express delivery**. Initially, a function takes two flags: **isPickup** and **isExpress**. Later, quoting, dispatch scheduling, location display, and notifications all check those two flags on their own. When the combination **isPickup = true** and **isExpress = true** occurs, each site may take a different branch: one prioritizes store pickup, another adds the express surcharge, and another demands a shipping address.

This scenario is a candidate for **Repeated Conditionals**: the same business decision or classification is expressed via multiple conditional chains across multiple places. When conditions must change in sync, risks of **Duplicate Code** and **Shotgun Surgery** rise. If inputs also include multiple **behavior-controlling flags**, combinations grow rapidly while not every combination makes sense.

Yet **not every boolean, `if` statement, or `switch` is a code smell**. A preference for **receiving SMS or not** can be genuinely independent of delivery method. A rollout feature flag may need to exist temporarily. Security checks at input boundaries should not be deleted just to lower `if` counts. This lesson in the **Repeated Conditionals** chapter focuses on detecting hard-to-test conditionals, classifying axes of variation, eliminating meaningless states, and choosing rightly scoped refactorings based on **specifications, tests, and maintenance impact**.

## Learning Objectives

After this lesson, you can:

1. Distinguish **fact-describing flags** from **behavior-selecting flags**, rollout flags, and conditions with different owners.
2. Analyze why multiple booleans easily create **invalid combinations**, especially when flags represent mutually exclusive options.
3. Build **decision tables** and **test matrices** covering meaningful variants, error cases, and boundary values.
4. Apply **Replace Parameter with Explicit Methods**, **discriminated unions**, **policy tables**, **Extract Function**, or **Strategy/Polymorphism** when supported by evidence.
5. Preserve behavior for valid combinations when refactoring, while separating approved policy changes or bug fixes.
6. Recognize when to keep explicit conditionals instead of building overly complex abstractions.

## 1. What Are Repeated Conditionals a Sign Of?

A conditional statement is a normal programming construct. The **smell** appears when **the same business decision** is made repeatedly across places, usually based on the same group of values, risking inconsistent interpretation or rule updates.

Example:

~~~typescript
function deliveryFee(isPickup: boolean, isExpress: boolean): number {
  if (isPickup) return 0;
  if (isExpress) return 30_000;
  return 12_000;
}

function dispatchRoute(isPickup: boolean, isExpress: boolean): string {
  if (isPickup) return "STORE_PICKUP";
  if (isExpress) return "EXPRESS_COURIER";
  return "STANDARD_COURIER";
}

function deliveryMessage(isPickup: boolean, isExpress: boolean): string {
  if (isPickup) return "Store pickup";
  if (isExpress) return "Express delivery to address";
  return "Standard delivery to address";
}
~~~

All three functions repeatedly decide **which fulfillment kind** an order belongs to. When adding **locker pickup**, three places may need edits. When flag precedence shifts, they may interpret flags inconsistently.

However, the three functions have **different output responsibilities**: fee, dispatch route, and display copy. Do not merge everything into a "super-function" just because all inspect the mode. What to look for is **the shared classification concept** and **which rules must actually change together**.

### 1.1. Manifestations Worth Investigating

| Manifestation | Hypothesis | What must be verified |
| --- | --- | --- |
| Same if/else group appears across services. | Same decision is duplicated. | Do those branches share exact business semantics? |
| Functions accept 3–5 booleans to select execution paths. | API allows meaningless combinations. | Which axes are mutually exclusive vs. independent? |
| A "default" branch accepts strange values too. | May mask invalid inputs. | Does the contract allow fallback or require rejection? |
| Editing one order type requires editing many switches. | Possible Shotgun Surgery. | Must edits sync, or do they belong to different policies? |
| Tests only cover the default branch. | Many behaviors and combinations are unprotected. | Are special branches, boundaries, and errors tested? |
| Flags passed as bare true/false at call sites. | Hard to tell call intent. | Does the flag select a behavior or describe a valid fact? |
| One method uses flags for completely different side effects. | May need two use cases or strategies. | Do they share transactions, contracts, and reasons to change? |

### 1.2. Repeated Conditionals Do Not Automatically Demand Polymorphism

**Replace Conditional with Polymorphism** is helpful when multiple types have different behaviors and variants genuinely own distinct responsibilities. Yet with just three simple, fixed options, a **discriminated union + one named decision function** can be easier to read and have fewer layers.

The goal is not "zero switches left", but **each rule has a clear owner, invalid combinations are blocked, and every variant is properly tested**.

## 2. Classifying Flags Before Deciding to Delete Them

The word **boolean** is just a data type. Its meaning depends on the contract.

### 2.1. Behavior-Selecting Flags

~~~typescript
function deliverOrder(orderId: string, isPickup: boolean): void {
  if (isPickup) {
    // Hand over at store.
  } else {
    // Dispatch to home-delivery carrier.
  }
}
~~~

**isPickup** chooses between two flows with different responsibilities. If more fulfillment methods arrive later, mutually exclusive booleans become a poor representation. A named type **FulfillmentMode** or two explicit methods **schedulePickup / scheduleHomeDelivery** usually expresses intent better.

### 2.2. Flags Describing a Genuine Fact

~~~typescript
type ProductAvailability = Readonly<{
  sku: string;
  isDiscontinued: boolean;
}>;
~~~

If a product genuinely has a "discontinued or not" property, a boolean can be a clear domain fact. There is no need to turn every boolean into a class or enum out of fear of code smells.

However, when a boolean like **isDiscontinued** must be derived from other statuses and can contradict **status**, check whether duplicated state needs synchronization.

### 2.3. Options Independent of the Main Behavior

**notifyBySms** may be a user preference independent of pickup vs. home delivery. If all three delivery modes allow both notification states, these are **two genuine axes of variation**—do not mash them into six order-type names just to avoid a boolean.

If **notifyBySms = true** requires a valid phone number, enforce that dependency at the boundary or in a dedicated notification model. You do not need to cram SMS details into the delivery mode.

### 2.4. Deployment Feature Flags

**useNewPricingEngine** may temporarily toggle old/new quoting engines during rollout. It differs from an order's business attributes; it needs an owner, impact measurement, rollback conditions, and a removal plan post-rollout.

Do not turn a temporary feature flag into a permanent domain status type. Conversely, do not delete a flag before rollback obligations or supported deployments finish.

### 2.5. Technical API Flags or Bitmasks

Some libraries use bitmasks, permissions, or genuinely orthogonal config options. If a contract is already public, turning them into unions solely to have "fewer booleans" can hurt usability and break compatibility. Check specs and ownership first.

## 3. The Combinatorial Problem: Two Flags Describing Three States

With two booleans **isPickup** and **isExpress**, at the type-value level there are at most:

\[
2^2 = 4
\]

combinations. Yet the example business only has **three valid delivery modes**.

| isPickup | isExpress | Meaning | Valid? |
| --- | --- | --- | --- |
| false | false | Standard delivery to address | Yes |
| false | true | Express delivery to address | Yes |
| true | false | Store pickup | Yes |
| true | true | Both store pickup and express delivery | **No**, per lesson spec |

In legacy code, **if (isPickup)** is often checked first, returning store pickup. That **silently accepts true/true**, without proving the combination makes sense. Another place might check **isExpress** first, charging an express fee on a store-pickup order.

Adding an independent **notifyBySms** flag creates **2³ = 8** boolean combinations, yet only **3 × 2 = 6** valid combinations of mode and notification choice. Requiring a phone number when SMS is enabled adds a **data invariant**, not a fourth delivery mode.

### 3.1. With Many Flags, Combinations Grow Rapidly

With *n* syntactically independent binary flags, the maximum number of configurations is:

\[
C(n) = 2^n
\]

| Flag count *n* | Theoretical combinations |
| ---: | ---: |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |
| 5 | 32 |
| 6 | 64 |

**Theoretical combinations do not mean test count must always equal 2^n.** Dependency rules may make many combinations invalid, or axes may be truly independent with separate rules. Step one is defining **the valid state space**, not randomly generating tests for every true/false string.

### 3.2. Mutually Exclusive vs. Orthogonal Flags Must Be Treated Differently

A common design mistake is using multiple booleans to express **a single choice**. For instance, **isPickup/isExpress** are not two independent attributes: express only applies to home delivery.

By contrast, **notifyBySms** is a separate preference. Folding it into **DeliveryMode** as **HOME_EXPRESS_WITH_SMS**, **HOME_EXPRESS_NO_SMS**, and four more types invites "type explosion" as independent options grow.

**Suggested rule:** place **mutually exclusive** options in one named discriminated type; keep **independent axes** in their proper owning components with needed validation constraints.

## 4. Before Refactoring: Three Places Interpreting the Same Two Flags

Suppose the system stores:

~~~typescript
type LegacyFulfillmentOptions = Readonly<{
  isPickup: boolean;
  isExpress: boolean;
  address?: string;
  storeId?: string;
}>;

type DispatchKind =
  | "STORE_PICKUP"
  | "STANDARD_COURIER"
  | "EXPRESS_COURIER";
~~~

Initially, these functions were built separately in three parts of the app:

~~~typescript
function feeBefore(options: LegacyFulfillmentOptions): number {
  if (options.isPickup) return 0;
  if (options.isExpress) return 30_000;
  return 12_000;
}

function dispatchBefore(
  options: LegacyFulfillmentOptions
): DispatchKind {
  if (options.isPickup) return "STORE_PICKUP";
  if (options.isExpress) return "EXPRESS_COURIER";
  return "STANDARD_COURIER";
}

function destinationBefore(
  options: LegacyFulfillmentOptions
): string {
  if (options.isPickup) {
    return "STORE:" + String(options.storeId);
  }

  return "ADDRESS:" + String(options.address);
}
~~~

Fees are **illustrative assumptions**: store pickup 0 VND, standard delivery 12,000 VND, express delivery 30,000 VND. Dispatch codes are technical identifiers for the lesson, not real-world operational standards.

### 4.1. Three Distinct Problems

**Problem A — Repeated classification.** Pricing and dispatch both inspect **isPickup/isExpress**. If a mode's meaning changes, everywhere must be checked.

**Problem B — Invalid combinations are unblocked.** **isPickup = true, isExpress = true** is interpreted as PICKUP because the first condition wins. Yet that is an accidental code convention, not an explicitly stated contract.

**Problem C — Required fields depend on mode.** Home delivery can omit **address**, producing **ADDRESS:undefined**; pickup can omit **storeId**. TypeScript sees optional fields and cannot prevent that business bug.

The three problems may have related solutions yet are not identical. Merging three functions into a **CommonHelper** does not automatically create proper boundaries.

### 4.2. Questions to Ask the Business Owner

- Is **pickup + express** truly forbidden, or does express with pickup have a documented meaning?
- Is a delivery address required for both STANDARD and EXPRESS?
- Is a store code required for pickup?
- Are fees 0/12,000/30,000 owned by the same quoting policy?
- Does dispatch kind change along with fee rates, or is it managed independently by logistics?
- Do callers rely on the fallback behavior of invalid combinations or missing fields?

Do not infer answers to requirements from flag names. In the remainder of the example, assume we confirmed **only the three modes in the table exist** and mode-dependent fields are required.

## 5. First Step: Name the Actually Valid States

In TypeScript, a **discriminated union** expresses fulfillment modes without needing two flags always read together.

~~~typescript
type DeliverySpeed = "STANDARD" | "EXPRESS";

type PickupFulfillment = Readonly<{
  kind: "PICKUP";
  storeId: string;
}>;

type HomeFulfillment = Readonly<{
  kind: "HOME";
  speed: DeliverySpeed;
  address: string;
}>;

type Fulfillment =
  | PickupFulfillment
  | HomeFulfillment;
~~~

Now each type has **its own required fields**:

- **PICKUP** always has **storeId**, needing neither home delivery address nor delivery speed.
- **HOME** always has **address** and **speed** taking one of two confirmed values.
- **pickup + express** cannot be represented as a two-flag combination in this domain API.

The new model also improves readability: **mode.kind** states the fulfillment method, while **mode.speed** is meaningful only in the HOME branch.

### 5.1. Factory Validating Data and Expressing Intent

~~~typescript
function requireNonBlank(value: unknown, field: string): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_" + field);
  }

  return value;
}

function createPickup(storeId: string): PickupFulfillment {
  return Object.freeze({
    kind: "PICKUP" as const,
    storeId: requireNonBlank(storeId, "STORE_ID")
  });
}

function createHome(
  address: string,
  speed: DeliverySpeed
): HomeFulfillment {
  const verifiedAddress = requireNonBlank(
    address,
    "ADDRESS"
  );

  if (speed !== "STANDARD" && speed !== "EXPRESS") {
    throw new Error("INVALID_DELIVERY_SPEED");
  }

  return Object.freeze({
    kind: "HOME" as const,
    address: verifiedAddress,
    speed
  });
}
~~~

**Readonly** and **as const** preserve static types in TypeScript; **Object.freeze** protects these simple objects at runtime since they contain only primitives. Still, a factory does not turn unverified JSON into valid data by itself. A parser from **unknown** is still required at boundaries.

### 5.2. Named Constructors Express Intent Better Than Two Booleans

~~~typescript
const pickup = createPickup("STORE-1");
const standard = createHome("12 Street A", "STANDARD");
const express = createHome("12 Street A", "EXPRESS");
~~~

Compared to:

~~~typescript
const pickupLegacy = {
  isPickup: true,
  isExpress: false,
  storeId: "STORE-1"
};

const expressLegacy = {
  isPickup: false,
  isExpress: true,
  address: "12 Street A"
};
~~~

The named version directly states **the valid variant**, whereas the legacy version forces readers to deduce the relationship between two flags and optional fields.

**Note:** a union does not block all ways of constructing malformed objects in JavaScript, API input, or unsafe casts. It is a **modeling and type-checking** tool, not a runtime security barrier.

## 6. Consolidating Shared Decisions into a Named Policy

After modeling valid modes, we can put **fee and dispatch kind** for the three modes into one controlled location.

~~~typescript
type FulfillmentPlan = Readonly<{
  feeVnd: number;
  dispatchKind: DispatchKind;
  destination: string;
}>;

type HomePolicy = Readonly<{
  feeVnd: number;
  dispatchKind:
    | "STANDARD_COURIER"
    | "EXPRESS_COURIER";
}>;

const HOME_POLICIES: Readonly<Record<DeliverySpeed, HomePolicy>> =
  Object.freeze({
    STANDARD: Object.freeze({
      feeVnd: 12_000,
      dispatchKind: "STANDARD_COURIER" as const
    }),
    EXPRESS: Object.freeze({
      feeVnd: 30_000,
      dispatchKind: "EXPRESS_COURIER" as const
    })
  });

function planFor(mode: Fulfillment): FulfillmentPlan {
  switch (mode.kind) {
    case "PICKUP":
      return {
        feeVnd: 0,
        dispatchKind: "STORE_PICKUP",
        destination: "STORE:" + mode.storeId
      };

    case "HOME": {
      const policy = HOME_POLICIES[mode.speed];

      return {
        feeVnd: policy.feeVnd,
        dispatchKind: policy.dispatchKind,
        destination: "ADDRESS:" + mode.address
      };
    }
  }
}
~~~

**planFor** returns a **pure plan** without calling the database or dispatching shipments. It classifies **PICKUP/HOME** once, then looks up HOME policy by speed.

### 6.1. How Did the Repeated Checks Change?

Previously, three places inferred mode from flags. Afterward, consumers can read the computed result:

~~~typescript
const plan = planFor(
  createHome("12 Street A", "EXPRESS")
);

console.log(plan.feeVnd);       // 30000
console.log(plan.dispatchKind); // EXPRESS_COURIER
console.log(plan.destination);  // ADDRESS:12 Street A
~~~

If quoting and dispatching truly belong to **a unified delivery-package selection contract**, this plan prevents them from drifting apart. If later **rate cards** and **dispatch rules** are managed independently, you can split them into two clearly owned policies both accepting **Fulfillment**. Not every site switching on **kind** must be merged into one function.

### 6.2. Is Using `switch` Still Repeated Conditionals?

No. A **switch** at a policy-selection boundary can be a clear, sound design. The smell does not ban the **switch** keyword; it warns when **the same decision** must be re-implemented independently across many places where copies easily drift.

In the design above, choosing among three modes is expressed in **planFor**, while data types block meaningless combinations. A small, clearly named, exhaustive, easy-to-test switch can beat a multi-class hierarchy built prematurely.

### 6.3. Ensuring Coverage When Adding New Modes

With many branches, you can use a helper checking the whole union:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected fulfillment mode: " + String(value));
}

function modeName(mode: Fulfillment): string {
  switch (mode.kind) {
    case "PICKUP":
      return "Store pickup";

    case "HOME":
      return mode.speed === "EXPRESS"
        ? "Express delivery"
        : "Standard delivery";

    default:
      return assertNever(mode);
  }
}
~~~

When adding **LOCKER** to Fulfillment without handling it in the switch, the TypeScript compiler can flag an error at **assertNever**, provided unions and typechecking are configured properly. Avoid **default: return "OTHER"** if the contract requires every type to be handled intentionally.

You can also add **assertNever** in **planFor** for similar exhaustiveness; the current example relies on the two-variant union and returns inside the listed branches.

## 7. Guarding Inputs at Boundaries: Do Not Use Type Assertions Instead of Validation

Moving to a union clarifies internal APIs, yet JSON requests remain untrusted data. Distinguish **static type checking** from **runtime validation**.

### 7.1. Parser for the New Structure

Suppose the new internal API requires payloads in one of two shapes:

~~~json
{"kind":"PICKUP","storeId":"STORE-1"}
~~~

or:

~~~json
{"kind":"HOME","speed":"EXPRESS","address":"12 Street A"}
~~~

Example parser:

~~~typescript
function parseFulfillment(raw: unknown): Fulfillment {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    throw new Error("INVALID_FULFILLMENT");
  }

  const value = raw as Record<string, unknown>;

  if (value.kind === "PICKUP") {
    if ("speed" in value || "address" in value) {
      throw new Error("INVALID_PICKUP_FIELDS");
    }

    return createPickup(
      requireNonBlank(value.storeId, "STORE_ID")
    );
  }

  if (value.kind === "HOME") {
    if ("storeId" in value) {
      throw new Error("INVALID_HOME_FIELDS");
    }

    const speed = value.speed;
    if (speed !== "STANDARD" && speed !== "EXPRESS") {
      throw new Error("INVALID_DELIVERY_SPEED");
    }

    return createHome(
      requireNonBlank(value.address, "ADDRESS"),
      speed
    );
  }

  throw new Error("UNKNOWN_FULFILLMENT_KIND");
}
~~~

In the **illustrative** contract, fields belonging to the other variant are rejected to prevent contradictory combinations. A public API may have policies allowing extra fields or older versions; if so, the parser must honor that **compatibility contract** rather than turning a refactoring into a breaking change.

This parser also does not prove **storeId is an existing store** or **address is deliverable**; those are business constraints requiring authoritative services or dedicated policies.

### 7.2. Data from Legacy APIs and Compatibility Paths

Many callers may still send flag pairs. An adapter handling only **the three confirmed valid combinations**:

~~~typescript
function fromLegacy(
  input: LegacyFulfillmentOptions
): Fulfillment {
  if (
    typeof input.isPickup !== "boolean" ||
    typeof input.isExpress !== "boolean"
  ) {
    throw new Error("INVALID_LEGACY_FLAGS");
  }

  if (input.isPickup && input.isExpress) {
    throw new Error("CONFLICTING_FULFILLMENT_FLAGS");
  }

  if (input.isPickup) {
    return createPickup(input.storeId ?? "");
  }

  return createHome(
    input.address ?? "",
    input.isExpress ? "EXPRESS" : "STANDARD"
  );
}
~~~

**Important compatibility point:** legacy code **implicitly allowed** true/true and could return **STORE:undefined** when fields were missing. The new adapter **rejects** those combinations. That is a **behavior change on invalid input**, and must not be called pure refactoring if the prior contract permitted them.

When asked strictly for **behavior-preserving refactoring**, you can temporarily keep a **compatibility adapter** interpreting true/true under old precedence, log telemetry to check usage, and then reject invalid combinations in an approved separate business change. Check external clients outside the repository before changing validation.

### 7.3. Valid Data Cannot Be Proven by Type Assertions Alone

~~~typescript
// This does not validate at runtime:
const unsafe = JSON.parse('{"kind":"HOME","speed":"EXPRESS"}')
  as Fulfillment;

// Missing address, yet the cast silently misses it.
~~~

Use **parseFulfillment** or tested schema validation at entry boundaries. If callers can construct arbitrary states, a neat union cannot prevent bugs.

## 8. Moving the SMS Option to Its Own Independent Axis

Suppose requirements also include **notifyBySms**. This flag does not describe fulfillment type; it is a customer communication preference.

~~~typescript
type FulfillmentRequest = Readonly<{
  fulfillment: Fulfillment;
  notifyBySms: boolean;
  phone?: string;
}>;
~~~

Example assumptions:

- All three modes can choose whether to receive SMS.
- If **notifyBySms = true**, **phone** must be a non-blank string.
- If **notifyBySms = false**, no SMS is sent; the example does not require stripping phone if provided.
- SMS is sent **after** scheduling completes.
- An SMS failure **does not automatically cancel** the created schedule; retry or failure notification policy must be defined at the use case.

### 8.1. Validating the SMS Option's Dependency

~~~typescript
function phoneForNotification(
  notifyBySms: boolean,
  phone: unknown
): string | null {
  if (!notifyBySms) return null;

  return requireNonBlank(phone, "PHONE");
}
~~~

A boolean remains appropriate since it is one independent choice with a guarded constraint. If notifications later support multiple channels, a pattern like **{kind:"NONE"} | {kind:"SMS";phone:string} | {kind:"EMAIL";email:string}** may fit better.

Do not fold SMS into **PICKUP_SMS**, **PICKUP_NO_SMS**, **HOME_STANDARD_SMS**... because that mixes two different reasons to change: logistics and communication.

### 8.2. Separating I/O Orchestration from Pure Planning

~~~typescript
type Dispatcher = {
  schedule: (
    kind: DispatchKind,
    destination: string
  ) => Promise<string>;
};

type Notifier = {
  sendSms: (phone: string, message: string) => Promise<void>;
};

async function submitFulfillment(
  request: FulfillmentRequest,
  dispatcher: Dispatcher,
  notifier: Notifier
): Promise<string> {
  // Validate before the first side effect.
  const phone = phoneForNotification(
    request.notifyBySms,
    request.phone
  );

  const plan = planFor(request.fulfillment);

  const scheduleId = await dispatcher.schedule(
    plan.dispatchKind,
    plan.destination
  );

  if (phone !== null) {
    await notifier.sendSms(
      phone,
      "Pickup/delivery schedule: " + scheduleId
    );
  }

  return scheduleId;
}
~~~

**submitFulfillment** performs I/O and belongs to orchestration, whereas **planFor** only computes decisions. If **sendSms** fails after **schedule** succeeded, the function may reject even though the schedule exists. That is not caused by booleans; it is a **side-effect and idempotency** problem. Real apps must handle that via controlled retries, outbox, or appropriate state policies.

**Independent conditionals remain at the right responsibility point.** Do not try to delete **if (phone !== null)**; this is an owned, validated decision.

## 9. Test Matrix: Testing Meaningful States

To prove refactoring safety, first list **the right behavior of each mode**, rather than merely checking "the new functions run".

### 9.1. Independent Expected Table per Specification

| ID | Valid mode | Fee VND | Dispatch kind | Destination | Meaning |
| --- | --- | ---: | --- | --- | --- |
| P | PICKUP, storeId=STORE-1 | 0 | STORE_PICKUP | STORE:STORE-1 | Store pickup |
| S | HOME, STANDARD, address=12 Street A | 12,000 | STANDARD_COURIER | ADDRESS:12 Street A | Standard delivery |
| E | HOME, EXPRESS, address=12 Street A | 30,000 | EXPRESS_COURIER | ADDRESS:12 Street A | Express delivery |

Expected values in the table come from the **illustrative spec**, not by calling **planFor** to self-generate expected results. That catches edits that accidentally alter fees or swap dispatch kinds.

### 9.2. Testing Both Old and New Versions on Valid Inputs

~~~typescript
type Fixture = Readonly<{
  name: string;
  old: LegacyFulfillmentOptions;
  expected: FulfillmentPlan;
}>;

const fixtures: ReadonlyArray<Fixture> = [
  {
    name: "pickup",
    old: {
      isPickup: true,
      isExpress: false,
      storeId: "STORE-1"
    },
    expected: {
      feeVnd: 0,
      dispatchKind: "STORE_PICKUP",
      destination: "STORE:STORE-1"
    }
  },
  {
    name: "standard home delivery",
    old: {
      isPickup: false,
      isExpress: false,
      address: "12 Street A"
    },
    expected: {
      feeVnd: 12_000,
      dispatchKind: "STANDARD_COURIER",
      destination: "ADDRESS:12 Street A"
    }
  },
  {
    name: "express home delivery",
    old: {
      isPickup: false,
      isExpress: true,
      address: "12 Street A"
    },
    expected: {
      feeVnd: 30_000,
      dispatchKind: "EXPRESS_COURIER",
      destination: "ADDRESS:12 Street A"
    }
  }
];

for (const fixture of fixtures) {
  it("keeps behavior for " + fixture.name, () => {
    const next = planFor(fromLegacy(fixture.old));

    // Test against independent specification table.
    expect(next).toEqual(fixture.expected);

    // Differential test only compares valid combinations.
    expect(next.feeVnd).toBe(feeBefore(fixture.old));
    expect(next.dispatchKind).toBe(
      dispatchBefore(fixture.old)
    );
    expect(next.destination).toBe(
      destinationBefore(fixture.old)
    );
  });
}
~~~

These are Jest/Vitest-style tests. The fixture set protects **all three delivery modes**, including outputs allowed to differ across variants.

**All three modes are not expected to share the same fee.** The goal is each variant keeping its own contract while shared classification is never interpreted differently.

### 9.3. Testing Invalid Combinations Separately

~~~typescript
describe("fulfillment validation", () => {
  it("rejects contradictory legacy flags", () => {
    expect(() => fromLegacy({
      isPickup: true,
      isExpress: true,
      storeId: "STORE-1"
    })).toThrow("CONFLICTING_FULFILLMENT_FLAGS");
  });

  it("requires a store for pickup", () => {
    expect(() => createPickup(" "))
      .toThrow("INVALID_STORE_ID");
  });

  it("requires an address for home delivery", () => {
    expect(() => createHome("", "STANDARD"))
      .toThrow("INVALID_ADDRESS");
  });

  it("rejects invalid runtime delivery speed", () => {
    expect(() => parseFulfillment({
      kind: "HOME",
      speed: "SAME_DAY",
      address: "12 Street A"
    })).toThrow("INVALID_DELIVERY_SPEED");
  });

  it("rejects mixed fields for pickup", () => {
    expect(() => parseFulfillment({
      kind: "PICKUP",
      storeId: "STORE-1",
      speed: "EXPRESS"
    })).toThrow("INVALID_PICKUP_FIELDS");
  });
});
~~~

These tests assume a **business decision has already been made** to reject those inputs. If legacy contracts supported fallbacks, plan compatibility instead of sneaking behavior-changing tests into a pure refactoring PR.

### 9.4. Testing the Notification Axis Without Duplicating All Code

With three modes and two SMS choices, there are **6 valid business cases**. Yet you do not need six long copy-pasted tests. You can:

- Test **planFor** once per mode.
- Test **phoneForNotification** for on/off and missing phone.
- Test **submitFulfillment** for schedule → SMS ordering and the no-SMS path.
- Add representative integration tests for both pickup and home if the system actually has dependencies between axes.

For **truly independent** decisions, splitting tests by ownership reduces duplicate combinations. Whenever interactions exist between two axes, add tests for those interactions.

## 10. Testing Side Effects and Orchestration Order

Repeated Conditionals do not just break return values. When branches execute different side effects, refactoring can alter **call order, call count, or command targets**.

A test can use simple fakes:

~~~typescript
it("schedules before sending a requested SMS", async () => {
  const events: string[] = [];

  const dispatcher: Dispatcher = {
    schedule: async (kind, destination) => {
      events.push("schedule:" + kind + ":" + destination);
      return "SCHEDULE-1";
    }
  };

  const notifier: Notifier = {
    sendSms: async (phone, message) => {
      events.push("sms:" + phone + ":" + message);
    }
  };

  const result = await submitFulfillment({
    fulfillment: createPickup("STORE-1"),
    notifyBySms: true,
    phone: "0900000000"
  }, dispatcher, notifier);

  expect(result).toBe("SCHEDULE-1");
  expect(events).toEqual([
    "schedule:STORE_PICKUP:STORE:STORE-1",
    "sms:0900000000:Pickup/delivery schedule: SCHEDULE-1"
  ]);
});
~~~

In the example, the phone string is dummy data, not an example of full phone-number validation standards. Real systems need format validation per contract and PII protection in logs/tests.

### 10.1. Case Where SMS Is Disabled

~~~typescript
it("does not notify when SMS is not requested", async () => {
  const calls: string[] = [];

  const dispatcher: Dispatcher = {
    schedule: async () => {
      calls.push("schedule");
      return "SCHEDULE-2";
    }
  };

  const notifier: Notifier = {
    sendSms: async () => {
      calls.push("sms");
    }
  };

  await submitFulfillment({
    fulfillment: createHome("12 Street A", "STANDARD"),
    notifyBySms: false
  }, dispatcher, notifier);

  expect(calls).toEqual(["schedule"]);
});
~~~

This test verifies **a meaningful side effect**: if the customer did not request SMS, do not invoke the notifier. Do not mock every internal helper or lock call counts of pure functions unless part of the contract.

### 10.2. Validation Must Run Before Side Effects

~~~typescript
it("rejects an invalid SMS request before scheduling", async () => {
  const calls: string[] = [];

  const dispatcher: Dispatcher = {
    schedule: async () => {
      calls.push("schedule");
      return "SCHEDULE-3";
    }
  };

  const notifier: Notifier = {
    sendSms: async () => {
      calls.push("sms");
    }
  };

  await expect(submitFulfillment({
    fulfillment: createPickup("STORE-1"),
    notifyBySms: true
  }, dispatcher, notifier)).rejects.toThrow("INVALID_PHONE");

  expect(calls).toEqual([]);
});
~~~

If a refactor causes **schedule** to run before checking the phone, this test catches the ordering shift. When an app handles payments, inventory deductions, or events, external testing must go deeper: **transactions, idempotency, retries, and partial failures** are not protected by unit testing one function alone.

## 11. Refactoring Techniques Selected by Root Cause

### 11.1. Replace Parameter with Explicit Methods

A boolean choosing between two behaviors of different responsibilities makes call sites vague:

~~~typescript
function sendDocument(
  documentId: string,
  printHardCopy: boolean
): void {
  if (printHardCopy) {
    // Print hard copy.
  } else {
    // Send digital copy.
  }
}

sendDocument("DOC-1", true);
~~~

Passing **true** hides intent. If two use cases have clear owners and do not need dynamic selection by callers, define two methods:

~~~typescript
function printDocument(documentId: string): void {
  // Print hard copy.
}

function sendDigitalDocument(documentId: string): void {
  // Send digital copy.
}
~~~

When dynamic selection from a user-supplied value is needed, you can still have a dispatcher taking a named **deliveryKind** or strategy. Do not eliminate dynamic selection merely to avoid passing a boolean.

### 11.2. Discriminated Union and Replace Type Code with State/Strategy

When a group of flags describes **mutually exclusive states**, a union tells the compiler which fields exist per variant. For per-variant behavior, a **centralized switch** can suffice.

When type count is large, each type has multiple distinct algorithms, and different teams extend them, **Strategy** or polymorphism may fit better. Yet for three fixed modes, building a dynamic plugin system just to remove a few `if`s can be **Premature Generalization**.

### 11.3. Extract Function / Consolidate Conditional Expression

When multiple places repeat the exact same **business predicate**:

~~~typescript
function requiresManualReview(
  totalVnd: number,
  isNewCustomer: boolean
): boolean {
  return totalVnd >= 5_000_000 && isNewCustomer;
}
~~~

Naming it keeps callers from duplicating the expression. Yet extract only if those sites truly share the same policy. A risk review rule and a marketing promotion rule might coincidentally share a 5-million threshold while changing independently; wrongly merging them creates coupling.

### 11.4. Policy Table or Named Lookup

When behavior is mainly **mapping from type to config data**, the **HOME_POLICIES** table earlier is easier to read than multiple `if` branches. Tests must protect every value in the table and missing-key handling.

Do not force a config table to be **the sole rule source** if variants need complex I/O workflows, security checks, or state; a policy object/strategy expresses those better.

### 11.5. Guard Clauses for Invalid Conditions

Conditions that **reject invalid input** should run before entering the main flow:

~~~typescript
function requirePositiveQuantity(quantity: number): void {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new RangeError("INVALID_QUANTITY");
  }
}
~~~

Guard clauses reduce nesting and clarify preconditions, yet do not fix **the same classification decision copied across places**. Distinguish data-checking guards from behavior-selecting branches.

## 12. When Similar Conditionals Still Belong in Different Places

Not every **switch(mode.kind)** should go into one function. For example:

- Presenter owns **label formatting** per language.
- Quoting policy owns **pricing**.
- Dispatcher owns **calling carriers**.
- API mapper owns **JSON conversion**.
- Authorization policy decides **user permissions**.

These components have **different reasons to change**. If one switch selects localized text and another computes fees, looking at the same mode is not enough reason to merge them.

### 12.1. Signs of "Same Decision" Worth Centralizing

If every site independently defines **isExpress = !isPickup && expressFlag**, that classification shares an owner. Moving to a named mode type stops every place from deriving it from two flags.

Once **Fulfillment** exists, separate policies can handle mode according to their own responsibilities. Thus some syntactic `switch` repetition may remain, yet **knowledge of valid combinations and flag meanings is no longer scattered**.

### 12.2. Avoid a Giant `CommonDecisionEngine` Class

Letting a single class decide pricing, authorization, SMS, UI display, shipment creation, and DB persistence turns **Repeated Conditionals** into **Large Class** and violates dependency direction. Good refactoring clarifies boundaries rather than stuffing every `if` into one place.

### 12.3. A Single Boolean Can Still Be Clear

~~~typescript
type ExportOptions = Readonly<{
  includeHeaders: boolean;
}>;
~~~

In a CSV export API, **includeHeaders** can be an orthogonal flag with clear meaning. You do not have to create **ExportWithHeaders/ExportWithoutHeaders** classes unless extra invariants, rules, or complex variants exist.

## 13. Testing Multiple Combinations: How to Pick Test Cases?

No single tactic fits every program. Know whether the target is **predicate correctness**, **cross-axis interaction**, **error paths**, or **side effects**.

### 13.1. Decision Table First, Tests Second

For the delivery example, the matrix has three modes:

- PICKUP.
- HOME/STANDARD.
- HOME/EXPRESS.

With independent SMS:

- No SMS.
- SMS with valid phone.

The valid combination space is **3 × 2 = 6**. Yet not every test needs to spin up full checkout. You can run **policy unit tests** for three modes, **notification unit tests** for two states, and **integration tests** on key combinations to catch wiring bugs.

If the real product has a rule **no SMS allowed for pickup**, the two axes are no longer independent. Then add the constraint and test that forbidden combination explicitly instead of assuming orthogonality.

### 13.2. Boundary Testing of Conditionals

For conditions like **totalVnd >= threshold**, test just below, exactly at, and just above the threshold. For timestamps **nowMs < expiresAtMs**, test before, at, and after expiration.

Changing **<** to **<=** can alter business rules. When refactoring duplicated predicates, **boundary tests** catch bugs that ordinary middle-range tests miss.

### 13.3. Condition/Decision Testing

A function with conditions:

~~~typescript
function shouldReview(
  amountVnd: number,
  isNewCustomer: boolean,
  isRiskCountry: boolean
): boolean {
  return (
    amountVnd >= 5_000_000 && isNewCustomer
  ) || isRiskCountry;
}
~~~

To test well, do more than hit every line. Include cases proving each individual condition can independently affect the outcome when other factors are held appropriately.

Example:

| amountVnd >= 5M | isNewCustomer | isRiskCountry | shouldReview |
| --- | --- | --- | --- |
| false | true | false | false |
| true | true | false | true |
| true | false | false | false |
| false | false | true | true |

This table is **an illustrative distinguishing set**: threshold, new customer, and risk country each have cases flipping the decision. For high-compliance systems, criteria like **MC/DC** and appropriate tooling can apply; do not claim MC/DC compliance merely from having four rows in an example table.

### 13.4. Pairwise Testing Does Not Replace Critical Business Tests

When there are many genuinely independent configuration axes, **pairwise testing** ensures every pair of values appears in at least one test case. It cuts test count compared to the full Cartesian product.

However, pairwise **does not guarantee** catching bugs triggered only when **three or more conditions interact**. If the business has a three-way rule like **VIP + EXPRESS + restricted region**, test that exact case directly. Pairwise also does not replace invalid-input or boundary tests.

### 13.5. Property-Based and Mutation Testing

For pure predicates, you can generate many valid inputs to check invariants, such as:

- PICKUP fee in the example is always 0.
- HOME/EXPRESS always uses **EXPRESS_COURIER**.
- No plan result lacks **destination**.
- Every Fulfillment created via factory has valid kind and required fields.

Ensure **tested properties** are confirmed against the spec. Mutation testing can reveal when tests miss **==** flipped to **!=** or **<** flipped to **<=**, though mutation score alone does not prove sound architecture.

## 14. Behavior-Preserving Refactoring and Bug Fixes Must Stay Distinct

Suppose legacy code treats **isPickup=true, isExpress=true** as pickup. There are two distinct goals:

**Goal A — Change structure, preserve behavior.** Every supported input produces the same output, error, and side effects. When invalid inputs were previously accepted, you cannot silently throw errors and call it pure refactoring.

**Goal B — Enforce a new business requirement or fix a bug.** If the product owner confirms true/true must be rejected, add tests per specification and clearly document the behavior change. Deploy after the refactor step or in a separate change with a compatibility plan.

### 14.1. Characterization Tests for Legacy Code

Without a clear specification, record existing behavior, including **condition precedence**, error messages, and side effects. Still, never assume all legacy behavior is business-correct. Bugs documented by characterization tests may still need fixing.

### 14.2. Differential Tests Compare Within the Same Variant Only

Compare **feeBefore(legacy)** with **planFor(fromLegacy(legacy)).feeVnd** across the three valid inputs. Never require **PICKUP** to equal **EXPRESS**, or use a new mode as the expected baseline for another mode.

### 14.3. If Public APIs Exist, Plan Migration

Old JSON payloads with **isPickup/isExpress** may still be sent by many clients. Changing API signatures is a contract change, even if internal code already uses a union.

Keep an edge adapter, publish the new format, measure legacy usage, announce deprecation, and remove only when safe. Do not pass legacy flags deep into the domain after migrating the internal model.

## 15. When Should You Use Strategy or Polymorphism?

With multiple independent job types, polymorphism can reduce sprawling switch chains.

For instance, an interface **FulfillmentHandler** with **PickupHandler** and **HomeDeliveryHandler** implementations can help if each type has complex workflows, separate I/O, and is managed by components with independent lifecycles.

Still, do not create Strategy just for two simple numeric calculations:

~~~typescript
type QuotePolicy = (
  fulfillment: Fulfillment
) => number;
~~~

A pure function like **planFor** already meets the illustrative requirement, and adding piles of classes can make code harder to trace.

### 15.1. Signs Polymorphism Likely Adds Value

- Multiple variants **already exist** and each holds substantial algorithms.
- Variant changes occur independently while other sites only need a shared contract.
- Implementations must be selected at runtime across a real boundary.
- Adding variants causes widespread edits across the same switch group.
- Shared contract tests and per-implementation tests exist.

### 15.2. Signs Polymorphism Is Not Needed Yet

- Only a few fixed modes, each being a configuration value.
- A clearly named switch and policy table suffice.
- No consumers exist for a dynamic plugin mechanism.
- Implementations mostly forward single lines.
- Extra classes force reviewers across many files without protecting any boundary.

**Refactoring techniques are chosen by root cause and variation scale**, not by counting `if` keywords.

## 16. Be Careful with Repeated Conditionals in Security and Validation

If a service checks **access permissions** and the API layer also checks **input format**, both conditionals may read **userRole** yet serve different purposes.

- **Validation:** is the input well-formed and within valid domain bounds?
- **Authorization:** does the caller have permission to perform this action in this state?
- **Business eligibility:** is the action allowed under business rules?
- **Presentation:** what message should the UI show?

Do not merge all four responsibilities into a vague **canProceed** helper returning an ambiguous boolean. A UI tweak must never accidentally alter authorization, and client-side validation must never replace server-side permission checks.

Predicates can be specifically named:

~~~typescript
function canCustomerRequestExpress(
  hasExpressSubscription: boolean,
  destinationSupported: boolean
): boolean {
  return hasExpressSubscription && destinationSupported;
}
~~~

Yet if authorization decisions depend on external security data, the API must still verify against authoritative systems. Never treat client-provided booleans as proof of access rights.

## 17. Common Mistakes When Handling Flag Combinations

### 17.1. Turning Two Booleans into an Object Containing Two Booleans

~~~typescript
type Options = {
  isPickup: boolean;
  isExpress: boolean;
};
~~~

This improves parameter naming yet still permits **true/true**. When two flags encode a mutually exclusive choice, a valid union or enum expresses the constraint better.

### 17.2. Adding One More Flag to Handle Exceptions

~~~typescript
function planDelivery(
  isPickup: boolean,
  isExpress: boolean,
  forceStandard: boolean
): void {
  // Many contradictory combinations and confusing precedence.
}
~~~

A third flag expands combinations from four to eight, while the business still has only a few named modes. Ask whether **forceStandard** is a valid type, a temporary override, or a policy belonging elsewhere.

### 17.3. Using Default Branches to Mask Unknown Codes

~~~typescript
function feeForKind(kind: string): number {
  if (kind === "PICKUP") return 0;
  if (kind === "EXPRESS") return 30_000;
  return 12_000;
}
~~~

**"SAME_DAY"** or a typo silently gets the STANDARD fee. If the contract forbids fallbacks, use a parser/explicit rejection. If fallback is a real requirement, name and test it as a policy rather than leaving it as a side effect of `else`.

### 17.4. Removing All Switches via One Giant Class

A **FulfillmentEverythingService** handling pricing, authorization, SMS, inventory queries, and UI rendering turns Repeated Conditionals into a Large Class. Split by **reason to change**, not merely by flag type.

### 17.5. Turning Independent Flags into Every Combined Class Name

If mode, SMS, e-invoice, and coupon are genuinely independent axes, creating one class per combination explodes type counts. Create combined types only when they have **confirmed distinct semantics and invariants**.

### 17.6. Confusing Mutually Exclusive with Orthogonal

**isPickup** and **isExpress** poorly encode one concept in the example. Yet **notifyBySms** can be independent. Do not dump all flags into a single enum without analyzing relationships.

### 17.7. Believing Type-Safe New Code Needs No Runtime Tests

TypeScript does not validate JSON, databases, or JavaScript payloads. **parseFulfillment** and boundary contract tests remain essential.

### 17.8. Comparing Before–After Tests on Invalid Inputs and Ignoring Behavior Shifts

When moving to a union, true/true may be rejected rather than treated as pickup. Document that change clearly, confirm with owners, and manage compatibility rather than claiming absolute behavior preservation.

### 17.9. Testing Only Branch Counts, Not Variant-Specific Values

Coverage can be high even if the system charges express shipping at the standard fee. Use **independent expected values** per variant, not just asserting a function was called.

### 17.10. Removing Rollout Flags Before Expiry

A feature flag unseen for a few days may still serve rollbacks, legacy tenants, or other environments. Confirm lifecycle and operational owners before deletion.

## 18. Evaluating Results with Metrics and Evidence

| Metric/signal | Observable before refactoring | Expected after refactoring | Limitation |
| --- | --- | --- | --- |
| **Sites deriving mode from same flags** | Pricing, dispatch, UI repeat `if`s. | Named mode and policies consuming it. | Mode switches in separate responsibilities stay valid. |
| **Invalid combinations entering domain** | Pickup + express or missing address. | Parser/factory rejects per contract. | Needs compatibility plan if legacy contracts accepted them. |
| **Behavior-selecting flags in signatures** | Many hard-to-read booleans. | Mutually exclusive choices become named types. | Orthogonal booleans remain valid. |
| **Tests distinguishing variants** | Only STANDARD tested. | Expected assertions for PICKUP/STANDARD/EXPRESS. | Test count does not replace expected quality. |
| **Edit sites when adding a mode** | Must edit scattered `if` chains. | Clear boundaries/strategies; compiler flags missed cases. | Adding a real mode may validly touch multiple layers. |
| **Reproducibility of combination bugs** | Bugs appear only on rare flag combos. | Valid state table and interaction tests. | Pairwise does not guarantee all multi-way interactions. |
| **Cohesion and coupling** | One shared helper holds many decisions. | Pricing, logistics, notification have owners. | Excessive abstraction can hurt readability. |
| **Incidents from conflicting flags** | Logs show malformed requests or wrong fees. | Errors caught at boundary with telemetry. | Zero logged incidents does not prove optimality. |

**Strongest signals** usually involve change: when mode rules change, one place clarifies meaning so consumers stop guessing from booleans; when SMS preferences change, fee tables are untouched.

## 19. Step-by-Step Refactoring Workflow

### Step 1 — Isolate Repeated Conditionals

Find sites reading **isPickup/isExpress** or handling the same type code. Do not just count `if`s; record **the decision each conditional makes** and its usage sites.

### Step 2 — Build a Variation-Axis and Contract Table

List all flags, classifying **mutually exclusive**, **dependent**, **truly independent**, or **temporary rollout**. Record valid combinations, invalid ones, and required fields per type.

### Step 3 — Confirm Current Behavior with Owners

Cross-check docs, tests, logs, past bugs, and external callers. If true/true was handled by default, confirm whether that is policy or bug. Record compatibility requirements.

### Step 4 — Build a Safety Net

Create an independent expected table for each valid variant. Include boundary tests, missing inputs, conflicting flags, errors, and critical side effects. For legacy code, characterization tests record actual behavior before structural edits.

### Step 5 — Name Concepts and Boundaries Properly

In this example, use **Fulfillment** with PICKUP/HOME and speed only on HOME. Keep SMS on the communication option. If policies are simple, use factories and plan functions; skip building a plugin framework yet.

### Step 6 — Move Shared Classification to Its Owner

Incrementally replace places inferring mode from two flags with **Fulfillment** or **FulfillmentPlan**. Only merge decisions sharing the same reason to change; keep pricing and notifications separate if responsibilities differ.

### Step 7 — Add Boundary Compatibility Adapters If Needed

Legacy APIs/DBs may still pass boolean pairs. Translate them into the domain model via an adapter, keeping error rules and migration clear. Never let runtime data enter the domain via unchecked casts.

### Step 8 — Test Step by Step and Inspect Side Effects

Compare valid inputs before–after; run required error tests. Verify scheduling, SMS, auditing, transactions, and idempotency at appropriate layers. Document any changed behavior on invalid inputs separately.

### Step 9 — Measure Maintainability Results

Can a developer tell valid modes from the data types alone? Does changing the express fee affect pickup? When adding a mode, do the compiler and tests point to needed updates? Did the number of callers writing flag expressions drop?

### Step 10 — Stop at the Right Level

If three modes and a policy table are clear enough, do not build a large hierarchy just to erase every switch. Pick the smallest design that gives **accurate contracts, testability, and modifiable responsibilities**.

## 20. Self-Assessment Exercises

### Exercise A — Two Flags Describing Three Modes

A feature uses **isPickup** and **isExpress**. The spec allows only PICKUP, HOME_STANDARD, and HOME_EXPRESS.

**Analysis direction:** There are four boolean combinations yet only three meaningful states. Model the mode with an enum/union and validate required fields per variant, rather than letting `if` order silently pick true/true.

### Exercise B — An Orthogonal Boolean

Every delivery order can toggle **notifyBySms**. There are no special constraints between mode and SMS, yet sending SMS requires a phone number.

**Analysis direction:** Do not multiply into six logistics modes. Keep the notification axis separate, validate phone when enabled, and test notification rules in the use case. A boolean is not inherently a smell.

### Exercise C — One Switch Across Three Modules

Pricing computes fees by mode; UI builds labels; authorization decides if the user may request express. A reviewer wants everything merged into **FulfillmentPolicyManager**.

**Analysis direction:** Distinguish shared classification rules from policies with different reasons to change. Use the named mode to stop re-deriving from flags, without forcing pricing, UI, and authorization into one class.

### Exercise D — 2^5 Combinations

An API takes five booleans, yet three booleans are mutually exclusive payment methods, one is an invoice request, and one is a rollout flag.

**Analysis direction:** Do not blindly plan 32 tests. Classify axes: payment method becomes one named type, invoice is independent, rollout has its own lifecycle. Then table valid states, test key interactions, and check boundaries/invalid inputs.

### Exercise E — Pairwise Tests Still Miss Bugs

A bug occurs only when **GOLD customer + EXPRESS delivery + restricted region**. The pairwise suite never activates all three in one test.

**Analysis direction:** Pairwise guarantees pairs, not all three-way interactions. Add a direct test for that three-axis rule alongside individual condition and error tests.

### Exercise F — Refactoring Changes Error Contract

Legacy code accepts **isPickup=true/isExpress=true** and treats it as pickup. The new adapter rejects with **CONFLICTING_FULFILLMENT_FLAGS**.

**Analysis direction:** This is a behavior change. Classify it as an approved bug/policy fix, inspect legacy clients and compatibility paths, and do not claim the refactoring preserves all inputs.

### Exercise G — Wrong Fee After Adding a Mode

The team adds **LOCKER** pickup and updates dispatch, yet forgets the fee table; pricing's `else` returns 12,000 VND.

**Analysis direction:** Risk of repeated conditionals and unclear fallback. Named mode types, exhaustive handling, and expected tests for LOCKER help catch missing spots. New mode pricing must be confirmed, never defaulted implicitly.

### Exercise H — A Flag in an Export Function

`exportCsv` takes **includeHeaders: boolean**, only toggling the header row; there are no other export formats, and tests are thorough.

**Analysis direction:** A clearly named boolean representing a simple choice can stay. Do not create two strategies or classes just to remove one `if`.

### Exercise I — Nearly Unused Feature Flag

Feature flag **newPricingEnabled** is on for almost all requests, yet a few deployments still use the old branch for rollback.

**Analysis direction:** Do not delete based on one week of telemetry. Confirm support scope, rollback conditions, owners, and removal milestones. Once obligations end, remove the flag and test the remaining branch cleanly.

### Exercise J — Side Effects Reordered

Before refactoring, phone validation ran before scheduling delivery. After refactoring, the dispatcher creates a schedule before discovering SMS lacks a phone.

**Analysis direction:** This is a behavior change that can leave orphaned schedules. Tests must verify missing-phone errors do not call the dispatcher. Real systems also need idempotency and failure handling post-scheduling.

### Exercise K — Creating Strategy for Two Small Calculations

Two modes differ only by flat fees 12,000/30,000 VND. The team proposes an interface, factory, registry, and twenty plugin configs.

**Analysis direction:** Likely premature generalization. A named policy table and unit tests are clear enough. Only move to Strategy when genuine behavioral variants, lifecycles, or runtime swaps exist.

## 21. Code Review Checklist

Before asserting a flag group or repeated conditionals need refactoring, verify:

- **Semantics:** is each flag a fact, behavior selector, independent option, or feature flag?
- **Combinations:** which flags are mutually exclusive; how many valid vs. invalid configurations exist?
- **Ownership:** do repeated conditionals truly make the same decision?
- **Invariants:** which fields are required per mode; are they validated at boundaries?
- **Representation:** do enums/unions/factories or explicit method names eliminate meaningless states?
- **Tests:** are there independent expectations per mode, boundary tests, invalid inputs, and interaction combinations?
- **Regressions:** were valid inputs checked before–after and intentional behavior changes explicitly documented?
- **Side effects:** are dispatch, notifications, audits, transactions, and check ordering protected?
- **Compatibility:** do legacy clients/DBs need adapters, deprecation, or schema migrations?
- **New complexity:** did you create a super-function, Large Class, or unneeded plugin framework?
- **Modifiability:** when adding a mode or editing a policy, are edit sites and tests clearer?

A good pull request comment might read:

> **Signal:** three services repeat checking isPickup/isExpress; old types allow true/true and missing address/storeId.  
> **Evidence:** spec has only PICKUP, HOME_STANDARD, and HOME_EXPRESS; branches risk differing outcomes if reordered.  
> **Proposal:** model Fulfillment as a discriminated union; parser/factory validate fields per mode; use planFor for shared fee and dispatch decisions.  
> **Boundary preserved:** notifyBySms is an independent communication option, not multiplied into logistics types.  
> **Verification:** test all three modes with independent expectations, conflicting flags, missing data, schedule/SMS results, and API contracts.  
> **Compatibility:** if rejecting previously accepted input, separate into an approved business change with a migration path.  
> **Goal:** remove repeated inference from two flags and make invalid states hard to construct, without trying to delete every `if`.

## Conclusion

Repeated Conditionals becomes a maintenance risk when **the same decision must be rewritten repeatedly** and multiple control flags create ambiguous states. Addressing it starts from **classifying axes of variation**: which flags are facts, which select behavior, which are independent, and which only serve rollouts. Mutually exclusive choices usually deserve **explicitly named state types**, while genuinely orthogonal options can keep booleans or an appropriate separate model.

After clarifying the contract, test **each valid variant**, **forbidden combinations**, **boundary values**, **key interactions**, and **side effects**. Use unions, named functions, policy tables, or Strategy matching real complexity; never move every switch into one huge class or silently alter legacy data behavior.

**The goal of refactoring is not making every conditional disappear, but giving conditionals clear meaning, controlling the state space, assigning rules to right owners, and verifying future changes with tests instead of guesswork.**
