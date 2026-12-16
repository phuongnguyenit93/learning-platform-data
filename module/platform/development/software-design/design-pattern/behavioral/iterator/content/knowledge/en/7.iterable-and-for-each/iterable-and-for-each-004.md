# Distinguishing for-each on Arrays from for-each on Iterable

Java has the same **for-each** syntax to traverse arrays and objects implementing **Iterable<T>**, but the underlying mechanisms differ. For an array, the loop iterates through indices from start to finish. For an **Iterable**, the loop obtains an **Iterator<T>** and calls **hasNext()** and **next()** to traverse.

This difference matters when designing APIs. An array does not automatically implement **Iterable**, even though you can use a **for-each** loop on both. A method accepting **Iterable<T>** cannot directly accept an array **T[]**. In addition, traversal order, how data is modified during traversal, the ability to create new traversals, and behavior with null depend on the type of data source.

This lesson explains how Java handles both forms of **for-each**, compares their characteristics, and guides you in choosing the right input type when building sequential traversal APIs.

## 1. Same Syntax, Two Traversal Mechanisms

### 1.1. for-each on an Array

With arrays, Java traverses by index. Example:

~~~java
String[] names = {"An", "Binh", "Chi"};

for (String name : names) {
    System.out.println(name);
}
~~~

Semantically, the loop is equivalent to the following explicit form:

~~~java
String[] names = {"An", "Binh", "Chi"};

for (int index = 0; index < names.length; index++) {
    String name = names[index];
    System.out.println(name);
}
~~~

No **Iterator** needs to be created for an array. The current position is represented by the loop's index variable. Traversal order is from index 0 to the last index.

### 1.2. for-each on Iterable

An object can be used directly in **for-each** if its type is **Iterable** or a subtype of **Iterable**:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

for (String name : names) {
    System.out.println(name);
}
~~~

This loop uses an iterator. It can be understood as equivalent to:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Each traversal gets an iterator from **iterator()**. The iterator decides what the next element is and holds the state of the traversal.

### 1.3. Java Language Translation Rules

The Java Language Specification describes **for-each** as a shorthand syntax. When the expression on the right side of the colon has an array type, the loop is interpreted using indexed access. When that type is **Iterable**, the loop is interpreted using an iterator.

General model:

~~~java
// Array case: the array expression is held in a temporary variable.
String[] array = getNames();
for (int index = 0; index < array.length; index++) {
    String name = array[index];
    process(name);
}

// Iterable case: an iterator is created for the traversal.
Iterable<String> source = getNameSource();
for (Iterator<String> iterator = source.iterator();
     iterator.hasNext();) {
    String name = iterator.next();
    process(name);
}
~~~

This is an interpretation to understand semantics, not a requirement that the compiler generate the exact statements or variable names shown in the example. The compiler and JVM may optimize the code, but observable behavior must conform to the language rules.

The source expression is evaluated once at the start of the loop. Therefore, if a method returning an array or **Iterable** is called, that method is not called again for each element:

~~~java
for (String name : repository.loadNames()) {
    process(name);
}
~~~

The **loadNames()** method is evaluated to obtain the traversal source at the beginning of the loop. With an **Iterable** source, the iterator is retrieved from that source object once for the current traversal.

## 2. Arrays Are Not Iterable

Arrays are a special data type in Java. They have a **length** property and support indexed access, but they do not implement the **Iterable** interface.

Therefore, the following two snippets behave differently with respect to types:

~~~java
String[] array = {"An", "Binh"};

for (String value : array) {
    System.out.println(value); // Valid
}

Iterable<String> source = Arrays.asList(array);
for (String value : source) {
    System.out.println(value); // Valid
}
~~~

You cannot directly assign an array to an **Iterable<String>** variable:

~~~java
String[] array = {"An", "Binh"};
Iterable<String> source = array; // Compile error
~~~

If an API needs to accept a source traversable by an iterator, you can convert a reference array to a **List** using **Arrays.asList(array)**. This list has a fixed size and is backed by the original array: replacing an element with **set()** reflects in the array, while adding or removing elements is not supported.

~~~java
String[] array = {"An", "Binh"};
List<String> view = Arrays.asList(array);

view.set(0, "Chi");
System.out.println(array[0]); // Chi
~~~

For primitive arrays such as **int[]**, **Arrays.asList(intArray)** does not create a **List<Integer>** containing individual integers. The primitive array is treated as a single object in this varargs call. If you need an **Iterable<Integer>**, convert it explicitly or provide an API tailored for primitive types, such as **IntStream**.

## 3. Comparing Behavior of the Two for-each Forms

| Characteristic | for-each on Array | for-each on Iterable |
|---|---|---|
| Mechanism | Traverses by array index | Creates an iterator and calls **hasNext()** and **next()** |
| Position state | Loop index | State managed by the iterator |
| Order | Ascending by index | Per the iterator's contract |
| Data source | Fixed-size array | Can be a list, set, custom structure, or lazy source |
| Size changes | Array length cannot change | Depends on the collection and iterator contract |
| Removing current element | No element removal operation through the loop | Can use **Iterator.remove()** if the iterator supports it |
| Overhead | No iterator needed | Typically one iterator object per traversal |
| Repeatability | Create a new loop over the same array | Call **iterator()** again if the source supports multiple passes |

You should not infer that an **Iterable** always has a stable order, or that every **Iterable** allows repeated traversal. For example, **List** usually traverses in list element order, **HashSet** does not guarantee a stable iteration order, and a single-use data source may not support creating a second traversal.

## 4. Modifying Data While for-each Is Running

### 4.1. Arrays: Fixed Length, Elements Can Still Change

An array's length cannot grow or shrink after creation. However, the value at a position can still be reassigned:

~~~java
int[] values = {10, 20, 30};

for (int value : values) {
    if (value == 10) {
        values[2] = 99;
    }
    System.out.println(value);
}
~~~

When the loop reaches index 2, it reads the current value at that position, so the example prints 10, 20, 99. The **value** variable is a local variable receiving the element's value on each iteration. Reassigning **value** does not write back to the array:

~~~java
int[] values = {1, 2, 3};

for (int value : values) {
    value = 0; // Only changes the local variable
}

System.out.println(Arrays.toString(values)); // [1, 2, 3]
~~~

To modify array elements, use an index or assign into the array through an appropriate reference.

### 4.2. Iterable: Modification Behavior Depends on the Iterator

With **Iterable**, the **for-each** loop uses the source's iterator. Modifying the collection during traversal depends on that collection's contract.

For example, with **ArrayList**, structural modification directly outside the iterator during traversal usually causes the fail-fast iterator to throw **ConcurrentModificationException**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name); // May cause ConcurrentModificationException
    }
}
~~~

If you need to remove elements while traversing, use an explicit iterator and **remove()** when supported:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Binh")) {
        iterator.remove();
    }
}
~~~

Fail-fast is a best-effort error detection mechanism, not a synchronization guarantee. Do not rely on **ConcurrentModificationException** to protect data or to determine that all invalid modifications have been caught.

Some collections have different contracts. The iterator of **CopyOnWriteArrayList** traverses a snapshot taken when the iterator was created; subsequent changes do not appear in that snapshot traversal. Therefore, read the contract of the specific source type rather than assuming **ArrayList** behavior applies to every **Iterable**.

## 5. Traversal Order and Repeatability

### 5.1. Order of Arrays

Arrays are always traversed in ascending index order. With a two-dimensional array, the outer loop traverses the sub-arrays by index, and the inner loop traverses the elements of each sub-array:

~~~java
int[][] matrix = {
    {1, 2},
    {3, 4}
};

for (int[] row : matrix) {
    for (int value : row) {
        System.out.println(value);
    }
}
~~~

A two-dimensional array in Java is actually an array holding references to sub-arrays. Rows may have different lengths or even be null, so if the data is uncontrolled, check each row before traversing.

### 5.2. Order of Iterable

The order of an **Iterable** comes from the iterator it provides:

- **ArrayList** traverses in index order.
- **LinkedHashSet** traverses in preserved insertion order.
- **TreeSet** traverses in comparator order or natural order.
- **HashSet** does not guarantee a stable traversal order.

If business logic depends on order, choose a collection type with an appropriate ordering contract or sort the data before traversing. Do not rely on an accidental order observed in one run.

### 5.3. Traversing the Same Source Again

With an array, each new **for-each** loop starts at index 0. With an **Iterable**, each new loop calls **iterator()** to get a new iterator. However, **Iterable** only defines the ability to provide an iterator; it does not automatically guarantee that every call returns a new, independent traversal or one with the same data.

A regular collection such as **ArrayList** supports multiple traversals. A wrapper around a database cursor or event stream might only support a single pass. If an API requires re-traversal, the source's documentation must state that clearly and the implementation must properly manage creating new state.

Example of a custom source that can provide independent iterators:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class NameSource implements Iterable<String> {
    private final String[] names;

    NameSource(String... names) {
        this.names = names.clone();
    }

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < names.length;
            }

            @Override
            public String next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return names[cursor++];
            }
        };
    }
}
~~~

Each call to **iterator()** creates an anonymous object with its own **cursor** variable. The **names** array is shared data and is cloned in the constructor to protect against the caller modifying the input array after creating the source. If elements are mutable objects, cloning the array only copies references, not deep copies of the objects.

## 6. Element Types, Boxing, and Null

### 6.1. Primitive Arrays and Wrapper Iterables

Primitive arrays can be used directly:

~~~java
int[] scores = {8, 9, 10};
for (int score : scores) {
    System.out.println(score);
}
~~~

The Java Collections Framework uses generics, so regular collections hold **Integer**, not **int** directly:

~~~java
List<Integer> scores = Arrays.asList(8, 9, 10);
for (int score : scores) {
    System.out.println(score);
}
~~~

In the second example, each **Integer** element is unboxed to **int** when assigned to the loop variable. Boxing and unboxing can incur overhead or throw an exception if an element is null. For large numeric loops, **int[]** or primitive-specialized APIs like **IntStream** may be more appropriate, though choose based on API needs and benchmark when optimizing.

### 6.2. Null Elements vs. Null Source

Distinguish between null elements and a null source reference:

- A reference array can contain null elements. The loop still visits that position and assigns null to the loop variable if the variable type is compatible.
- An **Iterable** can provide null elements if the implementation permits.
- If the array expression itself is null, the loop throws **NullPointerException** when reading the array length.
- If the **Iterable** expression itself is null, the **iterator()** call throws **NullPointerException**.
- If an **Integer** element is null while the loop variable has type **int**, unboxing throws **NullPointerException**.

Example:

~~~java
Integer[] values = {1, null, 3};

for (Integer value : values) {
    System.out.println(value); // Valid, can print null
}

for (int value : values) {
    System.out.println(value); // Throws NullPointerException at the null element
}
~~~

## 7. Performance and Choosing Input Types for APIs

With arrays, the **for-each** loop is interpreted as indexed access, requiring no iterator creation. With **Iterable**, it calls **iterator()** and uses the iterator's operations. Many implementations allocate a small iterator object per traversal; the JVM may optimize some allocations depending on the situation, but you should not treat that optimization as an API guarantee.

Typically, both traversal forms have O(n) cost for n elements if retrieving the next element is O(1). However, with a custom iterator, **next()** might perform I/O, lazy computation, or data queries, so total cost also depends on the source.

| API Need | Input Type to Consider |
|---|---|
| Accepts only array data and requires indexed access | **T[]** or a specific array type |
| Only needs sequential reading, no collection modification | **Iterable<T>** |
| Needs to control an already-started traversal | **Iterator<T>** |
| Needs indexed access, replacement, or insertion in a list | **List<T>** or **ListIterator<T>** depending on operations |
| Needs to process large primitive numeric data | Primitive array or primitive-specialized API like **IntStream** |

If an API only needs sequential reading, accepting **Iterable<T>** is usually more flexible than accepting **List<T>**, because callers can pass many different kinds of sources without exposing storage structures. If the API needs random access or indexed modification, **Iterable<T>** is insufficient; declare a stronger contract matching the requirement.

An **Iterator<T>** does not itself implement **Iterable<T>**. Therefore, you cannot write **for-each** directly over an iterator. If an API has an iterator and needs a source for **for-each**, design an **Iterable** wrapper with clear rules on whether each **iterator()** call returns a new iterator or returns the same single-pass iterator.

## 8. Testing the Differences Between the Two for-each Forms

Tests should verify data and public behavior, avoiding dependence on compiler bytecode details.

### 8.1. Two Sources Produce the Same Result When Order Matches

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.ArrayList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ForEachArrayAndIterableTest {
    @Test
    void arrayAndIterableCanProduceSameValues() {
        String[] array = {"An", "Binh", "Chi"};
        Iterable<String> source = Arrays.asList("An", "Binh", "Chi");

        List<String> fromArray = new ArrayList<>();
        List<String> fromIterable = new ArrayList<>();

        for (String value : array) {
            fromArray.add(value);
        }
        for (String value : source) {
            fromIterable.add(value);
        }

        assertEquals(fromArray, fromIterable);
    }
}
~~~

### 8.2. Assigning the Loop Variable Does Not Modify Array Elements

~~~java
@Test
void assigningLoopVariableDoesNotWriteBackToArray() {
    int[] values = {1, 2, 3};

    for (int value : values) {
        value = 0;
    }

    assertArrayEquals(new int[] {1, 2, 3}, values);
}
~~~

### 8.3. Modifying Unvisited Elements Can Be Observed

~~~java
@Test
void arrayLoopReadsCurrentValueAtEachIndex() {
    int[] values = {10, 20, 30};
    List<Integer> visited = new ArrayList<>();

    for (int value : values) {
        if (value == 10) {
            values[2] = 99;
        }
        visited.add(value);
    }

    assertEquals(Arrays.asList(10, 20, 99), visited);
}
~~~

Methods 8.2 and 8.3 are placed in the same **ForEachArrayAndIterableTest** class from section 8.1.

### 8.4. Testing Null Elements and Unboxing

Place this method in the **ForEachArrayAndIterableTest** class as well; the imports in section 8.1 are sufficient.

~~~java
@Test
void wrapperVariableCanReceiveNullButPrimitiveCannot() {
    Integer[] values = {1, null, 3};
    List<Integer> observed = new ArrayList<>();

    for (Integer value : values) {
        observed.add(value);
    }

    assertEquals(Arrays.asList(1, null, 3), observed);
    assertThrows(NullPointerException.class, () -> {
        for (int value : values) {
            // Unboxing null element causes an error.
        }
    });
}
~~~

## 9. Takeaways When Using for-each

- The **for-each** syntax on arrays uses indices; on **Iterable**, it uses an iterator.
- Arrays do not implement **Iterable**, even though arrays can be traversed with the same syntax.
- Array order follows indices; **Iterable** order is determined by the iterator and data source contract.
- Reassigning the loop variable does not replace elements in the array or collection.
- How modifying the source during traversal behaves depends on the specific array, collection, and iterator.
- Each **for-each** pass on an **Iterable** calls **iterator()**; repeatability depends on the source.
- If an API only needs sequential reading, **Iterable<T>** is a flexible contract; if indices or modifications are needed, choose a more specific type.

Properly distinguishing the two mechanisms helps you choose suitable APIs and avoid wrong assumptions about traversal state. **for-each** makes sequential reading syntax consistent, while arrays and **Iterable** retain their own contracts regarding data, ordering, modification, and the lifecycle of each traversal.