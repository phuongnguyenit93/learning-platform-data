# Identifying Small-Form Contracts That Hide Many Implicit Assumptions

A method with a single parameter returning a boolean can look very simple. Yet consumers may be relying on a host of details unexpressed in the signature: parameter units, when state gets updated, what `true` means, how repeated calls behave, or whether two concurrent requests can both succeed.

That is a **structurally small contract that hides many implicit assumptions**. Its communication surface has few elements, yet to use it properly, consumers must know extra rules that are never published clearly. Those assumptions often create invisible coupling: the provider changes what looks like an internal detail, and consumers break because they relied on accidental behavior.

In loosely coupled design, the goal is not to turn every function into a lengthy specification. The goal is to spot assumptions that affect correctness, safety, and substitutability; make them explicit in the contract when consumers truly need to rely on them; and test those key guarantees.

## 1. A Small Contract Does Not Mean a Simple Contract

A contract can have very short syntax:

~~~ts
interface Inventory {
  reserve(productId: string, quantity: number): boolean;
}
~~~

The signature shows the operation takes a product ID and quantity and returns a boolean. Yet consumers may have to guess:

- Must `quantity` be a positive integer, or can it be a decimal?
- Is `quantity` measured in units, boxes, kilograms, or base units?
- Does `true` mean stock was durably reserved, or only that the request was accepted?
- Does `false` mean only insufficient stock, or does it also include system errors?
- Does calling `reserve` twice with the same request create two reservations?
- Can two consumers calling concurrently both receive `true` past available stock?
- When does a reservation expire and who is responsible for releasing it?
- Is the result visible immediately via read APIs, or is synchronization lag expected?

A tiny signature cannot express these details. If consumers infer different answers, the same operation gets used in incompatible ways.

A contract is simple when both its form and its meaning are easy to understand, necessary guarantees are published, and consumers are not forced to know internal details. Judge complexity by the number of assumptions required to use it correctly, not merely by method or parameter count.

## 2. How Do Implicit Assumptions Form?

Implicit assumptions typically appear when provider and consumer rely on an undocumented convention. That convention may originate from the initial implementation, sample data, outdated docs, or a conversation between two developers.

Common sources include:

**Overly generic names.** Names like `save`, `process`, `update`, or `send` do not state at what level the operation completes, what side effects occur, or what state changes.

**Semantically poor data types.** `number` does not specify units, precision, or bounds; `string` does not specify format, time zone, or normalization rules; `boolean` does not fully describe possible outcomes.

**Undocumented defaults.** Consumers omit a parameter while the provider silently picks a default time zone, locale, retry count, page size, or status.

**Implicit call ordering.** An operation only works after `initialize`, `beginTransaction`, or `refresh`, yet the contract does not state that lifecycle.

**Shared state and data.** Consumers assume objects are not mutated, data is always up-to-date, or the provider drops references after returning.

**Ambiguous error behavior.** The provider might return `null`, return `false`, throw an exception, or time out; consumers do not know which cases are retryable.

**Environment hiding issues.** A local deployment running in the same process or against a low-latency database makes timing and consistency assumptions always appear true. Problems surface only when moving to networked or distributed execution.

Implicit assumptions are not inherently malicious. Trouble arises when one side relies on an assumption the other side is unaware of or has not committed to preserving.

## 3. Categories of Assumptions to Inspect

The table below helps audit a seemingly small contract. Not every contract needs to specify every row; pick items that affect how consumers use the capability.

| Assumption Category | Questions to Clarify | Example Risk |
|---|---|---|
| Units and format | What unit, precision, or format is used? | `100` could mean VND, cents, or kilograms |
| Value domain | Which values are valid, where are the bounds? | Negative or zero `quantity` |
| Null and missing data | How does missing differ from empty? | `null` treated as delete or keep-unchanged |
| Defaults | When a parameter is omitted, what does the provider choose? | Default time zone changes date calculation |
| Timing | How are time zones, deadlines, and effective times interpreted? | Expiration date off by one day |
| Ordering | Are operations or results guaranteed to be ordered? | Status update events arrive out of order |
| Consistency | Are writes immediately visible to subsequent reads? | Consumer reads stale data right after writing |
| Concurrency | How are two competing requests coordinated? | Overselling beyond available stock |
| Idempotency | Does resending the same request repeat side effects? | Charging or emailing twice |
| Errors and retries | Which errors are business errors vs. transient? | Infinite retry on invalid input |
| Lifecycle and ownership | Who may mutate or release the object/resource? | Consumer mutates object after provider stored it |
| Security and context | Where do identity, tenant, and permissions come from? | Wrong tenant passed or client permission flags trusted |
| Side effects | Does the operation log, emit events, or send notifications? | Consumer did not expect an email to be sent |
| Versions | Do rules differ across versions or environments? | Same request yields different outcomes after upgrade |

Assumption categories should be reviewed in business context. A string formatting helper may not need retry semantics; a funds transfer operation needs very clear rules for idempotency, unknown outcomes, and effective timing.

## 4. Example: A Small Boolean Compressing Multiple States

Consider this method:

~~~ts
function pay(orderId: string, amount: number): boolean;
~~~

A consumer sees a boolean and might interpret `true` as paid and `false` as unpaid. Yet the provider might return `false` for many distinct situations:

- Invalid amount.
- Order does not exist.
- Transaction declined by the bank.
- Payment provider unresponsive.
- Transaction already processed earlier.
- System accepted the request but final outcome is not yet known.

These cases require different handling. In particular, a timeout does not prove the transaction failed: the provider may have captured funds while the response was lost. If the consumer automatically retries with a new request, the customer can be charged twice.

A clearer contract can express outcomes as explicit states:

~~~ts
type PaymentResult =
  | { status: "accepted"; transactionId: string }
  | { status: "rejected"; reason: "invalid-amount" | "declined" }
  | { status: "pending"; transactionId: string }
  | { status: "unknown"; referenceId: string };

interface PaymentGateway {
  charge(
    request: PaymentRequest,
    idempotencyKey: string
  ): Promise<PaymentResult>;

  getStatus(referenceId: string): Promise<PaymentStatus>;
}
~~~

This contract clarifies the outcomes consumers need to handle. Behavioral documentation must still specify:

- By what criteria does `accepted` mean the transaction is confirmed?
- Does `rejected` guarantee no funds were captured?
- Is `pending` tracked via `transactionId` or `referenceId`?
- Under what conditions does `unknown` occur and how must consumers query it?
- What is the scope and retention duration of `idempotencyKey`?
- How is reusing the same key with a different payload handled?

Adding more states is not always better. What matters is that states capture distinctions on which consumers must act differently. If a provider returns a boolean when consumers must distinguish several outcomes, the contract has compressed too much semantics into one value.

## 5. Example: Units and Time Zones Hidden Behind Data Types

A method may look straightforward:

~~~ts
function setExpiry(days: number): void;
~~~

Yet is `days` measured from the current instant in the server's time zone, UTC, or local calendar? Does the final day include the whole calendar day or expire exactly after 24 hours? If a consumer passes `1` intending "until the end of tomorrow" while the provider interprets it as "24 hours from now," behavior diverges across midnight or daylight-saving transitions.

Meaning can be expressed more clearly with semantic types and names:

~~~ts
type ExpiryPolicy =
  | { kind: "duration"; seconds: number }
  | { kind: "end-of-day"; date: string; timeZone: string };

function setExpiry(policy: ExpiryPolicy): Promise<void>;
~~~

The new structure separates durations from local calendar dates. The contract still needs to specify the `date` format, standard `timeZone` naming, and behavior when a date or time zone is invalid.

Similarly, a `number` for monetary amounts needs currency unit and rounding rules. If the system supports multiple currencies, never leave consumers to infer units from machine configuration or locale.

## 6. Example: Hidden Call Ordering and Lifecycle

An API may publish two operations:

~~~ts
interface FileWriter {
  open(path: string): Promise<void>;
  write(data: Uint8Array): Promise<void>;
}
~~~

Consumers have to just know that `write` is only valid after `open`, whether calling `open` again replaces the previous resource, and how to close after an error. If the contract omits the lifecycle, consumers can use it inconsistently.

The API can be designed to make lifecycle explicit:

~~~ts
interface WritableFile {
  write(data: Uint8Array): Promise<void>;
  close(): Promise<void>;
}

interface FileStore {
  create(path: string): Promise<WritableFile>;
}
~~~

Or use a scoped resource-management operation:

~~~ts
interface FileStore {
  withWriter<T>(
    path: string,
    action: (writer: WritableFile) => Promise<T>
  ): Promise<T>;
}
~~~

The second design lets the provider control when resources open and close. Regardless of which API is chosen, the contract still needs to state what happens if `write` fails, whether `close` is safe to call repeatedly, and when data is durably flushed.

A sign of hidden lifecycle assumptions is forcing consumers to remember a mandatory call sequence that the API neither detects nor prevents when called out of order.

## 7. Example: Shared Objects and Data Ownership

Consider this method:

~~~ts
interface OrderRepository {
  findById(id: string): Promise<Order | null>;
}
~~~

The signature does not state whether the returned object is a copy or a reference to internal state. A consumer might mutate it directly:

~~~ts
const order = await repository.findById("O-123");
if (order) {
  order.total = 0;
}
~~~

If the repository returns a shared object, this mutation can alter state while bypassing business rules. If it returns a copy, the change might not be persisted. Either design can be valid, yet consumers need to know the contract.

One option is returning read-only data and requiring state changes through business operations:

~~~ts
type OrderView = Readonly<{
  id: string;
  total: number;
  status: string;
}>;

interface OrderRepository {
  findById(id: string): Promise<OrderView | null>;
}

interface OrderService {
  cancel(orderId: string, reason: string): Promise<void>;
}
~~~

The contract now separates observable data from state-mutating operations. The provider owns order invariants; the consumer requests meaningful actions rather than editing internal structures.

Also specify whether returned data is a snapshot at query time, can become stale right after return, or carries a version for conflict checking on updates.

## 8. How to Spot Implicit Assumptions in Code and Discussions

Several signals help uncover contracts relying on undocumented knowledge.

**Consumers must read provider code to know how to call it.** If you have to open the implementation to learn what `true` means, which units parameters use, or what order to call methods in, the contract is missing semantics.

**Multiple consumers repeat the same preparation steps.** For example, every caller converts time zones, normalizes customer codes, or recalculates fees before calling the provider. This can indicate rules or formats are not encapsulated in the right place.

**Many special-case checks surround a call site.** `if` blocks checking flags, delays, retries, cache refreshes, or re-calls after errors often reflect unstated behavioral assumptions.

**Mocks must imitate internal details.** If tests must set up exact internal call sequences or private provider state, the consumer may be coupled to an internal protocol rather than the public contract.

**Swapping providers breaks consumer tests even though types are unchanged.** This usually reveals the consumer depended on undocumented ordering, timing, default values, or side effects.

**Incidents appear only under load or timeouts.** This signals a need to inspect assumptions about concurrency, retries, consistency, and unknown outcomes.

When collaborating across teams, ask: "If I swap the implementation for a different one while keeping the interface identical, which behaviors must stay the same for consumers to remain correct?" If both sides cannot give a consistent answer, the contract is not clear enough.

## 9. Separating Assumptions to Publish from Details to Hide

Not every internal detail belongs in the contract. Publishing too much locks consumers to an implementation and destroys substitutability.

Classify as follows:

| Type of Information | Should It Be Published? | Reason |
|---|---|---|
| Input conditions affecting validity | Yes | Consumers must know how to call properly |
| Meaning of results and errors | Yes | Consumers must decide next steps |
| Guarantees on state, timing, and idempotency | Yes when affecting consumer behavior | Prevents hidden coupling and mishandling |
| Invariants guaranteed by the provider | Yes | Consumers can rely on valid state |
| Table names or internal cache structures | Usually no | Implementation details |
| Internal algorithms not affecting outcomes | No need | Provider retains freedom to change |
| Libraries or frameworks used by provider | Only when an integration requirement | Avoids coupling consumers to technology |
| Directly impactful operational limits | Yes | Consumers must know timeouts, quotas, or max sizes |

A helpful rule: publish what consumers need to know to use the capability properly and predict outcomes; hide how the provider achieves those outcomes.

For example, the provider should publish the maximum item count per request if consumers must batch calls. The provider does not need to publish which database table or query algorithm it uses internally if those details do not affect guarantees.

## 10. Clarifying a Contract Step by Step

When you uncover a short contract carrying many implicit assumptions, improve it incrementally:

1. **Collect actual usage:** find all consumers and note how each calls, interprets results, retries, and handles state.
2. **List assumptions:** note units, defaults, ordering, lifecycle, errors, timing, concurrency, idempotency, and ownership.
3. **Prioritize by impact:** identify which assumptions are essential for business correctness, data safety, or recoverability.
4. **Assign ownership:** which behaviors is the provider responsible for; what inputs and outcome handling are consumers responsible for?
5. **Choose representation:** rename parameters, use semantic types, discriminated result states, distinct operations, or contract docs.
6. **Centralize defaults in the authoritative owner:** avoid having multiple consumers duplicate the same policy.
7. **Test commitments:** verify both structure and behavior, including errors, retries, concurrency, and provider substitution.
8. **Communicate and manage transitions:** if the old contract is in use, identify affected consumers and how to preserve compatibility.

You do not need to fix everything at once. Start with the assumption causing the highest bug rate or coordination cost, clarify it, test it, and observe impact before moving on.

## 11. Testing Clarified Assumptions

Good tests turn critical commitments into verifiable conditions.

**Boundary value tests:** zero, negative, or over-limit quantities; empty strings; invalid dates; omitted fields.

**Default tests:** verify behavior when consumers omit parameters and ensure defaults apply consistently.

**Ordering tests:** calling operations out of lifecycle order must be clearly rejected, or the API should make invalid ordering unrepresentable.

**Error and timeout tests:** confirm consumers distinguish retryable errors from business errors and unknown outcomes.

**Concurrency tests:** confirm invariants hold when multiple consumers request the same resource simultaneously.

**Idempotency tests:** resending the same request per published policy produces no duplicate side effects.

**Ownership tests:** returned data does not allow consumers to accidentally mutate internal state; mutations pass through authoritative APIs.

**Substitutability tests:** run the same behavioral test suite against different providers to confirm they uphold the same guarantees.

Do not verify only expected calls on mocks. Verify the outcomes and states consumers are genuinely entitled to rely on. That lets the provider change algorithms, data structures, or technologies without breaking compliant consumers.

## 12. Checklist for Reviewing a Small Contract

Before publishing or changing an API, run through this checklist:

- [ ] Do operation and parameter names clearly express business meaning?
- [ ] Are units, formats, value ranges, and rounding rules clear?
- [ ] Do `null`, omitted data, and default values have consistent meanings?
- [ ] Are success, rejection, transient error, and unknown outcome distinguished?
- [ ] Are effective timing, processing order, and consistency described where needed?
- [ ] Can the operation be called repeatedly or concurrently, and what happens when it is?
- [ ] Are ownership, lifecycle, and side effects clear?
- [ ] Must consumers know implementation details to use the API correctly?
- [ ] Are there tests for key guarantees and provider substitutability?
- [ ] Is it documented which parts remain unverified or still rely on assumptions?

## Conclusion

A contract with few methods and parameters can still create high coupling if consumers must rely on many unpublished assumptions. Assumptions typically hide in units, defaults, timing, ordering, state, errors, concurrency, idempotency, and data ownership. Uncover them through real usage, incidents, tests, and discussions between providers and consumers; then publish only the guarantees needed to use the capability correctly. Contracts that are semantically clear and tested enable consumers to rely on stable behavior while providers remain free to change internal implementation details.
