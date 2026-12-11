# Di chuyển mã backend sang các ConcreteImplementor

Khi refactor một hệ thống kế thừa sang Bridge, một bước quan trọng là đưa mã phụ thuộc vào backend ra khỏi các lớp abstraction và đặt nó vào những `ConcreteImplementor` phù hợp. Mã backend thường gồm lời gọi SDK hoặc API bên ngoài, thao tác hệ thống tệp, kết nối cơ sở dữ liệu, cấu hình nhà cung cấp, chuyển đổi dữ liệu theo giao thức và xử lý lỗi kỹ thuật riêng.

Abstraction vẫn giữ quy tắc nghiệp vụ và điều phối hành động ở mức cao. Implementor định nghĩa hợp đồng cho thao tác nền tảng; mỗi concrete implementor thực hiện hợp đồng bằng backend cụ thể. Ranh giới này giúp thêm hoặc thay backend mà không phải sao chép quy tắc nghiệp vụ cho từng tổ hợp lớp.

Bài này dùng ví dụ xuất báo cáo. Các loại báo cáo như hóa đơn và báo cáo kiểm toán là các biến thể abstraction. Nơi lưu như hệ thống tệp cục bộ và kho đối tượng đám mây là các biến thể implementation. Mục tiêu refactor là chuyển thao tác lưu trữ đặc thù sang các concrete implementor, trong khi giữ nội dung và quy tắc tạo báo cáo ở phía abstraction.

## 1. Nhận diện mã backend đang nằm sai chỗ

Hãy bắt đầu bằng cách tìm những đoạn mã chỉ tồn tại vì một lớp đang dùng backend cụ thể. Trong ứng dụng xuất báo cáo, các dấu hiệu có thể gồm:

- Gọi `Files.write(...)`, `Files.createDirectories(...)` hoặc xử lý `Path` bên trong lớp báo cáo.
- Tạo client của nhà cung cấp đám mây, thiết lập bucket, container hoặc vùng lưu trữ.
- Tự tạo HTTP request, header xác thực hoặc gọi SDK của nhà cung cấp.
- Xử lý mã lỗi, retry, timeout và trạng thái kết nối riêng của dịch vụ lưu trữ.
- Chuyển đổi dữ liệu sang định dạng riêng mà backend yêu cầu.

Các thao tác này mô tả **cách lưu**. Chúng không quyết định **báo cáo có nội dung gì**, **khi nào được xuất** hoặc **quy tắc nghiệp vụ nào cần áp dụng**. Nếu một lớp `InvoiceReport` vừa tính nội dung hóa đơn vừa gọi API đám mây, lớp đó đang chịu trách nhiệm của cả hai trục.

Một dấu hiệu khác là nhiều lớp có cùng quy tắc nghiệp vụ nhưng sao chép mã backend. Ví dụ:

```java
final class InvoiceLocalReport {
    void publish(Invoice invoice) throws IOException {
        String content = formatInvoice(invoice);
        Path directory = Path.of("reports");
        Files.createDirectories(directory);
        Files.writeString(directory.resolve("invoice-" + invoice.id() + ".txt"), content);
    }
}

final class InvoiceCloudReport {
    private final ObjectStoreClient client;

    InvoiceCloudReport(ObjectStoreClient client) {
        this.client = client;
    }

    void publish(Invoice invoice) throws IOException {
        String content = formatInvoice(invoice);
        client.putObject("reports", "invoice-" + invoice.id() + ".txt",
                content.getBytes(StandardCharsets.UTF_8));
    }
}
```

Hai lớp đều biết cách định dạng hóa đơn, nhưng một lớp ghi tệp còn lớp kia gọi dịch vụ lưu trữ. Nếu bổ sung `AuditLocalReport`, `AuditCloudReport` và nhiều loại báo cáo khác, logic định dạng và quy tắc lưu trữ dễ bị lặp trong các lớp kết hợp.

## 2. Phân loại phần mã cần giữ và phần mã cần di chuyển

Trước khi tách lớp, hãy phân loại từng trường, phương thức và lời gọi bên ngoài. Không phải mọi dòng mã trong lớp hiện tại đều nên chuyển sang backend.

| Mã hoặc dữ liệu | Trách nhiệm phù hợp | Lý do |
|---|---|---|
| Kiểm tra báo cáo có đủ dữ liệu nghiệp vụ | Abstraction hoặc domain service | Quy tắc hợp lệ của báo cáo |
| Tính tổng tiền, định dạng dòng hóa đơn, chọn nội dung báo cáo | Refined Abstraction hoặc domain object | Phụ thuộc loại báo cáo |
| Tên tệp hoặc khóa lưu báo cáo | Abstraction | Xác định danh tính đầu ra theo nghiệp vụ |
| Tạo thư mục và ghi byte xuống đĩa | Concrete Implementor lưu trữ cục bộ | Phụ thuộc hệ thống tệp |
| Gọi SDK, bucket hoặc object storage API | Concrete Implementor lưu trữ đám mây | Phụ thuộc nhà cung cấp |
| Retry theo mã lỗi của backend | Concrete Implementor hoặc hạ tầng backend | Phụ thuộc giao thức và chính sách kỹ thuật |
| Chọn backend nào được sử dụng | Composition root, factory hoặc cấu hình ứng dụng | Quyết định ghép hai chiều |

Một dữ liệu có thể được truyền qua ranh giới mà không trở thành trạng thái sở hữu của backend. Ví dụ, `reportKey` và nội dung byte là đầu vào của thao tác lưu. Backend dùng chúng để thực hiện yêu cầu nhưng không cần giữ trạng thái nghiệp vụ của hóa đơn.

## 3. Xác định hợp đồng Implementor trước khi di chuyển mã

Hợp đồng implementor cần diễn đạt thao tác nền tảng mà abstraction yêu cầu, ở mức đủ trung lập để nhiều backend thực hiện được. Với ví dụ lưu báo cáo, hợp đồng có thể là:

Các đoạn mã Java trong những mục tiếp theo là các phần của cùng một ví dụ và có thể đặt trong cùng package. Khi ghép thành tệp chạy được, đặt các import cần thiết ở đầu tệp, gồm `java.io.IOException`, `java.nio.charset.StandardCharsets`, `java.nio.file.Files`, `java.nio.file.Path` và `java.util.Objects`; các kiểu được khai báo package-private, ngoại trừ lớp demo có `main`.

```java
interface ReportBackend {
    void save(String key, byte[] content) throws IOException;
}
```

`ReportBackend` không nhắc đến `Path`, `Files`, bucket hay SDK. Nó nhận một khóa và nội dung đã được tạo, rồi cam kết lưu nội dung đó. Backend cục bộ và backend đám mây đều có thể hiện thực hợp đồng này.

Đừng đưa toàn bộ API của một nhà cung cấp vào interface chung. Ví dụ, nếu `ReportBackend` có `createBucket()`, `setAcl()`, `uploadMultipartPart()` và `resolveLocalPath()`, interface đang mô tả chi tiết của các backend thay vì nhu cầu của abstraction. Hãy chỉ khai báo những thao tác abstraction thực sự cần.

Ngược lại, đừng làm hợp đồng quá mơ hồ bằng cách nhận `Object` hoặc một `Map<String, Object>`. Kiểu dữ liệu rõ ràng như `String` và `byte[]` giúp compiler kiểm tra lời gọi và giúp implementor hiểu chính xác trách nhiệm của mình.

## 4. Di chuyển mã backend vào ConcreteImplementor

Sau khi có hợp đồng, tạo một lớp cho mỗi cách thực hiện. Mã hệ thống tệp chuyển vào `LocalFileBackend`; mã gọi object storage chuyển vào `CloudObjectBackend`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

final class LocalFileBackend implements ReportBackend {
    private final Path root;

    LocalFileBackend(Path root) {
        this.root = Objects.requireNonNull(root).toAbsolutePath().normalize();
    }

    @Override
    public void save(String key, byte[] content) throws IOException {
        Objects.requireNonNull(key);
        Objects.requireNonNull(content);

        Path target = root.resolve(key).normalize();
        if (!target.startsWith(root) || target.equals(root)) {
            throw new IOException("Report key is outside the configured root");
        }

        Path parent = target.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }
        Files.write(target, content);
    }
}
```

Lớp này sở hữu `root`, biết cách chuẩn hóa đường dẫn, tạo thư mục và ghi byte. Việc kiểm tra `target.startsWith(root)` ngăn khóa tương đối như `../../other-folder/file` thoát khỏi thư mục gốc đã cấu hình.

Backend đám mây phụ thuộc vào client của nhà cung cấp. Có thể bọc client đó bằng một interface nhỏ để lớp concrete implementor không phải tự quản lý mọi chi tiết khởi tạo SDK:

```java
interface ObjectStoreClient {
    void putObject(String bucket, String key, byte[] content) throws IOException;
}

final class CloudObjectBackend implements ReportBackend {
    private final ObjectStoreClient client;
    private final String bucket;

    CloudObjectBackend(ObjectStoreClient client, String bucket) {
        this.client = Objects.requireNonNull(client);
        this.bucket = Objects.requireNonNull(bucket);
    }

    @Override
    public void save(String key, byte[] content) throws IOException {
        Objects.requireNonNull(key);
        Objects.requireNonNull(content);
        client.putObject(bucket, key, content);
    }
}
```

Trong ứng dụng thật, `ObjectStoreClient` có thể là adapter mỏng quanh SDK. `CloudObjectBackend` chịu trách nhiệm cấu hình bucket và chuyển lời gọi trung lập `save(...)` thành thao tác của client. Nếu SDK ném ngoại lệ riêng, concrete implementor nên chuyển đổi chúng sang lỗi đã định nghĩa trong hợp đồng (ở đây là `IOException`) hoặc một kiểu lỗi backend có cấu trúc. Không nên âm thầm bỏ qua lỗi hoặc biến mọi lỗi thành thành công.

## 5. Giữ quy tắc báo cáo ở Abstraction và RefinedAbstraction

Sau khi di chuyển mã backend, lớp `Report` chỉ biết `ReportBackend`. Nó tạo nội dung và ủy quyền thao tác lưu:

```java
import java.nio.charset.StandardCharsets;
import java.util.Objects;

abstract class Report {
    private final ReportBackend backend;

    protected Report(ReportBackend backend) {
        this.backend = Objects.requireNonNull(backend);
    }

    protected abstract String reportKey();

    protected abstract String buildContent();

    public final void publish() throws IOException {
        String content = buildContent();
        backend.save(reportKey(), content.getBytes(StandardCharsets.UTF_8));
    }
}
```

Các refined abstraction giữ dữ liệu và quy tắc riêng của loại báo cáo:

```java
final class InvoiceReport extends Report {
    private final String invoiceNumber;
    private final String customerName;
    private final long totalAmount;

    InvoiceReport(ReportBackend backend, String invoiceNumber,
                  String customerName, long totalAmount) {
        super(backend);
        this.invoiceNumber = Objects.requireNonNull(invoiceNumber);
        this.customerName = Objects.requireNonNull(customerName);
        this.totalAmount = totalAmount;
    }

    @Override
    protected String reportKey() {
        return "invoice-" + invoiceNumber + ".txt";
    }

    @Override
    protected String buildContent() {
        return "HÓA ĐƠN: " + invoiceNumber
                + "\nKhách hàng: " + customerName
                + "\nTổng tiền: " + totalAmount;
    }
}

final class AuditReport extends Report {
    private final String period;
    private final int eventCount;

    AuditReport(ReportBackend backend, String period, int eventCount) {
        super(backend);
        this.period = Objects.requireNonNull(period);
        this.eventCount = eventCount;
    }

    @Override
    protected String reportKey() {
        return "audit-" + period + ".txt";
    }

    @Override
    protected String buildContent() {
        return "BÁO CÁO KIỂM TOÁN: " + period
                + "\nSố sự kiện: " + eventCount;
    }
}
```

`Report` giữ luồng xuất chung: tạo nội dung rồi gọi backend. `InvoiceReport` và `AuditReport` quyết định nội dung và khóa lưu của từng loại báo cáo. Không lớp nào cần biết báo cáo sẽ được ghi xuống đĩa hay tải lên đám mây.

## 6. Ghép hai chiều tại Composition Root

Điểm khởi tạo tạo concrete implementor và truyền nó vào refined abstraction. Ví dụ dưới đây cho thấy cùng một loại báo cáo có thể lưu qua hai backend, và cùng một backend có thể phục vụ nhiều loại báo cáo:

```java
public class BridgeBackendRefactoringDemo {
    public static void main(String[] args) throws IOException {
        ReportBackend local = new LocalFileBackend(Path.of("output/reports"));

        ObjectStoreClient objectStore = new DemoObjectStoreClient();
        ReportBackend cloud = new CloudObjectBackend(objectStore, "company-reports");

        Report invoiceOnDisk = new InvoiceReport(
                local, "INV-2026-001", "Nguyễn An", 2_500_000L);
        Report auditInCloud = new AuditReport(cloud, "2026-Q4", 148);
        Report invoiceInCloud = new InvoiceReport(
                cloud, "INV-2026-002", "Trần Bình", 1_800_000L);

        invoiceOnDisk.publish();
        auditInCloud.publish();
        invoiceInCloud.publish();
    }
}

final class DemoObjectStoreClient implements ObjectStoreClient {
    @Override
    public void putObject(String bucket, String key, byte[] content) {
        System.out.println("Upload " + key + " to bucket " + bucket
                + " (" + content.length + " bytes)");
    }
}
```

`DemoObjectStoreClient` chỉ mô phỏng thao tác upload để ví dụ không cần tài khoản dịch vụ bên ngoài. Trong ứng dụng thật, composition root lấy client đã cấu hình từ DI container hoặc factory. Phần abstraction vẫn không đổi khi client được thay bằng SDK hoặc backend khác.

Ma trận sau khi refactor:

| Abstraction | Backend cục bộ | Backend đám mây |
|---|---|---|
| `InvoiceReport` | `InvoiceReport(local)` | `InvoiceReport(cloud)` |
| `AuditReport` | `AuditReport(local)` | `AuditReport(cloud)` |

Không cần các lớp `InvoiceLocalReport`, `InvoiceCloudReport`, `AuditLocalReport` và `AuditCloudReport`. Hai chiều được ghép bằng composition thông qua tham chiếu `ReportBackend`.

## 7. Quy trình refactor mã hiện có

Khi chuyển một hệ thống đang chạy, thực hiện từng bước nhỏ để dễ kiểm tra:

1. **Lập danh sách các lớp tổ hợp.** Ghi rõ biến thể nghiệp vụ và backend của từng lớp.
2. **Tìm mã backend.** Đánh dấu các lời gọi filesystem, SDK, HTTP, database, cấu hình và xử lý lỗi riêng của nhà cung cấp.
3. **Tách hợp đồng implementor.** Chọn thao tác ở mức nhu cầu của abstraction, không đưa API cụ thể của backend vào interface.
4. **Trích xuất concrete implementor đầu tiên.** Di chuyển một khối backend sang lớp mới và cho lớp đó hiện thực interface.
5. **Đổi abstraction sang kiểu interface.** Thay các trường và tham số concrete bằng `ReportBackend` hoặc hợp đồng tương ứng.
6. **Giữ quy tắc nghiệp vụ tại refined abstraction.** Chỉ chuyển phần phụ thuộc kỹ thuật; không chuyển cách tính nội dung báo cáo sang backend.
7. **Inject implementor tại nơi khởi tạo.** Factory, composition root hoặc DI container quyết định concrete class.
8. **Thay từng lớp tổ hợp bằng tổ hợp object.** Kiểm tra hành vi trước và sau refactor với cùng dữ liệu đầu vào.
9. **Loại bỏ đường mã cũ khi đã xác minh.** Xóa lớp kết hợp dư thừa sau khi mọi caller đã chuyển sang cấu trúc mới.

Không cần di chuyển toàn bộ backend cùng lúc. Có thể tách một backend trước, chuyển một loại báo cáo, kiểm tra kết quả, rồi tiếp tục. Cách làm từng lát nhỏ giảm rủi ro và giúp xác định chính xác lỗi thuộc abstraction hay concrete implementor.

## 8. Kiểm thử ranh giới sau khi di chuyển

Sau refactor, kiểm tra cả hai phía riêng biệt và kiểm tra cách chúng phối hợp:

- **Kiểm thử abstraction:** truyền một fake backend vào `InvoiceReport`, xác nhận khóa và byte nội dung được gửi đúng; không cần truy cập filesystem hoặc dịch vụ đám mây.
- **Kiểm thử từng concrete implementor:** xác nhận `LocalFileBackend` ghi đúng vị trí và `CloudObjectBackend` gọi client với đúng bucket, key và nội dung.
- **Kiểm thử tổ hợp:** ghép từng loại báo cáo với từng backend tương thích; xác nhận kết quả không phụ thuộc vào tên lớp concrete.
- **Kiểm thử lỗi:** backend không khả dụng phải trả lỗi theo hợp đồng; abstraction không được ghi nhận thao tác thành công khi lưu thất bại.
- **Kiểm thử hồi quy:** nội dung, khóa và quy tắc nghiệp vụ phải giữ nguyên sau khi chuyển mã.

Ví dụ fake backend đơn giản:

```java
final class RecordingBackend implements ReportBackend {
    String savedKey;
    byte[] savedContent;

    @Override
    public void save(String key, byte[] content) {
        savedKey = key;
        savedContent = content.clone();
    }
}
```

Một kiểm thử có thể tạo `RecordingBackend`, truyền nó vào `InvoiceReport`, gọi `publish()` rồi kiểm tra `savedKey` và `savedContent`. Cách này xác nhận abstraction ủy quyền đúng mà không phụ thuộc vào backend thật.

## 9. Các lỗi thường gặp khi di chuyển backend

**Chỉ đổi tên lớp mà không đổi hướng phụ thuộc.** Nếu `Report` vẫn giữ `CloudObjectClient` hoặc `Path`, abstraction vẫn phụ thuộc backend. Hãy để abstraction chỉ giữ `ReportBackend`.

**Chuyển quy tắc nghiệp vụ sang concrete implementor.** Backend không nên tự tính tổng hóa đơn hoặc quyết định báo cáo kiểm toán chứa sự kiện nào. Những quy tắc đó phụ thuộc loại báo cáo và thuộc phía abstraction/domain.

**Đưa mọi thao tác backend vào một implementor duy nhất.** Một lớp `UniversalBackend` với nhiều `if (type == ...)` có thể chỉ chuyển sự phức tạp từ các lớp cũ sang một nơi. Mỗi concrete implementor nên đại diện cho một cách thực hiện rõ ràng.

**Để abstraction kiểm tra kiểu concrete.** Các nhánh `instanceof LocalFileBackend` hoặc `instanceof CloudObjectBackend` trong `Report` làm mất tính độc lập. Nếu cần năng lực khác nhau, hãy thiết kế capability hoặc hợp đồng phù hợp và quyết định ở nơi cấu hình.

**Nuốt ngoại lệ trong backend.** Nếu backend bắt lỗi rồi chỉ ghi log, abstraction có thể tưởng rằng báo cáo đã được lưu. Hãy trả lỗi theo hợp đồng để caller quyết định retry, thông báo hoặc khôi phục.

**Di chuyển cả trạng thái nghiệp vụ sang backend.** Backend có thể giữ client, connection pool hoặc cache kỹ thuật; nó không nên trở thành nơi sở hữu dữ liệu hóa đơn hay trạng thái kiểm toán của từng báo cáo.

**Tạo interface chỉ để bao một lớp mà không có trục biến thể.** Nếu hệ thống chỉ có một backend cố định, không có nhu cầu thay thế hay mở rộng và không có sự kết hợp với một trục abstraction độc lập, một lớp trực tiếp có thể đủ. Bridge có ý nghĩa khi hai chiều cần phát triển riêng.

## 10. Checklist hoàn tất refactor

Trước khi xem bước di chuyển backend là hoàn tất, hãy xác nhận:

1. Abstraction chỉ phụ thuộc vào implementor interface hoặc kiểu trừu tượng.
2. Các concrete implementor chứa lời gọi backend và cấu hình đặc thù tương ứng.
3. Quy tắc nghiệp vụ và dữ liệu riêng của từng abstraction vẫn ở đúng phía.
4. Không còn nhánh kiểm tra concrete backend trong abstraction.
5. Concrete implementor không cần biết loại abstraction cụ thể nào đang gọi nó.
6. Việc tạo và ghép backend được thực hiện ở composition root, factory hoặc DI container.
7. Lỗi kỹ thuật được truyền qua hợp đồng rõ ràng, không bị nuốt hoặc diễn giải sai.
8. Các tổ hợp cần thiết và hành vi cũ đã được kiểm thử.
9. Những lớp kết hợp cũ chỉ được loại bỏ sau khi caller đã chuyển sang cấu trúc mới.

Di chuyển mã backend sang `ConcreteImplementor` là việc tách đúng phần phụ thuộc kỹ thuật khỏi quy tắc nghiệp vụ. Khi abstraction chỉ biết hợp đồng chung và mỗi concrete implementor sở hữu cách thực hiện riêng, ta có thể thêm backend mới mà không nhân bản các lớp nghiệp vụ, đồng thời có thể mở rộng loại abstraction mà không phải sửa mã backend đã đủ năng lực.
