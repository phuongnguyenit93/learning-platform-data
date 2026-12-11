# Đánh giá thiết kế có nhiều cách diễn giải bằng yêu cầu thay đổi và trách nhiệm thực tế

Khi đọc một thiết kế Java có một lớp giữ tham chiếu đến interface rồi ủy quyền công việc, ta có thể thấy nó giống Bridge hoặc Strategy. Tên lớp như `Renderer`, `Processor`, `Engine` hay `Handler` không đủ để phân loại. Cả hai mẫu đều có thể dùng composition; điều quyết định là **hệ thống cần tách những lý do thay đổi nào và mỗi đối tượng thực sự chịu trách nhiệm về việc gì**.

Bridge phù hợp khi có hai chiều biến thể cần phát triển độc lập: API cấp cao và cách thực hiện các thao tác nền tảng. Strategy phù hợp khi một Context cần chọn giữa nhiều thuật toán hoặc chính sách để hoàn thành cùng một công việc. Một interface có thể đóng vai trò Implementor trong thiết kế này, nhưng có thể là Strategy trong một thiết kế khác. Vai trò đến từ cấu trúc và mục đích tổng thể, không đến từ tên interface.

Bài học này đưa ra một cách đánh giá thiết kế mơ hồ bằng yêu cầu thay đổi thực tế, lập bản đồ trách nhiệm, so sánh hai cách tổ chức cùng một bài toán, rồi chọn cấu trúc có chi phí phù hợp.

## 1. Bắt đầu từ yêu cầu thay đổi, không bắt đầu từ tên mẫu

Khi một thiết kế có vẻ giống cả Bridge lẫn Strategy, hãy hỏi người dùng hoặc nhóm phát triển những thay đổi nào họ dự kiến cần thực hiện. Những câu hỏi sau thường làm rõ vấn đề:

- Có nhiều loại API cấp cao với hành vi riêng cần tồn tại song song không?
- Có nhiều nền tảng, thiết bị hoặc backend khác nhau cùng cung cấp các thao tác nền tảng không?
- Khi thêm một loại API cấp cao, có cần sửa các backend hiện tại không?
- Khi thêm một backend, có cần tạo lại mọi loại API cấp cao không?
- Hay chỉ có một công việc, nhưng thuật toán thực hiện công việc đó có thể thay đổi?

Hai yêu cầu nghe có vẻ gần nhau nhưng dẫn đến thiết kế khác nhau:

| Yêu cầu thực tế | Cách hiểu phù hợp |
|---|---|
| Ứng dụng có chế độ xem tài liệu đầy đủ, tóm tắt và kiểm toán; mỗi chế độ xem có thể xuất qua HTML, Markdown hoặc PDF | Hai chiều độc lập: biến thể API cấp cao và nền tảng xuất. Cân nhắc Bridge |
| Một dịch vụ xuất tài liệu có cùng API; người gọi chỉ cần chọn thuật toán định dạng HTML hoặc Markdown cho một nội dung đã chuẩn bị | Một họ thuật toán thay thế trong cùng Context. Cân nhắc Strategy |
| Một ứng dụng có nhiều loại tài liệu, nhiều backend xuất và từng loại tài liệu có chính sách rút gọn riêng | Có thể cần Bridge cho hai chiều tài liệu/backend và Strategy cho chính sách rút gọn |
| Chỉ có một cách xuất tài liệu và một backend cố định | Có thể chỉ cần một lớp đơn giản và dependency injection; chưa chắc cần Bridge hoặc Strategy |

Đừng thêm một mẫu thiết kế chỉ vì sơ đồ lớp trông quen thuộc. Trước hết hãy chứng minh có một vấn đề thay đổi mà cấu trúc đó giải quyết.

## 2. Lập bản đồ các trách nhiệm thực tế

Sau khi thu thập yêu cầu, hãy mô tả trách nhiệm bằng động từ cụ thể. Ví dụ với hệ thống xuất tài liệu:

| Trách nhiệm | Câu hỏi mà lớp phải trả lời | Vị trí có thể phù hợp |
|---|---|---|
| Điều phối quy trình xuất | Khi nào kiểm tra, chuẩn bị, render và trả kết quả? | Abstraction hoặc Context |
| Chọn nội dung đầy đủ hay tóm tắt | Dữ liệu nào được đưa vào tài liệu? | RefinedAbstraction hoặc chính sách riêng |
| Biểu diễn tiêu đề và đoạn văn thành HTML | Cần tạo cú pháp HTML nào? | ConcreteImplementor nếu thuộc một Bridge |
| Chọn thuật toán định dạng cho một nội dung cố định | Dùng quy tắc định dạng nào? | ConcreteStrategy nếu thuộc một Strategy |
| Tạo và cấu hình backend | Dùng thư viện, endpoint hoặc client nào? | Composition root hoặc factory |
| Kiểm tra dữ liệu nghiệp vụ | Dữ liệu có hợp lệ với chức năng không? | Tầng nghiệp vụ hoặc Abstraction, tùy phạm vi quy tắc |

Một lớp không nên nhận trách nhiệm chỉ vì nó có thể gọi được phương thức. Ví dụ, renderer HTML có thể tạo ra mục lục, nhưng quyết định một báo cáo kiểm toán có cần mục lục hay không là chính sách nội dung. Nếu quyết định đó thay đổi theo loại báo cáo, hãy giữ nó ở phía abstraction hoặc tầng nghiệp vụ.

Tương tự, `Context` không tự động trở thành `Abstraction` chỉ vì nó điều phối. Hãy xem nó có một hệ phân cấp biến thể cấp cao cần phát triển độc lập với interface được ủy quyền hay không.

## 3. Một interface có thể được diễn giải theo hai cách

Giả sử mã có một interface:

~~~java
interface DocumentRenderer {
    String render(DocumentContent content);
}
~~~

Ở đây, `DocumentContent` là kiểu dữ liệu chung đã được ứng dụng chuẩn bị trước khi định dạng.

Và một lớp giữ tham chiếu:

~~~java
final class DocumentExportService {
    private final DocumentRenderer renderer;

    DocumentExportService(DocumentRenderer renderer) {
        this.renderer = java.util.Objects.requireNonNull(
                renderer, "renderer"
        );
    }

    String export(DocumentContent content) {
        return renderer.render(content);
    }
}
~~~

Chỉ nhìn hai đoạn mã này, chưa thể kết luận `DocumentRenderer` là Implementor hay Strategy. Nếu hệ thống chỉ có một `DocumentExportService` và các renderer là những thuật toán định dạng thay thế, `DocumentRenderer` đang đóng vai trò Strategy.

Nếu hệ thống có nhiều biến thể API cấp cao như `FullDocumentView`, `SummaryDocumentView` và `AuditDocumentView`, đồng thời các biến thể này cần kết hợp độc lập với các nền tảng HTML, Markdown và PDF, interface renderer có thể là Implementor trong Bridge. Khi đó cần một hệ phân cấp abstraction thật sự, không chỉ đổi tên `DocumentExportService` thành `Abstraction`.

**Cùng một chữ ký interface có thể xuất hiện trong nhiều mẫu. Vai trò được xác định bởi lý do thay đổi và quan hệ giữa các lớp xung quanh nó.**

## 4. Dấu hiệu cho thấy thiết kế cần Bridge

Hãy tìm hai nhóm thay đổi riêng:

**Nhóm thứ nhất: biến thể của API cấp cao.** Ví dụ, một hệ thống tài liệu có các chế độ xem đầy đủ, tóm tắt và kiểm toán. Mỗi chế độ xem có thể áp dụng quy tắc nghiệp vụ khác nhau để chọn nội dung. Client sử dụng các API cấp cao tương ứng.

**Nhóm thứ hai: biến thể của cách thực hiện nền tảng.** Cùng nội dung đã được chọn có thể được biểu diễn bằng HTML, Markdown hoặc PDF. Mỗi backend dùng thư viện và cách xử lý riêng.

Nếu hai nhóm cần mở rộng độc lập, Bridge tạo ra:

- `DocumentView` là Abstraction.
- `FullDocumentView`, `SummaryDocumentView` và `AuditDocumentView` là RefinedAbstraction.
- `DocumentRenderer` là Implementor.
- `HtmlDocumentRenderer`, `MarkdownDocumentRenderer` và `PdfDocumentRenderer` là ConcreteImplementor.

Ma trận kết hợp minh họa lợi ích:

| Biến thể API cấp cao | HTML | Markdown | PDF |
|---|---|---|---|
| Đầy đủ | Đầy đủ + HTML | Đầy đủ + Markdown | Đầy đủ + PDF |
| Tóm tắt | Tóm tắt + HTML | Tóm tắt + Markdown | Tóm tắt + PDF |
| Kiểm toán | Kiểm toán + HTML | Kiểm toán + Markdown | Kiểm toán + PDF |

Khi thêm một chế độ xem, ta mở rộng phía Abstraction. Khi thêm định dạng, ta mở rộng phía Implementor. Không cần tạo một lớp riêng cho từng ô trong ma trận.

## 5. Ví dụ Bridge: hai chiều có trách nhiệm độc lập

Trong ví dụ này, `DocumentView` điều phối quy trình. Các lớp con chọn nội dung. `DocumentRenderer` cung cấp những thao tác định dạng nền tảng; mỗi renderer hiện thực các thao tác đó theo định dạng riêng.

Ví dụ dùng `record` và `List.copyOf`, nên cần Java 16 trở lên.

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

record Document(String title, List<SourceSection> sections) {
    Document {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderResult(String content, String mediaType) {
    RenderResult {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
    }
}

// Implementor: các thao tác nền tảng mà DocumentView cần.
interface DocumentRenderer {
    void beginDocument(String title);
    void writeHeading(String heading);
    void writeParagraph(String paragraph);
    RenderResult finishDocument();
}

// Abstraction: giữ workflow và ủy quyền thao tác định dạng.
abstract class DocumentView {
    private final DocumentRenderer renderer;

    protected DocumentView(DocumentRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderResult render(Document document) {
        Objects.requireNonNull(document, "document");
        if (document.sections().isEmpty()) {
            throw new IllegalArgumentException(
                    "document must contain at least one section"
            );
        }

        renderer.beginDocument(document.title());
        renderSections(document.sections());
        return Objects.requireNonNull(
                renderer.finishDocument(),
                "render result"
        );
    }

    protected abstract void renderSections(List<SourceSection> sections);

    protected final void heading(String value) {
        renderer.writeHeading(value);
    }

    protected final void paragraph(String value) {
        renderer.writeParagraph(value);
    }
}

// RefinedAbstraction: chọn nội dung chi tiết.
final class FullDocumentView extends DocumentView {
    FullDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected void renderSections(List<SourceSection> sections) {
        for (SourceSection section : sections) {
            heading(section.heading());
            paragraph(section.details());
        }
    }
}

// RefinedAbstraction: chọn nội dung tóm tắt.
final class SummaryDocumentView extends DocumentView {
    SummaryDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected void renderSections(List<SourceSection> sections) {
        for (SourceSection section : sections) {
            heading(section.heading());
            paragraph(section.summary());
        }
    }
}

// ConcreteImplementor: biểu diễn các thao tác thành HTML.
final class HtmlDocumentRenderer implements DocumentRenderer {
    private final StringBuilder output = new StringBuilder();

    @Override
    public void beginDocument(String title) {
        output.setLength(0);
        output.append("<!doctype html><html><body><h1>")
                .append(escape(title))
                .append("</h1>");
    }

    @Override
    public void writeHeading(String heading) {
        output.append("<h2>").append(escape(heading)).append("</h2>");
    }

    @Override
    public void writeParagraph(String paragraph) {
        output.append("<p>").append(escape(paragraph)).append("</p>");
    }

    @Override
    public RenderResult finishDocument() {
        output.append("</body></html>");
        return new RenderResult(
                output.toString(),
                "text/html; charset=UTF-8"
        );
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

// ConcreteImplementor: biểu diễn cùng thao tác thành Markdown.
final class MarkdownDocumentRenderer implements DocumentRenderer {
    private final StringBuilder output = new StringBuilder();

    @Override
    public void beginDocument(String title) {
        output.setLength(0);
        output.append("# ").append(title).append("\n\n");
    }

    @Override
    public void writeHeading(String heading) {
        output.append("## ").append(heading).append("\n\n");
    }

    @Override
    public void writeParagraph(String paragraph) {
        output.append(paragraph).append("\n\n");
    }

    @Override
    public RenderResult finishDocument() {
        return new RenderResult(
                output.toString(),
                "text/markdown; charset=UTF-8"
        );
    }
}

public class BridgeDecisionExample {
    public static void main(String[] args) {
        Document document = new Document(
                "Thiết kế phần mềm",
                List.of(
                        new SourceSection(
                                "Bridge",
                                "Bridge tách API cấp cao khỏi thao tác nền tảng.",
                                "Bridge tách hai chiều biến thể."
                        ),
                        new SourceSection(
                                "Strategy",
                                "Strategy đóng gói một họ thuật toán thay thế.",
                                "Strategy thay đổi thuật toán."
                        )
                )
        );

        DocumentView fullHtml =
                new FullDocumentView(new HtmlDocumentRenderer());
        DocumentView summaryMarkdown =
                new SummaryDocumentView(new MarkdownDocumentRenderer());

        RenderResult html = fullHtml.render(document);
        RenderResult markdown = summaryMarkdown.render(document);

        System.out.println(html.mediaType());
        System.out.println(markdown.mediaType());
    }
}
~~~

Trách nhiệm được chia theo lý do thay đổi:

- `FullDocumentView` và `SummaryDocumentView` thay đổi khi quy tắc chọn nội dung thay đổi.
- `HtmlDocumentRenderer` và `MarkdownDocumentRenderer` thay đổi khi cách biểu diễn định dạng thay đổi.
- `DocumentView.render()` giữ trình tự chung: kiểm tra, bắt đầu tài liệu, duyệt nội dung và hoàn tất.
- `DocumentRenderer` không quyết định section nào được chọn; nó chỉ cung cấp các thao tác định dạng.

Nếu thêm `PdfDocumentRenderer`, không cần sửa hai lớp view. Nếu thêm `AuditDocumentView`, không cần sửa renderer HTML hoặc Markdown. Đó là bằng chứng cụ thể rằng hai chiều có thể phát triển độc lập.

Ví dụ dùng renderer có trạng thái nội bộ qua `StringBuilder`; vì vậy, mỗi renderer minh họa chỉ nên được dùng cho một lần render tại một thời điểm. Trong ứng dụng đa luồng, hãy tạo instance theo từng tác vụ hoặc thiết kế renderer không giữ trạng thái dùng chung.

## 6. Dấu hiệu cho thấy thiết kế chỉ cần Strategy

Bây giờ thay đổi yêu cầu: ứng dụng chỉ có một API xuất tài liệu. Nội dung đã được chuẩn bị sẵn; caller chỉ muốn chọn cách định dạng đầu ra. Không có các loại `DocumentView` với hành vi cấp cao riêng cần phát triển độc lập.

Khi đó, một Context và một họ Strategy có thể mô tả vấn đề trực tiếp hơn:

Đoạn mã sau dùng lại kiểu `RenderResult` cùng các import `List` và `Objects` đã khai báo ở ví dụ Bridge.

~~~java
record PreparedDocument(String title, List<String> paragraphs) {
    PreparedDocument {
        Objects.requireNonNull(title, "title");
        paragraphs = List.copyOf(paragraphs);
    }
}

interface FormattingStrategy {
    RenderResult format(PreparedDocument document);
}

final class HtmlFormattingStrategy implements FormattingStrategy {
    @Override
    public RenderResult format(PreparedDocument document) {
        StringBuilder out = new StringBuilder("<html><body><h1>");
        out.append(escape(document.title())).append("</h1>");
        for (String paragraph : document.paragraphs()) {
            out.append("<p>").append(escape(paragraph)).append("</p>");
        }
        out.append("</body></html>");
        return new RenderResult(
                out.toString(),
                "text/html; charset=UTF-8"
        );
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

final class MarkdownFormattingStrategy implements FormattingStrategy {
    @Override
    public RenderResult format(PreparedDocument document) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(document.title()).append("\n\n");
        for (String paragraph : document.paragraphs()) {
            out.append(paragraph).append("\n\n");
        }
        return new RenderResult(
                out.toString(),
                "text/markdown; charset=UTF-8"
        );
    }
}

final class DocumentExportContext {
    private final FormattingStrategy strategy;

    DocumentExportContext(FormattingStrategy strategy) {
        this.strategy = Objects.requireNonNull(strategy, "strategy");
    }

    public RenderResult export(PreparedDocument document) {
        return strategy.format(
                Objects.requireNonNull(document, "document")
        );
    }
}
~~~

Ở đây:

- `DocumentExportContext` là Context.
- `FormattingStrategy` là Strategy.
- `HtmlFormattingStrategy` và `MarkdownFormattingStrategy` là ConcreteStrategy.

Context chỉ cần một thuật toán định dạng phù hợp cho nội dung đã chuẩn bị. Không có một hệ phân cấp `DocumentExportContext` cần kết hợp độc lập với các formatter. Thêm thuật toán mới chỉ cần thêm một ConcreteStrategy.

Nếu sau này xuất hiện nhiều loại tài liệu với workflow cấp cao riêng và mỗi loại cần kết hợp với nhiều nền tảng xuất, yêu cầu đã thay đổi. Khi đó, cần đánh giá lại cấu trúc và có thể chuyển sang Bridge. Không cần dự đoán mọi khả năng tương lai khi hiện tại chỉ có một chiều thuật toán.

## 7. So sánh cùng một yêu cầu qua các thay đổi giả định

Hãy dùng các thay đổi cụ thể để kiểm tra thiết kế:

| Thay đổi được yêu cầu | Trong thiết kế Bridge | Trong thiết kế Strategy |
|---|---|---|
| Thêm loại nội dung tóm tắt | Thêm `SummaryDocumentView` | Có thể chỉ cần chuẩn bị dữ liệu khác trước khi gọi Context |
| Thêm định dạng PDF | Thêm `PdfDocumentRenderer` | Thêm `PdfFormattingStrategy` |
| Thay workflow kiểm tra và điều phối của một loại view | Sửa Abstraction hoặc RefinedAbstraction liên quan | Không có hệ phân cấp Context tương ứng trong cấu trúc cơ bản |
| Thay thuật toán định dạng nhưng giữ nguyên nội dung | Thay ConcreteImplementor được lắp vào view | Thay ConcreteStrategy |
| Thêm thiết bị hoặc backend nền tảng | Thêm ConcreteImplementor nếu hợp đồng phù hợp | Không nhất thiết liên quan đến Strategy |
| Có nhiều biến thể cấp cao và nhiều backend cùng cần mở rộng | Bridge thể hiện rõ hai chiều | Một Strategy đơn lẻ không biểu diễn đầy đủ hai hệ phân cấp |

Một cách đánh giá hữu ích là viết ra hai câu:

1. "Khi thêm một biến thể cấp cao, tôi muốn thay đổi những lớp nào?"
2. "Khi thêm một backend, tôi muốn thay đổi những lớp nào?"

Nếu câu trả lời cho hai câu này chỉ ra hai nhóm mã khác nhau và các tổ hợp giữa chúng có ý nghĩa, Bridge có lý do rõ ràng. Nếu chỉ có một Context và một thuật toán được chọn, Strategy thường đủ.

## 8. Kiểm tra trách nhiệm bằng bản đồ thay đổi

Hãy lập bảng trước khi chọn mẫu:

| Thành phần | Lý do thay đổi thực tế | Ví dụ thay đổi | Có nên biết lớp cụ thể ở phía kia? |
|---|---|---|---|
| Abstraction | API cấp cao hoặc workflow thay đổi | Thêm chế độ xem kiểm toán | Không nên biết renderer HTML/PDF |
| RefinedAbstraction | Quy tắc nghiệp vụ của một biến thể thay đổi | Chọn thêm trường kiểm toán | Không nên biết backend |
| Implementor | Hợp đồng thao tác nền tảng thay đổi | Bổ sung thao tác cần thiết cho mọi renderer | Không nên phụ thuộc một ConcreteImplementor |
| ConcreteImplementor | Công nghệ hoặc nền tảng thay đổi | Thay thư viện tạo PDF | Không nên quyết định chính sách báo cáo |
| Context | Cách sử dụng một thuật toán thay đổi | Thay thời điểm áp dụng chính sách | Chỉ cần biết Strategy |
| ConcreteStrategy | Thuật toán hoặc chính sách thay đổi | Đổi cách tính mức giảm | Không nên sửa Context nếu hợp đồng không đổi |

Nếu một lớp có quá nhiều lý do thay đổi, nó có thể đang gánh trách nhiệm của nhiều vai trò. Nếu hai lớp thay đổi cùng nhau trong mọi yêu cầu, có thể chúng chưa thật sự là hai chiều độc lập và việc tách Bridge sẽ tăng độ phức tạp mà không đem lại lợi ích.

## 9. Những câu hỏi để xác minh thiết kế với nhóm phát triển

Trong một buổi review, hãy dùng các câu hỏi cụ thể thay vì hỏi chung "đây có phải Bridge không?":

**Về biến thể cấp cao**

- Client có cần những API khác nhau về hành vi, hay chỉ truyền một tham số cấu hình cho cùng một API?
- Mỗi biến thể có quy tắc, bất biến hoặc workflow riêng không?
- Khi thêm biến thể cấp cao, backend hiện tại có thể dùng lại nguyên vẹn không?

**Về implementation hoặc thuật toán**

- Interface được ủy quyền mô tả thao tác nền tảng hay một chính sách tính toán?
- ConcreteImplementor có đại diện cho công nghệ hoặc môi trường khác nhau không?
- ConcreteStrategy có chỉ là các cách thay thế để giải cùng một bài toán không?

**Về tổ hợp**

- Mọi biến thể cấp cao có thể kết hợp với mọi implementation không?
- Có tổ hợp nào không hợp lệ do giới hạn nghiệp vụ hoặc kỹ thuật?
- Nếu không phải mọi tổ hợp đều hợp lệ, nơi nào chịu trách nhiệm kiểm tra tương thích?

**Về chi phí**

- Có đủ nhiều biến thể hoặc kế hoạch thay đổi độc lập để xứng đáng với hai hệ phân cấp không?
- Có thể giải quyết bằng một interface nhỏ, một factory hoặc một Strategy đơn giản không?
- Việc thêm lớp, interface và kiểm thử có làm thiết kế dễ hiểu hơn cho nhóm duy trì không?

Những câu hỏi này giúp xác nhận thiết kế dựa trên yêu cầu thật, đồng thời phát hiện trường hợp Bridge được áp dụng quá sớm hoặc Strategy được dùng để che giấu một chiều biến thể còn thiếu.

## 10. Khi Bridge và Strategy cùng xuất hiện

Một hệ thống có thể có cả hai loại thay đổi. Ví dụ, `DocumentView` dùng Bridge để kết hợp biến thể nội dung với renderer. Riêng `SummaryDocumentView` có thể dùng một Strategy để chọn cách rút gọn nội dung:

- Bridge giữ độc lập giữa loại view và backend render.
- Strategy đóng gói thuật toán tạo phần tóm tắt, chẳng hạn tóm tắt theo số câu hoặc theo mức độ ưu tiên.

Hai interface có trách nhiệm khác nhau:

| Interface | Câu hỏi mà nó trả lời |
|---|---|
| `DocumentRenderer` | Các thao tác nền tảng nào cần gọi để biểu diễn tài liệu trên backend? |
| `SummaryPolicy` | Nội dung nào được chọn để tạo bản tóm tắt? |

Có thể thay `HtmlDocumentRenderer` bằng `PdfDocumentRenderer` mà không đổi `SummaryPolicy`. Cũng có thể thay `SummaryPolicy` mà không sửa renderer. Nếu không thể thay riêng một trong hai mà không tác động đến phía còn lại, hãy kiểm tra xem hai trách nhiệm đã bị trộn lẫn chưa.

## 11. Những kết luận sai thường gặp

**"Có interface và composition thì đó là Strategy."** Composition là cơ chế được nhiều mẫu dùng. Cần xem interface đại diện cho thuật toán hay một chiều implementation của API cấp cao.

**"Có lớp abstract thì đó là Bridge."** Một lớp abstract đơn lẻ không chứng minh có hai chiều biến thể. Phải có hệ phân cấp abstraction có ý nghĩa và một hợp đồng implementation được kết nối độc lập.

**"Mọi backend đều là Strategy."** Backend có thể là ConcreteImplementor nếu nó thực hiện các thao tác nền tảng cho nhiều biến thể abstraction. Từ "backend" tự nó không xác định vai trò.

**"Bridge luôn tốt hơn Strategy vì mở rộng được nhiều chiều."** Bridge thêm interface, lớp và điểm lắp ráp. Nếu yêu cầu chỉ có một họ thuật toán, Strategy gọn hơn và diễn đạt đúng vấn đề hơn.

**"Mọi tổ hợp đều phải được hỗ trợ."** Bridge tạo khả năng kết hợp độc lập, nhưng hệ thống vẫn có thể có giới hạn tương thích. Hãy biểu diễn và kiểm tra các tổ hợp không hợp lệ tại factory hoặc composition root.

**"Có thể quyết định mẫu chỉ từ tên lớp."** `Renderer` có thể là Strategy trong một Context đơn giản hoặc Implementor trong Bridge. Hãy đánh giá yêu cầu thay đổi và trách nhiệm thật.

## 12. Quy trình ra quyết định

Khi cần phân loại một thiết kế mơ hồ, thực hiện theo trình tự:

1. Liệt kê các yêu cầu thay đổi đã biết và các thay đổi có khả năng xảy ra trong phạm vi sản phẩm.
2. Gom các thay đổi theo lý do: API cấp cao, workflow nghiệp vụ, thuật toán/chính sách, công nghệ/backend, cấu hình hoặc vòng đời.
3. Gán mỗi trách nhiệm cho lớp đang thực hiện nó; ghi lại lớp nào đang biết chi tiết của lớp khác.
4. Kiểm tra xem có hai chiều biến thể thực sự độc lập và cần kết hợp không.
5. Nếu chỉ có một họ thuật toán thay thế trong cùng Context, chọn Strategy.
6. Nếu có các biến thể Abstraction và ConcreteImplementor cần mở rộng riêng, chọn Bridge.
7. Nếu cả hai vấn đề tồn tại ở các mức khác nhau, kết hợp hai mẫu nhưng giữ hợp đồng riêng.
8. Nếu không có biến thể thực tế, giữ thiết kế đơn giản và chỉ trích xuất interface khi nó tạo ra ranh giới phụ thuộc có giá trị.
9. Kiểm thử các thay đổi đại diện: thêm một biến thể cấp cao, thêm một backend và thay một thuật toán.

## 13. Checklist review thiết kế

Trước khi chấp nhận một thiết kế là Bridge hoặc Strategy, hãy xác nhận:

- Các yêu cầu thay đổi được mô tả bằng ví dụ cụ thể, không chỉ bằng tên mẫu.
- Trách nhiệm của Abstraction/Context và Implementor/Strategy được phân biệt rõ.
- Có thể chỉ ra lớp nào sẽ thay đổi khi thêm biến thể cấp cao, backend hoặc thuật toán.
- Bridge chỉ được chọn khi hai chiều cần phát triển độc lập và có tổ hợp thực tế.
- Strategy chỉ được chọn khi vấn đề là thay thế một thuật toán hoặc chính sách trong cùng Context.
- Hợp đồng không buộc implementation không phù hợp giả vờ hỗ trợ tính năng.
- Abstraction không kiểm tra lớp ConcreteImplementor cụ thể.
- Context không cần biết ConcreteStrategy cụ thể ngoài hợp đồng.
- Factory hoặc composition root kiểm tra các tổ hợp không hợp lệ.
- Kiểm thử chứng minh được các thay đổi độc lập mà thiết kế muốn hỗ trợ.

Kết luận thiết kế nên giải thích được **vì sao mỗi nhóm lớp tồn tại và nhóm nào được phép thay đổi khi một yêu cầu mới xuất hiện**. Nếu câu trả lời đó rõ ràng, việc gọi cấu trúc là Bridge hay Strategy trở nên dễ dàng. Nếu chưa rõ, hãy quay lại yêu cầu và trách nhiệm thực tế trước khi thêm lớp hoặc interface.
