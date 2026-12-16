# Restricting Access to Internal State and Structure

## Objectives

A software component needs to retain control over the data and rules it owns. If other components can directly read, write, or depend on how data is stored internally, an implementation change may force many places to update as well. Even when source code is split into multiple classes, exposing internal state and structure still creates tight coupling.

**Information hiding** is a design principle in which a component keeps change-prone decisions and details concealed, publishing only what outsiders need to collaborate. **Encapsulation** supports this principle by bundling data together with the behavior that manages it while controlling how outsiders access them.

In loosely coupled design, restricting access helps a component protect its invariants, change its implementation within its own boundary, and maintain a stable collaboration contract. This lesson shows how to decide what to expose, how to avoid leaking state through mutable references, and how to test access boundaries.

After this lesson, you will be able to:

- Distinguish a public interface from internal state and structure.
- Explain why other components should not directly modify data owned by another component.
- Design methods and data types that protect invariants.
- Identify cases where getters, collections, DTOs, or ORM objects leak implementation details.
- Evaluate boundaries using change scenarios and contract tests.

## 1. Information Hiding Protects Change-Prone Design Decisions

Every component has decisions that consumers do not need to know. For example, a shopping cart might store line items in an `ArrayList`, a map keyed by product ID, or another optimized structure. Callers only need to add items, remove items, and retrieve the total. If callers depend directly on the internal list, changing the storage structure affects all consumers.

A good boundary distinguishes:

- **Public contract:** the operations, data types, and guarantees that consumers are permitted to rely on.
- **Internal state:** the data owned by the component, which it is responsible for keeping consistent.
- **Implementation structure:** storage mechanisms, algorithms, libraries, processing order, or internal coordination mechanisms.

For instance, `ShoppingCart` can expose `addItem`, `removeItem`, and `total`. It does not need to expose its internal list, caching strategy, or index structure. Callers use the cart's capabilities instead of manipulating how the cart is implemented.

Information hiding does not mean everything must be `private` or that every class needs an interface. The goal is to publish just what is needed for external callers to get work done while retaining the freedom to change internal decisions without breaking the contract.

## 2. Keeping Data and Data-Protection Rules in One Place

Encapsulation is meaningful when a component both owns state and controls valid changes to that state. If data is left public, callers can put the component into an unexpected state.

For example, a bank account must ensure a non-negative balance and disallow withdrawals exceeding available funds:

~~~java
class BankAccount {
    public Money balance;

    public void withdraw(Money amount) {
        balance = balance.subtract(amount);
    }
}
~~~

This code allows any caller to assign `balance` directly, including negative values. The `withdraw` method also fails to validate the amount. State-protection rules are not enforced consistently.

You can encapsulate state and provide meaningful behaviors:

~~~java
final class BankAccount {
    private Money balance;

    BankAccount(Money openingBalance) {
        if (openingBalance.isNegative()) {
            throw new IllegalArgumentException("Invalid opening balance");
        }
        this.balance = openingBalance;
    }

    Money balance() {
        return balance;
    }

    void deposit(Money amount) {
        requirePositive(amount);
        balance = balance.add(amount);
    }

    void withdraw(Money amount) {
        requirePositive(amount);
        if (balance.isLessThan(amount)) {
            throw new InsufficientFundsException();
        }
        balance = balance.subtract(amount);
    }

    private void requirePositive(Money amount) {
        if (amount == null || !amount.isPositive()) {
            throw new IllegalArgumentException("Amount must be greater than zero");
        }
    }
}
~~~

Outsiders can request deposits or withdrawals, but they cannot assign the balance directly. `BankAccount` is responsible for validating preconditions and maintaining its invariants.

This example assumes `Money` is an immutable value type. If `Money` could be mutated after being returned, the `balance()` method could also leak state. Therefore, when designing boundaries, examine the mutability of returned objects as well—not just field access modifiers.

## 3. Do Not Expose Mutable References

A common mistake is declaring a field `private` while returning the internal object or collection directly from a getter. Callers do not access the field directly, yet they can still modify data without going through the component's rules.

For example:

~~~java
final class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

Callers can run `order.lines().clear()` or add an invalid line. The `lines` field is `private`, yet state still leaks through the collection reference.

If `OrderLine` is immutable, you can return an unmodifiable view:

~~~java
public List<OrderLine> lines() {
    return List.copyOf(lines);
}
~~~

`List.copyOf` creates a list that cannot be modified through the returned reference. This is a shallow copy: if elements inside are mutable, callers can still mutate an element's state. Therefore, use immutable element types or make appropriate copies of individual elements.

If external code needs to modify the order, provide specific behaviors so the component can enforce rules:

~~~java
final class Order {
    private final List<OrderLine> lines = new ArrayList<>();

    public void addLine(ProductId productId, Quantity quantity) {
        if (quantity.isZeroOrNegative()) {
            throw new IllegalArgumentException("Invalid quantity");
        }

        lines.add(new OrderLine(productId, quantity));
    }

    public void removeLine(ProductId productId) {
        lines.removeIf(line -> line.productId().equals(productId));
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }
}
~~~

Callers express intent via `addLine` or `removeLine`. `Order` decides how to update the list and enforces order constraints.

Cases to watch out for:

| Exposure Pattern | Risk | Mitigation |
|---|---|---|
| Returning an internal collection | Callers add, remove, or sort elements directly | Return an unmodifiable copy or appropriate read-only view |
| Returning a mutable child object | Callers modify internal state through the child object | Use immutable types, copies, or controlled manipulation methods |
| Accepting a caller's collection and storing it directly | Callers continue mutating the data after passing it in | Copy the input or convert it to an immutable structure |
| Returning an internal array | Callers modify array elements | Return a copy of the array |
| Returning an ORM object or internal entity | Outsiders depend on persistence schema and lifecycle | Convert to a DTO or dedicated contract type |

## 4. Distinguishing Useful Getters from Structure-Leaking Getters

Not every getter violates information hiding. A value-reading method can be a sound part of the contract if the value is information outsiders need and does not allow mutating internal state.

For example, `order.total()` returning an immutable `Money` can be a clean contract. In contrast, `order.getInternalLineMap()` returns an internal map, making callers depend on the storage structure.

Evaluate getters with these questions:

- Does the return value belong to a public concept that consumers need?
- Is the return type stable if the implementation changes?
- Can callers modify the underlying data through the returned reference?
- Does exposing the entire structure force callers to know unnecessary details?
- Could a more meaningful query or behavior be exposed instead?

For example, rather than returning the entire list so callers can search for a product themselves, provide `contains(productId)` or `quantityOf(productId)`. The API should reflect consumer needs and keep internal structures under the owner's control.

Avoid the opposite extreme as well: do not create dozens of methods just to hide individual data fields. An immutable DTO with a public structure can be appropriate when its very purpose is data exchange. What matters is distinguishing internal models from data types designed as contracts.

## 5. Hiding Structure Enables Implementation Changes

Suppose the first version of a shopping cart stores lines in a list:

~~~java
final class ShoppingCart {
    private final List<CartLine> lines = new ArrayList<>();

    public void add(ProductId id, Quantity quantity) {
        // Validate and update line item
    }

    public Money total() {
        // Calculate total from line items
        return calculateTotal(lines);
    }
}
~~~

As the number of products grows, the team may need faster lookups by product ID and switch to a map:

~~~java
final class ShoppingCart {
    private final Map<ProductId, CartLine> lines = new HashMap<>();

    public void add(ProductId id, Quantity quantity) {
        // Validate and update line item by product ID
    }

    public Money total() {
        // Calculate total from map values
        return calculateTotal(lines.values());
    }
}
~~~

If external callers only use `add` and `total`, switching from a list to a map does not change the contract. If external callers previously received `List<CartLine>` and relied on ordering or storage representation, that change could force edits across many places.

This is the practical value of information hiding: a component can change its internal algorithm or data structure without broadcasting that change across the entire system.

However, if line-item ordering is a business requirement, the contract must explicitly publish that ordering. Information hiding must never be used to conceal behavior that consumers genuinely need to rely on. Keep contract semantics stable even when implementation structures change.

## 6. Publishing Data Types and APIs Around Collaboration Needs

A loosely coupled component should publish a contract expressing the capability consumers need. For example, an ordering service needs the ability to reserve stock; it does not need to know which database or tables the warehouse system uses.

~~~java
public interface InventoryPort {
    ReservationResult reserve(OrderItems items);
}
~~~

An adapter implements this contract and hides details of the warehouse system:

~~~java
final class WarehouseInventoryAdapter implements InventoryPort {
    private final WarehouseClient client;

    WarehouseInventoryAdapter(WarehouseClient client) {
        this.client = client;
    }

    @Override
    public ReservationResult reserve(OrderItems items) {
        WarehouseResponse response = client.createReservation(
            toWarehouseRequest(items)
        );

        return mapToReservationResult(response);
    }
}
~~~

The business component knows only `InventoryPort` and `ReservationResult`. `WarehouseClient`'s proprietary response structure stays inside the adapter.

This organization combines several principles:

- **Information hiding:** keep change-prone implementation decisions concealed.
- **Encapsulation:** control how state is read and modified.
- **Dependency Inversion:** point business policy and implementation details toward an appropriate contract.
- **Dependency injection:** supply the concrete adapter at application startup.

DI does not create information hiding on its own. If an interface exposes vendor-internal data types, the dependency still leaks through the contract. The contract must be designed around consumer needs.

## 7. Choosing Access Scopes That Match Boundaries

Programming languages provide multiple access levels, though exact usage depends on project structure. In Java, you can use `private`, package-private, `protected`, and `public` to express access scope.

| Access Level | Scope | When Appropriate |
|---|---|---|
| `private` | Within the declaring class | State and details only that class needs to manage |
| package-private | Classes within the same package | Controlled internal collaboration within a package |
| `protected` | Same package and subclasses per language rules | Intentional extension points for inheritance |
| `public` | Accessible outside the package per module rules | APIs or contracts meant to be published |

Do not use `protected` merely for convenient field access from subclasses. When subclasses depend on a parent class's internal structure, changing how state is stored can break the entire inheritance hierarchy. If behavior needs to be extensible, prefer methods designed as extension hooks or composition through clear contracts.

In large systems, boundaries can also be enforced at the module or package level. Exposing only necessary packages while keeping implementation types internal limits how many places can depend on details. Language access rules are a supporting tool; architecture must still define clearly which APIs count as stable contracts.

## 8. Distinguishing Information Hiding from Access Security

Information hiding in software design is primarily aimed at controlling dependencies and protecting state consistency. It does not replace user authentication and authorization mechanisms.

For example, a `private` `balance` field prevents external code from assigning the balance directly via field-access syntax. Yet that does not prove the current user has permission to view the balance or perform a transaction. User access permissions must be checked in the appropriate application layer or security service.

The two controls serve different purposes:

- **Encapsulation and information hiding:** restrict how code in other components interacts with internal state and structure.
- **Authentication and authorization:** verify the identity and permissions of a user or process when performing an action.

Do not expose secrets, sensitive data, or privileges in a public API merely because a field has been encapsulated. Likewise, never treat the `private` keyword as a security mechanism in place of permission checks at system boundaries.

## 9. Verifying Information-Hiding Boundaries

You can evaluate a component through the following steps:

1. List the state, structures, and implementation decisions the component owns.
2. Identify which operations outsiders genuinely need to complete their work.
3. Publish a contract with clear data types and semantics.
4. Check whether input values are stored by reference where callers can still mutate them.
5. Check whether output values expose mutable collections, arrays, or child objects.
6. Try changing the internal structure while keeping the contract intact; determine whether consumers must change.
7. Write tests for public behavior and the invariants that must be protected.

Quick evaluation questions:

| Question | Expected Outcome |
|---|---|
| Can outsiders modify internal state directly? | All state changes pass through controlled behaviors |
| Do getters return mutable references? | State is not leaked; use immutable values or appropriate copies |
| Does the API expose unnecessary storage structures? | Callers see only required concepts and behaviors |
| Can a list be replaced with a map without editing callers? | Yes, provided structure and ordering are not part of the public contract |
| Do callers depend on vendor-specific types? | Those details are isolated inside an adapter |
| Do invariant-protection rules live in one clear place? | The component owning the data also owns valid update behavior |

Unit tests should verify component behavior and invariants. Contract tests should verify that consumers can rely on the published API. Integration tests verify that adapters and external systems exchange data properly. When internal structures must change, contract tests can be re-run to prove the change did not alter published behavior.

## 10. Common Mistakes

**Only marking fields `private`.** If a getter returns a mutable object or internal collection, outsiders can still modify state. Trace reference paths, not just field modifiers.

**Exposing getters and setters for everything.** This style of API turns a component into a passive data bag, scattering business rules across call sites. Provide intent-revealing behaviors and protect invariants where the data is owned.

**Returning concrete implementation types.** If an API returns `ArrayList`, `HashMap`, or internal ORM entities, callers can end up depending on unnecessary details. Use contract types with appropriate semantics.

**Hiding information consumers actually need.** Hiding does not mean making an API awkward or forcing callers to make repeated calls to gather data. Publish necessary queries and behaviors with clear guarantees.

**Using interfaces that still expose internal models.** An interface does not reduce coupling if its signatures include vendor-specific types or persistence structures. Define contracts around business needs.

**Confusing encapsulation with user authorization.** Language access scopes do not replace authentication, authorization, or data-ownership checks at the application layer.

## Conclusion

Restricting access to internal state and structure helps each component protect its data, invariants, and implementation decisions. Publish contracts expressing the capabilities outsiders need, keep mutable references under control, use stable data types, and test behavior at boundaries. When internal structures can change while consumers continue working through the same contract, ripple effects shrink and maintainability improves.
