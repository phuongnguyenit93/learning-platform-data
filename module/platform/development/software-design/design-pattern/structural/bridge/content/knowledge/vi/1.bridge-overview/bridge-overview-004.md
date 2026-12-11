# Composition làm cầu nối giữa hành vi cấp cao và cách triển khai

Bridge là mẫu thiết kế cấu trúc dùng **composition** để tách phần trừu tượng (abstraction) khỏi phần triển khai (implementation). Hai phần được nối với nhau qua một tham chiếu đến interface, nhờ đó mỗi bên có thể phát triển thêm các biến thể mà không buộc bên kia phải tạo thêm lớp tương ứng.

Trong bài này, ta dùng ví dụ hệ thống thông báo. Nghiệp vụ có nhiều loại thông báo như thông báo thường và thông báo khẩn; hệ thống cũng có nhiều kênh gửi như email và SMS. Bridge giúp kết hợp hai chiều biến thể này mà không phải tạo một lớp riêng cho từng cặp loại thông báo và kênh gửi.

## 1. Vấn đề khi dùng kế thừa cho hai chiều biến thể

Giả sử ứng dụng cần hỗ trợ:

- Hai loại thông báo: thông báo thường và thông báo khẩn.
- Hai cách gửi: email và SMS.

Nếu gộp cả hai đặc điểm vào tên và trách nhiệm của lớp, ta dễ tạo ra `BasicEmailNotification`, `BasicSmsNotification`, `UrgentEmailNotification` và `UrgentSmsNotification`. Khi bổ sung thông báo theo lịch, thông báo bảo mật, push notification hoặc một kênh gửi mới, số lớp kết hợp tiếp tục tăng.

Với `m` loại hành vi cấp cao và `n` cách triển khai, cách thiết kế ghép cặp có thể dẫn đến khoảng `m × n` lớp. Các lớp này thường lặp lại cùng một logic nghiệp vụ hoặc cùng một logic gửi. Một thay đổi ở kênh gửi cũng có thể buộc ta sửa nhiều lớp thông báo.

Vấn đề cốt lõi là hai chiều thay đổi độc lập đang bị khóa vào cùng một hệ thống kế thừa. Ta cần tách chúng ra và kết hợp chúng bằng một quan hệ có thể thay thế.

## 2. Composition tạo cầu nối như thế nào?

Bridge chia thiết kế thành hai hệ phân cấp:

1. **Abstraction** định nghĩa hành vi cấp cao mà client sử dụng. Abstraction giữ một tham chiếu đến implementor và ủy quyền phần công việc tương ứng cho nó.
2. **Implementor** định nghĩa interface cho các thao tác triển khai. Các concrete implementor cung cấp cách thực hiện cụ thể, chẳng hạn gửi qua email hoặc SMS.

Abstraction có thể có các lớp mở rộng để bổ sung hoặc thay đổi hành vi nghiệp vụ. Implementor cũng có thể có nhiều lớp triển khai cho các nền tảng hoặc cơ chế khác nhau. Hai hệ phân cấp kết nối qua composition: abstraction **có một** implementor và gọi nó khi cần.

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -MessageSender sender
        +send(recipient, message)
    }
    class BasicNotification {
        <<Refined Abstraction>>
    }
    class UrgentNotification {
        <<Refined Abstraction>>
    }
    class MessageSender {
        <<Implementor>>
        +send(recipient, subject, body)
    }
    class EmailSender {
        <<Concrete Implementor>>
    }
    class SmsSender {
        <<Concrete Implementor>>
    }
    Notification <|-- BasicNotification
    Notification <|-- UrgentNotification
    MessageSender <|.. EmailSender
    MessageSender <|.. SmsSender
    Notification *--> MessageSender : composition / ủy quyền
```

Trong sơ đồ, `Notification` không biết chi tiết kết nối SMTP hay nhà cung cấp SMS. Nó chỉ biết hợp đồng `MessageSender`. Ngược lại, `EmailSender` và `SmsSender` không cần biết thông báo là thường hay khẩn; chúng chỉ nhận dữ liệu cần gửi và thực hiện việc chuyển phát.

## 3. Ví dụ Bridge bằng Java

Ta định nghĩa interface cho chiều triển khai trước:

```java
interface MessageSender {
    void send(String recipient, String subject, String body);
}
```

Hai concrete implementor hiện thực hợp đồng theo hai cách khác nhau:

```java
import java.util.Objects;

public class BridgeDemo {
    interface MessageSender {
        void send(String recipient, String subject, String body);
    }

    static final class EmailSender implements MessageSender {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.printf(
                "[EMAIL] To: %s%nSubject: %s%n%s%n%n",
                recipient, subject, body
            );
        }
    }

    static final class SmsSender implements MessageSender {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.printf(
                "[SMS] To: %s%n%s: %s%n%n",
                recipient, subject, body
            );
        }
    }

    abstract static class Notification {
        private MessageSender sender;

        protected Notification(MessageSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        public final void send(String recipient, String message) {
            sender.send(recipient, subject(), format(message));
        }

        // Cho phép thay implementor khi ứng dụng cần đổi kênh lúc chạy.
        public final void changeSender(MessageSender sender) {
            this.sender = Objects.requireNonNull(sender, "sender");
        }

        protected abstract String subject();

        protected String format(String message) {
            return message;
        }
    }

    static final class BasicNotification extends Notification {
        BasicNotification(MessageSender sender) {
            super(sender);
        }

        @Override
        protected String subject() {
            return "Thông báo";
        }
    }

    static final class UrgentNotification extends Notification {
        UrgentNotification(MessageSender sender) {
            super(sender);
        }

        @Override
        protected String subject() {
            return "Thông báo khẩn";
        }

        @Override
        protected String format(String message) {
            return "[ƯU TIÊN CAO] " + message;
        }
    }

    public static void main(String[] args) {
        Notification basic = new BasicNotification(new EmailSender());
        basic.send("team@example.com", "Bản phát hành đã hoàn tất.");

        UrgentNotification urgent =
            new UrgentNotification(new EmailSender());
        urgent.send("ops@example.com", "CPU của máy chủ vượt ngưỡng.");

        // Giữ nguyên loại thông báo, thay cách triển khai việc gửi.
        urgent.changeSender(new SmsSender());
        urgent.send("+84901234567", "CPU vẫn đang vượt ngưỡng.");
    }
}
```

Để chạy ví dụ, lưu mã vào `BridgeDemo.java`, sau đó biên dịch và chạy bằng JDK:

```bash
javac BridgeDemo.java
java BridgeDemo
```

Kết quả minh họa gồm một thông báo thường gửi qua email, một thông báo khẩn gửi qua email, rồi chính đối tượng thông báo khẩn đó gửi qua SMS sau khi implementor được thay thế.

### Nhận diện các vai trò trong ví dụ

| Vai trò Bridge | Thành phần | Trách nhiệm |
|---|---|---|
| Abstraction | `Notification` | Giữ tham chiếu `MessageSender`, cung cấp luồng gửi thông báo cấp cao. |
| Refined Abstraction | `BasicNotification`, `UrgentNotification` | Quy định tiêu đề và cách định dạng nội dung theo nghiệp vụ. |
| Implementor | `MessageSender` | Định nghĩa hợp đồng gửi thông điệp. |
| Concrete Implementor | `EmailSender`, `SmsSender` | Thực hiện việc gửi theo từng kênh. |

Điểm quyết định nằm ở trường `sender` trong `Notification`. Đây là composition tạo nên cầu nối. Phương thức `send` không tự xử lý giao thức email hay SMS; nó chuẩn bị thông tin nghiệp vụ rồi ủy quyền cho implementor. `BasicNotification` và `UrgentNotification` chỉ tập trung vào cách biểu đạt thông báo.

## 4. Mở rộng và thay thế hai chiều độc lập

Với thiết kế trên, ta có thể thêm `PushSender` bằng cách hiện thực `MessageSender`. Các lớp thông báo hiện có không cần biết lớp mới hoạt động ra sao. Tương tự, ta có thể thêm `SecurityNotification` hoặc `ScheduledNotification` bằng cách mở rộng `Notification`; những lớp này có thể dùng lại `EmailSender`, `SmsSender` hoặc `PushSender`.

| Loại thông báo | Email | SMS | Push |
|---|---|---|---|
| Thường | `BasicNotification` + `EmailSender` | `BasicNotification` + `SmsSender` | `BasicNotification` + `PushSender` |
| Khẩn | `UrgentNotification` + `EmailSender` | `UrgentNotification` + `SmsSender` | `UrgentNotification` + `PushSender` |
| Bảo mật | `SecurityNotification` + `EmailSender` | `SecurityNotification` + `SmsSender` | `SecurityNotification` + `PushSender` |

Ta kết hợp các đối tượng theo nhu cầu thay vì viết một lớp cho từng ô trong bảng. Khi thêm một loại thông báo, ta chỉ mở rộng chiều abstraction. Khi thêm một kênh gửi, ta chỉ mở rộng chiều implementor. Đây là ý nghĩa của việc hai chiều biến thể phát triển độc lập.

Trong ví dụ, `changeSender` cho thấy có thể thay implementor khi chương trình đang chạy. Cách thay đổi này phù hợp với tình huống đơn giản, có kiểm soát. Nếu một đối tượng thông báo được nhiều luồng dùng đồng thời, việc đổi `sender` trong lúc gửi có thể khiến các lần gửi sử dụng những kênh khác nhau ngoài dự kiến. Khi đó, nên giữ cấu hình bất biến sau khi khởi tạo và tạo đối tượng thông báo mới với implementor mong muốn, hoặc quản lý việc thay đổi bằng cơ chế đồng bộ phù hợp.

## 5. Refactor từ kế thừa sang Bridge

Khi gặp nhiều lớp có tên ghép từ hai chiều biến thể, có thể refactor theo các bước sau:

1. **Tìm hai trục thay đổi độc lập.** Ví dụ: loại nghiệp vụ thông báo và kênh chuyển phát. Xác định trách nhiệm nào thuộc về từng trục.
2. **Tách hợp đồng triển khai.** Tạo interface như `MessageSender` mô tả thao tác mà abstraction cần gọi. Interface nên diễn đạt nhu cầu của abstraction, không để lộ chi tiết riêng của một nhà cung cấp.
3. **Di chuyển phần triển khai cụ thể.** Đưa mã gửi email, SMS hoặc push vào các concrete implementor riêng. Mỗi lớp chỉ chịu trách nhiệm cho cơ chế tương ứng.
4. **Đưa tham chiếu implementor vào abstraction.** Truyền đối tượng triển khai qua constructor hoặc một điểm cấu hình có kiểm soát. Abstraction gọi interface thay vì tự tạo concrete class.
5. **Giữ hành vi cấp cao ở abstraction.** Các biến thể nghiệp vụ mở rộng abstraction và dùng lại implementor qua composition.
6. **Kiểm tra các tổ hợp cần hỗ trợ.** Thử nhiều abstraction với nhiều implementor để bảo đảm hai bên thực sự độc lập và không còn phụ thuộc vào một cặp lớp cụ thể.

Khi thiết kế mới, constructor injection thường giúp quan hệ phụ thuộc rõ ràng và dễ kiểm thử. Nếu cần thay implementation trong vòng đời đối tượng, hãy xác định rõ thời điểm, quyền thay đổi và cách xử lý khi nhiều luồng cùng sử dụng.

## 6. Phân biệt Bridge với Adapter và Strategy

Ba mẫu này đều có thể dùng composition và interface, nhưng giải quyết những vấn đề khác nhau.

| Mẫu | Mục tiêu chính | Khi nào chọn |
|---|---|---|
| **Bridge** | Tách abstraction và implementation để hai chiều có thể mở rộng độc lập. | Thiết kế có từ hai trục biến thể ổn định, chẳng hạn loại thông báo và kênh gửi. |
| **Adapter** | Chuyển đổi một interface hiện có sang interface mà client đang cần. | Cần tích hợp thư viện hoặc hệ thống có API không tương thích với mã hiện tại. |
| **Strategy** | Đóng gói một họ thuật toán có thể thay thế cho cùng một nhiệm vụ. | Một context cần chọn hoặc thay thuật toán, chẳng hạn cách tính phí hoặc cách sắp xếp. |

Ví dụ, nếu ứng dụng đã có một thư viện gửi SMS với phương thức `submitText(...)`, nhưng `MessageSender` yêu cầu `send(...)`, ta có thể viết **Adapter** để chuyển lời gọi giữa hai interface. Adapter xử lý sự không tương thích của API.

Nếu ứng dụng có nhiều chính sách tính phí và muốn chọn một chính sách tại thời điểm chạy, **Strategy** là lựa chọn tự nhiên: context giữ một strategy và ủy quyền phép tính cho nó. Strategy tập trung vào việc thay thế thuật toán của một nhiệm vụ.

Bridge tổ chức hai hệ phân cấp có chủ đích để mỗi bên có thể phát triển riêng. Trong ví dụ thông báo, abstraction mô tả ý nghĩa và hành vi nghiệp vụ của thông báo, còn implementor mô tả cách chuyển phát. Một hệ thống thực tế vẫn có thể dùng Adapter bên trong concrete implementor, hoặc dùng Strategy trong một abstraction; các mẫu không loại trừ lẫn nhau.

## 7. Khi nào nên dùng Bridge?

Bridge phù hợp khi:

- Một lớp đang có nhiều lý do thay đổi độc lập và các biến thể bắt đầu nhân lên theo tổ hợp.
- Cần hỗ trợ nhiều nền tảng, nhà cung cấp hoặc cơ chế triển khai cho cùng một abstraction.
- Muốn cho phép thay implementor mà không sửa mã nghiệp vụ cấp cao.
- Hai chiều biến thể có vòng đời hoặc nhịp phát triển khác nhau, và cần kiểm thử chúng riêng.

Bridge có thể làm thiết kế phức tạp hơn nếu chỉ có một abstraction và một implementation ổn định. Không nên tạo thêm interface và hệ phân cấp chỉ vì muốn dùng một mẫu thiết kế. Trước khi áp dụng, hãy xác nhận rằng hai chiều thay đổi thực sự độc lập và lợi ích của việc tách chúng lớn hơn chi phí về số lượng kiểu và cấu trúc.

## 8. Ghi nhớ

- Bridge dùng composition để abstraction giữ một tham chiếu đến implementor và ủy quyền công việc triển khai.
- Abstraction chịu trách nhiệm cho hành vi cấp cao; implementor chịu trách nhiệm cho cơ chế thực thi.
- Mỗi bên có thể được mở rộng riêng, giúp tránh tạo lớp cho mọi tổ hợp biến thể.
- Bridge thường được thiết kế để tách hai chiều thay đổi từ đầu; Adapter chủ yếu làm tương thích interface có sẵn; Strategy thay thế một họ thuật toán.
- Chỉ áp dụng Bridge khi sự độc lập giữa hai chiều biến thể mang lại lợi ích rõ ràng cho thiết kế.
