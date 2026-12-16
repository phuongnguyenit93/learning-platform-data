# Verifying Variant Counts and Completeness of Combined Pairs

## Lesson Objectives

In the **Parallel Inheritance Hierarchies** chapter, a common design signal appears when adding a subclass to a first hierarchy almost always forces adding a matching subclass to a second hierarchy. Two inheritance trees may have the same subclass count, symmetrical names, and be paired by convention. If a branch is added on one side while forgotten on the other, the application can fail at runtime, pick the wrong behavior, or force edits across many factories and callers.

However, **equal subclass counts do not prove two hierarchies are complete or correct**. Two trees can have three subclasses on each side yet be paired wrongly. Conversely, unequal counts can be completely valid when one kind supports multiple capabilities, one capability is shared across multiple kinds, or certain combinations are disallowed by business rules.

The lesson **"Verifying Variant Counts and Completeness of Combined Pairs"** shows how to turn suspicion into a reviewable check: identify axes of variation, build the valid pair set, compare required pairs against implemented pairs, detect missing/extra pairs, and test every implementation selection path. This is a skill in the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module, where learners identify code smells such as Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery using context, tests, and metrics before selecting a refactoring.

After this lesson, you can:

- Recognize two hierarchies with a parallel relationship when a variant in one tree demands a matching variant in the other.
- Distinguish **one-to-one pairing** models from models with **multiple axes of variation** and valid combination sets.
- Count variants, theoretical pairs, and supported pairs without confusing them with the number of classes to create.
- Verify **coverage, uniqueness, missing pairs, invalid pairs, and wrong mappings**.
- Distinguish **business-disallowed combinations** from **omitted implementations**.
- Use discriminated unions, registries, factories, composition, or capabilities to reduce coupling between inheritance trees.
- Design contract tests, combination-matrix tests, runtime data tests, and new-variant tests.
- Make evidence-based refactoring decisions instead of auto-creating every combination or forcing two trees to have equal counts.

## 1. What Are Parallel Inheritance Hierarchies?

**Parallel Inheritance Hierarchies** occur when two class hierarchies share a tight correspondence: whenever you add a subclass to the first hierarchy, you must add a subclass to the second hierarchy to complete the same business variant.

For example, an online learning platform has:

- **Course** hierarchy: `RecordedCourse`, `LiveCourse`, `MentoredCourse`.
- **AccessRule** hierarchy: `RecordedAccessRule`, `LiveAccessRule`, `MentoredAccessRule`.

Each course type needs an appropriate access rule. If factories must manually pair the two types, adding `CohortCourse` can force the team to add `CohortAccessRule`, update factories, update registrations, and update tests.

Such a relationship is not wrong by default. Two hierarchies can reflect **two genuinely independent responsibilities**. The smell arises when they are forced to change together solely to uphold an implicit mapping, or when callers must know too much about both structures.

### Initial Signals

- Subclass counts in two trees usually grow together.
- Class names pair by convention: `PdfInvoice` and `InvoicePdfRenderer`, `LiveCourse` and `LiveAccessRule`.
- Factories have multiple branches picking a class in tree A and then the matching class in tree B.
- Adding a variant usually edits at least two hierarchy files plus multiple registrations.
- Name-matched class pairs exist without checks verifying they are actually compatible.
- Callers manually pair two objects by convention or chains of `if/switch`.
- A missing pair is discovered only when a user hits that exact execution path.

**The key signal is change and mapping coupling**, not merely two trees having similar subclass counts.

## 2. Distinguishing Three Counting Problems

When looking at two hierarchies, first determine which model they follow.

| Model | Relationship between sides | Question to verify |
| --- | --- | --- |
| **One-to-one** | Every variant A has one exact partner B | Does every A have one exact B and is the mapping right? |
| **One-to-many / many-to-one** | One A can use multiple Bs, or multiple As share one B | Which pairs are permitted, and are any capabilities missing? |
| **Multi-dimensional** | Independent axes like document kind × format × channel | What is the valid combination set and is each handled? |

A single counting formula cannot fit all three models.

### One-to-One Example

Each course type has one exact default policy:

- `RECORDED` ↔ `RecordedAccessRule`
- `LIVE` ↔ `LiveAccessRule`
- `MENTORED` ↔ `MentoredAccessRule`

With three course types, the contract requires three exact corresponding policies.

### Multi-Dimensional Example

A report can be exported in formats:

- Report kind: `INVOICE`, `ATTENDANCE`, `CERTIFICATE`.
- Format: `PDF`, `CSV`, `HTML`.

Theoretically there are `3 × 3 = 9` pairs. Yet the product may support only six pairs; the remaining three must be explicitly marked unsupported. There is no need to create nine classes just to fill the Cartesian product.

## 3. Checking One-to-One Models: Equal Counts Are Not Enough

Suppose:

```text
Course variants:
  RECORDED
  LIVE
  MENTORED

AccessRule variants:
  RECORDED
  LIVE
  MENTORED
```

We have:

\[
|CourseKinds| = 3,\qquad |AccessRuleKinds| = 3
\]

That only proves **both sets have the same cardinality**. It does not prove the mapping is right.

Example of a broken mapping:

| Course kind | Selected policy | Correct per contract? |
| --- | --- | --- |
| RECORDED | `RecordedAccessRule` | Yes |
| LIVE | `MentoredAccessRule` | No |
| MENTORED | `LiveAccessRule` | No |

Both trees still have three variants. If tests only check class counts or class names, the mispairing can go undetected.

### Completeness Conditions for a One-to-One Mapping

Let:

- `A` be the variant set in the first hierarchy.
- `B` be the variant set in the second hierarchy.
- `f: A → B` be the partner-selection rule.

If the contract requires **each A to have exactly one B**:

1. **Total:** every element in A has a mapping.
2. **Single-valued:** one A is not paired with two Bs when only one is allowed.
3. **Correct:** mapping points to the right B per business semantics.
4. **Unique partner:** when a one-to-one contract applies, two distinct As do not accidentally share one B.
5. **No orphan:** if every B must have a matching A, no B is stranded unused.

For finite sets, `|A| = |B|` is necessary for a bijection, yet **insufficient** to prove the right bijection. Both the mapping and each pair's semantics must be checked.

## 4. Running Example: Course and AccessRule

We use illustrative rules:

- Recorded courses open before their access expiration time.
- Live courses open within a defined time window.
- Mentored courses require approval.
- All kinds require confirmed enrollment.
- Each course kind has one exact default policy in the current model.

This is a teaching example on checking pairs. Real access policies must be confirmed against domain rules, user permissions, and authoritative data sources.

### 4.1. Two Variant Sets

```ts
type CourseKind = "RECORDED" | "LIVE" | "MENTORED";

type AccessRuleKind = "RECORDED" | "LIVE" | "MENTORED";

type CourseSpec =
  | Readonly<{
      kind: "RECORDED";
      courseId: string;
      expiresAtUtcMs: number;
    }>
  | Readonly<{
      kind: "LIVE";
      courseId: string;
      startsAtUtcMs: number;
      endsAtUtcMs: number;
    }>
  | Readonly<{
      kind: "MENTORED";
      courseId: string;
      mentorApproved: boolean;
    }>;
```

Both use the same discriminator names for easy cross-reference, yet identical names **are not proof of a correct mapping**. A contract must confirm `RECORDED` actually uses `RecordedAccessRule`.

### 4.2. Policy Contract

```ts
type AccessContext = Readonly<{
  enrollmentConfirmed: boolean;
  nowUtcMs: number;
}>;

type AccessDecision =
  | Readonly<{ allowed: true }>
  | Readonly<{
      allowed: false;
      reason:
        | "NOT_ENROLLED"
        | "EXPIRED"
        | "NOT_STARTED"
        | "ENDED"
        | "MENTOR_APPROVAL_REQUIRED";
    }>;

interface CourseAccessRule {
  readonly kind: AccessRuleKind;
  decide(
    course: CourseSpec,
    context: AccessContext
  ): AccessDecision;
}
```

This interface only illustrates a shared contract. In a real implementation, each policy should receive the narrow data type of its variant, or be built from validated data, avoiding arbitrary casts in every implementation.

### 4.3. Expected Mapping

| Course kind | AccessRule kind | Rule |
| --- | --- | --- |
| RECORDED | RECORDED | Check access expiry |
| LIVE | LIVE | Check time window |
| MENTORED | MENTORED | Check mentor approval |

This is the **contract table**. From this table, you can generate tests or review factories. If `COHORT` is added, the table must be updated by business decision before editing code.

## 5. Counting Variants and Combined Pairs

For a one-to-one model:

\[
N_A = |A|,\qquad N_B = |B|
\]

Expected pairs if every A needs exactly one B:

\[
N_{expected} = |A|
\]

If the system has registered `N_implemented` pairs, missing pairs are:

\[
N_{missing} = N_{expected} - N_{implemented}
\]

This counting formula is meaningful only when **each pair is unique and verified correct**. If one variant is registered twice, total registrations can equal the variant count while another pair is still missing.

### Example of Wrong Counting Despite Equal Totals

| Course | Policy registration |
| --- | --- |
| RECORDED | Recorded |
| LIVE | Live |
| LIVE | Mentored |

There are three registrations, three course kinds, and three policy kinds, yet:

- `MENTORED` has no policy.
- `LIVE` is registered twice.
- The `Mentored` policy is attached to the wrong kind.

**Check the set of unique keys and per-key mappings**, not merely total row counts.

### Metrics to Keep Separate

- `variant_count_A`: unique kinds in hierarchy A.
- `variant_count_B`: unique kinds in hierarchy B.
- `expected_pair_count`: valid pairs per contract.
- `registered_pair_count`: declared pairs.
- `missing_pair_count`: required pairs not yet declared.
- `unexpected_pair_count`: declared pairs outside the contract.
- `duplicate_registration_count`: duplicate keys/pairs registered.
- `invalid_pair_count`: present pairs that are behaviorally incompatible.

Do not lump everything into one "coverage %" and ignore root causes.

## 6. Distinguishing One-to-One Models from Cartesian Products

With two independent axes A and B, the total **structurally formable** pairs are:

\[
N_{cartesian} = |A| \times |B|
\]

Yet the **business-supported** pairs are:

\[
N_{supported} = |R|
\]

where:

\[
R \subseteq A \times B
\]

Set `R` is the confirmed relation of valid pairs. Typically:

\[
|R| \leq |A| \times |B|
\]

Never assume every theoretical pair requires an implementation.

### Report Kind × Format Example

- Report kind: `INVOICE`, `ATTENDANCE`, `CERTIFICATE`.
- Format: `PDF`, `CSV`, `HTML`.

The Cartesian product has nine pairs:

```text
INVOICE      × PDF
INVOICE      × CSV
INVOICE      × HTML
ATTENDANCE   × PDF
ATTENDANCE   × CSV
ATTENDANCE   × HTML
CERTIFICATE  × PDF
CERTIFICATE  × CSV
CERTIFICATE  × HTML
```

Suppose the contract supports:

```text
INVOICE:      PDF, HTML
ATTENDANCE:   PDF, CSV
CERTIFICATE:  PDF, HTML
```

Then:

\[
|A|=3,\quad |B|=3,\quad |A \times B|=9,\quad |R|=6
\]

The remaining three pairs are **contractually unsupported**, not three forgotten implementations:

- `INVOICE × CSV`
- `ATTENDANCE × HTML`
- `CERTIFICATE × CSV`

If code lacks a clear way to represent unsupported pairs, callers might accidentally fall back wrongly.

## 7. Matrices as a Visual Verification Tool

Use a matrix to cross-check every pair:

| Report kind \\ Format | PDF | CSV | HTML |
| --- | --- | --- | --- |
| INVOICE | Supported | Unsupported | Supported |
| ATTENDANCE | Supported | Supported | Unsupported |
| CERTIFICATE | Supported | Unsupported | Supported |

The matrix helps reviewers see:

- Which pairs are supported.
- Which pairs are intentionally forbidden.
- Which pairs remain undecided.
- Whether a format is supported too broadly compared to policy.
- Whether a report kind was missed in an adapter.

**Do not use colors in place of contracts.** Code, tests, and docs must distinguish `SUPPORTED`, `UNSUPPORTED`, and `NOT_YET_DECIDED` with meaningful states. `NOT_YET_DECIDED` is a gap to resolve before shipping the related feature.

## 8. Three States of a Pair: Supported, Unsupported, Undecided

A pair absent from a registry can mean three different things:

1. **UNSUPPORTED:** product confirms this combination is invalid.
2. **NOT_IMPLEMENTED:** valid combination, yet implementation is not built yet.
3. **NOT_DECIDED:** no business decision yet; must not be assumed supported or unsupported.

Do not use a single shared `default` for all three.

| State | Ship to production? | How to handle |
| --- | --- | --- |
| SUPPORTED | Yes, if tests and other criteria pass | Pick the concrete implementation |
| UNSUPPORTED | System can ship, yet reject the exact pair | Return clear error/capability |
| NOT_IMPLEMENTED | Do not allow through a success path | Report missing implementation and block feature release |
| NOT_DECIDED | Insufficient basis for behavior | Request contract confirmation |

A fallback like "if no PDF renderer is found, use the HTML renderer" can produce **wrong content or wrong format** without throwing. For invalid pairs, failing explicitly is usually safer than guessing via fallback.

## 9. Checking Completeness via Pair Sets

Let:

- `R_expected`: pair set permitted by contract.
- `R_implemented`: pair set currently provided by registry/factory.

Then:

\[
Missing = R_{expected} \setminus R_{implemented}
\]

\[
Unexpected = R_{implemented} \setminus R_{expected}
\]

And:

\[
Complete \iff Missing = \varnothing
\]

If the system requires **no extra registrations**, the completeness condition is:

\[
R_{expected} = R_{implemented}
\]

If the registry can hold shared implementations, check by **support relation** rather than requiring each pair to have its own class.

### Example

```ts
type ReportKind = "INVOICE" | "ATTENDANCE" | "CERTIFICATE";
type ExportFormat = "PDF" | "CSV" | "HTML";

type PairKey = `${ReportKind}:${ExportFormat}`;

const expectedPairs: readonly PairKey[] = [
  "INVOICE:PDF",
  "INVOICE:HTML",
  "ATTENDANCE:PDF",
  "ATTENDANCE:CSV",
  "CERTIFICATE:PDF",
  "CERTIFICATE:HTML"
];

const implementedPairs: readonly PairKey[] = [
  "INVOICE:PDF",
  "INVOICE:HTML",
  "ATTENDANCE:PDF",
  "CERTIFICATE:PDF",
  "CERTIFICATE:HTML"
];

const missingPairs = expectedPairs.filter(
  pair => !implementedPairs.includes(pair)
);

// missingPairs = ["ATTENDANCE:CSV"]
```

The example shows how just one missing pair can break functionality on a narrow execution path. Total registration count alone cannot reveal which pair is missing.

## 10. Checking Unexpected and Mismatched Pairs

Unexpected pairs must also be reviewed:

```ts
const unexpectedPairs = implementedPairs.filter(
  pair => !expectedPairs.includes(pair)
);
```

If `INVOICE:CSV` is registered while the contract says unsupported, outcomes can include:

- A feature exposed beyond product intent.
- Callers receiving files with unreviewed structure.
- Sensitive data exported via a format lacking policy review.
- Test fixtures and documentation diverging from implementation.

A pair that **is registered yet has the wrong type** is even more dangerous than a missing pair: the system returns seemingly valid output using the wrong behavior.

For example, `ATTENDANCE:PDF` wired to `InvoicePdfExporter`. Checking "key `ATTENDANCE:PDF` exists" is insufficient; contract tests must confirm output reflects attendance data, not invoices.

## 11. One-to-One: Checking Mapping Completeness and Uniqueness

For a one-to-one relation between `CourseKind` and `AccessRuleKind`, you can declare an explicit mapping:

```ts
const accessRuleForCourse = {
  RECORDED: "RECORDED",
  LIVE: "LIVE",
  MENTORED: "MENTORED"
} as const satisfies Record<CourseKind, AccessRuleKind>;
```

This lets the compiler check **every CourseKind has a mapped value**. Yet it does not guarantee:

- Mapped values match business meaning.
- Values on the right-hand side are unique.
- Corresponding implementations are registered.
- Runtime data does not contain an unknown kind.
- Policies enforce the right contract.

Uniqueness can be checked when the contract requires a bijection:

```ts
function assertOneToOneMapping(
  mapping: Readonly<Record<CourseKind, AccessRuleKind>>
): void {
  const values = Object.values(mapping);
  const uniqueValues = new Set(values);

  if (uniqueValues.size !== values.length) {
    throw new Error("DUPLICATE_ACCESS_RULE_MAPPING");
  }
}
```

This checks **value uniqueness only**, not correctness. A mapping `RECORDED → LIVE` can still be unique yet wrong. Thus an expected mapping table and per-variant tests are needed.

## 12. Registries Can Check Completeness Better Than Scattered `if/else` Pairs

A scattered factory:

```ts
function createRule(course: CourseSpec): CourseAccessRule {
  if (course.kind === "RECORDED") {
    return new RecordedAccessRule();
  }

  // ... many branches and fallbacks ...
  throw new Error("UNKNOWN_COURSE");
}
```

If another factory selects serializers, notifiers, and validators, each site can forget a new kind. A clearly keyed registry keeps the entire mapping visible in one place.

```ts
interface AccessRuleFactory {
  create(course: CourseSpec): CourseAccessRule;
}

const accessRuleFactories: Record<
  CourseKind,
  AccessRuleFactory
> = {
  RECORDED: {
    create: course => {
      if (course.kind !== "RECORDED") {
        throw new Error("COURSE_KIND_MISMATCH");
      }
      return new RecordedAccessRule(course.expiresAtUtcMs);
    }
  },
  LIVE: {
    create: course => {
      if (course.kind !== "LIVE") {
        throw new Error("COURSE_KIND_MISMATCH");
      }
      return new LiveAccessRule(
        course.startsAtUtcMs,
        course.endsAtUtcMs
      );
    }
  },
  MENTORED: {
    create: course => {
      if (course.kind !== "MENTORED") {
        throw new Error("COURSE_KIND_MISMATCH");
      }
      return new MentoredAccessRule(course.mentorApproved);
    }
  }
};

function createAccessRule(
  course: CourseSpec
): CourseAccessRule {
  return accessRuleFactories[course.kind].create(course);
}
```

`RecordedAccessRule`, `LiveAccessRule`, and `MentoredAccessRule` are assumed implementations adhering to `CourseAccessRule`. The example focuses on the registry and variant checks; real classes must be implemented and tested in the system.

### Why Are Registries Useful?

- Keys by variant kind are centralized.
- Adding `COHORT` causes a missing key that TypeScript can flag.
- Avoids repeating an `if/else` chain at every caller.
- Tests can iterate over every `CourseKind`.
- Wrong-kind mappings can be guarded at runtime.

### Registries Are Not Always Better

With just two stable kinds and a tiny factory, an exhaustive `switch` can be easier to read. Dynamic registries with plugin loading, reflection, or complex config can introduce registration bugs. **Use the simplest mechanism that still enables checking completeness.**

## 13. Avoid Silent Fallbacks When a Pair Is Missing

Do not write:

```ts
function createAccessRule(course: CourseSpec): CourseAccessRule {
  return accessRuleFactories[course.kind]
    ?.create(course) ?? new RecordedAccessRule(0);
}
```

Falling back to a default policy can:

- Grant unauthorized access.
- Reject valid access due to applying the wrong expiry.
- Hide that `COHORT` is not implemented yet.
- Make tests pass only for already-known variants.
- Make logs and operations support struggle to identify the cause.

When a mapping is missing, report **unsupported kind or incomplete configuration** with a meaningful error. For access control, never default to a permissive policy.

```ts
function requireFactory(
  kind: CourseKind
): AccessRuleFactory {
  const factory = accessRuleFactories[kind];

  if (!factory) {
    throw new Error("ACCESS_RULE_NOT_REGISTERED");
  }

  return factory;
}
```

With TypeScript and a complete `Record`, missing keys may already be blocked at build time. Runtime guards remain useful when registries are assembled from configs, plugins, or untyped external inputs.

## 14. Multi-Dimensional: A Matrix Does Not Mean an Exploding Hierarchy

For report kind × format, a naive implementation might create a class per pair:

- `InvoicePdfExporter`
- `InvoiceHtmlExporter`
- `AttendancePdfExporter`
- `AttendanceCsvExporter`
- `CertificatePdfExporter`
- `CertificateHtmlExporter`

If three report kinds and two formats are added later, pairs grow fast. Not every pair needs its own subclass.

You can separate two responsibilities:

- `Report` supplies per-kind data.
- `FormatRenderer` knows how to render compatible data to PDF, CSV, or HTML.
- A **compatibility registry** defines which pairs are valid and picks the renderer.
- An **adapter** converts report data into the model supported by the renderer.

### Composition Model Example

```ts
type Report = Readonly<{
  kind: ReportKind;
  rows: readonly Readonly<Record<string, string | number>>[];
}>;

interface FormatRenderer {
  readonly format: ExportFormat;
  render(report: Report): Uint8Array;
}

type ReportFormatSupport = Readonly<
  Record<ReportKind, readonly ExportFormat[]>
>;

const supportedFormats: ReportFormatSupport = {
  INVOICE: ["PDF", "HTML"],
  ATTENDANCE: ["PDF", "CSV"],
  CERTIFICATE: ["PDF", "HTML"]
};
```

`FormatRenderer` describes only format-rendering capability. The registry states **which report kind can use which formats**. Content/field validation per report kind is still needed before rendering; not every `Report` shares the same schema merely because they share a simplified type.

### Selecting Renderers and Checking Compatibility

```ts
function assertSupportedPair(
  kind: ReportKind,
  format: ExportFormat
): void {
  if (!supportedFormats[kind].includes(format)) {
    throw new Error("REPORT_FORMAT_NOT_SUPPORTED");
  }
}
```

This is a **contract check**, not a substitute for authorization, validation, or checking report data.

## 15. As Pairs Grow, Choose an Appropriate Testing Strategy

With `a` report kinds and `b` formats, theoretical combinations are `a × b`. Adding tenant plan, locale, and version grows combinations to:

\[
N = |ReportKind| \times |Format| \times |Plan| \times |Locale| \times |Version|
\]

Do not blindly write tests for every invalid combination. First determine the **domain of permitted combinations**.

### Testing Levels

| Level | Goal | When appropriate |
| --- | --- | --- |
| **Exhaustive supported-pair tests** | Test every valid pair | Small/medium pair count, or each pair is high-risk |
| **Unsupported-pair tests** | Confirm forbidden pairs fail properly | Needed to protect business/security boundaries |
| **Pairwise testing** | Cover all value pairs across dimensions in large spaces | Many independent axes, combinatorial explosion |
| **Boundary/value tests** | Check data boundaries within each pair | Time, money, size, versions |
| **Property-based tests** | Verify invariants across generated inputs | Clear general rules exist |
| **Integration/contract tests** | Verify real adapters, persistence, renderers | Need to verify dependency behavior |

**Pairwise testing does not prove every combination works.** If specific pairs involve billing, permissions, sensitive data, or special conditions, test those pairs directly. Pairwise is only a reduction technique for large spaces when interaction risks are well understood.

## 16. Contract Tests for All One-to-One Variants

A shared test suite should run across every policy:

```ts
type RuleFixture = Readonly<{
  kind: CourseKind;
  create: () => CourseAccessRule;
  course: CourseSpec;
}>;

const ruleFixtures: readonly RuleFixture[] = [
  {
    kind: "RECORDED",
    create: () => new RecordedAccessRule(2_000),
    course: {
      kind: "RECORDED",
      courseId: "C-R",
      expiresAtUtcMs: 2_000
    }
  },
  {
    kind: "LIVE",
    create: () => new LiveAccessRule(1_000, 2_000),
    course: {
      kind: "LIVE",
      courseId: "C-L",
      startsAtUtcMs: 1_000,
      endsAtUtcMs: 2_000
    }
  },
  {
    kind: "MENTORED",
    create: () => new MentoredAccessRule(true),
    course: {
      kind: "MENTORED",
      courseId: "C-M",
      mentorApproved: true
    }
  }
];
```

The policy classes are illustrative fixtures. In a real repository, each fixture must use real implementations and validated inputs.

```ts
for (const fixture of ruleFixtures) {
  test(`${fixture.kind} implements shared access contract`, () => {
    const rule = fixture.create();

    expect(rule.kind).toBe(fixture.kind);

    const denied = rule.decide(fixture.course, {
      enrollmentConfirmed: false,
      nowUtcMs: 1_500
    });

    expect(denied).toEqual({
      allowed: false,
      reason: "NOT_ENROLLED"
    });
  });
}
```

Shared tests only check a shared invariant. Dedicated tests per policy are still needed to protect **variant-specific rules** and edge cases. Never use a fixture checking only `kind` to conclude behavior is right.

## 17. Testing Completeness and Duplicate Registrations

A test can compare expected pairs against registered pairs:

```ts
const expectedCourseRulePairs = new Set([
  "RECORDED:RECORDED",
  "LIVE:LIVE",
  "MENTORED:MENTORED"
]);

const registeredCourseRulePairs = new Set(
  ruleFixtures.map(fixture => `${fixture.kind}:${fixture.create().kind}`)
);

test("every course kind has the right rule kind per contract", () => {
  expect(registeredCourseRulePairs).toEqual(
    expectedCourseRulePairs
  );
});
```

Because `Set` deduplicates automatically, to catch duplicate registrations you must check the **list before converting to a Set**:

```ts
function findDuplicates(values: readonly string[]): string[] {
  const seen = new Set<string>();
  const duplicates = new Set<string>();

  for (const value of values) {
    if (seen.has(value)) {
      duplicates.add(value);
    } else {
      seen.add(value);
    }
  }

  return [...duplicates];
}
```

In a plain object factory map, an object literal cannot keep two same-named keys after JS parsing—the later value overwrites the earlier one. If a registry is built from plugin arrays or config, **duplicate keys must be checked before building the Map/object** so duplicates are not lost silently.

## 18. Checking Runtime Data and Versioning

TypeScript checks at compile time, yet data can arrive from:

- Legacy databases.
- JSON APIs.
- Message queues.
- Plugins.
- Deployment configuration.
- Partner imports.

A new `kind` like `COHORT` may arrive **before a service updates its registry**. If cast:

```ts
const course = JSON.parse(payload) as CourseSpec;
```

TypeScript performs no runtime check. Invalid data can enter the factory and hit the wrong branch.

### How to Handle

- Validate schemas before constructing domain objects.
- Handle unknown discriminators with explicit errors.
- Do not default unknown kinds to `RECORDED` or legacy types.
- Establish payload/schema versioning policies.
- If rolling deployments are used, define how older service versions handle records of new kinds.
- Test old and new data during migrations.
- Log/emit classified metrics to detect missing registrations or unsupported kinds.

**A missing pair caused by version skew during deployment is a runtime risk**, not just a compiler error.

## 19. Do Not Use Class Names as the Sole Contract

A convention like:

```text
RecordedCourse ↔ RecordedAccessRule
LiveCourse     ↔ LiveAccessRule
MentoredCourse ↔ MentoredAccessRule
```

helps humans read, yet renaming classes or packages can break dynamic mappings if code relies on name strings.

Avoid string-assembling names:

```ts
const ruleName = course.constructor.name.replace("Course", "AccessRule");
```

This is brittle under minification, renaming, namespaces, plugins, or duplicate class names. Use **stable discriminators or type-checked registries**. Class names can then change during refactoring without altering domain kinds.

## 20. Parallel Hierarchies and Shotgun Surgery

If adding `COHORT` requires editing:

- `Course` hierarchy.
- `AccessRule` hierarchy.
- `CourseFactory`.
- `AccessRuleFactory`.
- `CourseRegistry`.
- API mapping.
- Notification policy.
- Corresponding tests.

then changing one variant ripples across many places. This can be a manifestation of **Shotgun Surgery**.

However, not every multi-file change is a smell. Adding a new kind may need updates to **schemas, serializers, policies, UI, and tests** because those boundaries are genuinely distinct. Distinguish:

- Places edited due to **real contracts**.
- Places edited solely due to **implicit mapping between two trees**.
- Places detectable automatically by compiler/registry/tests.
- Places needing simultaneous changes due to shared invariants.

The goal of refactoring is not cutting file count at all costs. The goal is **making variant relationships explicit and reducing omissions**.

## 21. When Should Two Parallel Hierarchies Be Kept?

Keeping them can be reasonable when:

- Two trees represent **two independent concepts** and each side has clear responsibilities.
- Pairing is part of the domain contract, not just a naming convention.
- Mappings are centralized and thoroughly checked.
- Adding a variant updates both sides because both genuinely need dedicated logic.
- Tests protect all supported pairs and critical forbidden pairs.
- The cost of new composition/registries would outweigh real benefits.

For instance, `Course` and `AccessRule` can be separate hierarchies if a course can be configured with an independent, versioned policy reusable per tenant. Two trees existing is not a problem by itself.

## 22. When to Replace with Composition?

Composition fits when two classes are paired merely to reuse or select one behavior without needing parallel inheritance.

For example, replacing:

```ts
class RecordedCourse extends CourseBase {}
class RecordedAccessRule extends AccessRuleBase {}
```

with:

```ts
type Course = Readonly<{
  kind: CourseKind;
  courseId: string;
  accessRule: CourseAccessRule;
}>;
```

or a use case accepting both components:

```ts
function decideCourseAccess(
  course: CourseSpec,
  rule: CourseAccessRule,
  context: AccessContext
): AccessDecision {
  if (rule.kind !== course.kind) {
    throw new Error("COURSE_RULE_MISMATCH");
  }

  return rule.decide(course, context);
}
```

This makes pairing **explicit at the composition boundary**. Still, if every caller pairs manually, mapping scatters again. Centralize creating combinations at a responsible factory/container and test thoroughly.

## 23. When to Use a Registry Instead of a Second Tree?

If the second hierarchy exists only to map a kind to a policy, you can use:

- One domain hierarchy for course kinds.
- One registry `CourseKind → AccessPolicyFactory`.
- Independent capability-based policies.
- Contract tests covering every kind.

This eliminates an inheritance layer used solely to mirror discriminators, yet is **not mandatory** if policies genuinely carry separate state/lifecycles or need plugin extensibility.

Do not replace a hierarchy with a massive config object if each policy has complex algorithms, dependencies, and lifecycles. **Choose structure by responsibilities and how things change**, not by line count.

## 24. Warning on Valid-Looking Pairs with Incompatible Behavior

A registry with all keys present can still be wrong:

```ts
const pairs = {
  "INVOICE:PDF": new AttendancePdfExporter(),
  "ATTENDANCE:CSV": new AttendanceCsvExporter()
};
```

`INVOICE:PDF` exists yet points to the wrong exporter. You must check **implementation behavior**, not just key presence.

Some ways:

- Contract tests per pair.
- Golden/snapshot tests for output formats where appropriate.
- Output schema validation.
- Sample data tests with values distinguishing between kinds.
- Permission and allowed-export-field tests.
- Checking key-to-class/handler mappings in the registry.

Snapshot tests do not replace semantic checks. A snapshot can be blindly updated to bless wrong output if reviewers do not understand the contract.

## 25. Evaluating Variant Counts Over Time

Current variant counts are a snapshot in time. Also examine **change trends**:

- How many new variants were added in recent releases?
- Did a new variant always drag along a subclass in the other tree?
- Do any variants share an implementation?
- Were any pairs deprecated or removed?
- Must older versions stay compatible?
- Did one hierarchy grow faster because the domain expanded in a different direction?

Do not enforce a ratio like "both trees must keep equal subclass counts across every release." Contracts can shift from one-to-one to one-to-many. When that happens, **data models and checks should be updated** instead of forcing the system back to old rules.

### Trend Example

| Version | Course kinds | Access policies | Relationship |
| --- | ---: | ---: | --- |
| V1 | 2 | 2 | One-to-one |
| V2 | 3 | 3 | One-to-one |
| V3 | 4 | 3 | One policy shared by two kinds |
| V4 | 4 | 5 | One kind has default and versioned policy |

Unequal counts in V3/V4 can be valid. Update the contract from "one-to-one" to the matching cardinality instead of treating unequal counts as an automatic bug.

## 26. Metrics and Evidence for Reviews

| Metric / signal | Question it helps answer | Limitation |
| --- | --- | --- |
| Unique variants per hierarchy | How many kinds does each tree currently have? | Does not prove mapping |
| Expected pair count | How many pairs does the domain require? | Requires a trustworthy contract |
| Missing pair count | Are supported combinations unimplemented? | Accurate only if expected set is complete |
| Unexpected pair count | Are out-of-policy combinations present? | May be feature flags/versions |
| Duplicate registrations | Does one key have multiple implementations? | Must check before Map overwrites |
| Callers with `instanceof`/switch | How much subtype detail do callers know? | May be valid dispatch |
| Factories edited when adding a variant | How far does mapping ripple? | Some boundaries must update intentionally |
| Runtime "unsupported pair" errors | Omitted pair or client sent invalid combo | Must separate invalid client input from missing code |
| Co-change between hierarchies | Are the two trees coupled on change? | Formatting/migration commits add noise |
| Tests per pair | Coverage of combination paths | Test count says nothing about assertion quality |
| % pairs with contract tests | Level of contract verification | Does not replace integration/security tests |
| Time to add a variant | Actual extension cost | Depends on business complexity |

**There is no universal numeric threshold** to conclude Parallel Inheritance Hierarchies. A small hierarchy pair with clear mappings and strong tests can be acceptable. A registry with 100% key coverage yet wrong mappings remains dangerous.

## 27. Step-by-Step Refactoring

1. **Name the two axes or hierarchies explicitly.** List variants by stable discriminators, not just class names.
2. **Determine cardinality.** Does each A have one exact B, many Bs, or no B?
3. **Establish the contract pair set.** List valid, unsupported, and undecided pairs.
4. **Audit current state.** Extract the pair list from current registries/factories/code.
5. **Compare sets.** Compute `missing`, `unexpected`, duplicates, and wrong mappings.
6. **Find callers.** Locate manual pairing or subtype branching sites.
7. **Write contract tests before changing structure.** Test both valid pairs and critical rejected pairs.
8. **Choose a solution.** Keep hierarchies, use composition, registries, capabilities, or mapping tables.
9. **Migrate factories before callers.** Provide one reliable assembly point so callers do not pair manually.
10. **Handle unknown kinds and versions.** Never use guessing fallbacks.
11. **Run tests and check persistence/API.** Especially legacy data, rolling deployments, and plugins.
12. **Evaluate after refactoring.** Does adding a variant still touch many places? Are missing pairs caught early? Did you introduce overly complex registries/abstractions?

### Pull Request Note Template

```text
Two axes/hierarchies:
  A: [...]
  B: [...]

Cardinality:
  [one-to-one / one-to-many / multi-axis]

Variant sets:
  A = [...]
  B = [...]

Expected pairs:
  [...]

Implemented pairs:
  [...]

Validation:
  missing = [...]
  unexpected = [...]
  duplicates = [...]
  behavior mismatches = [...]

Unsupported pairs:
  [explicitly documented]

Chosen design:
  [keep hierarchy / composition / registry / capability]

Tests:
  [all supported pairs / important unsupported pairs /
   runtime unknown kind / integration / version compatibility]

Evidence and limitations:
  [...]
```

## 28. Practice Exercise: Report Kinds and Export Formats

An online learning platform exports three report kinds:

- `INVOICE`: invoice report.
- `ATTENDANCE`: attendance report.
- `CERTIFICATE`: certificate report.

Three formats:

- `PDF`
- `CSV`
- `HTML`

Hypothetical product contract:

| Report | PDF | CSV | HTML |
| --- | --- | --- | --- |
| INVOICE | Supported | Unsupported | Supported |
| ATTENDANCE | Supported | Supported | Unsupported |
| CERTIFICATE | Supported | Unsupported | Supported |

Current registry code:

```ts
type ReportKind = "INVOICE" | "ATTENDANCE" | "CERTIFICATE";
type ExportFormat = "PDF" | "CSV" | "HTML";

const exporters = {
  "INVOICE:PDF": "InvoicePdfExporter",
  "INVOICE:HTML": "InvoiceHtmlExporter",
  "ATTENDANCE:PDF": "AttendancePdfExporter",
  "CERTIFICATE:PDF": "CertificatePdfExporter",
  "CERTIFICATE:HTML": "CertificateHtmlExporter"
} as const;
```

### Questions

1. Calculate variant counts per axis and the Cartesian product size.
2. Calculate the number of supported pairs per contract.
3. Which pair is currently missing from the registry?
4. Which pairs must be marked `UNSUPPORTED`, and why should you not fall back to PDF?
5. If `XML` is added, by how much does the theoretical space grow? Must every report support XML?
6. If `ATTENDANCE:PDF` is mistakenly registered with `InvoicePdfExporter`, will a key check catch it?
7. Write functions computing `missingPairs` and `unexpectedPairs` from expected/implemented sets.
8. Design a contract test confirming attendance PDF content actually reflects attendance.
9. If each report has its own policy on exportable data fields, where should that policy live?
10. If a report can export PDF under two schema versions, is that a new variant of format, report, or a separate version axis?
11. Give one valid reason to keep two parallel hierarchies and one reason to switch to composition.
12. Propose how to handle a client sending `CERTIFICATE:CSV` even though that pair is unsupported.

### Reference Hints

- There are **3 report kinds** and **3 formats**, so the Cartesian product has **9 pairs**.
- The contract supports **6 pairs**.
- The registry is currently missing `ATTENDANCE:CSV`.
- `INVOICE:CSV`, `ATTENDANCE:HTML`, and `CERTIFICATE:CSV` are **intentionally unsupported** per the table.
- Adding `XML` grows the theoretical space from `3 × 3 = 9` to `3 × 4 = 12`, adding **3 theoretical pairs**. Supported pairs increase only if the product decides to support them.
- Key `ATTENDANCE:PDF` can exist while pointing to the wrong class; behavior and output tests are needed.
- Never fall back `CERTIFICATE:CSV` to PDF because the client asked for a different format; return a clear unsupported error.
- Field-export permissions can belong to report policies/use cases; renderers should focus solely on formatting output if that is the chosen boundary.
- Schema version can be an independent axis with its own lifecycle/compatibility; do not multiply subclasses for every combination if registries/policies are clear.
- Design decisions must explain responsibilities, callers, and change costs, not just count classes.

## 29. Key Takeaways

**Verifying variant counts and completeness of combined pairs means checking a relation, not merely counting classes.**

For two hierarchies paired one-to-one, verify that **every variant has its exact partner, with no duplicates, no wrong mappings, and no out-of-contract orphans**. For multiple dimensions, compute the Cartesian product to understand the theoretical space, then define the set `R` of **genuinely supported pairs**. Unsupported pairs must be represented explicitly, while undecided or unimplemented pairs must never be masked by fallbacks.

Before concluding a Parallel Inheritance Hierarchies design is a smell, ask:

1. **Must both trees really grow in parallel for the same responsibility, or are they two independent concepts?**
2. **Has one-to-one, one-to-many, or multi-axis cardinality been confirmed?**
3. **Do the expected pair set and implemented pair set match?**
4. **Are there missing pairs, unexpected pairs, duplicate registrations, or wrong mappings?**
5. **Do tests check each pair's behavior and critical unsupported combinations?**
6. **Does a registry/composition reduce coupling without introducing overly complex abstractions or configuration?**

The destination is not making both trees always keep equal subclass counts or implementing every imaginable combination. The destination is **making relationships among variants explicit, verifiable, and controlled under change**, so a new kind never silently causes missing pairs, mispaired behavior, or unintended edit ripples.
