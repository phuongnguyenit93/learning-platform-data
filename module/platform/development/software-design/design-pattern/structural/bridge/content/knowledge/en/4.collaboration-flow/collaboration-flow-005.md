# Describing Interaction Sequences with Sequence Diagrams

A sequence diagram describes how objects send messages to one another over time. With Bridge, the diagram makes it clear how the client calls the abstraction, how the abstraction prepares data or applies business rules, and how it delegates to the implementation through the interface. The concrete implementor selected during object assembly receives the call and performs the concrete work.

In the `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE` module, Bridge separates abstraction and implementation into two independent dimensions of variation using composition. A sequence diagram clarifies the **runtime collaboration flow**: who calls whom, which method is invoked, which branch is taken, and where the result returns. It complements the class diagram: the class diagram shows structure and relationships, while the sequence diagram shows a concrete interaction scenario.

## Reading the Elements of a Sequence Diagram

A sequence diagram typically has the following elements:

| Element | Representation | Meaning |
|---|---|---|
| Participant | Object name at the top of the diagram | An object or role participating in the scenario. |
| Lifeline | Vertical dashed line going downward | The period during which a participant exists in the scenario. |
| Activation | Narrow rectangle on the lifeline | The period during which an object is executing an operation. |
| Message | Horizontal arrow | A method call or message between participants. |
| Return message | Dashed return arrow | A return value or completion of a call. |
| Combined fragment | Frame such as `alt`, `opt`, `loop`... | Represents conditions, optional operations, or loops. |

Time is typically read from top to bottom. Participants are arranged horizontally; left or right placement does not indicate hierarchy or importance. A synchronous call keeps the caller waiting until the operation completes or throws an exception. In Mermaid, `->>` typically represents a call and `-->>` represents a dashed return message.

## Identifying Participants by Bridge Role

Consider a revenue report export system. The report content can be rendered as CSV or HTML. The participants in the scenario include:

| Participant | Bridge Role | What to Represent |
|---|---|---|
| `Client` | Client | Calls `xuat()` on the report object. |
| `baoCao: BaoCao` | Abstraction; actual object is `BaoCaoDoanhThu` | Generates business data and then delegates rendering. |
| `ketXuat: BoKetXuat` | Implementor reference | Reference to the concrete renderer object via the interface. |
| `KetXuatCsv` or `KetXuatHtml` | Concrete Implementor | Converts intermediate data into the corresponding output format. |

Note that `BoKetXuat` is an interface, not an intermediate object through which a call must pass as an extra step. In the diagram, the `ketXuat: BoKetXuat` lifeline represents the actual object held via an interface-typed reference. When running with `KetXuatCsv`, Java dispatches directly to `KetXuatCsv.ketXuat(...)`; when running with `KetXuatHtml`, the call goes to `KetXuatHtml.ketXuat(...)`.

## Java Example Used to Build the Diagram

First, the shared data model and rendering interface are defined independently of each report type and format:

```java
import java.util.List;
import java.util.Objects;

record DuLieuBaoCao(
        String tieuDe,
        List<String> cot,
        List<List<String>> dong) {
}

interface BoKetXuat {
    String ketXuat(DuLieuBaoCao duLieu);
}
```

The Abstraction holds a `BoKetXuat` and delegates after the refined abstraction generates the data:

```java
abstract class BaoCao {
    private final BoKetXuat boKetXuat;

    protected BaoCao(BoKetXuat boKetXuat) {
        this.boKetXuat = Objects.requireNonNull(boKetXuat);
    }

    protected abstract DuLieuBaoCao taoDuLieu();

    public final String xuat() {
        DuLieuBaoCao duLieu = taoDuLieu();
        return boKetXuat.ketXuat(duLieu);
    }
}

final class BaoCaoDoanhThu extends BaoCao {
    BaoCaoDoanhThu(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Revenue",
                List.of("Month", "Revenue"),
                List.of(List.of("01/2026", "120000000")));
    }
}
```

Both concrete implementors receive `DuLieuBaoCao` and produce output in their own format:

```java
final class KetXuatCsv implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder result = new StringBuilder();
        result.append(duLieu.tieuDe()).append('\n');
        result.append(String.join(",", duLieu.cot())).append('\n');
        for (List<String> dong : duLieu.dong()) {
            result.append(String.join(",", dong)).append('\n');
        }
        return result.toString();
    }
}

final class KetXuatHtml implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder result = new StringBuilder("<table><thead><tr>");
        for (String cot : duLieu.cot()) {
            result.append("<th>").append(cot).append("</th>");
        }
        result.append("</tr></thead><tbody>");
        for (List<String> dong : duLieu.dong()) {
            result.append("<tr>");
            for (String o : dong) {
                result.append("<td>").append(o).append("</td>");
            }
            result.append("</tr>");
        }
        return result.append("</tbody></table>").toString();
    }
}
```

The client or composition root chooses the implementation and passes it into the abstraction:

```java
BoKetXuat csv = new KetXuatCsv();
BaoCao baoCaoCsv = new BaoCaoDoanhThu(csv);
String ketQuaCsv = baoCaoCsv.xuat();

BoKetXuat html = new KetXuatHtml();
BaoCao baoCaoHtml = new BaoCaoDoanhThu(html);
String ketQuaHtml = baoCaoHtml.xuat();
```

Each `BaoCaoDoanhThu` object holds a preselected `BoKetXuat` reference. When the client calls `xuat()`, the abstraction does not need to know the specific renderer class; it only calls the contract.

The simplified example focuses on the Bridge sequence. In a real application, you need to handle CSV escaping and encode data when generating HTML to avoid formatting errors or content injection vulnerabilities.

## Sequence Diagram for a CSV Export

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as baoCao: BaoCao
    participant K as ketXuat: BoKetXuat
    Note over A: Runtime object is BaoCaoDoanhThu
    Note over K: Runtime object is KetXuatCsv
    C->>A: xuat()
    activate A
    A->>A: taoDuLieu()
    Note right of A: Dynamic dispatch to BaoCaoDoanhThu.taoDuLieu()
    A-->>A: DuLieuBaoCao
    A->>K: ketXuat(duLieu)
    activate K
    Note over K: Dynamic dispatch to KetXuatCsv.ketXuat()
    K-->>A: chuoiCsv
    deactivate K
    A-->>C: chuoiCsv
    deactivate A
```

Read the diagram from top to bottom:

1. Client calls `xuat()` on the abstraction.
2. The `BaoCao.xuat()` method starts executing.
3. The Abstraction calls `taoDuLieu()`. Since this is an overridden method, dynamic dispatch selects `BaoCaoDoanhThu.taoDuLieu()` on the same report object.
4. The `DuLieuBaoCao` data is returned within the abstraction's call.
5. The Abstraction calls `ketXuat(duLieu)` on the reference of type `BoKetXuat`.
6. The actual object is `KetXuatCsv`, so Java executes `KetXuatCsv.ketXuat(...)`.
7. The CSV string returns to the abstraction, and then `xuat()` returns the result to the client.

The `taoDuLieu()` call is a self-message because it is executed on the same report object; do not draw `BaoCao` and `BaoCaoDoanhThu` as two separate objects in this scenario. Similarly, there is no need to add a separate `BoKetXuat` lifeline between the abstraction and `KetXuatCsv`: the interface is only a reference type, not a proxy object in this example.

## Using `alt` to Represent Two Interchangeable Implementations

When you want to compare two configurations, use an `alt` combined fragment. The two branches are mutually exclusive scenarios: the same call from the abstraction is dispatched to the implementation selected in the corresponding configuration.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as BaoCaoDoanhThu
    participant K as ketXuat: BoKetXuat
    C->>A: xuat()
    activate A
    A->>A: taoDuLieu()
    A-->>A: DuLieuBaoCao
    alt Configuration wired with KetXuatCsv
        A->>K: ketXuat(duLieu)
        Note over K: Runtime class: KetXuatCsv
        K-->>A: chuoiCsv
    else Configuration wired with KetXuatHtml
        A->>K: ketXuat(duLieu)
        Note over K: Runtime class: KetXuatHtml
        K-->>A: chuoiHtml
    end
    A-->>C: ketQua
    deactivate A
```

The conditions in `alt` describe two configurations or two different runs. It does not mean `BaoCao.xuat()` should check `if (boKetXuat instanceof KetXuatCsv)` and choose how to call it. Implementation selection happens at the composition root; the abstraction only calls `BoKetXuat.ketXuat(...)`.

## Using Other Fragments When Scenarios Require Them

Besides `alt`, sequence diagrams have several other useful fragments:

| Fragment | Meaning | Example in a Bridge System |
|---|---|---|
| `opt` | A block that executes only when a condition is true. | Write an audit log after rendering if auditing is enabled in configuration. |
| `loop` | A block repeated based on a condition or count. | Concrete implementor writes each data row to a file. |
| `break` | Stops the remainder of the interaction when a condition occurs. | Abort report export when input data is invalid. |
| `par` | Interaction blocks that can occur in parallel. | Send the same completion event to two independent channels if the design requires it. |

Only add a fragment when it describes actual scenario behavior. Do not use `par` merely because there are two different classes; having two implementations or two participants does not automatically mean the program runs in parallel.

## Representing Errors and Return Paths

An implementation call can complete normally or throw an exception. You can use `alt` to clarify the two paths:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as BaoCao
    participant K as ketXuat: BoKetXuat
    C->>A: xuat()
    activate A
    A->>K: ketXuat(duLieu)
    activate K
    alt Rendering succeeds
        K-->>A: ketQua
        A-->>C: ketQua
    else Rendering fails
        K--x A: throws ExportException
        A--x C: exception propagates
    end
    deactivate K
    deactivate A
```

An arrow with an `x` in Mermaid represents a terminating or error message by diagram convention; here it illustrates an exception traveling back up the call stack. In Java, if `BaoCao.xuat()` does not catch the exception, the exception from the concrete implementor propagates to the caller. If the abstraction catches and translates the exception, the diagram needs to add that handling step before returning an error to the client.

Return messages can be omitted when the result is obvious or the diagram is too dense. However, when explaining Bridge, it is good practice to show at least one return path so the reader sees that the abstraction receives the result from the implementation before completing the client's operation.

## From Java Code to Sequence Diagram

You can build a diagram following this process:

1. **Pick a specific scenario.** For example: the client exports a revenue report as CSV. A sequence diagram should answer one clear interaction question rather than describing the entire system.
2. **Find the starting point.** Identify the method the client calls, such as `BaoCao.xuat()`.
3. **List the participants actually involved.** Record the client, the abstraction object, and the concrete implementation wired in. Use variable names or roles alongside types so the reader understands the references.
4. **Trace the method bodies.** For each call, find the receiver, method name, and runtime object. Pay attention to self-messages and overridden methods.
5. **Add responses.** Record return values or exceptions at key boundaries.
6. **Show conditions and loops.** Use `alt`, `opt`, or `loop` when there are actual branches or iterations in the code.
7. **Cross-check against the code.** Every message in the diagram must have a corresponding call or action; every branch must have an explainable condition.

When describing multiple Bridge configurations, create diagrams or `alt` branches with clear conditions. Do not merge multiple runs into a single sequential chain that misleads the reader into thinking the program always calls CSV first and then HTML.

## Common Mistakes When Drawing Sequence Diagrams for Bridge

| Mistake | Why It Misleads | How to Fix |
|---|---|---|
| Drawing the interface as an intermediate object that always receives and forwards calls | Makes the reader think there is an extra delegation hop at runtime. | Use the lifeline of the concrete object referenced via the interface and note its declared/runtime type. |
| Drawing `BaoCao` and `BaoCaoDoanhThu` as two instances when there is only one object | Confuses inheritance relationships with relationships between participants. | Use one lifeline and specify the runtime class; a self-message represents calling an overridden method on the same object. |
| Drawing the implementation calling back into the abstraction when the code does not | Creates a reverse dependency that does not exist in the design. | Verify the receiver of every call against the source code. |
| Leaving out conditions on `alt` | The reader does not know why a branch is chosen. | State conditions such as configuration wired with CSV or HTML. |
| Drawing two concrete implementors running sequentially even though only one is injected | Turns alternative configurations into a mandatory sequence. | Use `alt` or two separate diagrams for the two runs. |
| Using a sequence diagram to completely replace a class diagram | Fails to clearly show Bridge's inheritance and interface realization relationships. | Use a class diagram for structure, and a sequence diagram for interaction sequence. |

## Diagram Review Checklist

Before including a sequence diagram in documentation or a review, verify:

- The client starts with a method on the appropriate abstraction.
- The abstraction calls through the injected implementation interface.
- The concrete implementor on the lifeline matches the runtime object in the scenario.
- Refined abstraction and concrete implementor roles are properly distinguished.
- Self-messages reflect calls on the same object, without creating fake instances.
- `alt` branches have mutually exclusive and verifiable conditions.
- Return values or exceptions are described at key points.
- The diagram does not add participants or messages that do not exist in the code.

A good sequence diagram lets the reader trace a Bridge scenario without guessing. They can see where the client starts, how the abstraction orchestrates the work, how the interface allows swapping concrete implementors, and along which path the result returns to the client.
