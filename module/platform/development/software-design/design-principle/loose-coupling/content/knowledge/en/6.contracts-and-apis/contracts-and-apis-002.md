# Designing APIs from the Consumer's Needs

## Learning Objectives

After this lesson, you will be able to:

- Discover the goals, context, and decisions a consumer needs to make before designing an API.
- Translate consumer needs into a contract with clear operations, data, outcomes, and semantics.
- Choose an appropriate level of abstraction so the API does not expose internal implementation details.
- Design error representations, pagination, idempotency, and versioning.
- Validate an API using usage examples, contract tests, and feedback from consumers.

## 1. Start from the Consumer's Job

An API is the communication point between a party providing a capability and a party using that capability. The consumer can be a web interface, a mobile app, an internal service, an external partner, or another development team. Each consumer has its own goals, knowledge, and constraints.

Designing an API from the consumer's needs means starting with the question: **what job does the consumer need to accomplish, what information does it need to do that job, and how does it need to understand the results?** Only then do you choose endpoints, methods, data types, or protocols.

For example, an order management screen needs to display a list of recent orders with order ID, creation date, status, and total amount. The consumer does not need to receive the entire internal order structure, warehouse processing history, ORM objects, or database connection details. A good API returns the exact data and semantics needed for that job.

If you design an API around database structures or internal classes, the consumer becomes coupled to decisions the provider may want to change. When schemas are re-normalized, ORMs are swapped, or modules are split, the API may also have to change even though the consumer's job has not changed.

## 2. Discover Needs Before Choosing the API Shape

Before designing endpoints or interfaces, identify the consumers and specific usage scenarios.

### 2.1. Identify Who Is Using the API

Clarify:

- Which application, service, or team is the consumer?
- In what environment does the consumer run: browser, mobile device, internal backend, or partner system?
- Who owns the consumer and who owns the API?
- Can the consumer deploy simultaneously with the provider, or does it need compatibility across multiple versions?
- Does the consumer have constraints on bandwidth, latency, memory, permissions, or connectivity?

These answers shape the design. Mobile apps may remain on older versions for a long time, so the API needs a clear compatibility strategy. An internal service can be deployed in a more coordinated way, but still needs a contract to reduce dependencies between teams.

### 2.2. Describe the Job, Don't Start with a Field List

Describe the task in the consumer's language. For example:

> A support agent needs to find a customer's orders, view their shipping status, and open the details of a specific order.

From this task, we can identify the required capabilities:

- Find orders by customer.
- Filter by status or date range.
- Receive a paginated list.
- View the details of a single order.
- Understand clearly when an order is not found or permission to view it is denied.

Describing the job helps distinguish necessary data from data that merely happens to exist in the system. It also shows whether the consumer needs a complete business operation or multiple low-level operations.

### 2.3. Write Usage Examples Before Finalizing the Contract

An example request and response helps uncover unspoken assumptions:

```http
GET /v1/customers/cus_42/orders?status=shipped&limit=20
Authorization: Bearer <token>
```

```json
{
  "items": [
    {
      "id": "ord_1042",
      "createdAt": "2026-12-11T08:30:00Z",
      "status": "shipped",
      "total": {
        "amountMinor": 125500,
        "currency": "VND"
      }
    }
  ],
  "nextCursor": null
}
```

When reviewing the example, ask: what is the maximum `limit`? If `status` is invalid, what error is returned? How is an empty list represented? What time zone does `createdAt` use? Which currency's minor unit does `amountMinor` represent? These questions turn assumptions into verifiable parts of the contract.

## 3. Design the Contract in the Consumer's Language

An API contract describes how a consumer requests a capability and how the provider responds. A good contract accurately expresses the consumer's needs without forcing the consumer to know the provider's internal structure.

### 3.1. Choose Operations by Job Meaning

Operation names should express what the consumer wants to do. With REST, resources and HTTP methods usually shape the API. With RPC or message-based APIs, command and event names can express intent more directly.

For example, if the consumer wants to view an order, a resource-oriented API might be:

```http
GET /v1/orders/ord_1042
```

If the consumer wants to cancel an order, the API can represent this as a business action:

```http
POST /v1/orders/ord_1042/cancellation
Content-Type: application/json

{
  "reason": "customer_request"
}
```

Names and shapes should be consistent with the system's API conventions. More importantly, the consumer must understand what the operation means and what conditions can cause it to be rejected.

### 3.2. Expose Only the Data the Consumer Needs

Do not return a raw internal object just because it already exists. Create a response model suited to the consumer's job:

```ts
type OrderSummaryResponse = {
  id: string;
  createdAt: string;
  status: "pending" | "paid" | "shipped" | "cancelled";
  total: {
    amountMinor: number;
    currency: string;
  };
};
```

This response does not expose table names, foreign keys, internal audit fields, or ORM relational structures. The provider can change how data is stored while still producing the same response model.

However, do not strip out information the consumer needs to make decisions. If the UI needs to know whether an order can be cancelled, the API can return an appropriate capability or status, rather than forcing the consumer to infer it from several internal fields.

### 3.3. Design for Needs While Keeping Semantics Consistent

An API can be optimized for a specific consumer or task group. For example, an overview screen may need aggregated data from multiple sources. An aggregated API reduces round trips and keeps combination logic on the provider side.

However, if every consumer demands an entirely separate endpoint with duplicated rules, maintenance costs rise. Look for shared capabilities, stable response models, and sensible extension points. Create specialized APIs only when they reflect a genuinely distinct job or have distinct performance, security, or lifecycle requirements.

## 4. An API Is a Semantic Contract, Not Just a Signature

Two APIs with the same method names and data types can still be incompatible if their behavioral interpretations differ. The contract must describe semantics as well.

### 4.1. Inputs and Validity Conditions

For each input field, define:

- Whether the field is required or optional.
- Data type, length limits, value ranges, and format.
- Default value if omission is allowed.
- The meaning of `null`, empty strings, and omitted fields.
- Validation rules related to ownership or business state.

For example, `limit` in a list API should have a maximum cap. If a consumer sends `limit=100000`, the provider can reject it with a validation error or apply a documented maximum cap. Do not leave each implementation to choose its own handling arbitrarily.

### 4.2. Outcomes and Completion Conditions

State clearly when an operation is considered successful. For a payment creation command, does the response mean the request was accepted, the transaction was authorized, or the funds were successfully captured? These states are different.

For asynchronous operations, the response can return an `operationId` and an `accepted` status. The consumer then uses a status query API or receives a webhook. The contract needs to explain the operation lifecycle and how to obtain the final outcome.

### 4.3. Side Effects and Idempotency

Consumers may resend requests when the network times out. If the first request was processed but the response was lost, resending can cause duplicate side effects.

For operations that create transactions or resources, consider an idempotency key:

```http
POST /v1/payments
Idempotency-Key: 4d6a2d8e-8f7a-4c18-ae6f-8b1d9d0c5a11
Content-Type: application/json

{
  "orderId": "ord_1042",
  "amountMinor": 125500,
  "currency": "VND"
}
```

The contract needs to define the uniqueness scope of the key, how long the key is retained, how reusing the same key with a different payload is handled, and what response is returned when the request has already been processed. Adding a header without defining its semantics does not provide idempotency.

## 5. Design Errors So Consumers Can React

Errors are part of the contract. Consumers need to distinguish errors fixable by changing the request, authorization errors, transient errors, and system errors.

A consistently structured error response might look like:

```json
{
  "error": {
    "code": "ORDER_CANNOT_BE_CANCELLED",
    "message": "The order has already shipped.",
    "requestId": "req_7f21"
  }
}
```

`code` should be stable and meaningful to the consumer. `message` helps with diagnostics or display according to product policy, but consumers should not parse message strings to drive logic. `requestId` helps correlate logs when support is needed.

For HTTP APIs, use appropriate and consistent status codes. For example:

| HTTP Code | Common Meaning | Possible Consumer Reaction |
| --- | --- | --- |
| 400 | Invalid request | Fix input data or parameters. |
| 401 | Missing or invalid credentials | Refresh or provide credentials. |
| 403 | Not authorized to perform the operation | Display access denied or request appropriate permissions. |
| 404 | Resource does not exist or is not exposed | Display not-found state per the contract. |
| 409 | Conflict with current state or condition | Refresh data or prompt for a different action. |
| 429 | Rate limit exceeded | Respect `Retry-After` if provided. |
| 500/503 | System error or service temporarily unavailable | Bounded retry when the operation is safe to retry. |

Consumers should not have to understand exception classes, database error codes, or SDK messages. The provider should map internal errors into intentional public error codes. At the same time, do not return stack traces, queries, or sensitive data in responses.

## 6. Pagination, Filtering, and Sorting in Ways Consumers Can Use

List APIs often need pagination to bound data and resource usage. Consumers need to clearly understand how to traverse pages and what happens when data changes during reading.

### 6.1. Offset Pagination

Example:

```http
GET /v1/orders?offset=40&limit=20
```

Offset is easy to understand and works well for small datasets or simple queries. However, when records are inserted or deleted between calls, consumers can see duplicate or skipped records. Large offset queries can also be expensive.

### 6.2. Cursor Pagination

Example:

```http
GET /v1/orders?limit=20&cursor=eyJjcmVhdGVkQXQiOi...
```

The response can return a cursor for the next page:

```json
{
  "items": [],
  "nextCursor": "eyJjcmVhdGVkQXQiOi..."
}
```

Cursor pagination is generally better suited for large lists or continuously changing data. The cursor should be treated as an opaque value: the consumer stores and sends it back without decoding or constructing it. The contract needs to define a stable sort order, page limits, and how cursors expire or become invalid.

### 6.3. Filtering and Sorting

Provide only the filters that consumers actually need. Name them clearly, define how multiple filters combine, and specify time zone rules for date ranges. For sorting, publish the allowed fields and the default order. A stable order prevents pagination from unexpectedly skipping or duplicating items.

## 7. Security and Access Control Are Part of the API

The API must make clear who is allowed to perform which operations on which resources. Authentication establishes the caller's identity; authorization determines what the caller is permitted to do.

When designing an API, define:

- Does the consumer need a token, API key, certificate, or another authentication mechanism?
- Are permissions checked at the resource level, action level, or data scope?
- Does the API risk leaking the existence of resources the caller is not allowed to view?
- Which data fields are sensitive and must not be returned by default?
- Are there rate limits, request size limits, or abuse protections?

Do not rely on the UI hiding buttons to protect operations. The provider must enforce authorization on the server for each relevant request. Responses should also avoid leaking internal data or distinguishing too specifically between "does not exist" and "forbidden" if doing so reveals resource information.

## 8. Keep the API Stable When Deploying Changes

An API is a contract between components that may be released at different times. A change in the provider can break consumers even when the provider still compiles and runs fine.

### 8.1. Recognizing Compatible Changes

| Change | Risk to Consumers | Approach |
| --- | --- | --- |
| Adding an optional response field | Usually low if consumers ignore unknown fields. | Document the meaning and preserve extensibility. |
| Adding an enum value | Can be high if consumers assume a closed set of values. | Guide consumers to handle unknown values. |
| Removing or renaming a field | High because existing consumers may fail to read the data. | Versioning or a transition period. |
| Changing a field's meaning | High because data is interpreted differently. | Design a new contract or a new field with clear semantics. |
| Changing error rules | May cause consumers to retry or display incorrectly. | Keep error codes and semantics stable; roll out changes in a controlled way. |
| Changing pagination behavior | May cause consumers to duplicate or skip data. | Maintain old cursor/offset behavior during a compatibility period if needed. |

Adding a field looks like an additive change, yet it can still cause problems if a consumer uses strict decoding or a closed schema. Consider both actual consumer behavior and the agreed compatibility rules.

### 8.2. Intentional Versioning

Versions can be managed via URLs such as `/v1/orders`, headers, or schema versions depending on the protocol and system policy. Do not bump the version for every small change. A new version is usually appropriate when semantics or structures must change in a way that cannot remain compatible.

When old and new versions coexist, define the support window, consumer migration plan, observability of version usage, and deprecation/sunset date. A version without a lifecycle policy becomes a maintenance burden.

### 8.3. Avoid Mirroring Internal Structures in the API

If responses directly expose ORM entities, renaming a column can alter the API. If the API returns internal class or enum names, domain refactoring can break consumers. Use request/response models dedicated to the contract and map at the boundary. Internal models can evolve independently as long as public semantics are preserved.

## 9. Testing the API from the Consumer's Perspective

API testing does more than verify that an endpoint returns HTTP 200. It needs to prove that consumers can complete their jobs according to the published contract.

### 9.1. Contract Examples and Schema Validation

Maintain valid and error request/response examples. Verify types, required fields, enum values, date-time formats, and nullability rules. Examples should represent scenarios consumers actually encounter, not only simple success responses.

### 9.2. Consumer-Driven Contract Tests

Consumer-driven contract tests capture the assumptions a consumer relies on, such as:

- Which endpoints and parameters the consumer calls.
- Which response fields the consumer needs.
- Which error codes the consumer handles.
- Whether the consumer depends on ordering or state semantics.

The provider runs tests to verify these assumptions are still met before releasing. This practice catches breaking changes early, especially when multiple teams develop independently.

### 9.3. Integration Tests and Workflow Tests

Integration tests verify endpoints, authentication, serialization, databases, and real adapters. Workflow tests verify that the consumer completes a task end-to-end, such as an agent searching for orders, opening details, and cancelling an eligible order.

Do not mock the entire provider in every consumer test. Mocks are useful for testing UI or error handling, but integration tests are needed to verify the real contract between both sides.

## 10. Process for Designing an API from Consumer Needs

You can apply the following process when designing a new API or improving an existing one:

1. **Identify consumers:** who uses it, who owns it, and what environmental constraints affect them?
2. **Describe tasks:** what job does the consumer want to complete and what decisions does it need to make?
3. **Write usage examples:** sketch requests, responses, and error scenarios before locking down endpoints.
4. **Choose operations and resources:** use names in the language of the job, avoiding exposing internal table, class, or method names.
5. **Define semantics:** specify input conditions, outcomes, completion states, errors, side effects, and idempotency.
6. **Design queries:** choose bounded, stable, and meaningful filters, pagination, and sorting for the consumer.
7. **Define security:** specify authentication, authorization, sensitive data, and usage limits.
8. **Assess compatibility:** evaluate how changes affect existing consumers and plan versioning.
9. **Test the contract:** verify examples, schemas, and consumer assumptions with contract tests and integration tests.
10. **Gather feedback:** let consumers try the contract before broad rollout; adjust parts that cause confusion or force them to know internal details.

## 11. API Review Checklist

- Does the API start from a specific consumer job?
- Does every request and response field have a clear reason to be used?
- Do resource and operation names speak the consumer's language?
- Does the contract avoid exposing internal entities, schemas, SDKs, or storage structures?
- Are inputs, outcomes, errors, and side effects defined?
- Do consumers know how to handle timeouts, retries, idempotency, and pagination?
- Are access permissions and sensitive data checked on the provider side?
- Do API changes maintain compatibility with deployed consumers?
- Are there contract tests based on actual consumer assumptions?
- Can consumers complete their tasks without understanding how the provider is implemented internally?

Designing APIs from the consumer's needs ensures the contract reflects actual work and keeps implementation details on the provider side. When operations, data, errors, and guarantees are clearly described, consumers can use a stable API while the provider changes internal structures, technologies, or module organization with a controlled blast radius.
