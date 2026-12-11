# Dựng ví dụ Bridge tối thiểu với interface Implementor và hai concrete implementation

Để triển khai Bridge trong Java, hãy tạo một interface **Implementor** mô tả các thao tác nền tảng, viết ít nhất hai **ConcreteImplementor** thực hiện cùng hợp đồng, rồi để **Abstraction** giữ một tham chiếu đến interface đó qua composition. Abstraction nhận implementation qua constructor và ủy quyền công việc khi client gọi hành vi cấp cao.

Ví dụ dưới đây dùng báo cáo và kênh xuất nội dung. `Report` mô tả hành vi xuất báo cáo; `OutputChannel` là Implementor; `ConsoleChannel` và `MemoryChannel` là hai ConcreteImplementor. Các loại báo cáo như `DailyReport` và `IncidentReport` là các biến thể ở phía abstraction. Mỗi loại báo cáo có thể dùng với cả hai kênh.

## 1. Xác định các thành phần Bridge

| Vai trò | Lớp hoặc interface Java | Trách nhiệm |
|---|---|---|
| Client | `BridgeDemo` | Khởi tạo các đối tượng và chọn cách ghép |
| Abstraction | `Report` | Giữ `OutputChannel`, cung cấp thao tác `publish()` |
| RefinedAbstraction | `DailyReport`, `IncidentReport` | Định dạng nội dung theo từng loại báo cáo |
| Implementor | `OutputChannel` | Khai báo thao tác xuất văn bản |
| ConcreteImplementor | `ConsoleChannel`, `MemoryChannel` | Xuất văn bản ra console hoặc bộ nhớ |

Hai chiều thay đổi độc lập là **loại báo cáo** và **nơi xuất báo cáo**. Nếu mỗi cặp được mã hóa bằng một lớp con, ta có thể phải tạo `ConsoleDailyReport`, `MemoryDailyReport`, `ConsoleIncidentReport`, `MemoryIncidentReport` và tiếp tục nhân số lớp khi có loại báo cáo hoặc kênh xuất mới. Bridge giữ hai nhóm riêng và kết nối chúng bằng một tham chiếu interface.

## 2. Viết hợp đồng Implementor

Hợp đồng chỉ khai báo thao tác mà Abstraction cần: ghi một đoạn văn bản. Nó không nhắc đến `Report`, `DailyReport` hoặc cách định dạng nội dung.

```java
interface OutputChannel {
    void write(String content);
}
```

Một interface nhỏ giúp các implementation có thể thay thế cho nhau. `Report` chỉ cần biết rằng nội dung có thể được ghi qua `write()`; nó không cần biết dữ liệu sẽ xuất hiện trên màn hình hay được giữ trong bộ nhớ.

## 3. Tạo hai ConcreteImplementor

`ConsoleChannel` ghi nội dung ra console. `MemoryChannel` lưu nội dung vào `StringBuilder`, hữu ích khi muốn giữ kết quả để xử lý tiếp hoặc kiểm thử.

```java
final class ConsoleChannel implements OutputChannel {
    @Override
    public void write(String content) {
        System.out.println(content);
    }
}

final class MemoryChannel implements OutputChannel {
    private final StringBuilder buffer = new StringBuilder();

    @Override
    public void write(String content) {
        buffer.append(content).append(System.lineSeparator());
    }

    public String content() {
        return buffer.toString();
    }
}
```

Hai class cùng triển khai `OutputChannel`, nhưng cách thực hiện khác nhau. Nếu sau này cần xuất ra file, HTTP response hoặc một dịch vụ lưu trữ, có thể thêm ConcreteImplementor mới mà không phải sửa các lớp báo cáo, miễn là implementation mới tuân thủ hợp đồng `write()`.

## 4. Tạo Abstraction và các RefinedAbstraction

`Report` giữ tham chiếu `OutputChannel` trong trường `final`. Constructor nhận dependency qua tham số và kiểm tra null. Phương thức `publish()` điều phối quy trình: định dạng nội dung bằng hành vi của lớp con, sau đó ủy quyền việc xuất cho Implementor.

```java
import java.util.Objects;

abstract class Report {
    private final OutputChannel output;

    protected Report(OutputChannel output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    protected abstract String format(String title, String body);

    public final void publish(String title, String body) {
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
        output.write(format(title, body));
    }
}

final class DailyReport extends Report {
    DailyReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[BÁO CÁO NGÀY] " + title
                + System.lineSeparator() + body;
    }
}

final class IncidentReport extends Report {
    IncidentReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[SỰ CỐ] " + title
                + System.lineSeparator() + "Mức độ: cần xử lý"
                + System.lineSeparator() + body;
    }
}
```

`DailyReport` và `IncidentReport` chỉ quyết định cách biểu diễn nội dung theo ý nghĩa nghiệp vụ. Chúng không biết kênh xuất là console hay bộ nhớ. Ngược lại, `ConsoleChannel` và `MemoryChannel` không biết báo cáo thuộc loại nào; chúng chỉ nhận văn bản đã được định dạng.

## 5. Ghép các đối tượng bằng constructor

Client tạo các ConcreteImplementor rồi truyền chúng vào constructor của các RefinedAbstraction. Đoạn `main()` sau minh họa hai cách ghép khác nhau:

```java
public class BridgeDemo {
    public static void main(String[] args) {
        OutputChannel console = new ConsoleChannel();
        MemoryChannel memory = new MemoryChannel();

        Report incidentOnConsole = new IncidentReport(console);
        Report dailyInMemory = new DailyReport(memory);

        incidentOnConsole.publish(
                "API không phản hồi",
                "Đội vận hành đang kiểm tra dịch vụ.");

        dailyInMemory.publish(
                "Tình hình hệ thống",
                "Các dịch vụ hoạt động bình thường.");

        System.out.println("--- Nội dung lưu trong bộ nhớ ---");
        System.out.print(memory.content());
    }
}
```

Ví dụ kết quả:

```text
[SỰ CỐ] API không phản hồi
Mức độ: cần xử lý
Đội vận hành đang kiểm tra dịch vụ.
--- Nội dung lưu trong bộ nhớ ---
[BÁO CÁO NGÀY] Tình hình hệ thống
Các dịch vụ hoạt động bình thường.
```

`incidentOnConsole` ghép `IncidentReport` với `ConsoleChannel`; `dailyInMemory` ghép `DailyReport` với `MemoryChannel`. Nếu muốn lưu báo cáo sự cố trong bộ nhớ, chỉ cần tạo `new IncidentReport(memory)`. Không cần thêm lớp `MemoryIncidentReport`.

## 6. Mã Java hoàn chỉnh trong một file

Để chạy ví dụ độc lập, đặt tất cả thành phần trên trong một file tên `BridgeDemo.java`. Dưới đây là phiên bản hoàn chỉnh đã ghép các khai báo và constructor:

```java
import java.util.Objects;

interface OutputChannel {
    void write(String content);
}

final class ConsoleChannel implements OutputChannel {
    @Override
    public void write(String content) {
        System.out.println(content);
    }
}

final class MemoryChannel implements OutputChannel {
    private final StringBuilder buffer = new StringBuilder();

    @Override
    public void write(String content) {
        buffer.append(content).append(System.lineSeparator());
    }

    public String content() {
        return buffer.toString();
    }
}

abstract class Report {
    private final OutputChannel output;

    protected Report(OutputChannel output) {
        this.output = Objects.requireNonNull(output, "output");
    }

    protected abstract String format(String title, String body);

    public final void publish(String title, String body) {
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
        output.write(format(title, body));
    }
}

final class DailyReport extends Report {
    DailyReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[BÁO CÁO NGÀY] " + title
                + System.lineSeparator() + body;
    }
}

final class IncidentReport extends Report {
    IncidentReport(OutputChannel output) {
        super(output);
    }

    @Override
    protected String format(String title, String body) {
        return "[SỰ CỐ] " + title
                + System.lineSeparator() + "Mức độ: cần xử lý"
                + System.lineSeparator() + body;
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        OutputChannel console = new ConsoleChannel();
        MemoryChannel memory = new MemoryChannel();

        Report incidentOnConsole = new IncidentReport(console);
        Report dailyInMemory = new DailyReport(memory);

        incidentOnConsole.publish(
                "API không phản hồi",
                "Đội vận hành đang kiểm tra dịch vụ.");

        dailyInMemory.publish(
                "Tình hình hệ thống",
                "Các dịch vụ hoạt động bình thường.");

        System.out.println("--- Nội dung lưu trong bộ nhớ ---");
        System.out.print(memory.content());
    }
}
```

Với JDK đã cài đặt, lưu file rồi biên dịch và chạy:

```bash
javac -encoding UTF-8 BridgeDemo.java
java BridgeDemo
```

Ví dụ dùng các tính năng Java cơ bản và có thể biên dịch từ Java 8 trở lên. Tất cả class phụ đều không khai báo `public`, nên có thể nằm cùng file với `BridgeDemo`.

## 7. Đọc luồng gọi và hiểu composition

Khi client gọi `incidentOnConsole.publish(...)`, luồng thực thi là:

```text
Client
  -> IncidentReport.publish(...)
       -> IncidentReport.format(...)
       -> OutputChannel.write(...)
            -> ConsoleChannel.write(...)
```

`Report` điều phối hành vi cấp cao. `IncidentReport` cung cấp cách định dạng riêng. Tham chiếu `output` có kiểu `OutputChannel`, nên lời gọi `write()` được phân giải đa hình đến ConcreteImplementor thực tế được truyền vào constructor.

Composition ở đây có hai ý nghĩa thực tế:

- Abstraction giữ một đối tượng thực hiện hợp đồng Implementor, vì thế nó có thể ủy quyền công việc.
- Client hoặc composition root quyết định ghép đối tượng nào với nhau, vì thế lựa chọn backend không bị giấu trong lớp nghiệp vụ.

Trường `output` là `final`, nên renderer hoặc kênh xuất được cố định cho từng đối tượng `Report` sau khi tạo. Nếu cần một đối tượng báo cáo chuyển kênh khi chạy, hãy thiết kế API thay thế rõ ràng hoặc tạo đối tượng báo cáo mới với kênh khác. Không nên thêm setter chỉ vì có thể; việc thay đổi implementation cần có lý do và quy tắc vòng đời cụ thể.

## 8. Mở rộng mỗi chiều độc lập

**Thêm ConcreteImplementor:** tạo một class mới triển khai `OutputChannel`, chẳng hạn `FileOutputChannel` hoặc `HttpChannel`. Các lớp `DailyReport` và `IncidentReport` tiếp tục sử dụng được nếu implementation mới đáp ứng hợp đồng. Phần lựa chọn class mới nằm ở nơi khởi tạo.

**Thêm RefinedAbstraction:** tạo một lớp báo cáo mới kế thừa `Report`, ví dụ `ComplianceReport`, và cài đặt `format()`. Lớp mới có thể dùng `ConsoleChannel`, `MemoryChannel` hoặc một implementation khác mà không cần tạo lớp kết hợp riêng.

**Thêm thao tác vào Implementor:** nếu mọi báo cáo thực sự cần một khả năng mới, có thể mở rộng `OutputChannel`, nhưng phải cập nhật tất cả ConcreteImplementor và kiểm tra tác động đến caller. Nếu thao tác chỉ dành cho một nhóm backend, cân nhắc capability interface riêng thay vì buộc mọi implementation giả lập chức năng không hỗ trợ.

## 9. Kiểm thử khả năng thay thế

Có thể kiểm tra Abstraction bằng một implementation giả chỉ ghi nhận nội dung được gửi:

```java
final class RecordingChannel implements OutputChannel {
    private String lastContent;

    @Override
    public void write(String content) {
        lastContent = content;
    }

    String lastContent() {
        return lastContent;
    }
}

// Trong một test:
RecordingChannel fake = new RecordingChannel();
Report report = new IncidentReport(fake);
report.publish("Database down", "Primary database is unavailable.");

if (!fake.lastContent().contains("[SỰ CỐ] Database down")) {
    throw new AssertionError("Report did not delegate formatted content");
}
```

Kiểm thử này không cần truy cập console hay hệ thống file. Nó xác nhận rằng `IncidentReport` định dạng nội dung rồi ủy quyền qua hợp đồng. Các kiểm thử riêng cho `ConsoleChannel` và `MemoryChannel` xác nhận cách ghi của từng ConcreteImplementor. Trong hệ thống lớn hơn, có thể tạo contract test dùng chung để kiểm tra mọi implementation đều tuân thủ cùng hành vi `write()`.

## 10. Lỗi thường gặp khi dựng Bridge trong Java

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Abstraction tự tạo `new ConsoleChannel()` | Abstraction bị khóa vào một backend | Nhận `OutputChannel` qua constructor |
| Trường có kiểu `ConsoleChannel` thay vì `OutputChannel` | Không thể thay bằng implementation khác | Khai báo trường theo interface Implementor |
| ConcreteImplementor nhận `Report` | Implementation phụ thuộc ngược vào abstraction | Chỉ truyền dữ liệu cần thiết qua hợp đồng |
| Abstraction chứa `if/else` cho từng backend | Mỗi backend mới buộc sửa abstraction | Dùng đa hình qua interface Implementor |
| Tạo lớp con cho mọi cặp báo cáo và kênh | Số lớp tăng theo tích hai chiều | Giữ hai nhóm biến thể riêng và ghép bằng composition |
| Interface quá rộng với thao tác backend không phải nơi nào cũng hỗ trợ | Implementation phải tạo hành vi giả hoặc ném lỗi không rõ nghĩa | Thu gọn hợp đồng hoặc tách capability interface |

## 11. Checklist triển khai

- [ ] Có một interface Implementor diễn đạt thao tác nền tảng mà Abstraction cần.
- [ ] Có ít nhất hai ConcreteImplementor triển khai cùng hợp đồng.
- [ ] Abstraction giữ trường có kiểu interface, không giữ kiểu concrete.
- [ ] Constructor nhận và kiểm tra dependency bắt buộc.
- [ ] Abstraction ủy quyền qua interface thay vì kiểm tra loại backend.
- [ ] RefinedAbstraction chỉ bổ sung hành vi cấp cao và không biết chi tiết ConcreteImplementor.
- [ ] Client hoặc composition root chịu trách nhiệm tạo và ghép các đối tượng.
- [ ] Có kiểm thử với implementation giả hoặc contract test cho các ConcreteImplementor.

Bridge trong Java được hình thành từ interface Implementor, các ConcreteImplementor, Abstraction và composition. Constructor injection làm rõ đối tượng triển khai được chọn ở đâu; đa hình giúp Abstraction gọi đúng implementation khi chạy. Khi hai chiều biến thể được giữ độc lập, ta có thể thêm loại báo cáo hoặc kênh xuất mà không phải tạo một lớp mới cho từng tổ hợp.
