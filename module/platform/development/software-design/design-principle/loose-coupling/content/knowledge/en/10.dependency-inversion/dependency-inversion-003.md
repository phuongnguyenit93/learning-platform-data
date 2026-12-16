# Placing Contracts on the Consumer Side When Appropriate

## Learning Objectives

After this lesson, you will be able to:

- Explain why collaboration contracts should sometimes be defined and owned by the module consuming the capability.
- Distinguish provider-published interfaces from consumer-defined ports tailored to their needs.
- Apply the Dependency Inversion Principle to point source code dependencies toward stable contracts.
- Design adapters that translate from a provider's API or model into the consumer's contract.
- Evaluate when to place a contract on the consumer side versus using a shared contract or a provider-owned contract.
- Test both consumers and adapters to ensure both sides share the same semantics.

## 1. Why Does Contract Ownership Location Matter?

When one module needs to use another module's capability, it must know how to request that capability. The simplest approach is importing classes or interfaces published by the provider. This works well when the provider owns a stable API used by many consumers with identical semantics.

However, a provider-designed API often reflects the provider's internal model and needs. A consumer might need only a small slice of that API, or might need a different phrasing suited to its own work. If the consumer depends directly on a broad provider interface, DTO, or entity, changes inside the provider can cascade to the consumer even though the consumer's job has not changed.

**Placing the contract on the consumer side** means the consumer defines an abstraction describing the capability it needs. The provider or an adapter at the boundary implements that contract using the provider's API, SDK, or internal model.

For example, a reporting module only needs to read invoices issued within a date range. A billing module might offer a general-purpose repository with many operations and its own data types. Instead of having the reporting module depend directly on that repository, reporting can define a small port named `InvoiceReportSource`. An adapter queries the billing module and transforms results into the types reporting needs.

The contract sits on the consumer side because the consumer best knows its usage purpose and required data. The provider retains ownership of how data is accessed, without dictating the internal structure the consumer must depend on.

## 2. Connection to the Dependency Inversion Principle

The Dependency Inversion Principle (DIP) is one of the SOLID principles, focusing on dependency direction between high-level policies and low-level details:

- High-level modules containing important rules or policies should not depend directly on low-level modules containing implementation details.
- Both sides should depend on appropriate abstractions.
- Abstractions should not depend on details; details should implement abstractions.

Placing the contract on the consumer side is one way of applying DIP. The consumer defines the capability it needs; an outer adapter depends on that contract and forwards requests to a concrete provider.

Let us distinguish three concepts:

| Concept | Question Addressed | Role |
| --- | --- | --- |
| DIP | Which direction should source code dependencies point? | Orients dependencies between policy and detail. |
| Consumer-owned contract / port | Who defines the abstraction and what needs does it describe? | The consumer owns the contract tailored to its work. |
| Dependency Injection (DI) | Where are concrete implementations supplied? | Composition root or container wires the adapter into the consumer. |

DI can supply an implementation to a constructor, yet that does not automatically prove DIP was applied. If the consumer still imports a broad interface or provider-specific data types, dependencies may still point toward the provider. One must inspect where the contract is defined, the data types in its signatures, and the import directions between modules.

## 3. Provider-Owned Interfaces vs. Consumer-Owned Ports

Both contract placement styles can be reasonable depending on purpose and ownership.

### 3.1. Provider-Published Contracts

The provider defines an interface based on the capabilities it offers:

~~~ts
// The Billing module publishes its repository API.
export interface BillingInvoiceRepository {
  findById(id: string): Promise<BillingInvoice>;
  findAll(filter: BillingInvoiceFilter): Promise<BillingInvoice[]>;
  save(invoice: BillingInvoice): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

A reporting consumer can import this interface and its data types:

~~~ts
import type {
  BillingInvoiceRepository,
  BillingInvoiceFilter,
} from "../billing/BillingInvoiceRepository";

class ReportingService {
  constructor(private readonly invoices: BillingInvoiceRepository) {}

  async buildReport(filter: BillingInvoiceFilter) {
    const invoices = await this.invoices.findAll(filter);
    // Build report from the BillingInvoice model.
  }
}
~~~

This approach is simple, yet the reporting module depends on Billing's names, structures, and API scope. If Billing replaces `BillingInvoice` with another model, changes filtering, or splits its repository, reporting may have to change along with it.

Furthermore, the consumer receives a broader contract than it actually needs: it sees save and delete operations even though it only needs to read data for reporting. This widens the dependency surface and requires mocking more capabilities during testing.

### 3.2. Consumer-Defined Contracts

The reporting module can define just the capability it needs:

~~~ts
// The Reporting module owns this port.
export type InvoiceReportRow = {
  invoiceId: string;
  customerId: string;
  issuedAt: Date;
  totalMinorUnits: bigint;
  currency: string;
};

export type IssuedAtRange = {
  fromInclusive: Date;
  toExclusive: Date;
};

export interface InvoiceReportSource {
  findIssuedBetween(range: IssuedAtRange): Promise<InvoiceReportRow[]>;
}
~~~

`ReportingService` depends only on the port and data types it owns:

~~~ts
class ReportingService {
  constructor(private readonly source: InvoiceReportSource) {}

  async buildMonthlyReport(range: IssuedAtRange) {
    const rows = await this.source.findIssuedBetween(range);
    return summarizeInvoices(rows);
  }
}
~~~

The Billing module or an integration adapter can implement the port:

~~~ts
class BillingInvoiceReportAdapter implements InvoiceReportSource {
  constructor(private readonly billing: BillingInvoiceRepository) {}

  async findIssuedBetween(
    range: IssuedAtRange,
  ): Promise<InvoiceReportRow[]> {
    const invoices = await this.billing.findAll({
      issuedFrom: range.fromInclusive,
      issuedBefore: range.toExclusive,
      status: "ISSUED",
    });

    return invoices.map((invoice) => ({
      invoiceId: invoice.id,
      customerId: invoice.customer.id,
      issuedAt: invoice.issueDate,
      totalMinorUnits: invoice.total.minorUnits,
      currency: invoice.total.currency,
    }));
  }
}
~~~

The adapter understands both models: Billing's API and Reporting's contract. If Billing changes how invoices are stored or renames internal fields, the adapter can be updated to continue providing the same `InvoiceReportSource`.

### 3.3. Dependency Direction

~~~mermaid
flowchart LR
    subgraph Consumer["Reporting Module"]
        S[ReportingService]
        P[InvoiceReportSource<br/>consumer-owned port]
        S --> P
    end
    subgraph Boundary["Adapter / integration"]
        A[BillingInvoiceReportAdapter]
        A -. implements .-> P
    end
    subgraph Provider["Billing Module"]
        R[BillingInvoiceRepository]
        A --> R
    end
    C[Composition root] --> S
    C --> A
~~~

At the source code level, `ReportingService` only needs to know the port defined by Reporting. The adapter depends on that port and Billing's API. The composition root wires the objects together. At runtime, calls still reach Billing, but the consumer's business code is not forced to understand the provider's structure.

## 4. Why Is the Consumer Often the Right Party to Define the Port?

The consumer best knows its usage goal, minimum required data, and the commitments it relies on. This lets the port reflect a meaningful capability rather than copying a provider's general-purpose API.

### 4.1. Ports Express Needs Rather Than Mirroring Implementations

Method names should state what the consumer wants to do. For example:

- `InvoiceReportSource.findIssuedBetween()` expresses fetching data for invoices issued within a time range.
- `FraudSignalReader.loadSignalsFor()` expresses fetching signals needed to evaluate a transaction.
- `CustomerContactLookup.findPreferredContact()` expresses finding an appropriate contact channel.

These names do not expose SQL queries, table names, provider endpoints, or SDK method names.

Conversely, a port like `executeQuery(sql: string)` or `callProviderEndpoint(path: string)` merely shifts implementation details onto another interface. The consumer still has to know too much about how the provider works.

### 4.2. Small Ports Limit Dependency Surface

A consumer should see only the operations required for its responsibility. A reporting module typically only needs to read, not save or delete invoices. A read-only port clarifies this boundary and reduces the chance of the consumer accidentally performing out-of-scope operations.

This also makes test fakes smaller. A reporting test only needs to supply an `InvoiceReportSource` returning a few sample rows; it does not have to simulate Billing's entire repository.

### 4.3. Consumers Control the Semantics They Rely On

Suppose reporting requires a time range with an inclusive start bound and an exclusive end bound. The contract can use `fromInclusive` and `toExclusive` to clarify semantics. The adapter must translate the provider query to match that rule.

If the provider only offers a date-filtering API with two inclusive bounds, the adapter is responsible for accurate conversion. The consumer does not need to know about this discrepancy.

## 5. Designing Ports Around Real Needs

A good port is not just one with few methods. It must accurately represent the job, data, and behavior the consumer needs.

### 5.1. Identify the Use Case Before Writing the Interface

Describe the consumer's task in business terms:

> The reporting module needs to fetch issued invoices within a time range to aggregate revenue by customer.

From this description, identify:

- The consumer needs issued invoices, not all invoices.
- It needs a time range with clear boundary rules.
- It needs customer ID, issue timestamp, amount, and currency.
- It does not need card payment details, internal audit history, or Billing's entity structure.
- It may need pagination if the number of invoices is large.

Design the port after understanding these requirements. Avoid starting by copying every method from the provider and deleting unused ones.

### 5.2. Choose Consumer-Owned Data Types

If the port uses `BillingInvoice` or `BillingInvoiceFilter` directly, the consumer still depends on the provider's model. Consider defining dedicated types when the two models have different purposes or lifecycles.

Port data types do not have to be full domain entities. A small projection or read model can fit better when the consumer only needs data for querying and aggregation.

However, avoid creating a full duplicate of the provider's model just to rename fields. New types should reflect a concept or need specific to the consumer.

### 5.3. Specify Semantics and Errors

The port should clarify:

- Does an empty result mean no data exists or data is not yet ready?
- If the time range is invalid, is the consumer or adapter responsible for rejecting it?
- Is returned data sorted? If so, what order is guaranteed?
- Can results be paginated or capped?
- How are transient, validation, and business errors represented?
- Can the operation be retried safely?

For example, if reporting requires point-in-time consistent data, the port may need a snapshot or watermark. If only recent data is needed and eventual consistency is acceptable, the contract should express that limitation. Consistency levels should not remain hidden assumptions inside the adapter.

### 5.4. Keep Unnecessary Technical Details Out of the Port

Consumers generally do not need to know:

- Table names, SQL statements, or collection names.
- Bucket names or object keys.
- Provider SDK class names.
- ORM entity structures.
- Internal retry mechanisms if they do not affect observable semantics.

If timeouts or retries affect outcomes the consumer must handle, express the commitment at an appropriate level, such as transient errors or response time bounds. A port should not become a place exposing all operational settings of a provider.

## 6. Adapters Translate Between Two Contracts

A consumer-owned port does not force the provider to know the consumer's internal structure. The adapter at the boundary performs the translation.

An adapter can be responsible for:

1. Converting consumer parameters into provider queries, requests, or commands.
2. Mapping provider DTOs or entities to consumer-owned types.
3. Translating specific errors into meaningful errors under the consumer's contract.
4. Converting units, time zones, statuses, or pagination rules.
5. Applying appropriate authentication, timeouts, and observability.

For example, Billing returns invoice statuses such as `ISSUED`, `VOIDED`, or `DRAFT`, while reporting needs only issued invoices. The adapter can filter for `ISSUED` and map the required fields into `InvoiceReportRow`. The consumer does not need to check Billing's internal status codes.

Adapters should reside in an integration module or composition layer that can depend on both the consumer port and the provider API. Avoid placing the adapter inside the consumer if doing so forces the consumer to import the provider and create a circular dependency.

## 7. Wiring with Dependency Injection

When a port is defined by the consumer, an assembly point must select the appropriate implementation. This point is typically the composition root: application startup, container configuration, or a bootstrap module.

~~~ts
const billingRepository = createBillingInvoiceRepository(configuration);
const reportSource = new BillingInvoiceReportAdapter(billingRepository);
const reportingService = new ReportingService(reportSource);
~~~

In tests, the adapter can be replaced with a fake:

~~~ts
class InMemoryInvoiceReportSource implements InvoiceReportSource {
  constructor(private readonly rows: InvoiceReportRow[]) {}

  async findIssuedBetween(
    range: IssuedAtRange,
  ): Promise<InvoiceReportRow[]> {
    return this.rows.filter(
      (row) =>
        row.issuedAt >= range.fromInclusive &&
        row.issuedAt < range.toExclusive,
    );
  }
}

const source = new InMemoryInvoiceReportSource(sampleRows);
const reporting = new ReportingService(source);
~~~

`ReportingService` does not need to know whether data comes from memory, a database, or Billing's API. It relies strictly on the contract. Fakes enable independent testing of reporting rules, while the adapter must be tested separately to verify provider translation.

## 8. When Should Contracts Not Be Placed on the Consumer Side?

Consumer-owned contracts are useful when a consumer has distinct needs or needs isolation from a provider. However, not every interface should be redefined in every consumer.

### 8.1. A Published Contract Owned Jointly by Multiple Parties

If multiple consumers require the same capability with identical semantics, a shared contract can make sense. For instance, a shared domain library might define a `Money` type or an event protocol agreed upon by multiple teams.

In this case, clear ownership, compatibility policies, and change processes are needed. Do not create multiple near-identical copies just so each consumer has its own interface.

### 8.2. The Provider Deliberately Owns a Stable API

A provider may offer a public API intentionally designed for direct consumer use, with documentation, versioning, and compatibility guarantees. If a consumer needs that exact capability, using the provider's contract can be simple and sensible.

Avoid adding ports and adapters if they merely forward every method, data type, and error without creating a meaningful boundary.

### 8.3. The Consumer Genuinely Shares the Provider's Semantics

If a consumer needs nearly all of a provider's capabilities and both share the same business model, defining a separate interface can introduce duplication and synchronization overhead. Consider contract ownership and lifecycles before splitting.

### 8.4. Consumer-Side Contracts Leak Internal Needs Backward

If a port contains dozens of hyperspecific parameters, mirrors the structure of a current query, or requires the provider to follow the consumer's internal steps verbatim, the abstraction may be placed at the wrong level. Check whether the consumer truly needs a business outcome or is dictating how the provider should implement it.

## 9. Common Mistakes

**Copying the entire provider interface.** A consumer-owned port merely renames things while keeping all provider operations and data types. The boundary does not actually reduce coupling. Redefine it around the minimal capability and data the consumer needs.

**Creating a port per method without reason.** Too many tiny interfaces make tracing processing flows difficult. Group operations by meaningful role and split only when they have distinct needs or lifecycles.

**Letting the consumer import provider types in port signatures.** Even if the interface lives in the consumer module, `BillingInvoice` or SDK errors still pull provider dependencies into the consumer. Use consumer-owned types and map them in the adapter when needed.

**Putting consumer business logic into the adapter.** Adapters should translate protocols and models. Reporting rules, eligibility checks, or business decisions still belong to the consumer or the domain owning those rules.

**Making the provider depend back on the consumer.** If the Billing module imports `InvoiceReportSource` from Reporting to implement it, the two modules can form a dependency cycle. Place the adapter in an integration module or composition layer that sees both contracts.

**Using ports as pointless pass-through layers.** If every method simply calls straight through to the provider with identical parameters and return types, ask what decision that boundary protects. The provider API might already be stable enough to use directly.

**Leaving contract semantics undefined.** A port with `findIssuedBetween` that does not clarify interval bounds, ordering, pagination, or errors will be interpreted differently by each adapter.

## 10. Testing Contracts on Both Sides

Placing contracts on the consumer side enables independent consumer testing, yet you still must prove the adapter honors the contract.

| Test Type | What to Verify | Example |
| --- | --- | --- |
| Consumer unit test | Consumer logic relies only on the port and handles outcomes properly. | `ReportingService` summarizes revenue correctly from fake `InvoiceReportRow` items. |
| Port contract test | An implementation honors the port's published semantics. | Results contain only invoices within `fromInclusive` to `toExclusive`. |
| Adapter test | Requests, responses, errors, and data types are translated accurately. | `BillingInvoiceReportAdapter` filters `ISSUED` and maps totals in the right unit. |
| Integration test | Adapter connects properly with the real provider or compatible environment. | Querying Billing returns real data and statuses matching the contract. |
| Composition test | The right adapter is wired for the environment. | Production uses the Billing adapter; tests use the fake. |

You can build a shared test suite for all implementations of `InvoiceReportSource`. Each adapter runs that same test suite to verify behavior. This is especially useful when a consumer has multiple data sources or when providers vary by environment.

Consumer unit tests do not prove real provider compatibility; adapter unit tests do not prove live connectivity works. Choose test levels based on risks at each boundary.

## 11. Change Scenario: Replacing the Reporting Data Provider

Suppose `ReportingService` currently depends on `BillingInvoiceRepository` and `BillingInvoice`. The team wants to switch the data source to a new invoice service because Billing is splitting out its storage.

If the consumer uses the provider API directly, updates may be required in:

- `ReportingService` to use the new repository.
- Filters and invoice data types.
- How statuses and totals are interpreted.
- Unit tests and fixtures depending on Billing entities.
- Error-handling code specific to the old provider.

If Reporting owns `InvoiceReportSource`, changes can be confined to the adapter:

1. Create `NewInvoiceReportAdapter` implementing the same port.
2. Map the new provider's schema and statuses to `InvoiceReportRow`.
3. Run the shared contract tests against the new adapter.
4. Update wiring configuration at the composition root.
5. Run integration tests and an end-to-end reporting flow.

If the new provider's semantics differ—for instance, issue timestamps are recorded in a different time zone or amounts use different units—the adapter must convert them or the contract must be re-evaluated. Two implementations cannot be assumed interchangeable merely because they share method signatures.

This scenario demonstrates the value of consumer-owned ports: the consumer keeps its contract stable around its own needs, while adapters absorb differences across providers.

## 12. Decision Process for Contract Placement

When designing a new dependency, follow these steps:

1. **Identify the consumer and its job:** which module needs this capability and what does it want to accomplish?
2. **Identify the provider:** which module, service, or library currently supplies the capability?
3. **Evaluate semantic differences:** does the consumer need the entire provider API or just a small set of operations?
4. **Examine ownership:** who decides contract changes and who is responsible for compatibility?
5. **Choose definition location:** place the port at the consumer when it describes specific needs; use a shared contract when multiple parties truly share semantics; use the provider API when it is an appropriate public contract.
6. **Define contract data types:** avoid exposing provider-specific entities, DTOs, or exceptions if the consumer does not need them.
7. **Create the adapter:** translate between the consumer contract and provider API, keeping business rules in their owning modules.
8. **Wire at the composition root:** inject the implementation into the consumer using DI.
9. **Test both sides:** test the consumer with fakes, test the adapter against the contract, and perform necessary integration checks.
10. **Simulate a change:** swap the provider or internal model and observe whether the consumer remains untouched.

## 13. Review Checklist

- Does the contract express the consumer's real needs?
- Does the consumer depend on provider entities, DTOs, exceptions, or SDKs?
- Is the port small and focused on a meaningful role?
- Are data types and semantics controlled by the contract owner?
- Is the adapter responsible for translating between the two models?
- Is the adapter placed to avoid circular dependencies between consumer and provider?
- Does the contract clarify results, errors, intervals, pagination, and required consistency?
- Does the composition root clearly wire implementations?
- Are appropriate consumer tests, contract tests, and integration tests in place?
- Is there a practical reason to place the port at the consumer, or does the interface merely add a forwarding layer?
- When the provider changes, can impact be contained within the adapter and configuration?

Placing contracts on the consumer side fits well when the consumer has specific needs and must shield itself from the provider's model or rate of change. Consumer-owned ports express needed capabilities; adapters translate to concrete implementations; the composition root wires both sides together. By choosing proper ownership and testing contract semantics, a system can replace providers or alter implementation details with minimal disruption to consumer logic.
