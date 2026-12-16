# Moving Related Behavior to the Owner of a Data Group

In a delivery system, three pieces of data—**start timestamp**, **end timestamp**, and **display time zone**—may appear together in scheduling, order confirmation, report filters, and APIs. Those places repeatedly pass three separate parameters, validate the time interval, and independently interpret whether a timestamp falls inside the delivery window. When a requirement changes the rule at the end of the interval, some places get updated while others are forgotten.

This is a scenario worth investigating for **Data Clumps**: a group of fields or parameters that regularly appear together, share semantic ties, and sometimes lack a clear owner for related invariants and behaviors. Yet **bundling data into an object is not enough to solve the problem**. If validation, comparison, and calculation logic remain scattered, flows still have to understand and reinterpret the same concept on their own.

This lesson in the **Data Clumps** chapter focuses on the question: **When should behavior be moved to the component owning a data group, which behaviors should move, and how should they be verified?** We diagnose using context, change history, tests, and metrics, then select techniques like Introduce Parameter Object, Extract Class, Move Method, or value objects according to responsibility rather than refactoring mechanically.

## Learning Objectives

After this lesson, you can:

1. Spot groups of fields or parameters that regularly travel together and distinguish coincidence from a **unified business concept**.
2. Identify **invariants** and **pure behaviors** that belong with the data group rather than in a distant utility or caller.
3. Distinguish behavior belonging to a **value object**, context-specific business policy, application layer, and technical adapters.
4. Carry out object extraction and behavior relocation step by step while preserving contracts, validation order, and compatibility.
5. Design tests for edge cases, API/JSON data conversion, and call sites to measure real benefits.

## 1. What Are Data Clumps a Signal Of?

A data clump appears when multiple values **tend to be used, passed, or changed together**:

- **startAt/endAt** pairs in scheduling, deadline calculation, and calendar display functions.
- **length/width/height** of a parcel, repeatedly appearing in dimension calculations.
- **amount/currency** forming a monetary sum, paired with currency-aware addition and comparison rules.
- **street/city/postalCode/country** passed together across address operations.
- **latitude/longitude** appearing together in distance calculation or geofencing.

However, seeing two adjacent fields does not automatically indicate a Data Clump needing fixes. To evaluate, ask: **If one field is removed from the group, do the operations using this group still make complete sense?** That is a helpful heuristic, not a conclusive rule. Start and end times typically form a **time interval**; two arbitrary strings sitting side by side in a DTO may form no such concept.

### 1.1. Signals in Source Code

| Observable Symptom | Hypothesis to Test | Why It Is Not Enough to Conclude |
| --- | --- | --- |
| Three parameters repeat across multiple function signatures. | They may represent a concept missing a name. | An API adapter may simply accept the exact fields of an external contract. |
| Same field pair appears in multiple classes. | Data may be copied or interpreted in multiple places. | Data may pass through layers due to valid integration responsibilities. |
| Multiple functions check conditions on the same group of fields. | The data group's invariant may lack an owner. | Conditions may belong to different context-specific policies. |
| Functions elsewhere repeatedly read an object's fields to compute results. | There may be **Feature Envy** toward the data group. | Presenters/converters have legitimate reasons to read multiple fields. |
| A change to the group's rules forces edits across many files. | There may be **Shotgun Surgery** or duplicated domain knowledge. | Adding a field to API, UI, and persistence can be a normal cross-layer change. |

What needs proving is not "three fields travel together", but that **lacking a proper boundary is causing poor readability, hard testing, data bugs, or high change cost**.

### 1.2. Grouping Data vs. Moving Behavior

**Grouping data:** replacing three parameters with a clearly named object such as **DeliveryWindow**.

**Moving behavior:** placing checks or operations intrinsic to **DeliveryWindow** onto the component managing that interval—such as **contains**, **overlaps**, and checking **startsAt < endsAt**.

If you only group data while three functions in three modules still compute **contains** with differing boundary rules, the problem of **rule ownership** remains unsolved.

Conversely, not every operation taking DeliveryWindow should move into it. Querying free slots from a database or sending schedule-confirmation emails usually belongs to the application and infrastructure layers.

## 2. Running Scenario: Delivery Time Window

Suppose the system lets customers pick a delivery time window. Within this example's scope:

- The window is represented by **startsAtMs** and **endsAtMs** in milliseconds since the Unix epoch.
- **startsAtMs** must be **strictly less than** **endsAtMs**, and duration must be a safe integer.
- The interval uses the **half-open [start, end)** convention: start instant is included, end instant is **excluded**.
- Two intervals touching only at a boundary (end of A equals start of B) **are not considered overlapping**.
- Time zone for local display is a **separate concern**; comparing normalized instants does not inherently require an accompanying time zone string.

The half-open convention is a **hypothetical specification for this lesson**, not a mandatory standard for every product. If an existing system uses closed intervals or different local calendar rules, preserve that exact contract during refactoring.

### 2.1. Current State: Data Travels Together, Logic Is Scattered

~~~typescript
// In schedule display.
function isWithinDeliverySlot(
  startsAtMs: number,
  endsAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= startsAtMs && nowMs <= endsAtMs;
}

// In the scheduler.
function hasSlotConflict(
  aStartMs: number,
  aEndMs: number,
  bStartMs: number,
  bEndMs: number
): boolean {
  return aStartMs <= bEndMs && bStartMs <= aEndMs;
}

// In order confirmation flow.
function validateSlotBounds(
  startsAtMs: number,
  endsAtMs: number
): boolean {
  return startsAtMs < endsAtMs;
}
~~~

We see **startsAtMs/endsAtMs** repeating across signatures. Callers must remember the start/end order. At the same time, the first two calculations use **<=**, treating the end instant as inclusive and treating touching intervals as conflicts. If the true specification is half-open, they **disagree with the contract**.

You cannot conclude from code alone that **<=** is a bug: individual flows might intentionally follow different rules. Check requirements and tests first. In our illustrative scenario, we have confirmed the same half-open convention, so scattered interpretations are a real problem worth resolving.

### 2.2. Flow of Data and Decisions

~~~mermaid
flowchart TD
  API["API receives start/end from client"] --> PARSE["Parse and validate data"]
  PARSE --> WIN["DeliveryWindow"]
  WIN --> UI["UI reads result / display"]
  WIN --> POLICY["Slot selection policy"]
  POLICY --> APP["Scheduling application"]
  APP --> STORE["Repository: booked slots"]
  APP --> NOTIFY["Confirmation notification"]
~~~

The diagram clarifies two separate jobs:

1. **DeliveryWindow** should own the essence of a time interval: start, end, duration, whether an instant falls inside, and whether two windows overlap.
2. **The scheduling application** owns reading booked slots, checking permissions, handling concurrent requests, persisting outcomes, and emitting notifications.

Behaviors relying solely on the interval's **intrinsic** state are strong candidates to move into DeliveryWindow. Behaviors requiring **mutable external data** usually should not move into that object automatically.

## 3. Creating a Clear Owner for the Data Group

We can move the pair of values into a **value object** holding invariants and related behavior. The TypeScript example below uses a private constructor to encourage creating instances through a factory.

~~~typescript
class DeliveryWindow {
  private constructor(
    public readonly startsAtMs: number,
    public readonly endsAtMs: number
  ) {}

  static create(
    startsAtMs: number,
    endsAtMs: number
  ): DeliveryWindow {
    if (
      !Number.isSafeInteger(startsAtMs) ||
      !Number.isSafeInteger(endsAtMs)
    ) {
      throw new Error("Delivery window requires safe timestamps");
    }

    const durationMs = endsAtMs - startsAtMs;
    if (!Number.isSafeInteger(durationMs) || durationMs <= 0) {
      throw new Error("Delivery window bounds are invalid");
    }

    return new DeliveryWindow(startsAtMs, endsAtMs);
  }

  durationMs(): number {
    return this.endsAtMs - this.startsAtMs;
  }

  contains(instantMs: number): boolean {
    return Number.isSafeInteger(instantMs) &&
      instantMs >= this.startsAtMs &&
      instantMs < this.endsAtMs;
  }

  overlaps(other: DeliveryWindow): boolean {
    return this.startsAtMs < other.endsAtMs &&
      other.startAtMs < this.endsAtMs;
  }
}
~~~

Wait—look closely at line 162 of the VI source: `other.startsAtMs < this.endsAtMs;`! Let's make sure the code identifier matches the VI source `other.startsAtMs < this.endsAtMs;` exactly!

Let's double-check lines 160-163 of VI `006`:
```
160:   overlaps(other: DeliveryWindow): boolean {
161:     return this.startsAtMs < other.endsAtMs &&
162:       other.startsAtMs < this.endsAtMs;
163:   }
```
Good! Let's write `other.startsAtMs < this.endsAtMs;` accurately.

Continuing `006`:
`contains`, `overlaps`, and `durationMs` need only values belonging to DeliveryWindow itself (or another DeliveryWindow). They do not query a database, call an API, or know how schedules are displayed. Placing them alongside the data's owner gives the team **one clear place to read and verify the [start, end) convention**.

The factory checks that timestamps are safe integers and that duration is positive within representable range. TypeScript's **private constructor** restricts instantiation during type-checking; the **private** keyword itself is not an absolute runtime security boundary. Data arriving from JSON must still go through the factory and boundary validation.

### 3.1. Call Sites Become Meaningful

~~~typescript
const morning = DeliveryWindow.create(
  1_900_000_000_000,
  1_900_003_600_000
);

const afternoon = DeliveryWindow.create(
  1_900_003_600_000,
  1_900_007_200_000
);

console.log(morning.durationMs());           // 3600000
console.log(morning.contains(morning.startsAtMs)); // true
console.log(morning.contains(morning.endsAtMs));   // false
console.log(morning.overlaps(afternoon));    // false
~~~

The values in the example are two adjacent one-hour windows. As raw inputs, they are just numbers. Once DeliveryWindow is constructed, **the type name** and **methods** tell readers they are working with time intervals rather than four arbitrary numbers.

Notably, callers no longer have to remember which comparison uses **<** and which uses **<=**. DeliveryWindow owns that behavior per the verified specification.

### 3.2. Choosing a Representation That Is Enough

Not every project needs classes with methods. In a codebase leaning toward pure functions, immutable structures and functions in a dedicated module can achieve the same goal:

~~~typescript
type DeliveryWindowData = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
}>;

function overlapsDeliveryWindows(
  left: DeliveryWindowData,
  right: DeliveryWindowData
): boolean {
  return left.startsAtMs < right.endsAtMs &&
    right.startsAtMs < left.endsAtMs;
}
~~~

This is a valid choice **provided** valid data creation is guaranteed at boundaries and rules genuinely have a clear owner. **Moving behavior to the data group's owner** does not mean forcing all code into OOP methods; a focused module, pure functions, or a value object can fulfill the same design goal.

However, a **Readonly type** in TypeScript does not automatically validate data received from JSON. If invariants need protection, use a tested parser/factory and do not let consumers silently bypass it.

## 4. Distinguishing Intrinsic Behavior from Context-Specific Policy

A data group can serve many use cases. It is critical **not to move every related behavior onto that object**.

### 4.1. Behaviors That Usually Belong to DeliveryWindow

| Behavior | Data Needed | Why It Fits |
| --- | --- | --- |
| Validate start less than end and valid duration. | startsAtMs, endsAtMs. | Invariant of a time interval under the chosen model. |
| Compute duration. | startsAtMs, endsAtMs. | Depends solely on the interval itself. |
| Check whether an instant falls inside the interval. | Interval and instant. | Mathematical relation with clear boundary rules. |
| Check whether two intervals overlap. | Two DeliveryWindows. | Relation between two values of the same concept. |

### 4.2. Behaviors Worth Placing Elsewhere

| Behavior | Why Not Automatically Move into DeliveryWindow? | Potentially Suitable Owner |
| --- | --- | --- |
| Look up slots already booked by other customers. | Requires querying external data that changes over time. | Scheduler / application service and repository. |
| Decide which slots GOLD-tier customers may pick. | Customer or service-plan policy. | Domain eligibility policy. |
| Reserve a slot under two concurrent requests. | Needs persistence, locking/transactions, or consistency constraints. | Scheduling service and persistence layer. |
| Format time as a string by language and time zone. | Depends on display needs and locale. | Presenter / formatter / adapter. |
| Send delivery schedule confirmation email. | Side effect, external integration. | Application service and notification adapter. |

If you move **sendDeliveryEmail** into DeliveryWindow just because the email needs start/end, the time object starts depending on I/O and presentation. That does not improve boundaries.

A useful rule of thumb: **move logic when its responsibility belongs to the data group, not merely because it reads several of the group's fields**.

## 5. Contrasting Example: Parcel Dimensions Group

Data Clumps frequently show up with **length, width, height**. These fields always travel together when describing a parcel's dimensions; the **volume** calculation depends entirely on them.

### 5.1. Before Having an Owner

~~~typescript
function packageVolumeCm3(
  lengthCm: number,
  widthCm: number,
  heightCm: number
): number {
  return lengthCm * widthCm * heightCm;
}

function packageFitsBox(
  lengthCm: number,
  widthCm: number,
  heightCm: number,
  boxVolumeLimitCm3: number
): boolean {
  return lengthCm * widthCm * heightCm <= boxVolumeLimitCm3;
}
~~~

In this example, multiplication appears in multiple places. Even the name **packageFitsBox** promises too much: checking **volume** alone cannot prove a parcel fits inside a box, because individual side dimensions and orientation also matter.

These are two separate issues: **duplicating the volume formula** and **misleading naming/contract for fit checks**. Simply moving the formula into a class without clarifying the contract leaves the design smell unresolved.

### 5.2. Moving Invariants and Volume Behavior to the Same Concept

~~~typescript
class PackageDimensions {
  private constructor(
    public readonly lengthCm: number,
    public readonly widthCm: number,
    public readonly heightCm: number
  ) {}

  static create(
    lengthCm: number,
    widthCm: number,
    heightCm: number
  ): PackageDimensions {
    const values = [lengthCm, widthCm, heightCm];

    if (
      values.some(value => !Number.isFinite(value) || value <= 0)
    ) {
      throw new Error("All dimensions must be positive finite values");
    }

    const volume = lengthCm * widthCm * heightCm;
    if (!Number.isFinite(volume)) {
      throw new Error("Package volume is out of supported range");
    }

    return new PackageDimensions(lengthCm, widthCm, heightCm);
  }

  volumeCm3(): number {
    return this.lengthCm * this.widthCm * this.heightCm;
  }
}
~~~

Now callers can use **dimensions.volumeCm3()** without multiplying three fields manually. However, **whether it fits a box** and **dimensional weight** still depend on individual side lengths, rotation, carrier, and pricing policy. Those policies do not automatically belong to PackageDimensions.

If a carrier defines dimensional weight as **volume / divisor**, the policy picking the divisor belongs in a **ShippingRatePolicy** or equivalent component; PackageDimensions simply supplies the volume. Validating positive dimensions is an intrinsic invariant; applying rate tables is a contextual decision.

### 5.3. Naming and Units Are Part of the Contract

**lengthCm**, **widthCm**, **heightCm** are clearer than **a**, **b**, **c**. If the system uses both millimeters and centimeters, raw numbers can lead to unit-conversion bugs. A value object helps specify units at construction and calculation sites, yet **does not replace** external input validation.

Do not name a method **fitsInBox** if it only checks volume. Use **isWithinVolumeLimit** for a volume check, and leave actual box-packing logic to a component that has full information on dimensions, rotation, and physical constraints.

## 6. Tests for Finding the Owner of a Behavior

When a function uses multiple fields from a group, do not immediately apply Move Method. Run four tests.

### 6.1. Required-Data Test

Can the function compute its result purely from the group's fields and clear semantic arguments? **contains(instantMs)** or **volumeCm3()** are strong candidates. Functions that query a DB, fetch customer settings, read current wall-clock time, or emit events usually require external orchestration.

An object can accept a policy as a parameter, though that alone does not prove it should own that policy.

### 6.2. Invariant Test

If a caller creates inverted start/end bounds, who is responsible for preventing invalid state? If every place manually checks **start < end**, there is reason to place the check in the time group's factory.

If a rule depends on live inventory or customer permissions at a point in time, it is no longer an intrinsic invariant of the data group; place it in the policy/use case with full context and proper consistency mechanisms.

### 6.3. Reason-to-Change Test

When the interval convention changes from **[start, end)** to another convention, which places must change? If UI, scheduler, and reports all write their own conditions, cascading changes are a risk. Moving the check to an owning component reduces edit sites.

Conversely, when changing **display formatting** by locale, DeliveryWindow should not have to change. There, the presenter is the logical owner. **Independent reasons to change should stay separated at the right boundaries**, even when sharing data.

### 6.4. Dependency-Direction Test

Does a domain value object need to know about HTTP, DTOs, CSV, React, or a database just to exist? If so, check whether moving behavior leaked external dependencies into the domain.

Conversely, an adapter can read a value object to map into a DTO or display string. Reading multiple properties does not prove Feature Envy when the adapter's very job is **data conversion**.

## 7. When Data Travels Together Without Needing a Domain Object

### 7.1. DTOs and Cross-Layer Contracts

An API request may contain **startsAt**, **endsAt**, **locale**, and **customerId** because the client must send them in one call. That does not prove all four attributes form a single domain value object.

You can use a DTO at the boundary and split it into proper concepts internally:

~~~typescript
type CreateDeliveryRequestDto = {
  orderId: string;
  startsAtMs: number;
  endsAtMs: number;
  displayLocale: string;
};

function toDeliveryWindow(
  dto: CreateDeliveryRequestDto
): DeliveryWindow {
  return DeliveryWindow.create(
    dto.startsAtMs,
    dto.endsAtMs
  );
}
~~~

Here, **displayLocale** is excluded from DeliveryWindow because display preferences are not required attributes of an instant interval. DTOs follow communication contracts; domain objects follow **invariants and behavior**. The two boundaries can differ while both remain sound design.

### 7.2. Values Coincidentally Co-Occurring in a Report

A customer report may display **customerName**, **lastOrderAt**, and **lifetimeSpendingVnd** together. They appear together for screen requirements, not necessarily because they form a domain concept owning all three rules. Forcing them into **CustomerReportInfo** and teaching the domain object how to export CSV or format UI adds coupling.

A data-transfer object or view model can still be useful, yet **do not move business logic into view models** merely because values appear side by side.

### 7.3. No Shared Invariant or Shared Change Lifecycle

Two numbers **minPrice** and **maxPrice** might look like a price range in a filter; yet if minPrice is policy A's price floor and maxPrice belongs to program B, sitting in the same form does not prove they should be merged into one value object.

Use specifications and real change patterns to distinguish **semantic connection** from **coincidental co-location**.

## 8. Refactoring Techniques That Can Be Combined

| Confirmed Issue | Technique | What Must Be Preserved |
| --- | --- | --- |
| Multiple parameters regularly travel together at callers. | **Introduce Parameter Object** | Roles, field mapping order, and per-field outcomes. |
| Fields share invariants and intrinsic behavior. | **Extract Class** or **Replace Primitive with Object** creating a value object. | Validation checks, units, and data semantics. |
| Function in external module computes a relation belonging to a domain value. | **Move Method** or move to a function in the owning module. | Identical results on edge cases. |
| A rule is duplicated in multiple places. | Extract **Policy** or use value object behavior, depending on ownership. | Do not merge rules with independent lifecycles. |
| Function takes many values to coordinate multiple systems. | Can **Extract Function**, **Extract Class**, improve API. | I/O contracts, transactions, ordering, and error handling. |
| Must keep legacy HTTP/CSV contracts while changing domain model. | **Adapter/Mapper** and caller migration path. | Compatibility and serialization/deserialization. |

**Introduce Parameter Object** is often a first step helping callers use a named concept. Yet if the object is just a data bag and every other place still checks the same invariant on its own, the design has not solved the **behavior belonging to the data group** part.

**Move Method** requires checking dependency direction. Do not move email sending into DeliveryWindow just because emails use start/end; likewise, do not move UI formatting into domain entities just because a formatter reads multiple fields.

## 9. Step-by-Step Refactoring with a Safety Net

### Step 1 — List the Clump and Its Occurrences

Record signatures, data structures, and callers containing **startsAtMs/endsAtMs**. Classify which places merely pass data, which perform time calculations, and which enforce scheduling policies.

Listing helps visualize scope; you do not need to edit every file automatically just because two fields share names.

### Step 2 — Confirm a Unified Contract

Pick counter-examples:

- Does a slot from **10:00 to 11:00** include exactly 11:00?
- Do slots **10:00–11:00** and **11:00–12:00** conflict?
- Is a slot with equal start and end valid?
- Are instants stored as epoch timestamps or local wall-clock date-times without time zones?
- Do all callers actually apply the exact same contract?

If two contexts intentionally use two different conventions, give them separate names and policies; do not merge just to reduce line count.

### Step 3 — Protect Behavior with Tests

Add tests for **contains**, **overlaps**, valid durations, negative or non-integer inputs if inputs can contain them, and related API/DB contracts. For legacy code with unclear behavior, characterization tests document reality; verify against requirements so you do not cement a bug.

### Step 4 — Create a Named Data Type, Keep Temporary Compatibility

Create DeliveryWindow and its factory, applying it to one small flow. During transition, a wrapper for the legacy API can map two parameters into the new object:

~~~typescript
/** @deprecated Use isWithinWindow instead. */
function isWithinDeliverySlotLegacy(
  startsAtMs: number,
  endsAtMs: number,
  instantMs: number
): boolean {
  const window = DeliveryWindow.create(
    startsAtMs,
    endsAtMs
  );
  return window.contains(instantMs);
}

function isWithinWindow(
  window: DeliveryWindow,
  instantMs: number
): boolean {
  return window.contains(instantMs);
}
~~~

**Be cautious:** the wrapper above **does not preserve all legacy behavior** if invalid intervals or inclusive end instants were previously allowed. In the scenario being examined, fixing boundary behavior is a business-confirmed change, so it must be described and tested as a **bug fix / policy change**, not claimed as a pure refactoring.

If the task is purely a behavior-preserving refactoring, retain the legacy contract during transition, then fix behavior in a separate approved change. The wrapper snippet illustrates **how to bridge APIs**, not a claim that any conversion is automatically compatible.

### Step 5 — Move Behaviors That Truly Belong to the Data Group

Start with **duration**, **contains**, and **overlaps** because their inputs and outputs are easy to verify. Delete duplicated calculations once callers use the new behavior. Migrate flow by flow, run relevant tests, and check data crossing serialization boundaries.

If customer- or carrier-specific policies remain, leave them in their proper places. A small, cohesive value object is usually better than a class absorbing every schedule-related feature.

### Step 6 — Evaluate Against Likely Future Changes

Suppose the product adds a rule **empty slots cannot be booked** or changes duration logic. How many places need edits? Will maintainers locate the right spot via the name DeliveryWindow? Do other APIs still have to interpret start/end themselves? Are boundary tests more centralized and readable?

If refactoring only reduced parameter count while adding forwarding layers, increasing dependencies, and leaving multiple places checking the same invariant, revisit the design.

## 10. Test Matrix for DeliveryWindow

To keep the half-open contract clear, test **boundary values**. Small numbers work well in tests to avoid date-formatting noise.

| Scenario | Expected | What to Protect |
| --- | --- | --- |
| Create [100, 200) | Succeeds | Positive-length interval. |
| Create [100, 100) | Rejected | No empty intervals allowed per example. |
| Create [200, 100) | Rejected | Start cannot exceed end. |
| Create with NaN or non-integer | Rejected | Reject invalid numeric inputs. |
| contains(100) in [100, 200) | true | Start instant is inclusive. |
| contains(199) in [100, 200) | true | Instant just before end is inside. |
| contains(200) in [100, 200) | false | End instant is exclusive. |
| overlaps([100,200), [200,300)) | false | Adjacent touching intervals do not overlap. |
| overlaps([100,200), [199,300)) | true | Positive overlap region. |
| overlaps([100,300), [150,200)) | true | Containing and contained intervals overlap. |

Jest/Vitest-style test example:

~~~typescript
describe("DeliveryWindow", () => {
  it("uses half-open boundaries", () => {
    const window = DeliveryWindow.create(100, 200);

    expect(window.contains(100)).toBe(true);
    expect(window.contains(199)).toBe(true);
    expect(window.contains(200)).toBe(false);
    expect(window.durationMs()).toBe(100);
  });

  it("treats adjacent windows as non-overlapping", () => {
    const first = DeliveryWindow.create(100, 200);
    const next = DeliveryWindow.create(200, 300);

    expect(first.overlaps(next)).toBe(false);
    expect(next.overlaps(first)).toBe(false);
  });

  it("rejects invalid bounds", () => {
    expect(() => DeliveryWindow.create(100, 100)).toThrow();
    expect(() => DeliveryWindow.create(200, 100)).toThrow();
    expect(() => DeliveryWindow.create(NaN, 200)).toThrow();
  });
});
~~~

This example focuses on calculations and invariants; the test environment assumes **describe**, **it**, and **expect**. In a real application, you also need tests for **parsing from requests/JSON**, persistence contracts, display time zone handling, and concurrency of slot booking if required by the system.

### 10.1. Test Properties, Not Just Individual Methods

Several **properties** help catch bugs:

- **Symmetry:** A.overlaps(B) must equal B.overlaps(A).
- **Self-overlap:** a valid positive-length interval must overlap itself.
- **Adjacency:** if A ends exactly when B starts, they do not overlap under the half-open model.
- **Duration:** durationMs must be positive and equal endsAtMs - startsAtMs.

Property-based tests can generate many valid intervals to verify these, provided the specification matches: if the product picks a different boundary rule, the "adjacent intervals do not overlap" property no longer applies.

## 11. Evaluating Behavior Relocation with Evidence and Metrics

| Measure or Signal | What Can Be Seen Before Refactor? | What Is Expected After Refactor? | Limitation |
| --- | --- | --- | --- |
| **Signatures repeating a parameter group** | start/end appear across functions. | Places needing an interval take DeliveryWindow. | Boundary DTOs may still carry valid raw fields. |
| **Places implementing the same invariant** | Each module manually checks start < end. | Invariant centralized in factory or owning class. | Some places may add context-specific constraints. |
| **Places writing custom boundary comparisons** | UI, scheduler, and reports mix <= and <. | All use contains/overlaps under one unified contract. | Useful only if places truly share one policy. |
| **Independent testability** | Must construct requests/services to test time comparisons. | Test DeliveryWindow without HTTP/DB. | Integration tests are still needed for end-to-end flows. |
| **Edit sites per rule change** | One boundary change touches many independent files. | Shared change has a clear owner. | API or UI changes may still span layers. |
| **Cohesion and dependency direction** | Time logic mixed into UI, DB, and domain handlers. | Intrinsic logic centralized; adapters only map/format. | Do not move I/O operations into value objects. |

Fewer lines of code or more classes is not sufficient proof. The goal is **meaningful data groups protected in one place**, callers understanding the right contract, and safe changeability.

## 12. Common Mistakes When Addressing Data Clumps

### 12.1. Grouping Data into an Object While Leaving Rules Scattered

A **WindowArgs** object has two fields while every module still computes contains and overlaps on its own, changing only how parameters are passed. **Fix:** check which behaviors or invariants properly belong to the Window concept and move them to its owner.

### 12.2. Moving Every "Related" Behavior into One Class

A **DeliveryWindow** that computes overlaps, queries the database, sends emails, formats schedules, and decides customer eligibility becomes a **Large Class** and can develop Feature Envy in the opposite direction. **Fix:** move only behaviors intrinsic to the value; keep I/O and contextual policies with their own owners.

### 12.3. Mistakenly Merging Two Concepts with Matching Fields

**Promotion start/end** may use local calendar dates with an inclusive end day, while **delivery window start/end** uses instants and a half-open interval. Merging both into one Window type with identical methods causes business bugs. **Fix:** confirm units, boundary conventions, and change lifecycles; keep two domain types or distinct policies when needed.

### 12.4. Creating a Value Object While Letting Callers Bypass Validation

TypeScript **Readonly** or **private** does not validate JSON at runtime. If a parser casts raw data directly to DeliveryWindow or builds dummy objects, invariants are unprotected. **Fix:** use runtime factories/parsers, restrict direct construction paths, and test ingress validation.

### 12.5. Moving Behavior and Silently Altering Rules Simultaneously

Changing **<=** to **<** may fix a bug, yet it still alters boundary outcomes. **Fix:** separate descriptions of **structural refactoring** from **intentional behavior changes**, backed by tests and specification evidence.

### 12.6. Changing Serialization Without Checking Compatibility

The new object may need converters for persistence or DTO responses. Unplanned JSON schema changes can break legacy clients. **Fix:** keep conversion boundaries explicit, run contract tests, and define a migration path.

### 12.7. Too Many Tiny Types Making Code Hard to Follow

A tiny object with no invariants, behavior, or expressive benefit may just inflate file counts. **Fix:** weigh actual pain against benefits in naming, testing, and responsibility, and pick the right level of abstraction.

## 13. Self-Assessment Exercises

### Scenario A — Finding Behavior to Move

Several functions take **latitude** and **longitude**; a helper checks whether they lie within valid bounds, an adapter formats them into a map display string, and a service calls a routing API.

**Question:** Which behavior can belong to **GeoCoordinate**, and which belongs outside?

**Analysis guide:** Coordinate-range validation and calculations depending solely on coordinates are candidates for GeoCoordinate. Map-specific formatting or calling a routing API depends on display/integration and belongs in the respective adapter/service. Clarify coordinate reference system and units before defining distance calculations.

### Scenario B — Same Fields, Different Contracts

A system has **PromotionPeriod** for start and end local calendar dates, inclusive of the last day. **DeliveryWindow** uses instants and excludes the end instant.

**Question:** Should both be merged into a single **TimeRange** to avoid duplicate code?

**Analysis guide:** Insufficient basis. Boundary rules and time semantics differ. Even if a shared mathematical mechanism is extracted, the contract must be explicit; keeping two separate domain concepts avoids misleading consumers.

### Scenario C — Is the Data Clump Fixed Yet?

The team creates **AddressData** containing street, city, postalCode, and country. Afterward, five modules still validate postalCode with five different regexes for the same country.

**Question:** Did the refactoring solve the issue?

**Analysis guide:** It did not resolve scattered invariants if they truly share one rule. Confirm postal code policy, supported countries, and ingress points; place validation in a parser/factory or properly owned policy, avoiding stuffing country-specific quirks into one assumed regex.

### Scenario D — Is Move Method Appropriate?

A **renderDeliveryWindowLabel** function accepts DeliveryWindow and a locale, using a date-formatting library. A reviewer asks to move it into DeliveryWindow because it accesses both start and end.

**Analysis guide:** Not necessarily. The function belongs to presentation/localization, so a formatter or presenter can be the right home. Moving it into DeliveryWindow could couple the domain model to UI libraries or locales. Field access count alone does not decide ownership.

### Scenario E — Data Clumps Linked to Shotgun Surgery

Whenever the time-window convention changes, the team edits three checks in the API, scheduler, and reports. Once, an endpoint allowed booking a slot that the scheduler rejected at the exact end boundary.

**Analysis guide:** There is evidence that the same rule is duplicated and causing behavioral drift. Confirm the boundary contract, write edge-case tests, centralize the shared check at its owner, and let layers rely on the same decision or result while keeping each layer's integration responsibilities intact.

## 14. Short Decision Template for Code Review

A refactoring proposal should state clearly **why** behavior should move and **where** it moves:

> **Signal:** startsAtMs and endsAtMs are regularly passed together across scheduling operations.  
> **Confirmed problem:** three places independently compare timestamps, with some treating the end instant as inclusive and others not; this caused a bug accepting adjacent slots.  
> **Proposed owner:** DeliveryWindow protects the half-open interval and provides contains/overlaps/duration.  
> **Retained scope:** scheduler still owns booking, concurrency, and repository; presenter still formats times per locale.  
> **Safety net:** tests for empty intervals, reversed bounds, start/end boundaries, adjacent intervals, and API contract tests.  
> **Expected outcome:** one place expresses the interval convention; callers no longer re-implement comparisons.

If evidence shows the flows genuinely follow different policies, record the decision to **keep two separate concepts** rather than forcing reuse just to reduce line count.

## Conclusion

Data Clumps indicate that a data group may lack an explicit **name, invariant, or behavior owner**. When values always travel together and intrinsic checks are duplicated, consider placing them into a value object or module with clear responsibilities, then moving behaviors like **interval validation**, **duration calculation**, and **overlap checks** to the right place. Yet do not habitually move all logic that reads data into one class: context-specific policies, I/O, transactions, and presentation may have different owners. Refactoring decisions should rest on context, tests, change history, and verifiable maintenance benefits; the goal is a safer, easier-to-change design, not merely shrinking parameter lists on screen.
