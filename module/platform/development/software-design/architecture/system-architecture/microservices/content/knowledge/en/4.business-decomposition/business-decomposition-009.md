# Distinguishing a Bounded Context from a Service Deployment Unit

## Lesson Objectives

When decomposing a system into Microservices, it is easy to hear the rule "every bounded context is one microservice". That rule can be a **starting point for thinking**, yet it is neither a definition nor a mandate of Domain-Driven Design (DDD). The two concepts answer **two different questions**:

- **Bounded context:** Within what scope do a business model, its terminology, and its rules hold consistent meaning?
- **Service deployment unit:** Which software artifact can be packaged, released, run, scaled, monitored, and recovered as a single operational unit?

A bounded context is a **semantic and model boundary**. A deployment unit is a **technical and operational boundary**. They should generally be aligned to support each other, yet they do not automatically correspond 1:1.

After this lesson, you will be able to:
- Define a bounded context and distinguish it from a subdomain, aggregate, module, and microservice.
- Explain why one bounded context may be deployed alongside other contexts or across multiple processes/components.
- Identify business boundaries before selecting packaging, repository, and deployment topologies.
- Evaluate a service-extraction decision based on autonomy, data ownership, scaling needs, transactions, and distributed overhead.
- Avoid turning an ill-defined business model into a tightly coupled distributed system.

## 1. Two Kinds of Boundaries Coexisting in Architecture

Imagine an e-commerce platform with product catalog, ordering, warehouse, payments, and shipping functions.

At the business level, the word "product" can carry several meanings:

- Merchandising views a product as descriptions, images, attributes, and publication status.
- Sales cares about which products can be ordered, locked prices, and promotion conditions.
- Warehouse cares about SKUs, bin locations, available stock, and reserved quantities.
- Shipping cares about weight, dimensions, and handling constraints.

Forcing everything into one shared `Product` class across all features quickly causes field and rule conflicts. This is a **business modeling** problem. DDD helps identify bounded contexts such as Catalog, Ordering, Inventory, and Shipping, each with a model tailored to its needs.

Only after identifying these boundaries does the team weigh **deployment**:

- Package all four contexts inside one modular monolith application.
- Deploy each context as an independent service.
- Temporarily deploy Catalog and Pricing together as one unit, while deploying Ordering and Inventory separately.
- Deploy a single context via separate API, worker, and event-processor executables while governing one shared model, business responsibility, and consistent rule set.

Different deployment choices do not alter what "product" means inside each context.

~~~text
BUSINESS MODEL VIEW
+----------------+  +----------------+  +----------------+
| Catalog        |  | Ordering       |  | Inventory      |
| Product        |  | OrderLine      |  | StockItem      |
| attributes     |  | price snapshot |  | available qty  |
+----------------+  +----------------+  +----------------+
           Bounded context boundaries

DEPLOYMENT VIEW (one option)
+---------------------------------------------------------+
| Spring Boot app: modular monolith                       |
| [Catalog module] [Ordering module] [Inventory module]   |
+---------------------------------------------------------+
            One artifact / one deploy schedule

DEPLOYMENT VIEW (another option)
+----------------+  +----------------+  +----------------+
| Catalog API    |  | Ordering API   |  | Inventory API  |
| Deploy A       |  | Deploy B       |  | Deploy C       |
+----------------+  +----------------+  +----------------+
          Independently deployable units
~~~

**Core point:** the number of bounded contexts reflects differences in business models; the number of deployment units reflects choices in code organization, runtime, ownership, and operations. Never derive one number mechanically from the other.

## 2. What Is a Bounded Context?

In Domain-Driven Design, a **bounded context** defines the boundary within which a domain model and ubiquitous language carry consistent meaning. Inside the context, words, rules, relationships, and business invariants must follow one model agreed upon by business practitioners and developers.

Example of "Order":
- In Ordering, `Order` is a customer purchase request containing line items, locked prices, and placement status.
- In Fulfillment, `Order` may be modeled as a fulfillment instruction, parcel allocation priority, and picking progress.
- In Billing, an order matters in terms of payment obligations, invoices, and reconciliation.

Despite sharing the same real-world noun, contexts can have distinct **entities, value objects, behaviors, states, and lifecycles**. This boundary keeps any single model from carrying every possible meaning of a word.

### 2.1. What Does a Bounded Context Encompass?

A bounded context defines:
1. **Ubiquitous language:** which terms are used and what they mean.
2. **Model and rules:** which entities, value objects, aggregates, domain services, and invariants sit in scope.
3. **Responsibilities:** which business behaviors the context executes and decides.
4. **Contracts with other contexts:** data, commands, events, APIs, and semantic translations.
5. **Model ownership:** which team or person owns explaining and evolving the rules.

A bounded context is **not defined** by directory names, hostnames, database tables, Git repositories, Docker containers, or Kubernetes pod counts. Those mechanisms can help enforce boundaries, but they do not create semantic boundaries if models remain entangled.

### 2.2. Bounded Context Is Not Subdomain

A **subdomain** is part of the business problem space—such as catalog management, inventory management, or payment operations. It answers: what kind of problem must the organization solve?

A **bounded context** is the boundary where a model is applied to solve a problem scope: it answers which model applies, with what semantics and contracts.

One subdomain may yield one bounded context, multiple bounded contexts, or be modeled differently depending on complexity and need. Conversely, one bounded context may support multiple related activities of a subdomain when they share a sufficiently cohesive language and model.

Never mistake a department list or UI navigation menu for a complete bounded context map.

### 2.3. Bounded Context Is Not Aggregate

An **aggregate** is a consistency and data-access boundary inside a domain model, typically centered around an aggregate root. For example, Ordering may contain an `Order` aggregate enforcing order status transition rules.

One bounded context typically holds multiple aggregates, domain services, and value objects. The heuristic "one aggregate per microservice" routinely produces overly granular services, turning business flows into chains of network calls and distributed transactions.

### 2.4. Bounded Context Is Not a Development Team

Model boundaries usually benefit from clear ownership; one team can own one or several contexts. Yet context count does not have to equal team count. Organizational structure helps operate boundaries rather than replacing domain discovery.

## 3. What Is a Service Deployment Unit?

A **deployment unit** is a software artifact with a defined release and operational lifecycle: building an artifact, configuring, releasing, rolling back, restarting, scaling, and monitoring.

In Microservices, each service typically enjoys relative deployment independence alongside clear business responsibility. For example:
- `ordering-service` builds into a container image.
- Has its own CI/CD pipeline and release cadence.
- Has dedicated configuration, health checks, metrics, logs, and alerts.
- Has independent scaling, rollback, and resource limits.
- Exposes APIs or event contracts for other services to interact with.

A deployment unit may be a Spring Boot JAR, container image, serverless function, worker, or coordinated set of processes sharing a release. In discussions, specify clearly **which unit deploys independently**.

### 3.1. One Deployment Is Not One Runtime Instance

Suppose a Spring Boot service runs across 5 pods:

~~~text
               Load Balancer
                    |
            +-------+-------+
            |       |       |
          Pod 1   Pod 2   Pod 3
          Pod 4   Pod 5
         Same image, same service identity
~~~

Five pods are five instances, not five bounded contexts. Scaling replicas of the same artifact does not create five distinct microservices.

Likewise, a Kubernetes Deployment or executable binary is an operational construct; it says nothing by itself about the business scope of the model inside.

### 3.2. What Does Independent Deployment Mean?

A service is independently deployable when changes to it rarely force other units to release simultaneously to keep the system working properly. Achieving this requires:
- Backward- and forward-compatible API/event contracts between versions.
- Sufficiently independent data boundaries and ownership.
- Safe database migration practices, such as expand/contract for schema changes.
- Observability, rollback capability, and graceful handling when peers are slow or unavailable.
- Avoiding shared internal domain model libraries that force lockstep upgrades across services.

Splitting a program into three JARs while always deploying all three together **does not** deliver Microservices independence.

## 4. Direct Comparison of the Two Concepts

| Question | Bounded context | Service deployment unit |
| --- | --- | --- |
| Which layer? | Domain design, modeling, and semantics | Runtime, packaging, and operations |
| Primary purpose | Prevent meaning conflicts; protect domain rules | Release, scale, isolate, and manage lifecycle |
| How boundaries are discovered | Differences in vocabulary, responsibilities, rules, invariants, and interactions | Release cadence, load, availability, team, infra, and cost needs |
| Example artifacts | Catalog, Ordering, Inventory with distinct models | `catalog-api.jar`, `ordering-worker` image, `payment-service` |
| Requires network to interact? | No: contexts can share a process | Yes across separate deployments; no within the same deployment |
| Changing one forces changing the other? | No | No |
| Must own a separate DB? | Must own explicit logic and data rules; not necessarily separate physical DB | May choose dedicated database for autonomy; details depend on architecture |
| How many is "right"? | Discovered from the domain model | Chosen from operational needs |
| Typical mistake | Sharing one domain model across all meanings | Splitting into many services yet deploying in lockstep |

These two boundaries form **two relatively independent design axes**. Aligning them reduces coupling; forcing them to match blindly regardless of context can build an expensive system.

## 5. Ways to Map Bounded Contexts to Deployment Units

### 5.1. One Bounded Context → One Independent Service

This pattern is commonly recommended when domain boundaries are clear, the owning team is capable, data can be managed independently, and release cadences differ.

~~~text
[Catalog BC]  ----> [catalog-service]
[Ordering BC] ----> [ordering-service]
[Inventory BC]----> [inventory-service]
~~~

**Advantages:**
- Easy to align one model owner with one service owner.
- Domain rules and data face minimal direct interference from elsewhere.
- Can version, deploy, scale, and observe per capability.
- Clearer accountability during incidents.

**Costs and limits:**
- Cross-context interactions become network calls.
- Cross-domain workflows require consistency, idempotency, and partial-failure design.
- Multiplies pipelines, configs, alerts, and infrastructure.
- Risk of premature extraction while model understanding is still shifting.

**Takeaway for this case:** a 1:1 mapping is a convenient option under the right conditions, **not a prerequisite for recognizing a bounded context**.

### 5.2. Multiple Bounded Contexts → One Deployment Unit

A modular monolith can host multiple contexts with explicit packages/modules and APIs:

~~~text
                    One deployable
+----------------------------------------------------+
| shop-application.jar                               |
|                                                    |
| +----------------+ +----------------+             |
| | Catalog BC     | | Pricing BC     |             |
| | own model      | | own model      |             |
| +----------------+ +----------------+             |
|                                                    |
| +----------------+ +----------------+             |
| | Ordering BC    | | Inventory BC   |             |
| | own model      | | own model      |             |
| +----------------+ +----------------+             |
+----------------------------------------------------+
                     One pipeline
~~~

Conditions for this approach to work well:
- Contexts do not promiscuously share entities and tables.
- Modules expose explicit public APIs; other modules never access internal repositories directly.
- Automated tests enforce dependency boundaries.
- Clear rule and data ownership despite sharing a repository.
- Contexts share a similar release cadence so one deployment causes little friction.

**Pros:** fast in-process calls; simpler local transactions where business scope permits; low operational overhead; easy boundary refactoring while products evolve.

**Cons:** shared release schedule, resource envelope, and fault isolation. If one context needs hourly deploys or vastly different scaling, consider splitting deployments.

**Important:** placing multiple contexts in one deployment does not mean collapsing them into one model. They remain distinct bounded contexts whenever separate languages and rules are actively preserved.

### 5.3. One Bounded Context → Multiple Deployment Components

Sometimes a single business model requires multiple runtime processes or scaling profiles:

~~~text
                     Ordering BC
               One model and one owner
                          |
        +-----------------+-------------------+
        |                 |                   |
  ordering-api      order-worker        order-projector
  handles commands  background jobs     updates read models
  Deploy A          Deploy B            Deploy C
~~~

All three components can serve the **same Ordering bounded context** while having different resource profiles, latency requirements, or trigger mechanisms. They must maintain clear agreement on domain rule ownership, states, and data schemas.

Distinguish two situations:

1. **Multiple components/processes of one logical service:** e.g., an API and worker sharing one model owned by one team, released coherently. These are not automatically separate independent microservices.
2. **Multiple true microservices within one context:** deployments may split for load or technology reasons, while avoiding splitting an atomic invariant across network boundaries unnecessarily. Such splits must be justified by operational needs and clear contracts.

If components begin developing genuinely independent languages, rules, and data, that may signal new bounded contexts emerging. Never assume that solely from container counts.

### 5.4. Many-to-Many Mappings and Evolution Over Time

In large systems, mappings shift across stages: initially multiple contexts inside a monolith, later extracting a context with unique scaling demands while others remain together. One context may run multiple workers or projectors without fracturing into dozens of business microservices.

Therefore, maintain the business boundary map **separately** from the runtime/deployment diagram. Changing deployment topology must never silently alter semantic contracts.

## 6. End-to-End Example: E-Commerce Platform

Suppose a business needs to:
- Create and publish a product catalog.
- Calculate prices by promotion rules and sales regions.
- Accept and confirm orders.
- Reserve stock and adjust available quantities.
- Collect payments, issue refunds, and reconcile.
- Pack parcels and track shipments.

### 6.1. Separate Semantics First

| Context | Prominent concepts | Owned rules | Do not confuse with |
| --- | --- | --- | --- |
| Catalog | Product, Category, Publication | Visibility and catalog publishing rules | Warehouse stock SKUs |
| Pricing | PriceQuote, DiscountPolicy | Quote calculation by policy | Locked price on an order line |
| Ordering | Order, OrderLine, OrderStatus | Order placement and status rules | Delivery shipment |
| Inventory | StockItem, Reservation | Never reserve past available stock | Product description |
| Payments | PaymentAttempt, Settlement, Refund | Capture and refund state | Order fulfillment status |
| Shipping | Shipment, Parcel, TrackingEvent | Delivery and tracking workflow | Payment status |

Names in this table represent **one illustrative model**, not a universal template. Validate against real business rules, event storming, domain experts, and change history.

For instance, Catalog's `Product` holds `title`, `description`, and `categories`. Ordering's `OrderLine` holds `productId`, `displayNameSnapshot`, and `agreedPrice`. Both reference the same physical item while serving distinct business truths.

**Why store price snapshots in Ordering?** If Catalog or Pricing updates prices after purchase, `OrderLine` must never silently alter the committed price. Ordering persists the price and rules locked at checkout.

### 6.2. Cross-Context Interactions

An ordering flow might run as:

~~~text
Customer
    |
    v
Ordering  --(request price quote)-----> Pricing
    |                                     |
    |<--- PriceQuote (clear contract)-----+
    |
    +----(reserve SKU, quantity)--------> Inventory
    |<--- reservation result -------------+
    |
    +---- OrderPlaced event -------------> Payments / Shipping
    |
    +---- authoritative order state
~~~

This is a conceptual business diagram. Inside a monolith, arrows may be in-process API or service method calls. In Microservices, they may be HTTP/gRPC and messaging. **Context boundaries remain meaningful** in both cases.

Do not pass one shared entity object directly between Ordering and Payments; define public contracts carrying only the minimum data each side needs.

### 6.3. Two Deployment Options for the Same Model

**Option A — modular monolith**

~~~text
commerce-app.jar
  catalog/
  pricing/
  ordering/
  inventory/
  payments/
  shipping/
~~~

Everything runs in one application; code ownership per context remains enforced via internal interfaces and events. Fits small teams, frequent cross-domain changes, and when one pipeline satisfies delivery cadence.

**Option B — extract selected services**

~~~text
catalog-app.jar    → Catalog BC
commerce-app.jar   → Pricing + Ordering BC
stock-app.jar      → Inventory BC
payment-app.jar    → Payments BC
shipping-worker    → Shipping BC
~~~

This illustrates extracting Inventory and Payments for independent scaling, security, integration, or releases, while Pricing and Ordering share one deployable. Even when co-deployed, both contexts inside `commerce-app` must preserve their semantic boundary.

You cannot declare Option B superior to Option A merely because it produces more executables.

## 7. Context Map: How Do Semantic Boundaries Connect?

A **context map** describes relationships among bounded contexts and how models/languages translate at interaction points. It differs from an infrastructure topology diagram.

Example:

~~~text
[Catalog Context] --Published Product Contract--> [Ordering Context]
[Pricing Context] --Quote API-------------------> [Ordering Context]
[Ordering Context] --OrderConfirmed Event-------> [Shipping Context]
[External PSP] ----Anti-Corruption Adapter------> [Payments Context]
~~~

Each arrow represents a relationship between **models and contracts**. At deployment time, both ends may live in the same process or separate services.

Key DDD relationship patterns to recognize:

- **Upstream / Downstream:** upstream publishes data or capabilities consumed by downstream. Compatibility obligations and impact levels must be agreed upon.
- **Published Language:** using an agreed public exchange schema, typically versioned DTOs or event contracts.
- **Open Host Service:** upstream exposes a stable interface for multiple consumers instead of custom per-consumer integrations.
- **Anti-Corruption Layer (ACL):** downstream translates external models into internal ones, keeping external vocabulary and structures out of the domain model.
- **Conformist:** downstream accepts upstream's model when translation is impractical or unneeded, accepting the coupling.
- **Shared Kernel:** two contexts co-own an agreed subset of a model; apply cautiously because it creates change coupling.

You do not need every pattern in one system. What matters is **defining clear business meaning for cross-context communication**, even when implemented as an in-process method call.

## 8. Why Not Derive Service Boundaries Solely from Bounded Context Diagrams?

There are at least five reasons.

### 8.1. Semantic Boundaries Do Not Automatically Create Independent Deployment Needs

Catalog and Ordering have different models, yet if the same team develops them, releases them together, shares SLAs, and sees moderate load, splitting services may only add networking, observability, and distributed data overhead.

DDD identifies **semantically sound** boundaries. Microservices decisions must also prove sufficient operational payoff.

### 8.2. Transactions and Invariants May Be Torn Apart

Updating order status and holding stock may uphold specific invariants. Splitting services before clarifying invariants can force workflows into sagas, outboxes, retries, idempotency, and compensation.

Keeping two contexts in one deployment simplifies technical mechanics, yet **you must never treat a cross-context database transaction as inherently good business design**. Weigh data ownership and genuine cohesion. If extracted later, prepare contracts and migration strategies.

### 8.3. Teams and Ownership Remain Concentrated

Small organizations have limited engineering bandwidth. Splitting into dozens of services forces every engineer to manage extra alerts, deployments, schema migrations, security, operations, and distributed traces without sufficient on-call capacity.

Staying with a modular monolith while maintaining module owners and bounded context discipline reduces design debt cleanly.

### 8.4. Load Profiles Can Diverge Inside a Single Context

Inside Ordering, the order-confirmation API may be latency-sensitive while a background report-export worker is CPU-heavy. If those workloads contend for resources, the team can deploy the worker separately **even while it remains inside the Ordering context**.

Thus **workload boundaries** and **model boundaries** do not have to align 1:1.

### 8.5. Model Boundaries May Still Be Evolving

During early product discovery, terminology and business invariants shift frequently. Splitting prematurely into multiple services freezes unstable assumptions into hard-to-change APIs and data stores.

Refine bounded contexts in code and internal interfaces before paying distributed costs.

## 9. Finding Bounded Context Boundaries from Business Needs

Before debating service counts, map the domain.

### Step 1 — Gather Language and Processes

Interview domain experts, analyze use cases, workflows, and business events. Watch for words carrying different meanings across groups.

For example, "order completed" may mean order confirmed in Ordering, paid in Payments, or delivered in Shipping. Enforcing one shared `DONE` state breeds conditional logic and ambiguity.

### Step 2 — List Rules and Authoritative Decision Makers

For each rule, ask:
- Who owns changing this rule?
- Which data informs the decision?
- What must hold simultaneously in one transaction?
- Which state semantics are acceptable?
- When another context needs data, which truth does it need: latest state, locked snapshot, or an event?

For example, Pricing decides offered prices while Ordering holds the **agreed price** on the order. They exchange `PriceQuote` rather than sharing a `MutablePrice` entity.

### Step 3 — Group Rules into Cohesive Models

Cluster behaviors sharing vocabulary, lifecycles, invariants, and ownership. Flag spots where terminology clashes or rules stop fitting one model cleanly.

Never assume one UI page, one API endpoint, one database table, or one aggregate equals one bounded context.

### Step 4 — Draw the Context Map

Specify which context depends on which; who publishes contracts; which data is snapshot, reference, or replica; and who owns versioning and integration failures.

### Step 5 — Validate Against Real Changes

Inspect commits, tickets, and workflows:
- Do two areas routinely change together for the same rule?
- Is a term misunderstood or pulled into the wrong model?
- Does a Catalog change break Ordering invariants?
- Do two business groups maintain conflicting state definitions?

Changing both contexts together does not automatically prove boundaries are wrong: distinct contexts still integrate. Distinguish **valid contract dependency** from **internal model leakage**.

## 10. Choose Deployment Boundaries Afterward

The table below helps evaluate whether a context (or group of contexts) should become an independent service.

| Criterion | Keeping in one deployment is favorable when | Splitting deployment is worth considering when |
| --- | --- | --- |
| Release cadence | Parts release synchronously with little blocking | Independent teams routinely wait on joint releases |
| Ownership | Same team coordinates and tests easily | Independent owning teams with stable contracts |
| Load and resources | Similar scaling profiles | One workload has markedly distinct CPU/RAM/I/O or scaling needs |
| Reliability | Resource isolation in-process is acceptable | Failures in one area repeatedly disrupt critical paths |
| Data and transactions | Sync flows and invariants still need tight coordination | Clear data ownership and compatible consistency models |
| Security | Uniform data-access controls and policies | Distinct permission boundaries or specialized infrastructure required |
| Technology | One stack serves all workloads well | Genuinely divergent runtime technology requirements |
| Cost | Simple pipelines and monitoring bring major value | Autonomy/scale gains outweigh network, ops, and CI/CD overhead |

Good architectural choices rely on **measurable evidence**: lead time, release coupling, change failure rate, p95/p99 latency, CPU/RAM load, DB contention, cloud cost, incidents, and recovery time.

There is no universal threshold such as "split once you hit 10 endpoints" or "5 tables".

## 11. Designing a Modular Monolith to Protect Bounded Contexts

In Java/Spring Boot, start with context-oriented packages and enforce dependency rules.

~~~text
src/main/java/com/example/commerce/
  catalog/
    api/
    application/
    domain/
    infrastructure/
  pricing/
    api/
    application/
    domain/
    infrastructure/
  ordering/
    api/
    application/
    domain/
    infrastructure/
  inventory/
    api/
    application/
    domain/
    infrastructure/
  boot/
    CommerceApplication.java
~~~

In this layout:
- Catalog's domain must never import Ordering's internal entities or repositories.
- Ordering consumes only public APIs or events exposed by Catalog/Pricing.
- Integration DTOs may look completely different from domain entities.
- Data owned by each context must be explicitly designated even when sharing one database server.
- Core business rules must have tests inside the owning context.

Example public contract between Pricing and Ordering:

~~~java
// Public contract of the Pricing context.
// This is an exchange DTO, not an internal persistence entity.
public record PriceQuote(
        String productId,
        String currency,
        long amountMinor,
        String quoteId) {}

// Port consumed by Ordering.
public interface PriceQuotation {
    PriceQuote quoteFor(String productId, String customerId);
}

// Ordering converts the quote into its own snapshot.
public record OrderLine(
        String productId,
        int quantity,
        long agreedUnitPriceMinor,
        String currency) {}

public final class OrderPlacement {
    private final PriceQuotation quotation;

    public OrderPlacement(PriceQuotation quotation) {
        this.quotation = quotation;
    }

    public OrderLine prepareLine(
            String productId, String customerId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        PriceQuote quote =
                quotation.quoteFor(productId, customerId);

        return new OrderLine(
                productId,
                quantity,
                quote.amountMinor(),
                quote.currency());
    }
}
~~~

This illustrates **model boundaries and data translation**. Real systems must also design quote expiration, currency validation, safe monetary math, transactions, idempotency, concurrency, and price-change handling. Never assume a DTO or interface alone guarantees complete ordering correctness.

### 11.1. While Sharing One Database

One DB instance can host multiple contexts under logical ownership:

~~~text
Database server
  catalog_schema.products      ← owned by Catalog
  pricing_schema.price_rules   ← owned by Pricing
  ordering_schema.orders       ← owned by Ordering
  inventory_schema.stock       ← owned by Inventory
~~~

Schemas illustrate logical ownership. Sharing one database instance does not allow modules to freely read/write each other's tables. Enforce access via separate schemas, scoped credentials, or architecture tests.

Once deployments split, directly querying another service's tables blocks independent releases. Hence, **clarify data ownership before physically separating services**.

### 11.2. Enforcing Boundaries with Architecture Tests

Use ArchUnit or dependency checks to forbid `ordering.domain` from depending on `catalog.infrastructure`; use integration tests to verify public contracts and each context's invariants.

These tools enforce agreed rules; they do not discover domain boundaries for the team.

## 12. Transitioning from One Deployment to Multiple Deployments

Suppose Catalog and Ordering start inside one Spring Boot app. Later, Catalog needs frequent releases, faces high read traffic, and gains an independent operations team.

Proceed in stages:

### Phase A — Clean Semantic Boundaries

- Confirm Catalog owns `ProductPublication`, while Ordering owns `Order` and ordered-item snapshots.
- Route Ordering reads of Catalog data through public contracts.
- Eliminate unauthorized direct access to internal entities and tables.
- Define behavior when Catalog is unreachable, data is stale, or products are discontinued.

### Phase B — Swap Internal Calls for Extractable Adapters

Initially:
~~~text
Ordering module → Catalog Java interface → Catalog module
~~~

After extraction:
~~~text
Ordering service → Catalog client adapter → Catalog HTTP/gRPC API
~~~

Ordering preserves the same **business semantics** in its contract. Transport and error handling change, while Ordering's domain model remains insulated from Catalog's entities.

### Phase C — Separate Data and Write Authority

- Designate a single catalog data owner during migration.
- Plan data backfill, temporary synchronization, or controlled cutover of read/write paths.
- Avoid uncoordinated dual writes; if emitting events, consider transactional outbox and idempotent consumers.
- Design versioning, cache invalidation, and user fallbacks.
- Verify old and new contract versions stay compatible throughout rollout.

### Phase D — Deploy Independently and Measure Value

Catalog gets its own pipeline, configuration, monitoring, rollback, and scaling; Ordering no longer deploys for Catalog edits. Measure release lead time, cross-service errors, p95/p99 latency, and operational cost.

**Extract deployments only when drivers are clear.** Not every bounded context in a monolith needs to undergo these stages.

## 13. Common Design Traps

### Trap 1 — "One bounded context must equal one microservice"

False. Domain boundaries and operational boundaries belong to different dimensions. One context can live in a modular monolith; one context can also span multiple processes serving the same model.

### Trap 2 — "Every database table becomes a service"

Tables are storage structures that fail to capture invariants and domain language. Extracting one table into a service forces constant network chatter and breaks local transactions.

### Trap 3 — "One REST controller is one bounded context"

Controllers organize API delivery; one controller may expose multiple use cases, and one context may contain multiple controllers, message handlers, and workers. Business boundaries do not come from counting endpoints.

### Trap 4 — "Splitting services automatically produces clean boundaries"

If every service shares one domain package, one database schema, and lockstep deployments, that is distributed coupling. Network hops raise failure rates and costs without delivering autonomy.

### Trap 5 — "Contexts sharing entity names must share classes"

In Catalog, `Product` is a published listing; in Ordering, a line item needs locked name and price snapshots; in Inventory, `SKU` tracks stock. Shared names do not imply shared models or lifecycles.

### Trap 6 — "Splitting deployment means splitting the context"

Extracting a worker for CPU load does not change Ordering semantics. Conversely, two groups with divergent domain language and rules remain two contexts even when deployed in one binary.

### Trap 7 — "Sharing a database means one bounded context"

One DB can house multiple contexts with logical ownership. Still, shared DBs invite accidental coupling; establish strict access rules and migration paths if independent deployment is the goal.

### Trap 8 — "More services means a more mature architecture"

Maturity shows in model accuracy, meaningful autonomy, and reliable delivery/operations matching goals. Adding services is no achievement unless it solves a measurable problem.

## 14. Recognition and Decision Exercises

### Exercise 1 — One Monolith, Three Languages

A single Spring Boot application contains three modules:
- Catalog calls "Product" publishing metadata.
- Ordering calls "OrderLine" locked items and prices.
- Inventory calls "StockItem" SKUs and available stock.

All three maintain separate internal APIs and models, deployed in one JAR.

**Question:** How many bounded contexts and how many deployment units exist?

**Suggested answer:** As described, there are three intentionally designed bounded contexts and one deployment unit. Confirming contexts in a real codebase still depends on rule boundaries, language, and ownership, not package names alone.

### Exercise 2 — One Context, Multiple Workers

Ordering runs one API accepting orders and three queue workers sharing the same model and owner. Workers scale independently.

**Question:** Must there be four bounded contexts?

**Suggested answer:** No. Process count is an operational choice. Check whether components hold distinct models/languages/rules or simply act as different executors within the same Ordering context.

### Exercise 3 — Services Still Deploying in Lockstep

Four separate services share a common JPA entity library and mutate the same `orders` table. Every order-status change forces updating and deploying all four.

**Question:** Does this architecture achieve independent deployment? What is the right next step?

**Suggested answer:** Independence is weak; clarify business ownership, authoritative data owners, public contracts, versioning, and model translation. Do not aim to create additional services before resolving coupling.

### Exercise 4 — Deciding to Extract Inventory

Inventory handles heavy stock-update load, has a dedicated operations team, and scales differently from Ordering. Checkout depends on reservation outcomes.

**Question:** What prerequisites must exist before deploying Inventory independently?

**Suggested answer:** Inventory's bounded context must have crisp invariants and write ownership; define reserve/release contracts, transaction boundaries, timeouts/retries/idempotency, observability, checkout SLAs, rollback plans, and migration steps. Measure scale/ownership benefits against distributed costs.

## 15. Architecture Decision Record Template

When finalizing how contexts map to deployments, write a brief Architecture Decision Record (ADR):

~~~text
Decision: Keep Catalog and Pricing as two bounded contexts
          inside a single commerce application.
Business semantics:
  Catalog  → product publishing and descriptions
  Pricing  → pricing policies and quote versioning
Ownership:
  Each context maintains its own model and public contract.
Deployment:
  Single JAR, single CI/CD pipeline, scaled together.
Rationale:
  Same owning team; joint releases do not bottleneck business;
  distributed overhead currently offers no commensurate payoff.
Guardrails:
  No shared domain entities/repositories; forbid direct internal
  data reads; enforce contract tests and architecture tests.
Revisit when:
  Release-coupling lead time climbs significantly, or one context
  develops scaling/safety/reliability needs exceeding current tolerance.
~~~

Another ADR might justify a 1:1 deployment given sufficient evidence. An ADR's value lies in clarifying **why boundaries map this way**, accepted trade-offs, and triggers for revisiting later.

## 16. Self-Check Questions for Microservices Design

When reviewing a new diagram, ask:

- [ ] Does each bounded context clearly document its own language and business rules?
- [ ] Are subdomains, aggregates, modules, API endpoints, or DB tables being confused with bounded contexts?
- [ ] Do systems reusing the same term actually share identical semantics and data lifecycles?
- [ ] Does the context map specify upstream, downstream, contracts, and semantic translations?
- [ ] Is the deployment diagram maintained separately from the domain diagram?
- [ ] When co-deploying multiple contexts, are model boundaries and ownership actively protected?
- [ ] When splitting one context across processes, are owners and cross-process invariants clear?
- [ ] Can a supposedly independent service deploy and roll back without bulk-updating other services?
- [ ] Are extraction decisions backed by evidence on releases, load, reliability, or ops cost?
- [ ] Is there an ADR with criteria for revisiting when scale or business needs shift?

## 17. Conclusion

A **bounded context is a boundary of business meaning**: one model, vocabulary, and rule set holding consistently within a defined scope. A **service deployment unit is an operational software boundary**: packaging, releasing, scaling, observing, and recovering.

They can map **one-to-one, many-to-one, or one-to-many** depending on business capabilities, team needs, and load profiles. Discovering bounded contexts should precede cutting deployments: get the model right, protect APIs and ownership, then choose the degree of distribution that delivers real value. In sound Microservices architecture, service boundaries support domain boundaries—never replacing domain discovery.
