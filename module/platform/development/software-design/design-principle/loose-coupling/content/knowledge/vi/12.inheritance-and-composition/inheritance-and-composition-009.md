# Thay kế thừa bằng kết hợp từng bước có kiểm thử

Kế thừa cho phép lớp con dùng lại hành vi của lớp cha và ghi đè những điểm mở rộng. Cách này phù hợp khi lớp con thực sự là một dạng của lớp cha, có thể thay thế lớp cha mà vẫn giữ các cam kết hành vi. Nhưng trong nhiều hệ thống, kế thừa được dùng chủ yếu để tái sử dụng một đoạn thuật toán hoặc thay đổi một vài bước triển khai. Khi đó, lớp con bị ràng buộc với trạng thái, phương thức protected, thứ tự gọi và giả định nội bộ của lớp cha.

**Kết hợp** (*composition*) cho phép một đối tượng sử dụng hành vi của đối tượng khác thông qua một hợp đồng rõ ràng. Thay vì kế thừa để ghi đè một phần thuật toán, thành phần điều phối nhận một collaborator như `Formatter`, `Policy` hoặc `Strategy` và ủy quyền phần biến thiên cho nó.

Thay kế thừa bằng kết hợp nên được thực hiện từng bước có kiểm thử. Trước hết cần ghi nhận hành vi hiện tại, sau đó tách phần thay đổi thành một hợp đồng nhỏ, lắp ghép implementation mới và chuyển từng bên sử dụng. Các kiểm thử ở ranh giới giúp xác nhận kết quả trước và sau refactor vẫn tương đương.

## 1. Khi nào kế thừa tạo ra phụ thuộc khó thay đổi?

Hãy xem xét một lớp cha có quy trình xuất báo cáo chung:

~~~java
abstract class AbstractReportExportService {
    private final ReportStorage storage;

    protected AbstractReportExportService(ReportStorage storage) {
        this.storage = storage;
    }

    public final void export(Report report) {
        String content = format(report);
        storage.save(report.id(), fileExtension(), content);
    }

    protected abstract String format(Report report);
    protected abstract String fileExtension();
}
~~~

Hai lớp con định nghĩa cách định dạng khác nhau:

~~~java
final class CsvReportExportService
        extends AbstractReportExportService {

    CsvReportExportService(ReportStorage storage) {
        super(storage);
    }

    @Override
    protected String fileExtension() {
        return ".csv";
    }

    @Override
    protected String format(Report report) {
        StringBuilder result = new StringBuilder("label,value\n");

        for (ReportRow row : report.rows()) {
            result.append(csvCell(row.label()))
                    .append(',')
                    .append(csvCell(row.value()))
                    .append('\n');
        }

        return result.toString();
    }

    private String csvCell(String value) {
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
~~~

~~~java
final class MarkdownReportExportService
        extends AbstractReportExportService {

    MarkdownReportExportService(ReportStorage storage) {
        super(storage);
    }

    @Override
    protected String fileExtension() {
        return ".md";
    }

    @Override
    protected String format(Report report) {
        StringBuilder result =
                new StringBuilder("# " + report.title() + "\n\n");

        for (ReportRow row : report.rows()) {
            result.append("- **")
                    .append(row.label())
                    .append(":** ")
                    .append(row.value())
                    .append('\n');
        }

        return result.toString();
    }
}
~~~

Cách này có thể hoạt động tốt khi thuật toán chung ổn định và các lớp con chỉ cung cấp những điểm mở rộng đã được thiết kế rõ. Nhưng nó cũng tạo ra các ràng buộc:

- Lớp con phải kế thừa constructor và vòng đời của lớp cha.
- Lớp cha quyết định thứ tự gọi `format`, `fileExtension` và `storage.save`.
- Nếu lớp cha thêm một hook mới hoặc thay đổi cách gọi hook, mọi lớp con có thể phải điều chỉnh.
- Lớp con khó tái sử dụng riêng bộ định dạng mà không mang theo toàn bộ lớp dịch vụ.
- Một thay đổi trong lớp cha có thể làm thay đổi hành vi của tất cả lớp con cùng lúc.

Đây là dạng phụ thuộc vào lớp cơ sở (*base-class coupling*). Lớp con không chỉ phụ thuộc vào hợp đồng công khai mà còn có thể phụ thuộc vào chi tiết protected và giả định về thứ tự thực thi của lớp cha.

## 2. Không phải mọi kế thừa đều cần thay thế

Trước khi refactor, hãy xác định lý do tồn tại của quan hệ kế thừa.

Kế thừa có thể phù hợp khi:

- Lớp con thực sự là một dạng chuyên biệt của lớp cha trong mô hình miền.
- Lớp con có thể thay thế lớp cha ở mọi nơi mà không làm sai cam kết hành vi.
- Lớp cha có hợp đồng ổn định và điểm mở rộng được thiết kế rõ.
- Hành vi chung thực sự là một phần của quan hệ kiểu, không chỉ là tiện ích để tái sử dụng mã.

Kết hợp thường phù hợp hơn khi:

- Mục đích chính của kế thừa là tái sử dụng một thuật toán hoặc vài phương thức.
- Các biến thể có thể thay đổi độc lập với lớp điều phối.
- Một lớp cần phối hợp nhiều khả năng khác nhau mà không tạo cây kế thừa nhiều tầng.
- Lớp con phải biết trạng thái protected hoặc gọi `super` theo một trình tự khó hiểu.
- Cần thay implementation khi chạy hoặc trong test.

| Tiêu chí | Kế thừa | Kết hợp |
|---|---|---|
| Quan hệ | Lớp con là một dạng của lớp cha | Đối tượng sử dụng collaborator |
| Tái sử dụng | Qua hành vi và trạng thái được kế thừa | Qua ủy quyền cho thành phần khác |
| Thay đổi biến thể | Thường tạo lớp con hoặc ghi đè | Thay implementation được cung cấp |
| Phụ thuộc | Vào hợp đồng và các giả định của lớp cha | Vào hợp đồng của collaborator |
| Kiểm thử | Có thể phải kiểm tra cả lớp cha và lớp con | Có thể kiểm thử collaborator và thành phần điều phối riêng |

Không nên thay một cây kế thừa chỉ vì có nhiều lớp. Nếu quan hệ kiểu là đúng và hợp đồng thay thế được bảo đảm, giữ kế thừa có thể làm mô hình dễ hiểu hơn. Mục tiêu của refactor là giảm phụ thuộc không cần thiết và làm rõ trách nhiệm, không phải loại bỏ kế thừa bằng mọi giá.

## 3. Bước đầu tiên: ghi nhận hành vi hiện tại bằng kiểm thử

Trước khi thay cấu trúc, hãy kiểm tra hành vi mà bên sử dụng thực sự quan sát được. Với ví dụ xuất báo cáo, những điều cần bảo vệ gồm:

- Định dạng nội dung của CSV và Markdown.
- Phần mở rộng tệp được lưu.
- Mã định danh báo cáo được chuyển đến storage.
- Trường hợp báo cáo rỗng.
- Quy tắc xử lý ký tự đặc biệt trong CSV.
- Lỗi khi lưu được truyền hoặc chuyển đổi theo hợp đồng hiện tại.

Ví dụ, một test đặc trưng cho CSV có thể kiểm tra nội dung và tác động lưu trữ:

~~~java
@Test
void csvExporterStoresExpectedContent() {
    InMemoryReportStorage storage =
            new InMemoryReportStorage();

    AbstractReportExportService exporter =
            new CsvReportExportService(storage);

    Report report = sampleReport();

    exporter.export(report);

    assertEquals(report.id(), storage.lastSaved().reportId());
    assertEquals(".csv", storage.lastSaved().extension());
    assertEquals(
            "label,value\n\"name\",\"Keyboard\"\n\"price\",\"49.00\"\n",
            storage.lastSaved().content());
}
~~~

Test tương tự cho Markdown cần kiểm tra tiêu đề, các dòng dữ liệu và phần mở rộng `.md`. Có thể bổ sung test cho dữ liệu chứa dấu phẩy, dấu ngoặc kép, ký tự xuống dòng và báo cáo không có dòng dữ liệu.

Đây là **characterization test**: test ghi lại hành vi đang tồn tại để làm mốc so sánh khi thay đổi cấu trúc. Nó không cần khẳng định thiết kế hiện tại là tốt; nó ghi lại những gì client đang nhận được.

Ưu tiên kiểm tra hành vi công khai như kết quả, dữ liệu được lưu và lỗi quan sát được. Tránh kiểm thử trực tiếp thứ tự gọi các phương thức protected nếu thứ tự đó không phải cam kết của hợp đồng.

## 4. Bước thứ hai: tìm phần biến thiên và tạo hợp đồng nhỏ

Trong ví dụ, quy trình lưu báo cáo là phần chung, còn cách chuyển một báo cáo thành nội dung và phần mở rộng là phần biến thiên. Có thể đưa phần biến thiên thành một abstraction riêng:

~~~java
interface ReportFormatter {
    String fileExtension();
    String format(Report report);
}
~~~

Hợp đồng này mô tả đúng điều mà dịch vụ xuất báo cáo cần: nội dung và phần mở rộng. Nó không phụ thuộc vào `AbstractReportExportService`, `ReportStorage` hoặc framework.

Sau đó chuyển logic từ các lớp con thành implementation độc lập:

~~~java
final class CsvReportFormatter implements ReportFormatter {
    @Override
    public String fileExtension() {
        return ".csv";
    }

    @Override
    public String format(Report report) {
        StringBuilder result = new StringBuilder("label,value\n");

        for (ReportRow row : report.rows()) {
            result.append(csvCell(row.label()))
                    .append(',')
                    .append(csvCell(row.value()))
                    .append('\n');
        }

        return result.toString();
    }

    private String csvCell(String value) {
        return "\"" + value.replace("\"", "\"\"") + "\"";
    }
}
~~~

~~~java
final class MarkdownReportFormatter implements ReportFormatter {
    @Override
    public String fileExtension() {
        return ".md";
    }

    @Override
    public String format(Report report) {
        StringBuilder result =
                new StringBuilder("# " + report.title() + "\n\n");

        for (ReportRow row : report.rows()) {
            result.append("- **")
                    .append(row.label())
                    .append(":** ")
                    .append(row.value())
                    .append('\n');
        }

        return result.toString();
    }
}
~~~

Các formatter không còn là lớp con của dịch vụ xuất báo cáo. Chúng chỉ đảm nhiệm việc chuyển dữ liệu báo cáo thành nội dung theo một định dạng.

Hãy giữ hợp đồng nhỏ và hướng theo nhu cầu của bên sử dụng. Không đưa vào `ReportFormatter` các phương thức quản lý storage, cấu hình ứng dụng hoặc trạng thái của báo cáo nếu formatter không cần chúng.

## 5. Bước thứ ba: chuyển lớp điều phối sang kết hợp

Tạo một dịch vụ xuất báo cáo nhận formatter và storage qua constructor:

~~~java
final class ReportExportService {
    private final ReportFormatter formatter;
    private final ReportStorage storage;

    ReportExportService(
            ReportFormatter formatter,
            ReportStorage storage) {
        this.formatter = formatter;
        this.storage = storage;
    }

    void export(Report report) {
        String content = formatter.format(report);

        storage.save(
                report.id(),
                formatter.fileExtension(),
                content);
    }
}
~~~

Dịch vụ này điều phối quy trình: nhận báo cáo, yêu cầu formatter tạo nội dung, rồi lưu kết quả. Nó không cần biết cách CSV escape dấu ngoặc kép hoặc Markdown tạo tiêu đề.

Đồ thị cộng tác mới:

~~~mermaid
flowchart LR
    CALLER[Report Controller / Use Case] --> SERVICE[ReportExportService]
    SERVICE --> FORMATTER[ReportFormatter]
    SERVICE --> STORAGE[ReportStorage]
    FORMATTER -. implemented by .-> CSV[CsvReportFormatter]
    FORMATTER -. implemented by .-> MD[MarkdownReportFormatter]
~~~

Quan hệ kế thừa giữa dịch vụ và các lớp định dạng được thay bằng quan hệ sử dụng qua `ReportFormatter`. Dịch vụ có thể nhận formatter khác mà không cần tạo một lớp con mới.

Điều này cũng tạo ranh giới kiểm thử rõ: formatter được kiểm thử như một thành phần riêng; dịch vụ xuất báo cáo được kiểm thử bằng một formatter giả và storage giả; adapter storage được kiểm thử ở mức tích hợp phù hợp.

## 6. Bước thứ tư: kiểm thử lại hành vi qua hợp đồng mới

Sau khi có composition, hãy chạy lại các characterization test đã viết trước refactor và giữ nguyên kỳ vọng nghiệp vụ.

Ví dụ:

~~~java
@Test
void composedCsvExporterKeepsExistingOutput() {
    InMemoryReportStorage storage =
            new InMemoryReportStorage();

    ReportExportService exporter =
            new ReportExportService(
                    new CsvReportFormatter(),
                    storage);

    Report report = sampleReport();

    exporter.export(report);

    assertEquals(report.id(), storage.lastSaved().reportId());
    assertEquals(".csv", storage.lastSaved().extension());
    assertEquals(
            "label,value\n\"name\",\"Keyboard\"\n\"price\",\"49.00\"\n",
            storage.lastSaved().content());
}
~~~

Kỳ vọng đầu ra giữ nguyên so với test của lớp kế thừa. Nếu test mới thất bại, cần xác định khác biệt là lỗi refactor hay một thay đổi nghiệp vụ đã được chủ đích chấp thuận.

Ngoài test tích hợp giữa service và formatter, có thể tạo contract test cho các formatter:

- Kết quả không bị null.
- Phần mở rộng có định dạng hợp lệ và ổn định.
- Dữ liệu đầu vào được biểu diễn theo quy tắc đã công bố.
- Báo cáo rỗng được xử lý nhất quán.
- Ký tự đặc biệt không làm hỏng cấu trúc định dạng.

Không cần một bộ test giống hệt nhau cho mọi implementation nếu các định dạng có quy tắc khác nhau. Contract test nên xác minh những cam kết thực sự chung, còn test riêng bảo vệ các quy tắc đặc thù của CSV hoặc Markdown.

## 7. Bước thứ năm: lắp ghép implementation tại Composition Root

Sau khi dịch vụ nhận `ReportFormatter`, điểm khởi tạo quyết định formatter cụ thể:

~~~java
enum ReportFormat {
    CSV,
    MARKDOWN
}

class ReportConfiguration {
    ReportExportService reportExportService(
            ReportFormat format,
            ReportStorage storage) {

        ReportFormatter formatter = switch (format) {
            case CSV -> new CsvReportFormatter();
            case MARKDOWN -> new MarkdownReportFormatter();
        };

        return new ReportExportService(formatter, storage);
    }
}
~~~

Nếu mỗi endpoint hoặc use case có một định dạng cố định, có thể tạo riêng dịch vụ cho từng định dạng. Nếu định dạng được chọn theo từng request, hãy xác định một factory hoặc registry hẹp có hợp đồng rõ ràng.

Điều quan trọng là lớp nghiệp vụ không tự tạo `new CsvReportFormatter()` hoặc truy cập DI container để tìm formatter. Việc chọn implementation là quyết định composition; quy trình xuất báo cáo chỉ sử dụng abstraction.

## 8. Bước thứ sáu: chuyển đổi caller theo từng phần

Trong hệ thống đang chạy, không nhất thiết phải thay tất cả caller trong cùng một thay đổi. Có thể chuyển dần:

1. Giữ các lớp kế thừa cũ trong giai đoạn chuyển tiếp.
2. Đưa logic định dạng vào `CsvReportFormatter` và `MarkdownReportFormatter`.
3. Cho các lớp cũ ủy quyền cho formatter mới để tránh duy trì hai bản logic.
4. Tạo `ReportExportService` theo composition.
5. Chuyển từng controller, job hoặc use case sang dịch vụ mới.
6. Theo dõi các caller còn dùng lớp cũ.
7. Khi không còn caller, loại bỏ lớp cha và các lớp con cũ.

Ví dụ, trong giai đoạn chuyển tiếp, lớp cũ có thể tiếp tục đáp ứng API hiện tại nhưng ủy quyền phần định dạng:

~~~java
final class CsvReportExportService
        extends AbstractReportExportService {

    private final ReportFormatter formatter =
            new CsvReportFormatter();

    CsvReportExportService(ReportStorage storage) {
        super(storage);
    }

    @Override
    protected String format(Report report) {
        return formatter.format(report);
    }

    @Override
    protected String fileExtension() {
        return formatter.fileExtension();
    }
}
~~~

Cách chuyển tiếp này giúp caller cũ tiếp tục hoạt động trong khi caller mới dùng composition. Khi mọi nơi đã chuyển sang `ReportExportService`, có thể xóa lớp kế thừa cũ trong một thay đổi riêng.

Nếu các lớp cũ là API công khai của thư viện được bên ngoài sử dụng, cần xem xét chính sách tương thích nguồn và nhị phân. Có thể giữ facade hoặc đánh dấu deprecated trong một phiên bản, cung cấp hướng dẫn di chuyển rồi mới loại bỏ theo lộ trình đã công bố.

## 9. Kiểm thử ở những ranh giới khác nhau

Một refactor an toàn cần kiểm tra đúng các lớp hành vi:

| Loại kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Characterization test | Ghi nhận hành vi trước refactor | Nội dung CSV, Markdown và phần mở rộng |
| Unit test cho formatter | Kiểm tra quy tắc định dạng độc lập | Escape dấu phẩy và dấu ngoặc kép |
| Unit test cho service | Kiểm tra điều phối qua abstraction | Formatter được gọi và kết quả được lưu |
| Contract test | Bảo vệ cam kết chung của các implementation | Đầu ra hợp lệ và phần mở rộng |
| Integration test | Kiểm tra adapter lưu trữ thật | Ghi file hoặc lưu object vào storage |
| Regression test | Xác nhận caller cũ vẫn hoạt động trong thời gian chuyển tiếp | API cũ ủy quyền sang formatter mới |

Không cần kiểm thử mọi chi tiết nội bộ. Nếu một test chỉ thất bại vì phương thức protected được đổi tên trong khi kết quả công khai không đổi, test đó có thể đang gắn chặt vào implementation.

Cũng cần giữ các test cho lỗi và tác động phụ. Ví dụ, nếu storage thất bại, hành vi lỗi của dịch vụ mới phải phù hợp với hợp đồng cũ. Nếu trước đây hệ thống ghi một event sau khi lưu, refactor cần xác minh event vẫn được phát đúng thời điểm.

## 10. Xử lý các tình huống refactor phức tạp

### Lớp con ghi đè nhiều hook

Nếu lớp con ghi đè nhiều phương thức protected, đừng chuyển toàn bộ sang một interface lớn ngay lập tức. Nhóm các hành vi có cùng mục đích thành một hoặc vài collaborator nhỏ. Mỗi abstraction nên đại diện cho một quyết định có thể thay đổi độc lập.

### Lớp con truy cập trạng thái protected

Nếu lớp con đọc hoặc sửa trường protected của lớp cha, hãy xác định ai sở hữu dữ liệu đó. Có thể chuyển trạng thái về thành phần có trách nhiệm quản lý, cung cấp thao tác công khai phù hợp hoặc truyền dữ liệu cần thiết qua tham số của hợp đồng.

Tránh tạo getter/setter cho mọi trường chỉ để làm cho refactor dễ hơn. Hãy giữ encapsulation và công khai hành vi mà collaborator thực sự cần.

### Lớp con gọi `super`

Một lời gọi `super` thường thể hiện lớp con đang phụ thuộc vào một phần thuật toán của lớp cha. Hãy xác định phần chung có thể trở thành collaborator hoặc hàm thuần. Nếu thứ tự gọi `super` có ý nghĩa, characterization test cần ghi lại tác động quan sát được trước khi thay đổi.

### Thứ tự khởi tạo và constructor của lớp cha

Constructor của lớp cha có thể gọi phương thức bị ghi đè trước khi lớp con khởi tạo xong trạng thái. Đây là rủi ro phổ biến của kế thừa. Khi chuyển sang composition, tạo collaborator hoàn chỉnh trước rồi truyền vào constructor của thành phần điều phối; tránh gọi hành vi có thể bị ghi đè trong constructor.

### Hành vi cần thay đổi theo từng request

Nếu implementation thay đổi theo dữ liệu của request, không nên giữ một trạng thái mutable toàn cục để thay formatter hoặc policy giữa các request. Dùng factory hoặc resolver an toàn với đồng thời, hoặc truyền strategy cho lần thực thi cụ thể.

## 11. Những sai lầm thường gặp

- **Xóa kế thừa trước khi có test:** không có mốc đáng tin cậy để biết hành vi nào đã bị thay đổi.
- **Chuyển nguyên lớp cha thành một interface lớn:** phụ thuộc chỉ đổi hình thức, hợp đồng vẫn chứa nhiều trách nhiệm.
- **Tạo collaborator chỉ để chuyển tiếp từng lời gọi:** thêm lớp nhưng không tạo ranh giới hoặc khả năng thay thế có ý nghĩa.
- **Để lớp điều phối tự chọn implementation:** quyết định triển khai rải trong logic nghiệp vụ.
- **Thay đổi output trong cùng refactor:** khó phân biệt lỗi cấu trúc với thay đổi nghiệp vụ.
- **Giữ hai bản logic định dạng:** lớp cũ và formatter mới có thể lệch nhau theo thời gian.
- **Chuyển tất cả caller cùng lúc:** phạm vi thay đổi lớn khiến việc tìm nguyên nhân lỗi và rollback khó hơn.
- **Xóa lớp cũ khi vẫn còn caller:** có thể phá vỡ API hoặc luồng chạy chưa được chuyển đổi.
- **Giả định composition luôn tốt hơn kế thừa:** có thể làm mô hình miền phức tạp hơn nếu quan hệ subtype thực sự đúng.

## 12. Quy trình refactor có kiểm soát

Khi muốn thay một quan hệ kế thừa bằng composition, hãy đi theo trình tự:

1. **Đọc lớp cha và tất cả lớp con liên quan:** xác định constructor, trường protected, hook, lời gọi `super` và các giả định về thứ tự.
2. **Xác định lý do thay đổi:** kế thừa đang mô tả subtype hay chỉ tái sử dụng thuật toán/biến thể hành vi?
3. **Liệt kê hành vi quan sát được:** kết quả, lỗi, side effect và cam kết mà caller đang dựa vào.
4. **Viết characterization test:** bảo vệ các trường hợp quan trọng trước khi sửa cấu trúc.
5. **Tách phần biến thiên:** thiết kế một abstraction nhỏ như Strategy, Policy hoặc Formatter theo nhu cầu của thành phần điều phối.
6. **Chuyển logic sang implementation độc lập:** không phụ thuộc lớp cha hoặc trạng thái protected.
7. **Tiêm collaborator qua constructor:** thành phần điều phối ủy quyền qua hợp đồng.
8. **Lắp ghép tại Composition Root:** chọn implementation phù hợp theo cấu hình hoặc use case.
9. **Chuyển caller từng phần:** dùng facade hoặc lớp chuyển tiếp nếu cần giữ API cũ.
10. **Chạy lại kiểm thử ranh giới:** so sánh kết quả trước/sau, kiểm tra lỗi và side effect.
11. **Xóa cấu trúc cũ khi đã an toàn:** chỉ loại bỏ lớp cha và lớp con sau khi không còn caller phụ thuộc.
12. **Rà soát lại abstraction:** bảo đảm mỗi collaborator có trách nhiệm rõ và không tạo thêm tầng chuyển tiếp vô ích.

## 13. Checklist

- [ ] Đã xác định kế thừa mô tả subtype hay chỉ dùng để tái sử dụng hành vi.
- [ ] Đã kiểm tra trường protected, hook, lời gọi `super` và thứ tự khởi tạo.
- [ ] Đã ghi nhận hành vi hiện tại bằng test trước khi refactor.
- [ ] Test bảo vệ kết quả, lỗi và side effect mà caller quan sát được.
- [ ] Phần biến thiên được tách thành abstraction nhỏ theo nhu cầu thực tế.
- [ ] Implementation mới không phụ thuộc trạng thái hoặc chi tiết lớp cha.
- [ ] Thành phần điều phối nhận collaborator qua constructor hoặc hợp đồng rõ.
- [ ] Composition Root chịu trách nhiệm chọn implementation.
- [ ] Caller cũ được chuyển đổi theo lộ trình có thể kiểm soát.
- [ ] Kết quả trước và sau refactor tương đương theo hợp đồng.
- [ ] Lớp kế thừa cũ chỉ bị xóa khi không còn caller cần nó.
- [ ] Không tạo interface, factory hoặc lớp trung gian không mang lại ranh giới hữu ích.

Thay kế thừa bằng kết hợp từng bước có kiểm thử giúp giảm phụ thuộc vào trạng thái và điểm mở rộng của lớp cha, đồng thời giữ hành vi mà các thành phần khác đang sử dụng. Characterization test cung cấp mốc an toàn; abstraction nhỏ thể hiện phần biến thiên; constructor injection và Composition Root kết nối implementation mới. Khi chuyển caller theo từng phần và chỉ xóa cấu trúc cũ sau khi đã xác minh, nhóm phát triển có thể cải thiện khả năng thay đổi mà vẫn kiểm soát được rủi ro hồi quy.

