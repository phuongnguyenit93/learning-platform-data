# Adjusting Boundaries When Parts Continuously Change Together

A software boundary is established to keep related responsibilities and decisions inside the same component while limiting what other components need to know. However, an initial boundary may become mismatched as the domain is better understood or the product evolves. If two parts continuously have to be edited together, the team should investigate whether they are split across an inappropriate boundary.

**Co-change** is the phenomenon where two or more components routinely appear together in the same software change. It is a useful signal for evaluating coupling and cohesion, though not automatic proof that components must be merged. Find the reason causing them to change together, identify the related decisions and invariants, and weigh the costs of keeping versus adjusting the boundary.

## 1. Why Do Parts Continuously Change Together?

In a multi-module system, a business requirement can touch several components. Some cross-module changes are natural: when an API changes its contract, consumers need updates; a new event may require both publisher and subscriber to change. Yet if nearly every change to one part forces edits in another, strong coupling may exist or the boundary may not reflect true responsibilities.

Common causes include:

- **A business rule is split in two:** validity conditions live in one module, while data or the remainder of the decision lives in another.
- **An invariant spans multiple components:** to preserve a valid state, multiple modules must update in a fixed order or within the same transaction.
- **Fragmented data models:** two modules interpret the same concept yet maintain copies or structures that require frequent synchronization.
- **Overly implementation-sensitive contracts:** internal provider changes force consumer edits even though the public capability has not changed.
- **Mismatched abstractions:** an interface or intermediary module fails to hide volatile details, leaving both sides aware of each other's structure.
- **Boundaries split by technology or org structure:** parts of one capability sit in separate places because they belong to different layers, teams, or folders.

For example, shipping fee calculation rules may reside in `ShippingService`, yet `CheckoutService` re-computes part of the fee to display the order total. When the free-shipping policy changes, both modules require edits. The issue is not merely that both parts are related; pricing responsibility has been scattered, forcing two places to understand the same rule.

## 2. Co-Change Is a Signal, Not a Conclusion

Two files appearing in the same commit do not automatically share tight business coupling. A commit may bundle unrelated tasks, upgrade library versions, reformat code, rename identifiers, or apply bulk edits. Conversely, two components may be tightly coupled yet rarely appear in the same commit because changes are handled through configuration, data, or runtime state.

Therefore, distinguish **change correlation** from **genuine dependency**.

| Observation | What it might indicate | What to verify further |
|---|---|---|
| Two modules are frequently edited in the same commits | May share a requirement or rule | Do the changes genuinely share one business reason? |
| Every schema change requires editing multiple consumers | Contract may be unstable or breaking compatibility | Which fields do consumers use, and can compatibility be preserved? |
| Two modules always need to update the same state | An invariant or transaction may be split across the boundary | Who owns the decision and does state require atomicity? |
| An internal change forces another module to edit | Implementation details may be leaking | Does the contract expose internal structure or behavior? |
| Two components change together during library upgrades | May simply be synchronized technical maintenance | Do they frequently change together during business work? |

Do not merge modules purely due to high co-edit counts. For instance, two services may both update when upgrading a logging library, yet that does not turn them into a single business capability. Similarly, a widespread change caused by a feature initiative may reflect healthy coordination across independent capabilities.

## 3. Gathering Evidence of Co-Change

Boundary evaluation should rely on history and how the system operates, not purely on developer intuition.

### Reviewing Version History

Inspect commits, pull requests, or change logs to identify components that frequently appear together. Examine a time window broad enough to represent varied work—bug fixes, new features, and policy updates.

Helpful questions:

- Which pairs of modules commonly change together?
- Do they change for the same requirement or because unrelated work happened to land in the same commit?
- When one module changes alone, does the other frequently break or require a follow-up update?
- Are changes concentrated around specific categories of rules?
- Does co-change appear consistently across releases or only during a single refactoring effort?

A straightforward approach is to tabulate reviewed changes:

| Change | Component A | Component B | Reason for co-change | Initial assessment |
|---|---|---|---|---|
| Add free-shipping rule | Checkout | Shipping | Both compute fees | Possible policy duplication |
| Change response schema | Customer API | Mobile client | Client uses renamed field | Consumer depends on contract |
| Upgrade logging library | Order | Inventory | Synchronized version upgrade | Not evidence of shared capability |
| Change reservation rules | Order | Inventory | Reservation conditions and state split in two | Need to examine invariant ownership |

This table is not meant to compute a mechanical score. It helps the team explain why a pair of components changes together and pick cases for deeper investigation.

### Checking Runtime Dependency Paths

Source code and commit history may miss some relationships. Check further:

- Direct calls, imports, and used interfaces.
- Dependency injection configurations, service locators, and registries.
- Event publishers, subscribers, message brokers, and job schedules.
- Queries reading or writing data owned by another module.
- APIs, schemas, and integration contracts with external systems.
- Traces, logs, or metrics showing real runtime flows when accessible.

Look especially for implicit dependencies: a module relying on execution order, global state, column names, or undocumented data conventions. These dependencies frequently cause changes to ripple even without direct calls.

## 4. Finding the Shared Reason Behind Changes

Once you have a co-change list, group changes by the **underlying business decision or rule**. This step is essential for distinguishing an overly narrow boundary from normal collaboration.

For example, `OrderService` and `InventoryService` repeatedly change together around stock reservation. Ask:

- Where are stock reservation rules decided?
- Which component owns available quantity and reservation state?
- Does Order recompute stock availability itself, or only submit a reservation request?
- When reservation fails, who decides the order status?
- Must both parts update the same data inside one transaction?
- Can Inventory changes be hidden behind a stable contract?

You may uncover one of two scenarios:

**Scenario A: The boundary is right; the contract needs improvement.** Inventory owns all stock reservation rules. Order only needs to know whether `reserve` succeeded or failed. However, the current API returns overly detailed internal structures, forcing Order to change whenever Inventory changes its schema. Improve the contract, adapter, or data mapping instead of merging the modules.

**Scenario B: Responsibility is genuinely split.** Part of the reservation rule sits in Order while the rest sits in Inventory; both mutate the same state and neither can fully protect the invariant. You may need to consolidate responsibility under one clear owner or adjust the boundary so related rules are managed together.

## 5. When Should Boundaries Be Adjusted or Merged?

Merging two parts is worth considering when multiple pieces of evidence show they form a natural business unit or unit of change.

Signals supporting this decision:

- They jointly execute one business capability with a unified goal.
- Critical rules are split across two places and must stay synchronized on every change.
- They jointly protect one invariant or require one shared authoritative decision.
- Most consumers of each part are also consumers of the other.
- The contract between them continuously changes because the two sides cannot separate responsibilities.
- Coordination, testing, and release overhead between them exceeds the benefit of keeping them apart.
- Merging gives data and rules a clearer owner without creating an overly broad module.

For example, `Reservation` and `StockAllocation` modules were initially split along technical lines. Yet every business change touches both: one reserves stock while the other determines allocatable quantity; reservation state and available stock must stay consistent. Without a need for independent deployment or operation, the team can merge them into the Inventory capability, where internal pieces remain cleanly separated into appropriate classes or packages.

Merging boundaries does not automatically mean stuffing every file into one class. The goal is placing decision and data ownership within a coherent component. Inside that component, multiple smaller objects can still maintain clear responsibilities.

## 6. When Should You Keep the Boundary and Reduce Coupling?

Co-change does not always mean merging is warranted. Two components may collaborate frequently while retaining distinct responsibilities.

Keep the boundary when:

- Each side owns a distinct capability or policy.
- Each side has its own data and invariants.
- Co-change occurs only at the communication contract, while internal implementations evolve independently.
- Each capability serves multiple distinct consumers.
- One side needs independent deployment, scaling, security, or operation.
- Contracts can be stabilized using adapters or versioning to limit impact.
- Merging would create an oversized module with multiple reasons to change and unclear responsibilities.

For example, `PaymentService` and `OrderService` change together when adding a refund workflow. That does not automatically require merging them. Payment still owns transactions, reconciliation, and refund state; Order owns the order lifecycle. Both sides may need to extend their contract to exchange refund outcomes and update order status. Coordination is part of the business workflow, while each side retains its own decisions.

A good contract lets consumers depend on needed outcomes rather than how the provider fulfills them. For instance, Order needs to know whether a refund request is accepted, rejected, or pending; it does not need to know how Payment connects to banks, handles retries, or reconciles settlements.

## 7. Evaluating Boundaries by Change Cost vs. Coordination Cost

Deciding whether to merge or maintain a boundary requires examining both sides. Excessive splitting increases communication, data translation, orchestration, and synchronization. Overly broad merging increases reasons to change, lets unrelated parts affect each other, and reduces substitutability.

| Criterion | Boundary may be too small | Boundary may be too broad |
|---|---|---|
| Change | One rule forces edits across multiple modules | Independent changes touch the same module |
| Data | Multiple places must synchronize one state | One module owns unrelated data |
| Contract | Internal contracts change constantly | API is overly large, bundling unrelated capabilities |
| Testing | Requires many integration tests to check one rule | Testing one part requires booting the whole module |
| Deployment | Multiple parts must release in sequence | A small part cannot release or scale independently |
| Responsibility | Unclear who owns the final decision | One module has too many owners and reasons to change |

There is no fixed co-change threshold for deciding. A single breaking change to a critical contract can matter even if it occurs once; a pair of files changing together dozens of times may still be business-independent if caused by synchronized technical updates. Weigh frequency, dependency depth, risk, and real cost together.

## 8. Example: Adjusting Boundaries Between Stock Reservation and Allocation

Suppose a system initially has two modules:

- `ReservationService` manages per-order reservation requests.
- `StockAllocationService` computes allocatable stock quantities.

In the current design, Reservation reads available quantities from StockAllocation and updates reservation state itself. StockAllocation then receives a message from Reservation to deduct reserved stock. Whenever reservation rules change, both modules require edits and the team must manage intermediate states.

~~~text
OrderService
    |
    v
ReservationService ----> StockAllocationService
       |                         |
       +---- update state -------+
~~~

Investigation reveals both modules jointly protect one invariant: total reserved quantity must not exceed allocatable quantity. Splitting decisions and state updates forces tight coordination while leaving neither side able to protect the invariant independently.

One adjustment is placing reservation and allocation ownership inside the same Inventory capability:

~~~ts
type ReservationRequest = {
  orderId: string;
  productId: string;
  quantity: number;
};

type ReservationResult =
  | { accepted: true; reservationId: string }
  | { accepted: false; reason: "insufficient-stock" };

interface Inventory {
  reserve(request: ReservationRequest): Promise<ReservationResult>;
  release(reservationId: string): Promise<void>;
  commit(reservationId: string): Promise<void>;
}
~~~

Inventory owns checking quantities, recording reservations, and maintaining the invariant. `OrderService` simply requests the operation and consumes the outcome:

~~~ts
const result = await inventory.reserve({
  orderId: order.id,
  productId: item.productId,
  quantity: item.quantity
});

if (!result.accepted) {
  order.reject("insufficient-stock");
  return;
}

order.attachReservation(result.reservationId);
~~~

The contract exposes the needed business actions. Inventory can alter its table schema or availability calculation without changing `OrderService`, as long as guarantees on outcomes and errors hold.

This example illustrates a case where consolidating responsibility should be considered. If stock allocation is also used independently by other capabilities or needs independent deployment, two modules may remain—provided one single owner is assigned for the invariant and a clear coordination protocol is designed. The final decision depends on business and operational needs.

## 9. Process for Safely Adjusting Boundaries

When evidence shows a boundary may be mismatched, proceed incrementally to avoid turning a coupling issue into a risky architectural overhaul.

1. **Isolate the symptom:** pick several representative changes and list components that routinely require simultaneous edits.
2. **Classify reasons:** distinguish business changes, contract changes, infrastructure changes, version upgrades, and bug fixes.
3. **Trace the decision:** identify which rule, data, and invariant are split across the boundary.
4. **Identify the desired owner:** choose the component with the right capability, context, and authority to hold the decision.
5. **Compare options:** keep the boundary and stabilize contracts, shift responsibilities, merge logical modules, or split an overly broad part.
6. **Design the new or updated contract:** specify capabilities, inputs, outputs, errors, and semantics consumers need.
7. **Transition under control:** move logic and data step by step; avoid leaving two places writing to the same state for extended periods.
8. **Test boundaries:** verify invariants at the owner, consumer behavior, contract compatibility, and integration flows.
9. **Monitor post-change:** observe whether subsequent changes still force multiple components to edit together for one rule.

For live systems, consider data and API compatibility, release sequencing, rollback capability, and handling in-flight requests. In distributed systems, transferring data ownership may require migrations, dual-reads, or a controlled transition phase; avoid allowing two components concurrent write access long-term, as that blurs responsibility.

## 10. Testing and Measuring After Adjustment

After modifying boundaries, verify both business correctness and coupling reduction.

**Unit tests** confirm the rule-owning component protects invariants and handles edge cases. For example, Inventory rejects reservations exceeding allocatable stock.

**Contract tests** confirm the provider upholds guarantees to consumers. If interfaces or responses changed, verify schemas, results, errors, and semantics.

**Integration tests** confirm data and communication flows operate in realistic environments, especially when transactions, events, or storage mechanisms changed.

**Regression tests** confirm existing business workflows still operate, covering errors, timeouts, retries, and duplicate handling.

Evaluate outcomes using these indicators:

- Have changes forcing multiple modules to edit together for one rule decreased?
- Is there one clear owner for data and invariants?
- Can consumers keep running when providers change internal implementations?
- Have coordination steps and lockstep releases decreased?
- Did merging create an overly large module or overly broad contract?
- Can the team test each capability using substitutable dependencies?

Do not optimize a single metric such as modified file count or module count. The goal is reducing change cost and propagation risk while keeping responsibilities understandable, contracts clear, and operations manageable.

## 11. Mistakes When Adjusting Boundaries

| Mistake | Consequence | How to avoid |
|---|---|---|
| Merging everything that commonly appears in commits | Creates large modules with many reasons to change | Classify causes and verify shared rules |
| Splitting modules purely for independent deployment | Increases communication and orchestration while logic stays tightly coupled | Evaluate logical boundaries before deployment boundaries |
| Leaving two places co-owning one invariant | Easily causes inconsistent state | Pick one authoritative owner and publish contracts |
| Editing APIs without shifting logic ownership | Consumers still need internal details and make decisions themselves | Move rules into the rightful owning component |
| Merging too many capabilities | New module is hard to understand and evolve independently | Keep cohesion, separate policies with different reasons to change |
| Failing to check external consumers | Changes can break unobserved integrations | Document unknown scope and preserve compatibility |
| Evaluating immediately after one release | Insufficient data to know whether co-change dropped | Monitor across multiple representative changes |

## 12. Boundary Evaluation Checklist

Before deciding to merge, split, or keep two components as-is, answer:

- [ ] Do co-occurring changes share the same business reason?
- [ ] Is any rule or invariant split across the two components?
- [ ] Who owns the data and authoritative decision?
- [ ] Could co-change stem from technical updates, generated files, or commits bundling unrelated tasks?
- [ ] Can the current boundary be preserved by stabilizing contracts or using adapters?
- [ ] If merged, will the new module still have one goal and a cohesive set of responsibilities?
- [ ] If split, can both sides collaborate through a sufficiently stable contract?
- [ ] Is there a clear transition plan for consumers, data, deployment, and testing?
- [ ] Are there post-change criteria to confirm the decision worked?

## Conclusion

When parts continuously change together, it is a signal to re-examine boundaries, causes of coupling, and decision ownership. Co-change may reflect a split capability, an invariant spread across places, or a contract leaking implementation details; it can also simply reflect normal collaboration or concurrent technical maintenance. Analyze reasons to change, owned data and rules, coordination cost, and operational needs before merging or splitting. Properly adjusting boundaries keeps related decisions with their rightful owners, lets consumers collaborate via stable contracts, and clearly bounds the impact of change.
