# Kiểm tra luồng cộng tác khi thay implementation mà giữ nguyên thao tác của client

Một dấu hiệu quan trọng cho thấy Bridge được tổ chức đúng là client tiếp tục gọi cùng một thao tác cấp cao trong khi cách thực hiện bên dưới có thể thay đổi. Client làm việc với abstraction; abstraction chuẩn bị dữ liệu và ủy quyền cho implementor qua một interface ổn định. Concrete implementor được chọn sẽ quyết định chi tiết thực thi và kết quả cụ thể.

Bài học này tập trung vào trình tự cộng tác khi một thao tác đi qua các đối tượng Bridge. Ta sẽ theo dõi lời gọi từ client đến abstraction, từ abstraction đến implementor, sau đó thay implementation và quan sát vì sao mã client vẫn giữ nguyên. Ví dụ sử dụng chức năng xuất báo cáo với nhiều định dạng.

## 1. Nhìn luồng cộng tác từ góc độ runtime

Sơ đồ lớp cho biết những kiểu nào tồn tại và chúng liên kết ra sao. Luồng cộng tác cho biết điều gì xảy ra khi chương trình đang chạy: đối tượng nào nhận lời gọi, dữ liệu được chuẩn bị ở đâu, phương thức nào được ủy quyền và kết quả quay về theo đường nào.

Trong Bridge, các vai trò tham gia luồng thường là:

| Vai trò | Trách nhiệm trong một lần gọi |
|---|---|
| Client | Gọi thao tác công khai trên abstraction và sử dụng kết quả. |
| Abstraction | Thực hiện chính sách cấp cao, chuẩn bị dữ liệu cần thiết và ủy quyền phần triển khai. |
| Refined Abstraction | Bổ sung hoặc chuyên biệt hóa hành vi cấp cao khi có yêu cầu nghiệp vụ khác nhau. |
| Implementor | Cung cấp hợp đồng cho các thao tác nền tảng mà abstraction cần. |
| Concrete Implementor | Thực thi hợp đồng theo một công nghệ hoặc cách biểu diễn cụ thể. |

Client không cần biết concrete implementor nào đang được giữ bên trong abstraction. Abstraction chỉ dựa vào interface implementor, vì vậy lời gọi được phân giải đến đối tượng thực tế tại runtime thông qua đa hình.

## 2. Ví dụ: xuất báo cáo theo nhiều định dạng

Giả sử một ứng dụng có nhiều loại báo cáo như báo cáo doanh thu và báo cáo sự cố. Người dùng có thể xuất báo cáo thành HTML để hiển thị trên web hoặc Markdown để lưu vào kho tài liệu.

Hai chiều biến thể là:

- **Abstraction:** loại báo cáo, chẳng hạn `SalesReport` và `IncidentReport`. Mỗi loại chịu trách nhiệm cung cấp tiêu đề và nội dung theo nghiệp vụ.
- **Implementor:** cách biểu diễn báo cáo, chẳng hạn `HtmlRenderer` và `MarkdownRenderer`. Mỗi renderer quyết định cách tạo chuỗi đầu ra.

`Report` giữ một tham chiếu `ReportRenderer`. Client chỉ gọi `export()`. Bên trong, `Report` lấy dữ liệu nghiệp vụ rồi gọi `render(...)` trên implementor đang được cấu hình.

```mermaid
classDiagram
    class Report {
        <<Abstraction>>
        -ReportRenderer renderer
        +export() String
        +changeRenderer(renderer)
        #title() String
        #sections() List
    }
    class SalesReport {
        <<Refined Abstraction>>
    }
    class IncidentReport {
        <<Refined Abstraction>>
    }
    class ReportRenderer {
        <<Implementor>>
        +render(title, sections) String
    }
    class HtmlRenderer {
        <<Concrete Implementor>>
    }
    class MarkdownRenderer {
        <<Concrete Implementor>>
    }
    Report <|-- SalesReport
    Report <|-- IncidentReport
    ReportRenderer <|.. HtmlRenderer
    ReportRenderer <|.. MarkdownRenderer
    Report *--> ReportRenderer : composition
```

## 3. Theo dõi một lần gọi `export()`

Giả sử client đang giữ một đối tượng `SalesReport` được cấu hình với `HtmlRenderer`. Trình tự cộng tác diễn ra như sau:

1. Client gọi `report.export()` qua API công khai của `Report`.
2. Đối tượng `SalesReport` thực thi phần hành vi kế thừa từ `Report`. Khi cần dữ liệu, nó cung cấp tiêu đề và các mục nội dung theo nghiệp vụ.
3. `Report` lấy tham chiếu implementor đang được giữ trong trường `renderer`.
4. `Report` gọi `renderer.render(title, sections)`. Kiểu khai báo của tham chiếu là `ReportRenderer`, nhưng phương thức được thực thi thuộc concrete object đang được gắn vào.
5. `HtmlRenderer` định dạng dữ liệu thành HTML và trả chuỗi kết quả về `Report`.
6. `Report` trả kết quả cho client. Client hiển thị hoặc lưu chuỗi đó theo nhu cầu.

```mermaid
sequenceDiagram
    actor Client
    participant Report as SalesReport (Report.export)
    participant Renderer as renderer: HtmlRenderer
    Client->>Report: export()
    Report->>Report: title(), sections()
    Report->>Renderer: render(title, sections)
    Note over Report,Renderer: Trường renderer được khai báo kiểu ReportRenderer
    Renderer-->>Report: chuỗi HTML
    Report-->>Client: kết quả export
```

Trong sơ đồ, `renderer` đại diện cho đối tượng được tham chiếu qua interface. Lời gọi không cần một nhánh `if` để chọn HTML. Cơ chế dispatch động của Java chuyển lời gọi đến `HtmlRenderer.render(...)` vì đó là đối tượng thực tế.

## 4. Thay implementation nhưng giữ nguyên thao tác của client

Sau khi xuất HTML, ứng dụng có thể cần lưu báo cáo dưới dạng Markdown. Ta thay đối tượng được giữ trong `renderer` bằng một `MarkdownRenderer`. Lần gọi tiếp theo vẫn là `report.export()`; chữ ký phương thức và kiểu abstraction mà client sử dụng không thay đổi.

```mermaid
sequenceDiagram
    actor Client
    participant Report as SalesReport (Report.export)
    participant Markdown as renderer: MarkdownRenderer
    Client->>Report: changeRenderer(new MarkdownRenderer())
    Report->>Report: renderer = implementation mới
    Client->>Report: export()
    Report->>Markdown: render(title, sections)
    Markdown-->>Report: chuỗi Markdown
    Report-->>Client: kết quả export
```

Điều thay đổi là đối tượng nhận lời gọi `render(...)`. Client vẫn tương tác với abstraction qua `export()`. Đây là lợi ích thực tế của composition: abstraction có thể cộng tác với một implementor khác trong khi API cấp cao được giữ ổn định.

Không phải hệ thống nào cũng cần thay implementation trên cùng một đối tượng. Nếu định dạng được quyết định khi tạo báo cáo và không đổi trong vòng đời của nó, truyền renderer qua constructor là đủ. Nếu yêu cầu cho phép đổi định dạng khi chạy, có thể cung cấp phương thức cấu hình như `changeRenderer`. Quyết định này thuộc về vòng đời đối tượng và yêu cầu sản phẩm.

## 5. Ví dụ Java hoàn chỉnh

Đoạn mã sau có hai loại báo cáo và hai cách kết xuất. Phương thức `deliver(Report report)` đại diện cho mã client: nó chỉ gọi `export()` và không cần biết báo cáo được kết xuất thành định dạng nào.

```java
import java.util.Arrays;
import java.util.List;
import java.util.Objects;

public class BridgeCollaborationDemo {
    interface ReportRenderer {
        String render(String title, List<String> sections);
    }

    static final class HtmlRenderer implements ReportRenderer {
        @Override
        public String render(String title, List<String> sections) {
            StringBuilder output = new StringBuilder();
            output.append("<article>\n  <h1>")
                  .append(title)
                  .append("</h1>\n  <ul>\n");

            for (String section : sections) {
                output.append("    <li>")
                      .append(section)
                      .append("</li>\n");
            }

            return output.append("  </ul>\n</article>").toString();
        }
    }

    static final class MarkdownRenderer implements ReportRenderer {
        @Override
        public String render(String title, List<String> sections) {
            StringBuilder output = new StringBuilder("# ")
                .append(title).append("\n\n");

            for (String section : sections) {
                output.append("- ").append(section).append("\n");
            }

            return output.toString();
        }
    }

    abstract static class Report {
        private volatile ReportRenderer renderer;

        protected Report(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        public final String export() {
            // Mỗi lần export dùng một tham chiếu renderer nhất quán.
            ReportRenderer selectedRenderer = renderer;
            return selectedRenderer.render(title(), sections());
        }

        public final void changeRenderer(ReportRenderer renderer) {
            this.renderer = Objects.requireNonNull(renderer, "renderer");
        }

        protected abstract String title();
        protected abstract List<String> sections();
    }

    static final class SalesReport extends Report {
        SalesReport(ReportRenderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Báo cáo doanh thu";
        }

        @Override
        protected List<String> sections() {
            return Arrays.asList(
                "Doanh thu tháng: 250 triệu đồng",
                "Tăng trưởng so với tháng trước: 8%"
            );
        }
    }

    static final class IncidentReport extends Report {
        IncidentReport(ReportRenderer renderer) {
            super(renderer);
        }

        @Override
        protected String title() {
            return "Báo cáo sự cố";
        }

        @Override
        protected List<String> sections() {
            return Arrays.asList(
                "Thời gian gián đoạn: 12 phút",
                "Nguyên nhân: dịch vụ phụ thuộc phản hồi chậm"
            );
        }
    }

    // Client chỉ phụ thuộc vào abstraction Report.
    static void deliver(Report report) {
        System.out.println(report.export());
    }

    public static void main(String[] args) {
        Report sales = new SalesReport(new HtmlRenderer());

        // Lần đầu: cùng thao tác export(), kết quả là HTML.
        deliver(sales);

        // Đổi implementor, giữ nguyên đối tượng và API client.
        sales.changeRenderer(new MarkdownRenderer());
        deliver(sales);

        // Một refined abstraction khác cũng dùng lại MarkdownRenderer.
        Report incident = new IncidentReport(new MarkdownRenderer());
        deliver(incident);
    }
}
```

Lưu mã vào `BridgeCollaborationDemo.java`, sau đó biên dịch và chạy bằng JDK:

```bash
javac BridgeCollaborationDemo.java
java BridgeCollaborationDemo
```

Kết quả cho thấy lần gọi đầu tiên tạo nội dung HTML. Sau khi thay renderer, chính biến `sales` vẫn được truyền vào `deliver`, nhưng `export()` trả về nội dung Markdown. `IncidentReport` cũng có thể dùng `MarkdownRenderer` mà không cần một lớp kết hợp như `IncidentMarkdownReport`.

Trong ví dụ, `volatile` giúp các luồng nhìn thấy tham chiếu renderer mới sau khi cấu hình thay đổi. Mỗi lần `export()` chụp tham chiếu hiện tại vào biến cục bộ để một lần gọi sử dụng cùng một implementor. Điều này không tự động làm renderer an toàn khi nhiều luồng cùng gọi; nếu concrete renderer có trạng thái thay đổi, cần thiết kế đồng bộ hoặc tạo instance riêng phù hợp. Trong hệ thống không cần thay đổi lúc chạy, có thể dùng trường `final` và bỏ `changeRenderer` để cấu hình bất biến.

Lưu ý: ví dụ HTML chỉ minh họa luồng ủy quyền. Ứng dụng thực tế phải escape dữ liệu đầu vào và áp dụng quy tắc bảo mật phù hợp trước khi đưa nội dung vào HTML.

## 6. Xác định đúng trách nhiệm trong từng bước

Khi đọc hoặc thiết kế luồng cộng tác, hãy kiểm tra dữ liệu và hành vi đang nằm ở đúng phía chưa:

| Bước | Nên thuộc về | Cần tránh |
|---|---|---|
| Nhận yêu cầu xuất báo cáo | Client và API của abstraction | Client chọn và gọi trực tiếp `HtmlRenderer` hoặc `MarkdownRenderer`. |
| Xác định tiêu đề, dữ liệu, quy tắc nghiệp vụ | Abstraction và refined abstraction | Renderer phải nhận biết loại báo cáo bằng `instanceof`. |
| Chọn implementor được cấu hình | Composition/configuration của abstraction | Abstraction tự tạo concrete renderer bằng `new` ở bên trong mỗi lần gọi. |
| Chuyển dữ liệu thành định dạng | Concrete implementor | Abstraction chứa nhiều nhánh điều kiện cho từng định dạng. |
| Trả kết quả cho bên gọi | Abstraction trả kết quả từ implementor về client | Client phụ thuộc vào chi tiết nội bộ của renderer. |

Abstraction có thể chuẩn bị dữ liệu theo nghiệp vụ trước khi ủy quyền. Implementor chịu trách nhiệm cho phần kỹ thuật mà hợp đồng mô tả. Nếu renderer bắt đầu quyết định chính sách nghiệp vụ của báo cáo, hai trách nhiệm đang bị trộn lẫn. Nếu abstraction tự xử lý chi tiết định dạng, lợi ích của việc tách implementor bị suy giảm.

## 7. Cách kiểm tra luồng cộng tác

Có thể dùng các câu hỏi sau khi review hoặc kiểm thử một triển khai Bridge:

1. **Client gọi abstraction nào?** Mã client có chỉ cần biết kiểu abstraction hoặc interface cấp cao không?
2. **Abstraction chuẩn bị dữ liệu gì?** Dữ liệu nghiệp vụ có được cung cấp bởi refined abstraction thay vì bị nhúng vào concrete implementor không?
3. **Lời gọi được ủy quyền qua hợp đồng nào?** Abstraction có gọi interface implementor thay vì gọi concrete class trực tiếp không?
4. **Đối tượng thực tế nào nhận lời gọi?** Có thể thay concrete implementor bằng một implementation khác mà không sửa client không?
5. **Kết quả quay về theo đường nào?** Abstraction có giữ API và chuyển kết quả phù hợp về client không?
6. **Điều gì xảy ra khi implementation thay đổi?** Một lần gọi đang diễn ra có được xử lý nhất quán không, đặc biệt nếu cấu hình có thể thay đổi đồng thời?

Một phép thử đơn giản là tạo một implementor giả trong kiểm thử, ghi nhận tham số nhận được và trả về một chuỗi cố định. Gọi `export()` qua abstraction rồi xác nhận implementor giả đã được gọi đúng một lần với tiêu đề và dữ liệu mong đợi. Sau đó thay bằng implementor khác và chạy lại cùng thao tác client. Nếu phải thay đổi mã client để thực hiện phép thử thứ hai, cần kiểm tra lại nơi đang chọn concrete implementation.

## 8. Các lỗi thường gặp khi thay implementation

- **Client gọi concrete implementor trực tiếp:** client phải biết định dạng và cách khởi tạo renderer. Khi đổi định dạng, mã gọi cũng phải thay đổi.
- **Abstraction chứa nhánh theo concrete class:** các điều kiện như `if (renderer instanceof HtmlRenderer)` khiến abstraction biết chi tiết của implementor và khó mở rộng.
- **Thay đổi hợp đồng mà không cập nhật implementor:** nếu thêm phương thức bắt buộc vào `ReportRenderer`, các lớp hiện thực cần được cập nhật để đáp ứng hợp đồng mới.
- **Đổi implementation giữa một thao tác:** nếu một lần xuất gọi nhiều phương thức trên renderer và tham chiếu có thể thay đổi giữa chừng, kết quả có thể được tạo bởi nhiều implementation. Hãy chụp tham chiếu một lần cho mỗi thao tác hoặc giữ cấu hình bất biến.
- **Cho rằng đổi implementation sẽ giữ nguyên mọi đặc tính đầu ra:** API của client có thể giữ nguyên trong khi định dạng, metadata, hiệu năng hoặc lỗi có thể khác. Hợp đồng cần mô tả những đặc tính mà client được phép dựa vào.
- **Chia sẻ renderer có trạng thái mà không xét đồng thời:** composition không tự bảo đảm thread-safety. Cần xác định vòng đời và chính sách chia sẻ của concrete implementor.

## 9. Ghi nhớ

- Luồng Bridge đi từ client đến abstraction, rồi abstraction ủy quyền qua interface implementor đến concrete implementor đang được gắn vào.
- Kết quả từ implementor quay về abstraction, sau đó abstraction trả kết quả cho client qua thao tác cấp cao ổn định.
- Thay concrete implementor làm thay đổi cách thực thi; client vẫn gọi cùng API abstraction nếu hợp đồng cấp cao không đổi.
- Abstraction giữ chính sách và dữ liệu cấp cao; implementor giữ chi tiết thực thi được tách riêng.
- Khi cho phép thay implementation lúc chạy, cần xác định thời điểm thay đổi, tính nhất quán của từng lời gọi và an toàn khi nhiều luồng cùng sử dụng.
