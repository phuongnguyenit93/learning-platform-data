# Distinguishing Type Substitution Relationships from Code Reuse Needs

Inheritance is frequently used to share code: a subclass receives methods and fields from a parent class, then adds or overrides behavior. This approach can reduce duplicate code, but it also establishes a strong relationship: anywhere the parent class is used can accept a subclass in its place. If a subclass is created solely to reuse a few methods without upholding the parent class's commitments, inheritance can break program correctness when implementations are substituted.

In object-oriented design, **subtyping** and **code reuse** are two distinct needs. Subtyping means a value of a subtype can be used where a supertype is required without breaking the correctness expected by consumers. Code reuse simply means a piece of logic already written can be reused in multiple places. Logic can be reused via functions, composition, delegation, strategy, or shared modules without establishing a subtype relationship.

To preserve loose coupling, choose inheritance when substitutability is meaningful and behavioral contracts are compatible. When the primary goal is simply reusing an algorithm or a few operations, composition or shared functions usually constrain coupling more effectively.

## 1. Two Different Design Questions

Before using the `extends` keyword, separate two questions:

1. **Type relationship:** Is an object of the subclass genuinely a substitutable case of the parent class in every valid context consumers rely on?
2. **Code reuse:** Is there a piece of logic we want to share without creating a substitution relationship between types?

For example, ExpressDelivery can be a kind of DeliveryOption if it adheres to the contract required by every method accepting DeliveryOption. However, AuditLogger and FileLogger do not necessarily need to inherit from a FileHandler class just because both want to share log line formatting logic. They can use a separate formatter.

| Criterion | Subtyping | Code Reuse |
|---|---|---|
| Purpose | Represent a substitutable subtype relationship | Share existing logic or behavior |
| Core question | Does the subclass uphold the parent contract? | Which piece of logic can be reused? |
| Relationship created | Type relationship and often implementation dependency | May avoid creating a type relationship |
| Risks | LSP violations, inheriting inappropriate state or behavior | Logic duplication or overly generic helpers if poorly designed |
| Common choices | Inheritance when there is a genuine subtype | Functions, composition, delegation, strategy, shared modules |

Inheritance can simultaneously establish a type relationship and share implementation. Yet the ability to share implementation does not prove a type relationship is valid. Keep this distinction clear when evaluating a design.

## 2. Substitutability and the Liskov Principle

The **Liskov Substitution Principle (LSP)** requires that objects of a subtype can replace objects of a supertype without breaking program correctness. Consumers rely solely on the supertype's contract; they should not have to check concrete classes or know an implicit subclass exception to use it safely.

Stated practically:

- A subtype does not demand stricter input conditions than the supertype contract.
- A subtype does not weaken results or commitments guaranteed by the supertype.
- A subtype preserves invariants that consumers have the right to rely on.
- A subtype does not produce unexpected side effects or restrictions contrary to the contract.
- Observable behavior remains appropriate when replacing one implementation with another.

LSP does not require subclasses to share the same source code or algorithm as the parent class. Two implementations can differ completely internally and still be substitutable if they maintain the same behavioral contract.

For example, a consumer working with PaymentMethod may call `authorize(amount)` and rely on well-defined outcomes. CardPayment and WalletPayment can be interchangeable implementations if they obey the same commitments regarding amount, status, errors, and transaction handling. If a subclass silently skips validation or interprets success differently, substitutability is broken.

## 3. Example: A Subclass Weakening the Parent Class's Contract

Suppose a parent class describes a repository allowing saving and looking up records:

~~~ts
type RecordItem = Readonly<{
  id: string;
  value: string;
}>;

class RecordStore {
  async save(item: RecordItem): Promise<void> {
    // Persist the record and resolve after confirmation.
  }

  async findById(id: string): Promise<RecordItem | null> {
    // Return the saved record or null.
    return null;
  }
}
~~~

A subclass is created to reuse a few methods, yet only stores data in memory and wipes data upon every restart. That is not necessarily wrong if the contract only requires temporary storage. But if consumers rely on the promise that `save` completes once the record is durably persisted, this implementation cannot substitute for RecordStore.

Another case is when a subclass overrides `save` to reject certain values valid under the parent contract. Consumers might pass a RecordItem that RecordStore accepts, yet the subclass throws an error because it imposes additional conditions. The subclass has narrowed the supported input domain.

Under LSP, a subclass must not strengthen preconditions or weaken postconditions. If the parent class allows saving any valid RecordItem, a subclass cannot unilaterally require an extra special field without changing the shared contract.

## 4. Classic Example: Rectangle and Square

A square is a rectangle in geometry, yet modeling Square as inheriting from Rectangle in a mutable API can violate the contract.

~~~ts
class Rectangle {
  constructor(
    protected width: number,
    protected height: number
  ) {}

  setWidth(width: number): void {
    this.width = width;
  }

  setHeight(height: number): void {
    this.height = height;
  }

  area(): number {
    return this.width * this.height;
  }
}

class Square extends Rectangle {
  setWidth(width: number): void {
    this.width = width;
    this.height = width;
  }

  setHeight(height: number): void {
    this.width = height;
    this.height = height;
  }
}
~~~

A consumer of Rectangle may assume changing width does not change height:

~~~ts
function resizeRectangle(rectangle: Rectangle): void {
  rectangle.setWidth(10);
  rectangle.setHeight(5);

  if (rectangle.area() !== 50) {
    throw new Error("Unexpected rectangle area");
  }
}
~~~

With Rectangle, the result is 50. With Square, calling `setHeight(5)` also changes width to 5, so the area is 25. Square has a geometric relationship to Rectangle, yet cannot substitute for Rectangle under this mutable contract.

The issue is not mathematics. Rectangle's API allows changing `width` and `height` independently; Square must maintain the invariant that both sides are equal. The two behavioral contracts conflict.

Shapes can be modeled with a read-only abstraction if consumers only need to compute area:

~~~ts
interface Shape {
  area(): number;
}

class RectangleShape implements Shape {
  constructor(
    private readonly width: number,
    private readonly height: number
  ) {}

  area(): number {
    return this.width * this.height;
  }
}

class SquareShape implements Shape {
  constructor(private readonly side: number) {}

  area(): number {
    return this.side * this.side;
  }
}
~~~

Here RectangleShape and SquareShape both fulfill the Shape contract. Consumers rely only on the capability to calculate area, without assuming a specific way to mutate dimensions.

The lesson is to design abstractions around the behavior consumers need. A real-world or conceptual taxonomy relationship does not automatically translate into an appropriate inheritance relationship in a software API.

## 5. Reusing Code via Inheritance Can Create Unwanted Dependencies

Suppose multiple report types need to format titles and dates. A team might create a BaseReport parent class containing formatters, database connections, and export workflows:

~~~ts
class BaseReport {
  protected formatDate(date: Date): string {
    return date.toISOString().slice(0, 10);
  }

  protected loadData(): Promise<unknown[]> {
    // Load data from the default source.
    return Promise.resolve([]);
  }

  async export(): Promise<void> {
    const data = await this.loadData();
    // Format and export.
  }
}
~~~

Then SalesReport and AuditReport inherit from BaseReport solely to use `formatDate`. However, they inadvertently inherit the `loadData` and `export` contracts along with other implementation details. When BaseReport changes for one report type, the other class can be affected.

This is a form of **fragile base class**: changes in a parent class can break subclasses because they depend on methods, state, or internal call orders that are not their responsibility.

If the goal is solely to share date formatting, extract a function:

~~~ts
function formatReportDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

class SalesReport {
  title(date: Date): string {
    return formatReportDate(date);
  }
}

class AuditReport {
  title(date: Date): string {
    return formatReportDate(date);
  }
}
~~~

Both classes reuse the logic without being bound to each other's lifecycle or contracts. The formatter function can be tested independently and changed without affecting the type relationship between the two classes.

## 6. Using Composition and Delegation for Reuse

**Composition** builds an object from collaborating components. **Delegation** lets an object hand off part of the work to a collaborator instead of inheriting implementation from a parent class.

For example, two report types need the same formatter:

~~~ts
interface DateFormatter {
  format(date: Date): string;
}

class IsoDateFormatter implements DateFormatter {
  format(date: Date): string {
    return date.toISOString().slice(0, 10);
  }
}

class LocalDateFormatter implements DateFormatter {
  format(date: Date): string {
    return new Intl.DateTimeFormat("vi-VN").format(date);
  }
}

class SalesReport {
  constructor(private readonly dates: DateFormatter) {}

  title(createdAt: Date): string {
    return this.dates.format(createdAt);
  }
}

class AuditReport {
  constructor(private readonly dates: DateFormatter) {}

  title(recordedAt: Date): string {
    return this.dates.format(recordedAt);
  }
}
~~~

SalesReport and AuditReport both use DateFormatter, without needing to inherit from each other or a shared BaseReport. Each consumer can receive an appropriate implementation via its constructor.

This structure helps:

- Reuse logic without inheriting unrelated state.
- Swap formatter implementations independently.
- Test each class with a fake formatter.
- Avoid coupling to initialization order or protected methods of a parent class.
- Allow a class to combine multiple collaborators as needed.

Composition is not automatically better than inheritance in every case. Creating too many tiny objects just to forward a single call can make designs hard to read. Use composition when it expresses a meaningful collaborative responsibility or enables independent change.

## 7. Choosing Among Functions, Composition, Strategy, and Inheritance

There are many ways to reuse or extend behavior. Choose based on the relationship to express:

| Need | Often Suitable Approach | Reason |
|---|---|---|
| Share a small, stateless calculation | Shared function | Low coupling and easy to test |
| A class needs to collaborate with another component | Composition/delegation | Collaborator can be replaced independently |
| Multiple algorithms share the same goal | Strategy via interface or function type | Consumer chooses behavior without knowing details |
| A type is genuinely a subtype preserving parent contract | Inheritance | Consumers can substitute safely |
| Share operations without a subtype relationship | Helper, module, or collaborator | Reuse without asserting a type relationship |
| Share data structures or rules with an independent lifecycle | Value object or domain service | Place responsibility in the right abstraction |

For example, if shipping fee types share the same `quote(shipment)` contract, Strategy can be used. If two objects just need to call a common code normalization function, a pure helper may suffice. If ExpressShipment is truly a ShipmentOption substitutable across all consumers, inheritance or implementing an interface may fit.

## 8. Checking Contracts Before Allowing Inheritance

Before creating a subclass, document the parent class's commitments:

- Valid inputs and preconditions.
- Outputs, postconditions, and side effects.
- State invariants.
- Exceptions or errors that may be raised.
- Lifecycle and call ordering.
- Overridable methods and their meanings.
- What consumers are allowed to assume without knowing the concrete class.

Then check whether the subclass preserves those commitments.

Practical questions:

1. If a subclass instance is passed into every function expecting the parent class, do consumer tests still pass?
2. Does the subclass reject inputs that the parent class accepts?
3. Does the subclass return weaker results or alter the meaning of success?
4. Does the subclass break invariants published by the parent class?
5. Does the subclass require callers to invoke an extra initialization method or follow a special order?
6. Must consumers check `instanceof` or concrete types to avoid unexpected behavior?
7. Does the subclass need to inherit unrelated protected state or methods just to reuse one helper?

If consumers must know the concrete subclass to use it properly, substitutability is already weak. If the subclass only wants a few methods, extract the shared part into a separate collaborator or function.

## 9. When Is Inheritance Appropriate?

Inheritance remains useful when the subtype relationship is genuine and the contract is stable.

Appropriate signs:

- The subclass represents a specialized case of the parent abstraction in the business domain.
- Consumers can work with the parent abstraction without knowing concrete classes.
- Subclasses uphold the same invariants and behavioral commitments.
- Methods are overridden to specialize behavior within contract boundaries.
- The parent class has a small, clear API without exposing excessive internal state.
- Changes in the parent class do not force subclasses to depend on unpublished implementation details.

For example, immutable Shape types can jointly provide `area()` and `perimeter()`. Consumers simply compute according to the contract. Or NotificationChannel types can implement the same `send(message)` interface if commitments around results and errors are clearly standardized.

In many cases, implementing an interface (`implements`) fits better than implementation inheritance. An interface can describe substitutability without mandating sharing parent class state or code. However, interfaces also need clear behavioral contracts; identical signatures do not guarantee identical semantics.

## 10. When a Subclass Needs Different Behavior

Sometimes a subclass is genuinely a subtype yet behaves differently. Differences can still be valid if they remain within the abstraction's commitments.

For example, a Clock abstraction can have an implementation using system time and a fixed implementation for testing:

~~~ts
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}

  now(): Date {
    return new Date(this.instant.getTime());
  }
}
~~~

Consumers only request a timestamp under the Clock contract. FixedClock is not a kind of physical clock, yet it is a substitutable implementation for the capability consumers need: providing the current time under the abstraction.

This example also shows that inheriting a concrete class is not necessary for polymorphism. Interfaces and composition allow swapping implementations without sharing a parent class's code or state.

## 11. Risks of Implementation Inheritance

When a subclass inherits both code and state, it can become dependent on details not considered part of the public contract.

**Protected state dependency.** Subclasses read or modify protected parent fields. Changing how the parent maintains state can break subclasses.

**Call order dependency.** A subclass overrides a method and must call `super.method()` before or after. If the parent changes internal sequencing, subclass behavior can break.

**Inappropriate method overriding.** The subclass alters the semantics of an operation that parent consumers rely on.

**Inheriting unnecessary methods.** The subclass receives a broad API where many methods make no sense for it.

**Widespread parent changes.** An edit intended for subclass A alters the behavior of subclass B.

**Hard to test independently.** Testing the subclass requires initializing or mocking substantial parent state.

If a subclass only needs an internal algorithm, extract the algorithm into a helper or collaborator. If it needs to extend a workflow, pass a callback, strategy, or use composition to represent the variation point.

## 12. Refactoring from Reuse-Driven Inheritance to Composition

Suppose initially there is a base class solely for sharing tax calculation:

~~~ts
class BaseInvoice {
  protected calculateTax(amount: number): number {
    return amount * 0.1;
  }
}

class DomesticInvoice extends BaseInvoice {
  total(amount: number): number {
    return amount + this.calculateTax(amount);
  }
}

class ExportInvoice extends BaseInvoice {
  total(amount: number): number {
    return amount + this.calculateTax(amount);
  }
}
~~~

If the two invoice types are not subtypes of the same domain contract or tax policies can change independently, inheriting just to reuse a method may be unnecessary.

The calculation can be extracted:

~~~ts
type TaxCalculator = (amountMinor: number) => number;

const standardTax: TaxCalculator = amountMinor =>
  Math.round(amountMinor * 0.1);

class DomesticInvoice {
  constructor(private readonly calculateTax: TaxCalculator) {}

  total(amountMinor: number): number {
    return amountMinor + this.calculateTax(amountMinor);
  }
}

class ExportInvoice {
  constructor(private readonly calculateTax: TaxCalculator) {}

  total(amountMinor: number): number {
    return amountMinor + this.calculateTax(amountMinor);
  }
}
~~~

Or if there are multiple tax policies with distinct configuration and data, an interface can be used:

~~~ts
interface TaxPolicy {
  calculate(amountMinor: number, destination: string): number;
}

class DomesticTaxPolicy implements TaxPolicy {
  calculate(amountMinor: number): number {
    return Math.round(amountMinor * 0.1);
  }
}

class ExportTaxPolicy implements TaxPolicy {
  calculate(amountMinor: number, destination: string): number {
    return destination === "partner-zone"
      ? 0
      : Math.round(amountMinor * 0.05);
  }
}
~~~

Invoice classes receive the appropriate policy via constructor. When policies change, implementations can be updated or swapped without altering the type relationship of invoices.

This simplified example does not replace legal requirements or real tax rules. It illustrates placing a shared algorithm behind its own contract instead of forcing classes to inherit a base class solely to borrow a method.

## 13. Decision Process

When considering inheritance, follow this sequence:

1. **Identify the goal:** do you need to express a subtype relationship or merely avoid code duplication?
2. **Write the parent contract:** record inputs, outputs, invariants, and behavior consumers rely on.
3. **Check substitutability:** determine whether the subclass preserves those commitments across all valid contexts.
4. **Inspect inherited state:** would the subclass receive protected fields or methods unrelated to its responsibility?
5. **Explore alternatives:** see whether a shared function, composition, delegation, or Strategy expresses the intent more clearly.
6. **Choose the smallest relationship:** use inheritance only when subtyping is meaningful; use composition when collaboration or reuse is needed.
7. **Test consumers:** run the same tests across substitutable implementations to catch contract violations.
8. **Monitor change cost:** assess whether parent class changes force subclasses to update due to internal details.

## 14. Testing Substitutability and Reuse

For subtyping, maintain shared behavioral tests across all implementations of the abstraction. For example, every Shape must return a non-negative area and obey rules defined in the contract. Every PaymentMethod must represent `accepted`, `declined`, and `pending` with the same semantics used by consumers.

A shared test suite can be built:

~~~ts
function verifyShape(shape: Shape): void {
  if (shape.area() < 0) {
    throw new Error("Area must not be negative");
  }
}

const shapes: Shape[] = [
  new RectangleShape(4, 5),
  new SquareShape(3)
];

for (const shape of shapes) {
  verifyShape(shape);
}
~~~

This test suite only verifies part of the contract. In real systems, thoroughly test preconditions, postconditions, and edge cases.

For composition or shared helpers, test collaborators and consumers separately:
- The helper or strategy implements its rules correctly.
- The consumer passes proper data and handles results.
- Swapping implementations does not force consumer changes while the contract holds.
- No shared mutable state is accidentally mutated.

Tests should not lock onto whether code uses `extends` or `new`. Verify the relationships and behavior promised by the design.

## 15. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Inheriting solely to reuse a few methods | Subclass receives unrelated state and contracts | Extract a helper or use composition |
| Assuming real-world relationships are always subtype relationships in code | API may not permit safe substitution | Check contracts and consumer behavior |
| Overriding a method and strengthening preconditions | Parent consumers fail on valid inputs | Preserve input commitments of the abstraction |
| Subclass omits outputs or guarantees of parent class | Violates LSP | Uphold postconditions or design a different abstraction |
| Using an overly broad base class | Parent changes cascade to many subclasses | Shrink abstractions and limit inherited state |
| Testing subclasses only in isolation | Misses substitution issues in consumer context | Run shared contract test suites |
| Over-fragmenting composition | Many pass-through classes make flows hard to read | Extract only collaborators with meaningful responsibilities |
| Treating interfaces as behavioral guarantees | Implementations share signatures yet differ in semantics | Document and test behavioral contracts |

## 16. Inheritance Review Checklist

Before accepting an inheritance relationship, ask:

- [ ] Is the subclass genuinely a substitutable case of the parent abstraction?
- [ ] Can consumers use the subclass without checking its concrete type?
- [ ] Does the subclass preserve preconditions, postconditions, and invariants of the parent class?
- [ ] Does the subclass add input conditions or alter the meaning of results?
- [ ] Does the subclass depend on protected state or internal call ordering?
- [ ] Does the subclass inherit many unrelated methods just to reuse a small piece?
- [ ] Could a function, collaborator, or Strategy meet the reuse need more simply?
- [ ] Are there shared tests verifying that substitutable implementations uphold the contract?
- [ ] Are changes to the parent class likely to force subclass edits due to implementation details?

## Conclusion

Subtyping expresses a substitution relationship: subclasses must uphold the commitments that parent class consumers rely on. Code reuse merely needs to share a piece of logic and does not require a subtype relationship. Using inheritance just to borrow a few methods can burden subclasses with inappropriate state, APIs, and invariants while creating coupling to the parent class. Verify LSP and behavioral contracts before establishing inheritance; if the goal is simply sharing an algorithm or collaborating, consider functions, composition, delegation, or Strategy. Choosing properly limits change impact and keeps components substitutable under clear contracts.
