# Resource Design and HTTP Semantics in REST APIs

## 1. Why Do REST APIs Need Clear HTTP Semantics in Microservices?

In a Microservices architecture, synchronous HTTP calls are often one of the ways two services coordinate. For example, Order Service calls Inventory Service to request stock reservation; a web application calls Order Service to view an order; Shipping Service provides shipment delivery status. A well-designed REST API helps all parties understand **which resource is being operated on, what the action means, what the resulting state is, and how errors should be handled**.

REST (Representational State Transfer) is an architectural style that emphasizes resources, a uniform interface, statelessness of each request, cacheability where appropriate, and other constraints. An API using HTTP/JSON is not automatically true REST; what matters is using a consistent resource model and protocol semantics.

When an API is merely "RPC over HTTP", such as **POST /doSomething** for every operation, clients may have to guess whether a request can be resent, what happens on timeout, which changes can be cached, when a result already exists, and when state must be updated. The problem grows larger when microservices are released independently, network connections can be delayed or fail, and different client versions coexist.

A REST API design should clearly answer:

1. **What is the resource?** Which business object has an identity and observable state?
2. **What does the URI represent?** Where can a client access a resource or collection of resources?
3. **What does the HTTP method mean?** Read, create, replace, partial update, or delete?
4. **What does the response represent?** Are the HTTP status, representation, headers, and errors consistent?
5. **Can the request be retried safely?** Are there idempotency, conditional update rules, and timeout handling?
6. **Can the data be cached and evolved compatibly?** Will older clients continue to work?
7. **How are service boundaries protected?** Does the API hide internal data and reflect business ownership?

The goal of this lesson is to design APIs around **resource and HTTP semantics**, and then apply them to synchronous communication between services without leaking internal rules and data.

## 2. Resources, Representations, and Business State

A **resource** is a concept identified and managed through the API, such as an order, a shopping cart, a stock reservation request, or a payment transaction. A resource is not synonymous with a row in a database table, a Java class, or a controller endpoint.

Examples in an e-commerce domain:

- **Order**: a purchase request with a lifecycle, identifier, and confirmation/cancellation rules.
- **Inventory Reservation**: a commitment to hold a quantity of stock for an order for a limited duration.
- **Payment Attempt**: a single execution or tracking record of a payment request.
- **Shipment**: a delivery order and shipping status.
- **Refund Request**: a refund request with verification/approval/execution states.

A single resource may be stored across multiple tables. Conversely, technical tables such as outbox, audit, and migration history do not need to be exposed as REST resources.

A **representation** is a rendering of a resource's state at the time it is returned, typically JSON. A representation is not the entire storage structure:

~~~http
GET /orders/ORD-1001 HTTP/1.1
Accept: application/json
Authorization: Bearer <token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-1001-v7"
Cache-Control: private, no-cache

{
  "id": "ORD-1001",
  "status": "CONFIRMED",
  "total": {
    "amount": 350000,
    "currency": "VND"
  },
  "createdAt": "2026-11-11T08:00:00Z",
  "version": 7
}
~~~

The client learns the identity, status, and values it needs for the order. It does not need to know table names, foreign key relationships, internal transactions, or secret data such as provider payment tokens.

### 2.1. Resources Are Not Just CRUD

CRUD is part of an API, but many business domains have **constrained state transitions**. For example, an Order may be cancelled before shipping, but not necessarily after the shipment has been handed over to the carrier. Therefore, a generic update operation **PATCH /orders/{id} {"status":"CANCELLED"}** may not adequately express authorization requirements, cancellation reasons, timing, and compensation handling.

When an action has its own lifecycle, it can be modeled as a sub-resource or a business request:

~~~http
POST /orders/ORD-1001/cancellation-requests
Content-Type: application/json

{
  "reasonCode": "CUSTOMER_CHANGED_MIND"
}
~~~

The server verifies the conditions and returns the status of the cancellation request. This representation is suitable when records need to be stored, approved, or processed asynchronously. If the business logic only needs to delete a valid resource, HTTP DELETE may suffice. Choose the model based on business semantics rather than forcing every command into an artificial noun.

### 2.2. REST API Boundaries and Bounded Contexts

Order Service should publish contracts about orders; Inventory Service publishes contracts about stock reservations and available stock; Payment Service publishes contracts about payment transactions. A service should not expose an API that allows consumers to directly modify another service's internal state.

For example, Order may call **POST /inventory-reservations** provided by Inventory Service, but it must not directly set **available_quantity = 0** in the inventory database. The API is a rule-enforcement boundary: Inventory checks its own invariants and decides whether to accept or reject the request.

Consistency across APIs makes interactions easier to understand, but **you should not share a single system-wide domain model** that forces every bounded context to have identical data and states.

## 3. URI Design: Identify Resources, Do Not Leak Operations

A good URI reflects **resource identity and relationships**, and remains stable enough that consumers do not have to change whenever code structure changes.

### 3.1. Use Clear Nouns and Collection Names

A common convention:

| Purpose | Example URI | Meaning |
| --- | --- | --- |
| List orders | GET /orders | Collection of orders the caller is permitted to view |
| View one order | GET /orders/ORD-1001 | A single Order by ID |
| Create order | POST /orders | Request to create a new Order |
| Replace representation | PUT /orders/ORD-1001 | Replace updatable representation state, if allowed by the API |
| Partial update | PATCH /orders/ORD-1001 | Update only permitted fields |
| Delete resource | DELETE /drafts/DR-001 | Delete or make a draft resource no longer accessible |
| List order items | GET /orders/ORD-1001/items | Collection of line items within the order scope |
| Single order item | GET /orders/ORD-1001/items/ITEM-1 | An element with a stable identifier |

Consistently using **/orders**, **/payments**, and **/inventory-reservations** is usually more predictable than mixing **/order**, **/getOrders**, and **/createNewOrder**. However, there is no mandatory singular/plural standard across all systems; apply the published convention consistently and avoid arbitrary URL changes.

Avoid framework- and code-dependent URIs like **/orderController/findById**, **/orderService/save**, or **/db/table_order**. Such names leak implementation details rather than business concepts.

### 3.2. Path, Query Parameters, and Request Body

- **Path** identifies the resource or collection being accessed, e.g., **/orders/ORD-1001**.
- **Query parameters** describe selection, filtering, sorting, pagination, or representation options for a collection, e.g., **/orders?status=CONFIRMED&limit=20**.
- **Request body** carries the representation or action request data, such as item quantities and shipping address.
- **Headers** carry protocol or conditional information, such as **Authorization**, **If-Match**, **If-None-Match**, **Idempotency-Key**, **Accept**, and **Content-Type**.

Do not pass sensitive data such as access tokens, passwords, API keys, or card details in the query string. URIs frequently appear in logs, browser history, proxies, and monitoring systems.

### 3.3. Nested Relationships and URI Depth

A child resource may be identified under its parent when the ownership relationship is essential:

~~~text
GET /orders/ORD-1001/items/ITEM-1
~~~

If a resource has an independent identity and lifecycle, a top-level URI may be more natural:

~~~text
GET /shipments/SHP-9001
GET /payments/PAY-2001
~~~

There is no need to construct deep paths like **/customers/C1/orders/O1/payments/P1/refunds/R1** merely to mirror data relationships. Relationships can be represented via IDs or links in the payload, while access permissions are enforced on the server side.

### 3.4. IDs Are Identifiers, Not a Security Mechanism

IDs may be UUIDs, ULIDs, system-generated IDs, or stable business codes. Even if an ID is hard to guess, the server must still verify whether the caller has permission to read/modify that object. Never rely on "unguessable URLs" as data protection.

If multi-tenant partitioning is required, determine the tenant from authentication credentials and authorization policies; do not blindly trust a **tenantId** parameter sent by the caller.

## 4. Semantics of HTTP Methods

The HTTP method defines the general intent and affects how proxies, caches, clients, and retry libraries handle a request.

| Method | Standard Semantics | Safe? | Idempotent? | Example |
| --- | --- | --- | --- | --- |
| GET | Retrieve resource representation | Yes | Yes | GET /orders/ORD-1001 |
| HEAD | Same as GET without returning a body | Yes | Yes | HEAD /orders/ORD-1001 |
| OPTIONS | Query supported methods/communication options | Yes | Yes | OPTIONS /orders |
| POST | Submit representation for processing by target resource | No | Not by default | POST /orders |
| PUT | Create/replace resource state at specific URI per contract | No | Yes | PUT /profiles/me/preferences |
| PATCH | Apply a set of changes to a resource | No | Not by default | PATCH /orders/ORD-1001 |
| DELETE | Request removal of association between URI and resource | No | Yes | DELETE /drafts/DR-001 |

**Safe** means the method has read-only semantics from the perspective of the result requested by the client. The server may still record access logs or metrics when handling GET, but it must not allow a read request to inadvertently mutate business state.

**Idempotent** means executing the same request once or multiple times has the **same intended effect on server state**, though not necessarily identical responses each time. For example:

- PUT setting **notificationsEnabled=true** multiple times leaves the final state as true.
- DELETE on a draft returns **204** the first time, and subsequent calls may return **404**, while the resource remains nonexistent.
- GET does not alter business state and can usually be retried.
- POST creating a new order may generate different orders each time unless a deduplication mechanism exists.
- PATCH incrementing a quantity by one each time is not idempotent; PATCH setting an absolute value may be idempotent depending on the contract.

**Never use GET to cancel an order, record a payment, or deduct stock**, even as a "convenience route". Bots, prefetchers, caches, and observability tools can invoke GET unintentionally.

### 4.1. GET and HEAD: Reading Resources

GET retrieves the representation of a resource or collection. Common responses are **200 OK**, **304 Not Modified** if the request is conditional and the representation has not changed, **404 Not Found**, **403 Forbidden**, or an appropriate server error.

~~~http
GET /orders/ORD-1001 HTTP/1.1
Accept: application/json
If-None-Match: "order-1001-v7"
~~~

If the resource has not changed:

~~~http
HTTP/1.1 304 Not Modified
ETag: "order-1001-v7"
Cache-Control: private, no-cache
~~~

A **304** response contains no representation body; the client uses its cached copy and updates metadata accordingly. HEAD is useful when the caller needs headers like ETag or Content-Length without the body. The server must ensure HEAD metadata semantics are compatible with GET according to HTTP specifications.

### 4.2. POST: Creating or Requesting Processing

POST is commonly used to create a resource within a collection:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-abc-123

{
  "customerId": "CUS-001",
  "items": [
    { "sku": "SKU-100", "quantity": 2 }
  ],
  "shippingAddressId": "ADDR-22"
}
~~~

When the server successfully creates the Order:

~~~http
HTTP/1.1 201 Created
Location: /orders/ORD-1001
Content-Type: application/json

{
  "id": "ORD-1001",
  "status": "PENDING_STOCK",
  "items": [
    { "sku": "SKU-100", "quantity": 2 }
  ]
}
~~~

**201 Created** indicates a new resource was created; **Location** points to the URI of the primary created resource. Avoid returning **200 OK** in all cases merely because it is easy for the client to parse JSON.

POST is also suitable for processing-request resources such as **/cancellation-requests** or **/refund-requests**. If a business operation takes time, an operation resource can be created and **202 Accepted** returned.

### 4.3. PUT: Creating or Replacing State at the Target URI

PUT targets a predetermined URI and represents the desired state. For example, updating the entire set of notification preferences controllable by the client:

~~~http
PUT /users/me/notification-preferences HTTP/1.1
Content-Type: application/json
If-Match: "prefs-v3"

{
  "emailEnabled": true,
  "smsEnabled": false,
  "pushEnabled": true
}
~~~

Upon a successful update, the server can return **200 OK** with the new representation or **204 No Content** if no body is returned. If PUT creates a previously nonexistent resource and the contract permits it, **201 Created** is typically returned.

**PUT should not be interpreted as "update only the fields present in the body"** unless the contract explicitly defines a different replacement model. Since PUT replaces the entire writable representation, omitting a field may mean clearing it or resetting it to a default value. If the client only wants to change a portion, PATCH usually expresses that intent more clearly.

A PUT request with the same body should produce the same final state even when called repeatedly. However, if PUT triggers additional side effects such as sending multiple emails for the same value or incrementing a counter, the service violates the idempotency promised by this method.

### 4.4. PATCH: Partial Changes According to a Clear Specification

PATCH is used when the client updates only specific fields. You must publish **the patch format and how null values, missing fields, and conflicts are handled**.

Example using JSON Merge Patch:

~~~http
PATCH /profiles/CUS-001 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "profile-v4"

{
  "displayName": "Nguyen Van A",
  "phoneNumber": null
}
~~~

In JSON Merge Patch, a null field means **delete that member** according to that format, rather than setting null in every data model. If you need to distinguish between "assign null" and "delete", consider JSON Patch or another precisely documented patch format.

JSON Patch example:

~~~http
PATCH /profiles/CUS-001 HTTP/1.1
Content-Type: application/json-patch+json
If-Match: "profile-v4"

[
  { "op": "replace", "path": "/displayName", "value": "Nguyen Van A" }
]
~~~

PATCH is **not inherently idempotent**. A patch that replaces an absolute value can be idempotent; a patch that increments a counter based on its current value or appends an item to a list may not be. Both client and server must understand the exact semantics before implementing retries.

### 4.5. DELETE: Requesting Resource Removal

DELETE requests removing the association between a URI and a resource; it does not necessarily require physically deleting every database record. The API may use soft deletion or an archival workflow per business policy.

~~~http
DELETE /draft-orders/DR-9001 HTTP/1.1
If-Match: "draft-v5"
~~~

If deletion completes and returns no body:

~~~http
HTTP/1.1 204 No Content
~~~

A second DELETE request may return **204** or **404**, depending on the contract; both remain consistent with effect idempotency. If the actual deletion takes time and has not finished yet, the server may return **202 Accepted** with a location to track the work.

Do not use DELETE to express a complex workflow like "cancel a financial transaction" if the operation requires approval, compensation, reconciliation, and dedicated state tracking. In such cases, a **cancellation request** or **refund request** resource models the domain better.

## 5. Choosing Methods Based on Business Behavior

A practical decision table:

| Need | Typically Suitable Design | Notes |
| --- | --- | --- |
| View Order status | GET /orders/{id} | Does not change business state |
| Filter Orders | GET /orders?status=... | Paginate and enforce authorization |
| Create Order | POST /orders | 201 + Location; idempotency key to prevent duplicates |
| Write settings with a stable URI | PUT /users/me/preferences | Consistent replacement and conditional updates |
| Edit a few profile fields | PATCH /profiles/{id} | Publish patch media type and editable fields |
| Delete a draft | DELETE /drafts/{id} | May require If-Match |
| Request stock reservation | POST /inventory-reservations | Creates a reservation with a lifecycle |
| Request refund | POST /refund-requests | May await approval or process asynchronously |
| Check job progress | GET /operations/{id} | 200 with intermediate/completed status |
| Cancel a pending request | POST /operations/{id}/cancellation-requests | Cancellation request resource if the domain tracks outcomes |

**URI/method choices must serve real semantics.** There is no need to rewrite every existing API just to look "RESTful". Consistency and a clear contract are what matter, especially when clients already depend on an API.

## 6. HTTP Status Codes: The Outcome Is Part of the Contract

HTTP status codes inform the client of the outcome at the protocol level. The body adds detail rather than replacing the status.

### 6.1. 2xx Group: Success

| Code | Meaning | REST Scenario |
| --- | --- | --- |
| 200 OK | Request succeeded, response includes representation or result | GET resource; PATCH returning updated representation |
| 201 Created | Resource was created | POST /orders succeeded, includes Location |
| 202 Accepted | Accepted for processing, completion not yet guaranteed | Report export request or slow business execution |
| 204 No Content | Succeeded, no body returned | DELETE finished; PUT/PATCH without response body |

**202 Accepted does not guarantee final business success.** For instance, a refund command may be accepted into a queue and later rejected by the provider. You must provide an operation/request resource so the client can check the outcome.

### 6.2. 3xx Group: Conditional/Caching and Redirection

**304 Not Modified** is commonly used for conditional GET/HEAD: the client's cached representation is still valid. It is not an error; the client uses its cache accordingly. Other redirects may fit certain APIs, but you must consider automatic redirect following by clients, auth headers, and method changes. Avoid arbitrary redirects between two services that couple clients to internal addresses.

### 6.3. 4xx Group: Request Cannot Be Fulfilled as Sent

| Code | Primary Meaning | Example |
| --- | --- | --- |
| 400 Bad Request | Malformed syntax, invalid parameters, or invalid request structure | Malformed JSON, invalid query parameter format |
| 401 Unauthorized | Missing or invalid authentication credentials | Missing/invalid access token; usually includes appropriate WWW-Authenticate |
| 403 Forbidden | Caller identified, but lacks permission | Staff member lacks refund approval permission |
| 404 Not Found | Resource representation not found in request context | Order ID does not exist or is hidden per policy |
| 405 Method Not Allowed | URI does not support this method | PUT on a read-only resource; include Allow header |
| 406 Not Acceptable | Cannot produce a representation matching Accept | Client demands an unsupported format |
| 409 Conflict | Conflict with current resource state | Cancelling a shipped Order; invalid state transition |
| 410 Gone | Resource permanently removed as known by the server | Resource has been retired |
| 412 Precondition Failed | Precondition such as If-Match is no longer true | Stale ETag when updating an Order |
| 415 Unsupported Media Type | Content-Type or body format is unsupported | Sending XML to a JSON-only endpoint |
| 422 Unprocessable Content | Syntax is understood, but content violates business/semantic rules | Valid JSON that fails validation/semantics |
| 428 Precondition Required | Server requires request to include a precondition | Requiring If-Match when editing a resource |
| 429 Too Many Requests | Rate limit exceeded | Quota/rate limit; may include Retry-After |

Using **400** vs. **422** may follow API conventions, but it must be consistent. Avoid returning **200 OK** with a body like **{"success":false}** for all errors: clients, metrics, retries, and proxies will lose accurate signals.

**401** is an authentication issue, whereas **403** is an access permission denial. A server may return **404** to avoid disclosing the existence of sensitive resources if aligned with security policy.

### 6.4. 5xx Group: Server or Dependency Unable to Process

| Code | Meaning | Handling Approach |
| --- | --- | --- |
| 500 Internal Server Error | Unexpected server error | Log, trace, return safe error |
| 502 Bad Gateway | Gateway received invalid response from upstream | Investigate upstream and proxy |
| 503 Service Unavailable | Server temporarily unavailable | May include Retry-After if justified |
| 504 Gateway Timeout | Gateway/proxy did not receive timely response | Client needs timeout/retry policy and idempotency |

Do not turn every Inventory error into a **400** at Order. An "out of stock" business error may be a conflict or defined business response; an Inventory connection failure is a runtime dependency error. The two cases require different retry behavior, customer messaging, and alerting.

### 6.5. Easily Confused Cases

**404 or 409?** If the resource does not exist, 404 is usually appropriate. If the resource exists but its current state forbids the operation, 409 usually expresses that better.

**409 or 412?** If the client sends **If-Match** with a stale ETag, 412 indicates the precondition failed. If the business state itself prohibits the action, such as accounting period closed, 409 may fit better.

**202 or 201?** If a request/operation resource was created for deferred business processing, you can return 201 to indicate the request resource was created, or 202 to emphasize the operation is pending. What must be documented clearly is **which object already exists and what has not yet completed**.

**Does 204 have a body?** No. If you want to return a new representation, use 200 with a body.

## 7. Error Design with Problem Details

Clients need errors that are **machine-readable, stable, and traceable**. A common approach is Problem Details for HTTP APIs, media type **application/problem+json**.

Example of a client requesting cancellation of a shipped order:

~~~http
POST /orders/ORD-1001/cancellation-requests HTTP/1.1
Content-Type: application/json

{
  "reasonCode": "CUSTOMER_CHANGED_MIND"
}
~~~

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/order-cannot-be-cancelled",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "Order ORD-1001 has already been handed over for shipment.",
  "instance": "/orders/ORD-1001/cancellation-requests",
  "code": "ORDER_ALREADY_SHIPPED",
  "traceId": "5eaf0aa3b7d14b80"
}
~~~

Core fields:

- **type:** identifies the error type; can be a stable documentation URI.
- **title:** short summary whose meaning does not change across occurrences of the same error type.
- **status:** the HTTP status code of the response.
- **detail:** specific explanation suitable for display or troubleshooting.
- **instance:** identifier of the specific occurrence or location.
- **code**, **traceId:** example extensions for application and operational needs.

Do not expose stack traces, SQL, secrets, tokens, internal infrastructure details, or unnecessary user data in API responses. For validation, you may include a list of field errors following a published schema. Clients should rely on **HTTP status and stable codes**, rather than parsing free-form Vietnamese/English text in `detail`.

### 7.1. Data Validation Error Example

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/validation",
  "title": "Validation failed",
  "status": 422,
  "code": "ORDER_VALIDATION_FAILED",
  "errors": [
    {
      "field": "items[0].quantity",
      "reason": "MUST_BE_POSITIVE"
    }
  ]
}
~~~

The semantics of **errors** is an API-defined extension. It must be consistent across endpoints so consumers can handle it systematically.

## 8. Idempotency: Handling Duplicate Requests over Unreliable Networks

In synchronous communication, a timeout does not prove the server never processed the request. A client may send a POST to create an order, the server writes the order, and the response is lost on the network. If the client retries automatically, it can easily create two orders or charge twice.

**Business-level idempotency** lets the server recognize multiple requests representing the same logical intent and return an appropriate result without repeating dangerous side effects.

### 8.1. How Do GET/PUT/DELETE Differ from POST?

HTTP treats GET/HEAD/OPTIONS as safe; GET, PUT, and DELETE have idempotent semantics. That does not make POST automatically idempotent. For critical POST operations like checkout or payment, APIs typically need an **Idempotency-Key** or client-generated request ID to support safe retries.

Example:

~~~http
POST /payments HTTP/1.1
Idempotency-Key: checkout-ORD-1001-attempt-1
Content-Type: application/json

{
  "orderId": "ORD-1001",
  "amount": 350000,
  "currency": "VND",
  "paymentMethodId": "PM-001"
}
~~~

Once the first call succeeds, a retry with **the same key and the same payload within its validity window** must be handled according to the idempotency contract: do not create a second charge. The server may replay the stored result or return the current request state; this behavior must be documented.

### 8.2. Design Requirements for Idempotency Keys

1. **Key scope:** the context in which the key is compared, e.g., tenant + client + endpoint + key.
2. **Request fingerprint:** if an existing key arrives with a different payload, the server must reject it with a deterministic error instead of silently treating it as the same transaction.
3. **Atomicity:** recording the key and initiating/applying the business effect must be consistent so two concurrent requests cannot both pass the check.
4. **TTL/retention:** how long the key remains valid; clients must know the retry window.
5. **Response replay:** what status/representation the server returns when encountering a completed or in-progress request.
6. **Downstream idempotency:** if the service calls a payment provider, it must pass a stable transaction identity and use downstream deduplication mechanisms.
7. **Observability:** metrics for duplicate requests, key conflicts, timeouts, and pending results.

An Idempotency-Key alone does not enforce other invariants like "total refunded amount must not exceed captured amount". The service owning the domain must still enforce business rules at the appropriate data/transaction layer.

### 8.3. Retries Must Depend on Error Type

Do not retry arbitrary **4xx** errors, as they usually require fixing input or permissions. For transient errors like **429**, **503**, or timeouts, bounded retries with backoff and jitter can be used, but only when the operation can be repeated safely. An **overall deadline** is necessary to avoid multiple microservice layers retrying simultaneously and causing traffic spikes.

If **202 Accepted** with an operation tracking URI has already been received, the client should generally **poll the operation**, rather than sending another POST with a new intent and no idempotency.

## 9. Concurrency and Overwrite Prevention: ETag, If-Match, and Versions

Two clients may read the same order concurrently and each update it based on the stale version. If the server overwrites the earlier update without detection, a **lost update** occurs.

### 9.1. Conditional Updates with ETag

Initial read:

~~~http
GET /draft-orders/DR-9001 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
ETag: "draft-9001-v3"
Content-Type: application/json

{
  "id": "DR-9001",
  "notes": "Deliver during office hours",
  "version": 3
}
~~~

Client modifies version v3:

~~~http
PATCH /draft-orders/DR-9001 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "draft-9001-v3"

{
  "notes": "Deliver after 17:00"
}
~~~

The server executes the update only if the current version satisfies **If-Match**. If another client has already updated it to v4, the server returns:

~~~http
HTTP/1.1 412 Precondition Failed
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/stale-resource",
  "title": "Resource version changed",
  "status": 412,
  "code": "STALE_RESOURCE_VERSION"
}
~~~

The client must re-read the resource and decide how to apply changes to the updated data. Do not blindly resend the patch if it could overwrite someone else's change.

### 9.2. Distinguishing If-None-Match and If-Match

- **If-None-Match** is commonly used for conditional reads to avoid downloading an unchanged representation, or with **\*** to create only if the URI does not yet exist.
- **If-Match** requires the current version to match before editing/deleting, preventing updates based on stale data.
- **ETag** is a validator for a representation. The API must generate and validate it accurately; do not fake an ETag with a timestamp whose resolution cannot distinguish rapid changes.

Do not mix ETags for responses customized by permissions/locale with the underlying object version if that discrepancy causes conditional updates to behave incorrectly. For endpoints needing optimistic concurrency, explicitly define which representation is compared and which update condition is actually enforced by the DB.

### 9.3. Business Invariants Remain Mandatory

Even when If-Match matches, a request can still violate policy: a shipped order cannot be cancelled, stock cannot go negative, or a refund cannot exceed the allowed limit. ETag only addresses **one class of concurrency condition**; it does not replace validation and transactions protecting business rules.

## 10. HTTP Caching: Reducing Load While Protecting Correctness

Caching is part of the HTTP model and is very useful for read-heavy, infrequently changing data such as a public catalog. In Microservices, caching can reduce synchronous calls and latency, but caching the wrong resource or ignoring access permissions causes serious bugs.

### 10.1. Key Headers

- **Cache-Control: public, max-age=...** for representations that can genuinely be shared, e.g., public catalog details.
- **Cache-Control: private** for data suitable only for per-client caching, not shared caches.
- **Cache-Control: no-store** instructs caches not to store the representation; appropriate for sensitive content when required.
- **Cache-Control: no-cache** allows storage but requires revalidation before reuse under normal conditions.
- **ETag** enables checking whether a representation has changed.
- **Last-Modified** can be used for time-based conditional checks when appropriate.
- **Vary** informs caches which request headers affect the representation so versions are separated properly.

Example:

~~~http
GET /catalog/products/SKU-100 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "sku-100-catalog-v11"

{
  "sku": "SKU-100",
  "name": "Notebook",
  "displayPrice": {
    "amount": 45000,
    "currency": "VND"
  }
}
~~~

If pricing varies by customer, contract, or market, the representation above **must not simply be marked for public caching**. Cache keys, privacy policies, and staleness tolerance must be designed based on business characteristics.

### 10.2. When Should You Not Cache Arbitrarily?

- Authentication results or sensitive account information.
- Balances, limits, or transaction statuses requiring high freshness.
- Available stock used to make reservation decisions without rechecking at the owner.
- Permission-dependent content where response headers fail to isolate roles/tenants.

A cached stock GET must never become the authority guaranteeing that a customer can reserve a product. **Stock reservation must be confirmed by Inventory Service** at request time.

## 11. Collection Pagination, Filtering, Sorting, and Searching

REST APIs are frequently overloaded when list endpoints are unbounded. A **GET /orders** endpoint needs a clear pagination and access control strategy.

### 11.1. Querying Lists

~~~http
GET /orders?status=CONFIRMED&limit=20&sort=-createdAt HTTP/1.1
Accept: application/json
~~~

Example response:

~~~json
{
  "items": [
    {
      "id": "ORD-1001",
      "status": "CONFIRMED",
      "createdAt": "2026-11-11T08:00:00Z"
    },
    {
      "id": "ORD-1000",
      "status": "CONFIRMED",
      "createdAt": "2026-11-10T17:00:00Z"
    }
  ],
  "nextCursor": "opaque-cursor-token",
  "hasMore": true
}
~~~

Query parameters to define:

- **status:** valid status values; how unknown values are handled.
- **limit:** default, maximum, and error when exceeded.
- **sort:** supported fields and ascending/descending directions.
- **cursor/page:** pagination mechanism; cursors should be opaque and not require client decoding.
- **filter:** combinable conditions and special escaping rules.

### 11.2. Offset vs. Cursor

**Offset pagination** such as **?limit=20&offset=40** is easy to understand, but can skip or duplicate items when data changes between requests, and large offsets can be resource-intensive.

**Cursor pagination** is better suited for datasets with continuous inserts/updates if designed with a stable ordering (e.g., timestamp + ID), snapshot rules, or change-handling semantics. Cursors do not automatically guarantee zero duplicates or omissions under all conditions; the contract must state expectations.

Clients should not assume a page smaller than `limit` means there is no more data if the API provides **hasMore** or **nextCursor**. The server must apply authorization filters before building the returned list and never leak records belonging to other tenants.

### 11.3. Search Fields and Data Permissions

Do not allow arbitrary queries against database columns, SQL expressions, or internal fields merely because a client passes **filter**. The API should publish supported search criteria, validate inputs, bound resources, and return only fields the caller is authorized to see.

## 12. Content Negotiation and Data Formats

Clients use **Accept** to indicate the desired response format; servers use **Content-Type** to declare the format of the sent body. When a request has a body, the client uses **Content-Type** to indicate how to parse it.

Example:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json
~~~

If the server only supports JSON and the caller sends **Content-Type: application/xml**, the server can return **415 Unsupported Media Type**. If the client requests an unsupported representation in **Accept**, **406 Not Acceptable** can be used.

### 12.1. Dates/Times and Money

- Timestamps should follow a clear convention, typically ISO 8601/RFC 3339 with offset or UTC, such as **2026-11-11T08:00:00Z**.
- Do not send dates like **11/11/26 15:00** without timezone and format specification.
- Monetary values must include currency and a precise representation: e.g., integer minor units where appropriate or decimal with explicit scale, avoiding unchecked floating-point arithmetic.
- Identifiers such as account numbers, order codes, and SKUs should be represented as strings when they are not arithmetic quantities; this prevents losing leading zeros and avoids precision loss in JavaScript clients reading large numbers.
- Distinguish between null, missing fields, and empty strings; document the business meaning of each.

### 12.2. Consistent Response Format

There is no need to wrap every response in **{"data":..., "error":..., "success":...}** if doing so obscures HTTP status codes. What matters is consistency across APIs for data, errors, pagination, tracing, timezones, and versioning.

The contract should provide examples for success, invalid input, unauthorized access, state conflict, stale version, and transient error cases.

## 13. Statelessness and Sessions

In REST, each request must carry sufficient context for the server to process it according to the contract without relying on hidden conversational state in a single instance's memory. For example, requests are authenticated via an access token or an appropriately declared session mechanism; if subsequent requests require instances to remember prior steps in non-shared/volatile memory, load balancing and failover become much harder.

**Stateless does not mean the server stores no business data.** The server still persists Orders, Payments, Reservations, and operation states. The difference is that such state is modeled as resources/workflows with explicit identifiers rather than held in an undocumented session.

For example, when a report export takes several minutes, create an **operation resource** so the client can poll progress, rather than keeping an HTTP connection open indefinitely or forcing the client to stick to the same instance.

## 14. Long-Running Requests: 202 Accepted and Operation Resources

Some business operations such as report exports, bulk imports, or payment reconciliation cannot finish within a synchronous request timeout. A REST API can use the **request–operation** pattern:

~~~http
POST /reports/export-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: report-customer-7-20261111

{
  "reportType": "ORDER_SUMMARY",
  "from": "2026-11-01",
  "to": "2026-11-10"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /operations/OP-9001
Retry-After: 5
Content-Type: application/json

{
  "operationId": "OP-9001",
  "status": "PENDING"
}
~~~

Client polls:

~~~http
GET /operations/OP-9001 HTTP/1.1
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId": "OP-9001",
  "status": "COMPLETED",
  "result": {
    "downloadUrl": "/reports/REP-901"
  }
}
~~~

In failure scenarios, the operation resource can carry status **FAILED** and appropriate business error details. **200** from GET operation only means reading the operation status succeeded; the operation itself may have failed. Clients must distinguish these two layers of outcome.

The server must define retention for operations and result files, access permissions, polling frequency, and expiration rules. If **Retry-After** is used, it is only a timing hint in the response context; the client must still obey overall deadlines and limits.

## 15. REST APIs at Microservice Boundaries

A well-designed API must both follow HTTP semantics and reflect **domain ownership**. Consider the order placement flow:

~~~text
Web / Mobile Client
       |
       v
API Gateway / BFF (if needed)
       |
       v
Order Service
       |
       +---- POST /inventory-reservations ---> Inventory Service
       |
       +---- POST /payment-requests --------> Payment Service
       |
       +---- POST /shipments ---------------> Shipping Service
~~~

This is an illustrative diagram; endpoint names and whether calls are synchronous or asynchronous depend on the business design. Each service validates conditions within its own boundary. Order does not directly update inventory tables or mutate payment transactions.

### 15.1. Distinguishing Protocol Outcomes from Business Outcomes

Suppose Order calls Inventory to reserve stock:

~~~http
POST /inventory-reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: reserve-ORD-1001-v1

{
  "orderId": "ORD-1001",
  "lines": [
    { "sku": "SKU-100", "quantity": 2 }
  ]
}
~~~

There can be three kinds of outcomes:

1. **201 Created:** a new reservation was created, returning **Location** and reservation status.
2. **409 Conflict** or corresponding business response: inventory rules disallow reserving the requested quantity; the client understands a deterministic rejection occurred.
3. **503/504 or timeout:** the business outcome is undetermined; it must not be assumed that "no reservation exists". Use the idempotency key to retry or look up by request identity.

Choose and document status codes consistently with the model. If the service creates a request resource even before reservation completes, **202** with a tracking URI may fit better than **201** for a confirmed reservation.

### 15.2. Avoiding Overly Long Synchronous Call Chains

If Gateway calls Order, Order calls Payment, Payment calls Fraud, and Fraud calls Customer, waiting time and failure points multiply along the chain. Even an API with clean HTTP semantics can make a system fragile if runtime dependencies are excessive.

Operational principles:

- Set clear timeouts and **deadlines** for each call and the entire flow.
- Limit retries, use backoff and jitter; avoid every layer retrying simultaneously.
- Protect resources with circuit breakers/bulkheads appropriate to load and failure modes.
- Use correlation IDs and distributed tracing to follow request paths.
- Switch to asynchronous flows only when the business tolerates intermediate states, eventual consistency, and deferred error handling.
- Avoid keeping database transactions open while waiting on multiple slow services or external providers whenever possible.

### 15.3. API Gateways Do Not Replace Business Ownership

A Gateway can handle routing, edge authentication, rate limiting, logging, and certain representation transformations. However, invariants such as "do not refund more than the captured amount" must live in the service owning the domain, not solely in the Gateway. Internal callers may invoke services without going through the public edge; business rules must remain protected.

## 16. API Versioning and Compatible Changes

Independently deployed microservices often have multiple producer/consumer versions running concurrently. API design must therefore account for long-term evolution, not just the client built today.

### 16.1. Typically Less Breaking Changes

- Adding optional response fields when clients are designed to ignore unknown fields.
- Adding new endpoints/resources.
- Expanding filtering or sorting capabilities without changing the meaning of existing options.
- Adding new enum values **only when consumers are designed to accept unknown values**; never assume new enums are always compatible.

### 16.2. Changes That Easily Break Contracts

- Renaming/removing fields currently used by consumers.
- Changing data types, currency units, timezones, or the meaning of a status.
- Changing status codes for cases clients actively branch on without notice.
- Turning an optional field into a required one.
- Changing authorization requirements that valid current consumers do not satisfy.
- Changing default sorting or pagination so clients display different data.
- Changing idempotency key handling or key retention TTL.
- Moving a resource to a new URI without a migration plan.

A change that **preserves the JSON schema while changing the meaning of "CONFIRMED"** can be more dangerous than adding a field. A contract includes semantics, not just data shape.

### 16.3. Versioning Strategies

There are several approaches:

- **URI path:** /v1/orders and /v2/orders.
- **Media type/Accept:** clients request a versioned representation.
- **Compatible evolution:** keep URLs stable, extend carefully, and introduce a new version only when a breaking change is unavoidable.

No single strategy is universally best. Base the decision on consumer count, tooling support, client lifecycle, documentation, and deprecation policy. Crucially, maintain a **consumer inventory**, support windows, notifications, and usage metrics before retiring an old contract.

### 16.4. Expand–Migrate–Contract

For example, renaming **customerName** to **customerDisplayName**:

1. **Expand:** the service provides both fields or the new field with compatible behavior and clearly defines their relationship.
2. **Migrate:** gradually transition consumers to the new field, measure usage of the old field, and run contract tests.
3. **Contract:** remove the old field in an announced breaking version or once all relevant consumers have migrated.

For changes requiring a new input field, the server can accept both during a transition period instead of forcing all consumers to deploy simultaneously.

## 17. Security, Authorization, and Data Control

Clear HTTP statuses and URIs do not replace security. Every endpoint needs authentication, authorization, and resource-level data control.

### 17.1. Distinguishing Authentication and Authorization

**Authentication** answers "who is calling?". **Authorization** answers "what is the caller allowed to do on this specific resource?". A valid token does not permit a user to read someone else's Order.

For example, **GET /orders/ORD-1001** must verify ownership, tenant, and required permissions before returning data. For collection queries, authorization filters must apply to the entire query, not merely strip sensitive fields from improperly fetched records.

### 17.2. Service-to-Service Permissions

Service-to-service authentication can use appropriate token mechanisms, mTLS, or a service identity platform matching the chosen architecture. Do not treat calls "inside the internal network" as inherently trusted. Inventory must know which callers are allowed to create reservations; Payment must protect side-effect commands and verify callback origins from partners.

### 17.3. Validation and Resource Limits

- Validate input length, element counts, ID formats, JSON nesting depth, and valid value ranges.
- Limit body size, pagination size, timeouts, and concurrency to mitigate resource exhaustion risks.
- Never pass parameters into SQL/queries without proper parameterization/control.
- Never expose stack traces, connection strings, access tokens, or personal data in error responses.
- Enforce rate limiting by identity or appropriate scope, returning clear statuses and retry guidance.
- Configure CORS at the browser layer if the API is called cross-origin; CORS does not replace authorization.

### 17.4. Audit and Privacy

Operations like cancelling an order, issuing a refund, or changing a shipping address may require auditing who performed them, when, on what basis, and with what outcome. Operational logs should include transaction IDs, statuses, timestamps, and traces, while avoiding logging full sensitive payloads or card details.

## 18. Observability and Operational Contracts

An API used by microservices must make error detection and impact measurement straightforward.

### 18.1. Useful Metrics

| Category | Examples | Meaning |
| --- | --- | --- |
| Availability | Request success rate per endpoint | Is the API meeting its contract within promised time? |
| Latency | p50, p95, p99 per route/method | Are there tail-latency spikes or downstream waits? |
| Business outcomes | Count of reservations created/rejected | Distinguish system failures from valid rejections |
| Retries | Count of 429/503, retry count, deadline exceeded | Is retry policy causing a request storm? |
| Idempotency | Duplicate requests, key conflicts, replay outcomes | Is duplicate execution prevention working effectively? |
| Concurrency | Count of 412, 409, lost update incidents | Are clients applying If-Match properly? |
| Cache | Hit/miss, 304, stale data incidents | Does caching reduce load without breaking correctness? |
| Consumers | API version usage, deprecated endpoint usage | When can old endpoints be retired? |

A high 409 rate could indicate abnormal concurrency contention, or simply customers attempting to reserve out-of-stock items. Attach business semantics to metrics rather than treating all 4xx responses as system failures.

### 18.2. Correlation and Tracing

Every request spanning multiple services should carry end-to-end trace/correlation context using appropriate tracing standards and observability tooling. Returning **traceId** in error responses helps incident lookup, but do not allow clients to arbitrarily inject identifier fields or leak sensitive data.

Logs should answer: which request, which service, how long it took, which downstream was called, whether it was a protocol or business error, how many retries occurred, and what the final outcome was.

## 19. Complete Design Example: Order API

Suppose Order Service owns the order lifecycle, while Inventory, Payment, and Shipping own their respective data. Public Order endpoints might include:

| Method | URI | Purpose | Typical Outcomes |
| --- | --- | --- | --- |
| POST | /orders | Create a new order request | 201 + Location, 422 if input is invalid |
| GET | /orders/{id} | Retrieve order status | 200, 304, or 404 |
| GET | /orders | Search/filter viewable orders | 200 with pagination |
| PATCH | /draft-orders/{id} | Edit allowed draft fields | 200/204, 412, or 409 |
| POST | /orders/{id}/cancellation-requests | Request order cancellation | 201 or 202, 409 if state disallows |
| GET | /orders/{id}/cancellation-requests/{requestId} | View request processing result | 200 or 404 |
| GET | /operations/{id} | Track unfinished work | 200 with operation status |

### 19.1. Successful Order Creation Flow

**Step 1 — Client sends POST with an idempotency key:**

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-CUS-001-cart-1001

{
  "customerId": "CUS-001",
  "items": [
    {
      "sku": "SKU-100",
      "quantity": 2
    }
  ],
  "shippingAddressId": "ADDR-22"
}
~~~

**Step 2 — Order creates its own source of truth:**

~~~http
HTTP/1.1 201 Created
Location: /orders/ORD-1001
ETag: "order-1001-v1"
Content-Type: application/json

{
  "id": "ORD-1001",
  "status": "PENDING_STOCK",
  "createdAt": "2026-11-11T08:00:00Z"
}
~~~

Order should not return **CONFIRMED** until it has evidence that business-mandated preconditions have completed. Once a cross-domain workflow has started, intermediate status is valuable information.

**Step 3 — Client polls with GET:**

~~~http
GET /orders/ORD-1001 HTTP/1.1
Accept: application/json
If-None-Match: "order-1001-v1"
~~~

If Order updates after stock reservation, the server can return 200 with a new ETag and status **PENDING_PAYMENT**. If unchanged, it can return **304**.

### 19.2. Business Failure Flow

Suppose Inventory rejects due to insufficient stock. Order updates to an appropriate status such as **REJECTED_OUT_OF_STOCK**, and GET Order still returns **200 OK**, because **reading the Order** succeeded even though the **order placement business flow** failed. Clients must inspect the Order's status field rather than assuming 200 means all business operations succeeded.

If a client calls an endpoint requesting order confirmation when preconditions are unmet, that endpoint can return **409 Conflict** with Problem Details, because the action request was rejected due to current state.

### 19.3. Infrastructure Error Flow

If Order sends a stock reservation request and Inventory times out, Order cannot assume no reservation exists. It can record **PENDING_STOCK_CHECK**, use a stable request identity to retry or query the result, and implement an expiration workflow. Only return **503/504** to the client if the synchronous interface truly cannot respond and the contract does not support intermediate operations/resources.

### 19.4. Do Not Conflate Public and Internal Contracts

The Public Order API may need to protect client experience with stable representations. The Internal Inventory API may be optimized around reserve/release operations and inter-team contracts. Both should respect HTTP methods, statuses, idempotency, and errors; they do not need identical models or paths.

## 20. Specifying REST APIs with OpenAPI

OpenAPI documentation helps producers and consumers agree on paths, methods, parameters, schemas, security, responses, and examples. A simple illustrative snippet:

~~~yaml
openapi: 3.1.0
info:
  title: Order API
  version: 1.0.0
paths:
  /orders/{orderId}:
    get:
      summary: Get an order
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: If-None-Match
          required: false
          schema:
            type: string
      responses:
        '200':
          description: Order representation
          content:
            application/json:
              schema:
                type: object
                required: [id, status]
                properties:
                  id:
                    type: string
                  status:
                    type: string
        '304':
          description: Unchanged relative to client ETag
        '404':
          description: Order not found
~~~

This is a structural guide fragment, not a full production specification. Real implementations must add security schemes, status codes for each case, schema validation, content types, error representations, caching, concurrency, and compatibility policies.

### 20.1. Contract Tests and Integration Tests

Testing is valuable when it verifies **semantics**, not merely that a controller returns HTTP 200.

Examples to verify:

1. GET causes no business side effects.
2. POST creating a new Order returns 201 and a Location that can be fetched with GET.
3. Two POSTs with the same idempotency key and same body do not create two Orders.
4. Same key with a different body is handled per published conflict rules.
5. PUT/PATCH with a stale If-Match returns 412 and new data is not overwritten.
6. Repeated DELETE produces no additional side effects.
7. 204 and 304 return no representation body.
8. Invalid JSON and unsupported media types return the agreed status codes.
9. 401/403/404 are distinguished and do not leak cross-tenant data.
10. Older consumers can still read required fields after a compatible change.
11. On downstream timeout, retries do not create duplicate business operations.
12. GET collection enforces pagination, filtering, and authorization as documented.

For service-to-service APIs, contract tests verify producer/consumer alignment and integration tests verify real flows across necessary components. An OpenAPI spec generated from code might miss a semantic shift where a status changes from "request submitted" to "transaction completed", so business examples and tests of critical states are essential.

## 21. Common Anti-Patterns

### 21.1. Using POST for Every Endpoint

~~~text
POST /getOrders
POST /deleteOrder
POST /updateOrderStatus
~~~

This loses the semantic benefits of GET, PUT, DELETE, caching, and standard retry behavior. Use appropriate methods/resources, or for commands with complex rules, model an explicit request resource.

### 21.2. GET Performing Mutations

~~~text
GET /orders/ORD-1001/cancel
GET /inventory/decrease?sku=SKU-100&quantity=2
~~~

Such endpoints are not safe. Use POST/DELETE/PATCH depending on business semantics, protected by idempotency and authorization.

### 21.3. Always Returning 200 with Errors Inside the Body

~~~json
{
  "success": false,
  "errorCode": "UNAUTHORIZED"
}
~~~

HTTP 200 sends a success signal to clients, gateways, and observability tools. Return **401/403** or the appropriate status alongside Problem Details.

### 21.4. Exposing Raw CRUD APIs Directly over the Database

Exposing a **paid = true** field and letting consumers PATCH it directly can bypass Payment verification. APIs must enforce business rules and prevent consumers from arbitrarily mutating fields representing critical facts.

### 21.5. Treating PUT Like PATCH Without Publishing a Contract

One client sends a few fields expecting partial updates on a PUT endpoint; another client sends the full payload and accidentally wipes out new fields. Separate semantics and formats clearly to preserve compatibility.

### 21.6. Modifying Resources Without Conditional Updates

Concurrent requests can overwrite one another. For resources prone to lost updates, use ETag/If-Match or an appropriate versioning mechanism enforced inside a transaction.

### 21.7. Unlimited Retries on Payment POSTs

Timeouts can happen **after money has been captured**. Retrying without an idempotency key can double-charge. Use attempt identifiers, idempotency, lookup states, and reconciliation.

### 21.8. Exposing Internal Entities Directly

Returning raw persistence objects couples the API to DB columns, leaks sensitive data, and turns schema migrations into breaking contract changes. Use representations designed specifically for consumers and business needs.

### 21.9. Caching Data with Wrong Permissions or Freshness

Customer/tenant-specific pricing returned with **Cache-Control: public** risks data leaks. Check authorization and freshness requirements before enabling caching.

### 21.10. Undocumented Resource Lifecycles

Creating a request with no tracking URI, completion state, or expiration mechanism leaves clients unable to distinguish "running", "failed", and "nonexistent". Include operation or request resources in the contract when processing takes time.

## 22. Process for Designing a New REST API

A step-by-step design process:

**Step 1 — Choose capability and owner.** Identify which bounded context owns the state and rules. The API must protect the context's source of truth.

**Step 2 — Identify resources.** List objects with identity, lifecycle, and externally observable value. Separate business resources from technical database tables.

**Step 3 — Describe states and invariants.** Document preconditions for each state transition, who is authorized, failure handling, and concurrency scenarios.

**Step 4 — Design URIs and methods.** Use consistent collection/item URIs; choose GET, POST, PUT, PATCH, DELETE according to intent and standard semantics.

**Step 5 — Define responses.** Choose 200/201/202/204 and appropriate Location headers; describe JSON bodies, headers, and no-body conditions.

**Step 6 — Define errors.** Specify 400/401/403/404/409/412/422/429/5xx where applicable, Problem Details payloads, and application error codes.

**Step 7 — Handle networking and concurrency.** Define timeouts, retries, idempotency keys, ETags, If-Match, concurrency controls, and operation resources for long-running flows.

**Step 8 — Design collections and caching.** Pagination, filtering, sorting, size limits, access control, and ETag/Cache-Control where safe.

**Step 9 — Specify and test the contract.** Provide OpenAPI specs, success/failure examples, and contract/integration tests grounded in business semantics.

**Step 10 — Manage versioning.** Define compatibility rules, deprecation windows, consumer inventory, and telemetry on legacy endpoints.

API design should involve both **domain experts and API consumers**. Contract clarity is more important than any single team's naming preference.

## 23. Practical Exercise

Suppose you need to design an API for an **Inventory Reservation Service** in an e-commerce system. The service is responsible for holding stock for a bounded time. Order Service is the consumer. A reservation has an ID, order code, list of SKUs/quantities, expiration time, and statuses **PENDING**, **RESERVED**, **REJECTED**, **EXPIRED**, or **RELEASED** depending on the verified model.

### Requirement A — Resources and URIs

Design endpoints to create a reservation, view a reservation, list reservations by orderId, and request releasing a reservation. Explain when DELETE makes sense and when a stateful **release request** resource is needed.

### Requirement B — HTTP Methods and Statuses

For each endpoint, choose the HTTP method, success status, and error statuses for validation failure, out of stock, unauthorized access, not found, and dependency failure. Explain why **409** differs from **412**, and why a timeout does not mean the reservation was not created.

### Requirement C — Idempotency and Concurrency

Describe how two reservation creation requests with the same business ID are handled; how overselling stock is prevented; how concurrent requests are prevented from breaking invariants; and what happens when the same idempotency key is sent with a different payload.

### Requirement D — Contract

Write a request/response JSON pair and a Problem Details payload for a rejected reservation. Include ETag or version if updates apply. Identify which fields belong to Inventory's source of truth and which are only references from Order.

### Requirement E — Operations

Propose timeouts, retry limits, how to look up a timed-out request, tracing, and three metrics showing the system behaves correctly. Add the case where a duplicate release request arrives after a reservation has already expired.

A solution is satisfactory when consumers can **predict HTTP behavior, understand business states, retry safely, and never need access to Inventory's internal database**.

## 24. Key Takeaways

- **URIs identify resources; HTTP methods express action intent.** Do not arbitrarily treat routes as RPC function names when resource semantics express the domain clearly.
- **GET/HEAD/OPTIONS are safe; GET, PUT, DELETE have idempotent semantics; POST/PATCH are not idempotent by default.** A business API can add idempotency keys to protect critical operations against retries.
- **HTTP statuses are part of the contract.** 201 for new resources, 202 for pending processing, 204 for success with no body, 409 for state conflicts, and 412 for failed preconditions.
- **ETag/If-Match** prevent lost updates; cache validators avoid transferring unchanged representations, though they do not replace business rules.
- **Problem Details** help clients distinguish structured errors, while trace/correlation IDs support cross-service troubleshooting.
- **Pagination, caching, versioning, and security** must be designed upfront to the required level; avoid letting them become unexpected runtime behaviors.
- In Microservices, **REST APIs must protect business and data ownership**: consuming services use published contracts and never directly mutate another service's internal state.
- A solid contract allows producer/consumer versions to coordinate safely over unreliable networks, especially for side-effecting operations like placing orders, reserving stock, and processing payments.
