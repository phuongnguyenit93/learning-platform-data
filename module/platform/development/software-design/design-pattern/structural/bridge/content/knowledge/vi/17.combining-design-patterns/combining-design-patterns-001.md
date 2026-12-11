# Kết hợp Bridge và Decorator: tách chiều triển khai và bổ sung hành vi bằng lớp bọc

Bridge và Decorator có thể cùng xuất hiện trong một thiết kế vì chúng giải quyết hai nhu cầu khác nhau. Bridge tách abstraction khỏi cách thực thi để hai chiều có thể phát triển độc lập. Decorator bọc một đối tượng cùng hợp đồng để bổ sung hành vi trước hoặc sau lời gọi mà không sửa lớp được bọc.

Trong Java, cả hai thường dùng interface, composition và delegation. Điểm quan trọng là xác định đúng vị trí của lớp bọc: Decorator có thể bọc implementor của Bridge để bổ sung logging, retry hoặc metrics cho mọi abstraction đang dùng implementor đó. Khi được ghép đúng, các loại nghiệp vụ không phải tự cài đặt lại những hành vi hạ tầng này.

## Bài toán: nhiều loại thông báo và nhiều kênh gửi

Giả sử hệ thống cần gửi thông báo thường và cảnh báo bảo mật qua email hoặc SMS. Hai chiều thay đổi chính là:

- **Loại thông báo:** thông báo thường, cảnh báo bảo mật. Mỗi loại có quy tắc nghiệp vụ riêng.
- **Kênh gửi:** email, SMS. Mỗi kênh có cách giao tiếp với nhà cung cấp riêng.

Đây là cấu trúc phù hợp với Bridge. Nếu dùng kế thừa cho từng tổ hợp, số lớp sẽ tăng theo tích của hai chiều: **ThongBaoThuongEmail**, **ThongBaoThuongSms**, **CanhBaoBaoMatEmail**, **CanhBaoBaoMatSms**.

Ngoài hai chiều trên, hệ thống còn cần ghi log và thử lại khi dịch vụ gửi tạm thời không sẵn sàng. Đây là hành vi bổ sung quanh thao tác gửi. Ta có thể dùng Decorator để bọc **DeliveryChannel**:

| Thành phần | Vai trò |
|---|---|
| **Notification** | Abstraction của Bridge |
| **StandardNotification**, **SecurityAlert** | Refined abstraction |
| **DeliveryChannel** | Implementor của Bridge; đồng thời là Component của Decorator |
| **EmailChannel**, **SmsChannel** | Concrete implementor |
| **LoggingChannel**, **RetryChannel** | Concrete Decorator bọc **DeliveryChannel** |

## Nhìn cấu trúc kết hợp

~~~mermaid
classDiagram
    class Notification {
        -DeliveryChannel channel
        +send(message)
    }
    class StandardNotification
    class SecurityAlert
    class DeliveryChannel {
        <<interface>>
        +deliver(message)
    }
    class EmailChannel
    class SmsChannel
    class DeliveryChannelDecorator {
        -DeliveryChannel delegate
        +deliver(message)
    }
    class LoggingChannel
    class RetryChannel
    Notification <|-- StandardNotification
    Notification <|-- SecurityAlert
    Notification o--> DeliveryChannel : Bridge composition
    DeliveryChannel <|.. EmailChannel
    DeliveryChannel <|.. SmsChannel
    DeliveryChannel <|.. DeliveryChannelDecorator
    DeliveryChannelDecorator <|-- LoggingChannel
    DeliveryChannelDecorator <|-- RetryChannel
    DeliveryChannelDecorator o--> DeliveryChannel : wraps
~~~

Hai quan hệ composition có mục đích khác nhau:

- **Notification** giữ **DeliveryChannel** để tách loại thông báo khỏi kênh gửi. Đây là Bridge.
- **DeliveryChannelDecorator** giữ một **DeliveryChannel** khác và chuyển tiếp lời gọi sau khi bổ sung hành vi. Đây là Decorator.

Decorator và implementor cùng dùng interface **DeliveryChannel**, vì vậy abstraction có thể sử dụng channel nguyên bản hoặc channel đã được bọc mà không cần biết lớp cụ thể.

## Định nghĩa hợp đồng của kênh gửi

Trước hết, tạo mô hình thông điệp bất biến. Mã thông điệp có thể được dùng làm idempotency key khi nhà cung cấp hỗ trợ chống xử lý trùng:

~~~java
import java.util.Objects;

enum Priority {
    NORMAL,
    HIGH,
    CRITICAL
}

record NotificationMessage(
        String id,
        String recipient,
        String content,
        Priority priority) {

    NotificationMessage {
        id = requireText(id, "Message id");
        recipient = requireText(recipient, "Recipient");
        content = requireText(content, "Content");
        Objects.requireNonNull(priority, "Priority");
    }

    private static String requireText(String value, String field) {
        Objects.requireNonNull(value, field + " cannot be null");
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(field + " cannot be blank");
        }
        return normalized;
    }
}
~~~

Interface **DeliveryChannel** mô tả thao tác gửi. **DeliveryException** cung cấp thông tin để decorator retry phân biệt lỗi tạm thời và lỗi không thể phục hồi:

~~~java
final class DeliveryException extends Exception {
    private final boolean transientFailure;

    DeliveryException(
            String message,
            boolean transientFailure,
            Throwable cause) {
        super(message, cause);
        this.transientFailure = transientFailure;
    }

    boolean isTransientFailure() {
        return transientFailure;
    }
}

interface DeliveryChannel {
    void deliver(NotificationMessage message) throws DeliveryException;
}
~~~

Hợp đồng cần nói rõ implementation phải giữ người nhận, nội dung và mức ưu tiên. Lỗi từ SDK hoặc nhà cung cấp nên được chuyển thành **DeliveryException** theo ngữ nghĩa chung để decorator và abstraction không phụ thuộc exception riêng của từng nền tảng.

## Tạo concrete implementor cho email và SMS

Hai kênh thực hiện cùng hợp đồng nhưng có cách gửi riêng:

~~~java
final class EmailChannel implements DeliveryChannel {
    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        // Thay phần minh họa này bằng lời gọi email provider.
        System.out.println(
                "EMAIL to=" + message.recipient()
                + ", priority=" + message.priority()
                + ", content=" + message.content());
    }
}

final class SmsChannel implements DeliveryChannel {
    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        // Thay phần minh họa này bằng lời gọi SMS provider.
        System.out.println(
                "SMS to=" + message.recipient()
                + ", priority=" + message.priority()
                + ", content=" + message.content());
    }
}
~~~

Các lớp này chỉ quan tâm đến cách gửi qua kênh. Chúng không quyết định thông báo nào là cảnh báo bảo mật và không tự thêm logging hoặc retry policy chung.

## Xây dựng Bridge abstraction và refined abstraction

**Notification** giữ implementor qua constructor injection. Phương thức **send** tạo thông điệp theo chính sách của refined abstraction rồi ủy quyền cho channel:

~~~java
import java.util.Objects;

abstract class Notification {
    private final DeliveryChannel channel;

    protected Notification(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    public final void send(
            String id,
            String recipient,
            String content) throws DeliveryException {
        NotificationMessage message = new NotificationMessage(
                id, recipient, content, priority());
        channel.deliver(message);
    }

    protected abstract Priority priority();
}

final class StandardNotification extends Notification {
    StandardNotification(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    protected Priority priority() {
        return Priority.NORMAL;
    }
}

final class SecurityAlert extends Notification {
    SecurityAlert(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    protected Priority priority() {
        return Priority.CRITICAL;
    }
}
~~~

Abstraction không biết channel cụ thể là email, SMS hay một đối tượng đã được trang trí. Các refined abstraction chỉ xác định khác biệt nghiệp vụ, ở đây là mức ưu tiên. Nếu cần thêm loại thông báo, ta thêm refined abstraction mà không tạo lớp riêng cho từng kênh.

## Xây dựng lớp Decorator cơ sở

Decorator phải thực hiện cùng interface với đối tượng được bọc. Lớp cơ sở giữ một **DeliveryChannel** khác và chuyển tiếp lời gọi:

~~~java
import java.util.Objects;

abstract class DeliveryChannelDecorator implements DeliveryChannel {
    protected final DeliveryChannel delegate;

    protected DeliveryChannelDecorator(DeliveryChannel delegate) {
        this.delegate = Objects.requireNonNull(delegate);
    }
}
~~~

Lớp bọc có thể được lồng nhiều tầng. Mỗi tầng chỉ cần biết hợp đồng **DeliveryChannel**; nó không cần biết đối tượng bên trong là **EmailChannel**, **SmsChannel** hay một decorator khác.

## Thêm logging bằng Decorator

**LoggingChannel** ghi nhận lúc bắt đầu, kết quả thành công và lỗi, sau đó giữ nguyên kết quả hoặc exception của delegate:

~~~java
final class LoggingChannel extends DeliveryChannelDecorator {
    LoggingChannel(DeliveryChannel delegate) {
        super(delegate);
    }

    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        System.out.println("Delivering message id=" + message.id());
        try {
            delegate.deliver(message);
            System.out.println("Delivered message id=" + message.id());
        } catch (DeliveryException ex) {
            System.err.println(
                    "Delivery failed for id=" + message.id()
                    + ": " + ex.getMessage());
            throw ex;
        }
    }
}
~~~

Logging không thay đổi nội dung, người nhận hoặc mức ưu tiên. Nó bổ sung quan sát cho thao tác gửi và chuyển tiếp lỗi để caller vẫn xử lý được theo hợp đồng.

## Thêm retry bằng Decorator

**RetryChannel** thử lại khi lỗi được đánh dấu là tạm thời và chưa vượt số lần thử tối đa:

~~~java
final class RetryChannel extends DeliveryChannelDecorator {
    private final int maxAttempts;

    RetryChannel(DeliveryChannel delegate, int maxAttempts) {
        super(delegate);
        if (maxAttempts < 1) {
            throw new IllegalArgumentException(
                    "maxAttempts must be at least 1");
        }
        this.maxAttempts = maxAttempts;
    }

    @Override
    public void deliver(NotificationMessage message)
            throws DeliveryException {
        for (int attempt = 1; ; attempt++) {
            try {
                delegate.deliver(message);
                return;
            } catch (DeliveryException ex) {
                if (!ex.isTransientFailure() || attempt >= maxAttempts) {
                    throw ex;
                }
                System.out.println(
                        "Retry " + (attempt + 1)
                        + "/" + maxAttempts
                        + " for message id=" + message.id());
            }
        }
    }
}
~~~

Đây là ví dụ minh họa chính sách retry đơn giản. Trong hệ thống thật, nên thêm backoff, jitter, deadline, giới hạn tổng thời gian và metrics. Đặc biệt, timeout không chứng minh nhà cung cấp chưa xử lý thông điệp. Chỉ retry an toàn khi thao tác có tính idempotent hoặc nhà cung cấp hỗ trợ idempotency key như **NotificationMessage.id()**. Nếu không, retry có thể gửi trùng thông báo.

## Lắp ráp Bridge cùng các Decorator

Composition root chọn kênh cụ thể, bọc kênh bằng các decorator cần thiết rồi truyền kết quả vào abstraction:

~~~java
public class BridgeDecoratorDemo {
    public static void main(String[] args) throws DeliveryException {
        DeliveryChannel emailWithPolicies =
                new RetryChannel(
                        new LoggingChannel(new EmailChannel()),
                        3);

        Notification standard = new StandardNotification(emailWithPolicies);
        Notification security = new SecurityAlert(emailWithPolicies);

        standard.send(
                "MSG-100",
                "customer@example.com",
                "Đơn hàng của bạn đã được xác nhận.");

        security.send(
                "MSG-101",
                "security@example.com",
                "Phát hiện đăng nhập bất thường.");

        DeliveryChannel smsWithLogging =
                new LoggingChannel(new SmsChannel());
        Notification smsAlert = new SecurityAlert(smsWithLogging);
        smsAlert.send(
                "MSG-102",
                "+84000000000",
                "Vui lòng kiểm tra hoạt động tài khoản.");
    }
}
~~~

Trong wiring trên:

- **SecurityAlert** có thể gửi qua email hoặc SMS vì cả hai đều thực hiện **DeliveryChannel**.
- Logging và retry có thể được thêm vào một channel mà không sửa channel gốc.
- **Notification** chỉ gọi **deliver**; nó không kiểm tra lớp decorator hoặc concrete channel.
- Nhiều abstraction có thể dùng chung một channel đã bọc nếu vòng đời và tính an toàn luồng của implementor cho phép.

## Thứ tự bọc làm thay đổi phạm vi hành vi

Decorator được lồng theo thứ tự, vì vậy vị trí của từng lớp bọc ảnh hưởng đến điều gì được quan sát:

~~~java
DeliveryChannel logEachAttempt =
        new RetryChannel(
                new LoggingChannel(new EmailChannel()),
                3);

DeliveryChannel logWholeOperation =
        new LoggingChannel(
                new RetryChannel(new EmailChannel(), 3));
~~~

Với **logEachAttempt**, **RetryChannel** gọi **LoggingChannel** ở mỗi lần thử, nên mỗi attempt được ghi log. Với **logWholeOperation**, **LoggingChannel** bao ngoài **RetryChannel**, nên nó ghi một lần cho toàn bộ thao tác logic; các lần retry diễn ra bên trong.

Không có thứ tự duy nhất đúng cho mọi hệ thống. Hãy chọn theo nhu cầu vận hành và ghi rõ thứ tự trong composition root. Nếu thêm metrics, tracing, caching hoặc rate limiting, cũng cần quyết định mỗi decorator đo một lần gọi logic hay từng lần gọi backend.

## Luồng cộng tác khi gửi thông báo

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as SecurityAlert
    participant R as RetryChannel
    participant L as LoggingChannel
    participant E as EmailChannel
    C->>N: send(id, recipient, content)
    activate N
    N->>N: tạo NotificationMessage(CRITICAL)
    N->>R: deliver(message)
    activate R
    R->>L: deliver(message)
    activate L
    L->>E: deliver(message)
    E-->>L: thành công hoặc DeliveryException
    L-->>R: kết quả hoặc DeliveryException
    R-->>N: kết quả sau retry nếu cần
    deactivate L
    deactivate R
    N-->>C: hoàn tất hoặc exception
    deactivate N
~~~

**SecurityAlert** chỉ biết interface **DeliveryChannel**. Các decorator nhận cùng message và chuyển tiếp theo thứ tự đã lắp ráp. **EmailChannel** thực hiện thao tác cuối cùng. Khi đổi sang SMS hoặc thay đổi decorator, refined abstraction không phải sửa.

## Kiểm thử hai chiều Bridge và hành vi Decorator

Một fake channel có thể ghi lại thông điệp nhận được để kiểm tra abstraction mà không cần gửi email hoặc SMS thật:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingChannel implements DeliveryChannel {
    private final List<NotificationMessage> received = new ArrayList<>();

    @Override
    public void deliver(NotificationMessage message) {
        received.add(message);
    }

    List<NotificationMessage> received() {
        return List.copyOf(received);
    }
}
~~~

JUnit có thể kiểm tra loại thông báo vẫn giữ ngữ nghĩa khi dùng channel giả:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BridgeDecoratorTest {
    @Test
    void refinedAbstractionGuiDungMucUuTienQuaImplementor() throws Exception {
        RecordingChannel channel = new RecordingChannel();
        Notification alert = new SecurityAlert(channel);

        alert.send("MSG-1", "security@example.com", "Check sign-in");

        assertEquals(1, channel.received().size());
        assertEquals(Priority.CRITICAL, channel.received().get(0).priority());
        assertEquals("security@example.com",
                channel.received().get(0).recipient());
    }

    @Test
    void decoratorChuyenTiepThongDiepKhongThayDoiNoiDung() throws Exception {
        RecordingChannel recording = new RecordingChannel();
        DeliveryChannel decorated =
                new LoggingChannel(new RetryChannel(recording, 2));
        Notification notification = new StandardNotification(decorated);

        notification.send("MSG-2", "user@example.com", "Hello");

        assertEquals("Hello", recording.received().get(0).content());
        assertEquals(Priority.NORMAL, recording.received().get(0).priority());
    }
}
~~~

Nên có thêm test cho **RetryChannel**: delegate lỗi tạm thời ở lần đầu rồi thành công, lỗi không tạm thời không được retry, và lỗi vẫn tiếp tục được ném ra khi hết số lần thử. Với retry thực tế, test cũng cần xác minh cùng một idempotency key được dùng trong mọi attempt.

## Bridge và Decorator đóng góp điều gì khác nhau?

| Câu hỏi | Bridge | Decorator |
|---|---|---|
| Ý định chính | Tách hai chiều biến thể độc lập. | Bổ sung trách nhiệm cho một đối tượng bằng cách bọc nó. |
| Quan hệ chính | Abstraction giữ implementor. | Decorator giữ component cùng interface. |
| Vì sao thêm lớp? | Thêm loại abstraction hoặc cách thực thi. | Thêm hành vi tùy chọn có thể kết hợp. |
| Có thể xếp nhiều lớp? | Có thể chọn implementor khác nhau; không nhất thiết lồng nhiều lớp. | Có thể lồng nhiều decorator để kết hợp hành vi. |
| Thay đổi đối tượng gốc? | Không cần để tách hai chiều. | Không cần sửa component được bọc. |

Bridge không tự cung cấp logging hoặc retry; Decorator không tự tạo hai hệ phân cấp độc lập. Kết hợp chúng khi hệ thống vừa cần tách abstraction/implementation vừa cần thêm hành vi có thể bật tắt quanh implementation.

## Chọn bọc implementor hay bọc abstraction?

Decorator có thể bọc bất kỳ đối tượng nào có hợp đồng phù hợp. Vị trí bọc phụ thuộc hành vi cần bổ sung:

- **Bọc implementor:** logging giao tiếp với nhà cung cấp, retry kết nối, metrics theo backend hoặc rate limiting. Mọi abstraction dùng channel đó đều nhận được hành vi chung.
- **Bọc abstraction:** caching kết quả nghiệp vụ, audit theo loại thông báo hoặc kiểm tra quyền ở cấp thao tác thông báo. Hành vi chỉ áp dụng cho abstraction được bọc.

Nếu bọc **DeliveryChannel**, lớp bọc phải thực hiện **DeliveryChannel**. Nếu bọc **Notification**, lớp bọc phải thực hiện API abstraction tương ứng. Không nên đặt một decorator ở tầng thấp nếu nó cần hiểu chính sách nghiệp vụ chỉ có ở tầng cao.

## Những lỗi thường gặp khi kết hợp hai mẫu

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Cho **Notification** tự tạo **EmailChannel** | Bridge bị ghép cứng vào một implementor. | Tiêm **DeliveryChannel** từ composition root. |
| Decorator không thực hiện cùng interface với component | Không thể thay thế component trong cấu hình. | Cho decorator implement **DeliveryChannel** và giữ delegate cùng kiểu. |
| **LoggingChannel** đổi nội dung hoặc mức ưu tiên | Lớp bọc làm thay đổi ngữ nghĩa hợp đồng. | Giữ nguyên dữ liệu, chỉ bổ sung hành vi quan sát. |
| Retry mọi exception | Retry lỗi xác thực hoặc dữ liệu không hợp lệ, tạo tải không cần thiết. | Chỉ retry lỗi tạm thời theo hợp đồng. |
| Retry thao tác gửi không idempotent | Có thể gửi trùng khi timeout không rõ kết quả. | Dùng idempotency key hoặc không tự động retry. |
| Đặt decorator nghiệp vụ ở implementor | Kênh gửi phải biết loại thông báo. | Chọn tầng bọc theo trách nhiệm của hành vi bổ sung. |
| Lồng nhiều decorator nhưng không ghi rõ thứ tự | Khó hiểu phạm vi logging, retry và metrics. | Lắp ráp rõ ràng tại composition root và kiểm thử thứ tự. |
| Tạo decorator cho mọi hành vi nhỏ không có nhu cầu thay đổi | Tăng số lớp và độ phức tạp không cần thiết. | Chỉ bọc hành vi có thể cấu hình hoặc tái sử dụng thực sự. |

## Quy trình thiết kế khi cần kết hợp Bridge và Decorator

1. Xác định hai chiều biến thể độc lập và đặt abstraction/implementor tương ứng.
2. Định nghĩa interface implementor với ngữ nghĩa đủ rõ để nhiều concrete implementor thay thế được nhau.
3. Xác định hành vi bổ sung thuộc tầng nghiệp vụ hay tầng thực thi.
4. Tạo decorator thực hiện cùng interface với component và giữ delegate qua composition.
5. Chọn thứ tự lồng decorator tại composition root; ghi rõ phạm vi mỗi lớp bọc.
6. Truyền đối tượng đã bọc vào abstraction như một implementor bình thường.
7. Kiểm thử ma trận abstraction/implementor và kiểm thử riêng hành vi, thứ tự của decorator.
8. Xác minh decorator không phá hợp đồng, không làm mất lỗi và không tạo tác dụng phụ ngoài dự kiến.

Các ví dụ dùng **record** và **Stream.toList()**, vì vậy cần JDK 16 trở lên; JDK 17 là lựa chọn phù hợp cho dự án mới. Có thể đặt các kiểu trong cùng package ở file riêng như **NotificationMessage.java**, **DeliveryException.java**, **DeliveryChannel.java**, **EmailChannel.java**, **SmsChannel.java**, **Notification.java**, **StandardNotification.java**, **SecurityAlert.java**, **DeliveryChannelDecorator.java**, **LoggingChannel.java**, **RetryChannel.java** và **BridgeDecoratorDemo.java**. Import trong mỗi khối mã thuộc file tương ứng; khi ghép nhiều khối vào một file, gom import lên đầu và chỉ khai báo một lần. Đặt các lớp kiểm thử JUnit trong test source root riêng.

Bridge tạo ranh giới giữa hai chiều biến thể; Decorator thêm hành vi bằng cách bọc một đối tượng tuân thủ cùng hợp đồng. Khi đặt decorator ở đúng tầng, ta có thể thay kênh gửi, thay loại thông báo và bật tắt logging hoặc retry mà không nhân số lớp cho từng tổ hợp.
