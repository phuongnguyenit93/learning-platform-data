# Switching Payment Providers While Keeping Order Rules Stable

An e-commerce application is using a payment provider's SDK. Over time, the ordering logic begins to depend on that SDK's request types, transaction states, exceptions, and client initialization. When the team needs to switch to another provider due to cost, market coverage, or reliability, they realize that swapping the client is not enough: many ordering rules are pulled into the change as well.

In **loosely coupled component design**, the goal is to reduce ripple effects when changing implementations while keeping collaboration contracts clear. This scenario requires keeping ordering rules stable and isolating provider differences inside the payment adapter. The use case will work with an internal contract; each adapter translates that contract to the corresponding provider's SDK and response model.

## Initial scenario: ordering rules know too much about the SDK

Suppose `PlaceOrderService` checks order placement conditions, calls the payment SDK, and interprets provider-specific states all at once:

```ts
class PlaceOrderService {
  constructor(private readonly orders: OrderRepository) {}

  async place(order: Order) {
    if (order.status !== "DRAFT" || order.totalMinor <= 0) {
      throw new Error("Order cannot be placed");
    }

    const client = createAlphaPaySdkClient(process.env.ALPHAPAY_SECRET!);
    const response = await client.payments.create({
      merchant_reference: order.id,
      amount: order.totalMinor,
      currency_code: "VND",
      capture_now: false,
    });

    if (response.payment_state !== "AUTHORIZED") {
      throw new Error(`Payment state: ${response.payment_state}`);
    }

    order.status = "PLACED";
    order.paymentReference = response.payment_token;
    await this.orders.save(order);
    return order;
  }
}
```

This code has several issues:

- Valid order rules sit right next to payment integration details, making business logic reading and testing dependent on the SDK.
- Field names such as `merchant_reference`, `currency_code`, and `payment_token` leak into the ordering logic.
- The team has to understand AlphaPay's specific `AUTHORIZED` state to decide whether the order can transition to `PLACED`.
- The client and secret are created directly inside the use case, making it difficult to swap implementations or test without initializing the SDK.
- Network errors, declined transactions, and unknown outcomes are not clearly distinguished.

```mermaid
flowchart TD
    U[PlaceOrderService] --> R[Order rules]
    U --> S[AlphaPay SDK]
    S --> P[AlphaPay Provider]
    U --> DB[(OrderRepository)]
```

When switching providers, the team may have to modify ordering rules, state mapping, and order persistence simultaneously. This is a sign of tight coupling: integration details have unexpectedly become part of the business contract.

## Identify ordering rules that must remain stable

Before designing a new adapter, explicitly write down the rules that provider changes must not distort. For example, in this scenario:

1. Only orders in `DRAFT` status can begin placement.
2. An order must have a valid total amount and at least one line item.
3. An order transitions to `PLACED` only when payment has been confirmed in a business-accepted state.
4. A retried order placement request must not create multiple charges for the same attempt.
5. When payment is declined, the order must not be marked as placed.
6. When the payment outcome is unknown, the system must preserve reconciliation capability and must not assume it is declined or successful.

These rules belong to the order model and the use case. A provider may use different state names, but the adapter must translate them into internal outcomes with the same meaning. If a new provider does not support a required business capability, the team needs to decide whether to change the requirement or choose a different provider; do not hide differences by forcing a result into a non-equivalent state.

## Design a stable payment contract

The use case needs to request payment authorization for an order and receive an outcome at the business level. It does not need to know what field names the SDK uses or what object structure represents the transaction.

```ts
type PaymentCommand = {
  orderId: string;
  amountMinor: number;
  currency: string;
  idempotencyKey: string;
};

type PaymentAuthorizationResult =
  | { status: "authorized"; authorizationId: string }
  | { status: "declined"; reason: "card_declined" | "insufficient_funds" }
  | { status: "pending"; providerReference: string };

interface PaymentPort {
  authorize(command: PaymentCommand): Promise<PaymentAuthorizationResult>;
}
```

`PaymentPort` expresses the business need: requesting authorization and receiving a result. `amountMinor` represents the monetary amount in the currency's smallest unit, avoiding floating-point numbers for money calculations. `idempotencyKey` identifies a single payment attempt so the adapter can safely retry using the mechanism supported by the provider.

The `pending` result is critical. Some providers need processing time or require additional authentication. The system must not treat `pending` as `authorized`. Similarly, a timeout may occur after the provider has already received the request; in that case, the outcome may be unknown. The adapter needs to represent this situation with a dedicated state or error so the reconciliation process can handle it.

The contract should accurately reflect the capabilities required by the ordering rules. If the system needs to authorize first and capture later upon shipment, the port may need an additional `capture` operation. If the business only needs immediate payment collection, the contract should explicitly express a `charge` operation. Do not choose method names just because the current SDK calls them that.

## Put rules into the entity and use case

The order entity guards valid state transitions:

```ts
type OrderStatus = "DRAFT" | "AWAITING_PAYMENT" | "PLACED";

class Order {
  constructor(
    readonly id: string,
    readonly totalMinor: number,
    readonly lineCount: number,
    private currentStatus: OrderStatus,
    private currentPaymentAttemptId?: string,
    private currentAuthorizationId?: string,
  ) {}

  get status() {
    return this.currentStatus;
  }

  beginPayment(attemptId: string) {
    if (this.currentStatus !== "DRAFT") {
      throw new Error("Only a draft order can begin payment");
    }
    if (this.lineCount === 0 || this.totalMinor <= 0) {
      throw new Error("Order is not valid for placement");
    }

    this.currentStatus = "AWAITING_PAYMENT";
    this.currentPaymentAttemptId = attemptId;
  }

  markPlaced(attemptId: string, authorizationId: string) {
    if (
      this.currentStatus !== "AWAITING_PAYMENT" ||
      this.currentPaymentAttemptId !== attemptId
    ) {
      throw new Error("Payment attempt does not match the order");
    }

    this.currentStatus = "PLACED";
    this.currentAuthorizationId = authorizationId;
  }

  returnToDraftAfterDecline(attemptId: string) {
    if (
      this.currentStatus !== "AWAITING_PAYMENT" ||
      this.currentPaymentAttemptId !== attemptId
    ) {
      throw new Error("Payment attempt does not match the order");
    }

    this.currentStatus = "DRAFT";
    this.currentPaymentAttemptId = undefined;
  }
}
```

This example illustrates the main state transitions. In a real application, the constructor should be controlled via a factory or an entity reconstitution method to ensure data loaded from storage is also valid. State properties should not be modified directly from controllers or adapters.

The repository and attempt ID generator are other internal contracts:

```ts
interface OrderRepository {
  findById(id: string): Promise<{ order: Order; version: number } | null>;
  save(order: Order, expectedVersion: number): Promise<number>;
}

interface PaymentAttemptIdGenerator {
  next(): string;
}
```

`save` returns the new version so the adapter can enforce optimistic concurrency. The attempt ID is generated once and saved along with the order state before calling the provider. As a result, if the process stops or the network times out, the system has an identifier to continue reconciliation.

## Orchestrate order placement through contracts

The use case only knows about `PaymentPort`, `OrderRepository`, and the attempt ID generator:

```ts
class PlaceOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly payments: PaymentPort,
    private readonly attemptIds: PaymentAttemptIdGenerator,
  ) {}

  async execute(orderId: string) {
    const loaded = await this.orders.findById(orderId);
    if (!loaded) throw new Error("Order was not found");

    const attemptId = this.attemptIds.next();
    loaded.order.beginPayment(attemptId);
    const nextVersion = await this.orders.save(loaded.order, loaded.version);

    const result = await this.payments.authorize({
      orderId,
      amountMinor: loaded.order.totalMinor,
      currency: "VND",
      idempotencyKey: attemptId,
    });

    if (result.status === "declined") {
      loaded.order.returnToDraftAfterDecline(attemptId);
      await this.orders.save(loaded.order, nextVersion);
      return { status: "payment_declined", reason: result.reason } as const;
    }

    if (result.status === "pending") {
      return { status: "payment_pending", reference: result.providerReference } as const;
    }

    loaded.order.markPlaced(attemptId, result.authorizationId);
    await this.orders.save(loaded.order, nextVersion);
    return { status: "placed", orderId } as const;
  }
}
```

The ordering flow still expresses the key rules: validate the order, start an attempt, save the awaiting-payment state, request authorization, and transition to `PLACED` only when confirmed. No provider-specific data types or status codes appear in `PlaceOrder`.

This code snippet is an illustrative skeleton for the main flow. In a real implementation, you must handle version conflicts when saving, infrastructure errors, and recovery when payment succeeds but saving the order fails. Because the `AWAITING_PAYMENT` state was already saved with the attempt ID, a reconciliation process can check the outcome of that attempt and complete the state transition without creating a new transaction.

## Build adapters for each provider

Suppose provider AlphaPay accepts `merchant_reference`, `currency_code`, and returns `payment_state`. The adapter translates these fields to the internal contract:

```ts
interface AlphaPaySdkClient {
  createAuthorization(input: {
    merchant_reference: string;
    amount: number;
    currency_code: string;
    request_key: string;
  }): Promise<{
    payment_token: string;
    payment_state: "AUTHORIZED" | "DECLINED" | "PROCESSING";
    decline_code?: string;
  }>;
}

class AlphaPayAdapter implements PaymentPort {
  constructor(private readonly client: AlphaPaySdkClient) {}

  async authorize(command: PaymentCommand): Promise<PaymentAuthorizationResult> {
    const response = await this.client.createAuthorization({
      merchant_reference: command.orderId,
      amount: command.amountMinor,
      currency_code: command.currency,
      request_key: command.idempotencyKey,
    });

    if (response.payment_state === "AUTHORIZED") {
      return { status: "authorized", authorizationId: response.payment_token };
    }

    if (response.payment_state === "PROCESSING") {
      return { status: "pending", providerReference: response.payment_token };
    }

    return {
      status: "declined",
      reason:
        response.decline_code === "INSUFFICIENT_FUNDS"
          ? "insufficient_funds"
          : "card_declined",
    };
  }
}
```

Provider BetaPay may use different field names and statuses. The second adapter still implements the same `PaymentPort`:

```ts
interface BetaPaySdkClient {
  authorize(input: {
    reference: string;
    payment: { value: number; currency: string };
    idempotency: string;
  }): Promise<{
    authorization_id: string;
    result: "ok" | "rejected" | "in_review";
    reject_reason?: string;
  }>;
}

class BetaPayAdapter implements PaymentPort {
  constructor(private readonly client: BetaPaySdkClient) {}

  async authorize(command: PaymentCommand): Promise<PaymentAuthorizationResult> {
    const response = await this.client.authorize({
      reference: command.orderId,
      payment: { value: command.amountMinor, currency: command.currency },
      idempotency: command.idempotencyKey,
    });

    if (response.result === "ok") {
      return { status: "authorized", authorizationId: response.authorization_id };
    }

    if (response.result === "in_review") {
      return { status: "pending", providerReference: response.authorization_id };
    }

    return {
      status: "declined",
      reason:
        response.reject_reason === "NO_FUNDS"
          ? "insufficient_funds"
          : "card_declined",
    };
  }
}
```

Both adapters understand their respective SDKs and proprietary states. The business logic only understands `authorized`, `declined`, and `pending`. If BetaPay has a state such as requiring additional authentication that cannot be accurately mapped to the current states, extend the contract according to business needs before implementation; never map such a state to `authorized` to avoid handling it.

## Handle timeouts and unknown outcomes

A timeout does not prove that payment failed. The provider may have received and processed the request, but the response was lost in transit. If the application returns the order to `DRAFT` and tries another provider, the customer may be charged twice.

The workflow needs to distinguish at least three cases:

| Outcome | Meaning | Action on order |
| --- | --- | --- |
| `authorized` | Provider confirmed authorization | Transition to `PLACED` per business rules |
| `declined` | Provider confirmed decline | Keep order unplaced; allow user to retry per policy |
| `pending` or timeout with unknown outcome | Cannot yet conclude whether the transaction succeeded or failed | Keep `AWAITING_PAYMENT`, reconcile using attempt ID, and do not arbitrarily send a new request |

The adapter needs to normalize technical errors. A configuration authentication error can be reported as a configuration error; rate-limiting or service-unavailable errors can be classified as transient; a timeout after sending the request needs to be treated as an unknown outcome. Do not convert every exception into `declined`.

The system should persist the attempt ID, selected provider, idempotency key, and attempt status before making the external call. When a webhook arrives or a lookup API is called, the reconciliation process uses that information to confirm the outcome. If the provider supports idempotency, retrying the same attempt must reuse the same key within the scope specified by the provider. Do not generate a new key simply because the previous request timed out.

## Wire adapters at the composition root

The application selects the implementation at initialization time, where configuration and clients are created:

```ts
const paymentClient: BetaPaySdkClient = createBetaPaySdkClient(config.betaPaySecret);
const paymentPort: PaymentPort = new BetaPayAdapter(paymentClient);

const placeOrder = new PlaceOrder(
  orderRepository,
  paymentPort,
  paymentAttemptIdGenerator,
);
```

To switch providers, replace the adapter wired into `PaymentPort` and its corresponding configuration. `PlaceOrder` and the `Order` entity do not need to import or know SDK names. Provider selection can be based on configuration, market, or routing policy defined in the appropriate composition/application layer.

```mermaid
flowchart TD
    U[PlaceOrder] --> O[Order entity and rules]
    U --> P[PaymentPort]
    P -. "implemented by" .-> A[AlphaPayAdapter]
    P -. "implemented by" .-> B[BetaPayAdapter]
    A --> AS[AlphaPay SDK]
    B --> BS[BetaPay SDK]
    C[Composition Root] -. "injects selected adapter" .-> U
```

## Test to prove rules remain unchanged

Do not merely test that the adapter calls the SDK correctly. The primary goal is to prove that ordering rules behave identically whether using the old or the new adapter.

### Testing the entity and use case

Entity tests verify that only valid orders can begin payment and only a pending attempt can confirm placement. Testing `PlaceOrder` uses a fake `PaymentPort` to control outcomes:

```ts
it("places the order only after payment is authorized", async () => {
  const order = draftOrder({ id: "order-17", totalMinor: 50000, lineCount: 1 });
  const orders = new InMemoryOrderRepository(order);
  const payments: PaymentPort = {
    authorize: async () => ({
      status: "authorized",
      authorizationId: "auth-test-17",
    }),
  };
  const useCase = new PlaceOrder(orders, payments, fixedAttemptIds("attempt-17"));

  const result = await useCase.execute("order-17");

  expect(result).toEqual({ status: "placed", orderId: "order-17" });
  expect((await orders.findById("order-17"))?.order.status).toBe("PLACED");
});

it("does not place the order when payment is declined", async () => {
  const order = draftOrder({ id: "order-18", totalMinor: 50000, lineCount: 1 });
  const orders = new InMemoryOrderRepository(order);
  const payments: PaymentPort = {
    authorize: async () => ({ status: "declined", reason: "card_declined" }),
  };
  const useCase = new PlaceOrder(orders, payments, fixedAttemptIds("attempt-18"));

  const result = await useCase.execute("order-18");

  expect(result.status).toBe("payment_declined");
  expect((await orders.findById("order-18"))?.order.status).toBe("DRAFT");
});
```

`draftOrder`, `InMemoryOrderRepository`, and `fixedAttemptIds` are illustrative test helpers. A complete test suite should add cases for invalid orders, order not found, pending payments, version conflicts, and unknown outcomes.

### Contract tests for adapters

Create a shared test suite for all `PaymentPort` implementations. Given the same `PaymentCommand`, verify:

- Results are mapped to `authorized`, `declined`, or `pending` with the right semantics.
- Amount, currency, order ID, and idempotency key are forwarded accurately.
- Authentication errors, rate limits, timeouts, and unexpected errors are classified properly.
- Retrying the same attempt does not create a new transaction if the provider guarantees idempotency.

Adapter tests with fake clients verify request/response translation. Integration tests against a sandbox environment verify the SDK, authentication, webhooks, signatures, and actual provider behavior. Business logic tests do not need network calls; integration tests remain necessary at the boundary.

## Phased provider migration

Swapping the adapter in source code is only part of changing a payment provider. Configuration, secrets, reconciliation data, and traffic must be transitioned in a controlled manner:

1. **Inventory the current contract:** document transaction types, currencies, authorize/capture, refunds, voiding authorizations, additional authentication, webhooks, and error codes currently in use.
2. **Define the internal contract:** identify the operations and outcomes that ordering rules genuinely require. Clarify unknown states and reconciliation procedures.
3. **Build the new adapter:** map requests, responses, states, and errors. Manage secrets and configuration in a secure configuration system.
4. **Run contract and sandbox tests:** verify success, decline, pending, timeout, retry, and webhook scenarios.
5. **Shift traffic in a controlled manner:** select the provider via configuration or rollout percentage. Monitor success rates, declines, pending transactions, timeouts, latency, and reconciliation discrepancies.
6. **Keep open attempts bound to the original provider:** reconcile pending transactions before switching forward. Do not resend a payment with an unknown outcome to another provider.
7. **Complete and decommission the old provider:** only retire it after open transactions, refunds, webhooks, and reconciliations have been handled according to plan.

Do not send the same real payment to both providers to compare responses, as that can cause double charges. If comparison is needed before shifting traffic, use a sandbox or simulated data. Rollback must also preserve the provider information of each payment attempt; changing the default configuration does not make it safe to continue an in-flight transaction on a different provider.

## Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Putting SDK types into `PaymentPort` | Contract remains locked to the old provider | Use internal data types aligned with business needs |
| Letting the adapter decide whether the order is placed | Rules become fragmented per provider | Entity and use case retain decision authority |
| Mapping unknown states to success | Orders may be placed even when payment is incomplete | Represent `pending` or unsupported states explicitly |
| Treating timeouts as declines | Can create duplicate transactions on retry | Keep the attempt and reconcile unknown outcomes |
| Generating a new idempotency key per retry | Provider may create multiple transactions | Persist and reuse the key for the same attempt |
| Routing open attempts to the new provider | Unknown outcome on the old provider, risking double charges | Bind attempts to the selected provider and resolve to finality |
| Testing only the adapter, not ordering rules | Mapping is right but business policy may fail | Test entity/use case with fakes and test adapters separately |
| Assuming two providers share the same capabilities | Missing features like authorize, capture, or additional auth | Compare capabilities and adjust the contract intentionally |

## Verification checklist

Before concluding the provider migration, verify:

1. Does the `Order` entity guard order placement conditions and state transitions without depending on the SDK?
2. Does `PlaceOrder` depend only on `PaymentPort` and necessary internal contracts?
3. Do both the old and new adapters map the same semantics for business outcomes?
4. Have required capabilities such as authorize, capture, refund, and additional authentication been cross-checked?
5. Are the idempotency key and provider for each attempt persisted for reconciliation?
6. Are pending states, timeouts, and unknown errors handled safely?
7. Can the business logic test suite run without calling any provider?
8. Does the adapter have contract tests and sandbox integration tests?
9. Is there a plan for rollout, monitoring, rollback, and handling in-flight transactions?

## Expected outcome

After the change, `Order` continues to guard ordering rules and `PlaceOrder` continues to orchestrate the same business flow. `PaymentPort` defines a stable contract; AlphaPay or BetaPay are merely implementations selectable at the composition root. Differences in requests, responses, errors, and SDKs stay encapsulated inside the adapters.

Success is not merely getting the application to boot with the new SDK. You must prove that orders still obey the same placement rules, are never marked successful when payment is unconfirmed, do not incur duplicate charges on retries, and allow open transactions to be reconciled. When those proofs hold, the team has successfully switched providers while keeping collaboration contracts and ordering rules stable.
