# Preventing Sensitive Data in Logs, Traces, or Baggage

In a microservices system, every request can generate dozens of log lines, multiple tracing spans, and metadata propagated across services. This observability data is invaluable for debugging errors, analyzing latency, and resolving incidents. However, if an application records raw request bodies, authentication tokens, URL parameters, exception messages, or customer details into telemetry, sensitive data can spread to **far more places than the original business data**: collection agents, message queues, collectors, observability vendors, dashboards, exports, and even alert notifications.

The goal is to **observe system behavior and failure causes without recording sensitive content**. Secure design starts with agreeing on what telemetry is allowed, enforcing rules at the point of emission, and layering controls to limit blast radius if mistakes occur.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify sensitive data across logs, trace attributes, span events, exceptions, metrics, and W3C Baggage.
2. Distinguish necessary diagnostic information from business data that must stay out of observability systems.
3. Design structured logging using **allowlists**, avoiding dumping requests, responses, or arbitrary objects.
4. Explain why **redaction at the source** matters more than masking solely in dashboards or collectors.
5. Apply data minimization when naming spans, HTTP routes, metric labels, and propagated baggage.
6. Implement layered defenses across application code, SDKs/instrumentation, the OpenTelemetry Collector, and backends.
7. Write automated tests proving synthetic secrets never appear in telemetry on either success or error paths.
8. Respond properly when sensitive data is discovered in logs or traces.

## 2. Why Is Telemetry a Data Leak Surface?

Business data normally lives in databases protected by access control, encryption, and controlled retention. Telemetry behaves very differently:

- Many developers, SREs, support staff, and alerting tools need access to troubleshoot incidents.
- Collectors and exporters may ship telemetry to third-party platforms.
- Logs get replicated across pipelines, search indexes, archives, alerts, and query systems.
- Some logs or traces are retained longer than transient request data.
- Trace context and baggage can propagate downstream to services unknown to the original author.
- Data placed in **metric labels** creates high cardinality, inflating cost and system load.
- Masking a field in a UI does not mean the raw data was deleted from transport, storage, or backups.

Example payment request:

~~~http
POST /payments
Authorization: Bearer <test-token>
Content-Type: application/json

{
  "customerEmail": "demo@example.invalid",
  "cardNumber": "<synthetic-payment-data>",
  "amount": 120000
}
~~~

If middleware logs `headers={} body={}` or `request.toString()`, tokens and customer details enter logs. If a Java agent or instrumentation attaches the full request URL with query tokens to a span attribute, the leak still occurs even if application logging code is spotless. If a customer email is stuffed into baggage for "easy trace search," it gets forwarded to every downstream configured for propagation.

**Foundational rule:** logs and traces describe technical operations—they are not request archives or replicas of customer records.

## 3. Classifying Data Before Choosing Telemetry Fields

Not every ID is harmless, and not every field labeled "metadata" is safe. Evaluate each value by how easily it identifies someone, grants access, reveals behavior, combines with other data, and how widely it travels.

| Category | Examples | Handling Principle |
|---|---|---|
| **Secrets / credentials** | Passwords, API keys, access/refresh tokens, session cookies, private keys, connection strings with passwords, OTPs, recovery codes | **Never record** in logs, traces, baggage, or metrics; block at the source. |
| **Sensitive payment / financial data** | Full card numbers, security codes, bank account details, identifiable transaction details | Never log raw values; if needed for diagnosis, use normalized statuses and approved reference codes only. |
| **Personal information** | Names, emails, phones, addresses, precise location, birth dates, IPs if classified as personal | Omit raw values by default; use aggregates or controlled surrogate identifiers. |
| **Business content** | Chat text, documents, cart items, health records, webhook payloads, database records | Never dump payloads; collect only minimal approved attributes. |
| **Linkable identifiers** | Customer ID, tenant ID, order ID, device ID, message ID, correlation ID | Assess carefully because they can track individuals/orgs; restrict scope, access, and retention. |
| **Operational metadata** | Normalized route names, service names, operation names, HTTP statuses, enum error codes, durations, retry counts | Generally useful, yet still guard names/values against user data leaking in. |

A hashed identifier is **not automatically anonymized**. Emails and phone numbers come from relatively predictable spaces; unkeyed hashes can be reversed via dictionary attacks. Keyed HMACs or tokenization reduce unintended linkage, yet outputs must still be managed as linkable data—never expose HMAC keys in logs or public configs.

### Selecting Data by Operational Question

Instead of asking "what fields can we log?", ask:

- Want to know which API failed? Record the **HTTP route template**, status code, and standardized error code.
- Want to know which dependency slowed down? Record service/operation, duration, timeouts, retry count, and error class.
- Want to know if a request reached an outcome? Record an enum business state such as `PAYMENT_PENDING` or `PAYMENT_REJECTED`.
- Want to connect logs to traces? Use instrumentation-managed `trace_id`/`span_id`, plus an approved internal correlation ID.
- Want to investigate a specific order? Design access-controlled lookups in the business system rather than pushing every order field into the tracing backend.

## 4. Logs, Traces, Metrics, and Baggage Carry Different Risks

### 4.1. Logs

Logs are event records typically holding a message, timestamp, severity, service, and extra fields. The highest risk arises from indiscriminate string logging:

~~~java
log.info("Incoming request: {}", request);
log.error("Payment failed: {}", paymentPayload);
log.error("Unexpected failure", exception);
~~~

Line one relies on `toString()`, which can expose newly added DTO fields in future changes. Line two dumps the payload. Line three may expose secrets inside exception messages, nested causes, SQL strings, URLs, or attached details. Not every exception holds secrets, yet unguarded logging makes exposure unpredictable.

### 4.2. Traces

Traces carry span names, attributes, events, links, and exception details. Check these areas:

- `http.route` should be a named template like `/orders/{orderId}`, not an actual URL with IDs and query strings.
- `url.full` or equivalent URL attributes need inspection because query strings can hold tokens.
- `db.statement`, `db.query.text`, or parameterized SQL logged with literals can expose user data.
- `messaging.message.body` or developer-added event attributes can turn traces into message dumps.
- `exception.message` and stack traces can carry raw payloads or secrets, particularly from HTTP clients, drivers, or validators.

OpenTelemetry attribute names and semantic conventions evolve across versions and instrumentation libraries. Always inspect the **actual attributes emitted** by your stack rather than assuming every library captures an identical fixed list.

### 4.3. Metrics

Metrics are aggregated measurements, yet labels/tags can still leak data. Never put emails, user IDs, full URLs, access tokens, or message IDs in labels. Beyond privacy, per-request unique values create massive cardinality, spiking memory, storage bills, and query times.

Safe pattern:

~~~text
http.server.request.duration{
  service="order-service",
  route="/orders/{orderId}",
  status="500"
}
~~~

Risky pattern:

~~~text
http.server.request.duration{
  user_email="demo@example.invalid",
  raw_path="/orders/customer-12345",
  query="access_token=..."
}
~~~

### 4.4. Baggage

**W3C Baggage** carries key–value context across hops alongside trace context. It is a **propagation mechanism**, not a general-purpose data store or authentication channel.

~~~http
baggage: deployment.region=ap-southeast,flow.stage=checkout
~~~

Even seemingly harmless keys need scrutiny. Keys like `tenant.name`, `customer.tier`, or `experiment.group` can disclose customer relationships or business intelligence. Baggage may also be injected automatically onto outbound requests to external domains.

**Never put in baggage:** passwords, tokens, cookies, raw PII, order/cart contents, payment details, trade secrets, or unverified authorization claims. Never treat baggage as proof that a caller is authenticated.

## 5. Designing "Do Not Collect" at the Emission Point

Three common levels of handling:

1. **Omit:** best for data unnecessary for observability, such as `Authorization` headers.
2. **Normalize/aggregate:** replace granular values with categories or enums, such as `PAYMENT_DECLINED`, `NETWORK_TIMEOUT`, `VALIDATION_FAILED`.
3. **Controlled transformation:** masking, tokenization, or pseudonymization where linkage is genuinely required, backed by key management, retention, access control, and stability policies.

Priority order:

~~~text
Raw request/response data
        |
        v
Collection rules at application / instrumentation
        |
        +-- Unnecessary fields: drop completely
        |
        +-- Diagnostic fields: map to safe codes
        |
        +-- Justified identifiers: apply policy-approved tokens/IDs
        |
        v
Minimized telemetry
        |
        v
Collector secondary inspection/filtering
        |
        v
Backend with RBAC and retention
~~~

The strongest way to keep sensitive data out of telemetry is **never putting it into the record in the first place**. Once a secret enters a log record or span attribute, stripping it at the collector still leaves exposure in SDK buffers, local log files, network hops, debug output, or secondary exporters.

### Why Denylists Alone Fall Short

A denylist may drop `password` or `token`, yet sensitive data easily hides under new keys like `credential`, `authData`, `authorizationValue`, `input`, `payload`, or inside free-form strings. Adding a `recoveryCode` field to a DTO leaks immediately if middleware serializes entire objects.

**Allowlists** are stronger: accept only fields with explicit purpose, types, and length limits. Keep pattern-based redaction as a safety net, never as the sole defense.

## 6. Structured Logging with Allowlisted Fields

Rather than dumping entire objects, define explicit events and fields.

**Avoid:**

~~~java
log.info("Payment request: {}", paymentRequest);
log.warn("Provider call failed. headers={} body={}",
        providerHeaders, providerResponseBody);
~~~

**Prefer:**

~~~java
log.info(
    "payment_attempt_started route={} operation={} provider={} amount_band={}",
    "/payments",
    "authorize",
    "example-provider",
    "100k-500k"
);

log.warn(
    "payment_attempt_failed route={} provider={} reason={} retryable={}",
    "/payments",
    "example-provider",
    "UPSTREAM_TIMEOUT",
    true
);
~~~

The values above are enums, normalized routes, or approved bands—no emails, account numbers, card numbers, or tokens. Even `provider` and amount bands must be approved under your organization's business and observability policies.

Structured logging makes field inspection, querying, and alerting easier. Still, **structured logging is not automatically safe**: if a field's value is a raw request body or secret, JSON logs leak just as badly as plain text.

### 6.1. Defining Safe Error Codes

Error codes should be stable and bounded in cardinality:

~~~text
UPSTREAM_TIMEOUT
PAYMENT_PROVIDER_UNAVAILABLE
INVALID_REQUEST_FORMAT
DATABASE_CONCURRENCY_CONFLICT
BUSINESS_RULE_REJECTED
~~~

Avoid using full exception messages as `errorCode`, since messages can embed raw user input. Map exceptions to controlled error categories in error handlers rather than trusting `getMessage()`.

### 6.2. Guarding Against DTO Drift Over Time

DTOs gain sensitive fields as features evolve. Patterns like `log.debug("{}", dto)` silently pull new attributes into telemetry. With explicit field allowlists, DTO changes never alter logs unexpectedly. Any new telemetry field must go through classification and purpose review first.

## 7. Java Example: Emitting Log Events via an Allowlist

The SLF4J example below restricts both event names and logged fields. Using enums prevents error codes from turning into arbitrary exception strings:

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class PaymentTelemetry {
    private static final Logger LOG =
            LoggerFactory.getLogger(PaymentTelemetry.class);

    public enum Outcome {
        APPROVED,
        DECLINED,
        TIMED_OUT,
        FAILED
    }

    public enum FailureCategory {
        NONE,
        VALIDATION,
        UPSTREAM_TIMEOUT,
        UPSTREAM_UNAVAILABLE,
        INTERNAL_ERROR
    }

    private PaymentTelemetry() {
    }

    public static void completed(
            Outcome outcome,
            FailureCategory category,
            long elapsedMillis) {

        long safeDuration = Math.max(0L, elapsedMillis);

        LOG.info(
                "payment_completed outcome={} failure_category={} duration_ms={}",
                outcome.name(),
                category.name(),
                safeDuration
        );
    }
}
~~~

Usage:

~~~java
long started = System.nanoTime();

try {
    // Invoke payment business logic.
    PaymentTelemetry.completed(
            PaymentTelemetry.Outcome.APPROVED,
            PaymentTelemetry.FailureCategory.NONE,
            (System.nanoTime() - started) / 1_000_000L
    );
} catch (ProviderTimeoutException exception) {
    PaymentTelemetry.completed(
            PaymentTelemetry.Outcome.TIMED_OUT,
            PaymentTelemetry.FailureCategory.UPSTREAM_TIMEOUT,
            (System.nanoTime() - started) / 1_000_000L
    );
    throw exception;
}
~~~

`ProviderTimeoutException` is a hypothetical application exception illustrating **classification**, not a standard JDK class. In production, measure latency with a monotonic clock, emit appropriate events, and let configured instrumentation attach `trace_id`/`span_id`.

Key takeaways:

- Pass enums instead of arbitrary `String` messages.
- Never pass DTOs, raw exceptions, headers, or bodies into telemetry helpers.
- Never put account names, user IDs, or transaction details into log fields.
- When request-level correlation is needed, rely on `trace_id` from active context under proper storage/query policies.
- If a code path must log deeper exception diagnostics, restrict to reviewed exception types and attributes, verifying messages and stack traces before emission.

## 8. Never Log Raw Requests and Responses at the Gateway

Gateways are the easiest place to leak data because they see payloads across every API:

~~~text
HTTP Client
  |
  | Authorization, Cookie, X-API-Key,
  | URL/query, request body
  v
API Gateway ----> Access Log / Tracing / Error Log
  |
  v
Downstream Services
~~~

Treat all of the following as **unsafe by default**:

- Request/response bodies: JSON, XML, multipart, uploads, form data, GraphQL variables.
- Headers: `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization`, `X-API-Key`, and custom auth headers.
- Query parameters: `access_token`, `code`, `session`, `email`, `phone`, or unclassified business params.
- Raw paths containing dynamic data: `/users/demo@example.invalid`.
- URLs with embedded credentials, redirect URIs with queries, webhook callback URLs containing secrets.
- Error response bodies that echo back input or sensitive data.

**Fields safe to record** typically include HTTP method, route template, status code, duration, service/operation, and an approved correlation ID. If the web framework fails before matching a route template, log a fixed placeholder like `UNKNOWN_ROUTE` instead of falling back to the raw path.

~~~text
Recommended:
method=POST route=/orders/{orderId} status=422 duration_ms=24

Avoid:
method=POST url=/orders/customer-123?email=demo@example.invalid&token=...
~~~

Never assume an HTTP status code guarantees safety: stack traces on `400` errors can contain invalid inputs, while `200` responses leak private data if middleware dumps response bodies.

## 9. Trace Attributes, Events, and Span Names

Traces are often mistaken as "safer than logs" because they emphasize timing. In reality, spans frequently capture request URLs, SQL statements, message payloads, or exceptions.

### 9.1. Name Spans After Operations, Not User Data

Prefer:

~~~text
SERVER POST /orders/{orderId}
CLIENT GET /inventory/{sku}
INTERNAL validate-order
PRODUCER publish OrderCreated
CONSUMER process OrderCreated
~~~

Avoid:

~~~text
SERVER POST /orders/customer-12345
CLIENT GET https://service.internal/search?q=demo@example.invalid
INTERNAL validate-order-for-demo@example.invalid
~~~

Span names must remain bounded in variation so operations group cleanly and personal data never enters span names.

### 9.2. Use Bounded Attributes

OpenTelemetry Java API example:

~~~java
import io.opentelemetry.api.trace.Span;

Span span = Span.current();

span.setAttribute("app.order.validation.result", "REJECTED");
span.setAttribute("app.order.validation.reason", "INVALID_QUANTITY");
span.setAttribute("app.order.items_count", 3L);
~~~

The `app.order.*` keys are **illustrative application attributes**, not official semantic conventions. Never replace line two with:

~~~java
span.setAttribute("app.order.validation.reason", rawRequestBody);
~~~

Numeric attributes can use counts or buckets. Never attach user IDs, emails, card numbers, raw request messages, or raw URLs to spans merely for convenient searching.

### 9.3. Exceptions and Stack Traces

Instrumentation may record `exception.type`, `exception.message`, and `exception.stacktrace`. Full exception capture is not always safe because messages can hold SQL with literals, user input, or provider responses.

Recommended practices:

- Classify errors into `UPSTREAM_TIMEOUT`, `VALIDATION_ERROR`, `DB_LOCK_TIMEOUT`, etc. first.
- Record exception types/stacks only after assessing need and risk.
- Never turn exception messages into queryable dimensions or metric labels.
- Where detailed stack traces are required internally, isolate them to restricted channels with tight RBAC, short TTLs, and tested masking.
- Remember frameworks/libraries may auto-record exception events; inspect actual emitted spans after enabling instrumentation.

## 10. Controlling SQL, Database, and Message Payloads

### 10.1. Databases

SQL can leak sensitive values when queries are built via string concatenation or when loggers print bound parameters.

~~~text
Avoid:
SELECT * FROM customers WHERE email = 'demo@example.invalid'

Observe by operation instead:
db.system=postgresql
db.operation=SELECT
db.collection=customers
duration_ms=38
status=OK
~~~

Even with parameterized SQL, ORM or driver debug modes can log bound parameter values. Audit logging settings across Spring Data, Hibernate, JDBC drivers, and DB proxies. Never turn on global SQL parameter logging in production merely to debug one issue.

### 10.2. Message Brokers

Producers and consumers sometimes dump raw Kafka records, RabbitMQ messages, event bodies, or dead-letter payloads on parse errors. Separate:

- **Technical envelope:** topic, event type, delivery attempt, byte size, processing status.
- **Business payload:** names, addresses, order contents, payment data, documents.
- **Trace context headers:** metadata for stitching traces, plus any baggage requiring filtering.

Safe logging:

~~~text
event_type=OrderCreated topic=orders status=PROCESSED
attempt=2 duration_ms=81 payload_size_bucket=1KB_10KB
~~~

Risky logging:

~~~text
Failed to consume record: body=<entire-customer-payload>
headers=<all-headers-and-secrets>
~~~

A dead-letter queue may legitimately preserve the original payload for business recovery under dedicated controls; that **does not grant permission** to print that payload into logs or traces. Enforce separate access controls, retention, and auditing on queues.

## 11. Baggage: Choosing Contents and Propagation Boundaries

Baggage carries metadata across processes and sometimes across organizations. Libraries can automatically copy baggage into outgoing HTTP or message headers. A sensitive value injected into baggage at the Gateway can propagate down the entire chain:

~~~text
Gateway
  baggage: customer.email=demo@example.invalid
       |
       +--> Order Service
       |       +--> Inventory Service
       |       +--> Pricing Service
       |
       +--> Analytics Service
       |       +--> Vendor API
       |
       +--> Event Producer
               +--> Message Broker
                       +--> Consumer
~~~

Therefore baggage needs its **own strict allowlist**, often tighter than internal logs. Only propagate metadata genuinely needed downstream. Rollout cohorts or deployment regions may be useful, yet still evaluate commercial sensitivity.

### 11.1. Example Baggage Key Classification

| Hypothetical Key | Assessment | Alternative |
|---|---|---|
| `auth.token` | Prohibited | Pass auth via dedicated auth mechanisms; never use baggage. |
| `user.email` | Prohibited | Never propagate personal data for tracing purposes. |
| `payment.card` | Prohibited | Never put payment details in telemetry. |
| `customer.id` | Omit by default | If business linkage is required, use protected, access-controlled business context. |
| `deployment.region` | Allowed if needed | Use only non-sensitive technical region codes when necessary. |
| `flow.stage` | Allowed if needed | Bounded enum such as `checkout`/`fulfillment`, after confirming need. |

Baggage does not automatically become span attributes in every library, yet SDKs, processors, custom instrumentation, or log enrichers can copy it into traces or logs. Hence, **never put secrets into baggage even if they do not currently appear in your backend**.

### 11.2. What Must the Sender Filter?

- Inspect configured propagators: W3C Trace Context, W3C Baggage, or custom formats.
- Define which domains and transports are allowed to receive baggage.
- Strip unapproved keys, including baggage sent by external clients.
- Enforce item count and byte size caps to prevent abuse and header-limit errors.
- Ensure neither keys nor values carry secrets or user data; do not check only key names, as values can be abused too.

### 11.3. What Must the Receiver Do?

Receivers must never trust baggage as verified authentication or tenant identity. Application logic needing tenant or authorization checks must read from verified security context, never from caller-modifiable propagated keys.

Trace context (`traceparent`, `tracestate`) is also sender-supplied metadata; never use trace IDs for authentication. At external trust boundaries, filter incoming context or start fresh traces per policy while maintaining internal links if needed.

## 12. Redaction, Masking, Tokenization, and Pseudonymization

These techniques solve different problems; never swap them carelessly.

| Technique | Meaning | Residual Risk |
|---|---|---|
| **Omission** | Do not record the field. | Best option whenever the value is unnecessary. |
| **Redaction** | Replace value with a constant, e.g. `[REDACTED]`. | Can still reveal field presence or name; must cover all emitters. |
| **Masking** | Conceal part of the value, leaving only approved characters. | Retained characters may still identify; needs clear justification and policy. |
| **Tokenization** | Substitute a token backed by a protected mapping table. | Tokens link events together; the mapping table is a sensitive asset. |
| **HMAC / pseudonymization** | Keyed transformation enabling controlled correlation. | Remains linkable/personal data; requires key management, rotation, and TTLs. |
| **Aggregation** | Bucket values into ranges/categories. | Generally lowers risk, though tiny/rare groups can still identify. |

For instance, instead of logging exact amounts or emails, log `amount_band=LOW` and `customer_type=KNOWN` if those buckets are approved. Never use an unkeyed hash of an email as a "safe `user_id`"; common email addresses are trivial to brute-force and hash.

### 12.1. Pattern-Based Redaction as Defense-in-Depth

Regex patterns can catch Bearer tokens, API-key shapes, or fixed-format numbers; however:

- Secrets may appear JSON-escaped, URL-encoded, base64-encoded, or split across fields.
- Sensitive text lacks fixed patterns (chat messages, street addresses, personal names).
- Overbroad regexes corrupt diagnostic data; narrow ones miss leaks.
- Scrubbing after an event enters memory buffers does not eliminate every exposure window.

Block sensitive data at the logging/tracing API boundary first, and use pattern redaction at collectors/backends as a safety net for surprises.

## 13. Layered Defense Design

A typical observability pipeline:

~~~text
Application code
  |   1. Allowlist fields; safe error categories
  v
Logging framework / OTel SDK / auto instrumentation
  |   2. Filters, attribute limits, sanitizing interceptors
  v
Local agent / log forwarder / OTel Collector
  |   3. Redaction, processors, routing, drop fields
  v
Transport
  |   4. TLS, identity, network policies
  v
Telemetry backend
  |   5. RBAC, retention, audit, encryption, export policy
  v
Dashboard / Alert / Incident tooling
      6. Permissioned access, safe templates and notifications
~~~

**Layer 1: Application.** Explicitly decide which fields are emitted. Application code holds the richest business context for classification.

**Layer 2: SDK / instrumentation.** Disable or limit capture of request/response details, headers, bodies, SQL binds, exception messages, and query strings per library capabilities. Re-verify whenever enabling a new agent or plugin.

**Layer 3: Collector.** Configure processors to drop sensitive attribute names, scrub patterns, cap lengths, and drop uncleaned records. Ensure processors run **before exporting to any relevant exporter**.

**Layer 4: Transport.** Encrypt traffic in transit and restrict exporter destinations. Even minimized telemetry carries internal metadata; never ship it to unapproved endpoints.

**Layer 5: Backend.** Enforce role-based access control, reasonable retention, export/share restrictions, and access auditing. Dashboard UI masking does not fix raw data sitting in storage.

**Layer 6: Downstream integrations.** Alerts, chat notifications, incident tickets, and screenshots spread telemetry further. Notification templates should include status, service, route, and trace links rather than embedding raw event bodies.

### Limits of Collector-Side Redaction

Collectors only process telemetry routed through them. If application code already wrote a secret to a local log file or a separate exporter, stripping the field in one collector pipeline does not erase copies elsewhere. Also verify processor ordering: a filter placed after an exporter acts too late, and multiple pipelines can drift in configuration. Always verify live config with synthetic test data.

## 14. Framework and Auto-Instrumentation Settings Must Be Audited

A Spring Boot application may combine SLF4J/Logback, Micrometer Tracing, the OpenTelemetry Java agent, and HTTP/DB/client instrumentation. Each captures its own set of fields.

Common checkpoints to audit:

- HTTP access logs at web servers, ingress controllers, Gateways, or reverse proxies.
- Logging filters iterating `request.getHeaderNames()`, request bodies, or response bodies.
- Feign/RestClient/WebClient/OkHttp interceptors running in verbose/debug mode.
- gRPC interceptors calling `toString()` on protobuf requests/responses.
- Hibernate SQL logging, JDBC proxies, bound parameter logs, and driver diagnostics.
- Kafka/RabbitMQ producer-consumer interceptors, serialization error handlers, and DLQ handlers.
- Exception handlers, validation libraries, and request-binding error messages.
- OpenTelemetry semantic attributes, span events, exception recording, and resource attributes.
- Logback encoders, JSON layouts, MDC enrichment, and custom appenders.
- Collector processors, exporters, and backend ingestion pipelines.

**Never enable "log everything" in production** to hunt down a bug; that creates massive uncontrolled exposure. When targeted debugging is required, keep scope narrow, scrub sensitive values, enforce short TTLs and strict viewing permissions, and verify reversion afterward.

Configuration property names and flags change across Spring Boot, Micrometer, and OpenTelemetry versions. Never copy an option from docs for a different version and assume filtering works. Inspect actual output at the collector/backend using synthetic requests.

## 15. Separating Debug Data from Business Records

Investigating payment bugs sometimes requires inspecting transaction details for reconciliation. That need **does not justify dumping payloads into logs**.

Separate two system classes:

- **Controlled business stores:** retain transaction, compliance, or customer-support data per policy with ACLs, encryption, versioning, auditing, and deletion lifecycles.
- **Observability systems:** collect error codes, statuses, timings, service dependencies, and approved reference IDs—never arbitrary copies of business objects.

For example, when a payment provider fails, log `provider=example, category=UPSTREAM_TIMEOUT, attempt=2`. When support genuinely needs transaction specifics, authorized tools query the business store directly rather than hunting for tokens or account numbers in logs.

Even an approved business ID in telemetry can carry sensitivity. Consider tokenization, access classification, and retention. Never assume a random UUID or number is automatically safe: it might act as a direct resource capability token or enable long-term cross-correlation.

## 16. Exceptions: Diagnostic Without Exposing Input

Calling `log.error("failed", ex)` can help, yet is not unconditionally safe. HTTP client exceptions may embed full URLs; validation exceptions may include rejected input values; database exceptions may include SQL with literals.

Design a centralized classifier:

~~~text
Throwable / framework exception
              |
              v
Classify by type + permitted context
              |
              +--> error_category = INVALID_REQUEST
              +--> http_status = 400
              +--> route = /orders/{orderId}
              +--> trace_id = from tracing context if present
              |
              v
Compact log event useful for alerting
~~~

Principles:

1. Rely on exception types and explicit error codes rather than logging `exception.getMessage()` as the category.
2. Never echo sensitive input in HTTP error responses that later get logged.
3. Never place raw validation rejected values into logs or span events.
4. Where internal stack traces are required, apply filtering/masking and restricted-access channels; never attach stack traces to baggage or metric tags.
5. Ensure error handlers inside retries, circuit breakers, async callbacks, and message consumers follow the same rules.
6. Monitor failures using counts, rates, services, routes, dependencies, and trace links—usually sufficient to pinpoint the failing boundary before needing business records.

### "Safe" Error Logs Can Still Leak Indirectly

For instance, logging `reason=USER_NOT_FOUND` on a public endpoint creates an account-enumeration signal. Exposure risks differ between HTTP responses and internal telemetry, yet both require review. Never put email/phone values into error categories or group labels; keep categories at the level needed for operations.

## 17. MDC and Correlation Context: Preventing Accidental Propagation

In Java, SLF4J MDC commonly injects `trace_id` or `request_id` into every log line. Putting `userEmail`, `tenantName`, or `authorization` into MDC spreads that value across **every** log emitted during the request, including logs from third-party libraries outside your control.

~~~java
// Risk: storing PII in shared logging context.
MDC.put("customerEmail", customer.getEmail());

// Safer when policy approves a correlation identifier:
MDC.put("requestId", safeCorrelationId);
~~~

A `safeCorrelationId` must be generated/validated per policy; never blindly trust caller-supplied IDs and never use bearer tokens as request IDs.

Always close scopes and clear values when the request ends:

~~~java
try {
    // Handle request and log via allowlist.
} finally {
    MDC.remove("requestId");
}
~~~

If the framework already populates `trace_id` in MDC, do not overwrite it manually. Across thread pools or reactive pipelines, MDC propagation can diverge from OpenTelemetry Context; manage lifecycles cleanly so data never leaks across concurrent requests or lingers on pooled threads.

## 18. HTTP, RPC, and Message Propagation: Filtering Before Leaving Trust Boundaries

As a request crosses services:

~~~text
Internet Client
      |
      v
Public Gateway
      |  validate and filter inbound headers/baggage
      v
Order Service ------> Inventory gRPC
      |
      +-------------> Message Broker ------> Worker
      |
      +-------------> External Payment Provider
                                |
                                v
                       Do not forward unnecessary
                       internal metadata
~~~

**Trust boundaries** include:

- Between the Internet and the Gateway.
- Between service groups with different data access scopes.
- From internal services to external partners.
- From production environments to test systems.
- Across tenants in a multi-tenant platform.

At each boundary, decide explicitly:

1. Which trace contexts are accepted or forwarded?
2. Which baggage keys are kept, stripped, or replaced?
3. Should a fresh trace start here with an internal link?
4. Are propagators/HTTP clients injecting unexpected headers?
5. Do interceptors log outbound request headers or bodies?
6. Are traces exported to vendors under proper contracts and access controls?

Never put authentication claims into W3C Baggage to "save a call to the auth service." Authentication data must travel via dedicated security mechanisms with proper signature, session, and permission verification.

## 19. Designing Low-Cardinality Metric Labels

Certain fields are both sensitive and create huge numbers of time series:

~~~text
Avoid:
http_requests_total{user_email="...",session_id="...",path="/users/12345"}

Prefer:
http_requests_total{route="/users/{id}",status_class="4xx",method="GET"}
~~~

Grouping labels must come from controlled value sets:

| Field | Suggested Safe Form |
|---|---|
| HTTP route | Route template, e.g. `/customers/{id}` |
| Status | `2xx`/`4xx`/`5xx` or numeric status where appropriate |
| Error category | Bounded enum |
| Retry | Count or bucket |
| Latency | Histogram with appropriate buckets |
| Dependency | Cataloged service/operation |
| Queue | Approved topic/consumer group without raw tenant/user names |
| Region | Infrastructure region code containing no personal data |

Metrics are not for **per-request lookup**. Use trace IDs in approved logs/tracing systems via proper queries; never turn individual requests into separate time series.

## 20. Logging in Test vs. Production Environments

Exposure risks in development and test environments can exceed production because logs get pasted into tickets, screenshots, or CI logs.

**In unit tests:** use obvious fake secrets or synthetic PII—for example, `TEST-SECRET-DO-NOT-USE-123` and emails under `.invalid`. Never use production tokens or real customer data as fixtures.

**In integration tests:** verify HTTP error handling, validation, database errors, message consumer failures, timeouts, and retries with real logging/tracing instrumentation enabled. Capture logs in memory or via a test collector.

**In CI:** lock down test logs and build artifacts, and never print environment variables, secret values, or CLI arguments containing passwords.

**In staging:** data copied from production must pass through de-identification; "everyone has staging access anyway" is no excuse for personal data in telemetry.

**In production:** temporary debug access requires time limits and narrow scope. When disabling debug mode, verify runtime configs reverted to baseline.

## 21. Automated Testing: Proving Telemetry Never Contains Synthetic Secrets

A strong test catches leaks in both logs and traces. Using synthetic secrets absent from normal config:

~~~text
TEST-SECRET-DO-NOT-USE-123
demo@example.invalid
SYNTHETIC-CARD-NUMBER
~~~

Exercise all paths:

1. Successful request carrying a fake `Authorization` header and payload containing a synthetic email.
2. Validation error where the rejected value contains a synthetic secret.
3. HTTP client timeout or 500 returning an error body containing a synthetic secret.
4. Failing database query where the driver constructs an exception with SQL/parameters.
5. Message consumer failing deserialization on a synthetic payload.
6. Request crossing threads and emitting downstream spans and logs.
7. Outbound call to an external domain when the inbound request carried disallowed baggage.

Then assert:

- Appenders/captured log events contain no synthetic secrets, including formatted messages and `Throwable` proxies.
- Span attributes, events, and resource attributes contain no synthetic secrets—do not check only span names.
- Raw metadata/headers injected downstream by the app or auto-instrumentation contain no banned baggage keys/values.
- Collector output before the backend contains no synthetic secrets across any export pipeline.
- Metric attribute sets contain no emails, user IDs, or high-cardinality input values.
- Alert templates and error responses do not echo secrets into operational notifications.

### 21.1. Java Unit Test Example for Log Allowlists

Illustrative unit test concept using a test appender capturing formatted log lines:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.util.List;
import org.junit.jupiter.api.Test;

class PaymentTelemetryTest {

    @Test
    void secretIsNotPartOfSafeTelemetryEvent() {
        String syntheticSecret = "TEST-SECRET-DO-NOT-USE-123";

        // Arrange: build test request/DTO containing syntheticSecret.
        // Act: run handler that emits allowlisted telemetry events.
        // List<String> lines = captureFormattedLogLines();

        List<String> lines = List.of(
                "payment_completed outcome=FAILED " +
                "failure_category=UPSTREAM_TIMEOUT duration_ms=24"
        );

        assertFalse(
                lines.stream().anyMatch(line ->
                        line.contains(syntheticSecret))
        );
    }
}
~~~

`List.of(...)` above is an illustrative placeholder; a real integration test must **capture actual logs emitted by the handler** and inspect `Throwable`s, attributes, tracing exporters, and outbound propagation. Asserting against a hardcoded safe string does not prove the real app never leaks.

### 21.2. Schema Allowlist Tests Are Stronger Than Secret-Specific Checks

Do not check only one token regex. Enforce the schema of emitted logs and traces:

~~~text
Allowed keys:
service, operation, route, status, error_category,
dependency, duration_ms, retry_count, trace_id, span_id
~~~

If an event emits an unexpected key such as `requestBody`, `email`, `headers`, `auth`, `dbParameters`, or any unregistered key, the test should fail. Then also scan field values to catch secrets hidden inside seemingly safe fields.

## 22. Observing Filtering Without Logging Filtered Data

The redaction layer itself needs observability, yet never emit a "redaction log" containing raw scrubbed values.

Emit metrics instead:

~~~text
telemetry_redaction_total{rule="authorization_header",service="gateway"}
telemetry_dropped_attributes_total{reason="not_allowlisted"}
telemetry_rejected_events_total{reason="oversized_payload"}
~~~

`rule` and `reason` must be approved enums/identifiers—never arbitrary keys containing secrets. Never log:

~~~text
Redacted this secret: Bearer <original-token>
Rejected baggage value: customerEmail=demo@example.invalid
~~~

Filters may count occurrences, rule categories, services, and severity; debug banned-data edge cases in synthetic test environments, not through production telemetry.

## 23. Access Control, Retention, and Data Exports

Even minimized telemetry reveals architecture, service behavior, user flows, and incident history.

Controls to consider:

- **RBAC / least privilege:** developers see only required environments and services; elevated data access requires approval.
- **Environment isolation:** production telemetry must never flow automatically into broadly accessible test workspaces.
- **Retention:** define lifetimes for logs, traces, metrics, and archives; never retain indefinitely "just in case."
- **Encryption:** TLS in transit and encryption at rest per internal standards; protect exporter API keys/tokens.
- **Auditing:** track who queries, exports, or shares sensitive telemetry.
- **Dashboards and alerts:** enforce viewing permissions and avoid embedding raw logs in unguarded emails/chat/webhooks.
- **Third-party vendors:** review access controls, storage regions, data transfers, and deletion workflows before onboarding.
- **Backups and snapshots:** deletion workflows for exposed data may need to cover archives, replicas, and exports.

Never treat UI-masked dashboards as proof that storage is clean. Verify actual ingestion and export pipelines.

## 24. Responding When Secrets or PII Reach Telemetry

A telemetry leak is a data incident—not just a one-line log patch.

1. **Stop ongoing emission:** disable the code/config emitting raw data, roll back the leaky instrumentation, or deploy an emergency filter where appropriate.
2. **Scope the exposure:** identify data type, service, time window, environment, collectors, backends, export pipelines, alerts/chat/tickets, and log archives.
3. **Protect or rotate credentials:** if tokens, keys, or passwords were logged, work with system owners to revoke/rotate them immediately; masking stored logs does not invalidate leaked credentials.
4. **Tighten access:** restrict viewing permissions temporarily during investigation.
5. **Purge data per policy:** evaluate deletion/expiration across search indexes, object storage, replicas, backups, exports, and vendors; never assume deleting in the UI purges all copies.
6. **Document and notify per policy:** engage security, privacy, and compliance teams and fulfill notification obligations where applicable.
7. **Prevent recurrence:** add synthetic-secret tests, schema allowlists, pipeline reviews, and guardrails for new instrumentation.
8. **Re-verify with live output:** confirm zero secrets appear in logs, traces, baggage, or alerts across equivalent error paths.

Never paste exposed secrets into issues, chats, or incident reports as examples. Reference field names, data classes, and synthetic placeholders, using secured channels if investigation requires specifics.

## 25. Practical Rollout Process for a Microservice

**Step 1 — Inventory telemetry sources.** Cover application loggers, access logs, metrics, tracing agents, RPC interceptors, DB debug logs, broker consumers, collectors, and vendor exporters.

**Step 2 — Classify data.** Catalog secret/PII types, business fields, and linkable keys; assign owners and policies.

**Step 3 — Define allowlist schemas.** Specify event names, keys, value types, enums/buckets, max lengths, and diagnostic justifications. Reject raw object dumps as default fields.

**Step 4 — Enforce at the source.** Update middleware, error handlers, span enrichers, log encoders, and baggage propagators to emit only permitted fields.

**Step 5 — Add pipeline defenses.** Filter attributes/headers, configure collector processors, enforce payload caps, export controls, and retention.

**Step 6 — Test end-to-end.** Send requests with synthetic secrets through HTTP → RPC → broker → worker, including timeouts and exceptions. Capture logs, spans, metadata, and collector outputs.

**Step 7 — Audit viewing access.** Review users, dashboards, alert channels, and third parties; close unnecessarily broad sharing.

**Step 8 — Monitor changes.** Re-run leak tests whenever upgrading instrumentation, adding dependencies, or enabling debug configs. Require review for new telemetry fields.

### Pre-Launch Checklist for New Observability Features

- [ ] Every recorded field has a concrete diagnostic purpose.
- [ ] No tokens, credentials, cookies, request/response bodies, or raw PII are logged.
- [ ] Log and trace fields follow allowlists and normalized values.
- [ ] HTTP routes use templates; raw URLs/queries and SQL binds are not captured verbatim.
- [ ] Exception messages and stack traces are risk-controlled.
- [ ] Baggage keys are filtered at inbound and outbound trust boundaries.
- [ ] Metric labels have bounded cardinality and contain no user data.
- [ ] Collectors and exporters leave no unredacted bypass paths.
- [ ] Synthetic-secret tests cover success, error, async, and retry paths.
- [ ] Backends enforce RBAC, retention, auditing, and leak-response procedures.

This checklist supports team-level adoption and does not replace organizational security policies or compliance requirements.

## 26. Case Study Exercise

An ordering system operates as follows:

~~~text
Mobile Client
   |
   | POST /orders?email=demo@example.invalid
   | Authorization: Bearer TEST-SECRET-DO-NOT-USE-123
   v
API Gateway
   |
   | HTTP
   v
Order Service
   |-- gRPC --> Inventory Service
   |-- Kafka: OrderCreated --> Notification Worker
   |-- HTTP --> Payment Provider
   v
Order Database
~~~

You discover:

1. Gateway access logs record full `request_uri`.
2. Order Service executes `log.info("payload={}", request)`.
3. A gRPC interceptor logs the entire protobuf request on errors.
4. A Kafka consumer logs the raw message body when deserialization fails.
5. Java instrumentation attaches `url.full` for Payment Provider, including a query token.
6. A developer added `customer.email` to baggage to speed up trace filtering.
7. The metric `orders_failed_total` uses a `customer_id` label.

### Questions

1. Which items must be fixed at the source? Would adding a single redaction rule in the collector suffice?
2. At the Gateway, which route and fields should be stored so failing endpoints remain identifiable?
3. For gRPC and Kafka, how do you retain useful parse-error diagnostics without logging request/message bodies?
4. Should email propagate in baggage to Payment Provider? If not, how should events be correlated safely?
5. In metrics, what labels should replace `customer_id` while keeping error analysis useful?
6. If a Bearer token already reached production logs, what actions are required beyond removing the log line from code?

### Analysis Guidance

- All seven items require source or instrumentation fixes because collectors are only a secondary control; raw secrets may already hit local files, SDK buffers, or other exporters.
- Gateway logs should record `http.method`, route template such as `/orders`, response status, duration, error category, service, and an approved trace/correlation ID.
- gRPC should log method, enum error code, duration, and payload size bucket if permitted; Kafka should log topic, event type, deserialization-error category, attempt count, and message size bucket—never raw protobufs or bodies.
- Never propagate email in baggage. For transaction lookups, use policy-protected job/order references or access-controlled support tools; tracing continues propagating standard trace context without personal data.
- Metrics should use bounded dimensions such as route, status class, dependency, error category, or message type.
- For an exposed Bearer token, stop emission, scope access/exports, revoke/rotate the credential, purge stored copies per policy, and add regression tests.

## 27. Key Takeaways

Well-designed logs and traces do not need tokens, emails, or request bodies to reveal **which service failed, which dependency it called, how long it took, and why**. Build telemetry on allowlists, emit normalized statuses, and audit every automatic capture point—especially HTTP URLs/queries, exceptions, database binds, message bodies, and propagated baggage.

Preventing sensitive data **before it becomes telemetry** is the strongest control. Collector redaction, RBAC, retention, encryption, and end-to-end testing provide defense in depth. Whenever expanding tracing or logging, verify both success and failure paths so observability never compromises privacy or data security.
