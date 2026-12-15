# Lắng nghe khó khăn khi viết kiểm thử để nhận diện vấn đề thiết kế

Trong Test-Driven Development (TDD), kiểm thử vừa xác nhận hành vi vừa cho thấy mã được tổ chức có dễ sử dụng và thay đổi hay không. Khi một kiểm thử nhỏ trở nên khó viết, khó cô lập hoặc cần quá nhiều chuẩn bị, đó có thể là tín hiệu thiết kế đang có vấn đề. Người phát triển nên quan sát chính xác điều gì gây khó khăn, tìm nguyên nhân rồi cải thiện thiết kế qua chu trình Red–Green–Refactor.

Khó viết kiểm thử không tự động chứng minh mã có thiết kế kém. Một bài kiểm thử có thể khó chạy vì môi trường thiếu dịch vụ, cấu hình sai hoặc yêu cầu chưa rõ. Mục tiêu là dùng trở ngại khi kiểm thử như dữ kiện để đặt câu hỏi về cấu trúc phần mềm, thay vì xem mọi trở ngại là lý do phải thêm interface hoặc mock.

## 1. Vì sao kiểm thử phản ánh chất lượng thiết kế?

Hãy xem một kiểm thử như một người sử dụng thành phần phần mềm. Nó cần tạo đầu vào, gọi hành vi công khai và quan sát kết quả. Nếu để làm được việc đó phải khởi tạo cả một hệ thống lớn, biết quá nhiều chi tiết nội bộ hoặc phụ thuộc vào trạng thái bên ngoài khó kiểm soát, cách sử dụng thành phần ấy có thể đang quá phức tạp.

Một thiết kế dễ kiểm thử thường có những đặc điểm sau:

- **Trách nhiệm rõ ràng:** một thành phần tập trung vào một nhóm hành vi có liên quan; quy tắc nghiệp vụ không bị trộn lẫn với truy cập cơ sở dữ liệu, gửi email hay giao tiếp mạng.
- **Phụ thuộc được thể hiện rõ:** thành phần nhận những dịch vụ nó cần qua hàm tạo hoặc tham số, thay vì tự tạo và che giấu mọi phụ thuộc bên trong.
- **Hành vi có thể quan sát:** người gọi kiểm tra được kết quả hoặc tác động có ý nghĩa thông qua giao diện công khai.
- **Trạng thái và thời gian có thể kiểm soát:** kiểm thử có thể cung cấp dữ liệu, thời điểm và phản hồi xác định để chạy lặp lại.
- **Các thành phần có ranh giới phù hợp:** có thể kiểm tra logic nhỏ độc lập, đồng thời vẫn có kiểm thử tích hợp để xác nhận các thành phần phối hợp đúng.

Những đặc điểm này giúp kiểm thử nhanh, dễ đọc và ít phụ thuộc vào chi tiết cài đặt. Chúng cũng giúp mã dễ bảo trì khi yêu cầu thay đổi.

## 2. Đọc các dấu hiệu xuất hiện khi viết kiểm thử

| Khó khăn quan sát được | Vấn đề thiết kế có thể có | Hướng điều tra và cải thiện |
|---|---|---|
| Phải khởi tạo nhiều đối tượng không liên quan chỉ để gọi một hành vi | Thành phần có quá nhiều trách nhiệm hoặc phụ thuộc quá rộng | Xem lại trách nhiệm; tách phần điều phối khỏi quy tắc nghiệp vụ; giảm số phụ thuộc thực sự cần thiết |
| Kiểm thử phải tạo kết nối mạng, cơ sở dữ liệu hoặc gửi email thật | Thành phần tự tạo phụ thuộc hạ tầng hoặc trộn logic nghiệp vụ với tác dụng phụ | Đưa phụ thuộc qua giao diện; dùng fake hoặc stub trong kiểm thử đơn vị; kiểm tra adapter bằng kiểm thử tích hợp |
| Không thể kiểm soát ngày giờ, số ngẫu nhiên hoặc mã định danh | Có phụ thuộc ẩn vào đồng hồ hoặc nguồn ngẫu nhiên toàn cục | Truyền `Clock`, nguồn sinh số hoặc bộ tạo mã vào thành phần để kiểm soát trong kiểm thử |
| Một kiểm thử phải mock nhiều đối tượng và xác minh chuỗi lời gọi dài | Các thành phần có thể đang gắn chặt với nhau hoặc kiểm thử đang phụ thuộc vào cách triển khai nội bộ | Kiểm tra xem có thể gom trách nhiệm liên quan, đơn giản hóa giao diện hoặc xác minh kết quả quan sát được hay không |
| Kiểm thử chỉ chạy được sau một kiểm thử khác hoặc phụ thuộc thứ tự chạy | Có trạng thái dùng chung, biến static có thể thay đổi hoặc dữ liệu kiểm thử chưa được cô lập | Tạo trạng thái mới cho mỗi kiểm thử; dọn tài nguyên; giảm trạng thái toàn cục và tác dụng phụ |
| Phải dùng reflection hoặc gọi phương thức private để kiểm tra | Hành vi cần thiết có thể chưa được thể hiện qua giao diện công khai, hoặc một lớp đang ôm quá nhiều logic | Kiểm thử hành vi công khai; cân nhắc tách một trách nhiệm có ý nghĩa thành thành phần riêng nếu logic đó thực sự cần được kiểm tra độc lập |
| Kiểm thử rất dài, chậm hoặc thường xuyên chập chờn | Kiểm thử có thể đang bao gồm quá nhiều lớp, phụ thuộc môi trường hoặc dùng dữ liệu không xác định | Tách kiểm thử đơn vị và tích hợp; kiểm soát phụ thuộc; xác định nguyên nhân gây chậm hoặc không ổn định |

Đây là các giả thuyết để điều tra, không phải quy tắc máy móc. Chẳng hạn, một dịch vụ nghiệp vụ cần truy vấn cơ sở dữ liệu trong luồng thực tế là điều bình thường. Vấn đề xuất hiện khi mọi kiểm thử nhỏ đều buộc phải khởi động cơ sở dữ liệu thật, trong khi điều cần xác minh chỉ là một quy tắc tính toán.

## 3. Ví dụ: phụ thuộc ẩn làm kiểm thử khó kiểm soát

Giả sử ứng dụng gửi lời nhắc cho những mục đến hạn trong ngày. Một cách triển khai ban đầu có thể tự đọc ngày hiện tại, tự truy vấn kho dữ liệu và tự tạo bộ gửi email:

```java
import java.time.LocalDate;
import java.util.List;

final class ReminderService {
    void sendDueReminders() {
        LocalDate today = LocalDate.now();
        List<Reminder> reminders = JdbcReminderRepository.loadDue(today);
        SmtpReminderSender sender = new SmtpReminderSender();

        for (Reminder reminder : reminders) {
            sender.send(reminder);
        }
    }
}
```

Khi viết kiểm thử cho lớp này, người phát triển gặp ba trở ngại: không dễ cố định ngày hiện tại, phải có cơ sở dữ liệu với dữ liệu phù hợp và có nguy cơ gửi email thật. Nếu chỉ muốn xác minh dịch vụ chọn đúng ngày và gửi các lời nhắc được cung cấp, những phụ thuộc đó làm kiểm thử phức tạp hơn mức cần thiết.

Có thể làm rõ các ranh giới bằng cách đưa kho lời nhắc, bộ gửi và đồng hồ vào hàm tạo:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.List;

interface ReminderRepository {
    List<Reminder> findDueOn(LocalDate date);
}

interface ReminderSender {
    void send(Reminder reminder);
}

final class ReminderService {
    private final ReminderRepository repository;
    private final ReminderSender sender;
    private final Clock clock;

    ReminderService(
            ReminderRepository repository,
            ReminderSender sender,
            Clock clock) {
        this.repository = repository;
        this.sender = sender;
        this.clock = clock;
    }

    void sendDueReminders() {
        LocalDate today = LocalDate.now(clock);
        for (Reminder reminder : repository.findDueOn(today)) {
            sender.send(reminder);
        }
    }
}
```

Kiểm thử có thể dùng một fake repository lưu ngày được yêu cầu và trả về danh sách mẫu; bộ gửi được thay bằng lambda thu thập những lời nhắc đã gửi. Đồng hồ cố định giúp kết quả không phụ thuộc ngày chạy kiểm thử:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class ReminderServiceTest {
    @Test
    void sendsRemindersDueOnTheCurrentDate() {
        LocalDate today = LocalDate.of(2026, 12, 15);
        Reminder reminder = new Reminder("reminder-1");
        FakeReminderRepository repository =
                new FakeReminderRepository(List.of(reminder));
        List<Reminder> sent = new ArrayList<>();
        Clock clock = Clock.fixed(
                today.atStartOfDay().toInstant(ZoneOffset.UTC),
                ZoneOffset.UTC);

        ReminderService service =
                new ReminderService(repository, sent::add, clock);

        service.sendDueReminders();

        assertEquals(today, repository.requestedDate);
        assertEquals(List.of(reminder), sent);
    }
}

record Reminder(String id) {}

final class FakeReminderRepository implements ReminderRepository {
    private final List<Reminder> reminders;
    LocalDate requestedDate;

    FakeReminderRepository(List<Reminder> reminders) {
        this.reminders = reminders;
    }

    @Override
    public List<Reminder> findDueOn(LocalDate date) {
        requestedDate = date;
        return reminders;
    }
}
```

Trong ví dụ, fake repository mô phỏng ranh giới lưu trữ bằng dữ liệu trong bộ nhớ; lambda đóng vai trò test double ghi nhận lời nhắc được gửi. Kiểm thử không cần biết cách JDBC truy vấn hay SMTP truyền email. Những adapter thật vẫn cần được kiểm tra bằng kiểm thử tích hợp phù hợp để xác nhận truy vấn và việc gửi hoạt động đúng.

Việc đưa `Clock` vào cũng làm rõ rằng thời gian là một đầu vào của hành vi. Trong ứng dụng, có thể truyền `Clock.systemDefaultZone()`; trong kiểm thử, truyền `Clock.fixed(...)`. Nếu chỉ dùng `LocalDate.now()` trực tiếp ở nhiều nơi, thời gian trở thành phụ thuộc ẩn và kiểm thử có thể thay đổi kết quả theo ngày chạy.

## 4. Phân biệt vấn đề thiết kế với vấn đề của kiểm thử

Trước khi sửa mã sản phẩm, hãy xác định trở ngại đến từ đâu:

1. **Yêu cầu chưa rõ:** chưa biết kết quả đúng trong một trường hợp biên hoặc khi có lỗi. Cần làm rõ quy tắc và viết ví dụ hành vi trước khi quyết định thiết kế.
2. **Thiết lập kiểm thử chưa tốt:** dữ liệu dùng chung, fixture quá lớn hoặc cấu hình JUnit chưa đúng. Có thể cải thiện cách tổ chức test mà không cần thay đổi mã sản phẩm.
3. **Môi trường tích hợp:** kiểm thử cần cơ sở dữ liệu, hàng đợi hoặc dịch vụ bên ngoài. Đây có thể là kiểm thử tích hợp hợp lệ; hãy kiểm soát môi trường và giữ nhóm kiểm thử này riêng với vòng phản hồi đơn vị nhanh.
4. **Thiết kế khó cô lập:** lớp tự tạo phụ thuộc, có nhiều trách nhiệm hoặc dựa vào trạng thái toàn cục. Đây là lúc xem xét thay đổi ranh giới và cách truyền phụ thuộc.
5. **Kiểm thử quá sát chi tiết nội bộ:** kiểm thử thất bại mỗi khi đổi tên phương thức hoặc chuyển một bước triển khai dù hành vi không đổi. Hãy chuyển trọng tâm sang đầu vào, kết quả và tác động quan sát được.

Không phải mọi lớp đều cần interface riêng, cũng không phải mọi phụ thuộc đều phải mock. Một fake nhỏ có thể phù hợp hơn mock phức tạp; với logic thuần túy, truyền đầu vào và kiểm tra đầu ra thường đã đủ. Chỉ tạo điểm mở rộng khi có ranh giới thực tế cần thay thế hoặc kiểm soát.

## 5. Biến khó khăn thành một vòng cải tiến thiết kế

Khi gặp trở ngại trong lúc viết kiểm thử, hãy thực hiện một vòng điều tra ngắn:

1. **Mô tả hành vi:** viết điều kiện và kết quả mong đợi bằng ngôn ngữ nghiệp vụ. Chọn một trường hợp nhỏ, kể cả trường hợp biên quan trọng.
2. **Thử kiểm thử qua giao diện đang có:** tạo đối tượng, gọi hành vi và quan sát kết quả. Ghi lại bước nào khiến kiểm thử trở nên khó khăn.
3. **Đặt tên cho trở ngại:** ví dụ, phụ thuộc bị che giấu, trạng thái dùng chung, trách nhiệm chồng chéo, thời gian không kiểm soát được hoặc kết quả không quan sát được.
4. **Kiểm tra giả thuyết:** xác định đó là vấn đề của thiết kế, của test fixture, của môi trường hay do yêu cầu chưa rõ. Chỉ thay đổi mã khi đã có lý do cụ thể.
5. **Refactor với phạm vi nhỏ:** đưa phụ thuộc vào qua hàm tạo, tách một trách nhiệm, làm rõ giao diện hoặc loại bỏ trạng thái toàn cục. Giữ nguyên hành vi đang có.
6. **Chạy lại kiểm thử:** xác nhận kiểm thử mới và các kiểm thử liên quan vẫn xanh. Sau đó tiếp tục với hành vi tiếp theo.

Trong TDD, các bước này gắn với Red–Green–Refactor. Red giúp bộc lộ hành vi và cách sử dụng thành phần; Green đưa hệ thống về trạng thái hoạt động với thay đổi nhỏ; Refactor là thời điểm xử lý tín hiệu thiết kế đã quan sát được. Nếu kiểm thử mới không thất bại vì đúng lý do, hãy sửa kiểm thử hoặc môi trường trước khi kết luận mã sản phẩm có lỗi.

## 6. Những sai lầm cần tránh

- **Mock mọi thứ:** thay thế mọi đối tượng bằng mock có thể khiến kiểm thử phản ánh chuỗi lời gọi nội bộ thay vì hành vi. Hãy chọn fake, stub hoặc mock theo mục đích; ưu tiên dữ liệu thật trong bộ nhớ cho logic đơn giản.
- **Tách lớp chỉ để kiểm thử:** thêm nhiều interface và lớp trung gian không có ranh giới trách nhiệm rõ ràng có thể làm hệ thống khó hiểu hơn. Mỗi thay đổi cấu trúc nên giải quyết một vấn đề đã quan sát.
- **Loại bỏ kiểm thử tích hợp:** test double giúp kiểm soát kiểm thử đơn vị, nhưng không xác nhận adapter thật giao tiếp đúng với cơ sở dữ liệu hoặc dịch vụ bên ngoài. Hai loại kiểm thử bổ sung cho nhau.
- **Kiểm thử chi tiết triển khai:** kiểm tra phương thức private, thứ tự gọi nội bộ hoặc trường dữ liệu tạm thời khiến Refactor trở nên rủi ro. Hãy kiểm tra hợp đồng có ý nghĩa với người gọi.
- **Bỏ qua độ khó vì đã có độ bao phủ:** tỷ lệ dòng được thực thi cao không nói lên kiểm thử có dễ hiểu, ổn định hay phản ánh đúng yêu cầu không. Chất lượng thiết kế còn thể hiện ở chi phí thay đổi và khả năng cô lập hành vi.

## 7. Câu hỏi tự đánh giá

Khi một kiểm thử khó viết, hãy tự hỏi:

- Tôi có phải tạo nhiều đối tượng hoặc dữ liệu không liên quan để kiểm tra một hành vi nhỏ không?
- Thành phần có tự đọc thời gian, tạo kết nối hoặc gọi dịch vụ bên ngoài mà tôi không thể kiểm soát không?
- Tôi đang xác minh hành vi người dùng quan tâm hay đang phụ thuộc vào thứ tự lời gọi và cấu trúc nội bộ?
- Kiểm thử có chạy độc lập, lặp lại được và không phụ thuộc thứ tự không?
- Trở ngại nằm ở thiết kế sản phẩm, cách viết kiểm thử, môi trường hay yêu cầu chưa rõ?
- Một thay đổi nhỏ nào có thể làm ranh giới rõ hơn mà vẫn giữ nguyên hành vi?

Hãy xem mỗi khó khăn khi kiểm thử là một tín hiệu cần được diễn giải. Khi biết phân biệt nguyên nhân và cải thiện đúng chỗ, kiểm thử trở thành công cụ giúp thiết kế phần mềm rõ trách nhiệm, kiểm soát phụ thuộc tốt hơn và thay đổi an toàn hơn.
