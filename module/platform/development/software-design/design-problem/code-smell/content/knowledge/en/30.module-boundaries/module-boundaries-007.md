# Evaluating a Shared Library Becoming an Overly Large Coupling Hub

A platform originally introduced a `@platform/shared` library to avoid code duplication. The library contains the `UserId` type, date formatting helpers, permission checks, renewal pricing calculations, invoice content generation, event dispatching, and several data-query helpers. Six modules import it: Identity, Billing, Subscription, Support, Analytics, and Notification.

Over time, a small change in Billing forces the team to publish a new `shared` version. Identity must fix imports, Support must update mocks, Analytics must update event types, and Notification must bump dependencies even though it uses no Billing features. A bug in a date helper can also affect unrelated flows. The library has become an **overly large coupling hub**: many modules depend on the same place, while its contents do not belong to a single cohesive responsibility.

This is a **module boundary** risk. A shared library is not bad merely because it has many consumers. The problem starts when it turns into a central bucket of business rules and data types belonging to different owners, causing changes in one domain to ripple into others. At that point, a shared library can amplify **Shotgun Surgery, Inappropriate Intimacy, Duplicate Code, Inconsistent Interfaces**, and erode independent deployability.

This lesson belongs to the **Module Boundaries** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The module teaches how to spot code smells like **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, uncover risks in responsibility and maintainability, and verify with context, tests, and metrics before refactoring. This lesson focuses on **evaluating a shared library that is becoming an overly large coupling hub**, deciding what to keep, what to return to owning modules, and how to transition without creating a new tangle of dependencies.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why having many consumers is not enough to conclude a shared library is an overly large coupling hub.
2. Distinguish a **stable technical platform**, an **intentional shared kernel**, and a **common bucket** mixing rules without a shared owner.
3. Read dependency graphs, fan-in, co-change, API surface, release coupling, and change amplification to assess risk.
4. Identify which module owns a data type, policy, or behavior; avoid dumping everything into a `shared` package.
5. Design dependency direction using ports/interfaces, adapters, and module-owned APIs.
6. Refactor incrementally using compatibility layers, contract tests, and migration plans.
7. Evaluate outcomes using a new change request, checking blast radius, dependency cycles, and module independence.

## 1. What Role Does a Shared Library Play?

A **shared library** is a package or module providing capabilities used by multiple modules. It may contain:

- Stable technical primitives: logging APIs, tracing context, clock abstractions, serialization helpers.
- Foundational data types with clear semantics: identifiers, result types, money representations if domains truly agree on semantics.
- Integration contracts adhered to by multiple modules.
- An intentional shared kernel where teams co-own a stable part of the domain model.

A shared library can **reduce duplication** and provide consistent contracts. It becomes a problem only when consumers depend on unrelated parts of it, or when the package changes for one module's needs and drags other modules along.

### 1.1. Three Kinds of Libraries to Distinguish

| Kind | Contents | Design Signal |
| --- | --- | --- |
| **Platform library** | Logging, tracing, clock interfaces, basic serialization | Clear technical capability, stable contracts, no arbitrary business policies |
| **Shared kernel** | Part of a domain model co-owned by multiple contexts | Clear owners, change rules, and compatibility tests |
| **Common bucket / kitchen sink** | User, billing, tax, notification, reports, helpers, and disparate policies | Hard to pinpoint owners; one change pulls in unrelated consumers |

Do not label every package named `shared` a kitchen sink. A `@platform/observability` package can be used by many modules and stay cohesive. Conversely, a `@common/domain` package with only a few files yet mixing models from different owners can still be a dangerous coupling hub.

### 1.2. Many Consumers Do Not Automatically Mean a Problem

A library with 30 consumers whose API is very stable, single-owned, clearly contracted, and free of consumer-specific implementation burden can be a solid foundation. A library with only three consumers where all three must bump versions, edit code, and deploy simultaneously whenever one module changes can create high coupling.

Evaluate **the relatedness of consumers and reasons to change**, rather than just counting imports.

## 2. Signs That a Shared Library Has Become an Overly Large Coupling Hub

Signals worth investigating:

| Sign | Why It Is Concerning | Verification Question |
| --- | --- | --- |
| Package mixes unrelated business areas | Lacks a unified reason to change | Who owns each API group? |
| Change for one module forces unrelated consumers to bump versions | Release coupling and large blast radius | Do those consumers even use the changed part? |
| Multiple modules deep-import into internal folders | Unclear public contract | Can they rely solely on public APIs? |
| Module A modifies a type to suit Module B | One domain dictates another domain's model | Which bounded context does the type belong to? |
| Similarly named helpers with differing semantics | Shared abstraction may be flawed | Do they truly share postconditions? |
| Package contains consumer-specific branches | Policies concentrated in a central hub | Why must the module know specific callers? |
| Small changes require coordinated PRs/commits | Co-change and Shotgun Surgery | Is there real coupling or just release process? |
| Version bumps trigger lockstep deployments | Modules lose runtime/release independence | Do contracts genuinely require synchronization? |
| Circular dependencies between `shared` and modules | Dependency boundaries inverted | Who should own the interface? |
| Nobody owns the overall API | Ambiguous ownership | Who approves breaking changes and deprecations? |

One signal alone is inconclusive. For instance, a package with varied helpers might be a folder-organization issue rather than runtime coupling. Conversely, a single shared type can carry major risk if **every module must change whenever that type's internals change**.

## 3. Before Refactoring Example: One Package Holding Everything

Suppose a repository has the following layout:

~~~text
packages/
  shared/
    src/
      user/
        User.ts
        permission.ts
      billing/
        TaxPolicy.ts
        calculateRenewal.ts
        Invoice.ts
      subscription/
        SubscriptionStatus.ts
      notification/
        sendNotification.ts
      analytics/
        AnalyticsEvent.ts
      date/
        formatDate.ts
      index.ts
  identity/
  billing/
  subscription/
  support/
  analytics/
  notification/
~~~

The folder names look tidy, yet physical structure does not tell **who owns the models and policies**. The `shared` package currently contains:

- Identity's permission rules.
- Billing/Subscription's tax and renewal policies.
- Analytics' event contracts.
- Notification's sending mechanism.
- Data types Support uses for display.

Those are multiple reasons to change. One module can accidentally import another module's internal APIs through `shared`, erasing business boundaries.

### 3.1. A Public Barrel Makes Everything Look Like a Contract

~~~typescript
// packages/shared/src/index.ts
export * from "./user/User";
export * from "./user/permission";
export * from "./billing/TaxPolicy";
export * from "./billing/calculateRenewal";
export * from "./billing/Invoice";
export * from "./subscription/SubscriptionStatus";
export * from "./notification/sendNotification";
export * from "./analytics/AnalyticsEvent";
export * from "./date/formatDate";
~~~

Barrel exports are convenient, yet they can also turn **everything into public API** even when never designed for external dependence. Once modules import those exports, renaming or moving files becomes an unexpected breaking change.

### 3.2. Consumers Import Whatever They Need

~~~typescript
// billing/src/InvoiceService.ts
import {
  TaxPolicy,
  Invoice,
  User,
  hasPermission,
  formatDate
} from "@platform/shared";

// support/src/TicketPresenter.ts
import {
  User,
  SubscriptionStatus,
  formatDate,
  calculateRenewal
} from "@platform/shared";

// notification/src/WelcomeJob.ts
import {
  User,
  sendNotification,
  AnalyticsEvent
} from "@platform/shared";
~~~

This example illustrates dependency patterns to investigate, without claiming every import is wrong. If Support only needs a user's display name yet imports the entire domain `User` and renewal policies, the module may be coupled too deeply. If Notification needs to send messages yet must import event types owned by Analytics, check **which producer or consumer owns the event contract** and who manages its versioning.

## 4. Evaluating via Dependency Graph

A dependency graph shows which modules depend on which. If every module points into one shared package, that package has **high fan-in**. High fan-in can be normal for a stable foundation; combine it with **fan-out, change coupling, API volatility, and ownership**.

~~~mermaid
flowchart TD
  ID["Identity"] --> SH["@platform/shared"]
  BI["Billing"] --> SH
  SU["Subscription"] --> SH
  SP["Support"] --> SH
  AN["Analytics"] --> SH
  NO["Notification"] --> SH
  SH --> U["User + Permission"]
  SH --> T["Tax + Renewal"]
  SH --> E["Events + Analytics"]
  SH --> M["Messaging"]
  SH --> D["Date helpers"]
~~~

The central package does not merely provide primitives; it bundles multiple domain policies. When one module wants to alter one piece, other consumers can be impacted through versioning/API changes.

### 4.1. Reading Fan-In and Fan-Out Properly

- **Fan-in**: number of modules depending on a module/package.
- **Fan-out**: number of dependencies a module/package itself relies on.
- **Transitive reach**: number of modules potentially impacted indirectly along dependency chains.
- **Change coupling**: degree to which modules change together for the same requirement.

High fan-in only tells you **many places use it**. High fan-out can indicate the shared package pulls in many other systems. Large transitive reach can carry a small change far. Change coupling verifies whether modules genuinely must change together or simply share a stable API.

### 4.2. Example Dependency Matrix

| Consumer | User/Permission | Tax/Renewal | Notification | Analytics Event | Date Helper |
| --- | --- | --- | --- | --- | --- |
| Identity | Yes | No | No | Yes | Yes |
| Billing | Yes | Yes | No | Yes | Yes |
| Subscription | Yes | Yes | Yes | Yes | Yes |
| Support | Yes | No | No | Yes | Yes |
| Analytics | Yes | No | No | Yes | Yes |
| Notification | Yes | No | Yes | Yes | Yes |

This matrix is **hypothetical data illustrating how to map usage**. It shows consumers use different slices, yet all remain bound to the same package version. A package with sub-module public APIs and independent versioning can reduce some coupling; a monolithic package release drags consumers along even when they do not use the changed part.

## 5. Distinguishing Technical Hubs from Business Hubs

A central technical library can make sense:

~~~text
@platform/
  logging/
  tracing/
  clock/
  serialization/
  observability-contracts/
~~~

These packages need clear contracts and must avoid reverse dependencies back into domains. An overly centralized business package:

~~~text
@platform/shared/
  user-permission/
  tax-rules/
  subscription-renewal/
  invoice-policy/
  support-ticket/
  notification-workflow/
  analytics-domain-event/
~~~

is usually a signal to review ownership. Not all business models are unshareable; a **shared kernel** can be valid when bounded contexts genuinely co-own part of a model and accept a shared change process.

### 5.1. Criteria for a Healthy Shared Library

A healthy shared package typically has:

1. **Cohesion**: exports serve a meaningful capability or contract.
2. **Clear owner**: clear accountability for approving APIs, versions, deprecations, and security fixes.
3. **Stable semantics**: consumers can rely on postconditions rather than reading internal implementations.
4. **Proper dependency direction**: the package does not import consumers back to handle consumer-specific policies.
5. **Intentional API surface**: public exports are curated, and internal paths cannot be used arbitrarily.
6. **Versioning and compatibility**: breaking changes have plans and migration windows.
7. **Independent tests**: the package can be verified without booting the entire system.
8. **Reasonable release cadence**: changes for one consumer do not needlessly force upgrades on others.

### 5.2. Shared Kernels Require Governance

If Identity and Billing genuinely share a concept like `TenantId` or `Money`, document clearly:

- Does the concept carry the same meaning in both bounded contexts?
- Who owns the definition and validation?
- Which changes count as breaking?
- Do teams share responsibility for version bumps and testing?
- If one context needs different semantics, can conversion happen at the boundary?

A shared kernel is not a "place to dump shared models." It is **a collaboration agreement with explicit costs and rules**. Without shared ownership, the package can become a battleground.

## 6. Measuring Instead of Guessing

There is no universal threshold on consumer count or file count to declare a shared library too big. Collect a set of signals:

| Metric | How to Measure | Question |
| --- | --- | --- |
| Fan-in | Count of modules importing the package | Are there many consumers? |
| Fan-out | Count of dependencies the package requires | Does the package drag many systems in? |
| Public API surface | Count of public exports and change frequency | Are there too many unrelated contracts? |
| Co-change | PRs/commits modifying modules together per feature | Must the modules change together? |
| Change amplification | Count of places where logic must be edited for one rule | Is the rule duplicated? |
| Release coupling | Consumers forced to bump/deploy together | Are APIs stable and independent? |
| Transitive reach | Downstream modules in the dependency graph | How far can a bug spread? |
| Cycle count | Circular dependencies among packages | Are boundaries inverted? |
| Ownership ambiguity | Exports lacking a clear owner | Who is accountable for changes? |
| Consumer-specific branches | Branches per caller/module inside `shared` | Does `shared` know too much about callers? |

### 6.1. Reading Co-Change Carefully

If a PR touches `@platform/shared`, Billing, and Subscription together, there can be three causes:

- The shared package holds a policy used by both modules; this might be a valid change.
- The shared package changed an unstable internal API, forcing consumers to adjust without business changes.
- The PR bundled unrelated work; Git co-change does not prove architectural coupling.

Classify **why co-change happened**, rather than counting commits mechanically. A change history linked to clear issues/PRs plus a consumer table is usually more valuable than context-free automated metrics.

### 6.2. Example Co-Change Matrix

| Requirement | Shared | Identity | Billing | Support | Notification |
| --- | --- | --- | --- | --- | --- |
| Change user permission rule | Edited | Edited | Edited | Edited | Possibly edited |
| Change tax rounding | Edited | No | Edited | No | No |
| Change email template | Edited | No | No | No | Edited |
| Add analytics event | Edited | Possibly edited | Possibly edited | Possibly edited | Possibly edited |

If every change touches `shared`, the package may be acting as a **coordination hub for multiple owners**. Yet if an authorization rule change legitimately impacts every consumer of the authorization contract, that may be expected. Distinguish **consumers affected by a contract** from **consumers affected because the package bundles unrelated things**.

## 7. Example Change: Updating Renewal Policy

Suppose the requirement is: **"When a subscription is paused, do not automatically bill the next renewal period; keep prior payment history intact."**

In the old `shared` package, there is:

~~~typescript
// packages/shared/src/billing/calculateRenewal.ts
export type Subscription = Readonly<{
  id: string;
  status: "ACTIVE" | "PAUSED" | "CANCELLED";
  monthlyFeeVnd: number;
}>;

export function calculateRenewal(
  subscription: Subscription
): number {
  return subscription.monthlyFeeVnd;
}
~~~

Identity, Support, Analytics, and Notification do not need to know renewal calculations, yet `shared` exports this function. Later, consumers may start calling it directly simply because it is "already there."

A superficial fix adds a conditional:

~~~typescript
export function calculateRenewal(
  subscription: Subscription
): number {
  if (subscription.status === "PAUSED") return 0;
  return subscription.monthlyFeeVnd;
}
~~~

This keeps consumers calling the same calculation, yet places **renewal policy** in a shared package already carrying many responsibilities. It also conflates **not billing this period** with **a period costing 0**, whereas the system might need a "skipped/paused" state and reason.

### 7.1. Move Policy Back to the Owning Module

Billing/Subscription (depending on defined domain boundaries) should own renewal rules. A small port/contract for the use case could be:

~~~typescript
type RenewalDecision =
  | Readonly<{ kind: "CHARGE"; amountVnd: number }>
  | Readonly<{ kind: "SKIP"; reason: "PAUSED" | "CANCELLED" }>;

interface RenewalPolicy {
  decide(subscription: Subscription): RenewalDecision;
}

class DefaultRenewalPolicy implements RenewalPolicy {
  decide(subscription: Subscription): RenewalDecision {
    if (subscription.status === "PAUSED") {
      return { kind: "SKIP", reason: "PAUSED" };
    }
    if (subscription.status === "CANCELLED") {
      return { kind: "SKIP", reason: "CANCELLED" };
    }
    return {
      kind: "CHARGE",
      amountVnd: subscription.monthlyFeeVnd
    };
  }
}
~~~

This example assumes `ACTIVE` is charged and `PAUSED/CANCELLED` are skipped. Actual rules may differ—for example, cancellation effective at period end, prorated pauses, or partial fees—and must be confirmed with the domain owner. **The key point is that Billing/Subscription owns the semantics**, rather than `shared` making the decision itself.

### 7.2. Consumers Receive Only Meaningful Results

~~~typescript
class RenewalJob {
  constructor(private readonly policy: RenewalPolicy) {}

  async run(subscription: Subscription): Promise<void> {
    const decision = this.policy.decide(subscription);
    if (decision.kind === "SKIP") {
      // Record skipped per use-case contract if needed.
      return;
    }
    // Invoke payment flow with the decided amountVnd.
  }
}
~~~

The job orchestrates, while the policy decides. Identity does not need to import `RenewalPolicy`; Support can simply read subscription status via a stable query contract. This reduces **cross-domain business coupling**.

## 8. Decomposing a Shared Library by Owner and Capability

You do not have to split every file into its own package. Start with **groups of responsibilities with distinct owners and lifecycles**:

~~~text
packages/
  platform-observability/
    logging/
    tracing/
  platform-clock/
    Clock.ts
  platform-money/
    Money.ts
    Currency.ts
  identity/
    domain/
      UserId.ts
      PermissionPolicy.ts
    application/
      AuthorizationPort.ts
  billing/
    domain/
      TaxPolicy.ts
      Invoice.ts
    application/
      PricingCalculator.ts
      RenewalPolicy.ts
  notification/
    application/
      NotificationPort.ts
    infrastructure/
      EmailAdapter.ts
  analytics/
    contracts/
      AnalyticsEvent.ts
~~~

This is an illustrative naming layout, not a requirement that every system use this exact number of packages. A modular monolith can use **module/folder boundaries** within a single deployable; you do not need to extract microservices just to fix a shared library.

### 8.1. Put Types Back with Their Owners

A type belonging to Identity should not live in `shared` merely because Billing also needs to check users. Billing can:

- Depend on a **public contract** published by Identity, if semantics genuinely belong to Identity.
- Define a **port Billing needs** and write an adapter translating from Identity's model to Billing's model.
- Store a minimal snapshot/reference per contract, rather than importing the full `User` aggregate.

Choose direction based on **dependency direction and ownership**, not import convenience.

### 8.2. When Should Primitives Stay in Platform Packages?

Types such as `Result<T, E>`, `Clock`, or `Money` can be shared if semantics are agreed upon. Even `Money` requires care:

- Which currency codes and rounding rules apply?
- Are negative amounts permitted?
- Are amounts stored in major or minor units?
- Do domains agree on taxes, discounts, and fees?

You can share the **representation of money** while keeping **tax policies, pricing policies, and billing rules** inside business modules. Do not let a primitive package turn into a home for every money-handling function.

## 9. Dependency Direction: Consumers Depend on Contracts, Not Internals

A clear module boundary typically has:

- A small, versioned, documented **Public API**.
- **Internal implementations** that consumers cannot import directly.
- Dependencies pointing toward stable contracts or ports defined in the right place.
- Adapters translating models between bounded contexts.

~~~mermaid
flowchart LR
  subgraph BILLING["Billing module"]
    BC["Billing use case"]
    BP["Billing-owned port"]
    BA["Billing adapter"]
    BC --> BP
    BA --> BP
  end
  subgraph IDENTITY["Identity module"]
    IA["Identity public contract"]
    II["Identity implementation"]
    IA --> II
  end
  BA --> IA
~~~

The diagram shows Billing using an adapter to connect to Identity's contract; Identity details do not bleed into Billing's domain. Depending on architecture, ports can sit on the consumer side (hexagonal) or on a provider with a stable public API. What matters is **avoiding circular dependencies** and preventing a shared package from holding logic for both.

### 9.1. Shared Must Not Import Consumers Back

A warning sign to investigate:

~~~typescript
// packages/shared/src/permission.ts
import { BillingAccount } from "../../billing/src/BillingAccount";

export function canUseFeature(account: BillingAccount): boolean {
  return account.plan === "PRO";
}
~~~

The shared package now knows Billing's internal model. If Billing imports `shared`, this can form a **cycle** or force complicated build orders. A policy serving only Billing belongs in Billing; if Identity needs a decision, publish an appropriate contract instead of importing backward.

### 9.2. Do Not Put Interfaces in `shared` Just to Dodge Cycles

Fixing a cycle by moving every interface into `shared/contracts` may only **relocate the dependency cycle physically**. Ask:

- Who is the consumer of the interface?
- Who defines the behavior the caller needs?
- Who is responsible for changing the contract?
- Can the provider implement the contract without knowing consumer details?

In Ports and Adapters, interfaces typically live near the **use case that needs them**; a public provider API can be owned by the provider. There is no rule that every interface must reside in a central package.

## 10. API Surface and Release Coupling

A shared package becomes a hub when its **API surface is wide and changes uncontrollably**:

- Barrel exports exposing every internal file.
- Consumers depending on concrete types instead of contracts.
- No deprecation policy.
- A breaking change for one group forcing every consumer to bump versions.
- No package categorization by capability or release cadence.

### 10.1. Controlling Public Exports

Instead of:

~~~typescript
// Overly wide public barrel
export * from "./identity/internal/PermissionCache";
export * from "./billing/internal/TaxRuleRepository";
export * from "./notification/internal/EmailTemplateCompiler";
export * from "./analytics/internal/SegmentQuery";
~~~

publish intentional contracts in each module:

~~~typescript
// billing/src/public-api.ts
export type { InvoiceSummary } from "./contracts/InvoiceSummary";
export type { BillingAccountReference } from "./contracts/BillingAccountReference";
~~~

This public API exports only stable query contracts; it does not expose `TaxRuleRepository` or cache implementations. The filename `public-api.ts` does not protect import paths on its own. Build tools/linters/package exports must **block deep imports** into internal folders.

### 10.2. Versioning and Compatibility

Changes in a shared package can include:

| Change Type | Suggested Handling |
| --- | --- |
| Add optional field with safe default | Verify semantics and consumer parsing |
| Add new export without altering old contracts | Minor version if using SemVer |
| Rename/remove public method | Deprecation, migration, and major version |
| Change postconditions without changing signature | Can be a behavioral breaking change |
| Change types while wire format stays identical | Check compile-time consumers and runtime serialization |
| Change event schema | Version contracts/events, test consumer compatibility |

**SemVer alone does not guarantee behavioral compatibility.** A method keeping the same signature yet returning stale data or changing rounding can still break consumers. Contract tests and release notes remain necessary.

### 10.3. Independent Releases Do Not Excuse Skipping Compatibility

Splitting packages to release independently only helps if contracts can be versioned and consumers know how to handle changes. If Billing ships a breaking API while Notification calls it directly, splitting packages does not keep Notification safe. You still need **compatibility windows, deprecations, and consumer tests**.

## 11. Assessing Change Blast Radius

**Blast radius** is the scope of modules, data, runtimes, or consumers potentially impacted by a change. Shared hubs can make this scope larger than expected.

### 11.1. A Qualitative Assessment Model

For each change, record:

| Aspect | Impact Area to Inspect |
| --- | --- |
| Direct consumers | Modules directly importing the changed API |
| Transitive consumers | Modules depending via intermediate packages |
| Runtime contracts | JSON/event/API/DB schemas |
| Release pipeline | Packages needing publish, consumers needing bumps |
| Operational behavior | Latency, retries, caching, permissions, data retention |
| Ownership | Teams accountable for review, rollback, and incidents |

Do not collapse these factors into a single score. A package with 20 consumers where a change only adds an export affecting no existing callers has a low blast radius; changing the postconditions of `hasPermission()` can have security impact across every flow.

### 11.2. Blast Radius Examples

| Change | Direct Consumers | Primary Risk |
| --- | --- | --- |
| Change an unexported internal date-formatting helper | Possibly none | Build or internal tests |
| Change `User.isActive` semantics | Identity, Billing, Support, Notification | Permissions and business states |
| Change `TaxPolicy` in `shared` | Billing, Subscription, possibly Support/Analytics | Incorrect pricing or reports if policy imported directly |
| Change `AnalyticsEvent` schema | Event producers and consumers | Lost events, parse failures, incompatible replays |
| Compatible logging API upgrade | Many modules | Version/build cost, usually lower than domain risk |

Distinguish **technical blast radius** (having to rebuild/publish) from **behavioral blast radius** (business outcomes may change). The two may not coincide.

## 12. Testing Module Boundaries

After decomposition, tests must protect **contracts and dependency direction**.

### 12.1. Unit Tests for Policy in the Right Module

~~~typescript
type SubscriptionStatus = "ACTIVE" | "PAUSED" | "CANCELLED";

type Subscription = Readonly<{
  id: string;
  status: SubscriptionStatus;
  monthlyFeeVnd: number;
}>;

type RenewalDecision =
  | Readonly<{ kind: "CHARGE"; amountVnd: number }>
  | Readonly<{ kind: "SKIP"; reason: "PAUSED" | "CANCELLED" }>;

function decideRenewal(subscription: Subscription): RenewalDecision {
  if (subscription.status === "PAUSED") {
    return { kind: "SKIP", reason: "PAUSED" };
  }
  if (subscription.status === "CANCELLED") {
    return { kind: "SKIP", reason: "CANCELLED" };
  }
  if (
    !Number.isSafeInteger(subscription.monthlyFeeVnd) ||
    subscription.monthlyFeeVnd < 0
  ) {
    throw new Error("Invalid monthly fee");
  }
  return {
    kind: "CHARGE",
    amountVnd: subscription.monthlyFeeVnd
  };
}
~~~

This function is an illustrative policy for the subscription-owning module. Its tests belong in that module, not in `shared` merely because multiple flows might invoke it. In production, clarify whether `CANCELLED` skips the current period and whether a zero fee is valid.

### 12.2. Contract Tests for Public APIs

Suppose Billing exposes a query contract:

~~~typescript
type InvoiceSummary = Readonly<{
  invoiceId: string;
  totalVnd: number;
  currency: "VND";
}>;

interface InvoiceSummaryReader {
  findSummary(invoiceId: string): Promise<InvoiceSummary | null>;
}
~~~

Contract tests should verify:

- Nonexistent IDs return the promised not-found state.
- Amounts, currencies, and field names preserve the schema.
- Consumers do not need to import concrete repositories or ORM entities.
- Error mapping and access rights are preserved when swapping adapters.

Consumer tests can verify responses via real adapters or contract mocks; do not simply mock every method to mirror internal implementation and conclude the boundary is safe.

### 12.3. Architecture Fitness Functions: Blocking Bad Imports

You can use ESLint, dependency-cruiser, Nx boundaries, or a dependency-checking script to ensure:

- `identity/domain` does not import `billing/infrastructure`.
- `billing/domain` does not import a `shared` package containing notification workflows.
- Consumers import only another module's public entrypoint.
- No cycles exist between domain modules.
- Platform packages do not depend back on application modules.

Illustrative rules:

~~~text
Allowed:
  billing/application -> billing/domain
  billing/infrastructure -> billing/application
  billing/infrastructure -> identity/public-api
  billing/domain -> platform/money

Forbidden:
  billing/domain -> notification/infrastructure
  identity/domain -> billing/domain
  platform/shared -> billing/domain
  support -> billing/internal/*
~~~

These are **illustrative dependency rules** to be adapted to your real architecture. You cannot force one identical direction across every layer in systems using modular monoliths, plugins, or event-driven integration; the goal is **intentional, cycle-free dependencies**.

### 12.4. Testing Goes Beyond "No Forbidden Imports"

A module might never import Billing directly yet still call an endpoint or read an altered event contract. Alongside static architecture tests, maintain:

- API/event contract tests.
- Cross-module-boundary integration tests.
- Schema/data migration tests.
- Compatibility tests for supported versions.
- Failure tests for timeouts, retries, duplicate events, and authorization.

## 13. Incremental Refactoring: From Common Bucket Back to Owning Modules

Do not relocate the entire package in one massive PR. A safer roadmap:

1. **Take inventory**: exports, consumers, dependency graph, owners, and change frequency.
2. **Classify APIs**: platform primitives, shared kernels, domain policies, adapters, internal helpers.
3. **Pick one high-risk group**: for example, `TaxPolicy` directly imported by multiple modules.
4. **Identify the new owner**: Billing owns the policy, or an approved context owns the contract.
5. **Create the new API/port** in the target module with clear semantics.
6. **Write contract tests** for current behavior and compatibility.
7. **Provide a temporary adapter/facade** if external consumers cannot migrate immediately.
8. **Migrate consumers one by one**; remove deep imports and package-specific branches.
9. **Block the legacy dependency** with lint/build rules once migration is safe.
10. **Deprecate and remove old exports** after the transition window.
11. **Re-measure blast radius/co-change** using a new requirement.

### 13.1. Expand–Migrate–Contract

~~~mermaid
flowchart LR
  A["Expand: add module-owned contract"] --> B["Migrate: move consumers by group"]
  B --> C["Observe: contracts, telemetry, errors"]
  C --> D["Contract: deprecate legacy API"]
  D --> E["Remove: drop old exports and dependencies"]
~~~

During the transition, both APIs coexist. That carries cost; set **deadlines, owners, and removal criteria** so temporary adapters do not become a new shared hub.

### 13.2. Compatibility Facade Example

~~~typescript
// Legacy API kept temporarily for unmigrated consumers.
/** @deprecated Use the Billing module's RenewalPolicy contract. */
export function calculateRenewal(
  subscription: LegacySubscription
): number {
  const decision = billingRenewalPolicy.decide(
    mapLegacySubscription(subscription)
  );
  return decision.kind === "CHARGE"
    ? decision.amountVnd
    : 0;
}
~~~

This is only safe if the old API **already promised to return a number where `0` is compatible with callers**. If `0` previously meant free while the new logic means `SKIP`, the facade could preserve a semantic bug. In that case, **version the API or migrate callers first** instead of hiding the difference behind `0`.

### 13.3. Moving Types Is Not Moving Data

Moving `Invoice` from `shared` into Billing may leave DB schemas or serialized events using old names. Separate:

- Moving source types and imports.
- Changing JSON/event/database schemas.
- Migrating persisted data.
- Version compatibility for external consumers.

Do not change schemas merely because TypeScript files moved. Conversely, do not assume schemas stayed untouched if renaming types affected serializers.

## 14. When Should You Keep a Shared Library?

The goal is not to delete every shared package. There are good reasons to keep one.

### 14.1. Technical Primitives with Stable Semantics

Examples:

- `Clock` interface for testing and time sources.
- Logging/tracing contracts.
- `Result<T, E>` or base error types if standardized system-wide.
- Serialization primitives carrying no domain policy.

They should have small APIs, no dependencies on business modules, and clear owners/versions.

### 14.2. Co-Owned Shared Kernels

If two bounded contexts genuinely share a concept and accept changing together, a shared kernel can cut duplication. Require:

- An explicit list of models inside the shared kernel.
- Cross-team review processes.
- Cross-context compatibility tests.
- Clear versioning/deprecation.
- A mechanism to resolve semantic disagreements.

If one team keeps adding fields to serve another context, consider **ACLs/adapters or local models** instead of letting the shared kernel swell.

### 14.3. Public Plugin/Platform Contracts

A platform may need public interfaces for plugins to implement. Keep a shared package when it serves as a **stable extension contract**. Do not put a single plugin's logic into the core contract; use specific capabilities or versioned extension points.

### 14.4. Avoiding Duplicate Code at the Right Level

If two modules share the same pure algorithm and the same semantics, you can:

- Place the helper in a small technical package with tests and an owner.
- Keep separate implementations if owners may diverge independently and duplication poses low risk.
- Use contract tests to verify both implementations maintain matching behavior without forcing a shared dependency.

**DRY does not mean every similar snippet belongs in the same package.** Two identical snippets today may belong to two different policies and evolve for different reasons.

## 15. Traps When Splitting a Shared Library

### Trap A — Splitting `shared` into Dozens of Tiny Packages

Turning every file into a package creates versioning, build, and dependency overhead. Group by **capability, cohesion, and owner**, not file count.

### Trap B — Creating a New Shared Library with a Different Name

Renaming `@platform/shared` to `@common/core` while still keeping `TaxPolicy`, `Notification`, and `UserPermission` does not solve ownership. A new name does not create new boundaries.

### Trap C — Copying Code into Modules Without Checking Semantics

Copying helpers blindly creates Duplicate Code. Before sharing or copying, verify **whether the rules are truly identical**; if they differ, separate policies and tests by domain.

### Trap D — Splitting Packages While Keeping Circular Dependencies

Billing imports Identity; Identity imports Billing via another contract. Renaming packages does not break cycles. Define explicit public contracts and dependency direction.

### Trap E — Putting Every Interface into a `contracts` Package

A central `contracts` package can turn into a second hub if every module must request edits there. Interfaces belong with the **consumer needing them or the provider publishing them**, per your architecture and ownership.

### Trap F — Using One DTO Across Every Bounded Context

API DTOs, domain entities, persistence models, and analytics projections have different lifecycles. Sharing a single `User` or `Invoice` lets changes in one context ripple across others. Use adapters/mappings when needed.

### Trap G — Introducing Breaking Changes Without Migration

Removing exports or altering postconditions breaks plugins/consumers. Use deprecations, versions, compatibility adapters, and consumer tests.

### Trap H — Shared Package Knowing Specific Consumers

Branches like `if (caller === "SUPPORT")` inside `shared` signal consumer policies have leaked into the hub. Move decisions back to owners or design explicit capabilities.

### Trap I — Moving Logic to Owning Modules While Forgetting Transactions

Billing may need to update an invoice and emit an event. When separating Notification/Analytics, do not assume a database transaction rolls back already-sent events. Consider outbox, idempotency, and reconciliation.

### Trap J — Sharing Primitives Without Aligning Semantics

Two modules both use `Money`, yet one stores minor units and the other stores major units; or one uses negatives for refunds and the other forbids them. Sharing a type name does not guarantee compatibility.

### Trap K — Banning Usage Based on Consumer Count

A foundational platform package having many consumers is normal. Use co-change, volatility, ownership, and blast radius to judge risk.

### Trap L — Running Only Unit Tests

Package unit tests can pass while consumers break on deep paths, API schemas, or event versions. Boundary contract/integration tests are essential.

### Trap M — Extracting Microservices to Fix One Package

Module boundaries are not deployment boundaries. A modular monolith can maintain solid package boundaries without networks, distributed transactions, or extra service operations.

### Trap N — Keeping Temporary Adapters Indefinitely

Compatibility facades can be necessary, yet must have an owner, deprecation date, usage metrics, and removal criteria. Otherwise they become permanent legacy APIs.

## 16. Connections to Other Code Smells

| Smell | How a Shared Hub Causes It to Appear | Diagnostic Question |
| --- | --- | --- |
| **Shotgun Surgery** | One policy change in `shared` forces multiple modules to edit | Is a decision duplicated or is the API overly volatile? |
| **Duplicate Code** | Consumers copy helpers because shared contracts do not fit | Do the logics share semantics and owner? |
| **Feature Envy** | A shared helper deeply inspects one module's model | Does that behavior belong in that module? |
| **Large Class** | One package/class bundles multiple capabilities and policies | Are there distinct reasons to change, owners, and release cadences? |
| **Long Method** | Shared services accumulate branches per consumer | Should use cases/policies be split by responsibility? |
| **Middle Man** | Shared wrappers merely forward another module's API | Do they actually protect compatibility or real boundaries? |
| **Inappropriate Intimacy** | Consumers import internal types of `shared` and other domains | Could smaller public contracts be used? |
| **Inconsistent Interfaces** | Shared types group behaviors with differing semantics | Can consumers swap implementations without type checks? |
| **Parallel Inheritance Hierarchies** | Each domain type drags along a companion class in `shared` | Are axes of change rigidly coupled? |
| **Global Data** | Shared singletons hold mutable tenant/user/current policy | Is state improperly shared across requests? |
| **Speculative Generality** | `Common` packages hold abstractions for nonexistent future needs | Is there a real consumer/behavior proving value? |

Not every shared-library issue is a class-level code smell. A package can be an **architectural smell** due to dependency direction or ownership, even when every function is short and tests pass.

## 17. Shared Library Evaluation Exercises

For each scenario, determine **(1) consumers and dependencies, (2) rule owner, (3) evidence of whether it is an oversized hub, (4) what to keep vs. split, and (5) required tests**.

### Scenario A — Shared Contains `Money`, `Clock`, and `TaxPolicy`

Twenty modules import a package holding `Money`, `Clock`, and `TaxPolicy`. `Money`/`Clock` are stable; `TaxPolicy` changes monthly with Billing, forcing every module to bump versions.

**Hint:** Do not delete all of `shared`. Keep stable primitives if semantics are shared; move `TaxPolicy` to Billing or an appropriate public contract. Measure co-change and version bumps before/after.

### Scenario B — Notification Helper Used by Every Module

`Shared` contains `sendNotification(user, template, channel)` with `if` branches per consumer and varying retry logic.

**Hint:** Determine whether Notification owns sending capability. Consumers should call a `NotificationPort`/public API; retry policies, templates, and channels belong to Notification. Test idempotency, error mapping, and contracts.

### Scenario C — Shared `User` Type Between Identity and Support

Support only needs `userId`, `displayName`, and `status`, yet imports the full `User` aggregate containing password metadata and permission policies.

**Hint:** Publish a minimal query/read model or an adapter translating Identity's contract to Support's model. Do not share the entire aggregate when consumers do not need it.

### Scenario D — Analytics Event Emitted by Multiple Modules

All modules import a shared `AnalyticsEvent`. The event schema is versioned with an owner; producer/consumer contract tests exist.

**Hint:** This can be a valid shared contract. Keep schemas/versions clear and prevent the Analytics package from absorbing producer domain policies.

### Scenario E — Shared Package Has Only Three Consumers Yet Always Releases Together

Every change to `calculateRenewal()` forces all three consumers to bump versions and deploy together even though two consumers only use `formatDate()`.

**Hint:** This is meaningful release coupling. Split packages/capabilities by lifecycle or public API; do not ignore the risk because consumer count is small.

### Scenario F — Logging Package with 40 Consumers

The package provides only stable logging/tracing interfaces, contains no domain types, and follows a compatibility policy.

**Hint:** High fan-in can be right. Monitor breaking behaviors and performance, without splitting solely to lower import counts.

### Scenario G — Shared Imports Billing for Permission Checks

A shared permission helper takes a concrete `BillingAccount`; Billing also imports `shared`.

**Hint:** Risk of circular dependencies and wrong ownership. Move the policy to Billing if it is a Billing rule; if Identity owns authorization, publish a contract and use adapters/small references.

### Scenario H — Splitting Shared into 15 Packages Still Versioned Together

The new packages depend on one another and a small change still requires publishing all of them.

**Hint:** Physical splitting did not create independence. Inspect the package graph, release pipeline, API coupling, and dependency direction; merge packages sharing an owner if warranted.

### Scenario I — Shared `Money` with Differing Semantics

Billing uses integer VND; Analytics uses decimals for averages; Support only formats currency strings.

**Hint:** You can share currency/formatting contracts or a value object if agreed; do not force one representation onto every use case. Adapters/query models may fit better.

### Scenario J — One Module Needs to Modify a Shared Contract

Billing needs to add `taxPolicyVersion` to the public invoice API; Support does not use the field, yet its consumer SDK must rebuild.

**Hint:** This can be valid API coupling if Billing owns the invoice contract, though package release granularity should be reviewed. Separate Billing APIs from common packages if frequent changes in one module drag unrelated consumers.

### Scenario K — Identical Code, Different Owners

Identity and Subscription both have an active-status check helper with identical code yet different semantics: active user vs. active subscription.

**Hint:** Do not merge solely because the code looks identical. Check definitions, lifecycles, and postconditions; duplication may be intentional to preserve domain independence.

### Scenario L — Shared Kernel Co-Owned by Two Teams

Two contexts share `TenantId` and its validation contract; they have joint reviews, versioning, and contract tests.

**Hint:** A shared kernel can be valid here. Watch governance and semantic drift; if one context needs its own variant, map at the boundary rather than expanding `shared` indefinitely.

## 18. Before/After Refactoring Evaluation Template

~~~text
Suspect package:
- @platform/shared

Consumers:
- Identity
- Billing
- Subscription
- Support
- Analytics
- Notification

Export groups:
- Platform primitives:
- Shared kernel:
- Domain policies:
- Adapters/integrations:
- Internal helpers:

Current evidence:
- Fan-in:
- Fan-out:
- Co-change:
- Release coupling:
- Public API surface:
- Circular dependencies:
- Consumer-specific branches:
- Owner of each export:

Verification change request:
- Description:
- Rule owner:
- Legitimately affected consumers:
- Expected logic edit locations:
- Contracts/migrations/tests needing updates:

Decisions:
- Keep:
- Move:
- Extract public contract:
- Deprecate:

Post-refactor outcome:
- Migrated consumers:
- Remaining internal imports:
- Decision-making locations count:
- Co-change/release coupling:
- Tests/fitness functions:
- Remaining risks:
~~~

This template keeps reviews verifiable. If co-change cannot be measured or PR history is too short, record **no data available** rather than inventing numbers.

## 19. Applying This in a Real Project

1. **Select a suspect package** based on multiple signals, not just the name `shared` or consumer count.
2. **Read public APIs and dependency graphs**; identify direct/transitive consumers and deep imports.
3. **Inventory each export**: capability, semantics, owner, volatility, release cadence.
4. **Analyze change history**: which changes forced unrelated consumers to bump versions or alter logic?
5. **Distinguish platform primitives, shared kernels, and domain policies**; do not lump them together.
6. **Pick a real change request** to predict blast radius and decision points.
7. **Design target boundaries**: module-owned contracts, ports, adapters, public APIs, and versioning.
8. **Write contract/architecture tests** before migrating consumers.
9. **Migrate consumer groups** via expand–migrate–contract, keeping compatibility where needed.
10. **Block deep imports/cycles** with appropriate tooling or build rules.
11. **Re-measure** fan-in/fan-out, co-change, release coupling, logic owner counts, and incidents.
12. **Validate with a second requirement** to avoid overfitting the design to the first case.

Do not split packages if boundaries remain unclear or conversion costs exceed benefits. Start with **smaller public APIs, clearer owners, and banning internal path imports**, then move domain policies incrementally.

## 20. Final Checklist

- [ ] Have I checked whether the shared library provides **one cohesive capability** or bundles disparate domain policies?
- [ ] Does every export have a clear **owner and reason to exist**?
- [ ] Does high fan-in come with high co-change, release coupling, or blast radius?
- [ ] Do consumers deep-import internal paths or concrete internal models of other modules?
- [ ] Does the shared package import consumers back or form circular dependencies?
- [ ] Is the public API controlled, versioned, and backed by a deprecation policy?
- [ ] Do shared types share **identical semantics**, not merely identical names or shapes?
- [ ] Are domain policies placed in owning modules rather than sitting in `common` for import convenience?
- [ ] Are there consumer-specific branches or flags inside `shared`?
- [ ] Does any shared kernel have real governance and co-owners?
- [ ] Can stable primitives stay while volatile domain policies move out?
- [ ] Do ports/adapters protect dependency direction without leaking implementations?
- [ ] Do contract tests, consumer tests, and architecture fitness functions protect boundaries?
- [ ] Does migration include expand–migrate–contract, compatibility windows, and removal criteria?
- [ ] Are transactions, events, retries, and idempotency handled properly when separating modules?
- [ ] Does a new change request show **fewer duplicated decisions and fewer unrelated consumers dragged along**?
- [ ] Does the post-refactor design avoid creating another common hub or an explosion of tiny packages?

**Key takeaway:** A good shared library is not one with few consumers; it is one with **a single responsibility, clear contracts, and a clear owner**, even when many modules use it. When it accumulates multiple domain policies, heavy co-change and release coupling, and becomes a conduit for consumers importing each other's internals, re-examine the boundaries. Keep intentional primitives and shared kernels; return policies to owning modules; connect through ports, adapters, and public contracts. Verify with **dependency graphs, change history, tests, and a fresh requirement**. The goal is to shrink blast radius and scattered decisions while preserving semantics, compatibility, and each module's deployability.
