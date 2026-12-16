# Unmodifiable Collections, Unmodifiable Views, and Their Iterators

In the **Using Iterator with the Java Collections Framework** chapter of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we examine how iterators behave when a collection does not allow modifications. Java provides unmodifiable collections as well as wrappers that create read-only views. They still allow reading elements, whereas mutating operations such as `add`, `remove`, `set`, or `Iterator.remove()` can be rejected with `UnsupportedOperationException`.

It is important to distinguish an unmodifiable collection from an unmodifiable view. A view can still reflect modifications made to the backing collection through another reference. Therefore, the fact that an iterator forbids element removal does not mean the underlying data is necessarily immutable.

## 1. Ways to Create Collections That Disallow Modification

Java provides several common ways to create lists that forbid changes:

| Creation method | Characteristics | Java version |
|---|---|---|
| `List.of(...)`, `Set.of(...)`, `Map.of(...)` | Creates an unmodifiable collection from the passed elements. | Java 9+ |
| `List.copyOf(source)` and corresponding `copyOf` methods | Creates an unmodifiable collection containing the elements from source at the time of copying. | Java 10+ |
| `Collections.unmodifiableList(source)` and corresponding wrappers | Creates an unmodifiable view over the provided collection. | Java 1.2+ |

Example with `List.of`:

```java
import java.util.List;

List<String> roles = List.of("Reader", "Editor", "Admin");

System.out.println(roles.get(0)); // Reader
System.out.println(roles.size()); // 3
```

You can still read the size, retrieve elements by index, and traverse with an iterator. However, modifying operations such as `roles.add("Guest")`, `roles.remove("Reader")`, or `roles.set(0, "Guest")` will throw `UnsupportedOperationException`.

Collections created with `of` do not accept `null` elements. With `Set.of`, duplicate elements are also invalid and creating the set throws `IllegalArgumentException`. Check the corresponding factory method's contract when choosing how to initialize a collection.

## 2. Unmodifiable Views with `Collections.unmodifiableList`

`Collections.unmodifiableList(source)` returns a **view** that prevents clients from modifying the list through the view reference. Read operations are forwarded to the backing list; mutating operations through the view are rejected.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> backing = new ArrayList<>();
backing.add("An");
backing.add("Bình");

List<String> view = Collections.unmodifiableList(backing);

System.out.println(view); // [An, Bình]
```

Calling `view.add("Chi")` or `view.remove("An")` throws `UnsupportedOperationException`. However, if other code still holds the `backing` reference, it can modify the backing list:

```java
backing.add("Chi");
System.out.println(view); // [An, Bình, Chi]
```

The view reflects the newly added element because it reads from the same backing list. It is neither a snapshot nor a collection lock. If you need an unmodifiable copy, consider `List.copyOf(backing)`.

## 3. Distinguishing an Unmodifiable View from an Unmodifiable Copy

The two creation methods below behave differently when the source changes:

```java
List<String> backing = new ArrayList<>(List.of("An", "Bình"));

List<String> view = Collections.unmodifiableList(backing);
List<String> snapshot = List.copyOf(backing);

backing.add("Chi");

System.out.println(view);     // [An, Bình, Chi]
System.out.println(snapshot); // [An, Bình]
```

| Criterion | `Collections.unmodifiableList(backing)` | `List.copyOf(backing)` |
|---|---|---|
| Result | Unmodifiable view over the backing list | New unmodifiable collection |
| Modifying `backing` after creation | View reflects changes | Snapshot retains the elements copied at creation time |
| Modifying via returned reference | Rejected | Rejected |
| Relationship to source collection | Observes the same backing data | Independent of subsequent structural changes to the source |

`List.copyOf` is a shallow copy with respect to collection structure. It copies element references, not deep copies of individual objects. If an element is a mutable object, clients can still mutate that object's state through the element reference, even though they cannot add or remove elements from the list.

Example:

```java
final class User {
    private String displayName;

    User(String displayName) {
        this.displayName = displayName;
    }

    void rename(String displayName) {
        this.displayName = displayName;
    }

    String displayName() {
        return displayName;
    }
}

User user = new User("An");
List<User> users = List.copyOf(List.of(user));

users.get(0).rename("An Nguyễn");
System.out.println(users.get(0).displayName()); // An Nguyễn
```

The collection forbids structural modification, yet the `User` object inside can still change. If business requirements demand deeply immutable data, the elements themselves must also be designed as immutable or copied according to an appropriate rule.

## 4. Iterator of an Unmodifiable Collection

The iterator of an unmodifiable collection still supports read operations:

- `hasNext()` indicates whether a next element exists.
- `next()` returns the next element and advances the cursor.

However, `remove()` is a collection-mutating operation. With iterators from `List.of`, `List.copyOf`, or a `Collections.unmodifiableList` view, removal is unsupported and throws `UnsupportedOperationException`.

```java
List<String> names = List.of("An", "Bình");
Iterator<String> iterator = names.iterator();

System.out.println(iterator.next()); // An
iterator.remove(); // UnsupportedOperationException
```

The `next()` call succeeds because reading is allowed. The exception occurs only when invoking a mutating operation. Therefore, do not interpret `UnsupportedOperationException` as meaning the collection cannot be traversed.

For `ListIterator`, `add`, `set`, and `remove` are also mutating operations. When a list is created via an unmodifiable factory or wrapped with an unmodifiable wrapper, those operations are unsupported. Read operations such as `previous`, `next`, `hasPrevious`, and `hasNext` remain usable according to the iterator contract.

## 5. Do Not Confuse Unmodifiable Collections with Fixed-Size Collections

Some APIs produce lists that have a fixed size yet still allow replacing elements. A classic example is `Arrays.asList`:

```java
import java.util.Arrays;
import java.util.List;

String[] values = {"An", "Bình"};
List<String> names = Arrays.asList(values);

names.set(0, "Chi");       // Allowed
// names.add("Dũng");      // UnsupportedOperationException
// names.remove("Bình");   // UnsupportedOperationException
```

This list has a fixed size and is backed by the original array. `set` is supported, and changing an element writes through to the array. `add` and `remove` are unsupported because they change size. Hence, "cannot add/remove" is not enough to conclude a collection is unmodifiable; you must check which specific operations are supported.

| Collection type | `set` | `add` / `remove` | Notes |
|---|---|---|---|
| `ArrayList` | Yes | Yes | Structure and elements can be modified. |
| `Arrays.asList(array)` | Yes | No | Fixed size, backed by the array. |
| `Collections.unmodifiableList(list)` | No | No | Unmodifiable view over the backing list. |
| `List.of(...)` / `List.copyOf(...)` | No | No | Unmodifiable collection. |

## 6. Iterating Over a View While the Backing Collection Changes

An unmodifiable wrapper does not stop other code from modifying the backing collection. Consequently, the view's iterator is subject to the backing collection's traversal rules.

Example with `ArrayList`:

```java
List<String> backing = new ArrayList<>(List.of("An", "Bình"));
List<String> view = Collections.unmodifiableList(backing);

Iterator<String> iterator = view.iterator();
System.out.println(iterator.next()); // An

backing.add("Chi");

// A subsequent traversal operation may throw ConcurrentModificationException.
System.out.println(iterator.next());
```

`ArrayList`'s fail-fast iterator can detect structural modification outside the iterator and throw `ConcurrentModificationException`. This is a best-effort bug-detection mechanism, not a synchronization guarantee. You must not rely on every modification definitely being detected.

If you need traversal to remain stable despite structural changes, create a snapshot:

```java
List<String> snapshot = List.copyOf(backing);
Iterator<String> snapshotIterator = snapshot.iterator();
```

The snapshot does not reflect elements added to or removed from `backing` after creation. However, the snapshot is a shallow copy; element objects themselves can still mutate as explained above.

## 7. Removing Elements During Traversal

For a modifiable collection such as `ArrayList`, if you need to remove elements during traversal, use `Iterator.remove()` when the iterator supports it:

```java
List<String> names = new ArrayList<>(List.of("An", "Bình", "Chi"));
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Bình")) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Chi]
```

With the iterator of an unmodifiable collection or unmodifiable view, the same `remove()` call throws `UnsupportedOperationException`. If you need to filter an unmodifiable collection, create a new collection containing the desired elements:

```java
List<String> source = List.of("An", "Bình", "Chi");
List<String> filtered = source.stream()
    .filter(name -> !name.equals("Bình"))
    .toList();
```

`Stream.toList()` returns an unmodifiable list starting in Java 16+. If you need a modifiable result list, use `collect(Collectors.toCollection(ArrayList::new))` or construct an `ArrayList` from the result.

## 8. Testing Collection and Iterator Behavior

The JUnit 5 tests below distinguish an unmodifiable view from a snapshot, while verifying that the iterator can still read but does not support removal:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class UnmodifiableCollectionsTest {
    @Test
    void unmodifiableViewReflectsChangesMadeToBackingList() {
        List<String> backing = new ArrayList<>(List.of("An", "Bình"));
        List<String> view = Collections.unmodifiableList(backing);

        backing.add("Chi");

        assertEquals(List.of("An", "Bình", "Chi"), view);
        assertThrows(UnsupportedOperationException.class,
            () -> view.add("Dũng"));
    }

    @Test
    void iteratorOfUnmodifiableViewCanReadButCannotRemove() {
        List<String> backing = new ArrayList<>(List.of("An", "Bình"));
        List<String> view = Collections.unmodifiableList(backing);
        Iterator<String> iterator = view.iterator();

        assertEquals("An", iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(List.of("An", "Bình"), backing);
    }

    @Test
    void copyOfDoesNotReflectLaterStructuralChangesToSource() {
        List<String> backing = new ArrayList<>(List.of("An", "Bình"));
        List<String> snapshot = List.copyOf(backing);

        backing.add("Chi");

        assertEquals(List.of("An", "Bình"), snapshot);
        assertThrows(UnsupportedOperationException.class,
            () -> snapshot.add("Dũng"));
    }

    @Test
    void fixedSizeArraysAsListAllowsSetButNotAdd() {
        String[] values = {"An", "Bình"};
        List<String> names = java.util.Arrays.asList(values);

        names.set(0, "Chi");

        assertEquals("Chi", values[0]);
        assertThrows(UnsupportedOperationException.class,
            () -> names.add("Dũng"));
    }
}
```

The `unmodifiableViewReflectsChangesMadeToBackingList` test shows that the view does not create a copy. The `iteratorOfUnmodifiableViewCanReadButCannotRemove` test verifies that the iterator reads elements yet rejects removal. The `copyOfDoesNotReflectLaterStructuralChangesToSource` test verifies that the snapshot does not pick up structural changes made after the copy was taken.

## 9. Key Takeaways When Using Iterators with Unmodifiable Collections

- Check the collection's contract: unmodifiable, merely fixed-size, or an unmodifiable view.
- `Collections.unmodifiableList(source)` creates a view over the source; changes through the `source` reference can be observed through the view.
- `List.copyOf(source)` creates a new unmodifiable collection that does not reflect subsequent structural changes to the source.
- The iterator can still perform read operations; `remove()` can throw `UnsupportedOperationException`.
- `ListIterator.add`, `set`, and `remove` are also mutating operations and may be unsupported.
- Do not confuse an unmodifiable wrapper with a synchronization mechanism or a snapshot.
- If you need to remove or transform data, create a modifiable copy or use an appropriate modifiable collection.

## Summary

An unmodifiable collection can still be traversed. Its iterator provides read operations, while mutating operations such as `remove()` are rejected with `UnsupportedOperationException`. `Collections.unmodifiableList` creates an unmodifiable view that still reflects changes from the backing list; `List.copyOf` creates a new unmodifiable collection with its structure copied at creation time. You must distinguish these two behaviors and avoid treating an unmodifiable view as a snapshot or a concurrency guard.
