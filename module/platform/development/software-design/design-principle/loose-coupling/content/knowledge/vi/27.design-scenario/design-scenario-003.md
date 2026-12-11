# Thêm kênh thông báo mà không sửa nhiều luồng nghiệp vụ

## Mục tiêu

Một hệ thống thường gửi thông báo từ nhiều luồng nghiệp vụ: xác nhận đơn hàng, thanh toán thành công, giao hàng, đặt lại mật khẩu, phát hành hóa đơn hoặc nhắc lịch. Ban đầu, mỗi luồng có thể gọi trực tiếp email provider. Khi cần thêm SMS, push notification hoặc thông báo trong ứng dụng, nhóm phải sửa nhiều use case, thêm cấu hình và kiểm thử lại từng luồng.

Vấn đề nằm ở chỗ nghiệp vụ đang biết quá nhiều về cách thông báo được gửi. Một use case như đặt hàng nên quyết định sự kiện nghiệp vụ nào đã xảy ra và thông tin nào cần thông báo. Nó không nên biết SMTP, SMS gateway, mobile push SDK hay cách định tuyến theo thiết bị.

Bài học này sử dụng tình huống thêm kênh thông báo mà vẫn giữ ổn định các luồng nghiệp vụ. Ta sẽ đặt một hợp đồng thông báo ở ranh giới ứng dụng, triển khai từng kênh bằng adapter, quản lý lựa chọn kênh ở thành phần chuyên trách và kiểm thử để bảo đảm việc thêm kênh không làm thay đổi quy tắc nghiệp vụ.

Sau bài học, bạn có thể:

- Nhận diện coupling khi use case gọi trực tiếp nhà cung cấp thông báo.
- Phân biệt sự kiện nghiệp vụ với yêu cầu gửi thông báo và chi tiết vận chuyển.
- Thiết kế port hoặc event contract ổn định cho nhu cầu thông báo.
- Thêm SMS, push hoặc in-app qua adapter mà không sửa logic của nhiều use case.
- Tách lựa chọn kênh, template, preference và delivery policy khỏi nghiệp vụ cốt lõi.
- Xử lý retry, idempotency, lỗi provider và trạng thái gửi.
- Dùng outbox hoặc cơ chế tương đương khi cần bảo đảm sự kiện không bị mất.
- Kiểm thử hợp đồng và triển khai từng bước khi thêm kênh mới.

## 1. Tình huống ban đầu

Một ứng dụng thương mại điện tử có nhiều luồng cần gửi thông báo:

- Khi đơn hàng được đặt, gửi xác nhận cho khách.
- Khi thanh toán được xác nhận, gửi biên nhận.
- Khi đơn được bàn giao cho đơn vị vận chuyển, gửi mã theo dõi.
- Khi người dùng yêu cầu đặt lại mật khẩu, gửi liên kết bảo mật.
- Khi hóa đơn được phát hành, gửi thông tin hóa đơn.

Ban đầu, mỗi use case gọi trực tiếp EmailClient:

~~~java
final class PlaceOrderService {
    private final OrderRepository orders;
    private final EmailClient email;

    PlaceOrderService(OrderRepository orders, EmailClient email) {
        this.orders = orders;
        this.email = email;
    }

    OrderId execute(PlaceOrderCommand command) {
        Order order = Order.place(command);
        orders.save(order);

        email.send(
            order.customerEmail(),
            "Order confirmed",
            renderOrderConfirmation(order)
        );

        return order.id();
    }
}
~~~

Payment service, shipment service và password service cũng tự gọi EmailClient. Khi thêm SMS, mỗi luồng có thể xuất hiện logic như:

~~~java
if (customer.prefersSms()) {
    smsClient.send(...);
} else {
    emailClient.send(...);
}
~~~

Sau vài lần bổ sung, logic chọn kênh, lấy địa chỉ nhận, dựng nội dung và xử lý lỗi bị lặp ở nhiều nơi. Một thay đổi trong chính sách thông báo buộc nhóm sửa nhiều use case. Các luồng nghiệp vụ bị gắn với SDK, cấu hình và semantics của từng provider.

~~~mermaid
flowchart TD
    O[Place order] --> E1[Email client]
    P[Payment confirmed] --> E2[Email client]
    S[Shipment dispatched] --> E3[Email client]
    R[Password reset] --> E4[Email client]
    O --> M1[SMS client]
    P --> M2[SMS client]
    S --> M3[SMS client]
    R --> M4[SMS client]
~~~

Khi số kênh tăng, số điểm cần sửa cũng tăng. Nghiệp vụ đang chịu trách nhiệm cho một chi tiết hạ tầng mà nhiều luồng không cần biết.

## 2. Xác định điều gì thuộc nghiệp vụ và điều gì thuộc thông báo

Trước khi tạo abstraction, hãy phân loại trách nhiệm.

| Trách nhiệm | Ví dụ | Nơi phù hợp |
|---|---|---|
| Quy tắc nghiệp vụ | Đơn được đặt khi nào; thanh toán có hợp lệ không | Domain/Application |
| Sự kiện nghiệp vụ | OrderPlaced, PaymentCaptured, ShipmentDispatched | Domain/Application |
| Chính sách thông báo | Sự kiện nào cần thông báo, nhóm người nhận nào | Application hoặc Notification policy |
| Preference | Người dùng cho phép email, SMS hay push | Notification/Preference component |
| Template | Nội dung theo loại thông báo và ngôn ngữ | Notification component |
| Chọn kênh | Email, SMS, push, in-app | Notification router |
| Vận chuyển | SMTP, SMS gateway, APNs/FCM, WebSocket | Channel adapter |
| Theo dõi gửi | Pending, sent, failed, retry | Notification delivery component |

Một sự kiện như OrderPlaced có nghĩa là đơn hàng đã được đặt. Nó không có nghĩa email đã gửi thành công. Tách hai khái niệm này giúp nghiệp vụ không phụ thuộc vào trạng thái của nhà cung cấp thông báo.

Cũng cần tránh biến Notification Service thành nơi chứa mọi quy tắc nghiệp vụ. Thành phần thông báo có thể quyết định cách gửi và nội dung trình bày, nhưng không được tự quyết định đơn hàng có hợp lệ hoặc thanh toán có được phép hay không.

## 3. Chọn một ranh giới cộng tác ổn định

Có hai cách phổ biến để use case yêu cầu thông báo:

1. Gọi một port ứng dụng như NotificationPort với yêu cầu có kiểu.
2. Phát sự kiện nghiệp vụ và để một consumer chuyên trách quyết định có cần tạo thông báo hay không.

Cả hai đều có thể phù hợp. Lựa chọn phụ thuộc vào việc thông báo là một bước đồng bộ của use case hay một phản ứng bất đồng bộ sau khi nghiệp vụ hoàn tất.

Một port nhỏ có thể như sau:

~~~java
public interface NotificationPort {
    void request(NotificationRequest request);
}

public record NotificationRequest(
    NotificationType type,
    RecipientId recipient,
    Map<String, String> attributes,
    NotificationId idempotencyKey
) {}
~~~

Use case chỉ gửi yêu cầu mang ý nghĩa ứng dụng:

~~~java
notifications.request(
    new NotificationRequest(
        NotificationType.ORDER_CONFIRMED,
        order.customerId(),
        Map.of("orderNumber", order.number()),
        NotificationId.forOrder(order.id())
    )
);
~~~

Nó không truyền EmailMessage, SmsRequest, FcmPayload hoặc SMTP session. Các kiểu đó thuộc adapter.

Nếu use case chỉ cần ghi nhận rằng sự kiện đã xảy ra, có thể phát OrderPlaced. Notification handler lắng nghe sự kiện và tạo notification request. Trong cả hai cách, hợp đồng cần ổn định và được sở hữu bởi application hoặc module notification, không phải bởi SDK của provider.

## 4. Phân biệt domain event với notification command

Không phải mọi domain event đều cần gửi thông báo. Event diễn đạt sự thật nghiệp vụ; notification command diễn đạt yêu cầu tạo thông báo.

Ví dụ:

~~~java
public record OrderPlaced(
    OrderId orderId,
    CustomerId customerId,
    Instant occurredAt
) {}
~~~

Một handler có thể quyết định event này tạo thông báo xác nhận:

~~~java
final class OrderNotificationHandler {
    private final NotificationPort notifications;
    private final OrderDetailsQuery orders;

    void on(OrderPlaced event) {
        OrderDetails details = orders.get(event.orderId());

        notifications.request(
            NotificationRequest.orderConfirmed(
                event.customerId(),
                details.orderNumber(),
                event.orderId().value()
            )
        );
    }
}
~~~

Phân tách này hữu ích khi nhiều consumer quan tâm cùng một sự kiện. Fulfillment có thể chuẩn bị giao hàng, Analytics cập nhật số liệu, còn Notification tạo nội dung xác nhận. Order use case không cần biết tất cả consumer đó.

Tuy nhiên, đừng phát event chỉ để tránh một lời gọi hàm đơn giản nếu hệ thống không cần bất đồng bộ hoặc nhiều consumer. Event-driven design có thêm vấn đề về eventual consistency, retry, ordering và observability. Chọn mức gián tiếp phù hợp với yêu cầu thực tế.

## 5. Kiến trúc sau khi tách kênh thông báo

Sau refactor, luồng nghiệp vụ chỉ phụ thuộc vào hợp đồng ứng dụng. Notification component xử lý chính sách và định tuyến; từng adapter chịu trách nhiệm giao tiếp với provider.

~~~mermaid
flowchart TD
    U[Business use cases] --> P[Notification port or event]
    P --> N[Notification application component]
    N --> T[Template and preference policy]
    T --> R[Channel router]
    R --> E[Email adapter]
    R --> S[SMS adapter]
    R --> M[Push adapter]
    R --> I[In-app adapter]
    E --> EP[Email provider]
    S --> SP[SMS gateway]
    M --> MP[Push provider]
    I --> DB[(In-app notification store)]
~~~

Các luồng nghiệp vụ không cần thay đổi khi thêm adapter mới nếu:

- Hợp đồng thông báo không đổi.
- Chính sách chọn kênh có thể cấu hình hoặc mở rộng độc lập.
- Template và dữ liệu cần thiết đã được mô hình hóa.
- Adapter mới đáp ứng cùng contract.
- Không có quy tắc nghiệp vụ mới yêu cầu use case thay đổi.

Nếu thêm một kênh đòi hỏi thu thập dữ liệu mới từ domain, thay đổi consent hoặc thay đổi thời điểm gửi, có thể cần thay đổi nghiệp vụ có chủ đích. Mục tiêu là tránh sửa các luồng chỉ vì chi tiết vận chuyển thay đổi.

## 6. Thiết kế hợp đồng NotificationRequest vừa đủ

Request không nên chứa mọi dữ liệu của Order hoặc Customer. Nó chỉ nên mang thông tin cần để tạo nội dung và định tuyến.

Ví dụ:

~~~java
public record NotificationRequest(
    NotificationId id,
    NotificationType type,
    RecipientId recipientId,
    Map<String, String> templateData,
    Locale locale,
    Instant requestedAt
) {}
~~~

Cần quyết định:

- Notification type là enum ổn định hay key có version?
- Recipient được biểu diễn bằng ID hay địa chỉ liên lạc?
- Ai tra cứu email, số điện thoại và device token?
- Template data có phải snapshot tại thời điểm sự kiện không?
- Locale lấy từ profile hay được truyền trong request?
- Idempotency key được tạo ở đâu?
- Dữ liệu nào không được phép log hoặc lưu lâu dài?

Nếu Notification component cần địa chỉ email, có thể truy vấn ContactPreferencePort theo RecipientId. Điều này giữ địa chỉ liên lạc trong module sở hữu hồ sơ người dùng. Nếu nội dung cần snapshot như order number hoặc amount tại thời điểm đặt hàng, producer có thể truyền đúng các giá trị đó để tránh đọc lại dữ liệu đã thay đổi.

Tránh truyền toàn bộ CustomerEntity hoặc OrderEntity. Contract càng nhỏ, consumer càng ít biết về cấu trúc nội bộ.

## 7. Tách channel adapter bằng một interface chung

Mỗi kênh triển khai cùng một khả năng gửi:

~~~java
public interface NotificationChannel {
    ChannelType type();

    DeliveryResult deliver(
        RenderedNotification notification,
        DeliveryTarget target
    );
}
~~~

Email adapter:

~~~java
final class EmailNotificationAdapter implements NotificationChannel {
    private final SmtpClient smtp;

    @Override
    public ChannelType type() {
        return ChannelType.EMAIL;
    }

    @Override
    public DeliveryResult deliver(
        RenderedNotification notification,
        DeliveryTarget target
    ) {
        smtp.send(
            target.emailAddress(),
            notification.subject(),
            notification.body()
        );
        return DeliveryResult.accepted();
    }
}
~~~

SMS adapter:

~~~java
final class SmsNotificationAdapter implements NotificationChannel {
    private final SmsGateway gateway;

    @Override
    public ChannelType type() {
        return ChannelType.SMS;
    }

    @Override
    public DeliveryResult deliver(
        RenderedNotification notification,
        DeliveryTarget target
    ) {
        gateway.sendText(
            target.phoneNumber(),
            notification.plainText()
        );
        return DeliveryResult.accepted();
    }
}
~~~

Push adapter có thể cần device token, notification title, body và metadata. Những khác biệt đó được ánh xạ bên trong adapter. Notification component chỉ gọi contract chung.

Không nên làm interface quá nghèo nếu các kênh có capability khác nhau. Ví dụ, SMS không hỗ trợ rich action như push. Có thể biểu diễn capability riêng hoặc để renderer tạo nội dung tương thích với channel. Không nên giả vờ rằng mọi channel hỗ trợ mọi tính năng.

## 8. Thêm kênh mới mà không sửa các use case

Khi thêm push notification, các bước chủ yếu diễn ra ở notification module:

1. Tạo PushNotificationAdapter triển khai NotificationChannel.
2. Cấu hình Push provider client và credential.
3. Đăng ký adapter trong composition root.
4. Bổ sung routing policy để chọn push khi recipient có thiết bị hợp lệ và đã cho phép.
5. Bổ sung template hoặc renderer phù hợp.
6. Thêm contract test và integration test cho push adapter.
7. Cập nhật metric, alert và runbook.

PlaceOrderService, PaymentConfirmedHandler và ShipmentDispatchedHandler vẫn gửi cùng NotificationRequest hoặc phát cùng event như trước.

~~~mermaid
flowchart TD
    A[Existing business flows] --> B[Stable notification contract]
    B --> C[Notification router]
    C --> D[Email adapter]
    C --> E[SMS adapter]
    C --> F[New push adapter]
    F --> G[Push provider]
~~~

Điều này không bảo đảm không có bất kỳ thay đổi nào ở mọi hệ thống. Có thể cần cập nhật preference UI, consent, token registration hoặc policy nghiệp vụ. Nhưng việc thêm transport adapter không nên buộc sửa các use case chỉ để gọi SDK mới.

## 9. Chính sách chọn kênh thuộc về đâu?

Chọn kênh không nên bị rải trong từng business flow. Có thể tập trung trong NotificationPolicy hoặc ChannelRouter.

Ví dụ policy:

~~~java
public interface NotificationPolicy {
    List<ChannelType> channelsFor(
        NotificationType type,
        RecipientPreferences preferences
    );
}
~~~

Một policy có thể xét:

- Loại thông báo.
- Preference và consent của người nhận.
- Kênh có địa chỉ/token hợp lệ không.
- Mức độ khẩn cấp.
- Giới hạn gửi và quiet hours.
- Kênh ưu tiên theo loại nội dung.
- Trạng thái khả dụng của provider.

Ví dụ, thông báo marketing có thể chỉ gửi qua kênh mà người dùng đã opt-in. Thông báo bảo mật có thể có chính sách khác. Không nên áp dụng fallback sang SMS nếu người dùng chưa đồng ý nhận SMS chỉ vì email provider lỗi.

Các quy tắc về consent, thông báo bắt buộc theo pháp luật hoặc bảo mật cần được định nghĩa rõ và kiểm thử. Channel router không được tự suy diễn quyền gửi từ việc có sẵn số điện thoại hoặc device token.

## 10. Tách template khỏi business flow

Nếu mỗi use case tự tạo subject và body, thêm kênh mới sẽ buộc các luồng biết cách trình bày nội dung. Thay vào đó, Notification component có thể chọn template theo NotificationType, locale và channel.

~~~java
public interface NotificationRenderer {
    RenderedNotification render(
        NotificationType type,
        Locale locale,
        Map<String, String> attributes,
        ChannelType channel
    );
}
~~~

Ví dụ template ORDER_CONFIRMED có thể tạo:

- Email với subject, HTML body và plain text.
- SMS với nội dung ngắn.
- Push với title, body và deep link.
- In-app với nội dung đầy đủ và liên kết đến đơn hàng.

Dữ liệu template nên được kiểm soát và escape đúng theo output context. Không đưa raw HTML hoặc SDK payload từ use case vào renderer nếu không có lý do rõ.

Template cũng có version và owner. Thay đổi nội dung thông báo có thể ảnh hưởng pháp lý, thương hiệu hoặc trải nghiệm người dùng. Vì vậy, cần review và test rendering cho các locale/channel quan trọng.

## 11. Xử lý lỗi, retry và idempotency

Provider có thể từ chối request, timeout, rate limit hoặc nhận request nhưng response bị mất. Nếu business use case gọi provider đồng bộ, lỗi vận chuyển có thể làm thao tác nghiệp vụ thất bại dù nghiệp vụ đã hoàn thành.

Cần quyết định rõ semantics:

- Notification request có phải điều kiện để use case thành công không?
- Gửi thất bại có retry không?
- Retry có thể tạo thông báo trùng không?
- Khi provider timeout, trạng thái là failed hay unknown?
- Có giới hạn số lần retry và thời gian retry không?
- Khi hết retry, ai xử lý dead-letter hoặc manual replay?

Idempotency key giúp tránh gửi trùng khi cùng một yêu cầu được xử lý lại:

~~~java
NotificationId id = NotificationId.forEvent(
    "OrderPlaced",
    order.id().value()
);
~~~

Notification component có thể lưu trạng thái theo key trước khi gửi hoặc dùng provider idempotency nếu được hỗ trợ. Không nên giả định một lần timeout có nghĩa provider chưa nhận request.

Delivery state nên phân biệt các bước, chẳng hạn REQUESTED, QUEUED, ACCEPTED_BY_PROVIDER, DELIVERED, FAILED và UNKNOWN. ACCEPTED_BY_PROVIDER không đồng nghĩa người dùng đã đọc hoặc thiết bị đã hiển thị thông báo.

## 12. Dùng outbox khi cần bảo đảm sự kiện không bị mất

Nếu use case lưu đơn trong database rồi phát event ra broker, có thể xảy ra:

1. Database commit thành công.
2. Ứng dụng crash trước khi publish event.
3. Đơn đã được đặt nhưng notification không bao giờ được yêu cầu.

Outbox pattern ghi thay đổi nghiệp vụ và event record trong cùng transaction. Một publisher riêng đọc outbox rồi gửi event đến broker.

~~~mermaid
flowchart TD
    U[Place order use case] --> TX[Single database transaction]
    TX --> O[(Orders table)]
    TX --> B[(Outbox table)]
    B --> P[Outbox publisher]
    P --> Q[Message broker]
    Q --> N[Notification consumer]
    N --> D[(Delivery store)]
~~~

Consumer cần idempotent vì message broker có thể giao lại. Outbox giải quyết khoảng trống giữa database commit và publish, nhưng không bảo đảm provider cuối cùng đã gửi thông báo thành công. Delivery worker vẫn cần retry, trạng thái và quan sát.

Không cần outbox cho mọi lời gọi. Dùng khi mất event sau commit là rủi ro nghiệp vụ đáng kể và kiến trúc đã có hoặc cần cơ chế message delivery đáng tin cậy.

## 13. Kiểm soát thứ tự và tính nhất quán

Một người dùng có thể nhận event OrderPlaced và PaymentCaptured gần nhau. Nếu Notification component xử lý không đúng thứ tự, thông báo thanh toán có thể đến trước thông báo xác nhận đơn.

Cần xem xét:

- Event có version hoặc sequence theo aggregate không?
- Consumer có cần thứ tự theo orderId không?
- Có thể xử lý out-of-order bằng trạng thái hiện tại không?
- Notification có được phép gửi muộn không?
- Có nên gộp hoặc bỏ thông báo cũ khi trạng thái mới đã xuất hiện?

Không phải mọi thông báo đều cần đúng thứ tự tuyệt đối. Nhưng những thông báo có thể gây hiểu lầm cần semantics rõ. Ví dụ, không gửi “Đơn đã giao” nếu event cũ “Đang chuẩn bị” đến trễ sau đó.

Notification component có thể kiểm tra trạng thái hiện tại hoặc sequence trước khi gửi, nhưng cần cân nhắc snapshot và consistency. Nếu truy vấn trạng thái mới nhất, kết quả có thể khác dữ liệu tại thời điểm event xảy ra. Chọn một chính sách và kiểm thử rõ.

## 14. Bảo vệ preference, consent và dữ liệu cá nhân

Thêm kênh mới có thể làm thay đổi dữ liệu được thu thập và cách sử dụng dữ liệu cá nhân.

Ví dụ, push cần device token; SMS cần số điện thoại; in-app cần lưu thông báo trong tài khoản. Cần xác định:

- Người dùng đã đồng ý nhận kênh đó chưa?
- Consent có theo mục đích thông báo hay chỉ theo kênh?
- Cách thu hồi consent và đồng bộ preference?
- Ai được phép truy cập email, phone và device token?
- Dữ liệu được lưu bao lâu?
- Nội dung có chứa thông tin nhạy cảm không?
- Log và telemetry có vô tình ghi recipient hoặc token không?

Preference lookup nên qua hợp đồng của module sở hữu hồ sơ/consent. Không để từng business flow tự đọc bảng user preferences. Notification policy áp dụng kết quả preference trước khi định tuyến.

Với thông báo bảo mật hoặc giao dịch, cần phân biệt loại bắt buộc và loại có thể opt-out theo quy định của sản phẩm và pháp luật. Không dùng một boolean marketingConsent cho mọi loại thông báo.

## 15. Kiểm thử để chứng minh business flow không phụ thuộc channel

Sau khi thêm channel, cần test ở nhiều lớp.

**Unit test use case**

Dùng fake NotificationPort để xác nhận use case phát đúng yêu cầu nghiệp vụ, không phụ thuộc email/SMS:

~~~java
@Test
void placesOrderAndRequestsConfirmation() {
    InMemoryOrderRepository orders = new InMemoryOrderRepository();
    RecordingNotificationPort notifications =
        new RecordingNotificationPort();

    PlaceOrderService service =
        new PlaceOrderService(orders, notifications);

    service.execute(sampleCommand());

    assertEquals(
        NotificationType.ORDER_CONFIRMED,
        notifications.lastRequest().type()
    );
}
~~~

**Contract test cho channel adapter**

- Email adapter ánh xạ recipient, subject và body đúng.
- SMS adapter giới hạn độ dài và xử lý ký tự theo provider.
- Push adapter ánh xạ title, body và token đúng.
- Tất cả adapter trả DeliveryResult theo semantics chung.
- Timeout, rate limit và provider error được phân loại nhất quán.

**Policy test**

- Preference và consent được tôn trọng.
- Kênh không hợp lệ không được chọn.
- Fallback không vi phạm chính sách.
- Quiet hours và mức ưu tiên được áp dụng đúng.

**Integration test**

- Outbox được ghi cùng transaction khi có yêu cầu.
- Worker đọc và cập nhật trạng thái delivery.
- Duplicate event không tạo gửi trùng.
- Retry và dead-letter hoạt động như thiết kế.

**End-to-end test**

- Một vài hành trình quan trọng xác nhận thông báo đến đúng nơi trong môi trường tích hợp. Không cần kiểm tra mọi tổ hợp channel ở E2E nếu contract và adapter test đã bao phủ.

## 16. Triển khai thêm kênh theo từng bước

Một rollout an toàn có thể gồm:

1. **Kiểm kê luồng hiện tại:** tìm tất cả nơi gọi email/SMS provider trực tiếp.
2. **Phân loại thông báo:** xác định loại sự kiện, người nhận, mức độ và nội dung.
3. **Định nghĩa contract:** tạo NotificationRequest hoặc event với dữ liệu tối thiểu.
4. **Tạo Notification component:** tập trung template, preference, routing và delivery tracking.
5. **Bọc kênh hiện tại:** chuyển EmailClient hiện tại thành EmailNotificationAdapter.
6. **Chuyển một luồng thí điểm:** thay lời gọi provider trực tiếp bằng port/event.
7. **Kiểm thử tương đương:** so sánh nội dung, thời điểm và người nhận trước/sau.
8. **Chuyển từng luồng còn lại:** giữ thay đổi nhỏ và có thể rollback.
9. **Thêm kênh mới:** triển khai adapter, routing và template.
10. **Canary hoặc rollout theo nhóm:** giới hạn traffic và quan sát lỗi.
11. **Gỡ code cũ:** chỉ xóa direct provider calls sau khi mọi luồng đã chuyển.
12. **Theo dõi vận hành:** metric, alert, retry backlog và delivery outcomes.

Không nên triển khai một Notification Service lớn trước khi hiểu các loại thông báo và semantics. Có thể bắt đầu bằng module nội bộ và tách thành service độc lập khi có nhu cầu scale, ownership hoặc deployment riêng.

## 17. Đo lường kết quả sau refactor

Hãy so sánh trước và sau bằng các chỉ báo thực tế:

| Chỉ báo | Trước | Sau mong đợi |
|---|---|---|
| Business flows import provider SDK | Nhiều luồng | Chỉ channel adapter |
| Nơi chứa routing logic | Rải rác | Notification policy/router |
| Thay provider | Sửa nhiều use case | Thay adapter/config |
| Thêm channel | Sửa từng luồng | Thêm adapter và policy |
| Kiểm thử nghiệp vụ | Cần mock provider cụ thể | Fake notification contract |
| Preference handling | Lặp ở từng luồng | Một policy có owner |
| Retry/idempotency | Không nhất quán | Delivery component quản lý |
| Observability | Log rải rác | Trạng thái và metric thống nhất |

Không chỉ đo số file bị sửa. Nếu thêm một channel mới mà cần sửa tất cả business flow, contract hoặc boundary chưa đủ ổn định. Nếu notification module trở thành nơi chứa quy tắc đặt hàng, thanh toán và bảo mật, nó đã nhận quá nhiều trách nhiệm.

## 18. Những sai lầm thường gặp

**Thay EmailClient bằng một interface nhưng vẫn gọi interface ở mọi use case với payload provider-specific.** Coupling chỉ được chuyển sang một kiểu khác. Dùng contract có ý nghĩa ứng dụng.

**Để từng use case tự chọn SMS hay email.** Routing logic tiếp tục bị phân tán. Tập trung policy ở notification boundary.

**Coi domain event là lệnh gửi email.** Event nghiệp vụ bị gắn với một kênh. Giữ event diễn đạt sự thật và để consumer quyết định thông báo.

**Đưa toàn bộ Customer hoặc Order entity vào NotificationRequest.** Payload quá rộng và lộ dữ liệu. Truyền ID và snapshot tối thiểu cần thiết.

**Dùng fallback bất kể consent.** Người dùng có thể nhận thông báo qua kênh họ chưa cho phép. Preference và consent phải là điều kiện của routing policy.

**Retry không có idempotency.** Một timeout có thể dẫn đến thông báo trùng. Dùng notification ID ổn định và theo dõi delivery state.

**Đánh đồng accepted với delivered.** Provider nhận request không chứng minh thiết bị hoặc người dùng đã nhận. Phân biệt trạng thái kỹ thuật.

**Gọi provider đồng bộ sau database commit mà không có recovery.** Ứng dụng crash có thể làm mất thông báo. Cân nhắc outbox hoặc durable queue.

**Tạo microservice quá sớm.** Network, deployment và observability làm tăng độ phức tạp trước khi có nhu cầu. Có thể bắt đầu bằng module có boundary rõ.

**Thêm channel nhưng không đo hiệu quả.** Lỗi, quota hoặc delivery delay có thể bị bỏ sót. Theo dõi metric theo channel và loại thông báo.

## 19. Checklist review trước khi merge

| Câu hỏi | Bằng chứng cần có |
|---|---|
| Business flow còn gọi SDK trực tiếp không? | Dependency scan và code review |
| Contract thông báo có ổn định không? | Port/event type thuộc application |
| Payload có tối thiểu không? | Review field và data classification |
| Routing có tập trung không? | Policy/router test |
| Consent và preference có được tôn trọng không? | Test cho từng loại thông báo |
| Adapter có cùng semantics không? | Contract test |
| Retry có an toàn không? | Idempotency và failure test |
| Event có thể bị mất sau commit không? | Outbox/durable delivery nếu cần |
| Thêm channel có cần sửa use case không? | Diff và architecture test |
| Có metric và runbook không? | Dashboard, alert và vận hành |

## Kết luận

Có thể thêm kênh thông báo mà không sửa nhiều luồng nghiệp vụ khi các luồng chỉ công bố sự kiện hoặc yêu cầu thông báo qua một hợp đồng ổn định. Notification component quản lý template, preference, routing và delivery; từng adapter xử lý giao tiếp với email, SMS, push hoặc in-app provider. Outbox, retry và idempotency được bổ sung khi yêu cầu tin cậy cần đến chúng. Thêm kênh mới khi đó chủ yếu là thêm adapter, cấu hình, policy và kiểm thử ở ranh giới. Nghiệp vụ vẫn quyết định điều gì đã xảy ra; chi tiết gửi thông báo có thể thay đổi độc lập trong phạm vi hợp đồng đã công bố.
