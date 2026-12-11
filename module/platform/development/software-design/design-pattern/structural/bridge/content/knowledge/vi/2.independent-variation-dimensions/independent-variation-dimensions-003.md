# Phân biệt hai chiều biến thể với các thuộc tính cấu hình thông thường

Trong mẫu thiết kế **Bridge**, hai chiều biến thể là hai nhóm khái niệm có thể mở rộng và thay thế độc lập. Một chiều mô tả **abstraction** (khái niệm hoặc nghiệp vụ mà mã ứng dụng muốn sử dụng); chiều còn lại mô tả **implementation** (cách thực hiện các thao tác nền tảng của khái niệm đó). Bridge nối hai chiều bằng composition: abstraction giữ một tham chiếu đến một interface implementation và ủy quyền những thao tác phù hợp cho interface ấy.

Điểm cần phân biệt là: **không phải mọi thuộc tính có thể thay đổi đều là một chiều biến thể**. Một giá trị cấu hình như thời gian chờ, màu sắc hay số lần thử lại thường chỉ điều chỉnh dữ liệu hoặc tham số của một cách thực hiện. Một chiều biến thể tồn tại khi có nhiều cách thực hiện cùng một vai trò, mỗi cách tuân theo một hợp đồng hành vi ổn định và có thể phát triển độc lập với chiều còn lại.

## 1. Hai chiều biến thể trong Bridge là gì?

Hãy xét một hệ thống gửi thông báo. Ứng dụng có nhiều loại thông báo: thông báo thông thường, cảnh báo khẩn cấp và lời nhắc. Đồng thời, hệ thống có nhiều kênh gửi: email, SMS và thông báo đẩy (push notification).

Hai nhóm này trả lời hai câu hỏi khác nhau:

- **Abstraction:** Ứng dụng muốn gửi loại thông báo nào và nghiệp vụ của loại đó hoạt động ra sao?
- **Implementation:** Thông báo được chuyển đến người nhận bằng cơ chế nào?

Loại thông báo không quyết định phải dùng email hay SMS. Ngược lại, kênh gửi cũng không quyết định thông báo đó là cảnh báo khẩn cấp hay lời nhắc. Vì vậy, hai nhóm có thể kết hợp với nhau theo nhiều cách.

```mermaid
flowchart TB
    subgraph A[Chiều abstraction]
        N[Notification]
        N --> B[BasicNotification]
        N --> U[UrgentNotification]
        N --> R[ReminderNotification]
    end
    subgraph I[Chiều implementation]
        C[MessageChannel]
        C --> E[EmailChannel]
        C --> S[SmsChannel]
        C --> P[PushChannel]
    end
    B -. giữ tham chiếu .-> C
    U -. giữ tham chiếu .-> C
    R -. giữ tham chiếu .-> C
```

Trong sơ đồ, các lớp thông báo không kế thừa từ từng lớp kênh gửi. Mỗi thông báo giữ một đối tượng `MessageChannel` thông qua interface. Khi thêm một loại thông báo mới, ta mở rộng chiều abstraction. Khi thêm một kênh gửi mới, ta mở rộng chiều implementation. Nếu hợp đồng giữa hai chiều vẫn ổn định, không cần tạo một lớp riêng cho từng cặp.

## 2. Chiều biến thể khác thuộc tính cấu hình như thế nào?

Một thuộc tính cấu hình thường là một giá trị được đọc từ file cấu hình, biến môi trường, cơ sở dữ liệu hoặc giao diện quản trị. Giá trị đó có thể ảnh hưởng đến hành vi, nhưng bản thân nó chưa chắc đại diện cho một vai trò có nhiều cách thực hiện.

Ví dụ trong hệ thống thông báo:

| Yếu tố | Bản chất thường gặp | Lý do |
|---|---|---|
| `timeoutSeconds = 5` | Thuộc tính cấu hình | Là tham số thời gian cho thao tác gửi. |
| `retryCount = 3` | Thuộc tính cấu hình | Điều chỉnh số lần thử lại của một cơ chế. |
| `language = "vi"` | Thuộc tính cấu hình | Chọn dữ liệu ngôn ngữ nếu khác biệt chỉ nằm ở nội dung văn bản. |
| Email, SMS, Push | Chiều implementation | Mỗi kênh có cơ chế gửi riêng nhưng cùng đáp ứng hợp đồng chuyển thông báo. |
| Thông báo thường, khẩn cấp, nhắc việc | Chiều abstraction | Mỗi loại có ý nghĩa và quy tắc nghiệp vụ riêng, không phụ thuộc kênh gửi. |

Sự khác nhau không nằm ở việc một giá trị có được cấu hình bên ngoài hay không. Một cấu hình `channel = "SMS"` có thể dùng để chọn `SmsChannel`, nhưng chuỗi `"SMS"` chỉ là **giá trị lựa chọn**; họ các lớp `MessageChannel` mới là chiều biến thể. Cấu hình giúp chọn một thành viên trong chiều đó.

### Dấu hiệu nhận biết một chiều biến thể thực sự

Một nhóm lựa chọn có khả năng là một chiều biến thể khi có nhiều dấu hiệu sau:

1. **Có cùng một vai trò hoặc hợp đồng:** Các lựa chọn đều có thể được dùng ở cùng một vị trí trong chương trình. Chẳng hạn mọi `MessageChannel` đều cung cấp thao tác `deliver`.
2. **Có hành vi riêng:** Mỗi lựa chọn thực hiện vai trò theo cách khác nhau, không chỉ thay một con số hay chuỗi văn bản.
3. **Có lý do thay đổi riêng:** Kênh email có thể đổi nhà cung cấp hoặc giao thức mà không làm thay đổi quy tắc của thông báo khẩn cấp.
4. **Có thể kết hợp với chiều còn lại:** Một loại thông báo có thể dùng nhiều kênh; một kênh có thể phục vụ nhiều loại thông báo.
5. **Có thể kiểm thử và mở rộng độc lập:** Ta có thể kiểm thử một kênh gửi theo hợp đồng của nó và kiểm thử nghiệp vụ thông báo bằng một kênh giả lập.

Không nhất thiết mọi dấu hiệu đều phải xuất hiện ở mức tối đa. Tuy nhiên, nếu một nhóm chỉ chứa các giá trị dữ liệu đơn giản, không có hành vi hay hợp đồng riêng, tách nó thành một hierarchy implementation thường tạo thêm cấu trúc mà không đem lại lợi ích tương xứng.

### Một thuộc tính có thể trở thành chiều biến thể không?

Có, tùy trách nhiệm mà nó đại diện. Ví dụ `language = "vi"` chỉ là cấu hình nếu hệ thống tra một bộ thông điệp tiếng Việt. Nhưng nếu ứng dụng cần nhiều bộ máy định dạng tài liệu khác nhau, mỗi bộ máy xử lý bố cục, phông chữ và quy tắc xuất bản theo một hợp đồng riêng, các bộ máy đó có thể tạo thành một chiều implementation.

Vì vậy, hãy phân loại theo **vai trò và hành vi trong thiết kế**, không chỉ theo tên thuộc tính hoặc nơi lưu giá trị. Một thuộc tính cấu hình có thể chọn implementation; điều đó không biến mọi thuộc tính cấu hình thành một chiều biến thể.

## 3. Ví dụ Java: tách loại thông báo khỏi kênh gửi

Đầu tiên, định nghĩa hợp đồng implementation. Interface này chỉ mô tả thao tác chuyển nội dung đến người nhận; nó không chứa quy tắc nghiệp vụ của từng loại thông báo.

```java
import java.util.Objects;

interface MessageChannel {
    void deliver(String recipient, String title, String body);
}
```

Các implementation cụ thể đảm nhiệm chi tiết của từng kênh:

```java
class EmailChannel implements MessageChannel {
    @Override
    public void deliver(String recipient, String title, String body) {
        System.out.printf("Email to %s | %s: %s%n", recipient, title, body);
    }
}

class SmsChannel implements MessageChannel {
    @Override
    public void deliver(String recipient, String title, String body) {
        System.out.printf("SMS to %s | %s: %s%n", recipient, title, body);
    }
}

class PushChannel implements MessageChannel {
    @Override
    public void deliver(String recipient, String title, String body) {
        System.out.printf("Push to %s | %s: %s%n", recipient, title, body);
    }
}
```

Tiếp theo, abstraction giữ một `MessageChannel`. Các lớp con định nghĩa ý nghĩa và cách chuẩn bị nội dung cho từng loại thông báo.

```java
abstract class Notification {
    private final MessageChannel channel;

    protected Notification(MessageChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    protected final void deliver(String recipient, String title, String body) {
        channel.deliver(recipient, title, body);
    }

    public abstract void sendTo(String recipient, String message);
}

class BasicNotification extends Notification {
    BasicNotification(MessageChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String message) {
        deliver(recipient, "Thông báo", message);
    }
}

class UrgentNotification extends Notification {
    UrgentNotification(MessageChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String message) {
        deliver(recipient, "[KHẨN]", message);
    }
}

class ReminderNotification extends Notification {
    ReminderNotification(MessageChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String message) {
        deliver(recipient, "Nhắc việc", message);
    }
}
```

Ta có thể kết hợp hai chiều tại nơi khởi tạo đối tượng:

```java
public class NotificationExample {
    public static void main(String[] args) {
        Notification urgentByEmail =
            new UrgentNotification(new EmailChannel());

        Notification reminderBySms =
            new ReminderNotification(new SmsChannel());

        Notification urgentByPush =
            new UrgentNotification(new PushChannel());

        urgentByEmail.sendTo("ops@example.com", "Máy chủ cần được kiểm tra.");
        reminderBySms.sendTo("0900000000", "Cuộc họp bắt đầu sau 10 phút.");
        urgentByPush.sendTo("device-42", "Dịch vụ đang gián đoạn.");
    }
}
```

`UrgentNotification` không cần biết email, SMS hay push hoạt động ra sao. `SmsChannel` cũng không cần biết nội dung được gửi là lời nhắc hay cảnh báo. Mỗi bên chỉ phụ thuộc vào hợp đồng chung của bên kia.

Trong ví dụ, việc thay kênh gửi cho cùng một loại thông báo chỉ cần truyền implementation khác khi tạo đối tượng:

```java
Notification urgentBySms = new UrgentNotification(new SmsChannel());
Notification urgentByEmail = new UrgentNotification(new EmailChannel());
```

Nếu ứng dụng cần đổi kênh ngay trong vòng đời của cùng một đối tượng, có thể thiết kế cơ chế thay thế implementation có kiểm soát. Tuy nhiên, constructor injection như trên thường dễ hiểu và an toàn hơn: mỗi đối tượng có một phụ thuộc rõ ràng, bất biến sau khi khởi tạo.

## 4. Vì sao không tạo một lớp cho từng cặp?

Giả sử có `m` loại thông báo và `n` kênh gửi. Nếu dùng kế thừa để biểu diễn mọi kết hợp, số lớp cụ thể có thể tăng theo tích `m × n`: `UrgentEmailNotification`, `UrgentSmsNotification`, `UrgentPushNotification`, `ReminderEmailNotification` và tiếp tục như vậy.

Khi thêm một loại thông báo, ta có thể phải tạo lớp cho từng kênh. Khi thêm một kênh, ta có thể phải tạo lớp cho từng loại thông báo. Hai lý do thay đổi độc lập lại bị buộc vào cùng một cây kế thừa.

Với Bridge, ta tổ chức các lớp theo từng chiều: `m` loại abstraction và `n` implementation. Số tổ hợp có thể vẫn là `m × n`, nhưng không cần định nghĩa một lớp mới cho từng tổ hợp. Các đối tượng được ghép bằng composition khi ứng dụng cần chúng.

Điều này không có nghĩa Bridge luôn làm giảm tổng độ phức tạp. Ta phải duy trì các interface và lớp riêng cho hai chiều. Bridge có lợi khi cả hai chiều dự kiến sẽ mở rộng độc lập và có nhiều tổ hợp hữu ích. Nếu hệ thống chỉ có một loại thông báo và một kênh gửi cố định, abstraction cùng implementation bổ sung có thể là cấu trúc quá mức.

## 5. Đưa cấu hình vào đúng vị trí

Cấu hình vẫn hữu ích trong thiết kế Bridge. Ví dụ, ứng dụng có thể đọc `notification.channel` từ cấu hình để chọn implementation phù hợp. Việc đọc cấu hình và tạo đối tượng nên nằm ở lớp khởi tạo ứng dụng (composition root), factory hoặc dependency injection container.

```java
// Minh họa nơi lắp ghép đối tượng; channelName được đọc từ cấu hình.
MessageChannel channel = switch (channelName) {
    case "email" -> new EmailChannel();
    case "sms"   -> new SmsChannel();
    case "push"  -> new PushChannel();
    default -> throw new IllegalArgumentException(
        "Kênh gửi không được hỗ trợ: " + channelName
    );
};

Notification notification = new UrgentNotification(channel);
```

Trong đoạn mã này:

- `channelName` là dữ liệu cấu hình dùng để chọn implementation.
- `MessageChannel` là hợp đồng của chiều implementation.
- `EmailChannel`, `SmsChannel` và `PushChannel` là các biến thể cụ thể của chiều đó.
- `UrgentNotification` là một biến thể của chiều abstraction.

Nếu đưa các nhánh `switch` vào mọi lớp thông báo, mỗi lớp sẽ phải biết danh sách kênh và chi tiết khởi tạo chúng. Khi thêm kênh mới, ta lại phải sửa nhiều lớp. Tập trung việc lắp ghép ở một nơi giúp hai chiều giữ được tính độc lập.

## 6. Phân biệt Bridge với Strategy và Adapter

Ba mẫu đều có thể dùng composition và ủy quyền, nhưng giải quyết những vấn đề thiết kế khác nhau.

| Mẫu | Câu hỏi thiết kế chính | Trọng tâm |
|---|---|---|
| **Bridge** | Có hai chiều khái niệm nào cần thay đổi độc lập? | Tách abstraction khỏi implementation để cả hai hierarchy có thể mở rộng riêng. |
| **Strategy** | Có nhiều thuật toán có thể thay thế cho cùng một hành vi không? | Đóng gói từng thuật toán sau một interface và cho context sử dụng một strategy. |
| **Adapter** | Làm thế nào để dùng một lớp có interface không tương thích với interface mà client mong đợi? | Chuyển đổi interface để hai thành phần có sẵn làm việc cùng nhau. |

Ví dụ:

- Nếu hệ thống chỉ cần thay thuật toán tính phí giao hàng giữa `StandardPricing`, `ExpressPricing` và `MemberPricing`, Strategy thường là lựa chọn trực tiếp: context sử dụng một thuật toán tại một thời điểm.
- Nếu ứng dụng có nhiều loại thông báo và nhiều kênh gửi, đồng thời cả hai nhóm cần phát triển độc lập, Bridge mô hình hóa hai chiều đó.
- Nếu nhà cung cấp SMS cũ có phương thức `sendText(number, text)` trong khi hệ thống yêu cầu `MessageChannel.deliver(recipient, title, body)`, một Adapter có thể chuyển lời gọi từ interface mới sang API cũ.

Bridge và Strategy có thể trông giống nhau ở chỗ abstraction ủy quyền cho một interface. Hãy nhìn vào cấu trúc biến thể: Strategy thường tập trung thay thế một thuật toán hoặc chính sách cho một trách nhiệm; Bridge chủ động tách hai hierarchy có lý do thay đổi riêng. Adapter lại tập trung vào tương thích interface. Các mẫu có thể kết hợp: một `LegacySmsAdapter` vẫn có thể được dùng làm một implementation phía sau Bridge.

## 7. Quy trình quyết định có nên dùng Bridge

Khi thiết kế một phần mềm có nhiều lựa chọn, hãy thực hiện lần lượt:

1. **Liệt kê lý do thay đổi.** Ghi rõ phần nào thay đổi vì quy tắc nghiệp vụ, phần nào thay đổi vì công nghệ hoặc cơ chế thực hiện.
2. **Nhóm theo vai trò.** Tìm các lựa chọn có thể thay thế nhau tại cùng một điểm và xác định hợp đồng hành vi chung.
3. **Kiểm tra tính độc lập.** Hỏi xem một nhóm có thể thêm, sửa hoặc thay thế mà không buộc nhóm kia đổi theo hay không.
4. **Phân biệt dữ liệu với hành vi.** Các con số, chuỗi, cờ bật/tắt thường nên là tham số cấu hình. Chỉ tạo interface và hierarchy khi thực sự có một vai trò với nhiều implementation.
5. **Ước lượng số tổ hợp.** Nếu nhiều biến thể ở hai nhóm phải kết hợp với nhau, Bridge có thể tránh việc tạo lớp cho từng cặp.
6. **Lắp ghép ở ranh giới ứng dụng.** Dùng constructor injection, factory hoặc dependency injection để chọn implementation. Tránh để abstraction tự tạo implementation cụ thể.
7. **Kiểm thử riêng từng chiều.** Kiểm thử quy tắc của abstraction bằng một implementation giả; kiểm thử mỗi implementation theo hợp đồng chung.

Một cách kiểm tra thực tế là thử thêm một biến thể mới. Nếu thêm `PushChannel` buộc phải sửa `UrgentNotification`, `ReminderNotification` và `BasicNotification`, hai chiều vẫn đang bị ghép chặt. Nếu chỉ cần thêm một lớp triển khai `MessageChannel` rồi lắp ghép nó ở composition root, ranh giới Bridge đã rõ hơn.

## 8. Các lỗi thiết kế thường gặp

- **Coi mỗi thuộc tính cấu hình là một hierarchy:** Tạo `TimeoutProvider`, `RetryCountProvider` hoặc nhiều interface tương tự cho các giá trị đơn giản làm hệ thống khó đọc và khó cấu hình hơn.
- **Đặt nhiều nhánh điều kiện trong abstraction:** Khi lớp nghiệp vụ kiểm tra `if (channel == "sms")` hoặc tự gọi API email, abstraction đã biết quá nhiều về implementation.
- **Tạo lớp cho từng tổ hợp:** Các lớp như `UrgentEmailNotification` và `UrgentSmsNotification` kết hợp hai lý do thay đổi vào cùng một lớp.
- **Tạo Bridge khi chỉ có một chiều cần thay đổi:** Nếu chỉ cần thay thuật toán cho một trách nhiệm, Strategy có thể đơn giản hơn. Nếu chỉ có một implementation cố định và không có nhu cầu mở rộng, một abstraction riêng có thể chưa cần thiết.
- **Đưa nghiệp vụ vào implementation:** `SmsChannel` không nên quyết định thông báo nào là khẩn cấp. Quy tắc đó thuộc về abstraction hoặc miền nghiệp vụ.
- **Để abstraction phụ thuộc lớp cụ thể:** Nếu `UrgentNotification` tự khởi tạo `new SmsChannel()`, việc thay kênh sẽ buộc phải sửa lớp thông báo. Hãy phụ thuộc vào interface và truyền implementation từ bên ngoài.

## 9. Tự kiểm tra

**Tình huống A:** Một dịch vụ gửi email có các cấu hình `host`, `port`, `timeoutSeconds` và `retryCount`. Những giá trị này có tự tạo thành một chiều biến thể Bridge không?

**Gợi ý trả lời:** Thông thường không. Chúng là tham số cấu hình của một implementation email. Chỉ khi hệ thống có nhiều cơ chế gửi khác nhau với hợp đồng chung, chẳng hạn email, SMS và push, mới có cơ sở để xác định chiều implementation.

**Tình huống B:** Một hệ thống báo cáo có nhiều loại báo cáo (tài chính, vận hành) và nhiều định dạng xuất (PDF, HTML, CSV). Có thể xem đây là hai chiều không?

**Gợi ý trả lời:** Có thể, nếu loại báo cáo chứa quy tắc nghiệp vụ riêng và mỗi bộ xuất định dạng có thể phát triển độc lập, đồng thời một loại báo cáo có thể được xuất ra nhiều định dạng. Khi đó abstraction có thể là `Report`, còn implementation là `ReportExporter`. Nếu các định dạng chỉ là một lựa chọn đơn giản trong một thư viện cố định và không cần mở rộng độc lập, một cấu hình hoặc hàm xuất có thể đủ.

**Tình huống C:** Ứng dụng phải gọi một thư viện cũ có interface không tương thích với interface nội bộ. Có nên dùng Bridge không?

**Gợi ý trả lời:** Vấn đề trực tiếp là chuyển đổi interface, nên Adapter thường phù hợp hơn. Adapter có thể được đặt phía sau một Bridge nếu hệ thống đồng thời cần nhiều implementation có thể thay thế.

Trước khi chọn Bridge, hãy tự trả lời được ba câu hỏi: **hai nhóm biến thể là gì, mỗi nhóm có hợp đồng nào, và vì sao chúng cần thay đổi độc lập?** Nếu chưa trả lời rõ, có thể bạn mới chỉ đang nhìn thấy nhiều thuộc tính cấu hình hoặc nhiều giá trị dữ liệu, chưa phải hai chiều biến thể.
