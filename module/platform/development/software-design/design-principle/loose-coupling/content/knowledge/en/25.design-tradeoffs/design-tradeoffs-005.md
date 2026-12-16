# Considering a Little Code Duplication to Avoid Inappropriate Shared Dependencies

## Objectives

Code reuse is often viewed as a way to reduce duplication and maintenance costs. However, sharing an inappropriate library, module, or abstraction can create coupling greater than the amount of code saved. Two components may look alike across a few lines today while differing in their reasons to change, business rules, release cadences, or ownership. When forced to share a single implementation, a change on one side can cause regressions or force the other side to upgrade as well.

In such cases, intentionally keeping a small amount of duplicated code can be the better choice. Each component retains the freedom to evolve independently, avoids version coupling, and avoids creating a shared abstraction solely due to superficial similarity.

What must be distinguished is **code duplication** vs. **duplication of business knowledge**. Two pieces of code with similar structure do not necessarily represent the same rule. Conversely, if the same critical rule is copied across many places, the copies can gradually drift apart as the rule changes. The goal is neither to maximize nor minimize duplicated lines, but to reduce total change cost and keep responsibility boundaries clear.

After this lesson, you will be able to:

- Distinguish syntactic duplication from duplication of rules or business knowledge.
- Identify shared dependencies that create coupling across versions, releases, and ownership.
- Evaluate when keeping a little duplicated code is a reasonable choice.
- Identify signs that two pieces of code genuinely share the same reason to change.
- Avoid creating shared abstractions too early or too broadly.
- Test independent implementations while still protecting behaviors that must match.
- Plan the extraction of a shared component once stability and shared need are proven.

## 1. Code Duplication Is Not Always Bad Coupling

Suppose two modules both need to normalize postal codes. Each module has a short function of a few lines. If the two modules serve two different markets, are owned by two different teams, and have distinct validation rules, merging them into a shared library can cause changes in market A to force upgrades in market B.

Conversely, if both modules must comply with the same legal standard owned by one team, share the same change schedule, and share the same data definition, sharing an implementation can reduce the risk of rule drift.

Similar form is not enough to decide. Consider:

- Do the two pieces of code serve the same purpose?
- Do they change for the same reason?
- Who owns the rule and decides when it changes?
- Can consumers upgrade together?
- Should a change for one consumer be allowed to affect another consumer?
- Is the cost of keeping two copies lower than the cost of coordinating through a shared component?

A small amount of code duplication can be reasonable when it keeps two parts independent. However, copying a critical business rule without an owner or verification creates a different kind of hidden coupling: the copies must always be edited in sync.

## 2. Distinguishing Syntactic Duplication and Knowledge Duplication

Two pieces of code can look identical while expressing different concepts.

For example:

~~~java
boolean isEligible(Customer customer) {
    return customer.age() >= 18;
}
~~~

One module uses this condition to allow account registration; another uses it to determine eligibility for a type of promotion. Having the same age check does not mean the two rules share the same semantics. The minimum age could change by product, region, or regulation.

Conversely, two syntactically different pieces of code can still contain the same rule:

~~~java
if (invoice.total().compareTo(limit) > 0) {
    reject();
}
~~~

~~~java
return invoice.total().isGreaterThan(limit)
    ? Decision.denied()
    : Decision.allowed();
~~~

If both represent a credit limit owned by the same policy, that can be knowledge duplication even though the code differs.

Ask: if the rule changes tomorrow, who decides the change and which components must comply? Answers about ownership and reasons to change matter more than comparing lines of code.

## 3. Shared Dependencies Can Create Multiple Types of Coupling

A shared library can introduce the following dependencies:

| Coupling type | Example | Impact |
|---|---|---|
| Source/API | Consumer calls library classes and methods | Changing signatures forces editing or rebuilding consumers |
| Version | Consumer must bump version to receive fixes | Upgrading one side can affect another |
| Release | Multiple applications must release on the same cadence | Reduces independent deployability |
| Semantic | Consumer relies on the meaning of a shared function | Changing semantics causes bugs even if the API is unchanged |
| Runtime | Shared component shares caches, threads, or registries | Failures can propagate through shared resources |
| Ownership | One team decides the roadmap for multiple consumers | Consumers must wait or coordinate changes |
| Configuration | Applications must agree on keys or defaults | Misconfiguration or environment drift |

A shared library can reduce line counts while increasing the number of teams needing coordination, consumers needing testing, and versions to maintain.

For example, a shared library holds shipping fee rules for both a marketplace and an internal delivery service. Initially both use a distance-and-weight formula. Later the marketplace adds promotional zone fees, while the internal service prices by enterprise contracts. If the library tries to serve both via numerous flags, conditionals, and callbacks, it becomes a complex coordination bottleneck.

## 4. Example: Two Modules Sharing a Few Lines with Different Reasons to Change

Suppose Billing and Fulfillment both need to round monetary amounts to two decimal places.

Billing must follow accounting rules and round per invoice line item. Fulfillment only needs to estimate shipping costs for display to warehouse staff. A shared library named `MoneyUtils` might make both teams use the same method, yet their precision requirements differ.

If Accounting changes its rounding method to meet regulations, Fulfillment may not need to change. If Fulfillment needs to round by currency unit or regional display config, Billing should not be affected.

You can keep two separate functions with clear names and semantics:

~~~java
// Billing module: accounting rule
Money calculateInvoiceLineAmount(
    UnitPrice price,
    Quantity quantity
) {
    return price.multiply(quantity).roundForAccounting();
}
~~~

~~~java
// Fulfillment module: display estimate
Money estimateShippingDisplayAmount(
    RawShippingCost cost
) {
    return cost.roundForDisplay();
}
~~~

Both functions can share the `Money` type or a small primitive, without necessarily sharing the entire rounding rule. Intentional duplication helps each module reflect its own context.

If both later genuinely need to follow the same monetary standard, that stable rule can be extracted. Extraction should be based on a decision about semantics and ownership, not merely because two functions share a name.

## 5. When Should You Keep Controlled Code Duplication?

Keeping a small piece of code separate can be suitable when:

- The code pieces belong to two different bounded contexts.
- They have different reasons to change or different owners.
- A shared component would pull in heavy dependencies or unnecessary frameworks.
- Consumers have different release schedules and upgrade capabilities.
- A shared API would require many options to satisfy different semantics.
- The cost of maintaining a few separate lines is low and easy to test.
- The domain is not yet understood well enough to name a stable abstraction.
- A shared component would force one module to depend on internal details of another.

For example, two adapters might both parse a date string into a date type. If one adapter handles data from a legacy partner with a custom format and the other handles a standard public API format, keep the mapping at each boundary. A shared utility could accidentally erase necessary distinctions.

The important condition is that duplication must be small, intentional, and controlled. Document why the two pieces look similar today without being shared yet, and have tests protecting each module's distinct behavior.

## 6. When Should You Extract a Shared Component?

Sharing code can be appropriate when there is evidence that consumers genuinely depend on the same stable rule.

Positive signs:

- Consumers share the same semantics, not just the same structure.
- The rule has a clear single owner.
- Consumers want to change together when the rule changes.
- The API is small, stable, and does not need many flags to differentiate behavior.
- The shared component does not pull in unnecessary dependencies or runtime lifecycles.
- It can be versioned and released under a policy consumers accept.
- Contract tests or shared test suites verify behavior.
- Sharing significantly reduces the risk of copies drifting apart.

For example, a national identifier normalization standard defined by a single organization and used by multiple modules on the same version can be a good candidate for a shared library. However, if each country or bounded context has different rules, separate policies or adapters are needed.

Do not extract an abstraction simply because two pieces of code look similar today. Observe how they change over time and identify what is genuinely stable in common.

## 7. Avoid Premature Shared Abstractions

Premature abstraction often appears when a designer sees the first two cases looking alike and predicts they will remain alike.

For example:

~~~java
interface GenericValidator<T> {
    ValidationResult validate(T value, ValidationMode mode);
}
~~~

Initially two modules share this interface. Later one module needs synchronous validation while the other needs to call an external service; one needs to return on the first error while the other needs to collect all errors; modes multiply and become hard to understand.

The abstraction begins to reflect a list of exceptions rather than a stable concept.

A better direction may be keeping two independent policies:

~~~java
interface AccountEligibilityPolicy {
    EligibilityDecision evaluate(AccountApplication application);
}

interface PromotionEligibilityPolicy {
    PromotionDecision evaluate(PromotionRequest request);
}
~~~

If both share a sub-algorithm that is genuinely identical and stable, that piece alone can be extracted without forcing the entire policies into one shared abstraction.

A useful principle: extract the smallest commonality with clear semantics, rather than merging distinct business flows into a generic framework.

## 8. Shared Libraries Can Become Synchronized Release Bottlenecks

A shared library is usually versioned. When its API or semantics change, consumers must bump versions and verify compatibility.

~~~mermaid
flowchart TD
    L[Shared library change] --> V[New library version]
    V --> A[Consumer A upgrade]
    V --> B[Consumer B upgrade]
    V --> C[Consumer C upgrade]
    A --> T[Coordinated verification]
    B --> T
    C --> T
    T --> R[Release coordination]
~~~

If consumers cannot upgrade independently, a small fix in a shared library can turn into a major coordination effort. Some systems even end up maintaining multiple library versions simultaneously or releasing applications on a lockstep schedule.

Consider:

- Does the shared library have a public API or is it internal to a single repository?
- Can consumers upgrade independently?
- Are semantic versioning and deprecation policies in place?
- Is compatibility checked against active consumer versions?
- Does a security fix force all consumers to release immediately?
- Can the logic be deployed independently via a service/API instead of a library?

Sharing code does not automatically require sharing release cadences. However, if library versions are a prerequisite for all consumers to keep operating, release coupling must be factored into the design decision.

## 9. Distinguish Sharing Data Types from Sharing Policies

Not everything shared carries the same risk. A simple data type is usually less constraining than a business policy.

For example:

- A `Money` value object with currency and amount can be a stable data contract.
- A fee or tax calculation function contains policies that vary by context.
- A small interface describing a capability can be stable.
- A base class with many hooks and lifecycles can create strong coupling.

You can share data types while keeping policies separate:

~~~java
record Money(BigDecimal amount, Currency currency) {}

interface TaxPolicy {
    Money calculateTax(Invoice invoice);
}

interface MarketplaceTaxPolicy extends TaxPolicy {}
interface EnterpriseTaxPolicy extends TaxPolicy {}
~~~

In this example, `Money` represents a shared data concept. Policies remain owned by their respective contexts. Do not assume that sharing the same data type means sharing the same calculation rules.

## 10. Controlled Duplication Still Needs Testing

If two copies are kept, protect them from accidentally drifting apart where commonality must truly be preserved.

You can use:

- Separate unit tests for each module.
- Shared test vectors if part of the semantics must match.
- Architecture tests to prevent modules from importing each other's internal implementations.
- Contract tests if modules communicate via APIs or events.
- Golden tests for edge-case data.
- Review checklists reminding reviewers to check both places when a shared rule changes.

For example, two independent parsers can run against a standard dataset while having separate tests for domain-specific differences:

~~~java
@ParameterizedTest
@MethodSource("sharedValidIdentifierExamples")
void acceptsSharedValidExamples(String value) {
    assertTrue(parserUnderTest().accepts(value));
}
~~~

A shared test suite should only cover behaviors that genuinely must match. If an identical test suite is applied to two modules with different semantics, tests can mistakenly force them into uniform behavior.

When test vectors are shared, place them in a small test fixture or contract test, avoiding pulling in an entire production library just to reuse test data.

## 11. Do Not Confuse Duplication with Uncontrolled Copy-Paste

Keeping code separate does not mean copying an entire module or duplicating complex code and forgetting its origin.

Intentional duplication should have these traits:

- Small scope and clear boundaries.
- Each copy resides in the module owning that responsibility.
- Names and comments explain the module's semantics.
- Independent tests protect behavior.
- The reason for not sharing yet is documented.
- Criteria exist for revisiting if the two parts begin changing together.

Uncontrolled copy-paste usually shows signs such as:

- Copying unrelated logic as well.
- Fixing a bug in one place while missing the other.
- Not knowing how many copies exist.
- Being unclear which copy is the canonical source.
- Copies unintentionally diverging in behavior.
- Lacking tests or an owner tracking them.

Code kept intentionally separate still requires maintenance like any other code.

## 12. Evaluate Cost Instead of Merely Counting Lines

You can compare both options by total cost of change.

| Factor | Keep code separate | Use a shared component |
|---|---|---|
| Initial code | Minor duplication | Less duplicated code |
| Context-specific changes | Usually independent | May require new options or versions |
| Shared rule changes | Must update and verify multiple places | Can edit in one place |
| Releases | Consumers can release independently | May require synchronized version bumps |
| Testing | Test each copy and shared points | Test shared component and consumer compatibility |
| Ownership | Each module owns its own | Needs an owner for the shared component |
| Semantic drift risk | Yes if rules are truly identical | Yes if abstraction forces different semantics together |
| Dependency footprint | Each module can stay lighter | Consumers must carry the shared dependency |

There is no need to compute an exact score for every case. Use the table to clarify trade-offs and ask which costs appear most frequently over the system's lifecycle.

A shared component can be worthwhile despite increasing coupling if it centralizes a critical rule, reduces severe bugs, and has a clear owner. A little duplication can be worthwhile if it avoids a heavy dependency or an unnecessary synchronized release cadence.

## 13. Decision Example: Two Address Validation Adapters

Two applications need to validate addresses. Both check for empty strings and maximum lengths.

However, one application receives addresses from end users, accepts flexible phrasing, and normalizes punctuation. The other receives addresses from a logistics system, must preserve postal codes verbatim, and rejects non-standard formats.

Do not rush to build a shared `AddressValidator` with flags like `strictMode`, `normalizePunctuation`, `preservePostalCode`, and `allowLegacyFormat`. Such an abstraction can make every consumer depend on a complex API and be impacted whenever options are added.

You can keep two separate validator adapters and share a small primitive if genuinely needed:

~~~java
boolean isBlank(String value) {
    return value == null || value.isBlank();
}
~~~

However, even this primitive does not necessarily warrant a shared library if the dependency footprint outweighs the benefit. Each module can keep a few similar lines. What matters is that both policies remain tested against their own requirements.

## 14. Decision Example: Same Rule That Must Be Centralized

Suppose multiple services must calculate taxes using the same tax schedule set by an authority. Each service implements the formula itself and updates on its own schedule. When the tax schedule changes, a service that updates late can produce incorrect invoices.

This is high-risk knowledge duplication. You can consider:

- A shared library with explicit tax schedule versioning.
- A centralized tax calculation service if independent updates and audit trails are required.
- A shared policy package maintained by a single responsible owner.

The choice depends on latency, availability, auditing, deployment, and ownership. With a central service, the system gains a runtime dependency; with a library, consumers must manage versions. Neither option is free.

The core point is that the tax rule shares the same semantics and the same owner. This differs from two functions that merely share syntax while serving two distinct policies.

## 15. Process for Deciding Whether to Keep Separate or Extract

When duplicated code is spotted, follow these steps:

1. **Identify purpose:** do the two pieces solve the same business problem or merely share form?
2. **Identify owner:** who decides semantics and takes responsibility when the rule changes?
3. **Check change history:** do the two pieces frequently change together for the same reason?
4. **Check differences:** are conditions, data, errors, and lifecycles truly equivalent?
5. **Estimate dependency cost:** what frameworks, versions, runtimes, or releases does a shared component bring?
6. **Assess consumers:** do the parties want and have the ability to upgrade together?
7. **Choose scope:** keep separate, share a small primitive, share a policy, or provide a service/API.
8. **Design tests:** protect distinct semantics and genuine shared behaviors.
9. **Document the decision:** explain the rationale and conditions for revisiting.
10. **Re-evaluate over time:** as code or ownership shifts, the decision may change.

The deciding question is not "do two pieces look alike?" but "if one piece changes, must the other change with it because of the same rule?"

## 16. When Should You Revisit a Duplication Decision?

Duplication may be reasonable today yet stop making sense later. Consider extracting when:

- Two copies are repeatedly modified together for the same requirement.
- Similar bugs recur because a rule was updated out of sync.
- The same team has become the owner of both.
- Consumers want identical semantics and can upgrade under a shared policy.
- Sharing no longer pulls in heavy dependencies or major release coordination.
- A small, stable API can be designed without many flags.
- Tests prove current implementations are equivalent on the parts to be shared.

Conversely, keep separate or split further when:

- The two copies begin having different reasons to change.
- A shared component keeps adding consumer-specific options.
- One consumer must wait on another consumer's release.
- The shared component becomes a dumping ground for unrelated contexts.
- A module must import unnecessary frameworks or dependencies just to use a few lines.
- Shared changes cause out-of-scope regressions.

Decisions are not permanent. What matters is having criteria to revisit rather than letting duplication or abstraction persist by inertia.

## 17. Common Mistakes

**Automatically extracting all duplicated code.** Similar appearance does not prove shared semantics. Determine reasons to change and ownership first.

**Automatically copying all code to avoid coupling.** Critical business rules can drift across copies. Distinguish shared policies from local details.

**Creating shared libraries too early.** Unstable APIs change constantly and drag consumers along. Wait for evidence of stable commonality.

**Creating abstractions with many flags.** The interface may be bundling different policies. Split by responsibility and context.

**Evaluating solely by line count.** A few saved lines can create larger version, release, testing, and ownership costs. Evaluate total change cost.

**Using shared components without an owner.** Nobody decides semantics or handles breaking changes. Only share when ownership is clear.

**Keeping duplication without tests.** Copies can drift unintentionally. Protect distinct behaviors and points that truly must match.

**Using shared tests to force two contexts into uniformity.** Tests may impose the wrong semantics. Only share test vectors for confirmed shared behavior.

**Failing to revisit decisions.** Duplication that makes sense today can become maintenance debt later. Monitor co-changes and bugs to re-decide.

## Conclusion

A little code duplication can be better than an inappropriate shared dependency when two pieces of code have different reasons to change, owners, or release cadences. Conversely, if the same business rule must stay consistent, uncontrolled duplication can cause bugs as copies drift apart. Distinguish code appearance from the knowledge it represents, evaluate total costs across versions, releases, testing, and ownership, and choose the smallest sharing scope with stable semantics. Keeping code separate requires intent and tests; extracting shared code requires an owner and a contract. Both choices can be right if they make future changes easier to control.
