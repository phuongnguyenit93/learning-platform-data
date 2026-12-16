# Defining Handling of Nulls, Duplicate Elements, and Empty Collections

When designing a custom collection that supports Iterator, you need to clearly define three scenarios that commonly cause bugs in client code: **null** elements, duplicate elements, and a collection with no elements. These are part of the data contract. If left unspecified from the start, methods for adding, searching, removing, and traversing may interpret the same state in conflicting ways.

The Iterator pattern only standardizes how the next element is retrieved. It does not decide on its own whether the collection accepts null, whether two equal elements may coexist, or how an empty collection should be represented. Those decisions belong to the collection's design and must align with business intent.

## Starting from Collection Semantics

Before writing code, answer three questions:

1. **Is null a valid data value?** If not, the collection must reject it immediately upon addition. If yes, the iterator must return null like a normal element.
2. **When are two elements considered duplicates?** They may be compared by equals/hashCode, by a business key, by object identity, or without duplicate checking.
3. **Is having no elements a valid state?** For most collections, the answer is yes. The collection object still exists, simply with size 0 and an iterator that has no next element.

Common choices:

| Collection type | Typical null policy | Duplicate element policy | Meaning of empty state |
|---|---|---|---|
| List | May allow or reject per contract | Allowed; order and occurrence count are preserved | A list with size 0 |
| Set | Depends on implementation and domain | Does not contain two elements considered equal | A valid set with no members |
| Bag or multiset | Depends on contract | Allows multiple occurrences and tracks counts | No elements, all occurrence counts are 0 |
| Specialized collection | Per domain rules | Per chosen key or comparison rule | A normal state if the domain permits |

No single policy is right for every collection. For example, a list of event entries usually must keep two identical events because they occurred at different times. A set of product codes typically stores each code only once. A shopping cart might merge lines with the same product into one line with a quantity instead of storing multiple independent copies.

## Defining Null Policy Clearly

null is often overloaded with conflicting meanings: unknown value, unassigned, no object, or an actual element in the data. When a collection fails to define this meaning clearly, callers end up adding null checks in many places.

There are two common policies:

- **Reject null:** appropriate when every element must be a valid object, such as a product code or account. Add methods validate input and throw NullPointerException right at the API boundary.
- **Allow null:** appropriate if null carries real domain meaning and users must distinguish it from having no elements. In that case, the iterator returns null as ordinary data; exhaustion is still signaled by NoSuchElementException from next().

Never use null as an iterator end-of-stream sentinel if the collection allows null. If a collection contains three elements A, null, and B, the traversal must return all three values in order. Only after returning B does the next call to next() throw NoSuchElementException.

In this lesson's example, the collection chooses the reject-null policy:

- add(null) throws NullPointerException and leaves the collection unchanged.
- contains(null) returns false because null cannot be a member element.
- remove(null) returns false because there is no null element to remove.

What matters is that methods remain consistent. If add rejects null while contains(null) throws a different exception or returns true under an implicit rule, the API becomes unpredictable. Document this policy in the class documentation and test it.

## Defining Duplicate Elements

Whether an element is considered a duplicate depends on collection semantics:

- For lists, two equal values can appear at two positions. Both order and multiplicity are meaningful.
- For sets, each value appears only once according to the set's equality rule.
- For bags or multisets, elements may repeat, and the collection can expose the occurrence count of each value.

If equals/hashCode is used to detect duplicates, two objects with different references can still be considered the same element. For instance, two strings created with two `new String("SP-01")` calls are equal according to String.equals(). A hash-based set will keep only one of those two values.

For an insertion-ordered set, LinkedHashSet is a suitable structure because it deduplicates via equals/hashCode while preserving the insertion order of accepted elements. When add receives an existing value, the method returns false and the collection size does not increase.

If elements define their own equals() and hashCode(), these two methods must be consistent. Fields participating in equality and hash code calculation should remain stable while the object is in the set. Modifying those fields after insertion may prevent lookups or removals from finding the element at its original hash bucket.

Do not use reference identity or an arbitrary field for deduplication unless the domain explicitly specifies it. Clearly decide whether two products with the same code but different descriptions represent one element, or whether two users with the same name represent one person. The comparison rule is part of the collection's contract.

## Empty Collection as a Valid State

An empty collection is an existing object that currently holds zero elements. This state differs from a collection variable whose reference is null:

| State | Meaning | Usage |
|---|---|---|
| Empty collection | Collection object exists, size is 0 | Can call size(), isEmpty(), and iterator() |
| Null collection reference | No object to invoke methods on | Requires null handling where the reference is received |
| Empty iterator | Valid iterator exists with no next element | hasNext() returns false; next() throws NoSuchElementException |

Do not return null from iterator() when the collection is empty. An object implementing Iterable must provide a valid iterator; an empty iterator is still an iterator. As a result, client code can write the same loop for both empty and populated collections:

~~~java
for (String ma : tapHop) {
    xuLy(ma);
}
~~~

If the collection is empty, the loop body runs zero times. Callers do not need to null-check the iterator or write a special branch just to handle the absence of data.

An empty iterator obeys the Java contract:

- hasNext() returns false from the start.
- next() throws NoSuchElementException.
- Calling hasNext() multiple times does not alter state.
- Calling next() after exhaustion continues to throw NoSuchElementException; the iterator does not reset to the beginning.

Distinguish "no elements" from "no matching results." Both can be represented by an empty collection, provided the method contract clarifies that the collection holds filtered results. There is no need to create a dummy element or return null to represent a result list with no data.

## Example: Ordered Collection Rejecting Null and Duplicates

The following example builds a minimal collection type named TapHopCoThuTu. It exposes only the operations needed for this lesson and implements Iterable<E> so callers traverse without depending on the internal LinkedHashSet.

Chosen policies:

1. Reject null on add; add(null) throws NullPointerException.
2. Disallow two equal elements per equals/hashCode; add returns true if added and false if the value already exists.
3. Preserve insertion order of accepted elements.
4. Allow an empty collection; iterator() always returns a valid iterator.
5. Read-only iterator; remove() on the iterator throws UnsupportedOperationException. Mutating the collection happens through the collection's own methods.

~~~java
import java.util.Collections;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.Objects;
import java.util.Set;

public final class TapHopCoThuTu<E> implements Iterable<E> {
    private final Set<E> elements = new LinkedHashSet<>();

    public boolean add(E element) {
        Objects.requireNonNull(element, "element");
        return elements.add(element);
    }

    public boolean contains(Object element) {
        return element != null && elements.contains(element);
    }

    public boolean remove(Object element) {
        return element != null && elements.remove(element);
    }

    public int size() {
        return elements.size();
    }

    public boolean isEmpty() {
        return elements.isEmpty();
    }

    public void clear() {
        elements.clear();
    }

    @Override
    public Iterator<E> iterator() {
        return Collections.unmodifiableSet(elements).iterator();
    }
}
~~~

This class uses LinkedHashSet to manage ordering and uniqueness. Public methods do not expose the internal Set object. Callers only know the TapHopCoThuTu type and the Iterable<E> protocol; the storage implementation can be changed later while preserving the contract.

The add method checks for null before delegating to the storage structure. Validating at the API boundary causes input errors to surface immediately where data is inserted, rather than failing later inside a traversal algorithm.

add returns the result of Set.add: true when a new element is added, false when an equal element already exists. contains and remove return false for null, consistent with the no-null storage policy. size and isEmpty directly reflect the current element count.

iterator() creates an iterator over an unmodifiable view. This view still reflects the collection's live data; it is not an immutable copy taken at creation time. If the collection undergoes structural modification while an iterator is active, the underlying LinkedHashSet iterator may detect the change and throw ConcurrentModificationException under best-effort fail-fast behavior. This mechanism does not make the collection thread-safe.

## Usage and Expected Results

~~~java
public class ViDuSuDungTapHop {
    public static void main(String[] args) {
        TapHopCoThuTu<String> maSanPham = new TapHopCoThuTu<>();

        System.out.println(maSanPham.isEmpty()); // true

        System.out.println(maSanPham.add("SP-01")); // true
        System.out.println(maSanPham.add("SP-02")); // true
        System.out.println(maSanPham.add(new String("SP-01"))); // false

        System.out.println(maSanPham.size()); // 2

        for (String ma : maSanPham) {
            System.out.println(ma);
        }
        // SP-01
        // SP-02
    }
}
~~~

Duplicates are detected by string value, not by whether two variables share the same reference. The second SP-01 element is not added, so size remains 2 and the iterator returns only the two elements in first-insertion order.

If a newly created collection has no data yet, the for-each loop runs zero times. This is normal behavior; callers use the exact same API as when the collection contains elements.

## Testing the Contract with JUnit 5

Tests should focus on observable outcomes through the public API. There is no need to assert whether the collection uses LinkedHashSet, as that is an implementation detail subject to change.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class TapHopCoThuTuTest {
    @Test
    void collectionRongVanCoIteratorHopLe() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();
        Iterator<String> iterator = tapHop.iterator();

        assertTrue(tapHop.isEmpty());
        assertEquals(0, tapHop.size());
        assertNotNull(iterator);
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void tuChoiNullVaKhongThayDoiCollection() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();

        assertThrows(NullPointerException.class, () -> tapHop.add(null));
        assertFalse(tapHop.contains(null));
        assertFalse(tapHop.remove(null));
        assertTrue(tapHop.isEmpty());
    }

    @Test
    void phanTuTrungTheoEqualsChiDuocThemMotLan() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();

        assertTrue(tapHop.add(new String("SP-01")));
        assertFalse(tapHop.add(new String("SP-01")));
        assertEquals(1, tapHop.size());
    }

    @Test
    void giuThuTuCuaCacPhanTuDuocChapNhan() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();
        tapHop.add("A");
        tapHop.add("B");
        tapHop.add("C");

        Iterator<String> iterator = tapHop.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
        assertThrows(NoSuchElementException.class, iterator::next);
    }

    @Test
    void iteratorKhongChoPhepXoaPhanTu() {
        TapHopCoThuTu<String> tapHop = new TapHopCoThuTu<>();
        tapHop.add("A");

        Iterator<String> iterator = tapHop.iterator();
        assertEquals("A", iterator.next());
        assertThrows(UnsupportedOperationException.class, iterator::remove);
        assertEquals(1, tapHop.size());
    }
}
~~~

Five tests verify the essential parts of the contract:

- An empty collection still supplies a valid iterator and obeys exhaustion rules.
- null is rejected on addition, while querying and removing null return false.
- Two values equal by equals do not create two members.
- Accepted elements preserve traversal order.
- A read-only iterator forbids element removal via remove().

In real projects, you can add tests for custom element classes to verify equals/hashCode reflect the domain key. If a bag or list is used instead of a set, replace the duplicate test with occurrence-count and ordering tests accordingly.

## Updating the Contract When Policies Change

Suppose a new business requirement calls for recording product code scans, including when the same code is scanned multiple times. In that case, the collection no longer fits unique-set semantics. You can switch to a list or bag to retain occurrences. The add method will no longer return false merely because a value appeared previously; size reflects the total number of successful additions.

If the domain requires null to mean "code not yet specified," null can be allowed. Then you must remove the null rejection check and clearly define contains(null), remove(null), traversal order, and null handling in higher-level algorithms. The iterator must return null when it is the next element, while exhaustion continues to be expressed by hasNext() and NoSuchElementException.

If switching from an insertion-ordered set to a sorted set, you must specify a comparator or natural ordering. Deduplication may depend on the comparator, and elements may be treated as equivalent under the comparator even if equals() does not return true. This is a semantic change, not merely swapping a storage class.

Every policy change must be reflected simultaneously in API documentation, add return values, contains/remove behavior, the iterator, and the test suite. Changing only the storage structure without updating the contract can leave calling code running while producing results different from what the business expects.

## Design Principles to Remember

- Choose the null policy based on data semantics; validate at the API boundary if null is invalid.
- Choose whether to allow duplicates based on list, set, or bag semantics; clearly publish how two elements are compared for equality.
- Treat an empty collection as a valid state when the domain has no elements; iterator() must still return a valid iterator.
- Do not use null as a traversal termination marker. next() signals exhaustion via NoSuchElementException.
- Do not expose internal storage structures if callers only need to interact through the collection contract.
- Write tests for null, duplicate elements, traversal order, and empty collections through the public API.

A custom collection is easy to use when callers can predict exactly what happens with null, duplicate values, and empty data. The iterator then becomes a stable traversal protocol built on top of a well-defined collection contract.
