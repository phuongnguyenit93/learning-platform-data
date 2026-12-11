# Trích xuất Implementor từ thao tác triển khai đang nằm trong lớp con

Khi một hệ thống có nhiều lớp con vừa mô tả loại hành vi nghiệp vụ vừa tự thực hiện thao tác kỹ thuật, hai chiều thay đổi đang bị trộn trong cùng một hệ phân cấp. Muốn thêm một cách thực thi mới, nhóm phát triển phải tạo thêm lớp con cho từng hành vi; muốn thêm hành vi mới, lại phải tạo lớp cho từng cách thực thi. Refactor theo Bridge bằng cách **trích xuất thao tác kỹ thuật thành interface Implementor**, chuyển mã phụ thuộc backend vào các ConcreteImplementor, rồi để Abstraction giữ interface đó qua composition.

Bài này thực hiện refactor một hệ thống gửi thông báo. Trước refactor, các lớp như `UrgentEmailNotification` và `UrgentSmsNotification` vừa định dạng thông báo khẩn vừa gọi dịch vụ gửi tương ứng. Sau refactor, `UrgentNotification` giữ quy tắc định dạng, còn `EmailSender` và `SmsSender` chịu trách nhiệm vận chuyển. Constructor của abstraction nhận `MessageSender`, vì thế hai chiều được ghép tại nơi khởi tạo.

## 1. Nhận diện hai chiều đang bị trộn

Giả sử ứng dụng gửi hai loại thông báo: thông báo khẩn và lời nhắc. Thông báo có thể được gửi qua email hoặc SMS. Hai chiều biến thể là:

- **Loại thông báo:** quyết định nội dung, nhãn và quy tắc nghiệp vụ.
- **Kênh gửi:** quyết định cách gọi dịch vụ email hoặc SMS, xác thực địa chỉ nhận và xử lý chi tiết của nhà cung cấp.

Trong thiết kế cũ, mỗi lớp con chứa cả hai trách nhiệm. Một đoạn mã minh họa:

```java
interface EmailClient {
    void send(String recipient, String content);
}

interface SmsClient {
    void send(String recipient, String content);
}

abstract class LegacyNotification {
    protected final String recipient;
    protected final String message;

    protected LegacyNotification(String recipient, String message) {
        this.recipient = recipient;
        this.message = message;
    }

    public abstract void send();
}

final class UrgentEmailNotification extends LegacyNotification {
    private final EmailClient emailClient;

    UrgentEmailNotification(
            String recipient, String message, EmailClient emailClient) {
        super(recipient, message);
        this.emailClient = emailClient;
    }

    @Override
    public void send() {
        emailClient.send(recipient, "[KHẨN] " + message);
    }
}

final class UrgentSmsNotification extends LegacyNotification {
    private final SmsClient smsClient;

    UrgentSmsNotification(
            String recipient, String message, SmsClient smsClient) {
        super(recipient, message);
        this.smsClient = smsClient;
    }

    @Override
    public void send() {
        smsClient.send(recipient, "[KHẨN] " + message);
    }
}
```

`EmailClient` và `SmsClient` là API minh họa của hai dịch vụ gửi. Hai lớp con có cùng quy tắc định dạng `[KHẨN]`, nhưng phần gọi dịch vụ và phụ thuộc kỹ thuật khác nhau. Nếu thêm `ReminderEmailNotification`, `ReminderSmsNotification` và các loại thông báo khác, đoạn định dạng có thể bị sao chép ở nhiều nơi.

Với `N` loại thông báo và `M` kênh gửi, mô hình một lớp cho mỗi cặp có thể tạo ra `N × M` lớp cụ thể. Đây là dấu hiệu nên xem xét tách hai chiều bằng Bridge. Không phải cứ có nhiều lớp con là phải refactor; cần xác nhận rằng loại thông báo và kênh gửi thật sự có lý do thay đổi độc lập.

## 2. Xác định phần nào thuộc Abstraction và phần nào thuộc Implementor

Trước khi di chuyển mã, hãy phân loại từng thao tác theo lý do thay đổi:

| Mã hoặc trách nhiệm | Vị trí sau refactor | Lý do |
|---|---|---|
| Thêm tiền tố `[KHẨN]` hoặc `[NHẮC]` | RefinedAbstraction | Thay đổi theo ý nghĩa của loại thông báo |
| Kiểm tra địa chỉ email | `EmailSender` | Quy tắc riêng của kênh email |
| Kiểm tra số điện thoại | `SmsSender` | Quy tắc riêng của kênh SMS |
| Gọi API gửi email | `EmailSender` | Phụ thuộc dịch vụ email |
| Gọi API gửi SMS | `SmsSender` | Phụ thuộc dịch vụ SMS |
| Điều phối định dạng rồi gửi | `Notification` | Quy trình chung của abstraction |
| Chọn sender cho một thông báo | Client hoặc composition root | Trách nhiệm lắp ghép object graph |

Một cách kiểm tra hữu ích là hỏi: nếu đổi quy tắc nghiệp vụ, phần mã nào cần thay đổi? Nếu đổi nhà cung cấp gửi, phần mã nào cần thay đổi? Những đoạn mã có lý do thay đổi khác nhau nên nằm ở hai phía khác nhau của Bridge.

## 3. Bước 1: Trích xuất interface Implementor

Tạo `MessageSender` để mô tả thao tác nền tảng mà abstraction cần. Interface nhận người nhận và nội dung đã định dạng. Nó không nhận `UrgentNotification`, `ReminderNotification` hoặc lớp con cụ thể nào.

```java
interface MessageSender {
    void send(String recipient, String content);
}
```

Giữ hợp đồng nhỏ và trung lập. Nếu interface nhận một đối tượng `UrgentNotification`, implementation sẽ phải biết cấu trúc của abstraction. Nếu interface trả về response riêng của SDK email, abstraction sẽ phụ thuộc vào nhà cung cấp. Hãy truyền dữ liệu mà thao tác gửi thực sự cần.

## 4. Bước 2: Di chuyển mã phụ thuộc kênh sang ConcreteImplementor

Tạo một class cho mỗi cách thực thi. Các kiểm tra và lời gọi dịch vụ riêng của kênh được chuyển vào class tương ứng.

```java
final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }

        // Thay bằng lời gọi EmailClient hoặc SDK email của ứng dụng.
        System.out.println("EMAIL -> " + recipient + ": " + content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.matches("\\+?[0-9]{8,15}")) {
            throw new IllegalArgumentException("Invalid phone number");
        }

        // Thay bằng lời gọi SmsClient hoặc SDK SMS của ứng dụng.
        System.out.println("SMS -> " + recipient + ": " + content);
    }
}
```

Hai class cùng triển khai `MessageSender`, nhưng mỗi class giữ chi tiết của kênh mình phụ trách. Trong hệ thống thật, `EmailSender` có thể nhận `EmailClient` qua constructor; `SmsSender` có thể nhận `SmsClient` và cấu hình tương ứng. Các ngoại lệ riêng của nhà cung cấp nên được chuyển thành lỗi ở cấp ứng dụng tại ranh giới implementation nếu abstraction cần xử lý chúng.

Không chuyển quy tắc `[KHẨN]` vào `EmailSender` hoặc `SmsSender`. Nếu làm vậy, thêm một loại thông báo mới lại buộc phải sửa tất cả sender. ConcreteImplementor chỉ nhận nội dung đã sẵn sàng để vận chuyển.

## 5. Bước 3: Chuyển lớp cha thành Abstraction dùng composition

Lớp `Notification` mới giữ một `MessageSender`. Constructor nhận dependency qua interface và lưu vào trường `final`. Phương thức `sendTo()` điều phối quy trình chung: kiểm tra dữ liệu đầu vào, định dạng nội dung theo lớp con, rồi gọi Implementor.

```java
import java.util.Objects;

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    protected abstract String format(String message);

    public final void sendTo(String recipient, String message) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("Recipient is required");
        }
        if (message == null || message.isBlank()) {
            throw new IllegalArgumentException("Message is required");
        }

        sender.send(recipient, format(message));
    }
}
```

Trường `sender` có kiểu `MessageSender`, không phải `EmailSender` hoặc `SmsSender`. Vì vậy, `Notification` không cần điều kiện `if/else` để nhận diện backend. Lời gọi `sender.send()` được phân giải đa hình đến ConcreteImplementor đã được truyền vào constructor.

## 6. Bước 4: Giữ biến thể nghiệp vụ ở RefinedAbstraction

Các lớp con chỉ còn mô tả loại thông báo. Chúng không gọi dịch vụ gửi và không cần biết kênh gửi là gì.

```java
final class UrgentNotification extends Notification {
    UrgentNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[KHẨN] " + message;
    }
}

final class ReminderNotification extends Notification {
    ReminderNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[NHẮC] " + message;
    }
}
```

`UrgentNotification` và `ReminderNotification` là RefinedAbstraction. Chúng kế thừa quy trình `sendTo()` và bổ sung cách định dạng. Khi thêm `DigestNotification`, chỉ cần thêm một lớp abstraction mới; các sender hiện có có thể được tái sử dụng nếu đáp ứng hợp đồng.

## 7. Bước 5: Lắp ghép tại composition root

Client chọn sender rồi truyền vào constructor của loại thông báo cần tạo. Ví dụ:

```java
public class BridgeRefactorDemo {
    public static void main(String[] args) {
        MessageSender email = new EmailSender();
        MessageSender sms = new SmsSender();

        Notification urgentEmail = new UrgentNotification(email);
        Notification urgentSms = new UrgentNotification(sms);
        Notification reminderSms = new ReminderNotification(sms);

        urgentEmail.sendTo(
                "ops@example.com", "Dịch vụ thanh toán không phản hồi");
        urgentSms.sendTo(
                "+84901234567", "Dịch vụ thanh toán không phản hồi");
        reminderSms.sendTo(
                "+84901234567", "Cuộc họp bắt đầu lúc 14:00");
    }
}
```

Kết quả minh họa:

```text
EMAIL -> ops@example.com: [KHẨN] Dịch vụ thanh toán không phản hồi
SMS -> +84901234567: [KHẨN] Dịch vụ thanh toán không phản hồi
SMS -> +84901234567: [NHẮC] Cuộc họp bắt đầu lúc 14:00
```

Hai loại thông báo có thể dùng cùng một sender. Một loại thông báo cũng có thể dùng nhiều sender khác nhau. Nếu cần một lời nhắc qua email, tạo `new ReminderNotification(email)`; không cần thêm `EmailReminderNotification`.

## 8. Phiên bản Java hoàn chỉnh sau refactor

Đặt toàn bộ mã dưới đây trong file `BridgeRefactorDemo.java`. Các class phụ không khai báo `public`, vì vậy có thể nằm cùng file với class chứa `main()`.

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.contains("@")) {
            throw new IllegalArgumentException("Invalid email address");
        }
        System.out.println("EMAIL -> " + recipient + ": " + content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        if (recipient == null || !recipient.matches("\\+?[0-9]{8,15}")) {
            throw new IllegalArgumentException("Invalid phone number");
        }
        System.out.println("SMS -> " + recipient + ": " + content);
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    protected abstract String format(String message);

    public final void sendTo(String recipient, String message) {
        if (recipient == null || recipient.isBlank()) {
            throw new IllegalArgumentException("Recipient is required");
        }
        if (message == null || message.isBlank()) {
            throw new IllegalArgumentException("Message is required");
        }
        sender.send(recipient, format(message));
    }
}

final class UrgentNotification extends Notification {
    UrgentNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[KHẨN] " + message;
    }
}

final class ReminderNotification extends Notification {
    ReminderNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[NHẮC] " + message;
    }
}

public class BridgeRefactorDemo {
    public static void main(String[] args) {
        MessageSender email = new EmailSender();
        MessageSender sms = new SmsSender();

        Notification urgentEmail = new UrgentNotification(email);
        Notification urgentSms = new UrgentNotification(sms);
        Notification reminderSms = new ReminderNotification(sms);

        urgentEmail.sendTo(
                "ops@example.com", "Dịch vụ thanh toán không phản hồi");
        urgentSms.sendTo(
                "+84901234567", "Dịch vụ thanh toán không phản hồi");
        reminderSms.sendTo(
                "+84901234567", "Cuộc họp bắt đầu lúc 14:00");
    }
}
```

Biên dịch và chạy bằng JDK:

```bash
javac -encoding UTF-8 BridgeRefactorDemo.java
java BridgeRefactorDemo
```

Ví dụ dùng các API Java tiêu chuẩn và có thể biên dịch từ Java 11 trở lên vì sử dụng `String.isBlank()`. Với Java 8, thay các kiểm tra `isBlank()` bằng kiểm tra `trim().isEmpty()`.

## 9. So sánh cấu trúc trước và sau refactor

| Trước refactor | Sau refactor |
|---|---|
| `UrgentEmailNotification` | `UrgentNotification` + `EmailSender` |
| `UrgentSmsNotification` | `UrgentNotification` + `SmsSender` |
| `ReminderEmailNotification` | `ReminderNotification` + `EmailSender` |
| `ReminderSmsNotification` | `ReminderNotification` + `SmsSender` |
| Mỗi lớp con chứa cả định dạng và lời gọi backend | Định dạng ở RefinedAbstraction, vận chuyển ở ConcreteImplementor |
| Thêm một kênh thường cần thêm lớp cho từng loại thông báo | Thêm một ConcreteImplementor triển khai `MessageSender` |
| Thêm một loại thông báo thường cần thêm lớp cho từng kênh | Thêm một RefinedAbstraction dùng lại sender hiện có |

Nếu có `N` loại thông báo và `M` kênh, thiết kế cũ có thể cần đến `N × M` lớp kết hợp. Sau refactor, số lớp biến thể chính thường gần `N + M`, cộng các kiểu nền tảng cố định. Con số này chỉ mô tả xu hướng; nếu số tổ hợp thực sự ít và ổn định, việc giữ thiết kế đơn giản ban đầu có thể hợp lý hơn.

Sơ đồ cấu trúc sau refactor:

```mermaid
classDiagram
    class Notification {
        -MessageSender sender
        +sendTo(recipient, message)
        #format(message) String
    }
    class UrgentNotification
    class ReminderNotification
    class MessageSender {
        <<interface>>
        +send(recipient, content)
    }
    class EmailSender
    class SmsSender

    Notification <|-- UrgentNotification
    Notification <|-- ReminderNotification
    MessageSender <|.. EmailSender
    MessageSender <|.. SmsSender
    Notification --> MessageSender : composition
```

## 10. Kiểm thử hành vi trước và sau refactor

Trước khi thay đổi cấu trúc, hãy ghi lại hành vi hiện tại bằng test: nội dung khẩn có tiền tố đúng, lời nhắc có tiền tố đúng, người nhận được chuyển đến đúng kênh và lỗi đầu vào được xử lý nhất quán. Sau refactor, chạy lại các kiểm thử đó để xác nhận việc tách class không làm thay đổi kết quả nghiệp vụ.

Có thể kiểm thử Abstraction bằng một Implementor giả:

```java
final class RecordingSender implements MessageSender {
    private String lastRecipient;
    private String lastContent;

    @Override
    public void send(String recipient, String content) {
        lastRecipient = recipient;
        lastContent = content;
    }

    String lastRecipient() {
        return lastRecipient;
    }

    String lastContent() {
        return lastContent;
    }
}

// Trong unit test:
RecordingSender fake = new RecordingSender();
Notification notification = new UrgentNotification(fake);
notification.sendTo("ops@example.com", "Node is down");

if (!"ops@example.com".equals(fake.lastRecipient())) {
    throw new AssertionError("Recipient was not forwarded");
}
if (!"[KHẨN] Node is down".equals(fake.lastContent())) {
    throw new AssertionError("Urgent format was not applied");
}
```

Test này xác nhận hai việc: RefinedAbstraction định dạng nội dung và Abstraction chuyển tiếp đúng dữ liệu qua Implementor. Kiểm thử riêng `EmailSender` và `SmsSender` tập trung vào quy tắc của từng kênh. Nhờ đó, lỗi định dạng không bị lẫn với lỗi tích hợp dịch vụ gửi.

## 11. Trình tự refactor an toàn trong codebase đang chạy

Khi hệ thống đã có caller và dữ liệu thực tế, không nên thay tất cả lớp cùng một lúc nếu có thể chia nhỏ thay đổi. Có thể thực hiện theo thứ tự:

1. **Ghi nhận hành vi hiện tại.** Tạo hoặc chạy test cho định dạng, người nhận, lỗi và kết quả gửi của từng lớp con.
2. **Lập bản đồ các chiều biến thể.** Liệt kê loại abstraction, kênh thực thi và các cặp đang được sử dụng.
3. **Trích xuất Implementor.** Tạo interface theo thao tác nền tảng mà abstraction thực sự cần.
4. **Di chuyển mã backend.** Chuyển lời gọi SDK, kiểm tra riêng kênh và ánh xạ lỗi vào ConcreteImplementor.
5. **Tiêm Implementor vào Abstraction.** Thêm constructor nhận interface và chuyển quy trình chung sang lớp abstraction.
6. **Tách refined abstraction.** Giữ định dạng và quy tắc nghiệp vụ trong các lớp con mới; xóa phần gọi backend khỏi chúng.
7. **Lắp ghép tại composition root.** Cập nhật factory, cấu hình DI hoặc nơi tạo đối tượng để truyền đúng sender.
8. **Chuyển caller theo từng nhóm.** Mỗi lần thay một nhóm lớp kết hợp, chạy lại test và kiểm tra cấu hình.
9. **Loại bỏ đường cũ.** Chỉ xóa các lớp kết hợp cũ khi không còn caller và không còn đường tạo đối tượng nào sử dụng chúng.

Nếu cần triển khai theo nhiều đợt, có thể giữ adapter tạm thời với API cũ để chuyển tiếp sang abstraction mới. Adapter tương thích này chỉ là cầu nối trong quá trình di trú; cần có kế hoạch xóa khi caller đã chuyển xong để tránh duy trì hai mô hình lâu dài.

## 12. Những lỗi thường gặp khi trích xuất Implementor

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Chuyển toàn bộ `send()` sang Implementor, gồm cả định dạng nghiệp vụ | Sender phải biết từng loại thông báo | Giữ định dạng trong RefinedAbstraction |
| Interface nhận đối tượng `Notification` | Implementor phụ thuộc ngược vào Abstraction | Truyền recipient và content qua kiểu trung lập |
| Abstraction giữ `EmailSender` cụ thể | Không thể thay bằng SMS hoặc fake | Dùng kiểu `MessageSender` |
| Đặt `if (sender instanceof EmailSender)` trong lớp thông báo | Abstraction vẫn biết từng backend | Gọi đa hình qua interface |
| Trích xuất một interface quá rộng | ConcreteImplementor phải giả lập thao tác không hỗ trợ | Giữ hợp đồng nhỏ theo nhu cầu thực tế |
| Di chuyển code nhưng không kiểm tra hành vi | Có thể đổi định dạng, lỗi hoặc thứ tự gọi | Bổ sung test đặc trưng trước khi refactor |
| Xóa lớp cũ trước khi chuyển hết caller | Caller cũ không còn biên dịch hoặc chạy | Chuyển caller và xác minh trước khi xóa |

## 13. Checklist hoàn tất refactor

- [ ] Hai chiều biến thể và lý do thay đổi của mỗi chiều đã được xác định.
- [ ] Interface Implementor chỉ mô tả thao tác nền tảng mà Abstraction cần.
- [ ] Mã gọi backend và chi tiết SDK nằm trong ConcreteImplementor.
- [ ] Quy tắc nghiệp vụ và định dạng nằm trong Abstraction hoặc RefinedAbstraction.
- [ ] Abstraction giữ Implementor bằng composition và nhận dependency qua constructor.
- [ ] Không có kiểm tra kiểu concrete hoặc phụ thuộc ngược từ Implementor sang Abstraction.
- [ ] Composition root chọn và ghép implementation.
- [ ] Kiểm thử xác nhận hành vi trước và sau refactor tương đương.
- [ ] Các caller đã chuyển sang cấu trúc mới trước khi xóa lớp kết hợp cũ.

Refactor theo Bridge thành công khi một thay đổi về kênh gửi chỉ tác động đến ConcreteImplementor và cấu hình lắp ghép, còn thay đổi về loại thông báo chỉ tác động đến phía abstraction. Việc trích xuất Implementor tạo ra ranh giới rõ ràng để hai chiều có thể phát triển độc lập mà không làm mất hành vi đã có của hệ thống.
