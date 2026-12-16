# Identifying Providers and Consumers of Each Contract

When a change in module A forces modules B, C, and D to change as well, the first question to ask is: through which contract are those modules collaborating, who provides the contract, and who is consuming it? Without identifying these roles, the development team easily misses a dependent party, underestimates the blast radius, or modifies an interface without knowing who will be impacted.

In loose-coupling component design, a **contract** is the set of commitments that collaborating parties mutually understand and adhere to. A contract can be an interface in source code, an HTTP API, an event structure, a data schema, a callback, a protocol, or a file format. The contract defines how one party requests a capability and how the other fulfills that request. For change impact analysis, we must clearly identify the **provider**, the **consumer**, and the specific contract connecting them.

## 1. Distinguishing Provider, Consumer, and Contract

The provider is the component that owns or implements a capability published via a contract. The consumer is the component that relies on that published capability or information to complete its own work.

For example, the order service needs to persist orders. A storage module provides the order persistence operation through an interface; the order service calls that operation. In this relationship:

- **Provider:** the storage module, responsible for fulfilling the order persistence commitment.
- **Consumer:** the order service, relying on the published persistence operation.
- **Contract:** the operations, data types, results, errors, and semantics agreed upon by both sides.

Roles are determined per contract, not as a fixed label attached to an entire module. One module can be the consumer of one contract and simultaneously the provider of another. For instance, the order service consumes the repository to save data, yet provides an order lookup API to the user interface.

~~~text
User interface
       |
       | uses order lookup API
       v
Order service
       |
       | uses order persistence contract
       v
Storage module
~~~

The diagram shows two distinct relationships:

1. The order service provides the lookup API to the user interface.
2. The storage module provides the order persistence capability to the order service.

Do not assume a component is always a provider simply because it sits in a lower layer, or always a consumer because it sits in an upper layer. Examine each contract and identify which component makes the commitment and which relies on it.

## 2. Identifying Contracts in the System

Not every contract is declared with an `interface` keyword. Many dependencies exist across diverse communication mechanisms.

| Contract form | Typical provider | Typical consumer | What to identify |
|---|---|---|---|
| Interface or library | Module defining and implementing capability | Class or module calling interface | Methods, data types, exceptions, and semantics |
| HTTP API or RPC | Service receiving and processing requests | Service or app sending requests | Endpoints, methods, schemas, error codes, auth, and versions |
| Events or messages | Component emitting events or sending messages | Component subscribing, receiving, and processing | Event names, schemas, meanings, emission timing, and delivery rules |
| Data schema | Component owning data and publishing structure | Component reading, writing, or transforming data | Fields, types, constraints, units, relations, and compatibility rules |
| Callback or plugin hook | Component invoking callback or defining extension point | Component registering handler function | When callback is called, passed data, and expected result |
| Exchange file or protocol | Component generating file or sending data | Component reading file or receiving data | Format, encoding, naming conventions, ordering, and error reporting |

Pay attention to communication direction. For an HTTP API, the service receiving requests is typically the provider and the app sending requests is the consumer. For events, the event-emitting service provides information to subscribers. However, an event consumer can also provide another API to other components. Therefore, each contract's direction must be recorded separately.

Some systems have bidirectional contracts. For example, two services call each other's APIs or a protocol has requests and responses. In such cases, separate capabilities and commitments by direction or explicitly record that the contract has reciprocal roles. Avoid collapsing everything into an ownerless dependency line.

## 3. Identifying Providers and Consumers From Source Code

When analyzing a module, you can start from public entry points and trace both definitions and usages.

**Find public entry points.** Identify interfaces, public methods, endpoints, event schemas, callbacks, exported data types, or communication docs. These are contract candidates. Not every public function is an inter-module contract; verify whether any independent component actually relies on it.

**Find where commitments are fulfilled.** Trace where methods are implemented, endpoints handled, events emitted, or data produced. The component owning the behavior and responsible for honoring the commitment is typically the provider.

**Find where commitments are relied upon.** Search for calls, event subscriptions, imports, queries, or data parsers. Those components are consumers of the corresponding contract.

**Record actual dependency paths.** Inspect wiring configurations, dependency injection, handler registrations, and routing as well. A class may not instantiate the provider directly yet still use it via an interface or DI container.

Example with an order persistence contract:

~~~ts
export interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(id: string): Promise<Order | null>;
}

export class SqlOrderRepository implements OrderRepository {
  async save(order: Order): Promise<void> {
    // Save order using SQL database.
  }

  async findById(id: string): Promise<Order | null> {
    // Read order from SQL database.
    return null;
  }
}

export class OrderService {
  constructor(private readonly orders: OrderRepository) {}

  async place(order: Order): Promise<void> {
    await this.orders.save(order);
  }
}
~~~

In this example:

- **OrderRepository** is the contract.
- **SqlOrderRepository** is a concrete provider implementing the contract.
- **OrderService** is the consumer depending on the contract to persist orders.
- **OrderService** does not need to know how the provider accesses the database.

There can be multiple providers for the same contract, such as an SQL implementation in production and a fake repository in tests. In that case, distinguish providers by the environment or configuration under review. Do not record that a contract has only one provider if the system permits multiple implementations.

## 4. Documenting Contracts at Sufficient Detail

Merely recording the names of two modules is not enough to assess impact. A contract must be described by the commitments consumers rely on and the provider must uphold.

| Description element | Question to answer | Example |
|---|---|---|
| Identity | Which contract is under review? | OrderRepository v1 |
| Provider | Which component owns and fulfills the commitment? | SqlOrderRepository |
| Consumer | Which component relies on the commitment? | OrderService |
| Capability | What can the consumer request? | Save order, find order by ID |
| Data | What is the structure and meaning of the data? | Order has id, items, total |
| Result | How is success represented? | Promise resolves once operation is confirmed |
| Errors | How are failure cases represented? | Connection error, invalid data |
| Timing and ordering | Are there commitments on synchronicity, order, or deadlines? | Completes asynchronously |
| Consistency | Can data be read back immediately after writing? | Readable after transaction commits |
| Versioning | Which changes are compatible? | New fields have default values |
| Owner | Who decides and announces changes? | Storage platform team |

In particular, document semantics—not only signatures. Two methods with identical names and return types can still be incompatible if completion timing, execution order, error handling, or data meaning changes.

For example, a contract stating only that `save` returns `Promise<void>` leaves unclear when the operation counts as complete. The provider might resolve the Promise right after buffering the data, whereas the consumer expects data to be durably persisted. This difference is a semantic dependency that must be recorded.

## 5. Mapping Provider–Consumer Relationships

After identifying contracts, build a table to make visible who is affected when a contract changes.

Example:

| Contract | Provider | Consumer | Capability or data |
|---|---|---|---|
| OrderRepository | Storage module | OrderService | Save and find orders |
| OrderQueryApi | OrderService | Web application | Look up order status |
| OrderPlaced event | OrderService | NotificationService | New order notification |
| CustomerProfile schema | Customer module | OrderService, SupportService | Shared customer information |

This table shows one provider can have multiple consumers. If the `CustomerProfile` schema renames a field, both `OrderService` and `SupportService` may be impacted. Checking only the first direct consumer can miss components depending via adapters, libraries, or intermediate data flows.

Relationships can be represented as a directed graph. Each edge should be labeled with the contract name, while nodes are components. Edge direction can follow the convention from consumer to provider to represent dependency direction:

~~~text
Web application --[OrderQueryApi]--> OrderService
OrderService    --[OrderRepository]--> Storage module
NotificationService --[OrderPlaced]--> OrderService
OrderService    --[CustomerProfile]--> Customer module
SupportService  --[CustomerProfile]--> Customer module
~~~

In the example, `NotificationService` consumes the `OrderPlaced` event. If a diagram instead shows data flowing from provider to consumer rather than dependency direction, explicitly state that convention. Using one consistent convention prevents readers from confusing call direction with data flow direction.

When a provider changes, locate all direct consumers and then trace subsequent dependent contracts. This forms the basis for building an impact list. Do not assume every consumer must be modified; impact depends on which part of the commitment actually changed and how each consumer uses it.

## 6. Distinguishing Contract Ownership From Implementation Usage

In loose-coupling design, consumers should depend on a contract tailored to their needs. Providers are responsible for supplying an implementation conforming to that contract. These two roles can be organized across separate modules.

For example, a payment service needs payment collection capability. If the consumer depends directly on one payment vendor's SDK, it can become tied to that SDK's initialization, error types, and proprietary response structure. A contract can be defined around business needs:

~~~ts
type PaymentRequest = {
  orderId: string;
  amount: number;
  currency: string;
};

type PaymentResult = {
  transactionId: string;
  accepted: boolean;
};

interface PaymentGateway {
  charge(request: PaymentRequest): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  pay(request: PaymentRequest): Promise<PaymentResult> {
    return this.gateway.charge(request);
  }
}
~~~

An adapter integrating with a specific vendor implements the `PaymentGateway` contract and translates data between the internal model and the external SDK. `CheckoutService` is a consumer of `PaymentGateway`; the adapter is the provider of that contract while simultaneously acting as a consumer of the external SDK.

One component can hold multiple roles across different boundaries:

~~~text
CheckoutService
   | consumer of PaymentGateway
   v
Payment adapter
   | consumer of external payment SDK
   v
External payment SDK
~~~

This is why roles must be recorded per contract rather than per module name. The adapter provides an inward-facing contract to the application while consuming a contract provided by an external library.

Contracts should be designed around consumer needs and placed at boundaries meaningful to business policy. However, that does not mean consumers unilaterally dictate every detail to providers. Both parties must agree on commitments, change ownership, and compatibility mechanisms.

## 7. Detecting Hidden or Unobserved Consumers

A difficult part of impact analysis is that consumers do not always appear as direct calls in source code.

Common cases include:

- **Configuration and dependency injection:** providers are selected via config files, containers, or registration mechanisms. Searching simple constructor calls may miss the actual consumer or provider.
- **Dynamic event subscriptions:** consumers subscribe to topics or event names at runtime. Relationships may reside in broker config, registries, or startup code.
- **Plugins and extensions:** a module loads external plugins. Hook consumers may live in packages outside the current repository.
- **Direct data queries:** reports, jobs, or operational tools read tables owned by another module without calling an official API.
- **External integrations:** partners, mobile apps, scripts, or API clients may use public endpoints.
- **Scheduled data pipelines:** a job reads files or tables generated by another system. No direct function calls exist, yet a format and timing contract still exists.
- **Tests and tooling:** test fixtures, migrations, dashboards, or support tools may rely on internal schemas or behaviors.

When all consumers cannot be observed, clearly record the confidence level. Never turn not finding a consumer into a conclusion that no consumer exists.

They can be classified by status:

| Status | Meaning | How to record |
|---|---|---|
| Confirmed | Source code, configuration, or operational evidence shows the relationship | Record consumer name, contract, and evidence |
| Possible | Indications of usage exist without full verification | Record hypothesis, indication source, and needed checks |
| Unobserved | Insufficient permissions or data to inspect a scope | Clearly state uninspected scope and open risk |
| Deprecated / Unused | Evidence shows consumer was removed or migrated | Record evidence and verified version/scope |

For example, if an API is exposed to partners but the team could only inspect internal consumers, note: “Confirmed internal consumers include Web application and Mobile application; external consumer inventory is incomplete.” This notation informs anyone making changes that part of the blast radius remains unknown.

## 8. Gathering Evidence and Verifying Relationships

To identify providers and consumers reliably, combine multiple evidence sources:

1. **Source code:** search interface declarations, implementations, imports, calls, endpoints, event publishers, and subscribers.
2. **Configuration:** inspect DI registrations, routing, topic subscriptions, plugin registries, URLs, and schema names.
3. **Contract documentation:** review API specifications, schema registries, SDK docs, and integration conventions.
4. **Tests:** read unit tests, integration tests, contract tests, and fixtures to spot consumer assumptions.
5. **Operational data:** when access is available, inspect logs, traces, metrics, consumer groups, or API call history.
6. **Component owners:** confirm with responsible teams when relationships cannot be deduced with certainty from code or configuration.

No single source is always complete. Source code may lack external consumers; logs reflect only the observation window; documentation may be outdated; tests may simulate a contract differently from production. Therefore, record the verification source and timestamp alongside conclusions.

A minimal relationship record might look like:

~~~yaml
contract: OrderPlaced.v1
provider:
  component: OrderService
consumers:
  - component: NotificationService
    evidence: event subscription configuration
    confidence: confirmed
  - component: AnalyticsPipeline
    evidence: topic access observed in deployment config
    confidence: confirmed
  - component: ExternalPartner
    evidence: partner integration is documented, consumer inventory incomplete
    confidence: possible
owner: Order platform team
last_verified: 2026-12-01
~~~

This is an illustrative structure for recording, not a mandatory format for every project. What matters is that readers know who provides, who consumes, where the evidence resides, and which parts remain uncertain.

## 9. Using the Contract Map to Analyze Change Impact

When a provider announces a contract change, compare the old commitment with the new commitment and cross-check how each consumer uses them.

For example, the provider renames a response field from **customerName** to **displayName**. Analysis must answer:

- Which consumers read the old field?
- Do any consumers forward the raw response to other components?
- Do external clients or partners use that field?
- Do schemas, docs, tests, or dashboards rely on the old field?
- Can both fields be supported concurrently during a transition period?
- When will there be evidence that all consumers have migrated?

A practical analysis workflow:

1. **Identify the contract:** record name, version, provider, and change scope.
2. **List consumers:** use the relationship map and code/config searches to collect direct consumers.
3. **Trace downstream dependencies:** determine whether consumers publish other data or contracts based on the received results.
4. **Compare actual usage:** do not merely ask whether a consumer imports or calls the contract; know which fields, methods, or semantics it uses.
5. **Assess compatibility:** determine whether the change breaks the contract, alters behavior, or only adds capabilities.
6. **Record unknowns:** list uninspected consumers, missing data sources, and people needing to confirm.
7. **Plan the transition:** establish update ordering for providers and consumers, compatibility mechanisms, and criteria for retiring the old contract.

A change that looks minor to the provider can still be major for consumers. Conversely, a provider can overhaul internal implementation without impacting consumers if all public commitments remain intact. The contract map helps distinguish these two scenarios.

## 10. Contract Testing Between Provider and Consumer

Once parties are identified, testing must verify commitments on both sides.

**Provider-side testing** confirms the implementation fulfills the contract: accepts valid inputs, returns accurate results, handles errors as agreed, and maintains timing or consistency commitments.

**Consumer-side testing** confirms the consuming component relies on the contract properly: sends appropriate data, handles results and errors, and does not depend on private implementation details.

**Contract testing** verifies provider and consumer agree on the same schema and semantics. For APIs, request/response can be checked against specifications. For events, publishers can be verified to emit schemas subscribers understand. For internal interfaces, the same behavioral test suite can run against multiple implementations.

For example, if multiple classes implement `OrderRepository`, a shared contract test suite can verify behaviors such as:

- Saving a valid order and reading it back by ID.
- Preserving required fields without loss.
- Returning a consistent result when an order is not found.
- Representing errors according to the agreed commitment.

A fake repository in `OrderService` unit tests helps test the consumer, but does not prove the SQL implementation conforms to the contract. Real providers or adapters must be tested separately against appropriate infrastructure.

## 11. Common Mistakes When Identifying Roles

| Mistake | Why it misleads | How to handle |
|---|---|---|
| Assigning fixed provider/consumer labels to whole modules | A module can provide one contract and consume another | Record roles per contract |
| Searching only direct calls | Misses DI, events, plugins, jobs, clients, and external integrations | Combine code, configuration, docs, and operational data |
| Treating the interface as the entire contract | Signatures do not capture errors, timing, ordering, and semantics | Document relevant behavior and non-functional commitments |
| Assuming unseen consumers do not exist | Observation scope may lack code or access permissions | Explicitly record unobserved areas and confidence levels |
| Listing all consumers without recording usage details | Unclear which part of the contract each consumer relies on | Record used methods, fields, events, and assumptions |
| Confusing provider with where the interface is declared | Interfaces may reside in consumer modules or a separate contract package | Distinguish abstraction ownership from commitment fulfillment |
| Failing to update the map after changes | Consumer lists quickly go stale | Tie verification activities to contract changes and releases |

## 12. Practical Workflow

When receiving a change request, you can use the following checklist to build a provider–consumer map:

- [ ] Identify the changing contract: API, interface, event, schema, or protocol.
- [ ] Identify the provider that owns and is responsible for upholding the commitment.
- [ ] List direct consumers and record specifically how each uses the contract.
- [ ] Find relationships wired through DI, configuration, event subscriptions, plugins, and jobs.
- [ ] Verify external consumers or explicitly record unobservable scopes.
- [ ] Record evidence sources, owners, and verification timestamps.
- [ ] Assess compatibility of each consumer with the planned change.
- [ ] Identify provider, consumer, and contract tests that need updating.

A useful map does not need to capture every detail of the system. It needs to be accurate enough to answer three questions: **who commits to providing what, who is relying on that commitment, and what evidence shows the relationship exists?** Once answered, the development team can predict change scope, coordinate with the right owners, and keep components collaborating through clear contracts.

## Conclusion

Providers and consumers are roles defined per collaboration contract. The provider is responsible for fulfilling commitments; the consumer relies on those commitments to get its work done. One module can hold both roles across different boundaries. For reliable impact analysis, explicitly record contracts, dependency directions, involved parties, semantics, evidence, and confidence levels. In particular, unobserved consumers must be recorded as open risk. A verified and up-to-date provider–consumer map helps teams know who must be involved when contracts change and test the right collaboration boundaries.
