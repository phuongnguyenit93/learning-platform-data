# Chuyển constructor, factory và nơi sử dụng sang cách lắp ráp mới

Khi refactor một hệ thống hiện có sang Bridge, thay đổi quan trọng không chỉ nằm ở việc tạo interface implementor. Constructor, factory và các điểm khởi tạo đối tượng cũng phải được chuyển để abstraction nhận implementation qua composition. Nếu một lớp báo cáo vẫn tự tạo **CsvExporter** bên trong constructor hoặc factory cũ vẫn tạo lớp cho từng tổ hợp báo cáo/định dạng, sự phụ thuộc cũ vẫn còn tồn tại.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, mục tiêu của lần refactor này là đưa quyết định chọn backend về composition root, truyền backend qua constructor và để các call site sử dụng API abstraction chung. Bài học dùng hệ thống xuất báo cáo làm ví dụ và đi theo trình tự từ mã cũ đến cách lắp ráp mới.

## Nhận diện điểm ghép đang bị phân tán

Giả sử hệ thống có hai loại báo cáo: doanh thu và tồn kho. Mỗi báo cáo có thể xuất CSV hoặc HTML. Phiên bản cũ thường có các dấu hiệu:

- Constructor nhận **ExportFormat** rồi lưu cấu hình định dạng bên trong lớp nghiệp vụ.
- Phương thức **export()** có **switch** để tự tạo writer cụ thể.
- Factory có nhánh lồng nhau theo loại báo cáo và định dạng.
- Client truyền định dạng vào từng lần tạo báo cáo hoặc tự khởi tạo writer.

Ví dụ rút gọn của thiết kế cũ:

~~~java
import java.util.List;

enum ExportFormat {
    CSV, HTML
}

final class SalesReport {
    private final ExportFormat format;

    SalesReport(ExportFormat format) {
        this.format = format;
    }

    String export() {
        List<List<String>> rows = loadSalesRows();
        return switch (format) {
            case CSV -> new CsvWriter().write(rows);
            case HTML -> new HtmlWriter().write(rows);
        };
    }

    private List<List<String>> loadSalesRows() {
        return List.of(
                List.of("01/2026", "120000000"),
                List.of("02/2026", "135000000"));
    }
}
~~~

**SalesReport** vừa lấy dữ liệu nghiệp vụ, vừa chọn và khởi tạo writer. Khi thêm JSON, lớp này phải sửa. Nếu **InventoryReport** cũng có **switch** tương tự, cùng một quyết định định dạng bị lặp ở nhiều nơi.

Một factory cũ có thể còn tạo lớp cho từng tổ hợp:

~~~java
static Report create(ReportKind kind, ExportFormat format) {
    return switch (kind) {
        case SALES -> switch (format) {
            case CSV -> new SalesCsvReport();
            case HTML -> new SalesHtmlReport();
        };
        case INVENTORY -> switch (format) {
            case CSV -> new InventoryCsvReport();
            case HTML -> new InventoryHtmlReport();
        };
    };
}
~~~

Factory này mã hóa tích Descartes giữa loại báo cáo và định dạng. Khi thêm một loại báo cáo hoặc một định dạng, phải cập nhật các nhánh kết hợp. Refactor sang Bridge sẽ tách hai chiều thành hai hệ phân cấp và thay factory tổ hợp bằng các factory có trách nhiệm riêng.

## Xác định cấu trúc đích trước khi sửa call site

Sau refactor, cấu trúc mong muốn là:

| Thành phần | Trách nhiệm sau refactor |
|---|---|
| **Report** | Abstraction giữ **Exporter** qua composition và điều phối luồng xuất. |
| **SalesReport**, **InventoryReport** | Refined abstraction tạo dữ liệu theo nghiệp vụ. |
| **Exporter** | Implementor định nghĩa hợp đồng kết xuất. |
| **CsvExporter**, **HtmlExporter** | Concrete implementor định dạng dữ liệu. |
| **ExporterFactory** | Chọn và tạo backend theo cấu hình. |
| **ReportFactory** | Tạo loại báo cáo và nhận backend đã được chọn. |
| Composition root | Đọc cấu hình, gọi factory và ghép các đối tượng. |

Sơ đồ phụ thuộc sau refactor:

~~~mermaid
classDiagram
    class Report {
        -Exporter exporter
        +export() String
        #collectData() ReportData
    }
    class SalesReport
    class InventoryReport
    class Exporter {
        <<interface>>
        +export(data) String
    }
    class CsvExporter
    class HtmlExporter
    class ExporterFactory
    class ReportFactory
    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> Exporter : composition
    Exporter <|.. CsvExporter
    Exporter <|.. HtmlExporter
    ExporterFactory ..> Exporter : creates
    ReportFactory ..> Report : creates
~~~

Factory biết concrete implementor vì nó chịu trách nhiệm tạo backend. Abstraction chỉ biết **Exporter**. Composition root là nơi kết nối hai phía.

## Bước 1: trích xuất mô hình dữ liệu trung gian

Trước khi chuyển constructor, hãy tách dữ liệu báo cáo khỏi định dạng đầu ra. Mô hình trung gian chỉ chứa nội dung cần xuất:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(
        String title,
        List<String> columns,
        List<List<String>> rows) {

    ReportData {
        title = Objects.requireNonNull(title);
        columns = List.copyOf(Objects.requireNonNull(columns));
        rows = Objects.requireNonNull(rows).stream()
                .map(List::copyOf)
                .toList();
    }
}
~~~

**ReportData** không biết CSV hay HTML. Các lớp nghiệp vụ chỉ cần tạo **ReportData**; backend chịu trách nhiệm biến nó thành đầu ra. Việc dùng bản sao bất biến giúp một exporter không vô tình sửa dữ liệu mà báo cáo đang chia sẻ.

## Bước 2: tạo hợp đồng implementor và chuyển logic định dạng ra ngoài

Định nghĩa interface:

~~~java
interface Exporter {
    String export(ReportData data);
}
~~~

Sau đó chuyển logic CSV và HTML ra các concrete implementor. Ví dụ CSV:

~~~java
import java.util.List;

final class CsvExporter implements Exporter {
    @Override
    public String export(ReportData data) {
        StringBuilder out = new StringBuilder();
        out.append(escape(data.title())).append('\n');
        out.append(String.join(",", data.columns().stream()
                .map(CsvExporter::escape)
                .toList())).append('\n');

        for (List<String> row : data.rows()) {
            out.append(String.join(",", row.stream()
                    .map(CsvExporter::escape)
                    .toList())).append('\n');
        }
        return out.toString();
    }

    private static String escape(String value) {
        String escaped = value.replace("\"", "\"\"");
        if (escaped.contains(",") || escaped.contains("\"")
                || escaped.contains("\n") || escaped.contains("\r")) {
            return "\"" + escaped + "\"";
        }
        return escaped;
    }
}
~~~

Và HTML:

~~~java
import java.util.List;

final class HtmlExporter implements Exporter {
    @Override
    public String export(ReportData data) {
        StringBuilder out = new StringBuilder("<h1>");
        out.append(escape(data.title())).append("</h1><table><thead><tr>");
        for (String column : data.columns()) {
            out.append("<th>").append(escape(column)).append("</th>");
        }
        out.append("</tr></thead><tbody>");
        for (List<String> row : data.rows()) {
            out.append("<tr>");
            for (String value : row) {
                out.append("<td>").append(escape(value)).append("</td>");
            }
            out.append("</tr>");
        }
        return out.append("</tbody></table>").toString();
    }

    private static String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
~~~

Các concrete implementor không truy vấn dữ liệu báo cáo và không kiểm tra loại báo cáo. Chúng chỉ xử lý mô hình dữ liệu chung. Trong ứng dụng thật, cần kiểm tra định dạng CSV theo quy ước sử dụng và dùng thư viện phù hợp nếu HTML hoặc định dạng khác có cấu trúc phức tạp.

## Bước 3: chuyển constructor của abstraction sang nhận interface

Đây là thay đổi cốt lõi của wiring. Constructor cũ nhận cấu hình định dạng:

~~~java
SalesReport(ExportFormat format) {
    this.format = format;
}
~~~

Constructor mới nhận một **Exporter**. Trường được giữ **private final**, vì mỗi đối tượng báo cáo dùng backend đã được chọn tại thời điểm lắp ráp:

~~~java
import java.util.Objects;

abstract class Report {
    private final Exporter exporter;

    protected Report(Exporter exporter) {
        this.exporter = Objects.requireNonNull(exporter);
    }

    protected abstract ReportData collectData();

    public final String export() {
        return exporter.export(collectData());
    }
}
~~~

Constructor không còn biết **ExportFormat** và không tự tạo **CsvExporter** hoặc **HtmlExporter**. Nó chỉ bảo đảm dependency được cung cấp và giữ dependency đó qua composition.

Các refined abstraction truyền dependency lên constructor lớp gốc và chỉ chịu trách nhiệm tạo dữ liệu:

~~~java
import java.util.List;

final class SalesReport extends Report {
    SalesReport(Exporter exporter) {
        super(exporter);
    }

    @Override
    protected ReportData collectData() {
        return new ReportData(
                "Sales report",
                List.of("Month", "Revenue"),
                List.of(
                        List.of("01/2026", "120000000"),
                        List.of("02/2026", "135000000")));
    }
}

final class InventoryReport extends Report {
    InventoryReport(Exporter exporter) {
        super(exporter);
    }

    @Override
    protected ReportData collectData() {
        return new ReportData(
                "Inventory report",
                List.of("SKU", "Quantity"),
                List.of(
                        List.of("SP-01", "35"),
                        List.of("SP-02", "18")));
    }
}
~~~

Nếu cần một quy tắc chung khi xuất, đặt quy tắc đó trong **Report.export()**. Không tạo lại **Exporter** trong từng lớp con, vì như vậy mỗi refined abstraction lại quyết định backend và Bridge mất khả năng thay thế độc lập.

## Bước 4: tách factory chọn backend khỏi factory tạo báo cáo

Factory chọn backend chỉ xử lý định dạng. Enum có thể nằm trong file **ExportFormat.java**:

~~~java
enum ExportFormat {
    CSV, HTML
}
~~~

Factory nhận chuỗi cấu hình, chuẩn hóa chữ hoa/thường, kiểm tra giá trị và trả về interface **Exporter**:

~~~java
import java.util.Locale;

final class ExporterFactory {
    private ExporterFactory() {
    }

    static Exporter create(String configuredFormat) {
        if (configuredFormat == null || configuredFormat.isBlank()) {
            throw new IllegalArgumentException(
                    "Export format must be CSV or HTML.");
        }

        final ExportFormat format;
        try {
            format = ExportFormat.valueOf(
                    configuredFormat.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Unsupported export format: " + configuredFormat, ex);
        }

        return switch (format) {
            case CSV -> new CsvExporter();
            case HTML -> new HtmlExporter();
        };
    }
}
~~~

Factory tạo báo cáo chỉ xử lý loại nghiệp vụ và nhận **Exporter** đã được chọn:

~~~java
import java.util.Objects;

enum ReportKind {
    SALES, INVENTORY
}

final class ReportFactory {
    private ReportFactory() {
    }

    static Report create(ReportKind kind, Exporter exporter) {
        Objects.requireNonNull(kind);
        Objects.requireNonNull(exporter);

        return switch (kind) {
            case SALES -> new SalesReport(exporter);
            case INVENTORY -> new InventoryReport(exporter);
        };
    }
}
~~~

Hai factory có trách nhiệm khác nhau:

- **ExporterFactory** chuyển cấu hình định dạng thành concrete implementor.
- **ReportFactory** chuyển loại báo cáo thành refined abstraction và tiêm implementor được cung cấp.

**ReportFactory** không còn cần biết có bao nhiêu định dạng. **ExporterFactory** không cần biết có bao nhiêu loại báo cáo. Khi thêm một loại báo cáo mới, chỉ factory tạo báo cáo cần cập nhật; khi thêm định dạng mới, chỉ factory backend và implementor tương ứng cần cập nhật.

## Bước 5: chuyển call site về composition root

Call site cũ có thể tạo báo cáo với định dạng:

~~~java
Report report = ReportFactory.create(
        ReportKind.SALES,
        ExportFormat.CSV);
System.out.println(report.export());
~~~

Call site mới chọn backend một lần, rồi truyền cùng interface vào những abstraction cần dùng:

~~~java
import java.util.List;

public class ReportApplication {
    public static void main(String[] args) {
        String configuredFormat =
                System.getProperty("report.format", "CSV");

        Exporter exporter = ExporterFactory.create(configuredFormat);

        List<Report> reports = List.of(
                ReportFactory.create(ReportKind.SALES, exporter),
                ReportFactory.create(ReportKind.INVENTORY, exporter));

        for (Report report : reports) {
            System.out.println(report.export());
        }
    }
}
~~~

Composition root là nơi duy nhất trong ví dụ biết cấu hình và factory cụ thể. Phần còn lại của ứng dụng có thể nhận **Report** qua constructor hoặc API service và gọi **export()** mà không cần biết định dạng đang dùng.

Nếu một báo cáo cần định dạng khác báo cáo còn lại, hãy gọi **ExporterFactory.create(...)** riêng cho từng cấu hình rồi truyền backend tương ứng. Nếu muốn tất cả báo cáo trong một yêu cầu dùng cùng định dạng, tạo một exporter và chia sẻ nó như ví dụ. Việc chia sẻ có phù hợp hay không còn phụ thuộc concrete implementor có trạng thái hay không; nếu exporter giữ buffer hoặc trạng thái theo từng lần xuất, hãy tạo instance riêng hoặc thiết kế thread-safety rõ ràng.

## Bước 6: theo dõi luồng tạo và gọi sau refactor

~~~mermaid
sequenceDiagram
    participant C as Client / Composition Root
    participant EF as ExporterFactory
    participant RF as ReportFactory
    participant R as Report
    participant E as Exporter
    C->>EF: create("CSV")
    EF-->>C: CsvExporter qua Exporter
    C->>RF: create(SALES, exporter)
    RF-->>C: SalesReport qua Report
    C->>R: export()
    R->>R: collectData()
    R->>E: export(reportData)
    Note over E: Runtime class là CsvExporter
    E-->>R: chuỗi CSV
    R-->>C: kết quả
~~~

Factory chỉ chạy trong giai đoạn lắp ráp. Khi client gọi **export()**, **Report** sử dụng dependency đã được tiêm vào. Dynamic dispatch chọn **CsvExporter.export(...)** hoặc **HtmlExporter.export(...)** theo đối tượng runtime.

## Chuyển các factory và call site hiện có theo từng đợt

Trong dự án thật, không nhất thiết phải thay mọi call site trong một commit. Có thể chia refactor thành các bước nhỏ, mỗi bước vẫn giữ ứng dụng biên dịch được:

1. **Ghi nhận hành vi cũ.** Thêm characterization test cho đầu ra CSV/HTML hiện tại, bao gồm tiêu đề, cột, thứ tự dòng, escaping và lỗi cấu hình.
2. **Trích xuất ReportData.** Cho các lớp nghiệp vụ trả về dữ liệu trung gian, nhưng tạm thời vẫn dùng đường xuất cũ nếu cần giảm phạm vi thay đổi.
3. **Tạo Exporter.** Di chuyển logic định dạng vào CsvExporter và HtmlExporter; kiểm tra đầu ra mới khớp characterization test.
4. **Đổi constructor.** Thay tham số ExportFormat bằng Exporter; cập nhật các lớp con gọi super(exporter).
5. **Tách factory.** Tạo ExporterFactory và sửa ReportFactory để nhận dependency. Xóa switch theo định dạng khỏi các lớp báo cáo.
6. **Chuyển call site.** Tìm mọi nơi tạo SalesReport, InventoryReport và gọi ReportFactory.create; đưa việc chọn backend về composition root.
7. **Xóa đường cũ.** Sau khi không còn caller dùng constructor hoặc factory cũ, xóa overload cũ, lớp kết hợp theo từng định dạng và enum/nhánh không còn cần thiết.
8. **Chạy kiểm thử hồi quy.** Kiểm tra mọi loại báo cáo với mọi backend được hỗ trợ và kiểm tra cấu hình sai.

Nếu cần giữ tương thích API cho module bên ngoài trong giai đoạn chuyển đổi, có thể đánh dấu constructor hoặc factory cũ là deprecated và chuyển tiếp qua một adapter tạm thời ở biên hệ thống. Hãy đặt thời hạn loại bỏ rõ ràng. Không nên giữ một constructor tiện lợi bên trong abstraction mà tự gọi **new CsvExporter()**, vì nó tái tạo sự phụ thuộc concrete ngay trong lớp gốc.

## Tìm và phân loại call site trước khi sửa

Tìm các vị trí khởi tạo và lựa chọn định dạng trong repository:

~~~bash
rg -n "SalesReport|InventoryReport|ReportFactory|ExportFormat|CsvWriter|HtmlWriter" src
~~~

Phân loại kết quả:

| Dạng xuất hiện | Cách chuyển |
|---|---|
| **new SalesReport(ExportFormat.CSV)** | Tạo **Exporter** tại composition root rồi truyền vào constructor. |
| **new InventoryReport(ExportFormat.HTML)** | Dùng **HtmlExporter** qua **ExporterFactory** rồi inject. |
| **ReportFactory.create(kind, format)** | Đổi thành chọn exporter riêng, sau đó gọi **ReportFactory.create(kind, exporter)**. |
| **new CsvWriter()** trong lớp nghiệp vụ | Chuyển logic sang **CsvExporter**; lớp nghiệp vụ chỉ tạo **ReportData**. |
| **switch (format)** trong nhiều service | Gom mapping vào **ExporterFactory** hoặc cấu hình dependency injection. |

Sau khi sửa, tìm lại các mẫu trên. Những tham chiếu đến concrete exporter nên tập trung ở factory và composition root; những lớp báo cáo chỉ nên phụ thuộc **Exporter**.

## Kiểm thử constructor, factory và wiring

Kiểm thử constructor xác nhận abstraction từ chối dependency rỗng:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ReportConstructionTest {
    @Test
    void constructorTuChoiExporterNull() {
        assertThrows(
                NullPointerException.class,
                () -> new SalesReport(null));
    }
}
~~~

Kiểm thử factory xác nhận cấu hình được ánh xạ đúng và lỗi được báo sớm:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ExporterFactoryTest {
    @Test
    void taoBackendTheoCauHinh() {
        assertInstanceOf(CsvExporter.class, ExporterFactory.create("csv"));
        assertInstanceOf(HtmlExporter.class, ExporterFactory.create(" HTML "));
    }

    @Test
    void tuChoiDinhDangKhongHoTro() {
        assertThrows(
                IllegalArgumentException.class,
                () -> ExporterFactory.create("JSON"));
    }
}
~~~

Kiểm thử wiring có thể dùng một fake để xác nhận báo cáo gửi đúng dữ liệu đến implementor:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class RecordingExporter implements Exporter {
    ReportData received;

    @Override
    public String export(ReportData data) {
        received = data;
        return "recorded";
    }
}

class ReportWiringTest {
    @Test
    void reportChuyenDuLieuNghiepVuChoExporter() {
        RecordingExporter exporter = new RecordingExporter();
        Report report = new SalesReport(exporter);

        assertEquals("recorded", report.export());
        assertNotNull(exporter.received);
        assertEquals("Sales report", exporter.received.title());
    }
}
~~~

Ngoài các test nhỏ này, giữ characterization test để so sánh đầu ra trước và sau refactor. Một wiring đúng về kiểu vẫn có thể tạo đầu ra sai nếu dữ liệu, escaping hoặc thứ tự dòng bị thay đổi.

## Các lỗi thường gặp khi chuyển constructor và factory

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Đổi constructor nhưng vẫn giữ **new CsvExporter()** trong lớp gốc | Abstraction vẫn khóa vào một backend. | Nhận **Exporter** từ bên ngoài và lưu bằng trường **final**. |
| Chỉ thêm interface mà không chuyển call site | Client vẫn tạo và chọn concrete class rải rác. | Đưa lựa chọn backend về composition root hoặc container. |
| Factory báo cáo vẫn có switch lồng theo định dạng | Sự kết hợp hai chiều vẫn bị mã hóa trong một factory. | Tách **ExporterFactory** khỏi **ReportFactory**. |
| Giữ overload cũ vô thời hạn | Hai cách lắp ráp cùng tồn tại và caller tiếp tục dùng đường cũ. | Đánh dấu deprecated trong giai đoạn chuyển tiếp rồi xóa sau khi di trú. |
| Tạo một exporter mới bên trong mỗi lần export() | Chi phí tạo đối tượng và cấu hình bị lặp; khó kiểm soát trạng thái. | Tạo backend tại composition root hoặc factory theo vòng đời đã định. |
| Dùng chung exporter có trạng thái mà không kiểm tra an toàn luồng | Các lần xuất có thể ảnh hưởng lẫn nhau. | Dùng instance riêng hoặc bảo đảm implementation thread-safe. |
| Không kiểm tra lại tham chiếu concrete sau refactor | Phụ thuộc cũ có thể còn ở service hoặc controller. | Tìm kiếm toàn repository và rà soát các call site còn lại. |

## Checklist hoàn tất refactor

Trước khi kết thúc, hãy xác nhận:

1. Constructor của abstraction nhận interface implementor và kiểm tra dependency null.
2. Refined abstraction chỉ tạo dữ liệu nghiệp vụ, không tự tạo backend.
3. Concrete implementor không phụ thuộc vào lớp báo cáo cụ thể.
4. Factory chọn backend tách biệt với factory tạo abstraction.
5. Composition root là nơi đọc cấu hình và ghép các đối tượng.
6. Call site nghiệp vụ gọi API abstraction chung, không chứa nhánh theo backend.
7. Constructor, factory hoặc lớp kết hợp cũ đã được loại bỏ sau khi không còn caller.
8. Characterization, contract và wiring tests xác nhận hành vi trước/sau refactor.

Refactor chỉ hoàn tất khi đường khởi tạo và sử dụng cũng tuân theo ranh giới Bridge. Constructor nhận abstraction dependency qua interface, factory chịu trách nhiệm tạo đúng concrete implementor, còn composition root ghép hai chiều. Khi đó có thể thêm backend hoặc loại báo cáo mà không phải sửa toàn bộ các call site hiện có.

Các ví dụ dùng **record**, **switch expression** và **Stream.toList()**, vì vậy cần JDK 17 trở lên. Có thể đặt các kiểu trong cùng package ở file riêng như **ReportData.java**, **ExportFormat.java**, **ReportKind.java**, **Exporter.java**, **CsvExporter.java**, **HtmlExporter.java**, **Report.java**, **SalesReport.java**, **InventoryReport.java**, **ExporterFactory.java**, **ReportFactory.java** và **ReportApplication.java**. Import trong mỗi khối mã thuộc file tương ứng; khi ghép các khối vào một file, gom import lên đầu và chỉ khai báo mỗi import một lần. Đặt các lớp kiểm thử JUnit trong test source root riêng.
