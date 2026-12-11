# Phân chia trách nhiệm điều phối và thực thi trong một ca sử dụng

Trong Bridge, một yêu cầu của client thường đi qua hai nhánh cộng tác: nhánh **abstraction** điều phối hành vi ở mức cao và nhánh **implementation** thực hiện thao tác nền tảng. Abstraction giữ một tham chiếu đến `Implementor`, gọi hợp đồng mà interface này công bố và nhận kết quả hoặc lỗi trả về. Concrete Implementor xử lý chi tiết của nền tảng, giao thức hoặc dịch vụ cụ thể.

Điều cần hiểu khi đọc luồng cộng tác là mỗi đối tượng chịu trách nhiệm cho phần nào của ca sử dụng. Client khởi tạo hoặc nhận một cặp abstraction/implementation phù hợp rồi gọi API abstraction. Abstraction quyết định trình tự nghiệp vụ và ủy quyền thao tác thích hợp. Implementor không cần biết loại abstraction nào đã gọi nó; nó chỉ cần thực hiện đúng hợp đồng của mình.

## Các vai trò trong một lần gọi

Một cấu trúc Bridge có bốn vai trò chính. Chúng cộng tác trong cùng một yêu cầu nhưng có ranh giới trách nhiệm khác nhau.

| Vai trò | Trách nhiệm trong luồng gọi | Điều nên tránh |
|---|---|---|
| **Client** | Gọi API mức cao và sử dụng kết quả. Ở điểm lắp ghép, chọn một abstraction cùng một implementor tương thích. | Tự xử lý chi tiết nền tảng hoặc gọi thẳng concrete implementor để bỏ qua abstraction. |
| **Abstraction** | Cung cấp API cho client, giữ tham chiếu `Implementor`, điều phối các bước chung và ủy quyền thao tác nền tảng. | Tạo concrete implementor bên trong hoặc chứa nhánh điều kiện cho từng nền tảng. |
| **Refined Abstraction** | Mở rộng hành vi mức cao, bổ sung quy tắc hoặc cách biểu diễn của một biến thể abstraction. Nó có thể kế thừa luồng chung và cung cấp phần thay đổi của mình. | Biết lớp concrete implementor cụ thể hoặc tự thực hiện chi tiết gửi, vẽ, lưu trữ của nền tảng. |
| **Implementor / Concrete Implementor** | Interface `Implementor` định nghĩa thao tác nền tảng. Concrete Implementor thực hiện thao tác đó cho một công nghệ hoặc môi trường cụ thể. | Điều phối quy trình nghiệp vụ của abstraction hoặc phụ thuộc vào các lớp Refined Abstraction. |

Client thường không cần biết tên lớp concrete ở cả hai phía. Trong một ứng dụng, composition root (điểm lắp ghép đối tượng như cấu hình khởi động hoặc factory) có thể tạo `new UrgentNotification(new EmailTransport())`, sau đó truyền đối tượng `Notification` cho phần nghiệp vụ. Phần nghiệp vụ chỉ gọi `send()`.

## Luồng cộng tác qua từng bước

Xét một dịch vụ thông báo. Hệ thống có hai chiều biến thể: loại thông báo (`BasicNotification`, `UrgentNotification`) và kênh gửi (`EmailTransport`, `SmsTransport`). Khi client gửi một thông báo khẩn qua email, luồng gọi diễn ra như sau:

1. **Lắp ghép đối tượng.** Composition root tạo một `EmailTransport`, rồi truyền nó vào `UrgentNotification`. Trường trong abstraction được khai báo theo interface `MessageTransport`, nên abstraction không phụ thuộc vào lớp email cụ thể.
2. **Client bắt đầu ca sử dụng.** Client gọi `send(recipient, message)` trên đối tượng có API kiểu `Notification`.
3. **Abstraction điều phối.** Phương thức `send` kiểm tra đầu vào và gọi `formatMessage`. Lời gọi này được phân giải theo kiểu thực tế của abstraction, nên `UrgentNotification` có thể bổ sung dấu hiệu khẩn cấp.
4. **Ủy quyền thao tác nền tảng.** Sau khi có nội dung, `Notification` gọi `transport.send(recipient, content)` qua interface `MessageTransport`.
5. **Concrete Implementor thực thi.** Đối tượng thực tế là `EmailTransport`, nên cơ chế dispatch của Java chuyển lời gọi đến `EmailTransport.send`. Lớp này thực hiện cách gửi email cụ thể.
6. **Trả kết quả hoặc lỗi.** Khi thao tác hoàn tất, lời gọi quay lại abstraction rồi trở về client. Nếu concrete implementor báo lỗi, lỗi đi ngược theo call stack trừ khi một lớp ở ranh giới được thiết kế rõ ràng để chuyển đổi hoặc xử lý nó.

```mermaid
sequenceDiagram
    actor Client
    participant N as urgent: UrgentNotification
    participant T as channel: MessageTransport
    Client->>N: send(recipient, message)
    N->>N: formatMessage(message)
    Note over N: Dynamic dispatch đến UrgentNotification
    N->>T: send(recipient, formattedMessage)
    Note over T: Đối tượng runtime là EmailTransport; phương thức send() của lớp này thực thi
    T-->>N: trả về
    N-->>Client: trả về hoặc truyền lỗi
```

Trong sơ đồ, `T` là đối tượng runtime có kiểu tham chiếu `MessageTransport` và lớp thực tế `EmailTransport`. Interface không chạy một đoạn mã trung gian; nó là hợp đồng để Java chọn phương thức của lớp hiện thực tại runtime.

Có hai điểm phân giải hành vi trong một yêu cầu Bridge:

- Lời gọi `formatMessage` được phân giải theo lớp abstraction thực tế (`BasicNotification` hoặc `UrgentNotification`). Đây là biến thể ở phía abstraction.
- Lời gọi `transport.send` được phân giải theo lớp implementation thực tế (`EmailTransport` hoặc `SmsTransport`). Đây là biến thể ở phía implementation.

Hai điểm dispatch độc lập giúp có thể thay một phía mà không phải nhân bản lớp ở phía còn lại.

## Ví dụ Java: một ca sử dụng gửi thông báo

Ví dụ sau thể hiện rõ phần điều phối chung và phần thực thi theo kênh. `Notification` là `Abstraction`; `UrgentNotification` là `Refined Abstraction`; `MessageTransport` là `Implementor`; `EmailTransport` và `SmsTransport` là `Concrete Implementor`.

```java
import java.util.Objects;

// Implementor: hợp đồng gửi nội dung qua một kênh.
interface MessageTransport {
    void send(String recipient, String content);
}

// Concrete Implementor A: thực hiện việc gửi qua email.
class EmailTransport implements MessageTransport {
    @Override
    public void send(String recipient, String content) {
        System.out.println("Gửi email đến " + recipient + ": " + content);
    }
}

// Concrete Implementor B: thực hiện việc gửi qua SMS.
class SmsTransport implements MessageTransport {
    @Override
    public void send(String recipient, String content) {
        System.out.println("Gửi SMS đến " + recipient + ": " + content);
    }
}

// Abstraction: sở hữu luồng gửi chung và ủy quyền thao tác gửi.
abstract class Notification {
    private final MessageTransport transport;

    protected Notification(MessageTransport transport) {
        this.transport = Objects.requireNonNull(transport, "transport");
    }

    public final void send(String recipient, String message) {
        Objects.requireNonNull(recipient, "recipient");
        Objects.requireNonNull(message, "message");

        String content = formatMessage(message);
        transport.send(recipient, content);
    }

    // Điểm mở rộng của phía abstraction.
    protected abstract String formatMessage(String message);
}

// Refined Abstraction A: thông báo thông thường.
class BasicNotification extends Notification {
    public BasicNotification(MessageTransport transport) {
        super(transport);
    }

    @Override
    protected String formatMessage(String message) {
        return message;
    }
}

// Refined Abstraction B: thêm dấu hiệu khẩn cấp vào nội dung.
class UrgentNotification extends Notification {
    public UrgentNotification(MessageTransport transport) {
        super(transport);
    }

    @Override
    protected String formatMessage(String message) {
        return "[KHẨN] " + message;
    }
}

public class BridgeCollaborationDemo {
    public static void main(String[] args) {
        // Composition root chọn hai biến thể cần kết hợp.
        Notification urgentEmail =
                new UrgentNotification(new EmailTransport());
        Notification basicSms =
                new BasicNotification(new SmsTransport());

        // Client chỉ gọi API của Abstraction.
        urgentEmail.send("ops@example.com", "Máy chủ cần được kiểm tra");
        basicSms.send("0900000000", "Mã xác nhận của bạn là 4821");
    }
}
```

Kết quả minh họa:

```text
Gửi email đến ops@example.com: [KHẨN] Máy chủ cần được kiểm tra
Gửi SMS đến 0900000000: Mã xác nhận của bạn là 4821
```

Ở đây, `Notification.send` giữ trình tự chung: kiểm tra dữ liệu, định dạng thông điệp, rồi gọi transport. `UrgentNotification` chỉ quyết định cách định dạng nội dung. `EmailTransport` và `SmsTransport` chỉ quyết định cách gửi. Nếu thêm `ScheduledNotification`, phía abstraction có thể bổ sung biến thể thời điểm gửi; nếu thêm `PushTransport`, phía implementation có thể bổ sung kênh gửi mới. Không cần tạo `UrgentNotificationForPush` hay `BasicNotificationForEmail` chỉ để ghép hai chiều.

## Điều gì xảy ra khi đổi một phía?

Giả sử client đang dùng:

```java
Notification notification =
        new UrgentNotification(new EmailTransport());
notification.send("ops@example.com", "Dịch vụ bị gián đoạn");
```

Nếu muốn gửi cùng loại thông báo qua SMS, điểm lắp ghép thay implementation:

```java
Notification notification =
        new UrgentNotification(new SmsTransport());
```

`UrgentNotification` vẫn định dạng thông điệp theo quy tắc khẩn cấp. Phần thay đổi nằm ở đối tượng được truyền vào constructor. Ngược lại, nếu muốn đổi loại thông báo nhưng vẫn gửi qua email, chỉ cần tạo `BasicNotification(new EmailTransport())`. API mà client gọi vẫn là `Notification.send`.

Bridge không yêu cầu phải thay implementation sau khi đối tượng được tạo. Trong ví dụ, trường `transport` là `final`, nghĩa là mỗi notification giữ kênh đã chọn trong suốt vòng đời. Đây thường là lựa chọn dễ hiểu và an toàn. Nếu nghiệp vụ thật sự cần đổi kênh lúc chạy, có thể cung cấp phương thức thay thế tham chiếu, nhưng phải xác định rõ thời điểm đổi và ảnh hưởng đến các lời gọi đang diễn ra.

## Ranh giới trách nhiệm khi có lỗi

Luồng cộng tác cũng xác định nơi xử lý lỗi. `Notification` có thể kiểm tra dữ liệu đầu vào và áp dụng quy tắc nghiệp vụ chung. `EmailTransport` chịu trách nhiệm với lỗi đặc thù của nhà cung cấp email; `SmsTransport` chịu trách nhiệm với lỗi của cổng SMS. Concrete Implementor không nên tự quyết định thay đổi nội dung nghiệp vụ hoặc loại thông báo.

Một số nguyên tắc hữu ích:

- **Không nuốt lỗi gửi.** Nếu kênh gửi thất bại, hãy truyền lỗi có ý nghĩa về client hoặc chuyển nó thành kết quả lỗi theo hợp đồng đã định.
- **Chỉ chuyển đổi lỗi ở ranh giới phù hợp.** Có thể chuyển exception riêng của nhà cung cấp thành `TransportException` để abstraction hoặc lớp ứng dụng không phụ thuộc SDK bên ngoài.
- **Đặt retry và timeout đúng nơi.** Timeout kết nối hoặc retry do lỗi mạng thường gắn với transport. Chính sách gửi lại thông báo theo nghiệp vụ có thể thuộc application service. Cần tránh retry ở nhiều tầng khiến một yêu cầu bị gửi trùng.
- **Giữ dữ liệu cần thiết trong hợp đồng.** Nếu mọi kênh cần mã tương quan hoặc mức ưu tiên, hãy biểu diễn nó trong tham số hoặc đối tượng request chung. Đừng để abstraction ép concrete implementor phải truy cập ngược vào trạng thái nội bộ của nó.

Abstraction có thể quyết định bước tiếp theo sau khi implementor trả kết quả, nhưng không cần biết chi tiết SDK, socket hoặc API của nhà cung cấp. Concrete Implementor có thể biết cách gửi, nhưng không cần biết vì sao nghiệp vụ quyết định gửi thông báo khẩn.

## Kiểm thử theo từng ranh giới cộng tác

Vì hai phía giao tiếp qua interface, ta có thể kiểm thử riêng trách nhiệm của mỗi phía.

**Kiểm thử Abstraction bằng implementor giả.** Tạo một `FakeMessageTransport` ghi lại người nhận và nội dung nhận được. Truyền fake vào `UrgentNotification`, gọi `send`, rồi xác nhận nội dung đã có tiền tố `[KHẨN]` và transport nhận đúng người nhận. Kiểm thử này xác minh điều phối và biến thể abstraction mà không cần gửi email hoặc SMS thật.

**Kiểm thử Concrete Implementor theo hợp đồng.** Với `EmailTransport`, dùng một mail gateway giả để xác nhận địa chỉ và nội dung được chuyển đúng. Với `SmsTransport`, dùng một SMS client giả để xác nhận dữ liệu được ánh xạ đúng sang API SMS. Những kiểm thử này tập trung vào cách lớp cụ thể thực hiện hợp đồng `MessageTransport`.

**Kiểm thử tích hợp ở điểm lắp ghép.** Xác minh cấu hình chọn đúng cặp, thông tin xác thực và endpoint phù hợp. Chỉ cần kiểm tra các cặp được hỗ trợ theo ma trận tương thích của ứng dụng; không cần tạo mọi tổ hợp nếu có cặp không hợp lệ.

Không nên viết một bài kiểm thử duy nhất vừa xác minh định dạng thông điệp, vừa gọi dịch vụ bên ngoài, vừa kiểm tra logic cấu hình. Khi một kiểm thử thất bại, ranh giới cộng tác rõ ràng giúp xác định phần chịu trách nhiệm.

## Các lỗi thường gặp khi tổ chức luồng cộng tác

- **Client gọi thẳng concrete implementor.** Khi phần nghiệp vụ gọi `new EmailTransport().send(...)`, abstraction không còn là cổng vào ổn định và client phải biết chi tiết kênh.
- **Abstraction tự tạo implementation.** Nếu constructor của `Notification` tự chọn `new EmailTransport()`, việc đổi kênh có thể buộc sửa abstraction. Hãy truyền dependency từ điểm lắp ghép.
- **Concrete Implementor điều phối nghiệp vụ.** `EmailTransport` không nên quyết định thông báo nào là khẩn hoặc tự chọn `UrgentNotification`. Nó chỉ thực hiện hợp đồng gửi.
- **Implementor phụ thuộc ngược vào abstraction.** Nếu `MessageTransport` cần nhận cả đối tượng `Notification` rồi gọi ngược các phương thức nội bộ, hai chiều đã bị ghép chặt và luồng khó theo dõi.
- **Nhân bản orchestration ở từng lớp con.** Nếu mọi refined abstraction đều tự kiểm tra đầu vào, ghi log, gửi và xử lý lỗi theo cách riêng, phần quy trình chung nên được đưa về abstraction hoặc application service thích hợp.
- **Đưa toàn bộ nghiệp vụ vào Concrete Implementor.** Concrete class có thể cần chuyển đổi dữ liệu cho nền tảng, nhưng không nên sở hữu quy tắc như mức ưu tiên, điều kiện gửi hoặc nội dung nghiệp vụ.

## Phân biệt luồng Bridge với Adapter và Strategy

Adapter cũng chuyển tiếp lời gọi, nhưng mục tiêu chính là chuyển một interface sẵn có thành interface client mong đợi. Trong luồng Bridge, `MessageTransport` là hợp đồng được thiết kế có chủ đích cho abstraction; nếu một SDK email cũ có API không phù hợp, ta có thể dùng Adapter để bọc SDK đó thành `MessageTransport`.

Strategy cũng có thể được gọi qua interface mà context giữ bằng composition. Tuy nhiên, Strategy tập trung vào việc thay thế một thuật toán hoặc chính sách cho cùng một hành vi. Bridge tổ chức hai chiều biến thể độc lập: loại abstraction điều phối ca sử dụng và loại implementation thực hiện thao tác nền tảng. Một ứng dụng có thể dùng Strategy bên trong `Notification` để chọn chính sách định dạng, đồng thời dùng Bridge để tách kênh gửi.

Khi lần theo một yêu cầu Bridge, hãy hỏi: client gọi API nào, abstraction thực hiện những bước chung nào, điểm nào được ủy quyền qua implementor, lớp concrete nào thực thi lời gọi và kết quả hoặc lỗi quay về theo đường nào? Nếu mỗi câu trả lời chỉ ra được một trách nhiệm rõ ràng, luồng cộng tác dễ mở rộng, kiểm thử và bảo trì.
