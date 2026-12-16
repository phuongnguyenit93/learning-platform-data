# Putting Everything Shared Into One Giant Library

A shared library helps multiple modules reuse code, yet stuffing everything used in two or more places into a single large package creates a centralized dependency bottleneck. The package may start with a few small data types and utilities, then gradually accumulate DTOs, domain models, database entities, HTTP helpers, loggers, validators, enums, client SDKs, and unrelated functions.

As a result, many modules end up depending on the same library even when they use only a tiny slice. A change in one capability can force unrelated modules to bump versions, update code, or redeploy. The shared package turns into a magnet for unrelated reasons to change and a source of widespread coupling.

The mistake is not code reuse itself. The problem is using "used in more than one place" as the sole criterion for grouping components behind one boundary. An abstraction should be shared only when consumers genuinely need the same stable contract, share the same semantics, and have clear ownership.

This lesson explains why an oversized shared library increases coupling, how to distinguish a valuable shared library from a shared dumping ground, how to organize packages by capability and ownership, and how to split a library safely while preserving healthy reuse.

## 1. Identifying an Oversized Shared Library

### 1.1. One Package Holding Many Unrelated Responsibilities

A shared library often grows like this:

~~~text
shared/
  models/
    Customer.ts
    Order.ts
    Payment.ts
    Inventory.ts
  dto/
    ApiRequest.ts
    ApiResponse.ts
    ReportRow.ts
  database/
    BaseEntity.ts
    QueryBuilder.ts
  http/
    HttpClient.ts
    RetryPolicy.ts
  logging/
    Logger.ts
  validation/
    Validation.ts
  utils/
    DateUtils.ts
    StringUtils.ts
  constants/
    Status.ts
    ErrorCodes.ts
~~~

These pieces do not necessarily change for the same reason. Domain models, HTTP transport, database mapping, report DTOs, and string utilities follow different lifecycles. Putting them in one package binds consumers to a single release and compatibility unit.

A library with multiple folders is not automatically oversized. What matters is whether its contents share semantics, ownership, rate of change, and a cohesive public contract.

### 1.2. Signs in Source Code and the Build Graph

Warning signs worth investigating:

| Sign | Potential Risk |
|---|---|
| Every module depends on `shared` | Shared components cannot evolve independently |
| Consumers import unrelated subpackages | Package boundaries do not reflect capabilities |
| A small edit forces many modules to bump versions | Release coupling rises |
| Package drags in database, HTTP, and logging when consumer only needs types | Dependency graph bloats |
| `shared` imports business modules back | Dependency cycles or ambiguous ownership emerge |
| Multiple teams edit the same package | Contention over ownership and releases |
| Many APIs exist solely for legacy consumer compatibility | Package accumulates historical baggage and resists simplification |
| Nobody can delete a helper because consumer usage is unknown | Poor dependency visibility |
| Shared package holds both internal entities and public DTOs | Internal representations leak outward |

Verify these signs using the dependency graph, code search, package manifests, change history, and actual deployment topology.

### 1.3. The Shared Library Becomes a Central Coupling Hub

Suppose Checkout, Reporting, and Customer Support all depend on a `Common` package. Checkout only needs `OrderSummary`, Reporting needs `ReportDateRange`, and Customer Support needs `CustomerContact`. When `Common` bumps its major version due to an HTTP API change, all three modules may have to handle a release even though only one consumer is directly affected.

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> COMMON[Common Library]
    REPORTING[Reporting] --> COMMON
    SUPPORT[Customer Support] --> COMMON
    COMMON --> HTTP[HTTP Client]
    COMMON --> DB[Database Toolkit]
    COMMON --> DOMAIN[Shared Domain Models]
~~~

The `Common` package acts both as a shared dependency and as a conduit pulling in transitive dependencies that some consumers never use. Changes inside `Common` can impact builds, version resolution, and deployments across otherwise separate modules.

### 1.4. Distinguishing a Large Library from a Cohesive Multi-Feature Library

A package with many APIs can still make sense if they belong to the same capability. For instance, a money library may contain `Money`, `Currency`, rounding policies, and parsers because they collectively protect one domain concept.

Conversely, a small package containing HTTP retry, report formatting, and permission checks still lacks cohesion.

Evaluate with these questions:

- Do the contents serve one clear purpose?
- Do they serve the same group of consumers?
- Do they share an owner and versioning policy?
- Does a typical change update related items together?
- Can consumers depend only on what they actually need?
- Can the package be described as one cohesive capability or contract?

## 2. Why Grouping Everything Shared Increases Coupling

### 2.1. Code Reuse Confused with Contract Reuse

Two modules needing similar-looking data may not share business semantics.

For example, Checkout needs a shipping address; Customer Support needs a contact address; Reporting needs a normalized address for grouping data. All three share similar fields yet follow different rules:

- A shipping address requires delivery eligibility and carrier instructions.
- A contact address may not require a recipient name or postal code.
- A reporting address may be an immutable point-in-time snapshot.

Sharing a single `CustomerAddress` and continually adding fields for each consumer binds every module to the same schema and change cadence.

Minor DTO duplication is not inherently bad. When two models carry different semantics and lifecycles, keeping them separate reduces coupling far more than forcing reuse.

### 2.2. Changing One Part Impacts the Whole Package

Packages are normally built, versioned, and published as a unit. If one API introduces a breaking change, all consumers of the package may need to upgrade or remain pinned to older versions.

Even when package managers support subpath exports, a single package still often shares:

- One release cycle.
- One compatibility policy.
- One dependency set.
- One owner or release pipeline.
- One combined security and licensing review surface.

When capabilities evolve at different speeds, bundling them under one release increases coordination overhead.

### 2.3. Transitive Dependencies Spread to Consumers That Do Not Need Them

For instance, a consumer needs only `Money`, yet `Common` also depends on an ORM, an HTTP client, and a cloud provider SDK. Depending on packaging and ecosystem rules, those dependencies enter the consumer's graph or complicate installation, audits, and builds.

~~~text
Checkout
  -> common
      -> money-types
      -> orm-toolkit
      -> http-client
      -> cloud-sdk
~~~

Checkout uses neither the ORM nor the cloud SDK, yet bears a bloated dependency graph—raising risks of version conflicts, CVEs, license issues, and startup/runtime footprint.

### 2.4. Ownership Becomes Ambiguous

When multiple teams contribute to one `Common` package, who owns API decisions, versioning, and deprecation quickly blurs.

One team may want to modify an enum for its use case while another needs stability to avoid breaking changes. The package becomes a constant negotiation bottleneck across teams with different goals.

A package with clear ownership and a clear consumer set is far easier to govern than a package owned by "everyone."

### 2.5. A Shared Library Can Introduce Dependency Cycles

If `Common` starts with primitives and later imports domain types from Checkout or Reporting, dependencies can become circular:

~~~mermaid
flowchart LR
    CHECKOUT[Checkout] --> COMMON[Common]
    COMMON --> REPORTING[Reporting]
    REPORTING --> CHECKOUT
~~~

A foundational library should not know about its consumers. Once a shared package depends back on application modules, boundaries and dependency directions are inverted.

## 3. Choose Sharing Units by Cohesion and Ownership

### 3.1. Cohesion Matters More Than Consumer Count

Cohesion measures how well elements inside a module serve a single purpose. A good library does not need to contain only one class, but its classes should change together around one capability or contract.

For example, a `Money` package might contain:

~~~text
money/
  Money
  Currency
  MoneyParser
  RoundingMode
  MoneyFormatter
~~~

Because all elements safeguard monetary representation and currency rules, the package has clear cohesion.

In contrast, a `SharedUtils` package might contain:

~~~text
shared-utils/
  Money
  HttpRetry
  CsvExport
  PasswordPolicy
  DatabasePagination
  ImageResize
~~~

These items merely happen to be reused across modules. They share neither reasons to change nor ownership.

### 3.2. Group by Capability, Not Just Technical Layer

One way to organize contracts and capabilities:

~~~text
platform-contracts/
  money/
  identity/
  time/

order-contracts/
  OrderSummary
  OrderConfirmed

notification-contracts/
  NotificationRequest
  DeliveryStatus

reporting/
  ReportDateRange
  ReportRow
~~~

Not every folder must become a separate published package. Multiple capabilities can live in one repository provided public APIs, build boundaries, and dependency rules remain explicit.

Choose boundaries based on independent changeability and release needs. Split into separate packages only when it meaningfully reduces coupling, ownership friction, or release coordination.

### 3.3. Share Abstractions When Consumers Truly Share Needs

A shared abstraction works well when:

- Multiple consumers require the same concept or capability.
- The contract has stable semantics.
- Ownership and change authority are clear.
- Consumers do not pull in unrelated implementations.
- Changes can be managed compatibly.
- Tests verify contract semantics.

Do not create a shared package simply because two code snippets look similar today. Two implementations may be encoding different policies.

### 3.4. Avoid Premature Shared Abstractions

When two modules contain similar code, first understand why they match and who owns the rule. Until evidence confirms they share identical semantics, keeping two small implementations may be safer than premature sharing.

Premature shared abstractions often decay into bloated APIs full of flags, options, and special-case branches trying to satisfy divergent consumers.

## 4. Distinguish Types of Shared Components

### 4.1. Pure Primitives and Utilities

Small, policy-free components can often be shared safely:

- Date/time helpers with well-defined semantics.
- `Money` and `Currency` value objects.
- Standard format parsers.
- Standardized `Result` or error representation types.
- Pure encoding/decoding helpers with stable contracts.

Utilities meant for broad reuse should stay independent of frameworks and side effects. Never use a utility package as a backdoor to inject heavy dependencies into every module.

### 4.2. Domain Contracts

Domain contracts describe concepts or messages meaningful within or across bounded contexts. For example, `OrderConfirmed` is an event contract for consumers needing to know an order was confirmed.

Contracts should define:

- Field meanings.
- Compatibility rules.
- Versioning.
- Producer and consumers.
- Rules for adding or removing fields.
- Handling of unknown fields.
- Policies for sensitive data.

Never place database entities or live ORM objects in a contract package just because producers and consumers touch the same data.

### 4.3. API Clients and Adapters

HTTP clients, SDKs, database drivers, and broker adapters belong in infrastructure. Avoid putting them into a shared package that domain modules must depend on just to access a DTO type.

If multiple modules need the same adapter, share the implementation only when they genuinely share protocol and lifecycle requirements. When needs diverge, build capability-focused adapters or let modules own their own adapters.

### 4.4. DTOs and View Models

A DTO serves a specific boundary or use case. An `OrderSummary` tailored for a checkout screen is rarely ideal for financial reporting.

Separate DTOs when:

- Fields and semantics differ.
- Consumers follow different lifecycles.
- Access permissions differ.
- One consumer needs a point-in-time snapshot while another needs live state.
- Schema changes should be coordinated independently.

Avoid one giant DTO filled with dozens of optional fields serving every consumer. That couples everyone to a shared schema and blurs data meaning.

### 4.5. Configuration and Constants

Not every enum or constant belongs in a global library. An internal Checkout status belongs in Checkout. An event code exchanged between services belongs in the event contract.

Share constants only when multiple consumers commit to the same values and semantics. Avoid a `GlobalConstants` package holding every code, name, and flag across the system.

## 5. Design Packages Around Small Interfaces

### 5.1. Consumers Depend Only on the API They Need

A large package often exposes an overly broad interface:

~~~ts
interface SharedPlatform {
  findCustomer(id: string): Promise<Customer>;
  saveOrder(order: Order): Promise<void>;
  sendEmail(message: EmailMessage): Promise<void>;
  exportCsv(report: Report): Promise<Uint8Array>;
  authorizePayment(input: PaymentInput): Promise<PaymentResult>;
}
~~~

A module that only sends emails ends up depending on an API covering customers, orders, reports, and payments, exposing it to unrelated capabilities.

Split into small, focused contracts:

~~~ts
interface NotificationSender {
  send(message: NotificationMessage): Promise<DeliveryReceipt>;
}

interface OrderRepository {
  save(order: Order): Promise<void>;
}

interface PaymentAuthorizer {
  authorize(input: PaymentInput): Promise<PaymentResult>;
}
~~~

Place small interfaces where they align with consumer needs and contract ownership—they do not all belong inside one `Common` package.

### 5.2. Dependency Inversion Keeps Implementations Outside

Application modules should depend on ports aligned with use-case needs. Adapters implement ports and depend on concrete SDKs or frameworks.

~~~mermaid
flowchart TD
    APP[Checkout Application] --> PORT[Payment Authorizer Port]
    ADAPTER[Payment Provider Adapter] --> PORT
    ADAPTER --> SDK[Vendor SDK]
~~~

If Checkout imports the Vendor SDK directly, the application couples to the implementation. Keeping the adapter in a separate infrastructure module confines SDK swaps to the adapter.

### 5.3. A Facade Should Not Hide a Giant Package

Facades simplify APIs, yet a facade merely forwarding to dozens of unrelated capabilities does not reduce coupling—it simply masks the number of dependencies behind it.

A good facade offers one cohesive workflow or capability. If consumers need only a narrow slice, provide narrow ports or distinct submodules.

## 6. Example: Splitting a `Common` Package by Capability

### 6.1. Before Refactoring

Suppose a monorepo contains:

~~~text
packages/
  common/
    src/
      money/
      order/
      customer/
      payment/
      reporting/
      http/
      database/
      logging/
      index.ts
  checkout/
  reporting-app/
  support-app/
~~~

The `common` package re-exports everything from a single barrel file:

~~~ts
export * from "./money/Money";
export * from "./order/Order";
export * from "./customer/Customer";
export * from "./payment/PaymentClient";
export * from "./reporting/ReportBuilder";
export * from "./http/HttpClient";
export * from "./database/Repository";
export * from "./logging/Logger";
~~~

Consumers import from one shared namespace:

~~~ts
import {
  Money,
  Order,
  PaymentClient,
  HttpClient,
} from "@company/common";
~~~

A single module easily pulls in unrelated capabilities. Barrel exports make imports convenient without proving those items belong in the same package.

### 6.2. Map Consumers and Ownership

Before splitting, build a table:

| Component | Actual Consumers | Owner / Source of Change |
|---|---|---|
| `Money` | Checkout, Billing, Reporting | Domain/platform owner |
| Order domain model | Checkout, Order processing | Orders domain |
| Payment provider client | Checkout | Payments integration owner |
| `ReportBuilder` | Reporting app | Reporting team |
| `HttpClient` | Various adapters | Platform integration owner |
| Database repository base | Several adapters | Persistence/platform owner |
| `Logger` | Many runtime components | Observability/platform owner |

Use this mapping to define package boundaries. If two modules share only primitive shapes with different semantics, do not force them into a shared domain model.

### 6.3. After Refactoring

A cleaner structure might look like:

~~~text
packages/
  money/
    src/
      Money.ts
      Currency.ts
  order-contracts/
    src/
      OrderSummary.ts
      OrderConfirmed.ts
  payment-port/
    src/
      PaymentAuthorizer.ts
  payment-adapter/
    src/
      VendorPaymentAdapter.ts
  reporting/
    src/
      ReportBuilder.ts
  http-platform/
    src/
      HttpTransport.ts
  observability/
    src/
      Logger.ts
  checkout/
  reporting-app/
  support-app/
~~~

Checkout depends only on the packages it requires:

~~~ts
import { Money } from "@company/money";
import { OrderConfirmed } from "@company/order-contracts";
import { PaymentAuthorizer } from "@company/payment-port";
~~~

Reporting can depend on `money` and its required contracts without dragging Checkout's payment SDK or database adapters into its graph.

This is an illustrative layout. Package names and granularity must match your team structure, build pipeline, and deployment boundaries.

## 7. Managing Versions and Compatibility Across Small Libraries

### 7.1. Splitting Packages Does Not Force Independent Releases for Everything

A monorepo can contain multiple packages that still share a version or release train when packages are built and deployed together.

Small boundaries still bring clearer ownership, dependencies, and public APIs. Independent versioning is necessary only when consumers or lifecycles genuinely demand separate release cadences.

### 7.2. Establish Contract Compatibility Policies

A contract package shared by multiple consumers needs explicit rules:

- Are optional fields backward-compatible with older consumers?
- Do consumers ignore unrecognized fields?
- Can a field's meaning change while keeping its name?
- How long is the deprecation window before removing a field?
- Are schemas or APIs explicitly versioned?
- In what order do producers and consumers upgrade?

Never alter a shared schema without checking its consumers.

### 7.3. Avoid Unnecessary Version Coupling

If all packages share one lockstep version despite being unrelated, a patch to `Money` might force Reporting to bump its dependency on `Notification` even when nothing changed there. Independent package versioning, workspace protocols, or appropriate release tooling can prevent this.

At the same time, independent versioning adds governance overhead. Pick a model matched to consumer count, change frequency, and automation maturity.

### 7.4. Keep Lockfiles Under Control

Splitting packages reshapes the dependency graph. Review lockfiles to detect:

- Added or removed transitive dependencies.
- New version conflicts.
- Unused packages left behind.
- Newly introduced native dependencies or install scripts.
- Changes in security advisories or licenses.

Splitting packages will not shrink the dependency graph if every new package simply re-imports the old `Common` package.

## 8. Avoiding Duplication Without Building a Kitchen-Sink Library

### 8.1. Share Logic with Shared Semantics

When two modules genuinely follow the same rule and must stay consistent, place that rule in a shared domain capability or package.

For example, currency conversion or `Money` arithmetic can be shared when rounding rules and currency precision match.

If two modules share identical-looking code that follows different policies, keep implementations separate. Identical syntax does not prove identical semantics.

### 8.2. Use Adapters When Data Overlaps but Sources and Contracts Differ

A module can translate internal data into the DTOs each consumer requires. Instead of sharing one entity, each boundary maintains its mapper:

~~~ts
type CheckoutOrderView = {
  orderId: string;
  payableMinorUnits: number;
};

type ReportOrderRow = {
  reference: string;
  grossMinorUnits: number;
  confirmedOn: string;
};

function toCheckoutView(order: Order): CheckoutOrderView {
  return {
    orderId: order.id,
    payableMinorUnits: order.totalMinorUnits(),
  };
}

function toReportRow(order: Order): ReportOrderRow {
  return {
    reference: order.id,
    grossMinorUnits: order.totalMinorUnits(),
    confirmedOn: order.confirmedAt.toISOString(),
  };
}
~~~

Both DTOs expose related data while serving distinct consumers and lifecycles. Boundary mappers keep the domain representation encapsulated inside its owner.

### 8.3. Do Not Extract an Abstraction for Two Lines of Code

A short mapping snippet can live in two places if it encodes no shared policy and extracting it would introduce unnecessary package coupling. The coupling cost of a new dependency can outweigh minor local duplication.

Conversely, complex business rules copied across multiple places may need a single owner or contract tests to prevent drift.

Weigh:

- Logic complexity and likelihood of change.
- Semantic equivalence.
- Frequency of simultaneous edits.
- Consumer coordination overhead.
- Independent testability.

### 8.4. Use a Shared Kernel Only with Explicit Ownership

In some systems, multiple bounded contexts share a small, mutually agreed set of domain concepts managed as a shared kernel.

A shared kernel requires:

- A small, documented scope.
- Clear ownership or change-approval governance.
- Explicit compatibility rules.
- Consumer notification and cross-consumer testing.
- Discipline not to turn it into a dumping ground for every model.

Without agreement on semantics, keeping separate models per bounded context is usually safer.

## 9. Process for Splitting an Oversized Shared Library

When `Common` already has many consumers, do not move or delete everything at once. Proceed step by step:

1. **Freeze scope:** document the package, current version, and active consumers.
2. **Map the dependency graph:** inspect imports, package dependencies, runtime usage, and public exports.
3. **Assign owners:** identify the team or module responsible for each capability.
4. **Categorize elements:** domain contracts, utilities, DTOs, adapters, framework integrations, or test helpers.
5. **Group by cohesion:** cluster items sharing semantics and reasons to change.
6. **Design target packages:** pick names, public APIs, dependency directions, and version policies.
7. **Extract one small capability:** start with a piece that has clear boundaries and consumers.
8. **Move implementations:** relocate code and add adapters or compatibility re-exports if needed.
9. **Migrate consumers:** update imports and manifests batch by batch.
10. **Verify with tests:** run build, unit, contract, integration, and architecture tests.
11. **Inspect the dependency graph:** confirm consumers no longer pull unnecessary dependencies.
12. **Deprecate old APIs:** announce timelines, set deadlines, and monitor usage.
13. **Remove legacy exports:** delete only after confirming zero remaining consumers or resolved compatibility.
14. **Re-measure:** compare build graphs, release coordination, and change impact before and after.

Prioritize extracting well-bounded capabilities with fewer consumers first. Avoid spawning dozens of packages simultaneously before build, ownership, and versioning workflows are ready.

## 10. Testing and Protecting Package Boundaries

### 10.1. Enforce Dependency Direction

Add architecture rules preventing domain packages from depending on adapters or frameworks:

~~~text
Rule:
  domain-contracts
  MUST NOT depend on:
    payment-adapter
    database-adapter
    web-framework
    reporting-app
~~~

Adapters may depend on contracts; the reverse direction should be flagged. Tailor rules to your architecture and enforce them automatically in CI.

### 10.2. Contract Tests for Shared Packages

When multiple consumers rely on a contract, verify semantics with tests covering:

- Required and optional fields.
- Version and schema rules.
- Mapping and serialization.
- Handling newly added fields.
- Boundary values and unrecognized enums.
- Error representations.

Contract tests allow changing package internals safely without pulling every consumer implementation into unit tests.

### 10.3. Integration Tests for Adapters

Packages containing HTTP, database, or broker adapters need tests against real or testcontainer instances. Contract unit tests alone do not prove an adapter speaks the wire protocol properly.

Separating contracts from adapters lets each package be tested according to its responsibility.

### 10.4. Verify Real Consumers

After splitting, build all supported consumers and verify:

- No legacy import paths remain outside the compatibility window.
- No new dependency cycles were introduced.
- Small packages do not pull unwanted transitive dependencies.
- Runtime artifacts package the right libraries.
- Consumers can upgrade versions smoothly under the published policy.

## 11. When Should You Keep a Shared Library Together?

Not every shared library needs splitting. Keep it intact when:

- Contents serve a single cohesive capability.
- They share one owner and lifecycle.
- Consumers typically need them together.
- They share the same compatibility policy.
- The dependency graph is small and clean.
- Splitting would add more coordination overhead than value.

For instance, a `Money` package holding `Money`, `Currency`, and rounding policies is a solid boundary. A `PaymentContracts` package containing types and event schemas for the payment capability can also make sense.

A package does not need to be as small as mathematically possible. It needs to be cohesive enough that consumers understand what they depend on and owners can manage change cleanly.

## 12. Common Mistakes When Splitting a Shared Library

### 12.1. Creating One Package Per Class

Turning every class into its own package produces excessive manifests, versions, and dependency edges. Group by capability and ownership.

### 12.2. Splitting Folders While Keeping One Shared Release Package

Cleaner folders help readability, yet do not reduce release coupling if everything still builds, versions, and publishes as a single artifact. Clarify the practical goal of splitting.

### 12.3. Creating New Packages That Still Depend on the Old `Common`

If new packages import from `Common` to grab one type, consumers may still drag in the entire legacy dependency graph. Move needed types into appropriate small contracts or map at boundaries.

### 12.4. Sharing One DTO Across Bounded Contexts

Consumers often hold distinct semantics and access constraints. A universal DTO filled with optional fields obscures contracts and lets changes in one context impact another.

### 12.5. Putting Implementations Inside Contract Packages

Contracts should describe data and capabilities. Do not embed database clients, HTTP transport, or vendor SDKs in a package just because consumers share a type.

### 12.6. Splitting Without Assigning Owners

Many small packages with nobody accountable still suffer coordination bottlenecks. Every capability needs an owner and clear review process.

### 12.7. Deleting Old APIs Too Early

Consumers may still depend on `Common`. Use compatibility re-exports or deprecation windows as needed, track usage, and remove only once migration is complete.

### 12.8. Optimizing Package Count Instead of Change Impact

More packages do not automatically mean looser coupling. Evaluate whether consumers shed unrelated dependencies, whether changes stay narrower, and whether releases become more independent.

## 13. Shared Library Evaluation Checklist

- [ ] Does the package represent one cohesive capability and clear purpose?
- [ ] Do its components share an owner and reasons to change?
- [ ] Do consumers genuinely share semantics, not just similar-looking code?
- [ ] Are DTOs, entities, or enums from different bounded contexts mixed together?
- [ ] Does the package drag in unneeded frameworks, databases, or vendor SDKs?
- [ ] Can a consumer needing a small part depend on only that API?
- [ ] Does the public API expose internal implementations or representations?
- [ ] Do dependency directions align with abstractions and ownership?
- [ ] Are there any dependency cycles or reverse imports from shared code to consumers?
- [ ] Are versioning and compatibility policies explicitly published?
- [ ] Do contract and architecture tests protect boundaries?
- [ ] Does splitting reduce release coordination and real change propagation?
- [ ] Are owners, migration plans, and deprecation windows defined for legacy APIs?
- [ ] Were dependency graphs and build artifacts re-measured after refactoring?

**Conclusion:** An oversized shared library turns capabilities with unrelated reasons to change into a single dependency and release bottleneck. Share by semantics, cohesion, and ownership; keep contracts small; push adapters and implementations to the outside; and split packages when doing so clarifies boundaries or reduces real change impact. Good reuse is not piling similar code into one bucket—it is letting consumers rely on well-defined contracts and depend only on the capabilities they truly need.
