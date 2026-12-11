# Bài tập lựa chọn Bridge, Adapter hoặc Strategy và giải thích bằng ý định thiết kế

Bài tập này yêu cầu phân tích một hệ thống có nhiều điểm biến đổi, lựa chọn mẫu phù hợp và giải thích quyết định bằng **ý định thiết kế**. Chỉ nhìn thấy interface, composition hoặc khả năng thay đối tượng lúc runtime chưa đủ để kết luận một cấu trúc là Bridge hay Strategy. Adapter lại giải quyết một vấn đề khác: làm cho một API hiện có tương thích với hợp đồng mà client mong đợi.

Bạn sẽ phân tích một nền tảng xuất báo cáo, phân loại từng yêu cầu, thiết kế các ranh giới và kết hợp cả ba mẫu trong một luồng Java.

## Mục tiêu thực hành

Sau bài tập, bạn có thể:

- Nhận diện hai chiều biến thể độc lập để quyết định có cần Bridge.
- Nhận diện API không tương thích cần được chuyển đổi bằng Adapter.
- Nhận diện nhiều thuật toán hoặc chính sách thay thế cho cùng một nhiệm vụ để dùng Strategy.
- Giải thích vì sao khả năng thay dependency lúc runtime không tự xác định mẫu thiết kế.
- Kết hợp Bridge, Adapter và Strategy mà mỗi mẫu vẫn giữ một trách nhiệm rõ ràng.
- Kiểm thử hành vi và các tổ hợp được hỗ trợ mà không phụ thuộc thư viện bên ngoài.

## Bối cảnh: nền tảng xuất báo cáo

Một ứng dụng doanh nghiệp tạo nhiều loại báo cáo và cho phép tải chúng về bằng nhiều định dạng. Hiện tại, ứng dụng có hai loại báo cáo:

- `SalesReport`: tổng hợp doanh thu và số đơn hàng.
- `AuditReport`: liệt kê các sự kiện kiểm toán theo đúng thứ tự thời gian.

Ứng dụng cần hỗ trợ nhiều định dạng:

- Markdown để xem trong hệ thống quản lý tài liệu.
- HTML để hiển thị trên trình duyệt.
- PDF trong giai đoạn tiếp theo.

Ngoài ra, tổ chức đã có một thư viện HTML cũ. Thư viện này nhận `String heading` và `String[] rows`, sau đó trả về một chuỗi HTML. API của nó không tương thích với interface mà ứng dụng muốn sử dụng.

Cuối cùng, sau khi tạo file, ứng dụng có thể nén dữ liệu theo một trong các chính sách: không nén hoặc GZIP. Chính sách nén được cấu hình theo yêu cầu tải xuống.

```mermaid
flowchart TD
    Client[Client yêu cầu tải báo cáo]
    Client --> Report[Loại báo cáo]
    Report --> Document[ReportDocument trung lập]
    Document --> Format[Định dạng đầu ra]
    Format --> Bytes[Byte array]
    Bytes --> Compression[Chính sách nén]
    Compression --> Download[File tải xuống]
    Legacy[Thư viện HTML cũ] -. API không tương thích .-> Format
```

Các yêu cầu thay đổi khác nhau:

1. Nhóm nghiệp vụ có thể thêm loại báo cáo mới mà không muốn sửa từng bộ kết xuất.
2. Nhóm nền tảng có thể thêm định dạng mới mà không muốn sửa logic nghiệp vụ của từng báo cáo.
3. Ứng dụng phải sử dụng thư viện HTML cũ trong thời gian chưa thể thay thế nó.
4. Nhóm vận hành muốn thay thuật toán nén mà không sửa logic tạo báo cáo hoặc kết xuất.

## Phần A — Tự phân loại trước khi xem lời giải

Với mỗi yêu cầu, hãy chọn Bridge, Adapter, Strategy hoặc composition đơn giản. Ghi rõ vấn đề thiết kế, các thành phần tham gia và lý do loại các lựa chọn còn lại.

| Tình huống | Câu hỏi cần trả lời |
|---|---|
| A. `SalesReport` và `AuditReport` đều có thể xuất ra Markdown, HTML hoặc PDF. | Có hai chiều biến thể độc lập nào? |
| B. Thư viện HTML cũ nhận `String[]`, trong khi ứng dụng yêu cầu `ReportExporter.render(ReportDocument)`. | Cần giải quyết sự khác biệt nào giữa hai API? |
| C. File đầu ra có thể được giữ nguyên hoặc nén bằng GZIP. | Những implementation thay thế đang thực hiện cùng nhiệm vụ nào? |
| D. Một ứng dụng nhỏ chỉ có `SalesReport` và duy nhất `MarkdownExporter`, không dự kiến thêm biến thể. | Có cần tạo một hệ phân cấp Bridge đầy đủ ngay lúc này không? |
| E. Người dùng chọn HTML thay cho Markdown khi tải báo cáo. | Chỉ việc lựa chọn lúc runtime có đủ để gọi đây là Strategy không? |

Trước khi đọc phần lời giải, hãy tự viết một câu cho mỗi tình huống theo mẫu: “Chọn … vì vấn đề cần giải quyết là …; … không phù hợp vì …”.

## Phần B — Xác định ranh giới và vai trò

Một thiết kế phù hợp cho hệ thống này có thể dùng cả ba mẫu:

| Thành phần | Vai trò | Trách nhiệm |
|---|---|---|
| `ReportView` | Bridge Abstraction | Cung cấp luồng `generate()` và giữ `ReportExporter`. |
| `SalesReport`, `AuditReport` | Refined Abstraction | Tạo nội dung báo cáo theo quy tắc nghiệp vụ. |
| `ReportExporter` | Bridge Implementor contract | Định nghĩa thao tác kết xuất một tài liệu trung lập. |
| `MarkdownExporter`, `PdfExporter` | Concrete Implementor | Chuyển tài liệu sang định dạng tương ứng. |
| `LegacyHtmlExporterAdapter` | Adapter và Concrete Implementor | Chuyển `ReportDocument` sang API của thư viện HTML cũ. |
| `CompressionStrategy` | Strategy contract | Định nghĩa cách biến đổi byte array sau khi kết xuất. |
| `NoCompression`, `GzipCompression` | Concrete Strategy | Thực hiện các chính sách nén khác nhau. |
| `ReportDownloadService` | Strategy Context | Ủy quyền việc nén cho strategy được cung cấp. |

```mermaid
classDiagram
    class ReportView {
        <<abstract>>
        -ReportExporter exporter
        +generate() byte[]
        #createDocument() ReportDocument
    }
    class SalesReport
    class AuditReport
    class ReportExporter {
        <<interface>>
        +render(document) byte[]
    }
    class MarkdownExporter
    class LegacyHtmlExporterAdapter
    class LegacyHtmlEngine
    class CompressionStrategy {
        <<interface>>
        +compress(input) byte[]
    }
    class NoCompression
    class GzipCompression
    class ReportDownloadService
    ReportView <|-- SalesReport
    ReportView <|-- AuditReport
    ReportView --> ReportExporter : composition
    ReportExporter <|.. MarkdownExporter
    ReportExporter <|.. LegacyHtmlExporterAdapter
    LegacyHtmlExporterAdapter --> LegacyHtmlEngine : chuyển đổi API
    ReportDownloadService --> CompressionStrategy : ủy quyền
    CompressionStrategy <|.. NoCompression
    CompressionStrategy <|.. GzipCompression
```

Bridge nằm giữa hệ phân cấp loại báo cáo và hệ phân cấp bộ kết xuất. Adapter nằm ở biên của một implementation để chuyển đổi API cũ. Strategy nằm sau bước kết xuất và chọn cách nén dữ liệu. Không cần biến Adapter hoặc Strategy thành một phần của hệ phân cấp báo cáo.

## Phần C — Triển khai các hợp đồng Java

### 1. Mô hình dữ liệu và Implementor contract

`ReportDocument` là dữ liệu trung lập. Nó không chứa HTML tag, Markdown marker hoặc kiểu của thư viện kết xuất.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

final class ReportDocument {
    private final String title;
    private final List<String> rows;

    ReportDocument(String title, List<String> rows) {
        this.title = Objects.requireNonNull(title, "title");
        Objects.requireNonNull(rows, "rows");
        this.rows = Collections.unmodifiableList(
                new ArrayList<String>(rows));
    }

    String getTitle() {
        return title;
    }

    List<String> getRows() {
        return rows;
    }
}

interface ReportExporter {
    byte[] render(ReportDocument document);
}
```

Hợp đồng chỉ mô tả việc kết xuất tài liệu. Nó không nhận `SalesReport` hoặc `AuditReport`, vì concrete exporter không cần biết loại báo cáo đã tạo ra nội dung.

### 2. Concrete Implementor mới

Markdown exporter hiện thực hợp đồng trực tiếp:

```java
import java.nio.charset.StandardCharsets;

class MarkdownExporter implements ReportExporter {
    @Override
    public byte[] render(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("# ").append(document.getTitle());
        for (String row : document.getRows()) {
            output.append("\n- ").append(row);
        }
        return output.toString().getBytes(StandardCharsets.UTF_8);
    }
}
```

Nếu sau này có một thư viện PDF với API phù hợp, `PdfExporter` có thể hiện thực `ReportExporter` trực tiếp. Nếu API không phù hợp, ta có thể đặt Adapter ở giữa.

### 3. Adapter cho thư viện HTML cũ

Giả sử thư viện bên thứ ba cung cấp API sau và ta không thể sửa nó:

```java
class LegacyHtmlEngine {
    String renderPage(String heading, String[] rows) {
        StringBuilder html = new StringBuilder("<h1>");
        html.append(heading).append("</h1><ul>");
        for (String row : rows) {
            html.append("<li>").append(row).append("</li>");
        }
        return html.append("</ul>").toString();
    }
}
```

API cũ không nhận `ReportDocument` và không trả về `byte[]`. Adapter chuyển đổi dữ liệu và kiểu kết quả:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

class LegacyHtmlExporterAdapter implements ReportExporter {
    private final LegacyHtmlEngine engine;

    LegacyHtmlExporterAdapter(LegacyHtmlEngine engine) {
        this.engine = Objects.requireNonNull(engine, "engine");
    }

    @Override
    public byte[] render(ReportDocument document) {
        String[] rows = document.getRows().toArray(new String[0]);
        String html = engine.renderPage(document.getTitle(), rows);
        return html.getBytes(StandardCharsets.UTF_8);
    }
}
```

Adapter không tạo ra một định dạng báo cáo mới và cũng không quyết định loại báo cáo nào được tạo. Nó chỉ làm cho API cũ đáp ứng hợp đồng mà Bridge cần. Trong ứng dụng thực tế, cần xác nhận thư viện cũ escape HTML đúng cách; ví dụ trên chỉ minh họa chuyển đổi chữ ký và kiểu dữ liệu.

### 4. Bridge Abstraction và các Refined Abstraction

`ReportView` giữ `ReportExporter` bằng composition. Mỗi loại báo cáo tạo `ReportDocument` theo quy tắc riêng, sau đó abstraction ủy quyền phần kết xuất:

```java
abstract class ReportView {
    private final ReportExporter exporter;

    protected ReportView(ReportExporter exporter) {
        this.exporter = Objects.requireNonNull(exporter, "exporter");
    }

    public final byte[] generate() {
        return exporter.render(createDocument());
    }

    protected abstract ReportDocument createDocument();
}
```

```java
import java.util.Arrays;

class SalesReport extends ReportView {
    private final long revenue;
    private final int orderCount;

    SalesReport(ReportExporter exporter, long revenue, int orderCount) {
        super(exporter);
        if (revenue < 0 || orderCount < 0) {
            throw new IllegalArgumentException("values must be non-negative");
        }
        this.revenue = revenue;
        this.orderCount = orderCount;
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Sales summary", Arrays.asList(
                "Revenue: " + revenue,
                "Orders: " + orderCount));
    }
}
```

```java
class AuditReport extends ReportView {
    private final List<String> events;

    AuditReport(ReportExporter exporter, List<String> events) {
        super(exporter);
        this.events = Collections.unmodifiableList(
                new ArrayList<String>(events));
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Audit log", events);
    }
}
```

Giờ đây `SalesReport` có thể dùng Markdown exporter hoặc HTML adapter. `AuditReport` cũng có thể dùng cả hai. Khi thêm `InventoryReport`, các exporter hiện có không cần biết tên lớp mới.

### 5. Strategy cho chính sách nén

Nén là một nhiệm vụ riêng: nhận byte array và trả về byte array đã xử lý. Các thuật toán có thể thay thế cho cùng nhiệm vụ này:

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPOutputStream;

interface CompressionStrategy {
    byte[] compress(byte[] input) throws IOException;
}

class NoCompression implements CompressionStrategy {
    @Override
    public byte[] compress(byte[] input) {
        return input;
    }
}

class GzipCompression implements CompressionStrategy {
    @Override
    public byte[] compress(byte[] input) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write(input);
        }
        return output.toByteArray();
    }
}
```

Context sử dụng Strategy sau khi báo cáo đã được kết xuất:

```java
class ReportDownloadService {
    private final ReportView report;
    private final CompressionStrategy compression;

    ReportDownloadService(ReportView report,
                          CompressionStrategy compression) {
        this.report = Objects.requireNonNull(report, "report");
        this.compression = Objects.requireNonNull(compression, "compression");
    }

    byte[] download() throws IOException {
        byte[] rendered = report.generate();
        return compression.compress(rendered);
    }
}
```

`ReportDownloadService` không cần biết GZIP hoạt động thế nào. Nó chỉ yêu cầu chính sách nén thực hiện hợp đồng `CompressionStrategy`. Việc chọn GZIP hay không nén không làm thay đổi hai chiều biến thể của Bridge.

## Phần D — Ghép ba mẫu trong composition root

Composition root tạo các concrete object và kết nối chúng. Nó là nơi phù hợp để chọn loại báo cáo, exporter và compression strategy theo cấu hình hoặc yêu cầu:

```java
ReportExporter htmlExporter =
        new LegacyHtmlExporterAdapter(new LegacyHtmlEngine());

ReportView report = new SalesReport(htmlExporter, 125000, 320);

CompressionStrategy compression = new GzipCompression();

ReportDownloadService downloadService =
        new ReportDownloadService(report, compression);

byte[] downloadableFile = downloadService.download();
```

Trong cấu hình này:

- Bridge kết nối `SalesReport` với một `ReportExporter`.
- Adapter cho phép dùng `LegacyHtmlEngine` dù API của nó khác hợp đồng `ReportExporter`.
- Strategy quyết định byte array có được nén bằng GZIP hay giữ nguyên.

Nếu đổi sang Markdown, chỉ cần cung cấp `new MarkdownExporter()` cho báo cáo. Nếu đổi sang `NoCompression`, chỉ cần thay strategy ở composition root. Nếu thêm `AuditReport`, không cần sửa các exporter. Mỗi thay đổi diễn ra ở đúng chiều trách nhiệm của nó.

## Phần E — Giải thích lời giải cho từng tình huống

| Tình huống | Lựa chọn | Giải thích theo ý định thiết kế |
|---|---|---|
| A. Nhiều loại báo cáo và nhiều định dạng | **Bridge** | Hai chiều biến thể cần mở rộng độc lập. Abstraction giữ Implementor qua composition để tránh lớp cho từng cặp. |
| B. API thư viện HTML cũ không tương thích | **Adapter** | Cần chuyển `ReportDocument` sang `String`/`String[]` và chuyển kết quả `String` thành `byte[]`. |
| C. Không nén hoặc GZIP | **Strategy** | Có nhiều thuật toán thay thế cho cùng nhiệm vụ biến đổi byte array. |
| D. Một báo cáo và một exporter cố định | **Composition đơn giản** | Chưa có hai chiều biến thể cần tách. Có thể vẫn dùng interface nếu nó giúp kiểm thử hoặc cô lập dependency, nhưng chưa cần một hierarchy Bridge. |
| E. Chọn HTML lúc runtime | **Chưa đủ dữ kiện để gọi là Strategy** | Nếu định dạng là chiều implementation độc lập với loại báo cáo, đó là cách chọn implementor trong Bridge. Thời điểm chọn không quyết định tên mẫu. |

### Vì sao tình huống E dễ gây nhầm?

Một hệ thống có thể chọn `HtmlExporter` hoặc `MarkdownExporter` lúc runtime. Strategy cũng có thể được chọn lúc runtime. Để phân biệt, hãy hỏi:

- Nếu thêm một loại báo cáo mới, có muốn nó hoạt động với các exporter hiện có mà không sửa chúng không?
- Nếu thêm một exporter mới, có muốn các loại báo cáo hiện có sử dụng nó mà không sửa logic nghiệp vụ không?

Nếu cả hai câu trả lời đều là có, đó là dấu hiệu của hai chiều biến thể độc lập và Bridge phù hợp. Nếu chỉ có một hành vi cần nhiều thuật toán thay thế, Strategy thường phù hợp hơn.

## Phần F — Bài tập mở rộng

Hãy tự thực hiện các thay đổi sau mà không sửa những lớp không liên quan:

1. Thêm `InventoryReport` để liệt kê mã hàng và số lượng tồn. Dùng cả `MarkdownExporter` và `LegacyHtmlExporterAdapter`.
2. Thêm `PdfExporter` hiện thực trực tiếp `ReportExporter` bằng một thư viện PDF giả lập hoặc thư viện có sẵn trong môi trường của bạn.
3. Thêm `BrotliCompression` hoặc một strategy giả lập khác. Không sửa `ReportDownloadService`.
4. Thêm một engine HTML legacy thứ hai có API khác. Viết Adapter riêng để chuyển nó sang `ReportExporter`; không thêm nhánh `instanceof` vào `ReportView`.
5. Xác định các cặp loại báo cáo và exporter được phép. Nếu một báo cáo chứa dữ liệu nhạy cảm không được xuất ra định dạng công khai, hãy chặn cặp đó tại factory hoặc composition root thay vì để renderer tự kiểm tra tên lớp báo cáo.

Sau mỗi thay đổi, ghi lại file nào phải sửa và vì sao. Nếu thêm một exporter buộc bạn sửa mọi report class, ranh giới Bridge chưa được giữ đúng. Nếu thêm thuật toán nén buộc sửa `ReportView`, Strategy chưa được đặt đúng chỗ. Nếu thư viện cũ buộc các lớp nghiệp vụ gọi trực tiếp API legacy, Adapter chưa cô lập được sự không tương thích.

## Kiểm thử và tiêu chí đánh giá

### Kiểm thử cần có

- **Bridge:** dùng một fake `ReportExporter` để xác nhận `SalesReport` và `AuditReport` tạo đúng `ReportDocument` và ủy quyền đúng dữ liệu.
- **Implementor contract:** chạy contract test trên `MarkdownExporter`, `LegacyHtmlExporterAdapter` và `PdfExporter` khi được thêm; xác nhận mọi implementation tuân thủ cùng ngữ nghĩa đầu ra.
- **Adapter:** dùng fake `LegacyHtmlEngine` để xác nhận tiêu đề, thứ tự dòng và mã hóa kết quả được chuyển đổi đúng.
- **Strategy:** kiểm tra `NoCompression` giữ nguyên byte array và `GzipCompression` tạo dữ liệu có thể giải nén về đúng nội dung ban đầu.
- **Composition root:** xác nhận cấu hình tạo đúng tổ hợp report/exporter/compression và từ chối các tổ hợp không hợp lệ.

### Thang đánh giá gợi ý

| Tiêu chí | Điểm | Bằng chứng đạt yêu cầu |
|---|---:|---|
| Nhận diện đúng Bridge | 25 | Giải thích rõ hai chiều biến thể và vai trò Abstraction/Implementor. |
| Nhận diện đúng Adapter | 20 | Chỉ ra API cũ không tương thích và dữ liệu/kiểu cần chuyển đổi. |
| Nhận diện đúng Strategy | 20 | Chỉ ra các thuật toán thay thế cùng thực hiện nhiệm vụ nén. |
| Ranh giới và dependency | 15 | Report không biết concrete exporter; service nén không biết chi tiết GZIP. |
| Khả năng mở rộng | 10 | Thêm report/exporter/strategy mà không sửa các phía không liên quan. |
| Kiểm thử | 10 | Có test cho contract, adapter, strategy và các tổ hợp hợp lệ. |

### Câu hỏi tự đánh giá

1. Nếu `LegacyHtmlEngine` được thay bằng thư viện có đúng interface `ReportExporter`, Adapter còn cần thiết không? Vì sao?
2. Nếu ứng dụng chỉ có một loại báo cáo nhưng có ba thuật toán nén, phần nào vẫn có thể dùng Strategy và phần nào chưa cần Bridge?
3. Nếu thêm `AuditReport` khiến `MarkdownExporter` phải kiểm tra `instanceof AuditReport`, ranh giới nào đang sai?
4. Nếu `ReportDownloadService` dùng `if (compressionType == GZIP)` để tự nén, trách nhiệm Strategy đã bị đặt sai ở đâu?
5. Có thể kết hợp Bridge và Strategy trong cùng một đối tượng không? Hãy nêu rõ hai interface biểu diễn hai trách nhiệm nào.

## Kết luận thiết kế

Hãy chọn mẫu theo vấn đề cần giải quyết:

- Dùng **Bridge** khi hai chiều biến thể như loại báo cáo và định dạng đầu ra cần phát triển độc lập.
- Dùng **Adapter** khi một API hiện có không khớp hợp đồng mà phần còn lại của ứng dụng mong đợi.
- Dùng **Strategy** khi một nhiệm vụ có nhiều thuật toán hoặc chính sách có thể thay thế.
- Dùng **composition đơn giản** khi chỉ cần tiêm một collaborator và chưa có hai chiều biến thể độc lập.

Một hệ thống có thể kết hợp các mẫu này. Điều quan trọng là mỗi interface và lớp trung gian phải bảo vệ một lý do thay đổi cụ thể. Giải thích được ý định thiết kế và chỉ ra nơi một biến thể mới có thể được thêm vào mà không sửa các phần không liên quan là bằng chứng tốt hơn việc chỉ nhận diện đúng tên mẫu.
