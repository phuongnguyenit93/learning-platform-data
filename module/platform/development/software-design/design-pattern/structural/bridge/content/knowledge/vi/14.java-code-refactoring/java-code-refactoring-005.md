# Giữ hành vi cấp cao trong Abstraction và RefinedAbstraction

Khi refactor mã Java theo Bridge, cần xác định rõ phần hành vi nào thuộc phía **Abstraction** và phần nào thuộc phía **Implementor**. Abstraction điều phối quy trình cấp cao mà client yêu cầu; các **RefinedAbstraction** bổ sung những biến thể của quy trình đó. Implementor cung cấp các thao tác nền tảng để quy trình được thực hiện trên từng công nghệ hoặc backend.

Một lỗi refactor thường gặp là chuyển quá nhiều trách nhiệm sang ConcreteImplementor. Khi đó, renderer hoặc driver bắt đầu quyết định nghiệp vụ như chọn nội dung báo cáo, lọc dữ liệu hay áp dụng chính sách của người dùng. Một lỗi khác là tạo lớp riêng cho từng tổ hợp nghiệp vụ và định dạng, khiến số lớp tăng nhanh. Bridge giữ quy trình và biến thể nghiệp vụ ở phía abstraction, còn chi tiết kỹ thuật ở phía implementation.

Bài học này dùng ví dụ xuất báo cáo để xác định ranh giới trách nhiệm, nhận diện mã cần refactor, tổ chức workflow trong Abstraction, mở rộng hành vi trong RefinedAbstraction và kiểm thử các tổ hợp giữa hai chiều.

## 1. Phân biệt hành vi cấp cao và thao tác nền tảng

Hãy bắt đầu bằng câu hỏi: client đang yêu cầu hệ thống hoàn thành việc gì? Đó thường là hành vi cấp cao. Sau đó hỏi: hệ thống cần những thao tác kỹ thuật nào để hoàn thành việc đó? Đó là phần có thể đưa vào Implementor.

Với chức năng xuất báo cáo:

| Hành vi hoặc thao tác | Vai trò phù hợp | Lý do |
|---|---|---|
| Kiểm tra dữ liệu báo cáo hợp lệ | Abstraction | Quy tắc chung trước khi xuất |
| Điều phối thứ tự chuẩn bị nội dung rồi render | Abstraction | Workflow chung mà client sử dụng |
| Chọn nội dung chi tiết hoặc tóm tắt | RefinedAbstraction | Hai biến thể nghiệp vụ của báo cáo |
| Chọn cách biểu diễn tiêu đề và section thành HTML | ConcreteImplementor | Chi tiết định dạng HTML |
| Chọn cách biểu diễn tiêu đề và section thành Markdown | ConcreteImplementor | Chi tiết định dạng Markdown |
| Tạo kết quả với MIME type và phần mở rộng | ConcreteImplementor | Metadata gắn với định dạng đầu ra |

Abstraction không cần biết HTML dùng thẻ h1 hay Markdown dùng dấu #. ConcreteImplementor cũng không cần biết vì sao một báo cáo chỉ chứa phần tóm tắt. Hai phía giao tiếp qua mô hình dữ liệu và hợp đồng chung.

## 2. Nhận diện vấn đề trong mã trước khi refactor

Giả sử ứng dụng ban đầu có bốn lớp:

- DetailedHtmlReport
- SummaryHtmlReport
- DetailedMarkdownReport
- SummaryMarkdownReport

Mỗi lớp tự kiểm tra dữ liệu, chọn nội dung, định dạng tiêu đề và tạo kết quả. Mã có thể chạy đúng, nhưng các trách nhiệm bị trộn lẫn:

- Quy tắc kiểm tra bị lặp lại ở nhiều lớp.
- Quy trình xuất thay đổi phải sửa nhiều lớp.
- Thêm định dạng mới buộc phải tạo thêm lớp cho từng kiểu báo cáo.
- Thêm kiểu báo cáo mới buộc phải lặp lại logic cho từng định dạng.

Nếu có m biến thể nội dung và n định dạng, cách ghép bằng lớp kết hợp có thể cần khoảng m × n lớp. Vấn đề không nằm ở số lớp tự thân, mà ở việc hai chiều thay đổi bị buộc vào cùng một hệ phân cấp.

Một dấu hiệu khác là lớp xuất báo cáo vừa quyết định nghiệp vụ vừa gọi API định dạng cụ thể:

~~~java
class SummaryHtmlReport {
    String export(ReportSource source) {
        // Kiểm tra dữ liệu.
        // Chọn phần summary.
        // Ghép chuỗi HTML.
        // Gắn metadata của file HTML.
        return "...";
    }
}
~~~

Nếu SummaryMarkdownReport có cùng các bước kiểm tra và chọn nội dung nhưng ghép chuỗi Markdown, phần workflow chung đã bị sao chép. Refactor nên tách workflow, biến thể nội dung và cách định dạng thành các vai trò riêng.

## 3. Phân chia trách nhiệm sau refactor

Thiết kế mục tiêu có hai chiều:

- **Abstraction:** ReportExporter giữ workflow xuất báo cáo.
- **RefinedAbstraction:** DetailedReportExporter và SummaryReportExporter quyết định nội dung nào được đưa vào báo cáo.
- **Implementor:** ReportRenderer khai báo thao tác render mô hình báo cáo.
- **ConcreteImplementor:** HtmlReportRenderer và MarkdownReportRenderer chuyển mô hình chung thành định dạng cụ thể.

Sơ đồ:

~~~mermaid
classDiagram
    class ReportExporter {
        -ReportRenderer renderer
        +export(ReportSource) RenderedReport
        #prepareContent(ReportSource) ReportContent
    }
    class DetailedReportExporter
    class SummaryReportExporter
    class ReportRenderer {
        <<interface>>
        +render(ReportContent) RenderedReport
    }
    class HtmlReportRenderer
    class MarkdownReportRenderer
    ReportExporter *--> ReportRenderer : ủy quyền
    DetailedReportExporter --|> ReportExporter
    SummaryReportExporter --|> ReportExporter
    HtmlReportRenderer ..|> ReportRenderer
    MarkdownReportRenderer ..|> ReportRenderer
~~~

Có hai quan hệ cần phân biệt:

1. DetailedReportExporter và SummaryReportExporter kế thừa ReportExporter để mở rộng phía abstraction.
2. ReportExporter giữ một tham chiếu ReportRenderer để ủy quyền việc định dạng. Đây là composition giữa hai phía Bridge.

Kế thừa được dùng bên trong chiều abstraction; composition nối abstraction với implementation. Không có lớp nào phải kế thừa đồng thời một kiểu báo cáo và một renderer.

## 4. Giữ workflow ổn định trong Abstraction

Abstraction nên sở hữu quy trình chung mà mọi biến thể báo cáo đều phải tuân theo. Ví dụ:

1. Nhận dữ liệu nguồn.
2. Kiểm tra các điều kiện chung.
3. Chuẩn bị nội dung theo biến thể báo cáo.
4. Kiểm tra mô hình nội dung sau khi chuẩn bị.
5. Gọi Implementor để render.
6. Trả kết quả cho client.

Trong Java, có thể dùng một phương thức final làm điểm vào workflow và một phương thức trừu tượng làm điểm mở rộng:

~~~java
abstract class ReportExporter {
    private final ReportRenderer renderer;

    protected ReportExporter(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderedReport export(ReportSource source) {
        Objects.requireNonNull(source, "source");
        validateSource(source);

        ReportContent content = prepareContent(source);
        validateContent(content);

        return Objects.requireNonNull(
                renderer.render(content),
                "renderer result"
        );
    }

    protected abstract ReportContent prepareContent(ReportSource source);

    private void validateSource(ReportSource source) {
        if (source.sections().isEmpty()) {
            throw new IllegalArgumentException(
                    "Report must contain at least one section"
            );
        }
    }

    private void validateContent(ReportContent content) {
        Objects.requireNonNull(content, "content");
        if (content.sections().isEmpty()) {
            throw new IllegalStateException(
                    "Prepared report must contain at least one section"
            );
        }
    }
}
~~~

export() giữ thứ tự các bước và được khai báo final để lớp con không vô tình bỏ qua validation hoặc không gọi renderer. prepareContent() là điểm mở rộng dành cho RefinedAbstraction. Abstraction biết workflow phải diễn ra như thế nào, nhưng không quyết định mỗi loại báo cáo lấy trường nào từ nguồn.

Đây là cách dùng kỹ thuật Template Method bên trong chiều abstraction. Template Method giúp cố định trình tự workflow qua kế thừa; Bridge vẫn được hình thành bởi composition giữa ReportExporter và ReportRenderer. Hai kỹ thuật có thể cùng xuất hiện vì chúng giải quyết hai quan hệ khác nhau.

## 5. Đặt biến thể nghiệp vụ trong RefinedAbstraction

DetailedReportExporter giữ toàn bộ nội dung chi tiết. SummaryReportExporter chọn phần tóm tắt. Cả hai chỉ thay đổi cách chuẩn bị nội dung:

~~~java
final class DetailedReportExporter extends ReportExporter {
    DetailedReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.details()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}

final class SummaryReportExporter extends ReportExporter {
    SummaryReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.summary()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}
~~~

Các lớp này không tạo renderer và không ghép HTML hoặc Markdown. Chúng chỉ quyết định mô hình nội dung mà báo cáo cần có. Khi thêm ComplianceReportExporter, lớp mới có thể chọn những trường phù hợp cho báo cáo tuân thủ mà không sửa HtmlReportRenderer hoặc MarkdownReportRenderer.

Nếu một biến thể chỉ khác một quy tắc nhỏ, có thể dùng một policy hoặc hàm được truyền vào thay vì tạo lớp con mới. Hãy dùng RefinedAbstraction khi biến thể có tên, trách nhiệm và hành vi cấp cao đủ rõ để đáng được biểu diễn thành một loại abstraction.

## 6. Giữ chi tiết định dạng trong ConcreteImplementor

Hợp đồng renderer chỉ nhận mô hình báo cáo đã được chuẩn bị:

~~~java
interface ReportRenderer {
    RenderedReport render(ReportContent content);
}
~~~

HtmlReportRenderer chuyển mô hình chung thành HTML. MarkdownReportRenderer chuyển cùng mô hình thành Markdown. Các lớp này không kiểm tra chính sách báo cáo chi tiết hay tóm tắt; chúng chỉ định dạng dữ liệu đã nhận.

~~~java
final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("<!doctype html><html><body><h1>")
                .append(escapeHtml(content.title()))
                .append("</h1>");

        for (ReportSection section : content.sections()) {
            out.append("<section><h2>")
                    .append(escapeHtml(section.heading()))
                    .append("</h2><p>")
                    .append(escapeHtml(section.body()))
                    .append("</p></section>");
        }
        out.append("</body></html>");

        return new RenderedReport(
                out.toString(),
                "text/html; charset=UTF-8",
                ".html"
        );
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

final class MarkdownReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(content.title()).append("\n\n");

        for (ReportSection section : content.sections()) {
            out.append("## ").append(section.heading()).append("\n\n")
                    .append(section.body()).append("\n\n");
        }

        return new RenderedReport(
                out.toString(),
                "text/markdown; charset=UTF-8",
                ".md"
        );
    }
}
~~~

HtmlReportRenderer xử lý escape các ký tự có ý nghĩa đặc biệt trong HTML. Đây là trách nhiệm của renderer HTML vì nó gắn với định dạng đầu ra. MarkdownReportRenderer tạo cú pháp Markdown và metadata tương ứng. Nếu sau này cần PDF, ta thêm PdfReportRenderer mà không thay đổi cách chọn nội dung của các RefinedAbstraction.

## 7. Ví dụ Java hoàn chỉnh sau refactor

Đoạn mã dưới đây ghép các thành phần thành một ví dụ có thể chạy độc lập. Ví dụ dùng Java 17 vì sử dụng record và Stream.toList().

~~~java
import java.util.List;
import java.util.Objects;

record SourceSection(String heading, String details, String summary) {
    SourceSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(details, "details");
        Objects.requireNonNull(summary, "summary");
    }
}

record ReportSource(String title, List<SourceSection> sections) {
    ReportSource {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record ReportSection(String heading, String body) {
    ReportSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(body, "body");
    }
}

record ReportContent(String title, List<ReportSection> sections) {
    ReportContent {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderedReport(
        String content,
        String mediaType,
        String fileExtension
) {
    RenderedReport {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
        Objects.requireNonNull(fileExtension, "fileExtension");
    }
}

interface ReportRenderer {
    RenderedReport render(ReportContent content);
}

final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("<!doctype html><html><body><h1>")
                .append(escapeHtml(content.title()))
                .append("</h1>");

        for (ReportSection section : content.sections()) {
            out.append("<section><h2>")
                    .append(escapeHtml(section.heading()))
                    .append("</h2><p>")
                    .append(escapeHtml(section.body()))
                    .append("</p></section>");
        }
        out.append("</body></html>");

        return new RenderedReport(
                out.toString(),
                "text/html; charset=UTF-8",
                ".html"
        );
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

final class MarkdownReportRenderer implements ReportRenderer {
    @Override
    public RenderedReport render(ReportContent content) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(content.title()).append("\n\n");

        for (ReportSection section : content.sections()) {
            out.append("## ").append(section.heading()).append("\n\n")
                    .append(section.body()).append("\n\n");
        }

        return new RenderedReport(
                out.toString(),
                "text/markdown; charset=UTF-8",
                ".md"
        );
    }
}

abstract class ReportExporter {
    private final ReportRenderer renderer;

    protected ReportExporter(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderedReport export(ReportSource source) {
        Objects.requireNonNull(source, "source");
        if (source.sections().isEmpty()) {
            throw new IllegalArgumentException(
                    "Report must contain at least one section"
            );
        }

        ReportContent content = prepareContent(source);
        if (content.sections().isEmpty()) {
            throw new IllegalStateException(
                    "Prepared report must contain at least one section"
            );
        }
        return Objects.requireNonNull(
                renderer.render(content),
                "renderer result"
        );
    }

    protected abstract ReportContent prepareContent(ReportSource source);
}

final class DetailedReportExporter extends ReportExporter {
    DetailedReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.details()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}

final class SummaryReportExporter extends ReportExporter {
    SummaryReportExporter(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportContent prepareContent(ReportSource source) {
        List<ReportSection> sections = source.sections().stream()
                .map(section -> new ReportSection(
                        section.heading(),
                        section.summary()
                ))
                .toList();
        return new ReportContent(source.title(), sections);
    }
}

public class BridgeRefactoringDemo {
    public static void main(String[] args) {
        ReportSource source = new ReportSource(
                "Kết quả kinh doanh",
                List.of(
                        new SourceSection(
                                "Doanh thu",
                                "Doanh thu quý này tăng 12% so với quý trước.",
                                "Doanh thu tăng 12%."
                        ),
                        new SourceSection(
                                "Khách hàng",
                                "Có 240 khách hàng mới trong quý này.",
                                "Có thêm 240 khách hàng."
                        )
                )
        );

        ReportExporter detailedHtml =
                new DetailedReportExporter(new HtmlReportRenderer());
        ReportExporter summaryMarkdown =
                new SummaryReportExporter(new MarkdownReportRenderer());

        RenderedReport html = detailedHtml.export(source);
        RenderedReport markdown = summaryMarkdown.export(source);

        System.out.println(html.mediaType() + " " + html.fileExtension());
        System.out.println(markdown.mediaType() + " " + markdown.fileExtension());
    }
}
~~~

Đoạn mã tạo hai tổ hợp: báo cáo chi tiết ở định dạng HTML và báo cáo tóm tắt ở định dạng Markdown. Có thể tạo thêm báo cáo chi tiết Markdown hoặc báo cáo tóm tắt HTML bằng cách thay renderer được truyền vào constructor. Không cần viết lớp mới cho từng tổ hợp.

## 8. Quy trình refactor từ mã kết hợp sang Bridge

Khi chuyển một codebase hiện có, nên thực hiện từng bước nhỏ để giữ hành vi:

1. **Liệt kê các chiều thay đổi.** Ghi nhận các biến thể nghiệp vụ, chẳng hạn báo cáo chi tiết/tóm tắt, và các biến thể kỹ thuật, chẳng hạn HTML/Markdown/PDF.
2. **Xác định workflow chung.** Tìm các bước lặp lại ở mọi lớp: kiểm tra đầu vào, chuẩn bị, gọi renderer và trả kết quả.
3. **Trích xuất mô hình dữ liệu chung.** Tạo ReportSource, ReportContent và RenderedReport hoặc các kiểu tương đương phù hợp với miền bài toán.
4. **Trích xuất Implementor.** Tạo ReportRenderer chỉ chứa thao tác định dạng mà abstraction cần.
5. **Di chuyển chi tiết backend.** Đưa mã ghép HTML, Markdown hoặc PDF vào từng ConcreteImplementor.
6. **Tạo Abstraction.** Chuyển workflow chung vào ReportExporter; kiểm tra dữ liệu và ủy quyền render tại một điểm.
7. **Tạo RefinedAbstraction.** Chuyển quy tắc chọn nội dung của từng loại báo cáo vào lớp con hoặc policy tương ứng.
8. **Lắp ráp bằng composition.** Truyền renderer qua constructor tại composition root hoặc factory.
9. **So sánh hành vi cũ và mới.** Dùng cùng dữ liệu đầu vào, so sánh nội dung, metadata và lỗi trước khi loại bỏ các lớp kết hợp cũ.

Không cần chuyển toàn bộ hệ thống trong một lần. Có thể giữ facade hoặc factory cũ để tạo các tổ hợp mới ở bên trong, sau đó di chuyển caller từng phần.

## 9. Những gì nên và không nên đặt trong Abstraction

Abstraction nên giữ:

- API cấp cao mà client sử dụng.
- Workflow chung và thứ tự các bước phải tuân theo.
- Kiểm tra hoặc chuẩn hóa đầu vào có ý nghĩa với mọi biến thể.
- Tham chiếu đến Implementor và điểm ủy quyền.
- Các bất biến mà mọi RefinedAbstraction phải giữ.

Abstraction không nên giữ:

- Tên lớp cụ thể như HtmlReportRenderer hoặc MarkdownReportRenderer.
- Nhánh if (renderer instanceof HtmlReportRenderer) để chọn định dạng.
- Chi tiết tạo thẻ HTML, escape cú pháp Markdown hoặc cấu hình thư viện PDF.
- Quy tắc chỉ áp dụng cho một loại báo cáo.
- Logic tạo backend hoặc đọc credential của backend.

RefinedAbstraction nên giữ:

- Biến thể hành vi cấp cao có ý nghĩa với client.
- Quy tắc lựa chọn hoặc biến đổi dữ liệu thuộc biến thể đó.
- Các hook chuyên biệt cần thiết để tham gia workflow chung.

RefinedAbstraction không nên:

- Sao chép toàn bộ phương thức export() của lớp cha.
- Tự tạo ConcreteImplementor bên trong mỗi phương thức.
- Biết chi tiết định dạng của backend.
- Gọi trực tiếp SDK của renderer hoặc kiểm tra lớp renderer cụ thể.

## 10. Kiểm thử sau refactor

Sau khi tách hai chiều, kiểm thử nên chứng minh workflow chung được giữ nguyên và các biến thể có thể kết hợp độc lập.

| Phạm vi | Điều cần xác nhận |
|---|---|
| Abstraction | export() luôn kiểm tra dữ liệu và gọi renderer đúng thứ tự |
| RefinedAbstraction | Báo cáo chi tiết dùng details; báo cáo tóm tắt dùng summary |
| ConcreteImplementor | HTML renderer tạo HTML hợp lệ; Markdown renderer tạo cú pháp Markdown phù hợp |
| Composition | Mỗi biến thể báo cáo có thể kết hợp với từng renderer |
| Tương thích | Kết quả và lỗi của các caller hiện tại được giữ theo yêu cầu migration |

Có thể dùng một FakeReportRenderer để kiểm tra abstraction mà không phụ thuộc vào định dạng thật. Fake ghi lại ReportContent nhận được; test xác nhận DetailedReportExporter và SummaryReportExporter đã chuẩn bị đúng dữ liệu. Sau đó, kiểm thử riêng từng renderer để xác nhận định dạng đầu ra.

Nên có ít nhất một kiểm thử cho mỗi ô trong ma trận kết hợp:

| | HTML | Markdown |
|---|---|---|
| Báo cáo chi tiết | Chi tiết + HTML | Chi tiết + Markdown |
| Báo cáo tóm tắt | Tóm tắt + HTML | Tóm tắt + Markdown |

Nếu thêm PDF, chỉ cần mở rộng cột kiểm thử renderer. Nếu thêm loại báo cáo tuân thủ, mở rộng hàng kiểm thử RefinedAbstraction. Ma trận giúp nhận ra sớm trường hợp một biến thể chỉ hoạt động với một backend do vô tình phụ thuộc vào chi tiết riêng.

## 11. Những lỗi refactor thường gặp

**Để ConcreteImplementor quyết định nội dung nghiệp vụ.** Renderer không nên tự chọn phần tóm tắt hoặc lọc section theo vai trò người dùng. Đưa chính sách nội dung về RefinedAbstraction hoặc tầng nghiệp vụ.

**Để Abstraction biết định dạng cụ thể.** Nhánh kiểm tra instanceof HtmlReportRenderer làm giảm khả năng thay thế. Hãy gọi hợp đồng ReportRenderer.

**Sao chép workflow ở từng RefinedAbstraction.** Khi lớp con tự viết lại toàn bộ export(), các bước validation và xử lý kết quả sẽ nhanh chóng lệch nhau. Giữ workflow trong phương thức chung của Abstraction và chỉ mở hook cần thiết.

**Tạo quá nhiều lớp con cho thay đổi nhỏ.** Không phải mọi tùy chọn đều cần một RefinedAbstraction mới. Dùng policy hoặc tham số có kiểu khi biến thể không tạo thành một loại hành vi cấp cao độc lập.

**Đưa quá nhiều logic vào phương thức template.** Abstraction nên điều phối workflow và giữ bất biến chung. Nếu phương thức này trở thành nơi xử lý mọi quy tắc nghiệp vụ, hãy tách dịch vụ hoặc policy riêng.

**Không kiểm tra kết quả sau refactor.** Mã mới có thể đúng về cấu trúc nhưng thay đổi thứ tự section, metadata, encoding hoặc cách xử lý lỗi. So sánh đầu ra cũ và mới trên dữ liệu đại diện trước khi chuyển caller.

## 12. Checklist hoàn tất refactor

Trước khi kết thúc, hãy kiểm tra:

1. Workflow cấp cao nằm trong Abstraction và có một điểm vào rõ ràng.
2. RefinedAbstraction chỉ mở rộng biến thể hành vi nghiệp vụ cần thiết.
3. Implementor mô tả các thao tác kỹ thuật mà abstraction cần.
4. ConcreteImplementor giữ toàn bộ chi tiết định dạng hoặc backend.
5. Abstraction không tham chiếu lớp renderer cụ thể và không dùng instanceof để chọn backend.
6. RefinedAbstraction không sao chép workflow chung hoặc tự tạo backend.
7. Hai phía được kết nối bằng composition và có thể mở rộng độc lập.
8. Các tổ hợp abstraction/implementation cần thiết đều được kiểm thử.
9. Đầu ra, metadata, lỗi và bất biến được so sánh với hành vi trước refactor.
10. Factory hoặc composition root là nơi chịu trách nhiệm lắp ráp các tổ hợp.

Khi hành vi cấp cao được giữ trong Abstraction và RefinedAbstraction, mỗi phía có một lý do thay đổi rõ ràng. Abstraction điều phối quy trình chung, các lớp con mô tả biến thể nghiệp vụ, còn ConcreteImplementor tập trung vào cách thực hiện trên từng công nghệ. Cấu trúc này giúp refactor mã Java theo Bridge mà vẫn giữ được hành vi của ứng dụng và giảm sự phụ thuộc giữa các chiều biến thể.
