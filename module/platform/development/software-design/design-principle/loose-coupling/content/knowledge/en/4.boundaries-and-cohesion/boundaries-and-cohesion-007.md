# Choosing Granularity Based on Actual Scope of Change

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Boundaries and Cohesion** chapter. The module teaches how to design loosely coupled components to limit cascading impact when changing implementations while maintaining clear collaboration contracts. Learners identify tight coupling and use encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson focuses on choosing module granularity based on parts that genuinely change together.

## 1. Why Should Granularity Reflect the Scope of Change?

A system can be partitioned into classes, packages, modules, processes, or services. The critical question is not just how many components exist, but when a change request arrives, which parts must be understood, edited, tested, and released together.

If two parts frequently change for the same business rule, placing them across two independent boundaries can force a small change through multiple modules, contracts, and deployments. Conversely, if two parts change for different reasons yet are lumped into the same module, a local change can force the team to read, test, or release unrelated parts.

**Appropriate granularity** keeps decisions that frequently change together within a scope with clear responsibility, while placing decisions that change independently behind stable contracts. This split reduces the number of boundaries crossed for a change, limits unintended side effects, and makes each module's responsibility easy to understand.

There is no single ideal module size for every system. A module can consist of a few classes or multiple packages; a business capability can live in a monolith module or a separate service. Size should emerge from evidence of change, data ownership, business rules, and deployment needs.

## 2. Cohesion by Scope of Change

Cohesion describes how closely elements inside a component serve a meaningful purpose. From a change perspective, elements have good cohesion when they are typically adjusted for the same cause or the same rule.

For example, an order pricing module might contain:

- Rules for applying promo codes.
- Customer-tier discount calculation.
- Tax calculation rules on discounted prices.
- Internal data types supporting computation.
- Tests for those pricing rules.

If these rules change together when sales policies change and must maintain a total-amount invariant, placing them close together supports consistent updates. Other components only need to use the published pricing contract.

A useful signal is **elements sharing the same reason to change**. This aligns closely with the Common Closure Principle (CCP): group classes into the same component when they tend to change together for the same kind of reason. The goal is to contain the impact of one type of change within a single boundary.

However, appearing together in one pull request does not prove two parts belong in the same module. They may be edited together due to a rename pass, a formatting sweep, or a temporary organizational choice. Look for the business cause and invariants requiring them to change together.

## 3. Distinguishing Co-Change from Independent Change

Consider a commerce system with pricing, shipping, and notification parts.

Suppose discount policies and tax calculations are typically adjusted together when the business updates sales policies. Meanwhile, order confirmation email templates change with marketing campaigns, and carrier selection algorithms change with logistics contracts.

A sensible split might be:

| Responsibility group | Common reasons to change | Cohesion level to consider |
| --- | --- | --- |
| Pricing | Discount, tax, and total policies | Group rules jointly maintaining price invariants into a pricing module |
| Shipping | Service zones, rate tables, and delivery providers | Separate shipping module behind quoting/delivery contracts |
| Notification | Email/SMS content and delivery channels | Separate content policy from order placement flow |
| Order | Status, lifecycle, and confirmation/cancellation rules | Own order state and orchestrate order placement |

If email templates sit inside the pricing module solely because emails are sent after pricing, two responsibilities can become locked together. Updating email content will touch the pricing module even though pricing calculations did not change. If every tax function is extracted into a separate remote service, a sales policy update may require coordinating multiple contracts and distributed transactions. Both extremes can raise the cost of change.

Distinguish between:

- **Changing together for one rule:** strong signal to place close together or establish one clear owning contract.
- **Changing simultaneously due to release process:** not necessarily the same responsibility; may simply be an organizational choice.
- **Changing independently on separate cadences:** signal to separate responsibilities or clarify contracts.
- **Sharing only data while having different rules:** examine data ownership and separate models per side, avoiding a shared module that becomes a dependency hub for every change.

## 4. Gathering Evidence from Change History

Do not choose boundaries solely from intuition or org charts. Inspect development history to recognize which parts frequently change together and which change independently.

### 4.1. Reviewing Commit and Pull Request History

Find recent commits or pull requests associated with a group of business requirements. Note files, packages, and modules commonly modified together. If every pricing policy change requires modifying multiple files across different modules, boundaries may be cutting across a cohesive set of rules.

You can use Git commands to inspect history:

```bash
# View files commonly appearing in a commit
git show --stat <commit>

# View change history of a file
git log --oneline --follow -- path/to/file

# List files modified in recent commits
git log --name-only --format='--- %h' -n 40
```

These commands provide signals only. Filter out commits for formatting, code generation, dependency bumps, or mass renames because they can skew co-change data.

### 4.2. Categorizing by Cause

For each change, record the business requirement or reason, not just the file list. For example:

| Requirement | Modified components | Reason for change |
| --- | --- | --- |
| Change tax calculation | Pricing rule, order total test, invoice mapping | Jointly reflect total amount rules |
| Change email colors and copy | Email template, notification renderer | Change notification experience |
| Switch shipping carrier | Shipping adapter, credential config | Update provider integration |
| Add refund status | Order state, payment workflow, audit event | Jointly change refund lifecycle and invariants |

When multiple parts change for the same reason across several releases, that provides stronger evidence than a single concurrent edit.

### 4.3. Combining Quantitative Data with Domain Understanding

You can build a co-change matrix: rows and columns represent files or modules; each cell records how often two parts changed together across a selected set of commits. Clusters with high co-change may suggest an ill-fitting boundary.

Do not treat co-change counts as automatic conclusions. Two modules may change together because they violate a shared contract, or because a team edits them in the same pull request for review convenience. Confirm with people who understand the domain that the changes genuinely share the same cause.

Beyond Git history, you can also use:

- Business capability maps and workflow diagrams.
- Data on change request frequency and request types.
- Lists of consumers for APIs, events, and schemas.
- Release schedules, rollback frequencies, and regression bugs.
- Feedback from operations teams on changes that routinely require coordination.
- Data ownership and invariants that must be maintained atomically.

## 5. Determining the Right Level of Granularity

Scope of change can be handled at multiple levels. Choose the smallest level sufficient to protect a responsibility, without adding boundaries that force routine changes into unnecessary coordination.

### 5.1. Class and Function Level

Choose class or function level when the changing part is a local implementation detail with one clear responsibility that needs no independent contract. For example, swapping an internal sorting algorithm may require editing only one class and its tests.

If one class continuously changes for unrelated reasons—such as formatting emails, calculating discounts, and persisting data—its responsibility may be too broad. Separating those responsibilities keeps changes to one policy from affecting the rest.

### 5.2. Module or Package Level

This is often the right level for grouping rules, data types, and tests that change together for one business capability. A module should expose a small API, own its data and invariants, and hide internal structure.

For example, the `pricing` module owns `PriceCalculator`, discount rules, tax rules, and pricing data types. The `orders` module calls a contract such as `PricingService.quote()` and consumes the defined outcome. The `orders` module does not need to know how many classes or algorithms exist inside `pricing`.

### 5.3. Independent Process or Service Level

Splitting into separate services should only be considered when there is a meaningful need for independence: independent releases, independent load scaling, dedicated data ownership, fault isolation requirements, or clear organizational and operational boundaries. Just because two parts can be packaged as two processes does not mean they should be split immediately.

When a business change routinely updates two services within the same transaction or release, the service boundary may be cutting across an invariant that needs joint protection. Consolidating them into a module inside the same process can cut coordination overhead. Conversely, if two capabilities have independent change cadences, load profiles, and data ownership, an explicit service boundary can make sense.

| Granularity level | When appropriate | Costs to weigh |
| --- | --- | --- |
| Function/class | An internal detail, a small responsibility | Managing dependencies and class APIs |
| Module/package | A group of rules changing together, needing encapsulation | Import boundaries, internal APIs, and ownership |
| Process/service | Need independent release, scaling, data, or operational isolation | Network, timeouts, retries, observability, deployment, and distributed consistency |

## 6. Using Scope of Change to Evaluate Cohesion and Coupling

Cohesion and coupling are two sides to evaluate together. A high-cohesion module focuses on one purpose or a group of rules with closely related reasons to change. Low coupling allows other modules to use that capability through contracts without knowing internal details.

A practical evaluation asks:

1. If this rule changes, which parts *must* change to preserve correctness?
2. Which parts only change because they know too much about each other's internals?
3. Which parts can change independently without violating business invariants?
4. Which contracts must remain stable so the remaining parts do not need updates?

If two parts must change together to maintain an invariant, consider placing them in the same module or letting one module own the rule and expose atomic operations. If two parts only need to exchange a stable outcome, they can live in different modules and communicate via abstractions.

For instance, confirming an order and reserving stock may need coordination in a business workflow. You do not necessarily have to put all inventory and orders into one module, yet you must clearly define who owns reservation state, who decides confirmation, and how failures are handled. Clear command/event contracts limit knowledge between modules while expressing the workflow accurately.

## 7. Recognizing Signs of Misaligned Granularity

### 7.1. A Small Change Touches Too Many Modules

If changing a simple business rule consistently requires editing multiple modules, check whether the rule is scattered or internal data is unnecessarily shared. For example, tax policies duplicated across checkout, invoicing, and reporting can cause each location to interpret rules differently.

A solution can be creating a module that owns the rule, exposing a meaningful shared contract, and having other parties consume the result. Do not immediately spin up a new network service; first establish boundaries in source code and business ownership.

### 7.2. One Module Changes for Too Many Reasons

If a module is frequently modified for unrelated requests—such as email templates, shipping rules, and refund policies—the module may be bundling multiple responsibilities. Split by groups of reasons to change and define APIs between them.

### 7.3. Internal Contracts Change Constantly

If every implementation change forces consumers to edit along with it, the contract may expose internal details. Signs include consumers directly querying database tables, using ORM types, relying on internal enums, or interpreting library-specific error codes. Encapsulation and adapters can produce more stable boundaries.

### 7.4. Many Intermediary Layers Without Impact Reduction

Splitting many packages or interfaces while parts still change simultaneously does not improve maintainability. A boundary is only helpful when it represents a responsibility and a contract that can be maintained independently. If two modules always release together, change together for the same rule, and lack independent operational needs, consider revisiting the split.

## 8. Example: Designing a Pricing Module

Suppose an `OrderManager` class initially handles order status, calculates discounts and taxes, and sends emails:

```ts
class OrderManager {
  async complete(order: Order): Promise<void> {
    const discount = this.calculateDiscount(order);
    const tax = this.calculateTax(order.subtotal - discount);
    order.total = order.subtotal - discount + tax;
    order.status = "completed";
    await this.repository.save(order);
    await this.emailClient.sendReceipt(order);
  }

  private calculateDiscount(order: Order): number {
    // Discount rule
    return 0;
  }

  private calculateTax(amount: number): number {
    // Tax rule
    return amount * 0.1;
  }
}
```

This class changes when discount policy changes, when tax changes, when the order status workflow changes, and when email templates change. Different reasons to change have been bundled into one place.

We can split modules by responsibility and scope of change:

```ts
type PriceQuote = {
  subtotal: Money;
  discount: Money;
  tax: Money;
  total: Money;
};

interface PricingPort {
  quote(order: OrderDraft): Promise<PriceQuote>;
}

interface ReceiptNotifier {
  sendReceipt(receipt: OrderReceipt): Promise<void>;
}

class OrderApplicationService {
  constructor(
    private readonly pricing: PricingPort,
    private readonly orders: OrderRepository,
    private readonly notifier: ReceiptNotifier,
  ) {}

  async complete(order: OrderDraft): Promise<void> {
    const quote = await this.pricing.quote(order);
    const completed = Order.complete(order, quote);
    await this.orders.save(completed);
    await this.notifier.sendReceipt(OrderReceipt.from(completed));
  }
}
```

The pricing module owns discount and tax calculation rules. The order module owns the order lifecycle and status. The notification module owns delivering receipt content to a channel. `OrderApplicationService` orchestrates the use case through meaningful contracts.

This example does not assert that the three modules must be three microservices. They can be three packages within the same application. If pricing policy and order status require the same transaction, design boundaries and data flow to preserve consistency; splitting modules must not break that invariant.

## 9. Process for Choosing or Adjusting Boundaries

You can use this process when designing a new module or reviewing one that has become hard to maintain:

1. **List real change types:** pull examples from recent requirements, bugs, and pull requests. Record the business cause of each change.
2. **Group parts that frequently change for the same reason:** examine rules, data, tests, and side effects that must change together to keep business logic accurate.
3. **Find parts changing independently:** identify areas with different owners, release schedules, rules, or load profiles.
4. **Map current boundaries:** determine which module owns which data and invariants; who calls whom; which data types and implementation details cross boundaries.
5. **Propose granularity level:** choose class, module/package, or service based on change and operational needs. State clear benefits and costs of each new boundary.
6. **Define contracts:** publish operations, data, errors, completion conditions, and required compatibility rules. Keep internal details inside the module.
7. **Test representative change flows:** simulate a policy change, an integration change, and an internal change. Count how many modules must be edited, tested, and deployed.
8. **Execute incrementally and observe:** refactor in small slices, maintain behavioral tests, track co-change, and adjust boundaries when new evidence emerges.

A boundary is a design hypothesis that can be re-evaluated. As the product, team size, or operational requirements evolve, the real scope of change may evolve along with them.

## 10. Pitfalls to Avoid When Partitioning

**Splitting by line count or class count:** small size does not automatically create cohesion. A tiny module that merely forwards calls can add concepts and extra code navigation.

**Splitting by org chart:** giving each team its own folder does not guarantee sensible domain boundaries. If a change consistently requires two teams to coordinate because they co-own one rule, revisit ownership and contracts.

**Splitting mechanically by domain nouns:** not every noun needs its own module or service. Look for actual rules, lifecycles, and reasons to change.

**Dumping everything shared into `common/shared`:** a shared module can become a dependency bottleneck for the whole system. A minor change there can force many modules to update. Place in shared only abstractions that are genuinely stable and semantically clear.

**Splitting services solely to reduce code dependencies:** remote services add network dependencies, timeouts, retries, monitoring, and distributed consistency. If two parts must still change and release together, an internal module may be a better fit.

**Optimizing for short-term history:** a major refactoring effort or special project can produce temporary co-change patterns. Use multiple forms of evidence and confirm causes before altering boundaries.

## 11. Self-Assessment Criteria

An appropriate granularity level usually satisfies these questions:

- Do elements inside the module serve a single capability or a group of rules changing for the same reason?
- Does the module clearly own its data, state, and invariants?
- Can independently changing parts be edited without having to understand or test the entirety of other modules?
- Is the public contract small and stable enough to hide internal details?
- How many modules must be edited, how many boundaries tested, and how many components deployed for a representative change?
- If split into a service, are independent needs for deployment, load, data, or fault isolation strong enough to offset operational overhead?
- Is the split grounded in historical evidence and business rules rather than personal preference or org charts?
- Can boundaries be adjusted incrementally if actual change patterns differ from initial predictions?

## 12. Conclusion

Choosing granularity based on the actual scope of change means keeping parts that routinely change for the same reason inside an accountable boundary, while separating parts with independent reasons to change behind clear contracts. Commit history, business requirements, dependency graphs, data ownership, and deployment needs serve as evidence for determining boundaries.

Good design is not measured by the count of modules or services. It is demonstrated when changing a rule can be performed in the exact place that owns that rule, with reasonable testing and coordination scope, while other components continue collaborating through stable contracts.
