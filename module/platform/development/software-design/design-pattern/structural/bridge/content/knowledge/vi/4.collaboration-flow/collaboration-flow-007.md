# Thiết kế kết quả trả về và cách lỗi đi qua cầu nối

## Vì sao luồng kết quả là một phần của thiết kế Bridge

Trong mẫu **Bridge**, client gọi một thao tác ở phía abstraction. Abstraction phối hợp công việc rồi gọi qua interface `Implementor`; đối tượng `ConcreteImplementor` thực hiện thao tác bằng công nghệ hoặc tài nguyên cụ thể. Khi lời gọi kết thúc, kết quả và lỗi đi ngược qua cùng chuỗi cộng tác.

Nếu chỉ thiết kế chiều gọi mà bỏ qua chiều trả về, abstraction dễ bị phụ thuộc vào kiểu dữ liệu hoặc ngoại lệ riêng của từng backend. Ví dụ, `EmailChannel` có thể trả về mã của nhà cung cấp email, còn `PushChannel` trả về mã của dịch vụ thông báo đẩy. Khi đó client phải biết đang dùng kênh nào để diễn giải kết quả, làm mất tính độc lập giữa hai chiều của Bridge.

Một hợp đồng tốt quy định rõ:

- Thao tác có thể thành công theo nghĩa nào: đã được tiếp nhận, đã gửi đi hay đã được bên nhận xác nhận.
- Những lỗi nghiệp vụ hoặc vận hành nào được biểu diễn thành kết quả thất bại.
- Thông tin nào được giữ trong hợp đồng chung và thông tin nào phải ở lại trong concrete implementor.
- Khi nào trả về một kết quả thất bại, khi nào ném ngoại lệ và ai chịu trách nhiệm xử lý tiếp.

Ví dụ trong bài dùng abstraction thông báo và hai implementation là email, push. Khi phương thức của provider trả về thành công, ví dụ chỉ xác nhận yêu cầu đã được provider tiếp nhận. Nó không khẳng định email đã vào hộp thư hay thông báo push đã hiển thị trên thiết bị.

## Luồng cộng tác và chiều trả về

Các vai trò tham gia:

| Vai trò | Thành phần ví dụ | Trách nhiệm |
| --- | --- | --- |
| Client | Mã gọi thông báo | Gửi yêu cầu và diễn giải kết quả nghiệp vụ. |
| Abstraction | `Notification` | Kiểm tra yêu cầu, áp dụng chính sách thông báo và chuyển kết quả về dạng nghiệp vụ. |
| RefinedAbstraction | `StandardNotification`, `UrgentNotification` | Bổ sung cách xử lý nội dung theo loại thông báo. |
| Implementor | `MessageChannel` | Định nghĩa thao tác gửi chung và kiểu kết quả ở mức hợp đồng. |
| ConcreteImplementor | `EmailChannel`, `PushChannel` | Gọi dịch vụ cụ thể và chuyển phản hồi kỹ thuật sang kết quả trung lập. |

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Notification abstraction
    participant I as MessageChannel implementor
    participant P as Email or Push provider
    C->>A: send(destination, content)
    A->>A: Validate and apply notification policy
    A->>I: send(destination, content)
    I->>P: Call provider API
    alt Provider accepts request
        P-->>I: Provider reference
        I-->>A: ChannelResult.accepted(reference)
        A-->>C: NotificationResult.accepted(reference)
    else Expected provider failure
        P-->>I: Provider exception
        I-->>A: ChannelResult.failed(code, retryable)
        A-->>C: NotificationResult.failed(error, retryable)
    end
```

Lời gọi đi từ client đến abstraction rồi qua implementor. Kết quả quay về theo chiều ngược lại. Concrete implementor hiểu API và lỗi của provider; abstraction hiểu hợp đồng chung và chính sách của ứng dụng; client chỉ cần hiểu kết quả nghiệp vụ mà abstraction công bố.

## Thiết kế hợp đồng kết quả

Không nên đưa các kiểu như `VendorEmailException`, `PushSdkResponse` hoặc mã lỗi riêng của nhà cung cấp vào interface `MessageChannel`. Hãy xác định các kết quả chung mà mọi kênh có thể biểu diễn.

Ví dụ có hai tầng kết quả:

| Kiểu kết quả | Được dùng ở đâu | Nội dung |
| --- | --- | --- |
| `ChannelResult` | Hợp đồng implementor | Provider đã tiếp nhận yêu cầu hay từ chối; mã lỗi trung lập; có thể thử lại hay không. |
| `NotificationResult` | Hợp đồng abstraction | Yêu cầu thông báo được chấp nhận hay thất bại theo ngữ nghĩa ứng dụng; mã lỗi nghiệp vụ và thông tin tham chiếu nếu có. |

Hai tầng không bắt buộc phải tồn tại trong mọi Bridge. Có thể dùng một kiểu kết quả nếu ý nghĩa ở hai phía giống nhau. Tách chúng khi abstraction cần chuyển đổi lỗi kỹ thuật thành ngữ nghĩa nghiệp vụ hoặc áp dụng chính sách riêng.

Trong ví dụ này, `ChannelResult` không chứa tên lớp SDK, HTTP response hoặc thông điệp lỗi thô. Concrete implementor chuyển thông tin cần thiết sang `ChannelError`. Abstraction ánh xạ mã đó sang `NotificationError`, để client không phải biết backend đang dùng.

Một kết quả thành công cần có ngữ nghĩa chính xác. `ACCEPTED` nghĩa là provider đã nhận yêu cầu xử lý và có thể cung cấp mã tham chiếu. Nếu việc giao đến người nhận diễn ra bất đồng bộ, trạng thái cuối cùng phải được cập nhật qua callback, event hoặc thao tác truy vấn riêng. Không nên trả `DELIVERED` ngay khi API chỉ xác nhận tiếp nhận.

## Ví dụ Java: trả kết quả qua Bridge

Ví dụ sau dùng các kiểu lồng trong một lớp để có thể đặt trong một tệp Java duy nhất. `EmailChannel` và `PushChannel` gọi gateway tương ứng, bắt ngoại lệ provider đã biết và chuyển nó thành `ChannelResult`. `Notification` kiểm tra yêu cầu, chuyển lỗi sang ngữ nghĩa nghiệp vụ rồi trả `NotificationResult` cho client.

```java
import java.util.Objects;

public class BridgeResultExample {
    enum ChannelError {
        INVALID_DESTINATION,
        RATE_LIMITED,
        TEMPORARILY_UNAVAILABLE,
        AUTHENTICATION_FAILED,
        UNKNOWN
    }

    enum NotificationError {
        INVALID_REQUEST,
        INVALID_DESTINATION,
        TEMPORARY_FAILURE,
        CHANNEL_CONFIGURATION,
        UNKNOWN
    }

    static final class ChannelResult {
        private final String providerReference;
        private final ChannelError errorCode;
        private final boolean retryable;

        private ChannelResult(
                String providerReference,
                ChannelError errorCode,
                boolean retryable) {
            this.providerReference = providerReference;
            this.errorCode = errorCode;
            this.retryable = retryable;
        }

        static ChannelResult accepted(String providerReference) {
            return new ChannelResult(
                    Objects.requireNonNull(providerReference, "providerReference"),
                    null,
                    false);
        }

        static ChannelResult failed(ChannelError errorCode, boolean retryable) {
            return new ChannelResult(
                    null,
                    Objects.requireNonNull(errorCode, "errorCode"),
                    retryable);
        }

        boolean isAccepted() {
            return errorCode == null;
        }

        String getProviderReference() {
            return providerReference;
        }

        ChannelError getErrorCode() {
            return errorCode;
        }

        boolean isRetryable() {
            return retryable;
        }
    }

    static final class NotificationResult {
        private final boolean accepted;
        private final String providerReference;
        private final NotificationError error;
        private final boolean retryable;

        private NotificationResult(
                boolean accepted,
                String providerReference,
                NotificationError error,
                boolean retryable) {
            this.accepted = accepted;
            this.providerReference = providerReference;
            this.error = error;
            this.retryable = retryable;
        }

        static NotificationResult accepted(String providerReference) {
            return new NotificationResult(
                    true,
                    Objects.requireNonNull(providerReference, "providerReference"),
                    null,
                    false);
        }

        static NotificationResult failed(
                NotificationError error,
                boolean retryable) {
            return new NotificationResult(
                    false,
                    null,
                    Objects.requireNonNull(error, "error"),
                    retryable);
        }

        boolean isAccepted() {
            return accepted;
        }

        String getProviderReference() {
            return providerReference;
        }

        NotificationError getError() {
            return error;
        }

        boolean isRetryable() {
            return retryable;
        }
    }

    static final class ProviderException extends Exception {
        private final ChannelError errorCode;
        private final boolean retryable;

        ProviderException(ChannelError errorCode, boolean retryable) {
            super("Provider operation failed");
            this.errorCode = Objects.requireNonNull(errorCode, "errorCode");
            this.retryable = retryable;
        }

        ChannelError getErrorCode() {
            return errorCode;
        }

        boolean isRetryable() {
            return retryable;
        }
    }

    interface EmailGateway {
        String submit(String address, String content) throws ProviderException;
    }

    interface PushGateway {
        String publish(String deviceToken, String content) throws ProviderException;
    }

    interface MessageChannel {
        ChannelResult send(String destination, String content);
    }

    static final class EmailChannel implements MessageChannel {
        private final EmailGateway gateway;

        EmailChannel(EmailGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
        }

        @Override
        public ChannelResult send(String destination, String content) {
            try {
                String reference = gateway.submit(destination, content);
                return ChannelResult.accepted(reference);
            } catch (ProviderException ex) {
                return ChannelResult.failed(ex.getErrorCode(), ex.isRetryable());
            }
        }
    }

    static final class PushChannel implements MessageChannel {
        private final PushGateway gateway;

        PushChannel(PushGateway gateway) {
            this.gateway = Objects.requireNonNull(gateway, "gateway");
        }

        @Override
        public ChannelResult send(String destination, String content) {
            try {
                String reference = gateway.publish(destination, content);
                return ChannelResult.accepted(reference);
            } catch (ProviderException ex) {
                return ChannelResult.failed(ex.getErrorCode(), ex.isRetryable());
            }
        }
    }

    static abstract class Notification {
        private final MessageChannel channel;

        protected Notification(MessageChannel channel) {
            this.channel = Objects.requireNonNull(channel, "channel");
        }

        protected final NotificationResult dispatch(
                String destination,
                String content) {
            if (destination == null || destination.trim().isEmpty()
                    || content == null || content.trim().isEmpty()) {
                return NotificationResult.failed(
                        NotificationError.INVALID_REQUEST, false);
            }

            ChannelResult channelResult = channel.send(destination, content);
            if (channelResult == null) {
                throw new IllegalStateException(
                        "MessageChannel must return a non-null result");
            }

            if (channelResult.isAccepted()) {
                return NotificationResult.accepted(
                        channelResult.getProviderReference());
            }

            return NotificationResult.failed(
                    mapError(channelResult.getErrorCode()),
                    channelResult.isRetryable());
        }

        private static NotificationError mapError(ChannelError error) {
            switch (error) {
                case INVALID_DESTINATION:
                    return NotificationError.INVALID_DESTINATION;
                case RATE_LIMITED:
                case TEMPORARILY_UNAVAILABLE:
                    return NotificationError.TEMPORARY_FAILURE;
                case AUTHENTICATION_FAILED:
                    return NotificationError.CHANNEL_CONFIGURATION;
                case UNKNOWN:
                default:
                    return NotificationError.UNKNOWN;
            }
        }

        public abstract NotificationResult send(
                String destination,
                String content);
    }

    static final class StandardNotification extends Notification {
        StandardNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public NotificationResult send(String destination, String content) {
            return dispatch(destination, content);
        }
    }

    static final class UrgentNotification extends Notification {
        UrgentNotification(MessageChannel channel) {
            super(channel);
        }

        @Override
        public NotificationResult send(String destination, String content) {
            if (content == null || content.trim().isEmpty()) {
                return NotificationResult.failed(
                        NotificationError.INVALID_REQUEST, false);
            }
            return dispatch(destination, "[URGENT] " + content);
        }
    }

    public static void main(String[] args) {
        EmailGateway emailGateway = (address, content) -> "email-1001";
        Notification standard = new StandardNotification(
                new EmailChannel(emailGateway));

        NotificationResult accepted = standard.send(
                "team@example.com", "Deployment completed");
        if (accepted.isAccepted()) {
            System.out.println("Accepted: " + accepted.getProviderReference());
        }

        PushGateway pushGateway = (token, content) -> {
            throw new ProviderException(ChannelError.RATE_LIMITED, true);
        };
        Notification urgent = new UrgentNotification(
                new PushChannel(pushGateway));

        NotificationResult failed = urgent.send(
                "device-token", "Service needs attention");
        if (!failed.isAccepted()) {
            System.out.println("Failure: " + failed.getError());
            System.out.println("Retryable: " + failed.isRetryable());
        }
    }
}
```

### Đọc luồng kết quả trong ví dụ

1. Client gọi `Notification.send`. Client chỉ nhận `NotificationResult`, không nhìn thấy `EmailGateway`, `PushGateway` hoặc `ProviderException`.
2. `StandardNotification` và `UrgentNotification` là các refined abstraction. Chúng áp dụng cách xử lý nội dung riêng rồi gọi `dispatch`.
3. `dispatch` kiểm tra dữ liệu đầu vào. Yêu cầu sai được trả về thành `INVALID_REQUEST` trước khi gọi backend.
4. `MessageChannel` là implementor. Đối tượng thực tế có thể là `EmailChannel` hoặc `PushChannel`.
5. Concrete implementor gọi gateway và chuyển `ProviderException` đã biết thành `ChannelResult.failed`. Mã lỗi được giữ ở mức trung lập.
6. Abstraction chuyển `ChannelError` thành `NotificationError`, rồi trả kết quả nghiệp vụ về client.

Hai kênh có thể thay thế cho nhau vì đều tuân thủ cùng interface. Các loại thông báo cũng không phải biết chi tiết của từng kênh. Nếu thêm `SmsChannel`, lớp đó chỉ cần thực hiện `MessageChannel` và ánh xạ lỗi của nhà cung cấp SMS sang `ChannelError`.

## Quyết định giữa kết quả thất bại và ngoại lệ

Không phải mọi tình huống đều nên được biểu diễn theo cùng một cách. Hãy phân biệt lỗi dự kiến trong hoạt động bình thường với lỗi cho thấy chương trình hoặc hợp đồng bị vi phạm.

| Tình huống | Cách biểu diễn phù hợp | Nơi xử lý chính |
| --- | --- | --- |
| Nội dung hoặc địa chỉ không hợp lệ theo quy tắc ứng dụng | `NotificationResult.failed(INVALID_REQUEST, false)` | Abstraction kiểm tra trước khi gọi implementor. |
| Provider từ chối địa chỉ đích | `ChannelResult.failed(INVALID_DESTINATION, false)` rồi ánh xạ sang kết quả nghiệp vụ | Concrete implementor chuyển lỗi provider sang hợp đồng chung. |
| Provider giới hạn tốc độ hoặc tạm ngừng | Kết quả thất bại có `retryable=true` | Concrete implementor phân loại; abstraction chuyển tiếp; client hoặc tầng điều phối quyết định thử lại. |
| Cấu hình thông tin xác thực của kênh sai | Kết quả thất bại không tự động thử lại | Concrete implementor phân loại; tầng vận hành sửa cấu hình. |
| Implementor trả về `null` dù hợp đồng yêu cầu kết quả | Ngoại lệ chỉ ra vi phạm hợp đồng | Abstraction phát hiện và báo lỗi lập trình. |
| Lỗi lập trình không dự kiến như `NullPointerException` | Để ngoại lệ lan tới ranh giới xử lý lỗi của ứng dụng | Error handler cấp cao ghi nhận và xử lý theo chính sách hệ thống. |

Quy tắc thực hành:

- Dùng **kết quả thất bại** cho những tình huống mà client cần ra quyết định như từ chối, thử lại hoặc yêu cầu người dùng sửa dữ liệu.
- Dùng **ngoại lệ** cho lỗi bất thường hoặc vi phạm hợp đồng mà luồng nghiệp vụ bình thường không nên tiếp tục như thể đã nhận được kết quả hợp lệ.
- Concrete implementor chỉ bắt những ngoại lệ provider mà nó hiểu và có thể ánh xạ chính xác. Không bắt mọi `Exception` rồi trả về `UNKNOWN`, vì cách đó có thể che giấu lỗi lập trình.
- Không bỏ qua lỗi và trả về kết quả thành công giả. Nếu không thể hoàn thành thao tác, thông tin thất bại phải đi đến nơi có trách nhiệm xử lý.

Nếu cần ghi log hoặc giữ nguyên nguyên nhân kỹ thuật để điều tra, concrete implementor có thể ghi nhận exception cùng mã tương quan và thông tin không nhạy cảm. Kết quả công khai vẫn nên dùng mã lỗi ổn định, tránh đưa token, địa chỉ riêng tư hoặc thông điệp nội bộ của provider cho client cuối.

## Ai chịu trách nhiệm thử lại?

`retryable` là tín hiệu về khả năng thử lại, không phải mệnh lệnh phải thử lại ngay. Concrete implementor có thông tin để nhận diện lỗi tạm thời của provider. Abstraction hoặc tầng điều phối cấp cao có thể áp dụng chính sách như số lần thử tối đa, khoảng chờ tăng dần và thời hạn tổng thể.

Trước khi thử lại, cần xem thao tác có an toàn khi lặp hay không. Nếu provider đã tiếp nhận yêu cầu nhưng phản hồi bị mất trên đường về, lần gửi tiếp theo có thể tạo thông báo trùng. Với thao tác không idempotent, hãy dùng idempotency key hoặc cơ chế đối soát theo mã yêu cầu trước khi gửi lại. Không nên coi mọi timeout là bằng chứng chắc chắn rằng provider chưa xử lý yêu cầu.

Trong ví dụ, `Notification` chỉ chuyển tiếp cờ `retryable`; nó không tự lặp lời gọi. Cách này giữ chính sách retry ở nơi có đủ ngữ cảnh về nghiệp vụ và tránh để từng backend tự tạo ra chính sách khác nhau.

## Giữ hợp đồng ổn định khi thêm backend

Khi thêm một concrete implementor, hãy kiểm tra các câu hỏi sau:

1. Backend mới có thể biểu diễn mọi kết quả thành công và thất bại trong hợp đồng chung không?
2. Mã lỗi riêng của backend có thể ánh xạ rõ ràng sang `ChannelError` hay cần mở rộng hợp đồng?
3. Backend xác nhận đã tiếp nhận, đã xử lý hay đã giao thành công? Tên trạng thái trả về có phản ánh đúng mức xác nhận đó không?
4. Các thao tác có thể thử lại có cần idempotency key, mã tương quan hoặc kiểm tra trạng thái trước khi gửi lại không?
5. Backend có cần giữ tài nguyên, xử lý bất đồng bộ hoặc phát sự kiện kết quả cuối cùng không?

Nếu một backend không thể hỗ trợ ngữ nghĩa của hợp đồng, đừng trả kết quả giả chỉ để thỏa mãn interface. Hãy điều chỉnh ranh giới `Implementor`, tách interface theo năng lực hoặc xác định tổ hợp abstraction–implementation đó không hợp lệ.

## Kiểm thử chiều đi và chiều về

Kiểm thử Bridge cần kiểm tra cả lời gọi xuống implementor lẫn cách kết quả quay lại abstraction.

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Kênh chấp nhận yêu cầu | Abstraction trả `NotificationResult.accepted` và giữ mã tham chiếu. |
| Kênh từ chối địa chỉ | Mã lỗi kỹ thuật được ánh xạ sang `INVALID_DESTINATION`; không có ngoại lệ provider lọt ra client. |
| Kênh tạm thời bị giới hạn | Kết quả có `retryable=true` và abstraction không tự gửi lặp ngoài chính sách đã định. |
| Yêu cầu đầu vào sai | Abstraction trả `INVALID_REQUEST` và implementor không bị gọi. |
| Implementor trả `null` | Abstraction phát hiện vi phạm hợp đồng thay vì trả thành công hoặc thất bại không rõ nghĩa. |
| Ngoại lệ lập trình không dự kiến | Ngoại lệ lan đến error handler cấp cao; không bị biến thành lỗi nghiệp vụ thông thường. |
| Thay email bằng push | Client vẫn dùng cùng kiểu kết quả và không cần kiểm tra loại concrete implementor. |

Có thể dùng một `MessageChannel` giả trong unit test để lần lượt trả kết quả thành công, lỗi có thể thử lại và lỗi không thể thử lại. Kiểm thử riêng `EmailChannel` và `PushChannel` xác nhận ngoại lệ provider được ánh xạ đúng. Kiểm thử abstraction xác nhận mã lỗi kỹ thuật được chuyển sang mã lỗi nghiệp vụ theo quy tắc đã định.

## Checklist thiết kế

Trước khi hoàn tất luồng cộng tác của một Bridge, hãy xác nhận:

1. Interface `Implementor` quy định rõ kiểu kết quả, ý nghĩa thành công và các loại thất bại có thể xảy ra.
2. Kết quả không để lộ kiểu dữ liệu hoặc ngoại lệ riêng của backend.
3. Concrete implementor chuyển lỗi kỹ thuật đã biết thành kết quả trung lập và không che giấu lỗi lập trình.
4. Abstraction áp dụng chính sách nghiệp vụ và ánh xạ kết quả về ngữ nghĩa mà client hiểu.
5. Kết quả phân biệt rõ đã tiếp nhận với đã hoàn tất hoặc đã giao thành công.
6. Trách nhiệm retry, timeout, logging và xử lý lỗi bất thường được đặt ở đúng tầng.
7. Kiểm thử bao phủ cả chiều gọi xuống và chiều kết quả quay về.

Bridge chỉ giữ được tính độc lập khi cả hai chiều của lời gọi đều có hợp đồng rõ ràng. Thiết kế tốt cho phép thay một concrete implementor mà client vẫn hiểu kết quả theo cùng ngữ nghĩa, đồng thời lỗi được chuyển đến đúng tầng có đủ thông tin và trách nhiệm để xử lý.
