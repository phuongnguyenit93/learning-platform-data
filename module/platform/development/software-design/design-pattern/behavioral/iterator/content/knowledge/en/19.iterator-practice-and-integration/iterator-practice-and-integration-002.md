# Swapping the Bookshelf Storage Structure While Keeping Iterator Client Code Intact

## Context and Objectives

A bookshelf management application initially stores books in an `ArrayList`. After the number of books grows, the development team wants to try a linked list structure so that appending books to the end of the shelf has consistent cost and does not depend on resizing an underlying array. The requirement is that existing code that reads and displays books must continue to work as before.

This is a fitting scenario for applying the Iterator pattern. Iterator provides a uniform sequential traversal mechanism, while the collection decides where data is stored and how it is organized. Client code only needs to know the traversal contract, not whether the collection uses an array or linked nodes.

This lesson falls under `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`: designing an iterator for sequential traversal so client code does not depend on the internal storage structure. After this lesson, you will be able to:

- Define a stable contract between the bookshelf and data-consuming code.
- Replace `ArrayList` with a linked list while preserving traversal behavior.
- Implement a custom iterator with independent state and detection of certain structural changes.
- Compare the costs of insertion, removal, iterator creation, and full traversal.
- Run the same contract test suite across multiple storage implementations.

## 1. Defining the Contract Before Changing the Structure

Suppose the original code reads books as follows:

~~~java
for (Book book : shelf) {
    System.out.println(book.getTitle());
}
~~~

Java's for-each loop works on any object implementing `Iterable`. The compiler translates it into obtaining an iterator, checking `hasNext()`, and calling `next()`. Therefore, if the bookshelf continues to implement `Iterable<Book>` and the iterator returns books in the promised order, consuming code does not need to know the internal storage structure.

We define the public contract of the bookshelf:

- `add(book)`: appends a book to the end of the shelf; rejects `null`.
- `removeByIsbn(isbn)`: removes the first book with a matching ISBN; returns `true` if removed.
- `size()`: returns the current number of books.
- `iterator()`: returns a new iterator starting from the first book.
- Traversal order is the insertion order of the remaining books.
- The iterator does not support direct removal via `Iterator.remove()`; mutate data through the bookshelf's methods.
- Structural modification of the shelf during traversal may cause the active iterator to throw `ConcurrentModificationException`. This is a best-effort error-detection mechanism, not a thread synchronization mechanism.

This contract describes the behavior API users can rely on. It does not reveal whether the bookshelf uses an array, linked nodes, or another structure.

We can represent the dependency boundary as follows:

~~~mermaid
flowchart LR
    Client["Bookshelf client code"] --> Contract["BookShelf / Iterable<Book>"]
    Contract --> Array["ArrayBookShelf"]
    Contract --> Linked["LinkedBookShelf"]
    Array --> ArrayList["ArrayList<Book>"]
    Linked --> Nodes["Linked nodes"]
~~~

Consuming code depends on the `BookShelf` or `Iterable<Book>` contract. Storage classes fulfill that contract in their own way.

## 2. First Version: Storing Books with ArrayList

With `ArrayList`, data is stored in a resizable array. The `ArrayList` iterator holds the current position and a reference to the collection. Creating an iterator takes constant time; each step to get the next element accesses the element by index.

The advantage of this storage is contiguous memory layout, which often utilizes CPU cache well during traversal. Appending to the end usually has amortized `O(1)` cost, though an individual append may require allocating a new array and copying data. Removing an element in the middle requires shifting subsequent elements.

## 3. Second Version: Storing Books with a Linked List

With a singly linked list, each node holds a book and a reference to the next node. The bookshelf maintains two references: `head` to the first node and `tail` to the last node.

The iterator only needs to keep a reference to the next node to be returned. Each `next()` call retrieves the book at the current node and advances the reference to the next node. The iterator does not need to create a copy of the list.

When appending to the end, the shelf links the new node after `tail` and updates `tail`. When removing by ISBN, the shelf must find the matching node, then link the previous node to the following node. Searching still requires sequential traversal.

## 4. Implementing Both Structures with the Same API

The example below places the classes in a single file to make clear the relationship between the contract, the two storage implementations, and client code. The code is compatible with Java 8 and later.

~~~java
import java.util.ArrayList;
import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.List;
import java.util.NoSuchElementException;
import java.util.Objects;

public final class IteratorShelfDemo {

    public static final class Book {
        private final String isbn;
        private final String title;

        public Book(String isbn, String title) {
            this.isbn = Objects.requireNonNull(isbn, "isbn");
            this.title = Objects.requireNonNull(title, "title");
        }

        public String getIsbn() {
            return isbn;
        }

        public String getTitle() {
            return title;
        }
    }

    public interface BookShelf extends Iterable<Book> {
        void add(Book book);

        boolean removeByIsbn(String isbn);

        int size();
    }

    public static final class ArrayBookShelf implements BookShelf {
        private final List<Book> books = new ArrayList<>();

        @Override
        public void add(Book book) {
            books.add(Objects.requireNonNull(book, "book"));
        }

        @Override
        public boolean removeByIsbn(String isbn) {
            Objects.requireNonNull(isbn, "isbn");

            for (int i = 0; i < books.size(); i++) {
                if (books.get(i).getIsbn().equals(isbn)) {
                    books.remove(i);
                    return true;
                }
            }
            return false;
        }

        @Override
        public int size() {
            return books.size();
        }

        @Override
        public Iterator<Book> iterator() {
            Iterator<Book> delegate = books.iterator();

            return new Iterator<Book>() {
                @Override
                public boolean hasNext() {
                    return delegate.hasNext();
                }

                @Override
                public Book next() {
                    return delegate.next();
                }

                @Override
                public void remove() {
                    throw new UnsupportedOperationException(
                        "Use BookShelf.removeByIsbn()"
                    );
                }
            };
        }
    }

    public static final class LinkedBookShelf implements BookShelf {
        private static final class Node {
            private final Book book;
            private Node next;

            private Node(Book book) {
                this.book = book;
            }
        }

        private Node head;
        private Node tail;
        private int size;
        private int modCount;

        @Override
        public void add(Book book) {
            Node node = new Node(Objects.requireNonNull(book, "book"));

            if (tail == null) {
                head = node;
                tail = node;
            } else {
                tail.next = node;
                tail = node;
            }

            size++;
            modCount++;
        }

        @Override
        public boolean removeByIsbn(String isbn) {
            Objects.requireNonNull(isbn, "isbn");

            Node previous = null;
            Node current = head;

            while (current != null) {
                if (current.book.getIsbn().equals(isbn)) {
                    if (previous == null) {
                        head = current.next;
                    } else {
                        previous.next = current.next;
                    }

                    if (current == tail) {
                        tail = previous;
                    }

                    size--;
                    modCount++;
                    return true;
                }

                previous = current;
                current = current.next;
            }

            return false;
        }

        @Override
        public int size() {
            return size;
        }

        @Override
        public Iterator<Book> iterator() {
            return new Iterator<Book>() {
                private Node cursor = head;
                private final int expectedModCount = modCount;

                private void checkForComodification() {
                    if (expectedModCount != modCount) {
                        throw new ConcurrentModificationException();
                    }
                }

                @Override
                public boolean hasNext() {
                    checkForComodification();
                    return cursor != null;
                }

                @Override
                public Book next() {
                    checkForComodification();

                    if (cursor == null) {
                        throw new NoSuchElementException();
                    }

                    Book result = cursor.book;
                    cursor = cursor.next;
                    return result;
                }

                @Override
                public void remove() {
                    throw new UnsupportedOperationException(
                        "Use BookShelf.removeByIsbn()"
                    );
                }
            };
        }
    }

    public static void printTitles(Iterable<Book> books) {
        for (Book book : books) {
            System.out.println(book.getTitle());
        }
    }

    private static void populateAndPrint(BookShelf shelf) {
        shelf.add(new Book("978-0134685991", "Effective Java"));
        shelf.add(new Book("978-0201633610", "Design Patterns"));
        shelf.add(new Book("978-0132350884", "Clean Code"));

        printTitles(shelf);
    }

    public static void main(String[] args) {
        BookShelf shelf = new ArrayBookShelf();
        populateAndPrint(shelf);

        // Choose the new storage structure at instantiation.
        shelf = new LinkedBookShelf();
        populateAndPrint(shelf);
    }
}
~~~

Both classes implement `BookShelf`. The `printTitles()` method only accepts `Iterable<Book>` because it only needs traversal capability. The `populateAndPrint()` method accepts `BookShelf` because it needs to add data and then display it.

To switch to the linked list, instantiation changes from `new ArrayBookShelf()` to `new LinkedBookShelf()`. The body of `printTitles()`, the for-each loop, and operations through `BookShelf` remain unchanged.

### How Does the Linked List Iterator Work?

When `iterator()` is called, `LinkedBookShelf` creates a new iterator object with:

- `cursor` pointing to `head` at the time of iterator creation.
- `expectedModCount` recording the number of structural changes at that moment.

`hasNext()` checks whether `cursor` still points to a node. `next()` returns the book at the current node and then advances `cursor` to the next node. If no node remains, `next()` throws `NoSuchElementException`.

Each iterator has its own `cursor`. Two loops over the same shelf do not share a traversal position. Nor does the iterator copy all books: it only holds one reference to the next node and one integer recording the structural version.

When `add()` or `removeByIsbn()` alters the structure, `modCount` increments. An iterator created prior to the change detects that `expectedModCount` no longer matches and throws `ConcurrentModificationException` on the next check. This detection helps uncover bugs involving modifying a collection during traversal; it does not make the collection safe under concurrent multi-threaded access.

`ArrayBookShelf` delegates traversal to `ArrayList`'s iterator and wraps it to maintain the same contract of not supporting `Iterator.remove()`. Both storage implementations thus expose the same removal behavior through `removeByIsbn()`.

## 5. Comparing Costs and Operational Characteristics

Let `n` be the number of books on the shelf. The following table describes the typical complexity of the two implementations in the example.

| Operation | ArrayBookShelf | LinkedBookShelf |
|---|---:|---:|
| Create iterator | O(1) | O(1) |
| hasNext() | O(1) | O(1) |
| next() | O(1) | O(1) |
| Full traversal | O(n) | O(n) |
| Append to end | O(1) amortized | O(1) |
| Search and remove by ISBN | O(n) search and shift | O(n) search, O(1) relink |
| Extra memory per element | Reference in array | Node and `next` reference |

Having the same `O(n)` complexity for full traversal does not mean the two storage structures run at the same speed. `ArrayList` generally benefits from contiguous memory and fewer auxiliary objects. A linked list must follow `next` references; nodes may be scattered in memory and each node requires extra memory for the link.

The linked list in the example maintains `tail`, so appending to the end is `O(1)`. Without `tail`, each append would have to traverse from `head` to the last node and could take `O(n)`. A small state detail like `tail` can significantly alter the cost of an API.

Conversely, removing by ISBN still requires finding the element. The linked list only makes the relinking step after finding the node `O(1)`. `ArrayList` must shift subsequent elements. The choice of storage structure should be based on the application's actual ratio of insertions, removals, lookups, and traversals.

## 6. Contract Testing Across Both Storage Structures

A common mistake when swapping storage structures is testing only the new class. Instead, describe the public behavior once and run the same test suite against every implementation. That way, changing the storage structure cannot silently alter order, iterator behavior, or removal rules.

The example uses JUnit 5 parameterized tests. Each factory creates an implementation, while the tests verify the same contract:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.ConcurrentModificationException;
import java.util.Iterator;
import java.util.NoSuchElementException;
import java.util.function.Supplier;
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

class BookShelfContractTest {

    static Stream<Supplier<IteratorShelfDemo.BookShelf>> implementations() {
        return Stream.of(
            IteratorShelfDemo.ArrayBookShelf::new,
            IteratorShelfDemo.LinkedBookShelf::new
        );
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void preservesOrderAndHandlesEmptyShelf(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();

        Iterator<IteratorShelfDemo.Book> empty = shelf.iterator();
        assertFalse(empty.hasNext());
        assertThrows(NoSuchElementException.class, empty::next);

        IteratorShelfDemo.Book first =
            new IteratorShelfDemo.Book("ISBN-1", "Book One");
        IteratorShelfDemo.Book second =
            new IteratorShelfDemo.Book("ISBN-2", "Book Two");

        shelf.add(first);
        shelf.add(second);

        Iterator<IteratorShelfDemo.Book> iterator = shelf.iterator();
        assertTrue(iterator.hasNext());
        assertTrue(iterator.hasNext());
        assertSame(first, iterator.next());
        assertSame(second, iterator.next());
        assertFalse(iterator.hasNext());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void eachIteratorHasAnIndependentCursor(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();
        IteratorShelfDemo.Book first =
            new IteratorShelfDemo.Book("ISBN-1", "Book One");
        IteratorShelfDemo.Book second =
            new IteratorShelfDemo.Book("ISBN-2", "Book Two");

        shelf.add(first);
        shelf.add(second);

        Iterator<IteratorShelfDemo.Book> left = shelf.iterator();
        Iterator<IteratorShelfDemo.Book> right = shelf.iterator();

        assertSame(first, left.next());
        assertSame(first, right.next());
        assertSame(second, left.next());
        assertSame(second, right.next());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void removesFirstAndLastElementsThroughShelfApi(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();
        IteratorShelfDemo.Book first =
            new IteratorShelfDemo.Book("ISBN-1", "Book One");
        IteratorShelfDemo.Book middle =
            new IteratorShelfDemo.Book("ISBN-2", "Book Two");
        IteratorShelfDemo.Book last =
            new IteratorShelfDemo.Book("ISBN-3", "Book Three");

        shelf.add(first);
        shelf.add(middle);
        shelf.add(last);

        assertTrue(shelf.removeByIsbn("ISBN-1"));
        assertTrue(shelf.removeByIsbn("ISBN-3"));
        assertFalse(shelf.removeByIsbn("missing"));
        assertEquals(1, shelf.size());
        assertSame(middle, shelf.iterator().next());
    }

    @ParameterizedTest
    @MethodSource("implementations")
    void detectsStructuralChangeDuringIteration(
            Supplier<IteratorShelfDemo.BookShelf> factory) {

        IteratorShelfDemo.BookShelf shelf = factory.get();
        shelf.add(new IteratorShelfDemo.Book("ISBN-1", "Book One"));

        Iterator<IteratorShelfDemo.Book> iterator = shelf.iterator();
        shelf.add(new IteratorShelfDemo.Book("ISBN-2", "Book Two"));

        assertThrows(ConcurrentModificationException.class, iterator::next);
    }
}
~~~

The test suite above focuses on key commitments:

- An empty shelf must return an iterator with no elements; calling `next()` must throw `NoSuchElementException`.
- Traversal order must match insertion order.
- Calling `hasNext()` multiple times must not consume elements.
- Each `iterator()` call must create an independent traversal position.
- Removing the first, last, and a non-existent element must yield consistent results.
- Structural modification after iterator creation must be detected according to the fail-fast policy of both implementations.

Fail-fast tests only verify the behavior of implementations under sequential test conditions. Do not use this result to conclude that the collection safely supports concurrent access. Nor should you rely on the exact timing at which `ConcurrentModificationException` appears in multi-threaded race conditions.

## 7. Aspects to Keep Stable During Integration

When swapping storage structures in a running application, check the following aspects:

**Traversal order:** If users expect books to appear in insertion order, both implementations must preserve that order. Switching to `HashSet` or an unordered structure can alter observable behavior even though the loop still compiles.

**Duplicate element semantics:** The example allows multiple books with the same ISBN and `removeByIsbn()` removes the first matching record found. If business rules require unique ISBNs, that rule must be incorporated into the contract and tested across both implementations.

**Iterator creation time:** `LinkedBookShelf`'s iterator captures the current `head` node as its starting point. The iterator does not take a copy of the books. Structural modification after creating the iterator will be detected by the fail-fast policy on subsequent checks.

**Book content mutability:** `Book` in the example is an immutable object, so titles or ISBNs cannot change after insertion. If `Book` were mutable, it would be necessary to decide whether traversers see updated values or require a snapshot of each record.

**API extensibility:** If backward traversal, index lookup, or insertion at the current position is needed later, `Iterable` may not suffice. In that case, consider a specialized API or `ListIterator` for structures where it makes sense. Do not add methods merely because one storage structure can implement them; base the decision on API user needs.

**Concurrency:** A fail-fast iterator is not a lock. If multiple threads concurrently add, remove, and traverse, synchronization must be designed or a concurrent collection with appropriate traversal semantics must be chosen. Taking a snapshot can stabilize a single read pass but carries its own copying cost and data staleness.

## 8. Safe Process for Swapping Storage Structures

When applying the Iterator pattern during a refactoring, you can follow this sequence:

1. Document how existing code creates, adds, removes, and traverses elements.
2. Define the public contract: order, duplicate elements, empty behavior, removal, and modification during traversal.
3. Make consuming code depend on `Iterable` or the collection interface.
4. Create the new implementation and implement its iterator with a separate cursor per traversal.
5. Run the same contract test suite against both the old and new implementations.
6. Compare costs under a realistic workload before choosing the default implementation.
7. Swap the choice at instantiation or configuration sites, then verify integration flows using the API.

Do not conclude a linked list is better solely because appending to the end is `O(1)`. If the application mostly traverses or accesses by position, `ArrayList` may be a better fit. If appending to the end dominates and order must be preserved, a linked list with `tail` may be worth evaluating. Benchmarking on representative data will help validate the decision.

## 9. Practice Exercises

Extend the bookshelf example with the following requirements:

1. Add a method to find a book by ISBN without exposing `Node` or `List` externally.
2. Write a third implementation storing books in a self-managed array. When the array is full, grow capacity by a fixed factor.
3. Run the same contract test suite on all three implementations.
4. Add duplicate ISBN tests to verify that `removeByIsbn()` always removes the first matching element.
5. Write a benchmark comparing iterator creation time and full traversal time across different shelf sizes.
6. Measure addition and removal counts as well to evaluate workload, not just traversal time.
7. Try modifying the collection after creating an iterator and record each implementation's behavior.

Upon completion, answer:

- Which parts of the consuming code required no edits when changing implementations?
- Which contract enabled the two implementations to be interchangeable?
- Which costs decreased or increased when moving from an array to a linked list?
- If snapshot or concurrent traversal were required, how would the current design need to change?

## 10. Completion Criteria

The practice exercise meets requirements when:

- Both implementations implement `BookShelf` and `Iterable<Book>`.
- Consuming code uses only the public contract and does not access storage structures.
- The linked list iterator traverses in the right order, does not copy the entire collection, and has an independent cursor.
- An exhausted iterator throws `NoSuchElementException`.
- The policy for modification during traversal is documented and tested.
- The same contract test suite runs on both implementations.
- The choice of storage structure is justified by workload and costs, not solely by a single Big-O comparison.

The Iterator pattern allows changing how data is organized while keeping data consumption stable. The value of the design lies in a clear traversal contract, an iterator that manages state properly, and implementations that can be swapped without altering the behavior calling code relies on.
