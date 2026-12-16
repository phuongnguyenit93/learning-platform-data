# Leaking Internal Arrays or Nodes Breaks Collection Encapsulation

*Chapter: Common Pitfalls and Design Review Criteria*

In the **SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR** module, the Iterator pattern lets client code traverse elements sequentially without knowing whether the collection stores data in an array, a linked list, or another structure. The encapsulation goal is achieved only when the API keeps the internal representation hidden. If a class directly returns its backing array, linked nodes, or a mutable reference to an internal structure, external code can modify the data without going through the collection's rules.

Leaking internal representation increases coupling between the client and the implementation, allows data invariants to be broken, creates hard-to-reproduce bugs, and makes changing the storage structure difficult. An iterator should return elements according to its public contract, without exposing how elements are linked or arranged in memory.

The examples use `List.copyOf` (Java 10 and later) and `record` (Java 16 and later). The test snippets use JUnit 5; `import` declarations are omitted when they do not affect the illustrated content.

## 1. What Does Collection Encapsulation Mean?

A collection managing data typically has to maintain several invariants. For a singly linked list, invariants might include:

- `head` points to the first node; if the list is empty, both `head` and `tail` are `null`.
- `tail` points to the last node and `tail.next` is always `null`.
- `size` equals the number of nodes reachable from `head`.
- There are no unintended cycles in the linked chain.
- Every add, remove, or replace operation updates related fields consistently.

For an array-backed collection, invariants might be `0 <= size <= elements.length`, positions `0` through `size - 1` hold valid data, and positions beyond that are not considered elements of the collection.

Encapsulation means the collection class owns the responsibility of protecting these invariants. Clients only use published operations such as `add`, `remove`, `size`, `get`, or `iterator`. If a client can directly hold the internal array or nodes, the collection class loses control over how the data is modified.

```mermaid
flowchart LR
    Client["Client code"] -->|"Iterable / Iterator / Business API"| API["Public contract"]
    API --> Collection["Collection"]
    Collection --> Storage["Internal array or nodes"]
    Client -. "must not hold reference" .-> Storage
```

This boundary allows replacing an array with a linked list, or changing how nodes are managed, while clients continue working against the same traversal contract.

## 2. Leaking the Backing Array via a Getter

A common mistake is returning a private array directly from a getter:

```java
final class IntBuffer {
    private final int[] values;

    IntBuffer(int... initialValues) {
        this.values = initialValues.clone();
    }

    public int[] getValues() {
        return values; // bug: returns a reference to the internal array
    }
}
```

A client can mutate the collection's contents without calling any method on `IntBuffer`:

```java
IntBuffer buffer = new IntBuffer(10, 20, 30);
int[] exposed = buffer.getValues();
exposed[0] = 999;

System.out.println(buffer.getValues()[0]); // 999
```

The `IntBuffer` class no longer controls updates. If it later needs to validate non-negative values, log changes, synchronize across threads, or notify listeners, a client can bypass all those rules by mutating the returned array.

An appropriate fix is to return a copy:

```java
public int[] getValues() {
    return values.clone();
}
```

Each call to the getter gives the client a different array. Modifying the returned array does not affect the backing array:

```java
IntBuffer buffer = new IntBuffer(10, 20, 30);
int[] copy = buffer.getValues();
copy[0] = 999;

System.out.println(buffer.getValues()[0]); // 10
```

For arrays of primitive elements such as `int[]`, `clone()` copies all values. For arrays containing references such as `Task[]`, `clone()` only creates a new array while keeping the same references to the `Task` objects. Clients cannot replace slots in the internal array, but they can still mutate the state of the referenced objects if those objects are mutable.

## 3. Shallow Copy vs. Deep Copy

Protecting the array structure must be distinguished from protecting the state of its elements.

```java
final class Task {
    private String title;

    Task(String title) {
        this.title = title;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = title;
    }
}

final class TaskBoard {
    private final Task[] tasks;

    TaskBoard(Task[] tasks) {
        this.tasks = tasks.clone();
    }

    public Task[] getTasks() {
        return tasks.clone();
    }
}
```

`TaskBoard` copies the array on both input and output, yet the elements are still mutable `Task` objects:

```java
Task original = new Task("Write tests");
TaskBoard board = new TaskBoard(new Task[] { original });

Task[] returned = board.getTasks();
returned[0].rename("Changed task");  // mutates the object shared with the internal array
returned[0] = new Task("Other task"); // does not replace the element in the internal array
```

If the contract requires that clients cannot modify element state either, there are several options:

- Use immutable objects that provide no setters or state-mutating methods.
- Return DTOs or new value copies for each element.
- Expose only the necessary read methods instead of returning mutable objects.
- If the business domain allows, provide controlled update operations on the collection itself.

Example converting to a snapshot of immutable values:

```java
record TaskView(String title) {}

public List<TaskView> getTaskViews() {
    List<TaskView> result = new ArrayList<>();
    for (Task task : tasks) {
        result.add(new TaskView(task.getTitle()));
    }
    return List.copyOf(result);
}
```

`TaskView` is an immutable record under normal usage; `List.copyOf` creates an unmodifiable list. Neither the returned list structure nor the `TaskView` values allow clients to mutate the state of `TaskBoard`.

Deep copying is not always necessary. Deep copying can be costly in time and memory, and boundaries can be hard to define when the object graph contains circular references or shared objects. Choose the copying policy according to the contract: whether you need to protect the array, protect the collection structure, or also protect element state.

## 4. Leaking Internal Linked Nodes

In a linked list, making the `Node` class public or returning the first node exposes the data representation:

```java
// Problematic design: Node is a public type and next can be mutated.
public final class Node<E> {
    public E value;
    public Node<E> next;
}

public Node<E> getHead() {
    return head;
}
```

Clients can alter links, drop part of the list, or create a cycle:

```java
Node<String> first = list.getHead();
first.next = null; // drops the remaining nodes from the linked chain
```

If a client can change `next`, it can break `size`, `tail`, element ordering, and traversal operations. If a client retains a reference to a removed node, that reference stays alive and can continue observing or mutating data that the collection class considers removed.

Even if `Node` fields are `private`, returning the node object itself can still leak structure through getters, setters, or other public methods. Changing visibility modifiers alone does not solve the problem if clients can still navigate from one node to another.

## 5. Keeping Node as a Private Implementation Detail

A custom linked list should keep its node class and head/tail references private. The public API returns element values through an iterator:

```java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class LinkedSequence<E> implements Iterable<E> {
    private static final class Node<E> {
        private final E value;
        private Node<E> next;

        private Node(E value) {
            this.value = value;
        }
    }

    private Node<E> head;
    private Node<E> tail;
    private int size;

    public int size() {
        return size;
    }

    public void add(E value) {
        Node<E> node = new Node<>(value);
        if (head == null) {
            head = node;
        } else {
            tail.next = node;
        }
        tail = node;
        size++;
    }

    @Override
    public Iterator<E> iterator() {
        return new Iterator<E>() {
            private Node<E> current = head;

            @Override
            public boolean hasNext() {
                return current != null;
            }

            @Override
            public E next() {
                if (current == null) {
                    throw new NoSuchElementException();
                }
                E value = current.value;
                current = current.next;
                return value;
            }
        };
    }
}
```

Clients only see `LinkedSequence<E>` and `Iterator<E>`. They cannot reference `Node<E>`, cannot change `next`, and do not need to know how a singly linked list works.

```java
LinkedSequence<String> sequence = new LinkedSequence<>();
sequence.add("alpha");
sequence.add("beta");

for (String value : sequence) {
    System.out.println(value);
}
```

The iterator holds an internal reference to the current node but returns only `E`. This is an important boundary: navigation state belongs to the iterator, while node data remains owned by the collection.

This illustrative iterator is read-only and does not define a policy when the collection is modified during traversal or accessed by multiple threads. A real-world implementation needs to state that policy clearly, such as fail-fast, snapshot, or synchronization requirements.

The example above illustrates node encapsulation and read-only traversal. If removal through the iterator needs to be supported, implement `remove()` with clear state rules and update `head`, `tail`, and `size` inside the collection. There is no need to return a `Node` object externally to support that operation.

## 6. Iterators Should Not Return Nodes or Internal Pointers

Another mistake is writing an iterator whose element type is `Node<E>` instead of `E`:

```java
// Do not expose an iterator like this:
Iterator<Node<E>> iteratorNodes();
```

When a client receives `Node<E>`, it learns that the list has nodes and links, and may attempt to use those details. If `Node` has a `getNext()` method, clients can walk the structure themselves. If the node is mutable, clients can change data. If the collection later switches to an array, tree, or remote data source, the old API becomes an obstacle.

Publish an iterator that returns domain elements:

```java
Iterator<E> iterator();
```

If clients need position information, provide that information at the API level, such as an immutable `IndexedValue<E>` or an index-based query method. Do not force clients to infer positions from internal pointers or traverse links themselves.

Similarly, do not return `Spliterator<Node<E>>`, `Stream<Node<E>>`, or a `Node<E>[]` array if the goal is to keep the representation hidden. Other traversal APIs must maintain the same encapsulation boundary as `Iterator`.

## 7. An Unmodifiable View Is Not a Defensive Copy

Java provides `Collections.unmodifiableList(source)` to create a view that disallows modification through that view. However, the view remains backed by the source collection. If other code modifies `source`, clients reading the view can observe those changes.

```java
List<String> source = new ArrayList<>(Arrays.asList("A", "B"));
List<String> view = Collections.unmodifiableList(source);

source.add("C");
System.out.println(view); // [A, B, C]

view.add("D"); // UnsupportedOperationException
```

The view prevents modification through the `view` reference, but it does not decouple the client from the lifecycle and mutations of `source`. It is useful when you want to provide read access to a collection that is still updated by its owner.

If you need a structural snapshot at creation time, copy and wrap it or use an API that produces an unmodifiable copy:

```java
List<String> snapshot = List.copyOf(source);
source.add("D");

System.out.println(snapshot); // [A, B, C]
System.out.println(source);   // [A, B, C, D]
```

`List.copyOf` is supported since Java 10, returns an unmodifiable list, and does not reflect subsequent structural changes to the source. This is still a shallow copy: if elements are mutable objects, the snapshot and the source may reference the same objects. In addition, `List.copyOf` does not accept `null` elements.

| Way of returning data | Can the client mutate the resulting structure? | Do subsequent source structural changes appear? | Mutable element objects |
|---|---|---|---|
| Return internal collection directly | Yes | Yes, because it is the same object | Can be mutated directly |
| `Collections.unmodifiableList(source)` | Not through the view | Yes, because it is a view | Can still be mutated if element is mutable |
| `new ArrayList<>(source)` | Yes | No, the list structure is a copy | Can still be mutated if element is mutable |
| `List.copyOf(source)` | No | No, the structure is a snapshot | Still a shallow copy |
| Create DTO/immutable value per element | Depends on wrapper type | No if snapshot is independent | Returned values themselves cannot be mutated |

Choose how to return data based on the desired contract: a live read-only view, a modifiable structural copy, an unmodifiable snapshot, or a deep snapshot with immutable values.

## 8. Copying Input Is Equally Important

Encapsulation can be broken right at construction time if a constructor retains a reference to an array or collection supplied by the caller:

```java
final class NumberSet {
    private final int[] values;

    NumberSet(int[] values) {
        this.values = values; // bug: caller still holds the original array
    }
}
```

The caller can mutate the array after the constructor runs:

```java
int[] input = { 1, 2, 3 };
NumberSet numbers = new NumberSet(input);
input[0] = 100;
```

To own the input data, the constructor must copy it:

```java
NumberSet(int[] values) {
    this.values = values.clone();
}
```

For `Collection<E>`, a structural copy can be created with `new ArrayList<>(input)` or `List.copyOf(input)` depending on the contract for mutability and `null`. If elements are mutable and state isolation is required, you must have an element-copying strategy or use immutable types.

The rule applies in both directions:

- Do not retain a caller's mutable reference if the class needs full ownership of the data.
- Do not directly return a mutable reference to internal state if clients are not allowed to mutate it.
- Clearly determine whether copies are shallow or deep and document that in the API contract.

## 9. Consequences When Internal Representation Leaks

Leaking arrays or nodes is not just a matter of style. It has concrete design and operational consequences:

### 9.1. Breaking Invariants

A client can place `null` into a slot the class forbids, drop a node from the middle of a list, create a cycle, or change the size without updating the counter. Internal methods may subsequently suffer `NullPointerException`, infinite traversal, or incorrect results.

### 9.2. Increasing Coupling to the Implementation

Clients that know the data lives in an array or linked list may rely on indices, node references, or link order directly. When the implementation switches to another structure, those clients must be rewritten.

### 9.3. Bypassing Change Controls

Methods such as `add`, `remove`, or `set` may be responsible for validating input, updating `size`, emitting events, or coordinating synchronization. Mutating arrays/nodes directly bypasses those responsibilities.

### 9.4. Creating Lifecycle and Stale-Reference Bugs

A client holding a node after it has been removed from the collection can keep data alive longer than expected. If that node is reused or re-linked, the client may observe state that no longer belongs to the collection.

### 9.5. Hindering Concurrency

When multiple threads hold references to an internal array or node, the collection no longer has a single point of control to enforce locks, snapshots, or synchronization rules. Nor does an unmodifiable wrapper automatically make the underlying object thread-safe.

## 10. Designing a Traversal API While Retaining Data Ownership

A collection API should expose only the capabilities clients need. For example:

```java
public interface Sequence<E> extends Iterable<E> {
    int size();
    boolean isEmpty();
    void add(E value);
    E get(int index);
}
```

Clients can traverse sequentially via `Iterable<E>` or use the published operations. The API makes no mention of `Node`, `head`, `tail`, or a backing array.

If data export is needed, provide methods with clear semantics:

```java
public List<E> snapshot();
public E[] toArray(IntFunction<E[]> generator);
```

These methods must specify copying behavior, mutability, and how mutable elements are handled. `toArray` must return a new array and must not return the collection's backing array. `snapshot` should state clearly whether it is a structural snapshot or a deep snapshot.

If you want to provide a live read view, name and document the API so callers understand it reflects source changes. Do not call a view a snapshot, because the two concepts have different lifecycles.

## 11. Testing to Detect Reference Leaks

Encapsulation tests should focus on behavior observable from the public API. There is no need to use reflection to access private fields to verify internal details.

### 11.1. Verifying the Returned Array Is a Copy

```java
@Test
void returnedArrayCannotChangeInternalValues() {
    IntBuffer buffer = new IntBuffer(1, 2, 3);

    int[] returned = buffer.getValues();
    returned[0] = 99;

    assertArrayEquals(new int[] { 1, 2, 3 }, buffer.getValues());
}
```

This test confirms that mutating the returned array does not affect internal state.

### 11.2. Verifying the Constructor Copies Input

```java
@Test
void changingInputArrayDoesNotChangeCollection() {
    int[] input = { 4, 5, 6 };
    IntBuffer buffer = new IntBuffer(input);

    input[0] = 100;

    assertArrayEquals(new int[] { 4, 5, 6 }, buffer.getValues());
}
```

This test confirms that the collection takes ownership of a copy upon construction.

### 11.3. Verifying the Iterator Returns Elements Only

With `LinkedSequence<E>`, clients receive `Iterator<E>` and can only read values. Testing the element sequence requires no knowledge that the list uses nodes:

```java
@Test
void iteratorReturnsValuesInSequenceOrder() {
    LinkedSequence<String> sequence = new LinkedSequence<>();
    sequence.add("one");
    sequence.add("two");

    List<String> actual = new ArrayList<>();
    sequence.forEach(actual::add);

    assertEquals(Arrays.asList("one", "two"), actual);
}
```

There is no need to inspect or cast results to `Node`. The fact that the API does not expose a node type is itself part of the encapsulation boundary.

### 11.4. Verifying That Views and Snapshots Behave Differently

```java
@Test
void unmodifiableViewReflectsSourceChanges() {
    List<String> source = new ArrayList<>(Collections.singletonList("A"));
    List<String> view = Collections.unmodifiableList(source);

    source.add("B");

    assertEquals(Arrays.asList("A", "B"), view);
    assertThrows(UnsupportedOperationException.class, () -> view.add("C"));
}

@Test
void copyOfDoesNotReflectLaterStructuralChanges() {
    List<String> source = new ArrayList<>(Collections.singletonList("A"));
    List<String> snapshot = List.copyOf(source);

    source.add("B");

    assertEquals(Collections.singletonList("A"), snapshot);
}
```

These two tests clarify the difference between an unmodifiable view and a snapshot. When an API has a specific contract, test the policy the API publishes.

## 12. Design Review Checklist

When reviewing a custom collection or traversal API, check:

| Question | Risk signal | Remedy |
|---|---|---|
| Does a getter return an internal array? | Clients can mutate elements directly | Return a copy or a view with a clear contract |
| Does the constructor retain an input array/collection? | Callers mutate data after object creation | Copy the input |
| Does the API return `Node`, `head`, or `tail`? | Clients can follow links or mutate nodes | Keep nodes private; return `E` via iterator |
| Does the iterator return internal objects? | Clients can mutate structure via returned items | Return domain values or immutable DTOs |
| Is the result a view or a snapshot? | Clients misunderstand data lifecycle | Document change reflection and mutability clearly |
| Is the copy shallow or deep? | Mutable elements remain shared | Use immutable elements or copy per contract |
| Do mutations go through the collection API? | Validation and invariant updates are bypassed | Expose controlled business methods or iterator |
| Are multiple threads accessing it? | Internal references escape synchronization locks | Retain ownership; document thread-safety policy |

## 13. Choosing a Solution Based on Requirements

Not every API needs to return a deep snapshot. The choice depends on the usage goal:

- **Traversal only needed:** return `Iterable<E>` or `Iterator<E>` and keep internal structures private.
- **Live read access needed:** provide an unmodifiable view and document that the view reflects changes from the source.
- **Structural snapshot needed:** create a collection copy or use `List.copyOf` if compatible with `null` requirements and the Java version.
- **Element state isolation also needed:** use immutable types or create copies/DTOs per element.
- **Data updates needed:** provide controlled mutation methods or an iterator supporting operations per contract.
- **Future storage changes needed:** do not expose arrays, nodes, internal indices, or implementation pointers.

A good API makes valid operations easy to perform and invariant-breaking operations difficult or impossible from the client side.

## Conclusion

Returning backing arrays or internal linked nodes directly gives clients the power to mutate structures that the collection needs to protect itself. Copy input and output data when ownership must be separated, keep `Node` and pointers private, and let the iterator return elements according to the `Iterable<E>`/`Iterator<E>` contract. Clearly distinguish between unmodifiable views, structural copies, and deep snapshots so clients understand the data lifecycle. When internal representation stays hidden, the collection can change how it stores data while client code continues operating under the same contract.
