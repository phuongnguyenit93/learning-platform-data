# So sánh chi phí bảo trì của hai hệ phân cấp với mức giảm lớp tổ hợp

Bridge tách một hệ phân cấp Abstraction khỏi một hệ phân cấp Implementor. Lợi ích dễ thấy là giảm số lớp cụ thể phải tạo cho từng tổ hợp giữa hai chiều biến thể. Tuy nhiên, số lớp ít hơn không tự động đồng nghĩa với hệ thống dễ bảo trì hơn: Bridge cũng thêm interface, điểm ủy quyền, quy tắc lắp ghép và những kiểm tra tương thích cần quản lý.

Để đánh giá đúng, hãy so sánh cả **chi phí thay đổi**, **độ phức tạp khi hiểu và kiểm thử**, **chi phí runtime** và **giới hạn tương thích giữa các cặp**. Bridge thường có lợi khi cả hai chiều thực sự thay đổi độc lập và số tổ hợp có xu hướng tăng. Nếu chỉ có một vài tổ hợp ổn định, cấu trúc hai hệ phân cấp có thể tạo thêm độ gián tiếp mà không đem lại lợi ích tương xứng.

## 1. Vì sao kế thừa kết hợp có thể làm số lớp tăng nhanh?

Giả sử một ứng dụng thông báo có hai chiều biến thể:

- Loại thông báo: khẩn cấp, nhắc việc, tổng hợp.
- Kênh gửi: email, SMS, thông báo đẩy.

Nếu mỗi lớp đại diện cho một cặp loại thông báo và kênh gửi, ta có thể tạo các lớp như `UrgentEmailNotification`, `UrgentSmsNotification`, `ReminderEmailNotification`, `ReminderSmsNotification` và tiếp tục mở rộng khi có kênh mới.

Với `N` loại abstraction và `M` cách thực thi, số lớp tổ hợp tối đa của thiết kế này là:

\[
N \times M
\]

Nếu thêm một loại thông báo, cần xem xét thêm một lớp cho mỗi kênh. Nếu thêm một kênh, cần xem xét thêm một lớp cho mỗi loại thông báo. Thay đổi một chiều có thể buộc ta sửa hoặc tạo mã ở nhiều lớp thuộc chiều kia.

Bridge tách hai nhóm thành các hệ riêng:

- `Notification` và các lớp con biểu diễn các loại thông báo.
- `MessageSender` và các ConcreteImplementor biểu diễn các kênh gửi.

Số lớp biến thể chính khi đó gần với:

\[
N + M
\]

Ngoài ra còn có interface, lớp abstraction cơ sở và cấu hình lắp ghép. Đây là so sánh xu hướng về số loại lớp cần duy trì, không phải công thức tổng chi phí hoặc số file chính xác. Một số dự án có thể cần factory, policy hoặc adapter bổ sung; một số tổ hợp không hợp lệ nên số lớp tổ hợp thực tế cũng có thể thấp hơn `N × M`.

## 2. Ví dụ đếm lớp theo hai cách thiết kế

Giả sử có bốn loại thông báo và ba kênh gửi:

| Chiều | Các biến thể |
|---|---|
| Loại thông báo (`N = 4`) | Khẩn cấp, nhắc việc, tổng hợp, bảo trì |
| Kênh gửi (`M = 3`) | Email, SMS, push |

Nếu tạo một lớp cho từng cặp, số lớp tổ hợp là:

\[
4 \times 3 = 12
\]

Với Bridge, có bốn RefinedAbstraction và ba ConcreteImplementor, tổng cộng bảy lớp biến thể, chưa tính các interface và lớp cơ sở dùng chung:

\[
4 + 3 = 7
\]

```mermaid
flowchart LR
    A["Lớp tổ hợp: 12 lớp"]
    B["Bridge: 7 lớp biến thể"]
    A -->|"Giảm 5 lớp trong ví dụ"| B
```

Chênh lệch trong ví dụ là năm lớp biến thể. Khi hai chiều tăng, chênh lệch số lớp có thể tăng nhanh hơn. Nhưng số lớp chỉ là một chỉ báo. Bảy lớp được tổ chức rõ ràng vẫn có thể khó bảo trì nếu interface không ổn định, logic tương thích bị rải rác hoặc cấu hình lắp ghép quá phức tạp.

## 3. Chi phí bảo trì không chỉ là số lớp

Hãy đánh giá ít nhất năm loại chi phí:

| Loại chi phí | Lớp tổ hợp bằng kế thừa | Bridge |
|---|---|---|
| Thêm một loại abstraction | Có thể cần lớp cho từng implementor | Thêm một RefinedAbstraction và kiểm tra các implementor tương thích |
| Thêm một implementor | Có thể cần lớp cho từng abstraction | Thêm một ConcreteImplementor và kiểm tra các abstraction tương thích |
| Sửa hành vi dùng chung của một chiều | Có thể phải sửa nhiều lớp tổ hợp | Thường sửa một abstraction hoặc implementor chung |
| Hiểu luồng gọi | Có thể đọc trực tiếp trong lớp cụ thể nhưng mã bị lặp | Cần theo dõi thêm một bước ủy quyền qua interface |
| Lắp ghép và kiểm tra tương thích | Tổ hợp có thể được cố định trong tên lớp | Cần cấu hình và kiểm tra cặp được hỗ trợ |

Bridge giảm sự lan truyền thay đổi giữa hai chiều, nhưng chuyển một phần trách nhiệm sang hợp đồng chung và nơi lắp ghép. Điều này có lợi khi các chiều thay đổi thường xuyên và độc lập; nó có thể là chi phí thừa khi các tổ hợp ít, ổn định và có ngữ nghĩa riêng.

## 4. Ước lượng số lớp và phạm vi thay đổi

Một cách đơn giản để thảo luận thiết kế là ghi lại số loại biến thể và số cặp được hỗ trợ. Ví dụ:

| Chỉ số | Ký hiệu | Ý nghĩa |
|---|---|---|
| Số loại abstraction | `N` | Số loại hành vi cấp cao |
| Số implementor | `M` | Số cách thực thi nền tảng |
| Số cặp được hỗ trợ | `K` | Số tổ hợp thực sự hợp lệ, với `K ≤ N × M` |
| Lớp tổ hợp trong thiết kế cũ | Tối đa `K` | Mỗi cặp được biểu diễn bằng một lớp riêng |
| Lớp biến thể trong Bridge | Khoảng `N + M` | Chưa tính interface, base class và wiring |

Không nên chỉ dùng `N × M` nếu nhiều tổ hợp không được phép hoặc không có nhu cầu triển khai. Nếu `K` rất nhỏ và khó thay đổi, một số lớp kết hợp tường minh có thể đơn giản hơn Bridge. Nếu `N` và `M` tiếp tục tăng, hoặc thêm một implementor thường xuyên buộc phải tạo nhiều lớp abstraction mới, lợi ích của Bridge trở nên rõ hơn.

Một chỉ báo khác là phạm vi thay đổi. Với mỗi yêu cầu mới, hãy ghi số class phải sửa, số class phải tạo, số test cần cập nhật và số module bị ảnh hưởng. Nếu thay một SDK email làm thay đổi cả `UrgentEmailNotification`, `ReminderEmailNotification` và `DigestEmailNotification`, hai chiều có thể đang bị trộn. Nếu thay SDK chỉ làm thay đổi `EmailSender` cùng cấu hình của nó, Bridge đã cô lập tốt hơn chiều thực thi.

## 5. Ví dụ Java: lớp tổ hợp và Bridge

### 5.1. Thiết kế lớp tổ hợp

Trong thiết kế cũ, mỗi lớp chứa cả cách định dạng thông báo và cách gửi:

```java
interface EmailClient {
    void send(String recipient, String content);
}

abstract class Notification {
    protected abstract String format(String message);
    public abstract void send(String recipient, String message);
}

final class UrgentEmailNotification extends Notification {
    private final EmailClient email;

    UrgentEmailNotification(EmailClient email) {
        this.email = email;
    }

    @Override
    protected String format(String message) {
        return "[URGENT] " + message;
    }

    @Override
    public void send(String recipient, String message) {
        email.send(recipient, format(message));
    }
}

final class ReminderEmailNotification extends Notification {
    private final EmailClient email;

    ReminderEmailNotification(EmailClient email) {
        this.email = email;
    }

    @Override
    protected String format(String message) {
        return "[REMINDER] " + message;
    }

    @Override
    public void send(String recipient, String message) {
        email.send(recipient, format(message));
    }
}
```

`EmailClient` là API của dịch vụ email. Nếu thêm SMS và push, các lớp tương tự sẽ lặp lại cách định dạng, kiểm tra dữ liệu và điều phối. Khi thay đổi quy tắc chung của email, nhiều lớp kết hợp có thể phải sửa.

### 5.2. Tách thành Bridge

Sau refactor, `MessageSender` là Implementor. `Notification` giữ nó qua composition, còn các lớp con chỉ định nghĩa cách định dạng:

```java
import java.util.Objects;

interface EmailClient {
    void send(String recipient, String content);
}

interface MessageSender {
    void send(String recipient, String content);
}

final class EmailSender implements MessageSender {
    private final EmailClient email;

    EmailSender(EmailClient email) {
        this.email = Objects.requireNonNull(email);
    }

    @Override
    public void send(String recipient, String content) {
        email.send(recipient, content);
    }
}

abstract class Notification {
    private final MessageSender sender;

    protected Notification(MessageSender sender) {
        this.sender = Objects.requireNonNull(sender);
    }

    protected abstract String format(String message);

    public final void send(String recipient, String message) {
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

final class ReminderNotification extends Notification {
    ReminderNotification(MessageSender sender) {
        super(sender);
    }

    @Override
    protected String format(String message) {
        return "[REMINDER] " + message;
    }
}
```

Client có thể kết hợp biến thể:

```java
EmailClient emailClient = (recipient, content) ->
        System.out.println("Email to " + recipient + ": " + content);
MessageSender email = new EmailSender(emailClient);
Notification urgentEmail = new UrgentNotification(email);
Notification reminderEmail = new ReminderNotification(email);

urgentEmail.send("ops@example.com", "Service is unavailable");
reminderEmail.send("team@example.com", "Review starts at 2 PM");
```

Khi thêm `SmsSender`, không cần tạo `UrgentSmsNotification` và `ReminderSmsNotification`. Tuy vậy, ví dụ này giả định hai loại thông báo đều tương thích với email và SMS. Nếu một loại thông báo có yêu cầu riêng, như nội dung dài chỉ phù hợp với email, cần thể hiện giới hạn đó trong capability hoặc policy tương thích.

## 6. Khi nào Bridge giảm chi phí thay đổi?

Bridge có lợi nhất khi các điều kiện sau cùng xuất hiện:

- Có ít nhất hai chiều biến thể có lý do thay đổi độc lập.
- Mỗi chiều dự kiến được mở rộng nhiều lần trong vòng đời sản phẩm.
- Các lớp kết hợp đang lặp mã hoặc thay đổi cùng nhau khi chỉ một chiều thay đổi.
- Có một hợp đồng Implementor đủ ổn định để Abstraction có thể sử dụng mà không biết chi tiết backend.
- Các cặp tương thích có thể được lắp ghép và kiểm tra rõ ràng.

Ví dụ, một thư viện xuất tài liệu hỗ trợ nhiều định dạng và nhiều backend lưu trữ. Thêm một backend mới mà phải tạo thêm một exporter cho PDF, HTML, CSV và JSON là dấu hiệu rõ ràng của tổ hợp chéo. Bridge có thể tách `DocumentExporter` khỏi `DocumentStore` để các định dạng và nơi lưu được phát triển riêng.

Bridge cũng hữu ích khi cần kiểm thử độc lập: có thể kiểm thử quy tắc định dạng bằng fake implementor và kiểm thử backend bằng contract test. Điều này làm giảm nhu cầu khởi động dịch vụ thật cho mọi test của abstraction.

## 7. Khi nào chi phí của Bridge lớn hơn lợi ích?

Không nên thêm Bridge chỉ để giảm vài dòng trùng lặp. Cấu trúc này có thể không đáng giá trong các trường hợp:

- Chỉ có một abstraction hoặc một implementor và không có dấu hiệu sẽ mở rộng.
- Hai chiều luôn thay đổi cùng nhau vì cùng một quy tắc nghiệp vụ.
- Chỉ có một hoặc hai tổ hợp, ổn định và dễ đọc dưới dạng lớp cụ thể.
- Interface Implementor sẽ có nhiều thao tác đặc thù, khó tạo một hợp đồng có ý nghĩa chung.
- Phần lớn tổ hợp không hợp lệ và việc kiểm tra capability/policy trở nên phức tạp hơn số lớp được giảm.
- Team phải duy trì nhiều factory, registry, qualifier hoặc cấu hình chỉ để lắp một số ít class.

Một thiết kế kế thừa đơn giản có thể là lựa chọn tốt hơn nếu nó mô tả đúng miền bài toán và chưa gây ra thay đổi lan truyền. Độ gián tiếp có chi phí nhận thức: người đọc phải lần từ client sang abstraction, qua interface, tới concrete implementation và nơi lắp ghép. Nếu đường đi này không giải quyết một vấn đề thực tế, nó chỉ làm luồng gọi khó theo dõi hơn.

## 8. Đánh đổi về hiệu năng runtime

Bridge thường thêm một lần gọi qua interface hoặc một bước ủy quyền. Trong ứng dụng Java thông thường, chi phí này thường nhỏ so với I/O, truy cập mạng, mã hóa, truy vấn cơ sở dữ liệu hoặc xử lý dữ liệu mà implementor thực hiện. JVM có thể inline một số lời gọi đa hình khi kiểu thực tế đủ ổn định, nhưng không nên giả định điều đó trong mọi tình huống.

Các chi phí runtime cần xem xét:

| Chi phí | Nguồn phát sinh | Cách đánh giá |
|---|---|---|
| Một lần gọi ủy quyền | Abstraction gọi interface Implementor | Đo bằng benchmark trên workload thực nếu nằm trên đường nóng |
| Tham chiếu bổ sung | Mỗi abstraction giữ một Implementor | Đánh giá bộ nhớ khi số lượng object rất lớn |
| Tạo object và wiring | Composition root/factory tạo các biến thể | Kiểm tra số instance, scope và vòng đời |
| Kiểm tra capability | Constructor hoặc factory xác thực cặp | Thường xảy ra lúc khởi tạo; đo nếu được thực hiện lặp trong đường nóng |
| Đồng bộ hoặc trạng thái dùng chung | Implementor được chia sẻ giữa nhiều abstraction | Xem xét contention, thread safety và phạm vi instance |

Không nên tối ưu bằng cách bỏ Bridge chỉ vì một lần gọi interface có vẻ chậm. Hãy benchmark trước và sau với dữ liệu, JVM, cấu hình và tải gần môi trường thật. Nếu hiệu năng bị chi phối bởi mạng hoặc I/O, một lời gọi Java bổ sung thường không phải nơi cần tối ưu đầu tiên.

## 9. Đánh đổi về kiểm thử và ma trận tương thích

Bridge giúp test từng phía riêng nhưng tạo ra câu hỏi mới: những cặp nào được hỗ trợ? Nếu mọi abstraction tương thích với mọi implementor, số cặp cần kiểm thử là `N × M`. Nếu chỉ một phần cặp hợp lệ, cần duy trì ma trận tương thích và kiểm thử cả cặp được phép lẫn cặp bị từ chối.

| Phạm vi test | Mục tiêu |
|---|---|
| Unit test Abstraction | Quy tắc nghiệp vụ và việc ủy quyền qua interface |
| Contract test Implementor | Mọi ConcreteImplementor tuân thủ cùng hợp đồng |
| Combination test | Các cặp hợp lệ hoạt động đúng khi kết hợp |
| Negative compatibility test | Cặp không hợp lệ bị từ chối trước tác dụng phụ |
| Integration test | Backend thật xử lý đúng giao thức, tài nguyên và lỗi |

Với `N` và `M` nhỏ, có thể liệt kê cặp bằng `@MethodSource` của JUnit. Khi số biến thể lớn, có thể dùng dữ liệu cấu hình hoặc factory để sinh các cặp được hỗ trợ, nhưng kỳ vọng test cần độc lập với logic lựa chọn của mã sản phẩm. Nếu test chỉ gọi lại cùng factory để xác định cả actual và expected, lỗi trong factory có thể làm test tự xác nhận chính nó.

## 10. Mô hình hóa chi phí thay đổi

Không có công thức phổ quát để tính chính xác chi phí bảo trì. Tuy nhiên, có thể dùng một bảng đánh giá định tính cho quyết định kiến trúc:

| Tiêu chí | Điểm thấp | Điểm cao |
|---|---|---|
| Tần suất thêm biến thể | Hiếm khi thêm loại mới | Thêm abstraction hoặc implementor thường xuyên |
| Mức độ độc lập | Hai chiều thường đổi cùng nhau | Hai chiều đổi theo roadmap khác nhau |
| Mã lặp giữa lớp tổ hợp | Ít, mỗi lớp có logic riêng | Nhiều quy tắc bị sao chép giữa các cặp |
| Phạm vi thay đổi | Một thay đổi chỉ chạm một vài class | Một thay đổi lan tới nhiều lớp tổ hợp |
| Độ ổn định của Implementor | Chưa tìm được hợp đồng chung | Có hợp đồng rõ, ổn định và kiểm thử được |
| Độ phức tạp lắp ghép | Cần nhiều điều kiện và registry | Có thể ghép đơn giản qua constructor/factory |

Bridge có xu hướng đáng giá khi tần suất mở rộng, mức độc lập và mã lặp cao, trong khi hợp đồng Implementor đủ ổn định và lắp ghép không quá phức tạp. Nếu các tiêu chí đó không đạt, hãy giữ thiết kế đơn giản và đo lại khi yêu cầu thay đổi.

Để có dữ liệu thực tế, có thể theo dõi trong vài lần phát hành:

- Số class bị sửa khi thêm một implementor.
- Số class bị tạo khi thêm một abstraction.
- Số test phải cập nhật cho một thay đổi ở mỗi chiều.
- Số lỗi tương thích giữa các cặp.
- Thời gian một developer mới cần để lần theo luồng gọi và cấu hình.

Những số liệu này không phải thước đo chất lượng tuyệt đối, nhưng giúp review dựa trên trải nghiệm thay đổi thực tế thay vì chỉ dựa vào sơ đồ.

## 11. Quy trình quyết định và refactor

1. **Đếm biến thể hiện có.** Ghi số abstraction, implementor và số cặp thực sự được sử dụng.
2. **Tìm thay đổi lan truyền.** Chọn một ví dụ thêm abstraction hoặc implementor và ghi các class phải sửa.
3. **Xác định hợp đồng chung.** Trích xuất thao tác nền tảng mà mọi implementation tương thích cần cung cấp.
4. **Tách hai hệ phân cấp.** Di chuyển quy tắc cấp cao vào RefinedAbstraction và chi tiết kỹ thuật vào ConcreteImplementor.
5. **Đặt việc ghép ở composition root.** Dùng constructor injection hoặc factory; giữ lựa chọn backend ngoài lớp nghiệp vụ.
6. **Viết test cho từng phía và từng cặp.** Bao gồm hợp đồng Implementor, hành vi Abstraction và các cặp không hợp lệ.
7. **Đo chi phí thực tế.** Theo dõi phạm vi thay đổi, thời gian bảo trì và hiệu năng nếu có yêu cầu về đường nóng.
8. **Đánh giá lại độ phức tạp.** Nếu interface, factory và policy nhiều hơn giá trị mà việc tách mang lại, cân nhắc thiết kế đơn giản hơn.

## 12. Checklist đánh giá đánh đổi

- [ ] Có hai chiều biến thể với lý do thay đổi độc lập.
- [ ] Số lớp tổ hợp hoặc phạm vi thay đổi đang tăng theo hai chiều.
- [ ] Hợp đồng Implementor ổn định và có ý nghĩa cho các abstraction.
- [ ] Việc tách giảm mã lặp hoặc giảm thay đổi lan truyền có thể quan sát được.
- [ ] Ma trận các cặp hợp lệ có thể được mô tả và kiểm thử.
- [ ] Chi phí interface, ủy quyền và wiring được chấp nhận.
- [ ] Runtime overhead được đánh giá bằng benchmark khi có yêu cầu hiệu năng cụ thể.
- [ ] Vòng đời và thread safety của implementor dùng chung đã được xác định.
- [ ] Có dữ liệu hoặc ví dụ thay đổi thực tế hỗ trợ quyết định dùng Bridge.

Bridge thường giảm số lớp tổ hợp từ xu hướng nhân `N × M` xuống hai nhóm biến thể có quy mô gần `N + M`, nhưng lợi ích thực sự là giảm sự lan truyền thay đổi giữa hai chiều. Đổi lại, thiết kế có thêm hợp đồng, ủy quyền, wiring và kiểm tra tương thích. Hãy dùng Bridge khi hai chiều thực sự phát triển độc lập và chi phí lớp tổ hợp đang tăng; giữ cấu trúc đơn giản khi số tổ hợp ít, ổn định hoặc hợp đồng chung chưa rõ. Đánh giá dựa trên phạm vi thay đổi, khả năng kiểm thử và số liệu runtime sẽ giúp lựa chọn phù hợp với vòng đời của hệ thống.
