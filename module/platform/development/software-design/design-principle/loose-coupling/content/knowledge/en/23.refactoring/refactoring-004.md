# Narrowing Interfaces and Grouping Consumer Needs

## Lesson Objectives

A large interface often begins with the intention of reuse: gathering many related operations into one place for all components to call. Yet when different consumers need different subsets, that interface forces them to depend on methods, data types, and changes they never use. A change meant for one group of consumers can force other groups to recompile, update mocks, or implement methods meaningless to them.

The Interface Segregation Principle (ISP) encourages designing small, highly cohesive interfaces tailored to specific groups of consumer needs. Narrowing interfaces lets consumers depend strictly on the behavior they require while allowing implementations to provide multiple capabilities via composition.

In Loose Coupling design, grouping needs should be driven by responsibilities and reasons to change, not merely by counting methods. After this lesson, you will be able to:

- Recognize fat interfaces and signs that consumers are forced to depend on unused methods.
- Distinguish role/capability interfaces from arbitrary per-class interfaces.
- Group methods by consumer purpose, data, and reasons to change.
- Refactor a large interface into small contracts and compose capabilities.
- Apply ISP with Java, constructor injection, and Spring.
- Plan backward-compatible migrations and test each consumer group.

## 1. Why large interfaces create coupling

An interface is a contract relied upon by both consumers and implementations. If a contract bundles many operations for multiple consumer groups, each consumer can become bound to its entire surface.

For example, an office machine:

```java
public interface OfficeMachine {
    void print(Document document);
    void scan(Document document);
    void fax(Document document);
}
```

A basic printer can only print, yet if forced to implement `OfficeMachine`, it may have to throw `UnsupportedOperationException` for `scan()` and `fax()`, or leave those two methods empty. A consumer that only wants to print must also depend on a contract containing scan and fax.

```java
public final class BasicPrinter implements OfficeMachine {
    @Override
    public void print(Document document) {
        // Print document.
    }

    @Override
    public void scan(Document document) {
        throw new UnsupportedOperationException("Scanning is unavailable");
    }

    @Override
    public void fax(Document document) {
        throw new UnsupportedOperationException("Fax is unavailable");
    }
}
```

This design shows signs that the interface does not reflect the actual capabilities of implementations. It also forces consumers to know an API broader than their needs.

### 1.1. Types of coupling caused by fat interfaces

- **Compile-time coupling:** consumers are affected when unrelated methods or data types in the interface change.
- **Implementation coupling:** classes must implement unsupported or meaningless methods.
- **Test coupling:** mocks/fakes must supply many behaviors even when a test uses only one part.
- **Semantic coupling:** one interface bundles responsibilities that have different reasons to change.
- **Release coupling:** multiple consumer groups must coordinate version upgrades even when the contract they use did not change.

### 1.2. Signs an interface is too broad

- Multiple implementations have methods throwing `UnsupportedOperationException` or returning dummy results.
- Consumers typically call only one or two methods of a large interface.
- Changing one method forces multiple unrelated consumers to edit code or recompile.
- Methods belong to different capabilities or different user groups.
- Mocks of the interface require configuring many behaviors unrelated to the test.
- Generic interface names such as `Manager`, `Service`, or `Helper` housing distinct groups of operations.

An interface with many methods is not automatically wrong. If all methods serve a single cohesive role and consumers genuinely need them as a unit, keeping them together can make sense.

## 2. Interface Segregation Principle

ISP is one of the SOLID principles. Its core idea: no client should be forced to depend on methods it does not use.

Here, a *client* is a component using the interface—not necessarily an end user or an HTTP client application. Interfaces should be designed from the client's needs and the collaboration role it requires.

### 2.1. From composite interface to role interfaces

Replace `OfficeMachine` with distinct capabilities:

```java
public interface Printer {
    void print(Document document);
}

public interface Scanner {
    ScannedDocument scan(Document document);
}

public interface Fax {
    void sendFax(FaxNumber destination, Document document);
}
```

Implementations implement only the capabilities they support:

```java
public final class BasicPrinter implements Printer {
    @Override
    public void print(Document document) {
        // Print document.
    }
}

public final class MultiFunctionMachine implements Printer, Scanner, Fax {
    @Override
    public void print(Document document) {
        // Print document.
    }

    @Override
    public ScannedDocument scan(Document document) {
        // Scan document.
        return new ScannedDocument(document.name());
    }

    @Override
    public void sendFax(FaxNumber destination, Document document) {
        // Send fax.
    }
}
```

Print consumers only need `Printer`; scan consumers only need `Scanner`. A multi-function machine can implement all three interfaces without forcing every other implementation to do so.

### 2.2. Dependency diagram before and after

```mermaid
flowchart TD
    subgraph Before[Composite interface]
        C1[Print Client] --> O[OfficeMachine]
        C2[Scan Client] --> O
        C3[Fax Client] --> O
        B -.implements.-> O
        M -.implements.-> O
    end
```

After splitting:

```mermaid
flowchart TD
    PC[Print Client] --> P[Printer]
    SC[Scan Client] --> S[Scanner]
    FC[Fax Client] --> F[Fax]
    BP[Basic Printer] --> P
    MM[Multi-function Machine] --> P
    MM --> S
    MM --> F
```

Each client sees only the contract it requires. One implementation can provide multiple capabilities by implementing multiple small interfaces.

## 3. Split interfaces by consumer need groups

Do not split methods mechanically into one interface per method. Look for groups of operations that a consumer or group of consumers actually uses together.

For example, a customer system has these need groups:

- Billing needs legal name, tax details, and billing address.
- Shipping needs recipient, delivery address, and delivery instructions.
- Support needs account status and support tier.
- Marketing needs segment and opt-in preferences.

A `CustomerService` interface might bundle all operations:

```java
public interface CustomerService {
    CustomerProfile findProfile(CustomerId id);
    BillingDetails getBillingDetails(CustomerId id);
    ShippingDetails getShippingDetails(CustomerId id);
    SupportProfile getSupportProfile(CustomerId id);
    MarketingPreferences getMarketingPreferences(CustomerId id);
    void updateBillingDetails(CustomerId id, BillingDetails details);
    void updateShippingDetails(CustomerId id, ShippingDetails details);
    void updateMarketingPreferences(CustomerId id, MarketingPreferences preferences);
}
```

The billing consumer only needs `getBillingDetails()` and `updateBillingDetails()`, yet depends on shipping, support, and marketing operations. When the marketing team changes its contract, billing may have to recompile or update mocks even though it never uses that feature.

### 3.1. Split by role

```java
public interface BillingCustomerReader {
    BillingDetails getBillingDetails(CustomerId id);
}

public interface BillingCustomerWriter {
    void updateBillingDetails(CustomerId id, BillingDetails details);
}

public interface ShippingCustomerReader {
    ShippingDetails getShippingDetails(CustomerId id);
}

public interface ShippingCustomerWriter {
    void updateShippingDetails(CustomerId id, ShippingDetails details);
}

public interface SupportCustomerReader {
    SupportProfile getSupportProfile(CustomerId id);
}

public interface MarketingPreferences {
    MarketingPreferencesView getPreferences(CustomerId id);
    void updatePreferences(CustomerId id, MarketingPreferencesCommand command);
}
```

The billing consumer receives only the billing contract:

```java
public final class BillingService {
    private final BillingCustomerReader customers;

    public BillingService(BillingCustomerReader customers) {
        this.customers = customers;
    }

    public InvoiceDraft prepareInvoice(CustomerId customerId) {
        BillingDetails details = customers.getBillingDetails(customerId);
        return InvoiceDraft.from(details);
    }
}
```

Here interfaces are grouped by consumer needs and responsibilities. Billing knows nothing about marketing or shipping operations.

### 3.2. Split by capability or by consumer?

Two common approaches can be combined:

- **Capability interface:** describes a meaningful capability, such as `Printer`, `RefundablePayment`, or `AddressValidator`.
- **Consumer-oriented interface:** describes the set of operations needed by a consumer group, such as `BillingCustomerReader` or `OrderFulfillmentPort`.

One capability can be used by many consumers. One consumer can need multiple capabilities. Group methods when they form a stable role without forcing all consumers onto a single composite interface.

### 3.3. You do not need a separate interface per consumer

If two consumers share the same needs, semantics, and reasons to change, they can share a small interface. Creating `BillingReaderForInvoice`, `BillingReaderForRefund`, and `BillingReaderForReport` when all three need the exact same stable read contract can multiply types without reducing coupling.

Split when needs, permissions, semantics, or change cadences differ. Keep shared when they truly share the same role.

## 4. Small interfaces need cohesion

A small interface is not automatically a good interface. If unrelated methods are split into single-method interfaces just to lower method counts, consumers must inject too many dependencies and collaboration becomes hard to follow.

Example of mechanical over-splitting to avoid:

```java
public interface OrderIdReader {
    OrderId getOrderId();
}

public interface OrderTotalReader {
    Money getTotal();
}

public interface OrderStatusReader {
    OrderStatus getStatus();
}
```

If a consumer needs all three pieces as a consistent snapshot of an order, single-method interfaces can fragment the API. An `OrderSummaryReader` contract may be more appropriate:

```java
public interface OrderSummaryReader {
    OrderSummary getSummary(OrderId orderId);
}
```

An interface should group operations sharing the same purpose, consumer role, or invariants. Small size is a consequence of cohesion, not an independent goal.

## 5. Avoid forcing implementations to support nonexistent behavior

A practical reason to apply ISP is eliminating dummy methods or exceptions that exist solely to satisfy an overly broad interface.

### 5.1. Do not use no-ops to mask missing capabilities

```java
public final class ReadOnlyRepository implements CustomerRepository {
    @Override
    public Customer find(CustomerId id) {
        // Read data.
        return load(id);
    }

    @Override
    public void save(Customer customer) {
        // Do nothing.
    }
}
```

If an implementation is read-only, a no-op `save()` can mislead callers into thinking data was persisted. If it throws an exception, callers must handle a method required by the contract yet unsupported by the implementation.

### 5.2. Separate read and write capabilities

```java
public interface CustomerReader {
    Optional<Customer> find(CustomerId id);
}

public interface CustomerWriter {
    void save(Customer customer);
}
```

Read-only adapters implement only `CustomerReader`. Write-capable adapters implement `CustomerWriter`. Read-only consumers no longer depend on write operations.

Splitting reads and writes can suit CQRS or distinct adapters, but should not be done merely because there are two methods. If every consumer always needs reading and writing as a unit with shared semantics, a small repository interface can still make sense.

## 6. Combine multiple interfaces through composition

A use case may require several capabilities. Instead of creating one giant interface for all consumers, inject the small interfaces the use case genuinely needs.

```java
public final class OrderFulfillmentService {
    private final OrderReader orders;
    private final InventoryReservation inventory;
    private final ShipmentCreator shipments;

    public OrderFulfillmentService(
            OrderReader orders,
            InventoryReservation inventory,
            ShipmentCreator shipments) {
        this.orders = orders;
        this.inventory = inventory;
        this.shipments = shipments;
    }

    public Shipment fulfill(OrderId orderId) {
        Order order = orders.getRequired(orderId);
        inventory.reserve(order.items());
        return shipments.createFor(order);
    }
}
```

Each dependency represents one capability. The service orchestrates them within the use case. Implementations can reside in separate adapters or in a single class implementing multiple interfaces.

### 6.1. One implementation can implement multiple role interfaces

```java
public final class JpaCustomerAdapter
        implements BillingCustomerReader,
                   ShippingCustomerReader,
                   CustomerWriter {

    // One implementation can share internal persistence.
}
```

You do not need a physical class per interface if they belong to the same adapter and lifecycle. ISP governs the contracts consumers see, not forcing the number of implementation classes to equal the number of interfaces.

### 6.2. Composition does not mean consumers assemble arbitrarily

Composition should be decided where orchestration belongs, such as an application service or composition root. If every consumer must locate several adapters and wire them itself, the system may simply shift complexity from the interface onto consumers.

## 7. Constructor injection and Spring

Dependency Injection ensures consumers receive only the interfaces they need. Spring can register an implementation that implements one or more role interfaces and inject them into constructors.

### 7.1. Registering implementations

```java
@Repository
public class JpaCustomerAdapter
        implements BillingCustomerReader,
                   ShippingCustomerReader,
                   CustomerWriter {

    @Override
    public BillingDetails getBillingDetails(CustomerId id) {
        // Read billing projection.
        return loadBillingDetails(id);
    }

    @Override
    public ShippingDetails getShippingDetails(CustomerId id) {
        // Read shipping projection.
        return loadShippingDetails(id);
    }

    @Override
    public void save(Customer customer) {
        // Save customer.
    }
}
```

The billing consumer requests only `BillingCustomerReader`:

```java
@Service
public class BillingService {
    private final BillingCustomerReader customers;

    public BillingService(BillingCustomerReader customers) {
        this.customers = customers;
    }
}
```

Spring locates a bean assignable to that interface. `BillingService` does not need to know the adapter also implements shipping or writer capabilities.

### 7.2. When multiple implementations exist

If multiple beans implement the same interface, select the implementation via `@Qualifier`, `@Primary`, or a resolver with clear responsibility. Do not widen the interface just to distinguish implementations.

```java
public BillingService(
        @Qualifier("primaryCustomerReader") BillingCustomerReader customers) {
    this.customers = customers;
}
```

Qualifiers solve bean selection during composition. They do not replace contract design and should not become a mechanism for consumers to access the entire application context.

## 8. Narrowing interfaces and encapsulation

A small interface can improve implementation hiding because consumers see only published operations. However, data types inside signatures must also be controlled.

For example, `BillingCustomerReader` should not return a JPA entity containing lazy relationships, persistence annotations, and full customer state if the consumer only needs billing details.

```java
public record BillingDetails(
    String legalName,
    TaxIdentifier taxIdentifier,
    PostalAddress billingAddress
) {}

public interface BillingCustomerReader {
    BillingDetails getBillingDetails(CustomerId id);
}
```

The contract returns data matching billing's needs. The adapter maps the entity/database model to `BillingDetails`.

### 8.1. Do not let implementation types leak through interfaces

Avoid signatures such as:

```java
public interface CustomerReader {
    JpaCustomerEntity find(CustomerId id);
}
```

Consumers remain coupled to the persistence implementation even though the interface looks like an abstraction. Return domain values, DTOs, or contract types designed for the consumer.

### 8.2. Distinguish consumer-oriented DTOs from duplicated domain models

Do not duplicate an entire domain entity into multiple DTOs if semantics are identical. However, a consumer-oriented projection is reasonable when field groups, permissions, lifecycles, or reasons to change differ.

Ask:

- What information does the consumer actually need?
- Do these fields share semantics and ownership?
- Should a change to one field affect all consumers?
- Does the returned data expose internal state or persistence relationships?

## 9. Refactor a large interface step by step

You do not need to rewrite every implementation at once. Contracts can be narrowed along a controlled path.

### Step 1: List consumers and actually used methods

Find where the interface is injected, where methods are called, and all implementations. Categorize consumers by capability or use case. Do not rely solely on class names.

### Step 2: Group cohesive needs

Form groups by purpose and reason to change—for instance, billing reader, shipping reader, and customer writer. Check whether methods within each group always belong together.

### Step 3: Create narrow interfaces

Name them by role or business capability. Keep method signatures minimal and avoid leaking implementation types.

### Step 4: Have implementations support the appropriate capabilities

One adapter can implement multiple interfaces. Implementations do not need separate classes if capabilities share data and lifecycle.

### Step 5: Migrate consumers to narrow dependencies

Change constructor parameters from the composite interface to the role interface each consumer actually needs. Keep use case behavior unchanged.

### Step 6: Update tests and fakes

Mocks/fakes only need to implement the new contract. Remove dummy methods or unrelated stubs. Add contract tests for implementations.

### Step 7: Handle backward compatibility

If the old interface is a public API used by multiple modules or external clients, do not delete it immediately. Keep a facade/adapter during a transition phase and mark deprecation per versioning policy.

### Step 8: Remove the old contract once consumers migrate

After checking usage and completing the migration release, remove the legacy interface or narrow its role. Avoid maintaining two APIs long-term if their semantics become unclear.

## 10. Migration example: from OrderOperations to role interfaces

### 10.1. Before refactoring

```java
public interface OrderOperations {
    Order get(OrderId id);
    void save(Order order);
    void cancel(OrderId id, CancellationReason reason);
    Invoice createInvoice(OrderId id);
    Shipment createShipment(OrderId id);
    List<Order> findOverdue(Instant before);
}
```

Consumers have different needs:

- `OrderQueryController` only reads orders.
- `OrderCommandService` updates and cancels orders.
- `BillingService` creates invoices.
- `ShippingService` creates shipments.
- `OverdueOrderJob` finds overdue orders.

A change in a billing method can cause compile-time impacts on consumers that only read orders.

### 10.2. After refactoring

```java
public interface OrderReader {
    Order get(OrderId id);
}

public interface OrderWriter {
    void save(Order order);
}

public interface OrderCancellation {
    void cancel(OrderId id, CancellationReason reason);
}

public interface InvoiceCreator {
    Invoice createInvoice(OrderId id);
}

public interface ShipmentCreator {
    Shipment createShipment(OrderId id);
}

public interface OverdueOrderQuery {
    List<Order> findOverdue(Instant before);
}
```

Each consumer receives only what it needs:

```java
public final class OrderQueryController {
    private final OrderReader orders;

    public OrderQueryController(OrderReader orders) {
        this.orders = orders;
    }
}

public final class BillingService {
    private final InvoiceCreator invoices;

    public BillingService(InvoiceCreator invoices) {
        this.invoices = invoices;
    }
}
```

Interfaces are named by role. If `OrderReader` and `OverdueOrderQuery` share ownership and stable read semantics, the team can decide to combine them into `OrderQueries`. There is no rule that every method must stand alone.

## 11. API compatibility and change management

Narrowing an interface can be a breaking change if external consumers implement or call the old interface. Determine usage scope before editing.

### 11.1. Add new interfaces first

You can introduce new role interfaces and have existing implementations implement both old and new interfaces. Then migrate internal consumers incrementally.

```java
public interface OrderReader {
    Order get(OrderId id);
}

@Deprecated
public interface OrderOperations extends OrderReader {
    void save(Order order);
    void cancel(OrderId id, CancellationReason reason);
    Invoice createInvoice(OrderId id);
    Shipment createShipment(OrderId id);
    List<Order> findOverdue(Instant before);
}
```

This is merely a transitional example. In practice, the old interface may extend several new role interfaces, or an adapter may wrap the implementation. Choose an approach that avoids accidentally forcing new consumers back onto the full legacy API.

### 11.2. Avoid keeping transitional facades too long

A transitional facade can be helpful for one or two releases. However, if all new consumers still inject the old interface, separation will never finish. Establish a migration plan, usage checks, and a removal timeline.

### 11.3. Semantic compatibility matters more than compile compatibility

Two interfaces with identical method signatures but different semantics are not compatible contracts. For instance, if `save()` previously committed immediately yet after refactoring only enqueues a command, callers can misinterpret the outcome.

When splitting interfaces, preserve clear semantics regarding transactions, errors, ordering, authorization, and consistency. Reducing method count must not unintentionally alter collaboration meaning.

## 12. Testing narrowed interfaces

After refactoring, verify that consumers depend only on the right roles and implementations preserve each contract's semantics.

### 12.1. Unit test consumers with small fakes

```java
class BillingServiceTest {
    @Test
    void preparesInvoiceFromBillingDetails() {
        BillingCustomerReader reader = id -> new BillingDetails(
            "Example Company",
            new TaxIdentifier("TAX-001"),
            sampleAddress()
        );

        BillingService service = new BillingService(reader);

        InvoiceDraft draft = service.prepareInvoice(new CustomerId("C-10"));

        assertEquals("Example Company", draft.legalName());
    }
}
```

The fake implements only the contract `BillingService` needs. The test does not have to create a bloated object containing marketing, shipping, or support methods.

### 12.2. Contract tests for multiple implementations

If multiple adapters implement `OrderReader`, share a contract test suite to verify:

- returning the correct order when it exists;
- representing not-found consistently;
- not leaking persistence entities;
- handling infrastructure errors per defined semantics;
- enforcing authorization rules if that is the port's responsibility.

### 12.3. Architecture tests

Add rules verifying consumers no longer depend on the composite interface or concrete implementations. For instance, the billing module may only depend on `BillingCustomerReader` and related contract types, not import `JpaCustomerAdapter`.

### 12.4. Compatibility tests

If preserving the old interface during migration, test both the transitional facade/adapter and the new role interfaces. When removing the legacy API, run compilation tests across all registered library consumers.

## 13. When should you stop narrowing?

ISP does not demand making interfaces as tiny as possible. Over-splitting can create meaningless abstractions, multiply consumer dependencies, and force simple changes through many types.

Keep an interface unified when:

- the methods together describe a single stable capability or role;
- most consumers require the methods as a group;
- the methods share the same lifecycle, consistency, or authorization boundary;
- the methods share the same reason to change;
- splitting would force consumers to assemble multiple objects without reducing real dependencies.

For example, `Transaction` may provide `commit()` and `rollback()` as a tightly paired set of operations with shared semantics. Splitting each method into an independent dependency could lose context and make invariants harder to protect.

### 13.1. Be careful with single-method interfaces

Single-method functional interfaces are very helpful when describing a replaceable behavior. However, do not turn every getter or single operation into an interface just to achieve a low method count. A new type should create a meaningful boundary or replaceability.

### 13.2. Group by stable needs, not temporary screens

If every UI screen gets its own interface despite sharing one business capability, the backend may become coupled to frontend layouts. Group by use cases/capabilities and stable contracts; create dedicated projections when semantics or access permissions genuinely differ.

## 14. Common mistakes

- **Splitting every method into its own interface:** fragments the API and increases the number of dependencies to wire.
- **Splitting by implementation class:** the interface becomes an alias for the class rather than a consumer contract.
- **Keeping one composite interface for wiring convenience:** consumers continue depending on unused methods.
- **Using default methods to mask unsupported capabilities:** implementations may inherit default behavior with wrong semantics.
- **Throwing `UnsupportedOperationException` for mandatory methods:** shows the interface does not reflect real implementation capabilities.
- **Returning entities or vendor types:** consumers remain coupled to persistence/provider details despite a small interface.
- **Creating separate DTOs for every consumer:** duplicates the same concept and lets invariants drift apart.
- **Splitting by team name or screen:** boundaries shift with org charts or UI instead of capabilities and business reasons.
- **Ignoring lifecycle and consistency:** splitting methods that require one transaction into separate independent dependencies.
- **Injecting many interfaces without clear orchestration:** consumers end up assembling a workflow that belongs in an application service.
- **Keeping transitional facades indefinitely:** new consumers keep using the broad contract and migration never completes.
- **Testing only compilation:** fails to verify the semantics of role interfaces and adapters.

## 15. Process for evaluating and narrowing interfaces

1. **List consumers:** find every component using the interface and record which methods each consumer actually calls.
2. **Group consumers by role:** categorize by capability, use case, access permissions, and reasons to change.
3. **Identify unrelated methods:** find methods consumers do not need or implementations cannot meaningfully support.
4. **Check cohesion:** determine which methods require shared consistency, lifecycle, authorization, or transactions.
5. **Design role interfaces:** name by need/capability, use appropriate data types, and keep semantics clear.
6. **Separate data contracts:** prevent persistence entities or vendor types from leaking across the boundary if consumers do not need them.
7. **Let implementations supply capabilities:** use multiple interface implementation or adapter composition depending on responsibility.
8. **Migrate consumers via constructor injection:** each consumer receives only its required role interface.
9. **Test and observe:** unit tests, contract tests, architecture tests, and dependency graph checks.
10. **Manage migration:** keep time-boxed facades if public APIs need compatibility, then remove once consumers migrate.
11. **Re-evaluate after changes:** confirm unnecessary dependencies and cascading edit scope have decreased.

## 16. Self-assessment checklist

- [ ] Does the interface have multiple method groups serving different consumers?
- [ ] Are consumers depending on methods they do not use?
- [ ] Do any implementations have to no-op or throw unsupported exceptions?
- [ ] Have methods been grouped by capability, use case, and reasons to change?
- [ ] Do the small interfaces have clear cohesion and semantics?
- [ ] Have you avoided creating one interface per method or per implementation?
- [ ] Do contracts avoid exposing persistence entities, vendor SDKs, or internal state?
- [ ] Can implementations provide multiple capabilities without forcing consumers to depend on all of them?
- [ ] Do consumers receive narrow dependencies via constructor/method injection?
- [ ] Does Spring wiring select beans explicitly when multiple implementations exist?
- [ ] Are transactions, authorization, consistency, and lifecycles preserved when splitting?
- [ ] Is there a backward-compatibility plan and removal deadline for the old interface?
- [ ] Do tests cover each role interface, consumer, and adapter?

## 17. Conclusion

Narrowing interfaces ensures consumers depend only on required behaviors and lets implementations express the exact capabilities they support. Start from consumer needs, group methods sharing roles and reasons to change, and design small cohesive contracts. One implementation can implement multiple interfaces; consumers receive only what they need via dependency injection. Avoid fragmenting interfaces method-by-method or creating separate contracts for every class. The goal of ISP is reducing unnecessary coupling while preserving meaningful behavior groups, clear semantics, and stable collaboration.
