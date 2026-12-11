# Chi phí về số thành phần, mức gián tiếp và độ phức tạp thiết kế

Bridge là mẫu thiết kế cấu trúc tách **abstraction** khỏi **implementation** để hai phía có thể thay đổi độc lập. Abstraction giữ phần giao diện và hành vi ở mức khái niệm mà client sử dụng; implementation cung cấp các thao tác nền tảng để thực hiện hành vi đó. Hai phía kết nối bằng composition: abstraction giữ một tham chiếu đến implementation và ủy quyền công việc phù hợp.

Bridge hữu ích khi một khái niệm có nhiều chiều biến thể. Tuy nhiên, việc tách này có chi phí: số interface và class tăng lên, luồng gọi có thêm một tầng gián tiếp, và người đọc phải hiểu hai hệ phân cấp cùng cách chúng được lắp ghép. Bài học này phân tích các chi phí đó, minh họa bằng Java và đưa ra tiêu chí để quyết định khi nào Bridge đáng dùng.

## 1. Vì sao số class có thể tăng nhanh?

Giả sử một hệ thống gửi thông báo có hai chiều thay đổi:

- **Loại thông báo:** nhắc lịch, cảnh báo khẩn, thông báo xác nhận.
- **Kênh gửi:** email, SMS, thông báo đẩy trên ứng dụng, hoặc một dịch vụ mới trong tương lai.

Nếu dùng kế thừa để biểu diễn từng cặp kết hợp, ta có thể tạo các class như `EmailReminder`, `SmsReminder`, `EmailUrgentAlert`, `SmsUrgentAlert`, `PushUrgentAlert`... Mỗi khi thêm một loại thông báo hoặc một kênh gửi, ta phải xem xét các tổ hợp liên quan. Khi mọi loại thông báo đều có thể dùng mọi kênh, số tổ hợp tiềm năng là tích của số biến thể ở hai chiều.

Với `N` loại thông báo và `M` kênh gửi, cách tạo một class cho từng cặp có thể cần đến `N × M` class cụ thể. Đây là hiện tượng bùng nổ tổ hợp. Nó còn làm hành vi bị lặp: các class email có thể lặp cách gửi email, trong khi các class cảnh báo lại lặp cách định dạng nội dung cảnh báo.

Bridge tách hai chiều thành hai nhóm:

- Nhóm abstraction mô tả các loại thông báo và hành vi mà client cần.
- Nhóm implementation mô tả cách gửi qua từng kênh.

Khi đó, mỗi biến thể chỉ cần được mô tả một lần ở phía phù hợp. Số class biến thể thường tăng gần `N + M` thay vì `N × M`, cộng thêm các kiểu nền tảng cố định như abstraction và interface implementation. Đây là cách ước lượng để nhìn ra xu hướng, không phải cam kết rằng Bridge luôn tạo ra ít class hơn. Nếu hệ thống chỉ có một hoặc hai tổ hợp ổn định, chi phí cấu trúc bổ sung có thể lớn hơn lợi ích.

## 2. Bridge phải trả những chi phí nào?

### 2.1. Số thành phần và mã cấu hình

Một thiết kế Bridge thường có ít nhất một abstraction, một interface implementor và một hoặc nhiều concrete implementor. Khi cần nhiều biến thể ở phía abstraction, ta còn có các refined abstraction. Vì vậy, số file, kiểu dữ liệu, constructor và điểm cấu hình sẽ tăng.

Sự tăng thêm này có ích khi các biến thể thật sự độc lập. Chẳng hạn, thêm `PushSender` có thể không yêu cầu sửa `UrgentNotification` hay `ReminderNotification`; thêm `DigestNotification` có thể dùng lại các sender hiện có. Ngược lại, nếu mọi loại thông báo chỉ có một cách gửi duy nhất và không có khả năng thay đổi, việc tạo hai hệ phân cấp có thể chỉ làm codebase dài hơn.

Bridge cũng yêu cầu nơi khởi tạo đối tượng chọn cặp abstraction–implementation. Lựa chọn này có thể nằm trong composition root, factory hoặc dependency injection container. Đó là một phần chi phí thiết kế: hệ thống phải có quy tắc rõ ràng để biết đối tượng nào được ghép với implementation nào.

### 2.2. Một tầng gián tiếp trong luồng gọi

Khi client gọi abstraction, abstraction thường chuyển tiếp thao tác sang implementor. Luồng gọi vì thế có thêm một bước:

```text
Client
  -> Abstraction
       -> Implementor interface
            -> Concrete Implementor
```

Ví dụ, `UrgentNotification.sendTo()` định dạng nội dung rồi gọi `MessageSender.send()`. Sau đó `EmailSender` hoặc `SmsSender` thực hiện thao tác gửi tương ứng. Khi debug, người đọc cần theo dõi qua các tầng này để tìm nơi tạo ra kết quả cuối cùng.

Trong Java, lời gọi qua interface sử dụng cơ chế dispatch đa hình. Chi phí dispatch thường nhỏ so với công việc I/O như gọi mạng hoặc gửi email, nhưng vẫn có chi phí về cấu trúc và khả năng truy vết. Với đường chạy cực kỳ nhạy hiệu năng, hãy đo bằng profiler trong bối cảnh thật thay vì mặc định rằng thêm một interface sẽ gây chậm đáng kể.

### 2.3. Độ phức tạp nhận thức và bảo trì

Người bảo trì cần trả lời được các câu hỏi: hành vi nào thuộc abstraction, thao tác nào thuộc implementation, implementation được chọn ở đâu, và hợp đồng interface có đủ ổn định cho cả hai phía hay không. Nếu ranh giới không rõ, logic có thể bị chia đôi tùy tiện hoặc abstraction bắt đầu phụ thuộc vào chi tiết riêng của một backend.

Một interface implementor quá rộng khiến mỗi concrete implementor phải cung cấp nhiều thao tác không cần thiết. Một interface quá hẹp hoặc quá chuyên biệt lại làm abstraction phải biết quá nhiều chi tiết. Bridge tốt cần một hợp đồng vừa đủ: biểu diễn các thao tác nền tảng mà abstraction thực sự cần, không phơi bày toàn bộ API của thư viện hay nền tảng bên dưới.

### 2.4. Chi phí kiểm thử các tổ hợp

Hai hệ phân cấp độc lập làm tăng khả năng kết hợp. Điều đó tốt cho mở rộng, nhưng cũng tạo thêm câu hỏi kiểm thử: mỗi implementor có tuân thủ hợp đồng không, mỗi refined abstraction có hoạt động với implementor phù hợp không, và cấu hình có chọn đúng cặp không?

Có thể kiểm thử theo hai lớp. Trước hết, chạy contract test cho từng concrete implementor để xác nhận chúng cùng đáp ứng interface. Sau đó, kiểm thử tích hợp các cặp quan trọng ở cấp abstraction–implementation. Không nhất thiết phải kiểm thử mọi tổ hợp toán học nếu một số cặp không được hỗ trợ hoặc không có ý nghĩa nghiệp vụ; hãy ghi rõ các tổ hợp hợp lệ.

## 3. Minh họa Bridge bằng Java

Ví dụ dưới đây tách loại thông báo khỏi kênh gửi. `Notification` là abstraction, `UrgentNotification` và `ReminderNotification` là refined abstraction. `MessageSender` là implementor; `EmailSender` và `SmsSender` là concrete implementor.

```java
import java.util.Objects;

interface MessageSender {
    void send(String recipient, String content);
}

final class EmailSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        System.out.printf("EMAIL -> %s: %s%n", recipient, content);
    }
}

final class SmsSender implements MessageSender {
    @Override
    public void send(String recipient, String content) {
        System.out.printf("SMS -> %s: %s%n", recipient, content);
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender, "sender");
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
        return "[KHẨN] " + message;
    }
}

final class ReminderNotification extends Notification {
    ReminderNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[NHẮC LỊCH] " + message;
    }
}

public class BridgeDemo {
    public static void main(String[] args) {
        Notification emailAlert =
                new UrgentNotification(new EmailSender());
        Notification smsAlert =
                new UrgentNotification(new SmsSender());
        Notification smsReminder =
                new ReminderNotification(new SmsSender());

        emailAlert.sendTo("team@example.com", "Máy chủ cần được kiểm tra");
        smsAlert.sendTo("0900000000", "Máy chủ cần được kiểm tra");
        smsReminder.sendTo("0900000000", "Cuộc họp bắt đầu lúc 14:00");
    }
}
```

Điểm quan trọng nằm ở constructor của `Notification`: nó nhận `MessageSender` qua interface. `UrgentNotification` không cần biết nội dung được gửi bằng email hay SMS. Tương tự, `SmsSender` không cần biết nội dung đó là cảnh báo hay lời nhắc; nó chỉ chịu trách nhiệm gửi nội dung đã được abstraction chuẩn bị.

Sơ đồ quan hệ:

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
    Notification --> MessageSender : ủy quyền
```

### Thay thế implementation

Hai đối tượng `emailAlert` và `smsAlert` dùng cùng `UrgentNotification` nhưng được ghép với hai sender khác nhau. Có thể chọn sender ở nơi cấu hình ứng dụng:

```java
MessageSender sender = useSms
        ? new SmsSender()
        : new EmailSender();

Notification alert = new UrgentNotification(sender);
alert.sendTo(recipient, message);
```

Khi đổi cấu hình và tạo đối tượng với sender khác, abstraction vẫn giữ nguyên. Ví dụ trên dùng constructor injection và đối tượng giữ sender cố định trong suốt vòng đời. Nếu yêu cầu nghiệp vụ cần thay sender trên chính một đối tượng đang chạy, hãy thiết kế thao tác thay thế tường minh, xác định quy tắc đồng bộ và thời điểm thay đổi; Bridge tự nó không bắt buộc implementor phải có setter hay hỗ trợ hot-swap.

## 4. Đọc đúng phần chi phí và lợi ích

| Khía cạnh | Chi phí Bridge tạo ra | Lợi ích có thể nhận được |
|---|---|---|
| Số thành phần | Thêm interface, abstraction, concrete implementor và mã cấu hình | Tránh class riêng cho từng cặp biến thể khi hai chiều tăng độc lập |
| Luồng gọi | Thêm một bước ủy quyền qua implementor | Abstraction không cần chứa chi tiết của từng nền tảng |
| Thiết kế | Cần xác định ranh giới và hợp đồng giữa hai phía | Hai hệ phân cấp có thể phát triển và kiểm thử riêng |
| Khởi tạo | Cần chọn implementation khi lắp ghép đối tượng | Có thể chọn backend theo môi trường, cấu hình hoặc nhu cầu |
| Kiểm thử | Cần kiểm tra implementor và các tổ hợp quan trọng | Dễ thay implementor giả để kiểm thử abstraction |

Bridge không xóa độ phức tạp của miền nghiệp vụ. Nó chuyển độ phức tạp từ các class kết hợp sang hai hệ phân cấp và quy tắc ghép nối. Sự chuyển đổi này có lợi khi các chiều biến thể độc lập và có khả năng tiếp tục tăng. Nếu các chiều luôn thay đổi cùng nhau, hoặc chỉ có một vài tổ hợp cố định, phần cấu trúc mới có thể trở thành gánh nặng.

## 5. Phân biệt Bridge với Adapter và Strategy

Ba mẫu này có thể cùng dùng composition và interface, nhưng giải quyết những vấn đề khác nhau.

| Mẫu | Vấn đề chính | Ý định thiết kế |
|---|---|---|
| Bridge | Abstraction và implementation có các chiều biến thể cần phát triển độc lập | Tạo hai hệ phân cấp và nối chúng bằng composition |
| Adapter | Client cần dùng một thành phần có interface không tương thích | Chuyển đổi interface hiện có sang interface mà client mong đợi |
| Strategy | Một ngữ cảnh cần thay thế giữa các thuật toán hoặc cách xử lý | Đóng gói từng thuật toán sau một interface chung để context lựa chọn |

Ví dụ, `SmsSender` trong bài là một implementation được thiết kế để abstraction sử dụng như một chiều biến thể của Bridge. Nếu hệ thống đã có thư viện gửi tin nhắn với API khác `MessageSender`, một `SmsSenderAdapter` có thể chuyển đổi API của thư viện đó sang interface implementor. Adapter xử lý sự không tương thích; Bridge tổ chức hai chiều biến thể.

Một `RetryStrategy` có thể cho phép client thay đổi thuật toán thử lại. Đó là ý định điển hình của Strategy. Trong khi đó, Bridge tập trung vào việc giữ abstraction của thông báo độc lập với cách thực thi gửi. Một concrete implementor trong Bridge có thể trông giống một strategy, nhưng cần xét cấu trúc và mục tiêu tổng thể để gọi đúng mẫu.

## 6. Khi nào chi phí Bridge đáng chấp nhận?

Bridge thường phù hợp khi có đủ các dấu hiệu sau:

1. Có ít nhất hai chiều biến thể có lý do thay đổi độc lập, chẳng hạn loại nghiệp vụ và nền tảng thực thi.
2. Thêm một biến thể ở chiều này không nên buộc phải sửa hoặc nhân bản mọi biến thể ở chiều kia.
3. Các cặp kết hợp được chọn khi chạy hoặc khi cấu hình, thay vì được cố định thành một danh sách class riêng.
4. Hợp đồng giữa abstraction và implementation có thể mô tả ổn định bằng một interface nhỏ, có ý nghĩa.

Nên cân nhắc thiết kế đơn giản hơn nếu chỉ có một chiều thay đổi, số tổ hợp ít và ổn định, hoặc hai phía phụ thuộc chặt đến mức không thể phát triển độc lập. Cũng không nên tạo một implementor tổng quát chỉ để có thêm interface; interface phải đại diện cho một ranh giới có ý nghĩa trong miền thiết kế.

Một cách đánh giá thực tế là thử trả lời hai câu hỏi thay đổi:

- Nếu thêm một loại abstraction mới, có thể tái sử dụng các implementation hiện có mà không sửa chúng không?
- Nếu thêm một implementation mới, có thể dùng nó với các abstraction hiện có mà không tạo một loạt class kết hợp không?

Nếu cả hai câu trả lời đều là có, Bridge có thể giảm chi phí thay đổi về lâu dài. Nếu mỗi thay đổi vẫn buộc phải sửa cả hai phía, cần xem lại ranh giới hoặc xác nhận rằng hai chiều thực sự không độc lập.

## 7. Refactor từng bước từ kế thừa sang Bridge

Khi mã hiện tại có nhiều class kết hợp, có thể refactor theo trình tự sau:

1. **Liệt kê các chiều biến thể.** Nhóm những khác biệt thuộc abstraction, chẳng hạn loại thông báo; nhóm những khác biệt thuộc implementation, chẳng hạn kênh hoặc nền tảng gửi.
2. **Tìm thao tác nền tảng chung.** Xác định abstraction cần gọi thao tác nào từ phía implementation. Đặt các thao tác đó trong một interface implementor vừa đủ.
3. **Tách concrete implementation.** Di chuyển mã phụ thuộc email, SMS hoặc thư viện cụ thể vào các class triển khai interface. Tránh để chi tiết nền tảng rò rỉ ngược vào abstraction.
4. **Đưa implementor vào abstraction bằng composition.** Abstraction nhận interface qua constructor hoặc cơ chế tiêm phụ thuộc tương đương, rồi ủy quyền thao tác cần thiết.
5. **Giữ biến thể nghiệp vụ ở phía abstraction.** Chuyển các khác biệt như định dạng cảnh báo và lời nhắc vào refined abstraction. Xóa phần mã gửi bị lặp khỏi các class này.
6. **Lắp ghép ở một điểm có thể kiểm soát.** Dùng cấu hình, factory hoặc composition root để chọn implementation. Không rải điều kiện chọn backend khắp các class nghiệp vụ.
7. **Kiểm thử hợp đồng và tổ hợp hợp lệ.** Kiểm tra từng implementor, từng abstraction quan trọng và các cấu hình được hỗ trợ. Sau đó loại bỏ class kết hợp cũ khi không còn caller sử dụng.

Trong quá trình refactor, nên giữ hành vi quan sát được của hệ thống ổn định ở từng bước. Có thể bắt đầu bằng cách đưa một interface vào trước, chuyển một implementation, rồi chuyển từng nhóm abstraction. Cách làm này giúp phát hiện sớm khác biệt về định dạng, lỗi gửi hoặc cấu hình.

## 8. Checklist đánh giá thiết kế

Trước khi giữ Bridge trong codebase, hãy kiểm tra:

- [ ] Hai chiều biến thể được mô tả rõ và có lý do để thay đổi độc lập.
- [ ] Interface implementor chỉ chứa thao tác abstraction thực sự cần.
- [ ] Abstraction không kiểm tra kiểu concrete hoặc chứa điều kiện riêng cho từng implementation.
- [ ] Việc chọn implementation tập trung ở nơi khởi tạo hoặc cấu hình.
- [ ] Có thể thêm một implementation mà không tạo class kết hợp mới cho từng abstraction.
- [ ] Các implementor tuân thủ cùng một hợp đồng và có kiểm thử phù hợp.
- [ ] Lợi ích giảm phụ thuộc và giảm tổ hợp lớn hơn chi phí thêm kiểu dữ liệu, ủy quyền và cấu hình.

Khi đánh giá Bridge, đừng chỉ đếm số class sau refactor. Hãy xem một thay đổi mới cần sửa bao nhiêu thành phần, có phải nhân bản logic không, và người bảo trì có thể xác định rõ trách nhiệm của từng phía không. Một thiết kế tốt làm cho các thay đổi độc lập thật sự độc lập, đồng thời giữ cho chi phí gián tiếp và cấu hình ở mức dễ hiểu.
