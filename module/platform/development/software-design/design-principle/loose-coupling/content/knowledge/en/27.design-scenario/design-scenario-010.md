# Refactoring a Shared Library That Forces Multiple Teams to Release Together

A shared library initially helps teams avoid code duplication and standardize data exchange. However, when that package accumulates models, utilities, and implementations with mismatched lifecycles, a small change can force multiple teams to bump versions, edit code, and release simultaneously. Services still have separate pipelines, yet release autonomy exists only on architecture diagrams.

This scenario takes place at an e-commerce platform. Checkout, Billing, Fulfillment, and Analytics all depend on the `company-common` package. The package contains `Order`, `Customer`, `Money`, database entities, HTTP clients, event DTOs, and helpers. Every time one team modifies a piece, other teams must assess impact because the package is released as a single unit and its public API has become a shared contract without a clear owner.

This lesson puts learners in the role of an architect working with teams to diagnose release coupling, choose appropriate package boundaries, design non-disruptive consumer migrations, and evaluate the costs of splitting. The emphasis is on decisions grounded in the dependency graph, ownership, and real change patterns—not splitting packages as small as possible.

## 1. Scenario: one library, multiple teams releasing together

### 1.1. Organizational and system context

The platform has four product teams and one platform team:

| Team | Owned components | Primary needs |
|---|---|---|
| Checkout | Checkout API and Order Application | Create orders, compute payable amounts, trigger payment commands |
| Billing | Billing Service | Record receivables, reconcile, and process refunds |
| Fulfillment | Fulfillment Service | Reserve stock, pack, and ship orders |
| Analytics | Reporting Pipeline | Consume events, aggregate revenue, and run reports |
| Platform | Common packages and CI tooling | Maintain platform libraries and pipelines |

Each team deploys its own service. However, all teams import `@company/common`, currently built and published as a single package. This package has one version and one release owner on Platform.

### 1.2. Current library structure

~~~text
packages/
  company-common/
    src/
      domain/
        Order.ts
        Customer.ts
        Money.ts
      persistence/
        BaseEntity.ts
        OrderEntity.ts
      api/
        CheckoutRequest.ts
        BillingResponse.ts
      events/
        OrderConfirmed.ts
      infrastructure/
        HttpClient.ts
        RetryPolicy.ts
      utilities/
        DateFormat.ts
        StringHelper.ts
    package.json
    index.ts

services/
  checkout/
  billing/
  fulfillment/
  analytics/
~~~

A single package holds at least five distinct kinds of responsibilities:

- Domain concepts used across components.
- Entities and persistence mapping details.
- DTOs serving specific APIs.
- Event schemas exchanged by producers and consumers.
- HTTP utilities and infrastructure policies.

These elements differ in consumers, owners, risk profiles, and rates of change. Releasing them together causes one team's changes to impact the release schedules of all other teams.

### 1.3. Current dependency graph

~~~mermaid
flowchart TD
    CHECKOUT[Checkout Team] --> COMMON[company-common]
    BILLING[Billing Team] --> COMMON
    FULFILLMENT[Fulfillment Team] --> COMMON
    ANALYTICS[Analytics Team] --> COMMON
    PLATFORM[Platform Team] --> COMMON
    COMMON --> ORM[ORM / Persistence]
    COMMON --> HTTP[HTTP Client]
    COMMON --> EVENT[Event DTOs]
    COMMON --> DOMAIN[Shared Domain Models]
~~~

The diagram shows all teams depending on one release unit. A change to `OrderEntity` can trigger a new version for Checkout even if Checkout only needs `Money`; an HTTP retry tweak can force Analytics to upgrade even if Analytics only uses `OrderConfirmed`.

### 1.4. Observed symptoms

Over the past three months, teams reported:

- Checkout frequently waits for Billing to upgrade `company-common` before releasing.
- Fulfillment maintains a separate compatibility branch because a required field was added to `Order`.
- Analytics only uses event DTOs yet must install ORM and HTTP dependencies.
- Platform has to coordinate package releases even for changes serving a single team.
- Rolling back a new package is difficult once another consumer adopts the new schema.
- Pull requests to the package often pull in reviewers who do not own the affected capability.

These are symptoms of release coupling, yet they are not enough to dictate exact package splits. Evidence on consumers, dependencies, and semantics must be gathered before picking an option.

## 2. Trigger event: a small change causes a big release

### 2.1. Change request

Billing needs to support currencies with varying decimal places and market-specific rounding rules. Currently, `Money` in `company-common` assumes every currency uses two decimal places:

~~~ts
export class Money {
  constructor(
    readonly minorUnits: number,
    readonly currency: string,
  ) {}

  toMajorUnits(): number {
    return this.minorUnits / 100;
  }
}
~~~

Billing needs to add currency metadata and a rounding policy. The team proposes adding parameters to the constructor:

~~~ts
new Money(amount, currency, decimalPlaces, roundingMode);
~~~

This change impacts consumers calling the old constructor, persistence mappers, API serializers, and test fixtures. Some teams want to switch models immediately; others need backward compatibility while legacy data is migrated.

### 2.2. Affected release schedules

| Team | Required work under initial proposal | Consequence |
|---|---|---|
| Billing | Update `Money` and rounding logic | Blocked on new package version |
| Checkout | Update constructors, totals, and tests | Must release in the same wave |
| Fulfillment | Update `Order` mapping and tests | Blocked on compatibility checks |
| Analytics | Update event parsers | Even though it does not use rounding policy |
| Platform | Build, publish, and announce version | Coordinates a joint release |

If all teams must make edits because they genuinely share the same `Money` implementation and its semantics changed, some coordination is justified. However, if Analytics is impacted solely because event DTOs and `Money` ship in the same package, that is packaging coupling.

### 2.3. Classify problems before redesigning

Categorize the root causes:

1. **Semantic coupling:** multiple consumers genuinely require the same rule and must agree on interpretation.
2. **API coupling:** consumers depend on public APIs or constructors that changed.
3. **Package/release coupling:** unrelated capabilities are released as a single unit.
4. **Implementation coupling:** consumers depend on internal entities, ORMs, or helpers.
5. **Data coupling:** multiple services read/write the same schema or representation.
6. **Coordination coupling:** organizational processes force everyone to review and deploy together even when technically unnecessary.

Splitting packages resolves package/release coupling, yet does not automatically solve semantic coupling or data ownership.

## 3. Gather evidence before refactoring

### 3.1. Map consumers by capability

Do not merely search for imports of the shared package; identify which symbols each consumer uses and why.

| Symbol in package | Checkout | Billing | Fulfillment | Analytics |
|---|---|---|---|---|
| `Money` | Price calculation | Recording and rounding | Unused | Aggregation |
| `Order` | Domain/application model | Order reference | Fulfillment info | Unused |
| `OrderEntity` | Unused | Unused | Unused | Unused |
| `OrderConfirmed` | May publish | May consume | Consumes | Consumes |
| `HttpClient` | Not used directly | Not used directly | Not used directly | Not used directly |
| `DateFormat` | Used | Used | Used | Used |

This table is a starting example. When auditing repositories, verify direct imports, transitive dependencies, reflection, generated clients, and runtime usage.

### 3.2. Distinguish direct and transitive dependencies

A team might import one symbol from the package without needing the entire package implementation. Inspect:

- Which public exports consumers import.
- Which dependencies are declared in manifests.
- Which dependencies are pulled in purely transitively.
- Which code is used only in tests.
- Whether runtime dependencies get loaded even when unused by the consumer.
- Whether sub-packages or subpath exports already exist yet go unused.

Do not conclude a consumer is coupled to the ORM simply because the ORM appears in a lockfile. Determine whether the ORM is mandatory in build/runtime artifacts and whether it adds risk or cost.

### 3.3. Measure release coupling

Collect release history:

| Evidence | How to record |
|---|---|
| Consumers bumping version per release | Count consumers actually forced to update |
| Services deployed in the same window | Distinguish mandatory vs. merely convenient |
| Breaking changes | Record broken contracts/APIs/schemas |
| Waiting time on other teams | Track person-hours and elapsed time separately |
| Rollback coordination | Whether individual consumers can roll back independently |
| Unupgraded consumers | How long old versions remain supported |

A package release causing multiple consumers to bump versions does not automatically prove bad coupling; a shared contract may have changed intentionally. Identify which consumers need the changed capability versus which ones are dragged along merely because package boundaries are too broad.

### 3.4. Assign an owner to each concept

Ask:

- Who decides `Money` semantics?
- Who owns the `Order` lifecycle?
- Who publishes the `OrderConfirmed` event?
- Who owns persistence entities?
- Who owns HTTP retry policies?
- Which team has authority to deprecate and remove APIs?

If a symbol lacks a clear owner, splitting packages may simply scatter ambiguity. Establish ownership before or alongside splitting.

## 4. Choose target boundaries

### 4.1. Group by capability and lifecycle

A target layout might look like:

~~~text
packages/
  money/
    src/
      Money.ts
      Currency.ts
      RoundingPolicy.ts
  order-contracts/
    src/
      OrderReference.ts
      OrderConfirmed.ts
  checkout-domain/
    src/
      Order.ts
  billing-domain/
    src/
      Invoice.ts
  persistence-adapters/
    src/
      OrderEntity.ts
      OrderMapper.ts
  http-platform/
    src/
      HttpTransport.ts
      RetryPolicy.ts

services/
  checkout/
  billing/
  fulfillment/
  analytics/
~~~

Not every folder needs to become an independent package. Use package boundaries for capabilities with distinct owners, APIs, and release lifecycles; internal helpers can remain inside application modules.

### 4.2. Move domain contracts to proper owners

`Money` can be a shared value object if consumers genuinely share semantics and change governance. However, the `Order` aggregate belongs to the bounded context owning the `Order` lifecycle. Other contexts may need dedicated `OrderReference` or `OrderSummary` types.

For example:

~~~ts
// money package
export type CurrencyCode = string;

export interface CurrencyDefinition {
  code: CurrencyCode;
  minorUnitDigits: number;
}

export interface RoundingPolicy {
  round(value: number, currency: CurrencyDefinition): number;
}

export class Money {
  constructor(
    readonly minorUnits: bigint,
    readonly currency: CurrencyCode,
  ) {}
}
~~~

In practice, explicitly decide whether `Money` stores major or minor units, precision, and arithmetic semantics. Do not share one `Money` class if bounded contexts define rounding or monetary amounts differently.

### 4.3. Separate event contracts from domain implementations

`OrderConfirmed` is a message received by consumers. It must not import the `Order` aggregate or ORM entities:

~~~ts
export type OrderConfirmedV1 = Readonly<{
  eventId: string;
  orderId: string;
  customerId: string;
  totalMinorUnits: string;
  currency: string;
  occurredAt: string;
}>;
~~~

Using strings for large integers and well-formatted timestamps keeps contracts stable across languages and runtimes. Define currency units, time zones, schema versions, and event semantics explicitly.

The producer owns emitting the event at the right moment; consumers depend only on the public schema and handle events idempotently.

### 4.4. Keep persistence entities inside the owner's adapter

`OrderEntity` and ORM mappings should not sit in a package every consumer must import. Persistence adapters belong to the service owning the data.

If Fulfillment needs order details, it uses the API or event contract published by the Order owner. It must not import the entity or directly query Order's tables.

### 4.5. Keep HTTP implementations in infrastructure

`HttpClient` and general retry policies should only be shared when there is a cohesive platform capability with a clear owner. Business-sensitive policies such as retrying payment authorizations vs. catalog reads differ; do not lump them into a shared retry helper with vague semantics.

## 5. Architectural decision: options and trade-offs

### 5.1. Option A — Keep one package, split public subpaths

For example:

~~~ts
import { Money } from "@company/common/money";
import { OrderConfirmedV1 } from "@company/common/order-contracts";
~~~

**Advantages:**

- Minimal manifest and pipeline changes.
- Isolates import paths.
- Works well as a transitional step.
- Easy to maintain in one repository.

**Limitations:**

- If still published under one package version, release coupling persists.
- Package dependency graph may still pull in ORM/HTTP.
- Ownership may remain shared.
- A breaking change can still force all consumers to bump versions.

Choose this option when the immediate goal is clarifying APIs and trimming unnecessary imports without needing independent releases yet.

### 5.2. Option B — Split into capability-based packages

For example: `@company/money`, `@company/order-contracts`, `@company/http-platform`.

**Advantages:**

- Versions and releases can be independent.
- Consumers declare only the packages they need.
- Ownership and dependency graphs become clearer.
- Unrelated transitive dependencies can be eliminated.

**Limitations:**

- Increases manifests, pipelines, versioning, and package governance overhead.
- Risks over-fragmenting the dependency graph.
- Requires migrations and compatibility exports.
- If semantics remain shared and change simultaneously, coordination is still required.

Choose when capabilities have clearly distinct owners, consumers, and lifecycles that benefit from independent releasing.

### 5.3. Option C — Modular monolith for parts that change together

Some modules can reside in the same deployable if they frequently change together and do not yet need independent scaling or deployment. Maintaining clean module boundaries inside one application can be simpler than creating extra services or packages.

Choose when:

- Business boundaries are still stabilizing.
- A single team owns all capabilities.
- Modules require tight internal transactions or workflows.
- Operating multiple services lacks proportional benefit.

A modular monolith does not mean returning to a shared dumping ground. Public APIs and inter-module dependency rules are still required.

### 5.4. Decision matrix

| Criterion | A: Subpaths | B: Capability packages | C: Modular monolith |
|---|---|---|---|
| Release independence | Low if still one package | High with independent pipelines/versions | Not independent at deploy level |
| Ownership | Partially improvable | Clear when owners assigned | Clear at module boundaries |
| Build/pipeline complexity | Low | Higher | Typically lower |
| Dependency isolation | Depends on package config | Strong if manifests split cleanly | Relies on module rules |
| Best suited when | Transitional step | Lifecycles clearly diverge | Capabilities usually change together |

There is no universally best default option. Base the decision on current coordination costs, deployment needs, ownership, and package governance capacity.

## 6. Non-disruptive consumer migration plan

### 6.1. Principles

- Do not delete public APIs before knowing which consumers use them.
- Do not force all teams to rewrite imports on the same day when gradual transition is possible.
- Do not let new packages depend back on the old package in ways that pull in the entire monolith.
- Keep semantics stable during transition.
- Ensure every step has tests and a rollback path.
- Assign owners to every new package and compatibility window.

### 6.2. Phase 1 — Map and freeze new APIs

1. Collect imports, package manifests, and runtime usages.
2. Assign owners for `Money`, `Order` contracts, event schemas, persistence, and HTTP utilities.
3. Identify current consumers and supported versions.
4. Freeze adding unrelated capabilities to `company-common`.
5. Publish the migration plan and deprecation policy.

Outputs: dependency map, ownership map, and list of APIs to migrate.

### 6.3. Phase 2 — Create new packages and compatibility facades

Create new packages for identified capabilities. During transition, the old package can re-export the new APIs:

~~~ts
// @company/common/src/money/index.ts
export {
  Money,
  type CurrencyDefinition,
  type CurrencyCode,
} from "@company/money";
~~~

A compatibility facade keeps legacy consumers building while teams migrate imports. Be careful that the facade does not re-introduce legacy implementation dependencies or create a reverse dependency from new packages back to `common`.

### 6.4. Phase 3 — Migrate consumers one by one

Example sequence:

1. Billing moves to `@company/money` and adds precision/rounding tests.
2. Checkout moves to `@company/money`, verifying totals and payment amounts.
3. Fulfillment moves to `OrderReference`/`OrderConfirmed` contracts, dropping `OrderEntity` imports.
4. Analytics moves to event contracts and verifies parsers.
5. Remaining consumers migrate based on measured usage.

Order need not be rigid. Pick low-risk consumers with ready owners; maintain coexistence of old and new versions as long as necessary.

### 6.5. Phase 4 — Deprecate and observe

- Mark legacy APIs deprecated.
- Document target removal version.
- Monitor package usage and build telemetry.
- Run consumer contract tests.
- Verify no runtime imports or dynamic loading remain.
- Announce prior to removal.

Do not rely solely on code search if plugins or reflection exist. Inspect artifacts and telemetry when dynamic usage is possible.

### 6.6. Phase 5 — Contract and remove legacy parts

Remove old exports only when:

- Supported consumers have migrated.
- The compatibility window has closed.
- Contract verifications pass.
- Builds and deployments are confirmed.
- A rollback plan or compatible release exists.
- Package and consumer owners agree.

After removal, re-measure the dependency graph and verify the legacy package is no longer a transitive dependency of consumers.

## 7. Versioning and compatibility

### 7.1. Choose an appropriate versioning model

Capability-scoped packages can follow semantic versioning:

- Patch: bug fixes not breaking the contract.
- Minor: backward-compatible API additions.
- Major: breaking changes with a migration path.

Do not bump major just because internal code changed if the public contract stayed intact. Conversely, changing semantics or data units can be a breaking change even when data types stay identical.

### 7.2. Expand-and-contract for shared contracts

For event or API schemas:

1. Expand the producer to support new fields while retaining old fields.
2. Update consumers to read new fields.
3. Monitor old consumers and data still relying on old fields.
4. Switch the producer to write only new fields once safe.
5. Remove old fields after the compatibility window.

If a new field alters semantics, do not merely add an optional field and assume compatibility. A new version or separate contract is needed.

### 7.3. Consumer-driven contracts

Each consumer publishes the interactions it relies on. The provider verifies its implementation satisfies all still-supported contracts.

Contract tests should verify:

- Required/optional fields.
- Units and precision.
- Enum/status semantics.
- Error responses.
- Serialization.
- Cross-version compatibility.
- Event ordering/idempotency where applicable.

Contract tests do not replace integration tests against real databases or brokers; they add verification at the producer-consumer boundary.

### 7.4. Avoid artificial version coupling

If all new packages are still published on one lockstep version train and consumers must upgrade all of them together, splitting packages may not have reduced release coupling. Lockstep versioning can be an intentional choice, yet do not advertise independent releases if pipelines do not support them.

## 8. CI/CD and release workflows after splitting

### 8.1. Build along the dependency graph

Pipelines should build/test affected packages and their required dependent consumers. Avoid rebuilding an entire monorepo on every change if the graph reliably scopes impact.

However, selective builds require guardrails: changes to shared contracts must still run relevant consumer contract tests and compatibility checks.

### 8.2. Independent yet governed publishing

Each package can have:

- Owners and `CODEOWNERS`.
- Version/changelog.
- Public API review.
- Dedicated build and tests.
- Dependency policies.
- Security/license scanning.
- Release notes.
- Deprecation policies.

Independent publishing does not mean skipping consumer communication. It means consumers are not forced to upgrade unrelated packages.

### 8.3. Release trains for intentional coordination

Some changes genuinely require coordination, such as changing event semantics or data migrations. Time-boxed release trains, compatibility windows, and explicit rollout sequences can be used.

Do not run a release train for every patch of a shared library. Coordinate only when contracts or workflows genuinely demand it.

## 9. Costs, risks, and success criteria

### 9.1. Costs to account for

| Cost category | Examples |
|---|---|
| Design | Analyzing capabilities, owners, and dependency graphs |
| Migration | Creating packages, updating imports, mappers, and compatibility facades |
| Testing | Unit, contract, integration, and build matrices |
| CI/CD | Pipelines, versioning, artifact publishing |
| Governance | `CODEOWNERS`, reviews, changelogs, deprecation |
| Operations | Tracking versions, dependencies, and rollbacks |
| Coordination | Announcements, reviews, and supporting consumers |

Splitting packages can raise upfront costs. Weigh this against ongoing release coordination overhead, waiting times, and change risks.

### 9.2. Metrics to track

- Number of consumers forced to bump versions for an unrelated change.
- Percentage of releases requiring multi-team simultaneous deployments.
- Time from merge to release per capability.
- Number of breaking changes and impacted consumers.
- Unused transitive dependencies.
- Number of packages with clear owners and compatibility policies.
- Consumer migration time.
- Bugs caused by schema/API incompatibility.
- Ability to roll back a single consumer or package independently.

Do not set a goal of "every service releases completely independently." Certain shared contracts require governance and coordination. Measure which coordination is mandated by business semantics versus caused purely by packaging.

### 9.3. Success criteria

Migration is succeeding when:

- Every capability has a clear owner.
- Consumers depend only on packages they actually need.
- Persistence entities and vendor implementations are not exported to every consumer.
- Billing-specific changes do not force Analytics to upgrade unrelated packages.
- Shared contracts have versioning and tests.
- New packages introduce no dependency cycles.
- Release pipelines can publish capabilities independently where appropriate.
- Coordination overhead and wait times decrease without hurting reliability.

## 10. Decision scenarios and discussion questions

### 10.1. Decision 1: Should Money be a shared package?

Billing, Checkout, and Analytics all deal with monetary amounts. Yet Billing has currency rounding policies, Checkout needs payable totals, and Analytics aggregates snapshots.

Determine:

- Do teams share identical `Money` semantics?
- Who owns precision and rounding policies?
- Does Analytics need a domain `Money` type or just event fields?
- Can the `Money` value object be separated from reporting DTOs?
- Which changes require consumers to upgrade together?

One option is a small `Money` package holding stable arithmetic semantics, while event/report DTOs live in separate contracts. If rounding policies vary by bounded context, do not force everyone onto one policy.

### 10.2. Decision 2: Should Order live in common?

The `Order` aggregate owns the order lifecycle. Fulfillment and Billing need portions of order data.

Determine:

- Do consumers need the full aggregate?
- Can `OrderReference`, the `OrderConfirmed` event, or `OrderSummary` be used instead?
- Who owns `Order` schemas and state transitions?
- Are consumers currently reading database entities?
- Which fields are snapshots at confirmation time?

Typically, sharing mutable aggregates via a common package creates heavy coupling. Consumers should rely on contracts tailored to their capabilities.

### 10.3. Decision 3: Should HTTP utilities be extracted?

Platform has `HttpClient` and `RetryPolicy` used by multiple teams.

Ask:

- Do HTTP transports share semantics and configuration?
- Is one retry policy safe for all operations?
- Does payment authorization have different idempotency rules than `GET` requests?
- Who owns timeouts, tracing, and credential handling?
- Can transport cores be separated from capability-specific policies?

A shared transport abstraction may make sense; a single global retry policy applied blindly across all business operations can be dangerous without accounting for idempotency and failure semantics.

### 10.4. Decision 4: When are coordinated releases acceptable?

Moving `OrderConfirmed` from V1 to V2 may require producer and consumer transitions. Determine:

- Is this a breaking semantic change or merely adding fields?
- Can V1 and V2 be supported in parallel?
- Which consumers actually read the changed field?
- Can the producer roll out before consumers?
- When can the old contract be retired?
- Who tracks migration progress?

Coordinated releases can be justified during a managed migration. They become a symptom of a distributed monolith when required routinely for small changes lacking compatibility strategies.

## 11. Practice exercise deliverables

Complete the scenario with a brief proposal containing:

1. **Current-state map:** dependency graph, consumers, and owner per capability.
2. **Release evidence:** three recent changes that forced multiple teams to release together.
3. **Problem classification:** semantic, API, package, implementation, data, and coordination coupling.
4. **Target boundaries:** proposed packages/modules, public APIs, and owners.
5. **Decision record:** choose subpaths, package splits, or modular monolith; explain rejected alternatives.
6. **Migration plan:** expand, migrate, deprecate, and contract phases.
7. **Compatibility plan:** versioning, consumer contracts, and rollback.
8. **CI/CD plan:** dependency-graph-aware test/build/publish.
9. **Cost and risk:** upfront investment, expected benefits, and residual risks.
10. **Success metrics:** how release coupling will be measured before and after.

You do not need to perform an actual repository migration unless granted access. The goal is producing a reviewable design and plan with explicit assumptions and evidence.

## 12. Proposal evaluation rubric

| Criterion | Max points | Evidence |
|---|---:|---|
| Accurate diagnosis of release coupling causes | 15 | Distinguishes semantic, package, data, and coordination coupling |
| Dependency map and consumer inventory | 15 | Shows symbol usage, owners, and direct/transitive dependencies |
| Target boundaries and ownership | 20 | Capability-aligned packages, clear contracts, no leaked implementations |
| Migration and compatibility | 20 | Expand/migrate/deprecate/contract, versioning, and rollback |
| CI/CD and testing | 15 | Contract, integration, build matrix, and publishing |
| Cost, risk, and metrics | 10 | Investment costs, trade-offs, and measurement criteria |
| Well-justified decisions | 5 | Explains both chosen and rejected options |
| **Total** | **100** |  |

## 13. Mistakes to avoid

### 13.1. Splitting every class into its own package

This creates manifest, versioning, and release overhead. Group by capability and ownership.

### 13.2. Renaming Common while keeping the same structure

Splitting folders or renaming `company-common` to `platform-shared` does not reduce coupling if everything still shares one version, dependency tree, and release.

### 13.3. Splitting packages while consumers keep importing implementations

If Fulfillment still imports `OrderEntity` from a new persistence package, ownership has not been restored. Publish contracts or read models instead.

### 13.4. Letting new packages depend back on the legacy package

If `@company/money` imports `@company/common` for a helper, consumers keep pulling in the legacy monolith. Move pure helpers to the right package or keep mappings in adapters.

### 13.5. Forcing shared models because fields look similar

Two DTOs with identical field names yet differing semantics do not belong in one contract. Avoid giant models full of optional fields and consumer-specific flags.

### 13.6. Creating independent packages without owners

Many small packages lacking owners for versioning, deprecation, and support simply inflate governance overhead.

### 13.7. Promising independent releases while pipelines remain lockstep

If all packages still publish under one version and all consumers must upgrade simultaneously, revisit the release design. Independence must be backed by manifests, pipelines, and compatibility policies.

### 13.8. Deleting compatibility exports before consumers migrate

Rely on usage evidence and deprecation windows. Do not assume all consumers migrated merely because the main repository no longer uses the old import path.

## 14. Final review checklist

- [ ] Have actual consumers and symbols used in the common package been identified?
- [ ] Are direct dependencies distinguished from transitive dependencies?
- [ ] Are owners assigned for domain concepts, events, DTOs, and implementations?
- [ ] Are target packages grouped by capability and lifecycle rather than purely technical layers?
- [ ] Are persistence entities and vendor SDKs kept inside appropriate adapters?
- [ ] Do consumers depend only on required contracts?
- [ ] Are compatibility facades and migration plans defined where needed?
- [ ] Are versioning and deprecation policies clear?
- [ ] Are consumer-driven contracts and provider verifications running?
- [ ] Does CI check dependency directions and cycles?
- [ ] Can release pipelines publish capabilities independently when appropriate?
- [ ] Are rollbacks and schema migrations planned?
- [ ] Is release coordination measured before and after?
- [ ] Is governance overhead for new packages accounted for?
- [ ] Was a modular monolith considered if it is simpler and better suited?

**Conclusion:** A shared library becomes a source of release coupling when capabilities with distinct ownership and lifecycles are forced to release as one unit. Start with a consumer inventory, dependency graph, and release history; determine what truly is a shared contract versus what is an implementation or context-specific model. Then select capability-aligned package boundaries, phased migrations, compatibility tests, and suitable pipelines. The goal is letting one team evolve its capability without dragging unrelated teams into the same release wave, while real contract changes remain intentionally coordinated.
