# Đóng gói chi tiết thư viện, giao thức và định dạng dữ liệu bên trong implementation

Trong mẫu **Bridge**, abstraction làm việc với một hợp đồng implementation ổn định. Các lớp `ConcreteImplementor` hiện thực hợp đồng đó bằng những công nghệ cụ thể. Đây là ranh giới thích hợp để đóng gói thư viện bên thứ ba, giao thức truyền thông và định dạng dữ liệu.

Ví dụ, một báo cáo có thể được xuất thành PDF bằng một thư viện tạo tài liệu, hoặc được gửi đến dịch vụ từ xa qua HTTP dưới dạng JSON. Phía nghiệp vụ chỉ cần yêu cầu “xuất báo cáo”. Nó không cần biết tên thư viện PDF, cách tạo HTTP request, header `Content-Type`, cấu trúc JSON trên đường truyền hay cách đóng tài nguyên của thư viện.

Mục tiêu không phải là che giấu mọi chi tiết kỹ thuật khỏi toàn bộ hệ thống. Mục tiêu là đặt từng chi tiết ở đúng phía của Bridge: abstraction giữ ý nghĩa nghiệp vụ; implementation chịu trách nhiệm chuyển ý nghĩa đó thành thao tác cụ thể trên thư viện, giao thức và định dạng.

## 1. Ranh giới giữa abstraction và implementation

Hãy xem xét một hệ thống xuất báo cáo. Có hai chiều biến thể:

- **Abstraction:** các loại báo cáo, chẳng hạn báo cáo tài chính và báo cáo vận hành. Mỗi loại quyết định nội dung, quy tắc tổng hợp và ý nghĩa nghiệp vụ.
- **Implementation:** các cách xuất hoặc phân phối báo cáo, chẳng hạn tạo PDF tại máy chủ, gửi JSON đến API hoặc ghi HTML thành tệp.

Abstraction giữ một tham chiếu đến interface chung của implementation. Mỗi concrete implementor chuyển mô hình báo cáo trung lập thành cách biểu diễn và cách truyền tải riêng.

```mermaid
flowchart TB
    C[Client]
    subgraph A[Chiều abstraction]
        R[Report]
        F[FinancialReport]
        O[OperationsReport]
        R --> F
        R --> O
    end
    subgraph I[Chiều implementation]
        S[ReportSink]
        P[PdfReportSink]
        H[HttpJsonReportSink]
        S --> P
        S --> H
    end
    C --> R
    R -. giữ tham chiếu .-> S
    P --> PL[Thư viện PDF]
    H --> HT[HTTP client]
    H --> J[JSON codec]
```

Trong thiết kế này, `ReportSink` là hợp đồng implementation. `PdfReportSink` và `HttpJsonReportSink` là hai concrete implementor. Chúng có thể sử dụng các thư viện và giao thức khác nhau, nhưng abstraction chỉ nhìn thấy hợp đồng `publish`.

## 2. Ba nhóm chi tiết nên nằm bên trong implementation

### Thư viện và SDK

Thư viện tạo PDF, xử lý bảng tính, mã hóa dữ liệu, kết nối cơ sở dữ liệu hoặc gọi API nhà cung cấp thường có API riêng. API đó có thể chứa các kiểu dữ liệu, ngoại lệ, quy tắc quản lý tài nguyên và quy ước đặt tên đặc thù.

Concrete implementor nên là nơi gọi thư viện đó. Nếu thư viện được thay thế, thay đổi chủ yếu nằm trong implementation tương ứng. Abstraction không nên phải import các kiểu như `PdfDocument`, `Workbook`, `ObjectMapper` hay một lớp request riêng của nhà cung cấp.

### Giao thức

Giao thức quy định cách các thành phần trao đổi với nhau. Ví dụ:

- HTTP quy định request, response, method, header, mã trạng thái và cách xử lý kết nối.
- SMTP quy định cách gửi thư điện tử qua máy chủ thư.
- JDBC quy định cách ứng dụng làm việc với cơ sở dữ liệu qua driver.
- Một message broker có thể sử dụng giao thức và quy ước riêng để gửi, nhận hoặc xác nhận thông điệp.

Những chi tiết như endpoint, header, handshake, timeout, retry, xác thực và mã trạng thái thường thuộc implementation. Abstraction chỉ nên nhận hoặc phát ra khái niệm nghiệp vụ trung lập, trừ khi một chi tiết kỹ thuật thực sự là yêu cầu nghiệp vụ cần được biểu diễn ở cấp cao.

### Định dạng dữ liệu

Định dạng mô tả cách dữ liệu được biểu diễn. Ví dụ JSON, XML, CSV, HTML và PDF có cấu trúc và quy tắc khác nhau. Concrete implementor chuyển dữ liệu trung lập sang định dạng mà đích đến yêu cầu.

Không nên để abstraction trả về chuỗi JSON, tạo XML element, ghép CSV bằng dấu phẩy hoặc chứa byte PDF. Những kiểu dữ liệu đó gắn abstraction với một định dạng cụ thể. Thay vào đó, abstraction có thể tạo một mô hình như `ReportDocument` gồm tiêu đề và các phần nội dung. Mỗi implementation tự chuyển mô hình này sang định dạng đích.

| Chi tiết | Vị trí phù hợp | Ví dụ |
|---|---|---|
| Quy tắc chọn số liệu báo cáo | Abstraction / miền nghiệp vụ | Báo cáo tài chính tính tổng doanh thu theo kỳ. |
| API của thư viện PDF | Concrete implementor | Tạo trang, đặt font, ghi nội dung và lưu tệp. |
| HTTP method, header, endpoint | Concrete implementor | Gửi `POST`, đặt `Content-Type` và xử lý response. |
| JSON, XML, CSV, PDF | Concrete implementor | Chuyển mô hình trung lập thành byte hoặc nội dung theo định dạng. |
| Tên báo cáo, kỳ báo cáo, các mục nội dung | Mô hình trung lập dùng chung | `ReportDocument`, `ReportSection`. |

## 3. Thiết kế hợp đồng implementation trung lập

Hợp đồng implementation nên diễn tả **khả năng mà abstraction cần**, không sao chép API của thư viện hoặc giao thức bên dưới. Với ví dụ báo cáo, abstraction cần yêu cầu xuất một tài liệu báo cáo:

```java
import java.util.List;

record ReportSection(String heading, String content) {}

record ReportDocument(String title, List<ReportSection> sections) {
    ReportDocument {
        sections = List.copyOf(sections);
    }
}

interface ReportSink {
    void publish(ReportDocument document);
}
```

`ReportDocument` là mô hình trung lập của ứng dụng. Nó không chứa `HttpRequest`, `JsonNode`, `PdfPage`, `Workbook` hay byte đã mã hóa. `ReportSink` chỉ mô tả kết quả mà abstraction cần đạt được: chuyển tài liệu đến đích xuất.

Abstraction xây dựng nội dung nghiệp vụ rồi ủy quyền việc xuất:

```java
import java.util.List;
import java.util.Objects;

abstract class Report {
    private final ReportSink sink;

    protected Report(ReportSink sink) {
        this.sink = Objects.requireNonNull(sink);
    }

    public final void export() {
        sink.publish(createDocument());
    }

    protected abstract ReportDocument createDocument();
}

class FinancialReport extends Report {
    FinancialReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument(
            "Báo cáo tài chính",
            List.of(
                new ReportSection("Doanh thu", "Doanh thu kỳ này: 120000"),
                new ReportSection("Chi phí", "Chi phí kỳ này: 75000")
            )
        );
    }
}

class OperationsReport extends Report {
    OperationsReport(ReportSink sink) {
        super(sink);
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument(
            "Báo cáo vận hành",
            List.of(
                new ReportSection("Đơn hàng", "Đã xử lý: 980"),
                new ReportSection("Sự cố", "Đang theo dõi: 4")
            )
        );
    }
}
```

Các lớp báo cáo biết nội dung nào cần xuất. Chúng không biết tài liệu sẽ thành PDF, JSON hay HTML. Khi thêm một định dạng mới, không cần sửa `FinancialReport` hoặc `OperationsReport` nếu hợp đồng `ReportSink` vẫn đáp ứng nhu cầu.

## 4. Concrete implementor đóng gói thư viện và định dạng

### Xuất PDF bằng thư viện tài liệu

`PdfReportSink` nhận mô hình trung lập rồi gọi thư viện PDF. Những kiểu như `PdfDocument` và `PdfLibrary` trong ví dụ đại diện cho API riêng của thư viện được chọn; chúng chỉ xuất hiện trong package implementation.

```java
// Các kiểu PdfLibrary và PdfDocument thuộc thư viện PDF được chọn.
final class PdfReportSink implements ReportSink {
    private final PdfLibrary pdfLibrary;

    PdfReportSink(PdfLibrary pdfLibrary) {
        this.pdfLibrary = pdfLibrary;
    }

    @Override
    public void publish(ReportDocument report) {
        try (PdfDocument pdf = pdfLibrary.createDocument()) {
            pdf.setTitle(report.title());

            for (ReportSection section : report.sections()) {
                pdf.addHeading(section.heading());
                pdf.addParagraph(section.content());
            }

            pdf.save();
        } catch (PdfLibraryException exception) {
            throw new ReportPublicationException(
                "Không thể tạo tệp PDF cho báo cáo.", exception
            );
        }
    }
}
```

Concrete implementor chịu trách nhiệm tạo tài liệu, đặt tiêu đề, thêm phần nội dung, lưu và đóng tài nguyên. Nếu đổi thư viện PDF, có thể sửa `PdfReportSink` hoặc lớp facade nội bộ bao quanh thư viện. `Report` và các lớp báo cáo không cần biết API mới.

### Gửi JSON qua HTTP

Một concrete implementor khác có thể gửi báo cáo đến dịch vụ từ xa. Implementation này chịu trách nhiệm ánh xạ mô hình nội bộ sang payload API, mã hóa JSON, tạo request HTTP và kiểm tra response.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import com.fasterxml.jackson.databind.ObjectMapper;

// ObjectMapper là API của thư viện JSON; HttpClient là HTTP client.
final class HttpJsonReportSink implements ReportSink {
    private final HttpClient httpClient;
    private final ObjectMapper jsonMapper;
    private final URI endpoint;

    HttpJsonReportSink(
        HttpClient httpClient,
        ObjectMapper jsonMapper,
        URI endpoint
    ) {
        this.httpClient = httpClient;
        this.jsonMapper = jsonMapper;
        this.endpoint = endpoint;
    }

    @Override
    public void publish(ReportDocument report) {
        try {
            ApiReportPayload payload = ApiReportPayload.from(report);
            byte[] body = jsonMapper.writeValueAsBytes(payload);

            HttpRequest request = HttpRequest.newBuilder(endpoint)
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();

            HttpResponse<Void> response = httpClient.send(
                request, HttpResponse.BodyHandlers.discarding()
            );

            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                throw new ReportPublicationException(
                    "Dịch vụ báo cáo từ xa từ chối yêu cầu: HTTP "
                        + response.statusCode()
                );
            }
        } catch (IOException exception) {
            throw new ReportPublicationException(
                "Không thể gửi báo cáo qua HTTP.", exception
            );
        } catch (InterruptedException exception) {
            Thread.currentThread().interrupt();
            throw new ReportPublicationException(
                "Yêu cầu gửi báo cáo bị gián đoạn.", exception
            );
        }
    }
}
```

`ApiReportPayload` là cấu trúc JSON theo hợp đồng của dịch vụ đích. Nó có thể khác `ReportDocument`; phương thức `from` thực hiện ánh xạ giữa mô hình nội bộ và payload bên ngoài. Ví dụ, dịch vụ đích có thể yêu cầu field `name` và `entries` thay vì `title` và `sections`:

```java
import java.util.List;

record ApiSection(String label, String value) {}

record ApiReportPayload(String name, List<ApiSection> entries) {
    static ApiReportPayload from(ReportDocument report) {
        List<ApiSection> entries = report.sections().stream()
            .map(section -> new ApiSection(
                section.heading(), section.content()
            ))
            .toList();

        return new ApiReportPayload(report.title(), entries);
    }
}
```

Nhờ ánh xạ này, thay đổi tên field, cấu trúc JSON hoặc phiên bản API chủ yếu ảnh hưởng đến implementation này.

Đoạn mã là ví dụ cấu trúc: `ReportPublicationException` và các lớp của thư viện PDF cần được định nghĩa hoặc cung cấp trong package triển khai thực tế. Chúng không thuộc API của abstraction.

## 5. Lắp ghép hai chiều tại composition root

Client tạo abstraction cùng concrete implementor phù hợp. Việc lựa chọn có thể dựa trên cấu hình, môi trường chạy hoặc yêu cầu của tác vụ. Phần chọn lớp cụ thể nên nằm ở composition root, factory hoặc dependency injection container.

```java
ReportSink pdfSink = new PdfReportSink(pdfLibrary);
ReportSink remoteSink = new HttpJsonReportSink(
    httpClient, objectMapper, reportEndpoint
);

Report financialPdf = new FinancialReport(pdfSink);
Report operationsRemote = new OperationsReport(remoteSink);

financialPdf.export();
operationsRemote.export();
```

Hai chiều được kết hợp độc lập. `FinancialReport` có thể dùng `HttpJsonReportSink`; `OperationsReport` có thể dùng `PdfReportSink`. Nếu cần thêm `HtmlFileReportSink`, chỉ cần triển khai `ReportSink` và lắp ghép nó tại composition root.

Không đưa việc lựa chọn thư viện hoặc giao thức vào lớp báo cáo:

```java
// Tránh kiểu phụ thuộc cụ thể như thế này trong abstraction:
if (format.equals("pdf")) {
    new PdfLibrary().create(...);
} else if (format.equals("json")) {
    new ObjectMapper().writeValueAsString(...);
}
```

Những nhánh lựa chọn như vậy khiến abstraction biết các công nghệ cụ thể. Khi thêm định dạng, sửa endpoint hoặc thay thư viện, các lớp nghiệp vụ lại phải thay đổi theo.

## 6. Đóng gói ngoại lệ, cấu hình và vòng đời tài nguyên

Ẩn thư viện và giao thức không chỉ là di chuyển câu lệnh gọi API vào một lớp khác. Concrete implementor cần sở hữu các quy tắc kỹ thuật liên quan đến công nghệ đó.

### Chuyển ngoại lệ kỹ thuật thành lỗi ở cấp hợp đồng

Thư viện PDF có thể ném `PdfLibraryException`; HTTP client có thể ném `IOException` hoặc trả về mã trạng thái lỗi. Không nên buộc `FinancialReport` phải bắt các ngoại lệ riêng của từng thư viện.

Có thể định nghĩa lỗi ở cấp ứng dụng hoặc hợp đồng implementation:

```java
class ReportPublicationException extends RuntimeException {
    ReportPublicationException(String message) {
        super(message);
    }

    ReportPublicationException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Concrete implementor chuyển lỗi kỹ thuật thành lỗi có ý nghĩa đối với thao tác xuất báo cáo và giữ nguyên nguyên nhân gốc (`cause`) để ghi log hoặc chẩn đoán. Nếu client cần phản ứng khác nhau với lỗi nghiệp vụ như “không có quyền xuất” và lỗi hạ tầng như “dịch vụ tạm thời không truy cập được”, hãy biểu diễn các loại lỗi ở mức hợp đồng phù hợp thay vì làm rò rỉ toàn bộ exception hierarchy của thư viện.

### Giữ cấu hình kỹ thuật bên trong implementation

Endpoint, API key, chứng thư, timeout, retry policy, đường dẫn tệp, font PDF và tùy chọn nén thường là cấu hình của implementation. Hãy truyền chúng qua constructor hoặc cấu hình của module triển khai. Không để `Report` nhận `HttpClient`, `ObjectMapper`, `PdfPageSize` hoặc các kiểu tương tự.

Một quy tắc nghiệp vụ như “báo cáo quý phải được lưu trữ ít nhất bảy năm” có thể thuộc miền nghiệp vụ. Ngược lại, “HTTP request hết hạn sau năm giây” thường là chi tiết vận hành. Phân loại theo ý nghĩa và người chịu trách nhiệm thay đổi, không chỉ theo việc giá trị đó nằm trong file cấu hình.

### Quản lý tài nguyên đúng chủ sở hữu

Concrete implementor nên biết tài nguyên nào do nó tạo và tài nguyên nào được chia sẻ từ bên ngoài. Tệp PDF hoặc stream do một lần xuất tạo ra thường cần được đóng trong chính thao tác xuất. Một `HttpClient` dùng chung được inject từ ứng dụng thường không nên bị đóng sau mỗi báo cáo. Vòng đời của connection pool, session, writer và stream phải được quy định rõ để tránh rò rỉ hoặc đóng nhầm tài nguyên dùng chung.

## 7. Mức độ trừu tượng của hợp đồng: đủ ổn định, không quá chung chung

Một hợp đồng tốt mô tả khả năng cần thiết mà không lặp lại API của thư viện. Tuy nhiên, nếu hợp đồng quá chung chung, abstraction có thể mất ngữ nghĩa và implementation phải đoán ý định từ các tham số khó hiểu.

Ví dụ, hợp đồng sau thường quá thấp và gắn với định dạng:

```java
interface ReportSink {
    void writeBytes(byte[] bytes, String mimeType, String fileName);
}
```

Nếu `Report` phải tự tạo `bytes`, chọn MIME type và tên file, nó đã phải biết cách biểu diễn dữ liệu. `PdfReportSink` và `HttpJsonReportSink` không còn chịu trách nhiệm chuyển mô hình nghiệp vụ thành định dạng đích.

Hợp đồng sau có ngữ nghĩa rõ hơn cho ví dụ này:

```java
interface ReportSink {
    void publish(ReportDocument document);
}
```

Ngược lại, cũng không nên tạo một interface khổng lồ với hàng chục phương thức riêng cho từng thư viện. Chỉ đưa vào hợp đồng những khả năng mà abstraction thực sự cần. Các tính năng đặc thù của một implementation có thể được cấu hình hoặc mở rộng trong module đó, miễn là chúng không làm rò rỉ chi tiết công nghệ vào abstraction.

Hãy xem xét tách interface khi có nhiều loại đích xuất với trách nhiệm khác nhau đến mức một hợp đồng duy nhất trở nên khó hiểu. Bridge không yêu cầu mọi công nghệ phải bị ép vào một interface tổng quát; hợp đồng phải phản ánh vai trò chung thực sự của các concrete implementor.

## 8. Tổ chức package và chiều phụ thuộc

Một cách tổ chức có thể là:

```text
report/
  abstraction/
    Report.java
    FinancialReport.java
    OperationsReport.java
  contract/
    ReportSink.java
    ReportDocument.java
    ReportSection.java
  implementation/
    pdf/
      PdfReportSink.java
      PdfLibrary.java
    http/
      HttpJsonReportSink.java
      ApiReportPayload.java
    html/
      HtmlFileReportSink.java
  bootstrap/
    ReportConfiguration.java
```

Phía abstraction phụ thuộc vào hợp đồng trung lập và mô hình dữ liệu trung lập. Các implementation phụ thuộc vào hợp đồng, đồng thời có thể phụ thuộc vào thư viện riêng của chúng. Composition root biết các lớp cụ thể để lắp ghép ứng dụng.

```mermaid
flowchart LR
    A[Abstraction] --> C[Contract trung lập]
    P[PDF implementation] --> C
    H[HTTP JSON implementation] --> C
    P --> L[Thư viện PDF]
    H --> J[HTTP client và JSON codec]
    B[Composition root] --> A
    B --> P
    B --> H
```

Không nên để package abstraction import package implementation chỉ để tạo một lớp cụ thể. Nếu chiều phụ thuộc đảo ngược như vậy, việc thay thư viện hoặc thêm concrete implementor có thể buộc sửa các lớp cấp cao.

## 9. Kiểm thử ranh giới implementation

Tách hợp đồng giúp kiểm thử từng phía theo trách nhiệm của nó.

**Kiểm thử abstraction bằng implementor giả:** tạo một `FakeReportSink` ghi nhận `ReportDocument` được gửi đến. Sau đó kiểm tra `FinancialReport` tạo đúng tiêu đề, phần nội dung và gọi `publish` đúng một lần. Bài kiểm thử này không cần khởi tạo thư viện PDF hoặc HTTP client.

**Kiểm thử concrete implementor:**

- Với `PdfReportSink`, dùng thư viện PDF trong môi trường kiểm thử hoặc một facade giả để xác minh tiêu đề, phần nội dung và thao tác lưu tài liệu.
- Với `HttpJsonReportSink`, dùng HTTP server giả hoặc transport giả để kiểm tra endpoint, method, header, payload JSON và cách xử lý mã trạng thái.
- Kiểm tra lỗi timeout, lỗi mã hóa, response không thành công và việc đóng tài nguyên.

**Kiểm thử hợp đồng chung:** nếu nhiều concrete implementor cùng triển khai `ReportSink`, có thể dùng một bộ kiểm thử hợp đồng để xác nhận chúng đều chấp nhận mô hình báo cáo hợp lệ và báo lỗi theo quy ước đã công bố.

Các kiểm thử này giúp phát hiện việc vô tình để kiểu dữ liệu hoặc ngoại lệ của thư viện lọt sang abstraction. Chẳng hạn, nếu đổi JSON mapper làm `FinancialReport` không biên dịch được, ranh giới phụ thuộc đang bị phá vỡ.

## 10. Lỗi thiết kế thường gặp

- **Đưa kiểu của thư viện vào abstraction:** `Report.export(PdfDocument document)` khiến API nghiệp vụ phụ thuộc thư viện PDF.
- **Để abstraction tự tuần tự hóa:** Tạo JSON hoặc CSV trong `FinancialReport` làm quy tắc nghiệp vụ gắn với định dạng.
- **Đưa HTTP vào hợp đồng cấp cao:** Các tham số như `HttpRequest`, header và mã trạng thái làm `Report` biết giao thức truyền tải.
- **Chỉ đổi tên lớp nhưng không tạo ranh giới:** Một lớp `PdfReportSink` vẫn làm rò rỉ `PdfDocument` qua interface thì abstraction chưa được tách đúng.
- **Hợp đồng quá thấp:** `writeBytes` buộc abstraction tự xử lý biểu diễn dữ liệu.
- **Hợp đồng quá rộng:** Một interface có phương thức `renderPdf`, `writeCsv`, `postJson`, `sendEmail` trộn nhiều trách nhiệm và khó có concrete implementor nào thực hiện đầy đủ một cách tự nhiên.
- **Nuốt lỗi kỹ thuật:** Bắt exception rồi bỏ qua khiến client tưởng báo cáo đã được xuất thành công.
- **Để sai chủ sở hữu tài nguyên:** Đóng HTTP client dùng chung hoặc quên đóng tài liệu, stream do thao tác xuất tạo ra.

## 11. Quy trình thiết kế và review

Khi đưa một thư viện, giao thức hoặc định dạng mới vào hệ thống Bridge, hãy đi qua các bước sau:

1. Xác định abstraction cần đạt kết quả nghiệp vụ nào và mô hình dữ liệu trung lập nào mô tả kết quả đó.
2. Định nghĩa implementor contract bằng các thao tác có ý nghĩa, tránh tham số và kiểu dữ liệu gắn với thư viện.
3. Tạo concrete implementor cho công nghệ cụ thể; đặt mã gọi SDK, giao thức, serialization, timeout, retry và quản lý tài nguyên ở đó.
4. Chuyển đổi giữa mô hình trung lập và payload hoặc định dạng bên ngoài trong implementation.
5. Chuyển ngoại lệ kỹ thuật thành lỗi theo hợp đồng và giữ nguyên nguyên nhân để chẩn đoán.
6. Lắp ghép concrete implementor với abstraction tại composition root hoặc dependency injection container.
7. Kiểm thử abstraction độc lập với thư viện và kiểm thử implementation với các tình huống giao thức, định dạng và lỗi thực tế.
8. Thử thay thư viện hoặc thêm một định dạng. Nếu các lớp nghiệp vụ phải đổi theo, hãy xem lại kiểu dữ liệu và phụ thuộc đã rò rỉ qua ranh giới.

## 12. Tự kiểm tra

**Tình huống A:** `FinancialReport` gọi `ObjectMapper.writeValueAsString()` rồi chuyển chuỗi JSON cho `ReportSink`. Thiết kế đã đóng gói định dạng trong implementation chưa?

**Gợi ý trả lời:** Chưa. Abstraction vẫn biết JSON và chịu trách nhiệm tuần tự hóa. Hãy để nó tạo `ReportDocument`; concrete implementor ánh xạ sang payload và mã hóa JSON.

**Tình huống B:** Một `HttpJsonReportSink` sử dụng HTTP client và JSON mapper. Có cần đưa `HttpClient` và `ObjectMapper` vào interface `ReportSink` không?

**Gợi ý trả lời:** Không. Đó là dependency nội bộ của concrete implementor. Hợp đồng chung chỉ cần `publish(ReportDocument)` nếu đó là khả năng mà abstraction cần.

**Tình huống C:** Dịch vụ đích đổi từ JSON sang XML nhưng vẫn nhận cùng nội dung báo cáo. Phần nào nên thay đổi?

**Gợi ý trả lời:** Concrete implementor phụ trách giao tiếp với dịch vụ đó cần thay serializer hoặc payload mapping. `Report` và mô hình nghiệp vụ trung lập không nên thay đổi nếu ngữ nghĩa của báo cáo không đổi.

**Tình huống D:** Báo cáo tài chính có quy tắc bắt buộc lưu trữ bảy năm. Đây có phải chi tiết implementation vì nó liên quan đến nơi lưu tệp không?

**Gợi ý trả lời:** Không nhất thiết. Thời hạn lưu trữ có thể là quy tắc nghiệp vụ hoặc pháp lý và cần được biểu diễn ở cấp nghiệp vụ. Cách đặt retention metadata, storage class hoặc lifecycle rule của một nhà cung cấp cụ thể mới là chi tiết implementation.

Khi thiết kế Bridge, hãy giữ hợp đồng implementation đủ trung lập để abstraction mô tả điều nó muốn đạt được. Concrete implementor nhận trách nhiệm biến yêu cầu đó thành lời gọi thư viện, trao đổi theo giao thức và dữ liệu theo định dạng cụ thể. Ranh giới này giúp thay công nghệ mà không làm lan truyền thay đổi vào các lớp nghiệp vụ.
