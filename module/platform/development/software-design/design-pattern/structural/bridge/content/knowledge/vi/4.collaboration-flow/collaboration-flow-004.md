# Giữ chi tiết backend phía sau hợp đồng triển khai

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Mô tả luồng cộng tác giữa Abstraction, Implementor và Concrete Implementor trong Bridge.
- Giải thích cách lời gọi nghiệp vụ được chuyển tiếp đến backend thông qua một hợp đồng ổn định.
- Thiết kế hợp đồng triển khai đủ rõ cho abstraction nhưng không để lộ SDK, giao thức, cấu hình hoặc kiểu lỗi riêng của backend.
- Thay backend mà không sửa các lớp abstraction đang sử dụng hợp đồng.
- Nhận diện dấu hiệu cho thấy chi tiết backend đã rò rỉ qua ranh giới Bridge.

## Vì sao cần giữ backend phía sau hợp đồng?

Trong một hệ thống có nhiều backend, phần nghiệp vụ thường cần thực hiện cùng một mục tiêu dù cơ chế bên dưới khác nhau. Ví dụ, ứng dụng xuất tài liệu có thể lưu kết quả vào hệ thống tệp cục bộ, dịch vụ lưu trữ đối tượng trên đám mây hoặc một kho tài liệu nội bộ.

Nếu lớp nghiệp vụ gọi trực tiếp API của từng backend, nó phải biết nhiều chi tiết như cách tạo request, tên bucket, đường dẫn, thông tin xác thực, mã lỗi và quy tắc retry. Khi đổi nhà cung cấp hoặc thêm backend, mã nghiệp vụ có thể phải sửa theo. Những phụ thuộc này khiến hai phần thay đổi cùng nhau và làm mất lợi ích tách biệt của Bridge.

Bridge đặt một hợp đồng Implementor giữa abstraction và backend. Abstraction chỉ yêu cầu một thao tác ở mức phù hợp với trách nhiệm của nó. Concrete Implementor nhận lời gọi đó rồi chuyển thành thao tác cụ thể của backend. Chi tiết kỹ thuật được giữ bên trong lớp triển khai.

Ví dụ, `DocumentPublisher` chỉ cần yêu cầu `DocumentStore` lưu một tài liệu với khóa và nội dung. Nó không cần biết tài liệu được ghi vào thư mục nào, được gửi bằng SDK nào hay được lưu ở vùng máy chủ nào.

## Các vai trò trong luồng cộng tác

| Thành phần | Trách nhiệm trong luồng |
|---|---|
| Client | Tạo hoặc nhận một Abstraction và gọi chức năng nghiệp vụ. |
| Abstraction | Điều phối hành vi mức cao, giữ tham chiếu đến Implementor và ủy quyền thao tác cần thiết. |
| Refined Abstraction | Bổ sung biến thể nghiệp vụ nhưng tiếp tục dùng hợp đồng Implementor. |
| Implementor | Khai báo các thao tác mà abstraction cần; không mô tả API riêng của một nhà cung cấp. |
| Concrete Implementor | Chuyển lời gọi hợp đồng thành thao tác backend và xử lý chi tiết kỹ thuật tương ứng. |
| Backend | Thực hiện công việc thực tế, chẳng hạn ghi tệp hoặc gửi yêu cầu đến dịch vụ lưu trữ. |

Luồng phụ thuộc được tổ chức theo hướng sau:

```mermaid
flowchart TD
    Client[Client] --> A[Abstraction]
    A --> I[Implementor contract]
    I -. implemented by .-> C1[Concrete Implementor A]
    I -. implemented by .-> C2[Concrete Implementor B]
    C1 --> B1[Backend A]
    C2 --> B2[Backend B]
```

Abstraction biết hợp đồng Implementor. Nó không cần biết lớp Concrete Implementor cụ thể hoặc backend phía sau. Concrete Implementor phụ thuộc vào API kỹ thuật của backend và chịu trách nhiệm chuyển đổi giữa hai thế giới đó.

## Trình tự một lời gọi đi qua Bridge

Giả sử người dùng yêu cầu xuất một tài liệu Markdown lên kho lưu trữ đám mây. Luồng xử lý diễn ra như sau:

1. Client gọi `publish(document)` trên một đối tượng `MarkdownPublisher`.
2. `MarkdownPublisher` tạo nội dung Markdown từ dữ liệu tài liệu.
3. Abstraction gọi `save(key, content)` qua tham chiếu `DocumentStore`.
4. Java chọn phương thức của Concrete Implementor được gắn vào đối tượng, chẳng hạn `S3DocumentStore`.
5. Concrete Implementor chuyển khóa và nội dung thành request theo API của dịch vụ lưu trữ, rồi gửi request.
6. Concrete Implementor xử lý phản hồi, chuyển lỗi kỹ thuật thành lỗi theo hợp đồng nếu cần, sau đó trả kết quả về cho abstraction.
7. Abstraction tiếp tục hoặc kết thúc luồng nghiệp vụ mà không cần biết request backend được tạo như thế nào.

```mermaid
sequenceDiagram
    actor Client
    participant Publisher as MarkdownPublisher
    participant Contract as DocumentStore
    participant Concrete as S3DocumentStore
    participant SDK as Storage SDK
    Client->>Publisher: publish(document)
    Publisher->>Publisher: render(document)
    Publisher->>Contract: save(key, content)
    Note over Publisher,Contract: Lời gọi được thực hiện qua kiểu interface
    Contract->>Concrete: dispatch save(key, content)
    Concrete->>SDK: putObject(bucket, key, body)
    SDK-->>Concrete: response hoặc lỗi SDK
    Concrete-->>Publisher: hoàn tất hoặc StoreException
    Publisher-->>Client: kết quả nghiệp vụ
```

Trong mã Java, `DocumentStore` là kiểu tham chiếu mà Abstraction nhìn thấy. Đối tượng thực tế có thể là `S3DocumentStore` hoặc `FileDocumentStore`. Cơ chế dispatch động chọn đúng phần triển khai tại thời điểm chạy.

## Ví dụ Java: xuất tài liệu và thay backend lưu trữ

Trong ví dụ này, chiều abstraction là định dạng tài liệu. Chiều implementation là nơi lưu trữ. Hợp đồng `DocumentStore` chỉ khai báo thao tác lưu chung. Mỗi Concrete Implementor tự xử lý chi tiết backend của mình.

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Objects;

final class Document {
    private final String id;
    private final String title;
    private final String body;

    Document(String id, String title, String body) {
        this.id = Objects.requireNonNull(id);
        this.title = Objects.requireNonNull(title);
        this.body = Objects.requireNonNull(body);
    }

    String id() { return id; }
    String title() { return title; }
    String body() { return body; }
}

final class StoreException extends RuntimeException {
    StoreException(String message, Throwable cause) {
        super(message, cause);
    }
}

// Implementor: hợp đồng không phụ thuộc API của nhà cung cấp.
interface DocumentStore {
    void save(String key, byte[] content);
}

// Abstraction: chỉ làm việc với DocumentStore.
abstract class DocumentPublisher {
    private final DocumentStore store;

    protected DocumentPublisher(DocumentStore store) {
        this.store = Objects.requireNonNull(store);
    }

    public final void publish(Document document) {
        byte[] content = render(document);
        store.save(document.id() + extension(), content);
    }

    protected abstract byte[] render(Document document);
    protected abstract String extension();
}

// Refined Abstraction: biến thể nghiệp vụ về định dạng.
final class MarkdownPublisher extends DocumentPublisher {
    MarkdownPublisher(DocumentStore store) {
        super(store);
    }

    @Override
    protected byte[] render(Document document) {
        String text = "# " + document.title() + "\n\n" + document.body();
        return text.getBytes(StandardCharsets.UTF_8);
    }

    @Override
    protected String extension() {
        return ".md";
    }
}

final class HtmlPublisher extends DocumentPublisher {
    HtmlPublisher(DocumentStore store) {
        super(store);
    }

    @Override
    protected byte[] render(Document document) {
        String html = "<h1>" + escape(document.title()) + "</h1>"
                + "<p>" + escape(document.body()) + "</p>";
        return html.getBytes(StandardCharsets.UTF_8);
    }

    private String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }

    @Override
    protected String extension() {
        return ".html";
    }
}

// Concrete Implementor: chi tiết hệ thống tệp chỉ nằm ở đây.
final class FileDocumentStore implements DocumentStore {
    private final Path root;

    FileDocumentStore(Path root) {
        this.root = root.toAbsolutePath().normalize();
    }

    @Override
    public void save(String key, byte[] content) {
        Path target = root.resolve(key).normalize();
        if (!target.startsWith(root) || target.equals(root)) {
            throw new IllegalArgumentException("Khóa lưu trữ không hợp lệ");
        }

        try {
            Files.createDirectories(target.getParent());
            Files.write(target, content);
        } catch (IOException ex) {
            throw new StoreException("Không thể lưu tài liệu vào hệ thống tệp", ex);
        }
    }
}

// Giao diện kỹ thuật nội bộ của ví dụ; ứng dụng thực tế có thể dùng SDK nhà cung cấp.
interface S3Client {
    void putObject(String bucket, String key, byte[] body);
}

final class S3Exception extends RuntimeException {
    S3Exception(String message, Throwable cause) {
        super(message, cause);
    }
}

// Concrete Implementor: API và cấu hình S3 được giữ trong lớp này.
final class S3DocumentStore implements DocumentStore {
    private final S3Client client;
    private final String bucket;

    S3DocumentStore(S3Client client, String bucket) {
        this.client = Objects.requireNonNull(client);
        this.bucket = Objects.requireNonNull(bucket);
    }

    @Override
    public void save(String key, byte[] content) {
        try {
            client.putObject(bucket, key, content);
        } catch (S3Exception ex) {
            throw new StoreException("Không thể lưu tài liệu vào object storage", ex);
        }
    }
}
```

Các quan hệ trong ví dụ:

- `DocumentPublisher` là Abstraction. Nó giữ một `DocumentStore` và gọi `save` sau khi tạo nội dung.
- `MarkdownPublisher` và `HtmlPublisher` là Refined Abstraction. Chúng quyết định cách biểu diễn tài liệu.
- `DocumentStore` là Implementor. Hợp đồng chỉ mô tả hành động lưu nội dung theo khóa.
- `FileDocumentStore` và `S3DocumentStore` là Concrete Implementor. Mỗi lớp biết chi tiết backend tương ứng.
- `S3Client`, bucket và cách gọi `putObject` không xuất hiện trong `DocumentPublisher` hoặc `DocumentStore`.

### Ghép các biến thể tại composition root

Client hoặc composition root quyết định dùng backend nào khi tạo đối tượng. Ví dụ dưới đây là đoạn wiring minh họa; `s3Client` được khởi tạo bằng cấu hình và SDK của ứng dụng:

```java
Document document = new Document(
        "guide-001",
        "Hướng dẫn Bridge",
        "Nội dung tài liệu..."
);

DocumentStore cloudStore = new S3DocumentStore(s3Client, "published-documents");
DocumentPublisher cloudPublisher = new MarkdownPublisher(cloudStore);
cloudPublisher.publish(document);

DocumentStore localStore = new FileDocumentStore(Paths.get("output"));
DocumentPublisher localPublisher = new MarkdownPublisher(localStore);
localPublisher.publish(document);

DocumentPublisher htmlPublisher = new HtmlPublisher(cloudStore);
htmlPublisher.publish(document);
```

Ba cấu hình cho thấy hai chiều được ghép độc lập: cùng `MarkdownPublisher` có thể dùng kho đám mây hoặc hệ thống tệp; cùng `cloudStore` có thể nhận tài liệu Markdown hoặc HTML. Khi thêm backend mới, ta tạo một lớp cài đặt `DocumentStore`. Khi thêm định dạng mới, ta tạo một lớp con của `DocumentPublisher`. Các lớp hiện có ở chiều còn lại không phải biết chi tiết mới.

## Thiết kế hợp đồng triển khai như một ranh giới

Hợp đồng Implementor là ranh giới kiến trúc. Nếu hợp đồng được thiết kế đúng, abstraction có đủ khả năng yêu cầu công việc cần thiết nhưng không bị buộc vào một công nghệ cụ thể.

### Đưa vào hợp đồng điều gì?

Chỉ đưa vào những thao tác và dữ liệu mà abstraction thực sự cần để hoàn thành trách nhiệm của nó. Với ví dụ lưu tài liệu, `save(key, content)` có thể đủ. Nếu nghiệp vụ cần xác nhận vị trí lưu hoặc đọc lại tài liệu, hợp đồng có thể bổ sung các thao tác tương ứng với ngữ nghĩa ổn định, chẳng hạn `find(key)` hoặc trả về một `StoredDocument` trung lập với backend.

Một hợp đồng tốt có các đặc điểm:

- **Ngữ nghĩa rõ ràng:** tên thao tác và tham số mô tả điều abstraction muốn đạt được, không mô tả cách một nhà cung cấp thực hiện.
- **Kiểu dữ liệu trung lập:** dùng kiểu của miền ứng dụng hoặc kiểu phổ biến của ngôn ngữ; tránh kiểu request/response riêng của SDK.
- **Lỗi có ý nghĩa chung:** chuyển lỗi kỹ thuật thành lỗi hợp đồng có thể hiểu và xử lý ở tầng gọi.
- **Phạm vi vừa đủ:** không gom nhiều khả năng không liên quan vào một interface lớn chỉ để mọi backend phải cài đặt.
- **Có thể kiểm thử độc lập:** có thể tạo một fake hoặc in-memory implementation để kiểm tra abstraction mà không cần kết nối backend thật.

### Những chi tiết nên giữ bên trong Concrete Implementor

| Chi tiết backend | Nơi xử lý phù hợp |
|---|---|
| SDK client, request builder và response SDK | Concrete Implementor |
| Bucket, region, endpoint, đường dẫn gốc và cấu hình kết nối | Concrete Implementor hoặc cấu hình được inject vào nó |
| Mã lỗi riêng của nhà cung cấp và exception SDK | Concrete Implementor, sau đó ánh xạ sang lỗi hợp đồng |
| Retry, timeout và chuyển đổi giao thức | Concrete Implementor hoặc thành phần hạ tầng nội bộ của nó |
| Quy tắc nghiệp vụ như tài liệu nào được phép xuất | Abstraction hoặc tầng nghiệp vụ phù hợp |
| Chọn backend nào cho một trường hợp sử dụng | Composition root, factory hoặc cấu hình ứng dụng |

Không nên truyền một `S3PutObjectRequest`, `Connection`, `HttpRequest` hay đối tượng SDK tương tự qua hợp đồng rồi để Abstraction tự điền thuộc tính. Làm như vậy khiến tên interface có vẻ trung lập nhưng kiểu dữ liệu vẫn khóa abstraction vào backend cụ thể.

## Xử lý lỗi mà không làm rò rỉ backend

Backend thường có hệ thống lỗi khác nhau. Một dịch vụ đám mây có thể trả mã lỗi riêng cho xác thực, giới hạn tốc độ hoặc bucket không tồn tại; hệ thống tệp có thể phát sinh `IOException`; một API nội bộ có thể trả mã trạng thái HTTP. Abstraction không nên phải biết tất cả các kiểu lỗi này.

Concrete Implementor nên ánh xạ lỗi kỹ thuật sang một tập lỗi có ngữ nghĩa phù hợp với hợp đồng. Ví dụ, `StoreException` có thể đại diện cho lỗi lưu trữ nói chung và giữ exception gốc làm `cause` để phục vụ log hoặc chẩn đoán. Nếu tầng nghiệp vụ cần phân biệt các tình huống có ý nghĩa như không tìm thấy tài liệu, không đủ quyền hoặc tạm thời không khả dụng, hãy định nghĩa các loại lỗi hợp đồng tương ứng thay vì trả nguyên mã lỗi nhà cung cấp.

Ranh giới này cũng giúp đặt chính sách đúng chỗ:

- Retry do lỗi tạm thời của giao thức có thể nằm trong Concrete Implementor hoặc một thành phần hạ tầng mà nó sử dụng.
- Quyết định có thử lại toàn bộ nghiệp vụ, thông báo cho người dùng hay hủy quy trình thuộc tầng điều phối hoặc nghiệp vụ.
- Không retry một cách mù quáng với thao tác không idempotent. Nếu cần retry an toàn, hợp đồng phải có đủ thông tin như khóa idempotency hoặc định danh thao tác để các triển khai có thể thực hiện cùng ngữ nghĩa.

## Dấu hiệu backend đang rò rỉ qua Bridge

Hãy xem lại ranh giới nếu xuất hiện một trong các dấu hiệu sau:

- Abstraction import package của SDK hoặc phải khai báo exception riêng của nhà cung cấp.
- Abstraction kiểm tra `instanceof S3DocumentStore` hoặc dùng `if/else` theo tên backend.
- Hợp đồng chứa tham số như bucket, region, connection string hoặc request object của nhà cung cấp dù nghiệp vụ không cần chúng.
- Mỗi lần thêm backend phải sửa các lớp Abstraction hoặc Refined Abstraction.
- Concrete Implementor chỉ chuyển tiếp lời gọi mà không thực sự cô lập chuyển đổi giao thức, dữ liệu và lỗi.
- Hợp đồng quá chung chung, chẳng hạn `execute(Map<String, Object>)`, khiến mỗi backend tự diễn giải một cấu trúc không có ngữ nghĩa thống nhất.

Không phải mọi cấu hình đều cần ẩn khỏi toàn bộ ứng dụng. Composition root có thể cần đọc cấu hình để khởi tạo đúng Concrete Implementor. Điều cần tránh là để các chi tiết đó lan vào mã nghiệp vụ vốn chỉ cần làm việc với hợp đồng.

## Kiểm thử luồng cộng tác

Có thể kiểm tra Bridge ở ba mức:

1. **Kiểm thử Abstraction bằng fake Implementor.** Fake ghi nhận khóa và nội dung được gửi đến, nhờ đó xác minh `publish` tạo đúng dữ liệu mà không cần backend thật.
2. **Kiểm thử Concrete Implementor.** Dùng môi trường thử nghiệm hoặc test double của SDK để xác minh request, cấu hình, ánh xạ phản hồi và xử lý lỗi backend.
3. **Kiểm thử tích hợp cấu hình.** Tạo các cặp Abstraction–Concrete Implementor được hỗ trợ để xác minh wiring và hợp đồng hoạt động cùng nhau.

Ví dụ, một `InMemoryDocumentStore` có thể triển khai `DocumentStore` bằng một `Map<String, byte[]>`. Dùng nó để kiểm tra rằng `MarkdownPublisher` lưu đúng nội dung với phần mở rộng `.md`. Bài kiểm thử này không cần biết S3 hay hệ thống tệp. Các kiểm thử riêng cho `S3DocumentStore` mới xác minh cách gọi SDK và chuyển lỗi của dịch vụ.

## Khi backend có khả năng khác nhau

Không phải backend nào cũng hỗ trợ cùng mọi tính năng. Một hệ thống tệp cục bộ có thể hỗ trợ thao tác đổi tên nguyên tử, trong khi dịch vụ lưu trữ đối tượng có cơ chế khác. Không nên giả vờ mọi backend có cùng khả năng bằng cách thêm các phương thức không thể thực hiện hoặc trả kết quả không nhất quán.

Có ba cách xử lý tùy ngữ nghĩa:

- Chỉ giữ trong Implementor các thao tác mà mọi triển khai được yêu cầu đều có thể đáp ứng với cùng ngữ nghĩa.
- Tạo một hợp đồng năng lực riêng nếu một nhóm backend có khả năng bổ sung và client thực sự cần khả năng đó.
- Tách abstraction hoặc use case nếu hai loại backend phục vụ những quy trình khác nhau về bản chất.

Nếu cần kiểm tra năng lực, hãy mô hình hóa nó rõ ràng qua một interface hoặc capability được thiết kế trước. Tránh ép abstraction dò kiểu Concrete Implementor để suy ra khả năng.

## Ghi nhớ

Luồng cộng tác của Bridge bắt đầu từ hành vi mức cao trong Abstraction, đi qua hợp đồng Implementor và được Concrete Implementor chuyển thành thao tác backend. Hợp đồng phải diễn đạt nhu cầu của abstraction bằng kiểu dữ liệu và lỗi trung lập. SDK, giao thức, cấu hình và chi tiết xử lý lỗi riêng của backend thuộc Concrete Implementor. Khi ranh giới này ổn định, có thể thay backend bằng cách ghép một implementation khác mà không phải sửa các biến thể abstraction đang dùng nó.
