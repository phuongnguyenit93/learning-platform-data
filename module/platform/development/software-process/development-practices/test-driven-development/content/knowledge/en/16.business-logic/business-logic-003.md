# Driving Validation Conditions and Error Messages from Business Contracts

In Test-Driven Development (TDD), tests should originate from the behavior the product promises to users and other components. A business contract describes the conditions for an action to be accepted, the states the system must always keep valid, and the outcomes callers can expect. When that contract is translated into tests, validation conditions and error messages have a clear foundation instead of being added arbitrarily after the code is written.

For example, when a customer places an order, the system may require a valid customer ID, at least one line item in the order, a positive quantity for each item, and sufficient inventory. If a condition is not met, the system needs to reject the request consistently so callers know where the problem is and what can be fixed.

This lesson shows how to read a business contract, distinguish input conditions from invariants and business rules, design errors with stable codes, and use JUnit 5 to drive the implementation through Red–Green–Refactor.

## 1. What Does a Business Contract Describe?

A business contract is a set of commitments about the conditions, behavior, and outcomes of an operation in a business domain. A contract typically has three parts:

| Part | Meaning | Example when placing an order |
|---|---|---|
| Precondition | Condition that must be true before the operation executes | Requires a customer ID and at least one item |
| Invariant | Condition that must always be true for a valid domain state | Quantity of each item must be greater than 0; total amount non-negative |
| Postcondition | Condition that must hold after the operation completes successfully | Order is created in pending-confirmation status and inventory is reserved accordingly |

A contract is not merely a data checklist. It describes the business meaning of an action. For instance, a request containing all required fields may still be rejected because the customer exceeded their credit limit or an item is out of stock. These conditions depend on current business state.

### Example Contract for Placing an Order

Suppose the system has these rules:

- Customer ID must not be blank.
- An order must have at least one line item.
- Each line's SKU must have a value.
- Each line's quantity must be a positive integer.
- Unit price must not be negative.
- An order can only be confirmed when inventory can fulfill the entire quantity.
- If any line lacks sufficient stock, the order placement is rejected and no partial reservation is made.

They can be turned into a test contract:

| Condition | Test data | Expected result |
|---|---|---|
| Customer ID required | Empty or whitespace-only ID | Reject with error `CUSTOMER_ID_REQUIRED` |
| Order must have items | Empty list of lines | Reject with error `ORDER_LINES_REQUIRED` |
| SKU required | A line missing an SKU | Reject with error `SKU_REQUIRED` |
| Quantity must be positive | Quantity is 0 or negative | Reject with error `QUANTITY_MUST_BE_POSITIVE` |
| Unit price non-negative | Negative unit price | Reject with error `UNIT_PRICE_INVALID` |
| Inventory must be sufficient | Requested quantity exceeds stock | Reject with error `INSUFFICIENT_STOCK` |
| Success | Valid data and sufficient stock | Create order and reserve exact quantities |

The error codes in the table are contract examples. A project needs to agree on code names, fields, and error mapping conventions before treating them as a stable interface.

## 2. Distinguishing Data Errors from Business Rule Violations

Not all rejections are of the same kind. Categorizing them helps place checks at the right layer and return appropriate information.

| Issue type | Example | Where typically checked | How to respond |
|---|---|---|---|
| Invalid input data | Missing customer ID, quantity 0 | Request boundary or value object | Error code identifying the field and violated condition |
| Domain invariant violation | Order object created with invalid line item | Constructor, factory, or aggregate | Refuse creation of invalid state |
| Unmet business rule | Insufficient stock, customer exceeded credit limit | Domain service, policy, or aggregate | Rejection result with business code |
| Unauthorized operation | Caller lacks permission to order on behalf of customer | Authentication and authorization layer | Access-denied response |
| Technical failure | Database disconnected, external service timeout | Adapter or infrastructure | Operational error that may be retried or investigated |

For example, quantity 0 is invalid data because it does not describe a meaningful reservation request. Insufficient stock is a business outcome: the request is structurally valid, but the system cannot currently fulfill it. An unreachable database is a technical error, not a user mistake requiring them to fix the quantity.

Avoid turning every error into a generic message like "Invalid request". Callers need to distinguish which field is wrong, which rule was not met, and when to retry.

## 3. Turning Rules into Testable Conditions

A business description sentence often contains multiple conditions. Split it into small rules, each with clear inputs, acceptance criteria, and rejection outcomes.

For example, the sentence "an order must be valid" is too broad. It can be rewritten as:

1. Customer ID after trimming whitespace must not be empty.
2. The list of order lines must exist and contain at least one element.
3. Each order line must have an SKU.
4. Each line's quantity must be greater than 0.
5. Unit price in the smallest currency unit must be non-negative.
6. When checking inventory, total demand per SKU must not exceed available stock.

Each rule can become one or more tests. Boundary cases should be derived directly from each condition:

| Rule | Boundary values to consider |
|---|---|
| ID must not be empty | `null`, empty string, whitespace only, single valid character |
| List must have at least one line | `null`, empty, one line |
| Quantity must be greater than 0 | -1, 0, 1 |
| Unit price non-negative | -1, 0, 1 smallest currency unit |
| Stock must be sufficient | stock 1 less than needed, exact match, more than needed |

There is no need to test every integer. Choose representative values for each behavioral partition and the transition points between acceptance and rejection.

### Isolate Independent Conditions

When testing one rule, keep the other conditions valid. For example, to test quantity 0, use a valid customer, valid SKU, valid unit price, and sufficient stock. That way, if the test fails, a quantity-related cause is easy to recognize.

Afterward, you can write a combined test to verify that the system reports multiple input errors at once, if the contract requires it. Testing a single error in isolation and testing multiple errors together serve two different purposes.

## 4. Designing Stable Error Codes and Helpful Messages

Error messages have two consumers:

- Machines or calling components need a stable code for branching and handling.
- Users need a short, understandable sentence pointing out the condition to fix.

Therefore, separate the **error code** from the **display message**:

| Field | Purpose | Example |
|---|---|---|
| code | Stable error identifier for machines | `QUANTITY_MUST_BE_POSITIVE` |
| path | Points to the location of invalid data | `lines[0].quantity` |
| message | Explanation for users or logs | `Quantity must be greater than 0.` |
| details (if needed) | Safe values or limits to help fix the error | `minimum: 1` |

Error codes should stay stable across copy edits or translations. Messages can be localized, adapted to the UI, or loaded from language resource bundles. Never use the raw message text as a logic key because wording can change.

A simple data type:

~~~java
public record BusinessViolation(
    String code,
    String path,
    String message
) {}
~~~

Example of a violation for the first order line:

~~~java
new BusinessViolation(
    "QUANTITY_MUST_BE_POSITIVE",
    "lines[0].quantity",
    "Quantity must be greater than 0."
);
~~~

A good message should:

- State clearly which condition was not met.
- Indicate the related field or object when possible.
- Suggest an actionable fix, such as "Enter a quantity of 1 or more".
- Avoid exposing secrets, other people's data, or infrastructure details.
- Avoid blaming the user with vague or judgmental wording.

For example, instead of "Order processing error", return "Quantity for item P-1 must be 1 or more." However, if the SKU code is sensitive or should not be exposed to the caller, show only the line position and the condition to fix.

## 5. Validating Input at the Boundary and Protecting Domain Invariants

The request-intake layer typically handles data that may be missing or malformed. It can check required fields, data types, size limits, and convert inputs into domain types.

Once data is converted into domain objects, invariants should be protected where objects are created or modified. Do not rely on a single web form or a single API to keep state valid, because the same domain may be invoked from multiple channels: REST APIs, message consumers, batch jobs, or internal tasks.

For example, a valid order line can be represented by a domain type:

~~~java
public record OrderLine(String sku, int quantity, long unitPriceCents) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("unit price must not be negative");
        }
    }
}
~~~

This is an example of a domain type invariant. Once an `OrderLine` is constructed, its fields cannot represent zero quantity or a negative unit price. The intake layer can still validate upfront and translate these conditions into errors with clear paths for the UI.

Avoid checking the same rule in too many places with different interpretations. Establish a single source of truth for domain rules, which outer layers can delegate to or map from.

## 6. JUnit 5 Example: Testing a Validator's Contract

Suppose an API accepts an order draft. We want a validator to return a list of violations with deterministic codes and paths.

Illustrative data types:

~~~java
import java.util.List;

public record OrderDraft(String customerId, List<OrderLineDraft> lines) {}

public record OrderLineDraft(String sku, int quantity, long unitPriceCents) {}
~~~

A validator can inspect input data before constructing domain objects:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class OrderDraftValidator {
    public List<BusinessViolation> validate(OrderDraft draft) {
        List<BusinessViolation> violations = new ArrayList<>();

        if (draft == null) {
            violations.add(new BusinessViolation(
                "ORDER_REQUIRED", "order", "Order information is required."
            ));
            return List.copyOf(violations);
        }

        if (draft.customerId() == null || draft.customerId().isBlank()) {
            violations.add(new BusinessViolation(
                "CUSTOMER_ID_REQUIRED",
                "customerId",
                "Customer ID is required."
            ));
        }

        if (draft.lines() == null || draft.lines().isEmpty()) {
            violations.add(new BusinessViolation(
                "ORDER_LINES_REQUIRED",
                "lines",
                "Order must contain at least one item."
            ));
            return List.copyOf(violations);
        }

        for (int index = 0; index < draft.lines().size(); index++) {
            OrderLineDraft line = draft.lines().get(index);
            String prefix = "lines[" + index + "]";

            if (line == null) {
                violations.add(new BusinessViolation(
                    "ORDER_LINE_REQUIRED",
                    prefix,
                    "Order line must not be null."
                ));
                continue;
            }

            if (line.sku() == null || line.sku().isBlank()) {
                violations.add(new BusinessViolation(
                    "SKU_REQUIRED",
                    prefix + ".sku",
                    "SKU is required."
                ));
            }
            if (line.quantity() <= 0) {
                violations.add(new BusinessViolation(
                    "QUANTITY_MUST_BE_POSITIVE",
                    prefix + ".quantity",
                    "Quantity must be greater than 0."
                ));
            }
            if (line.unitPriceCents() < 0) {
                violations.add(new BusinessViolation(
                    "UNIT_PRICE_INVALID",
                    prefix + ".unitPriceCents",
                    "Unit price must not be negative."
                ));
            }
        }

        return List.copyOf(violations);
    }
}
~~~

In this example, the error order is deterministic: order-level errors first, then each line in input order, and fields in the order SKU, quantity, unit price. If order is part of the API contract, keep this ordering rule stable and test it. If order does not matter, tests should compare sets of error codes instead of relying on list order.

### Test for a Specific Rule

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderDraftValidatorTest {
    private final OrderDraftValidator validator = new OrderDraftValidator();

    @Test
    void rejectsZeroQuantityWithFieldPathAndStableCode() {
        OrderDraft draft = new OrderDraft(
            "customer-7",
            List.of(new OrderLineDraft("P-1", 0, 10_000L))
        );

        List<BusinessViolation> violations = validator.validate(draft);

        assertEquals(
            List.of(new BusinessViolation(
                "QUANTITY_MUST_BE_POSITIVE",
                "lines[0].quantity",
                "Quantity must be greater than 0."
            )),
            violations
        );
    }
}
~~~

The test verifies the error code, path, and message simultaneously. Together, these three fields describe a single contract violation: the quantity on the first line is invalid.

### Testing Boundary Values with Parameterized Tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class OrderQuantityValidationTest {
    private final OrderDraftValidator validator = new OrderDraftValidator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -10})
    void rejectsNonPositiveQuantity(int quantity) {
        OrderDraft draft = new OrderDraft(
            "customer-7",
            List.of(new OrderLineDraft("P-1", quantity, 10_000L))
        );

        List<BusinessViolation> violations = validator.validate(draft);

        assertEquals(
            "QUANTITY_MUST_BE_POSITIVE",
            violations.get(0).code()
        );
        assertEquals("lines[0].quantity", violations.get(0).path());
    }
}
~~~

Add a test for quantity 1 to verify that the smallest valid value is accepted:

~~~java
@Test
void acceptsMinimumPositiveQuantity() {
    OrderDraft draft = new OrderDraft(
        "customer-7",
        List.of(new OrderLineDraft("P-1", 1, 10_000L))
    );

    assertEquals(List.of(), validator.validate(draft));
}
~~~

These tests protect both the rejection side and the acceptance side of the boundary.

## 7. Testing Multiple Violations Simultaneously

A contract may require returning all data errors in a single submission so users can fix multiple fields at once. If that is the required behavior, write a test for it explicitly:

~~~java
@Test
void reportsIndependentErrorsForCustomerAndOrderLine() {
    OrderDraft draft = new OrderDraft(
        " ",
        List.of(new OrderLineDraft("", 0, -1L))
    );

    List<String> codes = validator.validate(draft).stream()
        .map(BusinessViolation::code)
        .toList();

    assertEquals(
        List.of(
            "CUSTOMER_ID_REQUIRED",
            "SKU_REQUIRED",
            "QUANTITY_MUST_BE_POSITIVE",
            "UNIT_PRICE_INVALID"
        ),
        codes
    );
}
~~~

This test is only appropriate if the contract requires collecting independent errors together and defines their order. If the API only promises to return the first error, test that exact rule rather than arbitrarily changing behavior.

Do not continue checking fields that depend on a missing parent object. For example, if the order lines list is empty, there cannot be a quantity error on a line. The validator above stops after `ORDER_LINES_REQUIRED` because there are no lines to inspect.

## 8. TDD Driving the Contract and Error Messages

Develop each rule through the cycle:

### Red — Write a Test from the Contract Statement

Choose a concrete condition, for example: "Quantity must be greater than 0." Write a test for quantity 0 expecting error code `QUANTITY_MUST_BE_POSITIVE` at `lines[0].quantity`. Run the test to observe failure.

The test should verify what callers can rely on: the error code and path. If the message is part of an agreed-upon display contract, verify the message as well.

### Green — Implement Enough to Satisfy the Rule

Add the quantity check and emit the corresponding violation. There is no need to build a general validation framework when there is only one rule and one small validator.

Then add tests for negative quantities, the smallest positive quantity, and related fields. As new tests appear, expand the code according to the described contract.

### Refactor — Group Rules and Clarify Messages

Once tests are green, you can extract helper functions to create violations, turn error codes into constants, or split validators by responsibility if needed. Rerun tests after each change to confirm error codes, paths, and accept/reject behavior remain unchanged.

Do not refactor by collapsing all errors into one generic code or replacing specific messages with a vague sentence. Good design should help callers distinguish every case that the business contract distinguishes.

## 9. Mapping Domain Errors to the API

The business domain should not depend directly on HTTP status codes or a framework's JSON structure. The domain can return error codes and relevant metadata; the API layer decides how to present them to clients.

Example mapping:

| Domain code | Meaning | Common HTTP response |
|---|---|---|
| `CUSTOMER_ID_REQUIRED` | Missing customer ID | 400 Bad Request |
| `QUANTITY_MUST_BE_POSITIVE` | Invalid quantity | 400 Bad Request |
| `INSUFFICIENT_STOCK` | Current stock insufficient | 409 Conflict |
| `CREDIT_LIMIT_EXCEEDED` | Credit limit exceeded | 409 Conflict or code per API contract |
| `FORBIDDEN_OPERATION` | Lacks permission to perform | 403 Forbidden |
| `DEPENDENCY_UNAVAILABLE` | Dependent service temporarily unavailable | 503 Service Unavailable |

This is an illustrative mapping; the product's API should define mappings consistently according to its protocol and integration requirements. The key is not turning HTTP codes into business codes inside the domain.

An error response might look like:

~~~json
{
  "code": "QUANTITY_MUST_BE_POSITIVE",
  "message": "Quantity must be greater than 0.",
  "path": "lines[0].quantity"
}
~~~

Clients can use `code` to choose handling logic and `message` for display. If multiple languages are supported, the API can return the code and parameters so clients look up localized messages.

## 10. Validation Order and Error Consistency

When a request has multiple errors, the order and count of returned errors can affect user experience and API compatibility. Clarify:

- Return the first error or all independent errors?
- Skip child field checks when the parent object is missing?
- Must error ordering be stable?
- Can one error carry multiple paths, or does each error attach to one path?
- Are messages constructed in the domain, application, or presentation layer?

For example, if `customerId` is blank and `lines` is empty, the validator may return two independent errors. If the entire request is `null`, return only `ORDER_REQUIRED` because there are no child fields to check.

Do not let error order depend on a `HashMap` or non-deterministic iteration order if clients rely on ordering. If order is meaningless, API documentation should state so and tests should compare sets of error codes.

## 11. Avoiding Common Pitfalls

**Putting rules only in the UI.** APIs, message consumers, or batch jobs can bypass the UI. Domain invariants must be enforced wherever domain objects are created or mutated.

**Mixing business errors with technical failures.** Out of stock is a business outcome; a database timeout is a technical error. The two cases have different handling and retry semantics.

**Using the message as the error code.** Wording can change or be translated. Use stable codes for logic and messages for human readers.

**Returning overly generic messages.** "Something went wrong" does not help users fix data. Provide the field, condition, and required action when safe.

**Leaking internal details.** Do not include stack traces, table names, SQL queries, tokens, or sensitive data in user-facing messages.

**Checking too many conditions in one test.** If you want to verify the quantity error, keep other fields valid. Use separate tests for individual rules and combined tests when the contract requires multiple errors at once.

**Skipping the valid side of the boundary.** A test rejecting quantity 0 should be paired with a test accepting quantity 1.

**Changing the error contract without updating tests.** Error codes, paths, and response structures may be relied upon by clients. Changes to them should be treated as interface changes.

## 12. Practical Workflow

When implementing a new business behavior:

1. Read the requirements and write the contract as preconditions, invariants, and postconditions.
2. Break each rule into acceptance conditions and rejection conditions.
3. Identify the layer responsible for checking: request boundary, domain type, aggregate, policy, or adapter.
4. Select representative data, boundary values, and combined cases.
5. Define stable error codes, paths, and messages suited to the recipient.
6. Write a JUnit 5 test for one rule and observe Red.
7. Write minimal code to reach Green, then add tests for related cases.
8. Refactor how validators and messages are organized while preserving the contract.
9. Verify how the API layer maps domain errors to responses.
10. Run relevant unit, integration, and contract tests according to the project pipeline.

## 13. Self-Check List

- [ ] Business rules are expressed as observable conditions.
- [ ] Preconditions, invariants, and postconditions are clearly distinguished.
- [ ] Each condition has appropriate valid, invalid, and boundary test data.
- [ ] Tests isolate each important condition when precise diagnostics are needed.
- [ ] Error codes are stable and independent of display wording.
- [ ] Error paths point accurately to the relevant field or object.
- [ ] Error messages are clear, actionable, and do not leak sensitive information.
- [ ] Business errors are distinguished from authorization errors and technical failures.
- [ ] Invariants are enforced in the domain, not only in the UI.
- [ ] Tests verify both rejected and accepted cases at boundaries.
- [ ] Error ordering or count is tested accurately per the contract.
- [ ] The API layer maps domain errors following a consistent convention.

When validation conditions and error messages are driven from the business contract, tests become executable documentation of the commitments the system must uphold. Writing tests upfront for each condition, checking boundaries, and verifying stable error codes helps teams catch discrepancies early, keep domain state valid, and deliver clear feedback to both users and integrating components.
