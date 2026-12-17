# Choosing a First Case Small Enough to Pave the Way for Design

In Test-Driven Development (TDD), after understanding the requirement and listing the behaviors to verify, a developer must pick one case to start the Red–Green–Refactor cycle. The first case has a strong influence because it creates the first concrete example of the system's contract, suggests the public interface, and gives the team feedback before investing heavily in design.

A good starting case needs to be meaningful to the user or business, yet small enough to describe, execute, and make pass in a single short cycle. The goal is to choose an observable behavior with simple initial state setup and a clear expected outcome. From that small example, the design expands through subsequent cases.

## 1. What Role Does the First Case Play in TDD?

A test list gathers the behaviors, rules, and scenarios the team wants to verify. This list can be derived from requirements, business examples, edge cases, and identified risks. It helps the team avoid forgetting what needs testing, but it does not mean every case has to be written at the very beginning.

When picking the first case, look for an example that meets three goals:

- **Demonstrates value:** tests a behavior that genuinely belongs to the requirement, rather than a technical detail meaningless to the caller.
- **Keeps scope small:** requires only one initial state, one main action, and one observable outcome.
- **Opens up a useful design:** forces production code to expose a sensible public interface, from which related behaviors can be added.

The first case is a starting point for learning about the design. It does not need to prove the entire feature, cover all boundary cases, or decide the final class structure upfront. Subsequent cases will clarify the remaining rules and let the design evolve according to real needs.

## 2. Criteria for Choosing the First Case

Candidates in the test list can be evaluated against the following criteria:

| Criterion | Question to Ask | Sign of a Suitable Case |
|---|---|---|
| Business value | What behavior needed by the user or system does this case prove? | Has an outcome directly tied to the requirement |
| Scope | Can the case be described by a single main action? | Does not pull in multiple independent workflows |
| Inputs | Can the initial state be prepared simply? | Does not require many accounts, services, or complex data |
| Outcome | Can the expected outcome be defined clearly? | Has a return value or observable state |
| Feedback | Does the test run fast and reliably? | Does not depend on network, real time, or shared environments |
| Design value | Does the test help define the needed public interface? | Forces the code to provide the exact operation callers need |

Not every criterion has to be met to an absolute degree. If an important requirement depends on a database or external service, you can use a fake or stub to keep the first case simple. When real transactions or integration need verification, the team will add cases at the appropriate test layer.

### Choose the Smallest Meaningful Behavior

"Smallest" does not mean testing a getter or a method that merely returns a constant. The first case still needs to describe a meaningful behavior in the business domain. For example, verifying that a cart's total equals the price of one item is small, yet it represents an outcome the user cares about.

A case that is too small may only verify internal structure, such as a variable being initialized or a private method being called. Those checks usually fail to protect public behavior. Prioritize the question "what result does the caller receive?" over "which field is the class using?".

### Start from the Simple Path, Unless Risk Dictates Otherwise

For many features, a simple happy path is a good choice because it establishes the main usage flow. However, this is not a mandatory rule. If the greatest risk lies in access control, invalid data, idempotency, or an important boundary, the first case can be the smallest rejection case needed to clarify that contract.

What matters is that the chosen case answers a valuable question and can be implemented in a short TDD cycle.

## 3. Example: Choosing the First Case for Cart Total

Suppose the initial requirement is: "The shopping cart must calculate the total price of added items." From this requirement, the team can build an initial test list:

| Code | Test Case | Significance |
|---|---|---|
| T1 | Cart with one item has total equal to the item's price | Confirms core behavior |
| T2 | Cart with two items has total equal to the sum of both prices | Confirms adding multiple items |
| T3 | Empty cart has total equal to 0 | Defines the value of the empty state |
| T4 | Item price equals 0 | Clarifies handling of free items |
| T5 | Negative price | Clarifies rejection rule for invalid data |
| T6 | Discount or tax applied | Extends pricing rules per business logic |

T1 is a suitable candidate to start with in this example: only one item, no external services needed, and the outcome can be determined directly. It establishes a minimal public contract: add an item's price to the cart and read the total.

T3 could also be the first case if the product requirement places particular emphasis on the empty cart state. However, absent such a reason, T1 expresses the core behavior more clearly and motivates designing the add-item operation.

Do not pick T6 as the first case because discounts and taxes pull in many rules that need agreement, such as order of application, thresholds, rounding methods, and tax types. These rules should be added step by step after the basic total has a clear contract.

## 4. Writing the First Case in JUnit

The example below uses JUnit Jupiter and `BigDecimal` to represent money. For currency, you should not use `double` for exact calculations because floating-point numbers can introduce representation errors.

Create `CartTest.java` in the test directory:

~~~java
package com.example;

import org.junit.jupiter.api.Test;

import java.math.BigDecimal;

import static org.junit.jupiter.api.Assertions.assertEquals;

class CartTest {

    @Test
    void totalOfOneItemEqualsItsPrice() {
        // Arrange: prepare the cart
        Cart cart = new Cart();
        BigDecimal itemPrice = new BigDecimal("120000");

        // Act: add one item
        cart.addItemPrice(itemPrice);

        // Assert: verify the total
        assertEquals(new BigDecimal("120000"), cart.total());
    }
}
~~~

The test expresses a single behavior: after adding an item priced at 120,000, the cart's total must be 120,000. It does not assume the cart must store items in a list, map, or database. How items are stored is an implementation decision that can change later.

Before writing production code, you can create a skeleton so the test compiles and can run:

~~~java
package com.example;

import java.math.BigDecimal;

public final class Cart {

    public void addItemPrice(BigDecimal price) {
        // Total not updated yet
    }

    public BigDecimal total() {
        return BigDecimal.ZERO;
    }
}
~~~

Run the test using the project's wrapper command. JUnit should discover and execute the test, then report a failure because the actual total is 0 instead of 120,000. This is a meaningful Red state: the test ran and pointed out the missing behavior. If the test is not discovered or the build fails due to a missing JDK/JUnit, that is an environment configuration issue to resolve first.

## 5. Writing Minimal Code to Turn Green

Add the smallest implementation that satisfies the contract:

~~~java
package com.example;

import java.math.BigDecimal;

public final class Cart {

    private BigDecimal total = BigDecimal.ZERO;

    public void addItemPrice(BigDecimal price) {
        total = total.add(price);
    }

    public BigDecimal total() {
        return total;
    }
}
~~~

Run the test again. Once the result is 120,000 and the test turns Green, the first case is complete. The current implementation only keeps an accumulated total. The test does not require a specific data structure, so the team can change the internal organization when new needs arise.

This is a key point of TDD: the test describes the expected behavior, while production code is added just enough to satisfy that behavior. Do not build a product class, inventory, database, or payment system upfront if the current case does not need them yet.

## 6. Using Subsequent Cases to Expand the Design

After T1 turns Green, return to the test list and choose the next valuable behavior. T2 is a natural extension because it verifies that the total accumulates across multiple items:

~~~java
@Test
void totalOfTwoItemsEqualsSumOfTheirPrices() {
    Cart cart = new Cart();

    cart.addItemPrice(new BigDecimal("120000"));
    cart.addItemPrice(new BigDecimal("80000"));

    assertEquals(new BigDecimal("200000"), cart.total());
}
~~~

With the current cumulative implementation, the new test can turn Green without adding structure. This indicates the current design is sufficient for known behaviors. When a new case forces a design change, let the test drive that change.

Next, you can pick T3 to verify that a new cart has a total of 0:

~~~java
@Test
void emptyCartHasZeroTotal() {
    Cart cart = new Cart();

    assertEquals(BigDecimal.ZERO, cart.total());
}
~~~

T4 and T5 should be written after the team agrees on pricing policies. For instance, is a price of 0 accepted for free items? Should a negative price be rejected with an exception or return a validation error? Do not invent business rules when no requirement exists. Once the rule is confirmed, write tests for both the outcome and the state after a rejected operation.

If the feature later requires quantities, you can add the case "one item with quantity two has a total equal to twice the unit price." This case may lead to an API taking both unit price and quantity, or a line-item object. The design only needs to expand when new behavior creates that need.

## 7. Ordering Subsequent Cases

Always picking the simplest remaining case is not always right. Consider business value, risk, and ability to clarify the design. A useful ordering is:

1. **Core flow:** verify the main behavior with simple data.
2. **Adjacent cases:** multiple items, quantities other than one, empty state.
3. **Boundaries:** values equal to, immediately below, or immediately above a threshold.
4. **Invalid inputs:** missing data, malformed format, or rule violations.
5. **Error branches and dependencies:** service rejections, timeouts, storage failures, or conflicts.
6. **Extended rules:** discounts, taxes, limits, permissions, or complex states.

This order is a suggestion, not a fixed sequence. If a risk could alter the core structure or cause severe consequences, bring the test for that risk forward. For example, in a payment operation, verifying that a customer is not charged twice when a request is resent may need priority over certain display rules.

For external dependencies, start with a unit test using a stub or fake to clarify the business class's behavior. Then add integration tests to verify how the system connects to real dependencies. Do not force the first case to boot the entire system if the goal is to define a small contract for one component.

## 8. Signs a First Case Is Too Big or Too Small

| Sign | Potential Problem | How to Adjust |
|---|---|---|
| Needs login, network calls, database writes, and sending emails in the same test | Too many behaviors and dependencies | Pick one business behavior and replace dependencies with a fake/stub |
| Test only verifies a getter returns a default value | Does not yet demonstrate business value | Choose a public operation that produces a meaningful outcome |
| Expected result is still vague | Rule not yet agreed upon | Clarify examples and conditions before writing the test |
| Test depends on the call order of private methods | Coupled to implementation details | Verify observable outcomes through the public interface |
| Test requires a lot of unrelated data | Scope is not isolated | Keep only the minimal state needed for the behavior |
| Test is red because the environment cannot run | No feedback on behavior yet | Fix JDK, JUnit, or build tool configuration before evaluating Red |

A case with multiple assertions can still be appropriate if they verify parts of one consistent outcome. For example, when adding an item to a cart, checking both total price and item count can be two parts of the same contract. Conversely, a test containing multiple independent actions and unrelated outcomes should usually be split into separate cases.

## 9. Mistakes When Choosing the First Case

**Picking the easiest test to write with no value.** A getter or default constructor can be very easy to test without helping understand the main behavior. Choose an example that is small yet representative of real needs.

**Starting with the entire user flow.** A scenario from login through checkout and notifications may involve many systems, making feedback slow and making it hard to tell what caused a failure. Start from a core behavior at an appropriate component boundary.

**Trying to predict the final design.** Introducing too many interfaces, factories, repositories, or abstractions before a test requires them increases complexity. Let subsequent cases show where the design needs to grow.

**Only picking the happy path even when risk lies in the error branch.** If the most important rule is preventing unauthorized access or double charging, a small rejection case may be a more sensible starting point.

**Writing too many tests before observing feedback.** A test list can be broad, but execute one case or a very small group at a time, run tests, implement minimally, and refactor before continuing. This keeps the feedback loop short and helps reveal when a design assumption no longer holds.

**Equating Red with any test-run error.** A test is meaningfully Red when it is discovered and fails because an assertion or expected behavior is not yet present. Dependency download errors, wrong JDKs, or undiscovered tests are not evidence of missing behavior.

## 10. Checklist for Choosing the First Case

Before starting Red–Green–Refactor, check yourself:

1. Does this case describe a behavior belonging to a real requirement?
2. Are the initial state and input data simple enough?
3. Can the main action be called through a clear public interface?
4. Is the expected outcome concrete and verifiable with JUnit?
5. Can the test run fast, reliably, and independently of shared environments?
6. Does this case help the team learn more about the component's responsibilities or API?
7. If this is not the happy path, what risk makes it worth prioritizing first?

If the answers to these questions are clear, write the test first, run it to observe Red, implement the minimal code to reach Green, and then refactor. After each cycle, review the test list and choose the next case based on value, risk, and newly learned design information. Choosing step by step like this lets TDD grow the design from genuinely needed behaviors while keeping feedback fast enough to change code safely.
