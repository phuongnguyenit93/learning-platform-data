# Building an Iterable<Book> Bookshelf with a Read-Only Iterator

A library management application often needs to traverse a list of books to print a catalog, search for books, or count them. Client code only needs to know that the bookshelf can provide each book in order; it does not need to know whether the shelf stores data internally using an `ArrayList`, a `LinkedList`, or another structure.

In this practice exercise, we build `Book` and `BookShelf` in Java. `BookShelf` implements `Iterable<Book>`, allowing the use of a for-each loop and returning a read-only iterator. The bookshelf can still add or remove books through the methods it manages itself. Each iterator traverses a snapshot of the data taken at the time the iterator is created, so subsequent modifications do not alter an ongoing traversal.

## 1. Distinguishing Iterable and Iterator

The two interfaces have different roles:

- **Iterable<T>** represents an object capable of providing an iterator. This interface declares `iterator()` and allows the object to be used in a for-each loop.
- **Iterator<T>** represents a specific traversal. It holds positional state and provides `hasNext()` and `next()`. The `remove()` method is optional.

A collection typically implements `Iterable`, while `iterator()` creates a new `Iterator` object each time it is called:

~~~java
for (Book book : shelf) {
    System.out.println(book.getTitle());
}
~~~

The for-each loop above is equivalent to obtaining an iterator and sequentially calling `hasNext()` and `next()`. The consumer does not have to interact directly with indices or the storage structure.

A read-only iterator still allows reading elements via `hasNext()` and `next()`. When the caller attempts `remove()`, the iterator throws `UnsupportedOperationException`. This is a useful contract when an application allows viewing the catalog but requires all modifications to go through the `BookShelf` API.

## 2. Defining the Bookshelf Contract

Before writing code, let's define the behavior that `BookShelf` commits to:

1. The bookshelf stores `Book` objects in the order they were added.
2. External code can add books and remove books by ISBN using public methods.
3. No method returns the internal list for external direct modification.
4. `iterator()` returns a read-only iterator over a snapshot of the list taken at the time of the call.
5. Each call to `iterator()` creates an independent traversal.
6. `Book` is an immutable object so that the contents of the snapshot cannot be modified through a `Book` reference.

The decision to use a snapshot is an important part of the contract. If an iterator has already been created and then books are added to or removed from the shelf, the existing iterator continues traversing the data it received. A new iterator will see the updated state of the bookshelf.

## 3. Creating an Immutable Book Class

`Book` has an ISBN, title, and author. Fields are declared `final`, no setters are provided, and input data is validated:

~~~java
import java.util.Objects;

public final class Book {
    private final String isbn;
    private final String title;
    private final String author;

    public Book(String isbn, String title, String author) {
        this.isbn = requireText(isbn, "isbn");
        this.title = requireText(title, "title");
        this.author = requireText(author, "author");
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field);
        if (value.trim().isEmpty()) {
            throw new IllegalArgumentException(
                    field + " must not be blank");
        }
        return value;
    }

    public String getIsbn() {
        return isbn;
    }

    public String getTitle() {
        return title;
    }

    public String getAuthor() {
        return author;
    }

    @Override
    public String toString() {
        return title + " — " + author + " [" + isbn + "]";
    }
}
~~~

The `Book` class does not allow modifying fields after initialization. This helps the snapshot in the iterator preserve the data of each book. If `Book` contained another mutable object, such as a list of genres, simply declaring the reference `final` would not be enough; it would be necessary to copy or provide a read-only view for the nested internal data.

## 4. Implementing BookShelf implements Iterable<Book>

The bookshelf uses `ArrayList` as its internal storage structure. This list is an implementation detail and must not be returned directly to external code.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class BookShelf implements Iterable<Book> {
    private final List<Book> books = new ArrayList<>();

    public synchronized void addBook(Book book) {
        Objects.requireNonNull(book, "book");

        for (Book existing : books) {
            if (existing.getIsbn().equals(book.getIsbn())) {
                throw new IllegalArgumentException(
                        "A book with this ISBN already exists");
            }
        }

        books.add(book);
    }

    public synchronized boolean removeBookByIsbn(String isbn) {
        Objects.requireNonNull(isbn, "isbn");

        Iterator<Book> iterator = books.iterator();
        while (iterator.hasNext()) {
            Book current = iterator.next();
            if (current.getIsbn().equals(isbn)) {
                iterator.remove();
                return true;
            }
        }
        return false;
    }

    public synchronized int size() {
        return books.size();
    }

    @Override
    public synchronized Iterator<Book> iterator() {
        List<Book> snapshot = new ArrayList<>(books);
        List<Book> readOnlySnapshot =
                Collections.unmodifiableList(snapshot);
        return readOnlySnapshot.iterator();
    }
}
~~~

The `iterator()` method performs two steps:

1. Creates a new `ArrayList` from the internal data. This copy isolates the traversal from subsequent add or remove operations on `BookShelf`.
2. Wraps the copy with `Collections.unmodifiableList()` and then obtains the iterator of the read-only view. Calling `iterator.remove()` will throw `UnsupportedOperationException`.

It does not return `books.iterator()` because that iterator allows removing elements via `remove()`. Nor should it merely return `Collections.unmodifiableList(books).iterator()` when snapshot semantics are desired: that wrapper only blocks mutations through the wrapper, while still reflecting changes to the underlying list, and the underlying iterator may fail-fast.

### Why Does BookShelf Still Use a Mutable Iterator Internally?

The `removeBookByIsbn()` method uses the internal list's iterator and calls `iterator.remove()` when a matching ISBN is found. This iterator exists only inside `BookShelf`, where the class has permission to mutate the data.

This creates a clear boundary:

- External code only receives a read-only iterator.
- `BookShelf` manages all write operations through `addBook()` and `removeBookByIsbn()`.
- The internal iterator is permitted to remove elements to avoid structurally modifying the list directly during a loop.

The two iterators have different permissions because they serve two different roles. The internal iterator should not be shared with external callers.

All access and mutation methods are synchronized. When `iterator()` runs, the snapshot is created under the same lock as `addBook()` and `removeBookByIsbn()`, so the snapshot is not interleaved with changes going through the `BookShelf` API. Once the snapshot is created, the loop does not hold the bookshelf's lock.

## 5. Using the Bookshelf with for-each

Application code can traverse books without knowing `BookShelf` uses `ArrayList`:

~~~java
public class BookShelfDemo {
    public static void main(String[] args) {
        BookShelf shelf = new BookShelf();
        shelf.addBook(new Book(
                "9780134685991",
                "Effective Java",
                "Joshua Bloch"));
        shelf.addBook(new Book(
                "9780201633610",
                "Design Patterns",
                "Erich Gamma et al."));

        for (Book book : shelf) {
            System.out.println(book);
        }

        System.out.println("Number of books: " + shelf.size());
    }
}
~~~

The for-each loop calls `shelf.iterator()` to obtain an iterator. With the current design, the iterator receives a snapshot when the loop begins. Traversal order preserves insertion order.

If explicit control over the traversal process is needed, `Iterator` can be used directly:

~~~java
Iterator<Book> iterator = shelf.iterator();
while (iterator.hasNext()) {
    Book book = iterator.next();
    System.out.println(book.getTitle());
}
~~~

There is no need to cast `BookShelf` to `List` or access the `books` field. Thanks to `Iterable<Book>`, the calling class depends only on the traversal contract.

## 6. Verifying That the Iterator Is Truly Read-Only

The iterator returned by `BookShelf` does not support `remove()`. Attempting to remove an element raises `UnsupportedOperationException`:

~~~java
Iterator<Book> iterator = shelf.iterator();
Book first = iterator.next();

try {
    iterator.remove();
} catch (UnsupportedOperationException expected) {
    System.out.println("Cannot remove book through iterator");
}

System.out.println("Number of books is still: " + shelf.size());
~~~

The exception must occur before `BookShelf` state is altered. Callers wanting to remove a book must use the intentional API:

~~~java
boolean removed = shelf.removeBookByIsbn("9780134685991");
System.out.println("Removed: " + removed);
~~~

This allows `BookShelf` to validate input, uphold invariants such as non-duplicate ISBNs, and synchronize mutations. If a public iterator allowed arbitrary removal, business rules could be bypassed.

## 7. Understanding Snapshot Semantics When Data Changes

Let's create an iterator first, then add a book:

~~~java
BookShelf shelf = new BookShelf();
shelf.addBook(new Book("ISBN-1", "Clean Code", "Robert C. Martin"));

Iterator<Book> earlierView = shelf.iterator();
shelf.addBook(new Book("ISBN-2", "Refactoring", "Martin Fowler"));

while (earlierView.hasNext()) {
    System.out.println(earlierView.next().getTitle());
}

// A new iterator sees both books.
for (Book book : shelf) {
    System.out.println(book.getTitle());
}
~~~

`earlierView` only sees Clean Code because it holds the snapshot created before Refactoring was added. The for-each loop creates a new iterator and therefore sees both books.

The same happens when removing a book. An iterator created before the removal still retains the book in its snapshot; a new iterator no longer sees that book. These are snapshot semantics, often useful when a stable traversal is desired.

| Way of creating iterator | Behavior when the original collection changes |
|---|---|
| Direct iterator from internal ArrayList | May throw `ConcurrentModificationException` when structural modification is detected |
| Iterator from unmodifiable view of original list | Disallows `remove` through the iterator, but still observes source changes; underlying iterator may still fail-fast |
| Iterator from copy wrapped as unmodifiable | Continues traversing old snapshot; unaffected by subsequent additions or removals |

Read-only and snapshot are two separate properties:

- **Read-only** states that the recipient of the iterator cannot modify the collection through the iterator.
- **Snapshot** states that the set of elements in the traversal does not change when the original source changes after iterator creation.

An iterator can be read-only while still traversing a changing collection. This practice exercise chooses both properties to make the `BookShelf` contract predictable.

## 8. Testing the Contract with JUnit 5

Tests should verify traversal results, modification permissions, and the effect of collection changes. Each test creates its own bookshelf so there is no dependency on execution order.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Iterator;
import org.junit.jupiter.api.Test;

class BookShelfTest {

    private Book book(String isbn, String title) {
        return new Book(isbn, title, "Author");
    }

    @Test
    void keSachRongCoIteratorHopLe() {
        BookShelf shelf = new BookShelf();
        Iterator<Book> iterator = shelf.iterator();

        assertFalse(iterator.hasNext());
        assertEquals(0, shelf.size());
    }

    @Test
    void forEachDuyetTheoThuTuThem() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        shelf.addBook(book("ISBN-2", "B"));

        String[] titles = new String[2];
        int index = 0;
        for (Book current : shelf) {
            titles[index++] = current.getTitle();
        }

        assertEquals(Arrays.asList("A", "B"),
                Arrays.asList(titles));
    }

    @Test
    void iteratorKhongChoPhepXoa() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        Iterator<Book> iterator = shelf.iterator();

        assertEquals("A", iterator.next().getTitle());
        assertThrows(
                UnsupportedOperationException.class,
                iterator::remove);
        assertEquals(1, shelf.size());
        assertEquals("A", shelf.iterator().next().getTitle());
    }

    @Test
    void moiIteratorCoViTriDuyetDocLap() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        shelf.addBook(book("ISBN-2", "B"));

        Iterator<Book> first = shelf.iterator();
        Iterator<Book> second = shelf.iterator();

        assertEquals("A", first.next().getTitle());
        assertEquals("A", second.next().getTitle());
        assertEquals("B", first.next().getTitle());
        assertEquals("B", second.next().getTitle());
    }

    @Test
    void iteratorCuGiuBanChupKhiKeSachDuocThem() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        Iterator<Book> snapshot = shelf.iterator();

        shelf.addBook(book("ISBN-2", "B"));

        assertEquals("A", snapshot.next().getTitle());
        assertFalse(snapshot.hasNext());
        assertEquals(2, shelf.size());
        Iterator<Book> current = shelf.iterator();
        assertEquals("A", current.next().getTitle());
        assertEquals("B", current.next().getTitle());
    }

    @Test
    void iteratorCuVanDocDuocSachDaBiXoaKhoiKe() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        Iterator<Book> snapshot = shelf.iterator();

        assertTrue(shelf.removeBookByIsbn("ISBN-1"));

        assertEquals("A", snapshot.next().getTitle());
        assertEquals(0, shelf.size());
        assertFalse(shelf.iterator().hasNext());
    }

    @Test
    void xoaTheoIsbnChiXoaSachDuocYeuCau() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));
        shelf.addBook(book("ISBN-2", "B"));

        assertTrue(shelf.removeBookByIsbn("ISBN-1"));
        assertFalse(shelf.removeBookByIsbn("ISBN-404"));
        assertEquals(1, shelf.size());
        assertEquals("B", shelf.iterator().next().getTitle());
    }

    @Test
    void khongChapNhanHaiSachTrungIsbn() {
        BookShelf shelf = new BookShelf();
        shelf.addBook(book("ISBN-1", "A"));

        assertThrows(
                IllegalArgumentException.class,
                () -> shelf.addBook(book("ISBN-1", "Another title")));
        assertEquals(1, shelf.size());
    }
}
~~~

### Required Test Matrix

| Case | Expected Result |
|---|---|
| Empty bookshelf | `hasNext()` returns `false` |
| One or more books | Traverses all elements in insertion order |
| Calling `iterator()` twice | Two independent cursors |
| Calling `remove()` on public iterator | `UnsupportedOperationException`; shelf unchanged |
| Adding a book after creating iterator | Old iterator does not see the new book |
| Removing a book after creating iterator | Old iterator still sees the old snapshot |
| Removing an existing ISBN | Returns `true` and new iterator does not see the book |
| Removing a non-existent ISBN | Returns `false` and shelf unchanged |
| Adding a duplicate ISBN | `IllegalArgumentException` and shelf unchanged |

If extending `BookShelf` to accept an initial list through a constructor, test defensive copying of the input. Modifying the list held by the caller after creating the shelf must not alter the internal data.

## 9. Common Mistakes

| Mistake | Why It Is a Problem | How to Fix |
|---|---|---|
| Returning `books.iterator()` | Callers can invoke `remove()` to mutate the list | Return an iterator over an unmodifiable snapshot |
| Returning the `books` field directly | Callers can add, remove, or clear data | Keep the field private and expose only `Iterable` |
| Only using an unmodifiable view on the original list | The view blocks writes through the view but still reflects source changes | Copy first, then wrap as unmodifiable |
| Using the same iterator for every call | Loops share a cursor and interfere with each other | Create a new iterator on every `iterator()` call |
| Allowing `Book` to mutate after being added | Snapshot only copies references, not object state | Use an immutable `Book` or perform appropriate deep copying |
| Removing elements in a for-each over the original list | Can cause `ConcurrentModificationException` | Use an internal iterator with `remove()` or a dedicated removal API |
| Assuming a read-only iterator means an immutable collection | The bookshelf can still mutate via `addBook()` and `removeBookByIsbn()` | Clearly document collection mutability and snapshot semantics |

Do not catch `UnsupportedOperationException` and silently ignore it as normal handling. This exception is a signal that calling code is violating the read-only contract. If business logic requires removal, call the removal method provided by `BookShelf`.

## 10. Extending the Practice Exercise

After completing the basic version, you can extend it yourself with the following requirements:

1. Add a method to search books by author that only returns an iterable result without exposing the internal list.
2. Add a constructor accepting `Collection<Book>` and ensure defensive copying of the input data.
3. Create a `ReadOnlyBookShelf` class that only implements `Iterable<Book>` and exposes no add or remove methods.
4. Compare a snapshot iterator with a live read-only iterator over an `ArrayList`; record how each reacts when the source is modified.
5. Write a test where two threads concurrently call `addBook()` and `iterator()`, verifying each iterator receives a consistent snapshot.
6. Try replacing `ArrayList` with another storage structure without modifying the for-each calling code.

When implementing the fifth requirement, route all reads and writes through the synchronized methods of `BookShelf`. The returned iterator still has its own cursor; do not share a single iterator across two threads calling `next()` concurrently.

## 11. Completion Checklist

- [ ] `Book` is immutable and validates input data.
- [ ] `BookShelf` implements `Iterable<Book>`.
- [ ] The storage list is kept private.
- [ ] `iterator()` returns an iterator over a read-only snapshot.
- [ ] Two calls to `iterator()` create two independent cursors.
- [ ] The for-each loop traverses in the correct order.
- [ ] `remove()` on the public iterator throws `UnsupportedOperationException`.
- [ ] Modifying `BookShelf` does not alter an already created snapshot.
- [ ] Adding and removing books via the `BookShelf` API works correctly.
- [ ] All edge cases in the test matrix are verified.

The bookshelf completes the practice exercise when callers can traverse books via `Iterable<Book>` without depending on the storage structure, cannot mutate data through the iterator, and receive consistent behavior when the shelf changes while a traversal is in progress.
