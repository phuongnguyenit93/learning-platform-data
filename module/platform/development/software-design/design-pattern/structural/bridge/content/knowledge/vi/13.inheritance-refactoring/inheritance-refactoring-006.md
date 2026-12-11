# Lập bản đồ lớp cũ sang tổ hợp đối tượng Bridge tương ứng

Khi refactor một hệ thống đang dùng kế thừa để biểu diễn nhiều tổ hợp, bước quan trọng nhất là xác định **mỗi lớp cũ đang gộp những trách nhiệm nào**. Với Bridge, ta tách các trách nhiệm đó thành hai chiều: abstraction biểu diễn khái niệm cấp cao, còn implementation cung cấp cách thực hiện các thao tác nền tảng. Sau đó, mỗi lớp cũ được ánh xạ thành một tổ hợp đối tượng gồm một abstraction phù hợp và một concrete implementor.

Refactor không chỉ là đổi `extends` thành một trường interface. Cần giữ nguyên ý nghĩa nghiệp vụ, dữ liệu, hành vi quan sát được và quy tắc tương thích của hệ thống. Nếu bỏ qua bước lập bản đồ, có thể tạo ra một Bridge mới nhưng làm mất hành vi riêng của một lớp cũ hoặc cho phép những tổ hợp trước đây không hợp lệ.

## 1. Nhận diện hai chiều trong cây kế thừa cũ

Giả sử một ứng dụng gửi cảnh báo có hai loại nghiệp vụ:

- **Mức cảnh báo:** cảnh báo khẩn cấp và thông báo thường. Mỗi loại có cách chuẩn bị tiêu đề, nội dung hoặc mức ưu tiên khác nhau.
- **Kênh gửi:** email, SMS và push notification. Mỗi kênh có giao thức, định dạng payload và quy tắc gửi riêng.

Ở phiên bản đầu, hệ thống chỉ hỗ trợ email và SMS. Các lớp được tạo theo từng cặp:

```mermaid
classDiagram
    class LegacyAlert
    class UrgentEmailAlert
    class UrgentSmsAlert
    class RoutineEmailAlert
    class RoutineSmsAlert
    LegacyAlert <|-- UrgentEmailAlert
    LegacyAlert <|-- UrgentSmsAlert
    LegacyAlert <|-- RoutineEmailAlert
    LegacyAlert <|-- RoutineSmsAlert
```

Mỗi lớp con có thể chứa cả quy tắc nghiệp vụ của mức cảnh báo lẫn chi tiết của kênh gửi. Khi thêm mức cảnh báo mới, nhóm phát triển thường phải tạo thêm lớp cho từng kênh. Khi thêm kênh mới, lại phải tạo lớp cho từng mức cảnh báo.

Một phiên bản rút gọn của hai lớp cũ có thể trông như sau:

```java
import java.util.Objects;

final class UrgentEmailAlert {
    private final EmailGateway emailGateway;

    UrgentEmailAlert(EmailGateway emailGateway) {
        this.emailGateway = emailGateway;
    }

    void sendTo(String recipient, String body) {
        emailGateway.send(recipient, "[KHẨN] Cảnh báo", body, 10);
    }
}

final class UrgentSmsAlert {
    private final SmsGateway smsGateway;

    UrgentSmsAlert(SmsGateway smsGateway) {
        this.smsGateway = smsGateway;
    }

    void sendTo(String recipient, String body) {
        smsGateway.sendText(recipient, "[KHẨN] Cảnh báo: " + body, 10);
    }
}
```

Hai lớp cùng quyết định tiêu đề và mức ưu tiên khẩn cấp, nhưng mỗi lớp gọi một API gửi khác nhau. Đây là phần trùng lặp cần tách: quy tắc khẩn cấp chuyển sang abstraction; cách gọi gateway chuyển sang implementation.

| Chiều biến thể | Các giá trị trong ví dụ | Lý do thay đổi |
|---|---|---|
| Abstraction | `UrgentAlert`, `RoutineAlert` | Quy tắc và ý nghĩa của cảnh báo thay đổi theo nghiệp vụ. |
| Implementation | `EmailChannel`, `SmsChannel`, sau này có `PushChannel` | Cơ chế chuyển thông báo thay đổi theo giao thức và nhà cung cấp. |

Không phải mọi cây kế thừa có nhiều lớp con đều cần Bridge. Hãy tìm hai nhóm có lý do thay đổi riêng và có thể kết hợp qua một hợp đồng chung. Nếu các lớp chỉ khác nhau ở dữ liệu như màu sắc hoặc số lần thử lại, một cấu hình đơn giản có thể đủ.

## 2. Lập bản đồ lớp cũ trước khi sửa mã

Hãy lập bảng cho từng lớp cũ. Ghi rõ phần nào là nghiệp vụ, phần nào là chi tiết kỹ thuật, dữ liệu nào được lưu và những hành vi nào client có thể quan sát.

| Lớp cũ | Quy tắc nghiệp vụ | Chi tiết implementation | Tổ hợp Bridge đích |
|---|---|---|---|
| `UrgentEmailAlert` | Tiêu đề khẩn cấp, mức ưu tiên cao | Gửi email, đặt subject và header | `UrgentAlert` + `EmailChannel` |
| `UrgentSmsAlert` | Tiêu đề khẩn cấp, mức ưu tiên cao | Chuyển nội dung thành SMS và gọi SMS gateway | `UrgentAlert` + `SmsChannel` |
| `RoutineEmailAlert` | Tiêu đề thông thường | Gửi email theo mẫu thường | `RoutineAlert` + `EmailChannel` |
| `RoutineSmsAlert` | Tiêu đề thông thường | Gửi SMS theo mẫu thường | `RoutineAlert` + `SmsChannel` |

Việc lập bản đồ cần bao gồm cả những khác biệt ít rõ ràng hơn:

- Constructor cũ nhận những tham số nào? Chúng thuộc nội dung cảnh báo, cấu hình kênh hay thông tin môi trường?
- Lớp cũ có kiểm tra người nhận, giới hạn độ dài, chuẩn hóa số điện thoại hoặc thêm mã theo dõi không?
- Phương thức `send` có đồng bộ hay trả về kết quả bất đồng bộ?
- Lỗi từ nhà cung cấp được chuyển thành exception nào?
- Client có dựa vào tên lớp, `instanceof`, serialization hoặc kiểu cụ thể khi lưu/khôi phục đối tượng không?
- Có lớp nào có hành vi riêng thực sự không thể biểu diễn bằng hai chiều đã xác định không?

Đừng chuyển một phương thức chỉ vì nó nằm trong lớp con. Hãy phân loại theo ý nghĩa. Quy tắc “thêm tiền tố `[KHẨN]`” thuộc abstraction; quy tắc “đặt header HTTP hoặc mã hóa payload SMS” thuộc implementation.

## 3. Định nghĩa hợp đồng implementation trước khi chuyển lớp

Sau khi xác định hai chiều, hãy định nghĩa interface mà abstraction cần. Interface phải mô tả khả năng gửi một thông báo theo mô hình trung lập, không sao chép API riêng của email hoặc SMS.

```java
record AlertMessage(
    String recipient,
    String subject,
    String body,
    int priority
) {}

interface DeliveryChannel {
    void deliver(AlertMessage message);
}
```

`AlertMessage` là dữ liệu dùng chung giữa hai chiều. Nó không chứa `MimeMessage`, `SmsRequest`, HTTP header hoặc kiểu của SDK nhà cung cấp. Concrete implementor chuyển mô hình này sang giao thức cụ thể.

Trước khi dùng interface này, cần xác định hợp đồng về:

- Ý nghĩa của `recipient` theo từng kênh và cách xác thực người nhận.
- `priority` có phải là yêu cầu chung mà mọi kênh phải diễn giải hay chỉ là gợi ý.
- `deliver` trả về khi nhà cung cấp đã nhận yêu cầu, khi thông điệp đã được gửi hay khi người nhận đã nhận được.
- Lỗi được báo trực tiếp hay thông qua kết quả bất đồng bộ.
- Ai chịu trách nhiệm retry, idempotency, timeout và ghi log.

Nếu email và SMS không thể đáp ứng cùng một hợp đồng có ý nghĩa, hãy xem lại ranh giới hoặc tách các capability cần thiết. Không nên tạo interface quá chung chung rồi để mỗi implementation tự diễn giải khác nhau.

## 4. Chuyển quy tắc nghiệp vụ vào abstraction

Abstraction giữ `DeliveryChannel` và chuẩn bị nội dung cảnh báo. Các lớp refined abstraction thể hiện các loại cảnh báo có ý nghĩa riêng.

```java
abstract class Alert {
    private final DeliveryChannel channel;

    protected Alert(DeliveryChannel channel) {
        this.channel = Objects.requireNonNull(channel);
    }

    protected final void deliver(
        String recipient,
        String subject,
        String body,
        int priority
    ) {
        AlertMessage message = new AlertMessage(
            recipient, subject, body, priority
        );
        channel.deliver(message);
    }

    public abstract void sendTo(String recipient, String body);
}

final class UrgentAlert extends Alert {
    UrgentAlert(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String body) {
        deliver(recipient, "[KHẨN] Cảnh báo", body, 10);
    }
}

final class RoutineAlert extends Alert {
    RoutineAlert(DeliveryChannel channel) {
        super(channel);
    }

    @Override
    public void sendTo(String recipient, String body) {
        deliver(recipient, "Thông báo", body, 3);
    }
}
```

`UrgentAlert` và `RoutineAlert` không biết thông báo được gửi qua email hay SMS. Chúng chỉ định nghĩa ý nghĩa nghiệp vụ. `Alert` ủy quyền việc chuyển thông điệp qua `DeliveryChannel`.

## 5. Chuyển chi tiết gửi vào concrete implementor

Mỗi concrete implementor chịu trách nhiệm chuyển `AlertMessage` thành payload mà kênh của nó yêu cầu.

```java
interface EmailGateway {
    void send(String recipient, String subject, String body, int priority);
}

interface SmsGateway {
    void sendText(String recipient, String text, int priority);
}

final class EmailChannel implements DeliveryChannel {
    private final EmailGateway gateway;

    EmailChannel(EmailGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public void deliver(AlertMessage message) {
        gateway.send(
            message.recipient(),
            message.subject(),
            message.body(),
            message.priority()
        );
    }
}

final class SmsChannel implements DeliveryChannel {
    private final SmsGateway gateway;

    SmsChannel(SmsGateway gateway) {
        this.gateway = Objects.requireNonNull(gateway);
    }

    @Override
    public void deliver(AlertMessage message) {
        String text = message.subject() + ": " + message.body();
        gateway.sendText(message.recipient(), text, message.priority());
    }
}
```

`EmailGateway` và `SmsGateway` đại diện cho API hoặc adapter của thư viện/nhà cung cấp đang dùng. Chúng được inject vào concrete implementor. Nếu nhà cung cấp thay đổi, có thể thay gateway hoặc implementation mà không đưa API nhà cung cấp vào `Alert`.

## 6. Bảng ánh xạ từ lớp cũ sang tổ hợp đối tượng mới

Sau khi tạo hai hệ phân cấp, chuyển từng lớp cũ thành một cặp đối tượng. Bảng này là bản đồ refactor mà nhóm có thể dùng khi sửa từng caller.

| Lớp cũ | Đối tượng abstraction mới | Đối tượng implementation mới |
|---|---|---|
| `UrgentEmailAlert` | `new UrgentAlert(emailChannel)` | `emailChannel` |
| `UrgentSmsAlert` | `new UrgentAlert(smsChannel)` | `smsChannel` |
| `RoutineEmailAlert` | `new RoutineAlert(emailChannel)` | `emailChannel` |
| `RoutineSmsAlert` | `new RoutineAlert(smsChannel)` | `smsChannel` |

Code khởi tạo tương ứng:

```java
// emailGateway và smsGateway được composition root hoặc DI container cung cấp.
DeliveryChannel emailChannel = new EmailChannel(emailGateway);
DeliveryChannel smsChannel = new SmsChannel(smsGateway);

Alert urgentEmail = new UrgentAlert(emailChannel);
Alert urgentSms = new UrgentAlert(smsChannel);
Alert routineEmail = new RoutineAlert(emailChannel);
Alert routineSms = new RoutineAlert(smsChannel);

urgentEmail.sendTo("ops@example.com", "Máy chủ không phản hồi.");
urgentSms.sendTo("0900000000", "Máy chủ không phản hồi.");
routineEmail.sendTo("team@example.com", "Bản tổng hợp đã sẵn sàng.");
routineSms.sendTo("0900000000", "Bản tổng hợp đã sẵn sàng.");
```

Trong ứng dụng thật, `emailGateway` và `smsGateway` được cung cấp bởi composition root hoặc dependency injection container. Các đối tượng `emailChannel` và `smsChannel` có thể được dùng lại nếu gateway hỗ trợ chia sẻ an toàn và không giữ trạng thái theo từng thông điệp.

Điểm quan trọng: `UrgentAlert` có thể được ghép với nhiều `DeliveryChannel`; `EmailChannel` có thể được dùng bởi nhiều loại `Alert`. Không cần một lớp mới cho từng cặp.

```mermaid
flowchart TB
    subgraph Old[Trước refactor]
        UE[UrgentEmailAlert]
        US[UrgentSmsAlert]
        RE[RoutineEmailAlert]
        RS[RoutineSmsAlert]
    end
    subgraph New[Sau refactor]
        U[UrgentAlert]
        R[RoutineAlert]
        E[EmailChannel]
        S[SmsChannel]
    end
    UE -. ánh xạ .-> U
    UE -. ghép với .-> E
    US -. ánh xạ .-> U
    US -. ghép với .-> S
    RE -. ánh xạ .-> R
    RE -. ghép với .-> E
    RS -. ánh xạ .-> R
    RS -. ghép với .-> S
```

## 7. Xử lý những lớp cũ có dữ liệu hoặc hành vi riêng

Bảng ánh xạ chỉ đúng nếu mọi khác biệt quan trọng của lớp cũ đã được phân loại. Trong thực tế, một lớp có thể chứa dữ liệu riêng hoặc hành vi phụ mà không thể bỏ đi khi chuyển sang Bridge.

### Dữ liệu thuộc abstraction

Ví dụ, lớp `UrgentEmailAlert` cũ có `incidentId`, `severity` và `messageTemplate`. Nếu những giá trị này mô tả cảnh báo, chúng nên được chuyển vào abstraction hoặc một mô hình nghiệp vụ trung lập.

```java
record AlertContext(String incidentId, int severity) {}
```

`UrgentAlert` có thể nhận `AlertContext` trong constructor và dùng nó để tạo `AlertMessage`. Dữ liệu này không nên được đặt trong `EmailChannel` vì SMS hoặc push cũng có thể cần cùng ngữ cảnh.

### Dữ liệu thuộc implementation

Các giá trị như SMTP host, API token của SMS provider, sender ID, endpoint, timeout và mã hóa payload thuộc cấu hình implementation. Chúng nên được truyền vào `EmailChannel` hoặc `SmsChannel` qua constructor/configuration object.

### Hành vi không vừa với hai chiều

Nếu `UrgentEmailAlert` cũ có logic gửi thêm bản sao cho một nhóm người nhận chỉ dành cho email, hãy quyết định đây là quy tắc nghiệp vụ chung hay khả năng đặc thù của kênh. Nếu là chính sách nghiệp vụ, biểu diễn nó trong abstraction hoặc một policy riêng. Nếu là capability riêng của email, mô hình hóa rõ ràng và chỉ yêu cầu nó ở nơi cần. Không nên nhét mọi khác biệt còn sót vào `if (channel instanceof EmailChannel)` trong `UrgentAlert`.

## 8. Di chuyển caller mà không làm gián đoạn hệ thống

Một refactor lớn có thể được chia thành các bước nhỏ để giữ hệ thống hoạt động trong quá trình chuyển đổi.

1. **Ghi nhận hành vi hiện tại:** viết characterization tests cho từng lớp cũ, bao gồm payload, thứ tự gọi gateway, lỗi và dữ liệu được lưu.
2. **Tạo hợp đồng implementation:** định nghĩa `DeliveryChannel` và mô hình `AlertMessage` mà không thay caller cũ.
3. **Tạo concrete implementor:** triển khai email và SMS bằng cách tái sử dụng gateway hiện có.
4. **Tạo abstraction mới:** chuyển logic mức cảnh báo vào `UrgentAlert` và `RoutineAlert`.
5. **Lập bảng ánh xạ:** ghi rõ lớp cũ nào trở thành cặp đối tượng nào; kiểm tra các tổ hợp thực tế được hỗ trợ.
6. **Chuyển một nhóm caller:** thay `new UrgentEmailAlert(...)` bằng `new UrgentAlert(emailChannel)` và chạy lại characterization tests.
7. **Giữ API tương thích tạm thời nếu cần:** dùng facade hoặc factory để chuyển cách khởi tạo cũ sang cặp đối tượng mới trong giai đoạn migration.
8. **Chuyển hết caller:** tìm các tham chiếu đến lớp cũ, constructor cũ, `instanceof` và serialization phụ thuộc tên lớp.
9. **Đánh dấu lớp cũ ngừng sử dụng:** chỉ xóa khi không còn caller, dữ liệu lưu trữ cũ đã được xử lý và các kiểm thử xác nhận hành vi tương đương.

### Dùng facade tạm thời

Nếu nhiều module vẫn gọi API cũ, có thể giữ một lớp facade mỏng để ủy quyền đến abstraction mới trong thời gian chuyển đổi:

```java
@Deprecated
final class UrgentEmailAlertFacade {
    private final Alert delegate;

    UrgentEmailAlertFacade(EmailGateway gateway) {
        DeliveryChannel channel = new EmailChannel(gateway);
        this.delegate = new UrgentAlert(channel);
    }

    public void sendTo(String recipient, String body) {
        delegate.sendTo(recipient, body);
    }
}
```

Facade giữ điểm gọi cũ trong một thời gian, nhưng logic nghiệp vụ và gửi thông điệp đã nằm trong cấu trúc mới. Khi caller được cập nhật hết, có thể xóa facade theo kế hoạch deprecation.

Không nên giữ facade vĩnh viễn nếu nó tái tạo lại toàn bộ cây lớp kết hợp. Mục tiêu của facade là giảm rủi ro chuyển đổi, không trở thành một tầng trừu tượng thứ hai.

## 9. Giữ nguyên hành vi quan sát được

Một refactor an toàn phải giữ các hành vi mà client hoặc hệ thống bên ngoài phụ thuộc, trừ khi có thay đổi sản phẩm được phê duyệt riêng.

| Hành vi cũ | Cách xác minh sau refactor |
|---|---|
| Subject của cảnh báo khẩn cấp có tiền tố `[KHẨN]` | Kiểm tra `AlertMessage.subject()` trước khi giao cho channel. |
| SMS ghép subject vào nội dung | Kiểm tra text truyền đến `SmsGateway`. |
| Mức ưu tiên khẩn cấp cao hơn thông báo thường | Kiểm tra trường `priority` trong payload của mọi channel. |
| Người nhận được chuẩn hóa | Xác định lớp sở hữu quy tắc chuẩn hóa và kiểm tra cả email/SMS. |
| Lỗi gateway được chuyển thành lỗi ứng dụng | Kiểm tra loại lỗi và nguyên nhân gốc được giữ lại. |
| Lệnh gửi chỉ được thực hiện một lần | Kiểm tra số lần gọi gateway, retry và idempotency. |

Đặc biệt chú ý các hành vi ngầm như thứ tự gửi, log, metric, correlation ID, retry và xử lý dữ liệu nhạy cảm. Việc chuyển code sang lớp mới có thể vô tình thay đổi thứ tự hoặc bỏ qua một interceptor đang được cấu hình ở lớp cũ.

## 10. Kiểm thử bản đồ refactor

Hãy dùng cả kiểm thử từng phía và kiểm thử từng cặp được ánh xạ.

### Characterization tests trước khi refactor

Với mỗi lớp cũ, ghi lại:

- Subject và body cuối cùng.
- Recipient hoặc địa chỉ đích.
- Priority, header hoặc metadata.
- Số lần gọi gateway và thứ tự gọi.
- Hành vi khi gateway ném lỗi hoặc timeout.

Các kiểm thử này tạo mốc so sánh để biết refactor có làm thay đổi hành vi hay không.

### Kiểm thử hợp đồng implementor

Chạy cùng một bộ kiểm thử cho mọi `DeliveryChannel` để xác nhận:

- Chấp nhận một `AlertMessage` hợp lệ.
- Chuyển đúng recipient và nội dung theo đặc tả kênh.
- Báo lỗi theo hợp đồng đã công bố.
- Không để lộ exception hoặc kiểu dữ liệu riêng của SDK ra abstraction.

### Kiểm thử ma trận tổ hợp

| Tổ hợp | Kiểm thử cần có |
|---|---|
| `UrgentAlert` + `EmailChannel` | Subject khẩn cấp, priority cao, email gateway nhận đúng payload. |
| `UrgentAlert` + `SmsChannel` | Nội dung SMS có subject phù hợp, priority cao. |
| `RoutineAlert` + `EmailChannel` | Subject thường và priority thường. |
| `RoutineAlert` + `SmsChannel` | Nội dung SMS thường, không có tiền tố khẩn cấp. |

Nếu có tổ hợp bị cấm theo yêu cầu, kiểm thử phải xác nhận factory hoặc lớp cấu hình từ chối tổ hợp đó. Bridge cho phép ghép các chiều, còn quy tắc sản phẩm quyết định tổ hợp nào được sử dụng.

## 11. Các lỗi refactor thường gặp

- **Chỉ đổi tên lớp:** chuyển `UrgentEmailAlert` thành `UrgentAlert` nhưng vẫn để nó gọi trực tiếp email SDK thì implementation chưa được tách.
- **Chuyển sai trách nhiệm:** đưa tiền tố `[KHẨN]` vào `EmailChannel`, khiến SMS không thể dùng cùng quy tắc nghiệp vụ.
- **Đưa API nhà cung cấp vào abstraction:** nếu `Alert` nhận `MimeMessage` hoặc `SmsRequest`, abstraction vẫn phụ thuộc công nghệ cụ thể.
- **Làm mất dữ liệu riêng của lớp cũ:** xóa `incidentId`, template hoặc priority mà không xác định nơi sở hữu mới.
- **Cho phép tổ hợp không hợp lệ:** tạo mọi cặp theo tích hai nhóm dù nghiệp vụ hoặc khả năng kỹ thuật không cho phép.
- **Dùng `instanceof` để khôi phục hành vi cũ:** các nhánh kiểm tra `EmailChannel` trong `UrgentAlert` làm hai chiều ghép chặt trở lại.
- **Xóa lớp cũ quá sớm:** caller, dữ liệu lưu trữ hoặc tích hợp bên ngoài có thể vẫn phụ thuộc tên và kiểu cũ.
- **Không kiểm tra hành vi phụ:** retry, log, metric, thứ tự gửi hoặc mapping lỗi có thể bị thay đổi trong lúc chuyển code.

## 12. Quy trình lập bản đồ cho một cây kế thừa khác

Khi áp dụng phương pháp này ngoài ví dụ cảnh báo, hãy làm theo thứ tự:

1. Vẽ cây kế thừa hiện tại và liệt kê mọi lớp cụ thể đang được sử dụng.
2. Với từng lớp, ghi các trường, constructor, phương thức và hành vi quan sát được.
3. Gom các khác biệt theo lý do thay đổi, không theo tên lớp.
4. Xác định chiều abstraction, chiều implementation và hợp đồng chung giữa chúng.
5. Tạo bảng ánh xạ mỗi lớp cũ thành một cặp đối tượng mới.
6. Đánh dấu dữ liệu/hành vi không thể ánh xạ trực tiếp và quyết định nơi sở hữu mới.
7. Viết characterization tests và contract tests trước khi xóa code cũ.
8. Chuyển caller theo từng nhóm, dùng facade/factory tạm thời nếu cần.
9. Kiểm tra các tổ hợp hợp lệ, loại bỏ nhánh phụ thuộc cụ thể và chỉ xóa lớp cũ sau khi migration hoàn tất.

## 13. Tự kiểm tra

**Tình huống A:** Một hệ thống có `UrgentEmailAlert`, `UrgentSmsAlert`, `RoutineEmailAlert` và `RoutineSmsAlert`. Hai chiều biến thể là gì?

**Gợi ý trả lời:** Mức cảnh báo là chiều abstraction; kênh gửi là chiều implementation. Cần chuyển quy tắc khẩn cấp/thường vào các refined abstraction và chi tiết email/SMS vào concrete implementor.

**Tình huống B:** Lớp `UrgentSmsAlert` cũ thêm tiền tố `[KHẨN]` vào nội dung SMS trước khi gọi gateway. Sau refactor, phần nào sở hữu tiền tố đó?

**Gợi ý trả lời:** Đây là quy tắc nghiệp vụ của `UrgentAlert`. `SmsChannel` chỉ quyết định cách biểu diễn subject và body trong SMS payload.

**Tình huống C:** Một lớp cũ có constructor nhận `smtpHost`, `apiKey` và `incidentId`. Có nên đưa cả ba tham số vào constructor `UrgentAlert` không?

**Gợi ý trả lời:** Không. `smtpHost` và `apiKey` là cấu hình của email implementation; `incidentId` là ngữ cảnh nghiệp vụ và nên nằm trong abstraction hoặc mô hình cảnh báo trung lập.

**Tình huống D:** Có thể xóa ngay các lớp cũ sau khi tạo xong `UrgentAlert` và `EmailChannel` không?

**Gợi ý trả lời:** Chỉ khi không còn caller, dữ liệu lưu trữ và tích hợp phụ thuộc lớp cũ, đồng thời các characterization tests xác nhận hành vi tương đương. Nếu chưa, giữ facade tương thích trong thời gian migration.

Lập bản đồ trước khi sửa giúp mỗi lớp cũ có một đích đến rõ ràng. Khi nghiệp vụ được đặt ở abstraction, công nghệ được đặt ở implementation và caller được chuyển theo từng cặp đã xác minh, cây kế thừa kết hợp có thể được thay bằng Bridge mà vẫn giữ được hành vi mà hệ thống đang dựa vào.
