# Chia sai hai chiều khiến mỗi abstraction phụ thuộc một concrete implementation riêng

Một thiết kế có thể đã khai báo `Implementor` interface nhưng vẫn chưa tách được hai chiều của Bridge. Lỗi thường gặp là mỗi refined abstraction tự chọn hoặc tự tạo một concrete implementation cố định. Khi đó, `SalesReport` luôn dùng HTML renderer, `IncidentReport` luôn dùng PDF renderer; muốn đổi định dạng cho một loại báo cáo phải sửa lớp báo cáo hoặc tạo thêm lớp kết hợp.

Bridge chỉ phát huy tác dụng khi abstraction phụ thuộc vào **hợp đồng Implementor**, còn concrete implementation được nối vào từ bên ngoài. Mỗi refined abstraction có thể làm việc với nhiều concrete implementor tương thích; mỗi concrete implementor có thể phục vụ nhiều refined abstraction. Bài học này chỉ ra dấu hiệu ghép cứng một-một, cách đo ảnh hưởng của nó và cách refactor sang composition cùng constructor injection.

## 1. Nhận diện hai chiều biến thể trước khi viết lớp

Xét một hệ thống xuất báo cáo. Nghiệp vụ cần nhiều loại báo cáo:

- `SalesReport`: báo cáo doanh thu.
- `IncidentReport`: báo cáo sự cố.

Hệ thống cũng cần nhiều cách biểu diễn kết quả:

- `HtmlReportRenderer`: tạo HTML cho giao diện web.
- `MarkdownReportRenderer`: tạo Markdown cho kho tài liệu.
- `PdfReportRenderer`: tạo PDF để phân phối hoặc lưu trữ.

Đây là hai chiều thay đổi có lý do riêng:

| Chiều | Trách nhiệm | Biến thể |
|---|---|---|
| Abstraction | Nội dung và quy tắc nghiệp vụ của báo cáo | Sales, Incident, Inventory, Customer... |
| Implementor | Cách chuyển dữ liệu báo cáo thành đầu ra | HTML, Markdown, PDF... |

Một yêu cầu thêm loại báo cáo mới nên mở rộng chiều Abstraction. Một yêu cầu thêm định dạng mới nên mở rộng chiều Implementor. Nếu mỗi lớp báo cáo khóa cứng một renderer, hai chiều lại phụ thuộc vào nhau dù mã đã có interface.

## 2. Dấu hiệu sai: mỗi refined abstraction tự chọn concrete renderer

Một thiết kế có thể trông như sau:

```java
interface ReportRenderer {
    String render(ReportData data);
}

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = renderer;
    }

    public final String export(ReportData data) {
        return renderer.render(data);
    }
}

final class SalesReport extends Report {
    SalesReport() {
        super(new HtmlReportRenderer()); // Ghép cứng concrete class.
    }
}

final class IncidentReport extends Report {
    IncidentReport() {
        super(new PdfReportRenderer()); // Mỗi abstraction chọn một implementation riêng.
    }
}
```

Ở đây, lớp cơ sở giữ kiểu interface, nhưng refined abstraction vẫn tạo concrete renderer bên trong constructor. Quan hệ một-một đã bị mã hóa vào các lớp con:

- `SalesReport` luôn đi với HTML.
- `IncidentReport` luôn đi với PDF.
- `MarkdownReportRenderer` không thể được ghép vào hai lớp báo cáo này mà không sửa mã hoặc tạo lớp mới.

Đây chưa phải là sự tách biệt hai chiều có ích. Interface chỉ xuất hiện ở một đoạn của cấu trúc, trong khi điểm wiring quan trọng vẫn phụ thuộc concrete class.

Một biến thể ghép cứng khác là khai báo constructor nhận kiểu cụ thể:

```java
final class SalesReport extends Report {
    SalesReport(HtmlReportRenderer renderer) {
        super(renderer);
    }
}
```

Dù renderer được truyền từ ngoài, `SalesReport` vẫn chỉ chấp nhận HTML renderer. Tham số constructor cần có kiểu `ReportRenderer` nếu mọi renderer tuân theo cùng hợp đồng và thực sự tương thích với báo cáo.

## 3. Vì sao ghép cứng làm hai chiều phụ thuộc nhau?

Khi mỗi abstraction chọn concrete implementation, một thay đổi ở chiều Implementor có thể buộc sửa các lớp ở chiều Abstraction. Thêm Markdown không chỉ cần thêm một renderer; nhóm còn phải quyết định báo cáo nào dùng Markdown, tạo lớp kết hợp hoặc sửa constructor của từng refined abstraction.

```mermaid
flowchart TD
    A[SalesReport] --> H[HtmlReportRenderer]
    B[IncidentReport] --> P[PdfReportRenderer]
    C[InventoryReport] --> H2[HtmlReportRenderer]
    NEW[Thêm Markdown] --> CHANGE[Sửa các lớp báo cáo hoặc tạo lớp ghép mới]
    CHANGE --> A
    CHANGE --> B
    CHANGE --> C
```

Các triệu chứng thường thấy:

- Concrete renderer được khởi tạo bằng `new` bên trong refined abstraction.
- Constructor của mỗi abstraction nhận một kiểu renderer cụ thể.
- Một lớp báo cáo có tên hoặc logic gắn với định dạng, chẳng hạn `SalesHtmlReport`.
- Thêm định dạng mới buộc sửa nhiều lớp báo cáo.
- Client phải chọn một lớp kết hợp cụ thể thay vì kết hợp hai biến thể qua cấu hình.
- Factory chứa các nhánh lặp lại cho từng cặp báo cáo–định dạng.

## 4. Cấu trúc đúng: mọi abstraction nhận cùng hợp đồng Implementor

Trong Bridge, lớp `Report` giữ một `ReportRenderer`. Các lớp con chỉ cung cấp dữ liệu nghiệp vụ và chuyển dependency qua constructor. Composition root hoặc factory quyết định concrete renderer nào được gắn vào.

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() RenderedDocument
        #reportData() ReportData
    }
    class SalesReport {
        <<Refined Abstraction>>
    }
    class IncidentReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(data) RenderedDocument
    }
    class HtmlReportRenderer {
        <<Concrete Implementor>>
    }
    class MarkdownReportRenderer {
        <<Concrete Implementor>>
    }
    class PdfReportRenderer {
        <<Concrete Implementor>>
    }
    Report <|-- SalesReport
    Report <|-- IncidentReport
    ReportRenderer <|.. HtmlReportRenderer
    ReportRenderer <|.. MarkdownReportRenderer
    ReportRenderer <|.. PdfReportRenderer
    Report o--> ReportRenderer : constructor injection
```

Điểm khác biệt quan trọng:

1. Trường trong `Report` có kiểu `ReportRenderer`, không phải concrete renderer.
2. Constructor của `SalesReport` và `IncidentReport` nhận `ReportRenderer`.
3. Các lớp con không tạo renderer bằng `new`.
4. Composition root chọn concrete class và truyền vào lúc khởi tạo.
5. Client làm việc với `Report` và không cần biết renderer cụ thể.

## 5. Ví dụ Java hoàn chỉnh sau refactor

Ví dụ sau dùng Java 17. Hai refined abstraction có thể kết hợp với HTML, Markdown hoặc PDF renderer. Phần PDF được biểu diễn bằng đầu ra văn bản minh họa để ví dụ không phụ thuộc thư viện PDF bên ngoài; trong ứng dụng thật, concrete renderer có thể gọi thư viện hoặc dịch vụ tạo PDF.

```java
import java.util.List;
import java.util.Objects;
import java.util.StringJoiner;

public class CorrectBridgeWiringDemo {
    record ReportData(String title, List<String> sections) {
        ReportData {
            Objects.requireNonNull(title, "title");
            sections = List.copyOf(sections);
        }
    }

    record RenderedDocument(String format, String content) {
        RenderedDocument {
            Objects.requireNonNull(format, "format");
            Objects.requireNonNull(content, "content");
        }
    }

    // Implementor: hợp đồng chung mà mọi refined abstraction sử dụng.
    interface ReportRenderer {
        RenderedDocument render(ReportData data);
    }

    // Concrete Implementor 1.
    static final class HtmlReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder html = new StringBuilder("<article><h1>")
                .append(escape(data.title()))
                .append("</h1><ul>");

            for (String section : data.sections()) {
                html.append("<li>").append(escape(section)).append("</li>");
            }

            html.append("</ul></article>");
            return new RenderedDocument("HTML", html.toString());
        }

        private static String escape(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
        }
    }

    // Concrete Implementor 2.
    static final class MarkdownReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder markdown = new StringBuilder("# ")
                .append(data.title()).append("\n\n");

            for (String section : data.sections()) {
                markdown.append("- ").append(section).append('\n');
            }

            return new RenderedDocument("Markdown", markdown.toString());
        }
    }

    // Concrete Implementor 3: mô phỏng nội dung trung gian cho PDF.
    static final class PdfReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringJoiner lines = new StringJoiner(" | ");
            lines.add("TITLE=" + data.title());
            for (String section : data.sections()) {
                lines.add("PARAGRAPH=" + section);
            }
            return new RenderedDocument("PDF-DATA", lines.toString());
        }
    }

    // Abstraction: chỉ biết interface, không biết concrete renderer.
    abstract static class Report {
        private final ReportRenderer renderer;

        protected Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public final RenderedDocument export() {
            return renderer.render(reportData());
        }

        protected abstract ReportData reportData();
    }

    // Refined Abstraction: constructor nhận interface chung.
    static final class SalesReport extends Report {
        private final ReportData data;

        SalesReport(ReportData data, ReportRenderer renderer) {
            super(renderer);
            this.data = Objects.requireNonNull(data, "data");
        }

        @Override
        protected ReportData reportData() {
            return data;
        }
    }

    // Refined Abstraction thứ hai: cũng nhận cùng interface chung.
    static final class IncidentReport extends Report {
        private final ReportData data;

        IncidentReport(ReportData data, ReportRenderer renderer) {
            super(renderer);
            this.data = Objects.requireNonNull(data, "data");
        }

        @Override
        protected ReportData reportData() {
            return data;
        }
    }

    enum ReportKind { SALES, INCIDENT }
    enum OutputFormat { HTML, MARKDOWN, PDF }

    // Composition root: nơi duy nhất ánh xạ lựa chọn sang concrete class.
    static ReportRenderer rendererFor(OutputFormat format) {
        return switch (format) {
            case HTML -> new HtmlReportRenderer();
            case MARKDOWN -> new MarkdownReportRenderer();
            case PDF -> new PdfReportRenderer();
        };
    }

    static Report createReport(
        ReportKind kind, ReportData data, ReportRenderer renderer
    ) {
        return switch (kind) {
            case SALES -> new SalesReport(data, renderer);
            case INCIDENT -> new IncidentReport(data, renderer);
        };
    }

    static void deliver(Report report) {
        RenderedDocument document = report.export();
        System.out.println("Format: " + document.format());
        System.out.println(document.content());
        System.out.println();
    }

    public static void main(String[] args) {
        ReportData salesData = new ReportData(
            "Báo cáo doanh thu",
            List.of("Doanh thu: 250 triệu", "Tăng trưởng: 8%")
        );
        ReportData incidentData = new ReportData(
            "Báo cáo sự cố",
            List.of("Gián đoạn: 12 phút", "Đã khôi phục dịch vụ")
        );

        // Kết hợp chéo: cùng loại báo cáo với các renderer khác nhau.
        Report salesHtml = createReport(
            ReportKind.SALES, salesData, rendererFor(OutputFormat.HTML)
        );
        Report salesMarkdown = createReport(
            ReportKind.SALES, salesData, rendererFor(OutputFormat.MARKDOWN)
        );

        // Kết hợp chéo: cùng renderer phục vụ loại báo cáo khác.
        Report incidentHtml = createReport(
            ReportKind.INCIDENT, incidentData, rendererFor(OutputFormat.HTML)
        );
        Report incidentPdf = createReport(
            ReportKind.INCIDENT, incidentData, rendererFor(OutputFormat.PDF)
        );

        deliver(salesHtml);
        deliver(salesMarkdown);
        deliver(incidentHtml);
        deliver(incidentPdf);
    }
}
```

Lưu mã vào `CorrectBridgeWiringDemo.java`, sau đó biên dịch và chạy:

```bash
javac CorrectBridgeWiringDemo.java
java CorrectBridgeWiringDemo
```

Kết quả thể hiện bốn tổ hợp khác nhau. `SalesReport` dùng được HTML hoặc Markdown; `IncidentReport` dùng được HTML hoặc PDF. Không cần tạo `SalesHtmlReport`, `SalesMarkdownReport`, `IncidentHtmlReport` hay `IncidentPdfReport`.

## 6. So sánh ma trận trước và sau refactor

Với hai loại báo cáo và ba định dạng, các tổ hợp có thể có là:

| Abstraction | HTML | Markdown | PDF |
|---|---|---|---|
| `SalesReport` | `SalesReport + HtmlReportRenderer` | `SalesReport + MarkdownReportRenderer` | `SalesReport + PdfReportRenderer` |
| `IncidentReport` | `IncidentReport + HtmlReportRenderer` | `IncidentReport + MarkdownReportRenderer` | `IncidentReport + PdfReportRenderer` |

Nếu thiết kế khóa cứng một renderer cho mỗi abstraction, bảng có nhiều ô không thể tạo được nếu không sửa lớp hoặc tạo thêm lớp kết hợp. Với Bridge, mỗi ô là một tổ hợp đối tượng được tạo từ hai thành phần độc lập.

```mermaid
flowchart LR
    subgraph A[Chiều Abstraction]
        S[SalesReport]
        I[IncidentReport]
    end
    subgraph B[Chiều Implementor]
        H[HtmlReportRenderer]
        M[MarkdownReportRenderer]
        P[PdfReportRenderer]
    end
    S --> H
    S --> M
    S --> P
    I --> H
    I --> M
    I --> P
```

Không phải mọi ô đều nhất thiết hợp lệ trong mọi sản phẩm. Ví dụ, một loại báo cáo có thể chứa biểu đồ mà một renderer văn bản đơn giản không hỗ trợ. Nếu có ràng buộc capability thật sự, hãy mô hình hóa hợp đồng hoặc factory validation rõ ràng. Đừng mã hóa một cặp cố định chỉ vì hiện tại chưa có yêu cầu kết hợp chéo.

## 7. Đặt wiring ở đúng nơi

Việc chọn concrete implementation phải có một điểm chịu trách nhiệm rõ ràng. Thông thường đó là composition root, factory hoặc cấu hình dependency injection.

| Vị trí | Nên làm gì? | Tránh làm gì? |
|---|---|---|
| Client nghiệp vụ | Yêu cầu một loại báo cáo và gọi `export()`. | Tự tạo renderer và biết chi tiết định dạng nếu không cần. |
| Refined Abstraction | Cung cấp dữ liệu, trạng thái và quy tắc riêng của loại báo cáo. | `new HtmlReportRenderer()` hoặc nhận tham số kiểu `PdfReportRenderer`. |
| Abstraction cơ sở | Giữ `ReportRenderer` và ủy quyền. | Rẽ nhánh theo `instanceof` hoặc tên concrete class. |
| Composition root / factory | Chọn concrete renderer và truyền vào constructor. | Đưa chính sách nghiệp vụ của báo cáo vào factory. |
| Concrete Implementor | Chuyển `ReportData` thành định dạng cụ thể. | Kiểm tra loại báo cáo bằng tên lớp để quyết định nội dung nghiệp vụ. |

Nếu ứng dụng dùng dependency injection framework, cấu hình binding có thể nằm trong module cấu hình. Điều đó vẫn là wiring bên ngoài abstraction. Điểm cốt lõi là các refined abstraction không tự khóa vào concrete renderer.

## 8. Cách refactor từng bước từ ghép cứng sang Bridge

Khi gặp mã hiện tại có mỗi lớp báo cáo gắn với một renderer, có thể refactor theo trình tự:

1. **Tách dữ liệu nghiệp vụ khỏi định dạng.** Xác định dữ liệu chung mà renderer cần nhận, chẳng hạn `ReportData`.
2. **Định nghĩa Implementor interface.** Khai báo thao tác nền tảng như `render(ReportData)` với kiểu đầu vào/đầu ra trung lập.
3. **Cho concrete renderer hiện thực interface.** Di chuyển logic HTML, Markdown hoặc PDF vào đúng lớp renderer.
4. **Đưa composition lên Abstraction.** `Report` giữ một trường `ReportRenderer` và ủy quyền trong `export()`.
5. **Đổi constructor của mọi refined abstraction.** Nhận `ReportRenderer`, kiểm tra `null` và truyền lên constructor cha.
6. **Xóa việc khởi tạo concrete renderer khỏi lớp con.** Không để `new HtmlReportRenderer()` trong `SalesReport` hoặc `IncidentReport`.
7. **Tạo wiring ở composition root.** Chọn renderer dựa trên cấu hình hoặc yêu cầu và truyền vào abstraction.
8. **Thử các kết hợp chéo.** Cùng một abstraction với nhiều renderer; cùng một renderer với nhiều abstraction.
9. **Chạy kiểm thử hồi quy.** Xác nhận nội dung nghiệp vụ và kết quả đầu ra vẫn đúng sau khi di chuyển trách nhiệm.

## 9. Kiểm thử để phát hiện phụ thuộc concrete còn sót lại

Một kiểm thử đơn giản có thể dùng renderer giả để xác nhận mọi refined abstraction đều nhận được implementor qua hợp đồng chung:

```java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public RenderedDocument render(ReportData data) {
        received = data;
        return new RenderedDocument("TEST", "recorded");
    }

    ReportData received() {
        return received;
    }
}
```

Tạo `SalesReport` và `IncidentReport` với `RecordingRenderer`, gọi `export()` và xác nhận đúng dữ liệu được chuyển đến renderer. Nếu constructor của một refined abstraction không nhận được renderer giả vì chỉ chấp nhận `HtmlReportRenderer`, đó là dấu hiệu coupling concrete vẫn còn.

Nên kiểm tra thêm:

- Cùng một refined abstraction có thể dùng ít nhất hai concrete renderer.
- Cùng một concrete renderer có thể phục vụ ít nhất hai refined abstraction.
- Không có nhánh `if`/`switch` theo concrete renderer trong Abstraction.
- Không có lớp kết hợp riêng chỉ để biểu diễn một cặp định dạng–báo cáo.
- Thêm renderer mới không yêu cầu sửa các lớp báo cáo hiện có, ngoại trừ wiring hoặc registry cần thiết.

## 10. Khi nào một cặp cố định vẫn hợp lý?

Không phải mọi ràng buộc giữa abstraction và implementation đều là lỗi. Có trường hợp một loại abstraction thực sự chỉ tương thích với một nhóm implementor. Ví dụ, báo cáo chứa biểu đồ tương tác cần renderer có khả năng xử lý script; renderer in đơn sắc có thể không hỗ trợ.

Hãy phân biệt:

- **Ràng buộc kỹ thuật thật:** hợp đồng hoặc capability không đáp ứng yêu cầu của abstraction. Nên mô hình hóa bằng interface capability, factory validation hoặc kiểu dữ liệu chuyên biệt.
- **Ghép cứng do tiện tay:** lớp con tự tạo concrete renderer vì hiện tại chỉ có một lựa chọn. Đây là coupling có thể tránh bằng injection.
- **Quy tắc sản phẩm:** một loại báo cáo luôn phải xuất qua một kênh do chính sách bảo mật. Nên biểu diễn chính sách lựa chọn ở cấu hình hoặc factory, để không làm lớp nghiệp vụ phụ thuộc concrete renderer.

Nếu tổ hợp được cố định theo yêu cầu sản phẩm, factory có thể chỉ cho phép các cặp hợp lệ. Tuy vậy, abstraction vẫn có thể phụ thuộc vào interface chung và factory chịu trách nhiệm kiểm tra tổ hợp. Không cần đưa tên concrete class vào refined abstraction.

## 11. Những lỗi cần tránh sau refactor

- **Chỉ đổi kiểu trường nhưng không đổi nơi khởi tạo:** trường có kiểu `ReportRenderer`, nhưng lớp con vẫn luôn `new HtmlReportRenderer()`; chiều biến thể vẫn bị khóa.
- **Constructor nhận interface nhưng kiểu tham số ở lớp con vẫn concrete:** `SalesReport(HtmlReportRenderer renderer)` tiếp tục giới hạn tổ hợp.
- **Đưa switch định dạng vào từng abstraction:** mỗi lớp báo cáo lại chọn HTML/PDF; logic lựa chọn bị lặp và coupling vẫn tồn tại.
- **Đưa dữ liệu nghiệp vụ vào renderer:** renderer phải biết `SalesReport` hoặc `IncidentReport`, khiến chiều implementor phụ thuộc chiều abstraction.
- **Dùng một renderer khổng lồ cho mọi định dạng:** giảm số lớp nhưng gom nhiều lý do thay đổi vào cùng một concrete class.
- **Tạo factory chứa toàn bộ logic nghiệp vụ:** factory chỉ nên lắp ghép đối tượng và kiểm tra cấu hình; quy tắc nội dung thuộc abstraction.
- **Bỏ qua tính tương thích thật:** không phải mọi renderer đều có thể hỗ trợ mọi loại nội dung; cần mô hình hóa capability nếu hợp đồng chung không đủ.

## 12. Checklist đánh giá hai chiều đã được tách đúng chưa

1. Abstraction có giữ một trường kiểu Implementor interface không?
2. Các refined abstraction có nhận interface đó qua constructor không?
3. Có lớp con nào tự tạo hoặc yêu cầu một concrete implementation cụ thể không?
4. Có thể thay renderer mà không sửa lớp báo cáo không?
5. Có thể thêm loại báo cáo mà không sửa renderer hiện có không?
6. Cùng một renderer có thể phục vụ nhiều loại báo cáo không?
7. Wiring concrete implementation nằm ở composition root hoặc factory không?
8. Các ràng buộc tương thích được mô tả rõ bằng capability hoặc validation không?
9. Client có tránh phụ thuộc vào concrete renderer không?
10. Bộ kiểm thử có bao phủ các tổ hợp chéo quan trọng không?

## 13. Ghi nhớ

- Có Implementor interface nhưng mỗi refined abstraction vẫn tự tạo concrete implementation thì hai chiều chưa được tách đúng.
- Constructor của refined abstraction nên nhận interface chung nếu các concrete implementor đều đáp ứng hợp đồng.
- Abstraction giữ implementor qua composition; composition root hoặc factory chọn concrete class.
- Kiểm tra thiết kế bằng khả năng kết hợp chéo: một abstraction dùng nhiều implementor và một implementor phục vụ nhiều abstraction.
- Ràng buộc tương thích thật cần được mô hình hóa rõ; không nên dùng coupling concrete chỉ vì một lựa chọn hiện tại.
- Refactor thành công khi thay đổi ở một chiều không buộc sửa các lớp thuộc chiều còn lại nếu hợp đồng chung vẫn đáp ứng yêu cầu.
