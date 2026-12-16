# Isolating an SDK or Database with an Adapter

When a use case calls a vendor SDK or queries a database directly, technical details leak into the business layer. Business code must know data types, how clients are initialized, error rules, and sometimes even library lifecycles. When changing providers or storage mechanisms, multiple places may need to be modified at once.

In **loosely coupled component design**, we want to reduce ripple effects when implementations change while keeping collaboration contracts clear. This hands-on exercise guides you through creating a small port shaped around business needs, implementing that port with an adapter for an SDK or database, and injecting the dependency into the use case. After this exercise, learners will be able to identify boundaries that need protection, translate data inside adapters, and test business logic separately from integration code.

## Practice Context

An e-commerce application needs to collect payment for orders. Initially, `CheckoutService` directly instantiates the payment SDK and calls the provider's API:

```ts
class CheckoutService {
  constructor(private readonly orders: OrderRepository) {}

  async pay(orderId: string, amountMinor: number) {
    const sdk = new ExamplePaySdk(process.env.PAYMENT_SECRET!);
    const charge = await sdk.createCharge({
      reference: orderId,
      amount: amountMinor,
      currency: "VND",
      idempotency_key: `order:${orderId}`,
    });

    await this.orders.markPaid(orderId, charge.id);
    return { status: charge.status, providerChargeId: charge.id };
  }
}
```

This is an illustrative example of a hypothetical SDK. The issue lies in the structure: the business class directly creates the client, reads secret configuration, knows the provider's request/response structure, and returns results carrying the SDK's data types. If the SDK changes, authentication changes, or you want to test without making network calls, the business class must also change.

Initial dependency diagram:

```mermaid
flowchart TD
    A[CheckoutService] --> B[ExamplePay SDK]
    A --> C[OrderRepository]
    B --> D[Payment Provider]
```

The goal is for business logic to depend on an application-defined contract. The adapter translates that contract into concrete SDK calls.

## Step 1: Define the Business Contract

Before writing an interface, ask what the use case needs to do and what outcomes it needs to know. For payment, the business logic needs to request a charge and know whether the transaction was approved or declined. It does not need to know whether the SDK names a field `reference`, `metadata`, or `merchant_order_id`.

We define provider-independent data types:

```ts
type ChargeCommand = {
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
};

type ChargeResult =
  | { status: "approved"; providerReference: string }
  | { status: "declined"; reason: "card_declined" | "insufficient_funds" };

interface PaymentPort {
  charge(command: ChargeCommand): Promise<ChargeResult>;
}
```

`amountMinor` represents the monetary amount in the currency's smallest unit, avoiding floating-point arithmetic for money calculations. `idempotencyKey` enables the provider to recognize repeated requests when network errors occur or the application retries. The contract contains only the data the business logic needs; do not place `ExamplePayCharge` types, client objects, or SDK-specific error codes here.

A good contract typically has the following traits:

- Named after business actions or concepts.
- Exposes only the operations the caller truly needs.
- Uses data types controlled by the application.
- Represents outcomes and errors at a level the business logic can handle.
- Does not mirror the entire API of an external library.

## Step 2: Write an Adapter Wrapping the SDK

The adapter implements `PaymentPort`, receives the SDK via constructor, and translates between the two data models. For example, suppose the hypothetical SDK has its own types:

```ts
type ExamplePayCharge = {
  id: string;
  state: "captured" | "declined";
  declineCode?: string;
};

interface ExamplePayClient {
  createCharge(input: {
    reference: string;
    amount: number;
    currency: string;
    idempotency_key: string;
  }): Promise<ExamplePayCharge>;
}

class ExamplePayTimeoutError extends Error {}
class PaymentUnavailableError extends Error {}
```

The adapter is responsible for translating field names, statuses, and errors from the SDK into the internal contract:

```ts
class ExamplePayAdapter implements PaymentPort {
  constructor(private readonly sdk: ExamplePayClient) {}

  async charge(command: ChargeCommand): Promise<ChargeResult> {
    try {
      const response = await this.sdk.createCharge({
        reference: command.orderId,
        amount: command.amountMinor,
        currency: command.currency,
        idempotency_key: command.idempotencyKey,
      });

      if (response.state === "captured") {
        return {
          status: "approved",
          providerReference: response.id,
        };
      }

      return {
        status: "declined",
        reason:
          response.declineCode === "insufficient_funds"
            ? "insufficient_funds"
            : "card_declined",
      };
    } catch (error) {
      if (error instanceof ExamplePayTimeoutError) {
        throw new PaymentUnavailableError("Payment provider timed out");
      }

      throw error;
    }
  }
}
```

The adapter keeps specific details in one place: `idempotency_key`, `captured`, decline codes, and timeout exceptions. Business code sees only `approved`, `declined`, or a payment-service-unavailable error. Unexpected errors are rethrown so the system can observe real failures instead of turning every technical error into a declined transaction.

In a real system, all provider statuses must be reconciled thoroughly. For instance, `pending` or `requires_action` statuses may need separate representation if the business supports additional authentication. Do not force an incomplete status into `approved` merely to keep the interface simple.

## Step 3: Make the Use Case Depend on the Port

Once the contract exists, update `CheckoutService` to receive `PaymentPort` via constructor:

```ts
interface OrderRepository {
  markPaid(orderId: string, paymentReference: string): Promise<void>;
}

class CheckoutService {
  constructor(
    private readonly payments: PaymentPort,
    private readonly orders: OrderRepository,
  ) {}

  async pay(orderId: string, amountMinor: number) {
    const result = await this.payments.charge({
      orderId,
      amountMinor,
      currency: "VND",
      idempotencyKey: `order:${orderId}`,
    });

    if (result.status === "declined") {
      return result;
    }

    await this.orders.markPaid(orderId, result.providerReference);
    return { status: "paid" as const, orderId };
  }
}
```

`CheckoutService` decides what happens when payment is declined and when the order is marked paid. It does not know which SDK is being used. This is Dependency Inversion in practice: the high-level business layer and the low-level adapter both depend on a stable contract defined by the application.

## Step 4: Wire the Adapter at the Composition Root

The application still must select a concrete implementation. That selection should take place at the startup point (composition root), where configuration, clients, and dependencies are wired together:

```ts
const sdk: ExamplePayClient = new ExamplePaySdk({ apiKey: config.paymentSecret });
const paymentPort: PaymentPort = new ExamplePayAdapter(sdk);
const checkout = new CheckoutService(paymentPort, orderRepository);
```

In this example, `ExamplePaySdk` is a hypothetical library configured with a secret. Do not read environment variables or create the SDK inside `CheckoutService`; infrastructure configuration belongs at the startup wiring point. When switching to another provider, create `OtherPaymentAdapter` implementing `PaymentPort`, then swap the wiring in the composition root. The use case stays unchanged if the business contract does not change.

```mermaid
flowchart TD
    A[CheckoutService] --> P[PaymentPort]
    P -. "implements" .-> B[ExamplePayAdapter]
    B --> S[ExamplePay SDK]
    S --> V[Payment Provider]
    C[Composition Root] -. "injects" .-> A
    C -. "constructs" .-> B
```

## Step 5: Test Both Boundaries Separately

With the port and adapter in place, you can test business logic without a real SDK, while testing the adapter using a fake SDK.

### Testing the use case with fakes

A fake is a simple implementation of the contract used in tests to control outcomes. Example with Vitest:

```ts
import { describe, expect, it, vi } from "vitest";

describe("CheckoutService", () => {
  it("marks the order paid when payment is approved", async () => {
    const payments: PaymentPort = {
      charge: vi.fn().mockResolvedValue({
        status: "approved",
        providerReference: "pay_test_123",
      }),
    };
    const orders: OrderRepository = {
      markPaid: vi.fn().mockResolvedValue(undefined),
    };
    const checkout = new CheckoutService(payments, orders);

    const result = await checkout.pay("order-42", 125000);

    expect(result).toEqual({ status: "paid", orderId: "order-42" });
    expect(orders.markPaid).toHaveBeenCalledWith("order-42", "pay_test_123");
  });

  it("does not mark the order paid when payment is declined", async () => {
    const payments: PaymentPort = {
      charge: vi.fn().mockResolvedValue({
        status: "declined",
        reason: "insufficient_funds",
      }),
    };
    const orders: OrderRepository = {
      markPaid: vi.fn().mockResolvedValue(undefined),
    };
    const checkout = new CheckoutService(payments, orders);

    const result = await checkout.pay("order-43", 125000);

    expect(result).toEqual({ status: "declined", reason: "insufficient_funds" });
    expect(orders.markPaid).not.toHaveBeenCalled();
  });
});
```

These two tests verify the business policy: only mark an order paid when the port returns an approved result. They do not need to initialize an SDK or open network connections.

### Testing the adapter with a fake SDK

The adapter must be tested separately to verify it sends the right data and translates responses accurately:

```ts
describe("ExamplePayAdapter", () => {
  it("maps the application command to the SDK and maps its response", async () => {
    const sdk: ExamplePayClient = {
      createCharge: vi.fn().mockResolvedValue({
        id: "ch_789",
        state: "captured",
      }),
    };
    const adapter = new ExamplePayAdapter(sdk);

    const result = await adapter.charge({
      orderId: "order-42",
      amountMinor: 125000,
      currency: "VND",
      idempotencyKey: "order:order-42",
    });

    expect(sdk.createCharge).toHaveBeenCalledWith({
      reference: "order-42",
      amount: 125000,
      currency: "VND",
      idempotency_key: "order:order-42",
    });
    expect(result).toEqual({
      status: "approved",
      providerReference: "ch_789",
    });
  });
});
```

Add cases for declined, timeout, and unknown errors. Adapter tests verify translation at the boundary; use case tests verify business policy. The two kinds of tests answer two different questions.

## Applying the Same Approach to a Database

If the detail to isolate is a database or ORM, the idea remains identical: define a port according to business needs, then let an adapter implement it using SQL or a concrete storage library.

For example, the business logic needs to find and save customers:

```ts
type Customer = {
  id: string;
  email: string;
  displayName: string;
};

interface CustomerStore {
  findById(id: string): Promise<Customer | null>;
  save(customer: Customer): Promise<void>;
}
```

The SQL adapter maps between storage records and the business model:

```ts
type CustomerRow = {
  customer_id: string;
  email_address: string;
  display_name: string;
};

interface SqlClient {
  queryOne<T>(sql: string, parameters: unknown[]): Promise<T | null>;
  execute(sql: string, parameters: unknown[]): Promise<void>;
}

class SqlCustomerAdapter implements CustomerStore {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Customer | null> {
    const row = await this.db.queryOne<CustomerRow>(
      "SELECT customer_id, email_address, display_name FROM customers WHERE customer_id = ?",
      [id],
    );

    if (!row) return null;

    return {
      id: row.customer_id,
      email: row.email_address,
      displayName: row.display_name,
    };
  }

  async save(customer: Customer): Promise<void> {
    await this.db.execute(
      "INSERT INTO customers (customer_id, email_address, display_name) VALUES (?, ?, ?)",
      [customer.id, customer.email, customer.displayName],
    );
  }
}
```

The example uses `?` placeholders per the syntax of some SQL drivers; adjust for your actual DBMS and library. The adapter is responsible for mapping `customer_id` to `id`, handling queries, and managing driver details. The business model does not need to know column names, row types, or ORM APIs.

For database adapters, three appropriate verification layers should exist:

- Business logic tests using a fake `CustomerStore`, without needing a database.
- Adapter tests with a fake client to verify statements, parameters, and data mapping.
- Integration tests against a test database to verify SQL, constraints, transactions, and real driver behavior.

Do not span transactions across multiple adapters haphazardly. If a use case requires multiple operations to be atomic, explicitly design the transaction boundary and unit of work supported by the storage adapter.

## Self-Directed Exercise

Choose a location in your application that currently depends directly on an SDK or data-access library. Follow these steps:

1. Find every place that initializes the client, calls the SDK, writes queries, or uses library-specific data types.
2. Write a small port describing the exact needs of the use case. Do not copy the entire SDK API into the interface.
3. Create an adapter implementing the port. Translate input data, output data, and errors at this boundary.
4. Update the use case to accept the port via constructor or function parameter.
5. Wire the concrete adapter at the composition root and move infrastructure configuration to the startup location.
6. Write business tests with fakes, then write adapter tests to verify mapping and error handling.
7. Search again for direct references to the SDK or driver in business code and remove remaining dependency paths.

If choosing an SDK, test at least one success outcome, one predictable business error, and one infrastructure failure such as a timeout. If choosing a database, test existing records, missing records, field mapping, and query error behavior.

## Completion Criteria

| Criterion | Required Evidence |
| --- | --- |
| Independent contract | Port does not import or return types from SDK, ORM, or driver |
| Clear adapter responsibility | Adapter encapsulates library calls, data mapping, and error translation at the boundary |
| Business code does not create infrastructure | Use case receives dependencies via constructor or parameter |
| Centralized configuration | Composition root initializes clients and wires concrete implementations |
| Independent tests | Business tests use fakes and adapter tests use fake clients or appropriate integration environments |
| No leaked implementation details | Business code does not directly access SDKs, row types, SQL queries, or library-specific exceptions |

## Mistakes to Avoid

- **Creating a one-to-one interface for every SDK method:** this exposes vendor structure through an intermediate layer. Design the port around the caller's needs.
- **Putting business rules into the adapter:** adapters should translate protocols and data models. Decisions such as whether an order may proceed when payment is declined belong to business logic.
- **Returning raw SDK or ORM objects:** this keeps business code dependent on the library despite having an interface.
- **Swallowing all exceptions:** distinguish business errors, transient errors, and unexpected errors. Translate errors intentionally, preserving information needed for observability and handling.
- **Creating an adapter while still instantiating the SDK in multiple places:** the composition root must manage how implementations are created and wired.
- **Ignoring consistency on retry:** for operations with external side effects, use idempotency keys or equivalent mechanisms and define how to handle uncertain outcomes after timeouts.
- **Over-layering:** a thin adapter with one clear responsibility is usually enough. Only add factories, managers, or extra forwarding layers when they solve a concrete problem.

## Expected Outcome

Upon completion, business code knows only application-defined ports. The adapter is the sole place understanding a specific SDK or driver, while the composition root decides which adapter to use. Consequently, providers or storage technologies can be changed with a smaller edit scope, business policy can be tested without real infrastructure, and integration quality at the boundary can be verified independently.

Evaluate success by the ability to swap implementations without editing business rules, along with how easily a reader can identify contracts, dependency wiring, and data translation points. That is how adapters support loosely coupled design while keeping the structure easy to understand and maintain.
