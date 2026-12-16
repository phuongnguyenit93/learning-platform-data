# Hiding Change-Prone Design Decisions Behind a Contract

## Learning Objectives

After this lesson, you will be able to:

- Explain information hiding and how it relates to encapsulation, abstraction, and loose coupling.
- Identify implementation decisions that are likely to change and may cause ripple effects.
- Design public contracts that express the consumer's needs while keeping volatile details inside the module.
- Use dependency inversion, dependency injection, and boundary testing to replace implementations in a controlled way.
- Evaluate when a decision should be hidden and when an abstraction introduces unnecessary cost.

## 1. What Is Information Hiding?

During software development, many decisions are made to turn requirements into a concrete implementation: choosing a database, storage format, algorithm, library, protocol, file-naming convention, caching policy, or error retry strategy. These decisions can change as the system scales, a vendor changes its policies, or the team finds a better implementation approach.

**Information hiding** is the principle of organizing modules so that design decisions likely to change are kept inside the module that owns them. Other components interact with the module through a public contract that describes the required capabilities and behavior. Consumers do not need to know which algorithm, library, or data structure the module uses to perform the work.

For example, a service needs to archive invoices. Its business need is to store an invoice and retrieve it by ID. That service does not need to know whether the invoice is written as JSON on disk, stored in a relational database, or placed in object storage. How it is stored is an implementation decision of the storage module.

When this decision is properly hidden, switching from file storage to object storage primarily affects the storage module. The rules for generating invoices and processing orders continue to work against the same contract.

The core idea is to **hide change-prone decisions, not the meaning that consumers need to understand**. The contract must still clearly state what the operation does, what the inputs and outputs mean, which errors can occur, and which important guarantees are upheld.

## 2. Why Hide Change-Prone Decisions?

When an implementation decision leaks outside a module, multiple components may begin to depend on it. For example, if several classes assemble invoice file paths themselves using the `year/month/invoiceId.json` convention, the naming rule and JSON format become part of an implicit contract. Switching to another storage layout forces changes in every place that constructs paths or reads files.

Hiding decisions appropriately helps:

- **Limit the scope of change:** each decision has one clear owner; implementation changes are less likely to spread to other components.
- **Reduce unnecessary knowledge:** consumers only need to understand the contract rather than learning SDK details, schemas, or internal algorithms.
- **Support substitution:** different implementations can be supplied for test environments, production environments, or new providers.
- **Protect invariants:** the module can control how data is created, stored, and updated so other parties cannot corrupt state.
- **Facilitate testing:** consumers can be tested against a fake implementation of the contract, while adapters are tested separately against the external system.

Information hiding does not guarantee that every change edits only a single file. A change can still affect performance, reliability, observability, or contract semantics. The goal is to make the impact easy to identify and keep it contained within the components that actually own the responsibility.

## 3. Distinguishing Information Hiding, Encapsulation, and Abstraction

These three concepts often appear together, yet they answer different questions:

| Concept | Core Question | Role |
| --- | --- | --- |
| Encapsulation | Who is allowed to access and modify internal state or behavior? | Restricts access, protecting data and invariants. |
| Abstraction | What capabilities does the consumer need to know about? | Provides a simplified model or contract at the appropriate level. |
| Information hiding | Which design decisions should be kept inside the boundary? | Prevents volatile details from becoming dependencies of other modules. |

For example, an `InvoiceArchive` class might encapsulate the connection client and bucket information. The `InvoiceArchive` interface abstracts the capability to store and read invoices. The decisions to use object storage, object key naming, and serialization format are hidden inside the adapter.

A class with `private` fields does not automatically practice good information hiding. If the public interface returns internal file paths or requires callers to construct JSON matching a vendor schema, implementation details are still exposed. Conversely, an interface does not automatically provide information hiding if it merely renames an external SDK's methods while still exposing the same vendor-specific types and errors.

## 4. Identifying Which Decisions Should Be Hidden

Not every detail needs its own interface. Look for decisions that are likely to change or would have a broad impact if they spread.

### 4.1. Commonly Volatile Decisions

- **Storage technology:** database type, object storage provider, schema, partitioning strategy, and indexes.
- **Formats and protocols:** JSON vs. binary, REST vs. messaging, encoding, header versions, and message schemas.
- **Libraries and SDKs:** vendor clients, authentication libraries, parsers, or converters.
- **Execution strategies:** search algorithms, caching, batching, retries, backoff, or concurrency limits.
- **Environment configuration:** endpoints, timeouts, bucket names, credentials, feature flags, and adapter selection.
- **Internal organization:** data structures, file names, step ordering, and how classes are structured inside the module.

### 4.2. Assessing Volatility and Blast Radius

For each decision, ask yourself:

1. Could this decision change due to requirements, scale, vendor changes, or environment differences?
2. If it changes, how many components currently need to know this detail?
3. Do those components share the same reason to change?
4. Does the decision belong to the ownership of a specific module or team?
5. Can the caller's needs be described by a small, stable contract?

The more likely a decision is to change and the more places directly depend on it, the stronger the case for hiding it. However, if an abstraction makes the contract vague or forces a pass-through of numerous technical parameters, redesign the boundary.

### 4.3. Do Not Hide Business Rules from Their Owner

Information hiding does not mean stuffing everything behind a generic interface and calling it an internal detail. Business rules—such as when an invoice may be issued, refund eligibility, or how a customer qualifies for a discount—are decisions the domain needs to express clearly.

You can hide how invoice state is persisted, but you should not hide an invoice's valid state if business rules need to inspect it. You can hide the email-sending SDK, yet the contract still needs to express that sending a notification can fail and callers must handle that outcome.

## 5. Example: Hiding How Invoices Are Archived

Suppose `InvoiceService` creates an invoice after an order is paid. The application needs to archive the invoice so users can view it later.

### 5.1. A Design That Exposes Implementation Decisions

In a tightly coupled approach, the business service directly uses a specific SDK and storage layout:

```ts
class InvoiceService {
  constructor(private readonly storageClient: ObjectStorageClient) {}

  async archive(invoice: Invoice): Promise<void> {
    const objectKey = `invoices/${invoice.year}/${invoice.id}.json`;
    const body = JSON.stringify(invoice);

    await this.storageClient.putObject({
      bucket: "company-invoices",
      key: objectKey,
      body,
      contentType: "application/json",
    });
  }
}
```

`InvoiceService` knows the bucket name, object key convention, JSON format, and the SDK's `putObject` API. Moving to a relational database or changing the storage layout requires modifying the business service as well. Technical decisions have leaked into the module that owns invoice issuance rules.

### 5.2. Defining a Contract Based on Application Needs

What the application truly needs is a capability: store an invoice and retrieve an invoice by ID. We define a business-level port:

```ts
type InvoiceId = string;

type ArchivedInvoice = {
  id: InvoiceId;
  issuedAt: Date;
  customerId: string;
  totalMinorUnits: bigint;
  currency: string;
};

interface InvoiceArchive {
  save(invoice: ArchivedInvoice): Promise<void>;
  findById(id: InvoiceId): Promise<ArchivedInvoice | null>;
}
```

The contract mentions no bucket, object key, JSON, or SQL. It expresses what the application needs and defines the result when an invoice is not found.

### 5.3. Moving Implementation Decisions into the Adapter

An object storage adapter implements the contract and keeps the concrete decisions inside:

```ts
class ObjectStorageInvoiceArchive implements InvoiceArchive {
  constructor(
    private readonly client: ObjectStorageClient,
    private readonly bucket: string,
  ) {}

  async save(invoice: ArchivedInvoice): Promise<void> {
    const key = this.objectKey(invoice.id);
    const body = encodeInvoice(invoice);

    await this.client.putObject({
      bucket: this.bucket,
      key,
      body,
      contentType: "application/json",
    });
  }

  async findById(id: InvoiceId): Promise<ArchivedInvoice | null> {
    const object = await this.client.getObject({
      bucket: this.bucket,
      key: this.objectKey(id),
    });

    if (object === null) return null;
    return decodeInvoice(object.body);
  }

  private objectKey(id: InvoiceId): string {
    return `invoices/${id}.json`;
  }
}
```

`ObjectStorageClient`, `encodeInvoice`, and `decodeInvoice` represent the SDK and the adapter's serializer/deserializer. In a real system, the adapter must also handle timeouts, access errors, consistency, and schema compatibility in line with the published contract.

`InvoiceService` now depends only on the contract:

```ts
class InvoiceService {
  constructor(private readonly archive: InvoiceArchive) {}

  async issue(invoice: ArchivedInvoice): Promise<void> {
    // Check issuance conditions and business rules.
    await this.archive.save(invoice);
  }
}
```

The dependency flow can be visualized as follows:

```mermaid
flowchart LR
    S[InvoiceService] -->|uses contract| P[InvoiceArchive]
    A[ObjectStorageInvoiceArchive] -.->|implements| P
    B[SqlInvoiceArchive] -.->|can also implement| P
    C[Composition root] --> S
    C --> A
```

`InvoiceService` depends on the invoice archiving capability. The adapter depends on the concrete SDK and format. The composition root decides which implementation is wired for the current environment.

## 6. Using Dependency Inversion and Dependency Injection to Preserve Boundaries

Information hiding identifies which decisions should be kept inside a module. The Dependency Inversion Principle (DIP) directs dependencies so that high-level logic does not depend directly on low-level details. Dependency Injection (DI) is how an implementation is supplied from the outside.

In the invoice example:

- `InvoiceService` is high-level logic containing invoice issuance rules.
- `InvoiceArchive` is the contract reflecting the needs of the high-level logic.
- `ObjectStorageInvoiceArchive` is a low-level detail depending on the SDK and storage format.
- The composition root creates the adapter and passes it into `InvoiceService`.

Wiring example:

```ts
const archive = new ObjectStorageInvoiceArchive(
  createObjectStorageClient(configuration),
  configuration.invoiceBucket,
);

const invoiceService = new InvoiceService(archive);
```

In tests, the adapter can be replaced with a fake implementation:

```ts
class InMemoryInvoiceArchive implements InvoiceArchive {
  private readonly invoices = new Map<InvoiceId, ArchivedInvoice>();

  async save(invoice: ArchivedInvoice): Promise<void> {
    this.invoices.set(invoice.id, invoice);
  }

  async findById(id: InvoiceId): Promise<ArchivedInvoice | null> {
    return this.invoices.get(id) ?? null;
  }
}
```

DI centralizes implementation selection in one place. However, simply injecting a concrete class through a constructor does not guarantee information hiding. The contract must sit at the right conceptual level for the consumer and must not expose the details it intends to hide.

## 7. Verifying Whether a Decision Is Well Hidden

Pick a plausible change scenario and trace its blast radius.

Suppose the team wants to migrate from object storage to a relational database to query invoices by customer. With the `InvoiceArchive` design, you can build `SqlInvoiceArchive` and change the wiring configuration. `InvoiceService` still calls `save()` and `findById()`.

To evaluate the boundary, check:

1. **Number of places that must know the details:** how many modules need to know SQL, bucket names, or object key structure?
2. **Does the contract preserve semantics:** does `save()` complete only once data is durably written, or as soon as the request is accepted? Does `findById()` return `null` when missing or throw an error?
3. **Is the data model leaking:** must callers perform serialization, construct keys, or transform schemas themselves?
4. **Where do invariants live:** are invoice issuance rules still protected by `InvoiceService` or the domain model?
5. **Is the new adapter compatible:** do monetary types, time zones, ordering, uniqueness, and error handling preserve the contract guarantees?
6. **Which tests prove the change:** do service unit tests, adapter contract tests, and database integration tests verify the required behavior?

If replacing an adapter forces edits across multiple business classes because they use object keys or JSON, the storage decision has not been fully hidden. If swapping the adapter introduces semantic differences—such as durability or error handling—clarify the contract before treating the two implementations as interchangeable.

## 8. Good Contracts Must Be Stable and Clear Enough

A contract is the boundary between what the consumer needs to know and what the module owns. A good contract has these characteristics:

- **Caller-oriented:** method names and data express the work in the application's language rather than copying the SDK's API.
- **Small and focused:** exposes only the operations needed for the module's role.
- **Well-defined semantics:** describes input preconditions, outputs, not-found cases, errors, and side effects.
- **Stable across implementation changes:** swapping libraries, algorithms, or technologies does not force callers to change as long as the promised behavior holds.
- **Testable:** fakes or stubs can be built to test callers, and adapters can be verified for contract compliance.

For instance, if `InvoiceArchive.save()` can write duplicates when called again, callers need to know that. If the adapter guarantees idempotency by `InvoiceId`, that promise should be documented in the contract and tested. Important behavior should not rely on a detail known only to the adapter's author.

Avoid overly generic contracts like `execute(command: unknown): Promise<unknown>` when callers need to understand specific capabilities. Avoid contracts that mirror an entire SDK like `putObject(bucket, key, body, metadata, options)` when the application simply needs to archive an invoice. Both approaches make the boundary hard to understand or expose implementation decisions.

## 9. Common Mistakes

**Hiding too much.** If every operation goes through a generic interface, readers struggle to tell what the system does and where errors originate. Only hide decisions that are likely to change or need protection behind a meaningful boundary.

**Hiding the wrong thing.** If the storage module also decides whether an invoice is eligible to be issued, the boundary has stolen domain responsibility. Hide how it is stored; keep issuance rules where business logic is owned.

**An interface identical to the SDK.** Renaming `S3Client.putObject()` to `StoragePort.putObject()` brings little benefit if buckets, object keys, content types, and vendor-specific responses still flow through every layer. The contract should express the application's capability, such as `InvoiceArchive.save(invoice)`.

**Contracts that omit errors and guarantees.** Two adapters share the same method signature, yet one returns before durable persistence and the other returns only after persistence completes. If callers rely on a specific meaning, this difference causes bugs despite identical signatures.

**Creating abstractions before there is a reason.** A stable library used in a single place with no meaningful likelihood of change may not need its own interface layer yet. Abstractions add concepts and maintenance cost; the benefit must justify the risk being hidden.

**Not testing the adapter.** Unit tests with fakes prove that the caller uses the contract properly, not that the real adapter honors the contract. Appropriate contract tests and integration tests are required.

## 10. Testing Levels for Hidden Boundaries

Test both the consumer side and the implementation side:

| Testing Level | What to Verify | Example with `InvoiceArchive` |
| --- | --- | --- |
| Caller unit test | Business rules call the contract properly and react appropriately to results/errors. | `InvoiceService` saves only after the invoice satisfies issuance conditions. |
| Contract test | All adapters adhere to the same public semantics. | Both object storage and SQL adapters save, read, and handle not-found and error cases as promised. |
| Integration test | The adapter connects properly to the real technology. | Verify bucket configuration, access permissions, or database transactions. |
| Composition root test | The right implementation is selected and injected into the caller. | Production uses the configured adapter; tests use a fake adapter. |

A fake should simulate the contract's semantics without needing to simulate the adapter's internal details. Conversely, integration tests should verify properties that fakes cannot prove, such as encoding, access permissions, durability, and transactions.

## 11. Process for Hiding a Design Decision

When you see an implementation decision being used directly by multiple components, follow these steps:

1. **Name the decision:** for example, "invoice storage format" or "storage provider." Avoid starting with a speculative interface name.
2. **Identify the owner:** which module owns the decision, and what need does that module serve?
3. **Find callers and leaked details:** list where concrete bucket names, schemas, SDKs, algorithms, or configurations are being used.
4. **Define a need-level contract:** describe the operations, inputs, outputs, errors, and guarantees the caller genuinely needs.
5. **Encapsulate the implementation:** move SDK usage, data transformations, configuration, and algorithms into the adapter or owning module.
6. **Supply dependencies externally:** use constructor injection or a composition root to select the implementation.
7. **Test the boundary:** test callers with fakes, adapters with contract tests, and real technology with integration tests where needed.
8. **Exercise a change scenario:** swap the provider, schema, or algorithm in a test environment and observe which parts require edits.
9. **Re-evaluate the cost:** confirm the boundary reduces coupling while keeping responsibilities clear, without adding pointless intermediary layers.

## 12. Review Checklist

- Which change-prone decision is being hidden?
- Are multiple components depending on concrete implementation details?
- Does the public contract accurately describe the caller's needs?
- Does the contract expose SDK names, schemas, paths, buckets, or internal algorithms?
- Do business rules and invariants still live in the module that owns them?
- Are errors, timeouts, consistency, and side effects described clearly enough?
- Is implementation selection centralized in a composition root or traceable registry?
- Can the implementation be swapped for a fake or another adapter without the caller knowing the details?
- Are there appropriate unit tests, contract tests, and integration tests for both sides of the boundary?
- Does a concrete change scenario show the impact is contained as expected?

Hiding change-prone design decisions behind a contract helps modules maintain clear ownership and reduces ripple effects. When the contract reflects stable consumer needs while adapters hold volatile details, teams can evolve technologies and implementations without spreading knowledge of those decisions across the entire system.
