# Tạo quá nhiều lớp trung gian khi composition đơn giản đã giải quyết yêu cầu

Bridge giúp tách hai chiều biến thể độc lập, nhưng không phải mọi dependency có thể thay thế đều cần một hệ phân cấp Bridge. Nếu ứng dụng chỉ có một hành vi mức cao và cần dùng một collaborator qua interface, composition đơn giản thường đã đủ. Thêm nhiều lớp facade, factory, adapter hoặc abstraction chỉ chuyển tiếp lời gọi có thể làm code khó lần theo mà không tạo thêm khả năng mở rộng có giá trị.

Hãy chọn cấu trúc nhỏ nhất thể hiện đúng những lý do thay đổi của hệ thống. Dùng Bridge khi cả phía abstraction và phía implementation đều có biến thể cần phát triển độc lập. Nếu chỉ cần thay một collaborator, hãy tiêm collaborator đó vào lớp sử dụng và giữ hợp đồng rõ ràng.

## Dấu hiệu đang tạo quá nhiều lớp trung gian

Một thiết kế có thể đang over-engineering khi đường gọi chỉ đi qua nhiều lớp mà mỗi lớp:

- Nhận một lời gọi rồi gọi lại đúng một phương thức với cùng tham số.
- Không thêm quy tắc nghiệp vụ, chuyển đổi dữ liệu, bảo vệ tài nguyên hoặc chính sách có ý nghĩa.
- Chỉ tồn tại để che tên của đối tượng kế tiếp, trong khi client không có nhu cầu về một API khác.
- Buộc người đọc mở nhiều file để tìm nơi thực sự thực hiện thao tác.
- Có factory riêng dù chỉ tạo một lớp concrete cố định và không có lựa chọn cấu hình.
- Tạo một interface cho mỗi lớp mà không có ranh giới thay đổi hoặc nhu cầu thay thế thực tế.

Ví dụ, một luồng gửi lời nhắc có thể bị tách thành:

```mermaid
flowchart TD
    C[ReminderController] --> F[ReminderFacade]
    F --> A[ReminderApplicationService]
    A --> P[ReminderSenderProxy]
    P --> D[ReminderSenderAdapter]
    D --> S[EmailSender]
```

Nếu bốn lớp trung gian chỉ chuyển tiếp cùng một lời gọi `sendReminder(...)`, chúng chưa tạo ra bốn trách nhiệm riêng. Chúng chỉ tăng số điểm phải đọc, debug và kiểm thử.

Không nên kết luận chỉ từ số lượng lớp. Một lớp trung gian vẫn có giá trị nếu nó thực sự xác thực quyền, chuyển đổi giao thức, thực hiện retry, ghi telemetry, quản lý transaction hoặc cô lập một dependency bên ngoài. Điều cần đánh giá là trách nhiệm mà mỗi lớp bổ sung, không phải tên gọi hay số dòng code.

## Khi composition đơn giản là đủ

Giả sử ứng dụng chỉ có một loại hành vi: gửi lời nhắc. Có thể thay cách gửi giữa email và SMS, nhưng không có nhiều loại abstraction với quy tắc riêng cần kết hợp với nhiều kênh. Một interface cho collaborator và constructor injection là đủ:

```java
interface MessageSender {
    void send(String recipient, String subject, String body);
}

class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("Email to " + recipient + ": " + subject);
    }
}

class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("SMS to " + recipient + ": " + body);
    }
}

class ReminderService {
    private final MessageSender sender;

    ReminderService(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    public void sendReminder(String recipient, String message) {
        String subject = "Reminder";
        sender.send(recipient, subject, message);
    }
}
```

Composition root lựa chọn collaborator và tiêm vào service:

```java
MessageSender sender = new EmailSender();
ReminderService reminders = new ReminderService(sender);
reminders.sendReminder("user@example.test", "Cuộc hẹn bắt đầu lúc 9 giờ.");
```

Khi cần SMS, composition root có thể tạo `SmsSender` thay cho `EmailSender`. `ReminderService` vẫn giữ một trách nhiệm ổn định: tạo và gửi lời nhắc. Nó không cần một `ReminderAbstraction`, `ReminderImplementationBridge`, `SenderFactoryFacade` hoặc một lớp kết hợp cho từng cặp.

Thiết kế này vẫn dùng interface và composition. Nó chỉ chưa cần Bridge vì chưa có hai hệ phân cấp biến thể độc lập. Nếu về sau xuất hiện nhiều loại lời nhắc với hành vi mức cao riêng, và mỗi loại cần hoạt động với nhiều kênh gửi độc lập, lúc đó hãy đánh giá lại.

## Phân biệt composition đơn giản với Bridge

| Tiêu chí | Composition đơn giản | Bridge |
|---|---|---|
| Mục tiêu | Tiêm một dependency để một lớp thực hiện công việc. | Tách hai chiều biến thể có thể mở rộng độc lập. |
| Phía abstraction | Thường một service hoặc một API ổn định. | Có thể có Abstraction và nhiều Refined Abstraction. |
| Phía implementation | Một interface với một hoặc vài implementation thay thế. | Implementor contract và các Concrete Implementor tạo thành chiều biến thể riêng. |
| Số tổ hợp | Không có ma trận hai chiều cần quản lý. | Tránh tạo lớp cho mọi cặp abstraction/implementation. |
| Khi thêm biến thể | Thường thêm một collaborator hoặc cấu hình. | Có thể thêm một lớp ở một phía mà không sửa hệ phân cấp phía kia. |
| Ví dụ | `ReminderService` dùng `MessageSender`. | `Alert`/`SecurityAlert` kết hợp với `EmailChannel`/`SmsChannel`/`PushChannel`. |

Sự khác biệt không nằm ở việc có interface hay có thể thay đối tượng lúc runtime. Cả hai cấu trúc đều có thể dùng interface, composition và constructor injection. Khác biệt là có cần tách hai trục biến thể và giữ cho chúng tiến hóa độc lập hay không.

## Khi nào Bridge thực sự có ích?

Giả sử sản phẩm mở rộng từ một loại lời nhắc thành nhiều loại cảnh báo:

- `SecurityAlert` có quy tắc ưu tiên, nội dung và xử lý xác nhận riêng.
- `BillingAlert` có quy tắc nội dung và liên kết thanh toán riêng.
- Các cảnh báo này đều có thể gửi qua email, SMS hoặc push notification.

Hai chiều biến thể lúc này độc lập: loại cảnh báo và kênh gửi. Nếu tạo lớp kết hợp như `SecurityEmailAlert`, `SecuritySmsAlert`, `BillingEmailAlert`, `BillingSmsAlert` và tiếp tục nhân lên khi thêm push, số lớp sẽ tăng theo mọi tổ hợp.

Bridge giúp biểu diễn hai phía:

```mermaid
classDiagram
    class Alert {
        <<abstract>>
        -AlertChannel channel
        +send()
        #createMessage()
    }
    class SecurityAlert {
        #createMessage()
    }
    class BillingAlert {
        #createMessage()
    }
    class AlertChannel {
        <<interface>>
        +deliver(message)
    }
    class EmailChannel
    class SmsChannel
    class PushChannel
    Alert <|-- SecurityAlert
    Alert <|-- BillingAlert
    Alert --> AlertChannel : composition
    AlertChannel <|.. EmailChannel
    AlertChannel <|.. SmsChannel
    AlertChannel <|.. PushChannel
```

Mỗi loại cảnh báo chịu trách nhiệm tạo nội dung và quy tắc mức cao. Mỗi channel chịu trách nhiệm chuyển nội dung qua một công nghệ gửi cụ thể. Không cần biết lớp cảnh báo cụ thể để gửi thông điệp, và không cần biết channel cụ thể để tạo nội dung cảnh báo.

Ví dụ Java rút gọn:

```java
interface AlertChannel {
    void deliver(String recipient, String message);
}

class EmailChannel implements AlertChannel {
    public void deliver(String recipient, String message) {
        System.out.println("Email -> " + recipient + ": " + message);
    }
}

class SmsChannel implements AlertChannel {
    public void deliver(String recipient, String message) {
        System.out.println("SMS -> " + recipient + ": " + message);
    }
}

abstract class Alert {
    private final AlertChannel channel;
    private final String recipient;

    protected Alert(AlertChannel channel, String recipient) {
        this.channel = java.util.Objects.requireNonNull(channel);
        this.recipient = java.util.Objects.requireNonNull(recipient);
    }

    public final void send() {
        channel.deliver(recipient, createMessage());
    }

    protected abstract String createMessage();
}

class SecurityAlert extends Alert {
    private final String event;

    SecurityAlert(AlertChannel channel, String recipient, String event) {
        super(channel, recipient);
        this.event = event;
    }

    protected String createMessage() {
        return "Cảnh báo bảo mật: " + event;
    }
}

class BillingAlert extends Alert {
    private final long overdueAmount;

    BillingAlert(AlertChannel channel, String recipient, long overdueAmount) {
        super(channel, recipient);
        this.overdueAmount = overdueAmount;
    }

    protected String createMessage() {
        return "Khoản thanh toán quá hạn: " + overdueAmount;
    }
}
```

Composition root ghép các cặp hợp lệ:

```java
Alert securityByEmail = new SecurityAlert(
        new EmailChannel(), "security@example.test", "Đăng nhập lạ");

Alert billingBySms = new BillingAlert(
        new SmsChannel(), "+84000000000", 250000);

securityByEmail.send();
billingBySms.send();
```

Khi thêm `PushChannel`, các lớp `SecurityAlert` và `BillingAlert` không cần thay đổi nếu chúng chỉ phụ thuộc `AlertChannel`. Khi thêm `InventoryAlert`, các channel hiện có cũng không cần biết lớp mới. Đây là trường hợp hai chiều biến thể thực sự được tách.

## Không tạo lớp trung gian chỉ để chuyển tiếp

Một lớp trung gian nên tồn tại khi nó tạo ra ranh giới hoặc chính sách có ý nghĩa. Hãy so sánh hai trường hợp:

| Lớp trung gian | Có giá trị khi | Có thể bỏ khi |
|---|---|---|
| Facade | Cung cấp API đơn giản cho một subsystem phức tạp. | Chỉ đổi tên phương thức rồi gọi đúng một phương thức bên dưới. |
| Adapter | Chuyển đổi interface, dữ liệu hoặc giao thức không tương thích. | Hai interface đã trùng hợp đồng và không có chuyển đổi. |
| Decorator | Thêm trách nhiệm như logging, retry hoặc caching mà không sửa đối tượng gốc. | Chỉ chuyển tiếp lời gọi không thêm hành vi. |
| Proxy | Kiểm soát truy cập, lazy loading, remote call hoặc vòng đời. | Không có kiểm soát hay hành vi bổ sung. |
| Factory | Đóng gói lựa chọn hoặc quy trình tạo có nhiều nhánh, cấu hình hay quy tắc. | Chỉ tạo một concrete class cố định bằng một dòng `new`. |
| Bridge Abstraction | Có hệ phân cấp hành vi mức cao cần kết hợp độc lập với hệ implementor. | Chỉ có một service và một dependency đơn giản. |

Không nên loại bỏ một lớp chỉ vì nó có ít dòng code. Một adapter chuyển đổi protocol hoặc decorator đo latency có thể rất nhỏ nhưng vẫn có trách nhiệm rõ ràng. Ngược lại, một chuỗi nhiều lớp chỉ truyền nguyên tham số và kết quả thường không đem lại giá trị.

## Cách đơn giản hóa một thiết kế đã có quá nhiều lớp

Khi thấy nhiều lớp trung gian, hãy lần theo một use case thực tế và ghi lại mỗi lớp đang đóng góp điều gì:

1. **Theo dấu một lời gọi từ client đến nơi thực thi.** Ghi lại các lớp đi qua và phương thức được gọi ở mỗi bước.
2. **Xác định phần xử lý thực sự.** Tìm lớp thực hiện nghiệp vụ, chuyển đổi dữ liệu, I/O hoặc chính sách. Các lớp còn lại có thể chỉ là pass-through.
3. **Kiểm tra lý do tồn tại của từng ranh giới.** Hỏi liệu nó có bảo vệ một dependency, làm rõ quyền sở hữu, tạo điểm mở rộng hoặc cô lập một công nghệ không.
4. **Giữ interface có giá trị.** Nếu service cần thay implementation, kiểm thử bằng fake hoặc phụ thuộc vào một cổng bên ngoài, interface có thể vẫn cần dù chỉ có một implementation hôm nay.
5. **Gộp các lớp chỉ chuyển tiếp.** Nếu hai lớp có cùng trách nhiệm và không có hợp đồng riêng, chuyển lời gọi trực tiếp qua dependency cần thiết.
6. **Đặt việc tạo đối tượng ở composition root.** Không để từng lớp trung gian tự tạo lớp kế tiếp nếu điều đó làm dependency khó thấy.
7. **Chạy lại kiểm thử hành vi.** Xác nhận kết quả, exception, logging, authorization, retry và các side effect vẫn được giữ.

Không gộp các lớp có trách nhiệm khác nhau chỉ để giảm số file. Mục tiêu là giảm indirection không cần thiết trong khi giữ các ranh giới có ý nghĩa.

## Kiểm thử cấu trúc đơn giản

Với composition đơn giản, có thể kiểm thử service bằng một fake collaborator mà không cần dựng nhiều factory hoặc facade:

```java
class RecordingSender implements MessageSender {
    String recipient;
    String subject;
    String body;

    @Override
    public void send(String recipient, String subject, String body) {
        this.recipient = recipient;
        this.subject = subject;
        this.body = body;
    }
}

// Trong test:
RecordingSender sender = new RecordingSender();
ReminderService service = new ReminderService(sender);

service.sendReminder("person@example.test", "Nộp báo cáo hôm nay");

// Xác nhận sender nhận đúng recipient, subject và body.
```

Với Bridge thực sự, kiểm thử thêm các chiều kết hợp: một abstraction với nhiều implementor phù hợp và một implementor với nhiều refined abstraction. Dùng contract tests để xác nhận mọi concrete implementor tuân thủ cùng ngữ nghĩa. Không cần tạo lớp test trung gian cho mỗi cặp nếu fake implementor và factory test đã đủ.

## Các câu hỏi trước khi thêm một lớp mới

- Lớp này có quy tắc hoặc trách nhiệm riêng có thể mô tả trong một câu không?
- Nó có chuyển đổi dữ liệu, bảo vệ một ranh giới, quản lý tài nguyên hoặc thêm chính sách không?
- Nếu bỏ lớp này và gọi dependency trực tiếp, hành vi hoặc hợp đồng có thay đổi không?
- Có hai chiều biến thể độc lập cần phát triển riêng, hay chỉ một dependency cần thay thế?
- Interface này có giúp kiểm thử hoặc cô lập công nghệ, hay chỉ phản chiếu một lớp concrete duy nhất mà không có nhu cầu thực tế?
- Factory có nhiều lựa chọn hoặc quy tắc tạo đủ phức tạp để đáng tồn tại không?
- Mỗi lớp có làm cho luồng điều khiển dễ hiểu hơn hay buộc người đọc nhảy qua nhiều file hơn?

Nếu câu trả lời cho thấy chỉ cần một collaborator có thể thay thế, hãy dùng composition đơn giản. Nếu hai chiều biến thể có thể mở rộng độc lập và nếu không tách sẽ tạo ra lớp kết hợp hoặc phụ thuộc chéo, Bridge là lựa chọn hợp lý.

## Phân biệt với Strategy và các mẫu khác

Một `MessageSender` có thể trông giống Strategy vì service ủy quyền công việc gửi cho một implementation được chọn. Nếu nhiệm vụ chỉ là chọn một cách gửi, đó là composition với một policy/strategy đơn giản. Chỉ khi nhiều loại thông báo có hành vi mức cao riêng và nhiều kênh gửi cần kết hợp độc lập thì cấu trúc Bridge mới có lợi.

Adapter giải quyết sự không tương thích giữa hai interface; Decorator bổ sung hành vi quanh một đối tượng; Proxy kiểm soát việc truy cập; Facade đơn giản hóa một subsystem. Các mẫu này có thể nằm trong implementation của Bridge hoặc được dùng riêng. Không cần thêm chúng chỉ để tạo thêm một tầng trừu tượng.

Một thiết kế tốt không được đo bằng số lượng interface hay lớp trung gian. Nó được đánh giá bằng việc mỗi abstraction bảo vệ một lý do thay đổi có thật, dependency rõ ràng, và người đọc có thể theo dõi lời gọi mà không phải vượt qua các tầng chuyển tiếp vô nghĩa. Composition đơn giản là lựa chọn đúng khi nó đã đáp ứng yêu cầu; Bridge chỉ nên xuất hiện khi hai chiều biến thể độc lập thực sự cần được tách.
