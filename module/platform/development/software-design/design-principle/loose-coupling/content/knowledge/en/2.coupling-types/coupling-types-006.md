# Coupling Through Required Input and Output Data

**Data coupling** is a form of coupling in which two components collaborate by passing each other the data values the receiver genuinely needs to perform its work. The caller supplies inputs through a clear contract; the callee returns the needed result. Each side only needs to know the public meaning and structure of the exchanged data.

This is a relatively loose form of coupling because the receiving component does not need to access the sending component's internal state directly. When designed well, changes to internal storage or internal computation have little impact on collaborators, as long as the data contract preserves its semantics.

In loose-coupling design, pay attention to both directions of the contract: **send only the necessary data** and **return only the data the caller needs to use**. Passing too much data, using data to implicitly control behavior, or exposing internal objects can all increase dependencies between components.

## 1. The Nature of Data Coupling

Suppose a discount calculation service needs to know the order subtotal and the customer's membership tier. The caller only needs to send those two pieces of information; the service computes and returns the discount amount.

The contract can be described as follows:

```text
Input:
- subtotal: merchandise subtotal
- customerTier: membership tier

Output:
- discountAmount: discount amount
- appliedRule: code of the applied rule
```

The discount calculation service does not need to know which table stores the order, what address the customer has, when the order was created, or what state the payment transaction is in. That information does not participate in the discount calculation.

Collaboration flow:

```mermaid
flowchart LR
    A[OrderService] -->|subtotal, customerTier| B[DiscountCalculator]
    B -->|discountAmount, appliedRule| A
```

Coupling here focuses on the data exchanged across the boundary. The caller does not need to know the discount calculation algorithm; the discount calculator does not need to hold the entire order object. The two components can evolve their implementations more independently when input and output contracts remain stable.

## 2. Pass Only the Data the Receiver Needs

An easy way to create unnecessary dependencies is passing an entire large object when the receiver uses only a few fields.

For example, the discount calculator class takes the full `Order` object:

```java
class DiscountCalculator {
    Money calculate(Order order) {
        Money subtotal = order.getSubtotal();
        CustomerTier tier = order.getCustomer().getTier();

        // Calculate discount from subtotal and tier
        return calculateDiscount(subtotal, tier);
    }
}
```

The calculation only needs the subtotal and membership tier, yet `DiscountCalculator` must know the structure of `Order`, how to access `Customer`, and the methods of those related objects. If the order model changes, the discount service may have to be updated even though discount rules did not change.

This is a sign of **stamp coupling**: a component receives a whole large data structure but uses only part of it. The passed structure drags along fields and concepts the receiver does not need to know.

You can narrow the contract using a dedicated input data type:

```java
record DiscountRequest(
        Money subtotal,
        CustomerTier customerTier) {
}

record DiscountResult(
        Money discountAmount,
        String appliedRule) {
}

interface DiscountCalculator {
    DiscountResult calculate(DiscountRequest request);
}

class StandardDiscountCalculator implements DiscountCalculator {
    @Override
    public DiscountResult calculate(DiscountRequest request) {
        Money amount = calculateAmount(
                request.subtotal(),
                request.customerTier());

        return new DiscountResult(amount, "MEMBERSHIP_TIER");
    }

    private Money calculateAmount(
            Money subtotal,
            CustomerTier customerTier) {
        // Apply the corresponding discount rule
        return Money.zero();
    }
}
```

The example illustrates the contract structure; the actual calculation body will be implemented according to the application's business rules. `DiscountRequest` represents the exact data the calculation needs. The service does not need to know how `Order` is organized.

The caller is responsible for translating its business model into the contract's data:

```java
DiscountRequest request = new DiscountRequest(
        order.getSubtotal(),
        order.getCustomer().getTier());

DiscountResult result = discountCalculator.calculate(request);
order.applyDiscount(result.discountAmount());
```

This organization offers several benefits:

- **Reduced dependency scope:** the discount calculator knows only its own input data types and rules.
- **Easy to test:** you can construct a small `DiscountRequest` without assembling a full order, customer, and persistence infrastructure.
- **Easy to reuse:** another component can call the discount calculator as long as it provides the same contract.
- **Easy to change internal models:** `Order`'s structure can change without forcing edits to the discount calculator.

However, do not split every field into a separate standalone parameter or mechanically create a DTO for every single call. When multiple values together describe a business request, a clearly named request type makes the contract easier to read. What to avoid is adding unrelated fields into the request simply because they happen to exist on the source object.

## 3. Return Only the Results Needed

The output direction also needs intentional design. If the caller only needs the discount amount and the applied rule code, the service should not return an entire internal object containing calculation history, private configuration, cache state, or references to persistence objects.

For example, a design that easily creates coupling is returning an internal object:

```java
// Do not let this internal class become a public contract.
class InternalDiscountCalculation {
    Money amount;
    DiscountPolicy policy;
    List<DiscountRuleEntity> matchedRuleEntities;
    CalculationTrace trace;
}
```

If `OrderService` accesses those fields directly, it depends on how the discount calculator structures its algorithm and stores information. When the calculation structure changes, the caller may be affected as well.

Instead, return a public result with business meaning:

```java
record DiscountResult(
        Money discountAmount,
        String appliedRule) {
}
```

The output should give the caller enough information to continue the workflow. If the caller legitimately needs another piece of data, add it to the contract intentionally and assess the impact on consumers.

Some principles when designing outputs:

- Return values or DTOs describing the necessary business outcome.
- Do not return ORM objects, repositories, or internal structures just for convenience in fetching data.
- Do not require the caller to read private fields or mutate internal state of the returned component.
- If returning a collection, clarify ordering semantics, empty cases, and mutability rules.
- Represent errors according to a contract the caller can handle, rather than forcing the caller to understand internal exception details.

Return values are also part of the API. A small data type with a stable name and meaning lets callers use the result without guessing internal computation details.

## 4. Distinguishing Data Coupling from Neighboring Coupling Types

Data coupling is generally regarded as less restrictive than structure-based or control-based coupling. Even so, simply passing parameters does not automatically make a design loose. Check whether the data is genuinely needed and whether it carries hidden dependencies.

| Coupling Type | How Collaboration Happens | Example | Common Problem |
|---|---|---|---|
| **Data coupling** | Passing only necessary values | Passing `subtotal` and `customerTier` to compute a discount | Contract meaning and data types must remain stable |
| **Stamp coupling** | Passing an entire large record or object | Passing the whole `Order` while reading only two fields | The receiver depends on a structure containing much unneeded data |
| **Control coupling** | Passing flags or codes for the receiver to select a processing branch | `generateReport(data, true)` where `true` means export PDF | The caller must know the receiver's internal operating modes |
| **Common coupling** | Multiple components reading or writing shared data | Services mutating a shared global state variable | Changes to shared data can affect many places |
| **Content coupling** | One component directly accesses or modifies internal contents of another | Class A directly modifies private fields via an unpublished mechanism | Encapsulation boundaries break; internal changes leak outward |

A boolean parameter is not always control coupling. For instance, `isVerified` may be genuine business data needed to evaluate a condition. Problems arise when a parameter is used as a directive for the receiver to pick an algorithm or implementation mode the caller should not need to know.

If an operation genuinely has distinct business modes, they can be represented with a clearly named type such as `ExportFormat.PDF` or split into meaningful separate operations. Which option to pick depends on the business model and how behavior varies.

## 5. Designing Clear Data Contracts

A good input and output contract lets two components agree on how to exchange data without needing to understand each other's internal details.

### Name According to Business Meaning

Field names should describe the meaning, unit, or role of the data. For example, `subtotalBeforeTax` is clearer than `amount` if the calculation depends on the pre-tax subtotal. For measured values, specify the unit clearly or use a value type with an appropriate unit.

### Choose Appropriate Data Types

Avoid using generic strings or integers for every kind of data when the business domain has specific concepts. `CustomerTier`, `Money`, `Currency`, or `ShippingMethod` help the contract express valid bounds better than arbitrary strings. Explicit data types also help catch bugs earlier.

### Clarify Required and Optional Fields

The contract should state which fields are required, which may be absent, and what default values mean. Avoid using `null` to represent multiple distinct states if callers need to tell them apart. Optional types, result types, or named statuses can make the meaning explicit.

### Define Errors and Edge Outcomes

Callers need to know how invalid data, missing results, or business rejections are handled. For example, a pricing service needs to define whether negative subtotals are valid, how an unknown membership tier is handled, and when zero is returned.

### Protect Data After Exchange

If input or output data is a mutable object, specify ownership and mutation timing clearly. Prefer immutable types or copy collections when appropriate. A receiver should not silently mutate a caller's input object unless the contract explicitly publishes that behavior.

## 6. When to Use DTOs vs. Domain Data Types

A DTO (*Data Transfer Object*) carries data across boundaries between components. DTOs are useful when a clear exchange contract is needed, especially across API, process, or module boundaries. A DTO should contain only the data needed for the exchange.

Domain data types express concepts and rules inside the business domain, such as `Money`, `CustomerTier`, or `OrderId`. When a concept has a stable meaning used across multiple components, using an appropriate domain type can make contracts easier to understand.

There is no rule requiring every internal call to create a new DTO. Choose how to pass data based on boundaries and responsibilities:

- Use a domain type when it represents a business concept the receiver needs to understand.
- Use a DTO when you need to shape exchange data independently from internal structures or storage formats.
- Avoid passing ORM entities directly across many layers just because the entity already holds the fields.
- Avoid creating overly large composite DTOs shared across many different purposes, forcing every party to depend on the same structure.

A DTO does not automatically produce loose coupling. If a DTO holds dozens of fields and each consumer uses a different subset, components are still bound to an overly broad structure. A good contract is tailored just enough for a specific collaboration purpose.

## 7. Data Coupling in an Architecture with Dependency Inversion

Data coupling and Dependency Inversion address two related but distinct aspects. Data coupling focuses on the content exchanged between caller and receiver. Dependency Inversion focuses on dependency direction between high-level logic and implementation details.

For example, `OrderService` depends on the `DiscountCalculator` abstraction; a concrete implementation might use in-memory discount rules or call another pricing service. Regardless of which implementation is injected, the data contract describes the same request and result:

```java
interface DiscountCalculator {
    DiscountResult calculate(DiscountRequest request);
}

class OrderService {
    private final DiscountCalculator discountCalculator;

    OrderService(DiscountCalculator discountCalculator) {
        this.discountCalculator = discountCalculator;
    }

    DiscountResult calculateDiscount(Order order) {
        DiscountRequest request = new DiscountRequest(
                order.getSubtotal(),
                order.getCustomer().getTier());

        return discountCalculator.calculate(request);
    }
}
```

Constructor injection supplies an implementation to `OrderService`. The business service depends on the contract, while the implementation can change. This design pays off when both the abstraction and the exchanged data types accurately reflect business needs.

However, dependency injection cannot by itself fix an overly broad data contract. If `DiscountCalculator` still accepts the entire `Order` entity and returns an internal structure, components can still remain tightly coupled through data. Therefore, data boundaries and dependency direction must be designed together.

## 8. Testing Input and Output Boundaries

A clear data contract lets you test a component's behavior without inspecting private implementation details.

For the discount calculator, you can test:

1. When a valid subtotal and membership tier are supplied, the discount result matches the rule.
2. When the subtotal is zero, the result obeys business regulations.
3. When input data is invalid, errors or rejection outcomes match the contract.
4. The output contains exactly the public data the caller needs.
5. Changing the internal structure of the order does not change the discount calculator's contract.

Unit test example with JUnit:

```java
@Test
void calculatesDiscountFromRequiredInput() {
    DiscountCalculator calculator = new StandardDiscountCalculator();

    DiscountRequest request = new DiscountRequest(
            Money.of("100.00", "USD"),
            CustomerTier.GOLD);

    DiscountResult result = calculator.calculate(request);

    assertEquals(Money.of("10.00", "USD"), result.discountAmount());
    assertEquals("MEMBERSHIP_TIER", result.appliedRule());
}
```

The expected values in the example are hypothetical for an illustrative rule; in a real application, tests must be based on the defined discount policy.

Beyond unit tests, you can use contract tests to verify that different implementations of `DiscountCalculator` adhere to the same input, output, and error semantics. Integration tests check data mapping at boundaries with databases or external services. These test types help catch cases where an adapter accidentally drops a field, changes a unit, or interprets the contract differently.

## 9. Common Mistakes

- **Passing an entire large object for convenience:** the receiver may use fields outside its responsibility, causing internal structure to spread across many modules.
- **Returning entities or internal objects:** callers become tied to the provider's ORM, storage structure, or algorithm.
- **Using ambiguous parameters:** values like `amount`, `type`, or `flag` force readers to check call sites to understand their meaning.
- **Using unclear control flags:** callers have to know which internal branch a boolean will toggle.
- **Creating overly broad shared DTOs:** each component depends on a large structure even though it only needs part of the data.
- **Ignoring units and error rules:** two sides pass the same data type while assuming different units, value ranges, or meanings when no result exists.
- **Over-fragmenting contracts:** too many scattered parameters or intermediate types make business flows hard to read without creating useful boundaries.

When you see these signs, re-examine what data genuinely needs to cross the boundary, who owns that data, and what the receiver promises after processing.

## 10. Implementation Process

When designing or refactoring a call between two components, you can follow this sequence:

1. **Identify the purpose of the call:** describe the job the receiver must perform in one sentence.
2. **List the genuinely required inputs:** for each field, explain which decision or calculation it participates in.
3. **Remove redundant data:** do not pass entities, storage structures, or unrelated state.
4. **Group data with shared meaning:** create a request type when a group of fields describes a single request; keep meaningful domain types where appropriate.
5. **Define public outputs:** return the data the caller needs to continue business logic, along with handleable statuses or errors.
6. **Preserve encapsulation:** do not let callers read or modify the receiver's private state.
7. **Test the contract:** verify valid data, boundary cases, results, and error representations.
8. **Evaluate change impact:** imagine what happens when entities, database schemas, or internal algorithms change, and check which parties must be modified.

## 11. Data Coupling Evaluation Checklist

Before finalizing a collaboration boundary, self-check:

- [ ] Does every input field have a clear business reason to be passed?
- [ ] Does the receiver avoid needing to know the full structure of the source object?
- [ ] Do data types and field names accurately express meaning, value range, and units?
- [ ] Does the output contain only the results the caller needs to use?
- [ ] Does the contract state required fields, optional fields, and error handling clearly?
- [ ] Does the caller avoid accessing internal state or modifying the receiver's private data?
- [ ] Can the component be tested via inputs and outputs without booting the entire system?
- [ ] Can internal implementations change without changing the contract when business rules remain unchanged?

Coupling through required input and output data lets components collaborate using meaningful information while limiting how much each side needs to know. When right-sized data contracts are combined with encapsulation, Dependency Inversion, dependency injection, and boundary testing, a system can change its internal implementations while preserving stable collaboration between components.
