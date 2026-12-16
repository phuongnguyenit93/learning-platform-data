# Choosing Operation Granularity to Avoid Excessive Calls Across Backend Boundaries

In the **Bridge** pattern, the abstraction calls the implementor through a stable contract. This separation keeps two dimensions of variation independent, yet every call across the implementor still has a cost. If the backend runs in the same process, that cost may just be a method call and a data transfer. If the backend runs over a network, in another process, on a device, or across a native boundary, each call can incur round trips, serialization, context switches, and synchronization.

Therefore, designing the implementor contract requires choosing the right **operation granularity**. An overly fine-grained interface can cause the abstraction to issue hundreds of tiny calls for a single task. An overly coarse-grained interface can sacrifice control, inflate payload sizes, or force the backend to perform unrelated work.

This lesson uses a shape-drawing application to analyze how to group operations across a backend boundary, how to keep the Bridge contract clear, and the trade-offs involving latency, memory, partial failures, ordering, and consistency.

## 1. What Is Operation Granularity?

Granularity describes the amount of work represented by a single call across a boundary. You can think of three levels:

- **Fine-grained:** each primitive action triggers a call, such as setting color, moving the pen, drawing a line segment, or writing a label.
- **Batched:** a single call carries a group of related commands, such as drawing all shapes on a page.
- **Coarse-grained (use-case level):** a single call represents a meaningful high-level task, such as rendering a preview or exporting a document.

In Bridge, the abstraction should speak the client's language, while the implementor executes the work for a specific backend. That does not mean every minor detail must be its own method on the implementor contract. Choose call boundaries based on meaningful units of work and the cost of crossing to the backend.

## 2. Why Many Small Calls Can Slow Down a System

Suppose a page has 500 shapes. The renderer exposes a fine-grained API such as:

~~~java
renderer.beginPage();
renderer.setColor(color);
renderer.drawCircle(x, y, radius);
renderer.drawLabel(text, x, y);
renderer.endPage();
~~~

If each shape requires three calls and the backend is remote, one page can generate roughly 1,500 round trips for geometry and labels alone, excluding opening and closing the page. The cost is not just drawing; it also comes from message transport, data encoding, authentication, scheduling, and waiting for responses.

A simple estimation model:

\[
T_{\text{fine}} \approx N \times L + \sum_{i=1}^{N} P_i
\]

Where:

- \(N\) is the number of calls across the boundary.
- \(L\) is the average latency per call.
- \(P_i\) is the backend processing time of the \(i\)-th call.

If grouped into \(K\) batches, the cost may be closer to:

\[
T_{\text{batch}} \approx K \times L + S(N) + P(N)
\]

Where \(S(N)\) is the cost of packing/unpacking data and \(P(N)\) is the time for the backend to process the group. When \(K\) is much smaller than \(N\), batching can significantly reduce round-trip overhead.

This is only a mental model, not an exact predictive formula. When the backend runs in-process and calls are very cheap, the cost of serializing or building a command list may exceed the savings. Measure before optimizing.

## 3. Signs of a Too-Chatty Bridge Interface

An implementor contract may be too chatty if:

- A high-level abstraction operation must invoke multiple implementor methods in a fixed sequence.
- Each element in a list triggers one or more separate round trips.
- Clients must call begin, loop over many append commands, and then call commit for a simple task.
- Network wait time significantly exceeds actual backend processing time.
- Logs or traces show a single business request generating hundreds of sub-requests.
- Swapping a local backend for a remote backend causes severe performance degradation even though the computational workload is unchanged.

For example, `Scene.draw()` calls `renderer.setColor()` and then `renderer.drawCircle()` for each shape. If every call is an HTTP request, a page with many shapes will produce heavy traffic and latency. If all commands run in an in-process renderer, that design may still be reasonable.

Do not conclude an interface is chatty from method count alone. Identify the **actual boundary** each method crosses. Ten internal calls inside the same object are not equivalent to ten network round trips.

## 4. Designing the Contract Around Meaningful Units of Work

Instead of forcing the abstraction to invoke every primitive command across the backend, you can define an implementor contract that accepts a request describing the entire task:

~~~java
interface Renderer {
    RenderResult render(RenderRequest request);
}
~~~

`RenderRequest` contains document metadata and a list of geometry commands. `Renderer` can process that list in-process, send a single request to a remote service, or forward it to a native engine. The abstraction only invokes one high-level operation.

The contract should clarify:

- Are commands processed in exact input order?
- Does one failing command abort the entire group?
- Does the result report individual status per command?
- Are there limits on command count or payload size?
- Can a request be retried with the same identifier?
- Does the backend retain state between requests, or is each request independent?

A larger request is not automatically better. The goal is to pick a **unit of work large enough to reduce boundary overhead, yet small enough to keep resources and failures manageable**.

## 5. Bridge Example: Scene Delegates a Request Containing Multiple Shapes

In this example, **Scene** is the abstraction. **PreviewScene** and **PrintScene** are refined abstractions for different display purposes. **Renderer** is the implementor contract. **SvgRenderer** and **PdfRenderer** are concrete implementors.

Shapes are converted into immutable **DrawCommand** objects. `Scene` collects the commands into a **RenderRequest** and calls the renderer exactly once. The renderer can process the entire list internally.

~~~mermaid
classDiagram
    class Scene {
        <<Abstraction>>
        #Renderer renderer
        +render(commands) RenderResult
    }
    class PreviewScene
    class PrintScene
    class Renderer {
        <<Implementor>>
        +render(request) RenderResult
    }
    class SvgRenderer
    class PdfRenderer
    class RenderRequest {
        +title
        +commands
    }
    class DrawCommand {
        +kind
        +x
        +y
        +width
        +height
        +color
    }

    Scene <|-- PreviewScene
    Scene <|-- PrintScene
    Renderer <|.. SvgRenderer
    Renderer <|.. PdfRenderer
    Scene --> Renderer : Bridge composition
    Scene ..> RenderRequest : builds
    RenderRequest o-- DrawCommand
~~~

The Bridge link remains **Scene → Renderer**. Grouping commands into a request only changes the granularity of the implementor contract; it does not eliminate the two dimensions of variation.

### Illustrative Java Code

The code uses Java 11 or later. The renderer returns a string so the example runs without requiring a graphics library. `SvgRenderer` and `PdfRenderer` process the entire list in a single method call.

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeBatchRenderingDemo {
    enum CommandKind {
        CIRCLE,
        RECTANGLE
    }

    // Immutable geometry data, independent of any backend.
    static final class DrawCommand {
        final CommandKind kind;
        final double x;
        final double y;
        final double width;
        final double height;
        final String color;

        private DrawCommand(
                CommandKind kind, double x, double y,
                double width, double height, String color) {
            this.kind = Objects.requireNonNull(kind, "kind");
            this.x = x;
            this.y = y;
            this.width = width;
            this.height = height;
            this.color = Objects.requireNonNull(color, "color");
        }

        static DrawCommand circle(
                double centerX, double centerY, double radius, String color) {
            if (radius <= 0) {
                throw new IllegalArgumentException("radius must be positive");
            }
            return new DrawCommand(
                    CommandKind.CIRCLE, centerX, centerY,
                    radius, radius, color);
        }

        static DrawCommand rectangle(
                double x, double y, double width, double height, String color) {
            if (width <= 0 || height <= 0) {
                throw new IllegalArgumentException("size must be positive");
            }
            return new DrawCommand(
                    CommandKind.RECTANGLE, x, y, width, height, color);
        }
    }

    static final class RenderRequest {
        final String title;
        final List<DrawCommand> commands;

        RenderRequest(String title, List<DrawCommand> commands) {
            this.title = Objects.requireNonNull(title, "title");
            this.commands = Collections.unmodifiableList(
                    new ArrayList<>(commands));
        }
    }

    static final class RenderResult {
        final String output;
        final int renderedCommands;

        RenderResult(String output, int renderedCommands) {
            this.output = output;
            this.renderedCommands = renderedCommands;
        }
    }

    // Implementor contract: one call processes one meaningful request.
    interface Renderer {
        RenderResult render(RenderRequest request);
    }

    // Concrete Implementor: processes the entire request into SVG.
    static final class SvgRenderer implements Renderer {
        @Override
        public RenderResult render(RenderRequest request) {
            StringBuilder output = new StringBuilder();
            output.append("<svg>");
            for (DrawCommand command : request.commands) {
                if (command.kind == CommandKind.CIRCLE) {
                    output.append("<circle cx=\"").append(command.x)
                            .append("\" cy=\"").append(command.y)
                            .append("\" r=\"").append(command.width)
                            .append("\" fill=\"").append(command.color)
                            .append("\"/>");
                } else {
                    output.append("<rect x=\"").append(command.x)
                            .append("\" y=\"").append(command.y)
                            .append("\" width=\"").append(command.width)
                            .append("\" height=\"").append(command.height)
                            .append("\" fill=\"").append(command.color)
                            .append("\"/>");
                }
            }
            output.append("</svg>");
            return new RenderResult(output.toString(), request.commands.size());
        }
    }

    // Concrete Implementor: same request, different representation.
    static final class PdfRenderer implements Renderer {
        @Override
        public RenderResult render(RenderRequest request) {
            StringBuilder output = new StringBuilder();
            output.append("PDF-DOCUMENT:").append(request.title).append("\n");
            for (DrawCommand command : request.commands) {
                if (command.kind == CommandKind.CIRCLE) {
                    output.append("DRAW-CIRCLE ")
                            .append(command.x).append(",")
                            .append(command.y).append(",")
                            .append(command.width).append(" ")
                            .append(command.color).append("\n");
                } else {
                    output.append("DRAW-RECT ")
                            .append(command.x).append(",")
                            .append(command.y).append(",")
                            .append(command.width).append(",")
                            .append(command.height).append(" ")
                            .append(command.color).append("\n");
                }
            }
            return new RenderResult(output.toString(), request.commands.size());
        }
    }

    // Abstraction: gathers content into one request and delegates.
    abstract static class Scene {
        protected final Renderer renderer;

        Scene(Renderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract String title();

        public final RenderResult render(List<DrawCommand> commands) {
            RenderRequest request = new RenderRequest(title(), commands);
            return renderer.render(request);
        }
    }

    static final class PreviewScene extends Scene {
        PreviewScene(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Preview";
        }
    }

    static final class PrintScene extends Scene {
        PrintScene(Renderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Print";
        }
    }

    public static void main(String[] args) {
        List<DrawCommand> page = new ArrayList<>();
        page.add(DrawCommand.circle(40, 50, 18, "#336699"));
        page.add(DrawCommand.rectangle(90, 30, 120, 70, "#CC6633"));
        page.add(DrawCommand.circle(260, 100, 24, "#228855"));

        Scene preview = new PreviewScene(new SvgRenderer());
        Scene print = new PrintScene(new PdfRenderer());

        RenderResult svgResult = preview.render(page);
        RenderResult pdfResult = print.render(page);

        System.out.println("SVG commands: " + svgResult.renderedCommands);
        System.out.println(svgResult.output);
        System.out.println("PDF commands: " + pdfResult.renderedCommands);
        System.out.println(pdfResult.output);
    }
}
~~~

`Scene.render()` creates one request and calls `renderer.render()` exactly once for the entire page. When the backend is a remote service, the renderer can convert the entire request into a single message. When the backend is in-process, the renderer simply iterates over the command list in memory. The same abstraction can use SVG or PDF without knowing how each backend processes the list.

## 6. Comparing Per-Element Calls vs. Batching

Suppose there are 500 shapes, each requiring a draw command and a label command. With a fine-grained API, there could be roughly 1,000 calls across the backend, plus page-management calls. With a batched API, you can group everything into a single request, or split it into bounded-size groups.

| Criterion | Fine-grained | Batch / coarse-grained |
|---|---|---|
| Boundary crossings | Many | Fewer |
| Total latency | Tends to grow with command count | Can reduce round trips |
| Per-call payload | Small | Larger |
| Temporary memory | Usually low | Can be high due to holding the command list |
| Error handling | Easy to identify the exact failed command | Requires defining partial or all-or-nothing failure |
| Progress feedback | Can be received after each operation | May need to wait for the whole batch |
| Flexibility | Can change mid-way between operations | Requires defining batch boundaries |
| Best suited for | Local backends, small interactive operations | Remote backends or tasks with many related elements |

Neither choice is universally superior. For drag-and-drop interactions requiring immediate feedback, a small command can be appropriate. For exporting a document with hundreds of shapes, sending individual commands over the network is usually wasteful.

## 7. Choosing a Batch Size Instead of Grouping Everything

Putting all data into a single request can produce an oversized payload. A huge batch can also hold memory for a long time, increase time-to-first-result, and let a single failure affect many elements.

If there are \(N\) commands and the limit per batch is \(B\), the minimum number of calls is:

\[
K = \left\lceil \frac{N}{B} \right\rceil
\]

For example, with 1,000 commands and a limit of 100 commands per batch, the backend receives 10 requests. A size of 100 is just an illustration; the right value must be based on payload limits, memory, latency, and backend processing time.

One way to choose a batch size:

1. Measure the fixed latency of a single backend call.
2. Measure the average serialized size of a single command.
3. Identify payload and processing-time limits of the backend.
4. Test different batch sizes with realistic data.
5. Pick a size that balances round trips, memory, and response time.
6. Enforce hard limits so an anomalous request does not create an oversized payload.

If data is generated continuously, you can batch by both **count** and **time**: send when enough commands accumulate or when a short wait window expires. This balances throughput with latency. For interactive tasks needing immediate feedback, do not wait for a full batch if doing so introduces user-perceptible lag.

## 8. Batches Must Clearly Define Partial Failures

A batch of 100 commands may succeed on 97 commands and fail on 3. The contract must specify what that outcome means.

Two common models:

| Model | Semantics | Appropriate when |
|---|---|---|
| **All-or-nothing** | Either the entire batch succeeds or the entire batch is treated as failed; the backend must support real rollback/transactions | Operations are atomic and the backend supports transactions |
| **Partial success** | Each command has its own status; successful items are not treated as failed just because other commands errored | Elements are independent and can be retried individually |

Do not claim a batch is atomic if the backend merely processes sequentially without rollback capability. If a document is partially written and fails on the last command, you need to know whether the backend keeps partial data, discards everything, or returns a partial result.

With partial success, `RenderResult` can include a list of results keyed by `commandId`, covering success, error, and retryability information. The client can then handle only the failed items instead of resending the entire batch.

## 9. Batch Retries and Idempotency

Batching reduces round trips but can complicate retries. If the backend already processed part of a batch before the response was lost, resending the whole batch can duplicate the side effects of the commands that succeeded.

To handle this:

- Attach stable identifiers to the batch or to individual commands.
- Specify that the backend stores processing state by that identifier if deduplication is required.
- If the backend supports partial success, resend only unfinished commands.
- If the backend does not support idempotency or result lookup, treat a timeout after sending as an indeterminate outcome.
- Do not generate a new identifier for the same logical operation when retrying.

In a drawing application, repeating a command that creates a shape in a new document may create duplicate shapes. If the operation writes to an existing document, distinguish between setting the document's state to this content and appending a new shape to the document. Those two commands have different retry semantics.

## 10. Preserving Order and Semantics Between Commands

Grouping commands into one request must not change ordering semantics. For example:

1. Set the background color.
2. Draw the background rectangle.
3. Draw the circle in front.
4. Draw the label on top.

If the backend processes commands in parallel without preserving order, shapes may overlap incorrectly or labels may end up behind shapes. The contract should specify:

- Is input order preserved?
- Which commands are independent and eligible for parallel execution?
- Are there dependency groups or z-index layers?
- Are results returned in the original command order?

Only allow parallelization when commands are independent or when the backend can preserve equivalent results. Do not let a specific renderer's optimization alter the semantics promised by the abstraction.

## 11. Do Not Turn the Implementor Contract Into an Overly Generic API

One reaction to a chatty interface is to introduce a method like:

~~~java
renderer.execute(String script);
~~~

This method can reduce call count, but it makes the contract too vague. Clients must know the backend's scripting language, or the backend must accept a huge language to express everything. In that case, the abstraction ends up coupled to implementation details.

Choose a structured request with clear semantics:

- Well-defined data types for commands.
- Required fields and validation rules.
- Size limits.
- Ordering and error semantics.
- No concrete renderer class names or backend-specific types.

A good contract reduces call count while preserving abstraction. It should express the work the abstraction needs, not the internal instruction set of one specific backend.

## 12. Measuring Before and After Changing Granularity

Do not judge success solely by a drop in call count. Measure time, resources, and error rates as well:

| Metric | Question to answer |
|---|---|
| Backend calls per operation | Did batching actually reduce round trips? |
| p50, p95, p99 latency | Did typical users and the slowest requests improve? |
| Backend internal processing time | Was cost reduced or merely shifted to the backend? |
| Average and maximum payload size | Do batches create oversized messages? |
| Peak memory | Does the command list significantly increase temporary memory? |
| Timeout and partial-failure rate | Did batching make error recovery harder? |
| Throughput | Did documents or commands processed per second increase? |
| Pre-send batch wait time | Did batching increase user-perceived latency? |

Compare on the same data, same backend, and same load conditions. Where possible, use tracing to capture a high-level operation alongside the sub-requests it generates. Results should separate network latency, serialization time, and actual processing time.

## 13. Common Design Mistakes

- **One command per element over the network.** Creates excessive round trips for work that can be grouped.
- **Stuffing everything into an unbounded batch.** Large payloads can exceed backend limits or exhaust memory.
- **Not defining partial success.** Clients cannot tell what succeeded and cannot retry safely.
- **Assuming a batch is a transaction.** A single request carrying multiple commands does not automatically provide atomicity.
- **Retrying the entire batch after a timeout.** Can duplicate side effects of items that already completed.
- **Losing command order.** Visual output can change even with identical input data.
- **Putting backend-specific types in the request.** The implementor contract ceases to be technology-independent.
- **Optimizing without measuring.** If the backend is in-process, the cost of building and copying command lists may outweigh the benefits.
- **Creating an arbitrary script method.** Reduces call count while leaking implementation details to the client.

## 14. Process for Choosing Granularity in a Bridge

When designing or refactoring an implementor contract, follow this sequence:

1. **Identify the real boundary.** Does the call cross a network, process, or device, or is it simply an in-process call?
2. **Count calls per use case.** How many backend calls does a single business operation generate?
3. **Measure fixed vs. processing cost.** Separate round-trip latency from actual backend work time.
4. **Find operations sharing a lifecycle.** Which commands are typically sent together and can be expressed as one request?
5. **Define batch semantics.** Specify ordering, limits, partial results, errors, and retries.
6. **Keep the contract neutral.** Do not let the abstraction know backend-specific request formats.
7. **Test different batch sizes.** Measure latency, throughput, memory, and error rates.
8. **Verify other implementors.** Ensure SVG, PDF, or new backends all satisfy the contract and preserve semantics.

If there is only a local backend and small operations, a fine-grained interface may be the better choice. If there is a remote backend or native boundary and use cases involve many elements, a batched operation is usually worth considering.

## 15. Self-Check

**Scenario A:** A Scene has 300 shapes. Each shape makes a separate HTTP request to Renderer. Which performance signals should you check first?

**Hint:** Count round trips per render operation and measure p95 latency. Compare against actual backend processing time to determine whether fixed per-call overhead dominates.

**Scenario B:** A local backend processes commands in the same process. Will switching from small methods to one large request definitely be faster?

**Hint:** No. The cost of assembling lists, copying, and internal serialization may exceed method call overhead. Benchmark with a realistic workload.

**Scenario C:** A batch of 100 commands returns 96 successes and 4 failures. Which part should the client resend?

**Hint:** If the contract supports partial success and results identify individual commands, resend only the recoverable failed items. Keep keys stable and verify the backend does not duplicate side effects.

**Scenario D:** A batch includes a background-drawing command and a label-drawing command. The backend executes in parallel and the label appears behind the background. Where does the issue lie?

**Hint:** The batch contract does not preserve ordering or dependency semantics between commands. You must specify ordering and parallelize only independent commands.

**Scenario E:** A team wants to replace `drawCircle()` with `execute(String script)` so there is only one call. Why might this not be a good design?

**Hint:** A script can leak backend language and details up to the abstraction. Use a structured request with explicit data types and stable semantics.

When choosing granularity in Bridge, start from the real cost of the backend boundary and meaningful units of work. Group commands that belong together into structured requests with bounded sizes and clear rules for ordering, errors, and retries. The goal is to eliminate unnecessary round trips while keeping the implementor contract clear enough to swap backends without changing the abstraction.