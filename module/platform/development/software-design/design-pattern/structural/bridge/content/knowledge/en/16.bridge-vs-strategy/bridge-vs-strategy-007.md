# Combining Strategy Inside an Abstraction or Implementation to Swap an Internal Algorithm

Bridge and Strategy can appear together in a design because they solve two different problems. Bridge separates high-level behavior from implementation mechanisms so two dimensions of variation can evolve independently. Strategy encapsulates a family of interchangeable algorithms for the same task. Either an Abstraction or a Concrete Implementor in Bridge can hold a Strategy internally to vary an algorithm without changing the Bridge contract.

This lesson uses a report export system. The Abstraction represents the report type; the Implementor represents the destination that receives and stores the output. We place one Strategy on the Abstraction side to decide which content is included in the report, and another Strategy inside a Concrete Implementor to decide how data is compressed when stored. The two Strategies vary each side's internal algorithm without replacing the Bridge relationship.

## 1. Distinguishing the two goals before combining

Bridge focuses on two independent dimensions of change:

- **Abstraction:** report type and high-level behavior, such as sales reports or incident reports.
- **Implementor:** how report output is delivered to a store or sink, such as a console or an in-memory store.

Strategy focuses on a single task with multiple algorithms equivalent in purpose:

- Content selection policy: show all entries or only public entries.
- Data compression method: no compression or GZIP compression.

| Pattern | Design question | Role in example |
|---|---|---|
| Bridge | How to decouple report type from output destination? | `ReportExporter` holds `ReportDestination`. |
| Strategy on the Abstraction side | What algorithms exist for selecting report content? | `VisibilityPolicy` filters entries before export. |
| Strategy on the Implementor side | What algorithms exist for encoding stored data? | `CompressionStrategy` compresses content inside `MemoryReportDestination`. |

Do not treat `VisibilityPolicy` or `CompressionStrategy` as Bridge Implementors. They are not the contract bridging the two primary dimensions. They are specialized collaborators for swapping algorithms within a specific responsibility.

## 2. Placing a Strategy inside the Abstraction

An algorithm belongs to the Abstraction side when it affects the high-level policy or behavior requested by the client. In the report system, choosing which entries are allowed to be exported is a content policy. It does not depend on whether the output will be sent to the console or a repository.

We can define:

```java
interface VisibilityPolicy {
    List<Entry> select(List<Entry> entries);
}
```

Concrete Strategies can be:

- `AllEntriesPolicy`: retains all entries.
- `PublicOnlyPolicy`: filters out entries marked as confidential.

`ReportExporter` holds a `VisibilityPolicy` and applies it before delegating the output to `ReportDestination`. When replacing `AllEntriesPolicy` with `PublicOnlyPolicy`, the content selection rule changes while the report type and destination implementor stay the same.

```mermaid
flowchart TD
    CLIENT[Client] --> ABS[ReportExporter<br/>Abstraction]
    ABS --> POLICY[VisibilityPolicy<br/>Internal Strategy]
    POLICY --> DATA[Selected entries list]
    DATA --> IMPL[ReportDestination<br/>Implementor]
    IMPL --> DEST1[ConsoleDestination]
    IMPL --> DEST2[MemoryReportDestination]
```

A Strategy on the Abstraction side should describe a high-level algorithm meaningful in the business context. For example, sensitive-data masking policies or report period selection typically belong on this side. Byte compression rules, file writing, or connection management belong to the implementation mechanism and generally should not appear in the Abstraction's API.

## 3. Placing a Strategy inside a Concrete Implementor

An algorithm belongs to the implementation side when it determines how a Concrete Implementor performs its technical duty. `MemoryReportDestination` is responsible for storing content. It can store content verbatim or compress it before writing to memory.

We define:

```java
interface CompressionStrategy {
    byte[] compress(byte[] input);
}
```

`NoCompression` returns a copy of the original data; `GzipCompression` compresses bytes using GZIP. `MemoryReportDestination` holds a `CompressionStrategy` and applies it before storing. The Abstraction still only calls `ReportDestination.write(...)`; it does not need to know whether the data is compressed.

```mermaid
flowchart TD
    ABS[ReportExporter<br/>Abstraction] --> IMPL[MemoryReportDestination<br/>Concrete Implementor]
    IMPL --> COMP[CompressionStrategy<br/>Internal Strategy]
    COMP --> RAW[NoCompression]
    COMP --> GZIP[GzipCompression]
    IMPL --> STORE[(Byte storage)]
```

When switching from `NoCompression` to `GzipCompression`, the storage mechanism changes inside the implementor. The `ReportDestination` contract and `ReportExporter` API do not need to change.

## 4. Overall combined structure

In the example, Bridge has one primary link: `ReportExporter` holds `ReportDestination`. Two Strategies sit inside the two different sides:

```mermaid
classDiagram
    class ReportExporter {
        <<Abstraction>>
        -ReportDestination destination
        -VisibilityPolicy visibilityPolicy
        +export(data)
        +changeVisibilityPolicy(policy)
    }
    class SalesReportExporter {
        <<Refined Abstraction>>
    }
    class IncidentReportExporter {
        <<Refined Abstraction>>
    }
    class ReportDestination {
        <<Implementor>>
        +write(key, content)
    }
    class ConsoleDestination {
        <<Concrete Implementor>>
    }
    class MemoryReportDestination {
        <<Concrete Implementor>>
        -CompressionStrategy compressionStrategy
        +changeCompressionStrategy(strategy)
    }
    class VisibilityPolicy {
        <<Strategy>>
        +select(entries)
    }
    class CompressionStrategy {
        <<Strategy>>
        +compress(bytes)
    }
    ReportExporter <|-- SalesReportExporter
    ReportExporter <|-- IncidentReportExporter
    ReportDestination <|.. ConsoleDestination
    ReportDestination <|.. MemoryReportDestination
    ReportExporter o--> ReportDestination : Bridge composition
    ReportExporter o--> VisibilityPolicy : internal algorithm
    MemoryReportDestination o--> CompressionStrategy : internal algorithm
```

The diagram helps distinguish three relationships:

1. Inheritance from `ReportExporter` to refined abstractions represents the Abstraction variation dimension.
2. Composition from `ReportExporter` to `ReportDestination` is the Bridge connection point.
3. Composition to the Strategies only swaps internal algorithms of a specific responsibility.

## 5. Complete Java example

The example below uses Java 17. The program combines Bridge with two Strategies: `VisibilityPolicy` in the Abstraction and `CompressionStrategy` in the Concrete Implementor. The Strategies can be swapped at runtime via their respective configuration methods. The example runs single-threaded to focus on design relationships.

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.zip.GZIPOutputStream;

public class BridgeWithStrategyDemo {
    record Entry(String text, boolean confidential) {
        Entry {
            Objects.requireNonNull(text, "text");
        }
    }

    record ReportData(String id, String title, List<Entry> entries) {
        ReportData {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(title, "title");
            entries = List.copyOf(entries);
        }
    }

    // Strategy on the Abstraction side: choose which entries are exported.
    interface VisibilityPolicy {
        List<Entry> select(List<Entry> entries);
    }

    static final class AllEntriesPolicy implements VisibilityPolicy {
        @Override
        public List<Entry> select(List<Entry> entries) {
            return List.copyOf(entries);
        }
    }

    static final class PublicOnlyPolicy implements VisibilityPolicy {
        @Override
        public List<Entry> select(List<Entry> entries) {
            return entries.stream()
                .filter(entry -> !entry.confidential())
                .toList();
        }
    }

    // Strategy inside Concrete Implementor: how bytes are compressed.
    interface CompressionStrategy {
        byte[] compress(byte[] input);
    }

    static final class NoCompression implements CompressionStrategy {
        @Override
        public byte[] compress(byte[] input) {
            return input.clone();
        }
    }

    static final class GzipCompression implements CompressionStrategy {
        @Override
        public byte[] compress(byte[] input) {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
                gzip.write(input);
            } catch (IOException exception) {
                throw new UncheckedIOException("Unable to compress report content", exception);
            }
            return output.toByteArray();
        }
    }

    // Bridge Implementor: destination receiving report content.
    interface ReportDestination {
        void write(String key, String content);
    }

    static final class ConsoleDestination implements ReportDestination {
        @Override
        public void write(String key, String content) {
            System.out.println("--- " + key + " ---");
            System.out.println(content);
        }
    }

    // Concrete Implementor with its own Strategy for the storage mechanism.
    static final class MemoryReportDestination implements ReportDestination {
        private final Map<String, byte[]> storage = new LinkedHashMap<>();
        private volatile CompressionStrategy compressionStrategy;

        MemoryReportDestination(CompressionStrategy compressionStrategy) {
            this.compressionStrategy = Objects.requireNonNull(
                compressionStrategy, "compressionStrategy"
            );
        }

        @Override
        public void write(String key, String content) {
            CompressionStrategy selected = compressionStrategy;
            byte[] input = content.getBytes(StandardCharsets.UTF_8);
            storage.put(key, selected.compress(input));
        }

        public void changeCompressionStrategy(CompressionStrategy strategy) {
            compressionStrategy = Objects.requireNonNull(strategy, "strategy");
        }

        public int storedSize(String key) {
            byte[] bytes = storage.get(key);
            if (bytes == null) {
                throw new IllegalArgumentException("Report not found: " + key);
            }
            return bytes.length;
        }
    }

    // Abstraction: coordinates content policy with the Implementor.
    abstract static class ReportExporter {
        private final ReportDestination destination;
        private volatile VisibilityPolicy visibilityPolicy;

        protected ReportExporter(
            ReportDestination destination,
            VisibilityPolicy visibilityPolicy
        ) {
            this.destination = Objects.requireNonNull(destination, "destination");
            this.visibilityPolicy = Objects.requireNonNull(
                visibilityPolicy, "visibilityPolicy"
            );
        }

        public final void export(ReportData data) {
            VisibilityPolicy selectedPolicy = visibilityPolicy;
            List<Entry> selectedEntries = selectedPolicy.select(data.entries());

            StringBuilder document = new StringBuilder()
                .append(reportType())
                .append(" report: ")
                .append(data.title())
                .append('\n');

            for (Entry entry : selectedEntries) {
                document.append("- ").append(entry.text()).append('\n');
            }

            destination.write(reportType().toLowerCase() + "-" + data.id(),
                document.toString());
        }

        public final void changeVisibilityPolicy(VisibilityPolicy policy) {
            visibilityPolicy = Objects.requireNonNull(policy, "policy");
        }

        protected abstract String reportType();
    }

    // Refined Abstraction.
    static final class SalesReportExporter extends ReportExporter {
        SalesReportExporter(
            ReportDestination destination,
            VisibilityPolicy visibilityPolicy
        ) {
            super(destination, visibilityPolicy);
        }

        @Override
        protected String reportType() {
            return "SALES";
        }
    }

    // Another Refined Abstraction, reusing implementors and Strategies.
    static final class IncidentReportExporter extends ReportExporter {
        IncidentReportExporter(
            ReportDestination destination,
            VisibilityPolicy visibilityPolicy
        ) {
            super(destination, visibilityPolicy);
        }

        @Override
        protected String reportType() {
            return "INCIDENT";
        }
    }

    public static void main(String[] args) {
        ReportData data = new ReportData(
            "2026-12",
            "Monthly summary",
            List.of(
                new Entry("Revenue reached 250 million VND", false),
                new Entry("Customer identity information", true)
            )
        );

        MemoryReportDestination archive =
            new MemoryReportDestination(new NoCompression());
        ReportExporter sales = new SalesReportExporter(
            archive, new AllEntriesPolicy()
        );

        // Same Bridge composition, content selection algorithm is AllEntries.
        sales.export(data);
        int plainSize = archive.storedSize("sales-2026-12");

        // Swap Strategy inside Concrete Implementor.
        archive.changeCompressionStrategy(new GzipCompression());
        sales.export(data);
        int compressedSize = archive.storedSize("sales-2026-12");

        // Swap Strategy inside Abstraction.
        sales.changeVisibilityPolicy(new PublicOnlyPolicy());
        sales.export(data);

        System.out.println("Plain bytes: " + plainSize);
        System.out.println("GZIP bytes: " + compressedSize);

        // Different Abstraction, different Implementor, same Bridge contract.
        ReportExporter incident = new IncidentReportExporter(
            new ConsoleDestination(), new AllEntriesPolicy()
        );
        incident.export(data);
    }
}
```

Save the code to `BridgeWithStrategyDemo.java`, compile, and run using JDK 17 or later:

```bash
javac BridgeWithStrategyDemo.java
java BridgeWithStrategyDemo
```

The output illustrates that the same `SalesReportExporter` and `MemoryReportDestination` can use `NoCompression` and then switch to `GzipCompression`. Afterward, the exporter's content policy switches from `AllEntriesPolicy` to `PublicOnlyPolicy`. The Bridge relationship between exporter and destination remains unchanged across both Strategy swaps.

The GZIP size is not necessarily smaller than the original data for very short content; the compression format's header and metadata also occupy bytes. The example measures sizes to show where the algorithm is swapped, not to claim GZIP always saves space.

## 6. Tracing both kinds of Strategy replacement

### Swapping Strategy in the Abstraction

When calling `sales.changeVisibilityPolicy(new PublicOnlyPolicy())`:

1. The client selects a new content policy.
2. `ReportExporter` replaces its internal `VisibilityPolicy` reference.
3. The next `export()` call uses the new policy to select entries.
4. The result is still sent through the same `ReportDestination`.

The format or destination receiving the output is not changed. This is a policy algorithm change in the Abstraction.

### Swapping Strategy in the Concrete Implementor

When calling `archive.changeCompressionStrategy(new GzipCompression())`:

1. The client configures a different compression algorithm for the storage destination.
2. `MemoryReportDestination` replaces its internal `CompressionStrategy` reference.
3. The next `write(...)` call converts the content to bytes and applies GZIP before storing.
4. `ReportExporter` still invokes the exact `ReportDestination.write(...)` contract.

This is a storage algorithm change inside the Concrete Implementor. The Abstraction does not need to know which compression algorithm is in use.

## 7. Which side should hold the Strategy?

Base the placement on the algorithm's responsibility:

| The algorithm decides... | Appropriate location | Examples |
|---|---|---|
| Content or policy requested by the client | Abstraction | Filtering confidential data, choosing reporting period, calculating priority. |
| How a technical operation is carried out | Concrete Implementor | Byte compression, connection retries, write batching, choosing an encoder. |
| A task shared by multiple sides with the same semantics | Separate Strategy component, passed wherever needed | Filename normalization policy used by multiple destinations. |
| An entire execution mechanism with multiple variants independent of the abstraction | Bridge Implementor | Saving to file, sending over HTTP, writing to an object store. |

A useful test is to ask: if this algorithm is changed, is the client requesting a different business behavior? If yes, the algorithm may belong to the Abstraction side. If the client still requests the same behavior while the system executes the technical mechanism differently, the algorithm usually belongs to the Implementor side.

For instance, “export only public data” is a business policy, whereas “compress data before saving” is a technical detail. Placing them on the right sides keeps implementation details from leaking into the API.

## 8. Strategy is not a Bridge Implementor

The two interfaces may look similar because both are implemented by multiple classes and can be swapped via composition. However, they serve different roles:

| Criterion | Bridge Implementor | Strategy |
|---|---|---|
| Purpose | Create a boundary between the abstraction and the execution mechanism. | Encapsulate interchangeable algorithms for a task. |
| Scope | A primary dimension of variation in the Bridge structure. | An algorithm replacement point inside a context. |
| Relationship | Abstraction holds Implementor and delegates primitive behavior. | Context holds Strategy and invokes the selected algorithm. |
| Design question | “Which execution mechanism can serve this abstraction?” | “Which algorithm can perform this task?” |
| In the example | `ReportDestination` | `VisibilityPolicy`, `CompressionStrategy` |

`MemoryReportDestination` is a Concrete Implementor because it implements `ReportDestination`. `GzipCompression` is not a Bridge Concrete Implementor; it only implements `CompressionStrategy` to swap the internal compression algorithm of `MemoryReportDestination`.

Similarly, `PublicOnlyPolicy` is not a kind of `ReportExporter`. It does not replace `SalesReportExporter` or `IncidentReportExporter`; it only determines the set of entries the exporter uses.

## 9. When does combining both patterns make sense?

Combining Bridge and Strategy is useful when:

- The system already has two independent dimensions of variation that need to be separated with Bridge.
- One side of the Bridge has an internal algorithm with multiple valid implementations.
- That algorithm can be tested and swapped independently without changing the Bridge contract.
- Configuring the algorithm does not force classes to know concrete classes on the other side.

Do not add Strategy just because a method has a few `if` statements. If the algorithm has no likelihood of changing independently, has no multiple practical implementations, or does not need separate testing, a simple internal method can be easier to read.

## 10. Design mistakes when combining Bridge and Strategy

- **Using Strategy instead of Implementor:** if a Strategy is forced to represent an entire storage mechanism, Bridge can lose a clear boundary between abstraction and implementation.
- **Putting technical details into an Abstraction's Strategy:** for instance, `VisibilityPolicy` knowing about GZIP or file paths. This couples business policy to the execution mechanism.
- **Pushing business policy down into an implementor's Strategy:** for instance, `CompressionStrategy` deciding to hide customer data. This mixes content policy with compression mechanics.
- **Creating a Strategy for every Bridge pair:** classes like `SalesHtmlPublicGzipStrategy` or `IncidentPdfPrivateZipStrategy` usually indicate that the dimensions have been coupled back together.
- **Swapping Strategy while an operation is running without defined rules:** each operation should use a consistent Strategy reference. If multiple threads configure or execute concurrently, synchronization and state-safety policies are required.
- **Leaving a Strategy empty or returning dummy results:** an algorithm that does not support a request should signal an explicit error or not be offered as a valid option.

## 11. Testing Bridge and Strategy separately

The two boundaries allow testing at different levels:

1. **Testing Strategy:** verify `PublicOnlyPolicy` excludes confidential entries; verify `GzipCompression` produces data that decompresses back to the original content.
2. **Testing Concrete Implementor:** verify `MemoryReportDestination` stores under the right key and applies the configured compression Strategy.
3. **Testing Abstraction:** pass a fake `ReportDestination` and a fake `VisibilityPolicy` to verify `ReportExporter` sends the right selected content.
4. **Testing Bridge combinations:** combine multiple exporter types with multiple destinations to verify the two dimensions remain cross-compatible.
5. **Testing Strategy replacement:** swap the content policy or compression algorithm and verify the next call uses the new algorithm while the Bridge contract remains unchanged.

There is no need to repeat every combination of all Strategies if they are independent and already covered by contract tests. Focus on verifying connection points and representative combinations, especially when state or side effects are involved.

## 12. Design workflow

When combining Strategy inside a Bridge, follow this sequence:

1. Identify the two main dimensions of variation and design Abstraction–Implementor first.
2. List which internal algorithms have multiple implementations and separate reasons to change.
3. Determine whether each algorithm belongs to high-level policy or technical mechanism.
4. Place the Strategy on the Abstraction side or inside a Concrete Implementor according to that responsibility.
5. Keep the Bridge contract independent of concrete Strategies.
6. Decide whether the Strategy is fixed at initialization or swappable at runtime.
7. Test the Strategy separately, then test how the Bridge uses the Strategy.
8. Check whether the number of combinations is growing into dedicated combination classes; if so, revisit the boundaries.

## 13. Key takeaways

- Bridge separates two primary dimensions of variation; Strategy swaps an algorithm within a specific responsibility.
- A Strategy can live in the Abstraction when the algorithm determines high-level policy, or in a Concrete Implementor when the algorithm determines technical execution.
- `ReportDestination` is Bridge's Implementor; `VisibilityPolicy` and `CompressionStrategy` are internal Strategies.
- Swapping a Strategy does not require changing the Abstraction or Implementor; the Bridge contract can remain intact.
- Keep business policy on the Abstraction side and technical details on the Implementor side.
- Combine the two patterns when each solves a real reason to change; avoid introducing Strategies or combination classes merely to increase the number of abstractions.
