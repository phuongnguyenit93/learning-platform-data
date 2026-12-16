# Integrating Domain Collections, Client Code, and Regression Tests

An iterator only provides value when integrated into real application code. The collection must protect domain rules and provide a clear traversal mechanism; client code must operate through that contract; tests must verify that behaviors remain intact when the storage structure or implementation changes.

This lesson builds a `BookShelf` containing `Book` objects. The bookshelf enforces several domain rules: each book must have a valid ISBN, ISBNs must not be duplicated, and insertion order is preserved. `BookShelf` implements `Iterable<Book>` so the reporting service can traverse books without knowing whether the data is stored in an `ArrayList` or a `LinkedList`.

The integration goal consists of three parts:

1. **Domain collection:** encapsulates data and protects bookshelf invariants.
2. **Client code:** accepts `Iterable<Book>` and processes each book using `for-each`.
3. **Integration and regression tests:** verify the public contract, then prove the storage structure can be swapped without breaking client code.

## Boundary Between the Collection and Client Code

The bookshelf owns the data and book-addition rules. The reporting service only needs to receive a traversable source:

~~~text
BookShelf
  ├─ enforces ISBN rules
  ├─ preserves book order
  └─ provides Iterable<Book>
           |
           v
    for-each / Iterator<Book>
           |
           v
    BookReportService
           |
           v
    book title report
~~~

`BookShelf` implements `Iterable<Book>` because it represents a collection of books. The `iterator()` method provides the traversal. `BookReportService` depends on `Iterable<Book>` instead of `BookShelf`, because report generation only needs to read elements in order.

This boundary enables swapping the storage structure without propagating changes to the service. It also allows the service to accept data from another source, provided that source offers the same protocol.

## Defining Domain Invariants

Before implementing the iterator, identify what the collection must protect. For the bookshelf in this example:

| Rule | Published Behavior |
|---|---|
| Book must not be null | `add(null)` throws `NullPointerException` |
| ISBN must not be null or blank | `Book` constructor rejects invalid input |
| ISBN is unique within a shelf | Adding a book with an existing ISBN throws `IllegalArgumentException` |
| Insertion order is preserved | Iterator returns books in successful insertion order |
| Client code must not mutate the collection via the iterator | `iterator.remove()` throws `UnsupportedOperationException` |
| Collection may be empty | Iterator remains valid; `hasNext()` returns `false` |

These rules belong to the collection, not the iterator. The iterator only provides traversal over accepted books. If client code could access the internal list directly, it could bypass ISBN validation or corrupt the order; therefore, storage data must be encapsulated.

## Building the Book Object

`Book` represents a book with an ISBN, title, author, and page count. The constructor validates required fields so the collection never has to handle objects missing data:

~~~java
import java.util.Objects;

public record Book(
    String isbn,
    String title,
    String author,
    int pages
) {
    public Book {
        isbn = Objects.requireNonNull(isbn, "isbn").trim();
        title = Objects.requireNonNull(title, "title").trim();
        author = Objects.requireNonNull(author, "author").trim();

        if (isbn.isEmpty()) {
            throw new IllegalArgumentException("ISBN must not be empty");
        }
        if (title.isEmpty()) {
            throw new IllegalArgumentException("Title must not be empty");
        }
        if (author.isEmpty()) {
            throw new IllegalArgumentException("Author must not be empty");
        }
        if (pages <= 0) {
            throw new IllegalArgumentException("Pages must be positive");
        }
    }
}
~~~

A Java `record` is used here to keep the code concise. If a project uses a Java version that does not yet support records, it can be replaced with a regular class having `private final` fields, a constructor, and getters. The data contract does not depend on `record`.

## Building BookShelf Implementing Iterable<Book>

The bookshelf maintains its internal list as `List<Book>`. Initially, we use `ArrayList` to preserve insertion order and support efficient sequential access. The collection exposes only addition, size, and iterator operations; it does not return the internal list externally.

The iterator is provided via an unmodifiable view. This view is backed by the underlying list: callers cannot remove through the iterator, while additions made via `BookShelf.add()` still affect the same data. Therefore, the iterator is not a snapshot; if the structure changes during traversal, the underlying iterator may apply its fail-fast policy.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

public final class BookShelf implements Iterable<Book> {
    private final List<Book> books = new ArrayList<>();

    public void add(Book book) {
        Objects.requireNonNull(book, "book");

        boolean duplicateIsbn = books.stream()
            .anyMatch(existing -> existing.isbn().equals(book.isbn()));

        if (duplicateIsbn) {
            throw new IllegalArgumentException(
                "A book with this ISBN already exists: " + book.isbn()
            );
        }

        books.add(book);
    }

    public int size() {
        return books.size();
    }

    public boolean isEmpty() {
        return books.isEmpty();
    }

    @Override
    public Iterator<Book> iterator() {
        return Collections.unmodifiableList(books).iterator();
    }
}
~~~

`add()` checks for `null` and duplicate ISBNs before adding. When an addition is rejected, the list does not change. `iterator()` returns an iterator over an unmodifiable view so consuming code can read books without bypassing the domain API to delete books.

An unmodifiable view and a snapshot are two different concepts. `Collections.unmodifiableList(books)` prevents mutation through the view but still reflects the contents of `books`. If business requirements state that each iterator must see an independent snapshot taken at creation time, `List.copyOf(books).iterator()` can be used; in return, each iterator creation must copy the elements. This example chooses a collection-backed view to avoid copying and documents that behavior clearly.

## Writing Client Code Depending Only on Iterable

The reporting service does not need to add books, validate ISBNs, or access indices. It simply traverses elements and builds a list of titles:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class BookReportService {
    public List<String> titles(Iterable<Book> books) {
        Objects.requireNonNull(books, "books");

        List<String> result = new ArrayList<>();
        for (Book book : books) {
            result.add(book.title());
        }

        return List.copyOf(result);
    }
}
~~~

The `for-each` loop uses the iterator protocol underneath. Each loop obtains a new iterator from the `Iterable`, checks for remaining elements, and fetches the next element. The service does not know whether the source is `BookShelf`, `ArrayList`, `LinkedList`, or another custom collection.

Returning `List.copyOf(result)` ensures the caller receives an unmodifiable result. This is a choice of the reporting API; it does not alter the policy of the source collection.

## End-to-End Integration

The application creates a bookshelf, adds data via the domain API, and passes the bookshelf to the service:

~~~java
import java.util.List;

public class BookShelfApplication {
    public static void main(String[] args) {
        BookShelf shelf = new BookShelf();
        shelf.add(new Book(
            "978-0134685991",
            "Effective Java",
            "Joshua Bloch",
            416
        ));
        shelf.add(new Book(
            "978-0201633610",
            "Design Patterns",
            "Erich Gamma",
            395
        ));

        BookReportService reportService = new BookReportService();
        List<String> titles = reportService.titles(shelf);

        titles.forEach(System.out::println);
    }
}
~~~

The processing flow has three clear boundaries:

1. The application constructs domain objects and asks `BookShelf` to add them.
2. `BookShelf` enforces ISBN rules, stores books, and provides an iterator.
3. `BookReportService` accepts `Iterable<Book>` and processes each book.

If an ISBN is duplicated, the error occurs at the add operation and the data is never placed on the shelf. The reporting service does not need to repeat that check because it only receives books already accepted by the collection.

## Integration Testing Through the Public API

Integration tests must confirm that the collection, iterator, and client code work together. Test observable behavior through the API rather than inspecting the `books` field or requiring the collection to use `ArrayList`.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Arrays;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;
import org.junit.jupiter.api.Test;

class BookShelfIntegrationTest {
    private Book book(String isbn, String title) {
        return new Book(isbn, title, "Author", 200);
    }

    @Test
    void collectionRongTaoBaoCaoRong() {
        BookShelf shelf = new BookShelf();
        BookReportService service = new BookReportService();

        assertTrue(shelf.isEmpty());
        assertEquals(List.of(), service.titles(shelf));
    }

    @Test
    void iteratorVaConsumerGiuThuTuThemSach() {
        BookShelf shelf = new BookShelf();
        shelf.add(book("ISBN-1", "First"));
        shelf.add(book("ISBN-2", "Second"));
        shelf.add(book("ISBN-3", "Third"));

        BookReportService service = new BookReportService();

        assertEquals(
            List.of("First", "Second", "Third"),
            service.titles(shelf)
        );
    }

    @Test
    void tuChoiSachNullVaIsbnTrung() {
        BookShelf shelf = new BookShelf();
        Book first = book("ISBN-1", "First");
        shelf.add(first);

        assertThrows(
            NullPointerException.class,
            () -> shelf.add(null)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> shelf.add(book("ISBN-1", "Duplicate"))
        );

        assertEquals(1, shelf.size());
    }

    @Test
    void bookTuChoiIsbnRong() {
        assertThrows(
            IllegalArgumentException.class,
            () -> book("   ", "Invalid ISBN")
        );
    }

    @Test
    void iteratorChiDocKhongChoXoaSach() {
        BookShelf shelf = new BookShelf();
        shelf.add(book("ISBN-1", "First"));
        shelf.add(book("ISBN-2", "Second"));

        Iterator<Book> iterator = shelf.iterator();
        assertEquals("First", iterator.next().title());

        assertThrows(
            UnsupportedOperationException.class,
            iterator::remove
        );
        assertEquals(2, shelf.size());
    }

    @Test
    void moiIteratorCoTrangThaiDuyetDocLap() {
        BookShelf shelf = new BookShelf();
        shelf.add(book("ISBN-1", "First"));
        shelf.add(book("ISBN-2", "Second"));

        Iterator<Book> first = shelf.iterator();
        Iterator<Book> second = shelf.iterator();

        assertEquals("First", first.next().title());
        assertEquals("First", second.next().title());
        assertEquals("Second", first.next().title());
        assertEquals("Second", second.next().title());
    }

    @Test
    void consumerCoTheNhanMotIterableKhacBookShelf() {
        List<Book> linkedBooks = new LinkedList<>(Arrays.asList(
            book("ISBN-1", "Linked First"),
            book("ISBN-2", "Linked Second")
        ));

        BookReportService service = new BookReportService();

        assertEquals(
            List.of("Linked First", "Linked Second"),
            service.titles(linkedBooks)
        );
    }
}
~~~

The tests above verify:

- An empty shelf still provides a valid traversal source.
- Book order is preserved from insertion to reporting.
- Domain rules are enforced at `BookShelf.add()`.
- The iterator does not allow client code to delete books directly.
- Each call to `iterator()` creates independent traversal state.
- The reporting service can accept an `Iterable<Book>` other than `BookShelf`.

The last test is crucial for substitutability. It shows the service depends on the `Iterable<Book>` contract, not on a concrete collection class.

## Regression Testing When Swapping Storage Structures

Suppose insertion/removal performance at both ends of the list becomes important and the team decides to replace `ArrayList` with `LinkedList`. The change inside `BookShelf` only requires changing the initialization line:

~~~java
// Before:
private final List<Book> books = new ArrayList<>();

// After:
private final List<Book> books = new LinkedList<>();
~~~

The `add()`, `size()`, `isEmpty()`, and `iterator()` methods still use the `List` interface. Application code, `BookReportService`, and the contract tests do not need to know the list type changed.

After making the change, re-run the entire `BookShelfIntegrationTest`. If the tests still pass, we have evidence that the public behavior to preserve has been maintained:

| Public Behavior | What Must Hold After Switching ArrayList to LinkedList |
|---|---|
| Null rejection | `add(null)` still throws `NullPointerException` |
| Unique ISBN | Does not add a book with an existing ISBN |
| Insertion order | Iterator still returns books in insertion order |
| Read-only iterator | `remove()` still throws `UnsupportedOperationException` |
| Independent traversal | Two new iterators maintain separate state |
| Consuming code | Report still accepts `Iterable` and returns exact titles |

Do not write assertions requiring the internal field to be `ArrayList` or `LinkedList`. That is an implementation detail. Good regression tests focus on the contract observed by consumers.

Changing the storage structure can alter performance characteristics and certain behaviors under concurrent modification. If the API explicitly publishes a fail-fast or snapshot policy, test that policy separately. Do not accidentally turn an implementation-dependent quirk into an API commitment if the business logic does not require it.

## Distinguishing Unit, Integration, and Regression Tests

The three test groups serve different purposes:

| Test Type | Scope | Example in This Lesson |
|---|---|---|
| Unit | A single component and its rules | `Book` rejects blank ISBN; `BookShelf` rejects duplicate ISBN |
| Integration | Multiple components working together | `BookShelf` provides `Iterable` for `BookReportService` to generate a report |
| Regression | Existing behavior remains correct after a change | Replacing `ArrayList` with `LinkedList` preserves report output and the iterator contract |

A test can be both an integration test and a regression test if it spans multiple components and is retained to protect behavior during refactoring. What matters is that test names and test data clearly communicate which behavior is being protected.

## Changes That Should Not Leak into Client Code

When integrating Iterator, watch for signs of overly tight coupling:

- The service calls `get(index)` or casts `BookShelf` to a concrete list class.
- The service directly accesses an internal array or nodes.
- The service checks for duplicate ISBNs itself instead of letting the collection handle it.
- Application code manually manages a cursor or loop index when only sequential processing is needed.
- Tests assert the storage class type instead of order, data, and published exceptions.

If these dependencies appear, consider changing the parameter to `Iterable<Book>` and keeping domain rules inside the collection. For operations needing indexed access or complex updates, choose a more suitable abstraction rather than forcing every need into a sequential iterator.

## Integration Completion Checklist

- [ ] Domain objects validate required data.
- [ ] The collection preserves invariants such as unique ISBNs and insertion order.
- [ ] Storage data is encapsulated; no directly mutable internal list is returned.
- [ ] The collection implements `Iterable<Book>` and clearly states whether its iterator is read-only or mutable.
- [ ] Consuming code accepts `Iterable<Book>` if only sequential traversal is required.
- [ ] Tests cover empty collections, ordering, `null`, duplicate data, and modification permissions.
- [ ] Integration tests confirm the collection and consumer collaborate properly.
- [ ] Regression tests do not depend on the internal storage structure type.
- [ ] When changing the storage structure, re-run the same contract and integration test suite.

Integration succeeds when the collection upholds domain rules, the consumer only needs the traversal protocol, and the test suite protects public behavior. As a result, the team can change internal storage without rewriting client code or losing the guarantees the application relies on.
