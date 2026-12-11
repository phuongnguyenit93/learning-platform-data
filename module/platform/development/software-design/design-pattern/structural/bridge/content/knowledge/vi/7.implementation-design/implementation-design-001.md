# Xây dựng ConcreteImplementor cho từng backend hoặc công nghệ

Trong mẫu Bridge, **ConcreteImplementor** là lớp hiện thực hợp đồng **Implementor** bằng một backend hoặc công nghệ cụ thể. Nó nhận các yêu cầu ở mức trừu tượng chung, chuyển chúng thành thao tác phù hợp với môi trường đang dùng và trả kết quả theo đúng ngữ nghĩa mà hợp đồng đã quy định.

Ví dụ, một ứng dụng có thể cần lưu báo cáo. Phía abstraction quyết định báo cáo nào cần tạo và nội dung của báo cáo; phía implementation quyết định lưu nội dung đó vào thư mục cục bộ, bộ nhớ tạm, cơ sở dữ liệu hoặc dịch vụ lưu trữ từ xa. Mỗi backend có một ConcreteImplementor riêng nhưng cùng tuân theo một hợp đồng.

Bài học này tập trung vào cách triển khai từng ConcreteImplementor: hiểu hợp đồng, ánh xạ thao tác sang backend, quản lý cấu hình và tài nguyên, chuyển đổi lỗi, bảo đảm hành vi nhất quán và kiểm thử khả năng thay thế.

## 1. Trách nhiệm của ConcreteImplementor

ConcreteImplementor là nơi chi tiết kỹ thuật của backend được phép xuất hiện. Nó có thể sử dụng thư viện, SDK, giao thức, định dạng hoặc API riêng của công nghệ đó. Các chi tiết này được giữ bên trong lớp triển khai để abstraction và các lớp liên quan chỉ làm việc với hợp đồng chung.

Một ConcreteImplementor thường có các trách nhiệm sau:

- **Hiện thực hợp đồng:** cung cấp đầy đủ các phương thức đã khai báo trong Implementor.
- **Chuyển đổi dữ liệu:** ánh xạ kiểu dữ liệu chung sang request, command hoặc định dạng mà backend yêu cầu.
- **Gọi công nghệ cụ thể:** sử dụng file system, JDBC, HTTP client, SDK của nhà cung cấp hoặc một thư viện chuyên dụng.
- **Chuẩn hóa kết quả:** chuyển kết quả riêng của backend thành kiểu kết quả chung trong hợp đồng.
- **Xử lý lỗi tại ranh giới:** chuyển lỗi kỹ thuật thành lỗi ổn định mà phía gọi có thể hiểu.
- **Quản lý tài nguyên:** sử dụng và giải phóng connection, stream, client hoặc handle theo đúng vòng đời.

ConcreteImplementor không nên quyết định chính sách nghiệp vụ thuộc về abstraction. Chẳng hạn, backend lưu trữ không nên tự quyết định báo cáo nào là báo cáo tổng kết hay báo cáo kiểm toán. Nó chỉ nhận một artifact đã được tạo và thực hiện thao tác lưu theo hợp đồng.

## 2. Quy trình xây dựng một ConcreteImplementor

Khi bắt đầu hỗ trợ một backend mới, hãy đi theo các bước sau:

1. **Đọc hợp đồng Implementor.** Xác định phương thức, kiểu đầu vào, kiểu kết quả, điều kiện hợp lệ, quy tắc lỗi và yêu cầu về thứ tự hoặc tính đồng bộ.
2. **Đọc tài liệu backend.** Xác định API cần gọi, kiểu dữ liệu riêng, giới hạn kích thước, cách xác thực, timeout, retry và vòng đời tài nguyên.
3. **Lập bảng ánh xạ.** Với mỗi thao tác trong hợp đồng, chỉ rõ lời gọi backend tương ứng, phép chuyển đổi dữ liệu và cách chuyển kết quả.
4. **Đặt cấu hình ở constructor hoặc dependency.** Truyền endpoint, thư mục, client, credential provider hoặc chính sách timeout từ nơi khởi tạo.
5. **Hiện thực và kiểm tra dữ liệu.** Kiểm tra điều kiện đầu vào thuộc trách nhiệm của implementation và chuyển dữ liệu sang backend.
6. **Chuẩn hóa kết quả và lỗi.** Không để abstraction phải hiểu exception hoặc response riêng của backend.
7. **Kiểm thử hợp đồng.** Chạy cùng các kỳ vọng trên từng ConcreteImplementor để xác nhận chúng có thể thay thế nhau.

Một bảng ánh xạ giúp phát hiện sớm những chỗ backend không hỗ trợ đúng hợp đồng:

| Thành phần hợp đồng | Backend file system | Backend lưu trong bộ nhớ |
|---|---|---|
| Nhận artifact | Nhận Artifact | Nhận Artifact |
| Ghi nội dung | Files.writeString(...) | Map.put(...) |
| Địa chỉ kết quả | URI của đường dẫn file | URI logic của mục trong bộ nhớ |
| Lỗi kỹ thuật | IOException | Lỗi runtime nếu có |
| Vòng đời | File do ứng dụng quản lý | Dữ liệu tồn tại theo vòng đời đối tượng |

Hai backend có cơ chế rất khác nhau, nhưng cùng phải đáp ứng ngữ nghĩa chung của ArtifactSink.

## 3. Sơ đồ kết nối

Ví dụ sử dụng hai biến thể báo cáo và hai backend lưu trữ:

~~~mermaid
classDiagram
    class Report {
        -ArtifactSink sink
        +publish()
        #createArtifact()
    }
    class SummaryReport
    class AuditReport
    class ArtifactSink {
        <<interface>>
        +publish(Artifact) PublishReceipt
    }
    class LocalFileArtifactSink
    class MemoryArtifactSink
    Report --> ArtifactSink : ủy quyền
    SummaryReport --|> Report
    AuditReport --|> Report
    LocalFileArtifactSink ..|> ArtifactSink
    MemoryArtifactSink ..|> ArtifactSink
~~~

SummaryReport và AuditReport xác định nội dung cần tạo. LocalFileArtifactSink và MemoryArtifactSink xác định nơi lưu. Report chỉ giữ tham chiếu đến ArtifactSink, nên có thể kết hợp hai chiều mà không cần tạo các lớp như SummaryReportToFile hoặc AuditReportToMemory.

## 4. Ví dụ Java: triển khai backend file và memory

Hợp đồng trong ví dụ nhận một Artifact bất biến và trả về PublishReceipt. Hai ConcreteImplementor dùng cùng kiểu dữ liệu nhưng thực hiện thao tác bằng cơ chế khác nhau.

Mã minh họa dùng record và Path.of, nên cần Java 16 trở lên; Files.writeString có từ Java 11.

~~~java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

record Artifact(String name, String content) {
    Artifact {
        Objects.requireNonNull(name, "name");
        Objects.requireNonNull(content, "content");

        // Tên file chỉ gồm ký tự an toàn, không chứa đường dẫn.
        if (!name.matches("[A-Za-z0-9][A-Za-z0-9._-]*")) {
            throw new IllegalArgumentException("Invalid artifact name");
        }
    }
}

record PublishReceipt(URI location, Instant publishedAt) {
    PublishReceipt {
        Objects.requireNonNull(location, "location");
        Objects.requireNonNull(publishedAt, "publishedAt");
    }
}

final class ArtifactPublishException extends RuntimeException {
    ArtifactPublishException(String message, Throwable cause) {
        super(message, cause);
    }
}

// Implementor: hợp đồng lưu artifact.
interface ArtifactSink {
    PublishReceipt publish(Artifact artifact);
}

// ConcreteImplementor: lưu nội dung vào thư mục trên máy.
final class LocalFileArtifactSink implements ArtifactSink {
    private final Path directory;

    LocalFileArtifactSink(Path directory) {
        this.directory = Objects.requireNonNull(directory, "directory")
                .toAbsolutePath()
                .normalize();
    }

    @Override
    public PublishReceipt publish(Artifact artifact) {
        Objects.requireNonNull(artifact, "artifact");
        Path target = directory.resolve(artifact.name()).normalize();

        // Kiểm tra đường dẫn đã chuẩn hóa như một lớp bảo vệ bổ sung.
        if (!target.startsWith(directory)) {
            throw new IllegalArgumentException("Artifact path is outside directory");
        }

        try {
            Files.createDirectories(directory);
            Files.writeString(
                    target,
                    artifact.content(),
                    StandardCharsets.UTF_8,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.TRUNCATE_EXISTING,
                    StandardOpenOption.WRITE
            );
            return new PublishReceipt(target.toUri(), Instant.now());
        } catch (IOException exception) {
            throw new ArtifactPublishException(
                    "Could not publish artifact: " + artifact.name(),
                    exception
            );
        }
    }
}

// ConcreteImplementor: lưu nội dung trong bộ nhớ của tiến trình.
final class MemoryArtifactSink implements ArtifactSink {
    private final ConcurrentMap<String, Artifact> artifacts =
            new ConcurrentHashMap<>();

    @Override
    public PublishReceipt publish(Artifact artifact) {
        Objects.requireNonNull(artifact, "artifact");
        artifacts.put(artifact.name(), artifact);
        return new PublishReceipt(
                URI.create("memory://artifacts/" + artifact.name()),
                Instant.now()
        );
    }

    public Optional<Artifact> find(String name) {
        return Optional.ofNullable(artifacts.get(name));
    }
}

// Abstraction: tạo artifact rồi ủy quyền thao tác lưu.
abstract class Report {
    private final ArtifactSink sink;

    protected Report(ArtifactSink sink) {
        this.sink = Objects.requireNonNull(sink, "sink");
    }

    protected abstract Artifact createArtifact();

    public final PublishReceipt publish() {
        return sink.publish(createArtifact());
    }
}

final class SummaryReport extends Report {
    private final String name;
    private final String title;
    private final String summary;

    SummaryReport(
            ArtifactSink sink,
            String name,
            String title,
            String summary
    ) {
        super(sink);
        this.name = Objects.requireNonNull(name, "name");
        this.title = Objects.requireNonNull(title, "title");
        this.summary = Objects.requireNonNull(summary, "summary");
    }

    @Override
    protected Artifact createArtifact() {
        String content = "# " + title + "\n\n" + summary + "\n";
        return new Artifact(name, content);
    }
}

final class AuditReport extends Report {
    private final String name;
    private final List<String> events;

    AuditReport(ArtifactSink sink, String name, List<String> events) {
        super(sink);
        this.name = Objects.requireNonNull(name, "name");
        this.events = List.copyOf(events);
    }

    @Override
    protected Artifact createArtifact() {
        StringBuilder content = new StringBuilder("# Audit log\n\n");
        for (String event : events) {
            content.append("- ").append(event).append("\n");
        }
        return new Artifact(name, content.toString());
    }
}

public class ConcreteImplementorDemo {
    public static void main(String[] args) {
        ArtifactSink fileBackend =
                new LocalFileArtifactSink(Path.of("out", "reports"));
        ArtifactSink memoryBackend = new MemoryArtifactSink();

        // Cùng một biến thể abstraction có thể dùng hai backend.
        Report summaryOnDisk = new SummaryReport(
                fileBackend,
                "summary.md",
                "Weekly summary",
                "Doanh thu và số lượng đơn hàng đã tăng."
        );
        Report summaryInMemory = new SummaryReport(
                memoryBackend,
                "summary.md",
                "Weekly summary",
                "Doanh thu và số lượng đơn hàng đã tăng."
        );

        // Một biến thể abstraction khác cũng dùng được backend chung.
        Report auditInMemory = new AuditReport(
                memoryBackend,
                "audit.md",
                List.of("User signed in", "Report was generated")
        );

        System.out.println(summaryOnDisk.publish().location());
        System.out.println(summaryInMemory.publish().location());
        System.out.println(auditInMemory.publish().location());
    }
}
~~~

### ConcreteImplementor file thực hiện những gì?

LocalFileArtifactSink nhận Path ở constructor và chuẩn hóa nó thành đường dẫn tuyệt đối. Khi publish() được gọi, lớp tạo thư mục nếu cần, ghi nội dung UTF-8 và trả về URI của file. Nó dùng Files.writeString, vì vậy chi tiết file system được giữ trong lớp này.

Tên artifact được kiểm tra trong value object Artifact. LocalFileArtifactSink còn chuẩn hóa đường dẫn đích và xác nhận nó nằm dưới thư mục đã cấu hình. Kiểm tra đường dẫn này là lớp bảo vệ bổ sung cho quy tắc tên file đơn giản trong ví dụ.

MemoryArtifactSink sử dụng ConcurrentHashMap để lưu artifact theo tên. Nó trả về URI logic bắt đầu bằng memory: và cung cấp find() như một thao tác tiện ích riêng cho nơi kiểm thử hoặc nơi quản lý bộ nhớ. find() không nằm trong ArtifactSink, vì abstraction chung chỉ cần khả năng xuất bản artifact.

Hai implementation có thể khác nhau về cách lưu, thời gian tồn tại và URI kết quả. Cả hai đều ghi đè nội dung cũ nếu publish một artifact có cùng tên. Chúng vẫn tuân thủ hợp đồng: khi publish() trả về thành công, artifact đã được tiếp nhận theo ngữ nghĩa mà mỗi backend cam kết.

### Phân biệt vai trò trong ví dụ

| Thành phần | Vai trò | Trách nhiệm |
|---|---|---|
| Report | Abstraction | Giữ ArtifactSink và ủy quyền việc lưu |
| SummaryReport, AuditReport | RefinedAbstraction | Tạo nội dung báo cáo theo mục đích |
| ArtifactSink | Implementor | Khai báo thao tác publish |
| LocalFileArtifactSink | ConcreteImplementor | Ghi artifact xuống file system |
| MemoryArtifactSink | ConcreteImplementor | Lưu artifact trong bộ nhớ |

Nếu thêm DatabaseArtifactSink hoặc CloudArtifactSink, các lớp đó cũng thực hiện ArtifactSink. Report, SummaryReport và AuditReport không cần biết backend mới được xây dựng bằng JDBC hay SDK của nhà cung cấp.

## 5. Đặt cấu hình và dependency ở đúng nơi

ConcreteImplementor thường cần cấu hình riêng. Ví dụ:

| Backend | Cấu hình hoặc dependency thường cần |
|---|---|
| File system | Thư mục gốc, quy tắc ghi đè, quyền truy cập |
| Database | DataSource, transaction policy, timeout |
| HTTP service | Base URI, HTTP client, timeout, retry policy |
| Cloud object storage | Bucket/container, client SDK, credential provider, region |
| Message broker | Broker endpoint, client, topic hoặc queue |
| Memory | Giới hạn dung lượng, chính sách hết hạn nếu cần |

Hãy truyền các dependency này qua constructor hoặc cơ chế dependency injection. Composition root của ứng dụng chịu trách nhiệm đọc cấu hình môi trường, tạo client và lắp ráp đối tượng.

Ví dụ, LocalFileArtifactSink nhận Path thay vì tự đọc một biến môi trường bên trong publish(). Khi đó, lớp triển khai dễ kiểm thử với thư mục tạm và không phải biết cấu hình ứng dụng đến từ file, environment variable hay secret manager.

Với backend dùng credential, không đặt access key hoặc mật khẩu trực tiếp trong source code hay trong một kiểu dữ liệu công khai của hợp đồng. Truyền credential provider hoặc client đã cấu hình từ tầng khởi tạo. Abstraction không cần nhận thông tin xác thực vì đó là chi tiết của backend.

## 6. Quản lý tài nguyên và vòng đời

Một ConcreteImplementor có thể sử dụng tài nguyên cần đóng hoặc giải phóng, chẳng hạn stream, connection, response body hoặc client.

Hãy quyết định rõ tài nguyên thuộc về ai:

- **Tài nguyên theo từng lời gọi:** mở trong phương thức và đóng bằng try-with-resources. Ví dụ, một InputStream chỉ dùng trong một lần đọc.
- **Tài nguyên dùng chung trong vòng đời implementation:** được tạo khi khởi tạo ConcreteImplementor và đóng khi ứng dụng kết thúc hoặc khi container quản lý dependency đóng.
- **Tài nguyên do caller sở hữu:** hợp đồng phải ghi rõ caller chịu trách nhiệm đóng và implementation không được tự ý đóng.

Không tạo một HTTP client hoặc database connection mới cho mọi thao tác nếu thư viện được thiết kế để tái sử dụng. Ngược lại, không giữ một response body hoặc file stream mở sau khi đã hoàn tất nếu không có quy tắc sở hữu rõ ràng.

Chỉ thêm close() vào Implementor khi việc đóng tài nguyên là một phần vòng đời chung mà client cần điều khiển. Nếu mỗi implementation tự quản lý tài nguyên qua container hoặc một dependency được chia sẻ, thêm close() không cần thiết có thể làm hợp đồng phức tạp và gây nhầm lẫn quyền sở hữu.

## 7. Chuẩn hóa lỗi và hành vi backend

Backend thường có cách báo lỗi riêng. File system ném IOException; JDBC có SQLException; HTTP client có thể ném lỗi kết nối hoặc timeout; SDK của nhà cung cấp có thể trả mã lỗi riêng.

ConcreteImplementor cần chuyển lỗi ở ranh giới để caller xử lý theo hợp đồng chung:

- Lỗi đầu vào không hợp lệ nên được phát hiện trước khi gọi backend.
- Lỗi kỹ thuật có thể được chuyển thành exception ổn định như ArtifactPublishException, đồng thời giữ nguyên nguyên nhân gốc để ghi log hoặc chẩn đoán.
- Lỗi nghiệp vụ dự kiến có thể được biểu diễn bằng kiểu kết quả nếu hợp đồng đã định nghĩa nhánh thất bại.
- Không nuốt lỗi rồi trả một receipt thành công giả.
- Không buộc abstraction bắt các exception riêng của từng SDK hoặc thư viện.

Ngoài loại exception, hãy giữ ngữ nghĩa các thao tác nhất quán. Ví dụ, nếu ghi đè artifact cùng tên thì cả file backend và memory backend đều phải có hành vi được mô tả rõ. Nếu một backend từ chối ghi đè còn backend kia âm thầm thay thế dữ liệu, caller sẽ quan sát hai hành vi khác nhau dù cùng gọi publish().

Những khác biệt không thể đồng nhất cần được thể hiện trong hợp đồng hoặc cấu hình rõ ràng. Ví dụ, ghi vào file có thể tồn tại sau khi tiến trình kết thúc, còn memory backend mất dữ liệu khi đối tượng bị giải phóng. Đây là khác biệt về độ bền dữ liệu mà caller cần biết khi lựa chọn backend.

## 8. Khi backend có API không khớp với Implementor

Một công nghệ có thể cung cấp API khác với hợp đồng chung. ConcreteImplementor chịu trách nhiệm chuyển đổi:

1. Chuyển kiểu dữ liệu chung thành request hoặc command của backend.
2. Gọi API hoặc SDK phù hợp.
3. Đọc response và chuyển nó thành kiểu kết quả chung.
4. Chuyển lỗi riêng thành lỗi theo hợp đồng.

Ví dụ, CloudArtifactSink có thể nhận Artifact, tạo request upload với tên object, content type và nội dung, gọi SDK lưu trữ đám mây, sau đó chuyển object key hoặc URL thành PublishReceipt. Các kiểu request/response của SDK chỉ xuất hiện bên trong CloudArtifactSink.

Nếu API của thư viện quá khác biệt, ConcreteImplementor có thể dùng một lớp chuyển đổi nội bộ để thích nghi với API đó. Đây là nơi Adapter có thể được sử dụng bên trong một ConcreteImplementor. Bridge vẫn là cấu trúc tổng thể tách hai chiều biến thể; Adapter giải quyết sự không tương thích của một giao diện cụ thể.

Không nên để abstraction tạo request của SDK rồi truyền trực tiếp cho Implementor. Làm vậy khiến abstraction biết công nghệ của backend và làm mất khả năng thay thế độc lập.

## 9. Kiểm thử ConcreteImplementor

Mỗi implementation cần được kiểm tra ở hai mức:

**Kiểm thử hợp đồng chung:** dùng cùng dữ liệu và kỳ vọng để xác nhận tất cả implementation tuân theo ngữ nghĩa ArtifactSink.

- Khi publish một artifact hợp lệ, implementation trả receipt hợp lệ.
- Tên và nội dung được xử lý đúng theo quy tắc ghi đè đã công bố.
- Đầu vào không hợp lệ được từ chối nhất quán.
- Lỗi kỹ thuật không bị che giấu như thành công.
- Implementation không sửa dữ liệu đầu vào.

**Kiểm thử riêng backend:** xác nhận chi tiết công nghệ được ánh xạ chính xác.

- File backend ghi đúng UTF-8 vào thư mục tạm và tạo thư mục khi cần.
- File backend không ghi ra ngoài thư mục gốc đã cấu hình.
- Memory backend có thể tìm lại artifact đã lưu và dữ liệu tồn tại đúng vòng đời của đối tượng.
- Backend HTTP hoặc cloud có thể kiểm tra request, timeout, retry và ánh xạ mã lỗi bằng mock client hoặc môi trường tích hợp.

Một test hợp đồng không thể thay thế kiểm thử tích hợp backend. Nó xác nhận ngữ nghĩa chung; kiểm thử riêng xác nhận việc gọi công nghệ thật được thực hiện đúng.

## 10. Những sai lầm thường gặp

**Đưa logic nghiệp vụ vào ConcreteImplementor.** Backend lưu trữ không nên quyết định cách tạo báo cáo hay lọc nội dung. Những hành vi đó thuộc về abstraction hoặc tầng nghiệp vụ.

**Để abstraction gọi API của SDK.** Nếu abstraction phải tạo UploadRequest hoặc đọc ProviderResponse, chi tiết công nghệ đã rò rỉ qua ranh giới Implementor.

**Tạo một ConcreteImplementor chỉ để đổi tên lớp.** Một lớp triển khai cần có trách nhiệm ánh xạ thực sự đến backend, bao gồm cấu hình, kết quả, lỗi hoặc vòng đời. Nếu không có khác biệt về hành vi, có thể chưa cần thêm implementation riêng.

**Lặp lại chính sách retry ở nhiều tầng.** Nếu cả abstraction, ConcreteImplementor và HTTP client đều tự retry, số lần gọi có thể nhân lên ngoài dự kiến. Chọn một tầng sở hữu chính sách retry và làm rõ timeout tổng thể.

**Bỏ qua khác biệt về độ bền hoặc tính nhất quán.** Memory backend và file backend không có cùng đặc tính tồn tại dữ liệu. Hãy mô tả khác biệt mà client cần cân nhắc khi cấu hình hoặc chọn implementation.

**Đóng tài nguyên không thuộc quyền sở hữu.** Đóng một client được chia sẻ có thể làm hỏng các đối tượng khác. Ngược lại, không đóng stream hoặc response body do implementation mở sẽ gây rò rỉ tài nguyên.

## 11. Checklist trước khi thêm backend mới

Trước khi đưa ConcreteImplementor vào ứng dụng, hãy xác nhận:

1. Lớp thực hiện đầy đủ hợp đồng Implementor và giữ đúng ngữ nghĩa từng thao tác.
2. Mọi kiểu request, response và exception riêng của backend được giữ bên trong lớp triển khai.
3. Cấu hình và dependency được truyền từ nơi khởi tạo, không hard-code trong thao tác.
4. Dữ liệu đầu vào được kiểm tra và chuyển đổi đúng trước khi gọi backend.
5. Kết quả backend được chuẩn hóa thành kiểu chung.
6. Lỗi được chuyển theo quy tắc chung và vẫn giữ thông tin nguyên nhân để chẩn đoán.
7. Tài nguyên được tạo, tái sử dụng và giải phóng theo vòng đời rõ ràng.
8. Chính sách ghi đè, retry, timeout, tính nhất quán và độ bền dữ liệu đã được xác định.
9. Kiểm thử hợp đồng và kiểm thử riêng backend đều đạt.
10. Có thể kết hợp backend mới với các biến thể abstraction hiện có mà không sửa các lớp đó.

Khi một ConcreteImplementor đáp ứng các điều kiện này, nó đóng vai trò một đầu nối ổn định giữa hợp đồng chung và công nghệ cụ thể. Ta có thể bổ sung hoặc thay backend bằng cách lắp ráp một implementation khác, trong khi các biến thể abstraction tiếp tục làm việc thông qua cùng một Implementor.
