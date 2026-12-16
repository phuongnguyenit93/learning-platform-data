# Relating the Principle of Least Knowledge to the Law of Demeter

This lesson belongs to the `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING` module, in the **Information Hiding** chapter. The module teaches how to design loosely coupled components to reduce ripple effects when implementations change while maintaining clear collaboration contracts. Learners identify tight coupling and apply encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson explains how the Principle of Least Knowledge is expressed through the Law of Demeter and how to apply it to limit an object from having to understand the internal structure of many other objects.

## 1. From the Principle of Least Knowledge to the Law of Demeter

The Principle of Least Knowledge encourages a component to know only what it needs to carry out its responsibility. When collaborating with another object, it should use the contract that object publishes rather than traversing internal objects managed by that object.

**The Law of Demeter (LoD)** is a design guideline that concretizes this idea at the method-call level. A method should send messages only to objects with which it has a direct collaboration relationship—often called its "friends"—and avoid controlling a chain of distant objects through intermediaries.

For example, the following code forces the caller to know that an order contains a customer, the customer has a membership account, the account has a membership tier, and the tier stores a discount rate:

```ts
const rate = order
  .getCustomer()
  .getMembership()
  .getTier()
  .getDiscountRate();
```

If the membership structure changes, the caller may have to change even though the business goal remains simply "get the discount rate applicable to the order." LoD encourages moving behavior to where information is owned or providing a contract that expresses the true business intent.

```ts
const rate = order.discountRate();
```

In the second example, the caller knows only that `Order` provides the `discountRate()` capability. `Order` takes responsibility for finding or computing the discount rate according to its internal model. If membership data is later stored in a different structure, callers do not need to know about that change.

LoD is not a rule about the number of dots on a line. It is a way of thinking about collaboration relationships, information ownership, and how much knowledge a component must hold.

## 2. Who Are a Method's "Friends"?

A common formulation of the Law of Demeter for a method `M` on object `A` states that `M` should call methods only on:

1. The current object itself (`this`).
2. Objects passed directly into `M` as parameters.
3. Objects created by `M`.
4. Objects that are direct components of `A` (fields or properties owned by `A`).

This is a pragmatic mnemonic, not an absolute syntax rule for every language. The core idea is that a method should not reach through an intermediary object to manipulate an object with which it has no direct collaboration relationship.

```mermaid
flowchart TD
    A[Order method] --> B[Order itself]
    A --> C[Direct parameter]
    A --> D[Object created by method]
    A --> E[Direct field / collaborator]
    C -. avoid navigating through .-> F[Parameter's internal object]
    E -. avoid exposing .-> G[Collaborator's internal object]
```

For instance, if `Order` receives a `DiscountPolicy` as a parameter, calling `policy.discountFor(...)` interacts with a directly passed object. However, if the method fetches `order.getCustomer().getMembership().getTier()` and drives each object itself, it is relying on the internal structure of that chain.

## 3. Method Chaining and Train Wrecks

A long call chain spanning multiple objects is often called a *train wreck*. It can indicate that the caller is navigating an object graph instead of requesting behavior from the object owning the information.

Example in a ticketing system:

```ts
const seatLabel = booking
  .getTrip()
  .getVehicle()
  .getLayout()
  .getSeat(booking.seatId)
  .getDisplayLabel();
```

This snippet makes `Booking` or the booking handler know many details: a trip has a vehicle, a vehicle has a seat layout, a layout has seats, and a seat has a display label. If the system changes how seats are selected or how layouts are organized, callers must change.

Responsibility can be delegated to objects that have the relevant context:

```ts
class Booking {
  constructor(
    private readonly trip: Trip,
    private readonly seatId: string,
  ) {}

  seatLabel(): string {
    return this.trip.seatLabel(this.seatId);
  }
}

class Trip {
  constructor(private readonly vehicle: Vehicle) {}

  seatLabel(seatId: string): string {
    return this.vehicle.seatLabel(seatId);
  }
}
```

Consumers simply call `booking.seatLabel()`. `Booking` communicates with `Trip`, and `Trip` knows how to ask `Vehicle`. Each object takes responsibility for interacting with its direct collaborator.

However, not every call chain is a train wreck. A fluent API or builder designed to return the object being constructed can create clear, meaningful chains. Accessing an immutable value object such as `money.amount` can also be reasonable if it is a value published in the contract. Assess the degree of coupling to structure and behavior rather than merely counting dots.

## 4. Why Violating LoD Increases Coupling

When a method reaches deep into an object graph, it must know many details about other objects' structures. That creates several forms of coupling:

- **Structural coupling:** callers depend on property paths and nested relationships.
- **Data-type coupling:** callers must know the types of multiple intermediate objects and return values.
- **Behavioral coupling:** callers may have to know call ordering, valid states, or coordination rules among objects.
- **Lifecycle coupling:** callers may have to know which object is initialized first, which might be absent, or who is responsible for persisting changes.
- **Change coupling:** an internal change in a distant object can ripple out to many places that traversed its structure.

For example, if multiple modules directly access `customer.membership.tier.discountRate`, moving the membership program to an external service can simultaneously affect checkout, quoting, refunds, and reporting. If modules simply request `pricing.quote(order)` or `order.discountRate()`, the membership integration can be changed within a much smaller scope.

LoD therefore supports encapsulation: each object retains control over its data and rules. It also supports Dependency Inversion when consumers collaborate through meaningful abstractions rather than depending on concrete implementation classes.

## 5. Example: Retrieving Membership Info for Pricing

Suppose an initial model exposes the entire membership structure:

```ts
class CheckoutService {
  calculateTotal(order: Order): Money {
    const tier = order.customer.membership.tier;
    const rate = tier.discountRate;
    const discount = order.subtotal.multiply(rate);
    return order.subtotal.subtract(discount);
  }
}
```

`CheckoutService` knows `Order` has `customer`, `customer` has `membership`, `membership` has `tier`, and `tier` has `discountRate`. If the membership policy changes its calculation or tier data moves to a different source, `CheckoutService` is impacted.

One improvement is having `Order` provide behavior in business terms:

```ts
class Order {
  constructor(
    private readonly subtotal: Money,
    private readonly customer: Customer,
  ) {}

  totalAfterMembershipDiscount(): Money {
    const discount = this.customer.discountFor(this.subtotal);
    return this.subtotal.subtract(discount);
  }
}

class Customer {
  constructor(private readonly membership: Membership) {}

  discountFor(amount: Money): Money {
    return this.membership.discountFor(amount);
  }
}

class Membership {
  constructor(private readonly policy: MembershipPolicy) {}

  discountFor(amount: Money): Money {
    return this.policy.discountFor(amount);
  }
}

interface MembershipPolicy {
  discountFor(amount: Money): Money;
}
```

Now `CheckoutService` can call `order.totalAfterMembershipDiscount()`. Each object collaborates only with the direct object it owns or receives. `Membership` can change how tiers are stored or how the policy is implemented without exposing that structure outside.

In a real design, you must decide whether `Order` or a domain service owns the total-calculation rule. The example above illustrates moving responsibility; it does not imply every operation belongs on an entity. Place behavior where sufficient data exists and business responsibility aligns.

## 6. Combining the Law of Demeter with Encapsulation

Encapsulation protects internal state and decisions by exposing a controlled surface. LoD adds a specific question: when using that surface, must the caller continue digging into objects it does not own?

An object can have many public getters yet still have weak encapsulation if those getters continually return internal objects for callers to drive themselves. For example:

```ts
const account = customer.getAccount();
const status = account.getSubscription().getStatus();
```

If the caller only needs to know whether the customer currently has an active service, a contract like `customer.hasActiveSubscription()` better hides the account and subscription structure.

```ts
class Customer {
  constructor(private readonly account: Account) {}

  hasActiveSubscription(): boolean {
    return this.account.hasActiveSubscription();
  }
}
```

The new method directly expresses the caller's need. When `Account` changes how subscriptions are represented, `Customer` can adapt internally. Callers do not need to change alongside that structure.

Do not turn every getter into a new business method solely to obey a formal rule. Keep APIs small, express intent, and avoid exposing internal objects when callers do not need to manage them.

## 7. Combining with Dependency Inversion and Dependency Injection

The Law of Demeter focuses on which objects a method is permitted to collaborate with directly. The Dependency Inversion Principle focuses on dependency direction: high-level policies should depend on appropriate abstractions, while implementation details fulfill those abstractions. Dependency Injection is how implementations are supplied from outside.

The three ideas reinforce one another:

1. LoD encourages an object to request behavior from direct collaborators.
2. Encapsulation keeps internal structure and rules behind meaningful APIs.
3. DIP/DI allow collaborators to be described by abstractions and supplied from a composition root.

For example, a notification service needs only a receipt-sending port:

```ts
interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}

class OrderApplicationService {
  constructor(private readonly receiptSender: ReceiptSender) {}

  async complete(order: Order): Promise<void> {
    const receipt = order.createReceipt();
    await this.receiptSender.send(receipt);
  }
}
```

`OrderApplicationService` collaborates directly with `Order` and `ReceiptSender`. It does not traverse `order.customer.profile.emailSettings.smtpClient`. The concrete adapter for `ReceiptSender` manages the email provider, while the application supplies the implementation via constructor injection.

Creating an interface does not automatically satisfy LoD. If an interface returns a large object graph or forces callers to control internal details, required knowledge remains high. Abstractions must express the exact capability consumers need.

## 8. When Is Method Chaining Reasonable?

LoD is often misunderstood as "never call multiple methods in sequence" or "a line may contain only one dot." That interpretation is overly mechanical. What should be avoided is navigating through intermediate objects to use internal details of distant objects.

Cases where method chaining can be reasonable include:

- **Fluent interfaces or builders:** each method returns the same builder to configure an object before building.
- **Pipelines over stable abstractions:** operation chains are an intentional public API designed for composition, such as streams or query builders.
- **Immutable value objects:** accessing fields or methods of a value like `Money`, `DateRange`, or `Coordinates` when that value is part of the published contract.
- **Local data structures:** operating on collections or objects created and controlled by the method itself.

Builder example:

```ts
const request = HttpRequestBuilder
  .create()
  .withMethod("POST")
  .withHeader("content-type", "application/json")
  .withBody(payload)
  .build();
```

This chain is an intentional API; subsequent calls act on the same builder. It does not require the caller to know the internal objects of another business object.

A case requiring judgment:

```ts
const city = order.getCustomer().getAddress().getCity();
```

If the caller only needs the delivery destination, `order.deliveryAddress()` or `order.deliveryCity()` may be used depending on the contract. If `Address` is an intentionally published immutable value object, `order.deliveryAddress().city` can also be an acceptable design. The decision depends on ownership, return-type stability, and how much knowledge callers must maintain.

## 9. Avoiding Extreme "Tell, Don't Ask"

LoD is often mentioned alongside *Tell, Don't Ask*: instead of pulling out internal data and deciding how an object should act, ask the object to perform behavior it owns. However, not every data query is wrong.

There are cases where callers genuinely need data for display, reporting, or making decisions at an orchestration layer. For example, a controller may receive a DTO containing `displayName`, `status`, and `total` to render a UI. If the DTO is read data designed for that purpose, accessing its fields does not necessarily violate the spirit of LoD.

What is concerning is when a component queries deep into the business model and executes rules belonging to internal objects itself. That approach scatters logic, leaks structure, and forces multiple places to understand the same invariant.

Distinguish between:

- **Reading data for presentation:** typically appropriate with clearly designed DTOs or read models.
- **Reading internal state to make business decisions:** consider moving the decision to the object or module owning the rule.
- **Driving multiple nested objects:** typically a sign to revisit responsibility boundaries.
- **Orchestrating high-level collaborators:** can be a valid application service responsibility, provided it does not need to know each collaborator's internal details.

## 10. Testing Designs That Follow the Spirit of LoD

Tests can reveal how heavily one component depends on another's internal structure.

### 10.1. Testing Behavior Across Contracts

When testing `OrderApplicationService`, replace `ReceiptSender` with a fake and verify that the service sends the right receipt. There is no need to construct an entire account, profile, email settings, and SMTP client hierarchy if the use case only needs a receipt-sending contract.

```ts
const sent: Receipt[] = [];

const fakeSender: ReceiptSender = {
  async send(receipt) {
    sent.push(receipt);
  },
};

const service = new OrderApplicationService(fakeSender);
await service.complete(order);

assert.equal(sent.length, 1);
assert.equal(sent[0].orderId, order.id);
```

Tests focus on observable outcomes. If an internal change inside `Order` forces application service tests to rebuild layers of mock objects, that can signal the contract is leaking structure.

### 10.2. Testing Modules and Architecture Boundaries

Architecture rules or static analysis can be used to detect unwanted imports, accesses to internal packages, or reverse dependencies. Some tools can also find long property access chains in critical areas of code.

Do not treat chain length as an automatic error in all cases. A valid builder can have many steps; a short chain can still expose sensitive details. Static analysis results should be evaluated against semantics and object ownership.

### 10.3. Testing Collaborator Contracts

Test implementations of `ReceiptSender` or `MembershipPolicy` separately to confirm adapters honor the contract. When swapping providers, caller business tests can stay untouched as long as the contract remains unchanged.

## 11. Signs Worth Reviewing in Code

When reviewing a change, watch for these signs:

- A method calls `getX().getY().getZ()` to access the state of a distant object.
- Multiple modules repeat the same access path into an object graph.
- Callers need to know how an object stores data or manages its collaborators.
- Changing an internal field forces many callers to update too.
- Caller unit tests must build multiple layers of objects just to test a simple behavior.
- An application service executes business rules belonging to a domain object or another module.
- A public interface returns third-party library implementations or internal structures.

These signs are not automatic proof of a defect. Ask whether the caller truly needs to know that detail to perform its responsibility and who ought to own the corresponding behavior.

## 12. Process for Applying the Law of Demeter During Refactoring

When encountering a deep access chain or a caller that knows too much, follow these steps:

1. **Identify business intent:** what does the caller genuinely want to know or request? Name it in the language of the use case.
2. **Find the owner of information and rules:** determine which object or module has enough data and responsibility to answer.
3. **Design an intent-driven API:** create a small method or contract such as `discountRate()`, `hasActiveSubscription()`, or `seatLabel()`.
4. **Move navigation inside:** let the owning object coordinate with its direct collaborators.
5. **Hide unnecessary details:** reduce getters or return types that expose internal structure; use DTOs/value objects when data must be published intentionally.
6. **Keep dependencies replaceable:** if a collaborator is infrastructure or an external service, define an abstraction and supply it via dependency injection.
7. **Test behavior and contracts:** verify business outcomes, errors, and side effects; test adapters at their boundary.
8. **Evaluate indirection cost:** ensure the new API reflects real responsibility and avoid creating pointless forwarding methods.

Refactoring should proceed in small steps to preserve observable behavior. Before removing an old API already in use, migrate callers and verify consumers are using the new contract.

## 13. Counterproductive Ways of Applying LoD

**Counting dots instead of checking relationships:** banning every call chain can make APIs awkward without solving real coupling. Check whether the caller is reaching through intermediate objects to control a distant one.

**Creating forwarding methods for every attribute:** if every getter is replaced by a method that simply returns another object's getter verbatim, the structure remains exposed across multiple layers. New methods should express a meaningful capability or intent.

**Pushing all behavior into domain entities:** an entity does not need to manage HTTP clients, send emails, or read configuration files. Behavior belongs where the rules are owned; application services can orchestrate infrastructure ports through contracts.

**Hiding needed data from read models:** controllers or reports may need data for presentation. Clearly designed DTOs can supply necessary data without forcing callers to traverse the domain object graph.

**Creating overly broad abstractions:** an interface that returns many internal objects or forces callers to invoke many detailed steps still preserves high knowledge coupling. Design contracts around the caller's specific needs.

**Treating LoD as an absolute rule:** fluent APIs, builders, collections, and value objects naturally use method chaining. Apply LoD based on semantics, ownership, and contract stability.

## 14. Self-Assessment Checklist

When reviewing a method or module, ask yourself:

- Which objects is the method calling: itself, direct parameters, objects it created, or direct collaborators?
- Is it walking a chain of objects to retrieve information or drive a distant object?
- Does the caller need to know the internal structure of intermediate objects?
- Can the access chain be replaced by a behavior named after business intent?
- Which object owns the relevant data and invariants?
- Is the return type an intentionally published value object or DTO?
- Does the API hide implementation details that callers do not need to know?
- Can caller tests use fakes at the boundary without building the entire object graph?
- Am I adding classes or forwarding methods that bring no clear responsibility?

## 15. Conclusion

The Principle of Least Knowledge guides each component to hold only the knowledge required to fulfill its responsibility. The Law of Demeter turns that guidance into how calls are structured: collaborate with yourself, direct parameters, created objects, and direct collaborators; avoid reaching deep through intermediaries to manipulate the internal structure of distant objects.

Combining LoD with encapsulation, meaningful contracts, Dependency Inversion, and dependency injection reduces coupling to object graph structures. Changes to how internal objects are stored or organized can be handled at the owning boundary while callers continue using stable behavior. Apply the guideline according to semantics and collaboration intent, without turning it into dot-counting in source code.
