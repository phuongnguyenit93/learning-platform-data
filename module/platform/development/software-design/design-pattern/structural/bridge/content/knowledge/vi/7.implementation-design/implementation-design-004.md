# Tái sử dụng mã giữa các implementation mà không tạo phụ thuộc ngược

Trong mẫu Bridge, nhiều **ConcreteImplementor** có thể cần cùng một đoạn xử lý: chuẩn hóa dữ liệu, kiểm tra đầu vào, ghi log, đo thời gian, áp dụng chính sách thử lại hoặc chuyển đổi định dạng. Ta có thể tái sử dụng phần chung đó bằng helper, collaborator được tiêm vào, decorator hoặc một lớp cơ sở phù hợp. Điều quan trọng là phần dùng chung phải phục vụ hợp đồng Implementor và các implementation, không kéo chúng phụ thuộc ngược vào Abstraction.

Ví dụ, `EmailSender` và `SmsSender` đều có thể chuẩn hóa nội dung trước khi gửi. Hai lớp có thể dùng chung `MessagePolicy`, trong khi vẫn giữ riêng thao tác gọi dịch vụ email và SMS. `Notification` chỉ biết interface `MessageSender`; nó không cần biết `MessagePolicy`, `EmailSender` hay `SmsSender` hoạt động thế nào.

## 1. Giữ đúng chiều phụ thuộc

Bridge có hai chiều biến thể. Abstraction mô tả hành vi cấp cao cho client; Implementor mô tả các thao tác nền tảng mà Abstraction cần. ConcreteImplementor thực hiện hợp đồng Implementor.

Khi tái sử dụng mã giữa các ConcreteImplementor, hãy giữ nguyên ranh giới đó:

- Abstraction phụ thuộc vào hợp đồng Implementor.
- ConcreteImplementor triển khai hợp đồng và có thể dùng các thành phần hỗ trợ chung.
- Thành phần hỗ trợ chung chỉ phụ thuộc vào kiểu dữ liệu, interface hoặc thư viện nền tảng mà nó thực sự cần.
- Thành phần triển khai và hỗ trợ không gọi ngược vào Abstraction hoặc các lớp refined abstraction.
- Nơi khởi tạo ứng dụng có thể biết cả Abstraction lẫn ConcreteImplementor để lắp ghép chúng.

Sơ đồ chiều phụ thuộc:

```mermaid
flowchart TD
    Client --> Abstraction
    Abstraction --> Implementor
    EmailSender --> Implementor
    SmsSender --> Implementor
    EmailSender --> SharedSupport
    SmsSender --> SharedSupport
    CompositionRoot --> Abstraction
    CompositionRoot --> EmailSender
    CompositionRoot --> SmsSender
```

Mũi tên biểu diễn quan hệ sử dụng hoặc phụ thuộc. `SharedSupport` không có mũi tên về `Abstraction`. `CompositionRoot` là điểm lắp ghép nên có thể biết các class ở cả hai phía mà không làm rò rỉ chi tiết đó vào các lớp nghiệp vụ.

Nếu `EmailSender` gọi `notification.formatMessage()` hoặc nhận cả một đối tượng `Notification` để lấy dữ liệu, implementation đã biết về abstraction. Khi đó, thay đổi API của abstraction có thể buộc backend thay đổi theo, và hai chiều Bridge không còn độc lập. Thông tin cần thiết nên được truyền qua các tham số hoặc kiểu dữ liệu trung lập trong hợp đồng Implementor.

## 2. Những cách tái sử dụng phù hợp

### 2.1. Helper không trạng thái

Một helper thuần phù hợp với logic nhỏ, xác định và không cần giữ trạng thái theo từng lần gửi, chẳng hạn chuẩn hóa chuỗi, tính checksum hoặc kiểm tra định dạng chung. Có thể dùng phương thức tĩnh hoặc một đối tượng dùng chung.

Ví dụ, `MessagePolicy` có thể loại bỏ khoảng trắng thừa và kiểm tra nội dung rỗng. Helper này không cần biết nội dung sẽ đi qua email hay SMS. Quy tắc riêng của từng kênh, như giới hạn độ dài SMS hoặc kiểm tra địa chỉ email, vẫn thuộc implementation tương ứng.

### 2.2. Collaborator được tiêm vào

Khi logic chung có cấu hình, phụ thuộc hoặc cần thay thế trong kiểm thử, hãy biểu diễn nó thành một collaborator và truyền qua constructor. Ví dụ: `RetryPolicy`, `Clock`, `MetricsRecorder`, `PayloadEncoder` hoặc `CredentialProvider`.

Hai ConcreteImplementor có thể dùng cùng một instance nếu collaborator an toàn khi chia sẻ và không giữ trạng thái riêng cho một lần gọi. Nếu có trạng thái theo request, hãy tạo instance theo phạm vi phù hợp hoặc truyền dữ liệu qua tham số. Không chia sẻ một đối tượng mutable giữa nhiều luồng nếu chưa có quy tắc đồng bộ rõ ràng.

### 2.3. Decorator trên hợp đồng Implementor

Một decorator triển khai cùng interface Implementor và bọc một implementation khác. Cách này phù hợp với hành vi dùng chung như retry, logging, metrics, tracing hoặc caching. Decorator chỉ biết interface và delegate, không cần biết lớp abstraction đang sử dụng nó.

Ví dụ, `RetryingMessageSender` có thể bọc `EmailSender` hoặc `SmsSender`. `Notification` vẫn nhận `MessageSender`, nên việc thêm retry không làm thay đổi abstraction. Cần cẩn trọng với thao tác có tác dụng phụ: chỉ retry lỗi được xác định là tạm thời và có thể lặp an toàn. Nếu backend đã gửi thành công nhưng phản hồi bị mất, retry có thể tạo tin nhắn trùng; khi đó cần idempotency key hoặc chính sách xử lý phù hợp.

### 2.4. Lớp cơ sở dùng chung

Có thể dùng abstract base class ở phía implementation khi nhiều implementation thật sự chia sẻ một quy trình ổn định hoặc một bất biến chung. Lớp cơ sở chỉ nên phụ thuộc vào hợp đồng Implementor và các kiểu trung lập. Ví dụ, một `AbstractBufferedSender` có thể giữ quy tắc flush bộ đệm nếu mọi implementation trong nhóm đều có cùng vòng đời đó.

Không nên tạo lớp cha chỉ để gom vài dòng trùng lặp. Kế thừa tạo quan hệ chặt và Java chỉ cho một lớp cha trực tiếp; helper hoặc composition thường linh hoạt hơn. Nếu hai backend có vòng đời, chính sách lỗi hoặc khả năng khác nhau, hãy để chúng dùng collaborator chung thay vì ép chúng vào cùng một superclass.

## 3. Ví dụ Java: dùng chung chính sách giữa EmailSender và SmsSender

Trong ví dụ này, `MessageSender` là hợp đồng Implementor. `Notification` là Abstraction. Hai ConcreteImplementor dùng chung `MessagePolicy`, nhưng mỗi lớp vẫn chịu trách nhiệm cho hành vi đặc thù của kênh.

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

record PreparedMessage(String recipient, String content) {}

final class MessagePolicy {
    PreparedMessage prepare(String recipient, String content) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("Recipient is required");
        }
        if (content == null || content.isBlank()) {
            throw new IllegalArgumentException("Content is required");
        }

        return new PreparedMessage(recipient.trim(), content.strip());
    }
}

interface EmailGateway {
    void deliver(String address, String content);
}

interface SmsGateway {
    void deliver(String phoneNumber, String content);
}

final class EmailSender implements MessageSender {
    private final EmailGateway gateway;
    private final MessagePolicy policy;

    EmailSender(EmailGateway gateway, MessagePolicy policy) {
        this.gateway = Objects.requireNonNull(gateway);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public void send(String recipient, String content) {
        PreparedMessage message = policy.prepare(recipient, content);
        if (!message.recipient().contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
        gateway.deliver(message.recipient(), message.content());
    }
}

final class SmsSender implements MessageSender {
    private static final int MAX_SMS_LENGTH = 160;

    private final SmsGateway gateway;
    private final MessagePolicy policy;

    SmsSender(SmsGateway gateway, MessagePolicy policy) {
        this.gateway = Objects.requireNonNull(gateway);
        this.policy = Objects.requireNonNull(policy);
    }

    @Override
    public void send(String recipient, String content) {
        PreparedMessage message = policy.prepare(recipient, content);
        if (!message.recipient().matches("\\+?[0-9]{8,15}")) {
            throw new IllegalArgumentException("Invalid phone number");
        }
        if (message.content().length() > MAX_SMS_LENGTH) {
            throw new IllegalArgumentException("SMS content is too long");
        }
        gateway.deliver(message.recipient(), message.content());
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender);
    }

    protected abstract String format(String message);

    public final void sendTo(String recipient, String message) {
        sender.send(recipient, format(message));
    }
}

final class UrgentNotification extends Notification {
    UrgentNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[URGENT] " + message;
    }
}
```

`MessagePolicy` chỉ chuẩn hóa dữ liệu chung. Nó không import `Notification`, không nhận `UrgentNotification` và không biết có bao nhiêu loại abstraction. `EmailSender` tự kiểm tra địa chỉ email; `SmsSender` tự kiểm tra số điện thoại và giới hạn độ dài. Các chi tiết đặc thù không bị đẩy vào helper chỉ vì hai lớp cùng sử dụng nó.

Hai gateway interface mô tả điểm gọi ra dịch vụ bên ngoài. Trong ứng dụng thật, adapter của SDK email hoặc SMS sẽ triển khai các gateway này và chuyển ngoại lệ của nhà cung cấp thành lỗi phù hợp với hợp đồng của ứng dụng. Chúng không cần biết `Notification` là lớp nào.

### Lắp ghép tại composition root

Nơi khởi tạo tạo một collaborator dùng chung rồi truyền cho cả hai implementation:

```java
MessagePolicy sharedPolicy = new MessagePolicy();

MessageSender emailSender =
        new EmailSender(emailGateway, sharedPolicy);
MessageSender smsSender =
        new SmsSender(smsGateway, sharedPolicy);

Notification emailAlert = new UrgentNotification(emailSender);
Notification smsAlert = new UrgentNotification(smsSender);

emailAlert.sendTo("ops@example.com", "Service is unavailable");
smsAlert.sendTo("+84900000000", "Service is unavailable");
```

`emailGateway` và `smsGateway` là các adapter đã được cấu hình tại composition root. Cùng một `MessagePolicy` được dùng lại mà không tạo quan hệ phụ thuộc từ implementation về abstraction. Nếu chính sách cần cấu hình theo kênh, có thể truyền hai instance cấu hình khác nhau nhưng cùng kiểu `MessagePolicy`.

## 4. Ví dụ decorator để tái sử dụng retry

Retry là hành vi có thể dùng cho nhiều implementation. Thay vì viết cùng vòng lặp retry trong `EmailSender` và `SmsSender`, ta có thể bọc bất kỳ `MessageSender` nào bằng decorator.

```java
final class DeliveryException extends RuntimeException {
    private final boolean retryable;

    DeliveryException(String message, boolean retryable) {
        super(message);
        this.retryable = retryable;
    }

    boolean retryable() {
        return retryable;
    }
}

final class RetryingMessageSender implements MessageSender {
    private final MessageSender delegate;
    private final int maxAttempts;

    RetryingMessageSender(MessageSender delegate, int maxAttempts) {
        this.delegate = Objects.requireNonNull(delegate);
        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        this.maxAttempts = maxAttempts;
    }

    @Override
    public void send(String recipient, String content) {
        for (int attempt = 1; ; attempt++) {
            try {
                delegate.send(recipient, content);
                return;
            } catch (DeliveryException error) {
                if (!error.retryable() || attempt >= maxAttempts) {
                    throw error;
                }
            }
        }
    }
}
```

Decorator này chỉ phụ thuộc vào `MessageSender` và `DeliveryException`. Nó không biết delegate là email hay SMS, và cũng không biết delegate được dùng bởi loại notification nào. Cùng một decorator có thể bọc cả hai:

```java
MessageSender reliableEmail =
        new RetryingMessageSender(emailSender, 3);
MessageSender reliableSms =
        new RetryingMessageSender(smsSender, 3);

Notification emailAlert = new UrgentNotification(reliableEmail);
Notification smsAlert = new UrgentNotification(reliableSms);
```

Đoạn code minh họa giới hạn số lần thử, chưa triển khai thời gian chờ. Trong hệ thống thật, cần cân nhắc exponential backoff, jitter, timeout và giới hạn tổng thời gian. Chỉ đánh dấu lỗi có thể retry khi biết thao tác an toàn để lặp. Với gửi tin nhắn, timeout không chứng minh rằng nhà cung cấp chưa nhận yêu cầu; dùng idempotency key nếu API hỗ trợ hoặc không retry các lỗi có kết quả không xác định.

## 5. Phân biệt mã dùng chung với phụ thuộc ngược

| Thiết kế | Có thể tái sử dụng? | Rủi ro phụ thuộc |
|---|---|---|
| `MessagePolicy` xử lý chuỗi và kiểm tra dữ liệu chung | Có, cho nhiều sender | Thấp nếu chỉ phụ thuộc kiểu trung lập |
| `RetryingMessageSender` bọc interface Implementor | Có, cho mọi sender tương thích | Thấp; decorator chỉ biết hợp đồng và delegate |
| `EmailSender` gọi `Notification.format()` | Có thể dùng lại logic định dạng | Cao; implementation phụ thuộc ngược vào abstraction |
| `MessagePolicy` nhận `UrgentNotification` để lấy nội dung | Có vẻ dùng chung nhưng gắn với một refined abstraction | Cao; helper không còn độc lập |
| Một superclass chứa logic riêng của từng nhà cung cấp | Có thể chia sẻ một phần code | Cao; các implementation bị buộc vào cùng cấu trúc kế thừa |

Nếu logic chỉ có thể viết bằng cách nhận toàn bộ đối tượng Abstraction, hãy xem lại ranh giới dữ liệu. Có thể Abstraction cần truyền một giá trị đơn giản hơn qua Implementor, hoặc phần logic đó thực sự thuộc về abstraction và không nên đặt trong implementation support.

## 6. Khi nào dùng helper, collaborator, decorator hay lớp cơ sở?

| Cơ chế | Dùng khi | Ví dụ |
|---|---|---|
| Helper thuần | Logic nhỏ, không trạng thái, kết quả xác định | Chuẩn hóa nội dung, checksum |
| Collaborator qua composition | Logic có cấu hình, phụ thuộc hoặc cần thay thế khi kiểm thử | Chính sách retry, clock, metrics |
| Decorator | Bổ sung hành vi trước/sau lời gọi mà không sửa implementation gốc | Retry, logging, tracing |
| Lớp cơ sở | Nhiều implementation chia sẻ một quy trình và bất biến thực sự giống nhau | Vòng đời bộ đệm chung |

Ưu tiên helper hoặc composition khi các implementation chỉ chia sẻ một dịch vụ. Chọn decorator khi muốn bọc một hành vi quanh toàn bộ hợp đồng. Chỉ dùng lớp cơ sở khi quan hệ kế thừa phản ánh đúng một nhóm implementation có cùng quy tắc và thay đổi cùng nhau.

Không phải mọi đoạn trùng lặp đều cần trừu tượng hóa. Nếu hai đoạn code ngắn nhưng có ý nghĩa khác nhau hoặc dự kiến thay đổi theo các lý do khác nhau, giữ chúng riêng có thể dễ bảo trì hơn. Hãy tái sử dụng một quy tắc chung ổn định, không chỉ tái sử dụng cú pháp giống nhau.

## 7. Những dấu hiệu phụ thuộc ngược cần loại bỏ

- ConcreteImplementor import package của `Abstraction`, `RefinedAbstraction` hoặc lớp UI gọi nó.
- Helper dùng chung nhận tham số là một lớp abstraction cụ thể thay vì dữ liệu trung lập.
- Implementation gọi callback của abstraction để yêu cầu abstraction tự thực hiện phần việc backend.
- Một interface Implementor chứa phương thức nhận hoặc trả về kiểu riêng của abstraction.
- Thành phần hỗ trợ chung biết tên backend hoặc kiểm tra kiểu concrete để chọn hành vi.
- Composition root bị đặt bên trong abstraction, khiến lớp cấp cao tự tạo backend cụ thể.

Nếu cần callback, hãy định nghĩa rõ callback theo một hợp đồng trung lập và xác định chiều phụ thuộc có chủ đích. Không truyền ngược cả đối tượng Abstraction chỉ để gọi một phương thức. Nếu cần chọn implementation, thực hiện ở composition root hoặc factory thay vì rải điều kiện `if (sender instanceof ...)` trong các lớp nghiệp vụ.

## 8. Quy trình refactor mã dùng chung

1. **Tìm đoạn trùng lặp và lý do thay đổi.** Xác định đoạn code có cùng ngữ nghĩa giữa các ConcreteImplementor hay chỉ giống cú pháp.
2. **Xác định dữ liệu tối thiểu cần thiết.** Trích xuất tham số và kết quả trung lập; không chuyển toàn bộ Abstraction vào helper.
3. **Chọn cơ chế tái sử dụng.** Dùng helper cho logic thuần, collaborator cho dịch vụ có cấu hình, decorator cho hành vi bao quanh interface, hoặc base class khi có bất biến chung thật sự.
4. **Đặt thành phần ở phía phù hợp.** Giữ helper và collaborator trong module/package dùng chung của implementation hoặc module nền tảng trung lập.
5. **Kiểm tra chiều phụ thuộc.** Đảm bảo helper không import Abstraction và ConcreteImplementor không gọi ngược vào abstraction.
6. **Thử với implementation thứ hai.** Nếu thành phần dùng chung buộc phải kiểm tra tên lớp hoặc loại backend, hợp đồng dùng chung có thể đang sai phạm vi.
7. **Kiểm thử hành vi và khả năng thay thế.** Xác nhận các implementation giữ đúng hành vi riêng, phần dùng chung có thể kiểm thử độc lập và việc lắp ghép không tạo vòng phụ thuộc.

## 9. Checklist rà soát

- [ ] Mã dùng chung thể hiện một quy tắc có cùng ý nghĩa giữa các implementation.
- [ ] Helper hoặc collaborator không phụ thuộc vào Abstraction hay RefinedAbstraction.
- [ ] ConcreteImplementor chỉ phụ thuộc vào hợp đồng Implementor và các thành phần hỗ trợ trung lập.
- [ ] Backend-specific logic vẫn nằm trong implementation tương ứng.
- [ ] Decorator chỉ dùng interface Implementor và không cần biết loại abstraction.
- [ ] Lớp cơ sở chỉ được dùng khi có bất biến hoặc quy trình chung thực sự.
- [ ] Tài nguyên và trạng thái dùng chung có quy tắc sở hữu, vòng đời và đồng bộ rõ ràng.
- [ ] Có thể thêm ConcreteImplementor mới mà không phải sửa helper để nhận diện lớp mới.

Tái sử dụng mã ở phía implementation giúp tránh lặp lại những chính sách và thao tác kỹ thuật giống nhau. Khi các helper, collaborator và decorator chỉ biết hợp đồng trung lập, Bridge vẫn giữ được chiều phụ thuộc rõ ràng: Abstraction gọi Implementor, còn các implementation chia sẻ hỗ trợ mà không cần biết ngược lại abstraction nào đang sử dụng chúng.
