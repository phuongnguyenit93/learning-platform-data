# Suitable Scenario: One Protocol for Multiple Data Structures

Imagine a product management application. Today the catalog is stored in an array; the next version switches to a linked list for frequent element additions and removals; another dataset is stored in a set or a tree. The application still needs to print the catalog, compute totals, export reports, and inspect each element.

If each algorithm must know whether the data sits in an array, linked nodes, or a tree, client code becomes dependent on the storage representation. When the data structure changes, many upper-layer code segments must also be modified. The Iterator pattern solves this scenario by providing a common traversal protocol: client code requests the next element one by one without needing to know how the collection organizes data internally.

## Problem: Algorithms Coupled to Storage Representation

Code that traverses an array directly typically requires an index:

~~~java
for (int i = 0; i < mang.length; i++) {
    xuLy(mang[i]);
}
~~~

With a linked list, traversal instead must follow each node:

~~~java
for (Node node = dau; node != null; node = node.next) {
    xuLy(node.value);
}
~~~

Both loops perform the same thing at the business level: processing elements one by one. However, each loop understands a different storage structure. If a report-exporting algorithm needs to support multiple data sources, we easily end up creating several nearly identical versions or adding type-checking branches.

Iterator delegates the work of stepping through elements to a dedicated object. The collection provides an iterator suited to its structure; the caller works only with the common protocol:

~~~text
Array collection ────────┐
Linked list ─────────────┼── iterator() ──> Iterator ──> processing code
Set or tree ─────────────┘
~~~

As a result, an algorithm can accept multiple data sources with different storage representations, provided they expose the same protocol and share suitable traversal semantics.

## The Iterator Protocol in Java

Java separates the capability to provide a traversal from the object holding the traversal's state:

- **Iterable<T>** represents an object capable of providing an iterator via the `iterator()` method.
- **Iterator<T>** represents a specific traversal cursor. `hasNext()` indicates whether elements remain; `next()` returns the next element and advances the cursor.

Each call to `iterator()` on a standard collection creates a new traversal starting from the beginning. Two iterators have separate state, so two pieces of code can traverse the same collection independently.

The `for-each` loop in Java uses this protocol when the object is an `Iterable`:

~~~java
for (SanPham sanPham : danhMuc) {
    xuLy(sanPham);
}
~~~

Conceptually, the loop above is equivalent to obtaining an iterator, checking `hasNext()`, and calling `next()` until no elements remain. The caller does not need to know whether the collection uses an array or a linked list.

Common data types in Java already support this protocol:

| Structure | Common Traversal Style | What to Know About the Data |
|---|---|---|
| `ArrayList` | From first element to last | Preserves positional order; may contain duplicates |
| `LinkedList` | Following nodes | Preserves list order; may contain duplicates |
| `LinkedHashSet` | In insertion order | Does not contain duplicate elements |
| `TreeSet` | In sorted order | Does not contain duplicate elements; order depends on comparator |
| Custom tree | E.g., preorder, inorder, or postorder | Must explicitly define the traversal strategy the iterator represents |

`Map` does not implement `Iterable` directly. When traversing a map, choose the data view you want to process: `entrySet()` for key-value pairs, `keySet()` for keys, or `values()` for values. These views can be traversed with `for-each`.

`Iterator.remove()` is an optional operation; an iterator that does not support removal may throw `UnsupportedOperationException`. When traversing a list in both directions or inserting/replacing elements at the cursor position is needed, Java provides `ListIterator`, with operations such as `hasPrevious()`, `previous()`, `add()`, and `set()`. Choose the protocol according to actual needs instead of assuming every iterator has the same capabilities.

## Example: One Algorithm Accepting Multiple Data Structures

The following example defines a small collection storing elements in an array. The class only exposes `Iterable<T>`; the internal array remains private. The iterator holds the current index and is responsible for bounds checking.

~~~java
import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.NoSuchElementException;
import java.util.Set;

public class MinhHoaIterator {
    static final class BoSuuTapMang<T> implements Iterable<T> {
        private final T[] phanTu;

        @SafeVarargs
        BoSuuTapMang(T... phanTu) {
            this.phanTu = phanTu.clone();
        }

        @Override
        public Iterator<T> iterator() {
            return new Iterator<T>() {
                private int viTri;

                @Override
                public boolean hasNext() {
                    return viTri < phanTu.length;
                }

                @Override
                public T next() {
                    if (!hasNext()) {
                        throw new NoSuchElementException(
                            "Khong con phan tu de duyet"
                        );
                    }
                    return phanTu[viTri++];
                }
            };
        }
    }

    private static <T> void inTatCa(String nhan, Iterable<T> duLieu) {
        System.out.print(nhan + ": ");
        Iterator<T> iterator = duLieu.iterator();

        while (iterator.hasNext()) {
            System.out.print(iterator.next() + " ");
        }
        System.out.println();
    }

    public static void main(String[] args) {
        java.util.List<String> danhSach =
            Arrays.asList("An", "Binh", "Chi");
        Set<String> tapHop =
            new LinkedHashSet<>(Arrays.asList("An", "Binh", "Chi"));
        BoSuuTapMang<String> boSuuTap =
            new BoSuuTapMang<>("An", "Binh", "Chi");

        inTatCa("Danh sach", danhSach);
        inTatCa("Tap hop", tapHop);
        inTatCa("Bo suu tap mang", boSuuTap);
    }
}
~~~

The key point lies in the parameter type of `inTatCa`: the method requires only `Iterable<T>`. It does not cast to `List`, does not access indices, and does not read internal fields. Therefore, the same method can accept a `List`, a `Set`, or a custom collection.

If `BoSuuTapMang` is replaced with a tree having an inorder traversal iterator, `inTatCa` still does not need to change. The tree is responsible for determining which element comes first; the print method simply receives each element in the order provided by the iterator.

The example uses `LinkedHashSet` so that output order is stable according to insertion order. The `Iterable` protocol only standardizes how the next element is retrieved; it does not make every structure share the same ordering, duplicate allowance, or comparison rules. Those properties still belong to each collection's contract and must be understood by the caller.

## When Should the Same Traversal Protocol Be Used?

Iterator is especially well-suited in the following scenarios:

1. **One algorithm needs to process multiple collection types.** Operations such as printing, serialization, summing, condition checking, or exporting reports only need to read elements one by one. Accepting `Iterable<T>` keeps the algorithm independent of concrete implementation classes.
2. **Storage structure may change.** A module can migrate from an array to a linked list or tree while components that only traverse data remain unchanged.
3. **Traversal logic belongs to the data structure.** For a tree, an iterator can perform inorder traversal; for a graph, a specialized iterator can yield vertices in BFS or DFS order. The caller only needs to know the guaranteed order.
4. **A data source wants to supply elements on demand.** An iterator can compute or load the next element when requested, rather than forcing the caller to know how to construct the entire sequence upfront.

Iterator does not automatically make all data structures interchangeable. If business logic needs index-based access, finding a parent node, retrieving tree leaves, or inspecting adjacent edges in a graph, a sequential traversal protocol may obscure important operations. In those cases, use the data structure's specialized API or a richer protocol.

A practical rule of thumb is: if the caller only needs to "get the next element and process it", consider accepting `Iterable`; if the caller needs positions, traversal direction, updates, or structural relationships, choose an abstraction that expresses those needs clearly.

## Modifying a Collection During Traversal

Once an iterator is created, the state of the collection may change before traversal completes. How this is handled depends on the collection's contract:

- With `ArrayList`, directly modifying structure outside the iterator during traversal typically causes the iterator to throw `ConcurrentModificationException`. `iterator.remove()` can be used to remove the element just returned if the iterator supports that operation.
- The fail-fast mechanism of collections like `ArrayList` is only intended to detect usage errors and is documented by Java as best-effort. This exception must not be treated as a thread-synchronization mechanism or a safety guarantee when multiple threads modify data concurrently.
- Some concurrent collections adopt different policies. For instance, `CopyOnWriteArrayList`'s iterator traverses a snapshot of the state at the time the iterator was created; it does not reflect subsequent changes and does not support removal via the iterator.
- With custom collections, decide and clearly document the policy: disallow modification during traversal, detect structural modifications to report an error, traverse over a snapshot, or allow a predefined consistent form of modification.

If implementing fail-fast manually, the iterator usually records a structural modification counter upon creation and compares it with the current counter before returning elements. This helps detect some modifications outside the iterator; it does not replace locks, synchronization, or thread-safe design. If the iterator itself supports removal, update the expected state after a valid removal so traversal does not throw an error because of its own operation.

## Edge Cases to Test

A correct iterator must handle both empty data and the caller exercising the protocol to its boundaries:

| Case | Expected Result |
|---|---|
| Empty collection | `hasNext()` returns `false` from the beginning |
| Calling `next()` when no elements remain | Throws `NoSuchElementException` |
| Single-element collection | Returns that element once, then becomes exhausted |
| Calling `hasNext()` multiple times consecutively | Does not advance the cursor |
| Creating two iterators on the same collection | Each iterator has an independent cursor |
| Nested traversal on a re-traversable collection | The inner pass does not alter the outer pass's position |
| Collection modified during traversal | Behavior matches the documented policy |
| Calling `remove()` | Valid only if supported and in the proper state per the `Iterator` contract |

JUnit 5 can be used to test at least the empty, exhausted, and two-independent-iterators cases. Suppose the example class above resides in the same package as the test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class BoSuuTapMangTest {
    @Test
    void collectionRongKhongCoPhanTu() {
        MinhHoaIterator.BoSuuTapMang<String> duLieu =
            new MinhHoaIterator.BoSuuTapMang<>();
        Iterator<String> iterator = duLieu.iterator();

        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void moiIteratorCoConTroDocLap() {
        MinhHoaIterator.BoSuuTapMang<Integer> duLieu =
            new MinhHoaIterator.BoSuuTapMang<>(1, 2);
        Iterator<Integer> thuNhat = duLieu.iterator();
        Iterator<Integer> thuHai = duLieu.iterator();

        assertEquals(1, thuNhat.next());
        assertEquals(1, thuHai.next());
        assertEquals(2, thuNhat.next());
        assertEquals(2, thuHai.next());
    }
}
~~~

When writing an iterator, carefully verify the two core methods: `hasNext()` only answers whether elements remain, while `next()` consumes an element and advances state. In particular, `next()` must signal `NoSuchElementException` when data is exhausted; do not return `null` to indicate completion because `null` can be a valid value inside a collection.

## Applicability Conclusion

Use Iterator when multiple data structures need to provide a unified sequential traversal mechanism for the same group of algorithms. The collection is responsible for storage and traversal order; the iterator maintains the state of a single traversal; client code interacts only with the protocol. Before choosing this abstraction, verify that ordering, duplicate elements, mutability, and access requirements of the collection are specified clearly enough for callers to use safely.
