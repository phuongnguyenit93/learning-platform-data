# Iterator and Visitor When Separating Processing Operations from Element Structures

In the **Related Patterns and Other Iteration APIs** chapter of module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, we explore how to combine the Iterator and Visitor patterns to separate two concerns: **in what order to walk through elements** and **what operation to perform on each element**. Iterator supplies the next element according to a traversal rule; Visitor represents a changeable processing operation without placing all processing logic inside the element classes.

These two patterns solve related but distinct problems. Iterator focuses on traversal progress and cursor state. Visitor focuses on dispatching an operation to the right element type. When combined, clients can vary the traversal order or strategy while reusing the same visitor; conversely, new operations can be added without rewriting the iterator.

## 1. Two distinct design questions

Imagine a document composed of multiple element types such as paragraphs, images, and tables. An application might need to:

- Traverse elements in the order they appear in the document.
- Generate plain text from the elements.
- Count the number of images.
- Check links or accessibility attributes.
- Export the document to another format.

If all operations are bundled into one large loop, the client must inspect element types and contain numerous processing branches. If each element controls the entire traversal process, traversal order and business logic become mixed together.

Iterator and Visitor divide responsibilities:

| Concern | Iterator | Visitor |
|---|---|---|
| Primary question | What is the next element? | What operation should be performed on this element? |
| Typical state | Cursor, stack, queue, index, or current position | Accumulated results, operation configuration, or processing context |
| Typical contract | `hasNext()`, `next()` | `visit(ElementType)` and `accept(visitor)` |
| Independently variable aspect | Traversal order and strategy | Processing operation applied to each element type |

Iterator does not need to know whether the application is rendering, collecting statistics, or validating data. Visitor does not necessarily need to know whether elements come from a list, a tree, or a composite iterator.

## 2. Iterator separates element retrieval from storage structure

In Java, `Iterator<E>` provides a sequential traversal interface:

```java
public interface Iterator<E> {
    boolean hasNext();
    E next();
    // remove() is an optional operation.
}
```

Clients use the iterator without needing to know whether data is stored in an `ArrayList`, a `LinkedList`, a tree, or a custom structure. With `Iterable<E>`, a data source can provide an iterator via `iterator()`.

```java
Iterator<DocumentElement> iterator = document.iterator();
while (iterator.hasNext()) {
    DocumentElement element = iterator.next();
    // Process the current element.
}
```

Iterator is responsible for deciding which element is returned next. It can perform linear traversal, DFS, BFS, or a domain-specific order. When the client depends only on the `Iterator` contract, internal storage can change without altering the loop.

## 3. Visitor separates operations from element classes

Visitor typically consists of two parts:

- Element classes provide `accept(visitor)` to delegate processing to the matching visitor method.
- Visitor declares a `visit(...)` method for each element type it supports.

For example, a document with two element types:

```java
interface DocumentElement {
    void accept(DocumentVisitor visitor);
}

interface DocumentVisitor {
    void visit(Paragraph paragraph);
    void visit(ImageElement image);
}

final class Paragraph implements DocumentElement {
    private final String text;

    Paragraph(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    @Override
    public void accept(DocumentVisitor visitor) {
        visitor.visit(this);
    }
}

final class ImageElement implements DocumentElement {
    private final String source;
    private final String alternativeText;

    ImageElement(String source, String alternativeText) {
        this.source = source;
        this.alternativeText = alternativeText;
    }

    String source() {
        return source;
    }

    String alternativeText() {
        return alternativeText;
    }

    @Override
    public void accept(DocumentVisitor visitor) {
        visitor.visit(this);
    }
}
```

Calling `element.accept(visitor)` triggers dispatch to the `visit` method corresponding to the runtime element type. This mechanism is commonly called double dispatch: the client calls `accept` on the element, and then the element calls the visitor method for its concrete type.

A visitor can hold rendering, validation, statistics, or conversion logic. The `Paragraph` and `ImageElement` classes do not need to hold all those operations.

## 4. Combining Iterator and Visitor

A data source can implement `Iterable<DocumentElement>` to provide element ordering. The client uses an iterator to obtain each element and then calls `accept(visitor)` to run the corresponding operation.

```java
import java.util.Iterator;
import java.util.List;

final class Document implements Iterable<DocumentElement> {
    private final List<DocumentElement> elements;

    Document(List<DocumentElement> elements) {
        this.elements = List.copyOf(elements);
    }

    @Override
    public Iterator<DocumentElement> iterator() {
        return elements.iterator();
    }
}
```

A text-rendering visitor can be implemented as follows:

```java
final class PlainTextVisitor implements DocumentVisitor {
    private final StringBuilder output = new StringBuilder();

    @Override
    public void visit(Paragraph paragraph) {
        output.append(paragraph.text()).append(System.lineSeparator());
    }

    @Override
    public void visit(ImageElement image) {
        output.append("[Image: ")
            .append(image.alternativeText())
            .append("]")
            .append(System.lineSeparator());
    }

    String result() {
        return output.toString();
    }
}
```

The client combines the two patterns:

```java
Document document = new Document(List.of(
    new Paragraph("Iterator controls the traversal order."),
    new ImageElement("diagram.png", "Architecture diagram"),
    new Paragraph("Visitor performs an operation on each element type.")
));

PlainTextVisitor visitor = new PlainTextVisitor();
Iterator<DocumentElement> iterator = document.iterator();

while (iterator.hasNext()) {
    iterator.next().accept(visitor);
}

System.out.println(visitor.result());
```

Iterator supplies elements in document order. Visitor decides how to process `Paragraph` and `ImageElement`. If you change how the document is stored while still providing the same order via `Iterator`, the visitor can be reused. If you add a new operation, you can create another visitor without rewriting the traversal loop.

## 5. Changing processing without changing the iterator

Suppose the application needs to count elements and images. We can create a second visitor:

```java
final class StatisticsVisitor implements DocumentVisitor {
    private int paragraphCount;
    private int imageCount;

    @Override
    public void visit(Paragraph paragraph) {
        paragraphCount++;
    }

    @Override
    public void visit(ImageElement image) {
        imageCount++;
    }

    int paragraphCount() {
        return paragraphCount;
    }

    int imageCount() {
        return imageCount;
    }
}
```

The traversal loop does not need to know whether the visitor is rendering or gathering statistics:

```java
StatisticsVisitor statistics = new StatisticsVisitor();

for (DocumentElement element : document) {
    element.accept(statistics);
}

System.out.println("Paragraphs: " + statistics.paragraphCount());
System.out.println("Images: " + statistics.imageCount());
```

This is a key benefit of separating the two patterns: the loop stays the same, while the visitor can change to meet business needs. The `for-each` loop here uses the document's `Iterable`; conceptually, it is equivalent to obtaining the iterator and calling `hasNext()` and `next()`.

## 6. Changing the traversal strategy without changing the Visitor

Conversely, you can swap the iterator source while keeping the visitor unchanged. For example, a hierarchical document structure might provide a preorder iterator, while another structure provides a BFS iterator. As long as both return `DocumentElement`, the visitor can still receive each element via `accept()`.

```java
Iterator<DocumentElement> preorder = tree.preorderIterator();
while (preorder.hasNext()) {
    preorder.next().accept(visitor);
}

Iterator<DocumentElement> levelOrder = tree.levelOrderIterator();
while (levelOrder.hasNext()) {
    levelOrder.next().accept(visitor);
}
```

Two traversals can produce different results if the visitor accumulates state in order, such as concatenating text or numbering elements. For visitors that only sum or count elements, order usually does not affect the outcome. Therefore, the iterator's ordering contract still matters even when processing logic is moved into Visitor.

If you want a visitor to be reused across multiple traversals, define how its state is reinitialized. A stateful accumulator visitor like `PlainTextVisitor` should typically be instantiated fresh for each pass, or provide an explicit reset method.

## 7. Does Visitor traverse the structure itself?

Visitor and Iterator can be combined in different ways. Two responsibilities should be distinguished:

1. **Client/iterator-driven traversal:** the iterator yields each element; the client calls `accept(visitor)` on each element. This keeps the traversal strategy independent of the operation.
2. **Recursive traversal inside `accept()` or the visitor:** a node can call the visitor on itself and then invoke `accept()` on its child nodes. This is convenient for small trees, but traversal logic becomes coupled to the element structure or visitor.

An example of a self-recursing visitor might look like this:

```java
import java.util.List;

interface FileSystemNode {
    void accept(TreeVisitor visitor);
}

interface TreeVisitor {
    void visit(Directory directory);
    void visit(FileNode file);
}

final class Directory implements FileSystemNode {
    private final String name;
    private final List<FileSystemNode> children;

    Directory(String name, List<FileSystemNode> children) {
        this.name = name;
        this.children = List.copyOf(children);
    }

    String name() {
        return name;
    }

    List<FileSystemNode> children() {
        return children;
    }

    @Override
    public void accept(TreeVisitor visitor) {
        visitor.visit(this);
    }
}

final class FileNode implements FileSystemNode {
    private final String name;

    FileNode(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    @Override
    public void accept(TreeVisitor visitor) {
        visitor.visit(this);
    }
}

final class TreePrintingVisitor implements TreeVisitor {
    @Override
    public void visit(Directory directory) {
        System.out.println(directory.name());
        for (FileSystemNode child : directory.children()) {
            child.accept(this);
        }
    }

    @Override
    public void visit(FileNode file) {
        System.out.println(file.name());
    }
}
```

In this design, the visitor decides in what order and how to recurse into children. If BFS is later needed instead of DFS, you may have to modify the visitor or the `accept()` structure. When you want to change the traversal strategy independently, let an iterator or a traversal controller manage the frontier and send each element to the visitor.

There is no mandatory rule that a Visitor cannot recurse. What matters is choosing clearly where traversal ownership lives so two places do not traverse simultaneously, causing duplicate processing or skipped elements.

## 8. Benefits and trade-offs of combining the two patterns

| Aspect | Benefit | Trade-off |
|---|---|---|
| Separation of concerns | Iterator manages order; Visitor manages operations | Adds coordinating interfaces and classes. |
| Adding operations | New visitors can be added without modifying iterators | Every visitor must handle all element types declared in the contract. |
| Changing storage structure | Keeping the same iterator and element interfaces allows visitor reuse | Must ensure the iterator returns compatible element types. |
| Changing traversal strategy | DFS/BFS or ordering can change without changing visitor logic | Results may differ if the visitor depends on order. |
| Testing | Iterator and visitor can be tested independently | Additional integration tests are needed to confirm ordering and operations work together properly. |

Classic Visitor is generally favorable when the set of element types is relatively stable while the application needs many new operations. When adding a new element type, the visitor interface and every visitor implementing it usually must be updated. If element types change frequently, maintaining visitors can become costly.

## 9. When is Iterator alone enough, and when is Visitor needed?

| Need | Suitable choice | Reason |
|---|---|---|
| Only need to read elements in order | Iterator | No need to model multiple per-type operations. |
| Only need one simple operation per element | Iterator with a lambda or `forEach` | Fewer classes and less structure than classic Visitor. |
| Multiple element types and multiple business operations | Iterator + Visitor | Separates traversal from per-element-type operations. |
| Stable set of element types, frequent new operations | Visitor | Easy to add new operations without placing them in each element class. |
| Set of element types changes frequently | Consider standard polymorphism, another pattern, or a flexible visitor | Classic Visitor forces every visitor to know about new element types. |
| Need to switch DFS to BFS while keeping operations | Iterator + Visitor | Swap iterator/traversal and keep the visitor if order does not change the operation's meaning. |

Java also provides `Consumer<T>` and APIs like `Iterable.forEach(Consumer)` or `Stream.forEach(...)`. If an operation only needs a common value without type-specific dispatch, a lambda is usually simpler than Visitor. Visitor is valuable when each element type needs distinct behavior and type-based dispatch is an explicit part of the model.

## 10. Testing Iterator and Visitor independently

Separating the two patterns allows focused tests:

- Iterator tests: verify order, element count, exhaustion behavior, and structural modification policy.
- Visitor tests: verify each element type invokes the right `visit(...)` method and produces expected output.
- Integration tests: verify the iterator supplies elements in the right order and the visitor processes each element once.

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IteratorVisitorTest {
    @Test
    void visitorProcessesEachElementInIteratorOrder() {
        Document document = new Document(List.of(
            new Paragraph("Introduction"),
            new ImageElement("chart.png", "Chart"),
            new Paragraph("Conclusion")
        ));

        PlainTextVisitor visitor = new PlainTextVisitor();
        Iterator<DocumentElement> iterator = document.iterator();

        while (iterator.hasNext()) {
            iterator.next().accept(visitor);
        }

        assertEquals(
            "Introduction" + System.lineSeparator()
                + "[Image: Chart]" + System.lineSeparator()
                + "Conclusion" + System.lineSeparator(),
            visitor.result()
        );
    }

    @Test
    void statisticsVisitorCountsDifferentElementTypes() {
        Document document = new Document(List.of(
            new Paragraph("A"),
            new ImageElement("a.png", "A"),
            new Paragraph("B")
        ));

        StatisticsVisitor visitor = new StatisticsVisitor();
        for (DocumentElement element : document) {
            element.accept(visitor);
        }

        assertEquals(2, visitor.paragraphCount());
        assertEquals(1, visitor.imageCount());
    }
}
```

The first test verifies that iterator and visitor coordinate in document order. The second test verifies that the visitor dispatches correctly by element type. You can also test preorder and BFS iterators over the same structure and verify that the visitor receives elements in two different orders.

## 11. Common design mistakes

- Letting the visitor traverse the tree while the client also traverses with an iterator, causing some nodes to be processed twice.
- Placing business logic inside the iterator, coupling the iterator to a specific use case.
- Reusing a stateful visitor across multiple traversals without resetting accumulated state.
- Assuming iterator order does not matter while the visitor concatenates strings, numbers items, or generates order-dependent reports.
- Adding a new element type and forgetting to update visitors or related tests.
- Using classic Visitor where only a simple lambda is needed, increasing class count without adding value.

## 12. Checklist when combining Iterator and Visitor

- Clearly establish that the iterator owns element selection and traversal order.
- Clearly establish that the visitor owns handling each element type.
- Document iterator order if order can affect visitor results.
- Choose a single owner for walking the structure to avoid duplicate traversal.
- Define the lifecycle and state of visitors across multiple traversals.
- Assess the impact of adding a new element type to the visitor interface.
- Use a lambda or `Consumer<T>` if only one general operation is needed without type-based dispatch.
- Test the iterator, the visitor, and the integration flow separately.

## Key takeaways

Iterator returns elements according to a defined strategy and order; Visitor receives each element to execute an operation matching its concrete type. Combining both patterns makes it possible to change how traversal works while preserving processing operations, or to add new operations without rewriting the iterator. Decide clearly who owns traversal, document ordering when it affects output, and weigh the cost of updating visitors when element types change.
