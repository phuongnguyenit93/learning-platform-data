# Viết kiểm thử đặc trưng để ghi nhận hành vi của mã Java hiện tại

## Vì sao cần kiểm thử trước khi refactor?

Refactor là thay đổi cấu trúc bên trong mà vẫn giữ hành vi quan sát được của chương trình. Khi chuyển một hệ thống Java sang Bridge, ta có thể tách một lớp lớn thành Abstraction, Implementor và nhiều Concrete Implementor. Việc di chuyển phương thức, thay quan hệ kế thừa bằng composition hoặc chia interface đều có thể vô tình làm thay đổi đầu ra, thứ tự lời gọi, quy tắc lỗi hay tác dụng phụ.

Với mã cũ ít tài liệu hoặc có nhiều client đang sử dụng, không phải lúc nào ta cũng biết đầy đủ hành vi mà hệ thống đã cung cấp. **Kiểm thử đặc trưng (characterization test)** giúp ghi nhận hành vi hiện tại bằng cách gọi chương trình và kiểm tra kết quả quan sát được. Những kiểm thử này tạo một mốc an toàn trước khi thay đổi cấu trúc.

Điểm quan trọng là kiểm thử đặc trưng trả lời câu hỏi *mã hiện tại đang làm gì?* Nó không tự quyết định hành vi đó có phải thiết kế tốt nhất hay không. Nếu mã cũ có một quy tắc kỳ lạ nhưng client đang dựa vào nó, hãy ghi nhận trước, rồi quyết định riêng xem có nên thay đổi hành vi trong một công việc khác hay không.

## Phân biệt hành vi quan sát được với cấu trúc nội bộ

Một kiểm thử hữu ích tập trung vào những gì client hoặc hệ thống bên ngoài có thể quan sát:

- Giá trị trả về hoặc ngoại lệ được ném ra.
- Nội dung được gửi đến gateway, tệp, cơ sở dữ liệu hoặc thiết bị.
- Số lần và thứ tự các lời gọi có ý nghĩa.
- Trạng thái thay đổi sau khi thao tác hoàn tất.
- Quy tắc xác thực, giới hạn dữ liệu và cách xử lý trường hợp biên.

Tránh kiểm thử những chi tiết chỉ tồn tại để phục vụ cấu trúc hiện tại, chẳng hạn tên lớp con, tên trường private, thứ tự gọi các phương thức private hoặc số lượng lớp trong package. Những chi tiết đó có thể thay đổi khi refactor sang Bridge mà không làm thay đổi hành vi.

| Nên ghi nhận | Không nên khóa chặt nếu không phải cam kết công khai |
|---|---|
| Email thực sự nhận được người nhận, tiêu đề và nội dung nào. | `UrgentEmailNotification` gọi một phương thức private tên `formatSubject`. |
| SMS được gửi bao nhiêu lần và nội dung chính xác là gì. | Lớp gửi SMS có bao nhiêu trường private. |
| Gateway lỗi thì ngoại lệ nào truyền đến caller. | Mã gọi gateway nằm trong lớp cha hay lớp con. |
| Một thao tác thành công làm trạng thái thiết bị thay đổi thế nào. | Có bao nhiêu lớp kế thừa trong sơ đồ cũ. |

Kiểm thử đặc trưng có thể ghi nhận cả hành vi tốt lẫn hành vi đáng ngờ. Đừng vội sửa một hành vi chỉ vì nó trông không đẹp trong lúc đang thiết lập mốc refactor; nếu muốn thay đổi nó, hãy nêu rõ đó là thay đổi chức năng và điều chỉnh kiểm thử có chủ đích.

## Ví dụ: hệ thống thông báo có nhiều lớp tổ hợp

Giả sử mã Java hiện tại có hai chiều biến thể: loại thông báo (`Normal`, `Urgent`) và kênh gửi (`Email`, `SMS`). Các lớp kết hợp đã được tạo riêng cho từng tổ hợp. Quy tắc hiện tại là:

| Lớp hiện tại | Hành vi đang quan sát |
|---|---|
| `NormalEmailNotification` | Gửi email với tiêu đề và nội dung nguyên bản. |
| `UrgentEmailNotification` | Thêm tiền tố `[URGENT] ` vào cả tiêu đề và nội dung email. |
| `NormalSmsNotification` | Gửi SMS với nội dung nguyên bản; tiêu đề không được gửi. |
| `UrgentSmsNotification` | Thêm tiền tố `[URGENT] ` vào nội dung SMS. |

Các lớp có thể lặp logic định dạng, nhưng trước tiên cần ghi nhận chính xác những gì chúng đang gửi. Ta sử dụng gateway interface làm điểm quan sát để không phải gọi dịch vụ email hoặc SMS thật trong unit test.

### Mã hiện tại trước khi refactor

Ví dụ sau gom các kiểu vào `LegacyNotifications.java` để dễ theo dõi. Mỗi lớp tổ hợp ủy quyền đến gateway tương ứng. Đây là cấu trúc cũ mà ta muốn ghi nhận trước khi thay đổi.

```java
import java.util.Objects;

public final class LegacyNotifications {
    private LegacyNotifications() {}

    public interface MailGateway {
        void send(String recipient, String subject, String body);
    }

    public interface SmsGateway {
        void send(String phoneNumber, String text);
    }

    public abstract static class Notification {
        private final String recipient;
        private final String subject;
        private final String body;

        protected Notification(String recipient, String subject, String body) {
            this.recipient = recipient;
            this.subject = subject;
            this.body = body;
        }

        protected final String recipient() { return recipient; }
        protected final String subject() { return subject; }
        protected final String body() { return body; }

        public abstract void send();
    }

    public static final class NormalEmailNotification extends Notification {
        private final MailGateway mail;

        public NormalEmailNotification(String to, String subject, String body,
                                        MailGateway mail) {
            super(to, subject, body);
            this.mail = Objects.requireNonNull(mail, "mail");
        }

        @Override
        public void send() {
            mail.send(recipient(), subject(), body());
        }
    }

    public static final class UrgentEmailNotification extends Notification {
        private final MailGateway mail;

        public UrgentEmailNotification(String to, String subject, String body,
                                       MailGateway mail) {
            super(to, subject, body);
            this.mail = Objects.requireNonNull(mail, "mail");
        }

        @Override
        public void send() {
            mail.send(recipient(), "[URGENT] " + subject(),
                    "[URGENT] " + body());
        }
    }

    public static final class NormalSmsNotification extends Notification {
        private final SmsGateway sms;

        public NormalSmsNotification(String phone, String subject, String body,
                                     SmsGateway sms) {
            super(phone, subject, body);
            this.sms = Objects.requireNonNull(sms, "sms");
        }

        @Override
        public void send() {
            // Hành vi hiện tại: SMS không sử dụng subject.
            sms.send(recipient(), body());
        }
    }

    public static final class UrgentSmsNotification extends Notification {
        private final SmsGateway sms;

        public UrgentSmsNotification(String phone, String subject, String body,
                                     SmsGateway sms) {
            super(phone, subject, body);
            this.sms = Objects.requireNonNull(sms, "sms");
        }

        @Override
        public void send() {
            sms.send(recipient(), "[URGENT] " + body());
        }
    }
}
```

Ở cấu trúc này, các gateway được truyền vào constructor. Đó là một điểm thay thế phụ thuộc có ích cho kiểm thử: ta có thể dùng gateway giả để ghi nhận lời gọi. Nếu mã thực tế đang tự tạo gateway bên trong lớp, có thể cần tạo một seam nhỏ như constructor injection hoặc một factory để thay thế phụ thuộc. Thực hiện thay đổi nhỏ đó trước, chạy lại chương trình để xác nhận hành vi chưa đổi, rồi mới ghi nhận các trường hợp.

## Tạo recording fake để quan sát lời gọi

Một fake ghi lại tham số và số lần gọi là đủ cho ví dụ này. Nó không cần mô phỏng toàn bộ dịch vụ email hoặc SMS; nhiệm vụ của nó là cho kiểm thử biết chương trình đã yêu cầu gửi gì.

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingMailGateway implements LegacyNotifications.MailGateway {
    static final class MailCall {
        final String recipient;
        final String subject;
        final String body;

        MailCall(String recipient, String subject, String body) {
            this.recipient = recipient;
            this.subject = subject;
            this.body = body;
        }
    }

    final List<MailCall> calls = new ArrayList<>();

    @Override
    public void send(String recipient, String subject, String body) {
        calls.add(new MailCall(recipient, subject, body));
    }
}

final class RecordingSmsGateway implements LegacyNotifications.SmsGateway {
    static final class SmsCall {
        final String phoneNumber;
        final String text;

        SmsCall(String phoneNumber, String text) {
            this.phoneNumber = phoneNumber;
            this.text = text;
        }
    }

    final List<SmsCall> calls = new ArrayList<>();

    @Override
    public void send(String phoneNumber, String text) {
        calls.add(new SmsCall(phoneNumber, text));
    }
}
```

Fake giữ lại từng lời gọi thay vì chỉ giữ lời gọi cuối cùng. Nhờ đó, kiểm thử có thể phát hiện gửi trùng, gửi thiếu hoặc thay đổi thứ tự. Nếu hệ thống có nhiều gateway, hãy ghi nhận riêng từng loại tác dụng phụ để biết một yêu cầu đã đi đến đâu.

## Viết characterization tests bằng JUnit 5

Các bài kiểm thử dưới đây mô tả đúng bốn hành vi trong bảng. Mỗi bài tạo một gateway giả, gọi API công khai `send()` và kiểm tra lời gọi được ghi nhận.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class NotificationCharacterizationTest {
    @Test
    void normalEmailForwardsOriginalFieldsOnce() {
        RecordingMailGateway mail = new RecordingMailGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.NormalEmailNotification(
                        "ops@example.com", "Daily report", "All systems ready", mail);

        notification.send();

        assertEquals(1, mail.calls.size());
        RecordingMailGateway.MailCall call = mail.calls.get(0);
        assertEquals("ops@example.com", call.recipient);
        assertEquals("Daily report", call.subject);
        assertEquals("All systems ready", call.body);
    }

    @Test
    void urgentEmailPrefixesSubjectAndBody() {
        RecordingMailGateway mail = new RecordingMailGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.UrgentEmailNotification(
                        "oncall@example.com", "Service down", "Check node 3", mail);

        notification.send();

        assertEquals(1, mail.calls.size());
        RecordingMailGateway.MailCall call = mail.calls.get(0);
        assertEquals("oncall@example.com", call.recipient);
        assertEquals("[URGENT] Service down", call.subject);
        assertEquals("[URGENT] Check node 3", call.body);
    }

    @Test
    void normalSmsSendsBodyAndDoesNotSendSubject() {
        RecordingSmsGateway sms = new RecordingSmsGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.NormalSmsNotification(
                        "+84900000000", "Ignored title", "Meeting at 9", sms);

        notification.send();

        assertEquals(1, sms.calls.size());
        RecordingSmsGateway.SmsCall call = sms.calls.get(0);
        assertEquals("+84900000000", call.phoneNumber);
        assertEquals("Meeting at 9", call.text);
    }

    @Test
    void urgentSmsPrefixesOnlyTheMessageBody() {
        RecordingSmsGateway sms = new RecordingSmsGateway();
        LegacyNotifications.Notification notification =
                new LegacyNotifications.UrgentSmsNotification(
                        "+84900000000", "Ignored title", "Evacuate now", sms);

        notification.send();

        assertEquals(1, sms.calls.size());
        RecordingSmsGateway.SmsCall call = sms.calls.get(0);
        assertEquals("+84900000000", call.phoneNumber);
        assertEquals("[URGENT] Evacuate now", call.text);
    }

    @Test
    void gatewayExceptionIsPropagatedWithoutRetry() {
        final int[] calls = {0};
        LegacyNotifications.MailGateway failingMail = (to, subject, body) -> {
            calls[0]++;
            throw new IllegalStateException("SMTP unavailable");
        };
        LegacyNotifications.Notification notification =
                new LegacyNotifications.NormalEmailNotification(
                        "ops@example.com", "Report", "Body", failingMail);

        IllegalStateException error = assertThrows(
                IllegalStateException.class, notification::send);

        assertEquals("SMTP unavailable", error.getMessage());
        assertEquals(1, calls[0]);
    }
}
```

Các kiểm thử này ghi nhận một số chi tiết dễ bị thay đổi ngoài ý muốn khi refactor:

- Email khẩn cấp thêm tiền tố vào cả tiêu đề và nội dung.
- SMS bỏ qua tiêu đề, kể cả khi caller truyền vào.
- SMS khẩn cấp chỉ thêm tiền tố vào phần nội dung được gửi.
- Mỗi lần `send()` gọi gateway đúng một lần.
- Ngoại lệ từ gateway được truyền lên caller; lớp thông báo không tự retry hoặc nuốt lỗi.

Nếu mã thật có hành vi khác, hãy sửa các kỳ vọng theo kết quả đã quan sát từ mã thật. Không sao chép nguyên các giá trị minh họa này nếu chúng không đúng với hệ thống đang refactor.

## Bổ sung trường hợp biên theo rủi ro

Bốn trường hợp thông thường chưa đủ để bảo vệ một luồng gửi thông báo thực tế. Hãy kiểm tra mã hiện tại và bổ sung các trường hợp có thể ảnh hưởng đến client:

| Nhóm trường hợp | Câu hỏi cần quan sát |
|---|---|
| Dữ liệu rỗng hoặc `null` | Constructor hoặc `send()` chấp nhận, từ chối hay ném loại ngoại lệ nào? |
| Chuỗi có khoảng trắng hoặc ký tự Unicode | Nội dung có bị trim, đổi mã hóa hoặc chuẩn hóa không? |
| Nội dung dài | SMS có bị cắt, từ chối hay chia thành nhiều phần? Có giới hạn khác nhau giữa các gateway không? |
| Người nhận không hợp lệ | Lỗi xảy ra trước khi gọi gateway hay do gateway trả về? |
| Gateway lỗi | Ngoại lệ có được truyền nguyên vẹn, bọc lại, retry hay ghi log? |
| Gửi lặp | Hai lần gọi `send()` tạo hai lần gửi hay có cơ chế chống trùng? |
| Thứ tự tác dụng phụ | Có ghi audit trước khi gửi, hay gửi trước rồi mới ghi trạng thái? |
| Trạng thái sau lỗi | Đối tượng có thể gửi lại không; lần gửi thất bại có làm thay đổi trạng thái không? |

Không phải lúc nào cũng cần viết một test cho mọi tổ hợp đầu vào. Ưu tiên những nhánh điều kiện, tác dụng phụ và quy tắc mà client đang phụ thuộc. Với hệ thống có rủi ro cao, dùng coverage để tìm nhánh chưa được kiểm tra, nhưng không xem phần trăm coverage là bằng chứng rằng hành vi đã được ghi nhận đầy đủ.

## Khi mã cũ chưa có điểm tiêm phụ thuộc

Nhiều hệ thống cũ khởi tạo dịch vụ ngay trong phương thức:

```java
public void send() {
    SmtpClient client = new SmtpClient("smtp.example.com");
    client.send(recipient, subject, body);
}
```

Kiểm thử trực tiếp đoạn mã này có thể gọi mạng thật. Trước khi ghi nhận hành vi, hãy tìm một seam nhỏ để thay thế tác dụng phụ:

1. Tạo interface mỏng như `MailGateway` bao quanh API SMTP.
2. Cho lớp hiện tại nhận gateway qua constructor hoặc factory.
3. Trong ứng dụng thật, truyền implementation dùng SMTP như trước.
4. Trong kiểm thử, truyền `RecordingMailGateway` hoặc fake có thể gây lỗi theo kịch bản.
5. Chạy một kiểm thử tích hợp nhỏ để xác nhận adapter SMTP vẫn gửi đúng với cấu hình thật.

Đây là một bước chuẩn bị để có thể kiểm thử; giữ nó nhỏ và không đồng thời thay đổi quy tắc gửi. Nếu việc tạo seam bắt buộc làm thay đổi cấu trúc, hãy ghi lại thay đổi đó và xác nhận đầu ra thực tế vẫn như trước bằng một kiểm tra tích hợp hoặc so sánh với hệ thống đang chạy.

Không nên thay toàn bộ kiến trúc trước khi có kiểm thử. Khi chưa có seam, có thể dùng wrapper quanh thư viện, một factory có thể thay thế hoặc một môi trường thử nghiệm cô lập. Chọn cách ít ảnh hưởng nhất mà vẫn quan sát được hành vi cần ghi nhận.

## Dùng cùng kiểm thử để dẫn đường cho Bridge refactor

Khi các characterization tests đã xanh trên mã cũ, bắt đầu thay đổi cấu trúc từng bước. Ví dụ, có thể tạo một Implementor chung cho kênh gửi:

```java
interface DeliveryChannel {
    void deliver(String recipient, String subject, String body);
}

final class EmailChannel implements DeliveryChannel {
    private final LegacyNotifications.MailGateway mail;

    EmailChannel(LegacyNotifications.MailGateway mail) {
        this.mail = java.util.Objects.requireNonNull(mail);
    }

    @Override
    public void deliver(String recipient, String subject, String body) {
        mail.send(recipient, subject, body);
    }
}

final class SmsChannel implements DeliveryChannel {
    private final LegacyNotifications.SmsGateway sms;

    SmsChannel(LegacyNotifications.SmsGateway sms) {
        this.sms = java.util.Objects.requireNonNull(sms);
    }

    @Override
    public void deliver(String recipient, String subject, String body) {
        // Giữ đúng hành vi cũ: SMS không sử dụng subject.
        sms.send(recipient, body);
    }
}
```

Phía Abstraction có thể biểu diễn loại thông báo và ủy quyền qua `DeliveryChannel`. Ví dụ, `UrgentNotification` định dạng tiêu đề và nội dung theo quy tắc khẩn cấp; `NormalNotification` giữ nguyên dữ liệu. Khi kết hợp `NormalNotification` hoặc `UrgentNotification` với `EmailChannel` hoặc `SmsChannel`, ta có lại bốn hành vi trong bảng ban đầu mà không cần bốn lớp cho từng tổ hợp.

```mermaid
classDiagram
    class Notification {
        -DeliveryChannel channel
        +send()
        #subjectForDelivery()
        #bodyForDelivery()
    }
    class NormalNotification
    class UrgentNotification
    class DeliveryChannel {
        <<interface>>
        +deliver(recipient, subject, body)
    }
    class EmailChannel
    class SmsChannel

    Notification <|-- NormalNotification
    Notification <|-- UrgentNotification
    Notification --> DeliveryChannel : composition
    DeliveryChannel <|.. EmailChannel
    DeliveryChannel <|.. SmsChannel
```

Sau mỗi bước di chuyển một phần hành vi, chạy lại cùng các kiểm thử đặc trưng. Nếu một test thất bại, so sánh lời gọi gateway thực tế với mốc cũ để xác định thay đổi ngoài ý muốn. Đừng sửa test chỉ để làm cho refactor xanh; chỉ cập nhật kỳ vọng khi nhóm đã quyết định thay đổi chức năng và có yêu cầu rõ ràng cho hành vi mới.

## Quy trình thực hành

1. **Đọc đường đi của một yêu cầu.** Theo dõi từ API client gọi đến gateway hoặc tài nguyên bên ngoài.
2. **Liệt kê hành vi quan sát được.** Ghi nhận đầu vào, đầu ra, ngoại lệ, thứ tự và số lần tác dụng phụ.
3. **Tạo seam kiểm thử nếu cần.** Thay phụ thuộc khó kiểm soát bằng interface hoặc wrapper mỏng mà không đổi quy tắc nghiệp vụ.
4. **Viết recording fake.** Lưu các lời gọi để kiểm tra chính xác dữ liệu và số lần gửi.
5. **Viết characterization tests.** Bao phủ các nhánh quan trọng và trường hợp biên đã quan sát.
6. **Chạy trên mã hiện tại.** Xác nhận test xanh và lưu lại kết quả làm mốc trước refactor.
7. **Refactor từng bước nhỏ.** Tách Implementor, đưa composition vào Abstraction, di chuyển từng trách nhiệm và giữ các test hiện có.
8. **Bổ sung kiểm thử cho hành vi mới.** Chỉ làm khi yêu cầu mới đã được xác định; không trộn thay đổi chức năng vào refactor thuần cấu trúc.

## Những lỗi thường gặp khi viết kiểm thử đặc trưng

- **Kiểm thử theo thiết kế mong muốn thay vì hành vi hiện tại:** test đỏ ngay từ đầu vì kỳ vọng chưa phản ánh mã đang chạy.
- **Chỉ kiểm tra tên lớp hoặc phương thức private:** test bị phá vỡ dù client vẫn nhận kết quả như cũ.
- **Dùng dịch vụ thật trong unit test:** test phụ thuộc mạng, thông tin đăng nhập, trạng thái bên ngoài và khó lặp lại.
- **Chỉ kiểm tra lời gọi cuối cùng:** có thể bỏ sót gửi trùng hoặc sai thứ tự; hãy ghi lại toàn bộ danh sách lời gọi khi điều đó có ý nghĩa.
- **Nuốt ngoại lệ trong fake:** test không còn phản ánh cách lỗi truyền đến caller.
- **Sửa kỳ vọng ngay khi test thất bại:** có thể che giấu hồi quy do refactor gây ra.
- **Cố kiểm tra mọi tổ hợp một cách máy móc:** tập trung vào các quy tắc khác nhau, nhánh quan trọng và rủi ro thực tế.
- **Để test trở thành bản sao của implementation:** nếu test lặp lại cùng thuật toán nội bộ thay vì quan sát kết quả, nó có thể xác nhận cùng một lỗi với mã nguồn.

## Ghi nhớ

Trước khi refactor Java sang Bridge, hãy dùng characterization tests để ghi nhận hành vi thực tế của mã cũ tại các ranh giới có thể quan sát. Recording fake giúp kiểm tra dữ liệu, số lần và thứ tự lời gọi mà không cần dịch vụ thật. Giữ các kiểm thử độc lập với tên lớp và cấu trúc kế thừa để có thể chạy lại sau khi thay bằng Abstraction, Implementor và composition. Khi một kiểm thử thất bại, xác định đó là hồi quy hay thay đổi chức năng đã được chủ động chấp nhận trước khi sửa kỳ vọng.
