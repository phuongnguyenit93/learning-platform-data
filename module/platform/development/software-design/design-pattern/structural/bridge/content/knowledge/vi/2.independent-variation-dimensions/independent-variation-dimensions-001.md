# Nhận diện chiều chức năng cấp cao và chiều công nghệ triển khai

Mẫu thiết kế **Bridge** phù hợp khi một khái niệm trong hệ thống có hai chiều biến đổi tương đối độc lập. Một chiều mô tả **hệ thống cung cấp chức năng gì**; chiều còn lại mô tả **chức năng đó được thực hiện bằng công nghệ hoặc cơ chế nào**. Bridge tách hai chiều thành hai hệ phân cấp riêng và kết nối chúng bằng composition: phần chức năng giữ một tham chiếu đến giao diện triển khai rồi ủy quyền công việc phù hợp cho nó.

Ví dụ xuyên suốt bài này là xuất báo cáo. Hệ thống có nhiều loại báo cáo như báo cáo tổng hợp và báo cáo kiểm toán. Mỗi loại có nội dung, quy tắc và ý nghĩa nghiệp vụ riêng. Đồng thời, hệ thống có thể xuất nội dung dưới dạng HTML hoặc Markdown. Loại báo cáo và định dạng đầu ra có thể thay đổi độc lập, vì vậy đây là một ứng viên tốt cho Bridge.

## 1. Phân biệt hai chiều biến thể

Khi đọc yêu cầu hoặc mã nguồn, hãy đặt hai câu hỏi:

1. **Người dùng hoặc nghiệp vụ cần loại chức năng nào?** Câu trả lời xác định chiều chức năng cấp cao. Trong ví dụ, đó là báo cáo tổng hợp hay báo cáo kiểm toán.
2. **Chức năng ấy được thực hiện hoặc biểu diễn bằng cách nào?** Câu trả lời xác định chiều công nghệ triển khai. Trong ví dụ, đó là bộ kết xuất HTML hay bộ kết xuất Markdown.

Hai chiều này có vai trò khác nhau:

| Chiều | Câu hỏi nhận diện | Ví dụ | Vai trò trong Bridge |
|---|---|---|---|
| Chức năng cấp cao | Hệ thống đang cung cấp khái niệm hoặc hành vi nào? | Báo cáo tổng hợp, báo cáo kiểm toán | Abstraction và các refined abstraction |
| Công nghệ triển khai | Hành vi đó được thực hiện bằng cơ chế nào? | Kết xuất HTML, kết xuất Markdown | Implementor và các concrete implementor |

**Abstraction** là giao diện hoặc khái niệm cấp cao mà phía gọi làm việc cùng. Nó có thể là một abstract class, một interface hoặc một kiểu đối tượng cụ thể có trách nhiệm rõ ràng; từ “abstraction” không đồng nghĩa bắt buộc phải khai báo từ khóa **abstract**. Các lớp con mở rộng abstraction để biểu diễn những biến thể chức năng.

**Implementation** là phần cung cấp cơ chế thực thi mà abstraction cần dùng. Trong Bridge, abstraction chỉ phụ thuộc vào hợp đồng triển khai, không phụ thuộc trực tiếp vào từng lớp công nghệ cụ thể. Những lớp triển khai khác nhau cùng đáp ứng hợp đồng đó.

Không nên phân loại một thành phần chỉ dựa vào tên gọi. Chẳng hạn, định dạng PDF có thể là một tính năng sản phẩm mà người dùng lựa chọn, nhưng cũng có thể chỉ là cách hệ thống xuất cùng một tài liệu. Hãy xét trách nhiệm và lý do thay đổi: nếu định dạng thay đổi độc lập với ý nghĩa nghiệp vụ của báo cáo, nó phù hợp với chiều triển khai trong ví dụ này.

## 2. Kiểm tra xem hai chiều có thực sự độc lập

Một cặp biến thể chỉ tạo thành hai chiều hữu ích khi chúng có thể được thay đổi tương đối độc lập. Hãy kiểm tra các dấu hiệu sau:

- **Có hai nhóm lựa chọn khác nhau.** Một nhóm mô tả chức năng hoặc khái niệm cấp cao; nhóm kia mô tả cơ chế thực thi.
- **Có thể kết hợp các lựa chọn.** Báo cáo tổng hợp có thể được xuất bằng HTML hoặc Markdown; báo cáo kiểm toán cũng có thể dùng một trong hai bộ kết xuất.
- **Mỗi nhóm có lý do thay đổi riêng.** Quy tắc nội dung báo cáo thay đổi do nghiệp vụ; cách tạo HTML thay đổi do yêu cầu giao diện hoặc định dạng.
- **Thêm một biến thể ở một chiều không buộc phải tạo lớp kết hợp mới ở chiều kia.** Thêm loại báo cáo mới không nên đòi hỏi viết lại từng bộ kết xuất. Thêm bộ kết xuất mới cũng không nên đòi hỏi tạo lại mọi loại báo cáo.

Ma trận sau cho thấy các tổ hợp trong ví dụ:

| Loại báo cáo | HTML | Markdown |
|---|---|---|
| Báo cáo tổng hợp | Tổng hợp HTML | Tổng hợp Markdown |
| Báo cáo kiểm toán | Kiểm toán HTML | Kiểm toán Markdown |

Ma trận không có nghĩa mọi hệ thống đều phải hỗ trợ mọi tổ hợp. Nếu một số tổ hợp không hợp lệ, quy tắc tạo đối tượng hoặc tầng nghiệp vụ có thể giới hạn chúng. Điều quan trọng là hai trách nhiệm vẫn có thể được mô hình hóa và phát triển riêng.

Một phép thử hữu ích là tưởng tượng hai yêu cầu thay đổi độc lập:

- “Thêm báo cáo đối soát” có nên buộc ta sửa mã kết xuất HTML và Markdown không?
- “Thêm định dạng đầu ra mới” có nên buộc ta sửa các lớp báo cáo tổng hợp và kiểm toán không?

Nếu câu trả lời cho cả hai là “không”, hai chiều có ranh giới khá rõ. Nếu mỗi thay đổi đều lan sang chiều còn lại, có thể mã hiện tại đang trộn hai trách nhiệm hoặc hai chiều chưa được xác định đúng.

## 3. Vì sao chỉ dùng kế thừa dễ làm số lớp tăng nhanh

Nếu gộp loại báo cáo và định dạng vào cùng một lớp, ta có thể tạo các lớp như:

| Lớp kết hợp | Chức năng | Công nghệ |
|---|---|---|
| **SummaryHtmlReport** | Tổng hợp | HTML |
| **SummaryMarkdownReport** | Tổng hợp | Markdown |
| **AuditHtmlReport** | Kiểm toán | HTML |
| **AuditMarkdownReport** | Kiểm toán | Markdown |

Với 3 loại báo cáo và 4 định dạng, cách đặt tên và kế thừa này có thể dẫn đến 3 × 4 = 12 lớp kết hợp. Khi thêm một định dạng, ta phải xem xét thêm lớp cho từng loại báo cáo. Khi thêm một loại báo cáo, ta lại phải tạo lớp cho từng định dạng. Phần mã xử lý định dạng hoặc nội dung dễ bị lặp lại trong các lớp kết hợp.

Bridge tách thành hai nhóm lớp: các loại báo cáo thuộc hệ phân cấp chức năng; các bộ kết xuất thuộc hệ phân cấp triển khai. Số lớp cốt lõi thường gần với tổng số biến thể của hai chiều thay vì tích của chúng. Mỗi đối tượng báo cáo được ghép với một bộ kết xuất phù hợp khi khởi tạo.

Bridge không loại bỏ mọi độ phức tạp. Hệ thống vẫn phải quyết định tổ hợp nào được phép và tạo đối tượng nào. Lợi ích là mã mô tả mỗi chiều không phải lặp lại toàn bộ các tổ hợp của chiều kia.

## 4. Cấu trúc Bridge và cách các phần phối hợp

Trong ví dụ:

- **Report** là abstraction, nắm giữ một **ReportRenderer** và ủy quyền việc kết xuất.
- **SummaryReport** và **AuditReport** là các refined abstraction, cung cấp nội dung cho từng loại báo cáo.
- **ReportRenderer** là implementor, định nghĩa hợp đồng kết xuất.
- **HtmlRenderer** và **MarkdownRenderer** là concrete implementor, thực hiện hợp đồng theo từng định dạng.
- Client chọn loại báo cáo và bộ kết xuất rồi kết hợp chúng.

~~~mermaid
classDiagram
    class Report {
        -ReportRenderer renderer
        +export() String
        #title() String
        #content() String
    }
    class SummaryReport
    class AuditReport
    class ReportRenderer {
        <<interface>>
        +render(title, content) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- SummaryReport
    Report <|-- AuditReport
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
    Report --> ReportRenderer : delegates
~~~

Mối liên kết quan trọng là **Report** giữ một tham chiếu đến **ReportRenderer**. Khi gọi **export()**, báo cáo lấy tiêu đề và nội dung theo biến thể chức năng của nó, sau đó chuyển dữ liệu cho bộ kết xuất. **Report** không cần biết bộ kết xuất đang tạo HTML hay Markdown.

## 5. Ví dụ Java: kết nối hai chiều bằng composition

Đoạn mã sau minh họa cấu trúc tối thiểu. Hai bộ kết xuất trả về chuỗi để tập trung vào quan hệ giữa các lớp; một ứng dụng thực tế có thể thay phần thân của chúng bằng thư viện tạo tài liệu hoặc ghi tệp tương ứng.

~~~java
import java.util.Objects;

interface ReportRenderer {
    String render(String title, String content);
}

final class HtmlRenderer implements ReportRenderer {
    @Override
    public String render(String title, String content) {
        return "<h1>" + escape(title) + "</h1>\n"
                + "<p>" + escape(content) + "</p>";
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}

final class MarkdownRenderer implements ReportRenderer {
    @Override
    public String render(String title, String content) {
        return "# " + title + "\n\n" + content;
    }
}

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected abstract String title();

    protected abstract String content();

    public final String export() {
        return renderer.render(title(), content());
    }
}

final class SummaryReport extends Report {
    SummaryReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Báo cáo tổng hợp";
    }

    @Override
    protected String content() {
        return "Doanh thu tăng 8% so với tháng trước.";
    }
}

final class AuditReport extends Report {
    AuditReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Báo cáo kiểm toán";
    }

    @Override
    protected String content() {
        return "Có 3 giao dịch cần được rà soát.";
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Report summaryHtml = new SummaryReport(new HtmlRenderer());
        Report summaryMarkdown = new SummaryReport(new MarkdownRenderer());
        Report auditHtml = new AuditReport(new HtmlRenderer());

        System.out.println(summaryHtml.export());
        System.out.println(summaryMarkdown.export());
        System.out.println(auditHtml.export());
    }
}
~~~

Điểm cần quan sát:

1. **SummaryReport** và **AuditReport** chỉ mô tả nội dung theo chức năng. Chúng không chứa thẻ HTML hoặc cú pháp Markdown.
2. **HtmlRenderer** và **MarkdownRenderer** chỉ chịu trách nhiệm biểu diễn dữ liệu được giao. Chúng không cần kiểm tra đối tượng là báo cáo tổng hợp hay kiểm toán.
3. Cả hai hệ phân cấp nối với nhau qua **ReportRenderer**. Abstraction không khởi tạo trực tiếp **HtmlRenderer** hoặc **MarkdownRenderer**.
4. Client có thể ghép cùng một loại báo cáo với nhiều cách triển khai. Hai dòng **summaryHtml** và **summaryMarkdown** cho thấy cùng **SummaryReport** có thể dùng hai renderer khác nhau.

Trong ví dụ, renderer được truyền qua constructor và giữ trong trường **final**. Muốn dùng cách triển khai khác, client tạo đối tượng báo cáo với renderer khác hoặc một factory thực hiện việc ghép. Nếu nghiệp vụ thật sự cần đổi renderer ngay trên cùng một đối tượng đang chạy, có thể thiết kế một điểm thay thế có kiểm soát; khả năng thay đổi tại thời gian chạy không phải điều kiện bắt buộc để mẫu Bridge có hiệu lực.

Với tài liệu phức tạp có bảng, hình ảnh, mục lục hoặc nhiều phần, không nên buộc renderer phải phân tích một chuỗi nội dung tự do. Hãy định nghĩa một mô hình tài liệu trung lập, chẳng hạn **ReportDocument** gồm tiêu đề, đoạn văn và danh sách mục. Abstraction tạo mô hình này; các renderer chuyển mô hình sang định dạng tương ứng. Tránh để **HtmlRenderer** kiểm tra **instanceof AuditReport**, vì như vậy chiều công nghệ lại phụ thuộc vào chiều chức năng.

## 6. Nhận diện và refactor mã đang trộn hai chiều

Giả sử codebase có **SummaryHtmlReport**, **SummaryMarkdownReport**, **AuditHtmlReport** và **AuditMarkdownReport**. Có thể refactor theo trình tự sau:

1. **Nhóm phần thay đổi theo chức năng.** Tìm tiêu đề, quy tắc nghiệp vụ và dữ liệu khác nhau giữa báo cáo tổng hợp và báo cáo kiểm toán. Đưa phần đó vào các refined abstraction như **SummaryReport** và **AuditReport**.
2. **Nhóm phần thay đổi theo công nghệ.** Tìm mã tạo thẻ HTML, cú pháp Markdown, ghi tệp hoặc gọi thư viện định dạng. Đưa hợp đồng chung vào **ReportRenderer** và phần cụ thể vào các concrete implementor.
3. **Tạo điểm nối bằng composition.** Cho **Report** nhận **ReportRenderer** qua constructor. Phương thức cấp cao như **export()** gọi renderer thông qua giao diện.
4. **Cập nhật nơi tạo đối tượng.** Client hoặc factory quyết định ghép loại báo cáo nào với renderer nào. Không để các lớp báo cáo tự chọn và khởi tạo một renderer cụ thể.
5. **Kiểm tra lại hai chiều.** Thử thêm một loại báo cáo mà không sửa renderer; thử thêm một renderer mà không sửa các lớp báo cáo hiện có. Kiểm tra các tổ hợp không hợp lệ ở tầng tạo đối tượng nếu có.

Sau refactor, phụ thuộc nên đi theo hướng **Report** → **ReportRenderer** (giao diện). Các lớp renderer cụ thể thực hiện giao diện; lớp báo cáo cụ thể mở rộng **Report**. Nếu **Report** vẫn có các nhánh **if/else** theo tên renderer, hoặc renderer phải phân biệt từng lớp báo cáo cụ thể, ranh giới chưa được tách tốt.

## 7. Phân biệt Bridge với Adapter và Strategy

Ba mẫu này có thể cùng sử dụng composition và ủy quyền, nhưng giải quyết những vấn đề khác nhau:

| Mẫu | Vấn đề chính | Cấu trúc thường gặp | Ví dụ trong bối cảnh báo cáo |
|---|---|---|---|
| Bridge | Hai chiều biến thể cần phát triển độc lập | Hai hệ phân cấp được nối qua một abstraction triển khai | Loại báo cáo kết hợp với renderer |
| Adapter | Một thành phần sẵn có có giao diện không tương thích với giao diện client cần | Adapter chuyển lời gọi từ giao diện đích sang adaptee | Bọc thư viện PDF cũ để nó đáp ứng **ReportRenderer** |
| Strategy | Cần thay thế một thuật toán hoặc chính sách để thực hiện cùng một mục tiêu | Context giữ một strategy và ủy quyền thuật toán | Chọn thuật toán sắp xếp hoặc tính điểm cho dữ liệu báo cáo |

**Bridge và Adapter:** Bridge thường được thiết kế để tách hai chiều biến thể ngay từ cấu trúc của hệ thống. Adapter thường xuất hiện khi cần dùng một lớp hoặc thư viện đã có nhưng giao diện của nó không khớp với giao diện mà client mong đợi. Một adapter có thể được dùng bên trong Bridge: ví dụ, **LegacyPdfAdapter** chuyển lời gọi **render(title, content)** sang API của thư viện PDF cũ.

**Bridge và Strategy:** Strategy đóng gói các thuật toán có thể thay thế cho một nhiệm vụ. Bridge tổ chức hai hệ phân cấp có lý do thay đổi độc lập: abstraction biểu diễn một chiều, implementor biểu diễn chiều còn lại. Phần implementor của Bridge có thể mang đặc điểm của Strategy vì abstraction ủy quyền qua một giao diện có thể thay thế. Hai mẫu không loại trừ nhau; hãy chọn tên mẫu theo vấn đề thiết kế chính cần giải quyết.

## 8. Dấu hiệu thiết kế chưa tách đúng

- **Abstraction phụ thuộc vào lớp triển khai cụ thể.** Ví dụ **Report** gọi **new HtmlRenderer()** bên trong. Điều này khiến việc thay renderer phải sửa abstraction.
- **Renderer biết quá nhiều về loại báo cáo.** Nếu renderer chứa nhánh riêng cho **SummaryReport** và **AuditReport**, hai chiều vẫn đang dính vào nhau.
- **Hai chiều không có lý do thay đổi độc lập.** Nếu mỗi loại báo cáo chỉ có duy nhất một cách triển khai cố định và không có nhu cầu mở rộng, thêm Bridge có thể tạo ra nhiều lớp và giao diện không cần thiết.
- **Dùng Bridge chỉ vì thấy composition.** Một đối tượng giữ tham chiếu đến đối tượng khác chưa đủ để kết luận đó là Bridge. Cần xác định được hai chiều biến thể và vai trò abstraction/implementor.
- **Để client tự xử lý quá nhiều chi tiết ghép nối.** Nếu mọi nơi trong ứng dụng đều phải biết các lớp cụ thể và quy tắc tổ hợp, hãy cân nhắc gom quyết định vào factory hoặc composition root.

## 9. Tự kiểm tra cách nhận diện

**Tình huống A:** Hệ thống có thông báo nhắc lịch và cảnh báo bảo mật. Mỗi loại có thể gửi qua email, SMS hoặc push. Hai chiều là gì?

**Gợi ý trả lời:** Loại thông báo là chiều chức năng cấp cao; kênh gửi là chiều triển khai. Có thể mô hình hóa **Notification** cùng các biến thể thông báo, và một giao diện **NotificationSender** cùng các sender cụ thể.

**Tình huống B:** Ứng dụng có một lớp báo cáo và cần gọi thư viện PDF cũ, nhưng thư viện chỉ cung cấp **createDocument()** với các tham số khác hẳn **ReportRenderer.render()**. Đây có tự động là Bridge không?

**Gợi ý trả lời:** Không. Vấn đề trực tiếp là giao diện không tương thích, nên Adapter phù hợp để chuyển đổi lời gọi. Adapter đó có thể được lắp vào một Bridge nếu hệ thống đồng thời cần tách nhiều loại báo cáo khỏi nhiều bộ kết xuất.

**Tình huống C:** Một báo cáo cần chọn giữa hai thuật toán sắp xếp dữ liệu, nhưng không có nhiều loại báo cáo hoặc chiều triển khai độc lập nào khác. Nên nghĩ đến mẫu nào trước?

**Gợi ý trả lời:** Strategy phù hợp hơn vì chỉ có một nhóm thuật toán có thể thay thế cho cùng một nhiệm vụ. Chưa có lý do rõ ràng để tạo hai hệ phân cấp như Bridge.

Khi nhận diện Bridge trong một thiết kế thực tế, hãy viết rõ tên hai chiều, liệt kê vài biến thể của mỗi chiều và kiểm tra xem một chiều có thể mở rộng mà không phải sửa chiều còn lại hay không. Nếu câu trả lời là có, hãy xác định giao diện implementor nhỏ nhất mà abstraction cần dùng, rồi kết nối hai phía bằng composition và delegation.
