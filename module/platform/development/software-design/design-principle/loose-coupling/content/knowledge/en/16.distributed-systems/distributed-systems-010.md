# Reducing Chatty Communication by Changing Boundaries and Contracts

A product display page might call the Catalog service for the name, Pricing for the price, Inventory for stock counts, Promotion for discounts, and Review for rating scores. If each product triggers another batch of similar calls, a simple screen can generate dozens or hundreds of round-trips between components.

This interaction style is commonly called **chatty communication**: a consumer must send many small calls to fulfill a single business need or display task. When calls cross a network or expensive module boundary, the system pays added latency, serialization, authentication, coordination, error-handling, and operational load.

The fix is not simply stuffing everything into one giant API. You need to re-examine boundaries and contracts: what is the consumer actually trying to accomplish, which data belongs to the same capability, which operations must execute together, and which commitments must hold. A contract at the right granularity can cut round-trips while keeping data ownership and logic in the right components.

## 1. What Is Chatty Communication?

Chatty communication occurs when a consumer needs multiple calls to accomplish a task that could be expressed through a more meaningful collaboration contract.

For example, a product listing screen needs to display name, price, stock status, and rating score. One implementation is:

~~~ts
const product = await catalog.getProduct(productId);
const price = await pricing.getPrice(productId);
const stock = await inventory.getAvailability(productId);
const rating = await reviews.getRating(productId);
~~~

For one product, four calls may be acceptable. Yet if the screen shows 30 products and the consumer calls four services sequentially for each product, round-trips climb to 120. If some sequential calls depend on results from earlier calls, wait times accumulate further.

The problem is not solely request count. An API with many small methods can fit well when calls are in-process, cheap, and bounded by clear business lines. Conversely, a single API can still create coupling if it returns massive objects, forces consumers to understand internal data, or merges decisions owned by multiple parties.

Evaluate granularity by:
- The job the consumer is trying to complete.
- The cost of each communication round-trip.
- Consumer count and how they use the data.
- Ownership boundaries and business invariants.
- Change frequency of the data fields.
- Desired independence among components.

## 2. Why Do Many Small Calls Incur Costs?

Every network call can include routing, authentication, encryption, decryption, provider processing, and response return. Even if each call takes only a few milliseconds, many round-trips inflate end-to-end latency.

Common costs:

**Cumulative latency.** When calls must execute sequentially, total duration approaches the sum of individual call times. When parallelizable, time drops yet still remains bound by the slowest call and coordination overhead.

**Network overhead.** Each request carries headers, metadata, TLS, or protocol framing. Many small requests transmit little business data while generating substantial overhead.

**Serialization and parsing.** Every request/response converts between in-process representations and wire formats.

**More failure points.** A task depending on more services has more chances of timeouts, network glitches, or rate limits. If all results are mandatory, completion probability drops as dependencies grow.

**Increased consumer complexity.** Consumers must stitch data together, handle partial failures, manage retries, preserve ordering, and reconcile snapshots read at different times.

**Load and operational cost.** High request volume multiplies logs, traces, metrics, auth checks, and provider work. Services end up handling many tiny requests rather than one business-meaningful request.

The table below illustrates differences across communication styles:

| Call Pattern | Round-trips for a 30-Product Page | Characteristics |
|---|---:|---|
| Calling 4 services per product | 120 | Prone to N+1 and high network cost |
| Calling a bulk API per service | 4 | Each owner returns data for an ID list |
| Calling one screen-tailored query | 1 | Can aggregate via read model or query service |
| Querying shared database directly | Possibly 1 | Few requests, yet breaks ownership boundaries if consumers read internal tables |

Low call count does not automatically mean good design. Communication cost must be balanced against contract clarity and ownership.

## 3. Identifying N+1 Patterns and Unnecessary Sequential Calls

A common symptom is the N+1 pattern: a consumer fetches a list with one call, then makes one extra call per item.

Example:

~~~ts
const products = await catalog.listProducts();

const cards = [];
for (const product of products) {
  const price = await pricing.getPrice(product.id);
  cards.push({ ...product, price });
}
~~~

If the list holds N products, the consumer makes one list call plus N price calls. Fetching inventory and ratings per item drives request counts even higher.

Another variant is calling independent operations sequentially:

~~~ts
const product = await catalog.getProduct(productId);
const price = await pricing.getPrice(productId);
const stock = await inventory.getAvailability(productId);
~~~

If the three operations do not depend on one another, they can run in parallel:

~~~ts
const [product, price, stock] = await Promise.all([
  catalog.getProduct(productId),
  pricing.getPrice(productId),
  inventory.getAvailability(productId)
]);
~~~

This cuts sequential waiting time, yet does not reduce request count, eliminate coupling to the three services, or fix N+1 across many products. It can be a sensible short-term optimization, though the contract should be revisited when consumers repeatedly coordinate the same dataset.

## 4. Shifting Contracts from Per-Item Queries to Bulk Queries

When a consumer frequently needs the same kind of data for multiple IDs, the provider can publish a batch/bulk query contract.

Instead of:

~~~ts
interface PricingQueries {
  getPrice(productId: string): Promise<Price>;
}
~~~

Provide:

~~~ts
type PriceQueryItem = Readonly<{
  productId: string;
}>;

type PriceResult = Readonly<{
  productId: string;
  amountMinor: number;
  currency: string;
}>;

interface PricingQueries {
  getPrices(
    items: readonly PriceQueryItem[]
  ): Promise<readonly PriceResult[]>;
}
~~~

The consumer sends one request for the list:

~~~ts
const prices = await pricing.getPrices(
  products.map(product => ({ productId: product.id }))
);
~~~

Bulk contracts must specify:
- Does the response contain an entry for every requested ID?
- Are missing IDs represented by omission, null, or an explicit error status?
- Does response order match input order?
- Is there a maximum item cap per request?
- Does one failing item fail the whole batch?
- Can the provider pull results from multiple shards or data sources?
- Do consumers need a version or timestamp to know when data was read?

Never assume result order matches input order unless specified by contract. Consumers should correlate by stable identifiers.

Example returning per-item statuses:

~~~ts
type PriceLookupResult =
  | Readonly<{
      productId: string;
      status: "found";
      price: PriceResult;
    }>
  | Readonly<{
      productId: string;
      status: "not-found";
    }>;

interface PricingQueries {
  getPrices(
    productIds: readonly string[]
  ): Promise<readonly PriceLookupResult[]>;
}
~~~

This makes per-item outcomes explicit and avoids forcing consumers to infer missing items from sparse arrays.

## 5. Grouping Operations Around Business Intent

Some scenarios need more than reading multiple IDs—they require performing an action across a set of items under a single business intent.

For example, a consumer needs to reserve multiple items for an order. Calling reserve individually per item allows some items to succeed while another fails. The consumer must then coordinate releasing already reserved items and handling partial state.

Instead, publish a business-level command:

~~~ts
type ReserveOrderItems = Readonly<{
  orderId: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
  idempotencyKey: string;
}>;

type ReserveOrderResult =
  | Readonly<{
      status: "reserved";
      reservationId: string;
      expiresAt: string;
    }>
  | Readonly<{
      status: "rejected";
      reason: "insufficient-stock" | "invalid-items";
    }>;

interface InventoryCommands {
  reserveForOrder(
    command: ReserveOrderItems
  ): Promise<ReserveOrderResult>;
}
~~~

Inventory can evaluate the entire list and decide reservation according to its rules. The contract must state atomicity: either all items reserve or none do, or partial reservation is permitted with per-item details returned.

A business-meaningful command shields consumers from how Inventory allocates across warehouses, locks rows, or compensates partial reservations. It reduces round-trips and keeps decisions at the owner.

Do not merge operations merely because they are called close together. If two actions have independent owners, lifecycles, or semantics, a combined command introduces new coupling and forces changing the entire contract when one part changes.

## 6. Creating Purpose-Built Queries Without Exposing Internal Data

A screen may need data from multiple owners: product name from Catalog, price from Pricing, stock from Inventory, and rating score from Reviews. Do not require consumers to query each owner's tables directly or understand each service's schema.

One option is a query service or read model tailored to a specific read need:

~~~ts
type ProductCard = Readonly<{
  productId: string;
  name: string;
  priceMinor: number;
  currency: string;
  availability: "available" | "limited" | "unavailable";
  rating: number | null;
}>;

interface ProductListingQueries {
  getCards(
    productIds: readonly string[]
  ): Promise<readonly ProductCard[]>;
}
~~~

`ProductListingQueries` can fetch data through owners' public APIs or read an event-updated read model. Consumers depend solely on the `ProductCard` contract.

Benefits of this pattern:
- The contract mirrors actual screen or use-case needs.
- Consumers no longer orchestrate many tiny calls.
- Owners retain ownership of source data and write logic.
- The query service can optimize caching, batching, and projections.
- Aggregation mechanics can change without breaking consumers as long as the contract holds.

Clarify data freshness. If the read model updates asynchronously, prices or stock counts may lag behind sources. The contract should expose timestamps, versions, or consistency levels whenever that affects consumer decisions.

Do not build one catch-all query service aggregating all data for every screen. Design around meaningful read needs and keep scopes small enough to evolve independently.

## 7. Reducing Call Count Without Building a Giant API

An extreme reaction to chatty communication is creating one endpoint returning the entire system's data. While that reduces request counts, it causes overfetching, oversized payloads, broad contracts, and cross-domain coupling.

For example, a `ProductDetails` endpoint returns:
- Product information.
- Pricing for every market.
- Complete inventory history.
- All reviews.
- Customer profiles.
- Shipping details.
- Promotion history.
- Internal supplier data.

The consumer only needs name, current price, and stock availability. A bloated contract forces the provider to keep unused fields stable and risks exposing sensitive data.

A well-scoped contract should:
- Return exactly the data needed for a task or screen.
- Enforce size limits and pagination.
- Separate data with distinct ownership or lifecycles when needed.
- Never return internal entities or ORM objects.
- Never combine commands with unrelated semantics just to save requests.
- Allow compatible field additions without forcing consumers to know every field.

The goal is **right-sized granularity**: eliminating needless round-trips while keeping contracts cohesive with clear change boundaries.

## 8. Choosing Boundaries by Capability and Decision Ownership

When deciding whether to combine calls, inspect who owns the data and behavior.

For example:
- Catalog owns descriptions, categorization, and product information lifecycles.
- Pricing owns rules determining applicable prices.
- Inventory owns stock quantities, reservations, and allocation.
- Reviews owns ratings and content moderation.

A composite screen API can read data from owners. However, it should never become the place computing prices, updating inventory, and moderating reviews merely because those actions appear on the same page.

Distinguish:
- **Read composition:** combining published data to satisfy a read need.
- **Command orchestration:** coordinating actions with distinct owners and handling outcomes.
- **Ownership transfer:** moving capability or data ownership, which is an intentional architectural change.

If a component must deeply understand multiple owners' internal rules just to compose data, boundaries may be misplaced. Have owners supply data under meaningful contracts, or re-evaluate capability boundaries.

## 9. Batching, Pagination, and Load Limits

Bulk APIs require bounds to prevent one huge request from causing resource exhaustion.

Specify:
- Maximum IDs per batch.
- Maximum payload size.
- Timeouts and deadlines.
- Concurrency limits.
- Handling of duplicate items.
- Handling of non-existent IDs.
- Pagination or cursors for large datasets.
- Retry and idempotency rules for commands.

For instance, never send hundreds of thousands of IDs in a single request just to minimize round-trips. Split into moderate batches:

~~~ts
async function loadPrices(
  productIds: readonly string[],
  batchSize: number
): Promise<PriceLookupResult[]> {
  const results: PriceLookupResult[] = [];

  for (let start = 0; start < productIds.length; start += batchSize) {
    const batch = productIds.slice(start, start + batchSize);
    const page = await pricing.getPrices(batch);
    results.push(...page);
  }

  return results;
}
~~~

In high-throughput systems, batches can run with bounded concurrency rather than strictly sequentially. Never fire unbounded `Promise.all` across thousands of batches, as it creates traffic bursts against the provider.

For lists that mutate while being read, cursor pagination is often more stable than offset pagination in many systems. Contracts should document ordering, cursors, and how items inserted mid-pagination behave.

## 10. Synchronous or Asynchronous?

Not every chatty flow should become a synchronous bulk request. Some work can move to asynchronous commands or events.

For example, when an order is confirmed, downstream systems may need to update reports, send notifications, and refresh read models. Calling three services sequentially during the order-placement request ties response latency and completion reliability to all three.

Emit a business event instead:

~~~ts
type OrderConfirmed = Readonly<{
  eventId: string;
  orderId: string;
  confirmedAt: string;
  version: number;
}>;

interface EventPublisher {
  publish(event: OrderConfirmed): Promise<void>;
}
~~~

Consumers subscribe and execute their part. This cuts synchronous calls from the main flow and decouples processing timing.

However, asynchrony introduces new requirements:
- Message delivery may repeat.
- Events can arrive late or out of order.
- Consumers may be temporarily unavailable.
- Results do not appear immediately on screen.
- Requires correlation IDs, idempotency, and status observability.
- May require transactional outbox so state never commits while events get lost.

Move to events only if the business accepts asynchronous execution and clearly represents pending states. When callers need immediate confirmation that stock was reserved or payment completed, an event notification cannot replace an authoritative synchronous response.

## 11. Consistency and Transactions When Grouping Operations

Grouping operations into one API can clarify atomicity, yet does not automatically create distributed transactions.

For example, `ReserveOrderItems` can guarantee reserving all items together inside the single Inventory owner. If a command simultaneously charges Payment and creates an order in Order, three distinct owners may not share one ACID transaction.

Distinguish:
- **Atomicity within one owner:** a bulk operation can execute inside the owner's internal transaction.
- **Orchestration across owners:** a workflow coordinates actions and handles step outcomes.
- **Saga/compensation:** distributed workflow with compensating actions when later steps fail.
- **Eventual consistency:** read models or consumers update after events are processed.

Contracts must specify when a command completes, whether results can be pending, and how to poll status after timeouts. Never promise "all-or-nothing" unless the provider can genuinely guarantee it.

## 12. Measure Before Changing

Never merge APIs purely on gut feeling that there are too many requests. Gather metrics to pinpoint real bottlenecks.

Useful metrics:

| Metric | What to Observe |
|---|---|
| Request count per use case | How many calls a single task issues to each provider |
| N+1 pattern | Request counts scaling linearly with item count |
| p50/p95/p99 latency | Median latency and slow tail cases |
| Sequential wait time | Portion of duration accumulated via sequential calls |
| Payload size | Whether merging requests bloats payloads excessively |
| Error/timeout rate | How multiple dependencies degrade overall success rates |
| Provider load | Whether batching lowers overhead or induces load spikes |
| Data freshness | Whether composite queries return sufficiently fresh data |
| Consumer count | Whether a new contract serves many consumers or one screen |
| Change frequency | Which fields and behaviors change frequently |

Distributed tracing reveals how many child calls an end-to-end request triggers, time spent per provider, and which calls dominate latency. After changes, compare under equivalent load and conditions rather than drawing conclusions from a single isolated sample.

## 13. Testing Contracts When Changing Granularity

When replacing multiple fine-grained APIs with bulk APIs or consolidated queries, verify consumers still get exact semantics.

Recommended tests:

**Contract tests:** verify requests, responses, statuses, errors, pagination, batch caps, and timing semantics.

**Consumer tests:** confirm screens or use cases use the new projection properly without relying on internal fields.

**Provider tests:** verify bulk operations handle valid IDs, missing IDs, duplicate items, empty batches, and size caps.

**Partial failure tests:** verify behavior when one item fails or a downstream dependency is unavailable.

**Idempotency tests:** resend commands with the same key and verify no duplicate side effects happen.

**Compatibility tests:** ensure old consumers keep working during transition if the provider maintains legacy contracts.

Bulk query test example:

~~~ts
it("returns a result for every requested product id", async () => {
  const result = await pricing.getPrices(["P-1", "P-2"]);

  const returnedIds = result.map(item => item.productId);

  expect(returnedIds).toContain("P-1");
  expect(returnedIds).toContain("P-2");
});
~~~

This test only checks ID presence. Real contracts must specify whether non-existent IDs return `not-found` entries or are omitted; tests must reflect that policy.

## 14. Migrating from Chatty Communication to Right-Sized Contracts

Proceed incrementally to avoid big-bang changes:

1. **Pick a use case backed by evidence:** find flows with many small calls, N+1 loops, or cumulative latency.
2. **Map the call graph:** identify who the consumer calls, in what order, with what data, and why.
3. **Classify data and actions:** separate queries, commands, events, and decisions per owner.
4. **Identify consumer needs:** pick the projection or business operation the consumer truly needs.
5. **Design the new contract:** choose bulk queries, consolidated commands, read models, or events.
6. **Specify semantics:** partial failure, atomicity, ordering, freshness, pagination, timeouts, and idempotency.
7. **Run in parallel:** keep legacy APIs alive while consumers migrate if needed.
8. **Test and measure:** run contract tests, integration tests, and measure request count, latency, payload size, and provider load.
9. **Migrate consumers:** update consumers incrementally and monitor legacy API usage.
10. **Retire old contracts safely:** remove only after confirming zero remaining consumers depend on them.

Do not invent a new composite endpoint for every screen. If there is only a single small, stable call with negligible overhead, keeping it as-is can be the simpler choice.

## 15. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Merging all data into one giant API | Overfetching, coupling, and huge payloads | Build projections tailored to concrete needs |
| Consumer calling per ID in a loop | N+1 and latency growing with item count | Bounded bulk queries or batching |
| Merging operations owned by different teams into one layer | Blurred ownership and invariants | Orchestrate via commands/workflows while keeping owners separate |
| Running unbounded parallel calls | Creates traffic bursts and overloads providers | Limit concurrency and batch sizes |
| Bulk API omitting partial-failure semantics | Consumers cannot tell which items succeeded | Return per-item results or explicit atomicity |
| Switching to events for tasks needing immediate confirmation | Callers lack final status | Keep command/response for synchronous decisions |
| Consolidating requests while returning internal entities | Consumers remain coupled to implementation | Use DTOs/projections with explicit semantics |
| Skipping read-model freshness checks | Consumers may act on stale data | Publish timestamps/versions and consistency policies |
| Measuring only request count | May cut requests while inflating payloads or provider load | Track latency, payload size, errors, and provider load |
| Deleting old APIs immediately after adding new ones | Unmigrated consumers break | Expand–migrate–contract and deprecation |

## 16. Communication Granularity Review Checklist

When a consumer must call multiple components to complete one task, ask:

- [ ] Is there evidence of N+1 patterns, cumulative latency, or significant overhead?
- [ ] Do the calls serve a single business need or specific projection?
- [ ] Can bulk queries or batching be used while preserving provider ownership?
- [ ] If commands are grouped, are atomicity and partial failures clearly defined?
- [ ] Does the contract avoid leaking internal entities, schemas, or types?
- [ ] Is ownership of data and business decisions kept clear?
- [ ] Do composite queries publish freshness or version when needed?
- [ ] Are batch sizes, pagination, timeouts, and concurrency bounded?
- [ ] Does event-driven delivery fit the level of asynchrony the business accepts?
- [ ] Are idempotency, retries, and uncertain-outcome handling in place?
- [ ] Do contract tests cover both consumer and provider?
- [ ] Were request count, latency, payload size, and provider load re-measured after the change?
- [ ] Does the new API have a migration and deprecation path for the old API?

## Conclusion

Chatty communication inflates round-trips, latency, overhead, and orchestration burden on consumers. It can be reduced using bulk queries, intent-driven commands, purpose-built read projections, or events when the business accepts asynchronous processing. However, consolidating calls must preserve clear ownership, invariants, atomicity, partial-failure semantics, and data freshness. Avoid replacing many small APIs with one giant contract or letting an aggregator own decisions across domains. Measure actual call graphs and costs, design contracts around consumer needs, test compatibility, and transition in a controlled way. Appropriate granularity cuts unnecessary chatter while keeping components changeable within clear boundaries of responsibility.
