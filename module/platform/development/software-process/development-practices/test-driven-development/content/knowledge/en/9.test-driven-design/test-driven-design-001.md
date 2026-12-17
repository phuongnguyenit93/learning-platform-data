# How Writing Tests First Clarifies the Usage Interface

In Test-Driven Development (TDD), writing tests before implementation does more than catch bugs early. Tests are also where developers try out a component's interface from the caller's perspective. When writing a test, you have to decide which objects need to be created, how data is passed in, which dependencies must be provided, and what results can be observed. Those decisions expose awkward interfaces, unclear responsibilities, or hidden dependencies before they become part of production code.

Therefore, a good test both verifies behavior and serves as a usage example for the API. If a test has to perform many unrelated steps, access internal state, or construct complex objects just to invoke a simple capability, the interface being designed may not be suitable yet. TDD helps you experiment with and refine the interface in small cycles: write a test describing how you want to use it, run it to see it fail, implement the minimum needed, and refactor both production code and test code when necessary.

This lesson belongs to module `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, chapter **Test-Driven Design**. The module guides practicing Red–Green–Refactor, using JUnit, test doubles, boundary case testing, and handling dependencies to get fast feedback and make code changes safely.

## 1. What Is a Usage Interface?

In this lesson, "interface" has a broad meaning: the way a component provides functionality to its consumers. It can be a class's public method, a constructor, a Java interface, an HTTP API, an event, or a contract with another service. An interface answers questions such as:

- What information does the caller need to know to use the capability?
- How must the object be created or configured?
- Which actions are called and in what order?
- What results are returned or what state changes?
- How are errors and invalid cases represented?
- Which dependencies are supplied by the caller, and which are managed internally?

For example, a shipping fee calculator class can be used in two ways:

```java
// Usage A: the caller must prepare many details manually
ShippingFeeCalculator calculator = new ShippingFeeCalculator();
calculator.setRateTable(rateTable);
calculator.setHolidayCalendar(holidayCalendar);
calculator.setCurrency("VND");
calculator.initialize();
int fee = calculator.calculate(order);
```

```java
// Usage B: the required contract is expressed right at creation time
ShippingFeeCalculator calculator = new ShippingFeeCalculator(rateTable);
int fee = calculator.calculate(order);
```

Which approach fits depends on the class's actual lifecycle and responsibilities. However, writing tests first forces you to try using the API, thereby revealing which configurations are mandatory, which state is easy to forget, and whether the caller has to know too many details.

A public interface is not just method signatures. Type names, parameter names, return types, exceptions, immutability, operation ordering, and initial state requirements all contribute to the usage contract.

## 2. Tests as Usage Examples of a Component

Treat a test as a piece of client code using the component. The test author should call the API much like another component in the application would. When reading a test, a maintainer can understand:

- What inputs must be provided.
- Which part the component is responsible for handling.
- What results the caller needs to care about.
- What behavior is guaranteed under normal conditions and error conditions.

A readable test typically follows the Arrange–Act–Assert structure:

1. **Arrange:** prepare the SUT, data, and required dependencies.
2. **Act:** invoke the action through the public interface.
3. **Assert:** verify the observable outcome.

For example, if the requirement is to calculate the fee based on weight and the express delivery option, the test can be written as follows:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeCalculatorUsageTest {
    @Test
    void addsExpressSurcharge_whenExpressDeliveryIsSelected() {
        ShippingFeeCalculator calculator = new ShippingFeeCalculator();

        int fee = calculator.calculate(1000, DeliverySpeed.EXPRESS);

        assertEquals(35_000, fee);
    }
}
```

This test shows that the caller only needs to know the weight, the delivery option, and that the result is the shipping fee. If calling `calculate` requires the test to read many global variables, modify shared configuration, or initialize a large system, that is a signal to reconsider boundaries and how dependencies are supplied.

A test does not need to mirror every implementation detail. It should use the public contract and verify behavior that is meaningful to the caller. This allows changing the internal algorithm or structure without having to modify tests as long as the usage and committed results remain unchanged.

## 3. Writing Tests First to Prototype API Design

When starting a new component, write a short usage example before finalizing signatures. This practice creates a very concrete design check:

- Does the method name express its purpose?
- Are the parameters clear enough in meaning and units?
- Do callers have to pass data that the component could reasonably manage itself?
- Does the return type let the caller handle the result naturally?
- Are errors expressed clearly, or do they force the caller to guess the state?
- Should dependencies be supplied through a constructor or an interface?

### Example: designing a fee calculator

Suppose the confirmed rule is: the base fee depends on weight; express delivery adds a surcharge. You can start with tests describing how the caller wants to use it:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @Test
    void returnsStandardFee_whenWeightIsAtMost1000Grams() {
        assertEquals(20_000,
                calculator.calculate(1000, DeliverySpeed.STANDARD));
    }

    @Test
    void addsExpressSurcharge_whenExpressDeliveryIsSelected() {
        assertEquals(35_000,
                calculator.calculate(1000, DeliverySpeed.EXPRESS));
    }

    @Test
    void rejectsNonPositiveWeight() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(0, DeliverySpeed.STANDARD));
    }

    @Test
    void rejectsMissingDeliverySpeed() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(1000, null));
    }
}
```

Right inside the test, we have already made several interface decisions:

- The method is named `calculate` and takes weight along with the delivery option.
- `DeliverySpeed` is a type describing the option, avoiding passing an arbitrary string like `"fast"` or an unclear boolean.
- The result is an amount in VND in the example; a real system needs to choose an appropriate monetary type and represent units clearly.
- Invalid weight input is reported with `IllegalArgumentException`.

Initially, the test may not compile because `ShippingFeeCalculator` or `DeliverySpeed` has not been created yet; that is a sign the API is still missing. Create the minimal skeleton so the test compiles, then run the test and observe the assertion failing because behavior has not been implemented yet. Wrong imports or a broken JUnit configuration are not evidence that the API design has been tested.

Minimal implementation example:

```java
enum DeliverySpeed {
    STANDARD,
    EXPRESS
}

final class ShippingFeeCalculator {
    public int calculate(int weightGrams, DeliverySpeed speed) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("Weight must be positive");
        }
        if (speed == null) {
            throw new IllegalArgumentException("Delivery speed is required");
        }

        int baseFee;
        if (weightGrams <= 1000) {
            baseFee = 20_000;
        } else if (weightGrams <= 5000) {
            baseFee = 35_000;
        } else {
            baseFee = 50_000;
        }

        return speed == DeliverySpeed.EXPRESS ? baseFee + 15_000 : baseFee;
    }
}
```

This code only illustrates the contract in the example. When there are more service types or more complex rules, you can replace the internal calculation while keeping the interface stable if callers do not need to know the new details.

## 4. Recognizing Awkward Interfaces Through Tests

A test often exposes a design issue when the setup is much longer than the action being tested, or when the test must know the SUT's internal structure. Common signs include:

### Too many parameters without clear meaning

A call like `createOrder(user, cart, true, false, 3, null)` is hard to read because the caller must remember the meaning and order of each value. Ambiguous booleans and integers can be replaced with enums or types describing intent, such as `PaymentMode.CARD` or `ShippingOption.EXPRESS`. A parameter object can also group related values into a named concept.

Do not create a new data type for every single parameter. Only use specialized types when they clarify a domain concept, unit, validity rule, or group of values that naturally go together.

### The caller must perform too many steps in an exact order

If tests always have to call `setCustomer`, `setAddress`, `setItems`, `validate`, `initialize`, and only then `submit`, the API may be exposing a workflow that is easy to misuse. Consider a constructor taking required data, a clearly named factory, or a method performing the action under a complete contract.

However, a multi-step workflow may be intentional if the component genuinely has a multi-phase lifecycle or state machine. In that case, the interface should make valid states and transitions clear; tests should cover both valid and invalid call ordering.

### Tests must access internal state

If a test needs to read a private field, use reflection into internal structures, or inspect variable names to know the behavior, it may be testing too deeply. Look for observable outcomes through the public API: return values, business state, data persisted through a repository, or interactions at boundaries.

Not every piece of internal state needs to be exposed. Only add public query methods when real consumers genuinely need that capability; avoid creating getters solely so tests can access implementation details.

### Outcomes and errors cannot be distinguished

A method returning `null` for multiple different situations forces the caller to guess the cause. A structured result type, an appropriate exception, or a type representing success/failure can make the contract clearer. The choice depends on whether the situation is a normal business outcome or an exceptional error in the domain.

### Hidden dependencies

If a test cannot instantiate the SUT without connecting to a database, making network calls, or waiting on the real clock, the component may be creating dependencies internally. Passing dependencies through a constructor or a clear configuration point lets tests control them and allows the application to swap them when needed.

## 5. Designing Dependencies for Easy Testing and Clear Client Usage

Dependency injection (DI) is a way of providing dependencies from the outside rather than letting a class create every component it needs. DI can be done via constructors, setters, or method parameters. For required dependencies, constructor injection usually makes the contract clear right at object creation.

For example, an order service needs to check inventory:

```java
interface InventoryGateway {
    int availableQuantity(String sku);
}

final class OrderService {
    private final InventoryGateway inventory;

    OrderService(InventoryGateway inventory) {
        this.inventory = inventory;
    }

    OrderResult placeOrder(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (inventory.availableQuantity(sku) < quantity) {
            return OrderResult.rejected("INSUFFICIENT_STOCK");
        }
        return OrderResult.accepted(sku, quantity);
    }
}

record OrderResult(boolean accepted, String errorCode, String sku, int quantity) {
    static OrderResult rejected(String code) {
        return new OrderResult(false, code, null, 0);
    }

    static OrderResult accepted(String sku, int quantity) {
        return new OrderResult(true, null, sku, quantity);
    }

    boolean isRejected() {
        return !accepted;
    }
}
```

The test can provide a simple stub:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderServiceTest {
    @Test
    void rejectsOrder_whenInventoryIsInsufficient() {
        InventoryGateway inventory = sku -> 2;
        OrderService service = new OrderService(inventory);

        OrderResult result = service.placeOrder("SKU-001", 3);

        assertTrue(result.isRejected());
        assertEquals("INSUFFICIENT_STOCK", result.errorCode());
    }
}
```

The test only needs a dependency with deterministic behavior. Production callers can pass an implementation that accesses the real inventory system; tests pass a stub. Both use the same `InventoryGateway` contract.

Test double is the general term for objects that replace dependencies in tests. A stub returns predefined data; a fake has a simple working implementation; a mock enables verifying interactions. Choose the right kind for the goal. Do not mock every object or every internal call, because doing so can lock tests to the implementation structure and make refactoring difficult.

## 6. Using Tests to Evaluate Data Representation

A good interface helps callers pass the right concepts. For instance, `calculate(1000, true)` does not tell whether `true` means express delivery or insured shipping. Replace it with an enum:

```java
calculator.calculate(1000, DeliverySpeed.EXPRESS);
```

Or if the unit of data matters, you can create a value type:

```java
record Weight(int grams) {
    Weight {
        if (grams <= 0) {
            throw new IllegalArgumentException("Weight must be positive");
        }
    }
}

int fee = calculator.calculate(new Weight(1000), DeliverySpeed.EXPRESS);
```

The `Weight` type makes the unit explicit and centralizes validation rules in one place. However, it also adds a type and an object allocation step. If the project is small and units are already clear in parameter names, primitive types may suffice. Tests help evaluate usage readability before deciding whether a specialized type is needed.

A useful criterion is reading just the API call inside the test. Can someone unfamiliar with the implementation understand the meaning of the arguments? Can they tell the units, states, and outcomes? If the answer is no, consider renaming, using an enum, or creating a domain type.

## 7. Method Names and Return Types Are Also Design

Method names should describe the action or question the caller wants to perform. Compare:

| Unclear name | Clearer name | Reason |
|---|---|---|
| `process(data)` | `calculateShippingFee(order)` | States the action and the object being processed |
| `check(user)` | `isEligibleForDiscount(customer)` | States the business question |
| `doPayment(order)` | `requestPayment(order)` | States the exact action at the boundary |
| `getResult()` | `paymentStatus()` | States the data the caller receives |
| `save(x)` | `saveOrder(order)` | States the type of data being persisted |

The return type should help the caller use the result without guessing. If a fee-calculation method returns `int`, it must be clearly agreed whether that is VND, cents, or the smallest currency unit. If failure can occur as a normal business outcome, a result type can represent an error code or status. If input violates the programming contract, an exception such as `IllegalArgumentException` may be appropriate.

Do not change return types or add methods just so one test can write a more convenient assertion. Look at what real consumers genuinely need to know and whether that information belongs in the public contract.

## 8. Testing Boundary Cases to Complete the Contract

Once the first test has clarified how to call the API in the normal case, add tests for boundary values and invalid data. These tests often help define the limits of the interface:

- Are zero or negative weights accepted?
- Which fee tier does a value exactly on the threshold belong to?
- Can an enum accept `null`, and if not, how is the error represented?
- What does an empty list mean?
- If a dependency returns missing or erroneous data, how does the SUT handle it?
- Does calling the same action twice produce duplicate side effects?

A parameterized JUnit example can check invalid values under the same contract:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorBoundaryTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -100})
    void rejectsNonPositiveWeight(int weightGrams) {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.calculate(weightGrams, DeliverySpeed.STANDARD));
    }
}
```

There is no need to put every input combination into tests. Choose equivalence partitions, boundary-adjacent values, and scenarios with high business significance or risk. Every test needs an expected result grounded in confirmed requirements.

## 9. From the First Test to a Stable Interface

A practical workflow can proceed as follows:

1. **Describe the desired usage:** write a short test calling the API like a real client.
2. **Re-read the call:** check whether names, parameters, types, results, and dependencies are clear.
3. **Red:** run the test and confirm it fails because the API or behavior does not exist yet.
4. **Green:** create the minimal interface and implementation so the test passes.
5. **Try another scenario:** add a test for a meaningful branch or boundary case to see whether the interface remains easy to use.
6. **Refactor:** improve names, types, boundaries, and dependency provisioning; preserve confirmed behavior.
7. **Re-run the test suite:** verify new and existing tests to ensure design changes did not alter the contract.

If after several cycles every test has to construct a complex structure or repeat a lot of setup steps, reconsider the overall interface. You may need a builder for test data, a factory for complex objects, or a simpler public API. Builders and factories should solve real complexity, not introduce extra abstraction layers just to make tests look shorter.

## 10. Common Mistakes in Test-Driven Design

| Mistake | Consequence | How to improve |
|---|---|---|
| Designing an API solely to make tests easy to write | The interface may not fit real clients | Write tests the way a real caller would use it |
| Testing private fields or methods | Tests depend on implementation and hinder refactoring | Test behavior through the public contract |
| Adding getters just so tests can read internal state | Unnecessarily exposes data | Identify observable outcomes actually needed by clients |
| Using meaningless booleans or integers | Calls are hard to read and easy to pass in the wrong order | Use enums or domain types where beneficial |
| Letting a class create external dependencies itself | Tests are slow, flaky, and hard to isolate | Pass dependencies via constructor or interface |
| Mocking every call | Tests become brittle and tightly coupled to internal call order | Only replace dependencies at boundaries that need control |
| Changing the API per test without looking at the whole | Inconsistent interface | Read tests as a group of usage examples and refactor together |
| Encoding unconfirmed assumptions into tests | The API and behavior may enforce the wrong rule | Clarify requirements and record open questions |

## 11. Checklist for Reviewing Interfaces Through Tests

- [ ] Tests demonstrate how a real client creates and uses the component.
- [ ] Method names express clear actions or questions.
- [ ] Parameters have appropriate meaning, units, and data types.
- [ ] Callers know the success outcome and how error cases are handled.
- [ ] Required dependencies are supplied across controllable boundaries.
- [ ] Tests verify observable behavior rather than private implementation details.
- [ ] Boundary cases and invalid inputs are described according to the contract.
- [ ] Test doubles are used intentionally to isolate dependencies.
- [ ] Multiple tests together show a consistent and easy-to-learn interface.
- [ ] After refactoring, all relevant tests still pass and the usage contract has not changed unintentionally.

Writing tests first clarifies the interface because it forces you to experience using a component before finalizing its implementation. Unclear names, ambiguous parameters, hidden dependencies, and vague outcomes surface right inside the test code. By continuously adjusting the API through Red–Green–Refactor cycles, you produce an interface that is easy to use, has a verifiable contract, and supports future design changes smoothly.
