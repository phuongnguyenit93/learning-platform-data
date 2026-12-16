# Segregating Interfaces by Consumer Need Groups

An interface is a contract that a component provides to its consumers. When an interface contains too many unrelated operations, each caller may have to depend on a large set of methods even though it only needs a small subset. When the contract changes, callers that do not use the new capability may still have to modify code, recompile, or retest.

The Interface Segregation Principle (ISP) recommends designing small interfaces tailored to the actual needs of clients. A client should depend only on the operations it needs to fulfill its responsibility. This organization reduces coupling, clarifies usage permissions, and limits the blast radius when a contract changes.

However, segregating interfaces does not mean creating a separate interface for every single method. Operations that share the same purpose, the same group of users, and tend to change together should be kept in one cohesive contract. This lesson explains how to identify need groups, split contracts to the right granularity, compose multiple capabilities when needed, and test boundaries after segregation.

## 1. Understanding the Interface Segregation Principle

### 1.1. Large Interfaces Create Unnecessary Dependencies

Suppose an e-commerce system has a single general interface for managing products, inventory, orders, and payments:

~~~ts
interface CommerceService {
  findProduct(sku: string): Promise<Product>;
  updateProduct(product: Product): Promise<void>;
  reserveStock(sku: string, quantity: number): Promise<string>;
  releaseStock(reservationId: string): Promise<void>;
  createOrder(input: OrderInput): Promise<Order>;
  cancelOrder(orderId: string): Promise<void>;
  authorizePayment(orderId: string): Promise<PaymentResult>;
  refundPayment(paymentId: string): Promise<void>;
}
~~~

A product lookup screen only needs to read product information. Yet if it receives an object of type `CommerceService`, the contract it sees also includes operations to edit products, reserve stock, cancel orders, and refund payments.

This creates several problems:

- The client depends on many concepts unrelated to its responsibility.
- A change in the large contract can affect many clients.
- Test doubles used in testing must implement many unnecessary methods.
- Usage permissions are hard to constrain: a read-only client is handed write capabilities and other business operations.
- The interface becomes a technical or implementation-centric dumping ground rather than reflecting usage needs.

### 1.2. Definition of ISP

ISP states that **clients should not be forced to depend on methods they do not use**.

In design, this usually means:

1. Identify which capabilities each client needs to complete its task.
2. Group related operations into small, meaningful contracts.
3. Have clients depend on the contracts matching their needs.
4. Keep implementations responsible for fulfilling the contracts they support.
5. Compose multiple contracts where a client genuinely needs multiple capabilities.

The goal is to reduce unnecessary dependencies between client and provider while keeping each contract internally cohesive.

### 1.3. Segregating by Client and Role

A client is a component that uses an interface. A client can be:

- A use case or application service.
- A business module.
- A UI screen or API handler.
- A worker processing messages.
- An adapter integrating with an external system.
- A background job or report.

Two clients calling the same provider can have very different needs. For example, a lookup screen needs to read products; a catalog update job needs to edit product details; an ordering workflow needs to check and reserve stock. All three do not have to depend on the same large interface.

## 2. Identifying Consumer Need Groups

### 2.1. Start from the Behaviors Clients Actually Invoke

Do not start by splitting interfaces by method count or by existing classes. List the clients and the behaviors each client uses.

For example:

| Client | Need | Operations Used |
|---|---|---|
| ProductSearch | Display product info | Find product by SKU |
| ProductAdmin | Update catalog | Find and update products |
| PlaceOrder | Create order and hold stock | Check reservability, create reservation |
| CancelOrder | Cancel order | Release reservation |
| PaymentWorkflow | Process payment | Authorize and refund |
| SalesReport | Aggregate sales | Read completed order data |

This table reveals natural need groups: catalog reading, catalog administration, reservation management, payment processing, and report data reading.

### 2.2. Group Operations That Share the Same Purpose

A group of operations should make sense to both client and provider. Consider:

- Operations that serve the same business goal.
- Operations typically used together by a group of clients.
- Operations sharing the same access permissions or security conditions.
- Operations sharing the same lifecycle and tending to change together.
- Operations sharing the same error semantics and consistency requirements.

For example, reading products and updating products both relate to the catalog, yet their permissions and client groups differ. You can separate `ProductReader` and `ProductEditor`. Conversely, finding a product by SKU and searching by name can belong together in `ProductReader` if both serve catalog reading needs.

### 2.3. Do Not Confuse Small Interfaces with Cohesive Interfaces

A single-method interface is not automatically good design. If multiple methods together serve one stable capability, splitting them into separate interfaces can force clients to declare many dependencies and make the contract harder to understand.

Evaluate using these questions:

- Which clients need this group of operations?
- Do the operations share the same business goal?
- Do they have the same reason to change?
- Is any client forced to depend on an operation it cannot or should not call?
- Does splitting make the contract clearer and reduce ripple changes?

A tiny interface with no business meaning, reflecting only source-code layout, can increase the number of concepts the team must maintain.

## 3. Refactoring from a Large Interface to Need-Based Contracts

### 3.1. Initial Interface

Suppose a system has an interface for managing office devices:

~~~ts
type DocumentFile = { content: Uint8Array };
type ScanFile = { content: Uint8Array };

interface OfficeDevice {
  print(document: DocumentFile): Promise<void>;
  scan(): Promise<ScanFile>;
  fax(number: string, document: DocumentFile): Promise<void>;
  staple(copies: number): Promise<void>;
}
~~~

A basic printer only supports printing. A scanner only supports scanning. A multifunction device supports printing, scanning, and faxing.

If a client only needs printing yet receives `OfficeDevice`, it depends on `scan`, `fax`, and `staple`. A basic printer implementation might also have to provide unsupported methods or throw errors when those methods are called.

The following example is a sign of an ill-fitting contract:

~~~ts
class BasicPrinter implements OfficeDevice {
  async print(document: DocumentFile): Promise<void> {
    // Send document to the printer.
  }

  async scan(): Promise<ScanFile> {
    throw new Error("Scanning is not supported");
  }

  async fax(number: string, document: DocumentFile): Promise<void> {
    throw new Error("Fax is not supported");
  }

  async staple(copies: number): Promise<void> {
    throw new Error("Stapling is not supported");
  }
}
~~~

Methods throwing unsupported errors are not always wrong, but if implementations frequently have to report that part of the contract is unsupported, that is a signal to reconsider how capabilities are grouped.

### 3.2. Splitting by Capability

The interface can be split into focused contracts:

~~~ts
interface Printer {
  print(document: DocumentFile): Promise<void>;
}

interface Scanner {
  scan(): Promise<ScanFile>;
}

interface Fax {
  sendFax(number: string, document: DocumentFile): Promise<void>;
}

interface Stapler {
  staple(copies: number): Promise<void>;
}
~~~

Implementations only declare the capabilities they actually support:

~~~ts
class BasicPrinter implements Printer {
  async print(document: DocumentFile): Promise<void> {
    // Send document to the printer.
  }
}

class MultiFunctionDevice
  implements Printer, Scanner, Fax {
  async print(document: DocumentFile): Promise<void> {
    // Print document.
  }

  async scan(): Promise<ScanFile> {
    // Scan document.
    return { content: new Uint8Array() };
  }

  async sendFax(
    number: string,
    document: DocumentFile,
  ): Promise<void> {
    // Send fax.
  }
}
~~~

The printing client only depends on `Printer`:

~~~ts
class PrintJob {
  constructor(private readonly printer: Printer) {}

  async execute(document: DocumentFile): Promise<void> {
    await this.printer.print(document);
  }
}
~~~

The scanning client only depends on `Scanner`. A multifunction device can implement multiple interfaces, while each client only receives the capability it needs.

### 3.3. Composing Interfaces in Clients That Need Multiple Capabilities

A workflow may require multiple capabilities. In that case, the client can accept multiple distinct dependencies:

~~~ts
class CopyJob {
  constructor(
    private readonly scanner: Scanner,
    private readonly printer: Printer,
  ) {}

  async execute(): Promise<void> {
    const document = await this.scanner.scan();
    await this.printer.print({
      content: document.content,
    });
  }
}
~~~

The `CopyJob` client needs both scanning and printing, so it depends on both contracts. The `PrintJob` client does not need to know `Scanner` exists.

If a multifunction device implements both interfaces, the wiring layer can pass the same object instance into both parameters. Splitting interfaces does not require creating multiple physical objects or separate services.

## 4. Example in an E-Commerce System

### 4.1. Splitting by Client Group

A large `CatalogService` interface might serve multiple needs:

~~~ts
interface CatalogService {
  findBySku(sku: string): Promise<Product | null>;
  search(query: string): Promise<Product[]>;
  create(product: Product): Promise<void>;
  update(product: Product): Promise<void>;
  archive(sku: string): Promise<void>;
  exportCsv(): Promise<Uint8Array>;
}
~~~

Yet clients have different needs:

- The search screen is read-only.
- The admin tool needs to create, edit, and archive products.
- The data export job needs to read the catalog in a format suitable for reporting.

It can be segregated into contracts:

~~~ts
interface ProductReader {
  findBySku(sku: string): Promise<Product | null>;
  search(query: string): Promise<Product[]>;
}

interface ProductWriter {
  create(product: Product): Promise<void>;
  update(product: Product): Promise<void>;
  archive(sku: string): Promise<void>;
}

interface ProductExporter {
  exportCsv(): Promise<Uint8Array>;
}
~~~

Each client then receives only the appropriate group of operations:

~~~ts
class ProductSearch {
  constructor(private readonly products: ProductReader) {}

  async execute(query: string): Promise<Product[]> {
    return this.products.search(query);
  }
}

class ProductAdministration {
  constructor(private readonly products: ProductWriter) {}

  async rename(product: Product, newName: string): Promise<void> {
    await this.products.update({ ...product, name: newName });
  }
}

class CatalogExportJob {
  constructor(private readonly exporter: ProductExporter) {}

  async execute(): Promise<Uint8Array> {
    return this.exporter.exportCsv();
  }
}
~~~

`ProductSearch` does not depend on write capabilities. `ProductAdministration` does not need to know how CSV export works. `CatalogExportJob` does not need permission to update the catalog.

### 4.2. One Implementation Can Provide Multiple Interfaces

If a single adapter handles reading, writing, and exporting, it can implement multiple contracts:

~~~ts
class SqlCatalog
  implements ProductReader, ProductWriter, ProductExporter {
  async findBySku(sku: string): Promise<Product | null> {
    // Query product by SKU.
    return null;
  }

  async search(query: string): Promise<Product[]> {
    // Search catalog.
    return [];
  }

  async create(product: Product): Promise<void> {
    // Insert product.
  }

  async update(product: Product): Promise<void> {
    // Update product.
  }

  async archive(sku: string): Promise<void> {
    // Archive product.
  }

  async exportCsv(): Promise<Uint8Array> {
    // Generate export data.
    return new Uint8Array();
  }
}
~~~

The dependency wiring layer can pass this adapter under each contract type:

~~~ts
const catalog = new SqlCatalog();

const search = new ProductSearch(catalog);
const administration = new ProductAdministration(catalog);
const exportJob = new CatalogExportJob(catalog);
~~~

Each client only sees the interface type required by its constructor. Thus, a shared implementation can still serve multiple needs without forcing every client to depend on the full API surface.

In larger systems, separate adapters can be used if read, write, and export have different lifecycles, permissions, or technologies. That decision should be based on responsibilities and operational requirements, not merely on interface count.

## 5. Segregating Interfaces Across Architectural Layers

ISP does not apply only to interfaces in a programming language. The same principle applies across multiple boundaries.

### 5.1. Interfaces in Source Code

At the class or module level, clients depend on abstractions describing the exact capabilities needed. This often combines with Dependency Inversion and dependency injection:

- The business module defines the required contract.
- The adapter implements that contract.
- The composition root chooses the implementation and injects it into the client.
- Unit tests can replace the adapter with a fake that only needs to implement the small contract.

### 5.2. Consumer-Facing APIs

A large REST API may lump many operations into a generic endpoint or a broad API client with excessive permissions. It can be organized by need groups:

- Catalog read API.
- Catalog administration API.
- Stock reservation and release API.
- Order status lookup API.
- Payment processing API.

Each group does not necessarily need to be a separate service or hostname. They can be routes or resources within the same service. What matters is that contracts, access permissions, and responsibilities are clearly defined.

For example:

| API Group | Need | Typical Permission |
|---|---|---|
| Product Query | Find and read products | Read |
| Product Administration | Create, update, archive products | Write |
| Inventory Reservation | Reserve and release stock | Reserve / Release |
| Order Status | Look up order status | Read |
| Payment Operations | Authorize or refund | Payment-specific |

Splitting routes does not automatically create security. The system must still enforce authorization on the server and authenticate callers for every operation.

### 5.3. Event Contracts and Message Consumers

Consumers usually need only one event type or a group of related events. An overly large event schema containing many internal fields forces consumers to depend on unnecessary details.

Publish data meaningful to recipients, manage versions, and avoid using a catch-all event to dump every piece of system information. If a consumer needs additional data, consider a dedicated query contract or an event tailored to that purpose.

### 5.4. Permissions and Data Access Scopes

Interface segregation also helps constrain the capabilities granted to a client. A reporting job that only needs read access should not receive a contract capable of deleting or updating business data.

However, interfaces in source code do not replace access controls at the database, API gateway, or identity system. Actual permissions must be configured and tested at the corresponding security boundaries.

## 6. Choosing the Right Level of Segregation

### 6.1. Signs an Interface Is Too Large

Consider splitting an interface when:

- A client uses only a small fraction of the total methods.
- Different clients use nearly disjoint subsets of methods.
- Implementations must throw errors or return "unsupported" for several methods.
- Changing one capability forces unrelated clients to change.
- The contract mixes multiple responsibilities or distinct permission levels.
- A client must mock a huge number of methods just to test a simple behavior.

These are signals to investigate, not mechanical counting rules. An interface with many methods can still be reasonable if they belong to the same capability and are used by clients as a cohesive group.

### 6.2. Signs of Over-Segregation

Segregation can also go too far:

- Every method has its own interface even though those methods are always used together.
- A client must accept too many tiny dependencies just to perform a simple business operation.
- Interfaces cannot be described with a clear role or capability name.
- Changing a simple rule forces updating a batch of single-method contracts.
- An orchestration class exists solely to glue tiny interfaces together without adding business meaning.

In that case, group operations that share the same purpose, the same clients, and the same reason to change. ISP aims for necessary, cohesive dependencies—not maximizing the number of interfaces.

### 6.3. Decision Table

| Question | If Yes | Action |
|---|---|---|
| Does a client have methods it never uses? | Redundant dependency exists | Consider splitting by need |
| Do methods serve distinct roles? | Contract may hold multiple responsibilities | Regroup by capability |
| Are the methods always used together? | They may belong to one cohesive contract | Keep together if sensible |
| Do implementations often report unsupported methods? | Contract does not reflect real capabilities | Split by capability |
| Must clients wire too many tiny interfaces? | Contracts may be fragmented | Group related operations |
| Do read and write permissions differ significantly? | There is a permission boundary to protect | Split contracts and enforce authorization |

## 7. Combining ISP with Dependency Inversion and Dependency Injection

ISP determines which contracts a client needs. Dependency Inversion directs high-level modules to depend on appropriate abstractions. Dependency injection supplies implementations to clients from the outside.

For example, the place-order use case only needs stock reservation:

~~~ts
interface StockReservation {
  reserve(input: {
    sku: string;
    quantity: number;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}

class PlaceOrder {
  constructor(
    private readonly stock: StockReservation,
  ) {}

  async execute(
    sku: string,
    quantity: number,
    requestId: string,
  ): Promise<string> {
    const result = await this.stock.reserve({
      sku,
      quantity,
      requestId,
    });

    return result.reservationId;
  }
}
~~~

This use case does not need to know how to release reservations, adjust quantities, or export reports. A cancel-order use case can depend on a different contract:

~~~ts
interface StockRelease {
  release(input: {
    reservationId: string;
    requestId: string;
  }): Promise<void>;
}
~~~

One adapter can implement both interfaces. The wiring layer passes the exact capability to each client:

~~~ts
const inventoryAdapter = new InventoryAdapter(database);

const placeOrder = new PlaceOrder(inventoryAdapter);
const cancelOrder = new CancelOrder(inventoryAdapter);
~~~

The constructors restrict the surface area each use case can access. This is how the three ideas work together:

- ISP keeps the contract just right for the client.
- Dependency Inversion keeps dependencies pointing toward abstractions.
- Dependency injection selects the concrete implementation at the composition root.

## 8. Testing After Segregation

### 8.1. Unit Tests Around the Contract the Client Needs

When a client depends on a small interface, a fake in unit tests only needs to implement the behavior the client uses:

~~~ts
const calls: Array<{
  sku: string;
  quantity: number;
  requestId: string;
}> = [];

const fakeStock: StockReservation = {
  async reserve(input) {
    calls.push(input);
    return { reservationId: "res-101" };
  },
};

const useCase = new PlaceOrder(fakeStock);

const reservationId = await useCase.execute(
  "BOOK-01",
  2,
  "req-101",
);

if (reservationId !== "res-101") {
  throw new Error("Unexpected reservation result");
}

if (calls.length !== 1 || calls[0].quantity !== 2) {
  throw new Error("Unexpected reserve call");
}
~~~

The test focuses on `PlaceOrder`'s behavior. It does not need to stub scanning, faxing, or refunds since the use case does not use them.

### 8.2. Contract Tests for Implementations

When an adapter implements multiple interfaces, each published contract must be tested:

- `ProductReader` returns search results following published conventions.
- `ProductWriter` protects update rules and handles conflicts.
- `StockReservation` handles duplicate requests per the idempotency contract.
- `StockRelease` only releases valid reservations.

The same contract test suite can be run against multiple adapters if they must follow the same behavior.

### 8.3. Integration Tests and Permission Tests

Unit tests do not verify permission configurations in the real system. Add integration tests or appropriate security tests to confirm:

- Clients are only allowed to invoke granted operations.
- The API rejects write requests when the caller only has read permissions.
- Adapters handle schemas, transactions, and resource errors properly.
- Different implementations still satisfy the same contract within guaranteed bounds.

Interface segregation helps model usage rights in code, but authorization must be enforced at boundaries that can be called externally.

## 9. Refactoring a Large Interface Step by Step

When a system already has many clients depending on a large interface, do not split it by mass-renaming before understanding the callers.

1. **Find all clients:** locate where the current interface is injected, called, or mocked.
2. **Build a usage matrix:** record which methods each client uses.
3. **Group by need:** identify capabilities that share the same purpose and client group.
4. **Define new contracts:** name them by role or capability, and clarify inputs, outputs, and errors.
5. **Update implementations:** have adapters implement the appropriate interfaces; do not add dummy methods just to satisfy a contract.
6. **Migrate clients group by group:** replace the large dependency with the small contract the client actually needs.
7. **Test contracts:** verify adapters and clients preserve correct behavior.
8. **Remove the old contract:** only after no clients remain and the compatibility plan is complete.
9. **Update documentation:** document clients, capabilities, adapters, and corresponding permissions.

If the interface is a public API used by external systems, a versioning plan and migration window are required. Changing an internal interface cannot be treated the same as changing a public API.

## 10. Common Design Mistakes

### 10.1. Splitting by Class Instead of by Need

Creating an interface for every class or every method can make contracts mirror implementation structure rather than business capabilities. Start from clients and the responsibilities they need.

### 10.2. Using a Large Interface as a Catch-All

A generic interface like `ApplicationService` or `Manager` can become a dumping ground for many responsibilities. Examine the client groups and each group's reason to change.

### 10.3. Using Small Interfaces to Dodge Responsibility

If an operation involves multiple related business steps, splitting them into separate interfaces does not mean the client should orchestrate every detail itself. You can provide a use case or facade with business meaning while keeping internal capabilities segregated where appropriate.

### 10.4. Confusing ISP with Security Access Control

An interface with only read methods does not by itself prevent a user from writing data if the API or database still grants write permissions. Enforce real permissions at the server, gateway, and storage layers.

### 10.5. Creating Too Many Duplicate Contracts

If multiple interfaces describe the exact same behavior under different names, the team has to maintain redundant definitions and adapters. A shared abstraction can be used when semantics and lifecycle are genuinely identical. Split only when clients have distinct needs, permissions, or reasons to change.

## 11. Interface Evaluation Checklist

Before accepting an interface or API, verify:

- [ ] Have all clients using the contract been identified?
- [ ] Does each client depend only on the operations needed for its responsibility?
- [ ] Do the operations in one interface share the same purpose and reason to change?
- [ ] Do any implementations have to report unsupported methods in the contract?
- [ ] Does the interface name express a clear role or capability?
- [ ] Can clients needing multiple capabilities compose interfaces cleanly?
- [ ] Can an implementation satisfy multiple interfaces without leaking internal details?
- [ ] Are read, write, and sensitive operations checked at security boundaries?
- [ ] Are there unit tests for clients and contract tests for implementations?
- [ ] Does the split reduce dependencies and change blast radius without creating fragmented contracts?
- [ ] Does a public API have a compatibility and versioning plan when needed?

**Conclusion:** Segregating interfaces by consumer need groups ensures each client depends only on necessary capabilities. Group operations by role, purpose, and reason to change; keep contracts small yet cohesive; compose multiple capabilities in clients that genuinely need them; and test contracts at boundaries. Combined with Dependency Inversion and dependency injection, ISP reduces unnecessary coupling, increases implementation substitutability, and limits ripple effects as the system evolves.
