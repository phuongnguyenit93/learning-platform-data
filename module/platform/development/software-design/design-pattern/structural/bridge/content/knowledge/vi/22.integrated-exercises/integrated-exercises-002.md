# Bài tập vẽ sơ đồ lớp, hợp đồng và ma trận tổ hợp trước khi viết mã

Một thiết kế Bridge tốt bắt đầu từ việc nhận diện các chiều thay đổi, không bắt đầu bằng cách tạo interface theo cảm tính. Trước khi viết Java, hãy mô tả bài toán, đặt tên cho hai trục biến thể, vẽ quan hệ giữa abstraction và implementor, xác định hợp đồng mà hai phía cùng hiểu, rồi liệt kê các tổ hợp cần hỗ trợ.

Bài học này là bài thực hành tích hợp cho module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**. Ta sẽ thiết kế hệ thống báo cáo có nhiều loại nội dung và nhiều định dạng đầu ra. Phần đầu yêu cầu người học hoàn thành các artifact thiết kế; phần sau đưa ra một lời giải mẫu để đối chiếu. Mục tiêu là chứng minh có thể thêm loại báo cáo hoặc định dạng mới mà không tạo lớp cho từng cặp.

## Bối cảnh bài toán

Một ứng dụng nội bộ cần xuất báo cáo doanh thu và báo cáo tồn kho. Người dùng có thể chọn định dạng CSV, JSON hoặc HTML. Mỗi báo cáo có quy tắc lấy dữ liệu riêng. Mỗi định dạng có quy tắc biểu diễn riêng. Một loại báo cáo phải có thể dùng với bất kỳ định dạng nào được hỗ trợ.

Yêu cầu chức năng:

1. Hỗ trợ ít nhất hai loại báo cáo: doanh thu và tồn kho.
2. Hỗ trợ ít nhất ba định dạng: CSV, JSON và HTML.
3. Mỗi loại báo cáo tạo dữ liệu theo đúng ngữ nghĩa nghiệp vụ của nó.
4. Mỗi định dạng biểu diễn cùng một mô hình dữ liệu theo quy tắc riêng.
5. Client có thể gọi một API chung để xuất mọi báo cáo.
6. Không tạo lớp riêng cho từng tổ hợp báo cáo/định dạng.
7. Khi thêm một định dạng, mã tạo dữ liệu nghiệp vụ hiện có không phải sửa.
8. Khi thêm một loại báo cáo, các renderer hiện có không phải sửa nếu hợp đồng dữ liệu vẫn đáp ứng được.

Các yêu cầu phi chức năng và giả định:

- Dữ liệu đầu vào của renderer là một mô hình trung gian có cấu trúc.
- Ví dụ dùng chuỗi cho giá trị ô để tập trung vào Bridge; ứng dụng thật có thể dùng kiểu số, ngày và tiền tệ riêng.
- Một lần gọi xuất tạo một kết quả hoàn chỉnh. Bài tập chưa yêu cầu streaming hoặc ghi file.
- Renderer không tự truy vấn cơ sở dữ liệu.
- Refined abstraction không tự chọn định dạng.

## Bước 1: xác định hai chiều biến thể

Hãy viết câu trả lời cho hai câu hỏi trước khi đặt tên lớp:

**Chiều thứ nhất thay đổi điều gì?**

Loại báo cáo thay đổi dữ liệu và quy tắc nghiệp vụ. Báo cáo doanh thu có tháng và doanh thu; báo cáo tồn kho có mã hàng và số lượng. Đây là chiều abstraction.

**Chiều thứ hai thay đổi điều gì?**

Định dạng thay đổi cách cùng dữ liệu được biểu diễn. CSV dùng hàng và dấu phân cách; JSON dùng object và array; HTML dùng bảng và markup. Đây là chiều implementor.

| Chiều | Câu hỏi thiết kế | Các biến thể ban đầu |
|---|---|---|
| Abstraction | Người dùng muốn xuất loại nội dung nghiệp vụ nào? | Báo cáo doanh thu, báo cáo tồn kho |
| Implementor | Nội dung đó được biểu diễn thành định dạng nào? | CSV, JSON, HTML |

Nếu hai chiều này có thể được mở rộng độc lập, Bridge là ứng viên phù hợp. Số tổ hợp hiện tại là 2 × 3 = 6. Nếu dùng kế thừa cho từng cặp, ta có thể phải tạo sáu lớp kết hợp ngay từ đầu và tiếp tục tăng số lớp khi thêm biến thể.

## Bước 2: xác định vai trò và tên lớp

Trước khi vẽ sơ đồ, hãy gán đúng vai trò:

| Vai trò mẫu | Tên trong bài tập | Trách nhiệm |
|---|---|---|
| Abstraction | **Report** | Giữ tham chiếu **ReportRenderer**, điều phối thao tác xuất. |
| Refined Abstraction | **SalesReport** | Tạo dữ liệu báo cáo doanh thu. |
| Refined Abstraction | **InventoryReport** | Tạo dữ liệu báo cáo tồn kho. |
| Implementor | **ReportRenderer** | Định nghĩa hợp đồng biểu diễn dữ liệu báo cáo. |
| Concrete Implementor | **CsvRenderer** | Tạo đầu ra CSV. |
| Concrete Implementor | **JsonRenderer** | Tạo đầu ra JSON. |
| Concrete Implementor | **HtmlRenderer** | Tạo đầu ra HTML. |
| Mô hình dữ liệu chung | **ReportData** | Chuyển dữ liệu nghiệp vụ sang renderer theo cấu trúc ổn định. |

Không đặt tên interface là **IReport** hoặc **IOutput** chỉ vì cần một interface. Tên nên mô tả khả năng mà abstraction cần, chẳng hạn **ReportRenderer**. Tương tự, refined abstraction nên mang tên nghiệp vụ, không gắn định dạng vào tên.

## Bước 3: vẽ sơ đồ lớp trước khi viết code

Sơ đồ cần thể hiện hai hệ phân cấp và quan hệ composition giữa chúng:

~~~mermaid
classDiagram
    class Report {
        -ReportRenderer renderer
        +generate() String
        #createData() ReportData
    }
    class SalesReport {
        +createData() ReportData
    }
    class InventoryReport {
        +createData() ReportData
    }
    class ReportRenderer {
        <<interface>>
        +render(data) String
    }
    class CsvRenderer
    class JsonRenderer
    class HtmlRenderer
    class ReportData {
        +type String
        +title String
        +columns List
        +rows List
    }
    Report <|-- SalesReport
    Report <|-- InventoryReport
    Report o--> ReportRenderer : composition
    ReportRenderer <|.. CsvRenderer
    ReportRenderer <|.. JsonRenderer
    ReportRenderer <|.. HtmlRenderer
    SalesReport ..> ReportData : creates
    InventoryReport ..> ReportData : creates
    ReportRenderer ..> ReportData : renders
~~~

Đọc sơ đồ theo ba quan hệ:

- Kế thừa theo chiều dọc: **SalesReport** và **InventoryReport** là các refined abstraction của **Report**.
- Composition theo chiều ngang: **Report** giữ một **ReportRenderer**. Đây là điểm tách hai chiều.
- Hiện thực interface: các renderer cụ thể thực hiện cùng hợp đồng và có thể thay thế cho nhau.

Mỗi đối tượng **Report** được ghép với một renderer tại thời điểm lắp ráp. Không có quan hệ kế thừa giữa **SalesReport** và **CsvRenderer**; hai lớp thuộc hai chiều khác nhau.

## Bước 4: viết hợp đồng implementor bằng ngôn ngữ của miền

Hợp đồng nên nhận mô hình dữ liệu chung thay vì nhận trực tiếp **SalesReport** hoặc **InventoryReport**. Nếu renderer nhận lớp nghiệp vụ cụ thể, chiều implementor sẽ phụ thuộc ngược vào refined abstraction và hai trục không còn độc lập.

Một hợp đồng tối thiểu:

~~~java
interface ReportRenderer {
    String render(ReportData data);
}
~~~

Hợp đồng này có một thao tác vì mọi renderer trong bài tập đều nhận cùng loại dữ liệu và trả về chuỗi. Nếu ứng dụng cần ghi file hoặc gửi dữ liệu tới dịch vụ từ xa, có thể đổi kiểu kết quả thành artifact hoặc receipt, nhưng phải xác định rõ lỗi, quyền sở hữu tài nguyên và ngữ nghĩa hoàn tất.

Mô hình trung gian:

~~~java
import java.util.List;
import java.util.Objects;

record ReportData(
        String type,
        String title,
        List<String> columns,
        List<List<String>> rows) {

    ReportData {
        type = Objects.requireNonNull(type);
        title = Objects.requireNonNull(title);
        columns = List.copyOf(Objects.requireNonNull(columns));
        rows = Objects.requireNonNull(rows).stream()
                .map(List::copyOf)
                .toList();
        for (List<String> row : rows) {
            if (row.size() != columns.size()) {
                throw new IllegalArgumentException(
                        "Each row must have the same number of cells as columns");
            }
        }
    }
}
~~~

Mô hình này xác định một cấu trúc tối thiểu chung: loại báo cáo, tiêu đề, danh sách cột và các hàng dữ liệu. Việc sao chép danh sách ngăn caller thay đổi cấu trúc sau khi tạo. Kiểm tra số ô mỗi hàng giúp renderer không phải tự xử lý một mô hình sai cấu trúc.

Trước khi chấp nhận hợp đồng, hãy trả lời:

1. Renderer có đủ thông tin để tạo định dạng mà không truy vấn ngược abstraction không?
2. Dữ liệu có giữ được ý nghĩa nghiệp vụ và thứ tự cột/hàng không?
3. Mô hình có chứa thông tin nhạy cảm mà một renderer hoặc người nhận không được phép xem không?
4. Khi thêm loại báo cáo mới, có cần thêm field riêng vào **ReportData** hay chỉ cần cung cấp giá trị trong cấu trúc hiện tại?
5. Khi thêm renderer mới, có cần thay đổi hợp đồng hay dữ liệu hiện tại đã đủ?

Nếu một định dạng cần metadata riêng, hãy cân nhắc mở rộng mô hình có chủ đích hoặc tạo một capability phụ. Tránh thêm các field chỉ dành cho một renderer nếu chúng làm mô hình trung gian phụ thuộc vào định dạng.

## Bước 5: định nghĩa hợp đồng của abstraction

Abstraction giữ implementor bằng composition và kiểm soát luồng xuất:

~~~java
import java.util.Objects;

abstract class Report {
    private final ReportRenderer renderer;

    protected Report(ReportRenderer renderer) {
        this.renderer = Objects.requireNonNull(renderer);
    }

    protected abstract ReportData createData();

    public final String generate() {
        return renderer.render(createData());
    }
}
~~~

Hợp đồng của **Report** có thể diễn đạt bằng các điều kiện:

- Constructor yêu cầu một renderer hợp lệ.
- **createData()** trả về dữ liệu đúng với loại báo cáo.
- **generate()** gọi renderer đã được tiêm vào đúng một lần cho mỗi lần gọi.
- **generate()** trả về kết quả của renderer hoặc truyền lỗi theo hợp đồng.
- Report không tự tạo renderer cụ thể và không kiểm tra tên lớp renderer.

Hai refined abstraction chỉ tạo dữ liệu nghiệp vụ:

~~~java
import java.util.List;

final class SalesReport extends Report {
    SalesReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportData createData() {
        return new ReportData(
                "sales",
                "Báo cáo doanh thu",
                List.of("Tháng", "Doanh thu"),
                List.of(
                        List.of("01/2026", "120000000"),
                        List.of("02/2026", "135000000")));
    }
}

final class InventoryReport extends Report {
    InventoryReport(ReportRenderer renderer) {
        super(renderer);
    }

    @Override
    protected ReportData createData() {
        return new ReportData(
                "inventory",
                "Báo cáo tồn kho",
                List.of("Mã hàng", "Số lượng"),
                List.of(
                        List.of("SP-01", "35"),
                        List.of("SP-02", "18")));
    }
}
~~~

Các lớp này không biết dữ liệu sẽ được chuyển thành CSV, JSON hay HTML. Đó là bằng chứng cho thấy chiều abstraction không phụ thuộc concrete implementor.

## Bước 6: lập ma trận tổ hợp trước khi viết renderer

Ma trận là artifact quan trọng để chứng minh hai chiều thực sự độc lập. Hãy liệt kê từng refined abstraction theo hàng và từng concrete implementor theo cột:

| Loại báo cáo | CsvRenderer | JsonRenderer | HtmlRenderer |
|---|---|---|---|
| SalesReport | S1 | S2 | S3 |
| InventoryReport | I1 | I2 | I3 |

Mỗi ô phải có một câu trả lời cho ba câu hỏi:

- Có thể ghép được về mặt kiểu và hợp đồng không?
- Kết quả đầu ra mong đợi có ý nghĩa không?
- Cần kiểm thử điều gì để chứng minh tổ hợp đó hoạt động?

Ma trận kiểm tra chi tiết:

| Mã | Tổ hợp | Kết quả kỳ vọng | Kiểm tra tối thiểu |
|---|---|---|---|
| S1 | SalesReport + CsvRenderer | Tiêu đề, cột tháng/doanh thu và hai hàng CSV. | Header, số hàng, escaping giá trị. |
| S2 | SalesReport + JsonRenderer | JSON có type sales, title, columns và rows. | Parse được JSON; trường và thứ tự dữ liệu đúng. |
| S3 | SalesReport + HtmlRenderer | Bảng HTML có tiêu đề doanh thu. | Có thead, tbody và nội dung được escape. |
| I1 | InventoryReport + CsvRenderer | CSV có mã hàng và số lượng. | Header và hai hàng đúng. |
| I2 | InventoryReport + JsonRenderer | JSON có type inventory và dữ liệu tồn kho. | Parse được JSON; trường type đúng. |
| I3 | InventoryReport + HtmlRenderer | Bảng HTML có cột mã hàng và số lượng. | Cấu trúc bảng và nội dung được escape. |

**Tiêu chí hoàn thành ma trận:** cả sáu ô phải được giải thích trước khi viết mã. Nếu một ô không hợp lệ, phải ghi rõ lý do nghiệp vụ hoặc giới hạn hợp đồng. Không để một ô trống chỉ vì chưa nghĩ đến cách kiểm thử.

## Bước 7: xác định nơi lắp ráp và lựa chọn biến thể

Composition root biết các lớp cụ thể và ghép một báo cáo với renderer. Client thông thường chỉ nhận **Report**:

~~~java
import java.util.List;

public class ReportBridgeDemo {
    public static void main(String[] args) {
        List<ReportRenderer> renderers = List.of(
                new CsvRenderer(),
                new JsonRenderer(),
                new HtmlRenderer());

        for (ReportRenderer renderer : renderers) {
            List<Report> reports = List.of(
                    new SalesReport(renderer),
                    new InventoryReport(renderer));

            for (Report report : reports) {
                System.out.println(report.generate());
            }
        }
    }
}
~~~

Vòng lặp tạo sáu tổ hợp từ hai loại báo cáo và ba renderer. Mỗi báo cáo dùng cùng API **generate()**. Dynamic dispatch chọn đúng refined abstraction khi gọi **createData()**, rồi interface renderer chuyển dữ liệu đến concrete implementor.

Trong ứng dụng thực tế, lựa chọn có thể đến từ cấu hình, request hoặc factory. Dù dùng cách nào, quyết định ghép hai chiều nên tập trung tại composition root hoặc tầng lắp ráp; không đặt switch theo định dạng trong từng lớp báo cáo.

## Bước 8: hiện thực renderer sau khi hợp đồng đã ổn định

Các renderer cùng thực hiện **ReportRenderer**. Ví dụ skeleton:

~~~java
final class CsvRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        // Biểu diễn title, columns và rows thành CSV.
        throw new UnsupportedOperationException("Implement CSV encoding");
    }
}

final class JsonRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        // Biểu diễn type, title, columns và rows thành JSON hợp lệ.
        throw new UnsupportedOperationException("Implement JSON encoding");
    }
}

final class HtmlRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        // Biểu diễn dữ liệu thành bảng HTML; escape nội dung ô.
        throw new UnsupportedOperationException("Implement HTML encoding");
    }
}
~~~

Các thân hàm trên là điểm bắt đầu cho bài thực hành, chưa phải implementation có thể chạy. Khi hoàn thiện:

- CSV phải escape dấu phân cách, dấu nháy và ký tự xuống dòng theo quy ước CSV.
- JSON phải mã hóa đầy đủ dấu nháy, dấu gạch chéo ngược và ký tự điều khiển. Trong ứng dụng thật, ưu tiên thư viện JSON.
- HTML phải escape dữ liệu văn bản trước khi đưa vào markup; không ghép nội dung chưa tin cậy trực tiếp vào HTML.
- Mỗi renderer phải giữ nguyên thứ tự cột và hàng theo **ReportData**.
- Renderer không được tự thay đổi dữ liệu nghiệp vụ để phù hợp định dạng.

## Bước 9: kiểm thử theo ma trận, không chỉ kiểm thử từng lớp

Kiểm thử một renderer riêng lẻ chưa chứng minh Bridge được lắp ráp đúng. Cần kiểm tra các cặp trong ma trận và một số hợp đồng chung.

Một fake renderer ghi nhận dữ liệu được gửi đến:

~~~java
final class RecordingRenderer implements ReportRenderer {
    private ReportData received;

    @Override
    public String render(ReportData data) {
        received = data;
        return "rendered:" + data.type();
    }

    ReportData received() {
        return received;
    }
}
~~~

Kiểm thử abstraction và implementor:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class ReportBridgeContractTest {
    @Test
    void salesReportGuiDungDuLieuChoRenderer() {
        RecordingRenderer renderer = new RecordingRenderer();
        Report report = new SalesReport(renderer);

        assertEquals("rendered:sales", report.generate());
        assertNotNull(renderer.received());
        assertEquals("sales", renderer.received().type());
        assertEquals(
                List.of("Tháng", "Doanh thu"),
                renderer.received().columns());
    }

    @Test
    void inventoryReportGuiDungDuLieuChoRenderer() {
        RecordingRenderer renderer = new RecordingRenderer();
        Report report = new InventoryReport(renderer);

        assertEquals("rendered:inventory", report.generate());
        assertEquals("inventory", renderer.received().type());
        assertEquals(
                List.of("Mã hàng", "Số lượng"),
                renderer.received().columns());
    }
}
~~~

Để kiểm tra ma trận đầy đủ, tạo từng báo cáo với từng renderer thật và xác nhận kết quả không rỗng, đúng định dạng. Các test định dạng nên parse JSON bằng parser, kiểm tra cấu trúc HTML bằng parser phù hợp và kiểm tra CSV bằng parser thay vì chỉ tìm một chuỗi con.

Ma trận kiểm thử có thể dùng cùng mã tổ hợp:

| Test group | Các cặp phải chạy | Assertions chính |
|---|---|---|
| Abstraction contract | S1–S3, I1–I3 với fake renderer | Loại dữ liệu và cột đúng. |
| CSV contract | S1, I1 | Header, số hàng, escaping và thứ tự. |
| JSON contract | S2, I2 | Parse thành công, type/title/columns/rows đúng. |
| HTML contract | S3, I3 | Cấu trúc bảng, escaping và nội dung. |
| Wiring | Cả sáu cặp tại composition root | Mỗi cặp dùng đúng renderer và đúng loại báo cáo. |

## Bước 10: chứng minh có thể mở rộng độc lập

Sau khi sáu tổ hợp ban đầu hoạt động, kiểm tra hai thay đổi mới:

**Thêm một loại báo cáo:** tạo **CustomerReport** mở rộng **Report** và trả về **ReportData** có type customer. Không sửa **CsvRenderer**, **JsonRenderer** hoặc **HtmlRenderer** nếu mô hình trung gian đã đủ.

**Thêm một định dạng:** tạo **PdfRenderer** thực hiện **ReportRenderer**. Không sửa **SalesReport** hoặc **InventoryReport**. Chỉ composition root hoặc factory cần đăng ký lựa chọn mới.

Ma trận sau khi mở rộng:

| Loại báo cáo | CSV | JSON | HTML | PDF |
|---|---|---|---|---|
| SalesReport | S1 | S2 | S3 | S4 |
| InventoryReport | I1 | I2 | I3 | I4 |
| CustomerReport | C1 | C2 | C3 | C4 |

Số tổ hợp tăng từ 6 lên 12, nhưng số lớp mới chỉ tăng thêm một refined abstraction và một concrete implementor. Không cần tạo 12 lớp kết hợp.

## Những thiết kế sai thường gặp trong bài tập

| Thiết kế | Vì sao sai hoặc yếu? | Cách điều chỉnh |
|---|---|---|
| **SalesCsvReport**, **SalesJsonReport**, **InventoryCsvReport** | Mã hóa tích tổ hợp vào cây kế thừa; số lớp tăng theo hai chiều. | Tách **Report** và **ReportRenderer** bằng composition. |
| **SalesReport** tự gọi **new CsvRenderer()** | Abstraction bị khóa vào một implementor cụ thể. | Nhận interface qua constructor. |
| **CsvRenderer.render(SalesReport)** | Implementor phụ thuộc refined abstraction; không thể dùng lại cho báo cáo khác. | Nhận **ReportData** chung. |
| Một lớp **ReportManager** có switch lồng theo loại và định dạng | Hai chiều vẫn bị kết hợp trong logic điều phối. | Tạo hai hệ phân cấp và lắp ráp tại composition root. |
| **ReportData** có field chỉ dành riêng cho CSV | Mô hình trung gian phụ thuộc định dạng. | Giữ mô hình trung lập hoặc định nghĩa extension có chủ đích. |
| Chỉ kiểm thử từng renderer bằng dữ liệu tự tạo | Không kiểm tra luồng từ abstraction qua implementor. | Chạy ma trận abstraction/implementor và contract tests. |
| Dùng cùng một interface nhưng ngữ nghĩa kết quả khác nhau | Các implementor không thể thay thế an toàn. | Làm rõ hợp đồng đầu ra, lỗi và thứ tự dữ liệu. |

## Phân biệt với Strategy và Adapter trong lời giải

Một renderer có thể trông giống Strategy vì client chọn một thuật toán định dạng. Tuy nhiên, trong bài tập này, mục tiêu chính là tách hai chiều: loại báo cáo nghiệp vụ và cách xuất. Có một hệ refined abstraction cùng một họ implementor, và ma trận kết hợp cho thấy cả hai chiều phát triển độc lập. Đó là ý định Bridge.

Nếu ứng dụng chỉ có một loại báo cáo và cần chọn một trong nhiều thuật toán biểu diễn cho cùng một thao tác, Strategy có thể là mô hình đơn giản hơn. Không cần tạo một cây abstraction thứ hai nếu không có chiều biến thể nghiệp vụ độc lập.

Adapter chỉ cần thiết khi một thư viện hoặc API xuất hiện không khớp với hợp đồng **ReportRenderer**. Khi đó, adapter chuyển đổi chữ ký hoặc mô hình dữ liệu của thư viện bên ngoài sang **ReportRenderer**. **CsvRenderer** không tự động là Adapter; nó là concrete implementor vì nó trực tiếp thực hiện hợp đồng mà Bridge định nghĩa.

## Rubric tự đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Nhận diện biến thể | Nêu được hai chiều và giải thích vì sao độc lập. |
| Sơ đồ lớp | Có hai hệ phân cấp, composition và chiều phụ thuộc đúng. |
| Hợp đồng implementor | Nhận mô hình trung gian, không phụ thuộc lớp báo cáo cụ thể. |
| Mô hình dữ liệu | Giữ đủ ngữ nghĩa, thứ tự và bất biến cần thiết. |
| Ma trận tổ hợp | Liệt kê đủ sáu cặp và có kết quả/kiểm thử cho từng cặp. |
| Wiring | Chọn concrete implementor ở composition root hoặc factory. |
| Mở rộng | Thêm loại báo cáo hoặc renderer mà không sửa chiều còn lại. |
| Kiểm thử | Có contract test và test đầu ra cho từng định dạng. |
| Phân biệt mẫu | Giải thích được khi nào đây là Bridge, Strategy hoặc cần Adapter. |

## Checklist trước khi bắt đầu viết mã trong dự án thật

1. Đã viết rõ yêu cầu và giả định của bài toán chưa?
2. Đã xác định hai trục thay đổi độc lập chưa?
3. Đã đặt tên vai trò abstraction, refined abstraction, implementor và concrete implementor chưa?
4. Sơ đồ có thể hiện composition thay vì lớp kết hợp theo từng cặp không?
5. Interface implementor có mô tả đúng khả năng và ngữ nghĩa chung không?
6. Mô hình dữ liệu trung gian có trung lập với định dạng không?
7. Ma trận đã liệt kê mọi tổ hợp được hỗ trợ chưa?
8. Mỗi ô trong ma trận có kết quả kỳ vọng và cách kiểm thử chưa?
9. Composition root có trách nhiệm chọn và ghép các biến thể chưa?
10. Đã mô tả tác động khi thêm một abstraction hoặc implementor mới chưa?

Các ví dụ dùng **record**, **List.of** và **Stream.toList()**, vì vậy cần JDK 16 trở lên; JDK 17 là lựa chọn phù hợp cho dự án mới. Có thể đặt các kiểu trong cùng package ở file riêng như **ReportData.java**, **ReportRenderer.java**, **Report.java**, **SalesReport.java**, **InventoryReport.java**, **CsvRenderer.java**, **JsonRenderer.java**, **HtmlRenderer.java** và **ReportBridgeDemo.java**. Các import trong mỗi khối mã thuộc file tương ứng; khi ghép nhiều khối vào một file, gom import lên đầu và chỉ khai báo một lần. Đặt kiểm thử JUnit trong test source root riêng và thêm JUnit 5 vào test classpath.

Một thiết kế Bridge chỉ thực sự thuyết phục khi sơ đồ, hợp đồng và ma trận cùng chứng minh hai chiều có thể ghép độc lập. Hãy hoàn tất ba artifact đó trước khi viết concrete renderer. Khi ma trận được kiểm tra đầy đủ, code chỉ còn là cách hiện thực một thiết kế đã có ranh giới và tiêu chí đúng sai rõ ràng.
