# Evaluating Design by the Cost of Changing a Concrete Rule

In Domain-Driven Design (DDD), a good design helps the model reflect today's business accurately and adapt when rules change tomorrow. Modifiability cannot be judged merely by counting classes, interfaces, patterns, or levels of abstraction. A design packed with abstractions can still force a tiny change to ripple across many modules; a simple design can be effortless to modify if rules have clear owners and dependencies are controlled.

A practical evaluation technique is to pick **a specific business rule likely to change**, then trace all the work required to implement that change. Examine where the rule is defined, which data is affected, which use cases depend on it, which components must be edited and tested, whether cross-Bounded-Context contracts or data migrations must change, and where regression risks lie.

Cost of change is not just code-editing time. It includes comprehension time, coordination surface, testing effort, release risk, data changes, user impact, and post-deployment operational costs. Evaluating against a concrete scenario grounds design discussions in real work rather than abstract debate.

## 1. Why evaluate a design using a concrete change?

Claims such as "the code is extensible," "the modules are highly reusable," or "the design follows SOLID" do not tell you how much effort the team will actually spend when the business changes. A design demonstrates evolvability only when tested against a meaningful change.

For example, an e-commerce system currently charges a flat shipping fee of 30,000 VND for every order. The business wants to change the rule:

- Fee depends on delivery zone.
- Heavy parcels incur a surcharge.
- Gold members get free shipping in certain zones.
- Orders above a value threshold receive a fee discount.
- Certain bulky items are ineligible for free shipping.

This is a concrete change. We can use it to evaluate two designs:

- Design A: fee conditions are scattered across controllers, checkout services, order services, and batch jobs.
- Design B: the fee decision is owned by `ShippingFeePolicy`, receiving an explicit context and returning a decision with reason codes.

We do not declare Design B superior merely because a class named `ShippingFeePolicy` exists. We check whether the new rule truly lands in one clearly responsible location, whether input data is readily available, whether callers must change, and whether tests can verify the rule without booting the entire system.

### 1.1. Design is a hypothesis about future changes

When designing, the team makes hypotheses:

- Discount rules can change independently of payment processing.
- Delivery methods may vary by country.
- A context may require a new read model.
- Payment providers may be swapped.
- Order statuses may gain a manual review step.

Every abstraction, boundary, and dependency is a bet based on those hypotheses. When real change arrives, check whether the hypothesis held true. If every change touches the same module, boundaries may be misplaced. If every change forces new interfaces and mappers without reducing risk or effort, the design may be over-abstracted.

### 1.2. A concrete rule beats asking "is the design extensible?"

Broad questions invite subjective answers. A concrete scenario forces clarity:

- Which rule is changing?
- Who owns the rule?
- What data must be added or modified?
- Which behaviors are affected?
- Which contracts must change?
- Which tests prove the outcome is correct?
- Can it be rolled out safely in stages?

Once the answers are clear, the team can compare designs using evidence.

## 2. What makes up the cost of change?

Do not count only modified files. A change touching one file that requires understanding a massive module, running slow test suites, and coordinating simultaneous releases across services can cost far more than a change touching several files inside an isolated module.

Common cost components:

| Component | Evaluation question | Example |
|---|---|---|
| Comprehension cost | How many concepts and dependencies must a developer trace to understand the rule? | Shipping fee rules hidden across multiple services |
| Change surface | How many modules, classes, contracts, or configs must change? | Checkout, Order, Shipping, and API all need edits |
| Coordination cost | Must multiple teams or owners change together? | Sales and Shipping must release in lockstep |
| Testing cost | How many layers and scenarios must be verified? | Must run the entire integration suite to verify one fee tier |
| Regression risk | Which other use cases could break? | Changing shipping fees affects refunds and quotes |
| Data cost | Are backfills, migrations, or historical data conversions needed? | Old orders did not record fee zone or policy version |
| Deployment cost | Must versions be synchronized across services? | Producer emits a new field before consumers support it |
| Operational cost | Are new dashboards, alerts, error handling, or manual support tools needed? | New rule introduces a pending-review status lacking an ops screen |
| Contract change cost | Must public APIs, event schemas, or shared data be versioned? | Adding `deliveryZone` to an integration event |

### 2.1. Do not add numbers without context

File counts, line counts, or class counts describe scope, not quality on their own. A 10-file change can be cheap when all files sit in one module with clear responsibilities and fast tests. A 2-file change can be expensive if it forces cross-team coordination, production migrations, and downtime.

Capture both quantitative and qualitative observations:

- Time from understanding the requirement to having a safe change.
- Number of modules/teams requiring coordination.
- Number of public contracts affected.
- Which tests must run and their feedback latency.
- Whether migrations or backfills are needed.
- Risk level and rollback feasibility.

There is no need to invent a single composite score when dimensions carry different weights. A comparison table with reasoning is far more useful than an unexplained aggregate number.

## 3. Choosing a valuable change scenario

A good scenario represents a realistic business change and is concrete enough to trace end to end.

### 3.1. The scenario must state old and new rules clearly

Avoid vague descriptions like "support more fee types." Write explicitly:

**Before:** all orders have a flat 30,000 VND shipping fee.

**After:** fee depends on delivery zone and weight; Gold members receive free shipping if the order contains no bulky items and delivers within an eligible zone.

Also list invariant conditions that must not break:

- Order total is non-negative.
- Shipping fee must use the same currency as the order.
- Already-confirmed orders do not silently recalculate committed fees.
- Historical orders must retain the fee calculation applied at order placement.

Unchanged conditions help uncover changes that might unintentionally violate existing commitments or invariants.

### 3.2. Keep the change scoped

If a scenario simultaneously alters taxes, shipping fees, payments, inventory, and UI workflows, it is hard to tell which design element drives the cost. Pick one primary rule, then trace its mandatory ripple effects.

### 3.3. Test both routine and unusual changes

A design might handle adjusting a rate easily yet break when adding a new country or changing rounding rules. Consider picking:

- One high-frequency, routine change.
- One change involving scope or business variations.
- One change impacting historical data or contracts if that is a major risk.

You do not need to test every imaginary future. Focus on changes confirmed as plausible by domain experts and the product roadmap.

## 4. Process for evaluating cost of change

Evaluate systematically with these steps:

1. Write the current rule and new rule in domain language.
2. Identify the Bounded Context and rule owner.
3. Trace from entry points to the decision point and persistence.
4. List affected data, policies, aggregates, and integration contracts.
5. Record every component requiring modification and why.
6. Identify tests to add or update.
7. Assess migration, compatibility, rollout, and rollback.
8. Compare against an alternative design if needed.
9. Document assumptions, risks, and residual costs.
10. Use the findings to refine boundaries or abstractions where evidence warrants.

```mermaid
flowchart TD
    A[Select a business rule] --> B[Write before / after]
    B --> C[Identify owner and Bounded Context]
    C --> D[Trace dependencies and data]
    D --> E[List code, contracts, tests, migrations]
    E --> F[Estimate effort, coordination, and risk]
    F --> G[Compare design options]
    G --> H{Are cost and risk acceptable?}
    H -->|Yes| I[Record decision and implement]
    H -->|No| J[Adjust boundaries / model]
    J --> D
```

## 5. Tracing a rule through the design

When a rule changes, follow its complete execution path.

### 5.1. From input to decision

Determine:

- Which commands, queries, events, or batch jobs trigger the rule?
- Where is input parsed and validated?
- Does required data come from an aggregate, repository, policy, or another context?
- Where is the final decision made?
- How many callers implement part of the rule themselves?

If controllers, message consumers, and scheduled jobs each hold separate decision logic, changing the rule requires updating multiple places and risks inconsistent behavior.

### 5.2. From decision to persisted state

Determine:

- Which aggregate receives the decision?
- Which invariants must always hold?
- Is a decision snapshot or policy version stored?
- Are domain or integration events emitted?
- Which read models need updating?
- Must historical data preserve old semantics?

A shipping fee change rarely affects only one arithmetic calculation. It can affect `Order`, invoices, refunds, reporting, and events sent to Shipping.

### 5.3. From state to users

Check:

- Do API responses change?
- Do UI screens and reports need new fields?
- Do operations staff need explanations of how fees were computed?
- Do external partners consume related events or APIs?
- Do notifications or business documentation need updates?

These downstream impacts are often overlooked when evaluating a design solely from source code.

## 6. Example: changing the Shipping Fee Policy

Suppose the application currently calculates shipping fees with a simple condition:

```java
public Money calculateShippingFee(Order order) {
    if (order.total().isGreaterThanOrEqualTo(Money.of(500_000, "VND"))) {
        return Money.zero("VND");
    }
    return Money.of(30_000, "VND");
}
```

New rules:

- Inner-city zone: 20,000 VND.
- Outer-city zone: 35,000 VND.
- Each kg over 2 kg adds 5,000 VND.
- Gold members get free inner-city shipping if no bulky items are present.
- Confirmed orders retain their quoted fee.

### 6.1. Scattered design

Suppose the existing rule is duplicated across:

- Checkout controller to preview fees before ordering.
- `OrderService` to persist the fee.
- `RecalculateOrderJob` to recalculate draft orders.
- Refund service to determine the refundable fee portion.
- A partner API providing shipping quotes.

Each place may interpret zones, weight, bulky items, or member tiers differently. When the rule changes, the team must locate and edit every branch. If one caller is missed, customers can see one fee at checkout and a different fee saved on the order.

### 6.2. Clarifying concepts and owners

The team establishes:

- `ShippingFeePolicy` owns how fees are determined.
- `DeliveryZone` represents zones according to the delivery model.
- `ParcelWeight` expresses chargeable weight with an explicit unit.
- `BulkyItem` or bulky classification comes from the catalog/fulfillment contract.
- `CustomerTier` comes from the Customer/Loyalty context via an appropriate contract.
- `Order` persists the accepted fee along with the policy version or required snapshot.

Not every concept above needs a separate Entity. `DeliveryZone` and `ParcelWeight` can be Value Objects; `ShippingFeePolicy` can be a domain service/policy; customer data can be passed in as a snapshot.

### 6.3. Policy design

```java
public record ShippingFeeContext(
    DeliveryZone zone,
    ParcelWeight weight,
    CustomerTier customerTier,
    boolean containsBulkyItem,
    Instant decisionTime
) {}

public record ShippingFeeDecision(
    Money fee,
    String policyCode,
    String policyVersion,
    List<String> reasonCodes
) {}

public interface ShippingFeePolicy {
    ShippingFeeDecision decide(ShippingFeeContext context);
}
```

Illustrative implementation:

```java
public final class StandardShippingFeePolicy implements ShippingFeePolicy {
    @Override
    public ShippingFeeDecision decide(ShippingFeeContext context) {
        if (context.customerTier() == CustomerTier.GOLD
                && context.zone() == DeliveryZone.INNER_CITY
                && !context.containsBulkyItem()) {
            return new ShippingFeeDecision(
                Money.zero("VND"),
                "STANDARD_SHIPPING_FEE",
                "V2",
                List.of("GOLD_INNER_CITY_FREE_SHIPPING")
            );
        }

        Money base = switch (context.zone()) {
            case INNER_CITY -> Money.of(20_000, "VND");
            case OUTER_CITY -> Money.of(35_000, "VND");
        };

        int extraKg = Math.max(0, context.weight().wholeKgRoundedUp() - 2);
        Money surcharge = Money.of(extraKg * 5_000L, "VND");

        return new ShippingFeeDecision(
            base.add(surcharge),
            "STANDARD_SHIPPING_FEE",
            "V2",
            List.of("ZONE_BASE_FEE", "WEIGHT_SURCHARGE")
        );
    }
}
```

This code is illustrative. Weight rounding rules, surcharge caps, unsupported zones, and currency handling must be confirmed with domain experts. A production implementation must also validate inputs and return explicit errors when valid zone or weight data is missing.

### 6.4. Preserving committed prices

When creating an order, the application invokes the policy and persists the outcome:

```java
ShippingFeeDecision decision = shippingFeePolicy.decide(context);
order.confirmPricing(decision.fee(), decision.policyCode(), decision.policyVersion());
```

Confirmed orders should not automatically recalculate under new policies when users view history. If an adjustment is needed, it must be an explicit business action with proper authorization and reason.

### 6.5. Comparing change costs

| Aspect | Scattered design | Design with `ShippingFeePolicy` |
|---|---|---|
| Fee decision location | Multiple services and controllers | One clear policy owner |
| Adding a new zone | Search and edit branches in many places | Update mapping/value and policy at the proper boundary |
| Adding a Gold exception | May require updating checkout, order, jobs, and refunds | Add rule and test in policy; callers share the decision |
| Recording calculation history | May store only the final amount | Store fee, policy code/version, and needed reasons |
| Testing the rule | Test through multiple end-to-end flows | Policy unit tests, integration tests where applied, and relevant contract tests |
| Inconsistency risk | High if a caller is missed | Lower when all callers share the same owner and snapshot |
| Upfront cost | Lower, minimal structure | Higher due to context, policy, mapping, and decision objects |

A policy lowers cost only if callers truly share the decision and input data is prepared consistently. If each service still computes fees separately or the policy has to call numerous external APIs, the abstraction has not solved the root issue.

## 7. Change Surface: how far a change propagates

The change surface is the set of components that must be understood, modified, verified, or coordinated when a rule changes.

It can be categorized as:

- **Local change:** contained within one module without altering external contracts.
- **Internal cross-module change:** spans multiple modules within one bounded context or modular monolith.
- **Cross-context change:** alters contracts or behavior between bounded contexts.
- **Operational/data change:** requires migrations, backfills, replays, configuration, dashboards, or operational procedures.

Cross-module changes are not inherently bad. A real business change can legitimately span multiple contexts. What matters is whether propagation reflects genuine business relationships or accidental coupling.

### 7.1. Use an impact matrix

| Component | Impacted? | Why? | Owner |
|---|---|---|---|
| Domain policy | Yes | New fee calculation rules | Shipping/Pricing owner per domain boundary |
| Order aggregate | Possibly | Store fee and policy version on confirmation | Sales |
| Checkout query | Possibly | Display updated fee before placing order | Sales/Checkout |
| Shipping API/event | Depends on contract | Needs zone/weight if downstream computes fees | Contract owner |
| Refund | Possibly | Refund policy needs the committed fee portion | Sales/Payment per responsibility |
| Read model | Possibly | Display fee breakdown and reasons | Query owner |
| Database migration | Possibly | Add policy version or fee breakdown for new orders | Data owner |
| Operations | Possibly | Zone configuration, monitoring fee anomalies | Operations |

The matrix forces the team to justify every edit. A component should not be touched merely because it imports another module's class; verify whether that dependency is truly required by the business.

### 7.2. Distinguishing legitimate propagation from unnecessary coupling

If Sales needs to supply delivery address details so Shipping can determine the zone, the contract between the two contexts may legitimately need updating. That is reasonable propagation if the contract lacked needed data.

If changing the fee algorithm inside Shipping forces Billing to import a `ShippingFeePolicy` class, that is likely bad coupling. Billing probably only needs to receive the accepted fee or a meaningful integration event, without knowing how Shipping calculates fees.

## 8. How does DDD reduce cost of change?

DDD does not automatically make every change cheap. Its patterns pay off when boundaries are placed properly and rules are expressed faithfully.

### 8.1. Bounded Contexts limit semantic scope

A Shipping rule should not force every context to share one shipping-fee model. Other contexts can receive an outcome or published contract without depending on internal implementation.

When rules change inside a context, code changes stay within that context as long as contracts remain intact.

### 8.2. Aggregates protect invariants

Aggregates co-locate behavior and invariants inside consistency boundaries. Callers invoke `order.cancel()` instead of editing status, totals, and related events manually.

When rules change, the team has one clear place to update and test behavior. If an invariant spans multiple aggregates, re-evaluate boundaries or use an appropriate workflow/consistency mechanism.

### 8.3. Value Objects encapsulate value rules

`Money`, `Weight`, `DeliveryZone`, or `DateRange` encapsulate validation, comparisons, and arithmetic. Changing a value's semantics has a clearer owner than hunting down primitive operations everywhere.

Do not create a Value Object merely to wrap a primitive when it adds no distinct semantics or rules.

### 8.4. Domain Policies centralize meaningful decisions

A Policy fits when rules evolve independently, have multiple variants, or require explanation. It should not devolve into a generic `RuleEngine` for every condition.

### 8.5. Separating Repositories and query models by purpose

Repositories load and persist aggregates; query services read projections. Changing display layouts or reports does not automatically require editing aggregates or write-model schemas.

### 8.6. Domain Events and integration contracts reduce direct coupling

Events announce facts that occurred so other contexts can react. Producers do not call every consumer directly. However, event contracts must be versioned and consumers must handle duplicates, delays, and out-of-order delivery as required.

## 9. Dependencies and coordination costs

A change can be cheap in code yet expensive organizationally if multiple teams must coordinate releases.

### 9.1. Dependency direction

Modules should depend on abstractions and contracts with clear ownership. Domain models should not depend on web frameworks, ORMs, or another context's API just to evaluate rules.

For instance, `ShippingFeePolicy` should not import `SalesOrderJpaEntity`. The Application layer can prepare `ShippingFeeContext` from validated data obtained via ports, then invoke the policy.

### 9.2. Stable contracts reduce synchronized releases

If every internal change forces consumers to redeploy simultaneously, two contexts are tightly coupled. Published Languages, API versioning, and adapters reduce the need for lockstep releases.

Not all breaking changes can be avoided. When semantics truly change, plan compatibility, transition periods, and producer/consumer tests.

### 9.3. Ownership matters more than file location

A rule can sit inside a `shipping` package while being edited ad hoc by multiple teams. Define who owns the rule, who approves changes, and who is accountable when outcomes are wrong. Technical boundaries should reflect responsibility boundaries.

## 10. Testing cost is part of design

An evolvable design lets the team verify behavior at the right test level.

### 10.1. Unit tests for local rules

Pure policies can be tested with clear inputs and outputs:

```java
@Test
void goldCustomerGetsFreeShippingInEligibleInnerCity() {
    ShippingFeeContext context = new ShippingFeeContext(
        DeliveryZone.INNER_CITY,
        ParcelWeight.ofKilograms("1.5"),
        CustomerTier.GOLD,
        false,
        Instant.parse("2026-06-01T10:00:00Z")
    );

    ShippingFeeDecision decision = policy.decide(context);

    assertEquals(Money.zero("VND"), decision.fee());
    assertTrue(decision.reasonCodes().contains("GOLD_INNER_CITY_FREE_SHIPPING"));
}
```

Fast unit tests let developers test edge cases without a database or HTTP server.

### 10.2. Integration tests where decisions are applied

You still need to verify:

- `Order` persists the right fee and policy version.
- Transactions do not partially commit when confirmation fails.
- APIs return breakdowns matching the contract.
- Refunds use the committed fee.
- Events include fields required by consumers.

Do not test only the policy and assume the whole use case works. Storage and integration boundaries still require verification.

### 10.3. Contract tests for cross-context changes

If modifying `DeliveryZone` or `ShippingFeeDecision` alters a contract, test both producers and consumers. Consumers should not depend on internal enums or unpublished fields.

### 10.4. Tests must not lock down implementation details

Tests should assert business behavior rather than verifying classes are called in an unnecessary technical sequence. If an internal refactoring preserves behavior yet breaks dozens of heavily mocked tests, those tests are too tightly coupled to implementation details.

## 11. Data and historical costs

Rule changes sometimes require reinterpreting historical data. This is a critical cost to include in evaluations.

### 11.1. Distinguish historical data from new decisions

If a confirmed order's shipping fee was calculated under `V1`, do not automatically apply `V2` when the user reopens the order. Store a snapshot or version sufficient to explain past decisions.

### 11.2. Migrations and backfills

When adding `policyVersion`, you may need to:

- Allow `null` or `LEGACY` for older orders.
- Backfill only from verifiable data.
- Never guess versions without evidence.
- Deploy schema changes in forward/backward-compatible ways.
- Track records not yet migrated.

### 11.3. Schema changes do not always need backfills

If a new field applies only to orders created after an effective date, older records can remain in a legacy state while new orders record the new field. The decision depends on queries, reporting, audit rules, and product requirements.

### 11.4. Effective timing must be explicit

Rules may take effect based on order creation time, confirmation time, shipment time, or processing time. Identify which business event anchors the timestamp. Calling `now()` in multiple places can cause the same order to be evaluated under different rule versions.

## 12. Rollout and rollback capability

An evolvable design supports safe releases as well as easy code edits.

### 12.1. Decouple deployment from activation when appropriate

A new policy can be deployed ahead of time and activated via an effective date or feature flag. This lets the team verify data and operations before exposing customers to the change.

Feature flags should have an owner, an expiration date, and an explicit default behavior. Do not leave flags lying around indefinitely so that every change must test dozens of flag combinations.

### 12.2. Rolling back code does not roll back written data

If new orders already store `policyVersion = V2`, rolling the application back to old code might fail if old code cannot read the new values. Design read/write compatibility, expand-contract migrations, and plans for handling newly written data.

### 12.3. Shadow evaluation

For high-stakes rules, you can run the new policy in shadow mode: compute the new outcome without applying it, then compare against the active outcome. This uncovers discrepancies before cutover, provided side effects are avoided and sensitive data is protected.

For example, logs can record `oldFee`, `candidateFee`, `policyVersion`, and reason codes for analysis without logging unnecessary sensitive data.

## 13. When should you change the design?

Do not refactor simply because one change touched several files. Ask whether that cost will recur and whether a meaningful boundary or abstraction would genuinely lower it.

### 13.1. Consider refactoring when

- The same rule must be edited across multiple callers.
- Modules interpret the same data differently.
- Small edits routinely cause regressions in unrelated use cases.
- Tests must spin up the entire system to verify a local rule.
- One module must know excessive internal details of another.
- Internal changes force lockstep releases across multiple contexts.
- Rule or data ownership cannot be determined.
- Past decisions become unexplainable after a policy update.

### 13.2. Hold off on refactoring when

- The change scenario is rare and current costs are acceptable.
- Business semantics are not yet well understood.
- A proposed abstraction serves only an unverified guess.
- New mapping/coordination costs outweigh expected benefits.
- The change can be handled cleanly with a small local edit and solid tests.

### 13.3. Do not optimize for every imagined change

Designing for evolvability does not mean predicting every possible future variant. Focus on changes with substantial likelihood, impact, and cost. When a real rule actually changes, use evidence from that change to guide subsequent design adjustments.

## 14. A reviewable evaluation record

You can capture a short record in an Architecture Decision Record or design review:

```text
Change scenario:
  Shipping fee changes from flat fee to zone + weight + member eligibility.

Business owner:
  Shipping/Pricing domain owner.

Current change surface:
  Checkout, OrderService, recalculation job, refund, partner API.

Required changes:
  Introduce ShippingFeeContext and ShippingFeePolicy;
  persist accepted fee and policy version; update relevant read view.

Contracts:
  No external contract change for initial rollout.

Data:
  Existing confirmed orders remain legacy; new orders store V2.

Tests:
  Policy unit tests, order confirmation integration tests,
  refund regression tests, API contract tests.

Risks:
  Weight normalization and bulky-item classification need confirmation.

Rollout:
  Shadow evaluation, then activate by effective date.
```

This is not a mandatory template. It helps reviewers quickly see motivation, scope, risks, and verification plans.

## 15. Comparing two design options

When multiple options exist, evaluate them against the same scenario and assumptions.

| Criterion | Option A: scattered rules | Option B: policy with clear owner |
|---|---|---|
| Cost of rule change | Often high due to duplication | Often lower if all callers use the policy |
| Initial comprehension cost | Fewer abstractions, yet logic must be hunted down | Additional context/decision concepts to learn |
| Local testability | Hard if logic is tied to services/frameworks | Easy if policy has clear, pure input/output |
| Reuse | Prone to inconsistent copies | Shared decision under identical semantics |
| Flexibility | Fast initial edits, hard as variants grow | Easy to swap implementations when real needs emerge |
| Operational cost | Hard to trace calculations per flow | Can store policy code/version/reasons |
| Over-engineering risk | Low while simple | Present if abstracted before actual need |

Option B wins only when the policy has stable semantics and clear ownership. If shipping fee is a trivial, rarely changing formula, introducing interfaces, factories, registries, and a rule engine makes the design more expensive.

## 16. Metrics to track after the change

After deployment, verify whether your cost-of-change expectations held:

- Lead time from business requirement to review-ready change.
- Number of modules/teams needing coordination.
- Number of regression defects tied to the rule.
- Ratio of local tests to full-system tests required.
- Test execution time and developer feedback latency.
- Number of contract breaking changes and lockstep releases.
- Number of migrations/backfills and data errors.
- Manual operational interventions caused by unclear rules.
- Ability to explain decisions applied to historical data.

Measure over a sufficient window and compare similar changes. Never use a single metric for individual performance evaluations or incentivize reducing file counts by stuffing everything into one giant module.

## 17. Common mistakes

**Counting classes to judge design quality.** Many classes do not equal evolvability. Check whether rules have clear owners, tests, and boundaries.

**Treating modified file count as the sole metric.** One file can contain monstrous logic; multiple files can live cleanly inside a cohesive module. Account for coordination, tests, data, and risk.

**Evaluating with an overly vague scenario.** "Add a new payment method" is too broad. Specify method type, states, errors, contracts, and affected data.

**Building abstractions for every imagined future.** This inflates comprehension and mapping costs. Abstract only when real semantics or variations demand it.

**Inspecting only code while ignoring data and operations.** Migrations, versioning, replays, dashboards, and support tooling can be the costliest parts of a change.

**Assuming Bounded Contexts must always change in total isolation.** A genuine business change can involve multiple contexts. The goal is eliminating accidental coupling and clarifying contracts, not denying legitimate dependencies.

**Letting policies call every external service.** Policies turn into orchestrators that are hard to test and reason about transactionally. Application code prepares inputs; policies make domain decisions.

**Omitting decision versions.** New rules can retroactively distort historical orders. Store snapshots or versions when historical decisions must remain reproducible.

**Overlooking rarely run callers.** Batch jobs, admin tools, and message consumers may still run old logic. Trace every relevant entry point.

**Refactoring without evidence.** Without measuring current costs and change scenarios, the team cannot know whether refactoring solves a real problem or merely shuffles structure.

## 18. Design review workflow based on cost of change

During a design review, walk through:

1. Select a likely change rule based on requirements or the roadmap.
2. Write before/after behavior and invariant conditions.
3. Have a domain expert confirm terminology and semantics.
4. Trace the rule across commands, aggregates, policies, repositories, events, and queries.
5. Build an impact matrix of affected modules, contexts, contracts, and data.
6. Estimate comprehension, editing, testing, coordination, migration, and rollout effort.
7. Propose keeping vs. refactoring options; compare under the same scenario.
8. Document assumptions, risks, and unknowns.
9. Pick the smallest option that meets requirements and protects invariants.
10. After deployment, compare actual costs against estimates to improve future designs.

## 19. Evaluation checklist

Before concluding a design is evolvable, check:

- Have we selected a concrete business rule with clear before/after states?
- Have domain experts confirmed semantics and edge cases?
- Is ownership of the rule and data clear?
- Have all relevant entry points—including APIs, messages, and batch jobs—been traced?
- Is the rule duplicated across multiple places?
- Do Aggregates, Value Objects, or Policies protect the right invariants?
- Does the change surface reflect business relationships or accidental coupling?
- Must contracts change or multiple teams coordinate?
- Can tests verify the rule at the appropriate level with fast feedback?
- Are migrations, backfills, or historical data semantics preservation needed?
- Are policy versions, effective dates, or snapshots captured where necessary?
- Are rollout and rollback compatible with already-written data?
- Have operational costs and decision explainability been considered?
- Does a new abstraction reduce total cost or merely shift complexity elsewhere?
- Is there a plan to measure outcomes after deployment?

## 20. Self-check questions

1. Why should evolvability be evaluated using a concrete business rule?
2. Which cost components make up the cost of change beyond code-editing time?
3. What is change surface, and why is modified file count not the sole metric?
4. How do you choose a valuable change scenario for a design review?
5. What should you inspect when tracing a rule from input to decision, persistence, and presentation?
6. In the Shipping Fee example, through what mechanisms does `ShippingFeePolicy` lower cost of change?
7. When is a change spanning multiple Bounded Contexts reasonable, and when is it unnecessary coupling?
8. Why store policy versions or snapshots for committed decisions?
9. How do testing, migrations, rollout, and operations affect cost of change?
10. How do you distinguish a useful abstraction from over-engineering?

## Conclusion

A design's evolvability should be evaluated by testing it against a real or likely business change. Specify the old and new rules, trace ownership, dependencies, data, contracts, tests, and release procedures. Cost of change spans comprehension effort, edit surface, coordination, testing, migrations, risk, and operations. DDD reduces costs when Bounded Contexts bound semantics, Aggregates protect invariants, Value Objects encapsulate value rules, and Policies centralize decisions under clear ownership. Not every change can fit inside a single module; what matters is that cross-context impacts reflect intentional business dependencies. Choose abstractions grounded in evidence from concrete changes, and measure again after deployment so the design continuously fits how the domain evolves.
