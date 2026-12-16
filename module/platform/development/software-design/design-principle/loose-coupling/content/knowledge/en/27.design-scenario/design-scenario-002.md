# Replacing Persistence When Business Logic Depends on Entities

A system initially uses a relational database and an ORM. Over time, business entities start inheriting from ORM classes, carrying table-mapping annotations, using lazy-loaded relations, and calling `save()` themselves. Use cases also directly read ORM properties or query types. When the team wants to switch to a document database, another storage service, or a new data access approach, changes can ripple from the storage adapter all the way into business rules.

In **loosely coupled component design**, the goal is to reduce ripple effects when changing implementations while keeping collaboration contracts clear. This scenario requires separating the business model from the persistence model: the entity holds identity and business rules; the repository port describes read/write needs; the adapter converts between the entity and the storage technology's format.

## Scenario: orders tightly coupled to an ORM

Suppose a sales system has an `Order` entity mapped directly with an ORM:

```ts
@Entity("orders")
class Order extends OrmBaseEntity {
  @PrimaryGeneratedColumn("uuid")
  id!: string;

  @Column()
  status!: string;

  @OneToMany(() => OrderLine, (line) => line.order, { lazy: true })
  lines!: Promise<OrderLine[]>;

  async markPaid() {
    this.status = "PAID";
    await this.save();
  }
}
```

The use case directly calls ORM query methods and lazy-loaded relations:

```ts
class PayOrder {
  async execute(orderId: string) {
    const order = await Order.findOneByOrFail({ id: orderId });
    const lines = await order.lines;

    if (lines.length === 0) throw new Error("Order has no lines");
    await order.markPaid();
  }
}
```

This code mixes multiple responsibilities. `Order` simultaneously represents order rules, describes ORM tables and relations, and knows how to persist data. `PayOrder` knows how to query using ORM syntax and must await lazy-loaded relations. If switching to a document database, the team might have to modify the entity, how order lines are loaded, how saving works, and every use case depending on those details.

```mermaid
flowchart TD
    U[PayOrder use case] --> E[ORM Order entity]
    E --> O[ORM base class, annotations, lazy relations]
    E --> DB[(Relational database)]
```

This is bidirectional tight coupling: the business logic knows the storage technology, and the business entity is shaped by the ORM's schema and lifecycle.

## Identify what must remain stable

Before making changes, separate the concepts that are currently mixed together:

| Concept | Question to answer | Where responsibility should live |
| --- | --- | --- |
| Business entity | What identity does the order have, what states are valid, and what actions are allowed? | Domain model |
| Storage contract | What operations does the use case need to find and save an order? | Repository port |
| Storage record | How are tables, columns, documents, or physical structures organized? | Adapter and mapper |
| Queries and transactions | How are reads/writes, concurrency locks, and commits executed? | Storage adapter |

A business entity can still contain both data and behavior. What to avoid is letting it depend on ORM base classes, annotations, sessions, proxies, query builders, or ORM-specific data types. The storage model can change while business invariants remain protected.

## Step 1: Make the entity independent of storage technology

We represent business state using types controlled by the application. The simplified example below focuses on order status and total amount:

```ts
type OrderStatus = "DRAFT" | "PAID";

type OrderSnapshot = {
  id: string;
  customerId: string;
  totalMinor: number;
  status: OrderStatus;
};

class Order {
  private constructor(private state: OrderSnapshot) {}

  static reconstitute(snapshot: OrderSnapshot): Order {
    if (!snapshot.id || !snapshot.customerId) {
      throw new Error("Order identity is required");
    }
    if (!Number.isSafeInteger(snapshot.totalMinor) || snapshot.totalMinor < 0) {
      throw new Error("Order total is invalid");
    }
    if (snapshot.status !== "DRAFT" && snapshot.status !== "PAID") {
      throw new Error("Order status is invalid");
    }

    return new Order({ ...snapshot });
  }

  get id() {
    return this.state.id;
  }

  get status() {
    return this.state.status;
  }

  markPaid() {
    if (this.state.status !== "DRAFT") {
      throw new Error("Only a draft order can be paid");
    }
    this.state.status = "PAID";
  }

  toSnapshot(): OrderSnapshot {
    return { ...this.state };
  }
}
```

`Order` holds identity, validates data upon reconstitution, and guards state transition rules. It does not inherit from `OrmBaseEntity`, contains no annotations, and does not open connections itself. `reconstitute` is the way to instantiate an entity from stored data; it still checks invariants so legacy or invalid data cannot silently create a broken object.

In a larger system, the snapshot can include value objects, lists of order lines, or nested structures. Do not turn the entity into a public data bag: important state changes should go through named behaviors that enforce preconditions.

## Step 2: Define the repository port around business needs

The use case needs to find an order and save changes. It does not need to know whether the data resides in an SQL table or a document:

```ts
type LoadedOrder = {
  order: Order;
  version: number;
};

interface OrderRepository {
  findById(id: string): Promise<LoadedOrder | null>;
  save(order: Order, expectedVersion: number): Promise<void>;
}
```

`version` is metadata used to detect concurrent updates. The port explicitly states that saving must be based on the version the use case read. If another process has already updated the order, the adapter reports a conflict instead of silently overwriting newer changes.

The port should live in the application or domain layer depending on project organization, right where use cases depend on it. The interface should reflect the operations actually needed—such as `findById` and `save`—rather than copying every ORM method or creating an overly generic `GenericRepository<T>`.

## Step 3: Keep business flows working only with entities and ports

The use case no longer calls the ORM directly:

```ts
class PayOrder {
  constructor(private readonly orders: OrderRepository) {}

  async execute(orderId: string) {
    const loaded = await this.orders.findById(orderId);
    if (!loaded) throw new Error("Order was not found");

    loaded.order.markPaid();
    await this.orders.save(loaded.order, loaded.version);

    return { orderId: loaded.order.id, status: loaded.order.status };
  }
}
```

The processing flow remains readable: find the order, check existence, ask the entity to perform business behavior, then save with the read version. `PayOrder` knows no table names, column names, SQL syntax, ORM sessions, or document collections. Dependency Inversion is demonstrated by the use case depending on `OrderRepository`, while concrete adapters implement that contract.

## Step 4: Convert between entities and records using a mapper

Each storage technology can have its own structure. For example, a relational table uses `order_id`, `customer_id`, `total_minor`, and `payment_state`:

```ts
type OrderRow = {
  order_id: string;
  customer_id: string;
  total_minor: number;
  payment_state: "OPEN" | "SETTLED";
  version: number;
};

class OrderMapper {
  toDomain(row: OrderRow): LoadedOrder {
    const status: OrderStatus =
      row.payment_state === "SETTLED" ? "PAID" : "DRAFT";

    return {
      order: Order.reconstitute({
        id: row.order_id,
        customerId: row.customer_id,
        totalMinor: row.total_minor,
        status,
      }),
      version: row.version,
    };
  }

  toRow(order: Order): Pick<OrderRow, "order_id" | "customer_id" | "total_minor" | "payment_state"> {
    const snapshot = order.toSnapshot();
    return {
      order_id: snapshot.id,
      customer_id: snapshot.customerId,
      total_minor: snapshot.totalMinor,
      payment_state: snapshot.status === "PAID" ? "SETTLED" : "OPEN",
    };
  }
}
```

The mapper is responsible for translating between the two models. `PAID` can be persisted as `SETTLED`; physical column names do not need to match business property names. If a document database later stores `status: "paid"` and embeds customer data, the new adapter's mapper will handle that structure. The entity retains the exact same rules.

Do not let the mapper become the place that decides business policy. It only converts representations and verifies whether stored data can be reconstituted into a valid model. Decisions such as whether an order can be paid still belong to the entity or use case.

## Step 5: Implement the adapter for the current database

The SQL adapter executes queries, maps records, and handles version conflicts:

```ts
interface SqlClient {
  queryOne<T>(sql: string, parameters: unknown[]): Promise<T | null>;
  execute(sql: string, parameters: unknown[]): Promise<{ rowCount: number }>;
}

class ConcurrentOrderUpdateError extends Error {}

class SqlOrderRepository implements OrderRepository {
  constructor(
    private readonly db: SqlClient,
    private readonly mapper: OrderMapper,
  ) {}

  async findById(id: string): Promise<LoadedOrder | null> {
    const row = await this.db.queryOne<OrderRow>(
      "SELECT order_id, customer_id, total_minor, payment_state, version FROM orders WHERE order_id = ?",
      [id],
    );

    return row ? this.mapper.toDomain(row) : null;
  }

  async save(order: Order, expectedVersion: number): Promise<void> {
    const row = this.mapper.toRow(order);
    const result = await this.db.execute(
      "UPDATE orders SET customer_id = ?, total_minor = ?, payment_state = ?, version = version + 1 WHERE order_id = ? AND version = ?",
      [row.customer_id, row.total_minor, row.payment_state, row.order_id, expectedVersion],
    );

    if (result.rowCount !== 1) {
      throw new ConcurrentOrderUpdateError("Order changed after it was loaded");
    }
  }
}
```

The `?` placeholders and `rowCount` result type depend on the driver, so a real adapter must adapt to the library in use. The example assumes `version` is incremented atomically in the update statement. If no record matches both `order_id` and `version`, the adapter reports a conflict so the application can decide to reload, retry, or return an appropriate error.

The adapter is also where transactions are defined. If an operation needs to update multiple records within the same atomic unit, the repository can use an internal transaction or a clearly designed unit-of-work port. Do not let entities open transactions themselves or let use cases depend on an ORM transaction object.

## Step 6: Swap storage without changing the use case

When switching to a document database, create a new adapter implementing the same `OrderRepository`. Example of document mapping:

```ts
type OrderDocument = {
  _id: string;
  customer: { id: string };
  amount: { minorUnits: number };
  status: "draft" | "paid";
  revision: number;
};

class DocumentOrderRepository implements OrderRepository {
  constructor(private readonly collection: OrderDocumentCollection) {}

  async findById(id: string): Promise<LoadedOrder | null> {
    const document = await this.collection.findOne({ _id: id });
    if (!document) return null;

    return {
      order: Order.reconstitute({
        id: document._id,
        customerId: document.customer.id,
        totalMinor: document.amount.minorUnits,
        status: document.status === "paid" ? "PAID" : "DRAFT",
      }),
      version: document.revision,
    };
  }

  async save(order: Order, expectedVersion: number): Promise<void> {
    const snapshot = order.toSnapshot();
    const result = await this.collection.replaceOne(
      { _id: snapshot.id, revision: expectedVersion },
      {
        _id: snapshot.id,
        customer: { id: snapshot.customerId },
        amount: { minorUnits: snapshot.totalMinor },
        status: snapshot.status === "PAID" ? "paid" : "draft",
        revision: expectedVersion + 1,
      },
    );

    if (result.matchedCount !== 1) {
      throw new ConcurrentOrderUpdateError("Order changed after it was loaded");
    }
  }
}
```

`OrderDocumentCollection` represents the document database library's API and must be defined according to the actual driver. The code illustrates the concept: documents have nested structures, different field names, and their own revision field, yet the adapter still satisfies the exact same `OrderRepository` contract.

At the composition root, swap the implementation wired into the use case:

```ts
const orders: OrderRepository = new DocumentOrderRepository(orderCollection);
const payOrder = new PayOrder(orders);
```

`PayOrder` and `Order` do not need to know which adapter is selected. If the document structure changes or the system switches back to SQL, modifications are primarily confined to the adapter, mapper, configuration, and data migration process.

```mermaid
flowchart TD
    U[PayOrder use case] --> P[OrderRepository port]
    P -. "implements" .-> S[SQL adapter]
    P -. "implements" .-> D[Document adapter]
    S --> R[(Relational database)]
    D --> N[(Document database)]
    C[Composition root] -. "selects adapter" .-> P
```

## Plan data migration

Swapping the adapter does not automatically migrate existing data. A separate migration plan is needed to ensure new data, old data, and application versions work together properly:

1. **Inventory dependencies:** locate where entities inherit from ORM classes, and where annotations, lazy relations, query builders, sessions, or row types are used directly.
2. **Define the business model and port:** establish identity, invariants, read/write operations, and conflict policies that must stay stable.
3. **Extract the current mapper and adapter:** move queries, mapping, and transactions out of the entity and use cases. Keep the SQL adapter working first to establish a behavioral baseline.
4. **Write characterization tests:** capture current rules such as valid states, totals, relations, ordering, and not-found behavior.
5. **Build the new adapter and migrate data:** define how keys, relations, null values, timestamps, monetary amounts, indexes, and historical data are mapped. Run reconciliation on record counts, keys, and business invariants.
6. **Shift traffic in a controlled manner:** consider a read-only phase from the new store, or migrating by data partition/tenant. If dual-writing is used temporarily, define the canonical source of truth and how to detect and fix discrepancies.
7. **Complete and remove the old path:** only decommission the old store once data is verified, consumers have switched, and rollback procedures have been tested.

Do not maintain dual-writing indefinitely. Two data destinations can drift out of sync when a write succeeds in one store and fails in the other. If a transitional period is needed, use an observable and reconcilable mechanism such as an outbox, change log, or checkpointed sync job.

## Test to protect contracts and business rules

Separating the entity from the ORM allows testing rules without starting a database. For example:

```ts
import { describe, expect, it } from "vitest";

describe("Order", () => {
  it("allows a draft order to be paid", () => {
    const order = Order.reconstitute({
      id: "order-1",
      customerId: "customer-1",
      totalMinor: 25000,
      status: "DRAFT",
    });

    order.markPaid();

    expect(order.status).toBe("PAID");
  });

  it("does not allow a paid order to be paid again", () => {
    const order = Order.reconstitute({
      id: "order-2",
      customerId: "customer-1",
      totalMinor: 25000,
      status: "PAID",
    });

    expect(() => order.markPaid()).toThrow("Only a draft order can be paid");
  });
});
```

Use cases can be tested with a fake repository to verify they invoke the right operations and pass the expected version:

```ts
it("loads the order, applies the rule and saves with its version", async () => {
  const order = Order.reconstitute({
    id: "order-3",
    customerId: "customer-1",
    totalMinor: 25000,
    status: "DRAFT",
  });
  let savedVersion: number | undefined;
  const repository: OrderRepository = {
    findById: async () => ({ order, version: 7 }),
    save: async (_order, version) => { savedVersion = version; },
  };
  const useCase = new PayOrder(repository);

  await useCase.execute("order-3");

  expect(order.status).toBe("PAID");
  expect(savedVersion).toBe(7);
});
```

In addition, mappers must be tested for state conversions, missing data, and invalid values. Each adapter needs integration tests against the real technology to verify queries, transactions, concurrency locks, and connection-loss behavior. A shared contract test suite can be run across all `OrderRepository` implementations to verify they all adhere to `findById` and `save` semantics.

## Trade-offs and common mistakes

| Choice or mistake | Consequence | Remedy |
| --- | --- | --- |
| Entity inherits ORM base class | Domain model depends on storage lifecycle and APIs | Use plain entities with clear business behavior |
| Returning ORM entities directly from repository | Consumers may access proxies, sessions, or lazy relations | Repository returns domain entities or well-defined read models |
| Using one entity for all storage formats | Column names, annotations, and document shapes leak into business logic | Separate domain entities from records/documents and use a mapper |
| Creating an overly generic repository | Contract fails to express real rules and query needs | Design ports around use case operations |
| Mapper contains business rules | Policies get scattered between mapping and entities | Let mappers convert representations; let entities guard invariants |
| Ignoring version or transactions | Concurrent updates can overwrite data or leave partial state | Keep concurrency and transaction semantics in the contract/adapter |
| Thinking swapping the adapter suffices to switch databases | Historical data and sync jobs can still break | Plan migration, reconciliation, and rollback separately |

Decoupling entities from an ORM carries overhead: it requires extra mappers, adapters, and data types. For small applications, a simple data access layer may suffice. The abstraction is worthwhile when it shields business rules from a technology likely to change, or when multiple implementations must adhere to the same contract.

## Design review checklist

Before concluding that the system is ready to change persistence mechanisms, verify:

1. Can business entities be instantiated and tested without initializing an ORM or database?
2. Do business invariants and behaviors reside in entities or use cases rather than ORM callbacks?
3. Do use cases depend on repository ports with explicit operations?
4. Do adapters own queries, sessions, transactions, and driver details?
5. Do mappers convert data without making business policy decisions?
6. Are identity, relationships, ordering, concurrency locks, and transaction semantics preserved when switching stores?
7. Are there tests for entities, use cases, mappers, and adapters at the appropriate boundaries?
8. Does the data migration plan include reconciliation, traffic shifting, and rollback steps?

If any answers are missing, address the corresponding boundary or migration plan before retiring the old persistence mechanism. A loosely coupled design allows changing storage technology without altering the meaning of entities and business rules. Success is demonstrated when adapters take ownership of technical details while the domain model continues to guard the same identity, behavior, and invariants across different storage backends.
