# Using ListIterator for Insertion, Removal, and Replacement During List Traversal

When you need to modify a `List<E>` during traversal, `ListIterator<E>` provides update operations tied to that traversal itself. `remove()` deletes the element just returned, `set(element)` replaces the element just returned, and `add(element)` inserts an element at the cursor position. Because the iterator manages the cursor and update state, clients can modify the list without manually shifting indices or desynchronizing the iterator.

To use these operations correctly, you need to understand that the cursor sits between two elements, distinguish the most recently returned element from the next element, and follow the calling preconditions for `add`, `set`, and `remove`. Not every `List` supports every modification operation; some fixed-size or read-only implementations throw `UnsupportedOperationException`.

## 1. Why update through ListIterator?

A `for-each` loop over a `List` uses an `Iterator` underneath. Calling `list.remove(...)` or `list.add(...)` directly inside the loop body can cause an active iterator to detect an external structural modification and throw `ConcurrentModificationException`.

Unsafe example with `ArrayList`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "", "Binh", "Chi"));

for (String name : names) {
    if (name.isEmpty()) {
        names.remove(name); // May cause ConcurrentModificationException
    }
}
```

If you only need to remove the current element, `Iterator.remove()` is appropriate. If you need to traverse while inserting, removing, or replacing elements in a list, `ListIterator` provides all three operations.

```java
ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}
```

The iterator knows the last returned element and the current cursor position, so the implementation can adjust state after removal. The client does not need to decrement an index manually or relocate the next element.

## 2. The cursor and the most recently returned element

`ListIterator` does not stand on an element. The cursor lies between two elements, and the direction of movement determines which element is returned:

- `next()` returns the element to the right of the cursor, then moves the cursor right.
- `previous()` returns the element to the left of the cursor, then moves the cursor left.
- `nextIndex()` is the index that `next()` will return.
- `previousIndex()` is the index that `previous()` will return.

For example, suppose a list has elements `A`, `B`, `C`. When the cursor is between `A` and `B`, `next()` returns `B`; afterward, the cursor is between `B` and `C`. If `previous()` is called immediately after, the iterator returns `B` again and moves the cursor back to its initial position.

This model matters when updating. `set()` and `remove()` act on the element most recently returned by `next()` or `previous()`, rather than acting on the element to the right of the cursor by default.

## 3. Inserting elements at the cursor with add()

`ListIterator.add(element)` inserts an element directly at the cursor position. After insertion, the cursor lies immediately after the new element. Therefore:

- The next `previous()` call will return the newly inserted element.
- The next `next()` call will return the element that was to the right of the cursor before insertion.
- `add()` does not require a preceding `next()` or `previous()` call.
- `add()` can be called multiple times consecutively; each new element is inserted at the current cursor.

Example inserting `"X"` between `"An"` and `"Binh"`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("X");

System.out.println(names);               // [An, X, Binh]
System.out.println(iterator.previous()); // X
System.out.println(iterator.next());     // X
System.out.println(iterator.next());     // Binh
```

When `listIterator(1)` is created, the cursor is before `"Binh"`. `add("X")` inserts `"X"` at that position and moves the cursor after `"X"`. `previous()` steps back and gets `"X"`; `next()` gets `"X"` again; the following `next()` gets `"Binh"`.

After adding, the next index increases by one:

```java
ListIterator<String> iterator = names.listIterator(1);
iterator.add("X");

System.out.println(iterator.previousIndex()); // 1
System.out.println(iterator.nextIndex());     // 2
```

`add()` clears the iterator's "last returned element" state. Therefore, you cannot call `set()` or `remove()` immediately after `add()` without a new `next()` or `previous()` call.

## 4. Deleting the just-traversed element with remove()

`ListIterator.remove()` removes the element most recently returned by `next()` or `previous()`. It deletes only once per movement that returned an element. After removal, you must call `next()` or `previous()` to establish the next updatable element.

Example removing empty strings:

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi")
);

ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh, Chi]
```

After `next()`, the cursor is after the just-returned element. When `remove()` deletes that element, subsequent elements shift left and the cursor is adjusted so the next `next()` does not skip the element that shifted into the deleted position.

### Removing after backward traversal

`remove()` also deletes the exact element just returned by `previous()`:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(names.size());

System.out.println(iterator.previous()); // Chi
iterator.remove();

System.out.println(names);               // [An, Binh]
System.out.println(iterator.previous()); // Binh
```

After `previous()` returns `"Chi"`, the cursor is already before `"Chi"`. Deleting this element does not need to shift the cursor further; the preceding element remains `"Binh"` and can be retrieved by the next `previous()`.

## 5. Replacing the just-traversed element with set()

`ListIterator.set(element)` replaces the element most recently returned by `next()` or `previous()`. It does not move the cursor and does not change the list's size.

```java
import java.util.Locale;

List<String> names = new ArrayList<>(Arrays.asList("an", "Binh", "chi"));
ListIterator<String> iterator = names.listIterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    iterator.set(name.toUpperCase(Locale.ROOT));
}

System.out.println(names); // [AN, BINH, CHI]
```

`set()` replaces the element just returned by `next()`. Since this is replacing a value at an existing position, the cursor continues from the next position. You can call `set()` multiple times after the same `next()` or `previous()` call, as long as neither `add()` nor `remove()` has been called since that movement.

Example replacing after backward traversal:

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator(names.size());

String last = iterator.previous(); // Chi
iterator.set("Chi Nguyen");

System.out.println(names); // [An, Binh, Chi Nguyen]
```

The replaced element is `"Chi"`, because that is what `previous()` just returned. If you want to replace the next element to the right of the cursor, call `next()` first before calling `set()`.

## 6. State rules for add, set, and remove

Update operations depend on the call history of `next()` and `previous()`. The following table assumes the implementation supports the corresponding modification operations; if the list does not support the operation, `UnsupportedOperationException` may be thrown regardless of cursor state:

| State before operation | `add(e)` | `set(e)` | `remove()` |
| --- | --- | --- | --- |
| Neither `next()` nor `previous()` called yet | Valid if the list supports addition | `IllegalStateException` | `IllegalStateException` |
| Just called `next()` or `previous()` | Valid; revokes eligibility to set/remove the just-returned element | Valid if supported | Valid if supported |
| Already called `set()` after the most recent movement | Valid; revokes eligibility to set/remove that element | `set()` can be called again | Valid if supported |
| Just called `add()` | Valid | `IllegalStateException` | `IllegalStateException` |
| Just called `remove()` | Valid | `IllegalStateException` | `IllegalStateException` |

Some rules to remember:

1. `remove()` can be called only once for the most recently returned element.
2. `set()` requires an element returned by `next()` or `previous()` with no `add()` or `remove()` since that movement.
3. Calling `set()` multiple times in a row remains valid because `set()` does not invalidate the last-returned-element state.
4. `add()` and `remove()` clear the state permitting `set()`/`remove()` on the previous element; you must move to another element before updating further.
5. Update operations are optional operations; lists that do not support them may throw `UnsupportedOperationException`.

Calling a supported operation in an invalid state causes the iterator to throw `IllegalStateException`. If the implementation does not support the operation, it throws `UnsupportedOperationException`. These two exceptions describe two different problems.

## 7. Combining insertion, removal, and replacement in one traversal

A list-processing workflow may require all three operations. The following example:

- Removes empty strings.
- Normalizes names starting with lowercase `a` or `c`.
- Inserts a marker after `"Binh"`.

```java
List<String> names = new ArrayList<>(
    Arrays.asList("an", "", "Binh", "chi")
);

ListIterator<String> iterator = names.listIterator();
while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.isEmpty()) {
        iterator.remove();
        continue;
    }

    if (name.startsWith("a") || name.startsWith("c")) {
        name = name.toUpperCase(Locale.ROOT);
        iterator.set(name);
    }

    if (name.equals("Binh")) {
        iterator.add("-- đã kiểm tra --");
    }
}

System.out.println(names);
// [AN, Binh, -- đã kiểm tra --, CHI]
```

After `remove()`, `continue` returns to the `hasNext()` check and retrieves the next element; the cursor has already been adjusted so the shifted element is not skipped. After `set()`, the cursor does not change. After `add()`, the cursor sits after the newly inserted marker so the next `next()` retrieves the element that followed it.

When inserting inside a loop, ensure the insertion condition will not continue matching the newly added element itself. If the loop can re-read the new element via `previous()` or move the cursor backward, design the condition to avoid an infinite insertion loop.

## 8. Cursor position after each update operation

Suppose the initial list is `[A, B, C]` and the iterator is created at `listIterator(1)`, i.e., before `B`:

| Operation | List after operation | Cursor position | Elements retrievable next |
| --- | --- | --- | --- |
| Start at index 1 | `[A, B, C]` | Before `B` | `next()` is `B`; `previous()` is `A` |
| `add(X)` | `[A, X, B, C]` | After `X`, before `B` | `next()` is `B`; `previous()` is `X` |
| `next()` | `[A, X, B, C]` | After `B`, before `C` | `next()` is `C`; `previous()` is `B` |
| `set(Y)` | `[A, X, Y, C]` | Unchanged | `next()` is `C`; `previous()` is `Y` |
| `remove()` | `[A, X, C]` | Before `C` | `next()` is `C`; `previous()` is `X` |

`set()` only changes the value without shifting the cursor. `add()` inserts before the element `next()` would return and places the cursor after the new element. `remove()` deletes the last returned element and adjusts the cursor so traversal continues properly.

## 9. Mutability depends on the List implementation

Not every `List` supports `add`, `set`, and `remove` equally.

| How the list was created | `ListIterator.set()` | `ListIterator.add()` | `ListIterator.remove()` |
| --- | --- | --- | --- |
| `new ArrayList<>(...)` | Yes | Yes | Yes |
| `new LinkedList<>(...)` | Yes | Yes | Yes |
| `Arrays.asList(...)` | Yes | No | No |
| `Collections.unmodifiableList(list)` | No | No | No |
| `List.of(...)` | No | No | No |

`Arrays.asList(...)` creates a fixed-size list: existing elements can be replaced, but elements cannot be added or removed. Hence `set()` can work while `add()` and `remove()` throw `UnsupportedOperationException`.

`Collections.unmodifiableList(...)` is a view that cannot be modified through the wrapper. `List.of(...)` also disallows updates. If you need to insert/remove/replace, create a modifiable `ArrayList` or `LinkedList`:

```java
List<String> fixed = Arrays.asList("An", "Binh");
List<String> editable = new ArrayList<>(fixed);

ListIterator<String> iterator = editable.listIterator();
iterator.next();
iterator.remove(); // Valid
```

Do not catch `UnsupportedOperationException` and ignore it when updating is mandatory. Determine the kind of list an API accepts and document modifiability requirements clearly.

## 10. Modifying the list outside the iterator

`add`, `remove`, and `set` operations through `ListIterator` itself are coordinated by the iterator. If other code directly modifies the list's structure while the iterator is active, fail-fast iterators of `ArrayList` or `LinkedList` may throw `ConcurrentModificationException` on the next operation.

```java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
names.add("Dung");                  // Direct modification outside iterator
iterator.next();                     // May throw ConcurrentModificationException
```

Fail-fast is only a best-effort error-detection mechanism, not a synchronization lock and not a guarantee to detect all concurrent changes. If multiple threads read/write the list concurrently, use a shared lock for the entire traversal, an appropriate snapshot, or a concurrent data structure with a clear contract.

Replacing a value at an existing position via the list's `set()` is usually not considered a structural modification. Even so, when using an iterator, prefer performing replacements through `ListIterator.set()` to keep the update tied to the just-traversed element and honor the iterator's contract.

## 11. When to use ListIterator, removeIf, or Stream?

`ListIterator` fits when you need precise control over insertion position, removing the just-read element, replacing the just-read element, or traversing in both directions. If you only need to remove all elements matching a condition, `removeIf()` is usually more concise. If you need to produce a new result via filtering and mapping, Stream can express the pipeline clearly.

| Need | Suitable approach |
| --- | --- |
| Remove the current element during traversal | `Iterator.remove()` or `ListIterator.remove()` |
| Insert at the cursor position | `ListIterator.add()` |
| Replace the just-read element | `ListIterator.set()` |
| Remove all elements matching a predicate | `List.removeIf(predicate)` |
| Create a new filtered/transformed list | `stream().filter(...).map(...).toList()` or a collector suitable for the Java version |
| Traverse in both directions | `ListIterator` |

Streams do not mutate the source directly in standard pipelines. Avoid modifying the source collection from a callback running over that same collection; instead, produce a new result or use a dedicated update API.

## 12. Testing update rules

JUnit 5 helps verify the list and cursor after each operation, as well as exceptions on invalid state calls:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorMutationTest {
    @Test
    void addInsertsAtCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator(1);

        iterator.add("X");

        assertEquals(Arrays.asList("A", "X", "B"), values);
        assertEquals("X", iterator.previous());
        assertEquals("X", iterator.next());
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterNextDeletesTheReturnedElementAndKeepsTraversalAligned() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("B", "C"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void removeAfterPreviousDeletesTheReturnedElement() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B", "C"));
        ListIterator<String> iterator = values.listIterator(values.size());

        assertEquals("C", iterator.previous());
        iterator.remove();

        assertEquals(Arrays.asList("A", "B"), values);
        assertEquals("B", iterator.previous());
    }

    @Test
    void setReplacesTheLastReturnedElementWithoutMovingCursor() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("A", iterator.next());
        iterator.set("X");

        assertEquals(Arrays.asList("X", "B"), values);
        assertEquals("B", iterator.next());
    }

    @Test
    void addClearsTheStateRequiredBySetAndRemove() {
        List<String> values = new ArrayList<>(Arrays.asList("A", "B"));
        ListIterator<String> iterator = values.listIterator();
        iterator.next();
        iterator.add("X");

        assertThrows(IllegalStateException.class, () -> iterator.set("Y"));
        assertThrows(IllegalStateException.class, iterator::remove);
    }

    @Test
    void unmodifiableListRejectsIteratorMutation() {
        List<String> values = Collections.unmodifiableList(
            new ArrayList<>(Arrays.asList("A", "B"))
        );
        ListIterator<String> iterator = values.listIterator();
        iterator.next();

        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertThrows(UnsupportedOperationException.class, () -> iterator.add("X"));
        assertThrows(UnsupportedOperationException.class, () -> iterator.set("X"));
    }
}
```

The tests confirm that `add()` inserts at the right position, `remove()` keeps the cursor aligned after both `next()` and `previous()`, `set()` replaces the right element without moving the cursor, and update operations are rejected when the state is invalid or the list does not support modification.

## 13. Common mistakes

- Calling `list.remove()` or `list.add()` directly inside a loop using the list's iterator.
- Assuming `set()` replaces the element to the right of the cursor without calling `next()` or `previous()`.
- Calling `remove()` twice for the same element.
- Calling `set()` or `remove()` immediately after `add()`.
- Forgetting that the cursor sits after the element just inserted by `add()`.
- Assuming `Arrays.asList()` supports adding and removing simply because its type is `List`.
- Assuming every list supports updates through `ListIterator`.
- Relying on `ConcurrentModificationException` to synchronize multiple threads.

## Conclusion

`ListIterator` enables inserting, removing, and replacing elements while traversing a `List` through operations tied to the cursor. `add()` inserts at the cursor and places the cursor after the new element; `remove()` deletes the most recently returned element; `set()` replaces the most recently returned element without moving the cursor. Each operation has its own state preconditions, and support depends on the list implementation. When used according to its contract, the iterator maintains a consistent traversal position and avoids errors from mutating the collection structure outside the loop.
