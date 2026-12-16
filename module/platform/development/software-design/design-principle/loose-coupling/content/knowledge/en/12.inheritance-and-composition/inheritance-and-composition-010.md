# Choosing Inheritance or Composition Based on Relationships and Change Needs

When a class needs to use another class's behavior, there are two common ways to organize it: **inheritance** and **composition**. Inheritance creates a relationship between a parent class and a subclass; composition builds an object by holding and coordinating collaborating objects. This choice directly affects coupling, adaptability, testability, and reuse.

Do not choose inheritance merely to avoid writing a few lines of code. Inheritance is appropriate when the subclass is genuinely a kind of the parent class and can substitute for it while preserving the behavioral contract. Composition is usually appropriate when a component needs to use a capability that can vary independently, needs to swap implementations, or coordinates multiple responsibilities.

In loose coupling design, the key question is: **is the relationship between two concepts genuinely "is-a", or does one object simply "have" or "use" another object's capability ("has-a"/"uses-a")?** Next, examine which parts are likely to change together and which parts need to be replaced independently.

## 1. Two Different Ways to Organize

### Inheritance: Extending an Existing Type

Class inheritance lets a subclass receive properties and behaviors from a parent class, then add or override part of that behavior. For example, if SavingsAccount is genuinely a type of BankAccount, it can inherit the shared account contract and add interest calculation rules.

~~~java
public abstract class BankAccount {
    private final AccountId id;
    private Money balance;

    protected BankAccount(AccountId id, Money openingBalance) {
        this.id = id;
        this.balance = openingBalance;
    }

    public AccountId id() {
        return id;
    }

    public Money balance() {
        return balance;
    }

    public void deposit(Money amount) {
        if (!amount.isPositive()) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        balance = balance.add(amount);
    }

    public abstract void applyPeriodicRules();
}

public final class SavingsAccount extends BankAccount {
    private final Percentage interestRate;

    public SavingsAccount(
            AccountId id,
            Money openingBalance,
            Percentage interestRate
    ) {
        super(id, openingBalance);
        this.interestRate = interestRate;
    }

    @Override
    public void applyPeriodicRules() {
        Money interest = balance().multiply(interestRate);
        deposit(interest);
    }
}
~~~

This example assumes every SavingsAccount satisfies the BankAccount contract: has a balance, accepts valid deposits, and can apply periodic rules. The subclass specializes an existing domain concept.

### Composition: Assembling Behavior from Collaborating Components

Composition allows a class to hold references to other objects and delegate work to them. For example, a checkout service needs a payment gateway, yet does not need to be a type of payment gateway:

~~~java
public final class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }

    public PaymentOutcome checkout(Order order) {
        return paymentPort.collect(
                order.id(),
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );
    }
}
~~~

CheckoutService has a PaymentPort. It uses payment capability through a contract, while the implementation can be provider A's adapter, provider B's adapter, or a fake in tests. This organization lets implementations change without altering domain relationships between Checkout and Order.

~~~mermaid
classDiagram
    class CheckoutService {
        -PaymentPort paymentPort
        +checkout(Order) PaymentOutcome
    }
    class PaymentPort {
        <<interface>>
        +collect(OrderId, Money, PaymentRequestId) PaymentOutcome
    }
    class ProviderAPaymentAdapter
    class ProviderBPaymentAdapter
    CheckoutService --> PaymentPort : uses
    ProviderAPaymentAdapter ..|> PaymentPort
    ProviderBPaymentAdapter ..|> PaymentPort
~~~

Inheritance expresses classification relationships and type-based substitutability. Composition expresses collaboration relationships and separation of responsibilities. Both can coexist in a single design, provided each is used for its intended purpose.

## 2. Start from Domain Relationships, Not Shared Code

Before choosing inheritance, express the relationship in domain language:

- "A savings account is a bank account" can be an is-a relationship.
- "A checkout service has a payment port" is a has-a/uses-a relationship.
- "A report can be formatted as CSV or PDF" is typically a replaceable capability, fitting composition via an interface.
- "An order has a shipping address" is a has-a relationship; an address is not a kind of order.

Even if "X is a Y" sounds reasonable in domain language, that is only an initial indicator. Check further whether X obeys all behavioral commitments of Y. For example, "a square is a rectangle" is true in mathematics, yet `Square extends Rectangle` may be inappropriate if Rectangle allows changing width and height independently.

Avoid using inheritance to represent:

- A class needing to call another service.
- An object holding part of another object's data.
- A capability that can be toggled or swapped by configuration.
- Two classes that coincidentally share a few similar methods.
- "Built from" or "uses" relationships between components.

Those relationships typically fit composition, delegation, or a small abstraction.

## 3. Check Substitutability Against the Liskov Substitution Principle

The Liskov Substitution Principle (LSP) requires that an object of a subtype can be used wherever the supertype is expected without breaking the supertype's behavioral commitments. Matching method signatures is not enough; input preconditions, outputs, invariants, and error behavior must also be compatible.

A subclass should not:

- Require significantly stricter input preconditions than the parent contract.
- Fail to perform an operation the parent class promises to support.
- Return weaker results or violate invariants consumers rely on.
- Throw unexpected exceptions for an operation valid under the parent contract.
- Mutate state in a way that causes subsequent operations to break commitments.

The classic example is modeling a rectangle whose width and height can change independently:

~~~java
public class Rectangle {
    protected int width;
    protected int height;

    public void setWidth(int width) {
        this.width = width;
    }

    public void setHeight(int height) {
        this.height = height;
    }

    public int area() {
        return width * height;
    }
}

public final class Square extends Rectangle {
    @Override
    public void setWidth(int width) {
        this.width = width;
        this.height = width;
    }

    @Override
    public void setHeight(int height) {
        this.width = height;
        this.height = height;
    }
}
~~~

Consumers may assume calling `setWidth(5)` changes only width. With Square, height changes as well. The subclass violates the expectation created by Rectangle's contract.

~~~java
void resizeToFiveByFour(Rectangle rectangle) {
    rectangle.setWidth(5);
    rectangle.setHeight(4);
    assertEquals(20, rectangle.area());
}
~~~

The function above works with a normal Rectangle yet fails to uphold the expected result with Square. The issue is not Java syntax; the inheritance model created a substitution relationship incompatible with behavior.

Rectangles and squares can be modeled as two independent shape types implementing a read-only Shape contract:

~~~java
public interface Shape {
    int area();
}

public record RectangleShape(int width, int height) implements Shape {
    @Override
    public int area() {
        return width * height;
    }
}

public record SquareShape(int side) implements Shape {
    @Override
    public int area() {
        return side * side;
    }
}
~~~

Consumers needing to calculate area depend solely on Shape. They do not assume every shape can resize width and height in the exact same way.

## 4. When Is Inheritance the Right Choice?

Inheritance can be a good choice when the following conditions are met:

1. There is a genuine domain classification: the subclass is a kind of the parent class.
2. The subclass can comply with the parent class's behavioral contract.
3. The shared part of the parent class is stable and carries the same meaning for subclasses.
4. Extension points are cleanly designed; the parent does not force subclasses to rely on fragile internal details.
5. The benefits of typing and polymorphism outweigh the cost of coupling to the parent class.

Another example is account types sharing identity and balance invariants, while each type has its own periodic policy. If all account types genuinely uphold the same operation contract, a shared parent class or interface lets consumers work with BankAccount without knowing concrete types.

Inheritance is also useful when a framework provides clear extension points through an abstract base class or Template Method. In that case, carefully read the parent contract, allowed hooks to override, and invariants the framework requires.

### Risks of an Unstable Parent Class

Changes to a parent class can affect all subclasses:

- Adding an abstract method forces subclasses to implement it.
- Changing hook call order can alter subclass behavior.
- Changing constructors or protected state can break subclasses.
- Adding a new invariant can render a subclass invalid.
- Changing synchronization or lifecycle can cause bugs when subclasses override methods.

This is why parent classes should have small, stable contracts tested alongside subclasses. Avoid letting a parent class expose too much protected state or require subclasses to understand complex internal ordering.

## 5. When Is Composition the Right Choice?

Composition is usually appropriate when:

- A class needs to use another component's capability.
- Implementations can vary by environment, configuration, or runtime.
- Behaviors must be combined in many different combinations.
- Responsibilities have separate lifecycles or reasons to change.
- No reliable is-a relationship exists.
- You want to test the consuming class with fakes or stubs without standing up real implementations.

For example, a report exporter may vary formatting, compression, encryption, and storage destination. Using inheritance for every combination causes subclass counts to grow quickly:

~~~text
CsvExporter
PdfExporter
CompressedCsvExporter
EncryptedCsvExporter
CompressedEncryptedCsvExporter
EncryptedPdfExporter
...
~~~

Every axis of variation adds more subclasses. When there are multiple independent axes of change, composition lets you assemble strategies:

~~~java
public interface ReportFormatter {
    byte[] format(Report report);
}

public interface ContentCompressor {
    byte[] compress(byte[] content);
}

public interface ContentEncryptor {
    byte[] encrypt(byte[] content);
}

public interface ReportDestination {
    void write(String name, byte[] content);
}

public final class ReportExporter {
    private final ReportFormatter formatter;
    private final ContentCompressor compressor;
    private final ContentEncryptor encryptor;
    private final ReportDestination destination;

    public ReportExporter(
            ReportFormatter formatter,
            ContentCompressor compressor,
            ContentEncryptor encryptor,
            ReportDestination destination
    ) {
        this.formatter = formatter;
        this.compressor = compressor;
        this.encryptor = encryptor;
        this.destination = destination;
    }

    public void export(Report report, String name) {
        byte[] content = formatter.format(report);
        content = compressor.compress(content);
        content = encryptor.encrypt(content);
        destination.write(name, content);
    }
}
~~~

ReportExporter coordinates capabilities. Each component can vary independently and is supplied from the composition root. This example assumes compressing then encrypting is the chosen policy order; if ordering or toggling a step is a business/configuration decision, represent it explicitly in the use case or pipeline rather than letting callers assemble arbitrarily.

Composition is not free. Splitting every operation into overly tiny interfaces can force an orchestrator to hold too many dependencies and make call flows hard to follow. Split along meaningful capabilities that have separate reasons to change and can be swapped or tested independently.

## 6. Comparing by Change Needs

| Criterion | Inheritance | Composition |
| --- | --- | --- |
| Primary relationship | "Is-a" generalization | "Has" or "uses" another component |
| Reuse | Inherits state and behavior | Delegates to collaborators |
| Changing implementation | Can affect all subclasses | Can swap collaborators via contracts |
| Extending behavior | Override or extend parent hooks | Swap or combine strategies |
| Testing | Must check substitution contracts for each subclass | Can replace collaborators with fakes |
| Risks | Fragile base class, LSP violations, deep hierarchies | Too many objects, wiring, and delegation |
| Suitable for | Stable domain classification and substitutable behavior | Volatile capabilities, independent responsibilities, many combinations |

A quick rule of thumb:

- If change requests are mainly "add a new subtype" within the same stable taxonomy, inheritance may be reasonable.
- If change requests are "change how a capability works" or "combine multiple capabilities by configuration," composition usually fits better.
- If subclasses must turn off or disable many parent behaviors, the inheritance relationship is likely wrong.
- If classes only share a few lines of code without sharing semantics, consider extracting a helper or collaborator instead of creating a parent class.

## 7. Interface Inheritance Differs from Implementation Inheritance

When discussing inheritance, distinguish:

- **Implementation inheritance:** a subclass extends a parent class and inherits existing state, methods, or behavior.
- **Interface implementation:** a class provides an implementation for a contract; it does not necessarily inherit state or code from the interface.

~~~java
public interface PaymentPort {
    PaymentOutcome collect(OrderId orderId, Money amount);
}

public final class BankPaymentAdapter implements PaymentPort {
    @Override
    public PaymentOutcome collect(OrderId orderId, Money amount) {
        // Communicate with bank and map result
        return PaymentOutcome.pending();
    }
}
~~~

BankPaymentAdapter has a subtype relationship with PaymentPort because it commits to fulfilling the contract. This is abstraction-based polymorphism, which typically supports loose coupling. It differs from inheriting a base class containing extensive internal state and behavior.

Interfaces must also be designed to remain stable. If an interface bundles many unrelated responsibilities, every implementation may end up depending on unused methods. Apply the Interface Segregation Principle to split contracts by consumer needs, without splitting down so far that every single operation gets a meaningless interface.

## 8. Combining with Strategy, Decorator, and Template Method

Several design patterns help implement the choice between inheritance and composition:

| Pattern | Organization | When Suitable |
| --- | --- | --- |
| Strategy | Compose an algorithm via an interface and swap implementations | Multiple replaceable policies or algorithms exist |
| Decorator | Wrap a contract with another object to add behavior | Need to add caching, logging, timing, or controls without editing the original class |
| Adapter | Compose and translate an API into a contract consumers need | Integrating external libraries or systems |
| Template Method | Parent class defines processing skeleton; subclasses override extension steps | Overall workflow is stable; varying steps have clear contracts |

Strategy commonly uses composition to select behavior:

~~~java
public interface ShippingCostPolicy {
    Money calculate(Shipment shipment);
}

public final class CheckoutPricing {
    private final ShippingCostPolicy shippingPolicy;

    public CheckoutPricing(ShippingCostPolicy shippingPolicy) {
        this.shippingPolicy = shippingPolicy;
    }

    public Money total(Order order, Shipment shipment) {
        return order.subtotal().add(shippingPolicy.calculate(shipment));
    }
}
~~~

CheckoutPricing does not need to know whether shipping policy is standard, priority, or free. The composition root or a selection rule can supply the appropriate strategy.

Template Method using inheritance can make sense if the algorithmic skeleton is stable and hooks have clear contracts:

~~~java
public abstract class ImportJob {
    public final void run() {
        byte[] input = readInput();
        List<Record> records = parse(input);
        validate(records);
        persist(records);
    }

    protected abstract byte[] readInput();
    protected abstract List<Record> parse(byte[] input);

    protected void validate(List<Record> records) {
        // Shared validation
    }

    protected abstract void persist(List<Record> records);
}
~~~

If the parent class changes call order, modifies protected state, or adds mandatory hooks, all subclasses can be affected. When steps must vary independently, convert each step into a collaborator and coordinate via composition.

## 9. Testing to Confirm the Choice

Inheritance and composition create different kinds of risks, so testing must focus on the corresponding contracts.

### When Using Inheritance

- Run the same contract test suite against the parent class and relevant child implementations.
- Verify input conditions, outputs, and invariants that consumers are entitled to assume.
- Verify subclasses do not reject valid operations or alter contract semantics.
- Verify extension hooks when the parent class changes.

For example, if every BankAccount promises to accept positive deposits and update balance by the same rule, the same contract test can run across every account type.

### When Using Composition

- Test the orchestrator with fake collaborators to confirm the right capabilities are invoked.
- Test each strategy or adapter separately on its behavioral cases.
- Run integration tests at boundaries to confirm real implementations comply with the contract.
- Verify swapping collaborators does not alter results consumers expect.

There is no need to mock every method. When a collaborator is a small pure function or an in-memory implementation, using it directly often makes tests clearer. The goal is testing behavior through contracts, not testing internal wiring details.

## 10. Migrating from Inheritance to Composition When Hierarchies Grow Fragile

If an inheritance tree frequently causes cascading impacts, refactor incrementally:

1. **Identify genuinely shared behavior.** Distinguish shared domain rules from code that merely looks alike by coincidence.
2. **Locate variation points.** Which parts are frequently overridden, disabled, or special-cased?
3. **Create a small contract for the varying capability.** For example, PricingPolicy, Formatter, or PaymentPort.
4. **Move implementations into collaborators.** Use composition so the main class delegates behavior.
5. **Inject collaborators from outside.** Place implementation selection at the composition root.
6. **Keep forwarding APIs if compatibility is needed.** Legacy classes can be maintained during migration with a deprecation removal plan.
7. **Test before-and-after behavior.** Ensure consumers observe the same contract or that changes are managed explicitly.

Do not convert an entire inheritance tree into dozens of interfaces at once. Start with the change point causing the greatest impact, then evaluate whether the new abstraction actually reduces coupling or merely shifts complexity elsewhere.

## 11. Common Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Inheriting just to reuse code | Meaningless type relationship; subclasses tied to parent | Use composition or a helper with clear responsibility |
| Creating subclasses for every feature combination | Class explosion and tangled override branches | Compose independent strategies |
| Subclass overrides to disable parent behavior | Can violate LSP | Re-examine is-a relationship and parent contract |
| Parent class has extensive protected state | Subclasses depend on internals and parent changes ripple | Encapsulate state; expose intentional hooks |
| Using composition for every tiny operation | Too many objects and unnecessary delegation | Extract only when there is a real responsibility or variant |
| Creating an interface for a single implementation | Abstraction protects no real change decision | Evaluate replacement and testing needs before extracting |
| Using Template Method with too many hooks | Subclasses must understand complex internal ordering | Turn varying steps into collaborators |
| Testing only the parent class | Misses subclasses violating contracts | Run contract tests across subtypes |

## 12. Process for Choosing Inheritance or Composition

Before designing a relationship between two classes, answer in order:

1. **What is the domain relationship?** Is the subclass genuinely a kind of the parent class, or does it merely use a capability?
2. **Is the contract substitutable?** Do all child implementations uphold the conditions, outputs, and invariants of the parent type?
3. **What changes together?** Are shared state and behavior stable, or do they change frequently for different reasons?
4. **Do implementations need to vary at runtime or by configuration?** If yes, a collaborator via an interface is usually more flexible.
5. **Are there multiple independent axes of variation?** If yes, composition avoids creating subclasses for every combination.
6. **Who owns lifecycle and state?** Inheritance shares state from the parent; composition must specify who creates, holds, and releases collaborators.
7. **Which tests prove the design?** Use contract tests for subtypes and component tests for collaborators.
8. **Is comprehension cost reasonable?** Avoid both deep inheritance hierarchies and overly fragmented object graphs.

A short decision table:

| If the answer is... | Direction to consider |
| --- | --- |
| "X is genuinely a Y" and can uphold Y's contract | Inheritance or implementing an interface |
| "X uses capability Y" | Composition |
| Behavior Y needs to vary by configuration or environment | Composition with Strategy/Port |
| Subclasses frequently disable or deeply alter parent behavior | Re-evaluate inheritance; prefer composition |
| Algorithmic skeleton is stable and hooks have clear contracts | Template Method may fit |
| Only need to share a small calculation | Function/helper or small collaborator, not necessarily an inheritance tree |

## 13. Conclusion

Inheritance fits when domain classification is genuine and subclasses can substitute for the parent class while preserving the behavioral contract. Composition fits when a component uses another component's capability, when implementations must be replaceable independently, or when multiple axes of variation must be combined.

Decide based on relationship semantics, the Liskov Substitution Principle, and future change needs. Overly broad inheritance ties subclasses to parent state and decisions; overly fragmented composition makes object graphs hard to follow. Good design keeps boundaries just right: stable type relationships are expressed via contracts, while volatile behaviors are assembled through collaborators that can be swapped and tested independently.
