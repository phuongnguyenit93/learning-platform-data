# Updating expectedModCount After a Valid Iterator remove()

A fail-fast iterator typically records the collection's structural version when created. When the collection undergoes a structural change, the collection's counter increments. The iterator compares the current counter against the value it recorded to detect whether traversal may have become stale.

However, the iterator can also remove an element itself via `iterator.remove()`. This operation alters the collection's structure and increments the collection's counter. Because that change is valid under the iterator's own contract, the iterator must update `expectedModCount` after the removal succeeds. Forgetting this step can cause the next `next()` call or subsequent fail-fast checked operation to throw `ConcurrentModificationException` even though the iterator itself just performed a permitted modification.

This is the distinction to maintain: structural modifications outside the iterator render the old iterator stale; modifications performed by the iterator itself must be reflected in its expected state.

## Two Counters with Different Roles

A custom collection can use two variables:

- **modCount** belongs to the collection and increments when structure changes, such as adding or removing elements.
- **expectedModCount** belongs to each iterator and stores the `modCount` value accepted by that iterator at the start or after a valid modification performed by itself.

Upon creating the iterator, assign `expectedModCount = modCount`. Before operations that check fail-fast, the iterator compares the two values. If they differ, a structural modification occurred outside the iterator's control and it throws `ConcurrentModificationException`.

Example with a list:

| Event | List's modCount | Iterator's expectedModCount | Outcome |
|---|---:|---:|---|
| List just created | 0 | — | No iterator yet |
| Create iterator | 0 | 0 | Counters match |
| Call next() | 0 | 0 | Normal traversal |
| Iterator calls remove() | 1 | 0 in the instant after removal | Iterator needs to resynchronize |
| Assign expectedModCount = modCount | 1 | 1 | Iterator continues validly |
| List modified directly from outside | 2 | 1 | Next check detects mismatch |

`modCount` should only increment on structural modifications as defined by the collection. For example, adding or removing an element from an `ArrayList` is a structural modification; replacing a value at a position via `set(index, value)` does not change size or structure and therefore does not increment `modCount`.

## Why Must the Iterator Update expectedModCount After remove()?

Consider an iterator over the list `[A, B, C]`:

1. The iterator is created with `expectedModCount` equal to the current `modCount`.
2. `next()` returns A and saves A's index into `lastReturned`.
3. `iterator.remove()` deletes A from the collection. The internal removal method increments `modCount`.
4. The iterator adjusts `cursor` back to A's position because B shifted left, then sets `lastReturned = -1`.
5. The iterator assigns `expectedModCount = modCount` to accept the change it just performed.
6. The next `next()` returns B without triggering a false fail-fast error.

If step 5 is skipped, `modCount` has incremented while `expectedModCount` still holds the old value. When the iterator calls a fail-fast checked method, the two values do not match and it throws `ConcurrentModificationException`. This is a bug in the iterator implementation: the iterator modified the collection itself yet failed to update its expected version.

The update must happen **after the removal operation succeeds**. Do not update before removing, because if removal fails, the iterator would accept a version with which it is not actually synchronized.

## Three Steps Required in remove()

For an array-backed list iterator, the removal operation typically requires three groups of state updates:

1. **Validate removal permission:** only allow removal after a successful `next()` call, with no intervening `remove()` or `add()` invalidating that permission.
2. **Update data and pointers:** remove the `lastReturned` element, shift remaining elements, decrement `cursor` to the removed position, and set `lastReturned = -1`.
3. **Synchronize version:** after the collection removes successfully and increments `modCount`, assign `expectedModCount = modCount`.

State example:

~~~text
Before remove():
elements         = [A, B, C]
cursor           = 1
lastReturned     = 0
modCount         = 3
expectedModCount = 3

After removing A:
elements         = [B, C]
cursor           = 0
lastReturned     = -1
modCount         = 4
expectedModCount = 4
~~~

`cursor` decrements because the element at index 0 was deleted and B shifted from index 1 to index 0. `lastReturned` is reset so the same element cannot be deleted twice without a new `next()` call. `expectedModCount` is synchronized so the iterator recognizes the structural modification it performed itself.

## Example Array-Backed Collection Implementation

The class below illustrates a small collection with `modCount` and a fail-fast iterator. The key part is `remove()` calling the internal removal method, then updating `cursor`, `lastReturned`, and `expectedModCount`.

~~~java
import java.util.Arrays;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class SimpleArrayList<E> implements Iterable<E> {
    private Object[] elements = new Object[0];
    private int size;
    private int modCount;

    public int size() {
        return size;
    }

    public void add(E element) {
        ensureCapacity(size + 1);
        elements[size++] = element;
        modCount++;
    }

    public E get(int index) {
        checkIndex(index);

        @SuppressWarnings("unchecked")
        E value = (E) elements[index];
        return value;
    }

    private void checkIndex(int index) {
        if (index < 0 || index >= size) {
            throw new IndexOutOfBoundsException("index: " + index);
        }
    }

    private void ensureCapacity(int required) {
        if (required > elements.length) {
            int newCapacity = Math.max(required, elements.length * 2);
            elements = Arrays.copyOf(elements, newCapacity);
        }
    }

    private void removeAt(int index) {
        checkIndex(index);
        int moved = size - index - 1;

        if (moved > 0) {
            System.arraycopy(elements, index + 1, elements, index, moved);
        }

        elements[--size] = null;
        modCount++;
    }

    @Override
    public Iterator<E> iterator() {
        return new ArrayIterator();
    }

    private final class ArrayIterator implements Iterator<E> {
        private int cursor;
        private int lastReturned = -1;
        private int expectedModCount = modCount;

        @Override
        public boolean hasNext() {
            return cursor < size;
        }

        @Override
        public E next() {
            checkForComodification();
            if (cursor >= size) {
                throw new NoSuchElementException();
            }

            lastReturned = cursor;

            @SuppressWarnings("unchecked")
            E value = (E) elements[cursor++];
            return value;
        }

        @Override
        public void remove() {
            if (lastReturned < 0) {
                throw new IllegalStateException(
                    "next() must be called before remove()"
                );
            }

            checkForComodification();
            SimpleArrayList.this.removeAt(lastReturned);

            // Subsequent elements shifted left by one position.
            cursor = lastReturned;
            lastReturned = -1;

            // Accept the structural change performed by the iterator itself.
            expectedModCount = modCount;
        }

        private void checkForComodification() {
            if (modCount != expectedModCount) {
                throw new ConcurrentModificationException();
            }
        }
    }
}
~~~

`removeAt()` only knows how to delete an element from the array and increment `modCount`. It does not know which iterator requested the removal. The iterator invokes that method and then adjusts its own separate state.

Once `removeAt()` completes, `modCount` has incremented exactly once. Immediately afterward, the iterator sets `expectedModCount = modCount`. Other iterators on the same collection are not updated along with it; they still hold the old value and can detect the structural modification at their next check.

In this example, `hasNext()` only compares `cursor` with `size` and does not call `checkForComodification()`. Therefore, after an external modification, `hasNext()` is not necessarily where the mismatch is detected; `next()` and `remove()` perform the check in this class. This is also how `ArrayList` is implemented: fail-fast is checked in version-checking operations, and not every method is required to throw immediately upon modification.

Usage example:

~~~java
SimpleArrayList<String> names = new SimpleArrayList<>();
names.add("An");
names.add("Binh");
names.add("Chi");

Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Binh")) {
        iterator.remove();
    }
}

// Collection retains An and Chi.
~~~

The iterator removes Binh via `remove()` itself. The expected counter is synchronized after that removal so the loop can continue and fetch Chi.

## Distinguishing Iterator-Initiated Changes from External Changes

Not every structural modification is accepted by an iterator. The deciding factor is whether the change went through an operation supported by the iterator and updated the corresponding internal state.

| Operation | modCount | expectedModCount of current iterator | Typical outcome |
|---|---:|---:|---|
| Create iterator | Unchanged | Receives current value | Traversal begins |
| Iterator calls next() | Unchanged | Unchanged | Traversal continues |
| Iterator calls remove() successfully | Increments | Updated to new modCount | That iterator remains valid |
| Collection calls add() directly | Increments | Unchanged | Old iterator may throw ConcurrentModificationException |
| Collection calls remove(index) directly | Increments | Unchanged | Old iterator may throw ConcurrentModificationException |
| Collection replaces value via set(index, value) | Does not increment if structure unchanged | Unchanged | Not treated as a structural modification |

Suppose two iterators I1 and I2 traverse the same list simultaneously. I1 performs a valid `remove()` and updates its own `expectedModCount`. I2 is unaware of this change and still holds the old value. When I2 performs a fail-fast checked operation, it can throw `ConcurrentModificationException`. That I1 can continue does not mean every iterator on the collection can continue.

If an iterator supports adding elements through a method like `ListIterator.add()`, that method also structurally modifies the collection. After adding successfully, the iterator must similarly update `expectedModCount` to continue valid traversal.

## Common Mistakes

**Forgetting to update expectedModCount after remove()**

The collection increments `modCount`, yet the iterator retains the old value. The next call can throw `ConcurrentModificationException` even though the iterator performed the change itself.

**Updating expectedModCount before removing**

If the removal operation fails, the iterator may record an incorrect version. Update only after the removal method completes successfully.

**Not adjusting cursor after removal**

In an array, elements after the removed position shift left. If `cursor` is not decremented, the iterator can skip the element that shifted into the removed slot.

**Not resetting lastReturned**

If the old index is kept after `remove()`, a second `remove()` could accidentally delete a different element without a new `next()` call. Set `lastReturned` back to -1 after successful removal.

**Updating expectedModCount for all iterators**

Do not do this. Each iterator has its own expected state. The iterator performing a valid change synchronizes itself; other iterators must still be able to detect structural changes they did not perform.

## Testing with JUnit 5

The most important test proves that the iterator can still continue after its own valid `remove()`. Other tests verify that other iterators or an externally modified iterator still detect changes, and that `remove()` enforces valid state rules.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class SimpleArrayListTest {
    @Test
    void iteratorTiepTucSauRemoveHopLeCuaChinhNo() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");
        list.add("B");
        list.add("C");

        Iterator<String> iterator = list.iterator();

        assertEquals("A", iterator.next());
        assertEquals("B", iterator.next());
        iterator.remove();

        assertEquals(2, list.size());
        assertEquals("A", list.get(0));
        assertEquals("C", list.get(1));
        assertEquals("C", iterator.next());
        assertFalse(iterator.hasNext());
    }

    @Test
    void iteratorCuPhatHienThemPhanTuTuBenNgoai() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");

        Iterator<String> iterator = list.iterator();
        list.add("B");

        assertThrows(
            ConcurrentModificationException.class,
            iterator::next
        );
    }

    @Test
    void iteratorKhacPhatHienRemoveDoIteratorThuNhatThucHien() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");
        list.add("B");

        Iterator<String> first = list.iterator();
        Iterator<String> second = list.iterator();

        assertEquals("A", first.next());
        assertEquals("A", second.next());

        first.remove();

        assertEquals("B", first.next());
        assertThrows(
            ConcurrentModificationException.class,
            second::next
        );
    }

    @Test
    void removeTruocNextVaRemoveLapLaiNemIllegalStateException() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("A");

        Iterator<String> iterator = list.iterator();
        assertThrows(IllegalStateException.class, iterator::remove);

        assertEquals("A", iterator.next());
        iterator.remove();
        assertThrows(IllegalStateException.class, iterator::remove);
        assertEquals(0, list.size());
    }

    @Test
    void nextSauKhiHetPhanTuNemNoSuchElementException() {
        SimpleArrayList<String> list = new SimpleArrayList<>();
        list.add("only");

        Iterator<String> iterator = list.iterator();
        assertEquals("only", iterator.next());
        assertThrows(NoSuchElementException.class, iterator::next);
    }
}
~~~

The first test catches the bug of forgetting to synchronize `expectedModCount`: if you omit the update line in `remove()`, the `iterator.next()` call to fetch C will throw `ConcurrentModificationException`. The second and third tests verify that external modifications are still detected. The state tests verify that `remove()` cannot be called before `next()` or repeated twice for the same element.

## Limitations of Fail-Fast

Fail-fast is a best-effort misuse-detection mechanism. It is useful for catching early cases where an iterator encounters unexpected structural modifications, but it is not a lock, provides no memory synchronization, and does not guarantee detecting every concurrent modification.

Do not rely on `ConcurrentModificationException` to coordinate multiple threads or make a collection thread-safe. If multiple threads read and write simultaneously, use proper synchronization or a collection designed for concurrent access. Iterators of concurrent collections may have different contracts, such as weakly consistent or snapshot, and do not necessarily use fail-fast.

## Application Principles

- `modCount` belongs to the collection and increments when structure changes.
- `expectedModCount` belongs to each iterator and stores the version accepted by that iterator.
- After a successful `remove()` performed by the iterator, update `expectedModCount = modCount`.
- Only synchronize after the removal operation finishes; do not update beforehand.
- Adjust `cursor` and reset `lastReturned` alongside removing the element.
- Do not update the `expectedModCount` of other iterators.
- Direct structural modifications outside the iterator can still cause old iterators to throw `ConcurrentModificationException`.
- Fail-fast only assists with error detection; it does not replace thread synchronization.

Synchronizing `expectedModCount` after a valid `remove()` allows the iterator to continue from the right position after removing an element itself. Meanwhile, other iterators still detect structural modifications they did not perform. These two behaviors establish a clear boundary between iterator-managed modifications and modifications outside the traversal.
