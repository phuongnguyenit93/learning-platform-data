# Thiết lập bất biến và hành vi cần giữ trước khi di chuyển mã

Refactor một hệ thống từ kế thừa sang Bridge có thể làm thay đổi nhiều lớp cùng lúc. Trước khi di chuyển mã, cần ghi lại **hành vi quan sát được**, **bất biến của miền nghiệp vụ** và **các tổ hợp được hỗ trợ**. Những điều này tạo thành đường cơ sở để xác định refactor đã giữ đúng ý nghĩa của chương trình hay chưa.

Ví dụ, một ứng dụng tạo báo cáo có hai chiều biến thể: loại báo cáo (`SummaryReport`, `AuditReport`) và định dạng xuất (`Markdown`, `HTML`). Hệ thống cũ có các lớp kết hợp như `SummaryMarkdownReport`, `SummaryHtmlReport`, `AuditMarkdownReport` và `AuditHtmlReport`. Mỗi lớp vừa tạo nội dung báo cáo vừa định dạng đầu ra. Khi tách hai chiều bằng Bridge, mục tiêu là giữ nguyên nội dung và quy tắc nghiệp vụ của báo cáo trong khi chuyển phần định dạng sang implementor.

## Vì sao phải ghi lại hành vi trước khi refactor?

Code hiện tại có thể chứa những quy tắc không được ghi trong tài liệu: thứ tự các mục, cách xử lý dữ liệu rỗng, cách làm tròn số, cách sắp xếp sự kiện hoặc cách báo lỗi. Nếu chỉ nhìn tên lớp và chuyển phương thức sang interface, ta có thể vô tình thay đổi những quy tắc này.

Trước khi chỉnh sửa, hãy phân biệt ba loại thông tin:

- **Hành vi quan sát được:** điều client hoặc người dùng thực sự nhận được, như nội dung báo cáo, thứ tự mục, định dạng tiêu đề và lỗi công khai.
- **Bất biến nghiệp vụ:** điều luôn phải đúng bất kể cách triển khai, như báo cáo kiểm toán giữ thứ tự sự kiện, tổng doanh thu không bị thay đổi bởi định dạng xuất, hoặc dữ liệu đầu vào không bị sửa tại chỗ.
- **Chi tiết triển khai có thể thay đổi:** tên lớp cũ, cách tạo chuỗi tạm, thư viện xuất file hoặc cấu trúc kế thừa. Chỉ giữ lại nếu nó là một phần của hợp đồng công khai.

Một refactor thành công giữ được hai nhóm đầu và có thể thay nhóm thứ ba.

## Nhận diện hai chiều biến thể trong hệ thống cũ

Giả sử cấu trúc hiện tại gồm các lớp:

| Lớp cũ | Loại báo cáo | Định dạng |
|---|---|---|
| `SummaryMarkdownReport` | Tổng quan | Markdown |
| `SummaryHtmlReport` | Tổng quan | HTML |
| `AuditMarkdownReport` | Kiểm toán | Markdown |
| `AuditHtmlReport` | Kiểm toán | HTML |

Các lớp kết hợp thường lặp lại hai phần logic:

1. Tạo nội dung có ý nghĩa nghiệp vụ cho từng loại báo cáo.
2. Chuyển nội dung đó sang định dạng Markdown hoặc HTML.

Hai phần này thay đổi độc lập. Khi thêm `InventoryReport`, nội dung nghiệp vụ mới phải có thể dùng với các định dạng hiện có. Khi thêm định dạng `PlainText`, các loại báo cáo hiện có phải có thể xuất ra định dạng đó mà không cần viết lại quy tắc nghiệp vụ.

```mermaid
classDiagram
    class SummaryMarkdownReport
    class SummaryHtmlReport
    class AuditMarkdownReport
    class AuditHtmlReport
    class ReportBase
    ReportBase <|-- SummaryMarkdownReport
    ReportBase <|-- SummaryHtmlReport
    ReportBase <|-- AuditMarkdownReport
    ReportBase <|-- AuditHtmlReport
```

Với `m` loại báo cáo và `n` định dạng, cách ghép bằng lớp con có thể cần đến `m × n` lớp. Quan trọng hơn số lượng lớp là việc một thay đổi ở một chiều thường buộc phải sửa nhiều lớp ở chiều còn lại.

## Lập danh sách bất biến trước khi di chuyển mã

Không bắt đầu bằng việc tạo interface. Trước hết, hãy xác định điều gì phải giữ nguyên. Với ví dụ báo cáo, có thể ghi lại các bất biến sau:

| Mã | Bất biến hoặc hành vi cần giữ | Cách xác minh |
|---|---|---|
| R1 | `SummaryReport` luôn có tiêu đề “Báo cáo tổng quan”. | So sánh tiêu đề trong nội dung trung lập. |
| R2 | Các mục tổng quan xuất hiện theo thứ tự doanh thu rồi số đơn hàng. | So sánh danh sách mục theo vị trí. |
| R3 | `AuditReport` giữ thứ tự sự kiện do nguồn dữ liệu cung cấp. | So sánh chuỗi sự kiện trước và sau refactor. |
| R4 | Bộ định dạng không thay đổi giá trị nghiệp vụ hoặc sắp xếp lại mục. | Dùng cùng một `ReportDocument` cho cả hai exporter. |
| R5 | Dữ liệu đầu vào không bị sửa bởi quá trình xuất. | Dùng bản sao đầu vào và xác nhận sau khi gọi. |
| R6 | Client vẫn có thể yêu cầu tạo báo cáo qua API công khai `generate()`. | Kiểm thử ở cấp client. |
| R7 | Cặp loại báo cáo và định dạng nào được hỗ trợ phải được giữ nguyên. | Đối chiếu ma trận tương thích. |

Danh sách này cần phản ánh yêu cầu thực tế. Không nên biến mọi chi tiết đang tình cờ xảy ra thành bất biến. Ví dụ, tên biến cục bộ hoặc thứ tự các lời gọi nội bộ không cần được giữ nếu client không quan sát được và không mang ý nghĩa nghiệp vụ.

## Ghi lại đầu ra hiện tại bằng characterization tests

Khi hệ thống chưa có kiểm thử tốt, hãy tạo các kiểm thử mô tả hành vi hiện tại trước khi refactor. Các kiểm thử này thường được gọi là *characterization tests*. Chúng giúp ghi nhận điều chương trình đang làm, kể cả khi code chưa được thiết kế lý tưởng.

Ví dụ, nếu `SummaryMarkdownReport.generate()` hiện trả về:

```text
# Báo cáo tổng quan
- Doanh thu: 125 triệu đồng
- Số đơn hàng: 320
```

hãy lưu lại đầu ra hoặc các phần có ý nghĩa của nó. Với báo cáo kiểm toán, hãy ghi lại thứ tự sự kiện và cách biểu diễn thời gian. Với HTML, hãy kiểm tra nội dung được escape đúng để dữ liệu chứa ký tự `<` hoặc `&` không trở thành markup ngoài ý muốn.

Ví dụ kiểm thử JUnit 5 trước refactor:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SummaryMarkdownReportCharacterizationTest {
    @Test
    void keepsCurrentTitleAndSectionOrder() {
        SummaryMarkdownReport report =
                new SummaryMarkdownReport(125, 320);

        String expected = String.join("\n",
                "# Báo cáo tổng quan",
                "- Doanh thu: 125 triệu đồng",
                "- Số đơn hàng: 320");

        assertEquals(expected, report.generate());
    }
}
```

Nếu đầu ra chứa timestamp, ID ngẫu nhiên hoặc dữ liệu môi trường, hãy cố định đồng hồ, nguồn dữ liệu và cấu hình trong kiểm thử. Nếu định dạng có khoảng trắng hoặc xuống dòng không mang ý nghĩa, có thể so sánh cấu trúc đã chuẩn hóa; nhưng không được chuẩn hóa đến mức che mất khác biệt mà người dùng thực sự quan sát được.

## Xác định ma trận tương thích

Trước khi tách lớp, ghi lại cặp nào thực sự hợp lệ. Trong ví dụ này, cả hai loại báo cáo đều hỗ trợ cả hai định dạng:

| Loại báo cáo / Exporter | Markdown | HTML |
|---|:---:|:---:|
| `SummaryReport` | Hợp lệ | Hợp lệ |
| `AuditReport` | Hợp lệ | Hợp lệ |

Ma trận giúp tránh một lỗi refactor thường gặp: tạo được cấu trúc kỹ thuật để ghép mọi cặp nhưng vô tình cho phép một tổ hợp nghiệp vụ không được hỗ trợ. Nếu một loại báo cáo có quy tắc bảo mật hoặc định dạng bắt buộc, hãy đánh dấu cặp không hợp lệ và kiểm tra nó tại factory hoặc composition root.

Ma trận cũng là cơ sở để xác định những lớp cần kiểm thử sau khi di chuyển. Không nhất thiết phải thử mọi trường hợp dữ liệu nếu đã có kiểm thử hợp đồng và kiểm thử nghiệp vụ; nhưng mọi cặp được hỗ trợ phải được kiểm tra ít nhất một lần ở mức tích hợp.

## Chọn ranh giới giữa Abstraction và Implementor

Sau khi biết điều cần giữ, ta mới xác định phần nào thuộc mỗi phía:

- `Report` là Abstraction. Nó giữ `ReportExporter`, cung cấp API `generate()` và điều phối việc tạo nội dung rồi ủy quyền xuất.
- `SummaryReport` và `AuditReport` là Refined Abstraction. Chúng tạo nội dung báo cáo theo quy tắc nghiệp vụ.
- `ReportExporter` là Implementor contract. Nó nhận một mô hình nội dung trung lập và chuyển nó sang định dạng đầu ra.
- `MarkdownExporter` và `HtmlExporter` là Concrete Implementor. Chúng chịu trách nhiệm về cú pháp và quy tắc escape của từng định dạng.

Mô hình trung lập `ReportDocument` là ranh giới dữ liệu giữa hai phía. Nó chứa tiêu đề và danh sách mục theo đúng thứ tự mà loại báo cáo tạo ra. Exporter không cần biết nội dung đến từ `SummaryReport` hay `AuditReport`.

```mermaid
classDiagram
    class Report {
        <<abstract>>
        -ReportExporter exporter
        +generate() String
        #createDocument() ReportDocument
    }
    class SummaryReport {
        #createDocument() ReportDocument
    }
    class AuditReport {
        #createDocument() ReportDocument
    }
    class ReportDocument {
        -String title
        -List~String~ sections
    }
    class ReportExporter {
        <<interface>>
        +export(document) String
    }
    class MarkdownExporter
    class HtmlExporter
    Report <|-- SummaryReport
    Report <|-- AuditReport
    Report *-- ReportExporter : composition
    Report --> ReportDocument : tạo
    ReportExporter <|.. MarkdownExporter
    ReportExporter <|.. HtmlExporter
```

Hợp đồng `ReportExporter` chỉ nhận `ReportDocument`. Nó không nhận `Report`, `SummaryReport` hoặc `AuditReport`, vì như vậy phía implementation sẽ phụ thuộc ngược vào hierarchy abstraction.

## Ví dụ Java sau refactor

Đoạn code dưới đây thể hiện cấu trúc đích. `ReportDocument` giữ nội dung trung lập và bảo vệ danh sách mục khỏi bị sửa từ bên ngoài.

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

// Dữ liệu trung lập được chia sẻ qua Implementor contract.
final class ReportDocument {
    private final String title;
    private final List<String> sections;

    ReportDocument(String title, List<String> sections) {
        this.title = Objects.requireNonNull(title, "title");
        Objects.requireNonNull(sections, "sections");
        this.sections = Collections.unmodifiableList(
                new ArrayList<String>(sections));
    }

    String title() {
        return title;
    }

    List<String> sections() {
        return sections;
    }
}

// Implementor contract: chuyển nội dung trung lập sang định dạng đầu ra.
interface ReportExporter {
    String export(ReportDocument document);
}

// Concrete Implementor A.
class MarkdownExporter implements ReportExporter {
    @Override
    public String export(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("# ").append(document.title());
        for (String section : document.sections()) {
            output.append("\n- ").append(section);
        }
        return output.toString();
    }
}

// Concrete Implementor B.
class HtmlExporter implements ReportExporter {
    @Override
    public String export(ReportDocument document) {
        StringBuilder output = new StringBuilder();
        output.append("<h1>")
                .append(escapeHtml(document.title()))
                .append("</h1><ul>");
        for (String section : document.sections()) {
            output.append("<li>")
                    .append(escapeHtml(section))
                    .append("</li>");
        }
        output.append("</ul>");
        return output.toString();
    }

    private String escapeHtml(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}

// Abstraction: API công khai và luồng chung.
abstract class Report {
    private final ReportExporter exporter;

    protected Report(ReportExporter exporter) {
        this.exporter = Objects.requireNonNull(exporter, "exporter");
    }

    public final String generate() {
        ReportDocument document = createDocument();
        return exporter.export(document);
    }

    protected abstract ReportDocument createDocument();
}

// Refined Abstraction A: giữ quy tắc nghiệp vụ của báo cáo tổng quan.
class SummaryReport extends Report {
    private final int revenueMillions;
    private final int orderCount;

    SummaryReport(ReportExporter exporter,
                  int revenueMillions, int orderCount) {
        super(exporter);
        if (revenueMillions < 0 || orderCount < 0) {
            throw new IllegalArgumentException("values must not be negative");
        }
        this.revenueMillions = revenueMillions;
        this.orderCount = orderCount;
    }

    @Override
    protected ReportDocument createDocument() {
        List<String> sections = new ArrayList<String>();
        sections.add("Doanh thu: " + revenueMillions + " triệu đồng");
        sections.add("Số đơn hàng: " + orderCount);
        return new ReportDocument("Báo cáo tổng quan", sections);
    }
}

// Refined Abstraction B: giữ thứ tự sự kiện kiểm toán đầu vào.
class AuditReport extends Report {
    private final List<String> events;

    AuditReport(ReportExporter exporter, List<String> events) {
        super(exporter);
        Objects.requireNonNull(events, "events");
        this.events = Collections.unmodifiableList(
                new ArrayList<String>(events));
    }

    @Override
    protected ReportDocument createDocument() {
        return new ReportDocument("Nhật ký kiểm toán", events);
    }
}

public class BridgeRefactoringDemo {
    public static void main(String[] args) {
        Report summaryMarkdown =
                new SummaryReport(new MarkdownExporter(), 125, 320);
        Report summaryHtml =
                new SummaryReport(new HtmlExporter(), 125, 320);

        List<String> events = new ArrayList<String>();
        events.add("09:00 - Người dùng đăng nhập");
        events.add("09:15 - Người dùng cập nhật hồ sơ");

        Report auditMarkdown =
                new AuditReport(new MarkdownExporter(), events);
        Report auditHtml = new AuditReport(new HtmlExporter(), events);

        System.out.println(summaryMarkdown.generate());
        System.out.println(summaryHtml.generate());
        System.out.println(auditMarkdown.generate());
        System.out.println(auditHtml.generate());
    }
}
```

Trong ví dụ, mỗi refined abstraction chỉ tạo `ReportDocument`; exporter chỉ chuyển tài liệu đó thành chuỗi đầu ra. Thứ tự các mục được giữ trong `ReportDocument`, và danh sách được sao chép rồi bọc không cho sửa. `HtmlExporter` escape dữ liệu trước khi đưa vào markup. Những quy tắc này giúp bảo toàn bất biến đã ghi nhận trước khi refactor.

## So sánh hành vi trước và sau khi di chuyển

Sau khi tạo cấu trúc mới, hãy chạy lại các characterization tests trên các cặp tương ứng:

| Hành vi | Trước refactor | Sau refactor | Điều cần xác nhận |
|---|---|---|---|
| API tạo báo cáo | `generate()` trên lớp kết hợp | `generate()` trên `Report` | Client vẫn gọi được cùng API công khai. |
| Nội dung tổng quan | Logic nằm trong từng lớp Summary-format | `SummaryReport.createDocument()` | Tiêu đề, giá trị và thứ tự mục không đổi. |
| Nội dung kiểm toán | Logic nằm trong từng lớp Audit-format | `AuditReport.createDocument()` | Sự kiện giữ đúng thứ tự và nội dung. |
| Markdown | Mã định dạng lặp ở từng lớp báo cáo | `MarkdownExporter` | Tiêu đề và danh sách giữ đúng cấu trúc. |
| HTML | Mã HTML lặp ở từng lớp báo cáo | `HtmlExporter` | Nội dung được escape và thứ tự mục được giữ. |
| Cặp được hỗ trợ | Các lớp kết hợp đã tồn tại | Composition root tạo cặp mới | Không mất cặp hợp lệ hoặc tạo cặp bị cấm. |

Không nhất thiết phải giữ nguyên tên lớp cũ hoặc cấu trúc nội bộ. Điều cần giữ là kết quả và hợp đồng mà client đang dựa vào. Nếu API công khai cũ được sử dụng ở nhiều nơi, có thể giữ facade hoặc adapter chuyển tiếp trong một giai đoạn để di chuyển caller dần dần.

## Trình tự refactor an toàn

Một trình tự có thể thực hiện từng bước nhỏ và dễ kiểm tra:

1. **Chạy và ghi nhận trạng thái hiện tại.** Thu thập đầu ra mẫu, các trường hợp biên và lỗi công khai của từng lớp kết hợp.
2. **Viết characterization tests.** Cố định đầu vào và kiểm tra kết quả quan sát được. Đảm bảo các kiểm thử này chạy qua API mà client hiện tại sử dụng.
3. **Lập ma trận tương thích.** Liệt kê các loại báo cáo, định dạng và cặp được phép. Ghi rõ lý do của các cặp không hợp lệ.
4. **Tách dữ liệu trung lập.** Tạo `ReportDocument` để biểu diễn nội dung báo cáo mà không chứa chi tiết Markdown hoặc HTML.
5. **Trích xuất Implementor contract.** Tạo `ReportExporter` với thao tác nhận `ReportDocument`. Xác định rõ ngữ nghĩa đầu ra và cách báo lỗi.
6. **Di chuyển từng định dạng.** Trích xuất phần Markdown vào `MarkdownExporter`, phần HTML vào `HtmlExporter`. Chạy lại characterization tests sau mỗi lần di chuyển.
7. **Di chuyển từng loại báo cáo.** Đưa logic tạo nội dung vào `SummaryReport` và `AuditReport`. Giữ nguyên các bất biến nghiệp vụ.
8. **Ghép tại composition root.** Tạo các cặp bằng constructor injection hoặc factory. Client nhận `Report` thay vì lớp kết hợp cũ khi API cho phép.
9. **So sánh toàn bộ cặp hợp lệ.** Chạy kiểm thử cho từng ô được hỗ trợ trong ma trận và các trường hợp biên đã ghi nhận.
10. **Loại bỏ lớp cũ sau khi caller đã chuyển.** Chỉ xóa các lớp kết hợp khi không còn code nào sử dụng và hành vi đã được xác nhận.

Không nên xóa toàn bộ hệ thống cũ rồi viết lại trong một lần. Di chuyển từng trục và kiểm tra sau mỗi bước giúp xác định chính xác thay đổi nào làm sai hành vi.

## Các sai lệch thường gặp khi refactor

- **Chuyển cả logic nghiệp vụ sang exporter.** Khi đó `MarkdownExporter` phải biết cách tính doanh thu hoặc lọc sự kiện kiểm toán. Hãy giữ logic này trong refined abstraction hoặc domain service phù hợp.
- **Để exporter nhận lớp báo cáo cụ thể.** `export(SummaryReport report)` khiến implementor biết hierarchy abstraction và phải thay đổi khi có loại báo cáo mới.
- **Thay đổi thứ tự mục khi chuyển sang mô hình trung lập.** `ReportDocument` phải giữ thứ tự mà nghiệp vụ yêu cầu; không dùng cấu trúc không bảo đảm thứ tự nếu thứ tự là một phần của hợp đồng.
- **Làm mất quy tắc escape.** Định dạng HTML cần xử lý ký tự đặc biệt đúng cách; chuyển chuỗi thô sang HTML có thể tạo lỗi hiển thị hoặc rủi ro chèn markup.
- **Bỏ qua trường hợp biên.** Dữ liệu rỗng, số âm, danh sách lớn hoặc ký tự đặc biệt có thể bộc lộ khác biệt mà ví dụ thông thường không cho thấy.
- **Tạo thêm mọi cặp lớp sau refactor.** Nếu vẫn cần `SummaryMarkdownReport` và `SummaryHtmlReport` chỉ để kết hợp hai chiều, Bridge chưa được áp dụng đúng.
- **Xóa API cũ quá sớm.** Caller có thể vẫn phụ thuộc vào lớp hoặc phương thức cũ. Hãy chuyển caller và xác minh trước khi loại bỏ.

## Khi nào cần mở rộng hợp đồng thay vì chỉ thêm Refined Abstraction?

Nếu loại báo cáo mới có thể biểu diễn nội dung bằng `ReportDocument` hiện tại, chỉ cần thêm refined abstraction. Nếu một định dạng mới cần thông tin nền tảng mà `ReportDocument` chưa thể biểu diễn, hãy xác định thông tin đó có thực sự là dữ liệu chung hay chỉ là chi tiết riêng của exporter.

Ví dụ, nếu định dạng HTML cần metadata ngôn ngữ nhưng Markdown cũng có thể sử dụng metadata này, có thể mở rộng `ReportDocument` một cách có chủ đích. Nếu một exporter cần cấu hình riêng như mức nén hoặc mã hóa, hãy truyền cấu hình qua constructor của exporter hoặc một kiểu cấu hình riêng, thay vì thêm trường không liên quan vào mọi báo cáo.

Khi thay đổi interface `ReportExporter`, cần xem xét tất cả concrete implementor. Thêm phương thức abstract có thể làm các lớp hiện có không biên dịch. Phương thức `default` chỉ nên dùng nếu hành vi mặc định có ý nghĩa và phù hợp với mọi implementor được phép kết nối.

## Kiểm tra cuối trước khi chấp nhận refactor

Hãy trả lời các câu hỏi sau bằng bằng chứng từ kiểm thử hoặc đối chiếu đầu ra:

- Client còn gọi được API công khai mà nó cần không?
- Mỗi bất biến nghiệp vụ đã ghi nhận có còn đúng không?
- Các loại báo cáo còn tạo nội dung với cùng giá trị và thứ tự không?
- Các exporter có giữ ngữ nghĩa định dạng và escape không?
- Mọi cặp hợp lệ trong ma trận có hoạt động không?
- Các cặp không hợp lệ có bị chặn tại điểm lắp ghép không?
- Có concrete implementor nào phụ thuộc vào `SummaryReport`, `AuditReport` hoặc client không?
- Có lớp kết hợp cũ nào còn được caller sử dụng trước khi xóa không?

Bridge không tự bảo đảm refactor giữ đúng hành vi. Việc ghi lại bất biến, đầu ra và ma trận tương thích trước khi di chuyển mã mới tạo ra cơ sở để chứng minh điều đó. Khi các quy tắc nghiệp vụ ở phía abstraction, thao tác định dạng ở phía implementor và các cặp được ghép rõ ràng, hai chiều có thể tiếp tục mở rộng mà không làm mất những hành vi hệ thống đang dựa vào.
