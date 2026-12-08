# Backend for Frontend for Diverse Experience Groups

> **Topic:** Software Design Architecture System Architecture Microservices  
> **Knowledge Branch:** API Gateway  
> **Focus:** Designing a Backend for Frontend (BFF) to serve distinct journeys and data needs across web, mobile apps, admin portals, partners, and UI groups; understanding boundaries among BFF, API Gateway, and business services; controlling security, performance, ownership, and operational costs.

## 1. Problem: A Single General-Purpose API May Not Be Optimal for Every Experience

Suppose an e-commerce platform has services for **Catalog**, **Pricing**, **Inventory**, **Cart**, **Ordering**, **Payments**, and **Notifications**. The platform serves:

- **Customer web app:** needs rich product pages, extensive filters, reviews, and recommendations.
- **Mobile app:** needs small payloads, fewer round trips, resilience to flaky connections, and progressive data display.
- **Admin portal:** needs data tables, bulk actions, administrative permissions, histories, and reports.
- **Partner UI:** needs stable contracts, restricted access, and data formats suited to integration channels.
- **Customer support console:** needs order search, payment status inspection, and audited support actions.

If every client calls each microservice directly, one screen can generate dozens of requests, duplicate data-aggregation logic, couple tightly to too many internal APIs, and slow down UX evolution. Conversely, cramming all requirements into **one giant general-purpose backend API** forces teams to negotiate a single contract bloated with optional flags, device-specific branches, and conflicting release cadences.

**Backend for Frontend (BFF)** is an architectural pattern that places a dedicated backend layer serving **one frontend experience or a group of experiences with similar needs**. The BFF tailors APIs, data shapes, call coordination, and application needs for its assigned frontend; underlying domain services continue to own business rules and authoritative data sources.

The goal of a BFF is not to add a microservice per screen. The goal is to create an **optimal boundary for user experience and autonomy of change** without mixing core business logic into the UI.

### Learning Outcomes

After studying this lesson, you can:

1. Explain what a BFF is, why it exists, and how it differs from an API Gateway, GraphQL gateway, domain service, or general-purpose aggregator.
2. Determine when to use separate BFFs for web/mobile/admin/partners, when a shared BFF suffices, and when no BFF is needed.
3. Design endpoints tailored to frontend journeys, aggregate data from multiple services, and control latency, partial failures, caching, and pagination.
4. Allocate ownership among UI teams, BFF teams, platform API Gateways, and domain teams.
5. Protect authentication, authorization, tenant isolation, token handling, sensitive data, and abuse resistance.
6. Manage API contracts, contract tests, versioning, rollouts, telemetry, and operations across multiple BFFs.
7. Incrementally migrate a frontend calling many backends to a BFF safely, avoiding creating a new distributed monolith.

## 2. Where Does a BFF Sit in the Architecture?

A reference design:

~~~text
                           Internet / Internal Network
                                      |
                               [Edge Gateway]
                         TLS, WAF, routing, rate limit
                                      |
                 +--------------------+-------------------+
                 |                    |                   |
                 v                    v                   v
             [Web BFF]          [Mobile BFF]         [Admin BFF]
                 |                    |                   |
                 +--------------------+-------------------+
                                      |
                         +------------+-------------+
                         |            |             |
                         v            v             v
                   [Catalog]       [Pricing]     [Ordering]
                         |            |             |
                         v            v             v
                   Domain data    Domain data    Domain data
~~~

In the diagram, the BFF is the **experience-oriented API layer**, while underlying services form the **business-capability ownership layer**.

A request might flow as follows:

1. A user opens a product page on the web.
2. The browser calls **Web BFF** with `productId` and session context.
3. Web BFF calls Catalog for title/images/description, Pricing for display price, and Inventory for availability.
4. The BFF transforms, aggregates, and filters data by permissions per the web page's contract.
5. The BFF returns an optimized response for frontend rendering.

Mobile BFF may fetch the same domain data yet return fewer fields, group information differently, and apply a different caching policy. Admin BFF returns operational fields, audit data, or per-warehouse stock under stricter permissions.

**Important point:** Never let a BFF become the source of truth for products, prices, inventory, or orders. The BFF handles presentation shaping and request coordination; domain services determine data meaning and correctness.

## 3. Distinguishing BFF, API Gateway, Aggregator, and Domain Service

These components sometimes all perform HTTP routing, yet their design goals differ.

| Component | Primary Responsibility | Example |
| --- | --- | --- |
| **Edge/API Gateway** | Shared entry point, TLS, routing, rate limiting, edge defense, partial auth | Routing `/mobile/*` to Mobile BFF |
| **BFF** | API tied to one frontend group's journeys; composes, transforms, and shapes UI data | `GET /mobile/home` aggregating products, prices, banners |
| **General API Aggregator** | Combines multiple APIs for many consumers under a relatively general contract | API building a catalog view for multiple systems |
| **Domain service** | Owns business rules, models, invariants, and data | Pricing determines valid price quotes |
| **GraphQL layer** | Query mechanism/schema allowing clients to pick fields and relations | GraphQL API for web or mobile |
| **Orchestrator/Workflow** | Owns long-running business processes, state, and compensation | Order saga coordinating stock reservation–payment–shipping |

A BFF can be implemented with REST, GraphQL, or other protocols. **GraphQL is not automatically a BFF**, since one schema can serve many client groups; and a BFF does not require GraphQL.

An API Gateway may perform light transformations or advanced routing, but it should not hold screen-by-screen display decisions. Conversely, a BFF should not re-implement a WAF, tenant-wide rate limiting, certificate management, or network policies if the platform already provides them.

### 3.1. Boundaries by "Experience," Not Frontend Technology

Names like "Web BFF" and "Mobile BFF" are handy illustrations, but a system does not necessarily need one BFF per platform:

- Web and tablet sharing the same journeys, contract, and release cadence can share **one BFF**.
- Two web apps for two distinct business products may need **two BFFs**.
- iOS and Android apps can share a Mobile BFF if their needs are sufficiently similar.
- Admin portals with distinct permissions and workflows are strong candidates for a separate boundary.
- Partners integrating via stable APIs may need a dedicated **Partner API**, which need not be called a BFF if it is not tied to a specific frontend experience.

The useful design unit is **a group of journeys with shared change velocity, ownership, and data contracts**.

## 4. Why Is a Single Backend for All Frontends Often Hard to Evolve?

### 4.1. "One Size Fits All" Produces Unsuitable Payloads

For example, web needs:

~~~json
{
  "productId": "p-101",
  "title": "Jacket",
  "description": "...",
  "gallery": ["..."],
  "relatedProducts": ["..."],
  "reviews": ["..."],
  "price": "...",
  "inventory": "..."
}
~~~

Mobile on weak networks may only need a thumbnail, short name, price, in-stock flag, and CTA. Admin needs SKUs, price-change history, per-warehouse stock, last editor, and moderation flags. If one endpoint tries to return everything gated by dozens of query flags, the contract becomes hard to understand and risks exposing fields beyond a caller's permissions.

### 4.2. Differences in Journeys

Web may open a detail page; mobile may preload a short list; admin needs tables with rich sorting/filtering. The same domain data requires different **shapes**, detail levels, and pagination styles.

### 4.3. Differences in Release Cadence

Web apps are typically updated immediately; old mobile app versions can remain in circulation for weeks or months. A dedicated BFF lets teams manage compatibility and change policies appropriately without forcing every client onto the same release schedule.

### 4.4. Differences in Ownership

If the Mobile team must wait for a shared API team to tweak a small display field, lead times stretch. A Mobile BFF owned by the Mobile group lets them evolve journey-tailored APIs faster while still respecting domain contracts and organizational security standards.

### 4.5. Differences in Resource Limits and Latency

Mobile optimizes round trips and payload sizes; admin prioritizes data completeness and heavy queries. Mixing both request profiles into one unisolated layer can let slow admin reports degrade customer UI latency.

## 5. When to Use a BFF and When Not To

### Signals to Consider One

- A single screen calls many internal APIs directly, duplicating data-merging logic across clients.
- Web/mobile/admin require substantially different representations.
- Frontends need screen-specific aggregated views that domain services should not own.
- Mobile clients suffer noticeably from network round trips or bloated payloads.
- UI teams need to deploy/evolve contracts at their own cadence.
- Information from multiple sources must be composed with partial failure states.
- Microservices topology must be hidden from frontends, and internal credentials kept out of browsers/apps.
- Security or user-group data requirements justify isolating contracts.

### Signals Insufficient to Justify a BFF

- Only one simple frontend and one well-suited backend exist.
- A screen only needs to call one extra endpoint.
- Channels share virtually identical data and lifecycles.
- The real problem is slow domain services or bad API contracts; adding a BFF merely hides the issue.
- The team lacks the capacity to own, deploy, and be on-call for another backend layer.
- The existing gateway already handles all needed routing with no significant composition logic.

### Alternative Approaches

| Option | When Appropriate | Trade-off |
| --- | --- | --- |
| Clients call domain APIs directly | Small apps, stable contracts, few dependencies | More round trips and exposed topology |
| API Gateway + one shared API | Multiple clients with similar needs | Contract can grow unwieldy over time |
| Dedicated BFF per experience group | Differing needs, release cadence, or ownership | Extra deployable, contract, and ops overhead |
| Shared GraphQL API | Clients need flexible field selection and schema governance exists | Resolver cost, N+1 issues, query limits |
| Domain read model / projection | Many consumers need the same stable business read model | Requires consistency and data-source management |
| Server-side rendering / full-stack app | Frontend and backend share a tight lifecycle, single-platform UI | Can be harder to split when multiple clients emerge |

A BFF is an **architectural optimization with a price**. Choose it when gains in user experience, velocity, and ownership outweigh the cost of an extra intermediary layer.

## 6. Determining the Number and Boundaries of BFFs

### 6.1. Grouping by Journey and Ownership

Build a matrix:

| Client Group | Core Journeys | Data Needed | Permissions | Release Cadence |
| --- | --- | --- | --- | --- |
| Customer Web | Browse products, cart, checkout | Catalog, price, cart | Customer | Fast, daily |
| Customer Mobile | Home, quick search, checkout | Compact payloads, caching | Customer | Old versions persist long |
| Admin Portal | Manage products, stock, audit | Tables, history, batch ops | Operator/Admin | Operational schedule |
| Support Console | Look up orders, authorized refunds | Order, payment, customer history | Support scopes | Controlled |
| Partner Client | Sync orders, stock, prices | Stable contracts, pagination | Partner scopes | Long-term commitments |

If two rows closely match in journeys, contracts, data shapes, and owning team, there is no need to split two BFFs. If they diverge sharply in permissions, load, SLOs, or presentation logic, splitting reduces coupling.

### 6.2. BFF per Frontend or per Experience?

"BFF for mobile" is an easy starting point, not an immutable law. A large mobile app may have multiple **feature teams** with distinct experiences and ownership, yet creating one BFF per feature can cause fragmentation.

Options:

1. One shared BFF for web and mobile with clear field selection/versioning.
2. Two BFFs for Customer Web and Customer Mobile.
3. One Customer Experience BFF and one Admin BFF.
4. BFFs organized by product/experience domain rather than OS; each frontend calls one or a few capability-clear BFFs.

Pick the option that keeps the **path of change** simplest without introducing excessive hops or overlapping ownership.

### 6.3. Do Not Split Purely Around the Current Org Chart

If the organization just renamed teams, do not immediately reshape service topology. BFF boundaries should rest on journeys, contracts, and real independence, with owners assigned accordingly. Giving every squad its own BFF where every squad calls the others recreates fragmented microservices.

## 7. What Should a BFF Do and Not Do?

### Appropriate Responsibilities

- **API composition:** calling multiple services and aggregating results for a journey.
- **DTO/view-model mapping:** reshaping data for UIs, naming fields, and formatting contracts.
- **Client-specific filtering:** hiding unneeded fields from the contract and enforcing permission-scoped access.
- **Short request orchestration:** coordinating read/write calls within a single interaction without holding long-lived workflow state.
- **Performance optimization:** parallel calls, batching, appropriate caching, payload reduction.
- **Error translation:** mapping internal errors into stable messages, including partial errors when business rules permit.
- **Session/token handling:** some BFF patterns hold sessions server-side to minimize token exposure in browsers.
- **Feature exposure:** showing/hiding fields by client version or valid feature flags.
- **Journey observability:** end-to-end tracing from a frontend interaction to related backends.

### Responsibilities Better Placed in Domain/Other Services

- Pricing, discount validation, inventory confirmation, accounting, and business invariants.
- Source of truth for Order, Payment, Inventory, and Customer.
- Transactions spanning multiple steps/hours; sagas or workflows with clear owners.
- Core domain security rules enforced only once in the BFF.
- Querying other services' database tables directly just to reduce API calls.
- Emitting business events on behalf of the service owning the truth.
- Building a cache store that every service relies on like a new central database.

**Pragmatic rule:** If logic would still need to exist if the frontend were completely replaced, check whether it belongs in a domain/application service rather than the BFF. Integration contracts have exceptions, but this question catches misplaced business logic.

## 8. Example: Three Experiences Using the Same Domain Services

Assume the system has Catalog, Pricing, Inventory, and Recommendations.

### 8.1. Web BFF — Product Detail Page

An experience-oriented endpoint:

~~~http
GET /web/v1/products/p-101/page
Authorization: Bearer <session-or-token>
~~~

Illustrative response:

~~~json
{
  "product": {
    "id": "p-101",
    "title": "Jacket",
    "description": "Description tailored for the web page",
    "gallery": [
      {"src": "/images/p-101-front.webp", "alt": "Front view"},
      {"src": "/images/p-101-back.webp", "alt": "Back view"}
    ]
  },
  "purchase": {
    "displayPrice": "350.000 ₫",
    "currency": "VND",
    "availability": "IN_STOCK",
    "canAddToCart": true
  },
  "recommendations": [
    {"productId": "p-203", "label": "You might also like"}
  ],
  "sections": {
    "reviewsAvailable": true,
    "recommendationsAvailable": true
  }
}
~~~

Web BFF can call services in parallel and tailor presentation fields. However, the final checkout price must be re-verified by the business backend when placing the order. `displayPrice` only serves presentation at a point in time, not as an immutable price source.

### 8.2. Mobile BFF — Lightweight Product Card

~~~http
GET /mobile/v2/products/p-101/card
X-App-Version: 5.4.0
~~~

~~~json
{
  "id": "p-101",
  "name": "Jacket",
  "thumbnail": "/images/p-101-small.webp",
  "priceText": "350.000 ₫",
  "available": true,
  "primaryAction": "ADD_TO_CART",
  "cacheTtlSeconds": 30
}
~~~

Mobile does not need the full gallery or reviews to render a product card. The BFF can return a small payload and support old versions, while never trusting client-declared `X-App-Version` as a source of permissions or security.

### 8.3. Admin BFF — Operations Table

~~~http
GET /admin/v1/products?status=ACTIVE&page=1&pageSize=20&sort=updatedAt:desc
~~~

~~~json
{
  "rows": [
    {
      "productId": "p-101",
      "sku": "JK-001",
      "title": "Jacket",
      "status": "ACTIVE",
      "stockByWarehouse": [
        {"warehouseId": "wh-1", "available": 120},
        {"warehouseId": "wh-2", "available": 40}
      ],
      "lastEditedBy": "operator-18",
      "updatedAt": "2026-11-11T07:20:00Z"
    }
  ],
  "page": 1,
  "pageSize": 20,
  "totalElements": 235
}
~~~

Admin BFF can return operational details and support batch operations. Yet **permission to view/edit products** must be authenticated, explicitly authorized at the BFF, and enforced by domain services at their own trust boundaries.

### 8.4. Three Different Responses Do Not Mean Three Business Copies

The BFF only shapes payloads. Catalog still decides whether a product is sellable, Pricing decides prices, and Inventory owns stock. If Web BFF calculates one discount while Mobile BFF calculates another, business logic has leaked into the wrong layer.

## 9. Designing APIs Around Journeys Instead of Mirroring Microservices

One way to contrast:

~~~text
APIs by domain service:
  GET /catalog/products/{id}
  GET /pricing/prices?productId=...
  GET /inventory/availability?productId=...
  GET /reviews?productId=...

APIs by experience:
  GET /web/products/{id}/page
  GET /mobile/products/{id}/card
~~~

A BFF can aggregate results in one request, shielding frontends from internal topology and cutting down network connections from devices to multiple services.

### 9.1. Not Necessarily One Endpoint per Screen

Creating `/screen/1`, `/screen/2` for every screen can couple the backend to tiny layout tweaks. A well-designed experience API focuses on **semantic use cases**: homepage, product summary, checkout preview, order timeline. When multiple views share data, provide well-managed view-models or fragment APIs.

### 9.2. Distinguishing Read Composition from Write Commands

- **Read composition:** usually straightforward to aggregate, parallelize, and allow partial data omissions if the UI has a degradation policy.
- **Write commands:** require a business owner, validation, idempotency, and authoritative outcomes. The BFF should invoke an appropriate application/domain operation rather than acting as an ad-hoc coordinator across services without a designed transaction/workflow.

For example, the BFF should not call Pricing to read a price, Inventory to deduct stock, and Payments to capture funds in three separate calls and declare "Order succeeded." That business flow needs an application/service or workflow owner responsible for state and compensation.

## 10. API Composition, Fan-Out, and Latency Budgets

### 10.1. Sequential Fan-Out Can Slow Down the UI

Suppose a BFF needs Catalog, Pricing, Inventory, and Recommendations.

~~~text
Sequential:
  Catalog 60 ms --> Pricing 80 ms --> Inventory 50 ms
       --> Recommendations 100 ms --> mapping 10 ms

Total roughly 300 ms excluding overhead.
~~~

If sources are independent, the BFF can invoke them in parallel:

~~~text
Parallel:
   +--> Catalog 60 ms ----------+
   +--> Pricing 80 ms ----------+
   +--> Inventory 50 ms --------+--> map response
   +--> Recommendations 100 ms -+
~~~

Ideally, downstream latency approximates the slowest branch plus overhead rather than the sum of steps. In practice, it is affected by connection pools, resource contention, tail latency, concurrency limits, caching, and non-parallelizable dependencies.

**Never simply add service p95s to predict end-to-end p95**; measure real traces and latency distributions.

### 10.2. Calculating a Latency Budget

Hypothetical example:

| Part | Budget |
| --- | ---: |
| Network from client to edge | 100 ms |
| Gateway + auth | 40 ms |
| BFF processing + serialization | 40 ms |
| Downstream fan-out | 180 ms |
| Reserve | 40 ms |
| **Total target** | **400 ms** |

Targets are illustrative only. Every call needs a deadline/timeout within the remaining budget; do not set a 5-second timeout on every service if UX only permits 400 ms.

### 10.3. Concurrency Limits and Bulkheads

If one BFF request triggers four backend calls, 1,000 concurrent requests can generate thousands of downstream calls. Never scale a BFF purely on incoming request volume while ignoring the **fan-out factor** and backend capacity.

Consider:

- Per-downstream concurrent in-flight call limits.
- Appropriate connection pools, keep-alive, and HTTP/2 multiplexing.
- Separate bulkheads for slow dependencies or optional features.
- Admission control/backpressure when downstreams saturate.
- Batching when many items need the same capability queried.
- Circuit breakers and stable errors when dependencies are unavailable.
- Appropriate caching to avoid repeated reference-data lookups.

### 10.4. Retries Can Amplify Load

If the client retries once, the BFF retries twice, and the gateway also retries, one operation can generate far more attempts than expected. Assign retry policies to the right layer, bound end-to-end retry budgets, apply backoff/jitter where needed, and avoid automatically retrying operations with side effects without idempotency.

## 11. Partial Failures and Controlled Graceful Degradation

Not every data source is equally critical.

Example for a product page:

- **Catalog** fails to return data: cannot display the product, so return an error or Not Found per contract.
- **Pricing** fails to return a price: may show product info while disabling purchase, never fabricating a price.
- **Inventory** does not respond: may display "Stock availability unknown" and disable reservation per policy.
- **Recommendations** fails: may hide the recommendations widget without breaking the page.

A response can represent partial status:

~~~json
{
  "product": {"id": "p-101", "title": "Jacket"},
  "purchase": {
    "status": "UNAVAILABLE",
    "message": "Unable to confirm price or stock at this time."
  },
  "recommendations": [],
  "meta": {
    "degraded": true,
    "unavailableSections": ["recommendations"]
  }
}
~~~

If only Recommendations failed, the BFF can return HTTP 200 with intact core data. If Pricing failed making purchase unsafe, transition the UX to an appropriate state. HTTP status for mixed results depends on contract; partial failures do not require 206 or 207.

**Rule:** degradation is permitted only when it makes no false business promises. The BFF must never invent "in stock" or "payment succeeded" just to keep the UI error-free.

### 11.1. Fallback Data

Cached older data can make sense for images, descriptions, or recommendation lists. For prices, stock, or limits, freshness rules, versioning, and "indicative only" disclosures (if business-approved) are needed. Unbounded stale caches can cause severe harm.

### 11.2. Separating User-Facing Errors from Internal Errors

Clients should receive stable error codes, understandable messages, a `requestId`, and next-step guidance. BFF/internal traces hold dependencies, statuses, retry counts, and stack traces. Never return internal addresses, tokens, or sensitive downstream info directly.

## 12. BFF and Security: More Than Just a "Proxy with a Token"

### 12.1. Authentication and Authorization Are Distinct Responsibilities

- **Authentication:** Who is calling? Is the session/cookie/token valid?
- **Authorization:** What can that caller do on which resource?
- **Tenant isolation:** Which tenant owns the resource, and which principals can read/write it?

The gateway may verify certain tokens or edge policies. The BFF can check experience-level permissions and strip sensitive fields. Yet domain services must still protect resources—never assuming every request from a BFF is inherently trusted.

For instance, Admin BFF should not merely hide the "Refund" button in the UI; the refund API must enforce server-side authorization, and Payments must guard the command at its own boundary.

### 12.2. Browser BFF and Sessions

One pattern for web applications stores access tokens server-side in the BFF while the browser only holds a session cookie with attributes like `Secure`, `HttpOnly`, and `SameSite` per use case. This reduces direct exposure of OAuth tokens in JavaScript.

~~~text
Browser
  |
  | session cookie
  v
Web BFF
  |
  | backend credential / delegated token
  v
Domain APIs
~~~

The BFF must protect against CSRF when using cookies, session fixation, logout handling, rotation, session expiry, storage security, CORS rules, and redirects. Do not treat `HttpOnly` cookies as a silver bullet against all XSS or CSRF risks.

### 12.3. Mobile BFF and Token-Based Flows

Mobile apps typically store tokens in device-appropriate secure storage, call APIs over TLS, and follow system-standard refresh/token rotation lifecycles. The BFF must validate tokens, enforce permissions, and optionally exchange tokens/identities for downstream consumption, without storing long-lived user credentials in messages or logs.

### 12.4. Downstream Authorization

Several options exist depending on the trust model:

- BFF forwards the user token if audience/scope fits the target service.
- BFF uses token exchange or an appropriate delegated credential.
- BFF uses workload identity paired with verified claims, while downstream checks resource permissions.
- BFF uses a service credential for restricted internal ops, never substituting for user permissions on sensitive decisions.

Never pass a client-supplied `"isAdmin=true"` for downstreams to blindly trust. Distinguish service identity from end-user identity with proper tracing/auditing.

### 12.5. BFF-Specific Security Risks

- **Over-fetching sensitive data:** fetching a full Customer object and accidentally serializing it to mobile.
- **Confused deputy:** a BFF holding broad permissions acting for an under-privileged user.
- **SSRF:** a BFF accepting a URL from a client and fetching inside the internal network.
- **Mass assignment:** UI submits admin fields that the BFF blindly forwards to a domain command.
- **Cache leakage:** caching personalized responses under keys lacking principal/tenant.
- **Cross-tenant aggregation:** merging data from multiple sources while dropping a tenant filter.
- **Excessive fan-out:** attackers triggering hundreds of downstream calls via one cheap request.
- **Debug leakage:** logging tokens, cookies, or full payloads containing PII.

BFFs require input validation, explicit DTOs, authorization, rate limiting, response filtering, and cache isolation.

## 13. Caching, Display Data, and Consistency

A BFF can cache to optimize UX, but caching must match **data semantics**.

| Data | Caching Guidance | Controls Needed |
| --- | --- | --- |
| Catalog, images, static copy | CDN/edge cache, relatively long TTL | Versioning, invalidation |
| Non-personalized product recs | Short/medium TTL | Freshness, cache sizing |
| Display price | Short cache if domain approves | Campaign/version, never used to charge |
| Stock availability | Very cautious or very short cache | Race with checkout, "indicative" state |
| Personal cart | Per-user/session cache if needed | No cross-user leaks, write consistency |
| Admin/audit info | Usually requires freshness/strict auth | Tenant, permissions, sensitive data |
| Historical reports | Result store/cache usable | Data anchored to report generation timestamp |

Cache keys must account for locale, currency, tenant, user segment, authorization scope, and version. Do not cram every parameter blindly into keys: balance data-leak risks against key cardinality.

### 13.1. Where to Cache?

You can cache at CDN, edge, BFF memory, distributed caches, or domain/read models. Cache in the BFF when the BFF owns the representation and UX needs; cache in the domain when tied to business truth or shared policies across consumers.

If critical data is cached simultaneously at the gateway, BFF, and domain without aligned versioning/invalidation rules, debugging stale data becomes very hard.

### 13.2. Read-Your-Writes

A user updates their address, navigates to the detail screen, and sees the old address from a projection/cache. The BFF should show a syncing indicator or read from a consistency-guaranteed source if the journey requires read-your-writes. Do not "patch" data by secretly holding long-lived state inside the BFF if the domain owner has not defined a consistency contract.

## 14. BFF and GraphQL

A GraphQL BFF can let frontends select exact fields:

~~~graphql
query ProductPage($id: ID!) {
  product(id: $id) {
    id
    title
    displayPrice
    availability
    recommendations {
      id
      title
    }
  }
}
~~~

Resolvers can call Catalog, Pricing, Inventory, and Recommendations. GraphQL lets clients pick shapes, but it does not automatically cut downstream calls or guarantee performance. If each recommendation triggers a separate Pricing call, **N+1 requests** emerge.

### 14.1. Key Design Points

- Batching/DataLoader for repeated lookups.
- Query depth and complexity limits.
- Pagination/cursors and data bounds.
- Field-level authentication/authorization for sensitive fields.
- Persisted queries and schema governance.
- Caching and response/error semantics.
- Federation if multiple graph owners exist, carefully managing coupling and boundaries.

### 14.2. When Is a REST BFF Good Enough?

If the experience revolves around stable use cases like homepage, cart summary, and checkout preview, screen-oriented REST endpoints can be simpler. Choose GraphQL when clients genuinely need shape flexibility and the team can operate resolvers/schemas—not merely to appear "modern."

## 15. BFF with Server-Side Rendered Frontends

Modern web frameworks may combine routing, server components, or server-side rendering (SSR) in the same runtime. Server-side frontend logic sometimes already plays BFF-like roles: checking sessions, calling domain APIs, and constructing view models.

Questions to answer:

- Is this **BFF logic** co-located in the web deployable or a separate service?
- How many clients share this API?
- Does splitting lifecycles enable independent releases or just add a network hop?
- Is there a need to version a stable contract outside the SSR app?
- Who owns routing, authorization, caching, tracing, and deployment?

A BFF does not have to be a standalone microservice. For a small frontend, **frontend server + server-side API layer** can be the best unit. For mobile apps and partners sharing APIs, a standalone BFF can pay off.

## 16. Ownership and Team Structure

A primary goal of a BFF is decoupling change velocity between frontends and domains.

### Reference Ownership Model

| Component | Primary Owner | Responsibilities |
| --- | --- | --- |
| Customer Web UI + Web BFF | Web experience team | UX, view contracts, client latency |
| Mobile UI + Mobile BFF | Mobile experience team | App version compatibility, payloads, mobile UX |
| Admin UI + Admin BFF | Operations product team | Admin workflows, scopes, audit UX |
| Edge Gateway/platform | Platform/security team | TLS, common routing, network controls |
| Catalog/Pricing/Ordering | Domain teams | Domain APIs, invariants, data ownership |

The BFF and frontend can share backlogs, acceptance criteria, and release planning. Yet calling domain APIs must adhere to published contracts, never bypassing them because "we're in the same company."

### 16.1. Signs of Unhealthy Ownership

- Changing one UI field blocks on multiple teams because a shared BFF grew too large.
- Business rules are duplicated across multiple BFFs.
- A BFF owns its own DB holding copies of business state with no clear data owner.
- Nobody knows who is on-call when the UI breaks due to a slow upstream.
- One team has to deploy five BFFs for every minor contract change.
- No governance exists for old mobile versions or external consumers.

You may need to merge BFFs, push logic back to domain services, or extract a small shared client library. **Reusing technical logic** via libraries does not mean sharing a giant "shared-BFF monolith."

## 17. Designing Domain APIs for Multiple BFFs

If Pricing caters solely to Web BFF, Mobile BFF may end up calling an overly web-coupled endpoint. Domain APIs should express **business capabilities**, not one client's layout.

~~~text
Pricing domain capability:
  POST /v1/quotes
  GET  /v1/products/{id}/current-price

Web BFF:
  GET /web/products/{id}/page

Mobile BFF:
  GET /mobile/products/{id}/card
~~~

Domain contracts should stay stable around business rules; BFF contracts can evolve with experiences while preserving needed compatibility.

### 17.1. Avoid Chaining "BFF Calling BFF" by Default

~~~text
Undesirable:
Mobile --> Mobile BFF --> Web BFF --> Generic BFF
                               --> Pricing
~~~

This chain inflates latency, muddies ownership, and couples releases. Two BFFs should call shared domain APIs or a clearly owned application service/read model if composition logic is genuinely reusable.

### 17.2. Which Compositions Should Be Shared?

If two BFFs both compute **the same business concept** like "eligible promotion for cart," evaluate moving it into the Pricing/Promotions application API. If they only format currency by locale, a standard library or small utility works. If both need a normalized product list from multiple sources, consider an independently owned read model/aggregator when justified.

Do not pack everything into heavy shared libraries forcing lockstep BFF upgrades; reuse carries coupling costs too.

## 18. Java/Spring Example: Web BFF Aggregating Data

The example below illustrates architecture and thinking, not a production-ready project.

### 18.1. Adapter Interfaces

~~~java
public interface CatalogGateway {
    ProductDetails getProduct(String productId);
}

public interface PricingGateway {
    ProductPrice getPrice(String productId, String currency);
}

public interface InventoryGateway {
    Availability getAvailability(String productId);
}

public interface RecommendationGateway {
    List<Recommendation> suggest(String productId);
}
~~~

This decouples BFF APIs from concrete HTTP clients and supports isolated testing. Adapters handle authentication, timeouts, error mapping, and tracing, and never touch downstream private database tables.

### 18.2. Read-Only Aggregation Application Service

~~~java
public final class ProductPageFacade {
    private final CatalogGateway catalog;
    private final PricingGateway pricing;
    private final InventoryGateway inventory;
    private final RecommendationGateway recommendations;

    public ProductPageFacade(
            CatalogGateway catalog,
            PricingGateway pricing,
            InventoryGateway inventory,
            RecommendationGateway recommendations) {
        this.catalog = catalog;
        this.pricing = pricing;
        this.inventory = inventory;
        this.recommendations = recommendations;
    }

    public ProductPageView build(String productId, String currency) {
        // Simplified example. Production should consider parallel calls
        // with appropriate deadlines, bulkheads, and cancellation.
        ProductDetails product = catalog.getProduct(productId);
        ProductPrice price = pricing.getPrice(productId, currency);
        Availability stock = inventory.getAvailability(productId);

        List<Recommendation> related;
        try {
            related = recommendations.suggest(productId);
        } catch (RecommendationsUnavailableException ex) {
            // Degraded mode allowed because recommendations are optional.
            related = List.of();
        }

        return ProductPageView.from(product, price, stock, related);
    }
}
~~~

Do not catch every error as "return an empty list"; degrade only Recommendations, which is designated optional. If Catalog/Pricing fails, map to an appropriate status. Overly broad `Exception` catching or swallowing errors hides real outages.

### 18.3. API Controller

~~~java
@RestController
@RequestMapping("/web/v1/products")
public final class ProductPageController {
    private final ProductPageFacade facade;

    @GetMapping("/{productId}/page")
    public ProductPageView getPage(
            @PathVariable String productId,
            @RequestParam(defaultValue = "VND") String currency) {
        return facade.build(productId, currency);
    }
}
~~~

A real BFF needs security filters/middleware, request validation, input length limits, localization, rate limiting, and correlation IDs. An endpoint compiling and running does not mean it is secure.

### 18.4. Parallel Calls with Deadlines

Use `CompletableFuture`, reactive clients, or structured concurrency depending on Java/runtime, ensuring:

- Overall wait time has a deadline.
- Each downstream call has its own timeout.
- Unbounded threads are never spawned per request.
- Cancelling a `Future` does not mean the remote request stopped.
- Tracing/security context propagates properly.
- A single global executor is not shared across workloads of vastly different priority.
- Retries do not multiply attempts across layers.

Pseudocode:

~~~java
var productFuture = async(() -> catalog.getProduct(productId));
var priceFuture   = async(() -> pricing.getPrice(productId, currency));
var stockFuture   = async(() -> inventory.getAvailability(productId));

awaitAllWithinDeadline(productFuture, priceFuture, stockFuture);
return mapView(productFuture, priceFuture, stockFuture);
~~~

This is **pseudocode** illustrating the pattern, not standard Java API. Production code must manage task lifecycles, propagate classified errors, cancel cleanly, and measure performance.

## 19. Versioning When Web and Mobile Change at Different Paces

### 19.1. Web BFF Can Evolve Faster

When the web bundle and Web BFF deploy together, feature releases can be coordinated or use expand-contract: add new fields first, migrate UI, then remove old fields once unused. Even with one team, CDN caches and open browser tabs persist; never assume "web needs zero backward compatibility."

### 19.2. Mobile Must Support Older Clients

Released apps remain on app stores and devices far longer than backend releases. You may need:

- Path/header API versions or managed contract versions.
- Support windows and tracking active version counts.
- Feature negotiation and defaults for optional fields.
- Force-update mechanisms only when strictly necessary and with clear messaging.
- Traffic telemetry by version to plan sunsets.

Do not litter a BFF with hundreds of `if (appVersion)` branches without cleanup plans. Use clean version boundaries, compatibility adapters, and tested contracts.

### 19.3. Domain API Versions and BFF API Versions Need Not Match

~~~text
Mobile app 5.x --> Mobile BFF v2 --> Pricing API v3
Web app latest --> Web BFF v1   --> Pricing API v3
~~~

The BFF can shield clients from some internal changes, but should not conceal business semantic shifts by returning wrong data or silently converting currencies.

## 20. Testing: Verifying Contracts and Journeys

### 20.1. Testing Layers

| Layer | Purpose | Example |
| --- | --- | --- |
| Unit test | Mapping/branching inside the BFF | Unavailable pricing disables the buy button |
| Contract test (frontend–BFF) | Contract expected by the client | Required fields on the product card |
| Contract test (BFF–domain) | Calling upstream APIs accurately | Quote response version/schema |
| Integration test | Adapters and security working together | Requests across gateway/BFF/test doubles |
| E2E | Real user journeys | Open product page → cart → checkout |
| Load/performance | Latency, fan-out, and resource limits | 1,000 concurrent requests to product page |
| Fault injection | Degraded mode and resilience | Recommendations timeout, Pricing 503 |
| Security test | AuthZ, tenant isolation, cache leakage | Another user cannot view an order |
| Compatibility test | Older mobile/web versions | App 5.2 still parses responses cleanly |

Never test only for `200 OK`. Verify **UI business semantics**, such as ensuring missing prices produce a safe disabled buy state.

### 20.2. Consumer-Driven Contract Tests

Frontend teams can specify the fields and error codes needed from the BFF; the BFF maintains matching contracts with domain services. Breaking changes must be caught early in CI. However, contract tests do not replace performance tests or tests with realistic business data.

### 20.3. Mocks and Test Doubles

When testing Web BFF, downstream Catalog/Pricing can be stubbed. If mocks reflect outdated APIs, BFF tests pass green while production breaks. Pair mocks with contract tests against real schemas and selective cross-boundary integration tests.

## 21. Per-Experience Observability

A BFF adds a hop, yet creates an ideal vantage point to measure **frontend journeys**, provided you monitor beyond HTTP success codes.

### 21.1. Metrics to Track

- Latency p50/p95/p99 by BFF route and client version.
- 4xx/5xx rates, distinguishing invalid input, auth, and upstream failures.
- Degraded response rates by data section.
- Downstream call frequency, fan-out count, timeouts, and retry attempts.
- Cache hit/miss and stale response rates where measurable.
- Throughput, CPU, memory, and connection pool saturation.
- Response payload size, compression ratio, and client round trips.
- Time for web/mobile screens to reach interactive readiness.
- Share of traffic on old API versions to guide sunsetting.

### 21.2. Distributed Tracing

~~~text
Trace: GET /web/products/p-101/page
   |
   +-- Edge Gateway
   +-- Web BFF /page
         |
         +-- Catalog GET product
         +-- Pricing GET current price
         +-- Inventory GET availability
         +-- Recommendations GET related
   |
   +-- Compose response
~~~

A useful trace reveals which route spent time, which backend failed, and how the BFF degraded. Propagate standard correlation IDs from client to downstream while keeping tokens, cookies, and PII out of span attributes.

### 21.3. Dedicated SLOs per BFF

Illustrative examples, not defaults:

- Web Product Page: 95% of BFF requests complete under 300 ms.
- Mobile Home: 99% of payloads stay under the target device/network size budget.
- Admin Search: 95% of search tables respond under 1.5 seconds for valid queries.
- Fallback rate from Recommendations stays within an agreed threshold.
- Write routes never report success until the domain command is confirmed.

Never lump all routes into one SLO: a heavy admin reporting screen has completely different characteristics from a mobile product card.

## 22. Deployment, Scaling, and Fault Isolation

### 22.1. Scale Each BFF by Load Profile

Web BFF may see heavy cached read traffic; Mobile BFF sees small payloads across many app versions; Admin BFF sees fewer requests but heavier queries. Deployed independently, each BFF scales and caps resources to match its real profile.

However, more BFFs mean more pipelines, secrets, dashboards, on-call rotations, deployment policies, and bootstrap costs. Use shared templates/platform tooling instead of manually copying configs.

### 22.2. Do Not Treat the BFF as an Unbounded User State Store

If a BFF keeps server-side sessions/tokens, establish an appropriate session persistence/replication strategy. Long-lived business workflows belong in services with clear data owners. Keep BFFs stateless where possible, or manage session state deliberately with clear SLAs.

### 22.3. Multi-Region and Network Placement

Placing a BFF closer to frontends vs. closer to domain services creates different trade-offs:

- Closer to clients cuts public Internet RTT, yet may increase cross-region calls to domains.
- Closer to backends speeds up composition, yet clients travel farther.
- Edge caches suit static assets/public data, not private auth-gated logic.
- Data residency / tenant routing may restrict where a BFF can run.
- Multi-region failover requires data, identity, and capacity—not just DNS.

Measure end-to-end latency before deciding BFF placement.

### 22.4. Choosing One or Multiple Deployables

One repo can hold multiple BFF modules; a BFF can run inside an SSR app runtime; several BFFs can share infrastructure. What matters is whether **the unit of deployment and change responsibility makes sense**, not the number of repositories.

## 23. Anti-Patterns to Avoid

| Anti-pattern | Problem | How to Avoid |
| --- | --- | --- |
| **God BFF** serving all frontends | Bloated contracts, team coupling | Group by real experience and ownership |
| **One BFF per screen** | Explosion of deployables and hops | Group same-lifecycle use cases; reuse sensibly |
| **BFF acting as business service** | Duplicated rules, inconsistent data | Keep invariants/sources of truth in domains |
| **Chained BFF calling BFF** | Extra latency and release coupling | Have BFFs call shared domain capabilities/read models |
| **Gateway containing UI logic** | Routing config turns into complex app code | Separate infra policies from view mapping |
| **BFF accessing domain DB directly** | Breaks ownership, blocks schema evolution | Use contracted domain APIs/events/read models |
| **Unbounded fan-out** | Tail latency and cascading failures | Batching, deadline-bound parallelism, caching, bulkheads |
| **Retry abuse** | Retry storms, duplicate side effects | Retry budgets, idempotency, telemetry |
| **BFF returning 200 with bad data** | UI displays false success | Degrade only optional parts; uphold business invariants |
| **Single cache across all tenants** | Data leaks and permission bypasses | Key isolation, ACLs, proper TTLs |
| **Ignoring mobile versions** | Old apps break after BFF releases | Contract compatibility and sunset policies |
| **Dumping full domain DTOs to clients** | Data leaks and model coupling | Explicit view DTOs and field filtering |
| **BFF team without on-call** | Incidents lack clear accountability | Assign owners, SLOs, runbooks, escalation |
| **Using BFF to paper over poor domain APIs** | Accumulates technical debt | Fix contracts/capabilities at the owning service |
| **No limits on complex requests** | One request triggers massive backend calls | Rate limits, query complexity, concurrency caps |
| **No cross-hop tracing** | Impossible to pinpoint where failures occur | Correlation, distributed tracing, metrics |

## 24. Migration Plan: Moving From Direct Multi-Service Calls to a BFF

### Phase 1 — Measure the Baseline

Collect:

1. List of clients, screens/journeys, and currently called APIs.
2. Backend requests per interaction and payload sizes.
3. Latency broken down by network, device, geography, and client version.
4. Dependency errors, retries, timeouts, and UX when a service fails.
5. Tokens/secrets currently held on clients and access-permission risks.
6. Owners of every endpoint and contract, including non-frontend consumers.
7. Current operational cost and lead time from UI change request to production.

Frame problems with evidence, e.g.: "The mobile detail screen makes eight sequential requests; on weak networks load time spikes; the client must understand three internal services."

### Phase 2 — Choose Boundaries and Contracts

Sketch target journey-oriented APIs, e.g.:

~~~text
Mobile:
   GET /mobile/v1/home
   GET /mobile/v1/products/{id}/card
   POST /mobile/v1/cart/items

Web:
   GET /web/v1/products/{id}/page
   GET /web/v1/cart/summary

Admin:
   GET /admin/v1/products
   PATCH /admin/v1/products/{id}/status
~~~

Paths are illustrative only; align naming conventions with platform standards. Document request/response schemas, error codes, pagination, caching, and compatibility.

### Phase 3 — Establish Security and Ownership

- User identity, sessions/tokens, scopes, and tenants.
- Downstream delegated auth and workload identity.
- Protection for sensitive fields and cache keys.
- API Gateway routing, TLS, WAF/rate limits.
- On-call team and domain command owners.

Do not deploy a BFF as an over-privileged open proxy just to bundle calls quickly.

### Phase 4 — Build a Vertical Slice

Pick a low-risk read screen such as product detail. The BFF aggregates Catalog + Pricing + Inventory with deadlines, metrics, and partial failures. Gate the frontend behind a feature flag to route through the BFF without deleting the old path yet.

### Phase 5 — Validate Performance and Behavior

- Compare output accuracy and permissions.
- Measure payload sizes and client, BFF, and downstream latency.
- Test timeouts/retries and failures of Pricing/Inventory/Recommendations.
- Test older mobile versions and slow networks.
- Verify caches do not leak user data.
- Roll out via small canary and monitor SLOs.

### Phase 6 — Shift Traffic and Decommission

Migrate additional screens by priority rather than forcing a big bang. Track clients still hitting legacy APIs, agree on sunset deadlines, and communicate impacts. Remove old endpoints only after confirming consumers have migrated—especially long-lived mobile and partner clients.

### Phase 7 — Post-Migration Refinement

Re-evaluate boundaries: do BFFs duplicate too much logic? Do domain APIs lack a shared capability? Do features cause excessive fan-out? Are two deployables truly needed? Evolve the architecture based on metrics rather than forcing "one BFF per frontend" forever.

## 25. Sample ADR for Splitting Web BFF and Mobile BFF

~~~markdown
# ADR: Separating Web BFF and Mobile BFF for Customer Experience

## Context
- Web and mobile both consume Catalog, Pricing, and Inventory.
- Mobile requires compact payloads and compatibility across many app versions.
- Web requires rich details and fast release velocity.
- Frontends currently call multiple APIs directly, duplicating mapping and auth handling.

## Decision
- Keep Customer domain APIs as the source of business data/logic.
- Create Web BFF and Mobile BFF around two experience contracts.
- API Gateway continues handling TLS, routing, and edge policies.
- BFFs handle data aggregation, DTO mapping, and scoped session/auth handling.
- Do not move price calculation, stock reservation, or payment into BFFs.

## Alternatives Considered
A. Keep frontends calling domain APIs directly.
B. A single Customer BFF serving both channels.
C. Two experience BFFs: Web and Mobile.

## Expected Benefits
- Fewer round trips and smaller payloads for mobile.
- Better change autonomy, compatibility management, and ownership.
- Avoids exposing internal topology/credentials to clients.

## Consequences
- More deployables, pipelines, dashboards, and contracts.
- Risk of duplicated mapping/logic if poorly governed.
- Requires per-client observability and retry/timeout discipline.

## SLOs and Verification
- Measure latency on target devices and networks.
- Track payload sizes, fan-out, p95/p99, and degraded modes.
- Preserve checkout business invariants unchanged.
- Contract tests protect supported mobile versions.

## Revisit Conditions
- Both BFFs converge on nearly identical contracts and release cadences.
- Operational costs exceed measured benefits.
- Certain compositions become domain capabilities needed by many consumers.
~~~

An ADR should document assumptions and trade-offs when selecting an option; it gives other teams clear evidence for why the BFF layer exists.

## 26. Hands-On Exercise: BFF for a Digital Banking App

**Context:** A banking platform has Account, Transaction, Card, Notification, and Fraud services. Users have web and mobile apps; staff use an Operations Portal.

Requirements:

- Mobile Home displays balance, the three latest transactions, card status, and notifications.
- Web Statement supports filtering transactions by date, exporting files, and viewing details.
- Operations Portal needs internal query/audit rights and approved card-freeze actions.
- Balances must follow Account service accuracy semantics.
- Generating large PDF statements can take several minutes.
- Older mobile apps must be supported for an agreed window.

**Questions:**

1. Propose how many BFFs are needed and justify by journey/ownership differences, not merely device names.
2. Draw the Mobile Home request diagram, downstream calls, and which data sources must be considered critical.
3. What belongs in the BFF vs. Account/Card/Fraud?
4. If Notification service times out, can Mobile Home return 200 and hide notifications? Why?
5. If Account service times out, can the BFF serve yesterday's cached balance?
6. Design a contract for Operations Portal to freeze a card without letting the browser send business commands directly to Card service.
7. Explain how to authorize staff by role, resource, and tenant while preserving an audit trail.
8. Design an async job for statement exports; what status does the BFF return when the job is accepted?
9. List at least six metrics tracking mobile experience and three backend metrics to monitor.
10. If identical currency/locale mapping appears across BFFs, where should it live without creating circular dependencies?

### One Possible Solution

A reasonable design uses Mobile Experience BFF, Web Experience BFF, and Operations BFF if permissions, contracts, and lifecycles genuinely differ. Mobile Home can call Account/Transaction/Card in parallel while treating Notifications as degradable, whereas balance data and access permissions must strictly obey policy. Operations BFF must not decide card-freeze status itself; it forwards authenticated commands to the Card application service, which enforces rules and auditing. Large statement exports can return `202 Accepted` with a job ID, letting users track progress and download once ready.

Never conclude "every screen needs its own BFF." Compare a shared BFF against experience-based splits using real operational costs.

## 27. Boundary Analysis Exercise: BFF or Domain Service?

For each scenario below, decide whether the logic belongs in the BFF, domain service, API Gateway, or another component:

| Scenario | Analysis Hint |
| --- | --- |
| Formatting dates by locale on product cards | View mapping/BFF or frontend depending on contract |
| Checking whether a voucher is eligible | Pricing/Promotions domain |
| Throttling requests from a malicious IP | Edge/API Gateway/security controls |
| Combining product title, display price, thumbnail into a card | BFF |
| Holding a stock slot for 10 minutes | Inventory/Ordering workflow |
| Recording refund action history | Payments + Audit owner |
| Supporting compatibility for older mobile app versions | Mobile BFF compatibility layer |
| Sending notifications after order confirmation | Event consumer/Notifications |
| Fetching 20 transaction records for display | BFF calls Transaction API and maps view |
| Turning slow report generation into a job | Reporting application service; BFF presents job status |

The key skill is **separating business meaning from presentation and interaction**. A good BFF knows just enough about the domain to display and coordinate requests, never building an unowned parallel business model.

## 28. Project BFF Implementation Checklist

**Validating the Need**

- [ ] Clear differences exist in journeys, data, or release cadence across client groups.
- [ ] BFF has been compared against API Gateway, shared APIs, GraphQL, and read models.
- [ ] The number of BFFs balances autonomy gains against operational costs.
- [ ] BFF does not duplicate domain services' ownership of data/invariants.

**API and Performance**

- [ ] Endpoints/DTOs model frontend use cases rather than mechanical 1:1 proxies.
- [ ] End-to-end timeouts/deadlines, fan-out limits, and retry budgets are defined.
- [ ] Parallel/batch downstream calls are used where justified without creating N+1 queries.
- [ ] Every dependency has an error/fallback policy matching its business criticality.
- [ ] Cache TTLs, keys, invalidation, and freshness fit the data type.
- [ ] Pagination, payload limits, and needed client-version support are included.

**Security**

- [ ] AuthN/AuthZ sit at proper boundaries; domain services never blindly trust BFFs.
- [ ] Tokens, credentials, internal URLs, and unnecessary PII are never leaked.
- [ ] Tenant isolation and cache keys are tested.
- [ ] CSRF/session protections exist for cookies alongside appropriate CORS limits.
- [ ] Rate limits, quotas, and anti-fan-out-abuse guards are active.
- [ ] Sensitive commands maintain audit trails and idempotency.

**Operational Quality**

- [ ] Contract tests cover UI–BFF and BFF–domain boundaries.
- [ ] Performance is tested on target devices and networks.
- [ ] Metrics track routes, downstream dependencies, latency, and degraded modes.
- [ ] Traces/correlation IDs and runbooks exist for timeouts/fallbacks.
- [ ] The BFF has an owning team, on-call rotation, and deploy/rollback procedures.
- [ ] Mobile compatibility and legacy API decommissioning strategies are defined.

## 29. Takeaways

**Backend for Frontend** places a backend layer close to the needs of **one frontend experience group**, giving frontends tailored data shapes, fewer round trips, hidden internal topology, and independent contract evolution. BFFs work best when web, mobile, admin, or product lines differ meaningfully in journeys, permissions, data, SLOs, and ownership.

A BFF does **not** replace an API Gateway, domain services, or workflow engines. It aggregates and shapes data, yet never owns the source of truth for prices, orders, inventory, or payments. Good design protects contracts, authorization, latency budgets, caching, partial failures, and observability.

Success is not measured by "having three BFFs," but by **better user experiences, faster change delivery, lower coupling, and sustainable operational costs**, while keeping business correctness intact.
