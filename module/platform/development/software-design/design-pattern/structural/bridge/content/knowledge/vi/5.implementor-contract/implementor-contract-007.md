# Tránh để kiểu dữ liệu, ngoại lệ và tài nguyên đặc thù backend rò rỉ qua hợp đồng

Trong mẫu Bridge, **Implementor** là hợp đồng mà Abstraction gọi để thực hiện các thao tác nền tảng. Hợp đồng này quyết định mức độ độc lập thật sự giữa hai chiều biến thể. Nếu interface Implementor để lộ kiểu dữ liệu, ngoại lệ hoặc đối tượng tài nguyên riêng của một backend, Abstraction sẽ dần phụ thuộc vào backend đó dù đang gọi qua interface.

Ví dụ, một `DocumentService` không nên trả về `S3Object`, nhận `PutObjectRequest`, hoặc buộc client xử lý `AmazonS3Exception`. Những kiểu đó thuộc SDK lưu trữ cụ thể. Nếu chuyển từ object storage sang hệ thống tệp hoặc một nhà cung cấp khác, client và abstraction sẽ phải thay đổi theo. Hợp đồng Bridge tốt diễn đạt khả năng nghiệp vụ bằng kiểu dữ liệu ổn định, ngoại lệ có ý nghĩa ở cấp ứng dụng và quy tắc sở hữu tài nguyên rõ ràng.

## 1. Hợp đồng Implementor là ranh giới kiến trúc

Implementor không chỉ là nơi khai báo vài phương thức để các class có thể kết nối. Nó là ranh giới giữa hành vi cấp cao và cách thực thi cụ thể. Mọi thứ đi qua ranh giới này đều có thể trở thành phụ thuộc của Abstraction.

Một hợp đồng trung lập nên trả lời ba câu hỏi:

1. **Dữ liệu nào được trao đổi?** Dùng kiểu thuộc miền nghiệp vụ hoặc kiểu nền tảng phổ quát đã được lựa chọn có chủ đích.
2. **Lỗi được biểu diễn ra sao?** Dùng các ngoại lệ hoặc mã lỗi ổn định theo ngữ nghĩa mà ứng dụng hiểu được.
3. **Ai sở hữu tài nguyên và trong bao lâu?** Nêu rõ bên nào mở, đóng, giữ và giải phóng stream, connection, session hoặc handle.

Ba câu hỏi này gắn với nhau. Một interface có kiểu tham số trung lập nhưng trả về một response chứa stream do SDK quản lý vẫn làm rò rỉ vòng đời backend. Tương tự, một interface không có kiểu SDK nhưng ném thẳng ngoại lệ của driver vẫn khiến caller phụ thuộc vào công nghệ bên dưới.

## 2. Không để kiểu dữ liệu backend xuất hiện trong chữ ký

Giả sử ứng dụng lưu tài liệu. Một interface phụ thuộc trực tiếp vào SDK có thể trông như sau:

```java
// Thiết kế bị ràng buộc vào một nhà cung cấp lưu trữ cụ thể.
interface S3DocumentAccess {
    PutObjectResponse save(PutObjectRequest request);
    ResponseInputStream<GetObjectResponse> open(GetObjectRequest request);
}
```

Abstraction phải biết cách tạo request, đọc response và xử lý stream đặc thù SDK. Một implementation dùng hệ thống tệp không thể triển khai hợp đồng này một cách tự nhiên. Việc đổi backend sẽ lan ra khỏi ConcreteImplementor.

Thay vào đó, mô tả thao tác theo nhu cầu ứng dụng:

```java
interface DocumentStore {
    void save(DocumentId id, byte[] content, MediaType mediaType);

    void copyTo(DocumentId id, OutputStream destination)
            throws IOException;
}
```

`DocumentId` và `MediaType` là kiểu giá trị thuộc ứng dụng; `byte[]`, `OutputStream` và `IOException` là kiểu Java phổ quát. Hợp đồng không nhắc đến request, response, object key, file descriptor hoặc kiểu SDK. Nếu cần metadata, hãy định nghĩa một kiểu kết quả nhỏ như `StoredDocumentInfo` với các trường có ý nghĩa ổn định, chẳng hạn định danh, loại nội dung, kích thước và thời điểm lưu.

Ví dụ kiểu giá trị:

```java
record DocumentId(String value) {
    DocumentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Document id is required");
        }
    }
}

record MediaType(String value) {
    MediaType {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Media type is required");
        }
    }
}
```

Các kiểu này thể hiện khái niệm của ứng dụng, không phản ánh cấu trúc nội bộ của một nhà cung cấp. ConcreteImplementor tự chuyển `DocumentId` thành đường dẫn, object key hoặc khóa bản ghi phù hợp với backend.

Không phải mọi kiểu thư viện đều cần loại bỏ. Một kiểu Java chuẩn như `InputStream`, `OutputStream`, `Duration` hoặc `URI` có thể phù hợp nếu ngữ nghĩa và vòng đời của nó được quy định rõ. Điều cần tránh là để hợp đồng công khai phụ thuộc vào kiểu chỉ có ý nghĩa với một driver, SDK hoặc nền tảng cụ thể. Cũng cần cân nhắc kỹ các kiểu tổng quát như `Map<String, Object>`: chúng tránh import SDK nhưng thường làm hợp đồng mất cấu trúc và đẩy việc ép kiểu sang caller.

## 3. Chuyển ngoại lệ backend thành lỗi ở cấp ứng dụng

Mỗi backend thường có hệ phân cấp lỗi riêng. Một SDK có thể ném `S3Exception`, JDBC driver có `SQLException`, còn thư viện tệp có thể ném nhiều loại `IOException`. Nếu các ngoại lệ đó đi thẳng qua Implementor, Abstraction phải biết backend nào đang chạy để quyết định cách xử lý.

Hãy xác định các tình huống mà ứng dụng thực sự cần phân biệt, ví dụ:

- Tài liệu không tồn tại.
- Dữ liệu hoặc định danh không hợp lệ.
- Tài nguyên lưu trữ tạm thời không khả dụng.
- Dung lượng hoặc hạn mức đã đạt giới hạn.
- Một lỗi nội bộ không phân loại được.

Sau đó biểu diễn chúng bằng ngoại lệ miền hoặc mã lỗi trung lập:

```java
enum StoreFailure {
    NOT_FOUND,
    UNAVAILABLE,
    CAPACITY_EXCEEDED,
    INVALID_CONTENT,
    INTERNAL
}

class DocumentStoreException extends RuntimeException {
    private final StoreFailure failure;
    private final boolean retryable;

    DocumentStoreException(
            StoreFailure failure,
            boolean retryable,
            String message) {
        super(message);
        this.failure = failure;
        this.retryable = retryable;
    }

    public StoreFailure failure() {
        return failure;
    }

    public boolean retryable() {
        return retryable;
    }
}

final class DocumentNotFoundException extends DocumentStoreException {
    DocumentNotFoundException(DocumentId id) {
        super(StoreFailure.NOT_FOUND, false,
                "Document not found: " + id.value());
    }
}
```

Caller có thể xử lý riêng `NOT_FOUND` mà không cần biết backend trả về mã lỗi nào. Điều quan trọng là caller xử lý theo ý nghĩa nghiệp vụ và chính sách thử lại, không phải theo tên class của SDK.

ConcreteImplementor chịu trách nhiệm ánh xạ lỗi:

```java
final class ObjectStorageDocumentStore implements DocumentStore {
    private final ObjectStorageClient client;

    ObjectStorageDocumentStore(ObjectStorageClient client) {
        this.client = client;
    }

    @Override
    public void save(DocumentId id, byte[] content, MediaType mediaType) {
        try {
            client.put(id.value(), content, mediaType.value());
        } catch (ObjectStorageNotFound e) {
            throw new DocumentNotFoundException(id);
        } catch (ObjectStorageThrottled e) {
            // Ghi log chi tiết nội bộ; caller nhận lỗi trung lập.
            throw new DocumentStoreException(
                    StoreFailure.UNAVAILABLE, true,
                    "Document storage is temporarily unavailable");
        } catch (ObjectStorageFailure e) {
            // Không đưa kiểu ngoại lệ nhà cung cấp vào hợp đồng công khai.
            throw new DocumentStoreException(
                    StoreFailure.INTERNAL, false,
                    "Could not store document");
        }
    }

    @Override
    public void copyTo(DocumentId id, OutputStream destination)
            throws IOException {
        // Mã minh họa: client mở stream backend và implementation
        // phải đóng stream đó sau khi sao chép.
        try (InputStream source = client.open(id.value())) {
            source.transferTo(destination);
        } catch (ObjectStorageNotFound e) {
            throw new DocumentNotFoundException(id);
        } catch (ObjectStorageFailure e) {
            throw new DocumentStoreException(
                    StoreFailure.UNAVAILABLE, true,
                    "Could not read document from storage");
        }
    }
}
```

`ObjectStorageClient`, `ObjectStorageNotFound` và `ObjectStorageFailure` ở đây là tên minh họa cho API riêng của backend; chúng chỉ xuất hiện bên trong ConcreteImplementor. Trong mã sản phẩm, cần xử lý chính xác các ngoại lệ mà SDK thực tế khai báo và đặt việc ánh xạ ở đúng ranh giới.

### Có nên giữ ngoại lệ gốc làm cause?

Trong Java, `throw new DocumentStoreException(message, vendorException)` giữ nguyên ngoại lệ backend trong chuỗi `getCause()`. Điều này hữu ích cho chẩn đoán, nhưng caller vẫn có thể truy cập và phụ thuộc vào kiểu vendor. Nếu mục tiêu là cô lập nghiêm ngặt, hãy ghi ngoại lệ gốc vào log hoặc hệ thống quan sát nội bộ, sau đó ném lỗi trung lập không công khai cause đó. Nếu ứng dụng chấp nhận việc giữ cause cho mục đích vận hành, cần xem cause là chi tiết chẩn đoán và không để logic nghiệp vụ kiểm tra kiểu của nó.

Không nên ánh xạ mọi lỗi thành một ngoại lệ chung duy nhất. Khi đó client không thể phân biệt lỗi tạm thời có thể thử lại với dữ liệu sai hoặc tài nguyên không tồn tại. Hợp đồng tốt giữ lại ngữ nghĩa cần thiết, đồng thời loại bỏ chi tiết phụ thuộc nhà cung cấp.

## 4. Quản lý tài nguyên mà không làm lộ đối tượng backend

Một số API backend trả về đối tượng đại diện cho tài nguyên đang mở: response stream của object storage, cursor hoặc result set của database, session của driver, handle tệp hoặc transaction của thư viện. Nếu Implementor trả các đối tượng này cho Abstraction, caller phải biết cách đóng và thời điểm đóng theo quy tắc của backend.

Ví dụ, API sau tạo ra vấn đề vòng đời:

```java
// Không nên: caller phải biết cách đóng response do SDK sở hữu.
VendorObjectResponse open(DocumentId id);
```

Có hai cách thiết kế phổ biến để giữ tài nguyên bên trong ConcreteImplementor.

**Cách 1: thao tác hoàn tất trong một lời gọi.** Với nội dung có kích thước giới hạn, có thể trả về `byte[]` hoặc một giá trị bất biến. Backend mở, đọc và đóng tài nguyên trước khi trả kết quả. Cách này đơn giản nhưng cần giới hạn kích thước để tránh tiêu thụ bộ nhớ quá lớn.

**Cách 2: caller cung cấp đích hoặc nguồn dữ liệu phổ quát.** Ví dụ `copyTo(id, destination)` ở trên để backend mở và đóng nguồn của chính nó. Hợp đồng cần quy định rõ:

- `DocumentStore` sở hữu stream nguồn do backend mở và phải đóng nó, kể cả khi sao chép thất bại.
- Caller sở hữu `OutputStream destination`; implementation không đóng stream này.
- Caller phải giữ destination ở trạng thái có thể ghi trong suốt lời gọi.
- Lỗi nghiệp vụ được biểu diễn bằng ngoại lệ trung lập; lỗi ghi đầu ra có thể được khai báo bằng `IOException` chuẩn.

Với thao tác ghi dung lượng lớn, có thể thiết kế phương thức nhận `InputStream` chuẩn:

```java
void saveFrom(DocumentId id, InputStream source, MediaType mediaType)
        throws IOException;
```

Trong hợp đồng này, caller sở hữu và đóng `source`; ConcreteImplementor sở hữu tài nguyên đích do backend tạo và đóng nó sau khi hoàn tất. Quy tắc phải được ghi rõ vì chỉ nhìn chữ ký Java không thể biết ai chịu trách nhiệm đóng stream.

Không nên trả về connection, session, transaction, cursor hoặc stream riêng của SDK nếu client không thực sự cần quản lý tài nguyên đó. Nếu một use case bắt buộc phải có thao tác kéo dài nhiều bước, hãy cung cấp abstraction tài nguyên riêng với hợp đồng `AutoCloseable` rõ ràng, hoặc dùng callback để giới hạn phạm vi sử dụng. Đừng đưa nguyên đối tượng backend ra ngoài chỉ vì nó tiện cho implementation.

## 5. Ví dụ luồng phụ thuộc đúng trong Bridge

Giả sử abstraction cấp cao là `DocumentArchive`. Nó dùng `DocumentStore` để lưu và đọc tài liệu. Một refined abstraction có thể bổ sung khả năng lưu bản sao lưu theo chính sách riêng, trong khi concrete implementor có thể là lưu trữ cục bộ hoặc object storage.

```mermaid
classDiagram
    class DocumentArchive {
        -DocumentStore store
        +archive(id, content, type)
        +restore(id, destination)
    }
    class DocumentStore {
        <<interface>>
        +save(id, content, mediaType)
        +copyTo(id, destination)
    }
    class LocalDocumentStore
    class ObjectStorageDocumentStore
    class AuditedDocumentArchive

    DocumentArchive --> DocumentStore : ủy quyền
    DocumentStore <|.. LocalDocumentStore
    DocumentStore <|.. ObjectStorageDocumentStore
    DocumentArchive <|-- AuditedDocumentArchive
```

Trong cấu trúc này:

- `DocumentArchive` biết các thao tác trung lập `save` và `copyTo`.
- `LocalDocumentStore` có thể dùng `Path`, `Files` và `FileChannel` bên trong.
- `ObjectStorageDocumentStore` có thể dùng request, response, SDK client và response stream bên trong.
- Cả hai ConcreteImplementor đều chuyển lỗi riêng thành lỗi mà hợp đồng `DocumentStore` công bố.
- `AuditedDocumentArchive` mở rộng hành vi cấp cao mà không cần biết backend đang được dùng.

Khi đổi backend từ local sang object storage, điểm lắp ghép thay đổi implementation. `DocumentArchive` và `AuditedDocumentArchive` vẫn làm việc với cùng hợp đồng. Đây là lợi ích trực tiếp của việc giữ ranh giới Implementor trung lập.

## 6. Những dấu hiệu hợp đồng đang rò rỉ chi tiết backend

Hãy xem lại interface nếu gặp một trong các dấu hiệu sau:

| Dấu hiệu | Vì sao có vấn đề | Hướng xử lý |
|---|---|---|
| Chữ ký có kiểu từ package SDK hoặc driver | Caller bị ràng buộc vào thư viện cụ thể | Thay bằng kiểu miền nghiệp vụ hoặc kiểu chuẩn có ngữ nghĩa rõ |
| Caller bắt ngoại lệ vendor để quyết định nghiệp vụ | Logic cấp cao biết backend đang chạy | Ánh xạ sang ngoại lệ hoặc mã lỗi trung lập |
| Trả response, cursor, session hoặc stream backend | Caller phải quản lý vòng đời theo quy tắc vendor | Đóng tài nguyên trong implementation hoặc giới hạn bằng callback |
| Trả `Map<String, Object>` chứa tên field của vendor | Hợp đồng không có cấu trúc và vẫn rò rỉ schema | Tạo DTO/value object với trường được định nghĩa rõ |
| Interface có nhiều phương thức chỉ một backend hỗ trợ | Abstraction bị kéo theo năng lực riêng | Tách capability interface hoặc tạo abstraction chuyên biệt |
| Caller tự đóng tài nguyên mà implementation mở | Quyền sở hữu không rõ và dễ rò rỉ | Ghi rõ owner, thời điểm đóng và hành vi khi lỗi |

Không phải mọi khác biệt backend đều cần được che giấu. Nếu ứng dụng thực sự cần một tính năng đặc thù, hãy mô hình hóa nó như một năng lực có tên và hợp đồng riêng, rồi chỉ cung cấp cho abstraction phù hợp. Tránh âm thầm thêm các tham số tùy chọn hoặc chuỗi cấu hình bí mật vào interface chung.

## 7. Quy trình thiết kế và rà soát hợp đồng

Khi tạo mới hoặc refactor Implementor, thực hiện theo trình tự sau:

1. **Viết nhu cầu của abstraction.** Liệt kê thao tác và dữ liệu mà hành vi cấp cao thực sự cần, không bắt đầu từ API của SDK.
2. **Chọn kiểu dữ liệu ổn định.** Ưu tiên kiểu miền nghiệp vụ, value object và kiểu chuẩn có ngữ nghĩa phổ quát. Không đưa request/response hoặc model của vendor vào chữ ký.
3. **Định nghĩa lỗi theo ngữ nghĩa ứng dụng.** Phân loại lỗi mà client cần xử lý, chính sách thử lại và tình huống không thể phục hồi.
4. **Quy định quyền sở hữu tài nguyên.** Với từng stream, connection, session hoặc handle, ghi rõ bên mở, bên đóng, phạm vi sử dụng và hành vi khi lỗi.
5. **Ánh xạ bên trong ConcreteImplementor.** Chuyển kiểu dữ liệu, ngoại lệ và vòng đời riêng của backend tại đúng ranh giới triển khai.
6. **Kiểm tra bằng implementation thứ hai.** Thử một backend khác hoặc một fake trong kiểm thử. Nếu phải thêm kiểu vendor vào interface hoặc sửa abstraction, hợp đồng có thể đang quá phụ thuộc.
7. **Kiểm thử hợp đồng và lỗi.** Xác nhận các implementation cùng tuân thủ kết quả, ngoại lệ, quyền sở hữu và hành vi khi thất bại.

Một contract test hữu ích không chỉ kiểm tra rằng `save()` thành công. Nó cần xác nhận rằng dữ liệu có thể đọc lại, định danh không hợp lệ tạo lỗi đúng loại, tài liệu không tồn tại được biểu diễn nhất quán, lỗi tạm thời có thể được nhận diện, và tài nguyên nội bộ được đóng cả khi thao tác phát sinh lỗi. Với `copyTo`, kiểm thử thêm rằng destination của caller vẫn mở sau khi phương thức kết thúc.

## 8. Checklist trước khi chấp nhận Implementor

- [ ] Không có kiểu request, response, exception hoặc resource đặc thù backend trong chữ ký công khai.
- [ ] Kiểu trao đổi thể hiện khái niệm nghiệp vụ hoặc là kiểu chuẩn được chọn có chủ đích.
- [ ] Ngoại lệ công khai biểu diễn ý nghĩa mà ứng dụng có thể xử lý; không buộc caller kiểm tra kiểu vendor.
- [ ] Chính sách giữ hoặc loại bỏ cause của ngoại lệ vendor được xác định rõ.
- [ ] Mỗi tài nguyên có owner và thời điểm đóng rõ ràng.
- [ ] Caller không phải đóng tài nguyên mà ConcreteImplementor mở, trừ khi hợp đồng công khai nói rõ việc chuyển quyền sở hữu.
- [ ] Một implementation khác có thể tuân thủ interface mà không giả lập API của backend hiện tại.
- [ ] Contract test kiểm tra cả kết quả, lỗi và vòng đời tài nguyên.

Hợp đồng Implementor là điểm nối quyết định Bridge có thực sự tách được abstraction khỏi implementation hay không. Giữ kiểu dữ liệu trung lập, chuyển lỗi ở ranh giới và quy định vòng đời tài nguyên giúp hai phía thay đổi độc lập, đồng thời khiến code cấp cao dễ đọc, dễ kiểm thử và ít bị khóa vào một nhà cung cấp.
