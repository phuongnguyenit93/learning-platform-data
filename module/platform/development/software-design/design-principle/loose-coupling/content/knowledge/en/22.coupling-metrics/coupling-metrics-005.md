# Distinguishing Business-Driven Co-Change from Misplaced-Boundary Co-Change

## Lesson Objectives

When inspecting Git history, we may notice that certain modules or files are frequently modified together. This phenomenon is known as *co-change* or *change coupling*. It can reflect a genuine business rule spanning multiple components. Yet it can also be a sign that unrelated parts are being forced into the same module, schema, helper, or configuration.

Not every co-change indicates bad design. A tax rule update can legitimately require changes to pricing, invoicing, and refunds. Conversely, a minor tweak to a shared DTO can force several independent features to update even though they only need different views of the data.

In Loose Coupling design, the objective is to recognize the cause of co-change before deciding to merge, split, or introduce an abstraction. After this lesson, you will be able to:

- Distinguish co-change driven by a shared business reason from co-change caused by improper structural dependencies.
- Read change history as a source of evidence rather than an automatic verdict on design quality.
- Combine change coupling with cohesion, dependency direction, ownership, and data boundaries.
- Identify false signals caused by broad refactorings, formatting, generated code, or review workflows.
- Decide when to keep modules separate, share a policy, or split contracts.
- Plan boundary improvements grounded in real-world changes.

## 1. What Is Co-Change?

Co-change occurs when two or more parts of a system are frequently edited in the same commit, pull request, or change group to fulfill a single goal. For instance, `OrderPricingService.java` and `InvoiceCalculator.java` are edited together whenever tax policy changes.

Co-change describes an association among changes over time. It does not by itself prove that:

- two classes directly call one another;
- two modules have a source-code dependency;
- one module must be merged into the other;
- the current boundary is definitely wrong;
- every future change will require editing both.

Co-change is a signal that needs explanation through business context and system structure.

### 1.1. Distinguishing Related Concepts

| Concept | Question Answered | Example |
|---|---|---|
| Structural coupling | Which component directly depends on which? | `OrderService` imports `JpaOrderRepository` |
| Change coupling | Which components are frequently edited together? | Every tax policy update touches pricing and invoice |
| Cohesion | Do parts inside a module serve a single responsibility? | Pricing module owns pricing calculation rules |
| Semantic coupling | Do two components share a dependency on a meaning or rule without calling each other directly? | Two services independently implement the same currency rounding rule |
| Temporal coupling | Must one operation happen before another? | Order must be saved before emitting the confirmation event |

A pair of modules may have no direct imports yet still exhibit strong change coupling because they depend on the same business rule. Conversely, two classes with a direct dependency may rarely change together because the abstraction between them is stable.

### 1.2. Changing Together Does Not Mean Sharing the Same Responsibility

Two modules can change at the same time because a product requirement affects multiple capabilities. That does not necessarily mean they belong in the same module. A single business change may require coordination across multiple bounded contexts, services, or adapters.

Conversely, two classes residing in the same package can serve completely different reasons to change. Physical proximity on the filesystem does not prove good cohesion.

## 2. Two Primary Causes of Co-Change

### 2.1. Co-Change from a Shared Business Reason

Co-change can be legitimate when components jointly realize a single domain concept, invariant, or business decision.

For example, tax regulations change and the system must update:

- how tax is calculated in quotes;
- how tax is recorded on invoices;
- how refunded tax is calculated on returns.

The three components may live in different modules yet all must conform to one legal rule. If they change together because of a single update to tax policy, that can be intentional business synchronization.

Common characteristics:

- Changes share the same business rationale described in requirements or decisions.
- A domain invariant or definition explains why the parts must stay consistent.
- Business owners can explain the relationship without citing technical details.
- Cross-module coordination is an intentional part of the change process.
- Modules can still maintain separate contracts, separate data, and separate responsibilities.

### 2.2. Co-Change from Misplaced Boundaries

Co-change can also arise because independent parts are bound to the same implementation detail.

For example, `CustomerDto` is shared across billing, shipping, marketing, and support. A feature only needs to change how recipient names are displayed, yet because the DTO holds fields and logic for all consumers, a small tweak forces multiple modules to update mappings, validations, and tests.

Common characteristics:

- Components change due to a shared technical detail rather than a shared business invariant.
- A consumer is forced to know about fields or states it does not use.
- A change in one feature causes compile/test failures in unrelated features.
- A central module or shared package holds too many responsibilities and multiple teams must edit it.
- Modules cannot be deployed or released independently even when the business does not require synchronization.

Misplaced boundaries are not limited to package layout. They can appear in schemas, DTOs, database tables, configuration, shared libraries, event contracts, or data ownership.

## 3. Distinguishing by Asking About the Reason for Change

When two parts frequently change together, do not start by asking "should we merge them?". Identify what forces them to change together.

| Diagnostic Question | Points Toward Business Co-Change | Points Toward Misplaced Boundary |
|---|---|---|
| What drives the simultaneous change? | A shared rule or invariant | A shared helper, schema, or implementation |
| If separated, would it break business rules? | Could produce inconsistent outcomes | No, if contracts are properly designed |
| Do consumers need the same data/logic? | Share a concept that must be protected | Only use a small subset or need different projections |
| Who owns the decision? | A clear capability or domain owner | Multiple teams editing one module without clear ownership |
| What causes the other part's tests to fail? | Changing an invariant that genuinely requires coordination | Changing unrelated fields, helpers, or configuration |
| Can one side change independently? | Limited by business constraints | Should be possible, but technical details block it |

A single answer is not enough. Combine change history, dependency graphs, contracts, and discussions with domain stakeholders.

## 4. Example: Changing Together Due to a Business Invariant

Suppose a system enforces regional tax policy. The same tax decision must be reflected in quotes, invoices, and refunds.

```mermaid
flowchart TD
    P[Tax Policy Change] --> Q[Pricing]
    P --> I[Invoicing]
    P --> R[Refunds]
    Q --> O[Customer Quote]
    I --> D[Invoice Record]
    R --> F[Refund Amount]
```

Three modules may change together when tax policy shifts. What matters is identifying which domain owns tax policy and how that definition is shared.

### 4.1. When Should a Policy Be Shared?

If three modules must apply the exact same formula and tax interpretation, you can introduce a stable domain policy or contract:

```java
public interface TaxPolicy {
    TaxBreakdown calculate(TaxableAmount amount, TaxJurisdiction jurisdiction);
}
```

Modules consume the policy through a contract fitting the architecture. The implementation can live in the module owning tax policy or be provided via a service/port.

However, do not cram all pricing, invoicing, and refund data into one giant model. Each module can still own its storage, workflows, and state.

### 4.2. Changing Together Can Signal Good Cohesion

If changes revolve around a single business concept with one accountable owner, multiple files changing together may reflect necessary consistency. Splitting them merely to shrink co-changed file counts can scatter business rules and make correctness hard to maintain.

The goal is placing policy where ownership belongs, keeping contracts clear, and reducing unnecessary implementation dependencies—not ensuring every change touches only a single file.

## 5. Example: Changing Together Due to a Misplaced Data Boundary

Suppose four capabilities share one DTO:

```java
public class CustomerDto {
    public String legalName;
    public String displayName;
    public String shippingLabel;
    public String marketingSegment;
    public String supportTier;
    public String billingAddress;
    public String deliveryInstructions;
}
```

Billing only needs legal name and billing address. Shipping needs recipient name and delivery instructions. Marketing needs segment. Support needs support tier.

When one feature adds or alters a field, every consumer may have to update even though the field's semantics are irrelevant to them. The DTO becomes a coupling hub across capabilities.

### 5.1. Splitting Contracts by Consumer Needs

```java
public record BillingCustomerView(
    String legalName,
    PostalAddress billingAddress
) {}

public record ShippingRecipient(
    String recipientName,
    PostalAddress deliveryAddress,
    String deliveryInstructions
) {}

public record MarketingCustomerProfile(
    String customerId,
    String segment
) {}
```

Dedicated contracts let each capability evolve according to its needs. If a concept is genuinely shared, such as `PostalAddress`, share only that stable semantic unit rather than the entire catch-all DTO.

### 5.2. Guard Against Over-Splitting

Having multiple consumers does not automatically require a separate DTO for every single consumer. If multiple modules truly need a stable concept with identical semantics, a shared contract can make sense.

Split when needs, lifecycles, or reasons to change genuinely differ. Keep together when there is a shared business definition, clear ownership, and synchronized change is intentional.

## 6. Analyzing Co-Change History

Git history helps identify pairs of files or modules frequently appearing in the same change set. It provides empirical evidence of how the system is modified.

### 6.1. Choosing the Analysis Unit

You can analyze by:

- file;
- class or package;
- module or service;
- schema/API group;
- capability or bounded context.

File-level analysis is easy to collect but noisy. Module-level analysis maps more easily to architecture yet can obscure a specific pair of classes. Start at the level matching your question, then drill down.

### 6.2. Co-Change Frequency

A simple measure is the number of change sets containing both A and B:

\[
coChange(A,B) = |\{c : A \in c \land B \in c\}|
\]

Where `c` is a chosen commit or change set. Raw counts help spot frequently co-occurring pairs, though large or frequently edited modules naturally have higher counts.

### 6.3. Co-Change Ratios

You can normalize with Jaccard similarity:

\[
J(A,B) = \frac{|C_A \cap C_B|}{|C_A \cup C_B|}
\]

`C_A` is the set of change sets editing A, and `C_B` is the set of change sets editing B. A high Jaccard means most changes to either A or B tend to occur together.

Another perspective is conditional probability:

\[
P(B\mid A) = \frac{|C_A \cap C_B|}{|C_A|}
\]

It answers: among times A changed, how often did B also change? You can also compute `P(A|B)` since the two directions can differ.

These metrics describe co-occurrence only. They do not explain causes and do not replace domain evaluation.

### 6.4. Example Co-Change Table

| Module Pair | Shared Change Sets | Edits to A | Edits to B | Jaccard |
|---|---:|---:|---:|---:|
| Pricing – Invoicing | 12 | 15 | 14 | 12 / 17 ≈ 0.71 |
| Customer – Marketing | 10 | 28 | 12 | 10 / 30 ≈ 0.33 |
| Catalog – Support | 2 | 16 | 20 | 2 / 34 ≈ 0.06 |

Pricing and Invoicing have a high co-change ratio in this example, making them an investigation candidate. Customer and Marketing share a fair number of edits, yet Customer's individual frequency is also high; the ratio puts the raw count in context. Catalog and Support co-change much less.

Do not use these illustrative figures as universal quality thresholds. Meaning depends on repository size, commit grouping habits, work types, and release cadences.

## 7. Avoiding False Conclusions from Git History

Several activities create co-change without reflecting business relationships or misplaced boundaries.

### 7.1. Broad Refactorings

Renaming packages, normalizing imports, swapping loggers, or upgrading frameworks can touch many modules in a single commit. This is a sweeping technical change, not necessarily recurring change coupling in business work.

### 7.2. Formatting and Generated Code

Formatters, code generators, snapshot updates, or regenerating client SDKs can cause many files to change together. Filter mechanical commits out of business change sets before analyzing.

### 7.3. Commit and Pull Request Grouping Habits

A pull request might bundle several independent tickets, or a single business change might be split across multiple commits. Analyzing by commit can yield different results than analyzing by pull request or issue.

Pick the appropriate unit and document data filtering rules. Do not mix change-set types without understanding team grouping practices.

### 7.4. Changes Driven by Shared Tests or Configuration

A shared test fixture, parent POM, version catalog, or shared pipeline can cause many modules to appear in the same change set. That may indicate build/tooling coupling, yet it is insufficient to conclude domain capabilities should be merged.

### 7.5. Simultaneous Edits by the Same Author or Release Batch

One developer may routinely work across multiple modules, or a release team may habitually adjust a batch of files before shipping. Co-change may reflect work organization rather than code structure. Check issues, authors, timing, and change goals.

## 8. Combining Co-Change with Cohesion and Dependency Graphs

Co-change is one signal. To understand boundaries, place it alongside other data.

| Evidence | What It Tells Us | Limitation |
|---|---|---|
| Co-change history | Parts frequently edited together | Does not explain why |
| Dependency graph | Existing source/build/runtime relationships | Does not show every business relationship |
| Change request/reason | Intent and rules triggering the change | Descriptions may be incomplete or inconsistent |
| Ownership | Team/capability accountable for decisions | Team boundaries do not always align with domain boundaries |
| Cohesion review | Whether parts share a reason to change and responsibility | Requires domain and context understanding |
| Test failure pattern | Which components often need test updates upon change | Snapshots or shared tests can introduce noise |

### 8.1. High Co-Change and High Dependency

If two modules have both a direct dependency and frequent co-change, coupling may be strong. Still ask whether that dependency adheres to a proper contract. An application service calling a stable adapter port is not necessarily a misplaced boundary.

### 8.2. High Co-Change Without Direct Dependency

This can indicate semantic coupling: the same rule duplicated in multiple places, or multiple modules reacting to a single business change. Check whether the rule has a shared owner and whether a policy/contract should be shared.

### 8.3. High Dependency with Low Co-Change

A module may depend on a stable library or port. If the contract rarely changes and consumers are shielded from implementation changes, that dependency may be completely reasonable.

### 8.4. Low Co-Change Despite Flawed Boundaries

A risky dependency might not have produced co-change yet because no relevant change occurred during the observed window—for example, domain importing a framework with no framework upgrade during that period. Absence of co-change does not prove absence of coupling.

## 9. Interpretation Matrix and Action Directions

| Signal | Question to Verify | Likely Suitable Direction |
|---|---|---|
| High co-change, same business invariant | Is there a shared policy/owner? | Keep boundary or place policy with the right owner |
| High co-change, shared technical detail | Do modules really need the same abstraction? | Separate adapters, contracts, or config per consumer |
| High co-change, same DTO with differing needs | Do consumers use the same semantics? | Create small projections/contracts per capability |
| High co-change, copy-pasted rules | Is there a single domain concept? | Share a named domain policy or contract |
| Low co-change, stable dependency | Is the contract clear and stable? | Keep dependency, monitor on future changes |
| Low co-change, risky reverse dependency | Does it violate intended dependency direction? | Fix dependency direction despite low counts |
| Multiple modules editing a shared helper | Does the helper hold unrelated reasons to change? | Split helper by capability or move logic to owners |

No co-change threshold automatically decides a refactoring. Use this table to raise questions and gather evidence.

## 10. Investigation Workflow for a Co-Change Pair

### Step 1: Select Meaningful Pairs

Find module/file pairs with notable co-change frequency or ratios. Prioritize pairs causing high review, coordination, or regression effort.

### Step 2: Pull Representative Change Sets

Read several commits/pull requests editing both parts. Do not look solely at aggregate statistics. Include both recent changes and changes with varying goals.

### Step 3: Classify Business Reasons

Tag each change set: shared invariant, shared capability, shared API/schema, broad technical change, formatting/generated code, or other.

### Step 4: Identify Structural Relationships

Inspect imports, method calls, shared models, database schemas, event contracts, build dependencies, configuration, and shared helpers.

### Step 5: Inspect Ownership

Identify who owns the business concept, who decides schemas, and who must coordinate on changes. If multiple teams edit one central module, investigate why.

### Step 6: Formulate a Hypothesis

For example: "Pricing and Invoicing change together because they apply one tax policy" or "Shipping and Marketing change together due to an overly broad Customer DTO." The hypothesis must explain the inspected change sets.

### Step 7: Test Against a Typical Change

Simulate or walk through a representative change: if boundaries were adjusted, what would still need to change? If contracts are split, are invariants preserved? If a policy is shared, who owns versioning and rollout?

### Step 8: Pick the Smallest Action Addressing the Root Cause

This may mean keeping the design, introducing a shared policy, splitting DTOs, routing dependencies behind ports, splitting shared helpers, or shifting ownership. Do not refactor purely to lower a metric.

### Step 9: Monitor After Change

Compare co-change, number of edited modules, coordination touchpoints, lead time, and regressions over a sufficient period. The aim is improving changeability, not optimizing a single metric.

## 11. Example: Investigating an Overly Broad Shared Module

A `customer-common` module contains:

- `CustomerDto`;
- `AddressFormatter`;
- `MarketingSegment`;
- `SupportTier`;
- `BillingAddressValidator`;
- `ShippingInstructionNormalizer`.

Billing, Shipping, Marketing, and Support all depend on this module. Historically, every edit to the module triggers updates across multiple consumers.

### 11.1. Root Cause Analysis

| Component | Truly Owning Capability | Reason for Change |
|---|---|---|
| `BillingAddressValidator` | Billing | Invoicing/tax rules |
| `ShippingInstructionNormalizer` | Shipping | Delivery instructions |
| `MarketingSegment` | Marketing | Campaign segmentation |
| `SupportTier` | Support | Support policy |
| `PostalAddress` | Possibly a shared contract | Address representation with unified semantics |

Classes do not share a business reason to change merely because the module name includes `customer`. This module lumps unrelated capabilities together and creates unnecessary change coupling.

### 11.2. Splitting Direction

```mermaid
flowchart TD
    C[Customer Common] --> B[Billing Contract]
    C --> S[Shipping Contract]
    C --> M[Marketing Contract]
    C --> H[Support Contract]
    C --> A[Shared Postal Address Value]
```

After refactoring, each capability owns its own rules. Only the address component with truly shared semantics is shared. Splitting must be done carefully so it does not create duplicate copies of the same invariant.

### 11.3. Success Criteria

- Changes to billing rules do not force Marketing to adjust unrelated mappings.
- Changes to shipping instructions do not require Support updates.
- Shared contracts have clear owners and semantics.
- No circular dependencies or new catch-all shared modules are introduced.
- Contract tests continue to protect data exchanged between capabilities.

## 12. When Should Cross-Boundary Co-Change Be Kept?

Some changes require coordination across modules due to business nature or distributed workflows. Do not split simply so every module can change completely independently in all scenarios.

Preserve intentional coordination when:

- multiple components jointly enforce an invariant that must stay consistent;
- a legal or business rule is defined centrally;
- a workflow requires coordinated state transitions across steps;
- a contract evolves intentionally and consumers must upgrade by version;
- components belong to one capability even if deployed across multiple modules.

In these cases, reduce implementation coupling through clear contracts, versioning, adapters, events, or proper orchestration. Coordination does not necessarily disappear; it becomes explicit and manageable.

## 13. When Should Boundaries Be Fixed?

Consider refactoring when multiple signals converge:

- Changes without a shared business reason repeatedly touch the same module.
- Consumers must import or understand fields outside their capability.
- A shared package has multiple owners without a cohesive domain concept.
- Implementation changes force consumer edits even though the public contract stayed the same.
- Tests for independent features repeatedly fail due to shared fixtures or helpers.
- The dependency graph contains cycles or reverse-layer dependencies.
- A module cannot be released independently due to versioning of internal details.
- Teams coordinate heavily even though changes do not affect a shared invariant.

A single signal is insufficient. Look for a chain of evidence connecting change history, structure, and business rationale.

## 14. Ways to Improve Boundaries

### 14.1. Place Rules at the Business Owner

If multiple places duplicate the same policy, identify the domain owner and expose the policy through an appropriate abstraction. Do not put policies in `CommonUtils` just because multiple modules call them.

### 14.2. Split Contracts by Capability

If a DTO or interface mixes unrelated concepts, create small contracts tailored to consumer needs. Keep shared value objects when they genuinely share semantics.

### 14.3. Hide Implementations with Ports and Adapters

Consumers depend on stable ports. Adapters hold SDKs, database mappings, or vendor details. Swapping implementations does not force consumers to change if contract semantics hold.

### 14.4. Use Events for Independent Reactions

When one capability publishes an event and other capabilities merely react, events can reduce direct calls. Still, event schemas, versioning, retries, duplicates, and ordering remain contracts to manage.

### 14.5. Split Shared Libraries by Responsibility

A shared library should have a narrow scope and clear ownership. If it holds multiple rule groups changing at different cadences, split it into purpose-specific modules or packages.

### 14.6. Do Not Create Abstractions Just to Make Metrics Look Good

An interface for every class or a new module for every file can complicate structure without reducing real coupling. Introduce boundaries only when they protect a meaningful contract, ownership, or reason to change.

## 15. Verifying After Refactoring

After adjusting boundaries, verify both business correctness and changeability.

| Check Type | What to Confirm |
|---|---|
| Unit tests | Each capability's policies and logic remain correct |
| Contract tests | Consumers and providers agree on schema/semantics |
| Architecture tests | Dependency direction and package boundaries hold |
| Integration tests | Cross-module collaboration flows still work |
| Change-history review | Independent changes no longer needlessly drag each other along |
| Ownership review | Each policy/schema has clear accountability |

Do not expect co-change to drop to 0. If two modules still change together when a shared invariant updates, that can be proper behavior. What should decrease are edits dragged along by internal details or overly broad data boundaries.

## 16. Common Mistakes

- **Treating all co-change as bad coupling:** risks scattering a business invariant across places and breaking consistency.
- **Treating all co-change as legitimate because it sits in one pull request:** ignores whether parts share a reason to change or were merely bundled.
- **Looking only at co-edit counts:** ignores individual frequencies, module sizes, and commit grouping habits.
- **Failing to filter refactorings/formatting/code generation:** statistics reflect tooling rather than domain structure.
- **Merging modules purely to reduce co-change:** inflates modules and creates artificial cohesion.
- **Splitting every shared DTO:** creates multiple copies of the same concept and lets invariants drift.
- **Creating a new shared/common module:** merely moves the old coupling to another central hub.
- **Confusing structural dependency with change coupling:** semantic coupling can exist without direct imports.
- **Confusing same owner with same capability:** team structure shifts and does not always mirror domain structure.
- **Ignoring dependency direction:** lowers co-edit counts while leaving dangerous dependency directions intact.
- **Skipping verification after refactoring:** boundary shifts can break contracts or duplicate behavior.
- **Optimizing metrics instead of changeability:** numbers look good while coordination time and risk continue rising.

## 17. Self-Assessment Checklist

- [ ] Have frequently co-changing module/file pairs been identified?
- [ ] Have representative change sets been read and reasons for change classified?
- [ ] Do the changes share a single domain invariant or business concept?
- [ ] If not changing for business reasons, is a technical detail, schema, helper, or DTO forcing them to change together?
- [ ] Have broad refactorings, formatting, generated code, and tooling edits been filtered out?
- [ ] Has co-change been inspected alongside dependency graphs, cohesion, and ownership?
- [ ] Is there a domain owner or capability accountable for each policy/schema?
- [ ] Are consumers receiving unnecessary data or behavior?
- [ ] Does splitting contracts preserve shared invariants and semantics?
- [ ] Does the refactoring clarify dependency direction and encapsulation?
- [ ] Have unit, contract, architecture, and integration tests been run after the change?
- [ ] Is there a plan to monitor co-change and coordination effort after refactoring?

## 18. Conclusion

Co-change indicates that parts of a system are frequently modified together, yet the underlying causes can vary widely. If parts change together because of a business invariant or policy, coordination may be necessary and should be supported by explicit contracts. If they change together because of an ill-fitting shared DTO, helper, schema, or implementation, that signals a need to revisit boundaries and ownership. Read change history, verify business rationale, cross-check dependency graphs and cohesion, and only then decide whether to keep, share, or split. Good design does not eliminate every co-change; it makes necessary coordination intentional and prevents unrelated changes from dragging each other along.
