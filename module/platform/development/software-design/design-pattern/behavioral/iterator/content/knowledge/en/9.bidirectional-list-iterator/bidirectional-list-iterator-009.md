# `set()`: Replacing the Returned Element and State Conditions

In the chapter **Bidirectional Traversal and Modification with `ListIterator<E>`** of the `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR` module, we examine how to replace an element at the current traversal position using `ListIterator.set()`. This method lets you update the most recent element returned by the iterator via `next()` or `previous()`, but it is only valid when the iterator state permits it. Mastering that rule prevents `IllegalStateException` and avoids confusing `set()` with an insertion or removal operation.

## 1. What does `ListIterator.set()` do?

`ListIterator<E>` extends `Iterator<E>` to traverse a list in both directions and support optional update operations. The method:

```java
void set(E e);
```

replaces the element most recently returned by `next()` or `previous()` with the value `e`.

`set()` neither inserts a new element nor removes an element. Therefore, for a modifiable list that supports this operation:

- The list size does not change.
- The element at the selected position receives the new value.
- The iterator's cursor position does not change.
- The most recently returned element remains a valid target that can be updated again with `set()` until an `add()` or `remove()` operation clears that condition.

Simple example:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator();

String current = iterator.next(); // Returns "An"
iterator.set(current.toUpperCase());

System.out.println(names); // [AN, Bình, Chi]
System.out.println(iterator.next()); // Bình
```

After `next()`, the iterator has advanced to the slot between `An` and `Bình`. `set()` replaces `An` with `AN` at the position just read; the cursor remains before `Bình`, so the next call to `next()` returns `Bình`.

## 2. State conditions for calling `set()`

Per the `ListIterator` contract, `set(e)` can only be called when there has been a successful `next()` or `previous()` call and neither `add()` nor `remove()` has been called since that movement.

You can think of this rule as an "updatable last-returned element" state:

| Operation just performed | Can call `set()`? | Reason |
|---|---|---|
| Newly created iterator | No | No element has been returned yet. |
| Successful `next()` | Yes | The element just returned is the update target. |
| Successful `previous()` | Yes | The element just returned is the update target. |
| `hasNext()`, `hasPrevious()`, or reading indices | Preserves previous state | These operations do not return an element and do not invalidate the update target. |
| Successful `set()` | Can continue calling `set()` | `set()` does not forfeit the right to update the element just returned. |
| Successful `add()` | No | Inserting invalidates the previous update target. |
| Successful `remove()` | No | The element just returned has been removed, so there is no target left to replace. |

An easy rule to remember is: **`next()` or `previous()` grants `set()` permission; `add()` or `remove()` revokes it; `set()` itself does not revoke it.**

## 3. `IllegalStateException` when there is no valid element to replace

If you call `set()` before a successful `next()` or `previous()`, the iterator does not know which element should be replaced. In that case, `set()` throws `IllegalStateException`.

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.set("Chi"); // IllegalStateException
```

The same exception occurs if `add()` or `remove()` was called after the most recent movement:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // "An": can call set
iterator.add("Chi");  // Inserts at cursor; old set target is invalidated
iterator.set("Dũng"); // IllegalStateException
```

After `add()`, you must call `next()` or `previous()` successfully to establish a new replaceable element. `set()` does not apply to the newly inserted element simply because that element sits next to the cursor. Since after `add()` the cursor sits immediately after the new element, you can call `previous()` to retrieve the newly inserted element itself as the last-returned element, and only then call `set()`.

Similarly, after removing an element with `remove()`, you must move successfully to another element before calling `set()`:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // "An"
iterator.remove();     // Removes "An", no set target remains
iterator.set("Dũng"); // IllegalStateException

String next = iterator.next(); // "Bình": establishes new target
iterator.set("BÌNH");
```

In the example above, calling `set()` right after `remove()` is an invalid state. The subsequent `next()` call returns `Bình` and re-opens the update permission.

## 4. `set()` can be called multiple times after one movement

`set()` does not change the "last-returned element" state. Therefore, multiple consecutive `set()` calls can replace the same element:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("AN");
iterator.set("AN NGUYỄN");

System.out.println(names); // [AN NGUYỄN, Bình]
```

The next `next()` or `previous()` call updates the last-returned target to the newest element. Inspection operations such as `hasNext()` do not alter `set()` permission:

```java
ListIterator<String> iterator = names.listIterator();
String current = iterator.next();

if (iterator.hasNext()) {
    iterator.set(current.toUpperCase()); // Still valid
}
```

## 5. `set()` after `next()` and after `previous()`

Both traversal directions can establish the target element for `set()`. The difference is that the cursor lies on opposite sides of the element just returned.

**After `next()`**

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

String current = iterator.next(); // "Bình", cursor moves to position 2
iterator.set("BÌNH");

System.out.println(names);              // [An, BÌNH, Chi]
System.out.println(iterator.nextIndex()); // 2
```

**After `previous()`**

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
ListIterator<String> iterator = names.listIterator(2);

String current = iterator.previous(); // "Bình", cursor moves back to position 1
iterator.set("BÌNH");

System.out.println(names);               // [An, BÌNH, Chi]
System.out.println(iterator.nextIndex()); // 1
```

In both examples, `set()` replaces the exact element just returned. It does not shift the cursor again by itself.

## 6. Distinguishing `set()`, `add()`, and `remove()`

The three update operations of `ListIterator` have different purposes and state effects:

| Method | Effect on the list | Size effect | Effect on `set()` permission |
|---|---|---:|---|
| `set(e)` | Replaces element most recently returned | Unchanged | Can still call `set()` again on the same element. |
| `add(e)` | Inserts element at cursor position | Increases by 1 | Invalidates the previous target. |
| `remove()` | Removes element most recently returned | Decreases by 1 | Invalidates the previous target. |

Combined example:

```java
List<String> names = new ArrayList<>(List.of("An", "Chi"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Bình");      // [An, Bình, Chi]
iterator.previous();        // Returns "Bình", opens set permission
iterator.set("BÌNH");      // [An, BÌNH, Chi]
iterator.remove();          // [An, Chi], closes set permission
```

After `add()`, calling `previous()` retrieves the newly inserted element as the last-returned element. At that point `set()` is valid. After `remove()`, that element is deleted and `set()` permission is closed until the next successful movement.

## 7. When a list does not support replacement

`set()` is an optional operation. Not every `ListIterator` allows replacing elements. If the list does not support updates, `set()` throws `UnsupportedOperationException` even when the iterator state is valid.

For example, `List.of()` creates an unmodifiable list:

```java
List<String> names = List.of("An", "Bình");
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("AN"); // UnsupportedOperationException
```

Meanwhile, `ArrayList` supports `set()`:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình"));
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("AN"); // Valid
```

A list created via `Arrays.asList(array)` has a fixed size yet permits `set()`. This shows that "cannot add or remove" does not mean "cannot replace elements". Check the contract of the specific list type.

## 8. Exceptions related to `set()`

| Exception | When it can occur | How to handle |
|---|---|---|
| `IllegalStateException` | No successful `next()`/`previous()` yet, or `add()`/`remove()` was called after the most recent movement | Move to an element with `next()` or `previous()` before calling `set()`. |
| `UnsupportedOperationException` | The iterator or list does not support replacing elements | Use a modifiable list or create a new result list. |
| `ClassCastException` | The runtime type of the element is incompatible with the list, if the implementation checks this | Ensure the replacement value matches the element type accepted by the list. |
| `IllegalArgumentException` | A property of the value causes the implementation to reject replacement | Check the specific constraints of the collection. |

The two core exceptions regarding state and mutability are `IllegalStateException` and `UnsupportedOperationException`. `ClassCastException` and `IllegalArgumentException` may appear when an implementation enforces specific constraints on replacement values.

## 9. Testing `set()` state with JUnit 5

The following tests verify that `set()` works after `next()` and `previous()`, can be called consecutively, and is rejected when the state is invalid or the list does not support modification:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import java.util.ListIterator;
import org.junit.jupiter.api.Test;

class ListIteratorSetTest {
    @Test
    void setReplacesElementReturnedByNext() {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> iterator = names.listIterator();

        assertEquals("An", iterator.next());
        iterator.set("AN");

        assertEquals(List.of("AN", "Bình"), names);
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void setReplacesElementReturnedByPrevious() {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> iterator = names.listIterator(names.size());

        assertEquals("Bình", iterator.previous());
        iterator.set("BÌNH");

        assertEquals(List.of("An", "BÌNH"), names);
        assertEquals(1, iterator.nextIndex());
    }

    @Test
    void setCanBeCalledMoreThanOnceForTheLastReturnedElement() {
        List<String> names = new ArrayList<>(List.of("An"));
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        iterator.set("AN");
        iterator.set("An Nguyễn");

        assertEquals(List.of("An Nguyễn"), names);
    }

    @Test
    void setRequiresSuccessfulNextOrPreviousAndNoInterveningAddOrRemove() {
        List<String> names = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> iterator = names.listIterator();

        assertThrows(IllegalStateException.class, () -> iterator.set("X"));

        iterator.next();
        iterator.add("Chi");
        assertThrows(IllegalStateException.class, () -> iterator.set("X"));

        List<String> otherNames = new ArrayList<>(List.of("An", "Bình"));
        ListIterator<String> otherIterator = otherNames.listIterator();
        otherIterator.next();
        otherIterator.remove();
        assertThrows(IllegalStateException.class, () -> otherIterator.set("X"));
    }

    @Test
    void setIsUnsupportedForAnUnmodifiableList() {
        List<String> names = List.of("An", "Bình");
        ListIterator<String> iterator = names.listIterator();

        iterator.next();
        assertThrows(UnsupportedOperationException.class,
            () -> iterator.set("AN"));
    }
}
```

The first and second tests verify that the element returned from either direction can be replaced. The third test verifies that consecutive `set()` calls still act on the most recently returned element. The fourth test verifies that the initial state and the state after `add()` disallow calling `set()`. The final test distinguishes a state error from a collection that does not support update operations.

## 10. Checklist before calling `ListIterator.set()`

- Has `next()` or `previous()` been called successfully?
- Has `add()` or `remove()` been called since that movement?
- Does the iterator represent a list that supports element replacement?
- Does the new value satisfy the list's type and constraints?
- Should the cursor position remain unchanged after replacement? `set()` does not move the cursor itself.

## Key takeaways

`ListIterator.set(e)` replaces the element most recently returned by `next()` or `previous()`. It can only be called when that movement succeeded and neither `add()` nor `remove()` intervened. `set()` does not change the list size or cursor position, and can be called multiple times consecutively for the same element. If the iterator does not support updates, the operation throws `UnsupportedOperationException`; if the state is invalid, the operation throws `IllegalStateException`.
