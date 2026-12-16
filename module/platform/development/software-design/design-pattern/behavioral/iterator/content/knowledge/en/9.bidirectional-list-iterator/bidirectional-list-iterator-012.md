# Optional Operations and ListIterator Support Across List Types

**ListIterator<E>** always provides bidirectional list traversal via **next()** and **previous()**, yet not every list allows modification through its iterator. According to the Java Collections Framework contract, **remove()**, **set()**, and **add()** are optional operations. An implementation may support some operations and reject the others with **UnsupportedOperationException**.

Therefore, obtaining a **ListIterator** does not guarantee permission to mutate the list. Modification capabilities depend on the **List** type, any wrapper used, and the implementation's policy. This lesson compares common list types, explains the contract of each operation, and shows how to write code and tests without assuming every iterator can modify data.

## 1. Bidirectional traversal and modification are separate capabilities

A **ListIterator** provides traversal operations:

- **hasNext()** and **next()** to move toward the end of the list.
- **hasPrevious()** and **previous()** to move toward the start of the list.
- **nextIndex()** and **previousIndex()** to inspect indices on both sides of the cursor.

Modification operations are optional capabilities:

- **remove()** deletes the element most recently returned by **next()** or **previous()**.
- **set(E element)** replaces the element most recently returned.
- **add(E element)** inserts an element at the cursor position.

A read-only list can still provide a complete **ListIterator** for forward and backward traversal. When an unsupported modification operation is called, the iterator throws **UnsupportedOperationException**. This is part of the contract, not a sign that the iterator is broken.

## 2. State rules for optional operations

Before comparing individual **List** types, understand the valid calling conditions.

### 2.1. remove() only deletes the element just returned

After a successful **next()** or **previous()** call, the iterator may allow removing the element just returned. Each successful movement permits only one corresponding **remove()** call. Calling **remove()** before the first movement or calling it repeatedly without moving further throws **IllegalStateException** if the operation is supported.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));
ListIterator<String> iterator = names.listIterator();

iterator.next();   // An
iterator.next();   // Binh
iterator.remove(); // Removes Binh

System.out.println(names); // [An, Chi]
~~~

If the implementation does not support removal, calling **remove()** throws **UnsupportedOperationException**. Distinguish an error caused by invalid call state from an error caused by the list not supporting the operation.

### 2.2. set() replaces the element just retrieved

**set(element)** replaces the element most recently returned by **next()** or **previous()**. It does not change the list size and does not move the cursor.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // An
iterator.set("Anh");   // Replaces An with Anh
iterator.set("Annie"); // Can call set again on the element just retrieved
~~~

You must not call **set()** without a prior successful **next()** or **previous()**, or if **add()** or **remove()** was called after that movement. In those cases, an implementation supporting **set()** throws **IllegalStateException**. Calling **set()** multiple times consecutively remains valid when neither **add()** nor **remove()** intervenes.

### 2.3. add() inserts at the cursor position

**add(element)** inserts the new element before the element **next()** would return next and after the element **previous()** would return next. After insertion, the cursor sits after the new element.

~~~java
List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator(1);

iterator.add("Lan");

System.out.println(names);                // [An, Lan, Binh]
System.out.println(iterator.nextIndex()); // 2
System.out.println(iterator.next());      // Binh
~~~

After **add()**, no element is considered the last-returned element for **set()** or **remove()**. You must call **next()** or **previous()** successfully before using those two operations.

## 3. Support matrix of common List types

The table below describes typical behavior of implementations in the Java Collections Framework. For wrappers or custom types, read the contract of the specific type in use.

| List type | Bidirectional traversal | add() via ListIterator | set() via ListIterator | remove() via ListIterator |
|---|---|---|---|---|
| **ArrayList** | Yes | Yes | Yes | Yes |
| **LinkedList** | Yes | Yes | Yes | Yes |
| **Arrays.asList(...)** | Yes | No | Yes | No |
| **Collections.unmodifiableList(...)** | Yes | No | No | No |
| **List.of(...)** (Java 9+) | Yes | No | No | No |
| **CopyOnWriteArrayList** | Yes | No | No | No |
| **Collections.synchronizedList(...)** | Yes | Follows backing list | Follows backing list | Follows backing list |

"No" means the corresponding modification operation is rejected with **UnsupportedOperationException**. "Follows backing list" means the synchronizing wrapper does not turn a read-only list into a modifiable list; operational capability is still determined by the wrapped list.

### 3.1. ArrayList and LinkedList

**ArrayList** and **LinkedList** are modifiable lists. Their iterators support **add()**, **set()**, and **remove()**.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.ListIterator;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

iterator.next();       // An
iterator.set("Anh");   // [Anh, Binh]
iterator.add("Chi");   // [Anh, Chi, Binh]
iterator.next();       // Binh
iterator.remove();     // [Anh, Chi]
~~~

Identical support does not mean identical cost. For **ArrayList**, reading the next or previous element is typically O(1), but inserting/removing in the middle may require shifting many elements, costing O(n). For **LinkedList**, stepping through the iterator and inserting/removing at the cursor position is typically O(1), because the iterator holds a reference to the current node. Locating the initial position in a linked list can still cost O(n).

### 3.2. Arrays.asList(): replaceable yet fixed size

**Arrays.asList(array)** returns a fixed-size list backed by the original array. The list permits replacing elements, so **ListIterator.set()** is supported. Adding or removing elements changes the size, so **add()** and **remove()** are unsupported.

~~~java
String[] backing = {"An", "Binh"};
List<String> names = Arrays.asList(backing);
ListIterator<String> iterator = names.listIterator();

iterator.next();
iterator.set("Anh");

System.out.println(names);       // [Anh, Binh]
System.out.println(backing[0]);  // Anh

ListIterator<String> atEnd = names.listIterator(names.size());
atEnd.add("Chi"); // UnsupportedOperationException
~~~

This is an important example: a list can allow **set()** while rejecting **add()** and **remove()**. Do not lump all modification operations into a single "mutable" concept.

### 3.3. Collections.unmodifiableList(): read-only view

**Collections.unmodifiableList(list)** creates a view that forbids modifying the list through that view. **ListIterator** can still traverse in both directions, yet **add()**, **set()**, and **remove()** via the iterator are all rejected.

~~~java
List<String> backing = new ArrayList<>(Arrays.asList("An", "Binh"));
List<String> readOnly = Collections.unmodifiableList(backing);
ListIterator<String> iterator = readOnly.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");                 // UnsupportedOperationException
~~~

This is a read-only view, not an independent immutable snapshot. If other code still holds a reference to **backing** and modifies the underlying list, that change can become visible through **readOnly**. To create an independent copy, copy the data before wrapping; the wrapper itself does not copy the list.

### 3.4. List.of(): unmodifiable list since Java 9

**List.of(...)** was introduced in Java 9 and creates an unmodifiable list. **add()**, **set()**, and **remove()** via **ListIterator** are all unsupported.

~~~java
// Java 9+
List<String> names = List.of("An", "Binh");
ListIterator<String> iterator = names.listIterator();

System.out.println(iterator.next()); // An
iterator.set("Anh");                 // UnsupportedOperationException
~~~

Unlike **Arrays.asList()**, **List.of()** forbids null elements. This list is suitable when publishing fixed data without letting callers mutate it through the list API.

### 3.5. CopyOnWriteArrayList: snapshot-reading iterator

**CopyOnWriteArrayList** is designed for read-heavy, write-rare scenarios. Every write creates a new copy of the backing array. Its `Iterator` and **ListIterator** read a snapshot at the time the iterator was created, so they do not reflect changes occurring after that moment.

Iterators of **CopyOnWriteArrayList** do not support **add()**, **set()**, or **remove()**. Nor do they throw **ConcurrentModificationException** when the list is modified after the iterator is created.

~~~java
CopyOnWriteArrayList<String> names =
        new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
ListIterator<String> iterator = names.listIterator();

names.add("Chi"); // Modifies the current list

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
// The old iterator only sees An and Binh.
~~~

If a new iterator is created after adding **Chi**, the new iterator will see all three elements. Snapshots keep reads stable, at the expense of copying on writes, and are not suitable for every workload.

### 3.6. Collections.synchronizedList(): modification support follows the backing list

**Collections.synchronizedList(list)** provides a wrapper that synchronizes list operations. This wrapper preserves the modification policy of the backing list: if the backing list supports **add()**, **set()**, and **remove()**, the corresponding iterator can perform those operations; if the backing list does not support them, the wrapper does not add that capability.

However, calling **listIterator()** does not automatically make the entire traversal a synchronized transaction. The Java documentation requires callers to synchronize manually on the wrapped list itself throughout the traversal to prevent uncontrolled interleaved access:

~~~java
List<String> synchronizedNames =
        Collections.synchronizedList(new ArrayList<>(Arrays.asList("An", "Binh")));

synchronized (synchronizedNames) {
    ListIterator<String> iterator = synchronizedNames.listIterator();
    while (iterator.hasNext()) {
        System.out.println(iterator.next());
    }
}
~~~

If modification is needed inside the synchronized block, perform the iterator operations within that same block. Every thread accessing the list must also follow the same locking protocol.

## 4. No general method to query whether an iterator supports modification

The **ListIterator** interface does not provide flags such as **supportsAdd()**, **supportsSet()**, or **supportsRemove()**. Hence, callers cannot generally ask ahead of time which operations will succeed.

Do not probe capabilities by tentatively calling a mutation operation and catching **UnsupportedOperationException** as normal control flow. That approach can mutate real data if the operation happens to be supported, and obscures control flow. Instead:

1. Choose a list type whose contract fits your needs.
2. Read the documentation of the specific implementation or wrapper.
3. If your API requires modification capability, state that requirement clearly in the input contract.
4. If you only need traversal, accept **Iterable<E>** or **List<E>** at the appropriate abstraction level without assuming the iterator is mutable.

For instance, if an algorithm must replace elements, declare the input requirement explicitly and handle lists that do not support **set()** at the API boundary. If the algorithm only needs sequential reading, do not require write permission.

## 5. Handling optional operations in application APIs

Suppose a method needs to normalize names in a list by replacing each element:

~~~java
static void normalizeNames(List<String> names) {
    ListIterator<String> iterator = names.listIterator();
    while (iterator.hasNext()) {
        String name = iterator.next();
        iterator.set(name.trim());
    }
}
~~~

This method requires the list to support **set()**. It works with **ArrayList**, **LinkedList**, and lists from **Arrays.asList()**, yet fails with **Collections.unmodifiableList()**, **List.of()**, or **CopyOnWriteArrayList**.

If the goal is to return normalized data without modifying the input, create a new result list:

~~~java
static List<String> normalizedCopy(Iterable<String> source) {
    List<String> result = new ArrayList<>();
    for (String name : source) {
        result.add(name.trim());
    }
    return result;
}
~~~

The second approach only requires traversability of the source. It clarifies data ownership: the input is read, and the result is created separately. If the data may contain null, specify a null-handling policy before calling **trim()**.

## 6. Testing capabilities across List types

Tests should verify both supported operations and rejected operations. Do not test a single implementation and generalize that every **ListIterator** has the same capabilities.

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.ListIterator;
import java.util.concurrent.CopyOnWriteArrayList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ListIteratorOptionalOperationsTest {
    @Test
    void arrayListSupportsAllOptionalMutations() {
        List<String> values = new ArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        assertEquals("An", iterator.next());
        iterator.set("Anh");
        iterator.add("Chi");
        assertEquals("Binh", iterator.next());
        iterator.remove();

        assertEquals(Arrays.asList("Anh", "Chi"), values);
    }

    @Test
    void arraysAsListSupportsSetButNotAddOrRemove() {
        String[] backing = {"An", "Binh"};
        List<String> values = Arrays.asList(backing);

        ListIterator<String> setIterator = values.listIterator();
        setIterator.next();
        setIterator.set("Anh");
        assertEquals("Anh", backing[0]);

        ListIterator<String> addIterator = values.listIterator();
        assertThrows(UnsupportedOperationException.class,
                () -> addIterator.add("Chi"));

        ListIterator<String> removeIterator = values.listIterator();
        removeIterator.next();
        assertThrows(UnsupportedOperationException.class, removeIterator::remove);
    }

    @Test
    void unmodifiableListAllowsTraversalButRejectsMutations() {
        List<String> backing = new ArrayList<>(Arrays.asList("An", "Binh"));
        List<String> view = Collections.unmodifiableList(backing);
        ListIterator<String> iterator = view.listIterator();

        assertEquals("An", iterator.next());
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.set("Anh"));
        assertThrows(UnsupportedOperationException.class,
                () -> iterator.add("Chi"));
        assertThrows(UnsupportedOperationException.class, iterator::remove);

        backing.add("Chi");
        assertEquals(3, view.size()); // View reflects changes to backing list.
    }

    @Test
    void copyOnWriteIteratorReadsItsOriginalSnapshot() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));
        ListIterator<String> iterator = values.listIterator();

        values.add("Chi");

        assertEquals("An", iterator.next());
        assertEquals("Binh", iterator.next());
        assertFalse(iterator.hasNext());
        assertEquals(3, values.size());
    }

    @Test
    void copyOnWriteListIteratorRejectsMutations() {
        CopyOnWriteArrayList<String> values =
                new CopyOnWriteArrayList<>(Arrays.asList("An", "Binh"));

        ListIterator<String> setIterator = values.listIterator();
        setIterator.next();
        assertThrows(UnsupportedOperationException.class,
                () -> setIterator.set("Anh"));

        ListIterator<String> addIterator = values.listIterator();
        assertThrows(UnsupportedOperationException.class,
                () -> addIterator.add("Chi"));

        ListIterator<String> removeIterator = values.listIterator();
        removeIterator.next();
        assertThrows(UnsupportedOperationException.class, removeIterator::remove);
    }

    @Test
    void invalidRemoveStateIsDifferentFromUnsupportedMutation() {
        List<String> mutable = new ArrayList<>(Arrays.asList("An"));
        ListIterator<String> iterator = mutable.listIterator();

        assertThrows(IllegalStateException.class, iterator::remove);
    }
}
~~~

These tests use JUnit 5. The final test checks invalid call state on an iterator that supports **remove()**; it is distinct from **UnsupportedOperationException** on an iterator that does not support the operation.

## 7. Choosing a ListIterator based on requirements

| Need | Suitable choice |
|---|---|
| Bidirectional traversal with adding, replacing, and removing | Modifiable **ArrayList** or **LinkedList** |
| Bidirectional traversal, only replacing elements, fixed size | List from **Arrays.asList()** |
| Read-only access through a view | **Collections.unmodifiableList()** |
| Fixed data, disallowing nulls or modifications (Java 9+) | **List.of()** |
| Stable snapshot reads in read-heavy, write-rare scenarios | **CopyOnWriteArrayList** |
| Synchronized wrapper around list operations | **Collections.synchronizedList()**, with external locking during traversal |

Before calling an optional operation, identify the list's policy. Bidirectional traversal capability does not imply modification capability; each of **add()**, **set()**, and **remove()** may be supported independently. When APIs document requirements clearly and tests target the right implementations, programs avoid relying on capabilities that the actual list type does not provide.
