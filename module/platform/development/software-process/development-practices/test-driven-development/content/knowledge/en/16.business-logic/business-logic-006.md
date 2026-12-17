# Developing a Data Parser or Transformer by Small Examples

In the **Business Logic** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, a parser converts raw input data into a structure the program can process; a transformer turns that structure into a normalized form or a model suited to the business domain. These are ideal components for practicing Test-Driven Development (TDD), because each rule can be described with small examples, tests run quickly, and behavior expands incrementally as new cases emerge.

This lesson uses a simple product-line format for importing inventory data. Each line has a product code, quantity, and unit price. We will develop the parser via the Red–Green–Refactor cycle, test valid and invalid data, and then add a transformer that normalizes product codes. Examples use Java and JUnit 5; the same principles apply to parsers and transformers in other languages.

## Define the Format Before Writing Tests

First, describe the exact input data and business rules. In this example, a row has the format:

~~~text
sku,quantity,unitPrice
~~~

Concrete example:

~~~text
SKU-01,2,15000
~~~

Agreed rules:

- Each line has exactly three fields, separated by commas.
- **sku** is a non-empty product code. Leading and trailing whitespace is trimmed.
- **quantity** is a positive integer.
- **unitPrice** is a non-negative integer, expressed in the smallest currency unit used by the system.
- Whitespace around each field is trimmed before conversion.
- Lines with missing fields, extra fields, blank required fields, or malformed numbers must be rejected.
- This example format does not support commas inside quoted fields. If real data requires full CSV rules, use a dedicated CSV library rather than hand-extending a simple parser.

Locking down the grammar gives tests clear expected outcomes. If requirements leave whitespace, negative numbers, zero, or field counts unspecified, clarify them before turning temporary assumptions into a contract.

## Start with One Valid Example

We want the parser to turn the line **SKU-01,2,15000** into a structured object:

~~~java
record ProductRow(String sku, int quantity, long unitPrice) {}
~~~

Write the first test using JUnit 5:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductRowParserTest {
    @Test
    void parsesOneProductRow() {
        ProductRowParser parser = new ProductRowParser();

        ProductRow result = parser.parse("SKU-01,2,15000");

        assertEquals(
            new ProductRow("SKU-01", 2, 15_000),
            result
        );
    }
}
~~~

Initially, the **ProductRowParser** class or **parse** method does not exist yet, so the code will not compile. This is feedback about the API being sketched; it is not yet an assertion failure. Create the minimal class and method signature so the test compiles and is discovered by JUnit.

A temporary implementation returning a fixed result makes the first example pass:

~~~java
final class ProductRowParser {
    ProductRow parse(String input) {
        return new ProductRow("SKU-01", 2, 15_000);
    }
}
~~~

This is only a probing step to expose the limitation of a single example. The code matches the literal data written in the test and does not yet parse actual input.

## Add a Second Example to Eliminate Overly Specific Solutions

Add another row with a different SKU, quantity, and unit price:

~~~java
@Test
void parsesAnotherProductRow() {
    ProductRowParser parser = new ProductRowParser();

    ProductRow result = parser.parse("SKU-02,5,3200");

    assertEquals(
        new ProductRow("SKU-02", 5, 3_200),
        result
    );
}
~~~

The new test fails against the hardcoded implementation. It proves the parser must read fields from the input. Now we can implement field splitting:

~~~java
final class ProductRowParser {
    ProductRow parse(String input) {
        String[] columns = input.split(",", -1);

        return new ProductRow(
            columns[0],
            Integer.parseInt(columns[1]),
            Long.parseLong(columns[2])
        );
    }
}
~~~

The **-1** parameter in **split** preserves trailing empty fields, helping detect missing data such as **SKU-01,2,**. Rerun both tests. Both should pass when the fields are properly formatted.

This is a justified generalization step: the second example eliminates returning a constant object and leads to splitting and parsing the fields. There is no need yet to add a framework or generic parser for every format.

## Handle Whitespace and Edge Cases

Input data from files or users often contains extra whitespace. According to the agreed grammar, the parser must trim whitespace around each field.

Write a test:

~~~java
@Test
void trimsWhitespaceAroundFields() {
    ProductRowParser parser = new ProductRowParser();

    ProductRow result = parser.parse("  SKU-03 , 3 , 2500  ");

    assertEquals(
        new ProductRow("SKU-03", 3, 2_500),
        result
    );
}
~~~

This test fails if the parser passes raw strings containing spaces. Update the processing:

~~~java
String sku = columns[0].trim();
String quantityText = columns[1].trim();
String unitPriceText = columns[2].trim();
~~~

Then convert **quantityText** and **unitPriceText** instead of using the raw array elements directly.

Continue considering near-boundary cases:

- Empty product code after trimming.
- Quantity equal to 0.
- Negative quantity.
- Unit price equal to 0.
- Negative unit price.
- Line with only one or two fields.
- Line with more than three fields.
- Empty numeric field or field containing non-numeric characters.
- Numbers exceeding the range of **int** or **long**.

There is no need to put everything into one large test method. Each group can have a parameterized test or separate methods with behavior-describing names.

## Checking Invalid Data with JUnit 5

You can use **@ParameterizedTest** to verify many invalid lines sharing the same expected outcome:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductRowParserInvalidInputTest {
    private final ProductRowParser parser = new ProductRowParser();

    @ParameterizedTest
    @ValueSource(strings = {
        "SKU-01,2",
        "SKU-01,2,15000,extra",
        ",2,15000",
        "SKU-01,0,15000",
        "SKU-01,-1,15000",
        "SKU-01,two,15000",
        "SKU-01,2,-1",
        "SKU-01,2,not-a-price"
    })
    void rejectsInvalidRows(String input) {
        assertThrows(
            IllegalArgumentException.class,
            () -> parser.parse(input)
        );
    }
}
~~~

Test empty strings or **null** separately if the contract requires rejecting them:

~~~java
@Test
void rejectsNullInput() {
    ProductRowParser parser = new ProductRowParser();

    assertThrows(
        IllegalArgumentException.class,
        () -> parser.parse(null)
    );
}
~~~

**NumberFormatException** is a subclass of **IllegalArgumentException**. However, if the API wants to provide consistent messages, the parser can catch conversion errors and throw **IllegalArgumentException** with context about the invalid field. Never catch broad **Exception** and swallow it, as programming errors or unexpected failures could be hidden.

## Completing the Parser in Small Steps

A complete implementation following the stated grammar might look like:

~~~java
final class ProductRowParser {
    ProductRow parse(String input) {
        if (input == null) {
            throw new IllegalArgumentException("row is required");
        }

        String[] columns = input.split(",", -1);
        if (columns.length != 3) {
            throw new IllegalArgumentException(
                "row must contain exactly three fields"
            );
        }

        String sku = columns[0].trim();
        if (sku.isEmpty()) {
            throw new IllegalArgumentException("sku is required");
        }

        int quantity = parseInteger(columns[1].trim(), "quantity");
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        long unitPrice = parseLong(columns[2].trim(), "unitPrice");
        if (unitPrice < 0) {
            throw new IllegalArgumentException(
                "unitPrice must be non-negative"
            );
        }

        return new ProductRow(sku, quantity, unitPrice);
    }

    private int parseInteger(String value, String fieldName) {
        try {
            return Integer.parseInt(value);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                fieldName + " must be an integer",
                error
            );
        }
    }

    private long parseLong(String value, String fieldName) {
        try {
            return Long.parseLong(value);
        } catch (NumberFormatException error) {
            throw new IllegalArgumentException(
                fieldName + " must be an integer",
                error
            );
        }
    }
}
~~~

During TDD, you do not need to write this entire implementation right after the first test. Add each piece as its corresponding test arrives:

1. Parse one valid row.
2. Parse a second row with different data.
3. Trim whitespace around fields.
4. Reject wrong field counts.
5. Reject blank product codes.
6. Reject non-integer or non-positive quantities.
7. Reject non-integer or negative unit prices.
8. Reject **null** input.

After each step, run the new test to confirm Red stems from behavior. Write the smallest amount of code to reach Green, then rerun all prior tests.

## Using Parameterized Tests for Valid Rows

Valid examples can be grouped using **@CsvSource**:

~~~java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductRowParserValidInputTest {
    private final ProductRowParser parser = new ProductRowParser();

    @ParameterizedTest
    @CsvSource({
        "'SKU-01,2,15000', SKU-01, 2, 15000",
        "'SKU-02,1,0', SKU-02, 1, 0",
        "'SKU-03,100,999999', SKU-03, 100, 999999"
    })
    void parsesValidRows(
        String input,
        String expectedSku,
        int expectedQuantity,
        long expectedUnitPrice
    ) {
        assertEquals(
            new ProductRow(
                expectedSku,
                expectedQuantity,
                expectedUnitPrice
            ),
            parser.parse(input)
        );
    }
}
~~~

Each row is an independent example. Choose data that covers meaningful partitions: minimum valid quantity, zero unit price, and larger values. Do not use a long list of similar numbers if they do not verify any additional rules.

For deeply nested structures, you can construct expected objects via factories or builders. Make sure expected values are defined independently from the parser under test; calling the parser to construct expected objects can cause the same bug to appear on both sides.

## Adding a Data Transformation Step After Parsing

The parser turns strings into typed structures. A transformer can further normalize the data before passing it into the business domain. For example, system convention requires product codes to be stored in uppercase regardless of whether the user entered uppercase or lowercase letters.

Create the target data type:

~~~java
record InventoryItem(
    String sku,
    int quantity,
    long unitPrice
) {}
~~~

Write a test for the transformer:

~~~java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductRowTransformerTest {
    @Test
    void normalizesSkuToUppercase() {
        ProductRowTransformer transformer = new ProductRowTransformer();

        InventoryItem result = transformer.transform(
            new ProductRow("sku-04", 3, 2_500)
        );

        assertEquals(
            new InventoryItem("SKU-04", 3, 2_500),
            result
        );
    }
}
~~~

Implement the transformation:

~~~java
import java.util.Locale;

final class ProductRowTransformer {
    InventoryItem transform(ProductRow row) {
        return new InventoryItem(
            row.sku().toUpperCase(Locale.ROOT),
            row.quantity(),
            row.unitPrice()
        );
    }
}
~~~

Use **Locale.ROOT** so uppercase conversion does not depend on the locale of the machine running the tests. If product code rules have specific character mappings or normalization conventions, express them with additional examples rather than assuming every string transforms identically.

The parser and transformer have distinct responsibilities:

- The parser validates input structure and converts fields into appropriate data types.
- The transformer applies normalization rules or maps to the target model.
- The persistence component or import service orchestrates the steps and handles external dependencies.

Separating responsibilities speeds up testing each rule and makes it clear whether a bug lies in input formatting or transformation rules.

## Combining a Real Parser with a Fake at the Persistence Boundary

If transformed data needs to be saved to a repository, the real parser and transformer can be used directly in unit tests. Because the repository is an I/O boundary, it can be replaced with a fake to inspect stored data.

Example interface and service:

~~~java
interface InventoryRepository {
    void save(InventoryItem item);
}

final class ProductImportService {
    private final ProductRowParser parser;
    private final ProductRowTransformer transformer;
    private final InventoryRepository repository;

    ProductImportService(
        ProductRowParser parser,
        ProductRowTransformer transformer,
        InventoryRepository repository
    ) {
        this.parser = parser;
        this.transformer = transformer;
        this.repository = repository;
    }

    void importRow(String input) {
        ProductRow row = parser.parse(input);
        InventoryItem item = transformer.transform(row);
        repository.save(item);
    }
}
~~~

Fake repository in tests:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryInventoryRepository implements InventoryRepository {
    private final List<InventoryItem> savedItems = new ArrayList<>();

    @Override
    public void save(InventoryItem item) {
        savedItems.add(item);
    }

    List<InventoryItem> savedItems() {
        return List.copyOf(savedItems);
    }
}
~~~

Testing the import flow:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ProductImportServiceTest {
    @Test
    void parsesTransformsAndStoresProductRow() {
        InMemoryInventoryRepository repository =
            new InMemoryInventoryRepository();
        ProductImportService service = new ProductImportService(
            new ProductRowParser(),
            new ProductRowTransformer(),
            repository
        );

        service.importRow(" sku-05 , 2 , 15000 ");

        assertEquals(
            List.of(new InventoryItem("SKU-05", 2, 15_000)),
            repository.savedItems()
        );
    }
}
~~~

The real parser and transformer run in the test. The fake replaces only the repository so no database is needed. This combination verifies the path from raw input string to normalized data handed off for storage.

You can add a test confirming invalid rows are not stored:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void invalidRowIsNotStored() {
    InMemoryInventoryRepository repository =
        new InMemoryInventoryRepository();
    ProductImportService service = new ProductImportService(
        new ProductRowParser(),
        new ProductRowTransformer(),
        repository
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.importRow("SKU-05,zero,15000")
    );

    assertEquals(List.of(), repository.savedItems());
}
~~~

If you need to test SQL, transactions, or mappings of the real repository, add integration tests against a test database. A fake repository does not prove those integration details work properly.

## Clarifying Errors and Keeping the Contract Stable

A parser should report errors clearly enough that callers know which field is invalid. You can use exceptions with specific messages or a structured error result type if the application needs to collect multiple errors in a single import pass.

| Situation | Appropriate response |
|---|---|
| Missing or extra fields | Row structure error |
| Blank SKU | SKU field validation error |
| Non-integer quantity | Quantity conversion error |
| Zero or negative quantity | Quantity business rule error |
| Non-integer unit price | Unit price conversion error |
| Negative unit price | Unit price business rule error |
| Valid data | Return `ProductRow` |

Do not depend on the exact wording of standard-library exceptions if that message is not part of the public contract. You can verify the exception type or stable error code; check application-defined messages when their content is meaningful to callers.

If the system needs to import a file with thousands of rows, deciding whether to handle errors per row or reject the entire file must be specified separately. A single-row parser should stay focused on parsing one row. The file import service can decide whether to continue, collect errors with line numbers, or abort the transaction based on business requirements.

## Cases Easily Overlooked

When developing a parser or transformer, beyond the common valid path, consider:

- Empty strings and whitespace-only strings.
- Empty fields at the beginning, middle, or end of a row.
- Extra delimiters.
- Whitespace around each field.
- Negative numbers, zero, and type-overflow values.
- Unicode characters or product codes with hyphens.
- Locale effects on case conversion or number formatting.
- Duplicate data and rules for handling re-imports.
- Whether row ordering must be preserved.
- Whether one erroneous row alters already-saved data.

Only include rules in the contract that are actually required. If the format allows commas inside quoted fields, a simple **split** parser is no longer sufficient; choose a CSV library and write tests against the real grammar. Do not silently patch a hand-written parser with ad-hoc special cases.

## TDD Workflow for Parsers and Transformers

You can apply the following cadence for each rule:

1. **Write one small example:** pick an input row and its expected structure or result.
2. **Run to see Red:** confirm the test is discovered; if the API does not exist yet, create minimal declarations so the code compiles.
3. **Read the failure reason:** distinguish compilation errors, conversion errors, validation errors, and assertion failures.
4. **Write minimal code:** add only the operations needed for the new example to pass.
5. **Add differentiating examples:** pick another input that exposes overly specific solutions or missed conditions.
6. **Refactor:** extract transformation steps, clarify names, and group validation rules while the test suite is green.
7. **Rerun all related tests:** ensure earlier examples still pass.
8. **Update the test list:** record verified rules and cases needing clarification.

There is no need to build the entire parser, transformer, and repository before having tests. Each new example supplies the feedback needed for a just-enough design. If a case fails because expected data is wrong or the grammar is not yet agreed upon, clarify the requirement before changing code.

## Pre-Completion Review Checklist

- Input grammar is clearly described and free of contradictions.
- Valid examples use varied data to avoid hardcoded solutions.
- Whitespace, field counts, and data types are tested.
- Blank required fields, malformed numbers, and out-of-range values are rejected.
- Transformation rules are tested independently from parsing.
- Expected values come from requirements, not by running the code under test.
- Parsers and transformers do not depend on I/O unnecessarily.
- Repositories or external services are replaced with test doubles in unit tests when appropriate.
- Separate integration tests exist when real system connectivity must be verified.
- Tests run independently, repeatably, and verify state after errors.

Developing a parser or transformer by small examples clarifies data rules before code grows complex. Start with one valid row, add another example to eliminate overly specific implementations, and then test whitespace, boundary fields, and malformed data. When the parser, transformer, and persistence boundary each have distinct responsibilities, the Red–Green–Refactor cycle gives fast feedback, pinpoints errors easily, and supports safe changes to business logic.
