# Dependencies Between Subclasses and the Parent Class's Contract and Details

## Learning Objectives

After this lesson, you can:

- Identify the types of dependencies a subclass inherits from a parent class.
- Distinguish between depending on a behavioral contract and depending on implementation details.
- Explain the fragile base class problem and how changes to a parent class can break subclasses.
- Evaluate subclass substitutability according to the Liskov Substitution Principle (LSP).
- Choose between inheritance and composition based on domain relationships, stability, and change needs.
- Reduce coupling by clarifying extension points, using interfaces, and moving volatile behavior into collaborators.

## 1. Inheritance Creates a Dependency Relationship

Inheritance allows a subclass to receive properties and behaviors from a parent class, while also adding or overriding part of that behavior. This mechanism enables code reuse and represents classification relationships, but it also creates a contract between the two classes.

When a subclass inherits from a parent class, it can depend on:

- **Public contract:** the methods, data types, results, and errors that the parent class promises to callers.
- **Extension contract:** the protected, abstract, virtual, or hook methods that the parent class allows subclasses to override or call.
- **Invariants:** conditions on state that the parent class requires to always hold true.
- **Lifecycle:** constructor order, initialization, hook invocation, error handling, and resource release.
- **Implementation details:** protected fields, data structures, internal method call order, or assumptions about how the parent class works.

A subclass may compile successfully after the parent class changes yet still behave incorrectly because it relies on a behavioral assumption not explicitly expressed in method signatures.

This is a notable form of coupling in software design: a subclass may not directly call many other modules, yet it is tightly bound to the structure and decisions of the parent class. When the parent class changes, the blast radius can propagate to every subclass.

## 2. Two Types of Subclass Dependencies

### 2.1. Depending on the Parent Class's Contract

A contract describes what the parent class promises to consumers or subclasses. It includes:

- Method names and signatures.
- Meanings of parameters and return values.
- Valid input conditions.
- Guaranteed results and side effects.
- Types of errors that may be thrown.
- State that the method is allowed to mutate.

For example, if the parent class defines a `save()` method promising to durably persist data before returning, the subclass must preserve that semantics. A subclass that returns immediately after only placing data into an in-memory buffer violates the contract, even though the method signature is identical.

Depending on a contract is normal and necessary. Problems arise when the contract is unclear, changes arbitrarily, or requires subclasses to know too much about how the parent class performs its work.

### 2.2. Depending on Implementation Details

Implementation details are internal decisions inside the parent class that subclasses should not have to rely on if they are not published as stable extension points.

Examples:

- A subclass directly accesses a protected field containing a mutable list.
- A subclass assumes the parent class always calls hook A before hook B.
- A subclass calls a protected method that is only intended for use during a specific initialization phase.
- A subclass depends on how the parent class caches data or manages transactions.
- A subclass assumes an internal method is always called exactly once.

These details may change when the parent class is optimized or refactored. If subclasses depend on them, internal changes to the parent class become breaking changes for consumers.

## 3. Example: A Subclass Depending on Parent State and Algorithm

Suppose a report export system has a base class:

~~~ts
type ReportRow = {
  id: string;
  amount: number;
};

abstract class BaseReportExporter {
  protected output: string[] = [];

  export(rows: readonly ReportRow[]): string {
    this.output = [];
    this.writeHeader();

    for (const row of rows) {
      this.writeRow(row);
    }

    return this.output.join("\n");
  }

  protected abstract writeHeader(): void;
  protected abstract writeRow(row: ReportRow): void;
}
~~~

A CSV subclass can use the protected state directly:

~~~ts
class CsvReportExporter extends BaseReportExporter {
  protected writeHeader(): void {
    this.output.push("id,amount");
  }

  protected writeRow(row: ReportRow): void {
    this.output.push(row.id + "," + row.amount);
  }
}
~~~

This design works, but the subclass depends on the parent class storing results in a string array named `output`. If the parent class switches to streaming output directly to handle large files, it might replace this field with a private writer. Then the subclass can no longer compile or must be modified to match the new detail.

Even if the parent class keeps the `output` field, changing the hook call order can still break behavior. For example, if the parent class clears the contents after calling `writeHeader()`, the header written by the subclass will disappear. If the parent class calls `writeRow()` in batches or in parallel, the subclass may no longer work correctly with its assumption about ordering.

This is coupling to both the internal state and the algorithmic lifecycle of the parent class.

## 4. Fragile Base Class: When Changing the Parent Breaks Subclasses

The **fragile base class problem** is a situation where a seemingly safe change in a parent class alters behavior or breaks subclasses that relied on assumptions not protected by the contract.

A parent class can be used by many subclasses. When the development team adds features, fixes performance, or reorganizes internals, those subclasses may be affected unexpectedly.

For example, the initial version of the parent class calls two hooks in order:

1. `writeHeader()`
2. `writeRow()` for each row

A subclass might write metadata in `writeHeader()` and assume that data will subsequently be appended. A new version of the parent class might call `writeHeader()` after processing rows to support a different format. Method signatures do not change, yet the subclass produces incorrect results.

Common symptoms:

- Subclasses must know the call order of protected methods.
- Subclasses need to call `super` at the exact right position to avoid skipping initialization or cleanup steps.
- A change to a protected field breaks multiple subclasses.
- The parent class adds an internal call that causes a subclass override to execute in a different state than before.
- A subclass overrides a method just to change one small step, yet must copy nearly the entire algorithm of the parent class.

The issue is not that the parent class cannot change. The issue is that the extension boundary does not clearly define what is stable and what can change independently.

## 5. Subclasses Depend on the Behavioral Contract: Liskov Substitution Principle

The Liskov Substitution Principle (LSP) requires that objects of a subclass can be used wherever the parent class is expected while still preserving the behavioral commitments of the contract.

This means a subclass should not:

- Impose stricter input preconditions than the parent class promised.
- Weaken the results or guarantees that the parent class promised to provide.
- Violate invariants that callers rely on.
- Change the meaning of a method in a way that prevents callers from substituting it safely.

The classic example is `Square` inheriting from `Rectangle`. If `Rectangle` allows callers to set width and height independently, while `Square` forces both dimensions to always be equal, a valid operation on a rectangle can produce unexpected results when the actual object is a square.

~~~ts
class Rectangle {
  constructor(
    protected width: number,
    protected height: number,
  ) {}

  setWidth(value: number): void {
    this.width = value;
  }

  setHeight(value: number): void {
    this.height = value;
  }

  area(): number {
    return this.width * this.height;
  }
}

class Square extends Rectangle {
  setWidth(value: number): void {
    this.width = value;
    this.height = value;
  }

  setHeight(value: number): void {
    this.width = value;
    this.height = value;
  }
}
~~~

A caller might write:

~~~ts
function resizeRectangle(rectangle: Rectangle): void {
  rectangle.setWidth(10);
  rectangle.setHeight(5);
  // Caller expects area to equal 50.
}
~~~

If a `Square` is passed in, the final area may be 25 instead of 50. `Square` cannot substitute for `Rectangle` under the contract the caller is using.

The lesson is that an "is-a" relationship in natural language is not enough to prove inheritance is appropriate. Behavioral substitutability must be verified, not just similarity of properties.

## 6. Protected Does Not Mean Details Are Hidden

`protected` is often viewed as a scope reserved for subclasses. However, when a field or method is marked `protected`, it becomes part of the extension contract that subclasses can depend on.

For example, if a parent class exposes `protected cache`, subclasses can start reading, writing, or mutating that cache. Later, changing the cache to another structure will affect subclasses even though no external consumer accesses that field directly.

Before making a member `protected`, ask:

- What capability does the subclass actually need?
- Can a smaller protected hook or method be provided instead?
- Does the state need direct access, or only a controlled operation?
- Must this member be committed to remain stable across versions?
- If the implementation changes, can the behavior of the extension point be preserved?

A protected method such as `appendLine()` usually creates a better boundary than letting subclasses mutate an internal array directly. Still, even a protected method needs a contract: when it is called, how many times it may be called, how errors are handled, and what state may be mutated.

## 7. Constructors, Lifecycle, and Super Calls Are Also Dependencies

Subclasses are affected by how the parent class initializes and ends its lifecycle.

### 7.1. Parent Class Constructors

A subclass constructor typically must call the parent constructor and supply the required parameters. If the parent class adds a mandatory dependency or changes how it initializes, all subclasses may have to update.

A parent constructor that does too much work, such as making network calls, reading files, or registering callbacks, makes subclasses hard to test and introduces hard-to-control side effects.

Keep constructors focused on establishing necessary invariants. Environment-dependent initialization operations can be moved to a factory, composition root, or a startup step with an explicit contract.

### 7.2. Order of Super Calls

When overriding a method, a subclass may have to call `super.method()` to preserve parent behavior. But if it is unclear whether the call is required, or whether it should happen before or after the extension logic, the subclass ends up relying on an implicit convention.

For example, a hook may require the subclass to call `super.initialize()` before accessing state. If the subclass forgets, behavior breaks; if the parent changes initialization order, the subclass can also be affected.

Make the ordering explicit in the contract or provide an extension API where the parent class controls calling the shared part.

### 7.3. Disposal and Resources

If the parent class owns a file handle, stream, or connection, subclasses must clearly understand release responsibilities. Overriding a dispose method while forgetting to call `super.dispose()` can leak resources. Conversely, calling disposal twice can cause errors if the contract does not support idempotent disposal.

Resource ownership should be clearly defined. When subclasses do not need to manage the parent class's resources directly, composition or dependency injection usually makes ownership boundaries easier to understand.

## 8. When Is Inheritance the Right Choice?

Inheritance remains useful when there is a genuine subtype relationship and the parent class's contract is sufficiently stable.

Consider inheritance when:

- The subclass can genuinely substitute for the parent class under LSP.
- The parent class represents a meaningful abstraction in the domain.
- Shared behavior and shared invariants have the same owner.
- Extension points are explicitly designed, documented, and tested.
- The team controls the subclasses and can update them when the contract changes.
- The amount of behavioral reuse is significant enough to justify the coupling of a hierarchy.

For example, expression types in a small language can inherit from an `Expression` abstraction if all of them fulfill the same evaluation contract, result type, and error behavior. Each expression type adds its own evaluation logic while remaining substitutable wherever an `Expression` is needed.

## 9. When Should Composition Replace Inheritance?

Composition is appropriate when a class needs to use another component's behavior without being a subtype of it, or when behaviors need to vary independently.

In the report export example, CSV and JSON are different formats. They are not necessarily types of "report exporters" sharing the same internal lifecycle; they can be formatting strategies used by an exporter.

We can extract formatting into a collaborator:

~~~ts
interface ReportFormat {
  header(): string;
  formatRow(row: ReportRow): string;
}

class CsvFormat implements ReportFormat {
  header(): string {
    return "id,amount";
  }

  formatRow(row: ReportRow): string {
    return row.id + "," + row.amount;
  }
}

class JsonLinesFormat implements ReportFormat {
  header(): string {
    return "";
  }

  formatRow(row: ReportRow): string {
    return JSON.stringify(row);
  }
}

class ReportExporter {
  constructor(private readonly format: ReportFormat) {}

  export(rows: readonly ReportRow[]): string {
    const lines = rows.map((row) => this.format.formatRow(row));
    const header = this.format.header();
    return [header, ...lines].filter((line) => line.length > 0).join("\n");
  }
}
~~~

Now `ReportExporter` depends on the `ReportFormat` contract. Changing how CSV is generated does not force changes to the export orchestration algorithm. New formats can be added via new implementations without creating subclasses tied to the exporter's internal state.

Composition also enables swapping behavior at runtime, combining multiple collaborators, or testing each part independently. In return, the system has more objects and assembly points; keep contracts small and meaningful.

## 10. Interface Inheritance vs. Implementation Inheritance

Distinguish between two ways of sharing:

- **Interface or abstraction inheritance:** a class commits to providing a set of behaviors defined by a contract.
- **Implementation inheritance:** a subclass receives code and state from a parent class, and may override or use protected details.

Interface inheritance generally creates fewer dependencies on details because it does not mandate sharing an implementation. Still, it must adhere to contract semantics. If an interface is too broad or contains provider-specific types, coupling can still be high.

Implementation inheritance can reduce code duplication, but it makes subclasses depend on the parent class's structure and lifecycle. Extend a concrete class only when extension points are intentionally designed as part of the API.

A small interface tailored to consumer needs is usually a better boundary than a large base class full of hooks and protected state.

## 11. Impact Analysis When the Parent Class Changes

Suppose `BaseReportExporter` is changed to stream data instead of storing the entire output in an array. Before editing, identify what subclasses depend on.

| Dependency Point | Analysis Question | Risk When Parent Changes |
| --- | --- | --- |
| Public method | Are signature and semantics preserved? | Callers or subclasses can no longer use it as before. |
| Protected field | Do subclasses read/write it directly? | Changing type or visibility can break subclasses. |
| Protected hook | When and how many times is the hook called? | Changing order or frequency can alter behavior. |
| Constructor | Do parameters and initialization invariants change? | Subclasses fail to initialize or lack required state. |
| Super call | Do subclasses depend on call order? | Omitting or moving the call can lose an important step. |
| Resource lifecycle | Who owns and releases resources? | Resource leaks or releasing at the wrong time. |
| Exception behavior | Do error types and throw timing change? | Subclasses handle errors incorrectly. |

An evaluation process can be:

1. Find all subclasses and record which parent class members they use.
2. Classify dependencies into public contract, protected extension points, and implementation details.
3. Identify invariants and call ordering assumed by each subclass.
4. Describe the planned parent change and predict which subclasses may be affected.
5. Run contract tests and behavioral tests for each subclass.
6. If dependencies on internal details are too high, redesign the extension points or move the behavior to composition.

Do not only look for overridden method names. Check protected fields, constructors, super calls, and state assumptions as well.

## 12. Contract Testing for Parent Classes and Subclasses

Good tests should focus on behavior that callers have the right to rely on, rather than verifying the internal structure of the hierarchy.

### 12.1. Contract Tests for the Parent Class

Define the promised behaviors: outputs, errors, invariants, side effects, and lifecycle. If multiple subclasses are expected to be interchangeable, run the same contract test suite against each implementation.

For example, if every exporter must produce output with a header and one line per record, tests should verify output content and encoding rules according to the contract.

### 12.2. Substitutability Testing

Place each subclass into the same usage context as the parent class. Verify valid input conditions, outputs, and errors. If a subclass requires callers to check its concrete type before calling or behaves substantially differently, the hierarchy may not satisfy LSP.

### 12.3. Extension Point Testing

If the parent class is designed for extension via hooks, test that:

- Hooks are called at the right time and the right number of times.
- Required state is ready when the hook executes.
- Subclasses do not need to access internal fields to complete their job.
- Changes in the shared algorithm do not alter the hook contract.

### 12.4. Testing via Composition

With a composition design, test the consumer using fake collaborators. Test collaborator implementations separately against their contracts. As a result, changing internal algorithms or libraries rarely forces consumer tests to change.

Avoid tests that merely verify how many times a private method is called if that is not an observable commitment. Tests tied too closely to internal structure break easily during refactoring even when external behavior remains correct.

## 13. Process for Reducing Coupling in an Existing Hierarchy

When subclasses depend too heavily on a parent class, you can improve the design through these steps:

1. **List all subclasses:** identify every inheriting class and the purpose of each.
2. **Map dependencies:** find public/protected members, state fields, hooks, constructors, and super calls.
3. **Check LSP:** verify whether subclasses can substitute for the parent class in valid contexts.
4. **Identify volatile decisions:** locate parts of algorithms, state, or workflows that can vary independently.
5. **Narrow the extension contract:** replace protected fields with controlled methods; document hooks and invariants.
6. **Extract behavior:** move volatile algorithms or policies into separate interfaces/collaborators.
7. **Use composition and DI:** pass implementations via constructors or factories at the composition root.
8. **Maintain compatibility intentionally:** if there are external subclasses outside the module, plan migration and API versioning.
9. **Test contracts:** run the same test suite against old and new implementations, checking observable behavior.
10. **Remove old abstractions safely:** delete the inheritance path only after consumers have migrated and no longer depend on it.

Not every hierarchy needs to be converted to composition. Prioritize areas where subclasses frequently break when the parent changes or where the subtype relationship does not accurately reflect the domain.

## 14. Common Mistakes

**Using inheritance just to reuse a few lines of code.** If the subclass is not truly a subtype or cannot substitute for the parent, composition usually expresses the relationship more clearly.

**Exposing too many protected fields.** Subclasses can come to rely on internal state and make changing the parent class difficult. Prefer a small, contracted extension API.

**Overriding a method while copying almost the entire parent algorithm.** The subclass depends on old details and will struggle to keep up when the parent changes. Extract the varying part into a collaborator.

**Calling super by implicit convention.** If call order is unclear, subclasses may skip initialization or cleanup. Define the contract explicitly or let the parent orchestrate the hook.

**Assuming every "is-a" relationship is suitable.** Natural language is not enough to prove substitutability. Behavior must be verified against LSP.

**Putting all behaviors into a large interface.** A broad interface can create coupling similar to a large parent class. Split capabilities by actual roles needed.

**Switching to composition while still sharing uncontrolled mutable state.** Composition does not automatically eliminate coupling. Collaborators still need clear ownership, contracts, and synchronization.

## 15. Review Checklist

- Does the inheritance relationship represent a genuine subtype?
- Can the subclass substitute for the parent without callers checking concrete types?
- Which public and protected members does the subclass depend on?
- Are any protected fields or internal data structures accessed directly by subclasses?
- Does the hook contract specify timing, call count, and state readiness?
- Must subclasses call `super` in an implicit order?
- Could changing the parent alter subclass behavior even if signatures stay the same?
- Do constructors and disposal have clear resource ownership?
- Can volatile behavior be extracted into a collaborator via composition?
- Are there contract tests and substitutability tests for subclasses?
- Does refactoring include a compatibility plan for external consumers?

Inheritance creates dependencies on both the behavioral contract and the implementation decisions of the parent class. When subclasses rely on protected state, hook ordering, or unprotected lifecycles, an internal change can trigger cascading failures. Reserve hierarchies for subtype relationships with stable contracts; use composition when behavior needs to be reused or varied independently. Clear boundaries combined with contract testing help parent and child classes evolve more safely.
