# Creating listIterator() and listIterator(index) at Valid Positions

*Chapter: Bidirectional Traversal and Modification with ListIterator<E>*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern enables client code to traverse elements sequentially without knowing the internal storage structure. Within the Java Collections Framework, `ListIterator<E>` extends the forward traversal capabilities of `Iterator<E>` by allowing backward movement, inspecting the cursor position, and—if the list supports it—adding, replacing, or removing elements during iteration.

The two methods `listIterator()` and `listIterator(index)` create a new iterator at specified positions. Understanding the exact valid index range and the meaning of the cursor position is the foundation for safe bidirectional traversal.

## 1. ListIterator is for Lists

`ListIterator<E>` is a list-specific iterator. You can obtain one from an object implementing `List<E>`:

```java
List<String> tasks = new ArrayList<>();
tasks.add("design");
tasks.add("implement");
tasks.add("test");

ListIterator<String> cursor = tasks.listIterator();
```

Unlike `Iterator<E>`, `ListIterator<E>` provides both traversal directions:

| Method | Meaning |
|---|---|
| `hasNext()` | Whether an element exists ahead of the cursor |
| `next()` | Returns the next element and advances the cursor toward the end of the list |
| `hasPrevious()` | Whether an element exists behind the cursor |
| `previous()` | Returns the element before the cursor and moves the cursor toward the start of the list |
| `nextIndex()` | The index that the next call to `next()` will return |
| `previousIndex()` | The index that the next call to `previous()` will return |
| `add(E)` | Inserts an element at the cursor position |
| `set(E)` | Replaces the element most recently returned by `next()` or `previous()` |
| `remove()` | Removes the element most recently returned by `next()` or `previous()` |

`ListIterator` has no `reset()` method. To start over, ask the list to create a new iterator using `listIterator()` or `listIterator(index)`.

## 2. Creating an iterator at the start of the list with listIterator()

The no-argument `listIterator()` method creates an iterator starting at the beginning of the list, equivalent to `listIterator(0)`.

```java
List<String> tasks = new ArrayList<>(
    Arrays.asList("design", "implement", "test")
);

ListIterator<String> cursor = tasks.listIterator();

while (cursor.hasNext()) {
    System.out.println(cursor.next());
}
// design
// implement
// test
```

When newly created, the cursor sits before the first element. No element has been returned yet, so `set()` or `remove()` cannot be validly called yet. When `next()` returns an element, the cursor moves to the position immediately after that element.

## 3. Creating an iterator at a specific position with listIterator(index)

The `listIterator(int index)` method creates an iterator starting at the insertion position or gap between elements indicated by `index`. Valid values lie in the range:

\[
0 \leq index \leq list.size()
\]

This means `index` can be `0` (start of the list), `size()` (end of the list), or a position between two elements. A negative value or a value greater than `size()` throws `IndexOutOfBoundsException`.

```java
List<String> tasks = new ArrayList<>(
    Arrays.asList("design", "implement", "test", "release")
);

ListIterator<String> cursor = tasks.listIterator(2);

System.out.println(cursor.next()); // test
System.out.println(cursor.next()); // release
```

Index `2` points to the element that `next()` will return first, namely `test`. Elements with indices smaller than `2` lie behind the cursor and can be read using `previous()`.

### 3.1. Illustrating the cursor position

With a four-element list and an iterator created via `listIterator(2)`, the cursor sits between `implement` and `test`:

```text
Element index:      0          1          2       3
                   design     implement  test    release
Cursor position:                         ^
                                        index = 2
```

At this position:

- `nextIndex()` returns `2`.
- `previousIndex()` returns `1`.
- `next()` returns `test`, after which the cursor moves to position `3`.
- `previous()` returns `implement`, after which the cursor returns to position `1`.

An easy mental model is that the cursor lies between elements. The cursor's index is the position `next()` will read, while `previousIndex()` is the index of the element `previous()` will read.

## 4. Valid index range and boundary positions

Suppose a list has `n` elements; the positions where an iterator can be created are `0` through `n`, inclusive. Element indices are `0` through `n - 1`, whereas cursor position indices include position `n` after the last element.

| Creation call | Initial `nextIndex()` | Initial `previousIndex()` | Behavior |
|---|---:|---:|---|
| `listIterator(0)` | `0` | `-1` | At the start of the list; no element yet in the `previous()` direction |
| `listIterator(2)` | `2` | `1` | Positioned between elements at indices `1` and `2` |
| `listIterator(list.size())` | `n` | `n - 1` | At the end of the list; no element left in the `next()` direction |

At the two boundaries:

- At the start of the list, `hasPrevious()` is `false` and `previous()` throws `NoSuchElementException`.
- At the end of the list, `hasNext()` is `false` and `next()` throws `NoSuchElementException`.
- Calling `hasNext()` or `hasPrevious()` only checks whether movement is possible; it does not advance or move the cursor.

An empty list still has one valid cursor position: `0`. Thus both `listIterator()` and `listIterator(0)` can create an iterator; both `hasNext()` and `hasPrevious()` return `false`.

```java
List<String> empty = new ArrayList<>();
ListIterator<String> cursor = empty.listIterator(0);

System.out.println(cursor.hasNext());     // false
System.out.println(cursor.hasPrevious()); // false
System.out.println(cursor.nextIndex());  // 0
System.out.println(cursor.previousIndex()); // -1
```

Do not use `listIterator(list.size() - 1)` to start at the end of a list. That points before the last element, so `next()` will still return the last element. To start after all elements, use `listIterator(list.size())`.

## 5. Traversing forward, backward, and changing direction

After creating an iterator, you can change direction multiple times. Each call to `next()` or `previous()` updates the same cursor:

```java
List<String> steps = new ArrayList<>(
    Arrays.asList("draft", "review", "approve")
);

ListIterator<String> cursor = steps.listIterator(1);

System.out.println(cursor.next());         // review
System.out.println(cursor.previous());     // review
System.out.println(cursor.previous());     // draft
System.out.println(cursor.nextIndex());    // 1
System.out.println(cursor.previousIndex()); // 0
```

The first call to `next()` returns `review` and moves the cursor past `review`. Calling `previous()` immediately afterward returns `review` again and moves the cursor back before that element. Therefore, calling `next()` followed immediately by `previous()` returns the same element in opposite directions without skipping the next element.

An example of traversing the entire list in reverse:

```java
ListIterator<String> reverse = steps.listIterator(steps.size());
while (reverse.hasPrevious()) {
    System.out.println(reverse.previous());
}
// approve, review, draft
```

## 6. Understanding nextIndex() and previousIndex()

The two index methods describe the future position of a read operation, not the index of the element just read:

- `nextIndex()` returns the index of the element that `next()` will return. If the cursor is at the end, the value is `size()`.
- `previousIndex()` returns the index of the element that `previous()` will return. If the cursor is at the start, the value is `-1`.

Example tracking indices after each operation:

```java
List<String> letters = new ArrayList<>(
    Arrays.asList("A", "B", "C")
);
ListIterator<String> cursor = letters.listIterator(1);

System.out.println(cursor.nextIndex());     // 1
System.out.println(cursor.previousIndex()); // 0

System.out.println(cursor.next());          // B
System.out.println(cursor.nextIndex());     // 2
System.out.println(cursor.previousIndex()); // 1

System.out.println(cursor.previous());      // B
System.out.println(cursor.nextIndex());     // 1
System.out.println(cursor.previousIndex()); // 0
```

Do not use `nextIndex()` as the count of traversed elements or `previousIndex()` as the cursor position. When you need the current cursor position, `nextIndex()` is that position index.

## 7. Adding elements with ListIterator.add()

`add(E element)` inserts the element at the current cursor position. The new element is placed before the element that `next()` would return next and after the element that `previous()` would return next.

```java
List<String> steps = new ArrayList<>(
    Arrays.asList("design", "test")
);

ListIterator<String> cursor = steps.listIterator(1);
cursor.add("implement");

System.out.println(steps); // [design, implement, test]
System.out.println(cursor.next()); // test
System.out.println(cursor.previous()); // test
System.out.println(cursor.previous()); // implement
```

After `add()`, the cursor sits after the newly inserted element. Thus the next `next()` still returns the element that was ahead of the cursor prior to insertion; `previous()` returns the newly added element.

`add()` does not depend on having called `next()` or `previous()` beforehand. However, this operation clears the last-returned element state used by `set()` and `remove()`. To replace or remove an element, you must call `next()` or `previous()` to re-establish the target element.

## 8. Replacing elements with ListIterator.set()

`set(E element)` replaces the element most recently returned by `next()` or `previous()`. It does not change the element count and does not move the cursor itself.

```java
List<String> steps = new ArrayList<>(
    Arrays.asList("draft", "review", "publish")
);

ListIterator<String> cursor = steps.listIterator();
while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("review")) {
        cursor.set("approval");
    }
}

System.out.println(steps); // [draft, approval, publish]
```

`set()` is only valid after a `next()` or `previous()` call has returned an element, and before an `add()` or `remove()` call clears that element's state. Calling `set()` before reading any element or immediately after `add()`/`remove()` throws `IllegalStateException`.

## 9. Removing elements with ListIterator.remove()

`remove()` removes the element most recently returned by `next()` or `previous()`. After removal, the iterator updates the cursor so traversal continues without skipping the next element.

```java
List<String> tasks = new ArrayList<>(
    Arrays.asList("done", "pending", "done", "blocked")
);

ListIterator<String> cursor = tasks.listIterator();
while (cursor.hasNext()) {
    String task = cursor.next();
    if (task.equals("done")) {
        cursor.remove();
    }
}

System.out.println(tasks); // [pending, blocked]
```

`remove()` is only valid when `next()` or `previous()` has returned an element and neither `add()` nor `remove()` has been called since that read. If called before the first read, called twice in a row, or called immediately after `add()`, the iterator throws `IllegalStateException`.

`add()`, `set()`, and `remove()` are optional modification operations. If the list does not support modification, the corresponding call may throw `UnsupportedOperationException`.

## 10. Creating an iterator at a valid position and handling index errors

`listIterator(index)` validates the position immediately when creating the iterator. Do not defer validation by merely calling `next()` and waiting to see whether an element exists. An out-of-range position is a programming error and should be handled at the index-receiving boundary.

```java
static <E> ListIterator<E> iteratorAt(List<E> values, int index) {
    if (index < 0 || index > values.size()) {
        throw new IllegalArgumentException(
            "index must be in range 0.." + values.size()
        );
    }
    return values.listIterator(index);
}
```

The function above translates an input error into `IllegalArgumentException` per its own contract. If you do not need to change the exception type, you can call `values.listIterator(index)` directly and let `IndexOutOfBoundsException` be thrown per the `List` contract.

Note that the list could change between checking `size()` and creating the iterator if multiple threads access it concurrently. Checking the index and then creating the iterator does not automatically form an atomic operation. If consistency under concurrent updates is needed, use synchronization or a data structure with an appropriate contract.

## 11. ListIterator across different List implementations

`ListIterator` provides the same interface, but operation costs can vary depending on the underlying storage structure:

| List type | Creating iterator | `next()` / `previous()` | Starting at a middle index |
|---|---|---|---|
| `ArrayList` | Typically O(1) | Typically O(1) | Typically O(1) |
| `LinkedList` | Typically O(1) at start | O(1) when stepping along next/prev links | Must traverse nodes to the position; typically O(min(index, size-index)) |

For `ArrayList`, the iterator holds an index and accesses the array by position. For `LinkedList`, the iterator holds a reference to the current node; creating an iterator at a middle index requires walking nodes from the start or end, whichever is closer.

If an algorithm frequently creates iterators at arbitrary positions, `ArrayList` may be more suitable. If it performs many insertions or removals at the current iterator position, `LinkedList` can avoid shifting a range of elements, though finding the initial position still carries a cost. Choose based on the overall access pattern, not a single operation in isolation.

## 12. Modifying the list outside the iterator

Many `ArrayList` and `LinkedList` iterators are fail-fast. If the list is structurally modified directly through the list variable while the iterator is active, the iterator may throw `ConcurrentModificationException` on a subsequent operation.

```java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "Binh", "Chi")
);

ListIterator<String> cursor = names.listIterator();
while (cursor.hasNext()) {
    String name = cursor.next();
    if (name.equals("Binh")) {
        names.add("Dung"); // structural modification outside iterator
    }
}
```

If you need to add, replace, or remove during traversal, use the corresponding methods on `ListIterator` itself when the list supports them. Fail-fast is a best-effort bug-detection mechanism, not a thread synchronization mechanism or a multithreading safety guarantee.

Unmodifiable lists can still create a `ListIterator` for bidirectional reading, but mutation operations will throw `UnsupportedOperationException`. For example, `List.of(...)` and `Collections.unmodifiableList(...)` do not permit modification through the iterator.

## 13. Edge cases to test

When using or implementing an API based on `ListIterator`, test the following scenarios:

| Case | Result to verify |
|---|---|
| Empty list, index `0` | Iterator created successfully; both directions exhausted |
| Index `0` on a non-empty list | `next()` returns the first element; `previous()` has no element |
| Index equal to `size()` | `previous()` returns the last element; `next()` has no element |
| Negative index or greater than `size()` | `listIterator(index)` throws `IndexOutOfBoundsException` |
| Calling `hasNext()` / `hasPrevious()` repeatedly | Does not shift the cursor |
| Reversing direction right after `next()` | `previous()` returns the element just read |
| Calling `set()` or `remove()` before the first read | Throws `IllegalStateException` |
| Calling `remove()` twice consecutively | The second call throws `IllegalStateException` |
| Calling `add()` then `set()` immediately | Throws `IllegalStateException` because there is no valid returned element after `add()` |
| Unmodifiable list | Modification operations throw `UnsupportedOperationException` |
| List structurally modified outside iterator | Behavior follows the list's policy; fail-fast iterators may throw `ConcurrentModificationException` |

## Conclusion

`listIterator()` creates a cursor at the start of the list; `listIterator(index)` creates a cursor at a position from `0` to `size()`, inclusive of the end position. From that cursor, `next()` and `previous()` move in both directions, while `nextIndex()` and `previousIndex()` indicate the element that will be read in each direction. The `add()`, `set()`, and `remove()` operations allow updating the list at the traversal position when the collection supports it and the iterator state is valid. Mastering the index range and state rules helps prevent boundary bugs and makes bidirectional loops predictable.
