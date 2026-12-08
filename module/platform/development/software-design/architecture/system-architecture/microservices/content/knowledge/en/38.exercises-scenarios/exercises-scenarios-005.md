# Simulating a Timeout After the Payment Gateway Has Accepted a Transaction

## 1. Objective

In a Microservices system, a payment operation typically traverses multiple components: client, API Gateway, Order Service, Payment Service, bank or external payment gateway, and back to the system via synchronous responses or asynchronous webhooks.

A very common failure scenario occurs when Payment Service sends a payment request and the gateway accepts it—even forwarding it to the bank—but the response is lost on the return path. Payment Service hits its wait deadline and observes only a timeout. It cannot conclude that the transaction failed.

This is an **ambiguous outcome**: the request might not have been processed yet, might still be processing, might have succeeded, or might have failed; the caller lacks sufficient evidence to distinguish among these cases.

If the service immediately sends a new payment command with a different identifier, the customer may be charged twice. If the service marks the payment failed while the gateway collected funds, the order and payment ledger diverge. If the service holds the request open indefinitely, resources are exhausted and the user has no status visibility.

This lesson simulates a timeout occurring **after the gateway has accepted the transaction**, and designs safe handling around it. The focus is on:

- Distinguishing timeouts before sending, during sending, and after gateway acceptance.
- Understanding why a timeout does not equal transaction failure.
- Designing payment states with `UNKNOWN`/`PENDING` and valid state transitions.
- Using stable idempotency keys for a single payment intent.
- Querying transaction status using a merchant reference or provider transaction ID.
- Handling webhooks, polling, duplicate notifications, and out-of-order events.
- Separating Order state from Payment state and defining the source of truth.
- Using transactional outbox, sagas, and reconciliation for distributed workflows.
- Building a mock gateway capable of accepting a command and dropping the response.
- Testing retries, crashes, duplicate requests, delayed callbacks, and recovery.
- Monitoring financial risk with business metrics, audit trails, and alerts.

Examples use Java/Spring Boot, REST APIs, and a mock payment gateway. States, endpoints, and code snippets are learning models; real contracts must follow payment provider documentation, banking policies, security regulations, and organizational finance procedures.

## 2. Realistic Scenario

A customer clicks Pay for order `ORD-1001` worth 250,000 VND.

Initial flow:

~~~text
Customer
   |
   v
Checkout API
   |
   v
Order Service
   |
   v
Payment Service
   |
   | POST /charges
   v
Payment Gateway
   |
   v
Bank / Card Network
~~~

At 10:00:00, Payment Service sends a charge request. The gateway receives the request, records the merchant reference, and forwards the transaction to the payment network. However, the HTTP response is lost due to a network interruption. Payment Service waits 3 seconds and times out.

What Payment Service knows:

- It sent the request.
- The connection timed out.
- It received no final response.
- It has no proof that the gateway rejected or completed the transaction.

What Payment Service **cannot infer**:

- The gateway never received the request.
- The bank did not process it.
- The customer was not charged.
- The transaction definitely failed.

Illustrative timeline:

| Timestamp | Event | Payment Service Perspective |
|---|---|---|
| 10:00:00.000 | Begins sending charge request | Sending |
| 10:00:00.120 | Gateway receives request | Unknown |
| 10:00:00.250 | Gateway creates provider transaction | Unknown |
| 10:00:00.600 | Bank approves | Unknown |
| 10:00:00.700 | Gateway prepares response | Unknown |
| 10:00:03.000 | Client times out | Knows only that outcome is unknown |
| 10:00:04.000 | Gateway sends webhook | May not have arrived yet |
| 10:00:05.000 | Payment Service queries status | Can verify outcome |
| 10:00:06.000 | Payment Service updates to `PAID` | Once valid evidence is obtained |

This is one example event order. In real systems, webhooks can arrive before the timeout, after the timeout, multiple times, or never; synchronous responses and webhooks can race to update the same payment.

## 3. Distinguishing Timeouts From Business Failures

A timeout is a communication-layer observation: the caller did not receive a reply within its deadline. It does not definitively describe server-side business state.

Cases can be classified as:

| Situation | What the Caller Knows | Risk |
|---|---|---|
| Timeout before request leaves client | Request likely not sent | Lower, though client/network semantics must be verified |
| Connect timeout | Could not establish connection to peer | Application request usually not sent; verify network/proxy layer |
| Write timeout | Part or all of the request may have been sent | Uncertain outcome |
| Read timeout after sending | Peer may have received and processed the request | Transaction may have been created |
| Gateway returns 4xx validation | Gateway rejected per contract | Can conclude request error if response is trustworthy |
| Gateway returns 5xx | Error may have occurred before or after processing | Do not automatically assume no side effect occurred |
| Gateway returns 202 Accepted | Gateway accepted for asynchronous processing | No final payment outcome yet |
| Gateway returns final success | Evidence per provider contract | Still must persist and reconcile |

Not all HTTP 5xx codes carry identical semantics. A gateway may commit a transaction and fail while serializing the response, or a reverse proxy may return 502 even though the backend completed. Read the provider's contract and status-lookup capabilities carefully.

### 3.1. Timeout Is an Observed Result, Not a Payment State

Model them separately:

- **Transport result:** `SUCCESS_RESPONSE`, `DEFINITE_REJECTION`, `TIMEOUT`, `CONNECTION_ERROR`.
- **Payment business state:** `CREATED`, `SUBMITTED`, `PENDING`, `AUTHORIZED`, `CAPTURED`, `FAILED`, `CANCELLED`, `REFUNDED`, `UNKNOWN`/`REQUIRES_RECONCILIATION`.

A transport timeout must not automatically map to payment `FAILED`. Payment can be placed in `PENDING`/`UNKNOWN` for subsequent verification.

## 4. Payment States and State Machine

An explicit state machine prevents invalid state transitions.

Example:

~~~text
CREATED
   |
   v
SUBMITTED
   |
   +------> PENDING / UNKNOWN
   |             |
   |             +------> AUTHORIZED
   |             |
   |             +------> CAPTURED
   |             |
   |             +------> FAILED
   |
   +------> AUTHORIZED
   |
   +------> CAPTURED
   |
   +------> FAILED

AUTHORIZED
   |
   +------> CAPTURED
   |
   +------> VOIDED

CAPTURED
   |
   +------> PARTIALLY_REFUNDED
   |
   +------> REFUNDED
~~~

State meanings:

- `CREATED`: payment intent created internally, not yet sent to provider.
- `SUBMITTED`: dispatch to provider has started.
- `PENDING`: provider confirmed processing or final result is pending.
- `UNKNOWN`: caller lost visibility into outcome; query/reconciliation required.
- `AUTHORIZED`: funds authorized/held, not necessarily captured yet.
- `CAPTURED`/`PAID`: transaction captured/settled per provider semantics.
- `FAILED`: provider confirmed terminal failure per contract.
- `VOIDED`/`CANCELLED`: authorization or transaction cancelled per workflow.
- `PARTIALLY_REFUNDED`: part of the amount has been refunded.
- `REFUNDED`: refunded according to defined rules.

Do not merge `AUTHORIZED` and `CAPTURED` if the business uses two steps. For certain payment methods, providers expose different states; build mappings strictly from official documentation.

### 4.1. `UNKNOWN` Is Not a Terminal State

`UNKNOWN` represents uncertainty on the merchant system's side. It must trigger a verification workflow:

1. Query the provider using the merchant reference or provider transaction ID.
2. If the provider reports `PENDING`, retain state and schedule another check per policy.
3. If the provider reports success, verify amount, currency, merchant account, and reference before updating.
4. If the provider reports definitive failure, update to `FAILED`.
5. If the provider does not find the transaction, do not immediately send a new charge; check lookup semantics, consistency delays, and whether the first request is not yet indexed.
6. If the processing window expires with the outcome still unclear, escalate to reconciliation/manual review by risk tier.

### 4.2. Forbid Arbitrary State Transitions

Invalid examples:

~~~text
CAPTURED -> FAILED
REFUNDED -> CAPTURED
FAILED_FINAL -> AUTHORIZED
~~~

A late webhook must never revert `REFUNDED` back to `CAPTURED` simply because its event timestamp is older. Enforce state transition rules, provider sequences/versions, or authoritative status lookups.

## 5. Payment Intent Data Design

Do not use a single boolean `paid=true/false` to represent the entire lifecycle. A payment intent record can include:

| Field | Meaning |
|---|---|
| `payment_id` | Unique internal ID |
| `order_id` | Associated order |
| `merchant_reference` | Stable reference sent to provider |
| `idempotency_key` | Key preventing duplicate transactions |
| `provider` | Gateway/provider name |
| `provider_transaction_id` | Transaction ID returned by provider once known |
| `amount_minor` | Amount in currency's smallest minor unit |
| `currency` | Currency code |
| `status` | Current business state |
| `attempt_count` | Number of dispatch/check attempts per semantics |
| `last_transport_result` | Most recent communication outcome |
| `submitted_at` | Submission timestamp |
| `last_checked_at` | Last status query timestamp |
| `next_reconcile_at` | Scheduled next verification timestamp |
| `provider_status` | Raw status reported by provider |
| `version` | Optimistic locking version |
| `created_at` / `updated_at` | Internal timestamps |

Store individual attempts separately to preserve history across multiple communication attempts:

~~~text
payment_attempts
  attempt_id
  payment_id
  idempotency_key
  request_hash
  submitted_at
  transport_result
  http_status
  provider_transaction_id
  response_received_at
  error_class
  correlation_id
~~~

Never write PAN, CVV, raw authorization headers, access tokens, or sensitive card data into this table. Store tokenized payment method references per contract and PCI/security policy.

### 5.1. Amount and Currency

Never use floating-point types for money. Store amounts as minor units or fixed-scale decimals with explicit precision. Currencies vary in decimal places; never assume every currency has two decimal digits.

For instance, 250,000 VND can be represented as `amount_minor=250000` if the application treats VND as having no fractional minor units. Rules must be standardized per currency.

## 6. Idempotency Keys: One Intent, One Logical Transaction

**Idempotency** allows the same operation to be retried multiple times without creating unintended extra side effects.

For example, the merchant sends:

~~~http
POST /charges
Idempotency-Key: pay-ord-1001-v1
Content-Type: application/json

{
  "merchantReference": "ORD-1001-PAY-1",
  "amount": 250000,
  "currency": "VND"
}
~~~

If the first request was received by the provider but the response was lost, the merchant retries with **the same key and identical payload semantics**. The provider can return the result of the first execution instead of creating a second charge, provided its idempotency contract supports it and the key remains within its retention window.

### 6.1. Key Usage Rules

- Generate the key before sending the first request.
- Durably persist the key alongside the payment intent before calling the gateway.
- Reuse the same key for retries of the same intent.
- Never generate a new key merely because of a timeout.
- Bind the key to merchant/account, operation, and payload fingerprint per contract.
- If the same key arrives with a different amount/currency/order, reject and investigate.
- Know the provider's key retention period.
- Never reuse a key for a new payment attempt after the prior intent reached a terminal state.
- Never use bare `order_id` if an order can legitimately have multiple payment attempts.

An order's first payment attempt may definitively fail, after which the customer initiates another payment method. That is a new intent requiring a new key tied to a new payment intent once the prior attempt's state is settled.

### 6.2. Merchant-Side Idempotency

Do not rely solely on the gateway. Payment Service should enforce unique constraints or locks so two concurrent requests cannot create two payment intents for the same business intent.

Conceptual constraint example:

~~~sql
CREATE UNIQUE INDEX uq_payment_merchant_reference
ON payments (merchant_account_id, merchant_reference);
~~~

You can add unique keys for idempotency scopes. Choose uniqueness based on business contracts: an order may allow multiple sequential payment attempts, but never two active charges for the same attempt.

### 6.3. Payload Fingerprint

If a key already exists and the client sends a different payload, do not blindly return the old result. Compute a fingerprint over key business fields such as merchant, order, amount, currency, operation, and payment method token reference; if mismatched, return a conflict per API contract.

Never hash raw secrets/tokens and print them to logs. Fingerprints must avoid leaking sensitive data and use versioned canonicalization.

## 7. Workflow When a Timeout Occurs After Sending

A safe flow:

~~~text
1. Client sends CreatePayment with client idempotency key
                 |
                 v
2. Payment Service creates Payment Intent = CREATED
                 |
                 v
3. Persist merchant reference + provider idempotency key
                 |
                 v
4. Transition state to SUBMITTED and call gateway
                 |
                 v
5. Read timeout after gateway may have received request
                 |
                 v
6. Save transport result = TIMEOUT
   Payment state = UNKNOWN/PENDING
                 |
                 v
7. Return response with payment_id and status=PENDING
                 |
                 v
8. Background reconciler / webhook / status query
                 |
        +--------+---------+
        |                  |
        v                  v
   Provider success   Provider final failure
        |                  |
        v                  v
   CAPTURED/PAID          FAILED
        |                  |
        +--------+---------+
                 |
                 v
          Update Order
~~~

Key rule: do not hold the client's HTTP request open indefinitely waiting for the provider. Return `202 Accepted` or an in-progress status response with a payment resource URL. Whether to use 202 or 200 depends on the API contract; what matters is explicitly representing that the final outcome is not yet known.

### 7.1. API Response to Client

Example:

~~~http
HTTP/1.1 202 Accepted
Location: /api/payments/pay-789
Retry-After: 2
Content-Type: application/json

{
  "paymentId": "pay-789",
  "orderId": "ORD-1001",
  "status": "PENDING",
  "message": "Payment result is being confirmed"
}
~~~

Clients can poll `GET` payment status or receive updates via an appropriate mechanism. Never display "Payment failed" when the backend only observed a timeout. The UI can state "Confirming payment result" and prevent the user from unintentionally submitting another payment intent.

### 7.2. Do Not Let Clients Decide to Retry a New Charge

If the client loses Payment Service's response, the client may resend the payment creation request. The Merchant API must recognize the same client idempotency key and return the existing payment intent. Never rely solely on disabling a UI button for deduplication.

## 8. Querying Transaction Status With the Provider

If the provider exposes a query endpoint, query by merchant reference or provider transaction ID:

~~~http
GET /transactions/by-reference/ORD-1001-PAY-1
Authorization: Bearer ...
~~~

Illustrative response:

~~~json
{
  "merchantReference": "ORD-1001-PAY-1",
  "transactionId": "gw-txn-8831",
  "status": "CAPTURED",
  "amount": 250000,
  "currency": "VND",
  "processedAt": "2026-11-12T03:00:00Z"
}
~~~

This is a simulated response. Real providers may return `PENDING`, `AUTHORIZED`, `SETTLED`, `DECLINED`, or provider-specific statuses.

### 8.1. Validate the Response Before Updating

Do not check only status. Verify:

- Correct provider/account.
- Merchant reference matches the payment intent.
- Provider transaction ID links accurately.
- Amount and currency match.
- Correct order/payment attempt.
- Correct operation type: authorize, capture, refund, or void.
- Valid status transition.
- Response meets signature/transport security requirements per contract.
- Data is not a stale result already superseded by a newer state.

### 8.2. Lookup Returning `NOT_FOUND` Does Not Prove the Request Never Arrived

Some providers have an indexing delay between accepting a request and exposing it in the query API. If an early lookup returns `NOT_FOUND`, do not immediately submit a new charge. Understand consistency delays, query semantics, retention, and provider-specific idempotency.

Continue querying with backoff or wait for a webhook within a bounded window. Only rely on `NOT_FOUND` meaning "never received" if the provider's verified contract explicitly guarantees it.

## 9. Webhooks: Receiving Asynchronous Results

The gateway may send a webhook once the transaction finishes:

~~~http
POST /webhooks/payment-provider
Content-Type: application/json
X-Provider-Signature: ...
~~~

Illustrative payload:

~~~json
{
  "eventId": "evt-991",
  "eventType": "payment.captured",
  "merchantReference": "ORD-1001-PAY-1",
  "transactionId": "gw-txn-8831",
  "amount": 250000,
  "currency": "VND",
  "occurredAt": "2026-11-12T03:00:00Z"
}
~~~

A webhook may arrive:

- Before Payment Service hits its timeout.
- After the client already received `PENDING`.
- Multiple times due to provider retries.
- Out of order relative to another event.
- During a service deploy/restart.
- After the user has left the checkout page.

### 9.1. Verifying Webhooks

Before trusting the payload:

1. Verify the signature using the provider's exact algorithm and canonical payload.
2. Check timestamp/replay protection per contract.
3. Identify the merchant account and environment.
4. Check event ID and deduplicate.
5. Verify amount, currency, and merchant reference.
6. Never rely solely on an IP allowlist if the provider supports signature verification.
7. Never log raw secrets/signatures/tokens.
8. Store audit evidence per policy.

Never update a payment simply because an incoming request contains webhook-shaped JSON. Public webhook endpoints must enforce authentication, body-size limits, replay protection, and rate limiting.

### 9.2. Acknowledge Quickly

A webhook handler should:

- Verify signature and structure.
- Persist the event or enqueue durable processing.
- Return the acknowledgement expected by the contract quickly.
- Execute domain state transitions asynchronously if needed.

If a handler performs slow synchronous work and times out, the provider will retry the event. Duplicate webhooks are normal and must be handled safely.

### 9.3. Deduplicating Events

Persist event IDs with a unique constraint per provider/account:

~~~sql
CREATE TABLE payment_webhook_events (
    provider_account_id VARCHAR(100) NOT NULL,
    provider_event_id VARCHAR(200) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload_hash VARCHAR(128) NOT NULL,
    processing_status VARCHAR(40) NOT NULL,
    PRIMARY KEY (provider_account_id, provider_event_id)
);
~~~

Illustrative schema. Do not necessarily store entire sensitive payloads. If the same event ID reappears, do not re-apply side effects; you may increment received counters or update last-seen timestamps in audit records.

### 9.4. Out-of-Order Webhooks

Example:

~~~text
10:01 payment.pending
10:02 payment.captured
10:03 payment.pending (duplicate or delayed)
~~~

Do not let a late pending event regress the payment back to `PENDING`. Use event sequences/versions if provided by the gateway; otherwise query authoritative state and apply transition guards. Event timestamps alone are unreliable because clocks and delivery ordering can differ.

## 10. Payment State Machine and Order State Machine Are Distinct

Order Service owns the order lifecycle; Payment Service owns payment transaction state.

Example:

~~~text
Order:
CREATED -> PAYMENT_PENDING -> CONFIRMED
                      |
                      +----> PAYMENT_FAILED / CANCELLED

Payment:
CREATED -> SUBMITTED -> UNKNOWN -> CAPTURED
                             |
                             +----> FAILED
~~~

An Order can stay in `PAYMENT_PENDING` while payment outcome is uncertain. You do not necessarily cancel the order immediately upon timeout.

A successful Capture command moves Payment to `CAPTURED`; Payment Service emits `PaymentCaptured`; Order Service consumes the event and transitions Order to `CONFIRMED` per domain rules.

Do not let Order Service modify the `payments` table directly, nor let Payment Service write to Order Service's `orders` table. Communicate via APIs/commands/events per contract.

### 10.1. Do Not Confirm Orders Prematurely

If an order is `CONFIRMED` only after payment capture, `UNKNOWN` must keep the order pending. If business rules allow reserving inventory before payment, enforce TTLs/compensation to release reservations when payment definitively fails.

### 10.2. Read Models and UX

The UI can display:

- Awaiting confirmation.
- Paid.
- Payment failed.
- Requires support/verification.

Never display a definitive state when the backend has only an unknown outcome. Provide a payment status endpoint and instruct users not to submit another payment intent for the same order while verification is underway.

## 11. Transactional Outbox and Emitting Payment Events

After Payment Service updates state in its database, it may need to notify Order Service. Writing to DB and publishing directly to a broker is a dual-write: DB may commit while broker publishing fails, or an event may publish before the DB transaction rolls back.

Transactional outbox records payment state and the event in the same DB transaction:

~~~text
Payment Service transaction
   |
   +-- UPDATE payments SET status = CAPTURED
   +-- INSERT outbox_events(PaymentCaptured)
   |
  COMMIT
   |
   v
Outbox relay / CDC
   |
   v
Message broker
   |
   v
Order Service consumer
~~~

Example event:

~~~json
{
  "eventId": "payment-event-2001",
  "eventType": "PaymentCaptured",
  "eventVersion": 1,
  "paymentId": "pay-789",
  "orderId": "ORD-1001",
  "merchantReference": "ORD-1001-PAY-1",
  "amount": 250000,
  "currency": "VND",
  "occurredAt": "2026-11-12T03:00:00Z"
}
~~~

Event IDs must remain stable across retries. Order Service consumers must be idempotent; if the event is redelivered, the order must not be confirmed twice or trigger duplicate side effects.

### 11.1. Transaction Boundaries

Verify webhook events and update payment state inside one internal transaction, inserting the outbox row in the same transaction. The relay publishes after commit.

Never keep a DB transaction open while calling the provider or awaiting webhooks. Network calls do not belong inside long-running DB transactions, as they tie up connections/locks without creating cross-provider atomicity.

## 12. Sagas and Compensation

Payment workflows often involve multiple services and side effects:

~~~text
Create Order
    |
    v
Reserve Inventory
    |
    v
Authorize Payment
    |
    v
Capture Payment
    |
    v
Confirm Order
~~~

If a step fails, you cannot roll back the entire system with one database transaction. A Saga models a chain of local transactions and compensating actions.

Example:

| Step | Action | Possible Compensation |
|---|---|---|
| 1 | Create `PENDING` order | Cancel order if no other side effects exist |
| 2 | Reserve inventory | Release reservation |
| 3 | Authorize payment | Void authorization |
| 4 | Capture payment | Refund per policy; not a simple DB rollback |
| 5 | Confirm order | Transition to remediation if a later step fails |

A refund is not a perfect rollback. It is a new financial transaction with its own fees, latency, and failure modes.

### 12.1. When Payment Outcome Is `UNKNOWN`

Do not run compensation as though payment had failed. Verify the outcome first. Releasing inventory too early while payment actually captured leaves the system holding funds without stock.

Policy may hold reservations for a bounded duration, extend reservations within limits while status is pending, and escalate to reconciliation/manual review if overdue.

### 12.2. Orchestration and Choreography

- Orchestration: a coordinator tracks steps and decides the next command.
- Choreography: services react to domain events.

For high-risk payments, orchestration usually clarifies workflow state and timeouts. Choreography can reduce coordinator coupling, but requires correlation, idempotency, and end-to-end saga visibility. Choose based on complexity and operational capability.

## 13. Safe vs. Unsafe Retries

Not all requests should be retried identically.

| Operation | Retry on Timeout? | Conditions |
|---|---|---|
| `GET` payment status | Usually yes | Timeout/backoff, load limits |
| `POST` charge | Only with identical idempotency key and provider contract support | Unchanged payload, key still valid |
| `POST` authorize | Conditionally | Idempotency and unknown-outcome handling in place |
| `POST` capture | Conditionally | Stable key, provider lookup, and amount verified |
| `POST` refund | Very cautiously | Dedicated refund intent, idempotency, and reconciliation |
| Webhook acknowledgement | Provider retries per contract | Handler deduplicates events |
| Internal status update | Yes | Optimistic locking and idempotent transitions |

### 13.1. Retry Budget and Backoff

Do not tight-loop retries every 100 ms. Illustrative policy:

~~~text
Attempt 1: send charge with idempotency key K
Timeout: transition payment to UNKNOWN
After 2 seconds: query status
After 5 seconds: query status
After 15 seconds: query status
After 30 seconds: query status
Thereafter: increasing backoff with jitter and cap
~~~

This is an illustrative schedule. Cadence must respect rate limits, provider SLAs, payment risk, and business deadlines. Status lookups are generally safer than resending charges, yet still require caps to avoid overloading the provider.

### 13.2. Never Generate a New Key on Retry

Critical mistake:

~~~text
Timeout request #1 -> idempotency key A
Retry request #2   -> idempotency key B
~~~

The provider treats these as two separate transactions. Correct handling for the same payment intent:

~~~text
Request #1 -> key A
Retry #2   -> key A
Retry #3   -> key A
Status lookup -> merchant reference of intent A
~~~

A new payment intent may be created only after the old intent reaches an appropriate terminal state and the business allows another attempt.

## 14. Designing the Payment Service API

Illustrative API:

~~~text
POST /api/payments
GET  /api/payments/{paymentId}
GET  /api/payments/by-reference/{merchantReference}
POST /api/payments/{paymentId}/capture
POST /api/payments/{paymentId}/void
POST /api/payments/{paymentId}/refunds
POST /webhooks/{provider}
~~~

### 14.1. Creating a Payment Intent

Request:

~~~json
{
  "orderId": "ORD-1001",
  "amount": 250000,
  "currency": "VND",
  "paymentMethodToken": "tok-example"
}
~~~

Header:

~~~http
Idempotency-Key: checkout-ORD-1001-attempt-1
~~~

Initial response might be:

~~~json
{
  "paymentId": "pay-789",
  "orderId": "ORD-1001",
  "status": "SUBMITTED"
}
~~~

If the outcome is ambiguous:

~~~json
{
  "paymentId": "pay-789",
  "orderId": "ORD-1001",
  "status": "PENDING",
  "reason": "PROVIDER_RESPONSE_TIMEOUT",
  "statusUrl": "/api/payments/pay-789"
}
~~~

Never return provider stack traces or sensitive raw gateway responses to clients.

### 14.2. Querying a Payment

`GET` status should return:

- Payment ID and Order ID subject to authorization.
- Current status.
- Amount/currency per policy.
- Last updated timestamp.
- A display-safe reason code.
- Retry-after or polling guidance if appropriate.
- Never return tokens, PAN, or raw provider credentials.

Clients need authorization checked against order/payment ownership. Never allow someone guessing a payment ID to inspect another customer's transaction status.

## 15. Java/Spring: Minimal Domain Model

Example enum:

~~~java
public enum PaymentStatus {
    CREATED,
    SUBMITTED,
    PENDING,
    UNKNOWN,
    AUTHORIZED,
    CAPTURED,
    FAILED,
    VOIDED,
    PARTIALLY_REFUNDED,
    REFUNDED
}
~~~

A Payment aggregate snapshot can include:

~~~java
public record PaymentSnapshot(
    UUID paymentId,
    String orderId,
    String merchantReference,
    String idempotencyKey,
    long amountMinor,
    String currency,
    PaymentStatus status,
    String providerTransactionId,
    long version
) {}
~~~

This is an illustrative model. Real applications require entities/value objects, currency types, versioning, audits, and transition rules.

### 15.1. State Transition Method

~~~java
public Payment markUnknown(String reason) {
    if (status == PaymentStatus.CAPTURED
            || status == PaymentStatus.REFUNDED
            || status == PaymentStatus.FAILED) {
        return this;
    }

    return copyWith(
        PaymentStatus.UNKNOWN,
        reason,
        version + 1
    );
}
~~~

Illustrative code does not cover every race condition. Define provider sequences/versions, a full state transition matrix, and optimistic locking. Terminal states may require adjustment/refund flows rather than reversing state.

### 15.2. Sending the Request to the Gateway

Pseudocode:

~~~java
public PaymentSubmissionResult submit(PaymentIntent intent) {
    try {
        ProviderChargeResponse response = gatewayClient.charge(
            intent.merchantReference(),
            intent.idempotencyKey(),
            intent.amountMinor(),
            intent.currency()
        );

        return mapProviderResponse(response);
    } catch (SocketTimeoutException ex) {
        return PaymentSubmissionResult.unknown(
            "PROVIDER_RESPONSE_TIMEOUT"
        );
    } catch (ConnectException ex) {
        return classifyConnectFailure(ex);
    }
}
~~~

Do not catch only one exception type. HTTP clients raise distinct exceptions for connect, write, read, pool acquisition, and cancellation. Adapters should classify by the client library's true semantics and preserve evidence of the request phase where possible.

### 15.3. Do Not Hold a Database Transaction While Calling the Gateway

A safer use case splits into phases:

1. Transaction A: create payment intent and idempotency record, commit.
2. Send provider request outside the transaction.
3. Transaction B: store transport result/provider reference and outbox event if a definite state is reached.
4. On timeout, store `UNKNOWN`/`PENDING` and schedule reconciliation.
5. If the process crashes between steps, a background worker resumes from durable state.

Design crash recovery for `SUBMITTED` intents where the process died before persisting a result. Never allow payment intents to remain stuck forever.

## 16. Simulating a Gateway That Accepts the Request and Drops the Response

This is the core hands-on part. We need a mock gateway with controllable behavior:

- Accepts charge requests.
- Persists transactions in memory or a mock database.
- Generates a transaction ID.
- Sets status to `CAPTURED` or `PENDING`.
- Drops/withholds the HTTP response in a chosen scenario.
- Allows querying transactions by merchant reference.
- Sends webhooks after a delay.
- Can emit duplicate webhooks.
- Can return normal responses in other scenarios.

Model:

~~~text
Payment Service
     |
     | POST /mock/charges
     v
Mock Gateway
     |
     +-- persist transaction
     |
     +-- mark CAPTURED
     |
     +-- simulate lost response
     |
     +-- POST webhook later
     |
     +-- GET /mock/transactions/by-reference/{ref}
~~~

### 16.1. Mock Gateway Failure Modes

| Mode | Behavior | Purpose |
|---|---|---|
| `NORMAL` | Accepts request, returns success | Baseline |
| `REJECT` | Returns definitive decline | Testing `FAILED` |
| `ACCEPT_PENDING` | Accepts request, returns pending | Async flow |
| `ACCEPT_DROP_RESPONSE` | Persists charge then closes/holds connection to trigger client timeout | Primary scenario |
| `DROP_BEFORE_ACCEPT` | Does not record transaction, returns no response | Distinguishing pre-acceptance failure |
| `DELAY_RESPONSE` | Finishes processing but replies past deadline | Post-processing timeout |
| `DUPLICATE_WEBHOOK` | Sends the same event multiple times | Deduplication |
| `OUT_OF_ORDER_WEBHOOK` | Sends events out of sequence | State transitions |
| `QUERY_DELAY` | Initial lookup returns pending/not found per simulated contract | Eventual consistency |
| `PROVIDER_5XX_AFTER_ACCEPT` | Persists transaction then returns 5xx | Ambiguous HTTP error |

In `ACCEPT_DROP_RESPONSE` mode, the mock gateway must persist the transaction before causing the caller to time out. Merely sleeping before persisting simulates a different scenario.

### 16.2. Mock Gateway Pseudocode

~~~java
@PostMapping("/mock/charges")
public ResponseEntity<?> charge(
        @RequestHeader("Idempotency-Key") String key,
        @RequestBody MockChargeRequest request) {

    MockTransaction tx = store.findByKey(key)
        .orElseGet(() -> store.createCapturedTransaction(
            key,
            request.merchantReference(),
            request.amount(),
            request.currency()
        ));

    if (mode == Mode.ACCEPT_DROP_RESPONSE) {
        responseSimulator.dropConnectionAfterAccept();
        return ResponseEntity.status(599).build();
    }

    return ResponseEntity.ok(toResponse(tx));
}
~~~

This is pseudocode; HTTP status 599 merely illustrates simulating a proxy error, not a standard gateway status. In integration tests, use a mock server, fault-injection proxy, or socket reset after persistence to accurately simulate a lost response.

### 16.3. Query Endpoint

~~~http
GET /mock/transactions/by-reference/ORD-1001-PAY-1
~~~

If the gateway received the transaction, the endpoint returns the same transaction ID and status. Payment Service verifies reference, amount, and currency before updating the payment.

### 16.4. Do Not Rely Solely on Fixed Sleeps

Fixed sleeps simulate slow responses, not connection resets after server commit. Distinguish:

- Server processes slowly, yet the response eventually arrives.
- Server commits, then closes the socket.
- Proxy times out while upstream finishes processing.
- Request never reaches the server.
- Server receives request without committing yet.

Fault injection should be placed at the exact boundary so the exercise reflects the true failure mode.

## 17. An End-to-End Test Case

Scenario:

- Order `ORD-1001` is created.
- Payment intent `pay-789` has merchant reference `ORD-1001-PAY-1`.
- Mock gateway runs in `ACCEPT_DROP_RESPONSE` mode.
- Gateway persists charge `CAPTURED` and drops the connection.
- Payment Service times out after 3 seconds.
- Payment state transitions to `UNKNOWN`/`PENDING`.
- Order remains `PAYMENT_PENDING`.
- Reconciler queries gateway by merchant reference.
- Gateway returns `CAPTURED`, transaction ID `gw-txn-8831`.
- Payment Service verifies amount/currency/reference.
- Payment transitions to `CAPTURED` and writes outbox event.
- Order Service receives `PaymentCaptured` and transitions to `CONFIRMED`.
- A duplicate webhook arrives later without causing a second side effect.

Expected results:

| Component | Expected Outcome |
|---|---|
| Mock gateway | Exactly one charge for the idempotency key |
| Payment Service | One payment intent, final status `CAPTURED` |
| Order Service | Order `CONFIRMED` once |
| Outbox | One logical `PaymentCaptured` event |
| Consumer | Duplicate event deduplicated |
| UI | Does not show failure while outcome is unknown |
| Reconciliation | Zero amount/currency/reference mismatches |
| Audit | Timeout and query/webhook evidence recorded |

## 18. Testing With `curl` or an HTTP Client

Create a payment intent:

~~~bash
curl -i -X POST http://localhost:8080/api/payments \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: checkout-ORD-1001-attempt-1" \
  -d '{
    "orderId": "ORD-1001",
    "amount": 250000,
    "currency": "VND",
    "paymentMethodToken": "tok-test-001"
  }'
~~~

Check status:

~~~bash
curl -i http://localhost:8080/api/payments/pay-789
~~~

Resend the same request with the same key:

~~~bash
curl -i -X POST http://localhost:8080/api/payments \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: checkout-ORD-1001-attempt-1" \
  -d '{
    "orderId": "ORD-1001",
    "amount": 250000,
    "currency": "VND",
    "paymentMethodToken": "tok-test-001"
  }'
~~~

The expected result is the same payment intent without creating an additional charge. Example IDs are illustrative; endpoints and payloads must match your test application.

## 19. Required Test Cases

| Test | Scenario | Assertion |
|---|---|---|
| T01 | Gateway success response | Payment `CAPTURED`, Order transitions properly |
| T02 | Explicit gateway decline | Payment `FAILED`, no charge retry |
| T03 | Timeout before acceptance | Reconciliation confirms no transaction per contract |
| T04 | Gateway accepts then drops response | Payment `UNKNOWN`/`PENDING`, no new charge created |
| T05 | Retry with same idempotency key | Single provider transaction |
| T06 | Retry with new key while old intent `UNKNOWN` | Blocked or requires verification |
| T07 | Lookup returns `PENDING` | Payment continues waiting |
| T08 | Lookup returns `CAPTURED` | Payment transitions to `CAPTURED` after validation |
| T09 | Success webhook arrives before query | State updates idempotently |
| T10 | Duplicate webhook | No duplicated side effects |
| T11 | Out-of-order webhook | Does not roll back terminal state |
| T12 | Invalid webhook signature | Rejected, payment unchanged |
| T13 | Amount/currency mismatch | Quarantined/alerted, not marked paid |
| T14 | Payment Service crashes after provider accepts | Recovered via idempotency/query |
| T15 | Broker outage when writing outbox | Payment state and outbox stay atomic |
| T16 | Consumer crashes before ack | Duplicate event handled safely |
| T17 | Two reconcilers run concurrently | No duplicate side effects |
| T18 | Provider query rate limited | Proper backoff and alert |
| T19 | Payment captured then refunded | Accurate state history, no overwrites |
| T20 | Order reservation expires while payment pending | Compensated per policy without losing payment trace |

## 20. Reconciler: Resolving Payments With Unknown Outcomes

A background worker can scan payments needing verification:

~~~sql
SELECT payment_id
FROM payments
WHERE status IN ('UNKNOWN', 'PENDING', 'SUBMITTED')
  AND next_reconcile_at <= now()
ORDER BY next_reconcile_at
LIMIT 100;
~~~

Illustrative SQL; production requires indexes, locking/claiming strategies, and concurrency caps. Multiple workers must not repeatedly query the same payment concurrently.

One processing cycle:

1. Claim payment via optimistic locking or row lease.
2. Read merchant reference/provider transaction ID.
3. Query provider status.
4. Verify account, amount, currency, operation, and reference.
5. Apply state transition if the result is authoritative.
6. Persist query attempt, timestamp, and evidence.
7. Write outbox event in the same transaction when business state changes.
8. Schedule next reconcile time if still pending.
9. Route to manual review if SLA expires or mismatches occur.
10. Release lease and emit metrics.

### 20.1. Do Not Poll the Provider Too Aggressively

If thousands of payments time out simultaneously, polling every second can overwhelm the provider. Use backoff, jitter, concurrency caps, circuit breakers, and rate limits. Prefer webhooks if reliable on the provider side, while retaining reconciliation because webhooks can still be lost or delayed.

### 20.2. Leases and Concurrency

Use `SELECT FOR UPDATE SKIP LOCKED` or claim tokens/leases to distribute work across workers. Enforce lease expiration so a crashed worker does not hold payments indefinitely. Updates must check version to prevent stale results from overwriting newer webhook updates.

## 21. Concurrent Webhook and Reconciler Execution

A race condition:

~~~text
Worker A: query provider -> sees CAPTURED
Worker B: receive webhook -> sees CAPTURED
Worker A: update payment
Worker B: update payment
~~~

Both might try to emit `PaymentCaptured`. Make state transitions and event emission atomic:

- Read current state/version.
- Check whether the transition actually changes state.
- Update with an optimistic lock.
- Emit an outbox event only on the first successful transition.
- Protect logical events with unique keys or dedup logic.
- Keep downstream consumers idempotent.

Do not emit an event just because a handler ran; emit it because **a new business transition committed**.

### 21.1. Compare-and-Set

Conceptual example:

~~~sql
UPDATE payments
SET status = 'CAPTURED',
    provider_transaction_id = :provider_txn,
    version = version + 1,
    updated_at = now()
WHERE payment_id = :payment_id
  AND status IN ('SUBMITTED', 'PENDING', 'UNKNOWN')
  AND version = :expected_version;
~~~

If affected rows equal 0, another worker already updated state; reload and handle according to the new state. Outbox event insertion must happen in the same transaction as the successful update.

## 22. Audit Trail and Financial Evidence

Every payment needs an explainable history:

~~~text
10:00:00 Payment intent created
10:00:00 Idempotency key persisted
10:00:00 Charge submitted to provider
10:00:03 Read timeout
10:00:03 Status changed to UNKNOWN
10:00:05 Provider lookup returned CAPTURED
10:00:05 Amount/currency/reference verified
10:00:05 Payment state changed to CAPTURED
10:00:05 PaymentCaptured outbox committed
10:00:06 Order consumer processed event
~~~

Audit trails should record:

- Actor/system component.
- Correlation ID and payment ID.
- Masked or policy-compliant provider reference/transaction ID.
- Event/action type.
- Before/after state.
- Timestamp and source evidence.
- Decision reason.
- Suitable idempotency key reference/hash.
- Manual override/approver if applicable.

Never overwrite history by mutating old states in place. For financial adjustments, create distinct adjustment records/events with reasons and approvals.

## 23. Reconciliation Against Provider Reports

Beyond per-transaction queries, organizations typically reconcile against batch/settlement reports:

- Transactions recorded as `CAPTURED` by the merchant.
- Transactions reported as successful by the provider.
- Amounts, currencies, fees, and settlement status.
- Refunds, voids, and chargebacks.
- Unmatched transactions.
- Duplicate or missing records.
- Cutoffs, timezones, and settlement dates.

Three typical mismatch categories:

1. Merchant recorded `PENDING`/`UNKNOWN`, while provider recorded `CAPTURED`.
2. Merchant recorded `CAPTURED`, while provider has no record or reversed it.
3. Same merchant reference, but differing amount, currency, or transaction ID.

Reconciliation should not auto-fix every mismatch. Route discrepancies to an investigation queue, establish the authoritative source, preserve evidence, and execute audited adjustment workflows. For payments, bank/provider records and internal ledgers must match on settlement semantics, not merely request timestamps.

## 24. UX and Customer Messaging

When a payment is `UNKNOWN`/`PENDING`:

- Clearly indicate the result is being verified.
- Never report failure without proof.
- Discourage clicking pay again with a new intent.
- Provide a support reference code.
- Allow viewing order/payment status.
- Update the view once webhook/reconciler confirms.
- If expected time elapses, direct the user to support per procedure.
- Never expose card details or raw provider responses.

Example:

~~~text
We have received your payment request and are confirming the result with the payment gateway.
You do not need to submit the transaction again.
Reference code: ORD-1001-PAY-1.
Please check your order status in a few minutes.
~~~

Actual copy must match support policies and provider processing times. Never promise success or a refund before the outcome is verified.

## 25. Timeouts, Deadlines, and Connection Pools

Setting timeouts too long holds connections/threads unnecessarily. Setting them too short generates excessive `UNKNOWN` outcomes even when the provider is healthy.

Distinguish:

- Connection pool acquire timeout.
- DNS lookup timeout.
- TCP connect timeout.
- TLS handshake timeout.
- Request write timeout.
- Response/read timeout.
- Overall operation deadline.
- Provider processing SLA.
- Webhook delivery delay.
- Reconciliation SLA.

Example:

~~~text
Payment API request deadline: 4 seconds
Provider connect timeout:     500 ms
Provider response timeout:    2 seconds
Local persistence budget:     300 ms
Response serialization:       100 ms
Remaining margin:             1.1 seconds
~~~

This is an illustrative budget. Measure latency distributions and provider SLAs. If the provider operates asynchronously, the response may merely confirm acceptance; there is no need to hold an HTTP connection until capture completes.

### 25.1. Timeout Is Not a Retry Budget

Raising a timeout to 30 seconds does not eliminate ambiguous outcomes—it just makes clients wait longer. Whether the timeout is 3 seconds or 30 seconds, if the connection drops after the provider commits, the caller still does not know the outcome.

## 26. Circuit Breakers and Rate Limiting

When a provider slows down, many waiting requests can exhaust connection pools. A circuit breaker stops sending new requests when failure rates breach policy. However:

- Never treat an open circuit as payment `FAILED`.
- Never generate a new idempotency key when the breaker opens or closes.
- Keep payment intents in an appropriate state and schedule processing.
- Status queries may have separate quotas from charge requests.
- Charge and status-query circuit breakers may need to be separate.
- When the provider recovers, do not flush the entire backlog simultaneously.

Rate limits must distinguish create/charge, status lookup, capture, and refund. Providers often enforce separate quotas per endpoint.

## 27. Security and Protecting Payment Data

Simulated environments must never use real cards or production credentials. Use provider sandboxes/mocks, fake tokens, and test data.

Requirements:

- Never store CVV or full card data.
- Tokenize payment methods per provider.
- Restrict service account permissions.
- Enforce TLS and certificate verification.
- Verify webhook signatures.
- Use secret managers and rotation.
- Never log raw requests/responses containing sensitive data.
- Mask provider transaction identifiers where needed.
- Audit all refunds, voids, and manual overrides.
- Enforce authorization on viewing payment status.
- Never trust authoritative amounts sent by clients; derive amounts from verified orders.
- Bind merchant references to order ownership.

### 27.1. Server-Determined Amounts

Never trust an amount resubmitted by a browser during payment. Order Service or an authoritative source must determine total, currency, discounts, taxes, and shipping per contract. Payment Service validates amounts against the payment intent/order snapshot.

If a gateway callback reports a different amount, do not automatically update to match the callback. Quarantine and investigate.

## 28. Observability for Payment Timeouts

Metrics must distinguish timeouts, ambiguous outcomes, and final outcomes.

| Metric | Meaning |
|---|---|
| `payment_submission_total` | Submission count by provider/result |
| `payment_submission_timeout_total` | Transport timeouts |
| `payment_unknown_current` | Current payments in `UNKNOWN` |
| `payment_pending_age_seconds` | Age of pending payments |
| `payment_status_query_total` | Provider status queries |
| `payment_status_query_latency` | Query latency |
| `payment_webhook_received_total` | Webhooks received |
| `payment_webhook_duplicate_total` | Duplicate webhook events |
| `payment_webhook_invalid_signature_total` | Unauthenticated webhooks |
| `payment_reconciliation_mismatch_total` | Reconciliation mismatches |
| `payment_recovery_duration_seconds` | Time from `UNKNOWN` to definite state |
| `payment_duplicate_charge_detected_total` | Duplicate charges detected |

Labels should have low cardinality such as provider, operation, result class, and environment. Never place `payment_id`, `order_id`, card tokens, or merchant references in metric labels. Specific IDs belong in access-controlled logs/traces.

### 28.1. Dashboards

A useful dashboard shows:

- Submission rate and timeout ratio.
- `UNKNOWN`/`PENDING` payments by age.
- Distribution of provider response codes.
- Webhook delivery delay.
- Status lookup lag and rate limits.
- Capture/decline rates.
- Duplicate charge signals.
- Reconciliation mismatches.
- Outbox lag and consumer lag.
- Payment-to-order consistency.
- Manual review counts and backlog age.

### 28.2. Age- and Impact-Based Alerting

An alert on "payment timeout > 0" is overly noisy. Categorize instead:

- Sharp spike in timeout ratio.
- Payment remaining `UNKNOWN` past provider SLA.
- Continuously growing `UNKNOWN` backlog.
- Webhook signature failures.
- Amount/currency mismatches.
- Suspected duplicate charges.
- Incomplete reconciliation batches.
- Unpublished outbox events.
- Provider status-query rate limiting.

A single financial mismatch may warrant immediate paging, whereas transient timeouts recovering in seconds may only require metrics/tracing. Set severity by risk and customer impact.

## 29. Incident Response When Outcomes Are Uncertain

When many payments enter `UNKNOWN`:

1. Identify which provider and operation are affected.
2. Halt related rollouts/config changes if needed.
3. Preserve idempotency keys and merchant references.
4. Never issue new charges with new keys for the same intent.
5. Check provider status pages and API health.
6. Inspect `UNKNOWN` volume by time and amount.
7. Query status within safe concurrency/rate limits.
8. Cross-check webhook logs, signatures, and event IDs.
9. Ensure Orders are not confirmed while payment lacks evidence.
10. Check inventory reservations and TTLs.
11. Open reconciliation/manual review for overdue or mismatched transactions.
12. Communicate with customers via approved channels.
13. Drain backlogs gradually once the provider recovers.
14. Reconcile against settlement reports.
15. Document timeline, impact, and corrective actions.

Never run bulk operations like "mark all unknown as failed" to clear a backlog. That risks severe financial discrepancies.

## 30. Designing a Lab With Docker Compose

A learning environment might include:

~~~text
payment-lab/
  order-service
  payment-service
  mock-gateway
  postgres
  rabbitmq
  optional-observability
~~~

Topology:

~~~text
Client
  |
  v
Order Service ---- Order DB
  |
  v
Payment Service ---- Payment DB
  |
  +----> Mock Gateway
  |          |
  |          +---- transaction store
  |          +---- status query API
  |          +---- webhook sender
  |
  +----> RabbitMQ / Outbox relay
                 |
                 v
             Order consumer
~~~

The mock gateway needs a scenario control endpoint in test environments, e.g.:

~~~text
POST /admin/scenario
{
  "mode": "ACCEPT_DROP_RESPONSE",
  "webhookDelayMs": 5000,
  "duplicateWebhook": true
}
~~~

Admin endpoints must be exposed only in test/local profiles and excluded from public production builds. A dedicated mock server can be used instead of building a custom gateway if it supports accurate fault injection.

### 30.1. Mock Gateway Data Store

The mock gateway must persist:

- idempotency key.
- merchant reference.
- provider transaction ID.
- amount/currency.
- provider status.
- sent event IDs.
- accept/process/callback timestamps.
- scenario mode.

When the same idempotency key is resent with an equivalent payload, return the same logical transaction. If the payload differs, return a conflict so tests catch bugs.

## 31. Example Tests With WireMock or a Fault-Injection Proxy

WireMock can simulate delayed responses or status codes, though delaying a response is not identical to a server committing and closing the socket. A stateful mock server or inline fault-injection proxy reproduces this more faithfully.

Test sequence:

~~~text
Given:
  Mock Gateway mode = ACCEPT_DROP_RESPONSE
  Payment intent key = K1
  Merchant reference = R1

When:
  Payment Service POST /charges with K1
  Gateway persists transaction T1 as CAPTURED
  Gateway drops response
  Payment Service reaches read timeout

Then:
  Payment status = UNKNOWN/PENDING
  Gateway has exactly one transaction for K1
  No new idempotency key is generated
  Order remains PAYMENT_PENDING

When:
  Reconciler queries by R1
  Gateway returns T1/CAPTURED

Then:
  Payment status = CAPTURED
  One PaymentCaptured logical event is committed
  Order becomes CONFIRMED once
~~~

### 31.1. Duplicate Testing

Deliver the same webhook twice. Expected results:

- Event ID processed logically once.
- Payment state does not change a second time.
- Outbox does not emit a second business event.
- Order consumer does not re-confirm or send duplicate notifications.
- Audit log can still note receipt of the duplicate webhook.

### 31.2. Crash Recovery Testing

Crash Payment Service after the gateway accepts the charge but before persisting the response. Upon restart:

- Payment intent still exists.
- Idempotency key remains durable.
- Worker finds overdue `SUBMITTED`/`UNKNOWN` intent.
- Queries gateway by merchant reference.
- Updates state and emits events transactionally.
- Never sends a new charge with a different key.

## 32. Advanced Failure Modes

### 32.1. Gateway Received Request Without Committing Yet

Caller times out; immediate lookup returns `PENDING` or `NOT_FOUND`. Wait per provider contract rather than sending a new charge merely because lookup did not find it yet.

### 32.2. Gateway Commits Capture, Webhook Is Lost

Reconciler and settlement reports serve as the safety net. Webhooks are never the sole source of truth for outcomes.

### 32.3. Gateway Sends Webhook Before Response

The webhook transitions payment to `CAPTURED`, then a stale HTTP response reports `PENDING`. State transitions must prevent stale responses from overwriting newer outcomes, using versions/sequences or authoritative lookups.

### 32.4. Payment Service Crashes After Commit, Before Publish

Transactional outbox ensures the event remains in the DB for relay publication. Consumers must deduplicate.

### 32.5. Concurrent Client Retries

Two requests with the same idempotency key hit two replicas. Unique constraints/atomic claims ensure only one payment intent and one logical provider operation are created.

### 32.6. Provider Idempotency Key Expires

If a provider retains keys only for a bounded period, retrying after expiration can create a new transaction. Before resending, query by merchant reference or follow provider-specific procedures. Never assume idempotency lasts forever.

### 32.7. Status Query Also Times Out

Do not conclude payment failed. Stay in `UNKNOWN`, apply backoff, cap queries, and track backlog age metrics. When SLA expires, escalate to reconciliation/manual review.

### 32.8. Provider Reports `CAPTURED` With Wrong Amount

Never mark an order paid for a mismatched amount. Quarantine, alert, and resolve through finance procedures.

### 32.9. Refund Requested While Capture Is Unknown

Never issue a new refund before confirming whether the charge exists and is refundable. Query the transaction, confirm capture, and create a separate refund intent with its own idempotency key.

### 32.10. Two Conflicting Provider Callbacks

Preserve all evidence, query the provider authoritatively, and never blindly pick the latest arrival by timestamp. Escalate to manual review if state cannot be explained.

## 33. Design Decisions to Document

An ADR for payment timeouts should answer:

- Does the provider offer an idempotency contract? What are its scope and retention?
- How is the merchant reference generated and persisted?
- Does the status query endpoint have consistency lag?
- What are the webhook's signature, event ID, sequence, and retry policies?
- How do provider states map to domain states?
- Which timeouts yield an `UNKNOWN` outcome?
- When do we retry a request versus only querying status?
- What are the polling schedule and rate limits?
- When do we escalate to manual review?
- How do Order and Inventory handle `PENDING`?
- Who is the authoritative owner of payment state?
- What is the outbox/event contract?
- Which reconciliation reports are used?
- How are amount/currency validations enforced?
- What are the audit and retention policies?
- What are the runbooks and on-call ownership?
- What is the customer communication copy?
- What is the rollback/forward-fix plan if provider behavior changes?

Critical decisions must not live only in code or in an on-call engineer's head.

## 34. Scenario Exercises

### Exercise 1 — Gateway Accepted, Response Lost

Gateway records a successful charge, but Payment Service hits a read timeout after 3 seconds.

**Question:** May it be marked `FAILED`?

**Answer:** No. The outcome is unknown. Set `UNKNOWN`/`PENDING`, retain the merchant reference/idempotency key, and query the provider or await webhooks.

### Exercise 2 — Retrying With a New Key

First request uses key `K1` and times out. Client resends for the same order with a new key `K2`.

**Question:** What is the risk?

**Answer:** The provider may create a second charge because `K2` looks like a new operation. Merchant APIs must preserve a stable key per intent and deduplicate internally.

### Exercise 3 — Query Returns `NOT_FOUND`

Immediately after timeout, the status API returns `NOT_FOUND`.

**Question:** Should a new charge be sent with a new key?

**Answer:** Not by default. Check query consistency guarantees and provider contracts. The transaction may not be indexed yet or may still be in flight. Continue verifying per policy.

### Exercise 4 — Duplicate Webhooks

Provider sends `payment.captured` three times with the same event ID.

**Question:** How many logical state transitions and events should the system emit?

**Answer:** One transition from non-captured to `CAPTURED` and one logical `PaymentCaptured` event. Duplicate deliveries are only logged/deduplicated.

### Exercise 5 — Invalid Webhook Signature

A request has a valid-looking payload, but the signature fails verification.

**Question:** Should payment state be updated?

**Answer:** No. Reject/quarantine per security policy, emit safe metrics/audits, and never trust the payload.

### Exercise 6 — Stale Response Arrives After Webhook

Webhook already confirmed `CAPTURED`; afterward, an old HTTP response reports `PENDING`.

**Question:** What should the final state be?

**Answer:** Never downgrade `CAPTURED` to `PENDING`. State machines and provider sequences/authoritative lookups must guard transitions.

### Exercise 7 — Two Replicas Handle the Same Intent

Two Payment Service replicas receive retry requests with the same idempotency key concurrently.

**Question:** Is checking with `SELECT` before `INSERT` sufficient?

**Answer:** No, due to race conditions. You need unique constraints/atomic claims/transactions and must handle duplicate-key errors by reading back the existing intent.

### Exercise 8 — Payment Captured, Order Consumer Down

Payment is `CAPTURED` and the outbox committed, while Order Service is down.

**Question:** Should a refund be issued immediately?

**Answer:** Not automatically. Events persist and retry via broker/outbox; Order Service recovers and processes idempotently. Compensate only if business policy and workflow timeouts mandate it after full evaluation.

### Exercise 9 — Reservation Expires

Inventory reservation TTL expires while payment is `UNKNOWN`; afterward, the gateway confirms `CAPTURED`.

**Question:** What must happen?

**Answer:** Workflow needs compensation/remediation: attempt re-reservation if stock remains, handle alternate fulfillment, or refund per policy. Never assume reservations and payments stay synchronized automatically.

### Exercise 10 — Provider Idempotency Retention Expires

Payment has been `UNKNOWN` longer than the provider retains idempotency keys.

**Question:** Is it safe to retry the charge with the old key?

**Answer:** Do not assume so. Query by merchant reference, reconcile against provider reports, and route to manual review if needed. Retrying after key expiration can create a duplicate transaction.

### Exercise 11 — Amount Mismatch

Merchant submitted 250,000 VND, but the webhook reports 2,500,000 VND.

**Question:** Should it be marked `PAID`?

**Answer:** No. Verify the transaction, merchant account, currency/scale, and provider evidence; quarantine and escalate.

### Exercise 12 — Status Lookup Rate Limited

Thousands of `UNKNOWN` payments query the provider simultaneously and receive `429`.

**Question:** What adjustments are needed?

**Answer:** Add backoff/jitter, concurrency caps, a circuit breaker for queries, priority ordering by age/risk, and continue accepting webhooks. Never generate new charge requests.

## 35. Production Checklist for Ambiguous Payment Outcomes

### Before Dispatching a Transaction

- [ ] Payment intent is durably persisted prior to calling the provider.
- [ ] Merchant reference is stable and business-unique.
- [ ] Idempotency key is generated and persisted before the first request.
- [ ] Amount/currency are sourced from an authoritative business record.
- [ ] Payment attempt and correlation ID are recorded.
- [ ] Provider/account and operation type are identified.
- [ ] Timeout budgets and retry policies are documented.

### On Timeout

- [ ] Connect/write/read/overall timeouts are distinguished where possible.
- [ ] Timeouts are never mapped directly to definitive `FAILED`.
- [ ] State becomes `UNKNOWN`/`PENDING` while preserving the idempotency key.
- [ ] Client receives an uncertain/in-progress status response.
- [ ] No new intent/key is automatically created.
- [ ] Audit evidence and metrics are recorded.
- [ ] Query/webhook reconciliation is scheduled.

### When Results Arrive

- [ ] Webhook signatures are verified.
- [ ] Event IDs are deduplicated.
- [ ] Merchant reference, transaction ID, amount, and currency match.
- [ ] State transitions are valid and guarded against stale events.
- [ ] DB state and outbox commit atomically.
- [ ] Downstream consumers are idempotent.
- [ ] Order/inventory workflows update accurately.
- [ ] UI reflects accurate final states.

### In Operations

- [ ] Reconciler and backoff retry schedules exist.
- [ ] Rate limits/concurrency controls protect provider endpoints.
- [ ] Alerts exist for `UNKNOWN` age/backlog and mismatches.
- [ ] Settlement reconciliation is in place.
- [ ] Manual review and approval workflows exist.
- [ ] Runbooks cover provider outages.
- [ ] Crash recovery handles in-flight `SUBMITTED` states.
- [ ] Immutable audit trail follows policy.
- [ ] No card data or secrets are logged.
- [ ] Duplicates, out-of-order events, timeouts, and idempotency expiry are tested.

## 36. Common Mistakes

1. **Treating timeouts as failures:** risks overlooking captured transactions.
2. **Retrying with a new key:** creates duplicate charges.
3. **Trusting HTTP status alone:** proxy 5xx errors do not prove the provider never committed.
4. **Failing to persist payment intent before calling the gateway:** crashes lose the merchant reference and key.
5. **Lacking status lookups:** the system cannot resolve ambiguous outcomes on its own.
6. **Relying solely on webhooks:** callbacks can be delayed, duplicated, or lost.
7. **Skipping webhook signature verification:** attackers can spoof payment successes.
8. **Not deduplicating webhooks:** emits `PaymentCaptured` multiple times.
9. **Letting stale events overwrite newer states:** wrongly downgrades payments.
10. **Sharing DB writes between Order and Payment:** breaks ownership.
11. **Holding DB transactions open during provider calls:** holds locks/connections without providing atomicity.
12. **Lacking an outbox:** DB commits while events can be lost.
13. **Trusting broker exactly-once:** external side effects can still repeat.
14. **Ignoring provider idempotency expiration:** late retries can create new charges.
15. **Polling the provider too aggressively:** piles extra load onto a struggling provider.
16. **Skipping settlement reconciliation:** financial mismatches linger undetected.
17. **Confirming orders while payment is `UNKNOWN`:** treats business transactions as done without proof.
18. **Releasing inventory too early:** payment may capture afterward.
19. **Refunding before confirming charge existence:** causes invalid or impossible workflows.
20. **Measuring only latency and not correctness:** a fast system that mischarges funds is still a severe incident.

## 37. Key Takeaways

When Payment Service times out after sending a request, it knows only that no response arrived on time. The gateway may never have received it, may still be processing it, may have declined it, or may have already collected funds. **No response does not mean no transaction.**

Safe handling begins with durable payment intents, merchant references, and stable idempotency keys. Timeouts produce `UNKNOWN`/`PENDING` rather than automatically creating new charges. The system uses status lookups, webhooks, and reconciliation to gather authoritative evidence; every result must be validated against merchant, reference, amount, currency, and operation.

Payment and Order have distinct state machines and ownership. Once payment is confirmed, a transactional outbox guarantees durable event publication, and consumers must be idempotent. Sagas/compensation manage related steps such as inventory reservation, order confirmation, and refunds. Rollbacks and retries must account for committed side effects, not just HTTP connections.

Simulating a gateway accepting a charge and dropping the response is an essential distributed systems test. Test duplicate requests, duplicated/out-of-order webhooks, process crashes, provider outages, idempotency expiry, and reconciliation backlogs. Monitor `UNKNOWN` payment counts, pending ages, webhook delays, mismatches, and duplicate-charge signals.

**Core principle: when a payment outcome is unknown, preserve a single payment intent with the same idempotency key, verify state through authoritative sources, and transition Order/Payment to final states only with valid business evidence.**