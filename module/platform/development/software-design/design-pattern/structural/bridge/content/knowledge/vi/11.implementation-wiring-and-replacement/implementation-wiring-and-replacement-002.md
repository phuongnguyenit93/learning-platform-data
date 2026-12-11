# Ưu tiên constructor injection khi tổ hợp được cố định theo vòng đời đối tượng

Trong Bridge, abstraction giữ một implementor để ủy quyền phần việc triển khai. Nếu loại implementor được quyết định khi tạo đối tượng và không cần đổi trong suốt vòng đời của abstraction, hãy ưu tiên **constructor injection**. Constructor nhận hợp đồng implementor, kiểm tra dependency hợp lệ và lưu nó trong trường `final`. Đối tượng sau khi khởi tạo có một cấu hình rõ ràng, không đi qua trạng thái tạm thời thiếu implementor.

Việc chọn concrete implementor nên diễn ra ở composition root hoặc factory của ứng dụng. Client nghiệp vụ tiếp tục dùng API của abstraction; abstraction không tự tạo `HtmlRenderer`, `PdfRenderer` hay một lớp cụ thể nào. Bài học này trình bày cách nối các đối tượng ở thời điểm khởi tạo, cách thay implementation bằng cách tạo tổ hợp mới, và khi nào cần một cơ chế thay thế khác.

## 1. Vì sao constructor injection phù hợp với Bridge?

Giả sử ứng dụng có các loại báo cáo như báo cáo doanh thu và báo cáo sự cố. Người dùng có thể xuất báo cáo thành HTML hoặc Markdown. Hai chiều biến thể là:

- **Abstraction:** loại báo cáo và hành vi nghiệp vụ mà client sử dụng, chẳng hạn `SalesReport` và `IncidentReport`.
- **Implementor:** cách kết xuất dữ liệu báo cáo, chẳng hạn `HtmlReportRenderer` và `MarkdownReportRenderer`.

Nếu một báo cáo đã được tạo để xuất HTML trong suốt vòng đời của nó, implementor có thể được truyền vào constructor và giữ cố định. Cấu trúc đối tượng sẽ như sau:

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() RenderedDocument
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
    Report <|-- SalesReport
    Report <|-- IncidentReport
    ReportRenderer <|.. HtmlReportRenderer
    ReportRenderer <|.. MarkdownReportRenderer
    Report *--> ReportRenderer : constructor injection
```

`Report` biết hợp đồng `ReportRenderer`. Nó không cần biết lớp cụ thể nào được chọn. Quan hệ composition được thiết lập khi constructor chạy và tồn tại theo vòng đời của đối tượng báo cáo.

## 2. Constructor injection bảo vệ điều gì?

Hãy xem ba cách gắn implementor:

```java
// Gắn dependency khi tạo đối tượng.
Report report = new SalesReport(data, new HtmlReportRenderer());

// Gắn dependency sau khi tạo đối tượng.
SalesReport report = new SalesReport(data);
report.setRenderer(new HtmlReportRenderer());

// Tự tạo dependency bên trong abstraction.
class SalesReport {
    private final ReportRenderer renderer = new HtmlReportRenderer();
}
```

Cách đầu tiên làm rõ ngay khi đọc lời gọi khởi tạo rằng báo cáo cần một renderer. Constructor có thể từ chối `null`, còn trường `final` đảm bảo tham chiếu không bị gán lại sau khi đối tượng được tạo. Client không thể vô tình gọi `export()` trên một báo cáo chưa được cấu hình.

Cách thứ hai tạo ra một khoảng thời gian mà đối tượng đã tồn tại nhưng chưa có renderer. Nếu một đường chạy quên gọi setter, lỗi chỉ xuất hiện muộn hơn khi `export()` được gọi. Setter cũng tạo khả năng thay implementor ở bất kỳ thời điểm nào, kéo theo câu hỏi về đồng thời và tính nhất quán của mỗi lần xuất.

Cách thứ ba khóa abstraction vào một concrete implementor. Muốn đổi sang Markdown, lớp `SalesReport` phải sửa hoặc có nhánh điều kiện theo định dạng. Việc lựa chọn implementation đã bị đặt vào sai phía của Bridge.

| Cách gắn dependency | Phù hợp khi | Hệ quả cần cân nhắc |
|---|---|---|
| Constructor injection | Implementor là dependency bắt buộc và cố định theo vòng đời đối tượng. | Cấu hình rõ, có thể dùng trường `final`, đối tượng hợp lệ ngay sau khi khởi tạo. |
| Setter hoặc phương thức thay thế | Thay implementor sau khi tạo là một yêu cầu thực sự của vòng đời. | Phải quản lý trạng thái cấu hình, thời điểm đổi và truy cập đồng thời. |
| Method parameter | Mỗi thao tác có thể cần một implementor khác nhau. | Dependency thuộc về từng lần gọi thay vì thuộc vòng đời của abstraction. |
| Factory hoặc provider | Việc chọn hoặc tạo implementor cần trì hoãn, hoặc phụ thuộc vào từng yêu cầu. | Cần xác định rõ ai sở hữu vòng đời và thời điểm tạo concrete object. |

Constructor injection không phải quy tắc cứng cho mọi Bridge. Nó là lựa chọn mặc định tốt khi implementor là thành phần bắt buộc và tổ hợp không đổi trong vòng đời đối tượng.

## 3. Chọn concrete implementor ở composition root

Composition root là nơi ứng dụng lắp ghép các đối tượng cụ thể. Đây có thể là `main`, một factory, cấu hình dependency injection hoặc tầng khởi tạo của framework. Nơi này được phép biết cả abstraction lẫn concrete implementor vì nhiệm vụ của nó là tạo tổ hợp.

```mermaid
flowchart TD
    CFG[Application configuration] --> ROOT[Composition root / factory]
    ROOT -->|chọn loại báo cáo| ABS[SalesReport]
    ROOT -->|truyền dependency qua constructor| IMPL[HtmlReportRenderer hoặc MarkdownReportRenderer]
    ABS --> API[Report API: export()]
    API --> IMPL
    CLIENT[Client nghiệp vụ] --> API
```

Client chỉ nhận `Report` hoặc một lớp con cụ thể nếu nó cần hành vi riêng. Nó không phải tự tìm renderer và không cần import package của renderer. Khi muốn đổi định dạng, composition root tạo một tổ hợp khác bằng cùng dữ liệu nghiệp vụ và một implementor khác.

Factory có thể tập trung lựa chọn concrete class:

```java
enum ReportFormat {
    HTML,
    MARKDOWN
}

static ReportRenderer rendererFor(ReportFormat format) {
    return switch (format) {
        case HTML -> new HtmlReportRenderer();
        case MARKDOWN -> new MarkdownReportRenderer();
    };
}
```

`Report` không cần chứa `switch` theo định dạng. Factory biết các lớp cụ thể; abstraction chỉ biết interface implementor.

## 4. Ví dụ Java hoàn chỉnh

Đoạn mã dưới đây dùng Java 17. Một đối tượng `Report` nhận renderer qua constructor, lưu tham chiếu trong trường `final` và sử dụng nó mỗi khi client gọi `export()`. Cùng một dữ liệu báo cáo có thể được kết xuất thành HTML hoặc Markdown bằng cách tạo hai tổ hợp đối tượng độc lập.

```java
import java.util.List;
import java.util.Objects;

public class ConstructorInjectionBridgeDemo {
    record ReportData(String title, List<String> sections) {
        ReportData {
            Objects.requireNonNull(title, "title");
            sections = List.copyOf(sections);
        }
    }

    record RenderedDocument(String mediaType, String content) {
        RenderedDocument {
            Objects.requireNonNull(mediaType, "mediaType");
            Objects.requireNonNull(content, "content");
        }
    }

    // Implementor: hợp đồng kết xuất độc lập với định dạng.
    interface ReportRenderer {
        RenderedDocument render(ReportData data);
    }

    // Concrete Implementor: tạo HTML.
    static final class HtmlReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder html = new StringBuilder("<article>\n  <h1>")
                .append(escapeHtml(data.title()))
                .append("</h1>\n  <ul>\n");

            for (String section : data.sections()) {
                html.append("    <li>")
                    .append(escapeHtml(section))
                    .append("</li>\n");
            }

            html.append("  </ul>\n</article>");
            return new RenderedDocument("text/html", html.toString());
        }

        private static String escapeHtml(String value) {
            return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
        }
    }

    // Concrete Implementor: tạo Markdown.
    static final class MarkdownReportRenderer implements ReportRenderer {
        @Override
        public RenderedDocument render(ReportData data) {
            StringBuilder markdown = new StringBuilder("# ")
                .append(data.title())
                .append("\n\n");

            for (String section : data.sections()) {
                markdown.append("- ")
                    .append(section)
                    .append("\n");
            }

            return new RenderedDocument("text/markdown", markdown.toString());
        }
    }

    // Abstraction: giữ implementor cố định trong vòng đời đối tượng.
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

    // Refined Abstraction: dữ liệu nghiệp vụ của báo cáo doanh thu.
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

    // Refined Abstraction: dữ liệu nghiệp vụ của báo cáo sự cố.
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

    enum ReportFormat { HTML, MARKDOWN }

    // Composition root: nơi duy nhất cần biết các concrete renderer.
    static ReportRenderer rendererFor(ReportFormat format) {
        return switch (format) {
            case HTML -> new HtmlReportRenderer();
            case MARKDOWN -> new MarkdownReportRenderer();
        };
    }

    static Report createSalesReport(ReportData data, ReportFormat format) {
        return new SalesReport(data, rendererFor(format));
    }

    // Client chỉ làm việc với Abstraction.
    static void deliver(Report report) {
        RenderedDocument document = report.export();
        System.out.println("Content type: " + document.mediaType());
        System.out.println(document.content());
        System.out.println();
    }

    public static void main(String[] args) {
        ReportData salesData = new ReportData(
            "Báo cáo doanh thu tháng 12",
            List.of(
                "Doanh thu: 250 triệu đồng",
                "Tăng trưởng: 8%"
            )
        );

        // Hai đối tượng có cùng dữ liệu nhưng implementor cố định khác nhau.
        Report htmlSales = createSalesReport(salesData, ReportFormat.HTML);
        Report markdownSales = createSalesReport(salesData, ReportFormat.MARKDOWN);

        deliver(htmlSales);
        deliver(markdownSales);

        ReportData incidentData = new ReportData(
            "Báo cáo sự cố",
            List.of(
                "Dịch vụ gián đoạn trong 12 phút",
                "Nguyên nhân: dịch vụ phụ thuộc phản hồi chậm"
            )
        );
        Report htmlIncident = new IncidentReport(
            incidentData,
            rendererFor(ReportFormat.HTML)
        );
        deliver(htmlIncident);
    }
}
```

Lưu mã vào `ConstructorInjectionBridgeDemo.java`, sau đó biên dịch và chạy:

```bash
javac ConstructorInjectionBridgeDemo.java
java ConstructorInjectionBridgeDemo
```

Kết quả cho thấy `htmlSales` trả về `text/html`, còn `markdownSales` trả về `text/markdown`. Cả hai đều được truyền vào cùng hàm `deliver(Report report)`. Client chỉ gọi `export()`; lựa chọn renderer đã được thực hiện khi factory tạo đối tượng.

## 5. Đọc lại luồng wiring và lời gọi

Với `createSalesReport(salesData, ReportFormat.HTML)`, trình tự là:

1. Client hoặc tầng ứng dụng yêu cầu tạo báo cáo với định dạng HTML.
2. Composition root gọi `rendererFor(HTML)` và tạo `HtmlReportRenderer`.
3. Factory truyền renderer cùng dữ liệu vào constructor `SalesReport`.
4. Constructor lớp con gọi `super(renderer)`. `Report` kiểm tra dependency không null và lưu tham chiếu vào trường `final`.
5. Đối tượng `SalesReport` hoàn tất khởi tạo với dữ liệu nghiệp vụ và implementor đã được gắn.
6. Khi client gọi `export()`, `Report` lấy dữ liệu từ refined abstraction và ủy quyền `render(data)` cho implementor đã nhận.
7. `HtmlReportRenderer` trả `RenderedDocument`; `Report` trả kết quả đó về client.

```mermaid
sequenceDiagram
    participant Client
    participant Root as CompositionRoot
    participant Report as SalesReport
    participant Renderer as HtmlReportRenderer
    Client->>Root: createSalesReport(data, HTML)
    Root->>Renderer: new HtmlReportRenderer()
    Root->>Report: new SalesReport(data, renderer)
    Report->>Report: kiểm tra và lưu final renderer
    Report-->>Root: Report đã cấu hình
    Root-->>Client: Report
    Client->>Report: export()
    Report->>Report: reportData()
    Report->>Renderer: render(data)
    Renderer-->>Report: RenderedDocument
    Report-->>Client: RenderedDocument
```

Lựa chọn concrete implementor diễn ra trước lời gọi nghiệp vụ. Trong suốt vòng đời, `SalesReport` không cần kiểm tra định dạng và không cần thay đổi tham chiếu renderer.

## 6. Thay implementation khi cấu hình cố định

Khi implementor được cố định theo vòng đời đối tượng, “thay implementation” có nghĩa là tạo một tổ hợp mới với implementor khác. Ta có thể dùng lại dữ liệu nghiệp vụ bất biến và tạo báo cáo thứ hai:

```java
Report htmlVersion = new SalesReport(data, new HtmlReportRenderer());
Report markdownVersion = new SalesReport(data, new MarkdownReportRenderer());
```

Hai đối tượng cùng đại diện cho một loại báo cáo và cùng dữ liệu, nhưng có cấu hình triển khai riêng. Đối tượng cũ tiếp tục giữ HTML renderer; đối tượng mới giữ Markdown renderer. Không có thời điểm nào một đối tượng đang tồn tại bị đặt vào trạng thái thiếu hoặc đổi renderer giữa một lần xuất.

```mermaid
flowchart LR
    DATA[ReportData bất biến] --> A[SalesReport A]
    DATA --> B[SalesReport B]
    A --> H[HtmlReportRenderer]
    B --> M[MarkdownReportRenderer]
    A --> OUT1[HTML]
    B --> OUT2[Markdown]
```

Cách này hữu ích khi:

- Định dạng đầu ra được chọn khi tạo báo cáo hoặc khi bắt đầu một tác vụ.
- Một báo cáo đã đưa vào hàng đợi phải giữ nguyên cấu hình cho đến khi xử lý xong.
- Các tác vụ chạy đồng thời cần các implementor độc lập hoặc có vòng đời riêng.
- Muốn tái tạo một kết quả bằng cách lưu lại dữ liệu cùng cấu hình renderer đã chọn.

Không nhất thiết phải tạo một `Report` mới nếu chỉ cần gọi renderer trên dữ liệu. Nhưng khi abstraction có trạng thái và vòng đời riêng, tạo tổ hợp mới giúp ranh giới cấu hình rõ ràng và dễ kiểm thử.

## 7. Khi nào không nên cố định implementor trong constructor?

Constructor injection phù hợp khi dependency là bắt buộc và ổn định. Một số yêu cầu khác có thể cần cách wiring khác:

| Yêu cầu thực tế | Cách cân nhắc | Lý do |
|---|---|---|
| Mỗi đối tượng luôn dùng một renderer | Constructor injection với trường `final` | Dependency là một phần bất biến của cấu hình đối tượng. |
| Client chọn định dạng khác nhau cho từng lần xuất | Tạo đối tượng báo cáo theo từng định dạng, hoặc truyền một collaborator theo từng thao tác nếu đó là ngữ nghĩa API | Lựa chọn thuộc về lần xuất, không nhất thiết thuộc vòng đời báo cáo. |
| Hệ thống phải đổi renderer của cùng một đối tượng đang sống | Phương thức thay thế có kiểm soát hoặc một tham chiếu cấu hình có thể thay đổi | Yêu cầu thực sự bao gồm tái cấu hình trong vòng đời. |
| Chỉ biết concrete implementor khi xử lý yêu cầu | Factory/provider hoặc registry | Có thể trì hoãn việc chọn và tạo implementation đến đúng thời điểm. |
| Dependency tùy chọn và có mặc định hợp lệ | Setter hoặc factory method có chủ đích | Chỉ dùng khi đối tượng vẫn hợp lệ trước khi cấu hình tùy chọn được gắn. |

Nếu phải thay renderer của cùng một đối tượng, cần xác định rõ:

- Thay đổi có được phép trong khi một thao tác `export()` đang chạy không?
- Các lời gọi đồng thời phải dùng renderer cũ hay mới?
- Renderer có trạng thái riêng, cache hoặc tài nguyên cần đóng không?
- Trạng thái trong abstraction có phụ thuộc renderer cũ không?
- Có cần lưu lịch sử cấu hình để tái hiện kết quả không?

Một setter đơn giản có thể đủ cho một ứng dụng đơn luồng với thao tác thay đổi được kiểm soát. Trong ứng dụng đa luồng, phải bảo đảm mỗi thao tác dùng một implementor nhất quán và vòng đời của implementation cũ không kết thúc khi vẫn còn lời gọi đang sử dụng nó. Không thêm cơ chế đồng bộ phức tạp nếu sản phẩm không có yêu cầu thay đổi runtime.

## 8. Kiểm thử abstraction bằng constructor injection

Vì abstraction phụ thuộc vào interface, kiểm thử có thể truyền một implementor giả để xác nhận dữ liệu được ủy quyền chính xác. Không cần tạo file HTML hoặc Markdown thật để kiểm tra chính sách của `Report`.

Ví dụ một renderer giả:

```java
static final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public RenderedDocument render(ReportData data) {
        received = data;
        return new RenderedDocument("text/plain", "rendered: " + data.title());
    }

    ReportData received() {
        return received;
    }
}
```

Trong unit test, tạo `SalesReport` bằng `RecordingRenderer`, gọi `export()`, rồi xác nhận:

- Renderer giả đã nhận đúng `ReportData`.
- Kết quả từ renderer được trả lại cho client.
- Truyền `null` vào constructor bị từ chối ngay khi khởi tạo.
- Client chỉ cần tham chiếu kiểu `Report`, không cần biết `RecordingRenderer` hoặc concrete renderer sản phẩm.

Constructor injection cũng giúp mỗi test tạo một tổ hợp riêng. Các test không phải sửa trạng thái dùng chung bằng setter trước mỗi lần chạy, nhờ vậy giảm nguy cơ phụ thuộc thứ tự test.

## 9. Những lỗi wiring thường gặp

- **Tạo renderer bên trong abstraction:** làm abstraction phụ thuộc concrete class và khó thay implementation.
- **Cho phép dependency bắt buộc bị bỏ trống:** đối tượng có thể được tạo nhưng không thể thực hiện API hợp lệ.
- **Dùng setter cho dependency bất biến:** làm tăng trạng thái và đường đi có thể xảy ra mà không mang lại lợi ích cho yêu cầu.
- **Đưa lựa chọn concrete class vào client nghiệp vụ:** nhiều nơi phải biết định dạng và tự khởi tạo renderer, gây lặp cấu hình.
- **Nhầm trường `final` với đối tượng bất biến hoàn toàn:** `final` chỉ cố định tham chiếu. Nếu renderer có trạng thái nội bộ, vẫn cần quản lý thread-safety và vòng đời tài nguyên.
- **Tái sử dụng renderer có trạng thái mà không xét phạm vi chia sẻ:** hai báo cáo có thể vô tình chia sẻ cache, bộ đệm hoặc phiên làm việc không an toàn.
- **Thay renderer nhưng quên trạng thái liên quan:** nếu abstraction lưu trạng thái phụ thuộc vào implementation, cần xác định cách chuyển đổi hoặc khởi tạo lại trạng thái đó.

## 10. Checklist lựa chọn constructor injection

Trước khi chọn constructor injection cho một Bridge, hãy kiểm tra:

1. Implementor có phải dependency bắt buộc để abstraction thực hiện API không?
2. Concrete implementor có thể được chọn khi tạo đối tượng không?
3. Tổ hợp abstraction–implementor có cần giữ nguyên đến hết vòng đời đối tượng không?
4. Có thể lưu dependency trong trường `final` và từ chối `null` ngay trong constructor không?
5. Việc chọn concrete class có được đặt ở composition root hoặc factory không?
6. Client có thể gọi API abstraction mà không biết concrete implementor không?
7. Nếu cần định dạng khác, có thể tạo tổ hợp mới từ dữ liệu nghiệp vụ hiện có không?
8. Nếu thật sự cần đổi runtime, đã xác định quy tắc đồng thời, trạng thái và vòng đời tài nguyên chưa?

Nếu các câu trả lời cho thấy implementor ổn định trong vòng đời đối tượng, constructor injection là lựa chọn đơn giản và dễ kiểm soát. Nếu lựa chọn thay đổi theo từng thao tác hoặc trong suốt vòng đời, hãy mô hình hóa yêu cầu đó rõ ràng trước khi chọn setter, factory, provider hoặc tham số phương thức.

## 11. Ghi nhớ

- Ưu tiên constructor injection khi implementor là dependency bắt buộc và tổ hợp được cố định theo vòng đời đối tượng.
- Lưu implementor trong trường `final` và kiểm tra `null` để đối tượng hợp lệ ngay sau khi khởi tạo.
- Chọn concrete implementor ở composition root hoặc factory; abstraction chỉ phụ thuộc vào interface implementor.
- Khi cần định dạng khác nhưng vòng đời đối tượng không đổi, tạo tổ hợp abstraction–implementor mới từ cùng dữ liệu nghiệp vụ.
- Chỉ dùng setter hoặc cơ chế tái cấu hình khi thay implementation trong vòng đời là một yêu cầu thực sự.
- `final` cố định tham chiếu, không tự bảo đảm renderer có trạng thái là thread-safe hoặc tự quản lý tài nguyên đúng cách.
