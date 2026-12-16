# Combining Multiple Implementation Operations to Create a High-Level Behavior

## From One Business Request to Multiple Implementation Operations

In Bridge, the client typically invokes a single business-meaningful operation on the **Abstraction**. To complete that operation, the Abstraction may coordinate multiple smaller operations declared by the **Implementor**. The Implementor defines the contract for how things are executed; the Concrete Implementor realizes each operation for a specific format, platform, or provider.

For example, a client wants to export a revenue report. The client only needs to call `xuat()` once. Internally, the Abstraction may sequentially ask the Implementor to:

1. Start the document and write the title.
2. Start a table with the list of columns.
3. Write each data row.
4. Write the summary row.
5. Close the table and finish the document.

One Concrete Implementor can convert those operations into CSV; another Concrete Implementor can generate HTML. The client still calls the same `xuat()` API, and the Abstraction still coordinates the same business process.

This is a key collaboration point: **a single high-level behavior on the Abstraction side is composed from a sequence of calls to multiple operations on the Implementor side**. The Abstraction decides what work needs to be done and the business order; the Concrete Implementor decides how each operation is represented.

## Structure and Participating Roles

```mermaid
classDiagram
    class BaoCaoDoanhThu {
        -BoTrinhBayBaoCao boTrinhBay
        +xuat(duLieu) String
    }
    class BoTrinhBayBaoCao {
        <<interface>>
        +batDau(tieuDe)
        +batDauBang(cot)
        +ghiDong(cacO)
        +ketThucBang()
        +ketThuc() String
    }
    class TrinhBayCsv
    class TrinhBayHtml

    BaoCaoDoanhThu --> BoTrinhBayBaoCao : delegates multiple operations
    BoTrinhBayBaoCao <|.. TrinhBayCsv
    BoTrinhBayBaoCao <|.. TrinhBayHtml
```

| Role | Responsibility in the Example |
|---|---|
| Client | Selects the report and presentation format, then calls `xuat()` to receive the result. |
| Abstraction (`BaoCaoDoanhThu`) | Coordinates the report export workflow: title, table, each row, and total revenue. |
| Implementor (`BoTrinhBayBaoCao`) | Declares the presentation operations required by the report workflow. |
| Concrete Implementor (`TrinhBayCsv`, `TrinhBayHtml`) | Converts each operation into CSV or HTML content. |

The Abstraction holds a reference to the `BoTrinhBayBaoCao` interface. It does not need to know how to create HTML tags or how to escape commas in CSV. Conversely, the Concrete Implementor does not need to know the rules for calculating total revenue or why the report has certain columns; it simply fulfills the presentation contract.

## Collaboration Sequence

A single call to `xuat()` triggers an ordered sequence of calls. The Abstraction starts the export session, sends the table structure, iterates over the data, and ends the session. The operations may differ in detail across Concrete Implementors, but their semantics remain stable according to the contract.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as BaoCaoDoanhThu (Abstraction)
    participant I as BoTrinhBayBaoCao (Implementor)
    participant F as TrinhBayCsv or TrinhBayHtml

    C->>A: xuat(duLieu)
    A->>I: batDau(tieuDe)
    I->>F: create opening section
    A->>I: batDauBang(cot)
    I->>F: create table header
    loop Each data row
        A->>I: ghiDong(cacO)
        I->>F: format a row
    end
    A->>I: ghiDong(dongTong)
    I->>F: format summary row
    A->>I: ketThucBang()
    I->>F: close table
    A->>I: ketThuc()
    I-->>A: report content
    A-->>C: export result
```

The order above belongs to the report workflow. How a row is written belongs to the Implementor. For example, `TrinhBayHtml` generates `<tr>` and `<td>`, whereas `TrinhBayCsv` writes comma-separated fields. The Abstraction does not have to write two separate workflows for the two formats.

## Java Example: Exporting a Revenue Report as CSV or HTML

The following example groups the types into an outer class so it can be saved as `BridgeCollaborationDemo.java`. The program requires Java 9 or later because it uses `List.of()`.

```java
import java.util.List;
import java.util.Objects;

public class BridgeCollaborationDemo {
    // Implementor: set of low-level presentation operations.
    interface BoTrinhBayBaoCao {
        void batDau(String tieuDe);
        void batDauBang(List<String> cacCot);
        void ghiDong(List<String> cacO);
        void ketThucBang();
        String ketThuc();
    }

    // Concrete Implementor: converts operations into CSV.
    static final class TrinhBayCsv implements BoTrinhBayBaoCao {
        private final StringBuilder noiDung = new StringBuilder();

        @Override
        public void batDau(String tieuDe) {
            noiDung.setLength(0);
            // Comment line keeps the title at the top of the CSV file.
            noiDung.append("# ")
                    .append(tieuDe.replace("\r", " ").replace("\n", " "))
                    .append('\n');
        }

        @Override
        public void batDauBang(List<String> cacCot) {
            ghiDong(cacCot);
        }

        @Override
        public void ghiDong(List<String> cacO) {
            for (int i = 0; i < cacO.size(); i++) {
                if (i > 0) {
                    noiDung.append(',');
                }
                noiDung.append(escapeCsv(cacO.get(i)));
            }
            noiDung.append('\n');
        }

        @Override
        public void ketThucBang() {
            // CSV has no closing table tag.
        }

        @Override
        public String ketThuc() {
            return noiDung.toString();
        }

        private String escapeCsv(String giaTri) {
            String value = giaTri == null ? "" : giaTri;
            boolean canBao = value.contains(",") || value.contains("\"")
                    || value.contains("\n") || value.contains("\r");
            if (!canBao) {
                return value;
            }
            return "\"" + value.replace("\"", "\"\"") + "\"";
        }
    }

    // Concrete Implementor: converts operations into HTML.
    static final class TrinhBayHtml implements BoTrinhBayBaoCao {
        private final StringBuilder noiDung = new StringBuilder();

        @Override
        public void batDau(String tieuDe) {
            noiDung.setLength(0);
            noiDung.append("<!doctype html><html><body><h1>")
                    .append(escapeHtml(tieuDe))
                    .append("</h1>");
        }

        @Override
        public void batDauBang(List<String> cacCot) {
            noiDung.append("<table><thead><tr>");
            for (String cot : cacCot) {
                noiDung.append("<th>")
                        .append(escapeHtml(cot))
                        .append("</th>");
            }
            noiDung.append("</tr></thead><tbody>");
        }

        @Override
        public void ghiDong(List<String> cacO) {
            noiDung.append("<tr>");
            for (String o : cacO) {
                noiDung.append("<td>")
                        .append(escapeHtml(o))
                        .append("</td>");
            }
            noiDung.append("</tr>");
        }

        @Override
        public void ketThucBang() {
            noiDung.append("</tbody></table>");
        }

        @Override
        public String ketThuc() {
            noiDung.append("</body></html>");
            return noiDung.toString();
        }

        private String escapeHtml(String value) {
            if (value == null) {
                return "";
            }
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;")
                    .replace("'", "&#39;");
        }
    }

    static final class DongDoanhThu {
        private final String ngay;
        private final String sanPham;
        private final long doanhThu;

        DongDoanhThu(String ngay, String sanPham, long doanhThu) {
            this.ngay = Objects.requireNonNull(ngay, "ngay");
            this.sanPham = Objects.requireNonNull(sanPham, "sanPham");
            this.doanhThu = doanhThu;
        }
    }

    // Abstraction: coordinates multiple operations to export a complete report.
    static final class BaoCaoDoanhThu {
        private final BoTrinhBayBaoCao boTrinhBay;

        BaoCaoDoanhThu(BoTrinhBayBaoCao boTrinhBay) {
            this.boTrinhBay = Objects.requireNonNull(boTrinhBay, "boTrinhBay");
        }

        public String xuat(List<DongDoanhThu> duLieu) {
            Objects.requireNonNull(duLieu, "duLieu");

            boTrinhBay.batDau("Revenue Report");
            boTrinhBay.batDauBang(List.of("Date", "Product", "Revenue"));

            long tongDoanhThu = 0;
            for (DongDoanhThu dong : duLieu) {
                boTrinhBay.ghiDong(List.of(
                        dong.ngay,
                        dong.sanPham,
                        Long.toString(dong.doanhThu)));
                tongDoanhThu += dong.doanhThu;
            }

            boTrinhBay.ghiDong(List.of(
                    "", "Total Revenue", Long.toString(tongDoanhThu)));
            boTrinhBay.ketThucBang();
            return boTrinhBay.ketThuc();
        }
    }

    public static void main(String[] args) {
        List<DongDoanhThu> duLieu = List.of(
                new DongDoanhThu("2026-12-01", "Book", 120000),
                new DongDoanhThu("2026-12-02", "Pen", 30000));

        BaoCaoDoanhThu baoCaoCsv =
                new BaoCaoDoanhThu(new TrinhBayCsv());
        System.out.println(baoCaoCsv.xuat(duLieu));

        BaoCaoDoanhThu baoCaoHtml =
                new BaoCaoDoanhThu(new TrinhBayHtml());
        System.out.println(baoCaoHtml.xuat(duLieu));
    }
}
```

### Reading the Call Flow in Code

The client creates `BaoCaoDoanhThu` with a Concrete Implementor and then calls `xuat(duLieu)`. Inside this method, the Abstraction combines the operations in sequence:

- `batDau()` initializes the report content.
- `batDauBang()` sends the column structure.
- `ghiDong()` is called multiple times for the data rows and the total row.
- `ketThucBang()` signals that the table data section is complete.
- `ketThuc()` finalizes the formatting and returns the content.

With `TrinhBayCsv`, the calls produce a comment header and CSV rows. With `TrinhBayHtml`, the same calls produce an HTML heading, table header, rows, and closing tags. The summation logic and section ordering do not need to be rewritten for each format.

For example, the CSV output looks like this:

```text
# Revenue Report
Date,Product,Revenue
2026-12-01,Book,120000
2026-12-02,Pen,30000
,Total Revenue,150000
```

The HTML output contains the same data but is represented using `<h1>`, `<table>`, `<tr>`, `<th>`, and `<td>` elements. The Implementor is responsible for escaping special characters appropriately for its format.

## What Belongs to Abstraction and What Belongs to Implementor?

To keep the collaboration flow clear, responsibilities should be divided according to the meaning of each decision.

| Decision or Task | Side That Should Be Responsible | Reason |
|---|---|---|
| Which sections the report contains | Abstraction | This is the business structure of the report. |
| Order of title, table, data, and summary | Abstraction | This is the workflow creating the high-level behavior. |
| Which data goes into each row | Abstraction | The Abstraction understands the data model and business rules. |
| Using commas, quotes, or HTML tags | Concrete Implementor | These are details of the output format. |
| Escaping special characters | Concrete Implementor | Escaping rules depend on the format. |
| How to open and close the table structure | Concrete Implementor | CSV and HTML represent structure differently. |

If `BaoCaoDoanhThu` concatenates HTML strings itself or escapes CSV itself, it has become dependent on a Concrete Implementor. If `TrinhBayHtml` calculates total revenue itself or decides which columns the report needs, business logic has been pushed down to the implementation side. Both situations tightly couple the two dimensions of change together.

## Adding Operations or Adding Concrete Implementors

When a new format is needed, such as Markdown, you can create `TrinhBayMarkdown` implementing the operations of `BoTrinhBayBaoCao`. `BaoCaoDoanhThu` continues using the same `xuat()` workflow if the current contract is already expressive enough to represent the report.

When the business needs an additional common presentation operation, such as `ghiChu(String noiDung)`, changing the Implementor interface will affect every Concrete Implementor. Therefore, only add an operation when it reflects a common capability that the Abstraction genuinely needs. After extending the contract, update the implementation classes and recheck the call order.

A workflow can call multiple Implementor operations, but the interface should not be turned into an overly granular command list or serve only one format. Each operation should have a stable meaning across all Concrete Implementors. If an operation only makes sense for HTML, it likely does not belong in the shared Bridge contract.

## Managing State and Errors in the Call Sequence

The Implementors in the example hold a `StringBuilder`, so they are stateful throughout an export session. `batDau()` resets the buffer before generating a new report. If a single instance is used concurrently by multiple threads, content from different sessions can interleave; in that case, create a separate instance per export or design a thread-safe Implementor.

In real systems, operations may write files, call remote services, or open resources. If a call mid-sequence fails, the workflow needs to define how to cancel or clean up the open session. You can extend the contract with a `huy()` operation or use a session object with `close()` to ensure resources are released. Do not assume that `ketThuc()` will always be called if an earlier operation throws an exception.

The Abstraction also needs to determine which errors are business errors and which are infrastructure errors. For example, invalid revenue data can be validated before starting the export; file-write errors or network errors are usually reported upward by the Concrete Implementor for the caller to handle according to an appropriate policy.

## Common Design Mistakes

- **Letting the Client call each presentation operation:** the client has to know the order of starting, writing rows, and finishing. The high-level workflow is then scattered away from the Abstraction.
- **Letting the Concrete Implementor decide the business workflow:** the CSV or HTML formatter should not decide how to calculate total revenue.
- **Letting the Abstraction build format-specific strings:** directly concatenating HTML tags or CSV delimiters makes the Abstraction depend on a single implementation approach.
- **An overly specific contract:** an interface containing operations understood by only one Concrete Implementor forces other implementations to create dummy behavior or throw unnecessary exceptions.
- **Ignoring the session lifecycle:** failing to define how to finish or cancel when a sequence of operations fails can leak resources or leave partial output behind.

## Key Takeaways

In Bridge, the Abstraction can turn multiple Implementor operations into a single high-level behavior meaningful to the client. The Abstraction decides the workflow and business data; the Implementor defines the contract for the operations; the Concrete Implementor translates each operation into a concrete execution. When this boundary is clear, the same business workflow can use multiple implementations without duplicating the processing flow.
