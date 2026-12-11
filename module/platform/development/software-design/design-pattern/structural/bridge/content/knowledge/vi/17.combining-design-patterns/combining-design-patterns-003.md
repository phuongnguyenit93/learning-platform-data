# Bridge và Template Method: phối hợp hành vi bằng composition và bằng kế thừa

Bridge và Template Method có thể được dùng trong cùng một thiết kế vì chúng giải quyết hai vấn đề ở hai ranh giới khác nhau. **Bridge dùng composition để nối hai chiều biến thể độc lập; Template Method dùng kế thừa để cố định trình tự của một thuật toán và cho phép lớp con thay đổi một số bước.** Khi phối hợp đúng, hệ thống có thể mở rộng loại nghiệp vụ và cách thực thi riêng, đồng thời tái sử dụng quy trình chung bên trong một họ implementation.

Bài này dùng hệ thống xuất báo cáo. Loại báo cáo (hóa đơn, kiểm toán) là một chiều abstraction. Định dạng xuất (PDF, HTML) là chiều implementation. Bridge cho phép ghép hai chiều qua ReportRenderer. Bên trong họ renderer, Template Method định nghĩa trình tự render chung: kiểm tra dữ liệu, bắt đầu tài liệu, ghi tiêu đề, ghi nội dung và kết thúc tài liệu. Các renderer cụ thể hiện thực từng bước theo định dạng của chúng.

## 1. Hai mẫu giải quyết hai câu hỏi khác nhau

Trước khi phối hợp hai mẫu, hãy tách rõ mục tiêu của từng mẫu:

| Mẫu | Câu hỏi thiết kế | Cơ chế chính | Kết quả |
|---|---|---|---|
| Bridge | Làm sao để loại abstraction và cách implementation thay đổi độc lập? | Composition và ủy quyền qua implementor | Có thể ghép từng loại báo cáo với từng renderer mà không tạo lớp cho mỗi cặp |
| Template Method | Làm sao giữ nguyên trình tự thuật toán nhưng cho phép thay một số bước? | Kế thừa và phương thức hook | Các renderer dùng chung quy trình, còn chi tiết từng bước do lớp con quyết định |

Bridge tổ chức hai trục thay đổi ở cấp cấu trúc. Template Method tổ chức các bước biến thể bên trong một thuật toán. Vì thế, Template Method không thay thế Bridge khi hệ thống có hai chiều độc lập; Bridge cũng không tự định nghĩa một chuỗi bước chung cho các renderer.

## 2. Xác định hai chiều cho ví dụ xuất báo cáo

Giả sử ứng dụng có các loại báo cáo:

- InvoiceReport: báo cáo hóa đơn, chứa mã hóa đơn, khách hàng và tổng tiền.
- AuditReport: báo cáo kiểm toán, chứa kỳ kiểm toán và danh sách sự kiện.

Ứng dụng cần xuất các báo cáo theo nhiều định dạng:

- PdfReportRenderer: tạo tài liệu PDF.
- HtmlReportRenderer: tạo tài liệu HTML.

Loại báo cáo quyết định dữ liệu và nội dung nghiệp vụ. Renderer quyết định cách chuyển dữ liệu đó thành định dạng đầu ra. Một hóa đơn có thể được xuất thành PDF hoặc HTML; báo cáo kiểm toán cũng có thể được xuất thành một trong hai định dạng.

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        #createData() ReportData
        +export()
    }
    class InvoiceReport {
        <<Refined Abstraction>>
    }
    class AuditReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(data)
    }
    class AbstractReportRenderer {
        <<Template Method base>>
        +render(data) final
        #beginDocument()*
        #writeTitle(title)*
        #writeBody(lines)*
        #endDocument()*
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
    ReportRenderer <|.. AbstractReportRenderer
    AbstractReportRenderer <|-- PdfReportRenderer
    AbstractReportRenderer <|-- HtmlReportRenderer
```

Sơ đồ có hai cấu trúc riêng:

- **Bridge:** Report giữ tham chiếu ReportRenderer. InvoiceReport và AuditReport là refined abstraction; PdfReportRenderer và HtmlReportRenderer là concrete implementor.
- **Template Method:** AbstractReportRenderer.render(...) giữ trình tự xử lý cố định. Các phương thức beginDocument, writeTitle, writeBody và endDocument là những bước được lớp renderer cụ thể hiện thực.

Điểm đáng chú ý là renderer chỉ nhận ReportData trung lập. Nó không cần biết dữ liệu đến từ InvoiceReport hay AuditReport. Tương tự, report chỉ biết hợp đồng ReportRenderer; nó không cần biết renderer dùng thư viện PDF hay tạo HTML.

## 3. Template Method nằm bên trong họ ConcreteImplementor

Một cách phối hợp rõ ràng là đặt Template Method trong một lớp cơ sở của họ renderer. Interface ReportRenderer là hợp đồng implementor của Bridge. AbstractReportRenderer hiện thực hợp đồng đó bằng một phương thức render(...) cố định, sau đó gọi các hook được khai báo protected abstract.

```java
interface ReportRenderer {
    void render(ReportData data);
}

abstract class AbstractReportRenderer implements ReportRenderer {
    @Override
    public final void render(ReportData data) {
        validate(data);
        beginDocument();
        try {
            writeTitle(data.getTitle());
            writeBody(data.getLines());
        } finally {
            endDocument();
        }
    }

    protected void validate(ReportData data) {
        if (data == null) {
            throw new IllegalArgumentException("Report data is required");
        }
    }

    protected abstract void beginDocument();
    protected abstract void writeTitle(String title);
    protected abstract void writeBody(java.util.List<String> lines);
    protected abstract void endDocument();
}
```

Phương thức render(...) là Template Method vì nó quy định thuật toán tổng thể và gọi các bước có thể thay đổi. Từ khóa final ngăn lớp con ghi đè trình tự đó. Lớp con chỉ cung cấp cách thực hiện từng bước.

Sau khi beginDocument() thành công, khối finally bảo đảm endDocument() được gọi cả khi ghi tiêu đề hoặc nội dung phát sinh lỗi. Với renderer quản lý tài nguyên thật, nên dùng try-with-resources bên trong concrete renderer hoặc cơ chế đóng có xử lý ngoại lệ phù hợp để không làm mất lỗi ban đầu khi bước kết thúc cũng thất bại.

validate(...) là một hook có triển khai mặc định và có thể được ghi đè nếu một renderer cần kiểm tra bổ sung. Các phương thức beginDocument, writeTitle, writeBody, endDocument là hook trừu tượng, buộc concrete renderer phải định nghĩa. Trong hệ thống thực tế, chỉ nên mở những hook mà các lớp con thực sự cần tùy chỉnh.

## 4. Ví dụ Java kết hợp Bridge và Template Method

Mã sau đặt các kiểu trong một lớp BridgeTemplateMethodDemo để có thể biên dịch và chạy như một ví dụ độc lập. Ví dụ dùng System.out để mô phỏng thao tác tạo đầu ra; các lớp renderer thực tế có thể gọi thư viện PDF hoặc HTML mà không làm thay đổi phía abstraction.

```java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

public class BridgeTemplateMethodDemo {

    // Dữ liệu trung lập được tạo bởi phía abstraction.
    static final class ReportData {
        private final String title;
        private final List<String> lines;

        ReportData(String title, List<String> lines) {
            this.title = Objects.requireNonNull(title);
            this.lines = Collections.unmodifiableList(
                    new ArrayList<>(Objects.requireNonNull(lines)));
        }

        String getTitle() {
            return title;
        }

        List<String> getLines() {
            return lines;
        }
    }

    // Implementor của Bridge.
    interface ReportRenderer {
        void render(ReportData data);
    }

    // Template Method được dùng bên trong họ renderer.
    static abstract class AbstractReportRenderer implements ReportRenderer {
        @Override
        public final void render(ReportData data) {
            validate(data);
            beginDocument();
            try {
                writeTitle(data.getTitle());
                writeBody(data.getLines());
            } finally {
                endDocument();
            }
        }

        protected void validate(ReportData data) {
            Objects.requireNonNull(data, "data must not be null");
            if (data.getTitle().isEmpty()) {
                throw new IllegalArgumentException("Report title must not be empty");
            }
        }

        protected abstract void beginDocument();
        protected abstract void writeTitle(String title);
        protected abstract void writeBody(List<String> lines);
        protected abstract void endDocument();
    }

    // Concrete Implementor thứ nhất: các bước tạo PDF.
    static final class PdfReportRenderer extends AbstractReportRenderer {
        @Override
        protected void beginDocument() {
            System.out.println("PDF: mở tài liệu");
        }

        @Override
        protected void writeTitle(String title) {
            System.out.println("PDF: đặt tiêu đề: " + title);
        }

        @Override
        protected void writeBody(List<String> lines) {
            for (String line : lines) {
                System.out.println("PDF: ghi dòng: " + line);
            }
        }

        @Override
        protected void endDocument() {
            System.out.println("PDF: hoàn tất và đóng tài liệu");
        }
    }

    // Concrete Implementor thứ hai: các bước tạo HTML.
    static final class HtmlReportRenderer extends AbstractReportRenderer {
        @Override
        protected void beginDocument() {
            System.out.println("HTML: <html><body>");
        }

        @Override
        protected void writeTitle(String title) {
            System.out.println("HTML: <h1>" + escape(title) + "</h1>");
        }

        @Override
        protected void writeBody(List<String> lines) {
            for (String line : lines) {
                System.out.println("HTML: <p>" + escape(line) + "</p>");
            }
        }

        @Override
        protected void endDocument() {
            System.out.println("HTML: </body></html>");
        }

        private String escape(String value) {
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;");
        }
    }

    // Abstraction của Bridge: giữ renderer qua composition.
    static abstract class Report {
        private final ReportRenderer renderer;

        protected Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer);
        }

        protected abstract ReportData createData();

        public final void export() {
            renderer.render(createData());
        }
    }

    // Refined Abstraction: dữ liệu của hóa đơn.
    static final class InvoiceReport extends Report {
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
            return new ReportData("Hóa đơn " + invoiceNumber, Arrays.asList(
                    "Khách hàng: " + customer,
                    "Tổng tiền: " + total + " VND"));
        }
    }

    // Refined Abstraction: dữ liệu của báo cáo kiểm toán.
    static final class AuditReport extends Report {
        private final String period;
        private final int eventCount;

        AuditReport(ReportRenderer renderer, String period, int eventCount) {
            super(renderer);
            this.period = Objects.requireNonNull(period);
            this.eventCount = eventCount;
        }

        @Override
        protected ReportData createData() {
            return new ReportData("Báo cáo kiểm toán " + period, Arrays.asList(
                    "Kỳ: " + period,
                    "Số sự kiện: " + eventCount));
        }
    }

    public static void main(String[] args) {
        ReportRenderer pdf = new PdfReportRenderer();
        ReportRenderer html = new HtmlReportRenderer();

        Report invoiceAsPdf = new InvoiceReport(
                pdf, "INV-001", "Nguyễn An", 2_500_000L);
        Report invoiceAsHtml = new InvoiceReport(
                html, "INV-001", "Nguyễn An", 2_500_000L);
        Report auditAsPdf = new AuditReport(pdf, "2026-Q4", 148);

        invoiceAsPdf.export();
        invoiceAsHtml.export();
        auditAsPdf.export();
    }
}
```

Trong ví dụ, InvoiceReport và AuditReport tạo ReportData theo quy tắc nghiệp vụ. Chúng không biết dữ liệu sẽ được viết thành PDF hay HTML. PdfReportRenderer và HtmlReportRenderer nhận cùng một kiểu dữ liệu và tự thực hiện từng bước theo định dạng tương ứng.

AbstractReportRenderer.render(...) luôn thực hiện các bước theo cùng thứ tự. Một renderer không thể vô tình bỏ qua bước kiểm tra hoặc kết thúc tài liệu bằng cách ghi đè render(...); nó chỉ tùy chỉnh các hook. Nhờ đó, Template Method giữ quy trình chung ổn định trong khi Bridge cho phép chọn renderer độc lập với loại báo cáo.

## 5. Theo dõi luồng gọi của hai mẫu

Khi client gọi invoiceAsPdf.export(), luồng xử lý đi qua hai ranh giới:

```mermaid
sequenceDiagram
    participant Client
    participant Invoice as InvoiceReport
    participant Bridge as ReportRenderer
    participant Base as AbstractReportRenderer
    participant PDF as PdfReportRenderer
    Client->>Invoice: export()
    Invoice->>Invoice: createData()
    Invoice->>Bridge: render(reportData)
    Bridge->>Base: render(reportData)
    Note over Base: Template Method giữ trình tự cố định
    Base->>Base: validate(data)
    Base->>PDF: beginDocument()
    Base->>PDF: writeTitle(title)
    Base->>PDF: writeBody(lines)
    Base->>PDF: endDocument()
```

Bridge xuất hiện ở lời gọi renderer.render(...): abstraction chuyển công việc render sang implementor được inject. Template Method xuất hiện bên trong render(...): lớp cơ sở điều khiển thứ tự gọi các bước và lớp con cung cấp cách thực hiện.

Nếu đổi InvoiceReport từ PDF sang HTML, chỉ đối tượng renderer được ghép ở constructor thay đổi. Nếu thêm AuditReport, ta thêm một refined abstraction. Nếu thêm CsvReportRenderer, ta thêm một concrete implementor. Mỗi thay đổi ở một trục không đòi hỏi tạo lớp kết hợp cho mọi giá trị ở trục còn lại.

## 6. Ma trận ghép và lợi ích mở rộng

Với hai loại báo cáo và hai renderer, các tổ hợp hợp lệ là:

| Abstraction | PDF renderer | HTML renderer |
|---|---|---|
| InvoiceReport | InvoiceReport(pdf) | InvoiceReport(html) |
| AuditReport | AuditReport(pdf) | AuditReport(html) |

Nếu thêm loại báo cáo thứ ba, chẳng hạn InventoryReport, ta thêm một lớp refined abstraction. Hai renderer hiện tại tiếp tục nhận ReportData và không phải sửa. Nếu thêm CsvReportRenderer, ta thêm một lớp concrete implementor kế thừa AbstractReportRenderer; các loại báo cáo hiện tại có thể dùng nó ngay nếu mô hình ReportData đủ biểu đạt.

Số lớp cần thiết gần với tổng số biến thể ở hai trục cộng với các lớp cơ sở, thay vì một lớp cho mỗi cặp. Template Method còn tránh lặp lại chuỗi thao tác render chung trong từng renderer. Tuy nhiên, nó chỉ phù hợp khi trình tự các bước thực sự ổn định và các renderer có thể tuân theo cùng một thuật toán tổng quát.

## 7. Khi nào nên phối hợp Bridge và Template Method?

Phối hợp hai mẫu có ích khi đồng thời thỏa mãn hai điều kiện:

1. Có hai chiều biến thể cần phát triển độc lập, ví dụ loại báo cáo và định dạng đầu ra. Đây là lý do dùng Bridge.
2. Các implementation có một trình tự xử lý chung, nhưng một số bước cần cách thực hiện khác nhau. Đây là lý do dùng Template Method trong họ implementation.

Một số tình huống phù hợp:

- Nhiều loại báo cáo cần xuất qua PDF, HTML hoặc CSV; mọi renderer đều cần mở tài liệu, ghi tiêu đề, ghi nội dung và hoàn tất.
- Nhiều loại thông điệp cần gửi qua nhiều transport; mỗi transport đều cần chuẩn bị, chuyển đổi payload, gửi và xử lý phản hồi theo một trình tự ổn định.
- Nhiều loại dữ liệu cần lưu qua backend khác nhau; các backend đều cần xác thực request, mở phiên, ghi dữ liệu và đóng phiên, nhưng từng bước dùng API khác nhau.

Không nên dùng Template Method nếu các implementation không có một trình tự chung có ý nghĩa. Khi đó, interface implementor với các phương thức riêng có thể rõ ràng hơn. Cũng không cần Bridge nếu chỉ có một trục biến thể và không có nhu cầu tách hai chiều.

## 8. Những điểm cần cân nhắc khi dùng kế thừa bên trong Bridge

Bridge dùng composition giữa abstraction và implementor, nhưng điều đó không cấm sử dụng kế thừa bên trong một phía. Trong ví dụ, các concrete renderer kế thừa AbstractReportRenderer để tái sử dụng thuật toán Template Method. Hai quan hệ này phục vụ mục tiêu khác nhau.

Hãy giữ các nguyên tắc sau:

- Report không được kế thừa PdfReportRenderer hoặc HtmlReportRenderer; nó chỉ giữ ReportRenderer.
- AbstractReportRenderer không được kiểm tra instanceof InvoiceReport hoặc AuditReport; nó chỉ xử lý ReportData.
- Các refined abstraction không nên gọi trực tiếp hook như beginDocument() của renderer; chúng chỉ dùng hợp đồng render(...).
- Các hook của Template Method nên có mức truy cập protected nếu chỉ dành cho lớp con; không công khai chúng như API của client.
- Chỉ đặt logic thực sự chung vào lớp cơ sở. Nếu mỗi renderer phải ghi đè gần như mọi bước với thuật toán hoàn toàn khác nhau, Template Method có thể đang tạo một lớp trừu tượng gượng ép.
- Giữ dữ liệu trao đổi giữa hai phía ở dạng trung lập, có kiểu rõ ràng và không chứa tham chiếu ngược tới concrete abstraction.

Một rủi ro khác là lớp cơ sở Template Method có thể trở nên quá lớn với nhiều hook, cờ cấu hình và nhánh điều kiện. Nếu điều đó xảy ra, hãy xem xét tách một số bước thành collaborator hoặc strategy riêng. Mục tiêu là tái sử dụng một trình tự thực sự chung, không phải ép mọi implementation vào một khuôn không còn phù hợp.

## 9. So sánh với trường hợp chỉ dùng một mẫu

| Tình huống | Cấu trúc phù hợp | Vì sao |
|---|---|---|
| Một loại báo cáo có nhiều renderer, nhưng không có quy trình render chung giữa các renderer | Bridge với interface ReportRenderer | Cần tách hai chiều; mỗi renderer tự triển khai thuật toán |
| Nhiều renderer dùng cùng trình tự, nhưng ứng dụng chỉ có một loại abstraction | Template Method | Chỉ cần tái sử dụng một thuật toán qua kế thừa |
| Có nhiều loại báo cáo và nhiều renderer, các renderer dùng chung một trình tự ổn định | Bridge kết hợp Template Method | Composition tách hai trục; kế thừa chia sẻ quy trình trong họ renderer |
| Các renderer có thuật toán hoàn toàn khác nhau và chỉ trùng một vài thao tác nhỏ | Bridge với các concrete implementor độc lập | Không nên tạo Template Method chỉ để chia sẻ vài dòng mã |
| Một API renderer cũ không khớp với ReportRenderer | Bridge ở cấu trúc chính và có thể thêm Adapter ở ranh giới SDK | Adapter chuyển API cũ sang hợp đồng implementor |

## 10. Các lỗi thường gặp khi phối hợp

**Nhầm Template Method là Bridge.** Một lớp cơ sở với nhiều phương thức trừu tượng vẫn chỉ là một họ kế thừa. Nếu loại abstraction bị gắn chặt với họ renderer, hai trục chưa được tách bằng composition.

**Để Template Method phụ thuộc vào loại báo cáo cụ thể.** Nếu AbstractReportRenderer kiểm tra instanceof InvoiceReport, renderer đã biết chi tiết abstraction. Hãy truyền một mô hình dữ liệu trung lập như ReportData.

**Đưa renderer vào lớp con bằng kế thừa.** Nếu InvoicePdfReport kế thừa PdfReportRenderer, loại báo cáo và định dạng lại bị ghép thành một lớp. Hãy để InvoiceReport giữ ReportRenderer qua constructor.

**Cho lớp con ghi đè toàn bộ thuật toán.** Nếu render(...) không còn trình tự ổn định, Template Method không còn bảo vệ được quy trình. Hãy giữ phương thức điều phối final và chỉ mở các hook cần thiết.

**Tạo quá nhiều hook.** Mỗi hook mới làm tăng số điểm mở rộng và ràng buộc cho lớp con. Chỉ đưa vào lớp cơ sở những bước có ý nghĩa chung và có thể mô tả bằng một hợp đồng rõ ràng.

**Chia sẻ trạng thái không phù hợp giữa các renderer.** Lớp cơ sở không nên lưu trạng thái của một lần render nếu đối tượng renderer được dùng đồng thời cho nhiều báo cáo. Ưu tiên dữ liệu cục bộ trong render(...) hoặc đối tượng context riêng cho mỗi lần gọi.

## 11. Quy trình thiết kế và kiểm thử

Khi quyết định kết hợp Bridge với Template Method, có thể thực hiện theo trình tự sau:

1. Xác định hai chiều biến thể độc lập và đặt tên cho abstraction cùng implementor.
2. Khai báo interface implementor với thao tác trung lập mà abstraction cần.
3. Tạo abstraction giữ implementor qua composition và ủy quyền qua interface.
4. Xác định họ concrete implementor có trình tự thuật toán chung thực sự hay không.
5. Nếu có, tạo lớp cơ sở Template Method với phương thức điều phối final và các hook tối thiểu.
6. Tạo concrete implementor hiện thực các hook mà không phụ thuộc vào refined abstraction cụ thể.
7. Kiểm thử mỗi refined abstraction với nhiều implementor và mỗi implementor với nhiều refined abstraction.
8. Kiểm thử thứ tự các bước Template Method, bao gồm validation và hoàn tất tài nguyên khi có lỗi.

Các kiểm thử nên chứng minh hai điều riêng biệt. Thứ nhất, có thể thay renderer của một báo cáo mà không sửa lớp báo cáo. Thứ hai, mọi renderer tuân thủ đúng trình tự render chung, trong khi mỗi renderer tạo ra định dạng riêng. Nếu chỉ kiểm thử kết quả đầu ra mà không kiểm tra các ranh giới này, ta có thể bỏ sót sự phụ thuộc chéo hoặc một lớp con đã vô tình thay đổi trình tự thuật toán.

Bridge và Template Method phối hợp tốt khi composition và inheritance được dùng đúng phạm vi: Bridge nối hai chiều biến thể độc lập; Template Method tái sử dụng một quy trình ổn định bên trong một họ implementation. Cấu trúc này cho phép mở rộng loại nghiệp vụ và cách thực thi riêng, đồng thời giữ trình tự xử lý nhất quán mà không tạo lớp cho từng tổ hợp.
