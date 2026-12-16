# Prematurely Abstracting for Unsubstantiated Future Changes

When designing a module, it is tempting to imagine every future possibility: tomorrow we might add a second provider, swap databases, move clouds, support multiple formats, or let customers install plugins. To prepare, teams introduce generic interfaces, factories, registries, strategies, configuration schemas, and layers of adapters right away. Yet when those variants have neither arrived nor been requested, most of the design serves speculation rather than actual requirements.

**Premature abstraction** means creating a contract or extension mechanism before having sufficient evidence of which behaviors must stay stable and which parts genuinely vary. The result is usually bloated APIs, optional parameters everywhere, complex configuration branches, and code harder to follow than a direct implementation. When real requirements eventually arrive, the early abstraction often mismatches them, forcing edits to both the interface and hypothetical implementations.

In loosely coupled design, an abstraction adds value when it protects a real collaboration boundary: a consumer needs a stable capability, a provider can change behind the contract, or a decision has distinct ownership. Not every piece of code that might someday change warrants its own interface. Distinguish observed change from imagined change, and match design complexity accordingly.

## 1. Why Premature Abstraction Increases Coupling

An abstraction is intended to reduce dependence on details. Yet an abstraction built on wrong assumptions creates a new form of coupling: every consumer and implementation must conform to the generalized model the team guessed upfront.

For instance, an application currently exports reports only as CSV. Anticipating future PDF, JSON, Excel, or email exports, the team creates a framework:

~~~ts
interface ExportContext {
  locale?: string;
  timezone?: string;
  compression?: "none" | "gzip" | "zip";
  encryptionKey?: string;
  pageSize?: "A4" | "Letter";
  delimiter?: string;
  includeMetadata?: boolean;
}

interface ExportStrategy<TOptions = unknown> {
  supports(format: string): boolean;
  validate(options: TOptions): void;
  export(data: ReportData, options: TOptions): Promise<Uint8Array>;
}

class ExportRegistry {
  private strategies: ExportStrategy[] = [];

  register(strategy: ExportStrategy): void {
    this.strategies.push(strategy);
  }

  resolve(format: string): ExportStrategy {
    const strategy = this.strategies.find(item => item.supports(format));
    if (!strategy) {
      throw new Error("Unsupported format");
    }
    return strategy;
  }
}
~~~

For current requirements, the code could simply be:

~~~ts
async function exportCsv(report: ReportData): Promise<string> {
  const rows = report.rows.map(row =>
    [row.name, row.quantity, row.totalMinor].join(",")
  );

  return [report.headers.join(","), ...rows].join("\n");
}
~~~

The generic framework forces readers to understand registries, strategies, generic options, and resolution rules even though only one format exists. Several option fields have zero consumers. When PDF support actually arrives, the team may discover PDF requires pagination, font embedding, and a layout model completely alien to CSV—rendering the initial generic abstraction unsuitable.

Common costs include:

- **Comprehension cost:** traversing multiple layers to discover real behavior.
- **Change cost:** adding a feature forces updating the shared interface and multiple implementations.
- **Testing cost:** testing combinations of speculative options and hypothetical implementations.
- **Coordination cost:** teams debating generalized abstractions before real needs exist.
- **Compatibility cost:** an overly broad API becomes hard to change once consumers adopt it.
- **Decision cost:** spending effort picking frameworks and extension points instead of shipping the use case.

Abstractions do not automatically lower coupling. A broad, unstable, or assumption-laden interface can bind consumers to a contract harder to change than the small initial implementation.

## 2. Distinguishing Evidence-Backed Change from Imagined Change

Every design can envision countless futures. What matters is evaluating evidence behind each potential variation.

Categorize by evidence level:

| Evidence Level | Example | Appropriate Response |
|---|---|---|
| Active requirement and consumers | Two providers already supported in production | Define contract around shared actual capability |
| Committed roadmap | Second provider has scheduled delivery and clear requirements | Design needed seam, validated against concrete use cases |
| Repeated variation in existing code | Three workflows share a rule across different data sources | Investigate abstraction or refactor after understanding differences |
| Speculative possibility | "We might switch databases someday" | Note the assumption; do not build a framework yet |
| No consumer or owner | Interface is unused or lacks real implementations | Consider removing |

Not every decision must wait for a second implementation. An external vendor integration boundary often merits wrapping upfront because the SDK is already volatile, with its own credentials, errors, and lifecycle. Even then, base the contract on operations the application actually needs—not guesses about every future vendor.

### A Useful Litmus Question

Ask: **If the imagined variant never arrives, what concrete value does this abstraction deliver today?**

If the answer is:
- Shields the domain from the current SDK.
- Restricts data access scope.
- Enables testing the use case with a fake.
- Defines necessary ownership and semantics.
- Isolates a change point that already shifts frequently.

Then the abstraction has present-day justification.

If the answer is merely:
- "We might need it later."
- "Every service should have an interface."
- "Making it generic upfront looks more professional."
- "Customers might want plugins."
- "If we switch clouds, we won't have to edit anything."

Keep the assumption as a design note or revisit trigger rather than building generic machinery now.

## 3. Do Not Confuse an Abstraction with an Interface

An interface is only a syntactic form. An abstraction models a capability or contract so consumers need not know implementation details.

You can have an interface with zero useful abstraction:

~~~ts
interface UserManager {
  createUser(data: CreateUserDto): Promise<UserEntity>;
  updateUser(id: string, data: UpdateUserDto): Promise<UserEntity>;
  deleteUser(id: string): Promise<void>;
  getUser(id: string): Promise<UserEntity>;
}
~~~

If `UserManager` merely forwards verbatim to `UserRepository`, returns ORM entities, and exposes raw CRUD, consumers remain coupled to persistence models. The interface adds only indirection.

A meaningful abstraction describes a concrete need:

~~~ts
type CustomerEligibility = Readonly<{
  customerId: string;
  canPlaceOrder: boolean;
  reason?: "inactive" | "blocked";
}>;

interface CustomerEligibilityQuery {
  check(customerId: string): Promise<CustomerEligibility>;
}
~~~

The consumer wants to know whether a customer is eligible to place an order—not fetch the entire `UserEntity` and interpret raw status flags itself. This contract reflects a business-meaningful capability.

Avoid creating interfaces for every class just to mock them. If a class is an internal implementation rather than a collaboration or volatility boundary, test it directly. Use fakes at meaningful boundaries instead of mocking every method in the codebase.

## 4. Example: Creating Layered Repositories Before Any Need Exists

Suppose a small application stores notification preferences in one database. Anticipating a switch from PostgreSQL to MongoDB or flat files, the team builds:

~~~text
NotificationService
        |
INotificationStore
        |
NotificationStoreFactory
        |
StorageProviderRegistry
        |
StorageAdapter
        |
PostgresNotificationRepository
~~~

With one storage engine and no substitution requirement, these layers obscure read/write flow.

A simpler design might be:

~~~ts
class NotificationSettingsService {
  constructor(private readonly repository: NotificationSettingsRepository) {}

  async update(
    userId: string,
    settings: NotificationSettings
  ): Promise<void> {
    await this.repository.save(userId, settings);
  }
}
~~~

Here `NotificationSettingsRepository` can already serve as a meaningful boundary if owned by the application layer while the database implementation stays in infrastructure. There is no need for a Factory, Registry, and Provider layer until consumers or variants actually call for them.

When a real change arrives, examine it closely:
- If only the driver changes while storage semantics hold steady, add an implementation of the existing repository.
- If dual-writing to multiple stores is needed, define consistency and failure semantics before building a composite store.
- If offline file export is needed, that may be a separate export/import use case rather than a swappable storage provider.

Never assume all storage backends share identical semantics simply because they read and write records.

## 5. Abstract Around Shared Behavior, Not Similar Method Names

Two classes sharing method names do not automatically share a contract. Conversely, implementations with different APIs can still deliver the same capability to consumers.

For example:
- Provider A supports immediate authorization and returns a final result.
- Provider B creates a payment intent first and delivers outcomes later via webhook.
- Both fulfill payment authorization, yet differ in status, timeout, and completion semantics.

A sound abstraction does not force two SDKs to look artificially identical. It expresses the behavior the application can genuinely rely on:

~~~ts
type AuthorizationOutcome =
  | { status: "authorized"; paymentId: string }
  | { status: "declined"; reason: string }
  | { status: "pending"; operationId: string };

interface PaymentAuthorization {
  authorize(command: {
    orderId: string;
    amountMinor: number;
    currency: string;
    idempotencyKey: string;
  }): Promise<AuthorizationOutcome>;
}
~~~

When a provider cannot return a final decision immediately, its adapter returns `pending` and the workflow tracks completion asynchronously. Never pretend both providers are synchronous just to keep an interface simple.

Abstract over truly shared behavior while representing meaningful differences through explicit outcomes or dedicated capabilities. If two implementations share only names without compatible semantics, forcing them behind one interface produces a broken contract.

## 6. Apply YAGNI Without Neglecting Boundary Design

YAGNI ("You Aren't Gonna Need It") reminds teams not to build features solely for speculative futures. It does not mean ignoring design or writing rigid, unrefactorable code.

Practical application:
- Clarify current requirements and invariants to protect.
- Keep implementations small within clear responsibilities.
- Place boundaries wherever external dependencies or separate owners already exist.
- Skip extension points until a real use case exists.
- Document future assumptions instead of coding speculative frameworks.
- When real variants emerge, refactor guided by observed behavior and differences.

YAGNI must pair with refactorability. If code is hard to change due to hardcoded dependencies, inject dependencies or wrap the existing boundary. Just avoid building a generic plugin architecture for a single provider.

## 7. When Should You Create an Abstraction Upfront?

Early abstraction is justified when a real boundary already exists despite having only one implementation.

### Third-Party Dependencies

SDKs, database drivers, payment providers, and cloud clients carry their own lifecycles, error models, and APIs. Wrapping them behind application-shaped adapters keeps external details out of domain and application layers.

### Module Boundaries and Ownership

A module must publish a contract for external consumers. That contract clarifies data, behavior, and permitted operations—no second implementation is required to justify protecting ownership.

### Testing Uncontrolled Dependencies

When a use case depends on networks, clocks, filesystems, or unstable external providers, a narrow port creates a seam to test failure paths. This serves a present testing and isolation need, not future speculation.

### Multiple Consumers Needing Shared Semantics

When multiple consumers already rely on a capability, a contract safeguards shared semantics and manages compatibility.

### Committed Variants

When two providers or operating modes are actively being implemented in parallel, an abstraction is immediately useful—grounded in the concrete behaviors defined for both.

In short, a single-implementation abstraction makes sense when it solves a real present-day problem: ownership, boundaries, test seams, dependency direction, or contract stability. Implementation count is never the sole criterion.

## 8. Signs an Abstraction Runs Ahead of Evidence

Re-examine the design when you notice:

- An interface has one implementation and protects no clear boundary.
- Numerous methods or options have zero consumers.
- Multiple `Abstract...`, `Base...`, or `Generic...` classes share minimal behavior.
- A factory chooses among strategies, yet only one strategy is registered.
- Registries, plugin loaders, or reflection exist before any real plugin does.
- An interface carries numerous optional parameters catering to hypothetical futures.
- Consumers must supply configuration they do not understand.
- Adding a variant edits more abstraction layers than implementation code.
- Tests build elaborate fakes and fixtures to verify trivial behavior.
- Teams repeatedly debate designs for unscheduled hypothetical use cases.
- An abstraction is preserved merely due to "sunk cost."

A single implementation alone does not prove an abstraction is redundant. An SDK adapter or application port may have one implementation while protecting a genuine boundary. Ask what problem it solves, who owns it, and which consumers rely on its contract.

## 9. Hidden Costs of Unnecessary Abstractions

Costs go beyond extra files. An abstraction establishes commitments that can make later changes harder.

### Comprehension and Design Cost

Readers must trace interfaces, implementations, factories, registrations, and configurations. When layers fail to clarify ownership or semantics, cognitive load rises.

### Compatibility Cost

An interface shared by multiple consumers becomes a contract requiring versioning and migration. If built on unvalidated guesses, the team must maintain awkward early choices.

### Combinatorial Variant Cost

A generic API accumulates options and states. Combinations multiply rapidly, inflating the test matrix.

### Coordination Cost

Teams stall trying to agree on a universal model before real use cases are clear, slowing delivery by trying to solve every possibility at once.

### Switching Cost

When an abstraction fits poorly, replacing it can be harder than modifying a concrete implementation because consumers already depend on the shared API.

A simple mental check:

\[
\text{Abstraction value}
=
\text{avoided cost of change}
-
\text{cost of creating and maintaining the abstraction}
\]

This is not an exact formula; it reminds teams to weigh present benefits against long-term maintenance instead of assuming every added interface improves design.

## 10. Do Not Confuse Code Duplication with Knowledge Duplication

Two similar-looking blocks of code do not always belong together. If they belong to separate business policies that can evolve independently, merging them introduces coupling.

For instance, two modules check thresholds:
- Fraud checks transaction counts to assess risk.
- Loyalty checks point totals to determine membership tiers.

Both contain similar loops and comparisons, yet their semantics and owners differ. Extracting a shared `GenericThresholdPolicy` forces two domains into an artificial shared abstraction.

Conversely, if two modules copy the exact same legally mandated tax formula, duplication risks divergence—warranting a shared owner and contract.

Distinguish:
- **Syntactic duplication:** code looks alike.
- **Algorithmic duplication:** computation steps look alike.
- **Knowledge/rule duplication:** the same business decision must always share identical semantics.

Only knowledge duplication provides strong evidence for a shared abstraction. Syntactically similar code with distinct reasons to change is often better kept separate.

## 11. Example: Avoid One Generic Interface for Every Repository

A common premature abstraction is the universal generic repository:

~~~ts
interface Repository<T, TId> {
  findById(id: TId): Promise<T | null>;
  save(entity: T): Promise<void>;
  delete(id: TId): Promise<void>;
  findAll(): Promise<T[]>;
}
~~~

It looks reusable, yet aggregates have distinct needs:
- Orders need queries by customer, status, and date range.
- Inventory needs multi-item reservation with concurrency control.
- Payments need lookups by idempotency key and provider reference.
- Audit logs may be append-only, forbidding updates or deletes.

Forcing everything into generic CRUD strips away semantics and exposes invalid operations. Consumers might call `delete` on an append-only aggregate or `findAll` on unbounded tables.

Define ports aligned with use cases or capabilities:

~~~ts
interface OrderRepository {
  findOpenByCustomer(customerId: string): Promise<readonly Order[]>;
  save(order: Order): Promise<void>;
}

interface InventoryReservationRepository {
  reserve(command: ReserveItems): Promise<ReservationResult>;
  release(reservationId: string): Promise<void>;
}
~~~

Internal technical helpers can still be reused behind the scenes, while public contracts preserve each owner's semantics.

## 12. Adding Abstractions When Evidence Arrives: A Refactoring Process

When a new requirement or recurring change point appears, refactor deliberately:

1. **Gather real use cases:** concrete new requirements, current consumers, and expected behaviors.
2. **Compare implementations:** which parts share semantics, and which differ intentionally?
3. **Identify reasons to change:** do parts change together or independently?
4. **Assign ownership:** who owns the capability, data, and contract?
5. **Introduce a small abstraction:** include only behavior consumers actually need.
6. **Migrate consumers:** adopt ports or adapters, maintaining compatibility during transitions if needed.
7. **Test contracts:** verify outcomes, errors, timeouts, idempotency, and semantics.
8. **Retire legacy APIs:** once zero consumers remain.
9. **Re-measure:** files touched, test scope, and change lead time.
10. **Document the decision:** explain what the abstraction protects and what it intentionally omits.

Do not wait for duplication to spiral out of control when an external boundary already carries clear risk—and do not build generic frameworks before seeing real variants.

## 13. Example: Evolving from One Implementation to Two

Initially the application sends notifications through one provider:

~~~ts
class NotificationService {
  constructor(private readonly client: MailVendorClient) {}

  async sendReceipt(email: string, orderId: string): Promise<void> {
    await this.client.send({
      to: email,
      template: "receipt",
      variables: { orderId }
    });
  }
}
~~~

Because `MailVendorClient` is an external SDK, wrapping a narrow port right away makes sense to isolate the SDK:

~~~ts
interface ReceiptNotifier {
  sendReceipt(recipient: string, orderId: string): Promise<void>;
}

class VendorReceiptNotifier implements ReceiptNotifier {
  constructor(private readonly client: MailVendorClient) {}

  async sendReceipt(recipient: string, orderId: string): Promise<void> {
    await this.client.send({
      to: recipient,
      template: "receipt",
      variables: { orderId }
    });
  }
}
~~~

Later, a real requirement arrives: certain tenants use a different provider with different template constraints. Now the team has concrete evidence to:
- Define shared semantics for `ReceiptNotifier`.
- Specify template mapping and error behaviors.
- Add a second implementation.
- Select implementations per tenant at the composition root.
- Verify both implementations using the same contract suite.

~~~ts
class TenantReceiptNotifier implements ReceiptNotifier {
  constructor(
    private readonly providers: ReadonlyMap<string, ReceiptNotifier>,
    private readonly tenantProvider: TenantProviderLookup
  ) {}

  async sendReceipt(recipient: string, orderId: string): Promise<void> {
    const providerKey = await this.tenantProvider.forRecipient(recipient);
    const notifier = this.providers.get(providerKey);

    if (!notifier) {
      throw new UnsupportedNotificationProviderError(providerKey);
    }

    await notifier.sendReceipt(recipient, orderId);
  }
}
~~~

This snippet illustrates selecting implementations; production systems should pass explicit tenant IDs rather than inferring tenants from email recipients. The core lesson is expanding the abstraction from observed variation rather than building a generic plugin registry before a second provider ever existed.

## 14. Place Abstractions Where Dependency Direction Can Be Controlled

Once an abstraction is justified, placement matters.

- When the application needs a capability, the port belongs in the application or consumer-controlled domain boundary.
- Infrastructure adapters implement the port and depend on concrete SDKs or databases.
- The composition root wires implementations.
- The domain must not import frameworks or providers due to misplaced abstractions.
- Cross-module contracts need clear owners, versions, and semantics.

Example:

~~~text
Application
    |
    v
PaymentGateway (port owned by application)
    ^
    |
Payment SDK Adapter
    |
    v
Third-party SDK
~~~

Placing the interface alongside the SDK and having the domain import it leaves source dependencies pointing the wrong way. Moving an abstraction into `Shared` just to break an import cycle also fails to resolve ownership. Place contracts according to consumers and the decisions being protected.

## 15. Keep Abstractions Small and Evolvable

A useful abstraction typically has:
- One cohesive capability or reason to change.
- Naming grounded in domain language or consumer needs.
- Minimal required inputs and outputs.
- Clear semantics for success, rejection, and errors.
- Explicit ownership and lifecycle.
- No leaked implementation types.
- Real consumers and contract tests.

Avoid:
- Interfaces duplicating every SDK method.
- Nullable options catering to every imagined provider.
- Complex generic types with zero consumers.
- Nested factories merely wrapping one class.
- Plugin lifecycles, discovery, and hot reloading before plugins exist.
- Shared `BaseService` classes tying together modules with divergent rules.

Not every extension must add methods to an existing abstraction. When a new capability has distinct semantics, introduce a separate port rather than bloating the existing interface.

## 16. How to Evaluate an Existing Abstraction

When reviewing legacy code, never delete an abstraction merely because it has one implementation. Ask:

| Question | Sign of Real Value | Sign Worth Reconsidering |
|---|---|---|
| Which boundary does it guard? | SDK, module owner, test seam, or runtime dependency | No clear boundary |
| Who uses it? | Specific consumers with stable needs | Unused or purely forwarding |
| Does it own distinct semantics? | Business-mapped outcomes and errors | Merely renames implementation methods |
| Can implementations swap independently? | Backend changes stay hidden from consumers | Edits still require changing both sides |
| Is the contract small? | Exposes only needed capabilities | Unused methods and options |
| Do tests guard it? | Contract and failure-path tests | Only mocks or implementation details tested |
| Does it have an owner? | Accountable team or module | Unowned shared abstraction |

If it delivers real value today, keep it even with one implementation. If it protects nothing, consider inlining or narrowing it.

## 17. Recording Deliberate Decisions Not to Abstract Yet

When choosing not to abstract a speculative future capability yet, record a brief architecture decision:

~~~text
Decision: Keep CSV export as a concrete use case.

Context:
- Currently there is one consumer and one CSV format.
- No approved requirement for PDF/JSON or a second provider exists.
- CSV mapping is stable and easy to test.

Consequences:
- Defer creating ExportStrategy, registries, or a plugin framework.
- Once a second format is committed, compare semantics and extract a small contract if shared behavior exists.
- If the new format differs fundamentally from CSV, keep a separate use case instead of forcing a shared abstraction.

Review trigger:
- Approval of a second export format requirement.
~~~

Documenting the decision clarifies that simplicity was intentional rather than negligent. Review triggers specify what new evidence should prompt revisiting the choice.

## 18. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Creating interfaces for every class | Extra indirection without real boundaries | Create ports only with clear consumers, ownership, or test seams |
| Building a plugin framework for one implementation | Unused lifecycle and configuration overhead | Start with a simple adapter |
| Using a generic repository for all aggregates | Loses semantics and exposes invalid actions | Design ports around capabilities/use cases |
| Merging syntactically similar code | Couples policies with separate owners and change rates | Separate syntactic duplication from knowledge duplication |
| Designing for imagined future providers | Bloated contracts with unused options and semantics | Ground contracts in real consumers and providers |
| Avoiding all abstractions until code ossifies | External dependencies leak into the domain | Protect existing boundaries right away |
| Creating interfaces solely for mocking | Tests lock onto mock shapes instead of behavior | Test through semantic ports and contracts |
| Keeping useless abstractions due to sunk cost | Maintaining dead-weight frameworks | Reassess cost and inline when appropriate |
| Adding optional flags to generalize | Confusing APIs and exploding state combinations | Split capabilities when semantics diverge |
| Moving interfaces to `Shared` to break cycles | Blurred ownership and centralized coupling | Place abstractions with the right consumer/owner |

## 19. Decision Process: Create, Keep, or Defer an Abstraction

When facing a potential variation point, walk through these steps:

1. **State present needs:** which behavior does the consumer require right now?
2. **Identify boundaries:** does the dependency belong to a third party, another module owner, or an uncontrolled resource?
3. **Check variation evidence:** does a second implementation, approved requirement, or recurring change already exist?
4. **Compare semantics:** do variants share a behavioral contract or merely similar method names?
5. **Estimate cost:** which coupling does the abstraction eliminate, and what overhead does it introduce?
6. **Pick the minimum viable shape:** keep a concrete function/class, add a narrow port, or split capabilities with separate owners.
7. **Protect the contract:** test behavior, failures, timeouts, and required invariants.
8. **Record unverified assumptions:** define conditions for revisiting.
9. **Observe real change:** when variants emerge, refactor from evidence instead of guessing.
10. **Prune dead abstractions:** narrow or remove abstractions lacking consumers and boundary protection.

## 20. Review Checklist

Before accepting a new abstraction, ask:

- [ ] Which current consumer or use case needs this abstraction?
- [ ] Which concrete boundary, ownership, dependency direction, or test seam does it protect?
- [ ] Is the likelihood of change backed by evidence or purely speculative?
- [ ] If future variants never appear, does this abstraction still provide present value?
- [ ] Do implementations share true semantics rather than just method names?
- [ ] Is the contract small and shaped around consumer needs?
- [ ] Does it avoid leaking SDKs, ORMs, frameworks, or mutable internal models?
- [ ] Are there any factories, registries, generics, or options without consumers?
- [ ] Could a simpler concrete implementation solve the problem cleanly?
- [ ] Who owns and maintains the contract?
- [ ] Do tests verify behavior and failure paths instead of just mocks?
- [ ] Is there a clear trigger to revisit the decision when new evidence emerges?

## Conclusion

Premature abstraction happens when teams design for unsubstantiated variants, inflating contracts and adding comprehension, testing, coordination, and compatibility costs. Separate imagined futures from boundaries that already exist today: third-party SDKs, cross-module ownership, and uncontrolled dependencies may justify a port even with a single implementation. For unconfirmed assumptions, keep implementations simple, record review triggers, and refactor once real use cases arrive. Shape abstractions around capabilities and semantics consumers genuinely need—never around interface counts or matching method names. The goal is reducing observable coupling without building a generic framework for needs that may never materialize.
