# Comparing a Modular Monolith vs. Microservices for the Same Requirement

## Learning Objectives

After this lesson, learners will be able to:

1. Analyze a single business requirement and design two architectural options: a modular monolith and microservices.
2. Keep scope, business rules, load, SLOs, security, and acceptance criteria identical when comparing the two options.
3. Distinguish between module boundaries in source code and service boundaries in runtime, data, and deployment.
4. Design processing flows, transactions, API/event contracts, and ownership for each option.
5. Compare latency, failure modes, consistency, scalability, release autonomy, and developer experience.
6. Estimate TCO including migration, infrastructure, platform, observability, testing, security, on-call, and cross-team coordination.
7. Use numbers, assumptions, and sensitivity analysis to avoid conclusions driven by technology preferences.
8. Choose the option suited to the context and specify conditions under which the decision should change in the future.
9. Present the decision with diagrams, trade-off tables, an implementation plan, and verification criteria.

This exercise sets a business requirement and asks the learner to design **two different implementations solving the exact same problem**. One option uses a modular monolith: a single deployable application with clear module boundaries. The other uses microservices: multiple services with separate runtimes, data ownership, and pipelines.

Do not compare the two options under different functional scopes or SLOs. If one option drops requirements to appear simpler, the result is no longer a fair comparison.

## 1. Shared Business Scenario

An online retail enterprise needs to build an **order placement and confirmation** feature. Buyers can view products, add items to a cart, place orders, pay, and receive result notifications.

Requirement scope:
- Authenticated customers can view active products and current prices.
- Customers submit a checkout request containing a list of items, quantities, shipping address, and an idempotency key.
- The system verifies that products are still sellable, prices are valid, and inventory can be reserved.
- The system creates an order with a unique ID and saves a snapshot of product names, unit prices, and currency at placement time.
- The system asks the payment provider to perform authorization.
- If payment is accepted, the order transitions to `CONFIRMED` and inventory remains reserved per business rules.
- If payment fails, the order is not confirmed; the reservation must be released or expire per policy.
- Customers can view order status.
- Notifications send email or push after the appropriate status is recorded.
- Duplicate requests due to retries must not create two orders or double-charge.
- The system must record necessary audit logs/events for reconciliation.

Initial assumptions for the exercise:
- Peak checkout: 80 requests/second for 15 minutes.
- Product read traffic: 1,000 requests/second at peak.
- 5,000 concurrent active users.
- Checkout SLO: 99.9% of valid requests processed correctly; p95 order acceptance latency under 500 ms, excluding asynchronous payment completion time if the provider takes longer.
- Product read SLO: p95 under 200 ms.
- Payment provider has a quota of 100 authorizations/second and may respond slowly or time out.
- The system needs to deploy in a single region, resilient to single-node failure.
- Orders and payment records must be retained per business policy; customer profile data has separate retention rules.
- Initial engineering team consists of 6 backend engineers, 2 frontend engineers, 1 QA, and 1 shared SRE.
- The product is expected to grow, though the domain and business workflows may still evolve during the first year.

These numbers are illustrative assumptions. In a real project, replace them with forecasts, benchmarks, quotas, data policies, and SLOs confirmed by owners.

### Shared Acceptance Criteria

Both options must satisfy the same conditions:
1. Do not create duplicate orders when a client retries with the same idempotency key.
2. Do not double-charge for the same payment intent.
3. Order snapshots do not change when Catalog later updates names/prices.
4. Do not confirm an order if payment authorization fails.
5. Do not hold inventory indefinitely when a workflow fails.
6. Order status can be queried and explained.
7. Events/notifications can be retried without causing incorrect side effects.
8. Audit trails and reconciliation exist for unknown states.
9. Meet SLOs and security requirements.
10. Can be built, tested, deployed, monitored, and recovered according to the designed procedures.

## 2. Option A: Modular Monolith

The modular monolith uses a single Spring Boot application with clear module boundaries. Modules run in the same process and can share a database transaction for appropriate business operations.

~~~text
                    Web / Mobile
                         |
                         v
                    API Gateway
                         |
                         v
              Commerce Spring Boot App
  +------------------------------------------------+
  |                                                |
  |  Catalog Module                                |
  |  - Product query                               |
  |  - Price read                                  |
  |                                                |
  |  Cart / Checkout Module                        |
  |  - Validate checkout                           |
  |  - Idempotency                                 |
  |                                                |
  |  Order Module                                  |
  |  - Order aggregate                             |
  |  - Order state                                 |
  |                                                |
  |  Inventory Module                              |
  |  - Reservation                                 |
  |  - Release/expiry                              |
  |                                                |
  |  Payment Module                                |
  |  - Provider adapter                            |
  |  - Payment intent                              |
  |                                                |
  |  Notification Module                           |
  |  - Outbox consumer / delivery                  |
  +------------------------+-----------------------+
                           |
                           v
                    Commerce Database
                           |
                           v
                     Outbox / Queue
                           |
                           v
                  External Email / Push
~~~

Some modules can be run as separate worker processes from the same codebase if background load isolation is needed, but the baseline option retains a single deployable application for the core transactional path. Payment providers and email/push remain external systems, not internal modules.

### Module Boundaries

- Catalog owns Product and product rules.
- Checkout orchestrates the order creation use case without owning all entities directly.
- Order owns the Order aggregate, states, and transaction snapshots.
- Inventory owns reservations and reservable quantities.
- Payment owns payment intents, provider references, and authorization outcomes.
- Notification owns delivery schedules, delivery status, and retries.

Even when sharing one database, modules must not arbitrarily read/write each other's tables. Each module exposes permitted interfaces or application services; persistence implementations and internal entities must not be used as contracts.

### Checkout Flow in the Modular Monolith

1. Controller receives the request, authenticates the user, and checks the idempotency key.
2. Checkout use case calls the Catalog interface to fetch product/price snapshots.
3. Inventory module checks and creates a reservation.
4. Order module creates an order in `PENDING_PAYMENT` state.
5. Payment module creates a payment intent and calls the provider via an adapter with timeout/idempotency.
6. When the provider confirms success, Order transitions to `CONFIRMED`; the reservation is held per defined state rules.
7. Transactional outbox writes the `OrderConfirmed` event in the same transaction updating state.
8. Notification worker reads the event and sends email/push.
9. If payment fails, Order transitions to `PAYMENT_FAILED` and Inventory releases the reservation.
10. If the provider times out with an unknown outcome, the payment intent enters `PENDING`/`UNKNOWN`; the system queries/reconciles with the provider instead of blindly issuing a new authorization.

A key design decision: do not keep a database transaction open while waiting on a slow HTTP call to the provider. Split the workflow into durable states and continue asynchronously. A modular monolith does not force every step into one long transaction.

### Illustrative Package Structure

~~~text
commerce-app/
  src/main/java/com/example/commerce/
    CommerceApplication.java
    catalog/
      api/
      application/
      domain/
      infrastructure/
    checkout/
      api/
      application/
    order/
      api/
      application/
      domain/
      infrastructure/
    inventory/
      api/
      application/
      domain/
      infrastructure/
    payment/
      api/
      application/
      domain/
      infrastructure/
    notification/
      api/
      application/
      infrastructure/
    platform/
      security/
      observability/
      messaging/
~~~

Spring Modulith, ArchUnit, or custom dependency rules can enforce module boundaries. Package structure alone does not guarantee module isolation; tests must prevent unauthorized imports of internal packages or direct persistence access.

## 3. Option B: Microservices

Microservices split capabilities into independent runtime units. Each service owns a managed data store or schema with clear ownership, API/event contracts, and separate pipelines.

~~~text
                         Web / Mobile
                              |
                              v
                         API Gateway
                              |
              +---------------+----------------+
              |               |                |
              v               v                v
        Catalog Service   Checkout API     Order Service
              |               |                |
          Catalog DB          |             Order DB
                              |
                 +------------+-----------+
                 |            |           |
                 v            v           v
          Inventory Svc   Payment Svc  Customer Svc
              |              |             |
          Inventory DB   Payment DB    Customer DB
                             |           /
                             |          /
                   +----------+---------+
                              |
                         Event Broker
                              |
                    +---------+----------+
                    |                    |
                    v                    v
              Notification Svc     Data Platform
                    |
               Email / Push
~~~

In this option, Checkout API can be a dedicated orchestrator service or a module inside Order Service depending on domain boundaries. The exercise requires stating the choice explicitly rather than creating a service merely to add another box to the diagram.

### Ownership and Contracts

- Catalog Service owns product catalog, published prices, and query APIs.
- Checkout/Order Service owns checkout requests, order lifecycle, and snapshots.
- Inventory Service owns reservations and stock.
- Payment Service owns payment intents, provider integration, and reconciliation.
- Notification Service owns delivery status and retries.
- The Event Broker transports integration events; it does not replace data owners.

Synchronous communication suits steps requiring an immediate answer, but needs timeouts, bounded concurrency, bounded retries, and error contracts. Events suit state propagation or deferred work.

### Checkout Flow in Microservices

1. API Gateway authenticates the request and routes it to Checkout/Order API.
2. Order Service checks idempotency and persists the checkout intent in `RECEIVED` state.
3. Order Service fetches prices/snapshots via Catalog API or cached data per freshness policy.
4. Order Service sends a `ReserveInventory` command to Inventory Service.
5. Inventory Service creates an idempotent reservation and returns the result or emits `ReservationCreated`.
6. Order Service creates the `PENDING_PAYMENT` order and payment intent.
7. Payment Service calls the provider with a stable idempotency key.
8. `PaymentAuthorized`/`PaymentFailed` events are published via outbox.
9. Order Service updates state; when payment succeeds, the order becomes `CONFIRMED`.
10. Inventory retains the reservation or commits deduction per business policy.
11. The `OrderConfirmed` event triggers Notification Service.
12. Services retry and reconcile steps with unknown outcomes.

This flow is a distributed workflow. No automatic ACID transaction spans Order DB, Inventory DB, Payment DB, and external providers. You need a saga or state machine, outbox/inbox, idempotency, and compensation handling.

### Simple State Diagram

~~~text
RECEIVED
   |
   v
VALIDATING
   |
   v
RESERVATION_PENDING
   |
   v
PAYMENT_PENDING
   |                |               timeout/unknown
   v               v
CONFIRMED        PAYMENT_UNKNOWN
   |               |
   v               +--> reconcile provider
FULFILLMENT        |
                   +--> CONFIRMED / PAYMENT_FAILED
~~~

If payment fails, the workflow transitions to `PAYMENT_FAILED` and issues a reservation release command. If the reservation has already expired, consumers must handle the release result idempotently. Exact states must be domain-driven rather than driven solely by HTTP errors.

## 4. Holding Requirements Constant When Comparing

A fair comparison uses the same traceability table:

| Requirement | Modular Monolith | Microservices |
| --- | --- | --- |
| Customer authentication | Security module / gateway | Gateway + identity/customer contract |
| View products | Catalog module | Catalog Service |
| Idempotent order creation | Order DB unique key | Order Service DB unique key |
| Reserve inventory | Inventory module transaction/workflow | Inventory API/command + reservation |
| Payment | Payment adapter + payment state | Payment Service + provider adapter |
| Price/name snapshot | Order snapshot | Order snapshot received via contract |
| Order status | Order module query | Order API/read model |
| Notification | Outbox + worker/module | Event broker + Notification Service |
| Retry/reconciliation | In-app jobs/workers or processes | Per-service consumers/workers |
| Audit | Audit table/outbox | Cross-service event/audit ownership |
| SLO | App-level + module metrics | Journey SLO + per-service SLO |
| Security | App identity/roles + external provider | Service identity, scopes, network policy |
| Backup/restore | DB/app recovery | Multiple stores and event recovery |

Do not assume microservices can skip idempotency or that a modular monolith can skip observability. Both options must uphold the same business invariants.

## 5. Comparing Transaction Boundaries and Consistency

### Modular Monolith

Advantages:
- Can update `Order` and `OrderLine` in a single database transaction.
- Can keep reservation records and order state in the same DB when ownership aligns.
- Internal queries require no network hops.
- Can use foreign keys and constraints within DB scope.
- Easy to reconcile related data when everything resides in the same application/database.

Costs/Risks:
- One database/schema can become a contention point.
- Module boundaries can erode if teams access each other's tables directly.
- Long transactions can hold locks and increase latency.
- A single process or thread-pool failure can affect multiple modules.
- Database and application scaling may be harder to tune separately.

### Microservices

Advantages:
- Each service maintains local invariants in its own DB.
- Data owners and access permissions are explicit.
- Services can optimize storage and scaling independently.
- Some failures can be isolated at runtime boundaries.

Costs/Risks:
- No atomic transactions across multiple DBs by default.
- Eventual consistency and intermediate states must be accepted and designed for.
- Retries, duplicates, out-of-order messages, and timeouts are normal.
- Reconciliation and sagas increase code and operational complexity.
- Shared dependencies like brokers, gateways, or cloud databases can still create shared blast radius.

**Do not compare "simple transactions" against "eventual consistency" as free choices.** Identify which business invariants require strong consistency and which allow asynchronous processing.

## 6. Comparing Latency and Network Hops

In a modular monolith, calls between modules are typically in-process method/interface calls. In microservices, boundaries add network hops, serialization, connection management, and timeouts.

Example synchronous checkout:
- Gateway → Checkout/Order.
- Order → Catalog.
- Order → Inventory.
- Order → Payment.

If each hop adds 10–30 ms, total latency can grow significantly, especially for sequential calls. Parallel calls can lower latency but complicate failure handling and concurrency.

| Factor | Modular Monolith | Microservices |
| --- | --- | --- |
| Module call | In-process | Network/API across services |
| Serialization | May not be needed | Usually required |
| Timeouts | Mostly DB/provider | Every remote dependency |
| Partial failure | Fewer internal boundaries | Must be handled at every hop |
| Tracing | Can trace in-process | Requires distributed tracing |
| Retries | Typically DB/job/provider | Must avoid retry amplification |
| Latency budget | Fewer internal hops | Budget split across services/dependencies |

Do not assume microservices are always slower. Caching, independent scaling, query tuning, and reduced shared-process contention can improve latency. Benchmark with realistic workload mixes and identical SLOs.

## 7. Comparing Scalability and Capacity

Assuming 1,000 product reads/s and 80 checkouts/s, Catalog has significantly higher read load than checkout transactions.

### Modular Monolith

If all modules run in one deployment:
- Scaling app replicas duplicates Order, Payment adapter, and Notification code even when only Catalog needs more CPU.
- Read workers/caches or separate process profiles can still be split from the same codebase.
- A shared database may face heavy read load; requires indexing, read replicas/caches, and connection management.
- Must measure whether scaling the whole app increases connection pools and memory baseline.

### Microservices

- Catalog can scale from 3 to 15 replicas.
- Order can remain at 4 replicas.
- Payment adapter can scale with concurrency while respecting provider quotas.
- Notification worker scales with queue lag.
- Inventory scales with reservation throughput and DB capacity.

However, adding replicas does not increase capacity if the DB, broker, or provider is the bottleneck. HPA/KEDA needs suitable metrics, and max replicas must align with downstream capacity.

### Illustrative Baseline Process Cost

Suppose the modular monolith runs 5 replicas, each with a 700 MiB baseline:

~~~text
5 × 700 MiB = 3,500 MiB
~~~

If microservices have 5 services, each with 3 replicas and a 300 MiB baseline:

~~~text
5 × 3 × 300 MiB = 4,500 MiB
~~~

These are illustrative assumptions. Reality depends on JVM, heap, sidecars, caches, runtimes, replica counts, workloads, and configuration. You cannot conclude microservices always consume more RAM from this example alone; measure actual artifact baselines.

## 8. Comparing Failure Isolation

### Modular Monolith

- A module can throw an exception and have it handled at the use-case boundary.
- A memory leak or CPU loop can impact the entire process.
- A shared thread pool or connection pool can be exhausted by one module.
- A faulty deployment can affect the entire application.
- Bulkhead executors, bounded queues, and separate batch processes can provide partial isolation.

### Microservices

- A Catalog failure does not necessarily stop the Payment process.
- However, if Order calls Catalog synchronously, timeouts can still fail Checkout.
- Unbounded retries can propagate failures downstream.
- Shared brokers/databases/gateways remain common failure points.
- Producer/consumer version mismatches can cause post-deploy failures.
- SREs must observe and manage multiple failure domains.

Evaluate the **blast radius of business journeys**, not merely the count of surviving processes. A healthy Payment microservice cannot complete Checkout if the provider is down. A modular monolith can continue serving Catalog even when the Payment provider fails if workflows are designed properly.

## 9. Comparing Ownership and Release Velocity

### Modular Monolith

One or more teams can own separate modules while deploying a single artifact. When shared releases cause waiting, code-level module autonomy does not translate into deploy autonomy.

Coupling can be reduced via:
- Explicit module APIs.
- Per-module builds/tests.
- Architecture tests.
- Code ownership and review rules.
- Feature flags.
- Backward-compatible schema changes.

Yet with a single production artifact, any change still passes through the same release pipeline and may carry a wide regression scope.

### Microservices

Each team can:
- Build separate artifacts.
- Choose release timing.
- Roll back or fix forward independently.
- Scale independently.
- Maintain separate SLOs and on-call rotations.

In exchange, teams must manage consumer contracts. Breaking changes can force multi-team coordination and erode autonomy benefits.

| Metric | How to Compare |
| --- | --- |
| Lead time | Merge to production under the same definition |
| Deployment frequency | By deployable unit and outcome |
| Coordinated release ratio | Share of changes forced to wait on another service |
| Consumer migration time | Time required for consumers to upgrade |
| Change failure rate | Deploys causing errors/rollbacks under uniform rules |
| MTTR | Recovery time after faulty changes |
| On-call effort | Operational hours per team/service |
| Contract incidents | Failures caused by producer/consumer mismatch |

Do not treat a higher deployment count as automatic proof that microservices are better. Combine it with defect rates, SLOs, and product value.

## 10. Comparing Testing Strategies

### Modular Monolith

- Domain/application unit tests per module.
- Spring slice/component tests.
- Architecture tests enforcing module boundaries.
- Integration tests against DB and broker.
- In-process E2E tests for critical use cases.
- Relatively direct transaction and migration testing.

### Microservices

- Per-service unit/component tests.
- Consumer-driven contract tests.
- Provider verification.
- Schema compatibility tests.
- Integration tests with separate DBs/brokers.
- Cross-service E2E tests.
- Failure injection: timeouts, duplicate events, out-of-order messages, unavailable providers.
- Replay/DLQ tests and reconciliation tests.

| Risk | Modular Monolith | Microservices |
| --- | --- | --- |
| Wrong module import | Architecture tests | API/contract + dependency policy |
| Wrong DB schema | Migration integration tests | Per-owner migration + compatibility |
| API mismatch | Module API/component tests | Contract/provider verification |
| Event decoding error | Integration tests | Schema registry + consumer tests |
| Network timeout | External adapter tests | Per-hop timeout/failure injection |
| Duplicate side effect | Idempotency tests | Idempotency + outbox/inbox |
| Version rollback | App/schema compatibility | Producer-consumer compatibility matrix |

Microservices cannot rely solely on unit tests; modular monoliths should not rely solely on one massive E2E suite. Choose tests based on boundaries and failure modes.

## 11. Comparing Observability and Incident Response

Both options need logs, metrics, traces, dashboards, and alerts. The difference lies in correlation scope and ownership.

Modular Monolith:
- Traces can show modules/use cases within a single process.
- Per-module metrics require naming/tagging conventions.
- One process and one artifact make version identification straightforward.
- Incidents focus on one runtime, though a module bug can affect the whole app.

Microservices:
- Traces must span gateway, Order, Catalog, Inventory, Payment, and broker.
- Require correlation IDs, trace context, and event causation IDs.
- Dashboards per service and per journey.
- Each service needs an owner/on-call rotation.
- Incidents may require multi-team investigation.
- Log/trace volume and retention costs can increase.

Never log full sensitive payloads just for debugging convenience. Use structured logs, error codes, correlation IDs, and data minimization. Observability is an ownership cost for both options, especially in distributed systems.

## 12. Comparing Security and Data Governance

Modular Monolith:
- Can use a unified application identity and authorization layer.
- Modules must still enforce data access and business action permissions.
- A vulnerability inside the process can have a broad blast radius.
- Centralized secrets/config are simpler to manage but still need internal separation of privileges.

Microservices:
- Each service requires service identity, authentication, and authorization.
- Tenant/user context must be propagated securely.
- Network policies and secret/certificate lifecycles are more complex.
- Data classification and retention must be enforced per store.
- API/event payloads can create additional copies of sensitive data.
- Audits and access reviews span multiple owners.

Splitting services can improve security isolation if service identities and permissions are designed properly. If all services share admin credentials and can read every database, isolation benefits exist only on paper.

## 13. Comparing Development and Operational Costs

Costs to account for in both options:
- Domain analysis and module/service boundary design.
- Build/test/CI/CD.
- Runtime CPU/RAM/storage/network.
- Databases, caches, brokers, and backups.
- Observability and alerting.
- Security, patching, secrets, and audits.
- QA, integration tests, and test data.
- On-call, incident response, and runbooks.
- Migration, training, and onboarding.
- Coordination, API/event governance, and release support.

Microservices typically add:
- More runtime baselines.
- More deployable artifacts.
- Service discovery/gateway/network policies.
- Data consistency, outbox, sagas, reconciliation.
- Distributed tracing and contract compatibility.
- Multiple databases/stores or logical owners.
- More on-call boundaries.

Modular monoliths typically add pressure from:
- Shared release trains.
- Broad regression scope.
- Scaling the entire app when workloads are uneven.
- Module ownership erosion via shared code/databases.
- Single process failures affecting multiple capabilities.

Never assume modular monolith costs are zero or that microservices always cost a fixed percentage more. Use project data and calculate under the same scope.

## 14. Three-Year TCO Example With Illustrative Assumptions

Suppose we compare both options over 36 months, in million VND:

| Line Item | Modular Monolith | Microservices |
| --- | ---: | ---: |
| Initial build/migration | 1,500 | 3,200 |
| Monthly runtime/database/network | 180 | 260 |
| Monthly platform/observability | 35 | 85 |
| Monthly maintenance/on-call allocation | 220 | 290 |
| Monthly testing/security/coordination | 70 | 110 |

Calculate recurring operational cost:

~~~text
Modular monthly = 180 + 35 + 220 + 70
                = 505 million VND

Microservices monthly = 260 + 85 + 290 + 110
                      = 745 million VND
~~~

Three-year TCO, undiscounted and excluding incidents/benefits:

~~~text
TCO_modular = 1,500 + 36 × 505
            = 19,680 million VND

TCO_microservices = 3,200 + 36 × 745
                  = 30,020 million VND
~~~

The illustrative difference is 10,340 million VND over three years. This does not mean microservices are not worth using. Microservices must generate commensurate business value or risk reduction, such as:
- Independent Catalog scaling saves money by avoiding replicating the whole application.
- Independent team releases ship critical features earlier.
- Payment isolation better protects checkout during provider incidents.
- Reduced blast radius or meeting distinct security/availability requirements.

These numbers are only an exercise calculation. Real projects must include full staffing costs, discounting, traffic growth, incident costs, opportunity costs, and uncertainty.

## 15. Quantifying the Economic Benefit of Autonomy

Suppose there are 30 small changes per month. In a modular monolith, 40% wait on a shared release for an average of 4 days. If microservices cut waiting time to 1 day, elapsed time saved is:

~~~text
Affected changes = 30 × 40% = 12
Saved elapsed days = 12 × (4 - 1) = 36 change-days/month
~~~

36 change-days are not 36 engineering workdays saved. To convert this into financial value, identify what earlier delivery produces:
- Reduced time customers experience defects.
- Shipping features ahead of a business milestone.
- Attributable conversion or revenue gains.
- Reduced actual coordination/handoff effort.
- Fewer incidents caused by large batch releases.

Without evidence of business value, record this as a time/flow benefit rather than arbitrarily adding it to revenue.

### Blast Radius Reduction Benefit

You can measure the number of services/customers/transactions affected per incident, along with detection and recovery times. Yet do not assume microservices always shrink blast radius: shared brokers/databases or retry storms can spread failures wider.

## 16. Trade-Off Matrix for the Same Requirement

| Criterion | Modular Monolith | Microservices |
| --- | --- | --- |
| Initial delivery speed | Usually faster | Higher platform/contract setup cost |
| Independent builds | Possible per module | Per service |
| Independent deploys | Limited if shared artifact | Can be high |
| Checkout transactions | Easy to keep inside DB boundary | Needs saga/state machine if distributed |
| Consistency | Can be strong inside DB | Often eventual across services |
| Internal latency | Fewer network hops | Includes serialization/network |
| Catalog scaling | Scale whole app or split worker | Scale Catalog separately |
| Failure isolation | Shared process has wider blast radius | Separate boundaries, though dependencies still propagate failures |
| Contract governance | Internal module APIs | Cross-team API/event contracts |
| Observability | Fewer runtime units | Distributed traces and multiple dashboards |
| Security | More centralized identity | Distributed service identities and policies |
| On-call | Fewer service owner boundaries | More services/rotations |
| Testing | Easy local transaction tests | More compatibility/failure tests |
| Initial TCO | Usually lower | Usually higher |
| Long-term autonomy | Depends on module/release discipline | Can be high with good contracts |

No option wins outright from the table alone. Assign weights according to the organization's actual priorities.

## 17. Decision-Making Process

### Step 1: Lock Requirements and Constraints

Document:
- Use cases and business invariants.
- Traffic mix, peaks, and growth.
- SLOs, RTO/RPO, and failure scenarios.
- Security, privacy, and data retention.
- Teams, ownership, and release cadence.
- External systems, quotas, and dependencies.

### Step 2: Design Both Options

For each option, diagram:
- Component/module/service boundaries.
- Data ownership.
- Request/event flows.
- Transactions/workflows.
- Build/deploy units.
- Failure domains.
- Observability and security.

Keep functional scope and SLOs identical.

### Step 3: Stress-Test Hard Use Cases

Do not diagram only the happy path. Verify:
- Payment times out after the provider already charged.
- Inventory reservation succeeds but the event is lost.
- Client sends retries.
- Catalog changes price after order creation.
- Notification provider goes down.
- Database or node fails.
- One service deploys a new version while consumers remain on old versions.

### Step 4: Estimate TCO and Benefits

Account for migration, runtime, platform, labor, testing, security, data, on-call, and coordination. Quantify benefits from release waiting times, scaling, failure isolation, and evidenced business outcomes.

### Step 5: Sensitivity Analysis

Vary assumptions:
- Number of teams and release frequency.
- Catalog traffic relative to checkout.
- Number of cross-domain transactions.
- Cost per service runtime.
- Platform maturity level.
- Number of consumers and compatibility window length.
- Growth and incident costs.

### Step 6: Choose an Option and Record Revisit Triggers

The decision must state:
- Rationale for selection.
- Accepted trade-offs.
- Residual risks.
- Tracked metrics.
- Thresholds that trigger revisiting the architecture.
- Transition path if assumptions change.

## 18. Decision Support Scorecard

Each option can be scored from 1 to 5 with weights. Illustrative weights:

| Criterion | Weight |
| --- | ---: |
| Satisfying business requirements and invariants | 20% |
| SLOs, latency, and reliability | 15% |
| Modifiability / release autonomy | 15% |
| Scaling / capacity efficiency | 10% |
| Data ownership and consistency | 10% |
| Security and compliance | 10% |
| Three-year TCO | 15% |
| Team/platform capability | 5% |

Total score:

~~~text
Weighted score = SUM(score_i × weight_i)
~~~

A scorecard is only a discussion aid. If a modular monolith scores higher overall but violates a mandatory security isolation requirement, you cannot use the total score to override that constraint. Distinguish:
- **Hard constraints:** must be satisfied.
- **Weighted preferences:** can be traded off.
- **Unknowns:** require benchmarking/piloting before concluding.

## 19. Example Conditional Conclusion

Given the stated assumptions, a modular monolith may be a sensible initial choice if:
- The team is still small and can coordinate releases.
- Order/Inventory/Payment domains are still changing frequently.
- Transactions and consistency are top priorities.
- Platform/on-call maturity for multiple services is not yet established.
- Catalog can first be optimized with caching, read replicas, or separate workers.

Microservices may be justified if:
- Catalog truly requires large independent scaling and has clear data ownership.
- Payment needs separate security/availability boundaries and a dedicated team owner.
- Asynchronous Notification workloads have distinct operational needs.
- Teams require frequent independent releases with data proving release coupling.
- The organization has sufficient contract testing, observability, CI/CD, and SRE maturity.

A third option is **hybrid**: keep Order/Checkout/Inventory in a modular monolith initially, extract Catalog or Notification once evidenced, and later evaluate Payment for compliance/provider isolation needs. Hybrid is not mandatory for the exercise, but it is worth considering when both extremes carry heavy trade-offs.

## 20. Writing an Architecture Decision Record (ADR)

A good ADR should record:

~~~text
Title:
  Choose modular monolith or microservices for checkout

Context:
  Business scope, traffic, SLO, team, constraints.

Options:
  A. Modular monolith
  B. Microservices
  C. Hybrid (if considered)

Decision:
  Selected option and reasons.

Consequences:
  Benefits, costs, risks and accepted trade-offs.

Evidence:
  Benchmarks, forecasts, cost model, dependency map.

Operational plan:
  Build, deploy, monitoring, on-call, backup, rollback.

Revisit triggers:
  Measurable conditions that would change the decision.
~~~

Example triggers to consider extracting Catalog:
- Share of Catalog releases blocked by shared releases exceeds an agreed threshold over multiple cycles.
- Cost of scaling the entire application significantly exceeds running Catalog separately.
- Catalog has a sufficiently clear team owner and data boundary.
- Consumer contracts are stable with tests and a migration plan.
- The platform can operate the new service.

Do not apply an arbitrary threshold number across all projects. Set thresholds after measuring baselines and analyzing costs.

## 21. Verification Plan via Prototype/Pilot

When data is insufficient, build a small prototype for the same use case or a well-bounded capability:
1. Build a vertical slice inside the modular monolith.
2. Measure build/test times, latency, resource baseline, and effort.
3. Create an equivalent service boundary for that capability.
4. Run the same workload and data shape.
5. Measure network latency, failure handling, scaling, and observability overhead.
6. Estimate contract, deployment, and on-call effort.
7. Compare results and document gaps between prototype and production.
8. Decide whether to proceed with extraction or keep as a module.

The prototype must be representative. A benchmark calling an empty endpoint does not prove checkout handling with payments, DBs, and retries.

### Success Criteria

- Both options pass the same business tests.
- Meet SLOs under the same workload.
- Runtime and platform costs are recorded.
- Failure tests cover payment timeouts/duplicates.
- Build/test/deploy effort is measured.
- On-call and incident ownership models are defined.
- TCO is calculated over the same horizon.
- Conclusion and revisit triggers are documented.

## 22. Common Reasoning Errors

**Comparing different scopes:** evaluating microservices with caching/better scaling while the monolith lacks equivalent caching or indexing. Keep requirements and conditions identical.

**Assuming a modular monolith means spaghetti code:** module boundaries can be enforced with architecture tests and clear ownership.

**Assuming microservices always deploy independently:** breaking contracts, shared DBs, or coordinated migrations can force synchronized releases.

**Ignoring distributed transactions:** splitting Order/Inventory/Payment without designing reservations, sagas, idempotency, and reconciliation.

**Counting only the cloud bill:** omitting labor, on-call, testing, security, incidents, and coordination.

**Assuming every service needs a separate physical database:** logical ownership can run on a shared cluster if isolation and capacity requirements are met.

**Using service count as a success metric:** deployable units increase while lead time/SLO/TCO may worsen.

**Treating deployment frequency as the sole benefit:** deploying more often means little if defects rise or business outcomes do not improve.

**Ignoring platform maturity:** microservices require pipelines, observability, security, catalogs, runbooks, and on-call.

**Omitting migration/dual-run costs:** transition and parallel-run phases can dominate the business case.

**Omitting decision-reversal conditions:** turning architecture into fixed dogma rather than a testable hypothesis.

## 23. Comparison Completion Checklist

- [ ] Both options solve the exact same business requirements.
- [ ] Same traffic, SLO, security, and retention assumptions.
- [ ] Diagrams of components/modules/services and request/event flows.
- [ ] Data ownership and transaction boundaries defined.
- [ ] Idempotency, timeout, retry, and duplicate handling addressed.
- [ ] Consistency and intermediate states described.
- [ ] Latency/network hops and failure modes compared.
- [ ] Scaling/capacity analysis including dependency bottlenecks.
- [ ] Build, test, deployment, and release coordination addressed.
- [ ] Observability, on-call, backup, and recovery covered.
- [ ] TCO over the same horizon and assumptions.
- [ ] Autonomy/scale/failure isolation benefits measured.
- [ ] Sensitivity analysis included.
- [ ] Hard constraints and weighted preferences distinguished.
- [ ] Final choice, trade-offs, and risk register documented.
- [ ] Revisit triggers and pilot plan included if uncertainty remains.

## 24. Practical Exercise

A team needs to build the checkout capability for a retail platform with the requirements from Section 1. Submit a design report containing:

1. Modular monolith diagram showing modules and public interfaces.
2. Microservices diagram showing service boundaries, databases, and broker.
3. Sequence diagrams for checkout success, payment failure, and payment timeout/unknown.
4. Data models and transaction boundaries for each option.
5. Minimal API/event contracts across boundaries.
6. Approach to protecting idempotency and preventing double charges.
7. Approach to holding reservations and releasing them on workflow failure.
8. Test strategy: unit, architecture, contract, integration, E2E, and failure tests.
9. Capacity estimates for 1,000 product reads/s and 80 checkouts/s.
10. Three-year TCO with stated assumptions.
11. Trade-off table covering autonomy, consistency, latency, scaling, security, and operations.
12. Final decision, rationale, accepted risks, and revisit triggers.

The report must clearly answer:
- Where do the two options differ while still meeting the same requirements?
- Which parts of microservices create real value?
- Which parts merely shift cost from code to operations/coordination?
- If choosing a modular monolith today, which data and module boundaries enable splitting later?
- If choosing microservices today, which teams/platforms hold responsibility and how is release compatibility ensured?

### Exercise Self-Assessment Criteria

| Criterion | Required Evidence |
| --- | --- |
| Equivalent requirements | Traceability from every requirement to the design |
| Clear boundaries | Owners, interfaces, and data ownership |
| Business correctness | Sequence/state diagrams and invariants |
| Distributed failures | Timeouts, retries, duplicates, compensation |
| SLO/capacity | Workload, benchmark assumptions, and bottlenecks |
| TCO | Cost model, horizon, and sensitivity |
| Team autonomy | Release dependencies and ownership model |
| Decision | ADR with trade-offs and revisit triggers |

## Conclusion

Comparing a modular monolith against microservices is meaningful only when both options solve the exact same requirements, SLOs, and constraints. A modular monolith is generally simpler in transactions, networking, and operations; microservices can deliver benefits in deployment autonomy, scaling, and failure/data ownership when boundaries are genuinely independent. Both require modularity, testing, observability, security, and clear production accountability.

Good decisions are not based on trends or service counts. They rest on business invariants, load, domain boundaries, team capability, TCO, and experimental evidence. When data is insufficient, choose the lower-risk option, keep module boundaries clean, and record the exact conditions under which the architecture should evolve.