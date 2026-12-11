# Ghi log, đo lường và truy vết qua cầu nối mà không làm rò rỉ chi tiết backend

Một hệ thống dùng Bridge thường có nhiều ConcreteImplementor cho cùng một hợp đồng, chẳng hạn lưu file cục bộ, lưu vào bộ nhớ hoặc gửi dữ liệu đến dịch vụ từ xa. Khi vận hành hệ thống, ta cần biết thao tác cấp cao nào đã diễn ra, mất bao lâu, thất bại ở đâu và backend có gặp vấn đề gì. Nếu đưa trực tiếp logger, metric registry hoặc API tracing của từng nhà cung cấp vào Abstraction, thiết kế sẽ phụ thuộc vào công nghệ quan sát và làm lộ chi tiết backend qua ranh giới Bridge.

Cách tổ chức phù hợp là ghi nhận sự kiện theo ngữ nghĩa ở ranh giới Abstraction, ghi nhận thao tác kỹ thuật ở ranh giới Implementor, rồi chuyển cả hai qua một hợp đồng telemetry trung lập. Adapter quan sát cụ thể có thể dùng SLF4J, Micrometer hoặc OpenTelemetry; Abstraction và Implementor chỉ biết những khái niệm ổn định như tên thao tác, kết quả và thời lượng.

Bài học này tập trung vào việc thiết kế logging, metrics và distributed tracing quanh một Bridge; chọn vị trí đặt instrumentation; giữ nhãn telemetry có cardinality thấp; truyền trace context; bảo vệ dữ liệu nhạy cảm; và bảo đảm lỗi của hệ thống quan sát không làm hỏng nghiệp vụ.

## 1. Xác định điều cần quan sát ở từng phía

Một lời gọi qua Bridge có thể có hai cấp độ quan sát:

- **Ngữ nghĩa nghiệp vụ ở Abstraction:** người dùng yêu cầu xuất tài liệu, lưu báo cáo hoặc gửi thông báo. Đây là hoạt động có ý nghĩa với sản phẩm và không phụ thuộc backend.
- **Thao tác kỹ thuật ở Implementor:** ghi một object, thực hiện truy vấn, gửi request HTTP hoặc ghi file. Đây là hoạt động của hợp đồng nền tảng và ConcreteImplementor.

Ví dụ, khi một client gọi `DocumentPublisher.publish()`, Abstraction có thể ghi nhận `document.publish`. Implementor được ủy quyền có thể ghi nhận `blob.write`. Nếu backend được thay từ file system sang object storage, sự kiện nghiệp vụ `document.publish` vẫn giữ nguyên; chi tiết kỹ thuật chỉ xuất hiện ở lớp triển khai hoặc adapter quan sát.

| Ranh giới | Nên ghi nhận | Không nên làm lộ |
|---|---|---|
| Client / Abstraction | Tên thao tác nghiệp vụ, kết quả, thời lượng, mã tương quan đã được kiểm soát | Tên lớp SDK, URL nội bộ, credential, nội dung tài liệu |
| Implementor | Tên thao tác nền tảng, loại lỗi đã chuẩn hóa, thời lượng backend | Response body nhạy cảm, access token, chuỗi kết nối |
| ConcreteImplementor | Thông tin kỹ thuật cần để chẩn đoán backend cụ thể | Chi tiết vendor trong API của Abstraction hoặc trong metric label công khai |
| Adapter telemetry | Ánh xạ sự kiện sang log, metric và span của công cụ được chọn | Phụ thuộc ngược từ domain vào thư viện quan sát |

Không phải mọi thao tác đều cần hai sự kiện. Hãy bắt đầu từ câu hỏi vận hành cần trả lời và thêm instrumentation ở ranh giới tạo ra thông tin có ích.

## 2. Giữ hợp đồng Bridge độc lập với công cụ quan sát

Giả sử ứng dụng lưu tài liệu qua một hợp đồng nền tảng:

~~~java
import java.io.IOException;

interface BlobStore {
    void write(String key, byte[] content) throws IOException;
}
~~~

Các ConcreteImplementor có thể ghi vào file system, memory store hoặc một dịch vụ lưu trữ từ xa. Abstraction chỉ cần biết thao tác `write`; nó không cần biết implementation dùng JDBC, SDK hay HTTP.

Không nên đưa các kiểu như `MeterRegistry`, `Tracer`, `Span` hoặc logger của một thư viện vào chữ ký của `BlobStore` hay constructor của từng Abstraction. Nếu làm vậy, mọi module muốn dùng Bridge đều phải phụ thuộc vào thư viện quan sát, và việc thay thư viện có thể lan qua nhiều lớp.

Thay vào đó, khai báo một cổng telemetry nhỏ với ngữ nghĩa trung lập:

~~~java
interface OperationTelemetry {
    OperationScope start(String operation, String component);

    static OperationTelemetry noop() {
        return (operation, component) -> NoopOperationScope.INSTANCE;
    }
}

interface OperationScope extends AutoCloseable {
    void success();
    void failure(Throwable cause);

    @Override
    void close();
}
~~~

`operation` là tên thao tác ổn định như `document.publish` hoặc `blob.write`. `component` là vai trò logic có số lượng giá trị giới hạn, ví dụ `document-publisher` hoặc `primary-store`. Hợp đồng không nhận tên lớp cụ thể, URL, ID người dùng hay chi tiết SDK.

`OperationScope` biểu diễn vòng đời quan sát của một thao tác. Adapter có thể bắt đầu một span và timer trong `start()`, ghi nhận kết quả ở `success()` hoặc `failure()`, rồi kết thúc span và ghi thời lượng trong `close()`.

`OperationTelemetry` là một cổng cross-cutting riêng để phát tín hiệu vận hành; nó không thay thế hợp đồng `BlobStore` và không phải ConcreteImplementor của thao tác lưu dữ liệu.

## 3. Đặt instrumentation ngữ nghĩa tại Abstraction

Abstraction biết client đang thực hiện hành động nào. Đây là nơi thích hợp để tạo một quan sát cấp cao có tên theo ngôn ngữ nghiệp vụ.

Ví dụ, publisher điều phối việc chuyển tài liệu thành byte rồi ủy quyền lưu:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Objects;

record Document(String id, String title, String body) {
    Document {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(title, "title");
        Objects.requireNonNull(body, "body");
    }
}

abstract class DocumentPublisher {
    private final BlobStore store;
    private final OperationTelemetry telemetry;

    protected DocumentPublisher(
            BlobStore store,
            OperationTelemetry telemetry
    ) {
        this.store = Objects.requireNonNull(store, "store");
        this.telemetry = Objects.requireNonNull(telemetry, "telemetry");
    }

    public final void publish(Document document) throws IOException {
        Objects.requireNonNull(document, "document");

        try (OperationScope observation =
                     telemetry.start("document.publish", "document-publisher")) {
            try {
                byte[] content = encode(document);
                store.write(document.id() + ".md", content);
                observation.success();
            } catch (IOException | RuntimeException error) {
                observation.failure(error);
                throw error;
            }
        }
    }

    protected abstract byte[] encode(Document document);
}

final class MarkdownDocumentPublisher extends DocumentPublisher {
    MarkdownDocumentPublisher(
            BlobStore store,
            OperationTelemetry telemetry
    ) {
        super(store, telemetry);
    }

    @Override
    protected byte[] encode(Document document) {
        String markdown = "# " + document.title()
                + "\n\n" + document.body() + "\n";
        return markdown.getBytes(StandardCharsets.UTF_8);
    }
}
~~~

`DocumentPublisher` là Abstraction vì nó điều phối quy trình xuất bản và ủy quyền thao tác lưu cho `BlobStore`. `MarkdownDocumentPublisher` là RefinedAbstraction vì nó bổ sung biến thể chuẩn bị nội dung Markdown. Cả hai không cần biết telemetry được triển khai bằng thư viện nào.

Tên `document.publish` mô tả hành động nghiệp vụ. Không đặt tên span theo `MarkdownDocumentPublisher.publishMarkdownToS3`, vì tên đó trộn biến thể nội dung với backend cụ thể và khiến dashboard thay đổi theo chi tiết triển khai.

Quan sát ở Abstraction cũng giúp so sánh các backend trên cùng một loại thao tác. Nếu cùng một publisher được lắp với hai BlobStore khác nhau, metric nghiệp vụ vẫn có cùng tên và ý nghĩa.

## 4. Quan sát thao tác kỹ thuật tại Implementor

Abstraction không nên ghi nhận thay cho mọi chi tiết của backend. Nếu cần biết thời gian ghi dữ liệu hoặc lỗi kết nối, hãy instrument ở ranh giới Implementor. Một decorator có thể bọc bất kỳ `BlobStore` nào mà không sửa Abstraction hay ConcreteImplementor:

~~~java
import java.io.IOException;
import java.util.Objects;

final class ObservedBlobStore implements BlobStore {
    private final BlobStore delegate;
    private final OperationTelemetry telemetry;
    private final String component;

    ObservedBlobStore(
            BlobStore delegate,
            OperationTelemetry telemetry,
            String component
    ) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
        this.telemetry = Objects.requireNonNull(telemetry, "telemetry");
        this.component = Objects.requireNonNull(component, "component");
    }

    @Override
    public void write(String key, byte[] content) throws IOException {
        try (OperationScope observation =
                     telemetry.start("blob.write", component)) {
            try {
                delegate.write(key, content);
                observation.success();
            } catch (IOException | RuntimeException error) {
                observation.failure(error);
                throw error;
            }
        }
    }
}
~~~

`ObservedBlobStore` là một decorator vẫn thực hiện `BlobStore`; nó đo thao tác kỹ thuật rồi chuyển lời gọi đến delegate. Backend thật không cần biết decorator tồn tại. Abstraction cũng chỉ nhìn thấy hợp đồng `BlobStore` như trước.

Composition root truyền giá trị `primary-store` vào constructor để biểu diễn vai trò logic. Nếu ứng dụng có `archive-store`, đó có thể là một giá trị khác trong một tập nhỏ, ổn định. Tránh dùng tên bucket động, đường dẫn file, hostname, tenant ID hoặc tên lớp implementation làm nhãn metric.

`ObservedBlobStore` là Decorator đặt quanh một Implementor. Nó bổ sung quan sát mà vẫn giữ nguyên hợp đồng; không cần tạo một kiểu API riêng cho từng backend.

Decorator đặc biệt hữu ích khi muốn thêm quan sát cho nhiều ConcreteImplementor mà không sửa từng lớp. Nếu backend cần ghi thông tin chuyên biệt như mã lỗi của SDK, hãy giữ phần chuyển đổi đó bên trong adapter backend và chỉ đưa ra ngoài một loại lỗi đã chuẩn hóa.

## 5. Ghép Bridge và telemetry tại composition root

Nơi lắp ráp đối tượng biết ứng dụng đang chọn backend nào và adapter telemetry nào. Đây là nơi phù hợp để tạo decorator và truyền dependency:

~~~java
import java.io.IOException;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.Objects;

final class MemoryBlobStore implements BlobStore {
    private final ConcurrentMap<String, byte[]> objects =
            new ConcurrentHashMap<>();

    @Override
    public void write(String key, byte[] content) {
        objects.put(
                Objects.requireNonNull(key, "key"),
                Objects.requireNonNull(content, "content").clone()
        );
    }
}

public class BridgeObservabilityExample {
    public static void main(String[] args) throws IOException {
        OperationTelemetry telemetry = OperationTelemetry.noop();

        BlobStore concreteStore = new MemoryBlobStore();
        BlobStore observedStore =
                new ObservedBlobStore(
                        concreteStore,
                        telemetry,
                        "primary-store"
                );

        DocumentPublisher publisher =
                new MarkdownDocumentPublisher(observedStore, telemetry);

        publisher.publish(new Document(
                "doc-42",
                "Vận hành hệ thống",
                "Nội dung báo cáo."
        ));
    }
}
~~~

Ví dụ dùng no-op telemetry để có thể chạy mà không cần thư viện quan sát. Trong ứng dụng thực tế, composition root thay bằng adapter ghi log, metric và trace. Việc thay adapter không làm thay đổi `DocumentPublisher`, `BlobStore` hoặc các lớp nghiệp vụ.

Có thể hình dung luồng gọi như sau:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as DocumentPublisher
    participant T as Telemetry
    participant O as ObservedBlobStore
    participant I as Concrete BlobStore
    C->>A: publish(document)
    A->>T: start(document.publish)
    A->>A: encode(document)
    A->>O: write(key, bytes)
    O->>T: start(blob.write)
    O->>I: write(key, bytes)
    I-->>O: success / error
    O->>T: success / failure, close
    O-->>A: return / throw
    A->>T: success / failure, close
    A-->>C: return / throw
~~~

Trong một hệ thống tracing, span `blob.write` có thể là span con của `document.publish`. Adapter telemetry dùng context hiện hành để tạo quan hệ cha-con. Không cần thêm `traceId` vào mọi phương thức của `BlobStore`.

## 6. Ánh xạ cùng một hợp đồng sang log, metrics và tracing

Một cổng telemetry có thể được triển khai bằng một adapter tổng hợp hoặc nhiều adapter phối hợp:

| Tín hiệu | Câu hỏi cần trả lời | Dữ liệu phù hợp |
|---|---|---|
| Structured log | Điều gì đã xảy ra và cần điều tra bằng thông tin nào? | operation, outcome, component, error category, correlation/trace ID |
| Counter | Có bao nhiêu thao tác thành công hoặc thất bại? | operation, outcome, component với tập giá trị hữu hạn |
| Timer / histogram | Thao tác mất bao lâu và phân bố thời gian ra sao? | duration theo operation và component |
| Trace span | Một yêu cầu đi qua những bước nào và bước nào chậm? | span name, parent-child, status, các attribute đã allowlist |

Một adapter triển khai `OperationTelemetry` có thể:

- Tạo span khi `start()` được gọi và đặt span vào trace context hiện hành.
- Khởi động timer cùng thời điểm để đo thời lượng.
- Ghi log có cấu trúc khi thao tác kết thúc, kèm trạng thái và loại lỗi.
- Tăng counter theo operation, component và outcome.
- Kết thúc span trong `close()` và ghi exception đã được lọc thông tin nhạy cảm.

SLF4J có thể là API logging, Micrometer có thể cung cấp abstraction cho meter, và OpenTelemetry có thể cung cấp tracing API. Các thư viện này nằm sau adapter; không đưa kiểu của chúng vào interface Bridge hoặc mô hình nghiệp vụ.

Không nhất thiết mỗi tín hiệu phải có một adapter riêng. Một implementation tổng hợp có thể phát cả log, metric và span. Điều quan trọng là hợp đồng nội bộ vẫn ổn định, và việc thiếu một backend quan sát không làm thay đổi hành vi nghiệp vụ.

## 7. Giữ metric label có cardinality thấp

Metrics được lưu theo chuỗi thời gian và thường tạo một chuỗi riêng cho mỗi tổ hợp label. Nếu dùng giá trị có quá nhiều khả năng, số chuỗi tăng nhanh, làm tăng bộ nhớ, chi phí lưu trữ và thời gian truy vấn.

**Nên dùng các nhãn ổn định, hữu hạn:**

- `operation`: `document.publish`, `blob.write`.
- `component`: `document-publisher`, `primary-store`, `archive-store`.
- `outcome`: `success`, `failure`.
- `error.type`: một tập loại lỗi đã chuẩn hóa như `timeout`, `unavailable`, `invalid-input`.

**Không dùng các giá trị có cardinality cao làm metric label:**

- Document ID, user ID, request ID hoặc trace ID.
- Tên file, object key, URL đầy đủ hoặc query string.
- Nội dung exception, thông báo lỗi tự do hoặc stack trace.
- Tên tenant, email hoặc dữ liệu cá nhân nếu số lượng có thể lớn.

Các giá trị cần điều tra riêng có thể xuất hiện trong log có kiểm soát hoặc trace attribute theo chính sách dữ liệu. Không sao chép chúng thành label metric.

Nếu cần phân biệt backend, dùng một vai trò logic có số lượng giới hạn như `primary-store` hoặc `archive-store`. Không dùng tên lớp, tên bucket tùy ý hoặc endpoint cụ thể. Điều này giữ dashboard ổn định khi thay ConcreteImplementor.

## 8. Truyền trace context qua Bridge

Một trace thường bao gồm nhiều span nối tiếp hoặc lồng nhau. Khi Abstraction gọi Implementor đồng bộ trên cùng luồng, SDK tracing thường có thể lấy context hiện hành và tạo span con tự động. Khi lời gọi đi qua executor, message queue hoặc một tiến trình khác, context cần được truyền theo cơ chế propagation của thư viện.

Nguyên tắc:

1. Tạo span nghiệp vụ ở ranh giới request hoặc Abstraction có ý nghĩa.
2. Khi gọi Implementor, tạo span con cho thao tác kỹ thuật nếu nó có ích cho chẩn đoán.
3. Dùng context propagation của OpenTelemetry hoặc nền tảng tracing tương ứng khi chuyển luồng hoặc qua giao thức.
4. Kết thúc span trong `finally` hoặc `try-with-resources`, kể cả khi thao tác ném lỗi.
5. Không tự tạo trace ID mới cho từng lớp và không truyền trace ID thủ công qua mọi chữ ký phương thức.

Với xử lý bất đồng bộ, cần capture context tại nơi gửi tác vụ và restore context khi thực thi. Nếu không, log hoặc span trong worker có thể mất quan hệ với request ban đầu.

Không phải mọi lời gọi nội bộ đều cần một span riêng. Hãy tạo span cho bước có ý nghĩa vận hành, có thể đo hoặc cần chẩn đoán độc lập. Quá nhiều span nhỏ làm trace khó đọc và tăng chi phí.

## 9. Không làm rò rỉ dữ liệu nhạy cảm qua telemetry

Log và trace thường được gửi đến hệ thống tập trung, nơi nhiều nhóm có thể truy cập. Vì vậy, telemetry phải tuân theo phân loại dữ liệu giống như API và storage.

Tránh ghi:

- Access token, API key, password, cookie hoặc connection string.
- Nội dung tài liệu, request body hoặc response body nếu chưa có yêu cầu rõ ràng và cơ chế bảo vệ.
- Dữ liệu cá nhân như email, số điện thoại, địa chỉ hoặc thông tin định danh.
- URL có query string chứa credential hoặc dữ liệu người dùng.
- Exception message nguyên văn nếu message có thể chứa dữ liệu nhạy cảm.

Ưu tiên ghi một mã tương quan không nhạy cảm, loại thao tác, trạng thái và mã lỗi đã chuẩn hóa. Nếu cần liên kết với một bản ghi nghiệp vụ, dùng ID đã được cho phép theo chính sách logging; không dùng ID đó làm metric label.

Đối với backend cụ thể, chỉ ghi thông tin cần để xử lý sự cố. Ví dụ, có thể chuyển lỗi từ SDK thành `StorageUnavailableException` hoặc `StorageTimeoutException`, giữ nguyên cause trong exception nội bộ và kiểm soát dữ liệu được serialize vào log.

## 10. Bảo đảm telemetry không làm hỏng nghiệp vụ

Hệ thống quan sát là thành phần hỗ trợ. Nếu collector tạm thời không khả dụng, việc xuất bản tài liệu hoặc lưu dữ liệu vẫn nên tiếp tục theo chính sách của ứng dụng. Một lỗi khi ghi metric không nên làm thao tác nghiệp vụ thất bại.

Phương thức factory `OperationTelemetry.noop()` đã được khai báo trong interface ở phần trước. No-op scope không thực hiện công việc nào nhưng vẫn cho phép Abstraction dùng cùng một quy trình try-with-resources:

~~~java
import java.util.Objects;

final class SafeOperationTelemetry implements OperationTelemetry {
    private final OperationTelemetry delegate;

    SafeOperationTelemetry(OperationTelemetry delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public OperationScope start(String operation, String component) {
        try {
            OperationScope scope = Objects.requireNonNull(
                    delegate.start(operation, component),
                    "telemetry scope"
            );
            return new SafeScope(scope);
        } catch (RuntimeException telemetryFailure) {
            return NoopOperationScope.INSTANCE;
        }
    }

    private static final class SafeScope implements OperationScope {
        private final OperationScope delegate;

        private SafeScope(OperationScope delegate) {
            this.delegate = delegate;
        }

        @Override
        public void success() {
            safely(delegate::success);
        }

        @Override
        public void failure(Throwable cause) {
            safely(() -> delegate.failure(cause));
        }

        @Override
        public void close() {
            safely(delegate::close);
        }

        private static void safely(Runnable action) {
            try {
                action.run();
            } catch (RuntimeException telemetryFailure) {
                // Không để lỗi telemetry thay đổi kết quả nghiệp vụ.
                // Nếu cần cảnh báo, dùng kênh khẩn cấp độc lập.
            }
        }
    }
}

enum NoopOperationScope implements OperationScope {
    INSTANCE;

    @Override
    public void success() {
    }

    @Override
    public void failure(Throwable cause) {
    }

    @Override
    public void close() {
    }
}
~~~

Trong production, có thể bọc adapter thật bằng một lớp fail-safe. Nếu `start`, `success`, `failure` hoặc `close` của adapter ném RuntimeException, wrapper chuyển sang hành vi no-op và gửi cảnh báo qua một kênh khẩn cấp độc lập nếu có. Không để wrapper tự ghi log vào chính adapter đang lỗi, vì điều đó có thể tạo vòng lặp lỗi.

Một nguyên tắc quan trọng khác là giữ nguyên lỗi nghiệp vụ. Nếu `BlobStore.write()` ném `IOException`, Abstraction ghi nhận thất bại rồi ném lại chính exception đó. Không thay lỗi gốc bằng exception của telemetry và không trả về thành công giả chỉ vì metric đã được ghi.

## 11. Tránh ghi log trùng lặp và đếm sai thao tác

Nếu Abstraction, decorator và ConcreteImplementor đều ghi một log lỗi giống nhau, một sự cố có thể tạo ra nhiều bản ghi trùng lặp và làm khó việc đếm. Hãy phân chia mục đích:

- Abstraction ghi kết quả nghiệp vụ: `document.publish` thất bại.
- Decorator ghi kết quả thao tác nền tảng: `blob.write` thất bại.
- ConcreteImplementor chỉ ghi chi tiết kỹ thuật bổ sung khi cần, chẳng hạn mã lỗi đã lọc từ SDK.

Đối với counter, quyết định rõ mỗi tầng đo điều gì. `document.publish.failure` đếm số lần xuất bản thất bại; `blob.write.failure` đếm số lần ghi backend thất bại. Không cộng hai counter thành một tổng lỗi chung nếu chúng có thể mô tả cùng một lần thất bại ở hai cấp độ.

Retry cũng cần được thể hiện rõ. Nếu một thao tác `document.publish` thử ghi ba lần, có thể có một span nghiệp vụ với ba span con `blob.write`, hoặc một cấu trúc retry span được mô tả rõ. Đừng chỉ tăng counter thành công/thất bại ở mỗi lớp mà không xác định đơn vị đếm.

## 12. Kiểm thử observability mà không phụ thuộc backend thật

Có thể dùng một telemetry giả để kiểm tra Abstraction phát đúng sự kiện mà không cần khởi động collector, cơ sở dữ liệu metrics hoặc hệ thống tracing.

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingTelemetry implements OperationTelemetry {
    private final List<String> events = new ArrayList<>();

    @Override
    public OperationScope start(String operation, String component) {
        events.add("start:" + operation + ":" + component);
        return new OperationScope() {
            @Override
            public void success() {
                events.add("success:" + operation);
            }

            @Override
            public void failure(Throwable cause) {
                events.add("failure:" + operation + ":"
                        + cause.getClass().getSimpleName());
            }

            @Override
            public void close() {
                events.add("close:" + operation);
            }
        };
    }

    List<String> events() {
        return List.copyOf(events);
    }
}
~~~

Các kiểm thử hữu ích:

- Khi xuất bản thành công, có sự kiện bắt đầu và kết thúc thành công.
- Khi backend ném lỗi, scope được đánh dấu thất bại, được đóng và exception gốc vẫn được truyền cho caller.
- Khi thay MemoryBlobStore bằng FileBlobStore, tên sự kiện nghiệp vụ không đổi.
- Khi bọc backend bằng ObservedBlobStore, có thêm sự kiện kỹ thuật `blob.write`.
- Không có document ID, nội dung tài liệu hoặc credential trong metric label.
- Nếu telemetry adapter bị lỗi, thao tác nghiệp vụ vẫn tuân theo chính sách fail-safe.

Ngoài unit test, nên có integration test cho adapter telemetry để xác nhận span được kết thúc, metric được xuất và log có cấu trúc đúng. Những kiểm thử này thuộc adapter cụ thể; không buộc các lớp Abstraction hoặc ConcreteImplementor phải phụ thuộc vào SDK quan sát.

## 13. Checklist triển khai an toàn

Trước khi đưa instrumentation vào một Bridge, hãy kiểm tra:

1. Sự kiện ở Abstraction mô tả hành động nghiệp vụ, không chứa tên backend cụ thể.
2. Sự kiện ở Implementor mô tả thao tác nền tảng với tên ổn định.
3. Logger, meter registry và tracer được giữ sau adapter telemetry.
4. Metric labels dùng tập giá trị hữu hạn; không chứa ID, URL động hoặc nội dung lỗi tự do.
5. Trace context được truyền bằng cơ chế propagation của nền tảng, không bằng cách thêm trace ID vào mọi API.
6. Span và scope được đóng ngay cả khi thao tác thất bại.
7. Exception gốc được giữ nguyên; telemetry failure không thay thế lỗi nghiệp vụ.
8. Logging có cấu trúc, có redaction và không ghi secret hoặc dữ liệu nhạy cảm.
9. Retry và nhiều tầng instrumentation không làm counter bị đếm trùng.
10. Có no-op hoặc fail-safe adapter để ứng dụng tiếp tục hoạt động khi hệ thống quan sát gặp sự cố.
11. Có unit test cho ranh giới Bridge và integration test cho adapter telemetry.
12. Thay ConcreteImplementor không buộc Abstraction hoặc client phải biết tên SDK/backend mới.

Khi logging, metrics và tracing được đặt đúng ranh giới, Bridge vẫn giữ được hai chiều biến thể độc lập. Abstraction phát ra tín hiệu ngữ nghĩa ổn định; Implementor và decorator ghi nhận thao tác kỹ thuật; adapter telemetry chuyển các tín hiệu đó đến công cụ vận hành. Nhờ vậy, nhóm phát triển có thể điều tra độ trễ và lỗi qua nhiều backend mà không làm rò rỉ chi tiết công nghệ vào hợp đồng nghiệp vụ.
