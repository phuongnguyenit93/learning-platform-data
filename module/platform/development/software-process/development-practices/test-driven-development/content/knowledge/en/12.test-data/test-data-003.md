# Representing Empty, Missing, Duplicate, and Invalid Cases According to the Contract

In Test-Driven Development (TDD), test data must accurately express the scenarios a component has to handle. Normal cases are usually easy to spot, whereas bugs often appear at data boundaries: an omitted field, a `null` value, a whitespace-only string, an empty list, duplicate elements, or values outside the valid domain.

In the module **Practicing Test-Driven Development with the Red–Green–Refactor Cycle**, learners use JUnit to specify these cases before implementing, then write minimal code and improve the design. When the input contract is clearly defined, tests catch validation bugs, data bugs, and inconsistent assumptions between components early.

## Starting from the Data Contract

Before writing a test, define the meaning of each data field. There is no single handling rule that fits every system: an empty list may be valid for a search filter, yet invalid for an order creation request. A duplicate value may have to be rejected in a list of unique identifiers, yet merged in a shopping cart if the business rules allow it.

For an order creation request, suppose the contract specifies:

- `customerId` is required and must contain non-whitespace characters.
- `lines` is required and must contain at least one order line.
- Each line must have a non-empty `productId` and a `quantity` that is a positive integer.
- Each `productId` may appear only once in the request. If a customer wants to increase the quantity of a product, they must send one line with the total quantity.
- Leading and trailing whitespace on identifiers is trimmed before checking for duplicates.

This contract produces the scenarios to test:

| Scenario | Example data | Outcome per contract |
| --- | --- | --- |
| Missing field | Omit `lines` | Reject because field is required |
| Null value | `"lines": null` | Reject because field is required |
| Empty list | `"lines": []` | Reject because order must have at least one line |
| Null element | `"lines": [null]` | Reject because order line is invalid |
| Empty or whitespace-only string | `"productId": "   "` | Reject because product ID has no content |
| Invalid value | `"quantity": 0` or negative | Reject because quantity must be positive |
| Duplicate element | Two lines with the same `productId` after normalization | Reject because product ID is repeated |
| Valid data | Unique product ID, positive quantity | Accept and trim whitespace from identifiers |

Do not start by generating many random tests. First write down the contract, then pick at least one representative example for each important data partition and values near boundaries.

## Distinguishing Missing, Null, and Empty

These three cases are often confused, yet they carry different meanings:

- **Missing:** the field does not appear in the input data.
- **Null:** the field is present, but the value explicitly sent is `null`.
- **Empty:** the field has a value that contains no elements or content, such as `[]` or `""`.

In JSON, the following payloads are not identical:

```json
{}
{"lines": null}
{"lines": []}
{"lines": [{"productId": "SKU-1", "quantity": 1}]}
```

In a regular Java DTO, a JSON deserializer may map both a missing field and a `null` field to the same Java `null` value. If the contract treats these two cases as identical, that representation is sufficient. If they must be distinguished—for example, a profile update API using a missing field to keep the old value and `null` to clear the value—the input model must retain information about whether the field was sent. You can use a wrapper type with a `present` flag, or a `JsonNullable` type provided by a suitable library.

For strings, you must decide whether `""` and `"   "` are treated the same. For lists, you must decide whether `[]` means "no items selected" or invalid data. Express that decision in the contract and tests rather than relying on implicit framework behavior.

## Distinguishing Invalid Data from Valid Data with No Results

Finding no results does not mean the input data is wrong. For example, a search query with a valid keyword may return an empty list; that is usually a valid outcome. Conversely, omitting a required keyword or passing a negative page number may be invalid data.

| Category | Example | Common interpretation |
| --- | --- | --- |
| Valid input, no results | Search products with a valid keyword that matches nothing | Return an empty list |
| Missing input | Required field not sent | Return a validation error or prompt for missing input |
| Disallowed empty input | Send an empty order line list when creating an order | Reject per contract |
| Malformed input | Invalid date or code not matching pattern | Return a format error |
| Well-formed input violating business rules | Negative quantity or disallowed state transition | Reject per business rule |

Distinguishing these categories keeps API responses consistent and prevents tests from misinterpreting an outcome. For example, a no-results search test should assert an empty list, while a missing-keyword test should assert an input error.

## Representing Duplicates According to Business Rules

Duplicate handling also depends on the contract. Before writing tests, determine:

1. Which field must be unique: email, product ID, transaction ID, or idempotency key?
2. Is comparison case-sensitive?
3. Is whitespace, Unicode, or formatting normalized before comparison?
4. When a duplicate is encountered, does the system reject, ignore, keep first/last, or merge data?
5. Does duplicate checking happen within a single request or across all stored data?

For example, the order line list in an order creation request requires each product ID to appear only once. If the same ID appears twice, the validator rejects the request. If another business rule allows merging, tests must verify the summed quantity after merging and how overflow or exceeding limits is handled.

For emails, you may need to normalize whitespace and comparison rules before checking uniqueness. Do not automatically lowercase every string or strip dots if the system's address recognition rules forbid it. Normalization must match the data domain and be tested separately.

## Java Example: Validating an Order Creation Request

The following example uses Java records to represent input data and the validated result. Data types are immutable; the validator creates a new list after confirming the contract.

```java
import java.util.List;

record OrderLineInput(String productId, int quantity) {}

record CreateOrderRequest(String customerId, List<OrderLineInput> lines) {}

record OrderLine(String productId, int quantity) {}

record ValidatedOrder(String customerId, List<OrderLine> lines) {
    ValidatedOrder {
        lines = List.copyOf(lines);
    }
}
```

The validator processes each data partition in a clear order:

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class CreateOrderRequestValidator {
    ValidatedOrder validate(CreateOrderRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }

        String customerId = requireText(
                request.customerId(), "customerId is required");

        if (request.lines() == null) {
            throw new IllegalArgumentException("lines is required");
        }
        if (request.lines().isEmpty()) {
            throw new IllegalArgumentException("at least one line is required");
        }

        Set<String> seenProductIds = new HashSet<>();
        List<OrderLine> validatedLines = new ArrayList<>();

        for (OrderLineInput line : request.lines()) {
            if (line == null) {
                throw new IllegalArgumentException("line must not be null");
            }

            String productId = requireText(
                    line.productId(), "productId is required");
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
            if (!seenProductIds.add(productId)) {
                throw new IllegalArgumentException("duplicate productId: " + productId);
            }

            validatedLines.add(new OrderLine(productId, line.quantity()));
        }

        return new ValidatedOrder(customerId, validatedLines);
    }

    private String requireText(String value, String message) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(message);
        }
        return value.strip();
    }
}
```

The validator strips leading and trailing whitespace from `customerId` and `productId` before checking for duplicate product IDs. Product ID comparison in this example is case-sensitive; if the system treats `sku-1` and `SKU-1` as the same ID, normalize according to that rule before adding to `seenProductIds`.

Validation order also matters. The validator checks required fields, list structure, individual elements, quantity, and uniqueness. Thus, the first error is returned in a deterministic order. If an API needs to return multiple errors at once, you can replace throwing on the first exception with a list of errors containing field names and error codes; tests should then verify the error set and assert ordering only when ordering is part of the contract.

## Writing JUnit 5 Tests for Each Data Partition

A test should have a name describing the exact scenario. The tests below use the validator above and verify both valid outputs and inputs that must be rejected.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Collections;
import java.util.List;
import org.junit.jupiter.api.Test;

class CreateOrderRequestValidatorTest {
    private final CreateOrderRequestValidator validator =
            new CreateOrderRequestValidator();

    @Test
    void rejectsMissingLines() {
        var request = new CreateOrderRequest("C-42", null);

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("lines is required", error.getMessage());
    }

    @Test
    void rejectsEmptyLines() {
        var request = new CreateOrderRequest("C-42", List.of());

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("at least one line is required", error.getMessage());
    }

    @Test
    void rejectsNullLine() {
        var request = new CreateOrderRequest("C-42",
                Collections.singletonList(null));

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("line must not be null", error.getMessage());
    }

    @Test
    void rejectsBlankProductId() {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("   ", 1)
        ));

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("productId is required", error.getMessage());
    }

    @Test
    void rejectsDuplicateProductIdsAfterTrimmingWhitespace() {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("SKU-1", 1),
                new OrderLineInput(" SKU-1 ", 2)
        ));

        var error = assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));

        assertEquals("duplicate productId: SKU-1", error.getMessage());
    }

    @Test
    void rejectsZeroQuantity() {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("SKU-1", 0)
        ));

        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));
    }

    @Test
    void trimsIdentifiersAndReturnsValidatedLines() {
        var request = new CreateOrderRequest(" C-42 ", List.of(
                new OrderLineInput(" SKU-1 ", 2)
        ));

        var result = validator.validate(request);

        assertEquals("C-42", result.customerId());
        assertEquals(List.of(new OrderLine("SKU-1", 2)), result.lines());
    }
}
```

Error messages are asserted verbatim in some tests because this example treats them as stable feedback. In a real API, consider structured error codes such as `LINES_REQUIRED` or `DUPLICATE_PRODUCT_ID`; the UI can translate messages without changing the machine-readable contract. Tests then prioritize checking the error code and failing field instead of coupling to display wording.

## Parameterized Testing for Boundary Values

When multiple values verify the same rule, `@ParameterizedTest` avoids structural duplication. For example, any quantity less than or equal to zero is rejected:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class QuantityValidationTest {
    private final CreateOrderRequestValidator validator =
            new CreateOrderRequestValidator();

    @ParameterizedTest
    @ValueSource(ints = {0, -1, -10})
    void rejectsNonPositiveQuantity(int quantity) {
        var request = new CreateOrderRequest("C-42", List.of(
                new OrderLineInput("SKU-1", quantity)
        ));

        assertThrows(IllegalArgumentException.class,
                () -> validator.validate(request));
    }
}
```

For a maximum limit, check the value immediately below the limit, at the limit, and immediately above the limit. For strings, you can check `null`, empty string, whitespace-only string, and valid string. For lists, check `null`, empty, one element, multiple elements, and duplicate elements. You do not need to enumerate every possible value; select representatives for equivalence partitions and risky boundary points.

## Defining How Duplicate Elements Are Handled

If business rules allow merging duplicate order lines, the contract will differ from the rejection example above. In that case, write tests first to express the policy. For example:

| Input data | Merge policy | Expected outcome |
| --- | --- | --- |
| `SKU-1 x 1`, `SKU-1 x 2` | Sum quantities | `SKU-1 x 3` |
| `SKU-1 x 1`, `SKU-2 x 1` | Keep both IDs | Two separate lines |
| Same ID but summed quantity exceeds limit | Reject | Limit-exceeded error |
| IDs differing only by leading/trailing whitespace | Normalize then compare | Merge or reject per identifier rules |

Do not choose between rejecting and merging simply to make tests easier to write. The decision must come from the business domain. For persisted data, duplicate checking must happen within an appropriate transaction scope to prevent two concurrent requests from both passing the check before writing. Validator unit tests do not replace database unique constraints or integration tests for concurrency conflicts.

## Invalid Data That Needs Control

Certain types of data often need dedicated checks:

- **Type and format:** numbers instead of strings, invalid dates, malformed codes, or unsupported enum values.
- **Value range:** negative numbers, out-of-bounds numbers, out-of-range percentages, or overly long strings.
- **Relational constraints:** end date before start date, line count exceeding limit, or a required field depending on another choice.
- **Consistency:** two conflicting fields, total not matching line details, or a state disallowing a transition.
- **System boundaries:** non-existent reference ID, deleted record, or data changing between read and write.

Distinguish syntactic validation from business validation. A deserializer can confirm a field is an integer, but only a business rule determines whether that number is positive and within allowed limits. Checking that a reference exists may require accessing a repository; test that rule with an appropriate fake or integration test.

## Stable, Readable, and Safe Test Data

Test data quality directly affects test suite reliability:

- Use meaningful synthetic data like `C-42`, `SKU-1`, and `buyer@example.test`; never commit real personal data or secrets into the repository.
- Keep data deterministic. Do not generate random dates, numbers, or identifiers unless the test controls them.
- Name constants or factory methods when a value has business meaning and is reused.
- Create separate fixtures per test when state can change; avoid sharing mutable lists or objects across tests.
- Test both valid data and data to reject so the validator does not merely block errors while failing to protect the happy path.
- Do not create redundant duplicate tests that differ only in a value that does not affect the rule under test.

When a test fails, the data should help the reader immediately identify the cause. If a fixture has many fields, use descriptive names or a builder with clear methods. Do not hide values that determine behavior behind layers of helpers.

## Avoiding Common Mistakes When Testing Data

### Merging Missing, Null, and Empty into One Case Without a Decision

A test that only sends `null` does not prove the system handles a missing field or an empty list properly. Define which cases are equivalent in the contract and test them separately when handling differs.

### Checking Duplicates Before Normalization

If the contract treats `"SKU-1"` and `" SKU-1 "` as the same ID, checking duplicates before trimming whitespace will let duplicate data slip through. The order of normalization and validation must be clearly specified and tested.

### Using an Overly Broad Assertion

Checking only that "an exception occurred" can miss the validator rejecting for the wrong reason. When the contract distinguishes a missing-field error from an empty error, assert the corresponding error code or error details.

### Duplicate Data Without a Defined Policy

Tests should not assume on their own whether the system drops, merges, or rejects duplicate data. Confirm the business rule first and write cases for both valid outcomes and limits.

### Testing Only the Validator While Ignoring Persistence Boundaries

Two concurrent requests can both pass a uniqueness check at the application layer. If uniqueness must be guaranteed on save, you need database constraints and integration tests for appropriate conflict errors.

### Using Uncontrolled Random Data

Tests can fail flakily when random data happens to hit an edge case. Use a fixed seed or explicitly specified data; if property-based testing generates data, reporting must allow reproducing the failing case.

## Red–Green–Refactor Workflow for Data Contracts

Apply the TDD cycle to each data partition in sequence:

1. **Red:** pick a concrete scenario, such as missing `lines`, and write a test expressing the expected outcome. Run the test and confirm it fails because the validator does not yet handle that case.
2. **Green:** add the minimal logic for the test to pass. Do not rush to handle every data type when only one concrete requirement is in front of you.
3. **Refactor:** extract shared normalization or validation logic when it makes the code clearer. Rerun existing tests to ensure previously specified behaviors remain intact.
4. **Repeat:** add tests for empty lists, null elements, invalid values, and duplicate data according to the contract.
5. **Expand boundaries:** if a rule needs a repository or external service, inject the dependency via the constructor and use a test double for unit tests; add integration tests when you need to verify real boundaries.

After each cycle, verify the happy path as well. A validator that rejects bad data yet accidentally rejects valid data is still a broken implementation. Keep tests for normal data alongside boundary case tests.

## Practice Roadmap

| Stage | Exercise | Passing sign |
| --- | --- | --- |
| 1. Classify inputs | Write a table for missing, null, empty, blank, and valid | Can explain the meaning of each state per contract |
| 2. Single-field validation | Test required strings, positive quantities, and limits | Has valid, invalid, and boundary-value tests |
| 3. Collection validation | Test empty lists, null elements, and duplicate data | Duplicate policy is defined and enforced consistently |
| 4. Data normalization | Test whitespace, casing, and formatting | Normalization happens before relevant comparisons |
| 5. Business checks | Test cross-field constraints and references | Distinguishes format errors from business violations |
| 6. Integration tests | Check uniqueness constraints and save conflicts | Test suite covers the exact boundary where uniqueness is guaranteed |

When test data faithfully reflects the contract, each test becomes a clear example of what the system accepts and rejects. This helps the team catch false data assumptions early, keep TDD feedback reliable, and change validation rules while still knowing which behaviors need protection.
