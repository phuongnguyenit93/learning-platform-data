# Deleting Objects by Business Semantics and Ownership Relationships

In software, deletion is often represented by a Delete button, a SQL `DELETE` statement, or an HTTP `DELETE` endpoint. However, in Domain-Driven Design (DDD), deleting an object is a decision tied to business meaning and lifecycle. An order may be cancelled, an account may be closed, a contract may expire, an order line may be removed from a draft order, and a record may be archived. These actions do not necessarily share the same meaning as permanently erasing data from the database.

Before deleting, the team needs to understand what state the object is currently in, who owns its lifecycle, which objects depend on it, which rules must be protected, and what history must be retained. Specifically, in the aggregate model, internal objects are typically added or removed only through the aggregate root to preserve invariants. Across independent aggregates or bounded contexts, deletion must be coordinated through appropriate contracts and workflows.

This lesson presents how to choose deletion semantics, distinguish deletion from other lifecycle-ending actions, handle ownership relationships, apply cascading in a controlled way, and design deletion in distributed systems.

## 1. Deletion is a business behavior

A request like "delete customer" is not enough to determine what the software should do. The requester might want to:

- Prevent the customer from continuing to log in.
- End the business relationship while retaining transaction history.
- Hide the profile from standard operational screens.
- Remove a profile created by mistake that has no transactions yet.
- Erase personal data under an approved policy.
- Completely delete an unreferenced technical record.

These goals lead to different behaviors and consequences. If the team implements all of them with a single `deleteCustomer()` method, the code might accidentally delete data that must be kept, fail to revoke access rights properly, or lose history needed for reconciliation.

In DDD, start with the question: **what does the business want to happen to the object and its relationships?** Only then decide on the domain state, events, data changes, and corresponding storage approach.

### 1.1. Distinguishing behavior from storage operations

A storage operation might be `DELETE FROM customer`, while the business behavior could be `CloseCustomerAccount`, `DeactivateCustomer`, or `ErasePersonalData`. Behavior names should reflect what the user or organization actually requested.

Conversely, not every lifecycle-ending behavior has to delete a record. Closing an account may transition state to `CLOSED`; cancelling an order may record `CANCELLED`; archiving a file may move it to separate archive storage. These records remain to protect history and business relationships.

## 2. Distinguishing delete, deactivate, close, cancel, archive, and expire

These terms are often used interchangeably in conversation, yet they represent different outcomes. The team needs to agree on meanings within the corresponding bounded context.

| Action | Common meaning | Can data still exist? | Example |
| --- | --- | --- | --- |
| Delete | Remove an object or data according to policy | May be physically deleted or marked deleted | Deleting a draft line created by mistake |
| Deactivate | Stop allowing the object to be used | Usually still exists | Deactivating a user who left the company |
| Close | End an open activity or relationship | Usually still exists for historical lookup | Closing an account or case |
| Cancel | Abort a pending or ongoing commitment/workflow per policy | Usually keeps history and reason | Cancelling an order |
| Archive | Move out of daily operational flows while keeping for lookup | Yes | Archiving a completed contract |
| Expire | Object loses validity due to deadline or condition | Usually still exists | Expired discount coupon |
| Revoke | Withdraw a granted permission, license, or consent | Usually keeps evidence and timestamp | Revoking access rights or authorization |
| Erase | Delete specific data according to data policy | Depends on scope and requirements | Erasing permitted personal information |

This is a general distinction. Each organization must define exact terms based on its business, contracts, and applicable policies. For instance, "cancelling a contract" may differ from "revoking a contract" in authority and legal effect.

### 2.1. Cancelling an order does not mean deleting the order

When a customer cancels a confirmed order, the business may need to keep:

- Order ID and buyer information.
- Creation, confirmation, and cancellation timestamps.
- The person or process requesting cancellation.
- Reason and approval outcome.
- Payment, refund, and inventory reservation status.
- Events that occurred prior to cancellation.

If the order is physically deleted, the system loses the ability to explain why money was collected, why warehouse stock was released, or why the customer received a refund. The appropriate behavior is usually `cancel()` and transitioning state, accompanied by necessary coordination steps.

### 2.2. Deactivating is not the same as deleting

Deactivating a login account can block authentication while preserving the user profile, action history, and relationships to other data. If the user is permitted to return, the account can be reactivated per policy. Physical deletion carries different consequences and may be irreversible.

### 2.3. Archiving is not deleting

Archiving typically changes how data is accessed or stored, such as removing ended contracts from default lists. The data can still be retrieved for auditing, support, or reconciliation. Archiving can be implemented via state, partitioning, or separate archive storage, depending on technical requirements.

## 3. Identifying ownership relationships before deletion

An object can be related to many other objects, yet not every relationship is an ownership relationship. Properly distinguishing these two types is critical to deciding whether cascading deletion is permissible.

### 3.1. Ownership relationship

One object owns another when the inner object's lifecycle depends on the owning object according to domain rules. The inner object usually has no independent meaning outside the owner's scope.

For example, `OrderLine` typically belongs to an `Order`. When a draft order is discarded per policy, internal order lines can be discarded along with the aggregate. An order line is not an independent order and outsiders should not modify it directly.

### 3.2. Reference or association relationship

An object can reference another object without owning its lifecycle. For example:

- `Order` references `CustomerId`, yet deleting an order does not mean deleting the customer.
- `Invoice` references `OrderId`, yet the invoice lifecycle can be independent and must be kept under accounting regulations.
- `Shipment` references `OrderId`, yet cancelling an order cannot automatically delete shipment history that already happened.
- `Payment` references `OrderId`, yet payment transactions must be reconciled separately.

In these cases, deleting the referenced object can corrupt history or break the meaning of remaining objects. The system needs relationship-handling policies, such as preventing deletion, retaining references, replacing with an anonymized state, or executing a transition workflow.

### 3.3. Database relationships do not determine business ownership

Foreign keys, cascade options, and one-to-many relationships in an ORM describe how data is stored or mapped. They do not by themselves prove that one object owns another object's lifecycle.

For example, the `order_line` table has a foreign key to `orders` configured with `ON DELETE CASCADE`. This configuration may fit if lines exist only as part of a draft order and policy permits deleting the order. However, it can be wrong if lines must be kept for traceability, or if the order has already generated invoices and transactions.

Ownership decisions must come from the business and the aggregate model; database constraints are designed to enforce those decisions.

## 4. Deleting internal objects through the aggregate root

In DDD, the aggregate root is the external entry point to objects within the aggregate. If an internal entity needs to be added, modified, or removed, the operation should go through the root to maintain invariants.

For example, a draft order may allow removing an order line. However, a confirmed order may forbid deleting a line directly; instead it requires an order amendment workflow, partial cancellation, or return request.

```text
Application Service
        |
        v
OrderRepository
        |
        v
Order (Aggregate Root)
        |
        +---- OrderLine A
        +---- OrderLine B
        +---- OrderLine C

Request to remove OrderLine B
        |
        v
Order.removeLine(lineId)
        |
        +--> check order status
        +--> check line exists
        +--> check invariants (e.g. order must still have at least one line)
        +--> remove line if allowed
        +--> recalculate total and record change
```

### 4.1. Example: removing an order line from a draft order

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status;

    public void removeLine(OrderLineId lineId) {
        ensureDraft();

        boolean removed = lines.removeIf(line -> line.id().equals(lineId));
        if (!removed) {
            throw new OrderLineNotFoundException(lineId);
        }

        // Total is computed from remaining lines.
        // Can record OrderLineRemoved if business requires.
    }

    private void ensureDraft() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderCannotBeModifiedException(id, status);
        }
    }
}
```

This is an illustrative example. If the business requires orders not to be empty, the root must check that invariant before removing the last line. If the order is already confirmed, the behavior may be rejected or replaced by a dedicated adjustment use case. The root's method is where rules are enforced, not an arbitrary collection removal.

### 4.2. Repository saves the aggregate after modification

The application service loads the root, invokes the behavior, and saves the aggregate:

```java
public final class RemoveOrderLineService {
    private final OrderRepository orders;

    public RemoveOrderLineService(OrderRepository orders) {
        this.orders = orders;
    }

    public void remove(OrderId orderId, OrderLineId lineId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.removeLine(lineId);
        orders.save(order);
    }
}
```

The repository does not need to expose an `OrderLineRepository.deleteById()` allowing external callers to delete internal entities. Such an API can break aggregate boundaries and bypass `Order` invariants.

### 4.3. When to delete the whole aggregate?

An aggregate can be physically deleted when the business confirms it no longer needs to exist and dependent relationships have been handled. For instance, a draft created by mistake, with no transactions or history to preserve, can be deleted per policy.

However, for a confirmed, paid, or shipped order, the behavior is typically cancellation or ending the lifecycle rather than deleting the aggregate. If there is a personal data erasure request, the team must determine precisely which data is erased, which data must be retained, and how to preserve the integrity of remaining records.

## 5. Deleting value objects and changing values

Value objects are defined by their values and have no distinct identity in the model. Therefore, "deleting a value object" usually means removing a value from its owning object or replacing it with another value.

For example:

- Removing a secondary shipping address from a profile.
- Removing a promo code from a draft order.
- Replacing an effective date range with a new range.
- Removing a tag from an article's tag set.

If the value object belongs to an aggregate, changing it should still go through the root whenever it affects invariants. A `ShippingAddress` can be replaced with a new address while the order is in an editable state. There is no need to create a separate repository or deletion API for a value object if it has no independent lifecycle.

## 6. Deleting independent entities and lifecycle policies

An entity with its own identity and lifecycle may require an explicit termination behavior. Yet how it ends depends on business meaning.

Example for a customer account:

- `deactivate()` stops the account from being used.
- `close()` ends the relationship or account according to workflow.
- `archive()` moves the record out of regular operational flows.
- `erasePersonalData()` removes or anonymizes data defined within policy scope.

Do not lump these behaviors into a single `delete()` merely because all of them stop the object from appearing in active lists.

### 6.1. Defining terminal states

An entity can have states `ACTIVE`, `INACTIVE`, `CLOSED`, `CANCELLED`, `EXPIRED`, or `ARCHIVED`. These states help the model express what happened and what actions remain allowed.

For example, a closed account may not initiate new transactions yet still allow querying history. An expired contract may no longer be in effect yet still need to be read to resolve disputes. A terminal state does not necessarily mean an inaccessible state.

### 6.2. Recording reason and actor

For actions such as cancelling, closing, revoking, or erasing data, it may be necessary to record:

- Timestamp of execution.
- Requesting person or process.
- Reason or justification.
- Before and after state.
- Scope of affected data.
- Outcomes of related steps.

Not every technical deletion requires all of this information. Base the data to be persisted on traceability requirements and business meaning.

## 7. Hard delete and soft delete

At the storage layer, two approaches are commonly mentioned.

**Hard delete** removes the record from the storage under consideration. After deletion, the record may no longer be queryable, and recovery depends on backups or other storage mechanisms.

**Soft delete** marks the record as deleted or inactive, usually with a `deleted` flag, a `deletedAt` timestamp, or a corresponding status. The record remains in the database and can be hidden from default queries.

| Criterion | Hard delete | Soft delete |
| --- | --- | --- |
| Record in primary table | Removed | Remains present with a deleted marker |
| Recovery | Usually requires backups or other copies | Recoverable if policy allows |
| Querying | Deleted records are absent | Every query must filter status properly |
| Unique constraints | Values can be reused after deletion depending on constraints | Old records may still occupy unique keys |
| History | Needs a separate audit mechanism if required | Can keep data, though not necessarily sufficient for audit |
| Storage impact | Reduces data in the table | Increases data volume and query complexity |

Neither option is always right. Soft delete is useful when recovery or trace retention is needed, yet it does not automatically satisfy all auditing or privacy requirements. Hard delete is suitable when data is genuinely permitted to be removed and references have been resolved.

### 7.1. Soft delete needs clear rules

If using a `deletedAt` flag, determine:

- Which queries exclude deleted records by default?
- Are administrators allowed to view deleted records?
- Are relationships allowed to reference deleted records?
- Is recovery possible and who has permission?
- How do unique constraints handle deleted data?
- When is the record physically deleted or anonymized?

Without consistent conventions, one part of the application might hide a record while another still displays or processes it normally.

### 7.2. Soft delete does not replace an audit log

A `deletedAt` column only indicates when deletion was marked. It does not necessarily tell who performed it, why, the previous state, or what changes occurred. If full history is needed, use an audit log or appropriate domain events.

## 8. Cascade delete: controlled cascading deletion

**Cascade delete** is a mechanism where deleting one object triggers deletion of related objects. It can be executed in the ORM, database, or application logic.

Cascading fits when child objects truly depend on the parent object for their lifecycle. For example, a draft line or a private configuration component can be removed alongside its owning aggregate.

Cascading is dangerous when the relationship is merely a reference. Deleting a customer should not automatically delete all orders, invoices, payment transactions, and shipments if those records must be kept independently.

### 8.1. Distinguishing ORM cascade from business cascade

ORM cascading such as `CascadeType.REMOVE` or `orphanRemoval = true` controls persistence behavior. It does not inherently understand order cancellation conditions, deletion permissions, financial obligations, or history to be preserved.

Business cascade is an intentional workflow: when an object ends, the system determines which objects must be closed, cancelled, revoked, anonymized, or deleted per rules. That workflow may span multiple aggregates and must handle mid-process failures.

Do not enable cascade remove simply because two entities have a `@OneToMany` relationship. Confirm ownership and lifecycle first.

### 8.2. Orphan removal

Orphan removal is typically used when a child entity no longer belongs to the owner's collection and needs to be removed from the database. This can make sense for `OrderLine` in a draft order if the line has no meaning outside the order.

However, if a child entity has history or is independently referenced, removing it from the collection should not automatically delete the record. Distinguish "no longer belongs to this set" from "no longer exists in the business."

### 8.3. Database deletion does not replace domain workflows

A SQL cascade command can quickly delete many rows, yet it will not emit domain events, issue refunds, release inventory, revoke permissions, or send notifications. If those actions are business requirements, coordinate them before or during the lifecycle-ending workflow.

## 9. Reference relationships and handling when an object is deleted

When an entity is referenced by other objects, the team must define policies to prevent orphaned data or meaningless history.

Common options include:

| Policy | Meaning | When it may be appropriate |
| --- | --- | --- |
| Restrict / Prevent delete | Reject deletion if important references remain | Customer still has open contracts or invoices |
| Set null | Clear reference if relationship is optional and losing the link is acceptable | Assignee no longer works here, record still exists |
| Replace with another reference | Transfer ownership or reference to another object | Reassigning cases to a new staff member |
| Keep snapshot | Store necessary info at transaction time | Invoice retains buyer name and address at issuance |
| Tombstone / redirect | Keep a trace that an old ID was deleted or replaced | Synchronizing multiple systems or handling legacy references |
| Anonymize | Remove or replace identifying data while preserving necessary transaction structure | When policy allows erasing identity yet requires aggregate metrics |

Do not automatically pick `SET NULL` just to avoid foreign key errors. Dropping a reference can leave an invoice without an identifiable buyer or a transaction without an origin. Confirm with the business and relevant retention requirements.

### 9.1. Snapshots can protect historical meaning

An order or invoice often needs to retain information as of the transaction time. If it only references `CustomerId` and always pulls the current name and address from the customer profile, history can change along with the current profile.

In some models, transaction aggregates hold snapshots such as buyer name, billing address, or applied price at confirmation time. A snapshot does not mean copying all customer data; it stores the values needed to explain the transaction per policy.

## 10. Deletion in distributed systems and across bounded contexts

An entity can be referenced by multiple bounded contexts or external systems. Deleting a record in one database does not make replicas, caches, search indexes, messages, or partner systems automatically disappear.

For example, when a user account is deactivated, the system may need to:

1. Block login in the identity context.
2. Revoke sessions and tokens.
3. Update access permissions in related services.
4. Hide the profile from operational lists.
5. Retain transactions and audit records per policy.

This is a multi-step process. It can be orchestrated via domain events, policies, or sagas. Do not assume a `DELETE` statement in one service guarantees every system has forgotten the object.

### 10.1. Publishing lifecycle-ending events

When a business behavior occurs, the owning context can emit events such as:

- `CustomerAccountDeactivated`.
- `SubscriptionCancelled`.
- `ContractClosed`.
- `PersonalDataErasureRequested`.
- `ProductDiscontinued`.

Other contexts receive the events and perform actions within their responsibilities. Event names should express precisely what happened or what request was recorded; do not use a generic `EntityDeleted` event if parties need to distinguish reasons and semantics.

### 10.2. Tombstones and deletion synchronization

In data synchronization systems, a **tombstone** is a marker indicating that an ID has been deleted or is no longer valid. It helps consumers recognize that a record disappearing is an intentional change rather than data that never existed.

For example, a search index needs to receive a deletion message to remove a document from search results. If updates simply stop arriving, stale copies can persist indefinitely.

Tombstones need an identifier, timestamp, or version so consumers process them in order. If an older update message arrives after a tombstone, the consumer must avoid mistakenly restoring deleted data.

### 10.3. Handling mid-process failures

A cross-system deletion workflow can fail halfway through. For example, an account has been deactivated, yet a secondary service has not cleared its cache. Determine:

- Which steps are prerequisites?
- Can retries be performed safely?
- How do we detect a service that has not processed it yet?
- Is there a "deletion in progress" or "completed" status?
- When are compensating actions or operational intervention needed?
- How do we ensure deletion requests are not dropped?

Outbox/inbox, idempotent consumers, and sagas/process managers can help execute this workflow. They do not replace defining the semantics and ownership of each piece of data.

## 11. Retention, auditing, and data protection requirements

Deletion decisions can be governed by contracts, retention policies, accounting obligations, audits, disputes, or data protection requirements. The development team should not guess retention periods or permitted deletion scopes on their own.

A "delete customer data" request needs to be broken down into data groups:

- Direct identifying data such as name, email, phone number.
- Transaction data that may need retention under separate obligations.
- Authentication, session, and token data.
- Copies in caches, search indexes, logs, analytics, or backups.
- Data shared with vendors or other systems.

The team must clarify which data can be deleted, which must be retained, which can be anonymized, and which only needs restricted access. Legal and compliance decisions must be confirmed by appropriate authorities.

### 11.1. Anonymization differs from pseudonymization

**Anonymization** eliminates the ability to link data to an individual according to applicable criteria. **Pseudonymization** replaces identifying details with a code or alias, yet can still be re-linked given additional information.

Do not call replacing an email with a random ID anonymization if a mapping table still allows re-identifying that person. The degree and effectiveness of the measure must be evaluated in the context of the data.

### 11.2. Backups and data copies

Deleting a record in the primary database does not mean the data vanishes from backups, logs, or analytics systems. If deletion requirements cover copies, define backup lifecycle policies, retention durations, and how to prevent deleted data from reappearing upon restore.

One approach may be maintaining a tombstone list or re-applying deletion requests after backup restoration. Specific design depends on storage architecture and confirmed requirements.

## 12. APIs and modeling deletion commands

An API may use HTTP `DELETE`, yet business meaning still needs to be expressed in use cases and the domain model. The HTTP method describes an operation on a resource at the protocol layer; it does not decide cancellation, closing, or physical deletion by itself.

Examples:

| Endpoint or command | Meaning to express |
| --- | --- |
| `DELETE /draft-orders/{id}` | Delete draft if conditions are met |
| `POST /orders/{id}/cancellation` | Request order cancellation per policy |
| `POST /accounts/{id}/deactivation` | Deactivate account |
| `POST /contracts/{id}/closure` | Close contract |
| `POST /customers/{id}/erasure-requests` | Record data erasure request requiring review |

These are examples of API expression, not mandatory conventions. A REST API can use `DELETE` for a soft-delete behavior or a resource with its own lifecycle if semantics are clearly defined. What matters is that clients know the outcome and status of the request.

### 12.1. Idempotency and request outcomes

A client may resend a deletion request due to a timeout. The system must decide whether resending the same request is safe and how to respond if the object is already in a terminal state.

Some behaviors can be designed idempotently: requesting deactivation of an already deactivated account can return the current state. However, if the operation incurs fees, issues refunds, or sends notifications, ensure side effects do not repeat.

### 12.2. Authorization and precondition checks

Deletion is usually a high-impact action. The application layer must verify the actor, permissions, tenant, and object scope. The domain model checks business conditions such as current state, unfulfilled obligations, or unresolved relationships.

Do not treat hiding the Delete button in the UI as an authorization mechanism. Rules must be checked on the server side and in other triggering flows such as message consumers or background jobs.

## 13. Design process for deletion behaviors

When receiving a request to delete an object, the team can follow these steps.

### Step 1: Clarify the business goal

Ask whether the requester wants the object deactivated, hidden, lifecycle-ended, cancelled, or data-erased. Identify who is requesting and the desired outcome.

### Step 2: Identify the bounded context owning the object

Clarify which context owns the entity's identity, lifecycle, and rules. Do other contexts only reference it or hold decision authority over that object?

### Step 3: Identify the aggregate root and ownership

Is the object an aggregate root, an internal entity, or a value object? Does it have child objects whose lifecycles depend on it? Which relationships are merely references?

### Step 4: Check state and invariants

Is the object permitted to be deleted in its current state? Are there open orders, invoices, payments, contracts, or workflows that must be handled first?

### Step 5: Choose the ending semantics

Choose delete, deactivate, close, cancel, archive, expire, revoke, or erase according to agreed meanings. Define before/after states and recoverability.

### Step 6: Determine impact on relationships

For each related object, decide between restrict, cascade, set null, transfer reference, keep snapshot, tombstone, or anonymize. Do not apply one blanket policy to all relationships.

### Step 7: Define events and cross-context workflows

If other contexts must react, define appropriate domain events or integration events, step owners, retries, idempotency, and completion states.

### Step 8: Determine storage and traceability

Decide on hard delete, soft delete, archive, audit trail, retention, and backup handling according to confirmed policies.

### Step 9: Check permissions and test

Verify server-side permissions, valid/invalid states, remaining references, mid-step failures, repeated requests, and concurrency. Confirm that required data or relationships are not lost.

## 14. Common mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Using `delete()` for every lifecycle-ending action | Cancellation, closing, archiving, and erasing get lumped together | Use behavior names reflecting business policy |
| Deleting shipped orders instead of recording cancellation/return | Loss of transaction history and reconciliation capability | Model post-delivery states and workflows |
| Deleting internal entities directly from a separate repository | Bypasses aggregate root invariants | Modify through the root's behavior |
| Enabling cascade remove just because of an ORM relationship | Accidentally deletes invoices, payments, or independent data | Verify ownership and lifecycle before configuring cascade |
| Treating foreign keys as proof of ownership | Deletion policy gets dictated by database schema | Distinguish business relationships from storage relationships |
| Using soft delete but forgetting to filter queries | Deleted records still appear or get processed | Standardize query policies and test flows |
| Treating soft delete as complete auditing | Do not know who deleted or why | Record audit logs or domain events when needed |
| Deleting an entity referenced by multiple contexts without notifying | Caches and other systems hold stale data | Emit events, tombstones, and coordinate deletion |
| Assuming database deletion removes backups and logs | Data still exists in copies | Establish system-wide data lifecycle policies |
| Retrying deletion requests without controlling side effects | Sends notifications or runs workflows multiple times | Use idempotency and clear processing states |

## 15. Practical guidelines

When designing object deletion in DDD, the team should remember:

- **Start from business meaning.** Determine what the user wants to happen before choosing SQL or an HTTP method.
- **Distinguish ending activity from deleting data.** Cancelling, closing, deactivating, archiving, and deleting have different consequences.
- **Respect ownership.** Internal objects are managed via the aggregate root; merely referenced objects are not arbitrarily cascade-deleted.
- **Protect invariants.** Check state, obligations, and relationships before allowing a lifecycle to end.
- **Do not let the ORM dictate business rules.** Cascading and orphan removal must reflect confirmed ownership decisions.
- **Choose hard delete or soft delete intentionally.** Each approach has its own cost, traceability, and query impact.
- **Coordinate across contexts.** Use events, tombstones, and retryable workflows when deletion needs synchronization.
- **Retain necessary history.** Snapshots, audits, and transaction data must be handled per policy.
- **Control permissions and repeated requests.** Verify actor, scope, and idempotency on the server side.
- **Test full impacts.** Verify primary data, relationships, events, caches, indexes, and related systems.

Properly deleting an object in DDD means executing a behavior aligned with its lifecycle and ownership. When the team distinguishes internal entities from referenced objects, lets the aggregate root control changes, explicitly selects terminal states, and coordinates related contexts, the system can remove needed data while protecting consistency and business history.

## 16. Self-check questions

1. Why is a "delete customer" request insufficient to determine what operation the system must perform?
2. Distinguish delete, deactivate, close, cancel, archive, expire, and revoke with examples.
3. Why does cancelling a confirmed order usually not mean physically deleting the order?
4. Distinguish ownership relationships from associations/references in a domain model.
5. Why don't foreign keys or `CascadeType.REMOVE` by themselves prove business ownership?
6. Why should removing an `OrderLine` go through the `Order` aggregate root?
7. When is a value object considered removed and why doesn't it usually need its own repository?
8. Distinguish hard delete and soft delete; what querying and recovery rules does soft delete require?
9. What types of objects does orphan removal fit and what risks can it introduce?
10. When an entity is referenced by multiple bounded contexts, how do tombstones and domain events support coordinated deletion?
11. Distinguish anonymization from pseudonymization and why backups/logs must be considered when handling data erasure requests?
12. Choose an entity in your system, identify its ownership, references, lifecycle-ending behaviors, and appropriate retention policies.
