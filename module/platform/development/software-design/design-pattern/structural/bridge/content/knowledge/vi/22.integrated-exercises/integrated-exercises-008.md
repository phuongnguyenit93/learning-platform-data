# Tiêu chí tự đánh giá qua một yêu cầu thêm abstraction và một yêu cầu thêm implementation

Một cách kiểm tra xem thiết kế Bridge có thực sự tách được hai chiều biến thể hay không là đưa ra hai yêu cầu thay đổi độc lập: **thêm một loại abstraction mới** và **thêm một concrete implementor mới**. Nếu mỗi yêu cầu chỉ mở rộng phía tương ứng, còn phía kia tiếp tục hoạt động qua hợp đồng chung, ranh giới Bridge đang có ý nghĩa. Nếu một thay đổi buộc phải sửa hàng loạt lớp ở chiều còn lại, cần xem lại hợp đồng hoặc trách nhiệm của các lớp.

Bài thực hành này dùng hệ thống xuất báo cáo. Phía abstraction mô tả loại báo cáo và quy tắc tạo nội dung. Phía implementation quyết định cách biểu diễn nội dung thành đầu ra. Ta sẽ đánh giá hai thay đổi riêng biệt:

1. Thêm InventoryReport để xuất báo cáo tồn kho, sử dụng các renderer hiện có.
2. Thêm JsonReportRenderer để xuất JSON, sử dụng với các loại báo cáo hiện có.

Hai yêu cầu này tạo ra hai phép thử đối xứng cho Bridge. Bài học cung cấp cấu trúc nền, cách thực hiện từng thay đổi, tiêu chí chấm và các dấu hiệu cho thấy thiết kế đã bị ghép cứng trở lại.

## 1. Cấu trúc nền dùng cho bài tự đánh giá

Giả sử hệ thống đã có các loại báo cáo InvoiceReport và AuditReport, cùng hai cách xuất là PDF và HTML. Cấu trúc Bridge có thể được mô tả như sau:

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        #createData() ReportData
        +export() String
    }
    class InvoiceReport {
        <<Refined Abstraction>>
    }
    class AuditReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(data) String
    }
    class PdfReportRenderer {
        <<Concrete Implementor>>
    }
    class HtmlReportRenderer {
        <<Concrete Implementor>>
    }
    Report <|-- InvoiceReport
    Report <|-- AuditReport
    Report --> ReportRenderer : composition
    ReportRenderer <|.. PdfReportRenderer
    ReportRenderer <|.. HtmlReportRenderer
~~~

Vai trò của từng thành phần:

- Report là **Abstraction**. Nó giữ tham chiếu ReportRenderer, điều phối thao tác xuất và yêu cầu lớp con tạo dữ liệu báo cáo.
- InvoiceReport và AuditReport là **Refined Abstraction**. Chúng chứa dữ liệu và quy tắc riêng của từng loại báo cáo.
- ReportRenderer là **Implementor**. Nó định nghĩa hợp đồng chung để biểu diễn dữ liệu thành đầu ra.
- PdfReportRenderer và HtmlReportRenderer là **Concrete Implementor**. Chúng thực hiện hợp đồng bằng định dạng riêng.
- ReportData là dữ liệu trung lập được truyền qua ranh giới. Nó không phụ thuộc vào lớp báo cáo cụ thể hay thư viện render.

Mã nền tối thiểu có thể dùng Java 17:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(String title, List<String> lines) {
    ReportData {
        Objects.requireNonNull(title);
        lines = List.copyOf(lines);
    }
}

interface ReportRenderer {
    String render(ReportData data);
}

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected abstract ReportData createData();

    public final String export() {
        return renderer.render(createData());
    }
}
~~~

Các lớp InvoiceReport, AuditReport, PdfReportRenderer và HtmlReportRenderer hiện thực hai phía theo hợp đồng này. Ví dụ có thể dùng các renderer giả lập bằng chuỗi để tập trung vào cấu trúc Bridge; trong ứng dụng thật, renderer gọi thư viện tạo PDF hoặc HTML.

Một ví dụ về lớp báo cáo hiện có:

~~~java
final class InvoiceReport extends Report {
    private final String invoiceNumber;
    private final String customer;
    private final long total;

    InvoiceReport(ReportRenderer renderer, String invoiceNumber,
                  String customer, long total) {
        super(renderer);
        this.invoiceNumber = Objects.requireNonNull(invoiceNumber);
        this.customer = Objects.requireNonNull(customer);
        this.total = total;
    }

    @Override
    protected ReportData createData() {
        return new ReportData("Hóa đơn " + invoiceNumber, List.of(
                "Khách hàng: " + customer,
                "Tổng tiền: " + total + " VND"));
    }
}
~~~

Điểm quan trọng là InvoiceReport chỉ nhận ReportRenderer. Nó không cần biết renderer cụ thể là PDF hay HTML.

## 2. Yêu cầu thay đổi A: thêm một Abstraction mới

Nhóm sản phẩm đưa ra yêu cầu:

> Cần xuất thêm báo cáo tồn kho. Báo cáo phải thể hiện kho được chọn, tổng số mặt hàng và số mặt hàng đang dưới ngưỡng an toàn. Báo cáo tồn kho phải có thể xuất bằng các định dạng đang hỗ trợ.

Đây là thay đổi ở phía abstraction vì nó bổ sung một loại nội dung nghiệp vụ. Nó không bổ sung cách biểu diễn đầu ra mới.

### 2.1. Phân tích yêu cầu

Trước khi sửa mã, hãy xác định:

| Câu hỏi | Câu trả lời mong đợi |
|---|---|
| Biến thể mới thuộc trục nào? | Abstraction — loại báo cáo |
| Dữ liệu riêng là gì? | Mã kho, tổng số mặt hàng, số mặt hàng dưới ngưỡng |
| Hợp đồng implementor có cần đổi không? | Không, ReportRenderer.render(ReportData) đã đủ |
| Renderer PDF hiện có có cần sửa không? | Không |
| Renderer HTML hiện có có cần sửa không? | Không |
| Cần kiểm thử gì? | Quy tắc tạo ReportData và khả năng ghép với renderer hiện có |

Hãy tự hỏi: nếu thêm InventoryReport, một renderer có cần biết tên lớp InventoryReport không? Câu trả lời phải là không. Renderer chỉ nhận ReportData với tiêu đề và danh sách dòng trung lập.

### 2.2. Thêm Refined Abstraction

Lớp mới kế thừa Report, giữ dữ liệu riêng và triển khai createData():

~~~java
final class InventoryReport extends Report {
    private final String warehouseCode;
    private final int itemCount;
    private final int belowSafetyThreshold;

    InventoryReport(ReportRenderer renderer, String warehouseCode,
                    int itemCount, int belowSafetyThreshold) {
        super(renderer);
        this.warehouseCode = Objects.requireNonNull(warehouseCode);
        if (warehouseCode.isBlank()
                || itemCount < 0
                || belowSafetyThreshold < 0
                || belowSafetyThreshold > itemCount) {
            throw new IllegalArgumentException("Invalid inventory report data");
        }
        this.itemCount = itemCount;
        this.belowSafetyThreshold = belowSafetyThreshold;
    }

    @Override
    protected ReportData createData() {
        return new ReportData("Báo cáo tồn kho " + warehouseCode, List.of(
                "Tổng số mặt hàng: " + itemCount,
                "Mặt hàng dưới ngưỡng an toàn: " + belowSafetyThreshold));
    }
}
~~~

Không cần thêm renderInventoryPdf() hoặc renderInventoryHtml() vào interface. Cũng không cần tạo InventoryPdfReport hay InventoryHtmlReport. Việc chọn renderer tiếp tục diễn ra ở nơi khởi tạo:

~~~java
ReportRenderer pdf = new PdfReportRenderer();
ReportRenderer html = new HtmlReportRenderer();

Report inventoryAsPdf =
        new InventoryReport(pdf, "WH-01", 850, 24);
Report inventoryAsHtml =
        new InventoryReport(html, "WH-01", 850, 24);

String pdfOutput = inventoryAsPdf.export();
String htmlOutput = inventoryAsHtml.export();
~~~

Hai đối tượng cùng loại InventoryReport nhưng dùng hai implementor khác nhau. Lớp báo cáo không chứa nhánh if để chọn định dạng.

### 2.3. Kiểm thử yêu cầu thêm Abstraction

Một unit test có thể truyền fake renderer để xác minh dữ liệu mà InventoryReport tạo ra:

~~~java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public String render(ReportData data) {
        received = data;
        return "captured";
    }

    ReportData received() {
        return received;
    }
}

@Test
void inventoryReportCreatesExpectedData() {
    RecordingRenderer renderer = new RecordingRenderer();
    Report report = new InventoryReport(renderer, "WH-01", 850, 24);

    assertEquals("captured", report.export());
    assertEquals("Báo cáo tồn kho WH-01", renderer.received().title());
    assertTrue(renderer.received().lines()
            .contains("Mặt hàng dưới ngưỡng an toàn: 24"));
}
~~~

Sau đó chạy một số integration test có mục tiêu để xác nhận báo cáo tồn kho có thể dùng renderer PDF và HTML. Unit test với fake tập trung vào trách nhiệm của abstraction; integration test xác nhận hai phía phối hợp.

### 2.4. Tiêu chí đạt cho thay đổi A

| Tiêu chí | Đạt khi |
|---|---|
| Đúng trục | InventoryReport là refined abstraction mới |
| Đúng dữ liệu | Các trường tồn kho và quy tắc kiểm tra thuộc lớp báo cáo |
| Đúng phụ thuộc | Constructor nhận ReportRenderer, không nhận PdfReportRenderer hoặc HtmlReportRenderer |
| Giữ hợp đồng | Không cần thêm phương thức riêng cho Inventory vào ReportRenderer |
| Không sửa backend | PDF và HTML hiện có tiếp tục hoạt động mà không cần biết lớp mới |
| Kiểm thử | Có unit test tạo dữ liệu và kiểm thử ghép với renderer hiện có |

Nếu phải sửa mọi renderer để thêm một loại báo cáo, hãy kiểm tra xem hợp đồng có đang nhận kiểu báo cáo cụ thể hoặc có nhánh instanceof hay không. Đó là dấu hiệu phía implementation đã biết quá nhiều về abstraction.

## 3. Yêu cầu thay đổi B: thêm một Concrete Implementor mới

Nhóm vận hành đưa ra yêu cầu thứ hai:

> Một số hệ thống khác cần nhận báo cáo ở định dạng JSON. Hãy bổ sung renderer JSON để các loại báo cáo hiện có có thể xuất JSON mà không phải viết lại logic tạo nội dung của từng báo cáo.

Đây là thay đổi ở phía implementation vì nó bổ sung một cách biểu diễn đầu ra. Nó không bổ sung loại báo cáo nghiệp vụ mới.

### 3.1. Phân tích yêu cầu

| Câu hỏi | Câu trả lời mong đợi |
|---|---|
| Biến thể mới thuộc trục nào? | Implementation — định dạng xuất |
| Hành vi mới là gì? | Chuyển ReportData thành JSON |
| Hợp đồng implementor có cần đổi không? | Không, nếu ReportData đã đủ dữ liệu |
| InvoiceReport có cần sửa không? | Không |
| AuditReport có cần sửa không? | Không |
| Cần kiểm thử gì? | Contract của JSON renderer và một số cặp ghép với abstraction hiện có |

Phép thử quan trọng: JsonReportRenderer không được kiểm tra data đến từ hóa đơn hay kiểm toán. Nó chỉ xử lý tiêu đề và các dòng trong ReportData.

### 3.2. Thêm Concrete Implementor

Lớp JSON hiện thực ReportRenderer. Ví dụ dưới đây tạo một object có hai trường title và lines, đồng thời escape ký tự đặc biệt để kết quả là JSON hợp lệ:

~~~java
final class JsonReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        Objects.requireNonNull(data);
        StringBuilder json = new StringBuilder();
        json.append("{\"title\":\"")
                .append(escape(data.title()))
                .append("\",\"lines\":[");

        for (int i = 0; i < data.lines().size(); i++) {
            if (i > 0) {
                json.append(',');
            }
            json.append('"')
                    .append(escape(data.lines().get(i)))
                    .append('"');
        }

        return json.append("]}").toString();
    }

    private String escape(String value) {
        StringBuilder escaped = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);
            switch (ch) {
                case '"' -> escaped.append("\\\"");
                case '\\' -> escaped.append("\\\\");
                case '\b' -> escaped.append("\\b");
                case '\f' -> escaped.append("\\f");
                case '\n' -> escaped.append("\\n");
                case '\r' -> escaped.append("\\r");
                case '\t' -> escaped.append("\\t");
                default -> {
                    if (ch < 0x20) {
                        escaped.append(String.format("\\u%04x", (int) ch));
                    } else {
                        escaped.append(ch);
                    }
                }
            }
        }
        return escaped.toString();
    }
}
~~~

Trong dự án production, nên dùng thư viện JSON đã được kiểm chứng thay vì tự xây serializer tổng quát. Đoạn mã trên chỉ minh họa một hợp đồng nhỏ với chuỗi và danh sách chuỗi. Nó không thay thế thư viện xử lý số, boolean, object lồng nhau, null, schema hoặc chính sách Unicode đầy đủ.

### 3.3. Dùng renderer mới với abstraction hiện có

Không cần sửa InvoiceReport hoặc AuditReport. Ta chỉ inject renderer mới khi tạo đối tượng:

~~~java
ReportRenderer json = new JsonReportRenderer();

Report invoiceAsJson =
        new InvoiceReport(json, "INV-2026-018", "Trần Bình", 1_800_000L);
Report auditAsJson =
        new AuditReport(json, "2026-Q4", 148);

String invoiceJson = invoiceAsJson.export();
String auditJson = auditAsJson.export();
~~~

Đây là phép thử đối xứng với thay đổi A. Lần trước, một abstraction mới dùng renderer cũ. Lần này, renderer mới dùng abstraction cũ. Cả hai thay đổi đều được ghép qua cùng một hợp đồng.

### 3.4. Kiểm thử yêu cầu thêm Implementor

Contract test của ReportRenderer nên được chạy trên JsonReportRenderer. Các kiểm tra riêng của JSON có thể xác minh:

- Tiêu đề và từng dòng xuất hiện trong đúng trường.
- Dấu ngoặc kép, dấu gạch chéo ngược và ký tự xuống dòng được escape.
- Danh sách rỗng tạo ra mảng JSON rỗng.
- Dữ liệu đầu vào không bị sửa.
- Dữ liệu không hợp lệ được từ chối theo hợp đồng.

Ví dụ kiểm thử tập trung vào JSON:

~~~java
@Test
void jsonRendererEscapesSpecialCharacters() {
    ReportRenderer renderer = new JsonReportRenderer();
    ReportData data = new ReportData(
            "Báo cáo \"thử nghiệm\"",
            List.of("Dòng thứ nhất", "Đường dẫn C:\\reports"));

    String json = renderer.render(data);

    assertTrue(json.contains("\\\"thử nghiệm\\\""));
    assertTrue(json.contains("C:\\\\reports"));
}
~~~

Trong ứng dụng thật, nên parse kết quả bằng thư viện JSON và kiểm tra cấu trúc dữ liệu thay vì chỉ dùng contains. Kiểm thử chuỗi con hữu ích cho ví dụ ngắn, nhưng không chứng minh toàn bộ output là JSON hợp lệ.

### 3.5. Tiêu chí đạt cho thay đổi B

| Tiêu chí | Đạt khi |
|---|---|
| Đúng trục | JsonReportRenderer là concrete implementor mới |
| Đúng hợp đồng | Lớp hiện thực ReportRenderer mà không thêm phụ thuộc vào report cụ thể |
| Đúng trách nhiệm | Chuyển ReportData sang JSON, không tự tính dữ liệu nghiệp vụ |
| Không sửa abstraction | InvoiceReport và AuditReport không cần thay đổi |
| Không tạo lớp tổ hợp | Không sinh InvoiceJsonReport, AuditJsonReport |
| Kiểm thử | Có contract test và integration test cho các loại báo cáo quan trọng |

Nếu phải sửa từng loại báo cáo để hỗ trợ JSON, hãy kiểm tra xem abstraction có đang tự tạo JSON hoặc kiểm tra renderer cụ thể hay không. Việc biểu diễn dữ liệu phải thuộc implementor.

## 4. So sánh hai yêu cầu thay đổi

Hai yêu cầu cần dẫn đến hai tập thay đổi khác nhau:

| Hạng mục | Thêm InventoryReport | Thêm JsonReportRenderer |
|---|---|---|
| Trục được mở rộng | Abstraction | Implementation |
| Thành phần mới | Refined Abstraction | Concrete Implementor |
| Hợp đồng chung | Giữ nguyên | Giữ nguyên |
| Lớp hiện có ở phía đối diện | Renderer hiện có giữ nguyên | Report hiện có giữ nguyên |
| Dữ liệu riêng | Mã kho, số lượng, ngưỡng an toàn | Cấu trúc biểu diễn JSON |
| Kiểm thử chính | Dữ liệu và quy tắc báo cáo | Hợp đồng renderer và JSON hợp lệ |
| Ghép thử | Inventory + PDF/HTML | Invoice/Audit + JSON |

Ma trận sau hai thay đổi:

| Abstraction / Implementor | PDF | HTML | JSON |
|---|---|---|---|
| InvoiceReport | Có | Có | Có |
| AuditReport | Có | Có | Có |
| InventoryReport | Có | Có | Có |

Ba loại báo cáo và ba renderer tạo ra chín tổ hợp có thể ghép. Ta chỉ thêm một refined abstraction và một concrete implementor, không tạo chín lớp kết hợp.

## 5. Rubric tự đánh giá

Chấm mỗi tiêu chí từ 0 đến 3:

- **0 — Chưa đạt:** không xác định được trách nhiệm hoặc thay đổi làm hỏng cấu trúc.
- **1 — Đạt một phần:** nhận diện đúng ý tưởng nhưng còn phụ thuộc cụ thể hoặc thiếu kiểm thử.
- **2 — Đạt:** thiết kế đúng, có kiểm thử phù hợp, còn một vài điểm cần làm rõ.
- **3 — Tốt:** ranh giới rõ, thay đổi độc lập, kiểm thử chứng minh được hợp đồng và khả năng ghép.

| Tiêu chí | Điểm 0–3 | Bằng chứng cần có |
|---|---:|---|
| Nhận diện hai trục |  | Nêu rõ biến thể nghiệp vụ và biến thể thực thi |
| Thêm abstraction đúng phía |  | Chỉ thêm refined abstraction và dữ liệu nghiệp vụ cần thiết |
| Thêm implementor đúng phía |  | Chỉ thêm concrete implementor theo hợp đồng |
| Hợp đồng trung lập |  | Không có tên lớp báo cáo cụ thể hoặc API backend trong hợp đồng chung |
| Ghép bằng composition |  | Constructor nhận interface implementor |
| Không tạo lớp kết hợp |  | Không có lớp như InventoryPdfReport hoặc InvoiceJsonReport |
| Kiểm thử từng phía |  | Unit test abstraction và contract test implementor |
| Kiểm thử phối hợp |  | Có integration test cho các cặp quan trọng |
| Xử lý capability |  | Tổ hợp không hỗ trợ được mô hình hóa và báo lỗi rõ |
| Khả năng mở rộng |  | Mỗi yêu cầu mới không buộc sửa phía còn lại |

Tổng điểm tối đa là 30. Có thể dùng ngưỡng tham khảo:

| Tổng điểm | Đánh giá |
|---:|---|
| 0–14 | Cần thiết kế lại ranh giới và thực hiện lại hai phép thử |
| 15–21 | Đã nhận diện Bridge nhưng còn phụ thuộc chéo hoặc thiếu kiểm thử |
| 22–26 | Đạt yêu cầu; cần hoàn thiện các điểm yếu còn lại |
| 27–30 | Ranh giới rõ và có bằng chứng tốt về khả năng mở rộng độc lập |

Không dùng tổng điểm để che lấp lỗi nghiêm trọng. Nếu hợp đồng implementor phụ thuộc trực tiếp vào InventoryReport, hoặc report phải kiểm tra instanceof JsonReportRenderer, thiết kế chưa đạt mục tiêu Bridge dù tổng điểm ở các mục khác cao.

## 6. Checklist kiểm tra mã sau mỗi yêu cầu

Sau khi hoàn thành một thay đổi, hãy rà soát:

1. Lớp mới nằm đúng phía: loại nghiệp vụ mới là refined abstraction; cách thực hiện mới là concrete implementor.
2. Abstraction chỉ phụ thuộc vào interface hoặc kiểu trừu tượng implementor.
3. Concrete implementor chỉ phụ thuộc vào hợp đồng và dữ liệu trung lập.
4. Không có nhánh instanceof hoặc switch theo loại báo cáo trong renderer.
5. Không có nhánh instanceof hoặc switch theo renderer trong lớp báo cáo.
6. Không thêm phương thức riêng cho từng loại báo cáo vào implementor nếu hợp đồng chung đã đủ.
7. Không thêm logic tạo định dạng đầu ra vào refined abstraction.
8. Không thêm quy tắc nghiệp vụ vào concrete implementor.
9. Factory hoặc composition root chỉ chịu trách nhiệm chọn và ghép các đối tượng.
10. Test chứng minh thay đổi mới hoạt động với ít nhất một đối tác hiện có ở chiều kia.

Một điểm cần cân nhắc là capability. Nếu một renderer không thể biểu diễn một loại báo cáo, đừng âm thầm trả về đầu ra rỗng. Hãy mô hình hóa tập tổ hợp hợp lệ, kiểm tra tại factory hoặc dùng một hợp đồng capability có ý nghĩa. Tổ hợp bị từ chối phải có thông báo rõ và được kiểm thử riêng.

## 7. Các dấu hiệu thiết kế chưa đạt

### Thêm abstraction nhưng phải sửa tất cả renderer

Ví dụ không tốt:

~~~java
interface ReportRenderer {
    String renderInvoice(InvoiceReport report);
    String renderAudit(AuditReport report);
    String renderInventory(InventoryReport report);
}
~~~

Mỗi loại báo cáo mới làm interface thay đổi và buộc mọi renderer hiện thực thêm phương thức. Hợp đồng đã phụ thuộc vào cây abstraction. Hãy chuyển sang dữ liệu trung lập như ReportData nếu đó là mô hình chung đủ biểu đạt.

### Thêm implementor nhưng phải sửa tất cả report

Ví dụ không tốt:

~~~java
abstract class Report {
    public String export() {
        if (renderer instanceof JsonReportRenderer) {
            return exportJson();
        }
        return exportDefault();
    }
}
~~~

Abstraction biết concrete implementor và tự chứa logic định dạng. Hãy để nó gọi renderer.render(createData()).

### Tạo một lớp cho mỗi cặp

Ví dụ không tốt:

~~~java
final class InventoryPdfReport { /* ... */ }
final class InventoryHtmlReport { /* ... */ }
final class InvoiceJsonReport { /* ... */ }
~~~

Các lớp này lại ghép hai trục thành một tên lớp. Hãy tạo InventoryReport và inject renderer cần dùng.

### Hợp đồng quá chung hoặc quá cụ thể

render(Object value) quá chung vì mỗi renderer phải ép kiểu và tự đoán dữ liệu. renderInventoryPdf(...) quá cụ thể vì trộn hai trục. Hợp đồng tốt mô tả đúng dữ liệu chung mà abstraction cần chuyển giao.

## 8. Bài tự luyện: đánh giá hai thay đổi mới

Hãy tự thực hiện hai yêu cầu sau mà không xem phần gợi ý ngay:

**Yêu cầu C — thêm abstraction:** bổ sung UsageReport để thể hiện mức sử dụng dịch vụ theo kỳ, gồm tên dịch vụ, số lượt gọi và tổng dung lượng. Báo cáo phải xuất được qua PDF, HTML và JSON.

**Yêu cầu D — thêm implementation:** bổ sung CsvReportRenderer để hệ thống phân tích dữ liệu có thể đọc báo cáo bằng CSV. Renderer cần xử lý dấu phân cách, dấu ngoặc kép và ký tự xuống dòng trong trường dữ liệu.

Với mỗi yêu cầu, hãy nộp:

- Tên lớp mới và vai trò Bridge.
- Các trường dữ liệu hoặc cấu hình mới.
- Hợp đồng nào được giữ nguyên.
- Danh sách file/lớp cần sửa và lý do.
- Unit test, contract test và integration test cần thêm.
- Một ví dụ ghép với biến thể đã tồn tại.

### Gợi ý tự kiểm tra

- UsageReport là refined abstraction. Nó tạo ReportData từ số liệu sử dụng; không cần sửa PDF, HTML hoặc JSON renderer.
- CsvReportRenderer là concrete implementor. Nó nhận ReportData; không cần sửa InvoiceReport, AuditReport, InventoryReport hoặc UsageReport.
- CSV phải escape giá trị theo quy tắc định dạng: trường chứa dấu phân cách, dấu ngoặc kép hoặc xuống dòng cần được đặt trong dấu ngoặc kép; dấu ngoặc kép bên trong trường được nhân đôi.
- Nếu ReportData chưa đủ biểu đạt một yêu cầu thực sự chung cho mọi renderer, hãy xem xét thay đổi hợp đồng có chủ đích và cập nhật contract test. Không thêm trường chỉ phục vụ một backend vào mọi abstraction nếu có thể giữ nó trong cấu hình implementor.

## 9. Tiêu chuẩn hoàn thành bài thực hành

Một lời giải được xem là đạt khi chứng minh được cả hai hướng mở rộng:

**Khi thêm abstraction:** InventoryReport hoặc UsageReport chỉ bổ sung dữ liệu và quy tắc nghiệp vụ ở phía abstraction. Các renderer cũ nhận dữ liệu trung lập và hoạt động mà không cần biết tên lớp mới.

**Khi thêm implementation:** JsonReportRenderer hoặc CsvReportRenderer chỉ bổ sung cách thực hiện hợp đồng. Các report cũ sử dụng renderer mới thông qua constructor mà không cần thay đổi mã nghiệp vụ.

Kết quả cần có là mã thể hiện hai hệ phân cấp riêng, composition nối chúng, hợp đồng trung lập, cùng các kiểm thử chứng minh hai phía có thể kết hợp. Nếu một yêu cầu mới ở một trục buộc phải sửa nhiều lớp thuộc trục còn lại, hãy truy tìm phụ thuộc cụ thể, nhánh điều kiện hoặc dữ liệu bị đặt sai trách nhiệm.

Tự đánh giá Bridge không chỉ bằng số lớp đã tạo mà bằng hai phép thử thay đổi. Một abstraction mới phải dùng được với implementor hiện có; một implementor mới phải dùng được với abstraction hiện có. Khi cả hai phép thử đều đạt và có kiểm thử làm bằng chứng, thiết kế đã thể hiện đúng mục tiêu tách hai chiều biến thể độc lập.
