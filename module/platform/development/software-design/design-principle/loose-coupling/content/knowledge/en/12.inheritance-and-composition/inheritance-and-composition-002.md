# Identifying a Fragile Base Class When Implementation Changes

## Lesson Objectives

Inheritance allows a subclass to reuse state and behavior from a base class. This mechanism can be useful when the subclass is genuinely a substitutable variant of the parent class. However, inheritance also creates a deep dependency boundary: subclasses often must understand assumptions, processing order, state, and extension points inside the base class.

A **fragile base class** is a parent class where seemingly internal changes can break subclass behavior, forcing subclasses to be modified or causing them to malfunction without any direct changes in the subclass code.

In Loose Coupling design, it is necessary to recognize when inheritance exposes implementation details and causes cascading effects. After this lesson, you can:

- Identify implicit assumptions that subclasses depend on from the base class.
- Analyze risks when subclasses inherit mutable state, invariants, and processing rules.
- Detect `protected` extension points, overridden methods, and call orders prone to breakage.
- Distinguish fragile base class issues from Liskov Substitution Principle (LSP) violations.
- Evaluate when to keep inheritance and when to switch to composition.
- Plan changes and tests to reduce impact on subclasses.

## 1. Why Can a Base Class Become Fragile?

In inheritance, a subclass recognizes and uses inherited members, can override methods, and often relies on how the parent class organizes state. This creates a tight relationship between both sides:

- The base class provides behavior, state, and extension points.
- Subclasses rely on the public contract, and sometimes on `protected` details or internal processing order.
- Changes in the base class can alter the behavior observed by subclasses.

Simple example:

```typescript
class BaseReport {
  protected rows: string[] = [];

  addRow(row: string): void {
    this.rows.push(row);
  }

  render(): string {
    return this.rows.join("\n");
  }
}

class CsvReport extends BaseReport {
  render(): string {
    return this.rows.map(escapeCsvRow).join("\r\n");
  }
}
```

`CsvReport` relies on `rows` existing, having type `string[]`, and holding raw data in the format `escapeCsvRow` expects. If the base class changes `rows` to a normalized collection, stores data in pages, or only provides a stateful iterator, the subclass may no longer work properly.

The issue is that `rows` was treated as an implementation detail of the base class yet became part of the de facto contract with the subclass. This is a form of dependency easily overlooked when inspecting only the public API.

## 2. Common Forms of Implicit Dependencies

### 2.1. Subclasses Depending on Inherited State

A subclass can read or modify a parent class field, especially when the field is declared `protected`:

```typescript
class BaseCart {
  protected items: CartItem[] = [];
  protected subtotal = 0;

  add(item: CartItem): void {
    this.items.push(item);
    this.subtotal += item.price * item.quantity;
  }
}

class PromotionalCart extends BaseCart {
  applyPromotion(rate: number): number {
    return this.subtotal * (1 - rate);
  }
}
```

`PromotionalCart` relies on the assumption that `subtotal` is always updated in sync with `items`. If the base class changes its calculation approach, defers updates, or loads items from another source without updating `subtotal`, the promotion rule breaks.

The risk increases when subclasses are allowed to write fields directly. A subclass might modify `items` without updating `subtotal`, or update `subtotal` without changing `items`. At that point, the invariant that the base class is responsible for protecting has been broken.

### 2.2. Subclasses Depending on Method Call Order

A base class may call hooks that subclasses override:

```typescript
abstract class ImportJob {
  async run(): Promise<void> {
    const source = await this.loadSource();
    const parsed = this.parse(source);
    await this.save(parsed);
  }

  protected abstract loadSource(): Promise<string>;
  protected abstract parse(source: string): ParsedData;

  protected async save(data: ParsedData): Promise<void> {
    // Persist data.
  }
}
```

Subclasses must know that `loadSource()` runs before `parse()` and `save()`, and that each step's result is passed to the next. If the base class changes the order, calls `save()` before a validation step, or invokes a hook multiple times, subclasses can be affected even though method signatures have not changed.

Processing order has become part of the inheritance contract. If this contract is not published and tested, internal changes easily break subclasses.

### 2.3. Subclasses Depending on `protected` Members

`protected` is often used to provide extension points for subclasses. Once a subclass uses that member, however, it is no longer an internal detail that can be freely changed.

For example, a subclass might:

- read a `protected` field for calculations;
- write to a field to mutate parent state;
- call a helper assuming specific timing or input data;
- override a method that the base class invokes inside its algorithm.

Changing the name, type, visibility, semantics, or call order of a `protected` member can break every subclass depending on it. Therefore, the number and scope of `protected` members should be treated as the size of the extension contract.

### 2.4. Base Class Constructor Calling Overridable Methods

This is an error-prone situation, especially in languages with virtual dispatch during constructors:

```typescript
class BasePanel {
  constructor() {
    this.configure();
  }

  protected configure(): void {
    // Default configuration.
  }
}

class SearchPanel extends BasePanel {
  private query = "";

  protected configure(): void {
    console.log(this.query.toLowerCase());
  }
}
```

In JavaScript/TypeScript, when `BasePanel`'s constructor runs, `SearchPanel`'s overridden method can be invoked before subclass field initializers complete. `this.query` is not yet initialized as the subclass expects, leading to an error.

A safe rule is to avoid calling overridable methods from a base class constructor. Use an appropriate private/final method for internal initialization, or make configuration an explicit operation after the full object is created.

### 2.5. Subclasses Depending on Algorithmic Details

A base class can provide a Template Method: a method orchestrating the overall algorithm and calling hooks for subclass customization. This pattern is useful when extension points are stable, but fragile if subclasses must rely on unpublished internal steps.

For instance, a subclass overrides `normalize()` because the parent calls it before saving. Later, the parent moves normalization into an adapter or caches normalized results, and the hook is no longer called as before. The signature still exists, but the semantics have changed.

## 3. Example: A Base Class Becoming Fragile When State Storage Changes

Suppose a base class manages a task list:

```typescript
class TaskQueue {
  protected tasks: Task[] = [];

  enqueue(task: Task): void {
    this.tasks.push(task);
  }

  next(): Task | undefined {
    return this.tasks.shift();
  }

  get size(): number {
    return this.tasks.length;
  }
}

class AuditedTaskQueue extends TaskQueue {
  protected audit: string[] = [];

  enqueue(task: Task): void {
    this.audit.push(`queued:${task.id}`);
    super.enqueue(task);
  }

  next(): Task | undefined {
    const task = super.next();
    if (task) this.audit.push(`started:${task.id}`);
    return task;
  }
}
```

`AuditedTaskQueue` depends on these assumptions:

- `enqueue()` appends exactly one task to the end of the list;
- `next()` retrieves and removes the first element;
- calling `super.enqueue()` and `super.next()` performs synchronous mutation;
- `tasks` is an accessible and mutable collection;
- there are no hidden retries, batching, or persistence inside those methods.

Suppose the development team updates `TaskQueue` to store tasks in paginated storage:

```typescript
class TaskQueue {
  private readonly store: TaskStore;

  async enqueue(task: Task): Promise<void> {
    await this.store.append(task);
  }

  async next(): Promise<Task | undefined> {
    return this.store.claimNext();
  }
}
```

The new base class switched methods to asynchronous and encapsulated the collection. The old `AuditedTaskQueue` is no longer valid: it accesses `tasks`, calls `super` synchronously, and records audit entries before knowing whether persistence succeeded.

An implementation change in the parent class forces subclasses to change. This is a clear sign of a fragile base class.

### 3.1. Dependency Diagram

```mermaid
flowchart TD
    B[TaskQueue base class]
    S[AuditedTaskQueue subclass]
    B -->|exposes state and methods| S
    S -->|reads/writes protected tasks| B
    S -->|overrides enqueue / next| B
```

The subclass depends on the state and semantics of the base class. When those details change, the inheritance boundary propagates the change to the subclass.

## 4. Signs for Identifying a Fragile Base Class

When reviewing an inheritance hierarchy, check for the following signs:

| Sign | Question to Ask | Risk |
|---|---|---|
| Many `protected` fields | Do subclasses read/write parent state directly? | Invariants can be broken from outside the base class. |
| Many overridden methods | Do subclasses depend on call order or how `super` is called? | Parent algorithm changes can render hooks meaningless. |
| Constructor calls overridden hooks | Does subclass code run before subclass initialization finishes? | Accessing uninitialized state. |
| Parent methods have hidden side effects | Do subclasses assume a method does only one thing? | Adding logging, caching, retries, or persistence can alter behavior. |
| Subclasses access many internal helpers | Are these helpers treated as stable API? | Internal refactoring breaks subclasses. |
| Subclasses call `super` in a specific order | Does omitting or moving `super` break an invariant? | Parent behavior is incomplete or duplicated. |
| Parent constructor has many technical parameters | Must subclasses forward unrelated config, clients, or resources? | Initialization changes ripple across the entire hierarchy. |
| Subclass tests inspect parent details | Do tests depend on helper call counts or hook order? | Internal refactoring causes many test failures despite unchanged public behavior. |

A single sign alone is not enough to conclude a design is flawed. Consider contract stability, the number of subclasses, control over the hierarchy, and testability of variants.

## 5. Types of Changes Likely to Affect Subclasses

### 5.1. Changing State or Invariants

For example, a parent class previously ensured `balance` was never negative. A subclass overriding `withdraw()` and editing fields directly might inadvertently bypass checks. When the parent adds `reservedBalance` state, the subclass is unaware of the new field and keeps calculating balance under the old rule.

Check:

- which fields form an invariant together;
- who has permission to modify those fields;
- whether subclasses can create state the parent does not accept;
- whether adding a new field changes the meaning of inherited methods.

### 5.2. Changing Processing Order

A parent class might reorder validate, normalize, persist, or notify steps. A subclass overriding a hook based on the old order may run on invalid data or send notifications before an operation succeeds.

### 5.3. Changing Return Types or Sync/Async Behavior

Switching a method from returning a direct result to a `Promise`, stream, or iterator typically impacts override signatures and how subclasses coordinate. Even if the language allows conversion, semantics around errors, completion timing, and cancellation may have changed.

### 5.4. Changing Constructors and Dependencies

If a parent class adds a mandatory dependency, every subclass calling `super(...)` may need changes. If the parent constructor creates resources itself, subclasses may struggle to swap or release resources with the right lifecycle.

### 5.5. Changing Hook Semantics

Keeping the same method name and signature does not mean the contract remains compatible. For example, `beforeSave()` previously only normalized data, and later also writes audit records and emits events. A subclass might call the hook multiple times or override it without performing the new side effects.

## 6. Fragile Base Class vs. Liskov Substitution Principle

The two concepts are related but not identical.

- **Fragile Base Class:** changes in the base class can break subclasses because they depend on internal details or assumptions of the parent class.
- **Liskov Substitution Principle (LSP):** an instance of a subclass must be usable wherever the parent class is expected without breaking the behavioral guarantees of the contract.

An inheritance hierarchy can be fragile even when current subclasses satisfy the parent class's public behavior. Conversely, a subclass can violate LSP by altering preconditions, postconditions, or invariants even if the base class rarely changes.

For example: a parent class allows `save()` for all valid states, whereas a subclass only allows saving when an internal flag is enabled without expressing that condition in the contract. Consumers substituting the subclass for the parent can encounter unexpected errors.

When evaluating inheritance, check both:

1. **Resilience to change:** do subclasses depend on the parent class's implementation details?
2. **Substitutability:** do subclasses uphold the behavior and guarantees of the parent class's contract?

## 7. Process for Analyzing an Inheritance Hierarchy

### Step 1: Identify the Base Class and All Subclasses

List direct and indirect inheriting classes. Do not stop at immediate subclasses, because a grandchild class can override or access members from multiple levels above.

### Step 2: Map Inherited State

Record public/protected fields, mutable state, collections, and related invariants. Mark which subclasses read or write each field.

### Step 3: Map Override Points

Find all overridden methods and `super` call sites. For each hook, note:

- who calls the hook and under what conditions;
- call order relative to other steps;
- input data and state observable by the hook;
- side effects the subclass is permitted to perform;
- whether it can be called multiple times or asynchronously.

### Step 4: Identify Implicit Assumptions

Read subclass code and document what it assumes about the parent class: collection types, default values, processing order, synchronicity, pre/post-method state, and how `super` works.

### Step 5: Simulate an Implementation Change

Pick a realistic change, such as moving from in-memory storage to a database, adding caching, switching sync to async processing, or adding an invariant. Predict which subclasses would need edits and why.

### Step 6: Evaluate Contracts and Tests

Check whether subclass assumptions are documented in the API/docs and protected by tests. If only internal parent tests exist without behavioral tests for each subclass, risks can be missed.

### Step 7: Choose Between Keeping Inheritance and Switching to Composition

If subclasses are genuinely stable subtypes and extension points are controlled, inheritance can stay. If they only inherit to reuse code or must know many parent details, consider extracting behaviors into collaborators and injecting them into the classes that need them.

## 8. Improvement Example: From State Inheritance to Composition

In the `TaskQueue` example, the subclass only needs to record audit entries when tasks are added or claimed. It does not inherently need to inherit the entire queue state.

### 8.1. Using a Collaborator for Auditing

```typescript
interface TaskStore {
  append(task: Task): Promise<void>;
  claimNext(): Promise<Task | undefined>;
  count(): Promise<number>;
}

interface TaskAudit {
  record(event: TaskQueueEvent): Promise<void>;
}

class TaskQueue {
  constructor(
    private readonly store: TaskStore,
    private readonly audit: TaskAudit,
  ) {}

  async enqueue(task: Task): Promise<void> {
    await this.store.append(task);
    await this.audit.record({ type: "queued", taskId: task.id });
  }

  async next(): Promise<Task | undefined> {
    const task = await this.store.claimNext();
    if (task) {
      await this.audit.record({ type: "started", taskId: task.id });
    }
    return task;
  }

  size(): Promise<number> {
    return this.store.count();
  }
}
```

Now `TaskQueue` collaborates with `TaskStore` and `TaskAudit` through contracts. You can swap storage or audit adapters without creating subclasses that access queue state.

If you want to disable auditing, inject `NoOpTaskAudit`. If you want to store audit logs in a database or emit events, simply provide another adapter implementing `TaskAudit`.

### 8.2. Composition Diagram

```mermaid
flowchart TB
    Q[TaskQueue] --> S[TaskStore port]
    Q --> A[TaskAudit port]
    M[DatabaseTaskStore] --> S
    L[LogTaskAudit] --> A
```

Queueing, storage, and auditing each have separate responsibilities. Changing storage does not force the audit class or orchestration class to understand each other's internal structure.

### 8.3. When Is Composition Better?

Composition is usually appropriate when:

- subclasses only want to reuse part of the parent class's behavior;
- subclasses must access many `protected` fields;
- changes in the parent class frequently drag multiple subclasses along;
- variants need to combine multiple independent policies;
- behavior must change based on configuration or runtime environment;
- subclasses do not genuinely have a stable "is-a" relationship.

Composition also has a cost: designing collaborators, passing dependencies, and coordinating communication. Do not split every method into a separate object if it does not create a meaningful boundary.

## 9. When Is Inheritance Still the Right Choice?

Inheritance can be reasonable when:

- the subclass is genuinely a kind of parent class and can substitute for it under the contract;
- shared behavior is stable and meaningful at the abstraction level;
- the base class clearly publishes supported extension points;
- state is encapsulated, and subclasses do not need to directly mutate internal invariants;
- the number of subclasses and scope of change are manageable;
- tests verify the shared contract for all subtypes.

For example, a `Shape` interface with an `area()` method can be a stable abstraction if all implementations adhere to the same semantics. However, if a parent class holds complex state and algorithms where every subclass must override multiple hooks, the fragile base class risk is higher.

A good base class should:

- keep fields private when subclasses do not need direct access;
- provide meaningful methods rather than exposing full state;
- limit the number of hooks and clearly document call order/conditions;
- avoid calling overridable methods in constructors;
- not make subclasses responsible for maintaining the parent class's invariants;
- keep public behavior and semantics stable across versions.

## 10. Testing to Detect a Fragile Base Class

### 10.1. Contract Tests for the Base Class and All Subtypes

If multiple implementations inherit the same contract, a shared test suite can verify behavior that consumers are allowed to rely on:

```typescript
function taskQueueContract(createQueue: () => TaskQueuePort) {
  describe("TaskQueue contract", () => {
    it("returns an enqueued task once", async () => {
      const queue = createQueue();
      const task = makeTask("T-1");

      await queue.enqueue(task);
      expect(await queue.next()).toEqual(task);
      expect(await queue.next()).toBeUndefined();
    });
  });
}
```

Running the same contract tests for each implementation helps detect behavioral discrepancies. With inheritance, tests should focus on the contract subclasses must uphold, rather than only testing protected helpers.

### 10.2. Testing Base Class Changes

Before modifying a parent class, identify affected subclasses and add tests for critical assumptions. After the change, run tests for the entire inheritance tree, not just the parent class.

Scenarios to test:

- adding fields or changing how state is stored;
- changing hook call order;
- switching methods to async;
- adding validation or side effects;
- changing constructors and dependencies;
- calling overridden methods during initialization.

### 10.3. Testing Invariants

If a parent class manages invariants such as `available >= 0`, all public operations and extension points must ensure the invariant holds after completion. Tests should verify invariants through the public API after operations on both parent and child classes.

### 10.4. Architecture Tests and Hierarchy Review

Architecture tests can detect modules depending on wrong packages or dependency cycles, but they are usually not enough to prove a base class has a safe extension contract. Combine them with override analysis, protected access checks, and behavioral testing.

## 11. Misconceptions to Avoid

- **Assuming `protected` is safe because it is not `public`:** `protected` is still a contract for all subclasses and can be widely used.
- **Assuming changing `private`/`protected` is purely an internal refactor:** if subclasses access `protected` members, that change affects source compatibility.
- **Assuming adding a method to the parent class is always safe:** a new method may call overridden hooks or alter order/side effects.
- **Calling overridable methods in a constructor:** subclasses may not have initialized their fields yet when the hook runs.
- **Relying on `super` as a call with no side effects:** the parent class may change the logic, order, or semantics of the method.
- **Using inheritance just to avoid code duplication:** composition can reuse behavior without inheriting state and assumptions.
- **Confusing fragile base class with LSP:** one concept concerns subclass sensitivity to parent changes; the other concerns contract-based substitutability.
- **Mechanically converting everything to composition:** composition also requires sensible boundaries; avoid creating too many tiny collaborators without clear responsibilities.
- **Running only parent class tests:** subclasses may have their own assumptions not covered by parent tests.

## 12. Base Class Evaluation Checklist

- [ ] Have I listed all direct and indirect subclasses?
- [ ] Do subclasses read or write `protected` fields of the parent class?
- [ ] Are any invariants formed across multiple inherited fields?
- [ ] Do subclasses override methods or depend on hook call order?
- [ ] Does the base class call overridable methods in its constructor?
- [ ] Do parent class methods have unpublished side effects or semantics?
- [ ] Would changes to data types, async behavior, or constructors ripple to subclasses?
- [ ] Can subclass behavior be verified through a stable public contract?
- [ ] Are subclasses genuinely substitutable subtypes of the parent class?
- [ ] Could composition or a strategy isolate volatile behavior better?
- [ ] Do tests cover invariants, hooks, processing order, and all relevant subtypes?

A fragile base class typically appears when subclasses know too much about the parent class's state and how it performs its work. Inspect inherited fields, overridden hooks, call ordering, and invariants before changing a parent class. When a subclass only needs part of the behavior, extracting that part into a collaborator and using composition usually helps bound the impact of changes while keeping collaboration contracts clear.
