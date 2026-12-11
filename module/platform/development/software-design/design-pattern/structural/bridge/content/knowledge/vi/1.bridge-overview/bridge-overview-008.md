# Dấu hiệu nên cân nhắc Bridge và trường hợp thiết kế đơn giản đã đủ

Bridge là mẫu thiết kế cấu trúc dùng khi một khái niệm có **hai chiều biến thể độc lập**. Mẫu này tách phần abstraction (giao diện và hành vi mà phía sử dụng làm việc cùng) khỏi phần implementation (cách thực hiện hành vi đó), rồi nối hai phần bằng composition. Nhờ vậy, mỗi chiều có thể phát triển mà không buộc chiều còn lại phải sinh thêm lớp con tương ứng.

Tuy nhiên, việc có một interface và một lớp sử dụng interface đó chưa đủ để kết luận rằng cần Bridge. Giá trị của Bridge xuất hiện khi cả hai phía thực sự cần thay đổi độc lập và việc ghép các biến thể đang làm thiết kế khó mở rộng. Nếu hệ thống chỉ có một chiều thay đổi, số trường hợp ít và ổn định, một thiết kế trực tiếp thường dễ hiểu, dễ bảo trì hơn.

## 1. Nhận diện hai chiều biến thể

Hãy bắt đầu bằng cách tìm hai câu hỏi khác nhau trong cùng một miền nghiệp vụ:

- **Đối tượng hoặc abstraction là gì?** Ví dụ: thông báo khẩn, lời nhắc; báo cáo; điều khiển từ xa cơ bản, điều khiển từ xa nâng cao.
- **Đối tượng đó được thực hiện bằng cách nào?** Ví dụ: gửi qua email, SMS hay push notification; lưu trên ổ đĩa hay lưu trên dịch vụ đám mây.

Nếu hai câu trả lời có thể thay đổi riêng rẽ, ta có hai chiều ứng viên cho Bridge. Chẳng hạn, một thông báo khẩn vẫn là thông báo khẩn dù được gửi qua email hay SMS; một kênh email cũng có thể gửi nhiều loại thông báo khác nhau.

Khi dùng kế thừa để biểu diễn đồng thời cả hai chiều, số lớp kết hợp có thể tăng theo tích số biến thể. Với ba loại thông báo và ba kênh gửi, thiết kế có thể bị đẩy tới chín lớp như `EmailUrgentNotification`, `SmsUrgentNotification`, `EmailReminderNotification`, `SmsReminderNotification` và các lớp tương tự. Khi thêm một loại thông báo mới, ta lại phải tạo lớp cho từng kênh; khi thêm kênh mới, ta lại phải tạo lớp cho từng loại thông báo.

Bridge tách hai trục đó:

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -MessageChannel channel
        +deliver()*
    }
    class UrgentNotification {
        <<Refined Abstraction>>
        +deliver()
    }
    class ReminderNotification {
        <<Refined Abstraction>>
        +deliver()
    }
    class MessageChannel {
        <<Implementor>>
        +send(recipient, subject, body)
    }
    class EmailChannel {
        <<Concrete Implementor>>
    }
    class SmsChannel {
        <<Concrete Implementor>>
    }
    Notification <|-- UrgentNotification
    Notification <|-- ReminderNotification
    Notification *--> MessageChannel
    MessageChannel <|.. EmailChannel
    MessageChannel <|.. SmsChannel
```

`Notification` là abstraction; `UrgentNotification` và `ReminderNotification` là các abstraction được tinh chỉnh. `MessageChannel` là implementor; `EmailChannel` và `SmsChannel` là các implementation cụ thể. Abstraction giữ một tham chiếu tới implementor và ủy quyền việc gửi thông báo cho nó.

## 2. Những dấu hiệu cho thấy Bridge đáng được cân nhắc

### Hai chiều thay đổi có lý do tồn tại riêng

Đây là dấu hiệu quan trọng nhất. Chẳng hạn, nhóm nghiệp vụ có thể bổ sung loại thông báo mới mà nhóm tích hợp không thay đổi cách gửi; đồng thời nhóm tích hợp có thể thêm kênh gửi mới mà không phải sửa logic của từng loại thông báo. Hai nhóm yêu cầu này có nhịp thay đổi và trách nhiệm khác nhau.

Nếu mọi biến thể luôn xuất hiện theo một cặp cố định, ví dụ một loại thông báo chỉ có duy nhất một kênh gửi và hai phần luôn được phát hành cùng nhau, việc tách thành hai trục có thể không đem lại lợi ích đáng kể.

### Số lớp kết hợp tăng nhanh hoặc có nhiều mã lặp

Hãy kiểm tra cây kế thừa và tên các lớp. Các tên ghép từ hai thuộc tính như `EmailUrgentNotification`, `SmsUrgentNotification`, `EmailReminderNotification`, `SmsReminderNotification` có thể cho thấy hai chiều đang bị gộp vào một hệ phân cấp. Nếu thêm một giá trị ở một chiều lại cần tạo nhiều lớp ở chiều kia, thiết kế đang chịu ảnh hưởng của sự bùng nổ tổ hợp.

Không phải cứ có nhiều lớp là phải dùng Bridge. Điều cần quan sát là các lớp có lặp cấu trúc hoặc buộc hai loại thay đổi độc lập phải chỉnh sửa cùng nhau hay không.

### Thêm một biến thể thường kéo theo sửa nhiều lớp không liên quan

Một dấu hiệu khác là mỗi lần thêm implementation mới, lập trình viên phải sửa tất cả lớp abstraction; hoặc mỗi abstraction mới lại phải sao chép logic kết nối với từng implementation. Điều này làm tăng phạm vi thay đổi và nguy cơ bỏ sót một tổ hợp.

Bridge giúp giới hạn thay đổi theo đúng trục: thêm một `MessageChannel` mới chủ yếu tác động đến phía implementor; thêm một loại `Notification` mới chủ yếu tác động đến phía abstraction. Hai phía vẫn cần tuân thủ hợp đồng chung, nhưng không phải tạo lớp cho từng cặp.

### Cần chọn implementation qua cấu hình hoặc lúc tạo đối tượng

Nếu ứng dụng cần chọn cách thực hiện theo môi trường, cấu hình, thiết bị hoặc yêu cầu của người dùng, composition tạo ra điểm kết nối rõ ràng. Ví dụ, cùng một thông báo khẩn có thể được gửi qua `EmailChannel` khi cần nội dung dài hoặc `SmsChannel` khi cần báo nhanh.

Bridge cho phép thay implementation bằng cách truyền một implementor khác khi tạo đối tượng. Việc thay nóng implementation trên chính một đối tượng đang chạy chỉ có nếu thiết kế bổ sung cơ chế thay thế phù hợp; đó không phải khả năng tự động mà Bridge luôn cung cấp.

### Hai phía cần được kiểm thử và tái sử dụng riêng

Khi abstraction có thể kiểm thử với một implementor giả, hoặc một implementor có thể phục vụ nhiều abstraction, việc tách hai phía giúp kiểm thử tập trung hơn. Ví dụ, có thể kiểm thử `UrgentNotification` bằng một `MessageChannel` giả để xác nhận nội dung gửi mà không cần kết nối email hoặc SMS thật. Đây là lợi ích bổ sung; nó chỉ có ý nghĩa khi ranh giới abstraction/implementation phản ánh đúng trách nhiệm trong hệ thống.

## 3. Ví dụ Java: tách loại thông báo khỏi kênh gửi

Giả sử ứng dụng có hai loại thông báo và hai kênh gửi. Nếu tạo một lớp cho từng cặp, mỗi thay đổi sẽ làm tăng số lớp kết hợp. Ta có thể dùng Bridge để giữ loại thông báo và kênh gửi ở hai hệ phân cấp riêng. Hợp đồng `MessageChannel` nhận người nhận, tiêu đề và nội dung chung; mỗi kênh tự quyết định cách chuyển những dữ liệu đó tới dịch vụ tương ứng.

```java
import java.util.Objects;

interface MessageChannel {
    void send(String recipient, String subject, String body);
}

final class EmailChannel implements MessageChannel {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("EMAIL tới " + recipient + " | " + subject + ": " + body);
    }
}

final class SmsChannel implements MessageChannel {
    @Override
    public void send(String recipient, String subject, String body) {
        System.out.println("SMS tới " + recipient + ": " + subject + " - " + body);
    }
}

abstract class Notification {
    private final MessageChannel channel;
    private final String recipient;

    protected Notification(MessageChannel channel, String recipient) {
        this.channel = Objects.requireNonNull(channel);
        this.recipient = Objects.requireNonNull(recipient);
    }

    protected final void send(String subject, String body) {
        channel.send(recipient, subject, body);
    }

    public abstract void deliver();
}

final class UrgentNotification extends Notification {
    private final String message;

    UrgentNotification(MessageChannel channel, String recipient, String message) {
        super(channel, recipient);
        this.message = message;
    }

    @Override
    public void deliver() {
        send("Thông báo khẩn", message);
    }
}

final class ReminderNotification extends Notification {
    private final String task;

    ReminderNotification(MessageChannel channel, String recipient, String task) {
        super(channel, recipient);
        this.task = task;
    }

    @Override
    public void deliver() {
        send("Nhắc việc", "Bạn cần hoàn thành: " + task);
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Notification urgentByEmail = new UrgentNotification(
                new EmailChannel(), "an@example.com", "Máy chủ cần được kiểm tra");
        Notification urgentBySms = new UrgentNotification(
                new SmsChannel(), "+84901234567", "Máy chủ đang gặp sự cố");
        Notification reminderByEmail = new ReminderNotification(
                new EmailChannel(), "binh@example.com", "gửi báo cáo tuần");

        urgentByEmail.deliver();
        urgentBySms.deliver();
        reminderByEmail.deliver();
    }
}
```

`UrgentNotification` chỉ mô tả nội dung và quy tắc gửi của thông báo khẩn. Nó không cần biết kênh đang gọi API email hay SMS. Tương tự, `EmailChannel` không cần biết đối tượng gọi nó là thông báo khẩn hay lời nhắc; nó chỉ thực hiện hợp đồng `MessageChannel`.

Ta có thể ghép `UrgentNotification` hoặc `ReminderNotification` với `EmailChannel` hoặc `SmsChannel`. Với hai loại thông báo và hai kênh, ta có bốn tổ hợp mà không cần bốn lớp con kết hợp. Khi thêm `DigestNotification`, ta bổ sung một abstraction; khi thêm `PushChannel`, ta bổ sung một implementor. Do hợp đồng gửi nhận dữ liệu chung, các kênh hiện có không phải sửa chỉ vì có thêm loại thông báo mới.

Trong ví dụ này, `channel` là `final`, vì vậy implementation được chọn khi tạo thông báo. Nếu yêu cầu nghiệp vụ cần đổi kênh sau khi đối tượng đã tồn tại, có thể thiết kế một phương thức thay thế hoặc một cơ chế cấu hình riêng; hãy thêm khả năng đó khi có nhu cầu thực tế.

## 4. Khi thiết kế đơn giản đã đủ

Bridge tạo thêm interface, lớp, tham chiếu và một bước ủy quyền. Những thành phần này có chi phí đọc hiểu và bảo trì. Nếu vấn đề chưa xuất hiện, việc đưa Bridge vào sớm có thể khiến thiết kế khó theo dõi hơn.

| Tình huống | Thiết kế thường đã đủ | Lý do |
|---|---|---|
| Chỉ có một chiều biến thể | Một interface với vài implementation, hoặc kế thừa đơn giản | Chưa có hai trục độc lập cần tách |
| Chỉ có một implementation và chưa có áp lực mở rộng | Một lớp trực tiếp thực hiện hành vi | Thêm implementor interface có thể chỉ tạo thêm lớp trung gian |
| Có rất ít tổ hợp và chúng ổn định | Một vài lớp cụ thể hoặc điều kiện đơn giản | Chi phí của Bridge có thể lớn hơn vấn đề cần giải quyết |
| Các biến thể luôn đi cùng nhau | Một abstraction thống nhất | Không có nhu cầu thay đổi độc lập để hưởng lợi từ việc tách trục |
| Khác biệt chỉ là một giá trị cấu hình nhỏ | Tham số hoặc cấu hình | Không nhất thiết cần một hệ phân cấp implementation riêng |
| Cần bọc một API cũ có giao diện không phù hợp | Adapter | Mục tiêu chính là làm hai giao diện không tương thích làm việc được với nhau |

Ví dụ, một ứng dụng chỉ có một cách gửi thông báo nhưng có ba loại thông báo với nội dung khác nhau. Nếu mỗi loại chỉ thay đổi dữ liệu và một ít quy tắc, các lớp thông báo đơn giản có thể đã đủ. Không cần tạo `MessageImplementor` chỉ để dự phòng khả năng có thêm kênh gửi trong tương lai.

Tương tự, nếu hệ thống chỉ có một kênh gửi và chỉ có một loại thông báo, một lớp thông báo gọi trực tiếp dịch vụ gửi có thể là lựa chọn hợp lý. Khi xuất hiện thêm loại thông báo hoặc kênh gửi và các chiều bắt đầu thay đổi riêng, ta có thể đánh giá lại thiết kế dựa trên áp lực thực tế.

## 5. Phân biệt Bridge với Strategy và Adapter

Ba mẫu này đều có thể sử dụng composition và ủy quyền, nhưng giải quyết các vấn đề khác nhau:

| Mẫu | Câu hỏi thiết kế chính | Khi nên nghĩ đến |
|---|---|---|
| Bridge | Làm sao để abstraction và implementation biến đổi độc lập? | Có hai chiều thay đổi và muốn tách hai hệ phân cấp |
| Strategy | Làm sao để thay thế một thuật toán hoặc chính sách cho một nhiệm vụ? | Một hành vi có nhiều thuật toán có thể hoán đổi |
| Adapter | Làm sao để dùng một thành phần có giao diện hiện tại không khớp với bên gọi? | Cần chuyển đổi giao diện hoặc cách gọi để tích hợp thành phần có sẵn |

Strategy có thể là cách triển khai một hành vi được ủy quyền trong Bridge, nhưng mục tiêu thiết kế khác nhau. Bridge tổ chức hai chiều biến thể của một cấu trúc; Strategy tập trung vào việc chọn một thuật toán cho một hành vi. Adapter thường xuất hiện khi tích hợp hoặc tái sử dụng một API đã có; Bridge được thiết kế để hai phía có thể phát triển độc lập ngay trong cấu trúc của hệ thống.

## 6. Cách quyết định và refactor an toàn

Trước khi chọn Bridge, hãy trả lời lần lượt:

1. Có thể gọi tên rõ ràng hai chiều biến thể không? Ví dụ: loại thông báo và kênh gửi.
2. Mỗi chiều có lý do nghiệp vụ hoặc kỹ thuật để thay đổi riêng không?
3. Việc ghép hai chiều hiện gây ra nhiều lớp kết hợp, mã lặp hoặc các lần sửa lan rộng không?
4. Có thể định nghĩa một hợp đồng implementation nhỏ, ổn định để abstraction ủy quyền không?

Nếu câu trả lời cho hai câu đầu là “không”, thường chưa cần Bridge. Nếu hai câu đầu là “có” nhưng chưa có chi phí đáng kể ở câu thứ ba, hãy cân nhắc giữ thiết kế đơn giản và theo dõi khi yêu cầu thay đổi. Bridge đáng đầu tư hơn khi hai chiều độc lập đã tạo ra chi phí bảo trì cụ thể.

Khi refactor, có thể thực hiện theo các bước sau:

1. Liệt kê các lớp hiện tại và đánh dấu mỗi lớp thuộc chiều abstraction nào, chiều implementation nào.
2. Tìm phần mã chỉ chịu trách nhiệm cho implementation, rồi đưa phần đó vào một interface implementor.
3. Tạo các implementation cụ thể cho interface này và chuyển mã thực thi tương ứng vào từng lớp.
4. Cho abstraction nhận implementor qua constructor; các lớp abstraction gọi hợp đồng đó thay vì gọi trực tiếp thư viện hoặc lớp cụ thể.
5. Tách các lớp abstraction cụ thể khỏi các lớp implementation cụ thể, sau đó loại bỏ những lớp kết hợp đã trở nên dư thừa.
6. Kiểm thử các tổ hợp quan trọng, bao gồm việc thêm một abstraction hoặc implementor mới mà không phải sửa hàng loạt lớp ở trục còn lại.

Giữ hợp đồng implementor vừa đủ cho nhu cầu của abstraction. Nếu interface chứa quá nhiều thao tác không liên quan, hoặc abstraction phải kiểm tra kiểu cụ thể rồi rẽ nhánh theo từng implementor, ranh giới tách chưa tốt. Cũng cần kiểm tra nơi khởi tạo đối tượng: factory hoặc dependency injection có thể giúp chọn đúng cặp abstraction/implementation mà không làm rò rỉ lựa chọn đó vào mã nghiệp vụ.

## 7. Tự đánh giá một tình huống

Hãy xét ba tình huống sau:

- **Một loại báo cáo, nhiều định dạng xuất:** nếu định dạng PDF, HTML và CSV có thể thay đổi độc lập với cấu trúc báo cáo, một abstraction báo cáo kết hợp với implementation xuất là ứng viên cho Bridge. Nếu chỉ có một báo cáo và vài dòng chuyển đổi dữ liệu nhỏ, một hàm xuất đơn giản có thể đủ.
- **Một thuật toán tính phí với ba chính sách:** nếu chỉ cần hoán đổi chính sách tính phí, Strategy thường diễn đạt mục tiêu trực tiếp hơn Bridge.
- **Tích hợp thư viện thanh toán có API khác hệ thống hiện tại:** nếu cần chuyển đổi lời gọi và dữ liệu để tương thích, Adapter thường phù hợp hơn Bridge.

Hãy chọn mẫu dựa trên nguyên nhân của sự thay đổi. Nếu nguyên nhân là hai chiều cần tiến hóa độc lập, Bridge là lựa chọn đáng cân nhắc. Nếu chỉ có một hành vi cần hoán đổi, Strategy có thể đơn giản hơn. Nếu cần nối hai giao diện không tương thích, Adapter thường đúng trọng tâm hơn.

## Kết luận

Bridge phù hợp khi abstraction và implementation có hai chiều biến thể độc lập, và việc gộp chúng vào một hệ phân cấp đang tạo ra lớp kết hợp hoặc thay đổi lan rộng. Khi hệ thống chỉ có một chiều biến thể, ít trường hợp ổn định hoặc chưa có áp lực mở rộng thực tế, hãy giữ thiết kế trực tiếp. Mục tiêu là tạo đúng ranh giới để thay đổi ở một phía không buộc phía kia thay đổi theo, đồng thời giữ số lớp và mức gián tiếp tương xứng với lợi ích nhận được.
