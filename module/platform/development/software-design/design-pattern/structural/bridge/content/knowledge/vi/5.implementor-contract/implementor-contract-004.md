# Biểu diễn đầu vào và kết quả bằng kiểu dữ liệu ổn định trong Java

Trong Bridge, giao diện **Implementor** là hợp đồng mà phía **Abstraction** dựa vào để yêu cầu các thao tác nền tảng. Hợp đồng sẽ dễ thay thế và mở rộng khi kiểu dữ liệu đầu vào, đầu ra được thiết kế ổn định, có ý nghĩa rõ ràng và không gắn với một backend cụ thể.

Ví dụ, nếu một phía abstraction cần xuất tài liệu, hợp đồng có thể nhận một mô hình tài liệu chung và trả về một kết quả xuất chung. Renderer HTML và renderer Markdown cùng hiểu mô hình đó, nhưng tự quyết định cách tạo nội dung theo định dạng của mình. Abstraction không cần biết thư viện HTML, lớp writer hay kiểu response riêng của một thư viện bên ngoài.

Bài học này tập trung vào cách chọn và thiết kế kiểu dữ liệu Java cho hợp đồng Implementor: kiểu đầu vào, kiểu kết quả, tính bất biến, ngữ nghĩa dữ liệu, xử lý lỗi và cách giữ hợp đồng độc lập với công nghệ triển khai.

## 1. Vì sao kiểu dữ liệu trong Implementor cần ổn định?

Một hợp đồng Java không chỉ được tạo thành từ tên phương thức. Các kiểu tham số và kiểu trả về cũng xác định cách hai phía trao đổi dữ liệu. Nếu kiểu dữ liệu phụ thuộc vào một backend, abstraction sẽ bị kéo theo dependency của backend đó.

Ví dụ, một giao diện xuất tài liệu có thể được khai báo như sau:

~~~java
interface DocumentRenderer {
    HtmlPage render(HtmlDocument document);
}
~~~

Hợp đồng này chỉ phù hợp với một cách biểu diễn HTML. Nếu muốn thêm renderer Markdown hoặc renderer văn bản thuần, các implementation khác phải nhận hoặc trả về những kiểu dữ liệu không thuộc trách nhiệm của chúng. Abstraction cũng bị buộc phải hiểu `HtmlDocument` và `HtmlPage`.

Một hợp đồng trung lập hơn có thể dùng mô hình `Document` làm đầu vào và `RenderedDocument` làm kết quả:

~~~java
interface DocumentRenderer {
    RenderedDocument render(Document document, RenderOptions options);
}
~~~

Ở đây, `Document`, `RenderOptions` và `RenderedDocument` mô tả dữ liệu ở mức mà các phía cùng hiểu. HTML renderer có thể tạo nội dung HTML; Markdown renderer có thể tạo nội dung Markdown. Cả hai vẫn tuân theo cùng một hợp đồng.

Kiểu dữ liệu ổn định đem lại một số lợi ích:

- **Giảm phụ thuộc:** abstraction và các biến thể của nó không cần tham chiếu đến lớp thuộc thư viện hoặc nền tảng cụ thể.
- **Dễ thay thế:** các ConcreteImplementor có thể thay thế nhau nếu tuân theo cùng ngữ nghĩa của đầu vào và kết quả.
- **Dễ kiểm thử:** có thể tạo dữ liệu đầu vào và kiểm tra kết quả mà không cần khởi tạo backend thật.
- **Dễ mở rộng:** thêm một implementation mới không buộc thay đổi mô hình dữ liệu chung nếu nhu cầu nghiệp vụ vẫn như cũ.
- **Dễ đọc:** tên kiểu dữ liệu diễn đạt được ý nghĩa của tham số và kết quả tốt hơn một tập hợp tham số rời rạc hoặc một đối tượng tổng quát.

Ổn định ở đây có nghĩa là hợp đồng ít phụ thuộc vào chi tiết thay đổi của backend và giữ ngữ nghĩa nhất quán giữa các implementation. Nó không có nghĩa là một kiểu dữ liệu không bao giờ được thay đổi. Khi yêu cầu nghiệp vụ thay đổi, hợp đồng vẫn có thể được tiến hóa có kiểm soát.

## 2. Chọn kiểu đầu vào có ý nghĩa

### Dùng kiểu miền dữ liệu thay cho kiểu của backend

Tham số của Implementor nên biểu diễn khái niệm mà các phía cùng hiểu. Ví dụ:

| Nhu cầu | Kiểu phù hợp ở hợp đồng chung | Kiểu nên tránh nếu làm lộ backend |
|---|---|---|
| Nội dung tài liệu | `Document` | `HtmlDocument`, `PdfDocumentBuilder` |
| Tùy chọn xuất | `RenderOptions` | `HtmlWriterConfig`, `PdfRendererSettings` |
| Thời điểm | `Instant` | lớp timestamp riêng của một SDK |
| Khoảng thời gian | `Duration` | số nguyên không ghi rõ đơn vị |
| Định danh | `DocumentId` hoặc `UUID` | đối tượng key riêng của một database client |
| Địa chỉ tài nguyên | `URI` | kiểu URL chỉ tồn tại trong một thư viện |

Một kiểu dữ liệu có thể đến từ Java standard library, từ mô hình miền của ứng dụng hoặc từ một module dùng chung. Điều cần quan tâm là kiểu đó có ý nghĩa rõ và không buộc mọi implementation phải cài đặt một công nghệ cụ thể hay không.

### Tránh tham số rời rạc khó hiểu

Một phương thức có quá nhiều tham số nguyên thủy thường khiến lời gọi khó đọc:

~~~java
RenderedDocument render(
        String title,
        String body,
        String language,
        boolean includeIndex,
        int pageWidth,
        int pageHeight
);
~~~

Người gọi phải nhớ thứ tự và ý nghĩa của từng tham số. Các cặp `int` cũng dễ bị truyền nhầm, còn đơn vị của `pageWidth` và `pageHeight` chưa rõ.

Có thể gom các dữ liệu cùng ý nghĩa thành kiểu có tên:

~~~java
RenderedDocument render(Document document, RenderOptions options);
~~~

`Document` mô tả nội dung cần xuất. `RenderOptions` mô tả các tùy chọn áp dụng cho lần xuất. Khi đọc lời gọi, người phát triển có thể hiểu ngay nhóm dữ liệu nào đang được truyền.

Không nên gom tất cả vào một `Map<String, Object>` chỉ để tránh khai báo kiểu. Cách đó làm mất kiểm tra kiểu lúc biên dịch, khiến người triển khai phải tự đoán tên khóa và ép kiểu khi đọc dữ liệu. Chỉ dùng cấu trúc tổng quát khi miền dữ liệu thực sự cần tính động và hợp đồng đã mô tả rõ quy tắc của nó.

### Dùng kiểu riêng khi đơn vị hoặc ý nghĩa cần được phân biệt

`int` có thể đại diện cho số trang, số pixel, số byte hoặc số lần thử. Dù cùng là số nguyên, chúng không thể thay thế nhau về ý nghĩa. Nếu nhầm đơn vị có thể gây lỗi, hãy đặt tên trường hoặc tạo value object có tên rõ.

Với API dùng các đơn vị chuẩn, `Duration` biểu diễn khoảng thời gian và `Instant` biểu diễn một thời điểm trên dòng thời gian. Nếu hợp đồng dùng số đo riêng, hãy ghi rõ đơn vị trong tên hoặc kiểu dữ liệu. Ví dụ `widthInPixels` dễ hiểu hơn `width`.

## 3. Thiết kế kiểu dữ liệu bất biến

Dữ liệu đầu vào nên có trạng thái ổn định trong suốt lời gọi. Nếu abstraction hoặc một nơi khác thay đổi danh sách section sau khi gửi vào renderer, kết quả có thể phụ thuộc vào thời điểm implementation đọc dữ liệu.

Java `record` phù hợp để biểu diễn nhiều value object và DTO nhỏ. Các thành phần của record là final và record cung cấp constructor, accessor, `equals`, `hashCode` cùng `toString`. Tuy nhiên, record chỉ bất biến ở mức nông: nếu một thành phần là danh sách hoặc mảng có thể thay đổi, dữ liệu bên trong vẫn có thể bị sửa.

Với collection, có thể tạo bản sao không thể sửa bằng `List.copyOf`, `Set.copyOf` hoặc `Map.copyOf`. Với mảng hoặc đối tượng mutable, cần cân nhắc sao chép phòng vệ cả khi nhận vào lẫn khi trả ra.

Ví dụ:

~~~java
import java.util.List;
import java.util.Objects;

record DocumentSection(String heading, String body, String summary) {
    DocumentSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(summary, "summary");
    }
}

record Document(String title, List<DocumentSection> sections) {
    Document {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderOptions(boolean includeTableOfContents) {
}
~~~

Trong ví dụ này:

- `DocumentSection` biểu diễn một phần nội dung bằng các trường có tên rõ.
- `Document` gom tiêu đề và danh sách section thành một đầu vào có ý nghĩa.
- `List.copyOf` tạo danh sách không thể sửa và từ chối phần tử `null`.
- `RenderOptions` biểu diễn tùy chọn bằng một kiểu riêng thay vì thêm các tham số boolean rời rạc vào phương thức.

Các kiểu trên dùng record, có từ Java 16. Nếu dự án đang dùng phiên bản Java cũ hơn, có thể triển khai cùng hợp đồng bằng `final class`, trường `private final`, constructor kiểm tra dữ liệu và accessor.

## 4. Thiết kế kiểu kết quả độc lập với implementation

Kiểu trả về cũng phải trung lập. Nếu `DocumentRenderer` trả về `HtmlPage`, mọi implementation đều phải tạo được đối tượng HTML. Nếu trả về `PdfFileHandle`, abstraction phải hiểu kiểu của thư viện PDF. Đây là dấu hiệu hợp đồng đã để lộ chi tiết triển khai.

Thay vào đó, hãy trả về một kiểu thể hiện kết quả ở mức ứng dụng. Ví dụ:

~~~java
record RenderedDocument(
        String content,
        String mediaType,
        String fileExtension
) {
    RenderedDocument {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
        Objects.requireNonNull(fileExtension, "fileExtension");

        if (!fileExtension.startsWith(".")) {
            throw new IllegalArgumentException(
                    "fileExtension must start with a dot"
            );
        }
    }
}
~~~

Kiểu kết quả cho biết:

- `content`: nội dung đã được tạo.
- `mediaType`: loại nội dung theo quy ước MIME, ví dụ `text/html; charset=UTF-8`.
- `fileExtension`: phần mở rộng gợi ý, ví dụ `.html` hoặc `.md`.

Abstraction hoặc client có thể xử lý `RenderedDocument` mà không cần kiểm tra renderer nào đã tạo ra nó. Nếu kết quả là dữ liệu nhị phân thay vì chuỗi, có thể dùng một kiểu kết quả riêng với `byte[]`; khi đó cần sao chép phòng vệ để caller không sửa nội dung đã được tạo hoặc làm thay đổi dữ liệu được lưu bên trong.

Đừng thêm các trường chỉ có ý nghĩa với một implementation vào kiểu kết quả chung. Nếu HTML renderer cần một cây DOM để phục vụ một tính năng riêng, đó có thể là API riêng ở lớp tích hợp HTML. Hợp đồng Bridge chung chỉ nên trả về thông tin mà các phía sử dụng chung thực sự cần.

## 5. Ví dụ Bridge hoàn chỉnh bằng Java

Ví dụ dưới đây tách hai chiều biến thể:

- Phía abstraction: chế độ xem đầy đủ và chế độ xem tóm tắt.
- Phía implementation: renderer HTML và renderer Markdown.

Hợp đồng `DocumentRenderer` nhận `Document` cùng `RenderOptions` và trả về `RenderedDocument`. Những kiểu này mô tả dữ liệu chung, không phụ thuộc vào thư viện xuất cụ thể.

~~~java
import java.util.List;
import java.util.Objects;

record DocumentSection(String heading, String body, String summary) {
    DocumentSection {
        Objects.requireNonNull(heading, "heading");
        Objects.requireNonNull(body, "body");
        Objects.requireNonNull(summary, "summary");
    }
}

record Document(String title, List<DocumentSection> sections) {
    Document {
        Objects.requireNonNull(title, "title");
        sections = List.copyOf(
                Objects.requireNonNull(sections, "sections")
        );
    }
}

record RenderOptions(boolean includeTableOfContents) {
}

record RenderedDocument(
        String content,
        String mediaType,
        String fileExtension
) {
    RenderedDocument {
        Objects.requireNonNull(content, "content");
        Objects.requireNonNull(mediaType, "mediaType");
        Objects.requireNonNull(fileExtension, "fileExtension");
        if (!fileExtension.startsWith(".")) {
            throw new IllegalArgumentException(
                    "fileExtension must start with a dot"
            );
        }
    }
}

// Implementor: hợp đồng dùng kiểu dữ liệu chung.
interface DocumentRenderer {
    RenderedDocument render(Document document, RenderOptions options);
}

// ConcreteImplementor: biểu diễn tài liệu dưới dạng HTML.
final class HtmlDocumentRenderer implements DocumentRenderer {
    @Override
    public RenderedDocument render(
            Document document,
            RenderOptions options
    ) {
        StringBuilder out = new StringBuilder();
        out.append("<!doctype html><html><body>");
        out.append("<h1>").append(escapeHtml(document.title())).append("</h1>");

        if (options.includeTableOfContents()) {
            out.append("<ol>");
            for (DocumentSection section : document.sections()) {
                out.append("<li>")
                   .append(escapeHtml(section.heading()))
                   .append("</li>");
            }
            out.append("</ol>");
        }

        for (DocumentSection section : document.sections()) {
            out.append("<section><h2>")
               .append(escapeHtml(section.heading()))
               .append("</h2><p>")
               .append(escapeHtml(section.body()))
               .append("</p></section>");
        }
        out.append("</body></html>");

        return new RenderedDocument(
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

// ConcreteImplementor: biểu diễn cùng dữ liệu dưới dạng Markdown.
final class MarkdownDocumentRenderer implements DocumentRenderer {
    @Override
    public RenderedDocument render(
            Document document,
            RenderOptions options
    ) {
        StringBuilder out = new StringBuilder();
        out.append("# ").append(document.title()).append("\n\n");

        if (options.includeTableOfContents()) {
            out.append("## Mục lục\n\n");
            for (DocumentSection section : document.sections()) {
                out.append("- ").append(section.heading()).append("\n");
            }
            out.append("\n");
        }

        for (DocumentSection section : document.sections()) {
            out.append("## ").append(section.heading()).append("\n\n")
               .append(section.body()).append("\n\n");
        }

        return new RenderedDocument(
                out.toString(),
                "text/markdown; charset=UTF-8",
                ".md"
        );
    }
}

// Abstraction: điều phối dữ liệu và ủy quyền cho Implementor.
abstract class DocumentView {
    private final DocumentRenderer renderer;

    protected DocumentView(DocumentRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer, "renderer");
    }

    public final RenderedDocument render(
            Document source,
            RenderOptions options
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(options, "options");
        return renderer.render(prepare(source), options);
    }

    protected abstract Document prepare(Document source);
}

// RefinedAbstraction: giữ toàn bộ nội dung.
final class FullDocumentView extends DocumentView {
    FullDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected Document prepare(Document source) {
        return source;
    }
}

// RefinedAbstraction: thay phần thân bằng phần tóm tắt.
final class SummaryDocumentView extends DocumentView {
    SummaryDocumentView(DocumentRenderer renderer) {
        super(renderer);
    }

    @Override
    protected Document prepare(Document source) {
        List<DocumentSection> summaries = source.sections().stream()
                .map(section -> new DocumentSection(
                        section.heading(),
                        section.summary(),
                        section.summary()
                ))
                .toList();
        return new Document(source.title(), summaries);
    }
}

public class StableBridgeContractDemo {
    public static void main(String[] args) {
        Document source = new Document(
                "Thiết kế phần mềm",
                List.of(
                        new DocumentSection(
                                "Bridge",
                                "Bridge tách abstraction và implementation.",
                                "Bridge tách hai chiều biến thể."
                        ),
                        new DocumentSection(
                                "Implementor",
                                "Implementor khai báo các thao tác nền tảng.",
                                "Implementor là hợp đồng thao tác."
                        )
                )
        );
        RenderOptions options = new RenderOptions(true);

        DocumentView fullHtml =
                new FullDocumentView(new HtmlDocumentRenderer());
        DocumentView summaryMarkdown =
                new SummaryDocumentView(new MarkdownDocumentRenderer());

        RenderedDocument html = fullHtml.render(source, options);
        RenderedDocument markdown = summaryMarkdown.render(source, options);

        System.out.println(html.mediaType() + " " + html.fileExtension());
        System.out.println(markdown.mediaType() + " " + markdown.fileExtension());
    }
}
~~~

### Phân tích hợp đồng trong ví dụ

| Kiểu dữ liệu | Vai trò trong hợp đồng | Lý do được dùng |
|---|---|---|
| `Document` | Đầu vào chính | Mô tả tài liệu theo mô hình chung |
| `DocumentSection` | Thành phần của đầu vào | Gom tiêu đề, nội dung và phần tóm tắt |
| `RenderOptions` | Đầu vào cấu hình | Đặt tùy chọn rõ tên và có kiểu |
| `RenderedDocument` | Kết quả | Cung cấp nội dung cùng metadata chung |
| `DocumentRenderer` | Implementor | Khai báo chữ ký trao đổi dữ liệu giữa hai phía |

`HtmlDocumentRenderer` và `MarkdownDocumentRenderer` nhận cùng kiểu đầu vào, cùng tùy chọn và trả về cùng kiểu kết quả. Mỗi lớp tự quyết định cách biểu diễn. `FullDocumentView` và `SummaryDocumentView` có thể kết hợp với renderer nào cũng được mà không cần đổi kiểu dữ liệu của hợp đồng.

Ví dụ này cũng cho thấy một nguyên tắc quan trọng: abstraction có thể biến đổi dữ liệu theo nhu cầu của nó trước khi chuyển cho Implementor. `SummaryDocumentView` tạo một `Document` mới chứa nội dung tóm tắt; nó không cần truyền một lớp `SummaryHtmlDocument` riêng cho renderer HTML.

## 6. Kiểu dữ liệu ổn định không có nghĩa là một kiểu cho mọi thứ

Hợp đồng quá tổng quát thường khó dùng và dễ lỗi. Một số kiểu dữ liệu thường gặp cần được chọn có chủ đích:

| Kiểu | Khi phù hợp | Điều cần chú ý |
|---|---|---|
| Primitive hoặc wrapper (`int`, `long`, `boolean`) | Giá trị đơn giản, ý nghĩa rõ | Tên tham số phải làm rõ đơn vị và vai trò |
| `String` | Văn bản thực sự | Không dùng chuỗi để mã hóa dữ liệu có cấu trúc hoặc trạng thái tùy ý |
| `enum` | Tập lựa chọn hữu hạn, ổn định | Thêm giá trị mới có thể ảnh hưởng switch hoặc client xử lý exhaustive |
| `record` | Value object hoặc DTO bất biến tương đối đơn giản | Bất biến nông; collection và trường mutable cần bảo vệ |
| `List<T>`, `Set<T>`, `Map<K,V>` | Dữ liệu tập hợp có kiểu phần tử rõ | Quy định thứ tự, tính duy nhất, null và khả năng sửa đổi |
| Interface miền dữ liệu | Nhiều kiểu giá trị có chung hành vi | Hợp đồng phải đủ nhỏ và có ngữ nghĩa nhất quán |
| `Optional<T>` | Kết quả có thể không có giá trị trong API trả về | Không dùng làm tham số mặc định cho mọi trường tùy chọn |

Không nên thay mọi kiểu bằng `Object`, `Map` hoặc `byte[]` chỉ vì chúng có thể chứa nhiều dạng dữ liệu. Những kiểu đó có thể cần thiết ở ranh giới tổng quát, nhưng cần có cấu trúc và quy tắc rõ. Một `byte[]` không nói được đó là ảnh PNG, tệp PDF hay dữ liệu nén; hãy bổ sung metadata hoặc tạo kiểu kết quả thể hiện định dạng.

Tương tự, không phải lúc nào cũng cần tạo một class cho từng trường. Nếu `String title` đã đủ rõ và không có quy tắc riêng, giữ kiểu đơn giản là hợp lý. Tạo kiểu mới khi nó biểu diễn một khái niệm, ràng buộc hoặc đơn vị mà kiểu nguyên thủy không thể thể hiện an toàn.

## 7. Null, lỗi và quyền sở hữu dữ liệu

Một hợp đồng ổn định phải quy định cách xử lý dữ liệu không hợp lệ và kết quả không thành công. Nếu không, mỗi ConcreteImplementor có thể tự chọn một cách xử lý khác nhau, khiến abstraction khó thay thế implementation.

### Quy định null và dữ liệu không hợp lệ

Chọn rõ tham số nào bắt buộc và tham số nào được phép vắng mặt. Với tham số bắt buộc, có thể kiểm tra bằng `Objects.requireNonNull` ở constructor hoặc đầu phương thức. Với trường hợp có thể vắng mặt, cân nhắc `Optional<T>` ở kiểu trả về hoặc một kiểu trạng thái riêng, thay vì dùng `null` không có tài liệu.

Kiểm tra các ràng buộc miền tại nơi tạo value object. Ví dụ, `fileExtension` phải có dấu chấm ở đầu; kích thước phải dương; khoảng thời gian không được âm nếu nghiệp vụ cấm điều đó. Khi mọi implementation nhận cùng một kiểu đã được xác thực, chúng không phải lặp lại cùng một loạt kiểm tra cơ bản.

### Quy định cách báo lỗi

Có hai cách phổ biến:

- Dùng exception cho đầu vào không hợp lệ, lỗi cấu hình hoặc lỗi khiến thao tác không thể tiếp tục.
- Trả về kiểu kết quả có trạng thái khi thất bại là một kết quả nghiệp vụ dự kiến mà caller cần xử lý như một nhánh bình thường.

Nếu chọn kiểu kết quả, hãy thiết kế trạng thái có cấu trúc thay vì trả về chuỗi thông báo lỗi tùy ý. Ví dụ, `ExportResult` có thể chứa `success`, `RenderedDocument` và mã lỗi đã được chuẩn hóa. Trong Java hiện đại, có thể dùng sealed interface và record để biểu diễn các nhánh kết quả; với phiên bản Java cũ hơn, có thể dùng interface hoặc class thông thường.

Điều quan trọng là mọi ConcreteImplementor tuân theo cùng quy tắc: cùng loại lỗi được biểu diễn nhất quán, không âm thầm bỏ qua lỗi và không trả kết quả thành công giả.

### Quy định quyền sở hữu dữ liệu

Nếu kiểu đầu vào chứa collection mutable hoặc mảng, hãy quyết định implementation có được phép giữ tham chiếu sau khi phương thức kết thúc hay không. Với hợp đồng đồng bộ, thường nên xem dữ liệu đầu vào là chỉ đọc và không lưu tham chiếu mutable nếu không có yêu cầu rõ ràng. Với tác vụ bất đồng bộ, phải xác định dữ liệu được sao chép hay được chuyển quyền sở hữu trước khi caller có thể sửa nó.

Đối với kết quả nhị phân, hãy bảo vệ mảng:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class BinaryContent {
    private final byte[] bytes;

    BinaryContent(byte[] bytes) {
        this.bytes = Arrays.copyOf(
                Objects.requireNonNull(bytes, "bytes"),
                bytes.length
        );
    }

    public byte[] bytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }
}
~~~

Constructor sao chép mảng đầu vào, accessor trả về một bản sao khác. Nhờ vậy, caller không thể thay đổi dữ liệu đã lưu trong `BinaryContent` thông qua mảng gốc hoặc mảng nhận được từ accessor.

## 8. Tiến hóa hợp đồng mà không làm vỡ các implementation

Khi thêm trường hoặc thao tác mới vào kiểu dùng chung, hãy xem xét tất cả ConcreteImplementor và caller hiện có. Một thay đổi tưởng nhỏ có thể buộc nhiều lớp phải sửa hoặc tạo ra hành vi mặc định không đúng.

Một số nguyên tắc:

- Chỉ thêm trường khi nhu cầu đó thực sự thuộc mô hình chung, không phải nhu cầu riêng của một backend.
- Ưu tiên constructor và factory có quy tắc rõ; tránh để một đối tượng tồn tại ở trạng thái nửa hợp lệ.
- Khi thêm tùy chọn, dùng một kiểu options có tên và giá trị mặc định được định nghĩa rõ. Không thêm nhiều boolean rời rạc vào mọi chữ ký phương thức.
- Khi cần một khả năng chỉ một số implementation hỗ trợ, cân nhắc một interface năng lực riêng hoặc một kết quả mô tả khả năng. Không giả định mọi implementation đều hỗ trợ chỉ vì một lớp cụ thể có phương thức đó.
- Khi đổi ngữ nghĩa của trường, tên hoặc đơn vị, hãy xem đó là thay đổi hợp đồng và cập nhật caller, tài liệu, kiểm thử tương ứng.

Nếu cần hỗ trợ nhiều phiên bản giao thức hoặc định dạng dữ liệu, hãy biểu diễn version ở ranh giới trao đổi khi thật sự cần. Không đưa số phiên bản vào mọi value object nếu các phía trong cùng một tiến trình luôn dùng chung một mô hình và không có nhu cầu tương thích phiên bản.

## 9. Kiểm tra hợp đồng bằng test chung

Vì các ConcreteImplementor phải tuân theo cùng một hợp đồng, có thể xây dựng một bộ kiểm thử dùng chung. Mỗi implementation chạy cùng bộ kiểm tra với dữ liệu đầu vào tương đương.

Ví dụ với `DocumentRenderer`, các kiểm tra có thể xác nhận:

1. Kết quả luôn có `content`, `mediaType` và `fileExtension` hợp lệ.
2. Tài liệu có tiêu đề và các section hợp lệ được xử lý theo đúng thứ tự.
3. Khi `includeTableOfContents` bật, kết quả có mục lục tương ứng.
4. Dữ liệu đầu vào không bị thay đổi sau khi render.
5. Lỗi đầu vào được báo theo cùng quy tắc giữa các implementation.
6. Metadata đầu ra phù hợp với định dạng mà implementation tạo ra.

Một test dùng chung có thể nhận một `DocumentRenderer` làm tham số. Sau đó chạy test với `HtmlDocumentRenderer` và `MarkdownDocumentRenderer`. Nếu một implementation không đáp ứng cùng ngữ nghĩa, nó chưa thực hiện đúng hợp đồng dù chữ ký Java có vẻ tương thích.

## 10. Checklist thiết kế kiểu dữ liệu cho Implementor

Trước khi chốt chữ ký một phương thức Implementor, hãy tự kiểm tra:

- Kiểu đầu vào mô tả khái niệm chung mà abstraction và các implementation đều hiểu.
- Kiểu dữ liệu không kéo theo SDK, writer, builder hoặc response riêng của một backend.
- Tham số có tên, kiểu và đơn vị rõ ràng; không gom dữ liệu có cấu trúc vào `Object` hoặc `Map` một cách tùy tiện.
- Kiểu kết quả thể hiện đủ thông tin mà caller cần, không làm lộ lớp nội bộ của implementation.
- Collection, mảng và trường mutable có quy tắc bất biến hoặc quyền sở hữu rõ ràng.
- Null, dữ liệu không hợp lệ và lỗi thực thi có cách xử lý thống nhất.
- Ngữ nghĩa của tham số và kết quả được giữ nguyên khi thay ConcreteImplementor.
- Có thể kiểm thử từng implementation bằng cùng dữ liệu và cùng các kỳ vọng hợp đồng.

Khi những điều này được bảo đảm, Implementor trở thành ranh giới trao đổi dữ liệu ổn định giữa hai chiều của Bridge. Abstraction có thể làm việc với mô hình chung, còn mỗi ConcreteImplementor tự chuyển mô hình đó sang định dạng hoặc công nghệ của mình mà không buộc các phía còn lại phụ thuộc vào chi tiết nội bộ.
