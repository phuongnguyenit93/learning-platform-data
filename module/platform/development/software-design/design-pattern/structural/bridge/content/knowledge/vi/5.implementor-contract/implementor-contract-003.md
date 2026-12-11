# Tách API nghiệp vụ cấp cao khỏi API triển khai mà không buộc chúng giống nhau

Trong mẫu thiết kế **Bridge**, abstraction và implementor có hai hợp đồng phục vụ hai trách nhiệm khác nhau. API của abstraction mô tả điều mà client muốn yêu cầu ở mức nghiệp vụ hoặc chức năng. API của implementor mô tả những thao tác mà abstraction cần để giao việc cho phần triển khai. Hai API phải phối hợp được với nhau, nhưng **không cần có cùng tên phương thức, số lượng phương thức, tham số hay mức độ chi tiết**.

Ví dụ, phía nghiệp vụ có thể chỉ cung cấp thao tác **export()** để xuất một báo cáo hoàn chỉnh. Phía triển khai lại cần các bước **begin()**, **writeParagraph()**, **finish()** và **abort()** để tạo tài liệu. Abstraction điều phối các bước đó, còn implementor quyết định cách biểu diễn chúng thành HTML, Markdown hoặc một định dạng khác.

## 1. Hai hợp đồng trả lời hai câu hỏi khác nhau

Khi thiết kế Bridge, hãy phân biệt rõ hai câu hỏi:

- **API abstraction:** Client muốn yêu cầu hệ thống làm việc gì? Hợp đồng này nên diễn đạt mục tiêu ở mức mà client hiểu và cần sử dụng.
- **API implementor:** Abstraction cần những khả năng nào từ phần triển khai để hoàn thành mục tiêu đó? Hợp đồng này định nghĩa các thao tác mà abstraction sẽ ủy quyền.

Trong ví dụ xuất báo cáo, client chỉ cần biết **Report.export()**. Client không cần biết báo cáo được mở thành tài liệu, ghi từng đoạn hay đóng lại như thế nào. Các bước đó thuộc về hợp đồng **DocumentOutput**.

| Khía cạnh | API abstraction | API implementor |
|---|---|---|
| Người sử dụng trực tiếp | Client hoặc tầng nghiệp vụ | Abstraction và các lớp refined abstraction |
| Mục đích | Diễn đạt chức năng cấp cao | Cung cấp khả năng triển khai mà abstraction cần |
| Mức độ chi tiết | Theo ý nghĩa nghiệp vụ | Theo thao tác hoặc giao thức triển khai |
| Ví dụ | **Report.export()** | **begin(title)**, **writeParagraph(text)**, **finish()**, **abort()** |
| Lý do thay đổi | Quy tắc hoặc chức năng nghiệp vụ | Cách xuất, lưu trữ hoặc truyền dữ liệu |

Bridge không yêu cầu hai API phải là bản sao của nhau. Một phương thức cấp cao có thể phối hợp nhiều thao tác implementor; ngược lại, một thao tác implementor có thể được dùng bởi nhiều phương thức cấp cao. Điều quan trọng là abstraction chỉ phụ thuộc vào hợp đồng implementor đã xác định, không phụ thuộc vào API riêng của một công nghệ cụ thể.

## 2. Ví dụ: xuất báo cáo bằng một API cấp cao

Giả sử hệ thống có báo cáo tháng và báo cáo kiểm toán. Client cần yêu cầu xuất từng loại báo cáo, nhưng không cần quan tâm định dạng. Ta có thể tổ chức hai chiều:

- Chiều abstraction: **Report**, **MonthlyReport** và **AuditReport**.
- Chiều implementor: **DocumentOutput**, **HtmlDocumentOutput** và **MarkdownDocumentOutput**.

**Report** công khai thao tác cấp cao **export()**. Khi thực hiện, nó lấy tiêu đề, cung cấp nội dung theo loại báo cáo, rồi sử dụng hợp đồng **DocumentOutput** để ghi tài liệu. Các lớp xuất HTML và Markdown triển khai giao thức ghi tài liệu theo cách riêng.

~~~mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -DocumentOutput output
        +export() String
        #title() String
        #writeBody(output)
    }
    class MonthlyReport
    class AuditReport
    class DocumentOutput {
        <<Implementor>>
        +begin(title)
        +writeParagraph(text)
        +finish() String
        +abort()
    }
    class HtmlDocumentOutput
    class MarkdownDocumentOutput

    Report <|-- MonthlyReport
    Report <|-- AuditReport
    DocumentOutput <|.. HtmlDocumentOutput
    DocumentOutput <|.. MarkdownDocumentOutput
    Report --> DocumentOutput : delegates
~~~

Sơ đồ thể hiện hai quan hệ kế thừa hoặc thực hiện hợp đồng bên trong từng chiều. Đường nối từ **Report** đến **DocumentOutput** là composition/association: abstraction giữ một tham chiếu implementor và ủy quyền công việc qua giao diện đó.

## 3. API implementor không cần mô phỏng API abstraction

So sánh hai hợp đồng trong ví dụ:

~~~java
// API nghiệp vụ cấp cao mà client sử dụng.
abstract class Report {
    public abstract String export();
}

// API triển khai mà abstraction cần để tạo tài liệu.
interface DocumentOutput {
    void begin(String title);
    void writeParagraph(String text);
    String finish();
    void abort();
}
~~~

**Report.export()** diễn đạt một yêu cầu hoàn chỉnh. **DocumentOutput** lại mô tả một giao thức gồm nhiều bước có thứ tự. Không có lý do để đặt tên hoặc chữ ký của các phương thức này giống nhau:

| Client yêu cầu | Abstraction thực hiện | Abstraction ủy quyền |
|---|---|---|
| Xuất báo cáo | **export()** | **begin(title)** |
| Đưa nội dung báo cáo vào tài liệu | **writeBody(output)** của lớp báo cáo cụ thể | Một hoặc nhiều lần **writeParagraph(text)** |
| Hoàn tất tài liệu | Kết thúc quy trình xuất | **finish()** |
| Xử lý lỗi trong lúc tạo tài liệu | Hủy quy trình hiện tại rồi truyền lỗi lên | **abort()** |

Một phương thức cấp cao có thể gọi nhiều thao tác implementor theo một trình tự. Phía implementor không cần biết client đã gọi **export()** hay báo cáo thuộc loại nào. Nó chỉ cần thực hiện đúng hợp đồng ghi tài liệu.

Không nên cố tạo một phương thức **export()** trong mọi implementor chỉ để làm cho hai API có vẻ giống nhau. Cách đó có thể che khuất các bước mà abstraction cần điều phối và làm mờ ranh giới trách nhiệm. Ngược lại, cũng không nên đẩy toàn bộ chi tiết triển khai vào API công khai của abstraction chỉ vì một backend cần chúng.

## 4. Định nghĩa hợp đồng implementor theo nhu cầu thực tế

Hợp đồng implementor nên chứa đúng những khả năng abstraction cần, với ý nghĩa ổn định và đủ rõ để mọi concrete implementor có thể thực hiện. Trước khi thêm một phương thức, hãy xác định:

1. Abstraction cần hoàn thành bước nào?
2. Concrete implementor có thể thực hiện bước đó bằng những cách nào?
3. Phương thức có diễn đạt một khả năng chung hay đang để lộ chi tiết của một thư viện cụ thể?
4. Trình tự gọi, trạng thái và cách xử lý lỗi có rõ ràng không?

Trong ví dụ, **DocumentOutput** cung cấp bốn thao tác:

- **begin(title)** bắt đầu một tài liệu mới và ghi tiêu đề.
- **writeParagraph(text)** thêm một đoạn văn vào tài liệu đang mở.
- **finish()** hoàn tất tài liệu và trả về nội dung đã tạo.
- **abort()** hủy tài liệu đang tạo nếu quy trình gặp lỗi.

Hợp đồng cũng cần mô tả quy tắc sử dụng. Với ví dụ này:

- **begin()** mở một phiên ghi mới; không được gọi khi một phiên trước vẫn đang mở.
- **writeParagraph()** chỉ hợp lệ sau **begin()** và trước **finish()** hoặc **abort()**.
- **finish()** đóng phiên hiện tại và trả về kết quả; sau đó có thể bắt đầu phiên mới.
- **abort()** hủy phiên đang mở và có thể được gọi an toàn khi không còn phiên nào hoạt động.

Đây là một giao thức có trạng thái. Nếu không mô tả vòng đời, các concrete implementor có thể hiểu khác nhau về việc gọi **writeParagraph()** trước **begin()**, gọi **finish()** hai lần hoặc tái sử dụng đối tượng sau khi hoàn tất.

Hợp đồng không nên chứa các kiểu hoặc phương thức chỉ có ý nghĩa với một backend, chẳng hạn **appendHtmlTag()**, **writeMarkdownHeading()** hoặc một đối tượng cấu hình riêng của thư viện PDF. Nếu abstraction cần một khái niệm chung như tiêu đề hay đoạn văn, hãy biểu diễn bằng dữ liệu trung lập. Concrete implementor tự chuyển dữ liệu đó thành cú pháp hoặc lệnh của công nghệ tương ứng.

## 5. Ví dụ Java: hai API khác nhau phối hợp qua Bridge

Đoạn mã sau có thể đặt trong tệp **ImplementorContractDemo.java**. **Report.export()** là API cấp cao. **DocumentOutput** là API triển khai với các thao tác nhỏ hơn. Hai lớp báo cáo mở rộng abstraction; hai bộ xuất tài liệu thực hiện implementor.

~~~java
import java.util.Objects;

// Implementor: hợp đồng ghi tài liệu trung lập với định dạng.
interface DocumentOutput {
    void begin(String title);
    void writeParagraph(String text);
    String finish();
    void abort();
}

// Concrete Implementor: tạo tài liệu HTML.
final class HtmlDocumentOutput implements DocumentOutput {
    private StringBuilder buffer = new StringBuilder();
    private boolean open;

    @Override
    public void begin(String title) {
        ensureClosed();
        buffer = new StringBuilder();
        buffer.append("<article><h1>")
                .append(escape(title))
                .append("</h1>");
        open = true;
    }

    @Override
    public void writeParagraph(String text) {
        ensureOpen();
        buffer.append("<p>")
                .append(escape(text))
                .append("</p>");
    }

    @Override
    public String finish() {
        ensureOpen();
        buffer.append("</article>");
        open = false;
        return buffer.toString();
    }

    @Override
    public void abort() {
        buffer.setLength(0);
        open = false;
    }

    private void ensureOpen() {
        if (!open) {
            throw new IllegalStateException("No document is open");
        }
    }

    private void ensureClosed() {
        if (open) {
            throw new IllegalStateException("A document is already open");
        }
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;");
    }
}

// Concrete Implementor: tạo tài liệu Markdown.
final class MarkdownDocumentOutput implements DocumentOutput {
    private StringBuilder buffer = new StringBuilder();
    private boolean open;

    @Override
    public void begin(String title) {
        ensureClosed();
        buffer = new StringBuilder("# ")
                .append(title)
                .append("\n\n");
        open = true;
    }

    @Override
    public void writeParagraph(String text) {
        ensureOpen();
        buffer.append(text).append("\n\n");
    }

    @Override
    public String finish() {
        ensureOpen();
        open = false;
        return buffer.toString();
    }

    @Override
    public void abort() {
        buffer.setLength(0);
        open = false;
    }

    private void ensureOpen() {
        if (!open) {
            throw new IllegalStateException("No document is open");
        }
    }

    private void ensureClosed() {
        if (open) {
            throw new IllegalStateException("A document is already open");
        }
    }
}

// Abstraction: API cấp cao cho client.
abstract class Report {
    private final DocumentOutput output;

    protected Report(DocumentOutput output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    public final String export() {
        try {
            output.begin(title());
            writeBody(output);
            return output.finish();
        } catch (RuntimeException ex) {
            output.abort();
            throw ex;
        }
    }

    protected abstract String title();

    protected abstract void writeBody(DocumentOutput output);
}

// Refined Abstractions: nội dung và quy tắc nghiệp vụ khác nhau.
final class MonthlyReport extends Report {
    MonthlyReport(DocumentOutput output) {
        super(output);
    }

    @Override
    protected String title() {
        return "Báo cáo tháng";
    }

    @Override
    protected void writeBody(DocumentOutput output) {
        output.writeParagraph("Doanh thu tháng này tăng 8%.");
        output.writeParagraph("Tỷ lệ khách hàng quay lại đạt 42%.");
    }
}

final class AuditReport extends Report {
    AuditReport(DocumentOutput output) {
        super(output);
    }

    @Override
    protected String title() {
        return "Báo cáo kiểm toán";
    }

    @Override
    protected void writeBody(DocumentOutput output) {
        output.writeParagraph("Có 3 giao dịch cần được rà soát.");
        output.writeParagraph("Tất cả thay đổi phải có dấu vết kiểm tra.");
    }
}

public class ImplementorContractDemo {
    public static void main(String[] args) {
        Report monthlyHtml =
                new MonthlyReport(new HtmlDocumentOutput());
        Report auditMarkdown =
                new AuditReport(new MarkdownDocumentOutput());

        System.out.println(monthlyHtml.export());
        System.out.println(auditMarkdown.export());
    }
}
~~~

### Đọc luồng gọi từ API nghiệp vụ đến API triển khai

Khi client gọi **monthlyHtml.export()**, luồng xử lý diễn ra như sau:

1. **Report.export()** lấy tiêu đề từ **MonthlyReport**.
2. Abstraction gọi **DocumentOutput.begin(title)** để bắt đầu tài liệu.
3. **MonthlyReport.writeBody()** cung cấp nội dung nghiệp vụ bằng các lần gọi **writeParagraph()**.
4. Concrete implementor chuyển từng đoạn văn thành HTML hoặc Markdown.
5. **Report.export()** gọi **finish()** và trả kết quả cho client.

Client chỉ gọi một phương thức **export()**. Nó không phải tự gọi **begin()**, lặp qua từng đoạn, gọi **finish()** hoặc xử lý cú pháp định dạng. Quy trình này thuộc về abstraction và implementor.

Hai lớp output có cùng hợp đồng nhưng cách biểu diễn khác nhau. **HtmlDocumentOutput** thêm thẻ HTML và escape các ký tự đặc biệt trong nội dung. **MarkdownDocumentOutput** thêm tiêu đề theo cú pháp Markdown và phân cách các đoạn văn. Các lớp báo cáo không cần chứa nhánh điều kiện để chọn cú pháp.

## 6. Điều gì cần giữ ổn định trong implementor contract?

Một giao diện Java chỉ bảo đảm các lớp có cùng chữ ký phương thức. Nó chưa đủ để bảo đảm các lớp thực hiện cùng một ý nghĩa. Hợp đồng implementor còn phải thống nhất về ngữ nghĩa:

- **Tiền điều kiện:** Khi nào thao tác được phép gọi? Ví dụ **writeParagraph()** yêu cầu tài liệu đang mở.
- **Hậu điều kiện:** Sau khi gọi thành công, trạng thái hoặc kết quả phải như thế nào? Ví dụ **finish()** trả về tài liệu hoàn chỉnh và đóng phiên ghi.
- **Thứ tự thao tác:** Có thao tác nào bắt buộc phải đi trước thao tác khác không?
- **Lỗi:** Lỗi được báo bằng exception, kết quả lỗi hay một cơ chế khác? Các implementor cần tuân thủ cùng kỳ vọng của abstraction.
- **Tài nguyên:** Ai chịu trách nhiệm đóng file, kết nối hoặc stream? **finish()** và **abort()** phải có ý nghĩa nhất quán.
- **Tái sử dụng:** Sau khi hoàn tất hoặc hủy, đối tượng có thể bắt đầu phiên mới hay phải được tạo lại?

Nếu một concrete implementor âm thầm bỏ qua **abort()**, còn implementor khác xóa dữ liệu dở dang, abstraction sẽ có hành vi không nhất quán khi xảy ra lỗi. Hãy ghi rõ ngữ nghĩa và kiểm tra tất cả implementor theo cùng một bộ tình huống.

Hợp đồng cũng nên nhỏ vừa đủ. Đừng thêm hàng chục thao tác chỉ vì một backend cung cấp chúng. Abstraction chỉ nên nhìn thấy những khả năng thực sự cần để hoàn thành chức năng. Các khả năng đặc thù có thể được giữ bên trong concrete implementor hoặc được mô hình hóa bằng một abstraction khác nếu chúng đại diện cho một chiều biến thể độc lập.

## 7. Khi nào nên dùng DTO hoặc mô hình dữ liệu trung lập?

Nếu abstraction cần truyền một nội dung phức tạp qua implementor, nhiều tham số rời rạc có thể làm giao diện khó mở rộng. Khi đó, hãy tạo một mô hình dữ liệu trung lập với công nghệ, chẳng hạn **Document**, **DocumentSection** hoặc **ReportData**.

Ví dụ, thay vì truyền một danh sách dài tham số như tiêu đề, tác giả, thời gian, danh sách bảng và chân trang vào nhiều phương thức, abstraction có thể tạo một đối tượng **ReportDocument**. Implementor nhận đối tượng này và chuyển nó sang định dạng đích.

Mô hình trung lập nên mô tả ý nghĩa của dữ liệu, không chứa đối tượng **HtmlElement**, **MarkdownNode** hoặc kiểu riêng của thư viện PDF. Nếu đưa kiểu công nghệ vào mô hình dùng chung, abstraction sẽ lại phụ thuộc vào một concrete implementor.

Không phải lúc nào cũng cần DTO. Với một hợp đồng nhỏ như **begin**, **writeParagraph** và **finish**, các tham số đơn giản đủ rõ. Chỉ tạo mô hình dữ liệu khi nó giúp biểu diễn một cấu trúc nghiệp vụ hoặc tài liệu có nhiều thành phần và có thể được nhiều implementor sử dụng.

## 8. Dấu hiệu hợp đồng bị thiết kế sai

- **Hai API bị ép giống nhau một cách máy móc.** Mỗi phương thức abstraction có một phương thức implementor tương ứng dù ngữ nghĩa khác nhau. Hãy thiết kế implementor theo khả năng mà abstraction thực sự cần.
- **Abstraction gọi trực tiếp API của thư viện cụ thể.** Ví dụ **Report** sử dụng **HtmlBuilder.startTag()** hoặc kiểu cấu hình của thư viện PDF. Điều đó làm mất tính độc lập của implementor.
- **Implementor biết loại nghiệp vụ cụ thể.** Nếu **HtmlDocumentOutput** kiểm tra **instanceof MonthlyReport** để chọn cách tạo tài liệu, trách nhiệm nghiệp vụ đã rò rỉ sang chiều triển khai.
- **Hợp đồng quá rộng.** Interface chứa nhiều thao tác mà abstraction không dùng, khiến mọi implementor phải cung cấp các khả năng không liên quan.
- **Hợp đồng quá hẹp hoặc thiếu ngữ nghĩa.** Không có cách hoàn tất, hủy hoặc báo lỗi phù hợp; các implementor phải dựa vào quy ước ngầm khác nhau.
- **Client biết quy trình triển khai.** Client phải tự gọi **begin()**, **writeParagraph()** và **finish()** thay vì yêu cầu **Report.export()**. Khi đó, chi tiết của implementor đã lọt ra ngoài abstraction.

## 9. Refactor khi API nghiệp vụ đang phụ thuộc vào API công nghệ

Giả sử **MonthlyReport** gọi trực tiếp một thư viện HTML. Để tách hợp đồng:

1. Tìm các thao tác mà báo cáo thực sự cần, chẳng hạn bắt đầu tài liệu, thêm nội dung và hoàn tất.
2. Định nghĩa implementor contract bằng ngôn ngữ trung lập, không dùng tên lớp hoặc kiểu riêng của thư viện hiện tại.
3. Tạo concrete implementor bọc thư viện hiện tại và chuyển các thao tác trung lập sang API của nó.
4. Đưa tham chiếu implementor vào abstraction qua constructor. Chuyển các lời gọi công nghệ cụ thể thành lời gọi qua giao diện.
5. Giữ API cấp cao ổn định cho client; để abstraction điều phối thứ tự các thao tác implementor.
6. Thêm một concrete implementor thứ hai, chẳng hạn Markdown, để xác nhận hợp đồng không bị thiết kế xoay quanh duy nhất thư viện ban đầu.
7. Kiểm tra trường hợp thành công, lỗi giữa quy trình, hủy tài liệu và tái sử dụng implementor.

Nếu thư viện cũ có API rất khác hợp đồng trung lập, một lớp adapter có thể chuyển đổi lời gọi. Adapter khi đó đóng vai trò concrete implementor hoặc một thành phần bên trong concrete implementor. Bridge vẫn giữ nhiệm vụ tách hai chiều biến thể; Adapter xử lý sự không tương thích của một API có sẵn.

## 10. Tự kiểm tra

**Tình huống A:** Client gọi **payment.process(order)**. Phía triển khai cần **openConnection()**, **authorize(amount)**, **capture(reference)** và **closeConnection()**. Hai API có cần giống nhau không?

**Gợi ý:** Không. **process(order)** là thao tác cấp cao. Các thao tác kết nối, xác thực và thu tiền tạo thành giao thức triển khai mà abstraction điều phối. Implementor contract phải mô tả rõ trạng thái giao dịch, cách xử lý lỗi và việc giải phóng kết nối.

**Tình huống B:** Một lớp **Report** gọi trực tiếp **HtmlBuilder.startTag()** và **HtmlBuilder.appendText()**. Khi thêm Markdown, nhóm phát triển phải sửa **Report**. Dấu hiệu vấn đề nằm ở đâu?

**Gợi ý:** Abstraction đang phụ thuộc vào API công nghệ cụ thể. Hãy định nghĩa một hợp đồng trung lập cho việc tạo tài liệu và để từng concrete implementor chuyển các thao tác đó thành HTML hoặc Markdown.

**Tình huống C:** **DocumentOutput** có thêm phương thức **setHtmlCssClass()** dù Markdown không có khái niệm CSS class. Có nên giữ phương thức này trong hợp đồng chung không?

**Gợi ý:** Không nên nếu abstraction không cần khả năng đặc thù đó. Hãy giữ giao diện chung ở mức ngữ nghĩa tài liệu; cấu hình CSS có thể thuộc riêng **HtmlDocumentOutput** hoặc một cơ chế cấu hình chuyên biệt.

Khi thiết kế implementor contract cho Bridge, hãy bắt đầu từ API nghiệp vụ mà client cần, lần theo các khả năng mà abstraction phải ủy quyền, rồi đặt một giao diện trung lập cho những khả năng đó. Hai hợp đồng có thể khác nhau về hình dạng và mức độ chi tiết, miễn là implementor cung cấp đúng ngữ nghĩa mà abstraction cần để hoàn thành chức năng.
