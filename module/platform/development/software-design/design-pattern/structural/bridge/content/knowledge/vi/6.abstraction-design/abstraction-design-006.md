# Áp dụng nguyên tắc thay thế Liskov trong hệ phân cấp abstraction

Trong mẫu thiết kế **Bridge**, các refined abstraction kế thừa từ abstraction chung để biểu diễn những biến thể chức năng. Client có thể nhận một tham chiếu kiểu abstraction rồi sử dụng các lớp con mà không cần biết lớp cụ thể. Để điều đó đúng về hành vi, mỗi lớp con phải tuân thủ hợp đồng mà abstraction đã công bố. Đây chính là nơi áp dụng **nguyên tắc thay thế Liskov (Liskov Substitution Principle - LSP)**.

LSP yêu cầu một đối tượng thuộc kiểu con có thể thay thế đối tượng thuộc kiểu cha ở mọi nơi chương trình mong đợi kiểu cha mà không làm sai các cam kết hành vi của chương trình. Trong Bridge, điều đó có nghĩa **MonthlyReport** và **AuditReport** có thể được truyền vào nơi nhận **Report**; các lớp này có thể tạo nội dung khác nhau, nhưng vẫn phải giữ ý nghĩa của thao tác mà **Report** cam kết.

LSP không yêu cầu mọi lớp con tạo ra kết quả giống hệt nhau. Nó yêu cầu các lớp con có thể được sử dụng theo cùng hợp đồng. Ví dụ, báo cáo HTML và báo cáo Markdown có cú pháp khác nhau nhưng đều phải là tài liệu hợp lệ theo hợp đồng của chức năng xuất báo cáo.

## 1. Hợp đồng của abstraction là chuẩn để đánh giá lớp con

Trước khi tạo refined abstraction, hãy xác định hợp đồng của abstraction. Hợp đồng không chỉ gồm tên và kiểu trả về của phương thức. Nó còn bao gồm:

- **Tiền điều kiện:** Những điều kiện mà caller phải đáp ứng trước khi gọi thao tác.
- **Hậu điều kiện:** Kết quả và trạng thái mà thao tác bảo đảm sau khi thực hiện thành công.
- **Bất biến:** Những điều kiện phải luôn đúng đối với đối tượng trong suốt vòng đời hợp lệ.
- **Ngữ nghĩa lỗi:** Những lỗi có thể xảy ra, ý nghĩa của chúng và trạng thái đối tượng sau lỗi.

Một lớp con tuân thủ LSP khi nó giữ các cam kết này:

| Thành phần hợp đồng | Lớp con cần bảo đảm |
|---|---|
| Tiền điều kiện | Không yêu cầu caller đáp ứng điều kiện chặt hơn lớp cha |
| Hậu điều kiện | Không cung cấp cam kết yếu hơn lớp cha |
| Bất biến | Không phá vỡ trạng thái hợp lệ mà lớp cha đã quy định |
| Hành vi quan sát được | Không làm thay đổi ý nghĩa mà caller dựa vào khi dùng kiểu cha |
| Xử lý lỗi | Không tạo ra kiểu lỗi hoặc trạng thái thất bại trái với hợp đồng chung |

Nói cách khác, lớp con có thể mở rộng khả năng, bổ sung dữ liệu hoặc chuyên biệt hóa kết quả, nhưng vẫn phải giữ những gì abstraction đã hứa.

## 2. LSP trong cấu trúc Bridge

Bridge có hai hệ kiểu riêng. Ở chiều abstraction, lớp con kế thừa từ abstraction. Ở chiều implementor, các concrete implementor thực hiện cùng một hợp đồng. Composition nối hai chiều bằng một tham chiếu có kiểu trừu tượng.

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -DocumentRenderer renderer
        +export() String
        #title() String
        #paragraphs() List
    }
    class MonthlyReport
    class AuditReport
    class DocumentRenderer {
        <<Implementor>>
        +render(title, paragraphs) String
    }
    class HtmlRenderer
    class MarkdownRenderer

    Report <|-- MonthlyReport
    Report <|-- AuditReport
    DocumentRenderer <|.. HtmlRenderer
    DocumentRenderer <|.. MarkdownRenderer
    Report --> DocumentRenderer : delegates
~~~

Trong sơ đồ:

- **Report** quy định chức năng xuất tài liệu mà mọi loại báo cáo phải cung cấp.
- **MonthlyReport** và **AuditReport** là refined abstraction. Chúng chuyên biệt hóa tiêu đề và nội dung, đồng thời giữ hợp đồng của **Report**.
- **DocumentRenderer** định nghĩa khả năng kết xuất mà abstraction cần.
- **HtmlRenderer** và **MarkdownRenderer** là các implementor thay thế được cho nhau theo hợp đồng kết xuất.
- **Report** sử dụng **DocumentRenderer** bằng composition. Nó không cần kiểm tra lớp cụ thể trước khi gọi.

LSP áp dụng trực tiếp cho quan hệ kế thừa ở chiều abstraction: mọi lớp con của **Report** phải có thể thay thế **Report**. Một yêu cầu tương tự cũng áp dụng cho các lớp thực hiện **DocumentRenderer**: mọi renderer phải thực hiện đúng ý nghĩa mà abstraction trông đợi. Tuy nhiên, trọng tâm của bài này là cách giữ LSP trong hệ phân cấp abstraction.

## 3. Ví dụ Java: các refined abstraction có thể thay thế nhau

Giả sử hợp đồng **Report** được xác định như sau:

- Mọi báo cáo hợp lệ đều có tiêu đề không rỗng.
- Mọi báo cáo có ít nhất một đoạn nội dung hợp lệ.
- Caller có thể gọi **export()** mà không phải kiểm tra loại báo cáo hoặc cung cấp điều kiện riêng cho từng lớp con.
- **export()** trả về tài liệu không rỗng, được kết xuất qua implementor đã được truyền vào.
- Loại báo cáo quyết định nội dung; renderer quyết định định dạng biểu diễn.

Mã Java dưới đây giữ quy trình xuất trong phương thức **final** của abstraction. Các lớp con chỉ cung cấp dữ liệu nghiệp vụ qua những điểm mở rộng được xác định.

~~~java
import java.util.List;
import java.util.Objects;

// Implementor: mọi renderer phải tạo tài liệu từ dữ liệu trung lập.
interface DocumentRenderer {
    String render(String title, List<String> paragraphs);
}

final class HtmlRenderer implements DocumentRenderer {
    @Override
    public String render(String title, List<String> paragraphs) {
        StringBuilder html = new StringBuilder("<article><h1>")
                .append(escape(title))
                .append("</h1>");

        for (String paragraph : paragraphs) {
            html.append("<p>")
                    .append(escape(paragraph))
                    .append("</p>");
        }
        return html.append("</article>").toString();
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}

final class MarkdownRenderer implements DocumentRenderer {
    @Override
    public String render(String title, List<String> paragraphs) {
        StringBuilder markdown = new StringBuilder("# ")
                .append(title)
                .append("\n\n");

        for (String paragraph : paragraphs) {
            markdown.append(paragraph).append("\n\n");
        }
        return markdown.toString();
    }
}

// Abstraction: hợp đồng chung cho mọi loại báo cáo.
abstract class Report {
    private final DocumentRenderer renderer;

    protected Report(DocumentRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    protected abstract String title();

    protected abstract List<String> paragraphs();

    public final String export() {
        String reportTitle = Objects.requireNonNull(title(), "title");
        if (reportTitle.isBlank()) {
            throw new IllegalStateException("Report title must not be blank");
        }

        List<String> body = List.copyOf(
                Objects.requireNonNull(paragraphs(), "paragraphs"));
        if (body.isEmpty()) {
            throw new IllegalStateException("Report must contain paragraphs");
        }
        for (String paragraph : body) {
            if (paragraph.isBlank()) {
                throw new IllegalStateException(
                        "Report paragraphs must not be blank");
            }
        }

        String result = renderer.render(reportTitle, body);
        if (result == null || result.isBlank()) {
            throw new IllegalStateException(
                    "Renderer must return a non-empty document");
        }
        return result;
    }
}

// Refined Abstraction: chuyên biệt hóa dữ liệu báo cáo tháng.
final class MonthlyReport extends Report {
    MonthlyReport(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Báo cáo tháng";
    }

    @Override
    protected List<String> paragraphs() {
        return List.of(
                "Doanh thu tăng 8% so với tháng trước.",
                "Tỷ lệ khách hàng quay lại đạt 42%.");
    }
}

// Refined Abstraction: chuyên biệt hóa dữ liệu báo cáo kiểm toán.
final class AuditReport extends Report {
    AuditReport(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected String title() {
        return "Báo cáo kiểm toán";
    }

    @Override
    protected List<String> paragraphs() {
        return List.of(
                "Có 3 giao dịch cần được rà soát.",
                "Mọi thay đổi phải có dấu vết kiểm tra.");
    }
}

public class AbstractionLspDemo {
    // Client chỉ phụ thuộc vào abstraction.
    static String publish(Report report) {
        return report.export();
    }

    public static void main(String[] args) {
        Report monthly = new MonthlyReport(new HtmlRenderer());
        Report audit = new AuditReport(new MarkdownRenderer());

        System.out.println(publish(monthly));
        System.out.println(publish(audit));
    }
}
~~~

Client **publish()** chỉ nhận **Report**. Nó không cần biết đối tượng là báo cáo tháng hay báo cáo kiểm toán, cũng không cần biết renderer là HTML hay Markdown. Hai refined abstraction thay thế được cho nhau ở vị trí kiểu cha vì chúng cùng tuân thủ hợp đồng xuất tài liệu.

Hai kết quả không giống nhau: tiêu đề và nội dung khác nhau theo nghiệp vụ, còn cú pháp đầu ra khác nhau theo renderer. Nhưng cả hai đều đáp ứng cam kết của **Report**: có nội dung hợp lệ và trả về tài liệu không rỗng.

Trong ví dụ, **export()** được khai báo **final** để giữ trình tự kiểm tra dữ liệu và ủy quyền thống nhất. Đây là một lựa chọn thiết kế giúp bảo vệ hợp đồng. Nếu hệ thống cần cho lớp con tùy chỉnh quy trình xuất, phương thức có thể được mở rộng, nhưng mọi override vẫn phải tuân thủ cùng tiền điều kiện, hậu điều kiện và bất biến.

## 4. Vi phạm LSP khi lớp con thêm tiền điều kiện

Giả sử hợp đồng của **Report.export()** cho phép client xuất bất kỳ báo cáo hợp lệ nào. Để minh họa lỗi, giả sử một thiết kế cho phép lớp con ghi đè **export()**. Lớp con lại yêu cầu báo cáo phải được phê duyệt trước khi xuất. Đoạn dưới chỉ là phần thân phương thức minh họa, không phải lớp hoàn chỉnh:

~~~java
// Giả sử export() của Report không được khai báo final.
@Override
public String export() {
    if (!approved) {
        throw new IllegalStateException("Report is not approved");
    }
    return super.export();
}
~~~

Đây là ví dụ minh họa về việc **tăng cường tiền điều kiện**. Caller trước đó có thể gọi **export()** trên một **Report** hợp lệ mà không cần biết trạng thái phê duyệt. Khi thay đối tượng bằng **ApprovedOnlyReport**, cùng lời gọi có thể thất bại vì một điều kiện bổ sung mà kiểu cha không quy định. Client dùng kiểu **Report** không còn được bảo đảm hành vi như trước.

Cách xử lý phụ thuộc vào quy tắc nghiệp vụ:

- Nếu mọi báo cáo đều phải được phê duyệt trước khi xuất, hãy đưa trạng thái và quy tắc phê duyệt vào hợp đồng chung của **Report**, để mọi subtype cùng tuân thủ.
- Nếu chỉ một nhóm báo cáo có quy trình phê duyệt riêng, hãy mô hình hóa bước phê duyệt thành một dịch vụ hoặc chính sách riêng mà client gọi trước khi xuất.
- Nếu một đối tượng chưa thể xuất theo bản chất của nó, đừng đưa nó vào hệ phân cấp abstraction cam kết rằng mọi đối tượng đều xuất được. Có thể dùng một kiểu riêng như **ReportDraft** và chỉ chuyển thành **Report** có thể xuất sau khi hoàn tất.

Không nên âm thầm đưa điều kiện riêng của một lớp con vào một phương thức mà caller chỉ nhìn thấy qua kiểu cha.

## 5. Vi phạm LSP khi làm yếu hậu điều kiện hoặc phá bất biến

Một lớp con cũng vi phạm LSP nếu không giữ được kết quả mà abstraction đã cam kết. Ví dụ:

- **MonthlyReport** trả về chuỗi rỗng dù **Report.export()** cam kết trả về tài liệu không rỗng.
- **AuditReport** trả về **null** để báo rằng loại báo cáo này chưa hỗ trợ xuất.
- Một subtype tạo nội dung không hợp lệ khiến renderer không thể xử lý, dù hợp đồng của **Report** hứa rằng dữ liệu đưa sang renderer luôn hợp lệ.
- Một subtype thay đổi renderer sau mỗi lần gọi khiến cùng một đối tượng không còn giữ được cấu hình triển khai ổn định đã cam kết.

Các trường hợp trên làm suy yếu hậu điều kiện hoặc phá bất biến của kiểu cha. Trong ví dụ Java, **Report.export()** kiểm tra tiêu đề, danh sách đoạn và kết quả kết xuất để bảo vệ một phần các bất biến đó. Việc kiểm tra không thay thế cho thiết kế đúng: các lớp con vẫn cần cung cấp dữ liệu đúng ý nghĩa nghiệp vụ và renderer vẫn phải tuân thủ hợp đồng của nó.

## 6. LSP không có nghĩa các subtype phải giống nhau

Một hiểu nhầm thường gặp là nếu hai lớp con thay thế được cho lớp cha thì chúng phải có cùng dữ liệu, cùng thuật toán hoặc cùng kết quả. Điều đó không đúng.

| Khác biệt được phép | Cam kết phải giữ |
|---|---|
| Tiêu đề và nội dung báo cáo khác nhau | Tiêu đề và nội dung đều hợp lệ |
| Một subtype có thêm thông tin nghiệp vụ | Thao tác chung của lớp cha vẫn hoạt động |
| Renderer tạo HTML, renderer khác tạo Markdown | Cả hai trả về tài liệu hợp lệ theo hợp đồng |
| Cách tính dữ liệu nội bộ khác nhau | Kết quả vẫn đáp ứng ý nghĩa nghiệp vụ mà abstraction hứa |
| Subtype có thêm thao tác riêng | Caller chỉ dùng kiểu cha vẫn không bị ảnh hưởng |

LSP tập trung vào khả năng thay thế theo hành vi, không phải sự đồng nhất về chi tiết cài đặt. Một **AuditReport** có thể bổ sung thao tác kiểm tra dấu vết, nhưng nếu nó được truyền vào hàm nhận **Report**, lời gọi **export()** vẫn phải có ý nghĩa và kết quả như hợp đồng chung.

## 7. Kiểm tra LSP trong hệ phân cấp abstraction

Khi thêm refined abstraction mới, hãy đánh giá nó bằng cùng một bộ kiểm tra hợp đồng mà các lớp con hiện có phải vượt qua.

| Kiểm tra | Câu hỏi cần trả lời | Dấu hiệu vi phạm |
|---|---|---|
| Có thể thay thế | Có thể truyền subtype vào mọi hàm nhận abstraction không? | Client phải kiểm tra kiểu cụ thể |
| Tiền điều kiện | Caller có phải cung cấp thêm thông tin hoặc trạng thái riêng không? | Subtype từ chối lời gọi mà lớp cha cho phép |
| Hậu điều kiện | Kết quả có đáp ứng cam kết chung không? | Trả về null, rỗng hoặc kết quả sai ý nghĩa |
| Bất biến | Trạng thái đối tượng có luôn hợp lệ không? | Subtype làm mất cấu hình hoặc trạng thái cần thiết |
| Lỗi | Lỗi và trạng thái sau lỗi có nhất quán không? | Subtype phát sinh lỗi bất ngờ hoặc để lại trạng thái dở dang |
| Độc lập với implementor | Subtype có hoạt động với mọi renderer hợp lệ không? | Subtype ép dùng một lớp renderer cụ thể |

Có thể viết một bài kiểm tra hợp đồng dùng chung:

~~~java
static void assertReportContract(Report report) {
    String document = report.export();
    if (document == null || document.isBlank()) {
        throw new AssertionError("A report must export a document");
    }
}
~~~

Sau đó áp dụng cho từng refined abstraction:

~~~java
assertReportContract(new MonthlyReport(new HtmlRenderer()));
assertReportContract(new MonthlyReport(new MarkdownRenderer()));
assertReportContract(new AuditReport(new HtmlRenderer()));
assertReportContract(new AuditReport(new MarkdownRenderer()));
~~~

Đây là kiểm tra hợp đồng tối thiểu. Trong dự án thực tế, hãy bổ sung kiểm tra nội dung, tiêu đề, xử lý dữ liệu biên và các lỗi mà abstraction công bố. Việc chạy cùng bộ kiểm tra với nhiều tổ hợp giúp phát hiện subtype hoặc renderer chỉ hoạt động trong một cấu hình cụ thể.

## 8. Refactor một refined abstraction đang vi phạm LSP

Giả sử một lớp con của **Report** kiểm tra trạng thái phê duyệt riêng trong **export()**, hoặc trả về tài liệu rỗng khi không có dữ liệu. Hãy refactor theo trình tự:

1. **Viết rõ hợp đồng của kiểu cha.** Ghi lại tiền điều kiện, hậu điều kiện, bất biến và ngữ nghĩa lỗi của **Report**.
2. **Tìm điều kiện bổ sung trong lớp con.** Xác định subtype có yêu cầu caller cung cấp trạng thái riêng, từ chối thao tác hợp lệ hoặc thay đổi kết quả theo cách trái với cam kết chung không.
3. **Xác định đúng ranh giới nghiệp vụ.** Nếu trạng thái phê duyệt là quy tắc chung, đưa nó vào hợp đồng chung. Nếu chỉ là một năng lực riêng, tách thành chính sách hoặc dịch vụ riêng.
4. **Giữ abstraction phụ thuộc vào implementor contract.** Subtype không được ép dùng **HtmlRenderer** hoặc **MarkdownRenderer**; nó phải làm việc với **DocumentRenderer**.
5. **Chạy lại bộ kiểm tra hợp đồng.** Áp dụng cùng các trường hợp kiểm tra cho tất cả subtype và các renderer được hỗ trợ.
6. **Loại bỏ nhánh kiểm tra kiểu cụ thể ở client.** Nếu client cần viết **instanceof AuditReport**, hãy xem xét liệu hành vi đó có nên thuộc hợp đồng abstraction hoặc một capability riêng hay không.

Đừng sửa LSP bằng cách thêm các nhánh nhận diện từng subtype vào mọi client. Cách đó khiến caller phải biết các lớp cụ thể và làm mất lợi ích thay thế của hệ phân cấp.

## 9. LSP ở phía implementor và quan hệ với composition

Mặc dù bài này tập trung vào hệ phân cấp abstraction, phía implementor cũng cần tuân thủ hợp đồng thay thế. Nếu **DocumentRenderer.render(title, paragraphs)** cam kết trả về tài liệu không rỗng cho dữ liệu hợp lệ, cả **HtmlRenderer** và **MarkdownRenderer** phải giữ cam kết đó.

Composition cho phép thay renderer mà không thay loại báo cáo. Tuy nhiên, khả năng thay thế ở thời điểm khởi tạo chỉ có ích khi các implementor thực sự tương thích về hành vi. Một renderer trả về **null**, bỏ qua nội dung hoặc ném lỗi cho dữ liệu hợp lệ sẽ làm hỏng giả định của abstraction.

Do đó, Bridge có thể được kiểm tra theo hai hợp đồng riêng:

- Hợp đồng abstraction: mọi refined abstraction có thể thay thế abstraction chung.
- Hợp đồng implementor: mọi concrete implementor có thể thay thế giao diện triển khai chung.

Hai hợp đồng này gặp nhau tại lời gọi ủy quyền. Abstraction gửi dữ liệu hợp lệ và trông đợi implementor thực hiện đúng cam kết của implementor contract.

## 10. Tự kiểm tra

**Tình huống A:** **Report.export()** cam kết trả về tài liệu không rỗng. **AuditReport.export()** trả về **null** vì báo cáo kiểm toán chưa có dữ liệu. Lớp con có tuân thủ LSP không?

**Gợi ý:** Không. Nó làm yếu hậu điều kiện. Hãy quyết định liệu báo cáo không có dữ liệu vẫn có thể tạo một tài liệu hợp lệ, hay đối tượng đó chưa thuộc loại báo cáo có thể xuất.

**Tình huống B:** **MonthlyReport** thêm phương thức **compareWithPreviousMonth()**, còn **AuditReport** không có phương thức đó. Điều này có tự động vi phạm LSP không?

**Gợi ý:** Không. Lớp con được phép bổ sung khả năng riêng. Việc đó chỉ gây vấn đề nếu caller dùng kiểu **Report** bị buộc phải gọi phương thức riêng hoặc hành vi chung của **Report** bị thay đổi.

**Tình huống C:** Client nhận **Report** nhưng phải kiểm tra **instanceof AuditReport** trước khi gọi **export()**. Đây là dấu hiệu gì?

**Gợi ý:** Có thể hệ phân cấp đang vi phạm khả năng thay thế, hoặc client đang phụ thuộc vào một hành vi chưa được mô hình hóa trong abstraction. Xem lại hợp đồng chung và tách capability nếu chức năng đó thực sự chỉ áp dụng cho một số báo cáo.

Khi thêm một refined abstraction vào Bridge, hãy hỏi liệu client đang dùng kiểu abstraction có thể tiếp tục làm việc mà không biết lớp con là gì hay không. Nếu câu trả lời là có và mọi cam kết hành vi vẫn được giữ, hệ phân cấp abstraction đang tuân thủ tinh thần của Liskov.
