# Evaluating Two Similar Code Fragments Before Deciding to Merge

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **syntactic similarity** from **business-semantic similarity**.
- Compare two code fragments by inputs, outputs, invariants, evaluation timing, owner, reasons to change, and caller contracts.
- Identify genuine duplication versus coincidental structural similarity.
- Use tests, Git history, callers, data, and specifications to verify hypotheses before creating a shared abstraction.
- Decide whether to merge, keep separate, partially share, or defer for further investigation.
- Choose the right owner for a policy, value object, or helper; avoid creating ownerless common utilities.
- Plan incremental caller migration, preserve compatibility, and remove legacy code after verification.
- Write review comments explaining evidence, trade-offs, and conditions that would reverse the decision.
- Evaluate the cost of duplication against the cost of coupling introduced by a shared abstraction.

## 1. Why Are Two Similar Code Fragments Not Necessarily the Same Rule?

During code review, we often see two methods with identical conditional structures, the same calculation, or the same few lines of logic. A quick reaction is to suggest extracting a helper or creating a `common` module to avoid copy-pasting.

That can be the right call if both code fragments represent the same concept, share invariants, and have the same reason to change. Yet two syntactically similar fragments can also belong to different bounded contexts, use different concepts, or evolve under two independent policies.

For example, both a token and a subscription have an expiration date field. A check for expiration may look identical to the other, yet:

- A token may expire at an exact UTC timestamp.
- A subscription may remain valid through the end of the day in the tenant's timezone.
- A token is checked on every authenticated request.
- A subscription is checked against a renewal or billing cycle schedule.
- A token may be revoked immediately; a subscription may have a grace period.
- The two concepts have different owners and different consequences of error.

Merging them into a shared function simply because both use the word `expiresAt` can hide critical differences.

**The decision to merge must be based on semantics and ownership, not on the number of identical lines.**

Conversely, if both fragments genuinely enforce the same contract, change for the same reason, and must always stay consistent, keeping two copies creates behavioral drift risk. In that case, merging reduces Shotgun Surgery and maintenance cost.

## 2. Four Forms of Similarity to Distinguish

| Form | Characteristics | Initial Decision Direction |
| --- | --- | --- |
| **Syntactic duplication** | Similar structure or lines of code | Investigate semantics first |
| **Algorithmic duplication** | Same calculation applied to different concepts | May share pure algorithm while keeping policies separate |
| **Business-rule duplication** | Same invariants, same conditions, and same meaning | Consider a shared owner/policy |
| **Framework/boilerplate duplication** | Same wiring, mapping, or adapter pattern | Use abstraction at the right layer if it reduces cost |

A piece of code can belong to multiple forms simultaneously. For instance, two adapters mapping HTTP responses to DTOs may share boilerplate without necessarily sharing domain policies.

### 2.1. Syntactic Similarity

Both fragments may have:

- An `if` condition.
- A loop.
- A trim/uppercase chain.
- A rate multiplication.
- A `try/catch` block.

This similarity only tells you about form. It does not prove shared invariants or ownership.

### 2.2. Algorithmic Similarity

Two modules can use the same pure algorithm on different data. For instance, both sort lists in ascending order. If the algorithm is genuinely general and has stable semantics, using a library or helper can make sense.

Do not confuse a generic algorithm with a business policy. Date comparison functions may use the same comparison operator while differing in timezone and grace-period rules.

### 2.3. Business-Rule Duplication

This is the strongest candidate for merging. Both places answer the same business question, such as:

- Is an SKU valid under the exact same format?
- Is a coupon applied under the same policy version?
- Does a transaction satisfy the same invariants before commit?

You must prove both places truly need to change together. Coincidentally returning the same output on a few inputs is not enough.

### 2.4. Boilerplate Duplication

A framework may require multiple adapters to follow the same structure. Sharing a base class or helper can reduce repetition, yet you must inspect lifecycle, extension points, and dependency direction. An overly generic framework abstraction can force every adapter to carry unrelated behavior.

## 3. A Question Set for Comparing Two Code Fragments

Place both fragments side by side and answer each question. If an answer is not yet known, mark it `unknown` instead of guessing.

| Comparison Dimension | Question to Answer |
| --- | --- |
| Concept | Do both fragments handle the same domain concept or two different ones? |
| Input | Are the data types and meanings of every input the same? |
| Output | Do the results have the same meaning, unit, and contract? |
| Invariant | Which conditions must always hold in both places? |
| Boundary | Are thresholds, null, empty, timezone, rounding, and overflow identical? |
| Timing | When is the rule evaluated? Is there a snapshot/version? |
| Owner | Who decides and owns changes to the rule? |
| Reason to change | Do both fragments change for the same requirement? |
| Caller | Do consumers have different expectations for exceptions, side effects, or ordering? |
| Test | Can the exact same test suite apply to both without distorting semantics? |
| History | Have both fragments historically changed together or independently? |
| Future | Is the roadmap likely to make the two rules diverge? |
| Cost | Does maintaining two copies cost more than the coupling of a shared abstraction? |

Two fragments do not need identical variable names or structures to be the same policy. Nor should they be merged solely because they currently produce the same output. Meaning and invariants matter more than form.

## 4. Scenario 1: Two Expiration Checks That Look Alike with Different Semantics

A SaaS system has two concepts:

- **Session token:** the token has an exact expiration instant; requests are rejected when the current instant is at or after `expiresAt`.
- **Subscription:** the subscription has a calendar expiration date in the tenant's timezone; customers retain access through the end of that day and are considered expired only starting the next day.

The two code fragments can look nearly identical yet carry different contracts.

### 4.1. Token Check

~~~java
import java.time.Instant;

final class SessionTokenPolicy {
    boolean isExpired(Instant expiresAt, Instant now) {
        return !now.isBefore(expiresAt);
    }
}
~~~

Contract:

- `expiresAt` is an absolute instant.
- `now` is passed in so tests can pin time.
- At the exact instant `expiresAt`, the token is expired.
- The rule does not depend on the tenant's display timezone.

### 4.2. Subscription Check

~~~java
import java.time.LocalDate;

final class SubscriptionPolicy {
    boolean isExpired(LocalDate expiresOn, LocalDate tenantToday) {
        return expiresOn.isBefore(tenantToday);
    }
}
~~~

Contract:

- `expiresOn` is a business calendar date.
- `tenantToday` has already been resolved in the tenant's timezone.
- The subscription remains valid on `expiresOn` itself.
- Only on the following day is it considered expired.

### 4.3. Why Not Force Both into a Shared `isExpired` Function?

The method names match, yet the two functions use different time types and boundaries. Forcing them into a helper taking `Object` or arbitrarily converting both to timestamps requires callers to know extra details to select modes. The abstraction then hides semantics instead of clarifying them.

You can share a helper converting `Instant` to `LocalDate` for a `ZoneId` if many places need the same technical conversion. However, expiration policies for tokens and subscriptions should keep separate names, owners, and tests.

### 4.4. Evidence to Gather

- Token documentation/API contract.
- Billing/subscription rules for tenant timezones.
- Which callers check tokens and which check subscriptions.
- Tests at the exact `expiresAt` boundary.
- Tests on `expiresOn` and the next day.
- Grace period, suspension, or revocation rules if applicable.

### 4.5. Decision

<badge color="success">KEEP SEPARATE</badge>

Keep the two policies separate because their semantics and boundaries differ. If a technical time-conversion helper is genuinely shared, share that conversion at the appropriate layer.

## 5. Scenario 2: Two SKU Normalization Implementations with the Exact Same Contract

A catalog management system has two flows:

- Staff create products through an admin screen.
- The system imports catalog data from partner files.

Both must normalize SKUs under a confirmed shared contract:

1. Trim leading and trailing whitespace.
2. Convert ASCII letters to uppercase using `Locale.ROOT`.
3. Do not remove internal whitespace.
4. Do not strip hyphens.
5. Reject empty values after trimming.
6. The normalized SKU is the lookup key for finding products.

### 5.1. Duplicated Implementation

~~~java
import java.util.Locale;

final class ProductAdminService {
    String normalizeSku(String rawSku) {
        if (rawSku == null) {
            throw new IllegalArgumentException("sku is required");
        }

        String normalized = rawSku.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        return normalized;
    }
}

final class CatalogImportService {
    String normalizeSku(String rawSku) {
        if (rawSku == null) {
            throw new IllegalArgumentException("sku is required");
        }

        String normalized = rawSku.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        return normalized;
    }
}
~~~

Both implementations match in operations, boundaries, and error messages. Yet looking at code alone is still not enough to conclude they must merge. You must confirm the shared contract with the catalog owner.

### 5.2. Checking History and Tests

Suppose the team verifies:

- Catalog documentation defines a single SKU standard for all ingestion sources.
- Product admin and import both query the same repository lookup.
- Both test suites share the same expectations for `null`, empty, whitespace, and lowercase.
- A previous change had to update both implementations.
- No bounded context requires keeping raw partner-specific SKUs.

This evidence supports the genuine duplication hypothesis.

### 5.3. Extracting a Value Object with an Explicit Contract

~~~java
import java.util.Locale;
import java.util.Objects;

record Sku(String value) {
    Sku {
        Objects.requireNonNull(value, "sku");

        String normalized = value.trim().toUpperCase(Locale.ROOT);

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        value = normalized;
    }

    static Sku from(String rawSku) {
        return new Sku(rawSku);
    }
}
~~~

The services use the same value object:

~~~java
final class ProductAdminService {
    Product create(String rawSku) {
        Sku sku = Sku.from(rawSku);
        return repository.create(sku);
    }
}

final class CatalogImportService {
    Product importProduct(PartnerRow row) {
        Sku sku = Sku.from(row.sku());
        return repository.findOrCreate(sku);
    }
}
~~~

The example omits repository fields and other dependencies to focus on the policy. In production code, the two services may still have different orchestration; only the SKU contract is shared.

### 5.4. Shared Contract Tests

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SkuTest {
    @Test
    void trimsAndNormalizesAsciiCase() {
        assertEquals("AB-123", Sku.from("  ab-123  ").value());
    }

    @Test
    void keepsInternalHyphen() {
        assertEquals("AB-123", Sku.from("ab-123").value());
    }

    @Test
    void rejectsNull() {
        assertThrows(
            NullPointerException.class,
            () -> Sku.from(null)
        );
    }

    @Test
    void rejectsBlankAfterTrim() {
        assertThrows(
            IllegalArgumentException.class,
            () -> Sku.from("   ")
        );
    }
}
~~~

Note: this example uses a record constructor and `Objects.requireNonNull`, so `null` produces a `NullPointerException`, whereas the original code explicitly threw `IllegalArgumentException`. If the exception type is part of the contract callers rely on, the refactoring above changed behavior and the constructor must be updated to preserve the legacy exception. This is why you must compare exceptions too, not only success outputs.

An implementation preserving the original exception contract checks `null` first:

~~~java
record Sku(String value) {
    Sku {
        if (value == null) {
            throw new IllegalArgumentException("sku is required");
        }

        value = value.trim().toUpperCase(Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }
    }
}
~~~

### 5.5. Decision

<badge color="success">CONSIDER MERGING</badge>

Merge normalization into a value object because:

- There is a confirmed domain contract.
- Same owner and same reason to change.
- Same invariants and boundaries.
- Tests can be shared.
- No coupling is introduced between the two services.
- The abstraction has domain meaning, rather than merely `CommonUtils.normalize()`.

## 6. Scenario 3: Two Similar Formulas Where Only Part Is Shared

Suppose two modules both compute weight-based fees:

~~~java
long fee = weightGrams * ratePerGram;
~~~

One module computes outbound delivery fees; the other computes return shipping fees. Having the same formula does not guarantee the same policy.

They may differ in:

- Whether weight is per parcel or per item.
- Input unit: grams versus kilograms.
- Minimum/maximum caps.
- Remote-area surcharges.
- Carrier contracts.
- Who bears the fee and when it is recognized.
- Rounding and currency.
- Campaign-based free-shipping rules.

You can share pure arithmetic multiplication if both use the same units and rounding. Yet the policies deciding rates, surcharges, and payers may need to remain separate.

### 6.1. Share the Algorithm, Keep the Policies Separate

~~~java
final class WeightChargeMath {
    long multiplyExact(long weightGrams, long ratePerGram) {
        if (weightGrams < 0 || ratePerGram < 0) {
            throw new IllegalArgumentException("negative input");
        }
        return Math.multiplyExact(weightGrams, ratePerGram);
    }
}
~~~

Each policy still decides how weight and rate are obtained:

~~~java
final class OutboundShippingPolicy {
    long calculate(Parcel parcel, CarrierRate rate, WeightChargeMath math) {
        long base = math.multiplyExact(
            parcel.billableWeightGrams(),
            rate.ratePerGram()
        );
        return base + rate.remoteAreaSurcharge();
    }
}

final class ReturnShippingPolicy {
    long calculate(ReturnCase returnCase, ReturnRate rate, WeightChargeMath math) {
        long base = math.multiplyExact(
            returnCase.returnWeightGrams(),
            rate.ratePerGram()
        );
        return base + rate.pickupSurcharge();
    }
}
~~~

This example is only suitable if multiplication and units are truly shared. If each side has different overflow policies, rounding, or currencies, even the math helper must be designed around explicit contracts.

## 7. Balancing Duplication Against Coupling

Merging code reduces duplication but introduces a new dependency. Both costs must be weighed.

| Keep Separate | Merge |
| --- | --- |
| Can change independently | Policy changes apply consistently |
| Introduces no new dependency | Can reduce copy-pasting and Shotgun Surgery |
| Risk of the two copies drifting apart | Risk of one abstraction serving multiple semantics |
| Each module controls its own releases | Consumers can be affected simultaneously |
| Tests may be duplicated | Shared contract tests can be used |
| Rule edits require finding multiple places | Shared changes have one clear owner |
| Domain differences are easy to express | Differences may be hidden behind flags/parameters |

Neither option always wins. Decisions must rest on current semantic alignment and likelihood of future divergence.

### 7.1. Cost of Duplication

- Bug fixes must be applied in multiple places.
- Tests may fail to protect the same rule uniformly.
- One copy gets overlooked.
- New team members do not know which copy is authoritative.
- Reviews struggle to spot subtle discrepancies.
- One policy has multiple unclear owners.

### 7.2. Cost of Shared Abstractions

- Changes in one context can impact another context.
- Helpers accumulate too many flags or modes.
- Dependency direction gets inverted.
- A `common` module becomes a dumping ground.
- Consumers must upgrade versions together.
- One abstraction grows conditionals to serve differing semantics.
- Shared tests cannot clearly express each caller's contract.

### 7.3. When Duplication Can Be Cheaper Than Abstraction

Keeping two pieces separate can be reasonable when:

- They change for two independent requirements.
- They belong to two bounded contexts.
- They share syntax but differ in invariants.
- Maintenance cost of a copy is low and changes are rare.
- A shared abstraction would require multiple flags to distinguish behavior.
- Independent release cadence is an important requirement.
- There is insufficient evidence they must stay unified.

Duplication is not always a smell that must be eliminated. What to avoid is duplicated business decisions scattered across places that are prone to drift.

## 8. Choosing Where the Abstraction Belongs

Once you decide to merge, the next question is: where does the shared code live?

### 8.1. Domain Value Object

Appropriate when the abstraction represents a concept with its own invariants, such as `Sku`, `Money`, `EmailAddress`, or `Percentage`.

Advantages:

- The name expresses semantics.
- Invariants can be enforced at constructor/factory boundaries.
- Callers use meaningful types instead of ambiguous primitives.

Avoid turning value objects into places that hold I/O or policies outside that concept.

### 8.2. Domain Policy/Service

Appropriate when a rule needs multiple inputs or combines several concepts while still having one clear business owner.

For example, `CouponEligibilityPolicy` can take a coupon, customer segment, and evaluation date. You do not need to force logic onto an entity when the rule spans multiple aggregates.

### 8.3. Application Service

Appropriate for use-case orchestration. It coordinates repositories, gateways, and policies. Do not put a shared pure algorithm into an application service if the domain layer needs to use it without reverse dependencies.

### 8.4. Infrastructure/Shared Adapter

Appropriate for genuinely shared protocols, serialization, or framework behavior. Do not let infrastructure adapters hold domain rules.

### 8.5. Pure Utility

Can suit algorithms carrying no domain semantics, such as version comparison or checksum computation under a technical contract. Name it after its exact behavior and keep dependencies minimal.

Do not create `CommonUtils` merely because two code blocks look alike. Generic utility names obscure ownership and contracts.

## 9. A Decision Process for Merging

### Step 1 — Gather Both Implementations

- Identify files, classes, methods, and callers.
- Read all relevant branches, not just the clone fragment flagged by a tool.
- Record code versions and measurement scope.
- Identify generated code or framework boilerplate.

### Step 2 — Write Separate Contracts for Each Fragment

For each fragment, record:

- Inputs and units.
- Outputs and meanings.
- Boundary conditions.
- Exceptions/errors.
- Side effects.
- Evaluation timing and timezones.
- Owner.
- Consumers and compatibility requirements.

### Step 3 — Compare Semantics

Put both contracts side by side. Mark:

- Identical.
- Partially identical.
- Different.
- Unknown.

Do not draw conclusions from a single sample input.

### Step 4 — Inspect Change History

- Do both fragments often change in the same commits?
- When one fragment changes, must the other be updated too?
- Were changes driven by the same feature or merely a broad sweep/refactor?
- Have incidents occurred because one copy was missed?

History supports a hypothesis but does not prove semantics.

### Step 5 — Inspect Callers and Owners

- Who calls each fragment?
- Do callers have different expectations?
- Who decides the policy?
- Would merging create a dependency cycle?
- Would one context be forced to depend on another context's module?

### Step 6 — Look for Counter-Evidence

Ask what could cause the two fragments to evolve independently:

- Different timezones or clocks?
- Different currencies/rounding?
- Different policy versions?
- Different cutoff/evaluation times?
- Different security boundaries?
- Different retention or audit requirements?
- Different release cadences?

### Step 7 — Choose One of Four Directions

1. **Merge:** same semantics, owner, and contract.
2. **Keep separate:** semantics or reasons to change differ.
3. **Share partially:** shared algorithm/primitive with separate policies.
4. **Investigate further:** lacking evidence or unclear ownership.

### Step 8 — Run a Small Experiment

Before migrating all callers:

- Create a prototype policy/value object.
- Write contract tests.
- Migrate one caller.
- Run tests and check the dependency graph.
- Measure whether duplication dropped without introducing unreasonable coupling.

### Step 9 — Migrate Remaining Callers

Migrate in a safe order. Keep an adapter or compatibility layer if consumers need time to migrate.

### Step 10 — Delete the Old Copy

Delete only after searching for direct/indirect callers, reflection, DI registrations, scheduled jobs, and external consumers. Run relevant tests after deletion.

### Step 11 — Record the Decision

Briefly document:

- Why it was merged or kept separate.
- Which contract is the authoritative source.
- Owner of the abstraction.
- Differences intentionally preserved.
- Remaining risks and revisit triggers.

## 10. Quick Decision Table

| Evidence | Typically Appropriate Decision | Required Condition |
| --- | --- | --- |
| Same semantics, same invariants, same owner, same reason to change | Merge | Shared contract tests and clear dependency direction |
| Same algorithm but different inputs/domain semantics | Share algorithm | Compatible units, precision, and exception contracts |
| Same syntax but different boundaries/timezones | Keep separate | Clear policy naming and separate tests |
| Same output on a few samples, edge cases unknown | Investigate further | Expand fixtures and contracts |
| Two copies frequently drift after changes | Merge or establish shared owner | Identify authoritative version and migration |
| Shared abstraction needs booleans/modes to distinguish contexts | Keep separate or split policies | Avoid hard-to-understand generic helpers |
| One module should not depend on the other | Find an owner at the right layer | Avoid creating dependency cycles |
| Similarity comes from generated output | Usually do not merge generated source directly | Treat generator/template as the source of truth |
| Only one instance of overlap and unlikely to change | May keep separate | Note if there is significant risk |
| Unclear who owns the rule | Investigate first | Confirm owner before creating shared APIs |

## 11. Planning a Safe Merge

When evidence supports merging, you do not need to change everything in one giant commit.

### Phase A — Protect Behavior

- Write tests for each legacy implementation.
- Add boundary and error-path tests.
- Document known differences.
- Identify which tests reflect the shared contract and which belong to specific contracts.

### Phase B — Create the Abstraction

- Choose an accurate domain/technical name.
- Define inputs, outputs, and exceptions.
- Place the abstraction in a module with appropriate ownership.
- Avoid pulling in unnecessary dependencies.
- Write contract tests for shared invariants.

### Phase C — Migrate One Consumer

- Migrate one caller.
- Run unit/contract/integration tests.
- Compare outputs against the legacy implementation on fixtures.
- Verify side effects are not triggered twice.
- Observe runtime behavior if on a hot path.

### Phase D — Migrate Subsequent Consumers

- Migrate callers one by one.
- Verify context-specific semantics remain intact.
- If a genuine divergence surfaces, stop forcing unification and split the policy.
- Maintain compatibility for out-of-scope consumers if needed.

### Phase E — Remove Duplication

- Find legacy callers.
- Delete unused methods/registrations.
- Delete tests that only covered removed implementations while keeping contract tests.
- Update dependency graphs and owner documentation.

### Phase F — Re-Evaluate

- Has the number of copies of the same rule decreased?
- Do callers depend on the right owner?
- Are tests clearer?
- Did an abstraction with too many modes emerge?
- Does a policy change now require editing one place as expected?
- Can contexts still change independently where semantics differ?

## 12. Signs a Shared Abstraction Is Going Wrong

After merging, watch for these signals:

- A helper takes many boolean parameters like `isToken`, `isSubscription`, `useTenantZone`.
- One method contains many branches serving different contexts.
- Callers must convert data back and forth just to invoke the helper.
- A `common` module depends backwards on domain modules.
- A small change in one context forces unrelated consumers to update.
- Shared tests contain excessive fixtures and conditionals.
- The abstraction's name fails to describe a concrete concept.
- No owner is responsible for the contract.
- One context needs to stay on an old version but the abstraction forbids it.

When you see these signs, revisit the boundary. You may need to split policies, retain some duplication, or place the abstraction at a lower layer.

## 13. Using Tools Without Letting Tools Decide

### 13.1. Clone Detection

Clone detectors can find:

- Identical blocks.
- Blocks identical after variable renaming.
- Similar token sequences.
- Near-identical AST structures.

They help pinpoint places to inspect, yet cannot tell whether two blocks share semantics or ownership. Read both callers and contracts.

### 13.2. Git History

You can inspect whether two files frequently change together:

~~~bash
git log --since="90 days ago" --name-only --format="%h %s" -- path/to/module-a path/to/module-b
~~~

The command only provides raw history. Read representative commits to distinguish coordinated business changes from formatting, renames, or broad sweep refactors.

### 13.3. Test Coverage and Mutation

Coverage shows whether both fragments are executed; mutation testing shows whether some faulty changes are caught by tests. Neither metric proves two fragments share semantics.

### 13.4. Dependency Graph

Check whether the new abstraction introduces cycles or makes a module depend on contexts it should not know about. If a common module starts importing domain models from both contexts, the abstraction is likely misplaced.

## 14. Common Mistakes

1. **"Two similar blocks must be merged."** Similar syntax does not prove shared semantics.
2. **"Duplication is always bad."** A little duplication can be cheaper than bad coupling.
3. **"`CommonUtils` is the right home."** Ownerless utilities turn into uncontrolled dumping grounds.
4. **"Same output on one input means same rule."** You must check boundaries and invariants.
5. **"Same field name means same concept."** `expiresAt` can be an `Instant` or a tenant calendar date.
6. **"High Git co-change proves duplication."** Files may change together because of an API contract.
7. **"No shared Git history means not the same rule."** History may be too short or missing commits.
8. **"Creating an interface solves duplication."** An interface does not establish ownership on its own.
9. **"The more general the helper, the better."** Many flags can mask different semantics.
10. **"Sharing an algorithm equals sharing a policy."** Pure algorithms and business rules belong to different layers.
11. **"Migrating one caller and passing tests is enough."** Remaining callers and external consumers must be checked.
12. **"Deleting old code immediately after adding the abstraction."** Verify all callers and indirect paths first.
13. **"Shared tests can replace all specific tests."** Each context still has its own boundaries.
14. **"Shared abstractions never alter behavior."** Exceptions, rounding, timezones, and side effects can shift.
15. **"Duplicate code must be in the same file to merge."** Rules can be scattered across modules.
16. **"Framework similarity always requires a base class."** Composition or adapters can be clearer than inheritance.
17. **"Keeping things separate is accepting a smell."** Deliberate separation when semantics differ is a sound decision.
18. **"Once merged, ownership clarifies itself."** Ownership must be established and recorded explicitly.
19. **"One shared policy can serve all tenants with booleans."** You may need versioning or clearly named strategies.
20. **"High clone metrics mean high refactor priority."** Consider impact, likelihood, owner, and change frequency.
21. **"Historical data does not matter."** Snapshots and policy versions can alter semantics.
22. **"Unit tests alone are enough."** Contracts, persistence, transactions, or consumers may need integration tests.
23. **"Extracting a policy requires creating a new module."** A class in the existing module may suffice.
24. **"If we cannot agree, pick the generic solution."** When semantics are unclear, investigating further is usually safer.
25. **"Once reviewed, the decision is permanent."** Roadmap or domain shifts can warrant re-evaluation.

## 15. Applied Exercises

### Scenario A — Two Expiration Checks

`SessionToken` uses `Instant` and expires at the exact `expiresAt` timestamp. `Subscription` uses `LocalDate` and stays valid through the end of the day in the tenant's timezone.

Questions:

1. Do the two fragments share the same semantics?
2. Which boundary tests need to be compared?
3. Is there any technical part that can still be shared?
4. Why shouldn't you create a helper taking `Object`?
5. Write a review comment proposing to keep the policies separate.

### Scenario B — Two SKU Normalizations

`ProductAdmin` and `CatalogImport` both trim, uppercase with `Locale.ROOT`, and reject blank strings. The catalog owner confirms a single SKU standard.

Questions:

1. Which evidence confirms a shared contract?
2. Are there differences in exception types or messages?
3. Is a value object or utility more appropriate? Why?
4. Which tests should be shared?
5. How do you migrate both consumers incrementally?

### Scenario C — Two Shipping Fee Formulas

Outbound and Return both multiply weight by rate, yet have different surcharges and input units.

Questions:

1. Which part can be a shared pure algorithm?
2. Which policies must stay separate?
3. Which invariants around units and rounding must be confirmed?
4. Should you create `ShippingCommonService`?
5. Write a conditional decision with remaining risks.

### Scenario D — Clone Detector Reports 30 Code Pairs

A tool finds 30 clone pairs in a legacy module. Many pairs live in generated mappers and test fixtures.

Questions:

1. Which scope should be filtered out first?
2. Which clones need semantic inspection?
3. Which metric should not be used to draw conclusions?
4. How should representative samples be selected?
5. When should a debt item be filed?

### Scenario E — Shared Abstraction with Many Flags

A helper `isEligible()` takes `isToken`, `tenantZone`, `allowGracePeriod`, `strictBoundary`, and `mode`.

Questions:

1. What are those parameters representing?
2. How many distinct policies are merged here?
3. Which value objects, algorithms, or policies can be separated?
4. Are shared tests masking semantics?
5. When should you revert to two separate implementations?

### Scenario F — History Shows Co-Change

Two files often change in the same commit, yet one is the producer and the other is the consumer of a public event schema.

Questions:

1. Does co-change prove a duplicated rule?
2. What contract testing/versioning should exist?
3. Is a shared domain module needed?
4. Can the consumer release independently?
5. Write a conditional conclusion to keep separate or merge.

### Capstone Exercise — Merge Decision Dossier

Choose two hypothetical code fragments and complete:

| Field | Evidence to Record |
| --- | --- |
| Fragment A | File, class, method, callers |
| Fragment B | File, class, method, callers |
| Similarity | Syntactic, algorithmic, policy, or boilerplate |
| Input contract | Types, units, nullability, boundaries |
| Output contract | Meaning, format, exceptions |
| Invariant | Conditions that must hold |
| Timing/version | Evaluation timing and policy version |
| Owner | Who owns and decides changes |
| Change history | Representative changes |
| Test evidence | Boundary, negative, contract, integration |
| Counter-evidence | Differences arguing to keep separate |
| Coupling cost | Dependencies, releases, and consumer impact |
| Duplication cost | Risk of rule drift, edit sites, test maintenance |
| Decision | Merge, keep separate, share algorithm only, investigate |
| Destination | Value object, policy, application, adapter, or utility |
| Migration | Caller migration order and compatibility |
| Removal | Proof no legacy callers remain |
| Revisit trigger | Which domain/roadmap shift prompts re-evaluation |

Conclude with one of four choices:

- **MERGE:** identical semantics, invariants, owner, and reasons to change; appropriate contract tests exist.
- **KEEP SEPARATE:** semantics or reasons to change differ; document the differences explicitly.
- **SHARE PARTIALLY:** shared algorithm/boilerplate with separate policies and owners.
- **INVESTIGATE FURTHER:** insufficient evidence on contracts, callers, or ownership.

Write a short review comment following the structure: fact → impact → question/proposal → falsification condition. Another reviewer must be able to verify the evidence and understand why you chose that option.

## Key Takeaways

**Two similar code fragments should only be merged when they express the same semantics, invariants, owner, and reasons to change.** Compare inputs/outputs, boundaries, timing, exceptions, side effects, callers, tests, and history; look for both supporting evidence and counter-evidence. If only syntax matches, keep policies separate or share a pure algorithm under a shared contract. If it is genuinely the same rule, choose an abstraction with clear ownership, migrate callers incrementally, and delete old copies after verification. When evidence is insufficient, investigate further instead of building a generic helper that masks differences. **The goal is to reduce the cost of change without introducing harmful coupling or losing domain meaning.**
