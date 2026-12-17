# Renaming, Extracting Methods, and Moving Responsibilities in Small Steps

In the **Refactoring** chapter of module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, refactoring is changing the internal structure of code while preserving observable behavior. Renaming, extracting methods, and moving responsibilities are common operations used to make code easier to read, test, and extend. In Test-Driven Development (TDD), a green test suite provides the evidence needed to carry out these changes safely.

A refactoring pass should have small scope and a clear goal. Make one structural change, rerun tests, inspect the results, and only then move on to the next change. If you both alter structure and add business rules, when tests fail it becomes hard to tell whether the cause lies in the new behavior or in the refactoring.

## Refactoring Starts from Verified Behavior

Before editing, you must know what the current code must continue to do. Read the relevant tests and identify the observable contract: inputs, return values, updated state, exceptions, and meaningful external interactions.

For example, a service generates order receipt text. Given an order with ID A-17 and one line item Notebook with quantity 2, the result must be:

~~~text
Order A-17
Notebook x 2
~~~

A JUnit 5 test can verify that exact content:

~~~java
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class OrderServiceTest {
    @Test
    void createsReceiptWithOrderHeaderAndLines() {
        Order order = new Order(
            "A-17",
            List.of(new OrderLine("Notebook", 2))
        );
        OrderService service = new OrderService();

        assertEquals(
            "Order A-17\nNotebook x 2\n",
            service.createReceipt(order)
        );
    }
}
~~~

In the example, the data model can be declared with Java records:

~~~java
import java.util.List;

record Order(String id, List<OrderLine> lines) {}

record OrderLine(String name, int quantity) {}
~~~

Suppose the initial implementation places all formatting logic inside OrderService:

~~~java
final class OrderService {
    String createReceipt(Order order) {
        StringBuilder text = new StringBuilder();
        text.append("Order ").append(order.id()).append('\n');

        for (OrderLine line : order.lines()) {
            text.append(line.name())
                .append(" x ")
                .append(line.quantity())
                .append('\n');
        }

        return text.toString();
    }
}
~~~

The test describes the behavior to preserve. Before refactoring, run the relevant tests and confirm they are green. If tests do not yet exist for important outputs, add characterization tests to record the currently verified behavior.

## Renaming to Express True Meaning

Variable, method, and class names are an important part of design. Generic names like result, data, process, or doWork force readers to trace many lines of code to understand their role. Renaming makes meaning appear right at the call site.

In the example, the variable text holds the receipt content. Rename it to receiptText:

~~~java
StringBuilder receiptText = new StringBuilder();
receiptText.append("Order ").append(order.id()).append('\n');
~~~

Renaming does not alter data or results. It only clarifies the meaning of the object. The new name should describe its role in the current context, short enough to read easily and specific enough to avoid confusion.

### Performing Safe Rename

In the IDE, use Rename Symbol or Refactor → Rename instead of project-wide text find-and-replace. Refactoring tools recognize references to the exact variable, method, or class and update related usage sites accordingly.

A suitable workflow:

1. Place the cursor on the name to be changed.
2. Choose Rename from the Refactor menu or IDE shortcut.
3. Enter a meaningful new name.
4. Preview the locations that will change if the IDE supports it.
5. Confirm the change and rerun tests.

If renaming a public method, examine all callers, other modules, and API contracts. A new name may make internal code clearer, yet it can also break compatibility with consuming components. For published APIs, it may be necessary to keep the old method as a compatibility layer or plan a version change.

Do not rename just to make names longer. Choose names that help readers understand responsibilities without extra explanation.

## Extracting a Method When a Code Block Has Distinct Meaning

A method should have one easily describable purpose. If a processing block can be expressed with a meaningful name and has clear inputs and outputs, it may be a candidate for Extract Method.

In OrderService, the loop formatting each order line is a step with its own meaning. We can extract it into an appendOrderLine method:

~~~java
final class OrderService {
    String createReceipt(Order order) {
        StringBuilder receiptText = new StringBuilder();
        receiptText.append("Order ").append(order.id()).append('\n');

        for (OrderLine line : order.lines()) {
            appendOrderLine(receiptText, line);
        }

        return receiptText.toString();
    }

    private void appendOrderLine(
        StringBuilder receiptText,
        OrderLine line
    ) {
        receiptText.append(line.name())
            .append(" x ")
            .append(line.quantity())
            .append('\n');
    }
}
~~~

The new method receives the necessary data via parameters. It does not depend on local variables of unclear origin or implicit object state. The name appendOrderLine expresses what the method does: appends the representation of one order line to the buffer.

### Recognizing Code Blocks That Should Be Extracted

A block of code may be suitable for Extract Method when:

- It performs a business or technical step that can be named clearly.
- Its inputs and results can be clearly identified.
- The current method mixes multiple levels of detail, making the main flow hard to read.
- The processing block can be reused or inspected independently.
- Extraction reduces duplication or clarifies responsibility boundaries.

Do not extract every few lines into a method. If the new name merely repeats syntax or forces readers to jump through many tiny methods without distinct meaning, the structure can become harder to understand. The goal is to clarify intent and responsibilities.

### Performing Safe Extract Method

In the IDE, select the code block to extract and use Refactor → Extract Method. The IDE typically analyzes variables read and written within the block, then proposes parameters and a return value.

Check the following points before accepting:

1. Does the selected block encompass the complete logic to extract?
2. Do the generated parameters accurately reflect the input data?
3. Is the return value clear if the block produces a result?
4. Does the new method name express intent rather than describe mechanical steps?
5. Are execution order and call count preserved?

If the block mutates an external variable, check how the IDE handles the return value or reference. After extracting, read both the calling method and the new method to ensure the flow remains easy to understand.

## Moving Responsibilities to the Right Place

A class may be doing too much. When a processing block belongs to another concept, we can move the method or related data to a more appropriate class. Move Method brings behavior to where the directly related data and responsibility live.

In the example, OrderService both coordinates order business logic and formats receipt text. Formatting is a distinct responsibility that can live in ReceiptFormatter. When moving it, keep OrderService's contract intact by delegating formatting to the new class.

~~~java
final class ReceiptFormatter {
    String format(Order order) {
        StringBuilder receiptText = new StringBuilder();
        receiptText.append("Order ").append(order.id()).append('\n');

        for (OrderLine line : order.lines()) {
            appendOrderLine(receiptText, line);
        }

        return receiptText.toString();
    }

    private void appendOrderLine(
        StringBuilder receiptText,
        OrderLine line
    ) {
        receiptText.append(line.name())
            .append(" x ")
            .append(line.quantity())
            .append('\n');
    }
}

final class OrderService {
    private final ReceiptFormatter receiptFormatter;

    OrderService(ReceiptFormatter receiptFormatter) {
        this.receiptFormatter = receiptFormatter;
    }

    String createReceipt(Order order) {
        return receiptFormatter.format(order);
    }
}
~~~

After the move, OrderService still provides createReceipt to callers. The responsibility of building the receipt string belongs to ReceiptFormatter. The new boundary gives each class a clearer reason to change: the service coordinates order operations, while the formatter decides how the receipt is presented.

The previous test can continue checking OrderService's public contract. Construction in the test changes to pass the formatter:

~~~java
OrderService service = new OrderService(new ReceiptFormatter());
~~~

The result assertion remains unchanged:

~~~java
assertEquals(
    "Order A-17\nNotebook x 2\n",
    service.createReceipt(order)
);
~~~

This is an important hallmark of refactoring: internal structure changes, yet the behavior observed by callers remains the same.

### Choosing Where to Place a Responsibility

Before moving a method, ask yourself:

- Which class owns the data the method uses most frequently?
- Which class's business concept is the method implementing?
- Does placing the method in the new class reduce unnecessary dependencies?
- Does the new class have a clear responsibility, or is it just a dumping ground for convenience methods?
- Do callers need to know about the new implementation detail?

Do not move a method solely because the current class has many lines. A new class is only helpful when it represents a meaningful responsibility boundary. If the new class needs to access too much private state of the old class, reconsider parameter design, interfaces, or data ownership.

## Executing in Small Steps in TDD

A practical refactoring sequence for the receipt example:

| Step | Change | What to Verify |
|---|---|---|
| 1 | Run the existing test suite | Behavior before refactoring is green |
| 2 | Rename text to receiptText | Output does not change |
| 3 | Extract appendOrderLine | Line contents and order do not change |
| 4 | Create ReceiptFormatter and move formatting logic | Formatter owns presentation responsibility |
| 5 | Have OrderService delegate to the formatter | Callers still receive the same result |
| 6 | Run all related tests | No existing behavior is broken |

After each step, rerun appropriate tests. If a change fails, fix it immediately while the scope of change is small. Do not keep stacking more refactorings when test status has not been verified.

An effective approach is to use a loop:

1. Choose a single structural change.
2. Execute it with refactoring tools or small controlled edits.
3. Read the diff to verify the scope and meaning of the change.
4. Run related tests.
5. If green, move to the next change; if red, find the cause and restore behavior.

## Keeping Tests Strong Enough to Protect Behavior

Tests help detect accidental changes in output, but only when they check important behaviors. For receipt formatting, beyond a single-line example, cases like these may be needed:

| Case | What to Verify |
|---|---|
| Order with multiple lines | Line ordering is preserved |
| Order with no product lines | Only the header is present |
| Product name with special characters | Content is preserved accurately |
| Different quantities | Each line displays the correct quantity |

There is no need to write tests for every internal detail of ReceiptFormatter if callers only care about output content. Tests should focus on stable contracts, avoiding dependence on variable names or which class holds a method.

If a new method has distinct logic needing many examples to verify, you can write tests directly for the new class. Still, keep a test at the OrderService level to confirm delegation did not change the behavior callers use.

For external dependencies such as repositories, clocks, or mail services, use appropriate test doubles to keep unit tests stable. When moving responsibilities across class boundaries, recheck dependency direction and ensure test doubles still simulate the contract accurately.

## When Refactoring Fails

If tests fail after a refactoring operation, identify the type of discrepancy:

- **Output changed:** the moved or extracted code may have altered order, conditions, or data.
- **New exception appeared:** parameters or dependencies may not be initialized properly.
- **Does not compile:** callers may not have been updated after renaming or moving a method.
- **Tests are no longer discovered:** source layout or test configuration may have changed.
- **Multiple tests fail at once:** find the first meaningful error, then see whether the remaining errors are consequences of it.

Prioritize fixing the root cause. If a structural change becomes hard to manage, you can revert just the most recent operation via refactoring history or version control, then re-apply it in smaller steps. Do not edit expected results just to make the test suite green if the business contract has not changed.

## Common Errors When Changing Structure

- **Renaming via plain-text find-and-replace:** can mistakenly alter unrelated strings, docs, or expressions.
- **Extracting a function while keeping a vague name:** the new method does not help readers understand intent.
- **Creating too many tiny methods:** execution flow becomes fragmented and hard to follow.
- **Moving a method while leaving its data in the old class:** the new class has to access too much state or take too many unnecessary parameters.
- **Changing behavior during refactoring:** makes it hard to tell whether test failure is caused by structure or by a new rule.
- **Running only one test after a change:** related callers or behaviors may be affected.
- **Skipping the diff review:** unintended changes can slip into the commit.

## Review Checklist Before Finishing

- Related tests are green before starting.
- Variable, method, and class names accurately reflect responsibilities.
- Each extracted function has a clear purpose and clear parameters.
- Responsibilities are moved to the class with matching data and reason to change.
- Callers and related references are safely updated.
- Observable behavior, processing order, and side effects are preserved.
- Related tests and the full necessary test suite pass.
- The diff contains only the intended structural changes.

Renaming, extracting methods, and moving responsibilities are small operations with direct impact on code readability and maintainability. When performed step by step on top of green tests, developers can improve structure while preserving the verified contract. After each change, reread the code, inspect the diff, and run tests to continue the TDD cycle with a clearer design.
