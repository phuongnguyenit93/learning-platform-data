# Narrowing Interfaces and Moving Responsibilities Back to Their Owners

When one class must know another class's internal data structure, field update order, and invariants to get its job done, the two classes share a suspicious degree of coupling. A small change in the class holding the data can force many other places to change along with it. This sign is commonly known as **Inappropriate Intimacy** (*excessive dependence on internal details*).

The solution is not simply adding more getters or making every field **private**. If a service still pulls out multiple values via getters, decides the updates itself, and calls setters in the right sequence, **responsibility and invariant knowledge still sit in the wrong place**. Two directions worth considering are **narrowing the interface a consumer needs to know** and **moving behavior back to the component that truly owns that data or rule**.

This lesson belongs to the **Dependence on Internal Details** chapter of the **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** module. The goal is to learn to identify the code smell, verify with context, tests, and change evidence, and then select an appropriate refactoring rather than editing mechanically. We will connect with **Long Method, Large Class, Duplicate Code, Feature Envy, and Shotgun Surgery**, while distinguishing valid collaborations from excessive intimacy between classes.

## 1. What is Inappropriate Intimacy?

Two components can collaborate through a clear contract. Collaboration becomes problematic when **one component has to understand and control how the other component is organized internally**.

A sketch example:

~~~ts
function reserveCampaignQuota(
  quota: CampaignQuota,
  count: number
): void {
  const remaining =
    quota.getLimit() - quota.getAllocated();

  if (count > remaining) {
    throw new Error("QUOTA_EXCEEDED");
  }

  quota.setAllocated(quota.getAllocated() + count);
}
~~~

This function does not merely ask quota to perform an **allocation** action. It knows quota stores **limit**, **allocated**, the **remaining** formula, and under what condition to call **setAllocated**. If one day quota switches to multiple allocation buckets or adds a hold-back rule, callers may have to change because they copied knowledge belonging to quota.

A more semantically rich interface might be:

~~~ts
quota.allocate(count);
~~~

The method name expresses **business intent**, while validation and updates sit where the invariant is owned. However, moving the behavior is only right if **CampaignQuota** truly owns the allocation policy. If the quota limit depends on an external approval service, responsibilities must be split instead of stuffing I/O and all rules into the entity.

### 1.1. Common signs

- One class reads or mutates multiple fields of another class, especially fields tied by invariants.
- Callers must know to **call setter A before setter B** to maintain valid state.
- Multiple places repeat the same calculation based on an object's getters.
- Chained methods like **service.getCustomer().getAccount().getSettings().getFlag()** expose deep structures of other components to consumers.
- Two classes call back and forth, import each other, or rely on **internal/protected** methods not meant for consumers.
- Changing how data is stored forces updates across many modules even when business behavior is unchanged.
- A class exposes many getters/setters yet offers no domain-language operations.
- A method continually reads data belonging to another object—which may simultaneously be **Feature Envy**.

These are **signals for forming hypotheses**, not an automatic verdict to apply **Move Method** immediately.

## 2. Distinguishing Internal Details from Intentional Public Contracts

Not every deep access is wrong. A report needs to read data to render; a serializer must understand a schema; an adapter must know a partner's request format; an ORM may require specific mapping mechanisms.

| Situation | Suspicious sign | When it can be a reasonable contract |
| --- | --- | --- |
| Service reads many getters then calls many setters on entity | Service is controlling invariants belonging to the entity | An application service orchestrating multiple aggregates and transactions when genuinely needed |
| Controller reads through multiple object layers to decide access | May bypass domain rules or authorization boundaries | A read model/DTO designed specifically for display that cannot write back |
| Adapter knows provider JSON details | Protocol details leaking into domain | The adapter itself is *supposed* to know external schemas and guard versions |
| An object exposes a mutable collection | Callers can alter state outside controlled paths | It is genuinely a builder or shared structure with a published API |
| Two classes call each other | Cyclic coupling or unpredictable lifecycles | Well-designed bidirectional collaboration, such as a contracted callback protocol |
| Consumer uses an API with many methods | Interface may be overly broad; tests must mock unneeded methods | Consumer truly needs all methods for a single cohesive responsibility |

**The goal is not to erase every dependency**, but to keep dependencies at the **right abstraction level** and **right ownership boundaries**.

### 2.1. Access depth is not an absolute rule

~~~ts
const city = order.shippingAddress.city;
~~~

If **shippingAddress** is an immutable DTO for reading, this access can be completely clear. Conversely:

~~~ts
order.payment.internalLedger.pendingEntries.push(entry);
~~~

is far more suspicious because callers can mutate an internal collection and break ledger invariants. The **Law of Demeter** is a guideline to limit knowledge of collaborator structures, not a mandate to replace every dot chain with wrappers.

## 3. "Who Owns It?" Matters More Than "Who Is Writing the Code?"

Moving responsibility to its owner means finding **where sufficient information and decision authority live** to protect the behavior.

### 3.1. Owner of data and invariants

Suppose quota has the invariant:

~~~text
limit      = total units allowed to be allocated
allocated  = units already allocated
remaining  = limit - allocated

0 <= allocated <= limit
~~~

The object holding **limit** and **allocated** is typically the right place to implement **allocate(count)**, because it can check preconditions and update the related fields as one unified action.

A service calling **getLimit()**, **getAllocated()**, and **setAllocated()** must remember the formula and update order itself. The more callers do so, the more likely policy changes cause **Duplicate Code** and **Shotgun Surgery**.

### 3.2. Owner of peripheral rules

Suppose quota allocation also requires calling a payment service or verifying a contract:

~~~text
Application Service
       |
       +----> External approval / policy
       |
       +----> CampaignQuota.allocate(count)
~~~

Approval rules from an external service **do not automatically belong in CampaignQuota**. The application service can coordinate I/O, transactions, or authorization; the entity merely executes the authorized internal transition. If atomicity across systems is required, the problem also involves transactions, idempotency, and compensation—it cannot be solved by **Move Method** alone.

### 3.3. Owner of communication formats

JSON key names, partner error codes, and request signing typically belong in an **adapter**. Putting them inside an entity because the entity "owns the order" couples the domain to protocol versions. Proper **Move Method** must reduce coupling, not shift coupling elsewhere.

## 4. Method for Verifying Excessive Dependence

Before picking a technique, map an **interaction diagram** between the consumer and the component it uses:

~~~text
                  QuotaAllocationService
                    /       |       \
                   v        v        v
             getLimit   getAllocated  setAllocated
                    \       |       /
                     v      v      v
                      CampaignQuota

        Service knows the formula, ordering, and invariants.

After moving responsibility:

                  QuotaAllocationService
                           |
                           v
                    allocate(count)
                           |
                           v
                      CampaignQuota
                 (protects its own invariants)
~~~

To verify, write down:

| Question | Evidence to collect | Conclusion you can draw |
| --- | --- | --- |
| **What changes when requirements change?** | Commit history, issues, bug fixes | If quota rule changes always edit the service, responsibility may be misplaced |
| **Who reads/writes the same field?** | Find References, setters, mutation sites | Multiple write paths make invariants hard to protect |
| **What does the caller know about storage?** | Getter chains, indexes, internal enums, flags | May be depending on structure rather than behavior |
| **Which functionality belongs to the data domain?** | Business specs, method names, and owners | Basis for moving methods/fields |
| **Are there callers outside the repository?** | SDKs, plugins, reflection, config, versions | May need to preserve facades or legacy APIs |
| **Are there I/O, side effects, or concurrency?** | Call graph, transactions, audit, events | Moving code can shift execution timing or effective scope |
| **Does the edit reduce required knowledge?** | Number of methods consumers must call and mock | Narrow interfaces help if they genuinely shrink dependencies |

A table counting getters or dot-chain length is only a **signal**. If a report legitimately needs 20 columns from a public DTO, it does not become bad design merely for reading many fields.

## 5. Running Example: Service Reaching Deeply into CampaignQuota

We use TypeScript and a simple campaign quota to illustrate. **CampaignQuota** stores the limit and allocated count; **QuotaAllocationService** is the public facade for callers. The refactoring goal is for **CampaignQuota** to own the allocation action while the facade preserves its published API.

### 5.1. Existing contract to preserve

The following conditions are the **example's hypothetical specification**, not a universal quota policy for every system:

1. **new CampaignQuota(limit, allocated = 0)** takes two safe integers. **limit** must be non-negative; **allocated** must lie in **[0, limit]**.
2. Invalid limit throws **RangeError("INVALID_LIMIT")**; invalid allocated value throws **RangeError("INVALID_ALLOCATED")**.
3. The two getters **getLimit()** and **getAllocated()** return current numbers with no side effects.
4. **setAllocated(next)** is a legacy public API: validates **next** and sets a valid allocated amount. Removing or altering the setter's contract is not allowed in this step.
5. **QuotaAllocationService.allocate(quota, count)** accepts **count** as a **positive** safe integer, otherwise throws **RangeError("INVALID_COUNT")**.
6. If **count > limit - allocated**, the method throws **Error("QUOTA_EXCEEDED")** before updating. If sufficient, adds **count** to **allocated** and returns the new total.
7. When throwing an error, quota state remains unchanged. The API is synchronous, with no I/O, no callbacks, and no event or audit emission.
8. Quota is not shared across concurrent updating tasks; this section describes a **sequential, in-memory** update, making no promises about database or multi-process atomicity.
9. Consumers may be using the constructor, getters, setter, and **QuotaAllocationService.allocate**; we must keep their names, parameter types, return values, and exceptions.

In real work, conditions must come from contracts, tests, and business owners. Never silently change quantity rules, errors, or APIs just because a refactoring looks tidy.

### 5.2. Before: service knows fields and how to preserve invariants

~~~ts
// campaign-quota.ts — before version
export class CampaignQuota {
  private readonly limit: number;
  private allocated: number;

  constructor(limit: number, allocated = 0) {
    if (!Number.isSafeInteger(limit) || limit < 0) {
      throw new RangeError("INVALID_LIMIT");
    }
    if (
      !Number.isSafeInteger(allocated) ||
      allocated < 0 ||
      allocated > limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.limit = limit;
    this.allocated = allocated;
  }

  getLimit(): number {
    return this.limit;
  }

  getAllocated(): number {
    return this.allocated;
  }

  setAllocated(next: number): void {
    if (
      !Number.isSafeInteger(next) ||
      next < 0 ||
      next > this.limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.allocated = next;
  }
}

// quota-allocation-service.ts
import { CampaignQuota } from "./campaign-quota";

export class QuotaAllocationService {
  allocate(quota: CampaignQuota, count: number): number {
    if (!Number.isSafeInteger(count) || count <= 0) {
      throw new RangeError("INVALID_COUNT");
    }

    const remaining = quota.getLimit() - quota.getAllocated();
    if (count > remaining) {
      throw new Error("QUOTA_EXCEEDED");
    }

    const next = quota.getAllocated() + count;
    quota.setAllocated(next);
    return next;
  }
}
~~~

**CampaignQuota** already guards the valid range of the setter. However, **QuotaAllocationService** still knows the **remaining** formula, the check-then-update order, and how to coordinate getters/setters. The service owns most of the **allocate** behavior even though it does not own **allocated**.

This is **Inappropriate Intimacy** worth addressing because the service must understand too many quota details, and someone else could copy the allocation formula into a batch job or controller.

If the service is responsible for orchestrating approvals, recording events, or managing transactions, we can keep the service. What should move is **the invariant update belonging to quota**, not every responsibility of the service.

### 5.3. After: moving behavior to the owner

The version below is a **complete drop-in replacement**, preserving all legacy APIs of **CampaignQuota** and **QuotaAllocationService**, while adding the business method **allocate(count)**:

~~~ts
// campaign-quota.ts — after version
export class CampaignQuota {
  private readonly limit: number;
  private allocated: number;

  constructor(limit: number, allocated = 0) {
    if (!Number.isSafeInteger(limit) || limit < 0) {
      throw new RangeError("INVALID_LIMIT");
    }
    if (
      !Number.isSafeInteger(allocated) ||
      allocated < 0 ||
      allocated > limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.limit = limit;
    this.allocated = allocated;
  }

  getLimit(): number {
    return this.limit;
  }

  getAllocated(): number {
    return this.allocated;
  }

  // Keep legacy setter because public consumers still exist.
  // Removal must be handled through separate migration/versioning.
  setAllocated(next: number): void {
    if (
      !Number.isSafeInteger(next) ||
      next < 0 ||
      next > this.limit
    ) {
      throw new RangeError("INVALID_ALLOCATED");
    }
    this.allocated = next;
  }

  allocate(count: number): number {
    if (!Number.isSafeInteger(count) || count <= 0) {
      throw new RangeError("INVALID_COUNT");
    }

    const remaining = this.limit - this.allocated;
    if (count > remaining) {
      throw new Error("QUOTA_EXCEEDED");
    }

    const next = this.allocated + count;
    this.setAllocated(next);
    return next;
  }
}

// quota-allocation-service.ts
import { CampaignQuota } from "./campaign-quota";

export class QuotaAllocationService {
  allocate(quota: CampaignQuota, count: number): number {
    return quota.allocate(count);
  }
}
~~~

**Internal change:** the service only sends the message **"allocate count"**. Quota owns the formula, error conditions, and state update. If quota later gains internal rules, edits happen in the same place that owns the data rather than every caller coordinating multiple getters/setters.

**Preserved contract:** constructor, getters, legacy setter, **QuotaAllocationService.allocate** signature, return values, error types, and update timing. **setAllocated(next)** retains the exact same validation; with the example's data, the service adds no I/O or side effects.

**Important limitation:** the old public setter still lets consumers overwrite state proactively. After this step, **the service's coupling has decreased**, yet **CampaignQuota's overall interface has not truly narrowed at the public API level**. Do not claim all write paths are fully encapsulated while the old setter still exists. Narrowing the public API is a subsequent compatibility-managed step, outside this contract-preserving refactoring.

### 5.4. Why not delete the setter in the same step?

An external consumer may currently call:

~~~ts
const quota = new CampaignQuota(100, 20);
quota.setAllocated(25);
console.log(quota.getAllocated()); // 25
~~~

Deleting **setAllocated** outright or making it internal-only can break compilation or cause runtime failures for this caller. Changing the setter from "assign absolute value" to "increment" while keeping the name is even more dangerously wrong.

**Phased transition strategy:**

1. Migrate sites performing allocation actions to **quota.allocate(count)**.
2. Monitor or audit remaining calls to **setAllocated**; confirm whether they are import/migration operations or legacy code.
3. If needed, add other meaningful methods like **resetFromSnapshot** for restore flows with an explicit contract.
4. Mark the old setter **deprecated** per project policy; preserve behavior across still-supported versions.
5. Delete or narrow it only when consumer scope and versioning policies allow. That is an **intentional API change**, not unconditional code cleanup.

Sometimes a public setter is kept indefinitely due to serialization requirements or a committed SDK. In those cases, you can restrict **how new code depends on it** without immediately shrinking the entire public surface.

## 6. Before-and-After Contract Testing

The Vitest suite below checks public behavior and can run against **both interchangeable versions**. It does not assume the new **CampaignQuota.allocate** method exists in the before version; it tests through **QuotaAllocationService** and the legacy APIs.

~~~ts
import { describe, expect, it } from "vitest";
import { CampaignQuota } from "./campaign-quota";
import { QuotaAllocationService } from "./quota-allocation-service";

describe("quota allocation public contract", () => {
  it("allocates successfully and returns the new amount", () => {
    const quota = new CampaignQuota(10);
    const service = new QuotaAllocationService();

    expect(service.allocate(quota, 3)).toBe(3);
    expect(service.allocate(quota, 4)).toBe(7);
    expect(quota.getLimit()).toBe(10);
    expect(quota.getAllocated()).toBe(7);
  });

  it("allows using the exact remaining quota", () => {
    const quota = new CampaignQuota(5, 2);
    const service = new QuotaAllocationService();

    expect(service.allocate(quota, 3)).toBe(5);
    expect(quota.getAllocated()).toBe(5);

    expect(() => service.allocate(quota, 1))
      .toThrow(new Error("QUOTA_EXCEEDED"));
    expect(quota.getAllocated()).toBe(5);
  });

  it("preserves state when count is invalid", () => {
    const quota = new CampaignQuota(8, 3);
    const service = new QuotaAllocationService();

    for (const count of [0, -1, 1.5, Number.NaN]) {
      expect(() => service.allocate(quota, count))
        .toThrow(new RangeError("INVALID_COUNT"));
      expect(quota.getAllocated()).toBe(3);
    }
  });

  it("does not update quota if request exceeds remaining", () => {
    const quota = new CampaignQuota(7, 6);
    const service = new QuotaAllocationService();

    expect(() => service.allocate(quota, 2))
      .toThrow("QUOTA_EXCEEDED");
    expect(quota.getAllocated()).toBe(6);
    expect(quota.getLimit()).toBe(7);
  });

  it("preserves constructor validation", () => {
    expect(() => new CampaignQuota(-1))
      .toThrow(new RangeError("INVALID_LIMIT"));
    expect(() => new CampaignQuota(5, 6))
      .toThrow(new RangeError("INVALID_ALLOCATED"));
    expect(() => new CampaignQuota(2.5))
      .toThrow(new RangeError("INVALID_LIMIT"));
  });

  it("keeps the public setter for legacy callers", () => {
    const quota = new CampaignQuota(10, 2);

    quota.setAllocated(8);
    expect(quota.getAllocated()).toBe(8);
    expect(() => quota.setAllocated(11))
      .toThrow(new RangeError("INVALID_ALLOCATED"));
    expect(quota.getAllocated()).toBe(8);
  });

  it("does not mix state between two separate quotas", () => {
    const first = new CampaignQuota(4);
    const second = new CampaignQuota(9);
    const service = new QuotaAllocationService();

    expect(service.allocate(first, 4)).toBe(4);
    expect(service.allocate(second, 2)).toBe(2);
    expect(first.getAllocated()).toBe(4);
    expect(second.getAllocated()).toBe(2);
  });
});
~~~

**What do these tests protect?** Not just final outputs, but also post-error state, the **count == remaining** boundary, validation, and the legacy setter contract. If the refactored version alters validation order or addition logic, several cases are likely to catch the discrepancy.

**What these tests do not prove:** they do not check reflection or external SDK consumers; they do not simulate concurrent update flows; they do not guarantee database transactions. For production systems, add appropriate integration tests and consumer evidence. These code blocks are academic examples; this lesson does not claim they were executed against a real project.

## 7. Narrowing the Interface a Consumer Sees

**Interface Segregation** encourages consumers to depend only on the capabilities they actually need. A class may provide many behaviors to different consumers, yet each consumer does not need to know every method.

### 7.1. Depending on an overly broad interface

~~~ts
interface CustomerDirectory {
  findById(id: string): Readonly<{
    id: string;
    email: string;
    creditLimitVnd: number;
  }> | null;

  updateCreditLimit(id: string, amountVnd: number): void;
  listAllCustomerIds(): string[];
}

class ReceiptAddressService {
  constructor(private readonly directory: CustomerDirectory) {}

  emailOf(customerId: string): string | null {
    return this.directory.findById(customerId)?.email ?? null;
  }
}
~~~

**ReceiptAddressService** only needs **findById**, yet its constructor demands an object that also implements **updateCreditLimit** and **listAllCustomerIds**. That does not cause a bug by itself, but it forces test fakes to stub unrelated capabilities and increases type-level coupling.

### 7.2. Narrowing the consumer's requirement

Using the exact types declared above:

~~~ts
type CustomerLookup = Pick<CustomerDirectory, "findById">;

class ReceiptAddressService {
  constructor(private readonly directory: CustomerLookup) {}

  emailOf(customerId: string): string | null {
    return this.directory.findById(customerId)?.email ?? null;
  }
}
~~~

The class accepts a smaller requirement while **behavior stays unchanged**. Consumers that previously passed a full **CustomerDirectory** still satisfy the narrow interface under TypeScript's **structural typing**. Test fakes only need **findById**. In languages with nominal typing, ABIs, or dynamic proxies, changing interface types can be an incompatible change; do not generalize TypeScript's case into a universal rule.

**Limitation:** **findById** still returns a record with multiple fields. If only the email address is needed and callers are numerous, you might consider a clearer query like **emailOf(customerId)** on an adapter/repository. Still, creating new queries must be justified by benefit; you do not need a class/adapter per property just to minimize field counts.

### 7.3. A narrow interface does not have to be a new `interface`

In TypeScript, a small structural type can be used:

~~~ts
type EmailLookup = {
  findById(id: string): { email: string } | null;
};
~~~

When the contract requires only one behavior, a clear type name can suffice. Do not build an **AbstractDirectoryProviderFactory** hierarchy just to shrink three methods down to one: that could be **Premature Generalization**. The aim is reducing knowledge and responsibility, not increasing abstractions to satisfy a formal checklist.

## 8. Avoid "Getter/Setter-ifying" Every Invariant

A knee-jerk response to public fields is adding getters and setters:

~~~ts
class Account {
  private balanceVnd = 0;

  getBalanceVnd(): number {
    return this.balanceVnd;
  }

  setBalanceVnd(next: number): void {
    this.balanceVnd = next;
  }
}
~~~

This is **syntactic encapsulation**, not necessarily encapsulating intent. If every consumer retains permission to set **balanceVnd** to any value, they remain responsible for upholding the account's invariants.

A business interface might need:

~~~ts
account.deposit(amountVnd);
account.withdraw(amountVnd);
~~~

Yet this is only a **modeling suggestion**, not two methods that can blindly replace setters in every system. Real balances may belong to an immutable ledger or reconciliation system; moving all transaction logic into the entity while dropping transactions, audits, or idempotency can make the design less correct.

What to inspect is **who has authority to change state**, **where invariants are checked**, and **whether any update path bypasses the guards**.

### 8.1. Encapsulate Collection

~~~ts
class Cart {
  readonly items: Array<{ sku: string; quantity: number }> = [];
}

const cart = new Cart();
cart.items.push({ sku: "A", quantity: -10 });
~~~

**readonly items** only forbids reassigning the property reference at the TypeScript level; the array remains mutable. If quantity must be positive, callers can immediately break cart invariants.

You can shift to an owner-controlled API:

~~~ts
class Cart {
  private readonly items: Array<{ sku: string; quantity: number }> = [];

  addItem(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new RangeError("INVALID_QUANTITY");
    }
    this.items.push({ sku, quantity });
  }

  listItems(): ReadonlyArray<Readonly<{ sku: string; quantity: number }>> {
    return this.items.map(item => ({ ...item }));
  }
}
~~~

Here **listItems** returns a fresh snapshot at both the array and flat-element levels; no internal mutable array is handed to callers to edit. If elements have nested data, shallow copying is insufficient. And if **items** is a published public API, making it private **can break compatibility**; a separate migration plan is needed instead of disguising it as a contract-preserving refactoring.

## 9. Choosing Move Method, Hide Delegate, or Extracting a Class?

There is no single right refactoring for every form of excessive intimacy.

| Verified symptom | Technique to consider | What to protect |
| --- | --- | --- |
| Method mostly uses another object's data and invariants | **Move Method** to the rule's owner | Public API, semantics, side effects, dependencies |
| Consumer knows a deep collaboration chain **A → B → C** | **Hide Delegate** or semantic query at boundary | Do not turn the root object into a "God Facade" holding every call |
| Callers directly mutate an owner's fields or collections | **Encapsulate Field/Collection** and intentional update behaviors | Compatibility of callers currently writing directly |
| Interface forces consumer to know too many methods | **Extract Interface**, **Pick**, or narrow consumer-side type | Legacy callers and DI configuration |
| Two classes exchange many fields to complete one operation | **Move Method**, review invariant grouping, sometimes **Extract Class** | Do not split an invariant requiring atomic updates |
| Two modules have a cyclic dependency | Invert dependency direction, port/adapter contracts | Initialization, lifecycle, and error paths |
| Rule requires I/O outside the aggregate | Keep application service orchestrating, move pure logic to owner | Transactions, authorization, audit, idempotency |

### 9.1. Move Method does not mean "move any method that reads many fields"

A **ReportBuilder** reading 20 fields from an order DTO to generate a report may be doing its exact right job. Moving all reporting logic into **Order** just because it reads many fields would force Order to know PDF formatting, display locales, and reporting libraries.

Conversely, a method executing **reserveUnits** by reading/writing **stock.onHand** and **stock.reserved** while checking warehouse invariants has strong reasons to move onto **Stock**. Look at **reasons to change** and **who has authority to guard rules**, not just getter counts.

### 9.2. Hide Delegate should sit at a meaningful boundary

If a caller repeatedly accesses:

~~~ts
order.customer.account.billingAddress.postalCode
~~~

a query like **order.billingPostalCode()** can reduce coupling to nested structures **when that query is a reasonable contract of Order**. Yet if you keep adding forwarding methods for every field of Customer, Order risks turning into a giant delegating facade. Extracting a **BillingDetails** read model suited to the consumer may be better than continually expanding Order's API.

### 9.3. Do not introduce a new dependency cycle

~~~text
Before:  CheckoutService --> Order

Risk with mechanical Move Method:
         CheckoutService --> Order
                ^            |
                +------------+
         Order calls back into service to fetch policy
~~~

If Order needs an external tax policy, consider having the service pass the **policy result** to a domain method, or use an appropriate abstraction/domain service. What to avoid is two classes holding tight knowledge of each other's implementations and requiring unclear initialization orderings.

## 10. Choosing the Owner by Reason to Change

A helpful technique is writing a **list of reasons code has to change**:

| Type of change | Typical owner | What not to do |
| --- | --- | --- |
| Rule that quota cannot exceed limit | **CampaignQuota** or quota-owning aggregate | Put the formula in every controller/job |
| Adding a new payment gateway | Payment adapter/application orchestration | Make Order aware of every payment protocol |
| Changing carrier JSON format | Carrier communication adapter | Scatter wire-format field names across entities |
| Changing UI labels and colors | Presentation/read model | Move CSS/UI logic into the domain |
| Changing inventory increment/decrement rules | Inventory aggregate, proper transaction boundary | Let callers write two fields independently |
| Changing partner retry schedule | Application/infrastructure service | Put network retries inside pure entities |
| Changing how "over limit" is calculated | Owner of quota policy or aggregate per spec | Duplicate thresholds in services and batch jobs |

If two changes belong to **two independent reasons**, forcing them into the same method can create a **Large Class** or widen dependencies. Good refactoring **moves knowledge to its rightful home**, not merely moving lines of code.

## 11. Verifying Behavior Preservation When Narrowing Interfaces

### 11.1. Contracts to inspect

- **Public surface:** method names, visibility, constructors, parameters, return types, events, callbacks, and extension points.
- **Values and invariants:** thresholds, rounding rules, calculation order, input domains, and state after each operation.
- **Errors:** exception types, messages, validation timing, and state on failure.
- **Side effects:** DB call counts, audit logs, event emissions, cache invalidation, and execution ordering.
- **Object identity:** returning a snapshot instead of a live reference can be a contract change if callers rely on identity.
- **Concurrency:** moving check and update into one synchronous method does not make multi-process execution atomic.
- **Runtime coupling:** reflection, serialization, ORMs, plugins, or frameworks may use properties missed by static analysis.
- **Versioning:** are public setters or delegates still supported in versions with active consumers?

### 11.2. Separating kinds of changes

**Pure refactoring:** move quota checks into **CampaignQuota.allocate** while preserving the facade and legacy getters/setters with identical behavior.

**API change:** remove **setAllocated**, force callers onto domain methods, or alter public data type structures. This may be good for design, yet requires migration or a new version.

**Bug fix:** replace a non-atomic check-then-set with a transaction or compare-and-swap, or enforce a previously unguarded invariant. That changes behavior under contention and needs dedicated tests.

**Business change:** switch from global quota to per-tenant quota, change thresholds, or alter allocation policies. Never hide this inside a "Move Method" PR.

In reviews, separating change types lets reviewers tell which tests prove **unchanged behavior** and which confirm **new behavior**.

## 12. When Should Logic Not Move into an Entity?

### Case A — Depending on external data

A payment approval decision may require status from an external service. Injecting an HTTP client into **Order** solely to reduce getters can couple the domain to infrastructure. Have the application service fetch the external outcome and pass the decision or needed data into a meaningful domain behavior.

### Case B — Data solely for reading or presentation

A reporting page needs an aggregated table across multiple aggregates. A read model/DTO designed to allow reading many fields can be a good contract. Do not wrap every property in individual calls through domain entities if that only adds middle layers.

### Case C — Rules spanning multiple owners

A workflow needs to update Order, Inventory, and Payment across multiple transactions. No single object necessarily "owns the whole" workflow. Orchestrate at the appropriate layer and let each aggregate protect its own invariants.

### Case D — Cost of creating a facade outweighs benefits

A class holding 50 methods of **getA().getB().getC()** without adding semantics usually just masks structure behind extra delegation. If a legitimate consumer needs a dataset for reporting, a snapshot DTO can be clearer.

**Pragmatic rule:** move **behavior that genuinely belongs to the owner**, not everything *that happens to use the owner's data*.

## 13. Evidence and Metrics to Guide Decisions

| Evidence / Metric | Useful for assessing | Limitations |
| --- | --- | --- |
| Getters/setters a consumer must call | How much the consumer knows internal structure | A read-focused DTO can reasonably have many fields |
| Places manually checking the same invariant | Risk of duplicated rules | Must verify it is genuinely the same policy |
| Co-edits between entity and service | **Change coupling** from detail dependency | Two changes in one commit may not share the same cause |
| Public setters or state-write sites | Breadth of mutation authority | A committed public API is not automatically a smell |
| Unrelated mocked methods in consumer tests | Interface may be too wide | An integration test may validly require many dependencies |
| Cyclic dependencies and init workarounds | Coupling risk and hard-to-control lifecycles | Intentional protocols/callbacks can be well-designed |
| Bugs when fields or policies change | Direct evidence of excessive detail coupling | Needs real data, not gut feeling |
| Cost to change an equivalent requirement | Post-refactor maintainability | Must compare equivalent complexity |

No single metric suffices for a conclusion. For instance, **cutting method count from 8 down to 2** is good if dependencies become clearer, yet bad if the remaining two methods return a mutable **GlobalContext** letting callers edit anything.

## 14. Safe Refactoring Process

1. **Describe the concrete symptom.** E.g. "service must read two fields then call a setter to preserve quota invariant"; avoid vague comments like "two classes are too intimate."
2. **Diagram the relationship.** Which methods does the consumer call, which state does it read/write, are there callbacks, reflection, I/O, or cyclic dependencies?
3. **Identify the source of truth.** Specifications, invariant owners, API contracts, and change history must be used to separate responsibilities.
4. **Form a falsifiable hypothesis.** "Quota should own allocate"; falsifying evidence could be that allocation policy is actually decided externally or callers may select among multiple allocation modes.
5. **Write baseline tests.** Values, boundaries, errors, post-error state, and legacy setters/consumers. With I/O, add contract/integration tests for side effects.
6. **Move one small behavior.** Put the owner's check and update into a clearly named method; keep the public facade if needed.
7. **Narrow the consumer's dependency.** Where the contract permits, use a narrow interface or semantic query. Avoid creating a God Facade, GodContext, or useless factory layers.
8. **Audit all call sites.** Find other places still coordinating getters/setters manually; do not alter independent rules automatically.
9. **Check compatibility.** External callers, versions, ORM/serializers, reflection, plugins, error-type tests, and data consistency.
10. **Separate API migration from refactoring.** Only delete old getters/setters after verifying support conditions.
11. **Evaluate the outcome.** How many details must consumers still know? Do invariants have fewer write paths? Do policy changes touch fewer places?

Decision tree:

~~~text
Consumer depends deeply on another object
                  |
                  v
       Is it a valid read contract?
            /           \
          Yes        Unclear / No
           |               |
   Keep read model,    Verify owner
   check coupling          |
                      +----+-------+
                      |            |
                Logic belongs  Logic belongs to
                to state owner external I/O/policy
                      |            |
                 Move Method   Keep orchestration
                      |        in service, reduce
                      |        exposed details
                      +----+-------+
                           |
                           v
                 Keep legacy API if needed
                           |
                           v
                  Contract tests + review
~~~

## 15. Common Mistakes

**Merely replacing public fields with getters/setters.** Consumers still have to know formulas, ordering, and how to preserve invariants. Consider clearly named domain behaviors.

**Deleting all getters or setters in the same PR.** Public APIs, SDKs, plugins, or serializers may depend on them. Establish a compatibility plan before narrowing the public surface.

**Using Move Method solely because a method reads many fields.** A report formatter reading many DTO fields does not mean the domain entity should know how to export PDFs.

**Creating a God Facade.** Moving every getter chain into an intermediary class that still exposes all underlying structures allows changes to continue cascading.

**Neglecting invariants and errors.** Moving logic to the entity while flipping **>** to **>=**, altering validation order, or leaving a new setter unguarded breaks the contract.

**Pulling I/O into the domain to "stay close to data".** Entities can get tied to HTTP, databases, or vendor SDKs mismatched to their responsibilities.

**Swapping a wide dependency for another wide Context Object.** Consumers still know more details than necessary; that changes form without reducing coupling.

**Assuming one method call is atomic in every system.** An in-memory field-updating method may work for a single sequential instance, while multiple processes need transactions/locking or version checks.

**Equating Feature Envy with Inappropriate Intimacy.** Feature Envy typically highlights one method caring heavily about another object's data; Inappropriate Intimacy can include bidirectional dependencies, internal access, and broader state manipulation.

**Deleting based on IDE "0 references".** Callers from reflection, configuration, external packages, or legacy consumers may not appear inside the repository.

## 16. Practice Scenarios

### Scenario A — Computing reward points using multiple getters

**RewardsService** reads **account.getBalance()**, **getReserved()**, and **getLevel()**, then calls **setReserved()** when redeeming points. Valid rules require reserved points not to exceed balance.

**Question:** Which part should move to Account or an appropriate owner? Which part can stay in the service?

**Hint:** Rules updating point invariants should live near state. If reward tiers depend on promotional campaigns from another service, the service can coordinate fetching the policy and then invoke domain behavior. Test boundaries, errors, ordering, and legacy public APIs.

### Scenario B — Controller traversing multiple layers

A controller uses **order.customer.account.preferences.locale** to choose display language. **preferences** is a read-only DTO with no state updates.

**Question:** Must **order.getLocale()** be added?

**Hint:** No. Check whether it is an intentional read model or the controller depends on a volatile internal entity. An appropriate query/DTO may suffice; creating wrappers for every field does not automatically improve design.

### Scenario C — Public setter used by a plugin

The team wants to delete **setAllocated** after moving logic to **CampaignQuota.allocate**. A legacy plugin still uses the setter to restore snapshots.

**Question:** Why should it not be deleted immediately, and what should be done?

**Hint:** The plugin is a consumer of a published API. Keep the compatible setter, design a dedicated restore API with its own contract, and plan versioning/deprecation. Remove the setter only after addressing support scope; use contract tests at the plugin boundary.

### Scenario D — Move Method causing a cyclic dependency

A **ShippingService** decides delivery eligibility through an external policy. A developer moves the entire method into **Order**, then has Order call back into **ShippingService** via a singleton to fetch the policy.

**Question:** Did this move reduce coupling?

**Hint:** Likely not; it introduced a dependency cycle and made Order aware of infrastructure. Consider having the service obtain the policy result and pass needed data to a semantic domain behavior. Do not stuff all orchestration into the entity.

### Scenario E — Two classes mutate each other's state

**Cart** and **PromotionEngine** both read/write each other's discount lists, each calling setters on the other to "stay in sync".

**Question:** What evidence should be gathered and what approach might fit?

**Hint:** Map discount ownership, check invariants and source of truth, history of missed-update bugs, callbacks, and transactions. Place discount-application decisions on the appropriate owner and use explicit events/results instead of two mutable copies manually synced. Do not fix solely by adding more delegates.

### Scenario F — Tests must construct a huge repository

A component only needs to look up customer email, yet its constructor asks for **CustomerDirectory** with 12 read/write methods that test fakes must stub.

**Question:** Does narrowing the interface help? Does the whole repository need rewriting?

**Hint:** Use a consumer-side interface containing only **findById**, or an **emailById** query if a matching contract already exists. In TypeScript, **Pick** or a small type reduces fake boilerplate without changing runtime. Avoid complex abstractions beyond need.

## 17. Checklist Before Narrowing an Interface or Applying Move Method

1. **Signal:** Does the consumer need state structure, invariant formulas, or only to read a valid DTO?
2. **Owner:** Who genuinely has authority to change the data and rules? Aggregate, domain service, adapter, or application service?
3. **Source of truth:** Do specs, owners, tests, and change history confirm ownership?
4. **Call paths:** Which getters/setters, callbacks, plugins, reflection, ORMs, and configs rely on that detail?
5. **Contract:** Are APIs, exceptions, validation order, return values, and identity preserved?
6. **Invariants:** Do all state write paths enforce the exact same rules?
7. **Side effects:** Are I/O, audits, events, transactions, retries, or locks preserved in the coordination layer?
8. **Smallest option:** Does Move Method, Encapsulate Collection, Hide Delegate, Extract Interface, or keeping as is fit best?
9. **Narrow interface:** How many methods must the updated consumer know? Did an overly broad Context/Facade emerge?
10. **Compatibility:** Do public setters, constructors, schemas, or extension points need adapters/deprecation before removal?
11. **Testing:** Are boundary, error, post-error state, and integration/contract tests in place where needed?
12. **Outcome:** Will future rule changes touch fewer places and depend on fewer details?

## Key Takeaways

- **Inappropriate Intimacy arises when one component must understand or control another's internals too deeply**, increasing coupling and cascading-edit risk.
- **Narrowing a consumer's interface** clarifies the capabilities actually needed; avoid demanding a huge API just to call one method.
- **Moving behavior to where data and invariants live** reduces getter/setter orchestration, yet does not mean pulling every peripheral policy and I/O into entities.
- **Refactoring must preserve public contracts:** you can move logic to the owner while keeping legacy facades/setters during compatibility phases; deleting public APIs is a separate change requiring migration.
- **Choose solutions using context, tests, and change evidence**, not solely dot counts, getter counts, or line counts.
