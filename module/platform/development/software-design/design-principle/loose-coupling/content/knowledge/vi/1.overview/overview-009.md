# Chi phí của lớp trung gian và giới hạn của việc tách rời

**Chương:** Tổng quan  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Trong thiết kế phần mềm, liên kết lỏng giúp giảm tác động dây chuyền khi một thành phần thay đổi. Thành phần sử dụng một hợp đồng cộng tác ổn định thay vì phụ thuộc vào chi tiết triển khai của thành phần khác. Nhờ đó, ta có thể thay thế adapter, đổi thư viện, điều chỉnh cách lưu trữ hoặc kiểm thử một thành phần mà ít phải sửa các thành phần còn lại.

Tuy nhiên, mỗi ranh giới mới đều có chi phí. Một interface, facade, adapter, repository, message broker hay service trung gian đều thêm một nơi để định nghĩa hành vi, truyền dữ liệu, xử lý lỗi và tìm hiểu khi có sự cố. Nếu ranh giới không che giấu một biến động có ý nghĩa, nó chỉ làm đường đi của lời gọi dài hơn.

Bài học này xem xét chi phí đó và giới hạn của việc tách rời. Mục tiêu của thiết kế liên kết lỏng là giảm phụ thuộc không cần thiết trong khi vẫn giữ hợp đồng rõ ràng; mục tiêu không phải tạo ra nhiều lớp nhất có thể.

## 1. Tách rời không có nghĩa là không còn phụ thuộc

Hai thành phần cộng tác luôn cần biết một số điều về nhau. Bên gọi phải biết thao tác nào có thể thực hiện, dữ liệu nào cần truyền vào, kết quả có ý nghĩa gì và lỗi nào có thể xảy ra. Khi tách rời tốt, phần kiến thức cần biết được giới hạn trong một hợp đồng có chủ đích.

Ví dụ, `OrderService` cần gửi thông báo khi đơn hàng được xác nhận. Nó cần biết rằng có một khả năng gửi thông báo với người nhận, tiêu đề và nội dung. Nó không nhất thiết phải biết hệ thống dùng SMTP, một nhà cung cấp email bên ngoài hay một bộ gửi giả trong kiểm thử.

Vì vậy, tách rời thường chuyển phụ thuộc từ chi tiết triển khai sang hợp đồng. Hợp đồng vẫn là một phụ thuộc và cần được thiết kế, kiểm thử, quản lý phiên bản.

Có nhiều dạng phụ thuộc cần quan sát:

- **Phụ thuộc mã nguồn:** một module import lớp cụ thể hoặc gọi trực tiếp API của thư viện khác.
- **Phụ thuộc dữ liệu:** hai bên cùng dựa vào cấu trúc bảng, tên trường, định dạng hoặc quy tắc tuần tự hóa.
- **Phụ thuộc thời gian chạy:** bên gọi giả định dịch vụ luôn sẵn sàng, phản hồi ngay hoặc xử lý đúng thứ tự.
- **Phụ thuộc ngữ nghĩa:** hai bên hiểu khác nhau về ý nghĩa của trạng thái, lỗi, đơn vị đo hoặc quy tắc nghiệp vụ.
- **Phụ thuộc vận hành:** hai thành phần cùng cần cấu hình, quyền truy cập, quy trình triển khai và cơ chế giám sát.

Thêm một interface có thể giảm phụ thuộc mã nguồn nhưng không tự động giải quyết các dạng còn lại. Chẳng hạn, hai module cùng dùng một DTO công khai vẫn có thể phụ thuộc chặt vào cấu trúc dữ liệu của nhau. Một lời gọi HTTP vẫn phụ thuộc vào hợp đồng API, thời gian phản hồi và cách xử lý lỗi.

## 2. Những chi phí mà lớp trung gian tạo ra

### 2.1. Chi phí nhận thức và truy vết

Khi một lời gọi đi qua nhiều lớp, người đọc phải lần theo nhiều định nghĩa để hiểu hành vi thực tế. Một yêu cầu đơn giản có thể đi từ controller qua service, interface, factory, adapter, client và cuối cùng đến thư viện bên ngoài. Mỗi lớp có thể hợp lý khi đứng riêng, nhưng tổng thể khiến luồng điều khiển khó nhìn thấy.

Chi phí này thể hiện rõ khi gỡ lỗi: cần xác định dữ liệu bị biến đổi ở đâu, cấu hình nào chọn implementation nào, lỗi được chuyển đổi ở lớp nào và thành phần nào thực sự thực hiện thao tác. Nếu các lớp chỉ chuyển tiếp tham số mà không tạo ra ranh giới có ý nghĩa, chúng làm tăng số bước phải kiểm tra.

### 2.2. Chi phí thiết kế và bảo trì hợp đồng

Một abstraction cần tên gọi, kiểu dữ liệu, quy tắc lỗi và ngữ nghĩa đủ rõ. Khi nhiều implementation cùng tuân theo hợp đồng, mọi implementation phải giữ cùng ý nghĩa. Khi hợp đồng thay đổi, các bên triển khai, adapter, fake, mock và tài liệu liên quan có thể đều phải cập nhật.

Hợp đồng quá rộng buộc người dùng biết những khả năng họ không cần. Hợp đồng quá hẹp có thể khiến người dùng phải gọi nhiều thao tác theo một trình tự không được mô tả. Cả hai đều tạo ra sự phụ thuộc khó thấy.

### 2.3. Chi phí chuyển đổi dữ liệu

Adapter và facade thường chuyển đổi dữ liệu giữa hai mô hình. Việc chuyển đổi có ích khi hai phía có ngôn ngữ hoặc vòng đời khác nhau, nhưng nó cũng có thể làm mất thông tin, tạo giá trị mặc định khó hiểu hoặc khiến quy tắc ánh xạ bị lặp lại.

Ví dụ, một nhà cung cấp thanh toán trả về các trạng thái `authorized`, `captured`, `declined` và `pending`. Lớp tích hợp có thể ánh xạ chúng sang trạng thái nghiệp vụ của hệ thống. Nếu quy tắc ánh xạ nằm rải rác trong nhiều service, thay đổi từ nhà cung cấp sẽ lan rộng. Nếu adapter tập trung ánh xạ và nêu rõ trường hợp không hỗ trợ, nó tạo ra một ranh giới hữu ích. Ngược lại, nếu adapter chỉ đổi tên trường mà không bảo vệ được ý nghĩa nào, chi phí của nó có thể lớn hơn lợi ích.

### 2.4. Chi phí thời gian chạy và vận hành

Một lời gọi qua lớp trong cùng tiến trình thường có chi phí nhỏ, nhưng vẫn có thể thêm cấp gọi, cấp phát đối tượng và xử lý chuyển đổi. Khi ranh giới trở thành lời gọi mạng hoặc thông điệp bất đồng bộ, chi phí tăng đáng kể:

- độ trễ mạng và chi phí tuần tự hóa dữ liệu;
- lỗi một phần, timeout, retry và nguy cơ gửi lặp;
- mất kết nối, giới hạn tốc độ và thay đổi khả năng sẵn sàng;
- khó bảo đảm thứ tự, tính nhất quán và thời điểm cập nhật;
- nhu cầu log, trace, metric, cảnh báo và vận hành độc lập.

Tách một module thành service riêng vì muốn “liên kết lỏng hơn” có thể biến một phụ thuộc trong bộ nhớ thành một phụ thuộc phân tán khó quản lý hơn. Ranh giới triển khai chỉ có lợi khi nhu cầu về mở rộng, quyền sở hữu, cô lập lỗi hoặc vòng đời phát hành đủ lớn để bù cho các chi phí đó.

### 2.5. Chi phí kiểm thử và độ tin cậy của test double

Interface thường giúp thay implementation thật bằng fake hoặc stub trong unit test. Đây là lợi ích rõ ràng khi hợp đồng được thiết kế đúng. Nhưng nếu kiểm thử chỉ xác nhận rằng mock được gọi với một chuỗi lời gọi nội bộ cụ thể, nó có thể khóa chặt cách triển khai và vẫn bỏ sót lỗi tích hợp.

Một fake tự viết cũng có thể khác hành vi của hệ thống thật: không mô phỏng timeout, ràng buộc dữ liệu, thứ tự sự kiện hoặc cách nhà cung cấp trả lỗi. Vì vậy, kiểm thử qua ranh giới cần có kiểm thử hợp đồng hoặc kiểm thử tích hợp phù hợp, bên cạnh unit test.

## 3. Khi nào một lớp trung gian đáng được thêm vào?

Một lớp trung gian có giá trị khi nó bảo vệ một ranh giới có ý nghĩa. Các dấu hiệu thường gặp gồm:

1. **Hai phía thay đổi với nhịp độ khác nhau.** Chi tiết của thư viện, nhà cung cấp hoặc hệ thống ngoài thay đổi thường xuyên, trong khi nghiệp vụ của ứng dụng cần ổn định.
2. **Có một mô hình hoặc ngôn ngữ cần bảo vệ.** Adapter chuyển đổi mô hình bên ngoài sang mô hình nội bộ, tránh để kiểu dữ liệu và thuật ngữ của nhà cung cấp lan vào miền nghiệp vụ.
3. **Cần thay thế implementation có lý do thực tế.** Ví dụ, ứng dụng hỗ trợ nhiều kho lưu trữ, nhiều nhà cung cấp hoặc chế độ chạy ngoại tuyến.
4. **Cần kiểm thử một hợp đồng có ý nghĩa.** Thành phần tiêu thụ cần được kiểm thử độc lập với hệ thống ngoài, trong khi hành vi của adapter vẫn được kiểm tra với hệ thống thật hoặc môi trường tương thích.
5. **Có ranh giới quyền sở hữu hoặc bảo mật.** Một lớp kiểm tra quyền, xác thực dữ liệu, giới hạn truy cập hoặc quản lý tài nguyên tập trung.

Không nhất thiết phải có nhiều implementation ngay từ đầu. Một adapter duy nhất vẫn có thể đáng giá nếu nó cô lập một thư viện bên ngoài có khả năng thay đổi hoặc bảo vệ mô hình nghiệp vụ. Ngược lại, việc dự đoán rằng “sau này có thể cần nhiều implementation” chưa đủ để tạo một framework tổng quát ngay hôm nay.

Có thể cân nhắc bằng câu hỏi: chi phí thay đổi hoặc kiểm thử mà ranh giới này tiết kiệm được có lớn hơn chi phí hiểu, duy trì, chuyển đổi và vận hành mà nó tạo ra không? Đây là đánh giá theo bối cảnh, không phải một phép tính cố định.

## 4. Ví dụ: tách nghiệp vụ khỏi nhà cung cấp gửi email

### 4.1. Phụ thuộc trực tiếp vào chi tiết triển khai

Giả sử service xác nhận đơn hàng tự tạo kết nối SMTP:

```python
import smtplib


class OrderService:
    def confirm(self, order):
        # Lưu trạng thái đơn hàng đã xác nhận.
        order.status = "confirmed"

        # Nghiệp vụ phụ thuộc trực tiếp vào SMTP và cấu hình kết nối.
        with smtplib.SMTP("mail.example.com", 587) as smtp:
            smtp.starttls()
            smtp.login("app", "secret")
            smtp.sendmail(
                "shop@example.com",
                order.customer_email,
                f"Đơn hàng {order.id} đã được xác nhận",
            )
```

`OrderService` đang chịu trách nhiệm cho cả quy tắc xác nhận đơn hàng và chi tiết giao tiếp SMTP. Khi đổi nhà cung cấp hoặc muốn kiểm thử mà không gửi email thật, service phải biết thêm các chi tiết tích hợp.

### 4.2. Đặt một hợp đồng ở ranh giới nghiệp vụ

Ta có thể định nghĩa khả năng gửi thông báo mà nghiệp vụ cần:

```python
from typing import Protocol


class NotificationPort(Protocol):
    def send(self, recipient: str, subject: str, body: str) -> None:
        """Gửi thông báo theo hợp đồng của ứng dụng."""
        ...


class OrderService:
    def __init__(self, notifier: NotificationPort):
        self._notifier = notifier

    def confirm(self, order):
        order.status = "confirmed"
        self._notifier.send(
            recipient=order.customer_email,
            subject="Xác nhận đơn hàng",
            body=f"Đơn hàng {order.id} đã được xác nhận",
        )
```

Implementation dùng SMTP nằm ở adapter:

```python
from email.message import EmailMessage


class SmtpNotificationAdapter:
    def __init__(self, smtp_client, sender: str):
        self._smtp_client = smtp_client
        self._sender = sender

    def send(self, recipient: str, subject: str, body: str) -> None:
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = recipient
        message["Subject"] = subject
        message.set_content(body)
        self._smtp_client.send_message(message)
```

Ở composition root (nơi khởi tạo và nối các thành phần), ứng dụng chọn adapter cụ thể rồi truyền vào service:

```python
smtp_adapter = SmtpNotificationAdapter(smtp_client, "shop@example.com")
order_service = OrderService(notifier=smtp_adapter)
```

`OrderService` chỉ phụ thuộc vào hợp đồng `NotificationPort`. Trong unit test, có thể truyền một fake ghi nhận thông báo:

```python
class RecordingNotifier:
    def __init__(self):
        self.messages = []

    def send(self, recipient: str, subject: str, body: str) -> None:
        self.messages.append((recipient, subject, body))
```

Thiết kế này có ích vì nó giữ chi tiết SMTP ở adapter, để service tập trung vào quy tắc xác nhận đơn hàng. Tuy nhiên, ví dụ chỉ cần một hợp đồng, một adapter và điểm nối phụ thuộc. Nếu tiếp tục thêm `NotificationFactory`, `NotificationManager`, `NotificationProviderRegistry`, một interface cho từng lớp và nhiều lớp chuyển tiếp mà không có nhu cầu mới, đường đi của thao tác sẽ dài hơn nhưng ranh giới không rõ hơn.

Trong ứng dụng thực tế, hợp đồng còn cần quy định điều gì xảy ra khi gửi thất bại. Ví dụ, xác nhận đơn hàng có được rollback không, thông báo được gửi đồng bộ hay đưa vào hàng đợi, retry tối đa bao nhiêu lần và thao tác có thể được thực hiện lặp an toàn không. Interface đơn thuần không quyết định những ngữ nghĩa này.

## 5. Dấu hiệu của việc tách rời quá mức

Các dấu hiệu dưới đây không phải quy tắc cấm tuyệt đối. Chúng là lý do để xem lại xem lớp trung gian có đang bảo vệ một ranh giới thực sự hay không.

| Dấu hiệu | Chi phí phát sinh | Cách xem xét |
|---|---|---|
| Interface chỉ có một implementation và phản chiếu nguyên xi tên, tham số của lớp cụ thể | Thêm định nghĩa và điều hướng mà không giảm kiến thức cần biết | Giữ interface nếu nó là hợp đồng nghiệp vụ hoặc ranh giới ngoài; nếu không, cân nhắc dùng trực tiếp lớp cụ thể |
| Lớp chỉ chuyển tiếp mọi lời gọi, không kiểm tra, chuyển đổi hay che giấu điều gì | Tăng số bước truy vết | Gộp lớp hoặc đặt hành vi có ý nghĩa vào đúng ranh giới |
| Factory hoặc registry tổng quát chỉ chọn một implementation cố định | Tăng cấu hình và nhánh điều khiển | Khởi tạo trực tiếp tại composition root cho đến khi có nhu cầu lựa chọn thật |
| Repository bọc ORM theo kiểu một-một, không bảo vệ mô hình miền hay cách lưu trữ | Duy trì hai API gần như trùng nhau | Chỉ tạo repository khi cần cô lập truy vấn, quy tắc lưu trữ hoặc mô hình miền |
| Dùng event cho một thao tác cần kết quả ngay và chỉ có một bên nhận | Tăng độ trễ và làm luồng xử lý khó theo dõi | Dùng lời gọi trực tiếp qua hợp đồng nếu ngữ nghĩa là yêu cầu-phản hồi |
| Chia service chỉ để giảm import giữa các module | Thêm mạng, triển khai, giám sát và xử lý lỗi phân tán | Bắt đầu bằng ranh giới module trong cùng tiến trình; tách triển khai khi có lý do vận hành rõ ràng |

Một implementation duy nhất không đồng nghĩa với abstraction thừa. Ví dụ, lớp bao quanh SDK thanh toán có thể rất cần thiết dù hiện tại chỉ dùng một nhà cung cấp, vì nó cô lập hợp đồng của hệ thống khỏi API bên ngoài. Điều cần đánh giá là ranh giới có bảo vệ sự thay đổi hoặc quy tắc nào có thật hay không.

## 6. Dependency Injection có giới hạn

Dependency Injection (DI) giúp một thành phần nhận dependency từ bên ngoài thay vì tự tạo và tự chọn dependency đó. Constructor injection thường làm các dependency cần thiết hiện rõ:

```python
class ReportService:
    def __init__(self, repository, clock):
        self._repository = repository
        self._clock = clock
```

DI hữu ích khi nó làm rõ quyền sở hữu việc khởi tạo và cho phép thay thế dependency tại một ranh giới phù hợp. Nó không tự làm hợp đồng tốt hơn. Nếu `ReportService` nhận một object tổng quát có hàng trăm phương thức, hoặc mọi thành phần đều được đưa qua một service locator toàn cục, quan hệ phụ thuộc có thể trở nên khó hiểu hơn.

Một số nguyên tắc thực tế:

- Khởi tạo và lựa chọn implementation ở composition root, nơi có thể nhìn thấy cấu hình của ứng dụng.
- Ưu tiên truyền đúng những khả năng mà thành phần cần; tránh truyền một container chứa toàn bộ dịch vụ.
- Giữ hợp đồng nhỏ và diễn đạt theo nhu cầu của bên sử dụng.
- Không tạo interface chỉ để có thể mock mọi đối tượng. Hãy ưu tiên kiểm thử hành vi và ranh giới có ý nghĩa.
- Đừng để DI che giấu phụ thuộc vòng hoặc một đồ thị khởi tạo quá phức tạp. Đó là tín hiệu cần xem lại cách chia trách nhiệm.

## 7. Giới hạn khi tách ranh giới thành hệ thống phân tán

Trong cùng một tiến trình, lời gọi thường có kết quả ngay và lỗi có thể được quan sát trực tiếp. Qua mạng, lời gọi có thể timeout dù phía nhận đã xử lý xong; phản hồi có thể mất; dịch vụ có thể chỉ hoạt động một phần. Người thiết kế phải quyết định retry, idempotency, timeout, circuit breaker, xác thực, phiên bản API và cách theo dõi xuyên dịch vụ.

Với giao tiếp bất đồng bộ, hai phía có thể không cùng thấy một trạng thái tại cùng thời điểm. Consumer cần xử lý thông điệp lặp, thông điệp đến sai thứ tự hoặc được gửi lại sau khi khởi động. Nếu cần cập nhật dữ liệu và phát sự kiện như một thao tác nhất quán, hệ thống có thể cần một cơ chế như transactional outbox. Đây là những trách nhiệm vận hành thực, không biến mất chỉ vì các service giao tiếp qua message broker.

Do đó, nên tách ranh giới triển khai khi có nhu cầu rõ ràng như mở rộng độc lập, quyền sở hữu dữ liệu riêng, lịch phát hành khác nhau, cô lập lỗi hoặc yêu cầu bảo mật. Nếu các thành phần luôn phải phát hành cùng nhau, dùng chung dữ liệu nội bộ và gọi nhau liên tục, việc tách thành nhiều service có thể làm hệ thống khó vận hành hơn.

## 8. Kiểm thử để xác nhận ranh giới thực sự có ích

Kiểm thử nên xác nhận cả hành vi của bên sử dụng lẫn tính đúng đắn của adapter:

1. **Unit test bên sử dụng:** truyền fake hoặc stub để kiểm tra quyết định nghiệp vụ và dữ liệu được gửi qua hợp đồng.
2. **Contract test:** xác nhận adapter đáp ứng đúng hình dạng và ngữ nghĩa mà bên sử dụng trông đợi, bao gồm kết quả và trường hợp lỗi quan trọng.
3. **Integration test:** kiểm tra adapter với hệ thống ngoài hoặc môi trường tương thích để phát hiện khác biệt mà fake không thể mô phỏng.
4. **Kiểm thử vận hành khi cần:** xác nhận timeout, retry, xử lý thông điệp lặp, metric và trace ở những ranh giới phân tán.

Ví dụ, unit test `OrderService` có thể xác nhận rằng đơn hàng được đánh dấu đã xác nhận và thông báo có đúng người nhận. Một integration test riêng xác nhận SMTP adapter tạo thông điệp đúng định dạng và xử lý lỗi kết nối theo hợp đồng. Cách chia này giúp kiểm thử nhanh mà vẫn kiểm tra được điểm tích hợp quan trọng.

Tránh để unit test phụ thuộc vào chi tiết nội bộ như tên phương thức private, số lần gọi một helper hoặc thứ tự gọi các lớp không thuộc hợp đồng. Khi implementation được tái cấu trúc nhưng hành vi bên ngoài giữ nguyên, các kiểm thử hành vi nên tiếp tục có giá trị.

## 9. Quy trình quyết định trước khi thêm một lớp

Khi cân nhắc thêm interface, adapter, facade, event hoặc service mới, có thể đi theo trình tự sau:

1. **Nêu phụ thuộc đang gây khó khăn.** Xác định thay đổi cụ thể nào đang buộc nhiều module sửa cùng lúc, hoặc thành phần nào không thể kiểm thử độc lập.
2. **Xác định điều cần che giấu.** Đó có thể là SDK bên ngoài, mô hình dữ liệu, quy tắc chuyển đổi, quyền truy cập hoặc cơ chế lưu trữ.
3. **Đặt hợp đồng theo nhu cầu của bên sử dụng.** Chọn thao tác, dữ liệu, kết quả và lỗi tối thiểu đủ diễn đạt hành vi cần thiết.
4. **Đặt chuyển đổi ở đúng phía.** Adapter thường bảo vệ mô hình nội bộ khỏi chi tiết bên ngoài; không để kiểu dữ liệu của nhà cung cấp lan vào mọi module.
5. **Nối implementation tại composition root.** Giữ lựa chọn và khởi tạo tập trung để có thể truy ra ứng dụng đang dùng implementation nào.
6. **Kiểm thử hai phía của ranh giới.** Dùng unit test cho logic tiêu thụ và kiểm thử hợp đồng/tích hợp cho adapter.
7. **Đánh giá sau khi có thay đổi thực tế.** Nếu lớp trung gian không giảm phạm vi sửa đổi, không cải thiện khả năng kiểm thử hoặc chỉ tăng số bước điều hướng, hãy cân nhắc đơn giản hóa.

Trước khi giữ một lớp mới, hãy thử trả lời được ba câu hỏi: nó che giấu chi tiết nào, ai sở hữu hợp đồng của nó và điều gì sẽ trở nên dễ thay đổi hoặc dễ kiểm thử hơn nhờ có nó? Nếu chưa có câu trả lời cụ thể, có thể chưa cần thêm lớp đó.

## 10. Kết luận

Liên kết lỏng có giá trị khi nó giới hạn kiến thức mà một thành phần cần biết về thành phần khác, đồng thời giữ hợp đồng cộng tác đủ rõ để hai bên có thể phát triển độc lập. Lớp trung gian là công cụ để đạt mục tiêu đó, và mỗi lớp phải trả lời được một nhu cầu cụ thể.

Một thiết kế tốt cân bằng lợi ích giảm tác động dây chuyền với chi phí điều hướng, hợp đồng, chuyển đổi dữ liệu, kiểm thử và vận hành. Hãy tách rời tại những ranh giới có khả năng thay đổi hoặc có trách nhiệm khác nhau; giữ luồng xử lý đơn giản ở nơi không có biến động cần bảo vệ. Khi làm được điều đó, hệ thống vừa dễ bảo trì vừa không phải gánh một kiến trúc phức tạp hơn nhu cầu thực tế.
