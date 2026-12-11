# Decorator để bổ sung hành vi quanh hợp đồng ổn định

## Mục tiêu

Decorator là mẫu thiết kế cấu trúc dùng composition để bổ sung hành vi cho một đối tượng mà không phải sửa lớp triển khai bên trong. Decorator thường triển khai cùng một hợp đồng với đối tượng được bao, giữ một tham chiếu đến đối tượng đó và quyết định cách xử lý lời gọi trước hoặc sau khi ủy quyền.

Trong thiết kế liên kết lỏng, giá trị quan trọng của Decorator là **bổ sung một chính sách quanh hợp đồng ổn định**. Consumer tiếp tục gọi cùng các thao tác và nhận kết quả theo ngữ nghĩa đã công bố. Các hành vi như đo thời gian, ghi log, cache, kiểm soát hạn mức hoặc retry có thể được kết hợp ở composition root mà không làm mã nghiệp vụ phụ thuộc vào từng chi tiết triển khai.

Decorator chỉ hữu ích khi nó tôn trọng hợp đồng và có trách nhiệm bổ sung rõ ràng. Một lớp chỉ chuyển tiếp mọi lời gọi mà không thêm chính sách thường không cần thiết. Một decorator thay đổi âm thầm kết quả, bỏ qua lỗi hoặc phá vỡ bảo đảm của hợp đồng có thể làm consumer khó dự đoán hơn.

Sau bài học, bạn có thể:

- Giải thích cấu trúc và mục đích của mẫu Decorator.
- Xác định hợp đồng ổn định mà decorator cần triển khai.
- Bổ sung hành vi bằng composition mà không sửa consumer hoặc đối tượng được bao.
- Phân biệt Decorator với Adapter, Proxy và Facade.
- Đánh giá thứ tự kết hợp decorator và tác động đến lỗi, retry, cache, bảo mật.
- Kiểm thử decorator để bảo đảm hành vi bổ sung không phá vỡ hợp đồng.

## 1. Decorator là gì?

Decorator bao quanh một đối tượng thông qua cùng một abstraction hoặc hợp đồng tương thích. Nó nhận lời gọi từ consumer, thực hiện hành vi bổ sung nếu cần, rồi ủy quyền cho đối tượng bên trong. Sau khi đối tượng bên trong trả kết quả, decorator có thể ghi nhận, biến đổi trong phạm vi hợp đồng hoặc thực hiện một hành vi sau lời gọi.

Cấu trúc khái quát:

~~~mermaid
classDiagram
    class Component {
        <<interface>>
        +operation()
    }
    class ConcreteComponent {
        +operation()
    }
    class Decorator {
        <<abstract>>
        -Component next
        +operation()
    }
    class LoggingDecorator {
        +operation()
    }
    Component <|.. ConcreteComponent
    Component <|.. Decorator
    Decorator o--> Component
    Decorator <|-- LoggingDecorator
~~~

Các vai trò:

- **Component:** hợp đồng mà consumer sử dụng.
- **ConcreteComponent:** đối tượng thực hiện hành vi cốt lõi.
- **Decorator:** giữ tham chiếu đến một Component khác và chuyển tiếp lời gọi theo hợp đồng.
- **ConcreteDecorator:** bổ sung một hành vi cụ thể như metrics, cache hoặc kiểm tra quyền.

Ví dụ, một ứng dụng cần gửi thông báo. Hợp đồng công khai có thể là:

~~~java
public interface NotificationPort {
    DeliveryResult send(Notification notification);
}
~~~

Implementation cơ sở gửi qua nhà cung cấp email:

~~~java
final class EmailNotificationAdapter implements NotificationPort {
    private final EmailClient client;

    EmailNotificationAdapter(EmailClient client) {
        this.client = client;
    }

    @Override
    public DeliveryResult send(Notification notification) {
        EmailResponse response = client.send(
            notification.recipient(),
            notification.subject(),
            notification.body()
        );

        return mapResponse(response);
    }
}
~~~

Decorator có thể ghi nhận thời gian gửi mà không sửa adapter hoặc consumer:

~~~java
final class TimedNotificationDecorator implements NotificationPort {
    private final NotificationPort next;
    private final Metrics metrics;

    TimedNotificationDecorator(
        NotificationPort next,
        Metrics metrics
    ) {
        this.next = next;
        this.metrics = metrics;
    }

    @Override
    public DeliveryResult send(Notification notification) {
        long started = System.nanoTime();
        try {
            return next.send(notification);
        } finally {
            metrics.recordSendDuration(
                System.nanoTime() - started
            );
        }
    }
}
~~~

Consumer vẫn phụ thuộc vào `NotificationPort`. Nó không cần biết đối tượng thực tế là `EmailNotificationAdapter` hay `TimedNotificationDecorator`.

## 2. Vì sao Decorator hỗ trợ liên kết lỏng?

Nếu thêm logging hoặc metrics trực tiếp vào adapter, mã tích hợp phải đồng thời xử lý giao thức nhà cung cấp và chính sách quan sát. Nếu thêm cache hoặc retry vào consumer, mọi nơi gọi có thể phải tự triển khai cùng một quy tắc. Decorator cho phép tách những hành vi có thể áp dụng quanh một hợp đồng.

Lợi ích thường thấy:

1. **Cô lập chính sách phụ trợ:** logging, metrics, tracing, cache hoặc retry nằm trong thành phần riêng.
2. **Giữ consumer ổn định:** chữ ký và cách sử dụng hợp đồng không cần đổi khi thêm decorator.
3. **Kết hợp theo cấu hình:** có thể xếp chồng các decorator khác nhau ở composition root.
4. **Tuân thủ composition:** hành vi được ghép từ các đối tượng thay vì tạo nhiều lớp con cho mọi tổ hợp.
5. **Dễ kiểm thử từng hành vi:** decorator có thể được kiểm thử với một component giả lập.

Ví dụ, hệ thống có thể dùng cùng `NotificationPort` theo hai cách:

- Trong môi trường phát triển, dùng adapter giả lập để không gửi email thật.
- Trong production, dùng adapter email được bao bởi metrics và tracing decorator.

Use case không cần biết sự khác biệt cấu hình này. Đây là cách đặt chi tiết triển khai ở rìa, giữ hợp đồng cộng tác ổn định ở phía consumer.

Decorator không tự tạo ra hợp đồng ổn định. Nếu interface công khai các kiểu riêng của nhà cung cấp hoặc ngữ nghĩa không rõ, decorator chỉ bao quanh một hợp đồng vốn đã gắn chặt. Hãy thiết kế abstraction phù hợp trước, sau đó mới thêm decorator.

## 3. Hợp đồng phải được giữ nguyên về ngữ nghĩa

Decorator thường triển khai cùng interface với component bên trong. Điều này cho phép consumer thay component bằng decorator mà không phải thay đổi cách gọi. Nhưng cùng chữ ký phương thức chưa đủ để bảo đảm thay thế được.

Một decorator cần tôn trọng những bảo đảm của hợp đồng:

- **Tiền điều kiện:** các đầu vào hợp lệ và quy tắc xác thực phải nhất quán.
- **Hậu điều kiện:** kết quả trả về phải đáp ứng cùng ý nghĩa mà consumer mong đợi.
- **Lỗi:** exception hoặc trạng thái lỗi cần được truyền hoặc ánh xạ theo quy tắc công khai.
- **Tác dụng phụ:** không tự ý lặp lại thao tác, bỏ qua thao tác hoặc tạo thay đổi nghiệp vụ ngoài hợp đồng.
- **Thứ tự:** nếu hợp đồng bảo đảm thứ tự xử lý, decorator phải giữ bảo đảm đó.
- **Tính đồng thời:** nếu component được phép gọi đồng thời, decorator không được vô tình tạo trạng thái dùng chung không an toàn.
- **Vòng đời:** decorator cần quản lý tài nguyên và đóng component bên trong theo đúng chính sách sở hữu.

Ví dụ, `TimedNotificationDecorator` ở trên dùng `finally` để ghi thời gian cả khi lời gọi thành công lẫn khi ném lỗi. Nó không bắt exception để chuyển thành thành công giả, cũng không thay đổi `DeliveryResult`.

Một decorator có thể thay đổi hành vi theo cách được hợp đồng cho phép. Ví dụ, cache có thể trả lại kết quả đã lưu nếu hợp đồng cho phép dữ liệu cũ trong một khoảng thời gian. Khi đó, độ mới và chính sách hết hạn phải được mô tả rõ. Nếu consumer yêu cầu dữ liệu mới nhất, cache không được âm thầm trả kết quả cũ.

## 4. Decorator khác gì Adapter, Proxy và Facade?

Các mẫu này đều có thể đứng giữa consumer và một đối tượng khác, nhưng mục đích khác nhau.

| Mẫu | Mục đích chính | Quan hệ với hợp đồng |
|---|---|---|
| Decorator | Bổ sung hành vi quanh một component | Thường giữ cùng hợp đồng để có thể thay thế component |
| Adapter | Chuyển đổi một interface hoặc mô hình sang interface khác | Công bố hợp đồng đích và ánh xạ sang hợp đồng nguồn |
| Proxy | Kiểm soát quyền truy cập hoặc vòng đời đối tượng | Thường giữ cùng hợp đồng của đối tượng được đại diện |
| Facade | Đơn giản hóa cách sử dụng một subsystem | Công bố một API thuận tiện hơn, có thể kết hợp nhiều hợp đồng |

Ví dụ:

- `MetricsNotificationDecorator` đo thời gian và vẫn triển khai `NotificationPort`.
- `VendorNotificationAdapter` chuyển `NotificationPort` sang API riêng của nhà cung cấp.
- `AuthorizedNotificationProxy` kiểm tra quyền gửi trước khi ủy quyền.
- `CampaignFacade` điều phối nhiều thao tác để gửi một chiến dịch.

Ranh giới giữa Decorator và Proxy đôi khi phụ thuộc mục đích thiết kế hơn là hình dạng mã. Cả hai đều có thể giữ cùng interface và tham chiếu đến đối tượng bên trong. Hãy gọi đúng vai trò dựa trên trách nhiệm: decorator bổ sung hành vi; proxy kiểm soát truy cập hoặc đại diện cho đối tượng; adapter chuyển đổi hợp đồng.

## 5. Bổ sung logging và metrics bằng Decorator

Logging và metrics thường là ví dụ đơn giản để bắt đầu vì chúng quan sát lời gọi mà không nhất thiết thay đổi kết quả nghiệp vụ.

Ví dụ một decorator ghi log có kiểm soát:

~~~java
final class LoggingNotificationDecorator implements NotificationPort {
    private final NotificationPort next;
    private final Logger logger;

    LoggingNotificationDecorator(
        NotificationPort next,
        Logger logger
    ) {
        this.next = next;
        this.logger = logger;
    }

    @Override
    public DeliveryResult send(Notification notification) {
        logger.info(
            "Sending notification, type={}",
            notification.type()
        );

        try {
            DeliveryResult result = next.send(notification);
            logger.info(
                "Notification completed, status={}",
                result.status()
            );
            return result;
        } catch (RuntimeException error) {
            logger.warn(
                "Notification failed, type={}",
                notification.type()
            );
            throw error;
        }
    }
}
~~~

Decorator không ghi nội dung thông báo hoặc địa chỉ nhận nếu những dữ liệu đó nhạy cảm. Logging cần chọn trường có ích cho chẩn đoán và tuân thủ chính sách dữ liệu của hệ thống.

Metrics có thể ghi số lần gọi, tỷ lệ thành công, tỷ lệ lỗi và độ trễ. Tên metric và nhãn cần có cardinality kiểm soát; không dùng ID người dùng hoặc ID thông báo làm nhãn có số giá trị không giới hạn.

Có thể ghép hai decorator:

~~~java
NotificationPort notifications =
    new LoggingNotificationDecorator(
        new TimedNotificationDecorator(
            new EmailNotificationAdapter(emailClient),
            metrics
        ),
        logger
    );
~~~

Thứ tự này có nghĩa logging bao quanh lời gọi đã được đo thời gian. Nếu logging ngoài cùng ghi kết quả cuối cùng, nó sẽ quan sát kết quả sau khi decorator metrics hoàn tất.

## 6. Cache Decorator và yêu cầu về độ mới

Decorator có thể cache kết quả của một hợp đồng đọc. Ví dụ, một catalog cung cấp thông tin sản phẩm:

~~~java
public interface ProductCatalog {
    Optional<ProductView> find(ProductId id);
}
~~~

Decorator cache có thể kiểm tra cache trước rồi gọi component bên trong khi không có kết quả:

~~~java
final class CachedProductCatalog implements ProductCatalog {
    private final ProductCatalog next;
    private final ProductCache cache;

    CachedProductCatalog(ProductCatalog next, ProductCache cache) {
        this.next = next;
        this.cache = cache;
    }

    @Override
    public Optional<ProductView> find(ProductId id) {
        Optional<ProductView> cached = cache.get(id);
        if (cached.isPresent()) {
            return cached;
        }

        Optional<ProductView> loaded = next.find(id);
        cache.put(id, loaded);
        return loaded;
    }
}
~~~

Đây là ví dụ rút gọn. Triển khai thực tế cần xác định:

- Thời gian sống (TTL) và cách làm mới.
- Có cache cả trường hợp không tìm thấy hay không.
- Cách vô hiệu hóa khi sản phẩm thay đổi.
- Cách xử lý nhiều request đồng thời cùng tải một khóa.
- Dữ liệu có nhạy cảm hoặc phụ thuộc quyền người dùng không.
- Hợp đồng cho phép độ trễ dữ liệu đến mức nào.

Nếu `ProductCatalog.find` cam kết trả dữ liệu mới nhất, cache cần cơ chế bảo đảm cam kết đó hoặc không nên được dùng ở ranh giới này. Nếu hợp đồng cho phép dữ liệu cũ tối đa một khoảng thời gian, TTL và chính sách invalidation phải phù hợp với giới hạn đó.

Cache cũng cần xử lý `Optional.empty()` nhất quán. Không nên lưu trạng thái “không tìm thấy” vô thời hạn nếu sản phẩm có thể được tạo sau đó. Mọi hành vi cache phải được đánh giá theo ngữ nghĩa của hợp đồng, không chỉ theo khả năng giảm số lần gọi.

## 7. Retry Decorator và tính an toàn khi lặp thao tác

Retry decorator có thể thử lại một lời gọi khi gặp lỗi tạm thời. Tuy nhiên, retry chỉ an toàn khi hợp đồng và hệ thống đích hỗ trợ lặp thao tác mà không tạo hiệu ứng nghiệp vụ trùng lặp.

Ví dụ, gửi thanh toán có thể đã được nhà cung cấp xử lý nhưng response bị mất do timeout. Nếu retry tạo một khoản thu mới, khách hàng có thể bị tính tiền hai lần.

Trước khi dùng retry, hãy xác định:

- Loại lỗi nào được xem là tạm thời và có thể thử lại.
- Thời gian chờ và số lần thử tối đa.
- Có dùng exponential backoff và jitter không.
- Thao tác có idempotent không.
- Có idempotency key để nhận diện cùng một yêu cầu không.
- Timeout có nghĩa là thất bại chắc chắn hay kết quả chưa xác định.
- Hết số lần thử thì truyền lỗi nào cho consumer.

Ví dụ hợp đồng có idempotency key:

~~~java
public interface PaymentPort {
    PaymentResult charge(
        Money amount,
        PaymentMethod method,
        IdempotencyKey key
    );
}
~~~

Decorator retry cần gửi lại cùng một key cho cùng một thao tác logic. Nếu mỗi lần thử tạo key mới, cơ chế chống trùng lặp có thể không hoạt động.

Không nên tạo một retry decorator chung rồi áp dụng cho mọi interface. Một thao tác đọc có thể an toàn để thử lại, trong khi một thao tác ghi có tác dụng phụ cần quy tắc riêng. Retry policy nên được đặt theo loại thao tác và hợp đồng cụ thể.

## 8. Thứ tự kết hợp decorator làm thay đổi hành vi

Decorator có thể được xếp chồng vì mỗi decorator nhận một component cùng hợp đồng. Tuy nhiên, thứ tự xếp chồng có thể ảnh hưởng đến ý nghĩa của metrics, logging, cache, retry và bảo mật.

Ví dụ:

~~~java
PaymentPort payments =
    new MetricsPaymentDecorator(
        new RetryPaymentDecorator(
            new LoggingPaymentDecorator(
                new VendorPaymentAdapter(client),
                logger
            ),
            retryPolicy
        ),
        metrics
    );
~~~

Trong cấu trúc này:

1. Metrics đo toàn bộ thời gian của lời gọi bao gồm các lần retry.
2. Retry gọi component bên trong nhiều lần theo chính sách.
3. Logging quan sát từng lần gọi đến adapter.
4. Adapter chuyển đổi hợp đồng và giao tiếp với nhà cung cấp.

Nếu đổi vị trí metrics vào bên trong retry, metrics có thể ghi thời gian từng lần thử thay vì tổng thời gian của cả thao tác. Nếu đặt logging bên ngoài retry, log có thể chỉ ghi một kết quả cuối cùng.

Một số lưu ý về thứ tự:

| Kết hợp | Điều cần cân nhắc |
|---|---|
| Metrics + Retry | Đo tổng thời gian hay thời gian từng lần thử? |
| Logging + Retry | Ghi một lần cho thao tác hay một lần cho mỗi lần thử? |
| Cache + Authorization | Kiểm tra quyền trước khi trả dữ liệu cache; cache key phải phù hợp với phạm vi quyền |
| Transaction + Retry | Mỗi lần thử có transaction mới không; rollback và commit diễn ra khi nào? |
| Timeout + Retry | Timeout áp dụng cho từng lần thử hay toàn bộ thao tác? |
| Circuit breaker + Retry | Circuit breaker đếm mỗi lần thử hay mỗi thao tác logic? |

Không có thứ tự đúng cho mọi hệ thống. Hãy đặt thứ tự theo ngữ nghĩa mong muốn, ghi rõ trong composition root và kiểm thử tổ hợp quan trọng.

## 9. Xây dựng decorator bằng composition và dependency injection

Decorator thường được tạo tại composition root, nơi ứng dụng kết nối implementation cụ thể và các chính sách phụ trợ.

Ví dụ:

~~~java
NotificationPort base =
    new EmailNotificationAdapter(emailClient);

NotificationPort measured =
    new TimedNotificationDecorator(base, metrics);

NotificationPort notifications =
    new LoggingNotificationDecorator(measured, logger);

SendWelcomeMessage useCase =
    new SendWelcomeMessage(notifications);
~~~

`SendWelcomeMessage` chỉ nhận `NotificationPort`. Nó không tự tạo adapter, logger hoặc metrics decorator.

Cách ghép này hỗ trợ:

- Chọn decorator theo môi trường.
- Tắt hoặc thay một hành vi phụ trợ mà không sửa use case.
- Kiểm thử consumer với fake.
- Thay nhà cung cấp bằng adapter khác nếu cùng đáp ứng hợp đồng.
- Quan sát toàn bộ cấu trúc phụ thuộc tại một điểm cấu hình.

Nếu dùng dependency injection framework, cấu hình bean hoặc provider có thể tự lắp chuỗi. Dù dùng framework hay khởi tạo thủ công, cần giữ rõ thứ tự và tránh đăng ký cùng một decorator hai lần ngoài ý muốn.

Không nên để decorator tự truy cập container toàn cục để tìm component bên trong. Truyền `next` qua constructor giúp phụ thuộc tường minh và làm cấu trúc dễ kiểm thử.

## 10. Quản lý trạng thái và vòng đời trong decorator

Decorator không nhất thiết là đối tượng không trạng thái. Cache decorator có thể giữ cache; circuit breaker decorator giữ trạng thái mở/đóng; rate limiter giữ bộ đếm; metrics decorator có thể giữ tham chiếu đến registry.

Khi decorator có trạng thái, cần xác định:

- **Vòng đời:** một decorator được tạo theo request, theo session hay dùng chung toàn ứng dụng?
- **Thread safety:** nhiều luồng có thể gọi cùng một decorator đồng thời không?
- **Quyền sở hữu tài nguyên:** ai đóng connection, client hoặc scheduler?
- **Giới hạn bộ nhớ:** cache hoặc bộ đếm có thể tăng không giới hạn không?
- **Cô lập tenant:** trạng thái có được chia sẻ an toàn giữa người dùng hoặc tenant không?
- **Khả năng reset trong test:** trạng thái có thể làm test phụ thuộc thứ tự chạy không?

Một decorator dùng chung cho nhiều request cần cấu trúc dữ liệu an toàn đồng thời và chính sách trạng thái rõ. Không nên giữ dữ liệu request trong trường instance nếu đối tượng có thể được gọi đồng thời.

Nếu decorator sở hữu tài nguyên cần đóng, cần xác định rõ liệu việc đóng decorator có đóng component bên trong hay không. Tránh để nhiều wrapper cùng đóng một tài nguyên theo cách gây lỗi hoặc đóng quá sớm.

## 11. Thiết kế decorator không làm lộ chi tiết triển khai

Consumer chỉ nên biết hợp đồng mà nó cần. Nếu decorator công khai phương thức đặc thù của implementation hoặc trả về kiểu riêng của nhà cung cấp, lợi ích cách ly bị suy giảm.

Ví dụ, `PaymentPort` nên dùng `Money`, `PaymentMethod` và `PaymentResult` của ứng dụng. `VendorPaymentAdapter` và decorator có thể cùng triển khai hợp đồng này mà không để `VendorResponse` xuất hiện trong chữ ký công khai.

Decorator cũng không nên mở rộng interface bằng các phương thức tiện ích chỉ một consumer biết. Nếu cần thao tác quản trị riêng, hãy đặt nó trong hợp đồng quản trị phù hợp hoặc quản lý ở composition root.

Giữ interface nhỏ giúp decorator dễ thay thế và giảm nguy cơ một thay đổi phụ trợ buộc mọi implementation phải sửa.

## 12. Kiểm thử decorator theo hành vi bổ sung và hợp đồng

Decorator cần được kiểm thử để xác nhận hành vi mới được áp dụng đúng và lời gọi vẫn tuân thủ hợp đồng.

Một cách kiểm thử đơn giản là dùng fake component ghi nhận lời gọi:

~~~java
final class RecordingNotificationPort implements NotificationPort {
    int calls;

    @Override
    public DeliveryResult send(Notification notification) {
        calls++;
        return DeliveryResult.accepted();
    }
}
~~~

Test decorator metrics có thể xác nhận component bên trong được gọi và kết quả không bị thay đổi:

~~~java
@Test
void recordsDurationAndReturnsTheDelegatedResult() {
    RecordingNotificationPort next =
        new RecordingNotificationPort();
    Metrics metrics = new InMemoryMetrics();

    NotificationPort decorated =
        new TimedNotificationDecorator(next, metrics);

    DeliveryResult result = decorated.send(sampleNotification());

    assertTrue(result.accepted());
    assertEquals(1, next.calls);
    assertEquals(1, metrics.recordedCount());
}
~~~

Các nhóm kiểm thử hữu ích:

- **Delegation:** lời gọi được chuyển đến component bên trong với đúng dữ liệu.
- **Result preservation:** kết quả được trả về đúng theo hợp đồng.
- **Exception propagation:** lỗi được truyền hoặc ánh xạ theo quy tắc đã định.
- **Additional behavior:** metrics, logging, cache, authorization hoặc retry được áp dụng đúng.
- **Ordering:** chuỗi decorator tạo đúng ngữ nghĩa khi xếp chồng.
- **Concurrency:** decorator có trạng thái hoạt động an toàn khi được gọi đồng thời.
- **Contract test:** mọi implementation và decorator đáp ứng cùng tiền điều kiện, hậu điều kiện và quy tắc lỗi.

Không nên chỉ kiểm thử rằng decorator gọi một phương thức bên trong. Hãy kiểm tra hành vi bổ sung mà nó chịu trách nhiệm và bảo đảm consumer vẫn quan sát được hợp đồng như mong đợi.

## 13. Khi nào không nên dùng Decorator?

Decorator có chi phí: thêm đối tượng, constructor, cấu hình, thứ tự kết hợp và test. Không nên dùng chỉ vì có thể bọc một lớp.

Cân nhắc cách khác khi:

- Hành vi chỉ được dùng một lần và nằm tự nhiên trong use case.
- Không có nhu cầu kết hợp hoặc thay đổi hành vi độc lập.
- Một hàm thuần hoặc helper nhỏ thể hiện rõ hơn một chính sách đơn giản.
- Framework đã cung cấp interceptor hoặc middleware phù hợp và có vòng đời rõ.
- Decorator cần thay đổi ngữ nghĩa cốt lõi đến mức không còn tuân thủ hợp đồng.
- Chuỗi wrapper quá sâu và không thể giải thích trách nhiệm từng lớp.

Nếu chỉ có một hành vi phụ trợ, một lớp adapter có thể đã đủ. Nếu hành vi thuộc chính sách nghiệp vụ, hãy đặt nó ở thành phần sở hữu chính sách thay vì che giấu trong decorator kỹ thuật.

## 14. Những sai lầm thường gặp

**Decorator chỉ chuyển tiếp nhưng không thêm hành vi.** Lớp đó làm tăng điều hướng mà không có trách nhiệm rõ. Hãy xác định hành vi bổ sung hoặc bỏ tầng.

**Thay đổi kết quả mà không cập nhật hợp đồng.** Consumer có thể nhận dữ liệu cũ, bị loại bỏ lỗi hoặc thấy trạng thái khác dự kiến. Hãy công bố rõ ngữ nghĩa và kiểm thử thay thế.

**Retry mọi lỗi.** Retry lỗi xác thực hoặc lỗi nghiệp vụ không giúp ích; retry thao tác không idempotent có thể tạo tác dụng phụ trùng lặp.

**Cache mà không định nghĩa độ mới.** Cache có thể trả dữ liệu cũ hoặc rò rỉ dữ liệu giữa người dùng nếu khóa cache không đủ phạm vi. Hãy xác định TTL, invalidation và quyền truy cập.

**Không xác định thứ tự decorator.** Thứ tự metrics, retry, transaction và authorization có thể làm thay đổi hành vi. Hãy mô tả và kiểm thử thứ tự.

**Để lộ kiểu riêng của nhà cung cấp.** Decorator không thể bảo vệ consumer nếu hợp đồng đã chứa request, response hoặc exception của SDK.

**Không quan tâm thread safety và lifecycle.** Decorator dùng chung có thể tạo race condition, rò rỉ bộ nhớ hoặc đóng tài nguyên sai thời điểm.

**Tạo quá nhiều decorator nhỏ không có ranh giới.** Mỗi lớp thêm một khái niệm cần theo dõi. Hãy nhóm hành vi có cùng trách nhiệm khi điều đó làm cấu trúc rõ hơn, nhưng không gom các chính sách có ngữ nghĩa khác nhau vào một lớp chung chung.

## Kết luận

Decorator bổ sung hành vi quanh một hợp đồng ổn định bằng composition. Nó giúp tách chính sách phụ trợ khỏi consumer và implementation cốt lõi, cho phép kết hợp logging, metrics, cache, retry hoặc kiểm soát truy cập mà không sửa mã nghiệp vụ. Giá trị của decorator phụ thuộc vào việc giữ đúng ngữ nghĩa hợp đồng, quản lý thứ tự, lỗi, trạng thái và vòng đời. Hãy tạo decorator khi hành vi bổ sung có trách nhiệm riêng và có thể kiểm thử; tránh các tầng chỉ chuyển tiếp hoặc âm thầm thay đổi bảo đảm mà consumer dựa vào.
