# Bridge và Facade: phân biệt API đơn giản hóa với cấu trúc hai chiều biến thể

Bridge và Facade đều có thể dùng composition, giữ tham chiếu đến các đối tượng khác và ủy quyền lời gọi. Tuy nhiên, hai mẫu giải quyết những vấn đề khác nhau. **Bridge** tách một abstraction khỏi cách thực thi để hai chiều biến thể có thể phát triển độc lập. **Facade** cung cấp một điểm truy cập đơn giản cho một subsystem có nhiều thành phần hoặc quy trình phức tạp.

Vì vậy, việc một class giữ một đối tượng rồi gọi phương thức của đối tượng đó chưa đủ để kết luận thiết kế là Bridge. Hãy xác định ý định: hệ thống cần tách hai chiều thay đổi, cần đơn giản hóa cách client sử dụng subsystem, hay cần cả hai? Một Facade có thể đứng trước subsystem được tổ chức bằng Bridge, nhưng Facade tự nó không tạo ra hai hệ phân cấp biến thể.

## 1. Hai vấn đề thiết kế khác nhau

Bridge xuất hiện khi có hai chiều thay đổi độc lập. Ví dụ, hệ thống báo cáo có nhiều loại báo cáo và nhiều nơi lưu kết quả:

- Phía abstraction: báo cáo doanh thu, báo cáo kiểm toán và những loại báo cáo khác.
- Phía implementation: lưu cục bộ, lưu trên cloud hoặc một backend mới.

Nếu mỗi cặp được biểu diễn bằng một lớp riêng, số lớp có thể tăng theo tích của hai chiều. Bridge giữ một hợp đồng `ReportStore` và để `Report<T>` sử dụng hợp đồng đó bằng composition. Các loại báo cáo cụ thể kế thừa `Report<T>`, còn các backend triển khai `ReportStore`.

Facade xuất hiện khi client phải phối hợp nhiều thành phần hoặc biết quá nhiều bước để hoàn thành một tác vụ. Ví dụ, để phát hành báo cáo tháng, client có thể phải tải dữ liệu, tạo báo cáo, chọn nơi lưu, ghi nhật ký và gửi thông báo. `ReportingFacade` gom quy trình đó thành một thao tác cấp cao như `publishMonthlySales()`.

| Câu hỏi | Bridge | Facade |
|---|---|---|
| Vấn đề chính | Hai chiều biến thể bị ghép chặt | Client phải hiểu hoặc gọi quá nhiều thành phần trong subsystem |
| Mục tiêu | Cho abstraction và implementation thay đổi độc lập | Cung cấp API cấp cao, dễ dùng cho một nhóm chức năng |
| Quan hệ cốt lõi | Abstraction giữ Implementor | Facade điều phối hoặc ủy quyền cho các thành phần subsystem |
| Điều được tách hoặc che giấu | Hai hệ phân cấp biến thể | Chi tiết phối hợp và cấu trúc nội bộ của subsystem |
| Khi thêm biến thể | Thêm abstraction hoặc implementor mà không nhân bản mọi tổ hợp | Có thể không cần thay đổi Facade nếu API cấp cao vẫn phù hợp |
| Có bắt buộc hai chiều biến thể không? | Có, đó là ý định trung tâm | Không |

## 2. Nhận diện Bridge qua hai chiều thay đổi

Trong ví dụ báo cáo, hợp đồng implementation có thể rất nhỏ:

```java
interface ReportStore {
    void save(String fileName, String content);
}
```

Abstraction giữ hợp đồng này:

```java
import java.util.Objects;

abstract class Report<T> {
    private final ReportStore store;

    protected Report(ReportStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    protected abstract String fileName(T data);

    protected abstract String render(T data);

    public final void publish(T data) {
        Objects.requireNonNull(data, "data");
        store.save(fileName(data), render(data));
    }
}
```

Các loại báo cáo là RefinedAbstraction. Ví dụ, `SalesReport` định dạng dữ liệu doanh thu, còn `AuditReport` định dạng một sự kiện kiểm toán. Các backend như `LocalReportStore` và `CloudReportStore` là ConcreteImplementor. Một `SalesReport` có thể dùng với backend cục bộ hoặc cloud mà không cần class `LocalSalesReport` hay `CloudSalesReport`.

```mermaid
classDiagram
    class Report~T~ {
        -ReportStore store
        +publish(data)
        #fileName(data) String
        #render(data) String
    }
    class SalesReport
    class AuditReport
    class ReportStore {
        <<interface>>
        +save(fileName, content)
    }
    class LocalReportStore
    class CloudReportStore

    Report <|-- SalesReport
    Report <|-- AuditReport
    Report --> ReportStore : composition
    ReportStore <|.. LocalReportStore
    ReportStore <|.. CloudReportStore
```

Điểm quyết định ở đây không phải `Report` có một trường interface. Điểm quyết định là thiết kế có hai chiều biến thể riêng: loại báo cáo và nơi lưu. Mỗi chiều có thể mở rộng mà không cần tạo class cho mọi tổ hợp.

## 3. Nhận diện Facade qua API cấp cao

Giả sử để phát hành báo cáo tháng, client cần phối hợp các thành phần:

1. Lấy số liệu tháng từ nguồn dữ liệu.
2. Yêu cầu abstraction tạo và lưu báo cáo.
3. Gửi thông báo cho người nhận sau khi lưu thành công.

Nếu mỗi client phải tự thực hiện các bước này, trình tự có thể bị lặp và client phải biết quá nhiều về subsystem. Facade cung cấp một thao tác cấp cao, chẳng hạn `publishMonthlySales(month, recipient)`, rồi điều phối các thành phần bên trong.

```mermaid
flowchart TD
    Client --> Facade[ReportingFacade]
    Facade --> Source[SalesDataSource]
    Facade --> Bridge[Report abstraction]
    Bridge --> Store[ReportStore Implementor]
    Facade --> Notify[NotificationService]
    Store -. triển khai bởi .-> Local[LocalReportStore]
    Store -. triển khai bởi .-> Cloud[CloudReportStore]
```

`ReportingFacade` không cần tự thực hiện lưu trữ và cũng không cần biết chi tiết của `LocalReportStore` hoặc `CloudReportStore`. Nó sử dụng abstraction `Report<SalesSummary>`, vốn đã được cấu hình với một `ReportStore` phù hợp. Facade đơn giản hóa quy trình cho client; Bridge bên trong tiếp tục tách loại báo cáo khỏi backend lưu trữ.

## 4. Ví dụ Java kết hợp Bridge và Facade

Ví dụ sau dùng một abstraction báo cáo tổng quát, hai kiểu báo cáo và hai backend. `ReportingFacade` điều phối nguồn dữ liệu, báo cáo doanh thu và dịch vụ thông báo. Các lớp in thông điệp ra console để minh họa luồng gọi; trong ứng dụng thực tế, chúng có thể gọi cơ sở dữ liệu, object storage hoặc dịch vụ thông báo.

```java
import java.util.Objects;

interface ReportStore {
    void save(String fileName, String content);
}

final class LocalReportStore implements ReportStore {
    @Override
    public void save(String fileName, String content) {
        System.out.println("Lưu cục bộ: " + fileName);
        System.out.println(content);
    }
}

final class CloudReportStore implements ReportStore {
    @Override
    public void save(String fileName, String content) {
        System.out.println("Lưu cloud: " + fileName);
        System.out.println(content);
    }
}

abstract class Report<T> {
    private final ReportStore store;

    protected Report(ReportStore store) {
        this.store = Objects.requireNonNull(store, "store");
    }

    protected abstract String fileName(T data);

    protected abstract String render(T data);

    public final void publish(T data) {
        Objects.requireNonNull(data, "data");
        store.save(fileName(data), render(data));
    }
}

final class SalesSummary {
    private final String month;
    private final long revenue;
    private final int orderCount;

    SalesSummary(String month, long revenue, int orderCount) {
        this.month = Objects.requireNonNull(month, "month");
        this.revenue = revenue;
        this.orderCount = orderCount;
    }

    String month() {
        return month;
    }

    long revenue() {
        return revenue;
    }

    int orderCount() {
        return orderCount;
    }
}

final class AuditEntry {
    private final String event;
    private final String actor;

    AuditEntry(String event, String actor) {
        this.event = Objects.requireNonNull(event, "event");
        this.actor = Objects.requireNonNull(actor, "actor");
    }

    String event() {
        return event;
    }

    String actor() {
        return actor;
    }
}

final class SalesReport extends Report<SalesSummary> {
    SalesReport(ReportStore store) {
        super(store);
    }

    @Override
    protected String fileName(SalesSummary data) {
        return "sales-" + data.month() + ".txt";
    }

    @Override
    protected String render(SalesSummary data) {
        return "Tháng: " + data.month()
                + ", doanh thu: " + data.revenue()
                + ", số đơn: " + data.orderCount();
    }
}

final class AuditReport extends Report<AuditEntry> {
    AuditReport(ReportStore store) {
        super(store);
    }

    @Override
    protected String fileName(AuditEntry data) {
        return "audit-report.txt";
    }

    @Override
    protected String render(AuditEntry data) {
        return "Sự kiện: " + data.event() + ", người thực hiện: " + data.actor();
    }
}

interface SalesDataSource {
    SalesSummary loadForMonth(String month);
}

final class DemoSalesDataSource implements SalesDataSource {
    @Override
    public SalesSummary loadForMonth(String month) {
        return new SalesSummary(month, 125000000L, 340);
    }
}

interface NotificationService {
    void send(String recipient, String message);
}

final class ConsoleNotificationService implements NotificationService {
    @Override
    public void send(String recipient, String message) {
        System.out.println("Thông báo tới " + recipient + ": " + message);
    }
}

final class ReportingFacade {
    private final SalesDataSource dataSource;
    private final Report<SalesSummary> salesReport;
    private final NotificationService notifications;

    ReportingFacade(
            SalesDataSource dataSource,
            Report<SalesSummary> salesReport,
            NotificationService notifications) {
        this.dataSource = Objects.requireNonNull(dataSource);
        this.salesReport = Objects.requireNonNull(salesReport);
        this.notifications = Objects.requireNonNull(notifications);
    }

    public void publishMonthlySales(String month, String recipient) {
        SalesSummary summary = dataSource.loadForMonth(month);
        salesReport.publish(summary);
        notifications.send(recipient, "Báo cáo tháng " + month + " đã được lưu.");
    }
}

public class BridgeFacadeDemo {
    public static void main(String[] args) {
        ReportStore cloudStore = new CloudReportStore();
        Report<SalesSummary> salesReport = new SalesReport(cloudStore);

        ReportingFacade facade = new ReportingFacade(
                new DemoSalesDataSource(),
                salesReport,
                new ConsoleNotificationService());

        facade.publishMonthlySales("2026-11", "ops@example.com");

        // Cùng loại báo cáo có thể dùng backend khác.
        Report<SalesSummary> localSalesReport =
                new SalesReport(new LocalReportStore());
        localSalesReport.publish(
                new DemoSalesDataSource().loadForMonth("2026-10"));

        // Một refined abstraction khác cũng có thể dùng cloud store.
        Report<AuditEntry> auditReport = new AuditReport(cloudStore);
        auditReport.publish(new AuditEntry("REPORT_PUBLISHED", "system"));
    }
}
```

Trong ví dụ này, phần Bridge được thể hiện bởi `Report<T>`, `ReportStore`, các lớp báo cáo cụ thể và các backend lưu trữ. `SalesReport` có thể ghép với `LocalReportStore` hoặc `CloudReportStore`; `AuditReport` cũng có thể dùng một trong các backend đó. Đây là hai chiều biến thể của Bridge.

Phần Facade được thể hiện bởi `ReportingFacade`. Client chỉ gọi `publishMonthlySales()`, không phải tự gọi `SalesDataSource`, `Report.publish()` rồi `NotificationService.send()`. Facade giữ trình tự phối hợp và cung cấp một API theo tác vụ nghiệp vụ.

## 5. Điều gì xảy ra nếu chỉ có Facade mà không có Bridge?

Một Facade có thể đơn giản chỉ gọi nhiều dịch vụ cố định:

```java
interface DatabaseBackup {
    byte[] createSnapshot();
}

interface ArchiveClient {
    void store(byte[] snapshot);
}

final class SimpleBackupFacade {
    private final DatabaseBackup backup;
    private final ArchiveClient archive;

    SimpleBackupFacade(DatabaseBackup backup, ArchiveClient archive) {
        this.backup = backup;
        this.archive = archive;
    }

    void backupAndArchive() {
        byte[] snapshot = backup.createSnapshot();
        archive.store(snapshot);
    }
}
```

`DatabaseBackup` và `ArchiveClient` là hợp đồng của hai thành phần subsystem đã được cấu hình ở nơi khởi tạo. Class này là Facade vì nó cung cấp một thao tác đơn giản để điều phối hai thành phần. Nó không tự tạo hai hệ phân cấp biến thể. Nếu hệ thống chỉ có một cách tạo snapshot và một loại archive cố định, không cần đưa Bridge vào chỉ vì Facade có hai trường dependency.

Ngược lại, nếu ứng dụng cần nhiều loại backup và nhiều backend archive có thể phát triển độc lập, có thể tổ chức phần archive theo Bridge rồi để Facade gọi abstraction đó. Cần có nhu cầu về hai chiều biến thể trước khi thêm cấu trúc Bridge.

## 6. Khi nào kết hợp Bridge và Facade?

Kết hợp hai mẫu khi hệ thống có cả hai vấn đề:

1. Có hai chiều biến thể cần tách, ví dụ loại báo cáo và backend lưu trữ. Đây là lý do dùng Bridge.
2. Client vẫn phải gọi nhiều thành phần hoặc thực hiện nhiều bước để hoàn thành một use case. Đây là lý do dùng Facade.

Một cách tổ chức thường gặp:

- Domain/application layer định nghĩa abstraction của use case hoặc subsystem.
- Bridge cung cấp khả năng ghép các biến thể cấp cao với implementation phù hợp.
- Facade cung cấp API cấp cao, điều phối nguồn dữ liệu, abstraction Bridge và các dịch vụ liên quan.
- Composition root tạo ConcreteImplementor, chọn refined abstraction và truyền các dependency vào Facade.

Không nên để Facade trở thành một lớp khổng lồ chứa toàn bộ quy tắc nghiệp vụ. Facade điều phối lời gọi; quy tắc định dạng báo cáo vẫn thuộc `SalesReport`, còn lưu trữ vẫn thuộc `ReportStore`. Nếu Facade bắt đầu tự định dạng dữ liệu, kiểm tra chi tiết backend và chứa nhánh cho từng implementation, trách nhiệm đã bị kéo sai chỗ.

## 7. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách phân biệt |
|---|---|---|
| “Facade giữ nhiều service nên là Bridge” | Nhiều dependency không tự tạo ra hai chiều biến thể | Tìm hai hệ phân cấp abstraction và implementation |
| “Bridge có một lớp điều phối nên lớp đó là Facade” | Abstraction của Bridge ủy quyền qua Implementor để thực hiện hành vi của nó | Facade cung cấp API đơn giản cho một quy trình hoặc subsystem |
| “Facade phải che giấu toàn bộ subsystem” | Client vẫn có thể truy cập subsystem trực tiếp nếu kiến trúc cho phép | Facade là điểm vào thuận tiện, không nhất thiết là cổng duy nhất |
| “Dùng cả hai mẫu luôn tốt hơn” | Mỗi tầng thêm vào đều có chi phí hiểu và bảo trì | Chỉ kết hợp khi có cả hai nhu cầu thiết kế |
| “Facade thay thế được Bridge” | Facade không tách hai chiều biến thể | Dùng Bridge khi cần mở rộng abstraction và implementation độc lập |

Facade cũng không đồng nghĩa với việc gom mọi phương thức vào một class. API của Facade nên bám theo các tác vụ client thực sự cần, có tên rõ và giữ thứ tự phối hợp hợp lý. Nếu Facade chỉ chuyển tiếp từng phương thức một cách máy móc mà không giảm độ phức tạp sử dụng, giá trị của nó có thể thấp.

## 8. Quy trình quyết định mẫu thiết kế

Khi thấy một class sử dụng composition và ủy quyền, hãy kiểm tra theo thứ tự:

1. **Xác định chiều thay đổi.** Có hai nhóm biến thể với lý do phát triển độc lập hay chỉ có một quy trình gồm nhiều service?
2. **Kiểm tra hợp đồng Implementor.** Có một hợp đồng nền tảng được thiết kế để nhiều abstraction sử dụng không? Nếu có, Bridge có thể phù hợp.
3. **Kiểm tra nhu cầu của client.** Client có phải biết nhiều bước hoặc nhiều thành phần để hoàn thành một tác vụ không? Nếu có, Facade có thể giúp đơn giản hóa API.
4. **Xác định nơi giữ quy tắc.** Quy tắc nghiệp vụ thuộc abstraction; cách thực thi thuộc implementor; thứ tự phối hợp cấp use case thuộc facade.
5. **Xem xét khả năng kết hợp.** Nếu có cả hai nhu cầu, dùng Bridge bên trong subsystem và Facade ở phía client.
6. **Giữ composition root rõ ràng.** Chọn backend và tạo object graph ở nơi khởi tạo; tránh để Facade tự tạo nhiều class cụ thể rải rác.

## 9. Checklist review Bridge và Facade

- [ ] Đã xác định rõ hai chiều biến thể nếu gọi cấu trúc là Bridge.
- [ ] Abstraction giữ một Implementor qua interface và ủy quyền hành vi nền tảng.
- [ ] Các ConcreteImplementor thực hiện cùng hợp đồng và có thể thay thế trong phạm vi tương thích.
- [ ] Facade cung cấp thao tác cấp cao giúp client không phải tự điều phối nhiều thành phần.
- [ ] Quy tắc nghiệp vụ không bị chuyển hết vào Facade.
- [ ] Facade sử dụng abstraction của Bridge thay vì phụ thuộc không cần thiết vào từng backend cụ thể.
- [ ] Composition root chịu trách nhiệm lựa chọn và ghép các implementation.
- [ ] Mỗi mẫu được dùng vì đúng ý định thiết kế, không chỉ vì có composition hoặc delegation.

Bridge và Facade có thể xuất hiện trong cùng một kiến trúc nhưng không thay thế nhau. Bridge tổ chức các chiều biến thể để chúng phát triển độc lập; Facade làm cho subsystem dễ sử dụng bằng một API cấp cao. Khi phân biệt rõ hai mục tiêu này, ta có thể dùng Bridge để giữ kiến trúc mở rộng và dùng Facade để client tương tác với kiến trúc đó một cách đơn giản.
