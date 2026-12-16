# Explicitly Expressing Data Ownership and Modifiability

In a system with multiple collaborating components, the important question is not only where data lives, but also **who is responsible for its meaning, validity, and changes**. If multiple modules write to the same record or apply their own rules independently, state can become inconsistent and a small change can easily spread to many places.

Loosely coupled design requires clear data boundaries. The component that owns data must control the rules and operations that mutate it; other components use published contracts to read or request changes. The contract needs to state who owns the data, what consumers may read, what modifications they may request, what conditions must be met, and how concurrent modifications are handled.

This lesson explains how to express data ownership and modifiability in APIs, how to protect invariants, how to choose read/write operations, how to handle partial updates and concurrency conflicts, and how to test so components do not accidentally usurp each other's data ownership.

## 1. What Is Data Ownership?

**Data ownership** is the responsibility for defining and maintaining the meaning, validity, lifecycle, and mutation rules of a group of data. The owning component is responsible for:

- defining what concept the data represents and what it means;
- establishing validation conditions and invariants that must always hold;
- deciding which operations may create, edit, delete, or transition state;
- controlling how data is written and coordinating related changes;
- publishing how other components access the data;
- handling conflicts, invalid data, and contract changes;
- managing history, auditing, archiving, and lifecycle when those requirements belong to the domain's responsibility.

Ownership is not merely permission to create tables or access a database. A module can own the rules for its data even if multiple modules share one physical database. Conversely, the fact that a module can run a SQL query against another module's table does not mean it owns that data.

### 1.1. Owner and Consumer

Across a collaboration boundary, distinguish:

- **Owner:** defines meaning, validates rules, and decides how data changes.
- **Consumer:** reads data or sends modification requests through the owner's contract.
- **Projection / read model:** a copy or transformation of data built to serve consumer queries; it does not replace the authoritative source.

For example, Inventory owns stock quantities and reservations. Checkout needs to know whether a SKU can be reserved. Checkout may store a reservation ID or a summary for the order workflow, but doing so does not make it the owner of stock quantities.

A component can own its own data while simultaneously consuming data from many other components. Ownership is determined per concept or data group, not across the entire application at once.

### 1.2. Authoritative Source

For every business event or fact, it must be clear where the authoritative source resides. For example:

| Concept | Authoritative Owner | What Other Components May Hold |
|---|---|---|
| Available-to-sell quantity | Inventory | Projection for display or search |
| Order status | Order/Checkout | Summary for reporting |
| Payment collection outcome | Payment | Related payment info inside the order |
| Confirmed shipping address | Order or Shipping per domain model | Copy for fulfillment/delivery |

If the same fact can be modified independently in multiple places, the system needs conflict resolution rules and a way to determine which version is authoritative. Otherwise, readers cannot easily know which data is true.

Replicating data is not automatically wrong. Copies can speed up queries, reduce synchronous coupling, or support reporting. What must be clear is how the copy is updated, how stale it can be, and who is allowed to modify the source.

## 2. Read Access and Write Access Are Two Different Contracts

An API that reads data and an API that modifies data carry different purposes and risks. You should not infer that a component allowed to read data is also allowed to edit every field.

### 2.1. Read Access

Consumers often need a subset of data to perform their work. A read API should provide a model tailored to that need, for instance:

~~~http
GET /v1/inventory/items/BOOK-01/availability
~~~

The response might be:

~~~json
{
  "sku": "BOOK-01",
  "available_to_sell": 12,
  "unit": "item",
  "as_of": "2026-12-11T09:30:00Z"
}
~~~

The contract should define:

- the meaning of `available_to_sell` and unit of measure;
- when the data was computed or updated;
- whether the data can be stale;
- which fields may be absent and how missing values are interpreted;
- the data scope the caller is permitted to view;
- pagination, filtering, and sorting if the API returns a collection.

If the data is a projection or updated asynchronously, the response should help callers understand data freshness. An available count at read time does not necessarily guarantee stock will still be available when the caller sends a reservation request.

### 2.2. Write Access

Data changes should be expressed through meaningful operations executed by the owner. For example:

~~~http
POST /v1/inventory/reservations
Content-Type: application/json

{
  "sku": "BOOK-01",
  "quantity": 2,
  "request_id": "checkout-739"
}
~~~

Inventory checks availability itself, creates the reservation, and returns the outcome:

~~~json
{
  "status": "reserved",
  "reservation_id": "res-581",
  "expires_at": "2026-12-11T09:45:00Z"
}
~~~

Checkout requests a behavior; it does not read and directly overwrite inventory fields. Inventory retains control over invariants such as non-negative quantities, never reserving past available stock, and ensuring one request does not create unintended duplicate reservations.

### 2.3. Do Not Expose Broader Write Access Than Needed

An API such as:

~~~http
PUT /v1/inventory/items/BOOK-01
~~~

with a payload allowing updates to every field can inadvertently grant overly broad write rights:

~~~json
{
  "sku": "BOOK-01",
  "on_hand_quantity": 1000,
  "reserved_quantity": 0,
  "available_to_sell": 1000,
  "warehouse_id": "WH-9",
  "status": "active"
}
~~~

A consumer could accidentally overwrite fields it does not own or whose rules it does not understand. Rather than accepting a full storage record, the API should provide operations with clear intent—such as receiving stock, adjusting stock under granted permissions, reserving stock, and releasing reservations.

The clearer the contract is about write permissions, the easier it is to protect invariants and evaluate the impact of changes.

## 3. Expressing Changes Through Business Operations

An API may let callers submit new data, yet not every change should be represented as overwriting a record.

### 3.1. Commands Express Intent

A command expresses what the caller wants the system to do:

- `ReserveStock`;
- `ReleaseReservation`;
- `ReceiveStock`;
- `AdjustInventory`;
- `ConfirmOrder`;
- `CancelOrder`.

A command describes intent and supplies the data the owner needs to decide whether the action can proceed. The owner checks current conditions and applies the change.

Example:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class ReserveStock:
    sku: str
    quantity: int
    request_id: str

class InventoryService:
    def reserve(self, command: ReserveStock):
        if command.quantity <= 0:
            raise InvalidQuantityError()

        available = self._stock.get_available(command.sku)
        if available < command.quantity:
            return ReservationRejected("insufficient_stock")

        return self._stock.create_reservation(
            sku=command.sku,
            quantity=command.quantity,
            request_id=command.request_id,
        )
~~~

This example only illustrates where checks and orchestration live; in a concurrent environment, reading, checking, and creating a reservation must be performed atomically or protected by an equivalent mechanism. You cannot rely on a prior read to guarantee data remains unchanged when writing.

### 3.2. Read-Only Queries

A query requests data without intending to change business state:

~~~python
@dataclass(frozen=True)
class GetAvailability:
    sku: str

def get_availability(query: GetAvailability):
    return inventory_read_model.find_availability(query.sku)
~~~

Separating read intent from write intent clarifies contracts, simplifies authorization, and eases testing. A query can use a read model optimized for lookup; a command must pass through the authoritative owner to mutate data.

### 3.3. Why Callers Should Not Mutate State Directly

Suppose Checkout executes:

~~~python
stock = inventory_repository.get(sku)
stock.available_to_sell -= quantity
inventory_repository.save(stock)
~~~

Checkout has taken on the responsibility of enforcing inventory rules. If another flow does the same thing, the two call sites may:

- use different calculation formulas;
- forget to guard against negative quantities;
- overlook reservation expiration rules;
- fail to record adjustment history;
- overwrite concurrent changes;
- require updating multiple callers whenever the schema changes.

Let Inventory provide a meaningful operation:

~~~python
inventory.reserve(sku, quantity, request_id)
~~~

Business-operation APIs protect ownership and keep rules in one place. Callers do not need to know internal storage steps.

## 4. Protecting Data with Encapsulation and Invariants

Encapsulation keeps state inside the owning component and allows changes only through controlled operations. An invariant is a condition that must always hold for valid state.

Examples of inventory invariants:

- physical on-hand quantity is non-negative;
- reserved quantity never exceeds reservable quantity;
- a reservation can only be released or confirmed in valid states;
- one `request_id` does not create multiple reservations for the same intent;
- an inventory adjustment requires a reason or appropriate permission if required by the business.

A domain model can encapsulate state:

~~~python
class Stock:
    def __init__(self, sku, on_hand, reserved):
        if on_hand < 0 or reserved < 0 or reserved > on_hand:
            raise InvalidStockState()
        self._sku = sku
        self._on_hand = on_hand
        self._reserved = reserved

    @property
    def available_to_sell(self):
        return self._on_hand - self._reserved

    def reserve(self, quantity):
        if quantity <= 0:
            raise InvalidQuantityError()
        if quantity > self.available_to_sell:
            raise InsufficientStockError()
        self._reserved += quantity
~~~

Callers ask the object to perform `reserve` instead of mutating `_reserved` directly. Validation rules stay close to the state they protect.

Encapsulation within a single object is not enough if callers can still update storage tables directly or invoke a wide write endpoint. Data boundaries must be protected across APIs, access permissions, and infrastructure.

### 4.1. Aggregates and Consistency Boundaries

In Domain-Driven Design, an aggregate is a cluster of domain objects managed through an aggregate root. The root controls modifications to protect invariants inside the consistency boundary.

For example, `Order` can manage line items and order status. Callers ask `Order` to add line items or confirm the order through the root; callers do not edit internal fields individually and hope rules hold automatically.

An aggregate is not synonymous with a table or a folder. It defines the scope within which invariants must be kept consistent. An aggregate boundary that is too large can cause heavy updates and high contention; one that is too small can scatter related rules.

Not every system needs full DDD. However, the idea of defining who is allowed to change a group of state and where invariants are enforced is valuable for every collaborating API.

## 5. Making Explicit Which Fields May Be Modified

A data-modification contract must clearly state the scope of changes. Do not rely on callers "knowing" which fields should be sent.

### 5.1. Separating Managed Fields from Read-Only Fields

A resource might contain:

| Field | Owner | Ordinary Caller Modifiability |
|---|---|---|
| `sku` | Catalog or Inventory | Immutable after creation |
| `on_hand_quantity` | Inventory | Only via stock receipt or adjustment operations |
| `reserved_quantity` | Inventory | Only via reservation or release |
| `available_to_sell` | Inventory | Read-only, derived from owned state |
| `display_name` | Catalog | Via catalog info update API |
| `created_at` | Resource creator | Read-only |
| `version` | Resource owner | Read-only, used for concurrency control |

Classifying fields prevents mass assignment—binding an entire payload onto an object or entity without restricting which fields are editable.

Unsafe example:

~~~python
def update_stock(payload):
    stock = repository.get(payload["sku"])
    for field, value in payload.items():
        setattr(stock, field, value)
    repository.save(stock)
~~~

A caller could send extra fields like `reserved`, `status`, or `version` to modify disallowed data. Explicitly whitelist accepted fields and enforce authorization at the owner.

### 5.2. Specialized Commands for Each Intent

Instead of one update endpoint for every field:

~~~http
PATCH /v1/inventory/items/BOOK-01
~~~

specialized operations can be used:

~~~http
POST /v1/inventory/items/BOOK-01/receipts
POST /v1/inventory/items/BOOK-01/adjustments
POST /v1/inventory/reservations
POST /v1/inventory/reservations/res-581/releases
~~~

Each operation can require different data and permissions. For example, receiving stock may require a document reference, quantity, and warehouse; adjustments may require a reason, actor, and elevated permission; reservations require a `request_id` and positive quantity.

Specialized APIs clarify intent and authorization checks. When a `PATCH` endpoint remains suitable for simple profile updates, explicitly define the editable fields and the effect of each field.

### 5.3. Distinguishing PUT and PATCH

In HTTP, `PUT` is commonly used to replace a resource representation per contract; `PATCH` is used to apply a partial change. The exact usage must be documented consistently:

- `PUT` must clarify the full representation the caller sends and what omitted fields mean.
- `PATCH` must clarify how operations are represented, which fields may be modified, and the difference between omitting a field, setting it to `null`, and setting an empty value.
- Both must check permissions, invariants, and versions when concurrency control is present.

Example `PATCH`:

~~~json
{
  "display_name": "Nguyen An"
}
~~~

If the `email` field is omitted, the contract can specify that the email stays unchanged. If `email` is sent as `null`, the contract must specify whether that deletes the email or is invalid. If a caller sends an uneditable field, the API should reject or handle it per published rules rather than silently writing it onto the entity.

## 6. Controlling Concurrent Changes

When multiple callers read and modify the same resource, data ownership still requires a conflict-handling policy. Otherwise, one update can overwrite another.

### 6.1. The Lost Update Problem

Suppose stock quantity is 10:

1. Caller A reads 10.
2. Caller B also reads 10.
3. A receives 3 more and writes 13.
4. B receives 2 more and writes 12 based on the stale value.

The final result is 12, when it should have been 15. A's update was lost.

Reading and then writing back an entire object is risky without transactions, locks, or version checks. The data owner must choose an appropriate protection mechanism.

### 6.2. Optimistic Concurrency with Versions

A common approach is storing a version number that increments on every update. Callers read the resource along with its version:

~~~json
{
  "sku": "BOOK-01",
  "available_to_sell": 12,
  "version": 8
}
~~~

When sending a change, the caller supplies the version it read:

~~~http
PATCH /v1/catalog/items/BOOK-01
If-Match: "8"
Content-Type: application/json

{
  "display_name": "Software Design"
}
~~~

The owner updates only if the current version is still 8. If another caller already updated it to version 9, the stale request is rejected with an appropriate conflict response, such as HTTP 412 when using `If-Match`.

In the database, checking the version and updating must happen in a single atomic operation:

~~~sql
UPDATE catalog_item
SET display_name = :name,
    version = version + 1
WHERE sku = :sku
  AND version = :expected_version;
~~~

If 0 rows are updated, the data may have changed or no longer exist; the API needs to define how to distinguish those cases and respond per the contract.

### 6.3. Pessimistic Locking and Transactions

For operations requiring strong consistency across a region of data, appropriate transactions and locks can be used. For example, a reservation operation needs to check available stock and increment reserved quantity within the same transaction or an equivalent atomic mechanism.

Locks can reduce concurrency and increase deadlock risk if held too long. Lock only the necessary scope, in a consistent order, and for short durations.

### 6.4. Choosing a Policy by Data Type

Not all data needs the same strategy:

| Data or Operation | Potentially Suitable Policy |
|---|---|
| Records edited concurrently by multiple users | Version/ETag and conflict responses |
| Inventory reservation | Transaction or atomic update to protect quantities |
| Draft edited by a single user | Last-write-wins may suffice if accepted by business |
| Event counters | Atomic increment or serialized processor |
| Read models updated from events | Accept eventual consistency and monitor lag |

Last-write-wins is not the default solution. Use it only when losing an older update is acceptable to the business. For financial data, inventory, or critical state, an explicit policy is needed.

## 7. Write Permissions and Data Security

Architectural ownership and user access control are related but not identical. The data owner defines system rules; authorization policies determine which principals may perform which operations on specific data.

Data-modifying APIs should verify:

- does the caller have a valid identity?
- is the caller permitted to perform this operation?
- does the caller have permission on the specific resource or tenant?
- are the submitted fields within the allowed editable scope?
- does the data satisfy business rules and invariants?
- does the operation require an audit trail or reason for change?

Do not trust fields like `owner_id`, `tenant_id`, `role`, or `approved` submitted by a client when those are system-managed values. Values should be derived from the authenticated identity or verified against the owner's policy.

For instance, a profile update API should not allow callers to set:

~~~json
{
  "display_name": "An",
  "role": "administrator",
  "tenant_id": "another-company",
  "email_verified": true
}
~~~

The owner must separate ordinary profile updates from administrative or verification operations. Using separate DTOs per command helps restrict valid fields and prevent mass assignment.

## 8. When Data Must Be Shared Across Multiple Components

Systems often need the same information for multiple purposes. This does not mean multiple components should edit the same record.

### 8.1. Reading via the Owner's API

A straightforward option is for consumers to call a read API published by the owner. This can provide the freshest data under the API's guarantees, though it creates temporal and availability coupling when called synchronously.

Suitable when:

- fresh data is needed at operation time;
- call volume and latency are acceptable;
- the consumer needs an authoritative result before making a decision.

### 8.2. Using Events and Read Models

The owner can emit an event after a successful change:

~~~json
{
  "event_id": "evt-882",
  "event_type": "InventoryReservationCreated",
  "occurred_at": "2026-12-11T09:32:00Z",
  "reservation_id": "res-581",
  "sku": "BOOK-01",
  "quantity": 2
}
~~~

Consumers update their own projections to serve search, reporting, or display. Projections may lag behind the authoritative source; they should not be used to make decisions requiring concurrent validation such as reserving stock.

Event contracts must clarify:

- what fact the event represents;
- who publishes it and who owns the schema;
- event identifiers and ordering;
- schema versioning;
- the possibility of duplicate, delayed, or out-of-order delivery;
- how consumers handle missed events or processing failures.

### 8.3. Copies Do Not Become a Second Authoritative Source

A report may store a copy of order data for aggregation. However, if a user edits the copy in the report, that change must be sent back to the component owning orders via a command or API. Reporting should not write directly back into Checkout's database.

If a component needs to maintain its own data for its own purposes, distinguish source data from derived data. For example, Payment can store an order ID to link a transaction, while authoritative order status still belongs to Order.

## 9. Expressing Ownership in the API Contract

A data API contract should answer the following questions:

| Item | Question to Answer |
|---|---|
| Owner | Which component is the authoritative source of the data? |
| Scope | Which resources or concepts belong to the contract? |
| Read rights | Who may read which fields, under what conditions? |
| Write rights | Who may request changes and which operations are allowed? |
| Invariants | Which conditions must hold before and after operations? |
| Managed fields | Which fields are read-only, and which may callers update? |
| Concurrency | Which version, ETag, transaction, or conflict policy is used? |
| Outcomes | How are success, rejection, conflict, and transient errors expressed? |
| Side effects | Are any events, notifications, or related updates emitted? |
| Freshness | Is returned data from the live source or a lagging read model? |
| Audit | Must who changed what, when, and why be recorded? |
| Compatibility | Along what roadmap will fields and operations change? |

Example reservation contract description:

~~~text
Owner:
    Inventory is the authoritative source for quantities and reservations.

Operation:
    reserve(sku, quantity, request_id)

Permissions:
    Checkout may request reservations via the API.
    Checkout may not write directly to stock or reservation data.

Preconditions:
    quantity is a positive integer.
    SKU must exist and have enough available quantity.

Guarantees:
    Checking and reserving execute atomically.
    The same request_id with the same payload creates no extra reservation.
    Every successful change is reflected in Inventory state.

Outcomes:
    RESERVED, INSUFFICIENT_STOCK, or UNKNOWN_SKU.
    When RESERVED, returns reservation_id and expiration timestamp.

Concurrency:
    Timeout does not confirm the request failed.
    Caller queries by request_id before sending a new intent.
~~~

This contract tells both consumer and provider who has the right to modify data, what is guaranteed, and how to handle ambiguous outcomes.

## 10. Managing Schema and Data Contract Changes

Data ownership includes responsibility for managing changes. When schemas or field meanings change, assess the impact on all consumers.

### 10.1. Adding Fields

Adding an optional field is usually compatible if:

- old consumers ignore unknown fields;
- the new field has a clear meaning and does not alter how old fields are interpreted;
- old callers are not required to send the new field for old operations to work;
- defaults and omission behavior are defined.

Do not assume every client ignores unknown fields; verify the rules of the protocol and decoders in use.

### 10.2. Renaming or Removing Fields

Renaming or removing fields can break callers. Transition step by step:

1. Add the new field and publish its meaning.
2. Temporarily support the old field during a transition period.
3. Migrate callers to the new field.
4. Monitor usage of the old field where possible.
5. Deprecate and remove the old field after the announced schedule completes.

### 10.3. Changing Meaning While Keeping the Same Type

This is an especially dangerous change. For instance, `available_quantity` previously subtracted reserved stock, and then later returns total physical quantity. The schema and numeric type remain unchanged, yet consumers can make wrong decisions.

Semantic changes must be treated as contract changes. Use a new field name or version, clear documentation, and compatibility tests. Never silently change the meaning of data callers actively rely on.

### 10.4. Data Migration Is the Owner's Responsibility

If the owner changes its internal schema, it is responsible for migrations, data conversion, and ensuring the API continues to satisfy the contract. Callers should not have to alter the owner's tables to adapt to a migration.

During transitions, you may need to support reading both old and new formats, writing in a canonical format, or migrating in phases. Execution depends on the technology, but schema decisions belong to the data owner.

## 11. Testing Ownership and Modifiability

Testing should verify not only that data has the right shape, but also the right owner, permissions, and mutation rules.

| Test Type | What to Verify | Example |
|---|---|---|
| Domain unit tests | Invariants hold | Cannot reserve negative quantities or exceed available stock |
| API contract tests | Fields are read and edited per contract | Callers cannot submit `reserved_quantity` in item metadata update API |
| Authorization tests | Principals only edit permitted data | User of tenant A cannot modify resources of tenant B |
| Concurrency tests | Conflicts are detected or handled properly | Stale version cannot overwrite newer update |
| Idempotency tests | Resending the same intent causes no duplicate effects | Same `request_id` creates only one reservation |
| Integration tests | Transactions and storage protect invariants | Two concurrent reservation requests do not make stock negative |
| Architecture tests | Consumers do not write directly to owner data | Checkout does not import Inventory's internal repository |
| Event contract tests | Copies update per event contract | Consumer handles duplicate events without creating duplicate records |

Example optimistic concurrency test:

~~~python
def test_stale_version_cannot_overwrite_newer_data(api):
    original = api.get_item("BOOK-01")
    api.update_item(
        "BOOK-01",
        expected_version=original.version,
        display_name="Design Basics",
    )

    stale_result = api.update_item(
        "BOOK-01",
        expected_version=original.version,
        display_name="Old Name",
    )

    assert stale_result.status == "conflict"
    assert api.get_item("BOOK-01").display_name == "Design Basics"
~~~

This is a contract test example; the implementation must perform the version check and update atomically. A simple sequential test does not replace real concurrency testing if the system experiences concurrent requests.

## 12. Comprehensive Example: Catalog, Inventory, and Checkout

Suppose a bookstore system has three components:

- Catalog manages book names, descriptions, and display info.
- Inventory manages quantities, warehouses, and reservations.
- Checkout manages orders and the ordering workflow.

Ownership can be described as:

| Data | Owner | What Other Components Can Do |
|---|---|---|
| Book title and description | Catalog | Read for display; request edits via Catalog API if authorized |
| Physical quantity | Inventory | Read via API; request stock receipts or adjustments per permissions |
| Reservations | Inventory | Request creation or release via published operations |
| Orders and order status | Checkout | Read or request status transitions via Checkout API |
| Order summaries for reports | Reporting | Build projections from data or events; never edit the source |

Ordering flow:

1. Checkout receives a book order request.
2. Checkout asks Inventory to reserve stock.
3. Inventory checks availability and creates a reservation if valid.
4. Checkout creates or updates the order based on reservation results and business rules.
5. Components needing display or reporting receive data via published APIs or events.

If Checkout directly decrements quantities in Inventory's table, ownership has been broken. If Reporting updates order status by writing straight to Checkout's table, a projection has become a second write source. If Catalog edits stock fields because both happened to share one form, two responsibilities have been mixed.

Clear boundaries allow each component to change its internal schema and implementation, as long as the contracts consumers rely on are upheld.

## 13. Common Mistakes

### 13.1. Assuming a Shared Database Means Shared Ownership

Multiple modules can share one physical database. That does not mean any module may write to every table. Enforce write boundaries by owner and publish APIs or commands for changes.

### 13.2. Allowing Callers to Submit Entire Records

Full payloads can expose internal fields and allow unintended edits. Use commands or DTOs that restrict editable fields.

### 13.3. Letting Read Models Drive Authoritative Changes

Projections can lag or miss the latest updates. Use them for appropriate queries; operations needing guarantees must be confirmed by the owner.

### 13.4. Using Last-Write-Wins for Every Kind of Data

This policy can lose updates. Identify which data tolerates overwrites and which data needs versions, transactions, or conflict handling.

### 13.5. Publishing Versions Without Atomic Checks

A version field does not protect data if the application reads the version and updates in two separate steps. The version check and write must execute atomically.

### 13.6. Treating Data Copies as the Source of Truth

Replication for performance or reporting does not transfer ownership. Know where the copy updates from, how stale it can be, and how to request edits to the source.

### 13.7. Relying Only on UI Authorization

Hiding an edit button does not protect data. The owner must check permissions at the API or command handler layer, including resource scope and editable fields.

## 14. Process for Designing a Data Contract

When creating or changing data-related APIs, follow these steps:

1. **Identify the concept:** what business fact does the data represent?
2. **Select the owner:** which component is the authoritative source and responsible for invariants?
3. **Separate reads and writes:** what must consumers query, and what behaviors must they request?
4. **Restrict editable fields:** which fields are read-only, which are updatable, and who is permitted?
5. **Design operations:** which commands or endpoints express intent and validity conditions?
6. **Define concurrency:** which version, ETag, transaction, lock, or conflict policy applies?
7. **Define outcomes:** how are success, rejection, not found, conflict, and transient errors expressed?
8. **Define sharing:** which read APIs, events, or read models serve consumers?
9. **Manage changes:** how will schemas and semantics evolve compatibly?
10. **Test:** verify ownership, authorization, invariants, concurrency, and contracts.

You do not need to document every field at the same level of detail. Focus on data with multiple consumers, sensitive data, concurrently modified data, or data with critical invariants.

## 15. Review Checklist

Before approving an API or data change, ask:

- Which component is the authoritative source of the data?
- Who is responsible for meaning and invariants?
- Which fields may callers read, and can the data be stale?
- Which fields or operations may callers request to change?
- Are any internal or read-only fields currently allowed to be modified?
- Does the API use intent-based commands or let callers mutate state directly?
- Are authorization checks enforced at the owner?
- Can concurrent updates cause data loss?
- Are appropriate versions, ETags, transactions, or idempotency in place?
- Are copies/read models mistaken for the original source?
- Do events and schemas clearly describe meaning and compatibility?
- Do tests prevent consumers from writing directly to the owner's data?

## 16. Key Takeaways

- Data ownership is responsibility for the meaning, validity, invariants, and lifecycle of data.
- One authoritative source should be clearly defined for each business fact; copies or read models must not become a second write source.
- Read rights and write rights are two distinct contracts. Consumers should modify data only through operations published by the owner.
- Commands express business intent; queries serve reads. APIs should not grant broader write access than needed.
- Encapsulation and aggregates help keep invariants close to where state is owned.
- Versions, ETags, transactions, and idempotency protect data from concurrent updates and duplicate requests.
- Event APIs or read models can share data while preserving ownership at the source component.
- Testing must verify permissions, editable fields, consistency, conflicts, and contract compatibility.

When each component knows which data belongs to its responsibility and other parties change data only through clear contracts, the system can evolve piece by piece without blurring ownership and consistency.
