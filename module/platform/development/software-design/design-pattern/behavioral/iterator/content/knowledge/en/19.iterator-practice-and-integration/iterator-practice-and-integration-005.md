# Writing Bidirectional List Processing with ListIterator

`ListIterator` allows traversing a `List` in both forward and backward directions while providing operations to insert, replace, and remove elements at the cursor position. When processing a list bidirectionally, it is important to understand which two elements the cursor sits between and which element counts as the one most recently returned by `next()` or `previous()`.

This lesson builds a practical list processing workflow: traversing from start to finish to normalize and enrich data, then returning from end to start to eliminate items that are no longer valid. This approach demonstrates the benefit of `Iterator`: processing code relies solely on the traversal contract without needing to know whether the `List` stores elements in an array or another structure.

## Objectives

After this lesson, learners will be able to:

- Explain `ListIterator` cursor positioning and the difference between `next()` and `previous()`.
- Start a traversal from the beginning or end of a list using `listIterator()`.
- Combine `hasNext()`, `next()`, `hasPrevious()`, and `previous()` to process in both directions.
- Use `set()`, `add()`, and `remove()` in the proper state during traversal.
- Write a two-pass list processing operation and test both results and edge cases.

## 1. ListIterator and Cursor Positioning

`ListIterator` is an `Iterator` specialized for `List`. In addition to `hasNext()`, `next()`, `remove()`, and `forEachRemaining()` inherited from `Iterator`, it provides `hasPrevious()`, `previous()`, `nextIndex()`, `previousIndex()`, `set()`, and `add()`.

Imagine the cursor sitting between two elements. It does not point directly at a fixed element. `next()` retrieves the element to the right of the cursor and moves the cursor right; `previous()` retrieves the element to the left of the cursor and moves the cursor left.

For the list `[A, B, C]`, the main states are as follows:

| Cursor position | nextIndex() | previousIndex() | next() will return | previous() will return |
|---|---:|---:|---|---|
| Before A | 0 | -1 | A | None |
| Between A and B | 1 | 0 | B | A |
| Between B and C | 2 | 1 | C | B |
| After C | 3 | 2 | None | C |

`nextIndex()` is the index that the next `next()` call will return; `previousIndex()` is the index that the next `previous()` call will return. When the cursor is at the start, `previousIndex()` is `-1`. When the cursor is at the end, `nextIndex()` equals the list size.

### Starting from the Beginning of the List

Calling `listIterator()` with no arguments places the cursor at the initial position:

~~~java
List<String> names =
        new ArrayList<>(Arrays.asList("An", "Bình", "Chi"));
ListIterator<String> cursor = names.listIterator();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
~~~

After the loop, the cursor is at the end of the list. `hasNext()` returns `false` because no elements remain to the right of the cursor.

### Starting from the End of the List

Pass the list size to `listIterator(int index)` to position the cursor at the end:

~~~java
ListIterator<String> cursor = names.listIterator(names.size());

while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
~~~

The loop prints `Chi`, `Bình`, `An`. The passed index must be in the range `0` to `size()`; otherwise, `listIterator(index)` throws `IndexOutOfBoundsException`.

## 2. Switching Direction Between next() and previous()

`next()` and `previous()` move the same cursor in opposite directions. If you just called `next()` and received `B`, the cursor now sits immediately after `B`. Calling `previous()` right afterward returns `B` itself and moves the cursor back before `B`.

~~~java
List<String> names =
        new ArrayList<>(Arrays.asList("A", "B", "C"));
ListIterator<String> cursor = names.listIterator();

System.out.println(cursor.next());     // A
System.out.println(cursor.next());     // B
System.out.println(cursor.previous()); // B
System.out.println(cursor.next());     // B
System.out.println(cursor.next());     // C
~~~

Switching direction does not create a new traversal and does not reset the cursor. It continues from the current position. Therefore, if a program calls `next()` then `previous()` consecutively, the just-retrieved element may be returned a second time.

When no elements remain in the active traversal direction, `hasNext()` or `hasPrevious()` returns `false`. Calling `next()` when `hasNext()` is `false`, or calling `previous()` when `hasPrevious()` is `false`, throws `NoSuchElementException`. Loops should check the appropriate condition before retrieving an element.

## 3. Forward Pass: Normalizing and Inserting Data

The forward pass is well-suited for reading each item in order, removing invalid items, and normalizing values. `set()` can be used to replace the element just returned by `next()`.

For example, a task list might contain extra whitespace or blank items:

~~~java
List<String> tasks = new ArrayList<>(Arrays.asList(
        "  urgent: fix bug  ",
        "   ",
        "normal: update docs",
        "obsolete: old task",
        "urgent: patch release"
));

ListIterator<String> cursor = tasks.listIterator();
while (cursor.hasNext()) {
    String raw = cursor.next();

    if (raw == null || raw.trim().isEmpty()) {
        cursor.remove();
        continue;
    }

    String task = raw.trim();
    cursor.set(task);

    if (task.startsWith("urgent:")) {
        cursor.add("[review]");
    }
}
~~~

The traversal above performs three actions:

- Removes `null` or whitespace-only items using `remove()`.
- Normalizes valid items with `trim()` and `set()`.
- Inserts a `[review]` tag immediately after every item starting with `urgent:`.

After `add()` inserts the tag, the cursor sits immediately after the newly added element. Consequently, the next `next()` call fetches the next original item rather than revisiting the newly inserted tag. This is important to remember so the loop does not reprocess the element it just added.

`add()` inserts an element at the cursor position. It does not replace the element just returned by `next()`. To replace the current element, use `set()`; to remove the current element, use `remove()`.

## 4. Backward Pass: Reviewing and Removing Old Items

After the forward pass above, the cursor is at the end of the list. We can continue using that same `ListIterator` to walk back from end to start. For example, removing obsolete tasks:

~~~java
while (cursor.hasPrevious()) {
    String task = cursor.previous();

    if (task.startsWith("obsolete:")) {
        cursor.remove();
    }
}
~~~

`previous()` returns the element to the left of the cursor and shifts the cursor left. When `remove()` is called after `previous()`, the just-returned element is removed from the list. The loop continues from the adjusted cursor position, so there is no need to manually decrement an index.

If the initial list is:

~~~java
[
  "  urgent: fix bug  ",
  "   ",
  "normal: update docs",
  "obsolete: old task",
  "urgent: patch release"
]
~~~

After both passes, the result is:

~~~java
[
  "urgent: fix bug",
  "[review]",
  "normal: update docs",
  "urgent: patch release",
  "[review]"
]
~~~

The forward pass processes from start to end; the backward pass reviews remaining elements from end to start. Both passes share the same cursor, so the ending position of the first pass is the starting position of the second pass.

## 5. Complete Integrated Program

Encapsulating the workflow in a method decouples the algorithm from the input data. The following method accepts a `List` and mutates it in place using operations supported by `ListIterator`:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

public class TaskProcessor {

    public static void process(List<String> tasks) {
        ListIterator<String> cursor = tasks.listIterator();

        // Forward pass: remove empty items, normalize, and insert tags.
        while (cursor.hasNext()) {
            String raw = cursor.next();

            if (raw == null || raw.trim().isEmpty()) {
                cursor.remove();
                continue;
            }

            String task = raw.trim();
            cursor.set(task);

            if (task.startsWith("urgent:")) {
                cursor.add("[review]");
            }
        }

        // Cursor is at the end: walk back to remove obsolete items.
        while (cursor.hasPrevious()) {
            String task = cursor.previous();

            if (task.startsWith("obsolete:")) {
                cursor.remove();
            }
        }
    }

    public static void main(String[] args) {
        List<String> tasks = new ArrayList<>(Arrays.asList(
                "  urgent: fix bug  ",
                "   ",
                "normal: update docs",
                "obsolete: old task",
                "urgent: patch release"
        ));

        process(tasks);
        System.out.println(tasks);
    }
}
~~~

Printed output:

~~~text
[urgent: fix bug, [review], normal: update docs, urgent: patch release, [review]]
~~~

The method does not need to access array indices or manually shift elements. `ListIterator` manages positions and adjusts the cursor upon insertion or removal. Processing code only needs to follow the contract of those operations.

## 6. Rules for Using set(), add(), and remove()

The three update operations have different usage preconditions. Knowing these conditions helps avoid `IllegalStateException` and prevents modifying the wrong element.

| Operation | Effect | Preconditions and Cursor Impact |
|---|---|---|
| `set(value)` | Replaces the element most recently returned by `next()` or `previous()` | Must have an eligible `next()` or `previous()` call; no `add()` or `remove()` may occur after retrieving that element |
| `remove()` | Removes the element most recently returned by `next()` or `previous()` | Can remove only once per successful `next()`/`previous()`; after removal, cannot `set()` or `remove()` that element again |
| `add(value)` | Inserts an element immediately at the cursor position | Can be called at the current position; the cursor rests after the newly inserted element, and `set()`/`remove()` are invalid until the next `next()`/`previous()` |

Some valid operation sequences:

- `next()` → `set(value)`: replaces the just-retrieved element.
- `previous()` → `remove()`: removes the element just retrieved while moving backward.
- `next()` → `add(value)` → `next()`: inserts after the just-retrieved element, then retrieves the next element in the list.
- `previous()` → `set(value)` → `previous()`: replaces the just-retrieved element, then continues moving backward.

Some invalid operation sequences:

- `remove()` immediately after creating the iterator, before any `next()`/`previous()`.
- `remove()` twice consecutively without a new `next()`/`previous()` in between.
- `set()` after `add()` or `remove()` without calling a new `next()`/`previous()`.
- Calling `next()` at the end of the list or `previous()` at the beginning of the list.

If the iterator or `List` does not support updates, the corresponding operation may throw `UnsupportedOperationException`. Do not assume every `ListIterator` can modify the list merely because the interface declares update methods; rely on the contract of the specific implementation.

## 7. Testing Processing Results and Direction Switching

Tests should verify both the final element order and key cursor movements. JUnit 5 can be used to test the `process()` method:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import org.junit.jupiter.api.Test;

class TaskProcessorTest {

    @Test
    void processesTasksInForwardAndBackwardPasses() {
        List<String> tasks = new ArrayList<>(Arrays.asList(
                "  urgent: fix bug  ",
                "   ",
                "normal: update docs",
                "obsolete: old task",
                "urgent: patch release"
        ));

        TaskProcessor.process(tasks);

        assertEquals(Arrays.asList(
                "urgent: fix bug",
                "[review]",
                "normal: update docs",
                "urgent: patch release",
                "[review]"
        ), tasks);
    }
}
~~~

Beyond integration tests, directly test bidirectional behavior and cursor updates:

~~~java
@Test
void canMoveForwardThenBackwardAcrossTheSameElement() {
    List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C"));
    ListIterator<String> cursor = values.listIterator();

    assertEquals("A", cursor.next());
    assertEquals("B", cursor.next());
    assertEquals(1, cursor.previousIndex());
    assertEquals("B", cursor.previous());
    assertEquals("B", cursor.next());
    assertEquals("C", cursor.next());
}

@Test
void addAndRemoveAdjustTheListDuringTraversal() {
    List<String> values =
            new ArrayList<>(Arrays.asList("A", "B", "C"));
    ListIterator<String> cursor = values.listIterator();

    assertEquals("A", cursor.next());
    cursor.set("a");
    cursor.add("inserted");
    assertEquals("B", cursor.next());
    assertEquals("B", cursor.previous());
    cursor.remove();

    assertEquals(Arrays.asList("a", "inserted", "C"), values);
}
~~~

In the second case, `set()` replaces `A` with `a`. `add()` inserts `inserted` after `a` and places the cursor after the new element. `next()` retrieves `B`; `previous()` returns `B` again; `remove()` deletes `B`. The result confirms that update operations apply to the exact most recently returned element.

## 8. Edge Cases to Handle

| Case | Behavior to Verify |
|---|---|
| Empty list | `hasNext()` and `hasPrevious()` are both `false`; do not call `next()`/`previous()` |
| Single-element list | Can retrieve the element with `next()`, go back with `previous()`, then re-check boundaries |
| Cursor at the beginning | `previousIndex()` equals `-1`; `previous()` throws `NoSuchElementException` |
| Cursor at the end | `nextIndex()` equals `size()`; `next()` throws `NoSuchElementException` |
| Insertion at the start or end | `add()` inserts at the current cursor; verify order and cursor position after insertion |
| Removing element just retrieved via `previous()` | That element is removed from the list; traversal continues from the adjusted position |
| Multiple consecutive items to remove | Call `remove()` after each successful `next()`/`previous()`; do not call `remove()` repeatedly for the same element |
| Null items or empty strings | Check before calling `trim()` or operating on element contents |

With an empty list, neither `while` loop runs and the processing method requires no special branch. With a single-element list, the forward pass may process that element and the backward pass may encounter it again. This is expected behavior since the two passes traverse the same list from opposite directions.

## 9. Common Mistakes in Bidirectional ListIterator Traversal

- **Confusing which element `previous()` returns:** `previous()` returns the element to the left of the cursor. If `next()` was just called, `previous()` may return the exact same element just retrieved.
- **Using indices as in array traversal:** after `add()` or `remove()`, list size and element positions change. Continue using `hasNext()`/`next()` or `hasPrevious()`/`previous()` rather than manually incrementing or decrementing indices.
- **Calling `add()` and expecting `next()` to return the newly inserted element:** after `add()`, the cursor already sits after the new element. `next()` will retrieve the element originally after the insertion point; `previous()` immediately after `add()` is what returns the newly inserted element.
- **Calling `set()` without a recently retrieved element:** `set()` is not an insert operation. A prior successful `next()` or `previous()` is required, with no intervening `add()`/`remove()` invalidating `set()` eligibility.
- **Removing multiple elements while forgetting to fetch a new element:** each `remove()` deletes only the element most recently returned by `next()`/`previous()`. The next removal requires a new element retrieval.
- **Creating another iterator while updating the list:** structural modifications through another iterator or directly through `List` can cause the current iterator to fail-fast. Use a single iterator for the update sequence or follow an appropriate synchronization mechanism.
- **Assuming `ListIterator` can always modify data:** unmodifiable lists may throw `UnsupportedOperationException` when `add()`, `set()`, or `remove()` is called.

## 10. Practice Exercises

1. Create a list of student names. Traverse from start to end to remove blank names and normalize whitespace. Then traverse from end to start to remove names prefixed with `test:`.
2. Create a list of integers. Traverse forward to replace negative numbers with `0` via `set()`. Traverse backward to remove consecutive `0`s according to a rule of your choice. State the rule explicitly so the result does not rely on guesswork.
3. Use `listIterator(size())` to print a list in reverse order. Add checks for `nextIndex()` and `previousIndex()` at the start, middle, and end of the list.
4. Insert a tag after every element matching a condition using `add()`. Explain why the forward loop does not loop infinitely on the newly inserted element.
5. Write tests for an empty list, a single-element list, and removing the last element via `previous()` followed by `remove()`.
6. Replace `ArrayList` with a `List` implementation that does not support updates. Observe which operations throw `UnsupportedOperationException` and explain why based on the implementation's contract.

## Conclusion

`ListIterator` enables an algorithm to traverse a `List` forward and then back again using a single cursor. `next()` and `previous()` fetch elements on either side of the cursor; `set()`, `add()`, and `remove()` update elements according to distinct state rules. Splitting the problem into a forward pass to normalize/insert and a backward pass to review/remove keeps processing code clear without manual index management after every list modification.
