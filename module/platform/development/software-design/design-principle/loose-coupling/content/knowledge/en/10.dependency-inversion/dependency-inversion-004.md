# Implementing Adapters for Databases and External Services

In Dependency Inversion Principle (DIP) design, business logic should not depend directly on infrastructure details such as database libraries, HTTP clients, or provider SDKs. Instead, the business side defines the contracts it needs; adapters at the infrastructure boundary implement those contracts and translate between internal models and concrete technologies.

An **adapter** is a component connecting an application's stable contract with an external system or technology. An adapter may query a database, call a payment API, read files, or send messages. It is responsible for data conversion, protocol handling, and representing errors according to internal contracts.

This lesson focuses on implementing adapters for two common dependency groups:

- **Databases:** repository or data access adapters translating between domain/application models and storage schemas.
- **External services:** integration adapters translating between application ports and provider APIs, SDKs, or protocols.

The goal is to keep business logic dependent on meaningful abstractions while placing connection details, queries, serialization, authentication, and retries at the proper boundary.

## 1. Roles of Ports, Adapters, and the Composition Root

### 1.1. Ports Describe Application Needs

A port is a contract the application or domain needs to fulfill a responsibility. Ports should be named after their usage intent, not after the implementing library or technology.

For example, an order creation use case needs to save and look up orders:

~~~ts
type Order = {
  id: string;
  customerId: string;
  status: "Pending" | "Confirmed" | "Cancelled";
  totalMinorUnits: number;
  currency: string;
};

interface OrderRepository {
  findById(orderId: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}
~~~

This contract expresses a required business capability. It makes no mention of SQL, ORMs, table names, connection strings, or transaction implementation details.

A use case can receive the port via its constructor:

~~~ts
class ConfirmOrder {
  constructor(
    private readonly orders: OrderRepository,
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.findById(orderId);

    if (!order) {
      throw new Error("Order not found");
    }

    if (order.status !== "Pending") {
      throw new Error("Order cannot be confirmed");
    }

    await this.orders.save({
      ...order,
      status: "Confirmed",
    });
  }
}
~~~

The use case knows only the `OrderRepository` contract. When storage changes from SQL to another system, business logic can continue using the same port as long as the contract semantics remain unchanged.

### 1.2. Adapters Implement Ports

An adapter fulfills the contract using a specific technology. For instance, `SqlOrderRepository` might use PostgreSQL, MySQL, or an ORM. The adapter converts data between internal types and persistence types.

A well-designed adapter typically handles these responsibilities:

- Communicating with a specific technology or service.
- Converting data across the boundary.
- Mapping infrastructure errors into errors the application understands.
- Managing details such as queries, HTTP headers, or message schemas.
- Honoring the behavior described in the port.

Adapters should not decide use case business rules. For example, a repository can save an order's status; deciding whether an order is eligible for confirmation belongs to the business logic.

### 1.3. Composition Root Wires Implementations

The composition root is where objects are instantiated and ports are connected to concrete adapters. It usually resides at application startup, in dependency injection container configuration, or in a bootstrap module.

~~~ts
const database = createDatabaseClient(databaseConfig);
const orderRepository = new SqlOrderRepository(database);
const confirmOrder = new ConfirmOrder(orderRepository);
~~~

Here, the startup code knows both the port and the implementation to assemble them. `ConfirmOrder` only accepts `OrderRepository`; it does not look up `SqlOrderRepository` or create database connections itself.

Dependency injection makes this relationship explicit. It also allows swapping the real adapter with a fake in unit tests or using a different adapter in test environments.

### 1.4. Keeping Dependency Direction Clear

A common organizational pattern:

~~~mermaid
flowchart LR
    APP[Application Use Case] --> PORT[OrderRepository Port]
    ADAPTER[SQL Adapter] -.implements.-> PORT
    ADAPTER --> DB[(Database)]
    BOOT[Composition Root] --> APP
    BOOT --> ADAPTER
~~~

In the diagram, the use case depends on the port; the adapter implements the port and depends on the database; the composition root instantiates and wires the components. Source code dependencies of the adapter point toward the abstraction, while at runtime the use case calls the adapter through that abstraction.

Do not place ports in an `infrastructure` package merely because adapters live there. Place contracts close to the side that needs them or in a contracts module with clear ownership.

## 2. Implementing Database Adapters

### 2.1. Do Not Let Storage Schemas Become Domain Contracts

Database schemas are designed around storage, querying, migration, and performance requirements. Domain models are designed to represent concepts, behaviors, and business invariants. The two models can differ.

For example, a database might store:

~~~ts
type OrderRow = {
  order_id: string;
  customer_id: string;
  status_code: string;
  total_minor_units: number;
  currency_code: string;
  created_at: Date;
};
~~~

While the domain uses:

~~~ts
type Order = {
  id: string;
  customerId: string;
  status: "Pending" | "Confirmed" | "Cancelled";
  totalMinorUnits: number;
  currency: string;
  createdAt: Date;
};
~~~

If a use case directly imports `OrderRow` or an ORM entity, it becomes coupled to column names and persistence representations. The repository adapter should be where conversion between the two models occurs.

### 2.2. Write Explicit Persistence Mappers

~~~ts
function toDomainOrder(row: OrderRow): Order {
  switch (row.status_code) {
    case "P":
      return {
        id: row.order_id,
        customerId: row.customer_id,
        status: "Pending",
        totalMinorUnits: row.total_minor_units,
        currency: row.currency_code,
        createdAt: row.created_at,
      };
    case "C":
      return {
        id: row.order_id,
        customerId: row.customer_id,
        status: "Confirmed",
        totalMinorUnits: row.total_minor_units,
        currency: row.currency_code,
        createdAt: row.created_at,
      };
    case "X":
      return {
        id: row.order_id,
        customerId: row.customer_id,
        status: "Cancelled",
        totalMinorUnits: row.total_minor_units,
        currency: row.currency_code,
        createdAt: row.created_at,
      };
    default:
      throw new Error("Unsupported order status in persistence");
  }
}

function toOrderRow(order: Order): OrderRow {
  const statusCode = {
    Pending: "P",
    Confirmed: "C",
    Cancelled: "X",
  }[order.status];

  return {
    order_id: order.id,
    customer_id: order.customerId,
    status_code: statusCode,
    total_minor_units: order.totalMinorUnits,
    currency_code: order.currency,
    created_at: order.createdAt,
  };
}
~~~

Mappers make status code conversions explicit. If the database contains an unsupported code, the adapter should throw a contextual error or trigger a defined compatibility flow; it must never treat unknown data as a successful state.

In real systems, verify runtime data types returned by the driver. Some drivers return decimals as strings to avoid precision loss; avoid coercing them to `number` if value ranges or precision could be altered.

### 2.3. Repository Adapters

The example below uses a database client interface to keep focus on the boundary. The client method names are illustrative; in a real implementation, the adapter calls the driver or ORM API chosen by the project.

~~~ts
interface OrderTableClient {
  findOneById(orderId: string): Promise<OrderRow | null>;
  insertOrUpdate(row: OrderRow): Promise<void>;
}

class SqlOrderRepository implements OrderRepository {
  constructor(
    private readonly ordersTable: OrderTableClient,
  ) {}

  async findById(orderId: string): Promise<Order | null> {
    const row = await this.ordersTable.findOneById(orderId);

    return row ? toDomainOrder(row) : null;
  }

  async save(order: Order): Promise<void> {
    await this.ordersTable.insertOrUpdate(toOrderRow(order));
  }
}
~~~

The adapter keeps persistence details in one place. The use case does not need to know whether data is retrieved via raw SQL, an ORM query builder, or a stored procedure.

### 2.4. Separating Queries and Commands When Needs Differ

Not every data operation needs to live in a single large repository. Some systems have reporting, search, or optimized query requirements that differ from domain write operations.

Ports can be defined according to needs:

~~~ts
interface OrderReader {
  findById(orderId: string): Promise<Order | null>;
}

interface OrderWriter {
  save(order: Order): Promise<void>;
}
~~~

One adapter can implement both, or a separate read adapter can be used if the query model differs substantially. Splitting should be based on responsibilities and reasons to change, rather than creating an interface per SQL statement.

For reporting, dedicated read models can be used instead of hydrating full domain aggregates. What matters is that those read models do not become a backdoor for writing directly into domain-owned data.

### 2.5. Managing Transactions at the Right Boundary

A use case may require multiple operations to succeed or fail together. If each repository opens its own transaction, the application cannot guarantee atomicity for the overall business operation.

A unit-of-work port can be defined:

~~~ts
interface UnitOfWork {
  execute<T>(
    work: (repositories: TransactionRepositories) => Promise<T>,
  ): Promise<T>;
}

interface TransactionRepositories {
  orders: OrderRepository;
  audit: AuditRepository;
}
~~~

The use case uses it to group operations that share a transaction:

~~~ts
class TransferOrderData {
  constructor(
    private readonly unitOfWork: UnitOfWork,
    private readonly orders: OrderRepository,
    private readonly audit: AuditRepository,
  ) {}

  async execute(order: Order): Promise<void> {
    await this.unitOfWork.execute(async (repositories) => {
      await repositories.orders.save(order);
      await repositories.audit.recordOrderChange(order.id);
    });
  }
}
~~~

The `UnitOfWork` adapter can open a database transaction, instantiate repositories bound to the same transaction context, and pass them into the callback. Thus both operations genuinely share the same transaction instead of simply running sequentially. Avoid letting ORM transaction types leak into domain or application contracts whenever possible.

Local transactions guarantee atomicity only within the resources they manage. If the use case also calls a payment service or an independent database, a SQL transaction will not cover those systems automatically. In such cases, consistency patterns such as sagas, compensating actions, or outboxes are required depending on requirements.

### 2.6. Mapping Database Errors

Adapters need to distinguish technical errors from business outcomes:

| Scenario | Appropriate Representation |
|---|---|
| Record not found | Return `null` or a not-found result per the port contract |
| Unique constraint violation | Translate to a meaningful conflict error |
| Lost connection | Infrastructure error, potentially retryable depending on the operation |
| Query timeout | Timeout error; write outcome may be undetermined |
| Deadlock or serialization conflict | Transaction may be retried according to policy |
| Incompatible schema | Deployment or adapter error requiring investigation |

Never pass raw driver exceptions straight into API responses. The adapter can log sanitized technical details and throw a categorized internal error, letting the application or API boundary decide how to respond.

## 3. Implementing Adapters for External Services

### 3.1. Define Ports Around Business Needs

Suppose a use case needs to request a payment. The port should describe business intent:

~~~ts
type AuthorizePayment = {
  orderId: string;
  amountMinorUnits: number;
  currency: string;
  idempotencyKey: string;
};

type PaymentResult =
  | { kind: "Authorized"; transactionId: string }
  | { kind: "Declined"; reasonCode: string }
  | { kind: "Pending"; transactionId: string };

interface PaymentGateway {
  authorize(input: AuthorizePayment): Promise<PaymentResult>;
}
~~~

The port should not require the application to know endpoints, HTTP headers, SDK classes, or provider status codes. Those details belong in the adapter.

### 3.2. Adapters Translate to the Provider's Contract

A provider might expect a different payload:

~~~ts
type ProviderAuthorizeRequest = {
  merchant_reference: string;
  amount: number;
  currency_code: string;
  request_key: string;
};

type ProviderAuthorizeResponse = {
  transaction_ref: string;
  status: string;
  decline_code?: string;
};
~~~

The adapter converts internal data to the provider's payload, calls the HTTP client, validates the response, and maps it back to an internal result:

~~~ts
class HttpPaymentGateway implements PaymentGateway {
  constructor(
    private readonly http: PaymentHttpClient,
    private readonly config: PaymentProviderConfig,
  ) {}

  async authorize(input: AuthorizePayment): Promise<PaymentResult> {
    const request: ProviderAuthorizeRequest = {
      merchant_reference: input.orderId,
      amount: input.amountMinorUnits,
      currency_code: input.currency,
      request_key: input.idempotencyKey,
    };

    const response = await this.http.postAuthorize({
      endpoint: this.config.endpoint,
      apiKey: this.config.apiKey,
      body: request,
    });

    return mapProviderPaymentResponse(response);
  }
}
~~~

The adapter handles protocol translation. The use case receives only `PaymentResult` and branches on business meaning.

### 3.3. Validate Returned Data at Runtime

TypeScript types assist only at compile time. Actual JSON responses can miss fields, have wrong types, or contain new status codes unknown to current code.

Before mapping, parse or validate the response:

~~~ts
function mapProviderPaymentResponse(
  response: unknown,
): PaymentResult {
  const dto = parseProviderAuthorizeResponse(response);

  switch (dto.status) {
    case "authorized":
      return {
        kind: "Authorized",
        transactionId: dto.transaction_ref,
      };
    case "declined":
      return {
        kind: "Declined",
        reasonCode: dto.decline_code ?? "UNSPECIFIED",
      };
    case "processing":
      return {
        kind: "Pending",
        transactionId: dto.transaction_ref,
      };
    default:
      throw new Error("Unsupported payment provider status");
  }
}
~~~

`parseProviderAuthorizeResponse` represents a runtime schema validator. It must reject malformed structures before the mapper accesses fields. If the provider introduces a new status, the adapter must handle it according to compatibility policy rather than silently turning it into `Authorized` or `Declined`.

### 3.4. Translate Provider Errors into Internal Errors

Avoid letting HTTP status codes or SDK exception classes leak into the domain. The adapter can translate:

- HTTP 400 due to invalid input data into a request error or contract error.
- HTTP 401/403 into an integration configuration or authentication error.
- HTTP 429 into a rate-limit error eligible for retry after an appropriate interval.
- HTTP 5xx into a temporary service error.
- Timeouts or lost connections into an undetermined-outcome error if the request may have been processed.
- Provider declines into a business outcome `Declined` if the contract defines it as a valid result.

Distinguishing business outcomes from technical errors is critical. A declined payment is not the same as an unreachable payment service. Use cases may handle the two cases through completely different branches.

## 4. Managing Timeouts, Retries, and Idempotency

### 4.1. Timeouts Are Part of the Operational Contract

Every network call can stall or fail to return a response. Adapters should enforce finite timeouts configured according to service characteristics.

Distinguish among:

- Connection timeout: failed to establish a connection to the provider.
- Response timeout: request was sent, but no response was received yet.
- Internal processing timeout: the adapter or client timed out waiting while the target service may still be processing.

A response timeout does not prove the operation did not happen. For write operations like payment authorization, an idempotency key or status lookup API is required before resending.

### 4.2. Conditional Retries

Retries fit transient errors and operations that are safe to repeat. Policies should specify:

- Which error categories are retryable.
- Maximum retry attempts.
- Increasing wait intervals (backoff).
- Jitter to prevent multiple clients from retrying simultaneously.
- Overall deadline for the entire operation.
- When to stop retrying and escalate to manual handling.

Do not retry unrecoverable business errors such as a declined card or insufficient stock. Do not endlessly retry authentication or misconfiguration errors.

### 4.3. Idempotency for Side-Effecting Operations

Adapters should pass idempotency keys per the provider's contract whenever supported. Retrying the same business intent must reuse the same key within the defined scope so the provider can detect duplicate requests.

Keep in mind:

- Keys must be tied to a specific business operation.
- Do not generate a new key on each retry of the same operation.
- Persist outcomes or transaction references to enable reconciliation.
- Understand the provider's key retention window and key collision rules.
- Do not assume provider-side idempotency replaces internal deduplication in your own system.

### 4.4. Circuit Breakers and Resource Limits

When an external service fails continuously, a circuit breaker can temporarily pause outgoing requests to prevent exhausting threads, connections, or workers. Bulkheads can cap concurrent calls to a provider so its outage does not stall the entire application.

These mechanisms belong in the adapter or shared client layer at the infrastructure boundary. Ports do not need to expose circuit breaker libraries; they need only describe outcomes and errors the application can understand.

## 5. Adapter Security and Configuration

### 5.1. Do Not Hard-Code Connection Details

Adapters should receive configuration from the composition root or application configuration:

- Database endpoints, pool sizes, and timeouts.
- Provider endpoints and API versions.
- Secret references or credential providers.
- TLS, certificates, and proxies if needed.
- Retry policies and deadlines.

Never place API keys, passwords, or private keys in source code, logs, test fixtures, or committed config files. Use a secret manager or the deployment environment's secret management mechanism.

### 5.2. Least-Privilege Permissions by Responsibility

Database adapters should use accounts with the minimum required permissions. Read adapters need only read permissions; write adapters need update permissions only on permitted schemas or tables. For external services, credentials should carry only the scopes needed for the adapter's operations.

Small interfaces express intent in code, yet they do not enforce authorization on their own. Real permissions must be configured and enforced at the database, provider, API gateway, or identity layer.

### 5.3. Connection Lifecycle Management

Connection pools, HTTP clients, and token providers are typically long-lived resources outliving a single request. The composition root or container should manage creating, sharing, and closing them.

Avoid opening a new connection per call when the driver is designed for pooling. Likewise, do not let an adapter close a shared client after each operation. Clearly establish who owns each resource and who is responsible for shutdown.

## 6. Folder Structure and Code Boundaries

A reference layout:

~~~text
src/
  application/
    ports/
      order-repository.ts
      payment-gateway.ts
    use-cases/
      confirm-order.ts
  domain/
    order.ts
  infrastructure/
    database/
      sql-order-repository.ts
      order-row-mapper.ts
    payments/
      http-payment-gateway.ts
      provider-payment-mapper.ts
      provider-response-schema.ts
  bootstrap/
    create-application.ts
~~~

This is only one layout option. You can organize by feature or bounded context instead of by technical layer. What matters is:

- Application/domain does not import infrastructure libraries.
- Adapters depend on ports and concrete technologies.
- Mappers live near the boundary they translate.
- The composition root is where implementations are chosen.
- Do not let a shared package become a dumping ground for unowned abstractions.

## 7. Multi-Level Adapter Testing

### 7.1. Use Case Unit Tests with Fakes

Use cases should be tested without real databases or live provider calls:

~~~ts
const savedOrders: Order[] = [];

const fakeOrders: OrderRepository = {
  async findById(orderId) {
    return {
      id: orderId,
      customerId: "customer-7",
      status: "Pending",
      totalMinorUnits: 12500,
      currency: "USD",
      createdAt: new Date("2026-01-10T10:00:00Z"),
    };
  },

  async save(order) {
    savedOrders.push(order);
  },
};

const useCase = new ConfirmOrder(fakeOrders);
await useCase.execute("order-42");

if (savedOrders[0]?.status !== "Confirmed") {
  throw new Error("Order was not confirmed");
}
~~~

Fakes verify use case behavior against the contract. They do not prove SQL queries or provider connections work properly.

### 7.2. Contract Tests for Adapters

Contract tests verify that an adapter fulfills its port:

- `OrderRepository` returns `null` when an order is not found.
- `save` persists the right fields and can be read back.
- `PaymentGateway` accurately maps provider statuses to internal outcomes.
- Timeouts, declines, and auth errors are distinguished accurately.
- The adapter honors promised idempotency rules.

If multiple interchangeable adapters exist, run the same contract test suite against each implementation to guarantee behavioral compatibility.

### 7.3. Integration Tests for Database Adapters

Use a test database with the real schema and driver to check:

- Mapping between rows and domain objects.
- Transaction commits and rollbacks.
- Unique constraints and optimistic/pessimistic locking if used.
- Migrations from prior schemas to current ones.
- Connection pools and timeouts.
- Sensitive data types such as decimals, timestamps, and enums.

Do not use fakes to replace all persistence testing; fakes cannot catch query bugs or driver differences.

### 7.4. Integration Tests for External Adapters

For external services, use a sandbox or HTTP test server to verify:

- Endpoints, methods, headers, and payloads match the contract.
- Responses are parsed and mapped accurately.
- HTTP status codes and network errors are classified properly.
- Timeouts and retries do not cause duplicate operations.
- API keys are transmitted securely and never appear in logs.
- Unknown or invalid responses are handled according to policy.

Tests against a provider sandbox can still differ from production. Document verification scope clearly and monitor after deployment.

## 8. Observability and Operating Adapters

Because adapters concentrate communication with infrastructure, they should provide useful operational telemetry:

- Latency and error rates.
- Retry counts, timeouts, and open circuit breakers.
- Active connections in pools and waiting connection counts.
- Mapping error rates or invalid schema counts.
- Classified provider status codes.
- Correlation IDs or request IDs to trace an operation.

Logs should include the adapter name, action, error category, duration, and reference ID. Never log credentials, tokens, card data, or sensitive payloads. Information needed for investigation can be masked or replaced with safe identifiers.

For undetermined outcomes after timeouts, establish a reconciliation workflow: query the transaction or reservation status using the persisted reference rather than relying solely on the initial request's logs.

## 9. Common Design Mistakes

### 9.1. Ports Depending on Technology

An interface accepting an ORM model, SQL transaction, or HTTP response directly leaks infrastructure details to the consumer needing an abstraction. Define data types around application needs and translate inside the adapter.

### 9.2. Adapters Containing Business Rules

If a repository decides which orders can be confirmed or a payment adapter decides whether a refund is allowed, responsibilities are mixed. Adapters translate and communicate; domain/use cases make business decisions.

### 9.3. One Giant Adapter for All Services

An `InfrastructureService` combining database, email, payments, files, and message brokers creates an overly wide contract. Split adapters by capability and integration boundary, keeping each port small and cohesive.

### 9.4. Turning Infrastructure Errors into Success Outcomes

Never return an empty object or default state when the database or provider fails. That hides failures and can cause the use case to continue with wrong data. Classify errors and let the application decide how to react.

### 9.5. Retrying Without Idempotency or Deadlines

Retrying a write operation after a timeout can produce duplicate transactions or records. Use idempotency, result lookups, and appropriate retry bounds.

### 9.6. Scattered Composition Roots

If each use case instantiates adapters itself or reads configuration to pick implementations, infrastructure changes become hard to control. Centralize wiring in bootstrap or a clearly owned configuration module.

### 9.7. Using Abstractions Just to Wrap Libraries

An interface with a single method forwarding every SDK type verbatim rarely creates a valuable boundary. Ports must express application needs, and adapters must shield internal models from external contracts.

## 10. Process for Implementing a New Adapter

When integrating a database or external service, follow this sequence:

1. **Identify application needs:** what does the use case need to read, write, or request?
2. **Define the port:** name it after business intent; specify inputs, outputs, and errors.
3. **Identify boundary models:** DTOs, rows, response schemas, or message contracts.
4. **Write mappers and validators:** convert explicitly, validate runtime data, and handle unsupported cases.
5. **Implement the adapter:** place queries, HTTP calls, SDK calls, serialization, and error classification here.
6. **Configure resources:** manage connections, credentials, timeouts, permissions, and lifecycles.
7. **Wire at the composition root:** pass the adapter into the use case via dependency injection.
8. **Write unit and contract tests:** verify client behavior and adapter contract compliance.
9. **Write integration tests:** verify behavior against a real database or sandbox/provider.
10. **Add observability:** measure latency, errors, retries, and reconciliation readiness.
11. **Deploy safely:** handle migrations, versioning, rollout, and rollback according to integration risks.

There is no need to build a new adapter for every internal call. An adapter adds value when it protects a technology boundary or an independent contract.

## 11. Adapter Review Checklist

- [ ] Is the port defined around application needs rather than the technology's API?
- [ ] Does the use case depend only on the abstraction without creating infrastructure connections itself?
- [ ] Does the adapter honor the contract and keep technology details at the boundary?
- [ ] Are persistence models or provider DTOs explicitly mapped to internal models?
- [ ] Is runtime data validated before use?
- [ ] Are business errors and infrastructure errors distinguished?
- [ ] Are transactions used only across resources where atomicity can be guaranteed?
- [ ] Are policies in place for timeouts, retries, idempotency, and undetermined outcomes?
- [ ] Are credentials, access permissions, and connection lifecycles managed securely?
- [ ] Is the composition root the clear place where implementations are wired?
- [ ] Are appropriate unit tests, contract tests, and integration tests present?
- [ ] Do logs, metrics, and traces suffice for troubleshooting without exposing sensitive data?
- [ ] Does the adapter avoid absorbing business rules or becoming an unnecessary forwarding layer?

**Conclusion:** Adapters allow an application to use databases and external services through contracts defined by the business side. Ports describe needs; adapters perform communication and translation; the composition root selects implementations and injects dependencies. When mappers, transactions, errors, retries, security, and tests are placed at the right boundary, changes in infrastructure technology have minimal impact on business logic and the system becomes easier to maintain.
