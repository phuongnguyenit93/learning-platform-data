# Identifying the Stable Part, Changing Parts, and Cross-Dependency Points

When applying Bridge, the hardest step is often recognizing the **two true dimensions of variation** in the requirements. If you split incorrectly, you may add extra interfaces while preserving the coupling between parts. You need to analyze which parts play a stable role, which parts are likely to change, and where the two dimensions are currently forced to know each other's details.

In the module `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE`, Bridge uses composition to connect an abstraction to an implementation interface. The goal is for two dimensions of variation to evolve independently and avoid creating subclasses for every inheritance combination. Therefore, pre-refactoring analysis is just as important as writing the Bridge classes.

## Start from Reasons to Change

Consider a report export system. Users can request two types of reports: sales and inventory. The system also needs to export to multiple formats: CSV, HTML, and PDF.

Two questions lead to two axes of variation:

1. **What is the report about?** A sales report aggregates transactions and revenue; an inventory report summarizes quantities, locations, and stock status. This is the business dimension.
2. **How is the result presented?** CSV produces delimiter-separated text; HTML generates tables for browser display; PDF generates documents for download or printing. This is the formatting dimension.

If every combination is encoded into one class, we might end up with `BaoCaoDoanhThuCsv`, `BaoCaoDoanhThuHtml`, `BaoCaoDoanhThuPdf`, `BaoCaoTonKhoCsv`, and so on. With `n` report types and `m` formats, the number of combined classes can grow as `n × m`. Adding a report type requires checking all formats; adding a format requires checking all report types.

To decide whether to use Bridge, record likely changes and group them by **reason to change**. If changes fall into two distinct groups driven by different requirements or owning teams, that is a sign that two dimensions of variation may exist.

## Identify the Stable Part

The stable part consists of rules and contracts that variants can rely on. Here, “stable” means changing less frequently within the scope of the requirements under consideration, not immutable forever.

In the reporting example, the following parts can be identified:

| Component | Relatively Stable Aspect | Aspect Likely to Change |
|---|---|---|
| Report export flow | Client requests a report and receives an exported result. | Archiving, digital signing, or distribution steps may be added later. |
| Intermediate data model | Title, columns, and data rows representing report content. | May need extension if new content types such as charts or nested groups appear. |
| Formatting contract | A renderer receives report data and produces output. | May be adjusted if large data streaming, metadata, or formatting options are needed. |
| Business rules | How revenue is calculated or stock levels are determined. | Formulas and policies may change according to business needs. |

The contract between the abstraction and the implementation should be small and neutral enough for both sides to use. In this example, `DuLieuBaoCao` is the intermediate model containing title, column names, and data rows; `BoKetXuat` is the contract converting that model into output. This model should not contain HTML-specific tags or object structures tied to a particular PDF library.

Do not call a part stable merely because it is rarely edited today. Examine known requirements, change history if available, responsibility boundaries, and the likelihood of new variants. An overly general interface can become a frequent point of change if it bundles unrelated needs.

## Identify the Two Dimensions of Change

After recognizing the stable part, group variants by responsibility. For the reporting system:

| Dimension of Variation | Examples | Primary Responsibility |
|---|---|---|
| Abstraction – report type | `BaoCaoDoanhThu`, `BaoCaoTonKho` | Fetch and organize data according to business rules. |
| Implementation – rendering approach | `KetXuatCsv`, `KetXuatHtml`, `KetXuatPdf` | Convert intermediate data into the output format. |

Each dimension can be extended separately. Adding `BaoCaoCongNo` adds a concrete abstraction. Adding `KetXuatPdf` adds a concrete implementation. Any report type can be paired with any renderer compatible with the contract.

It is crucial to define boundaries by responsibility, not merely by class names. If `BaoCaoDoanhThu` contains logic to format dates in CSV syntax, or `KetXuatHtml` queries the sales database itself, both dimensions remain coupled despite having an interface.

## Identify Cross-Dependency Points

Cross-dependencies arise when one side needs to know internal details of the other side to complete its task. Some common signs:

- Report classes instantiate `PdfDocument`, `CsvWriter`, or concrete objects from a file-export library themselves.
- Renderers inspect report types via `instanceof`, `switch`, or name strings such as `DOANH_THU`, `TON_KHO` and apply custom business rules.
- Every report/format combination has its own class, duplicating many calculation or formatting blocks.
- A change solely in formatting forces edits to report classes; or a change in business formulas forces edits to all renderers.
- The constructor of a business class accepts multiple concrete dependencies just to choose export modes, forcing that class to know too much about infrastructure.

For instance, the following snippet creates direct coupling between the business dimension and the formatting dimension:

```java
final class BaoCaoDoanhThu {
    String xuatPdf() {
        PdfDocument pdf = new PdfDocument();
        // Calculate revenue directly and write each element into the PDF.
        return pdf.save();
    }

    String xuatCsv() {
        CsvWriter csv = new CsvWriter();
        // Repeat revenue queries and calculations for CSV.
        return csv.write();
    }
}
```

This class is simultaneously responsible for sales data and knows how to use two formatting libraries. When HTML is added, the class must gain another method; when sales rules change, logic may have to be updated across multiple export branches.

Another form of cross-dependency lies on the rendering side:

```java
String ketXuat(BaoCao baoCao) {
    if (baoCao instanceof BaoCaoDoanhThu) {
        // Read fields specific to the sales report.
    } else if (baoCao instanceof BaoCaoTonKho) {
        // Read fields specific to the inventory report.
    }
    // Continue branching by format...
}
```

The renderer no longer works with a shared data contract; it must understand each business type. When a new report type or format is added, the number of combined branches keeps growing.

## Designing Dependency Direction with Bridge

After separating responsibilities, the desired dependency structure takes this form:

```mermaid
classDiagram
    direction LR
    class BaoCao {
        -BoKetXuat boKetXuat
        +xuat()
        #taoDuLieu()
    }
    class BaoCaoDoanhThu
    class BaoCaoTonKho
    class BoKetXuat {
        <<interface>>
        +ketXuat(duLieu)
    }
    class KetXuatCsv
    class KetXuatHtml
    BaoCao <|-- BaoCaoDoanhThu
    BaoCao <|-- BaoCaoTonKho
    BaoCao o--> BoKetXuat : composition
    BoKetXuat <|.. KetXuatCsv
    BoKetXuat <|.. KetXuatHtml
```

The abstraction depends on the `BoKetXuat` contract, not directly on `KetXuatCsv` or `KetXuatHtml`. Rendering classes also receive only `DuLieuBaoCao`; they do not need to know whether the data comes from a sales report or an inventory report.

The dependency diagram can be read by the following rules:

- `BaoCao` knows the `BoKetXuat` interface to delegate rendering work.
- `BaoCaoDoanhThu` and `BaoCaoTonKho` specialize the business data creation part.
- `KetXuatCsv` and `KetXuatHtml` fulfill the same contract and handle only the shared data model.
- The client or composition root decides how to pair a report type with a concrete renderer.

Bridge does not eliminate all dependencies. The abstraction still needs to know the implementation contract to invoke the right operation. What must be avoided is depending directly on concrete classes or letting the two dimensions contain each other's specific rules.

## Java Example: Passing Data Through a Neutral Contract

The example below uses `record`, available since Java 16, to represent report data. The illustrative code returns string results to keep focus on design boundaries; a real PDF implementation could return `byte[]` or write to an output stream.

```java
import java.util.List;

record DuLieuBaoCao(
        String tieuDe,
        List<String> cot,
        List<List<String>> dong) {
}

interface BoKetXuat {
    String ketXuat(DuLieuBaoCao duLieu);
}

abstract class BaoCao {
    private final BoKetXuat boKetXuat;

    protected BaoCao(BoKetXuat boKetXuat) {
        this.boKetXuat = boKetXuat;
    }

    protected abstract DuLieuBaoCao taoDuLieu();

    public final String xuat() {
        return boKetXuat.ketXuat(taoDuLieu());
    }
}

final class BaoCaoDoanhThu extends BaoCao {
    BaoCaoDoanhThu(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Sales",
                List.of("Month", "Revenue"),
                List.of(List.of("01/2026", "120000000")));
    }
}

final class BaoCaoTonKho extends BaoCao {
    BaoCaoTonKho(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Inventory",
                List.of("Item Code", "Quantity"),
                List.of(List.of("SP-01", "35")));
    }
}

final class KetXuatCsv implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder ketQua = new StringBuilder();
        ketQua.append(duLieu.tieuDe()).append('\n');
        ketQua.append(String.join(",", duLieu.cot())).append('\n');
        for (List<String> dong : duLieu.dong()) {
            ketQua.append(String.join(",", dong)).append('\n');
        }
        return ketQua.toString();
    }
}

final class KetXuatHtml implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder html = new StringBuilder("<table><thead><tr>");
        for (String cot : duLieu.cot()) {
            html.append("<th>").append(cot).append("</th>");
        }
        html.append("</tr></thead><tbody>");
        for (List<String> dong : duLieu.dong()) {
            html.append("<tr>");
            for (String o : dong) {
                html.append("<td>").append(o).append("</td>");
            }
            html.append("</tr>");
        }
        return html.append("</tbody></table>").toString();
    }
}
```

Clients can pair both dimensions independently:

```java
BaoCao doanhThuCsv = new BaoCaoDoanhThu(new KetXuatCsv());
BaoCao doanhThuHtml = new BaoCaoDoanhThu(new KetXuatHtml());
BaoCao tonKhoCsv = new BaoCaoTonKho(new KetXuatCsv());

System.out.println(doanhThuCsv.xuat());
System.out.println(doanhThuHtml.xuat());
System.out.println(tonKhoCsv.xuat());
```

When adding `BaoCaoCongNo`, the new class only needs to build data according to the intermediate contract. When adding `KetXuatPdf`, the new implementation only needs to process `DuLieuBaoCao`. The client selects the appropriate pairing at object creation time.

In a real application, you must perform safe escaping for CSV/HTML, handle null values, format numbers and dates, and enforce data size limits. Those details belong to the renderer or the agreed-upon data model; report classes should never be made aware of concrete libraries.

## Step-by-Step Refactoring of Existing Code

When migrating a design with many combined classes to Bridge, proceed in this sequence:

1. **List existing combinations.** Record business types, formats, and the classes currently combining them. Flag duplicated code and branching conditions.
2. **Group changes by reason.** Separate business rules from presentation details, protocols, or infrastructure libraries.
3. **Identify shared data between both sides.** Create an intermediate model containing only the information the implementation needs to complete its task.
4. **Define the implementation interface.** Place the contract at the stable boundary; use neutral data types and clearly define errors, outputs, and resources that need closing.
5. **Extract concrete implementors.** Move CSV, HTML, PDF, or per-mechanism execution logic into separate classes.
6. **Create abstractions and inject implementations.** Move business logic into refined abstractions; pass implementations via constructor or factory.
7. **Move pairing sites to the composition root.** The client or configuration becomes responsible for selecting the business type and concrete implementation.
8. **Re-check for cross-dependencies.** Look for reverse references, `instanceof`, `switch` on report types inside renderers, and formatting libraries inside business classes.

You do not need to refactor everything at once. You can migrate one report type and one format first, verify output behavior, and expand incrementally. During migration, compare old and new outputs to ensure business rules are not unintentionally altered.

## Checking Whether the Two Dimensions Are Truly Independent

After designing, propose several hypothetical changes and identify which classes must be edited:

| Change | Expected Change Location | Cross-Dependency Warning Sign |
|---|---|---|
| Add receivables report type | Add a refined abstraction generating receivables data. | Having to edit every `KetXuat...` to check for type `BaoCaoCongNo`. |
| Add PDF format | Add a concrete PDF implementor. | Having to add `xuatPdf()` to every report class. |
| Change revenue calculation formula | Sales report class or business service. | Having to edit CSV, HTML, and PDF even though the data model did not change. |
| Replace PDF generation library | PDF implementation or dependency configuration. | `BaoCaoDoanhThu` having to import the PDF library. |

Additional review questions you can use:

- Does a concrete implementor need to know the name or type of a specific refined abstraction?
- Does a refined abstraction call constructors or custom methods of a concrete implementor?
- Does the interface contain many methods understood by only a few implementations?
- Does the intermediate model leak format-specific data across the entire business layer?
- When adding a variant on one axis, must a sweep of classes on the other axis be modified?

If answers to these questions reveal coupling, revisit the interface boundary and intermediate model. Do not force every format into one oversized contract: if a capability truly applies to only a subset of implementations, a separate capability interface or explicit conversion step may be needed.

## When Bridge Is Not Needed Yet

Not every pair of choices is a pair of variation dimensions worth splitting. If there is only one report type and two formats that rarely change, a simple rendering interface may be sufficient. If formats are merely algorithmic choices within a single task and no separate abstraction hierarchy is needed, Strategy may be a better fit.

Bridge brings value when both the abstraction and implementation have independent reasons to expand and combining them via inheritance is producing many classes or cross-dependencies. When you identify both axes, keep business logic in the abstraction, keep execution details in the implementation, and place a neutral contract between them, you can evolve each dimension without modifying every combination.
