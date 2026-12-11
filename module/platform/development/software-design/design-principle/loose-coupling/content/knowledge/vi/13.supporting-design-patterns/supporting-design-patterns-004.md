# Bridge để tách hai chiều biến đổi độc lập

**Chương:** Mẫu thiết kế hỗ trợ  
**Phạm vi:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

Khi một hệ thống có hai khía cạnh thay đổi độc lập, việc kết hợp chúng bằng kế thừa thường tạo ra quá nhiều lớp. Ví dụ, ứng dụng gửi thông báo có nhiều loại nội dung như cảnh báo và bản tin tổng hợp, đồng thời hỗ trợ nhiều kênh như email, SMS và push notification. Nếu tạo một lớp riêng cho từng cặp loại thông báo và kênh gửi, số lớp tăng theo tích của hai chiều. Mỗi khi thêm một loại thông báo hoặc một kênh mới, nhóm phát triển phải mở rộng nhiều lớp kết hợp.

Bridge là mẫu thiết kế tách một abstraction khỏi phần implementation của nó để hai phía có thể thay đổi độc lập. Abstraction giữ hành vi ở mức mục đích sử dụng và tham chiếu đến một implementation thông qua hợp đồng. Các lớp abstraction cụ thể có thể mở rộng cách sử dụng; các implementation cụ thể có thể thay đổi công nghệ hoặc cách thực hiện. Hai hệ phân cấp được kết nối bằng composition thay vì ghép cứng bằng một hệ phân cấp kế thừa duy nhất.

Bridge hỗ trợ liên kết lỏng bằng cách giữ mỗi chiều biến đổi trong ranh giới riêng. Bài học này giải thích cấu trúc Bridge, cách nhận diện hai chiều biến đổi, xây dựng ví dụ với thông báo và kênh gửi, phân biệt Bridge với Adapter và Strategy, đồng thời nêu cách kiểm thử và các tình huống không nên áp dụng mẫu này.

## 1. Vấn đề khi hai chiều biến đổi bị ghép bằng kế thừa

Giả sử ứng dụng có hai chiều thay đổi:

- **Loại thông báo:** cảnh báo tức thời, bản tin tổng hợp, thông báo nhắc việc.
- **Kênh gửi:** email, SMS, push notification.

Nếu dùng một lớp cho mỗi kết hợp, ta có thể tạo:

```text
AlertEmailNotification
AlertSmsNotification
AlertPushNotification
DigestEmailNotification
DigestSmsNotification
DigestPushNotification
ReminderEmailNotification
ReminderSmsNotification
ReminderPushNotification
```

Với 3 loại thông báo và 3 kênh gửi, đã có 9 lớp kết hợp. Nếu bổ sung thêm 2 loại thông báo và 2 kênh gửi, số kết hợp tăng lên 25. Nhiều lớp sẽ lặp lại logic tạo nội dung hoặc logic giao tiếp với kênh gửi.

Vấn đề không nằm ở bản thân kế thừa. Vấn đề là hai lý do thay đổi độc lập đang bị đặt trong cùng một hệ phân cấp. Thay đổi cách tạo bản tin có thể buộc sửa lớp email, SMS và push; thay đổi giao thức gửi email có thể ảnh hưởng mọi loại thông báo.

Bridge tách hai chiều đó thành hai hệ phân cấp riêng. Loại thông báo quyết định nội dung và hành vi cấp cao; kênh gửi chịu trách nhiệm chuyển nội dung đến đích. Một loại thông báo có thể kết hợp với bất kỳ kênh nào đáp ứng hợp đồng.

## 2. Cấu trúc của Bridge

Bridge thường có bốn vai trò:

1. **Abstraction:** cung cấp API cấp cao cho caller và giữ một tham chiếu tới Implementor.
2. **Refined Abstraction:** mở rộng hoặc chuyên biệt hóa hành vi của Abstraction mà không phụ thuộc vào implementation cụ thể.
3. **Implementor:** định nghĩa hợp đồng cho các thao tác cấp thấp mà Abstraction cần.
4. **Concrete Implementor:** triển khai hợp đồng bằng một công nghệ hoặc cách thực hiện cụ thể.

Abstraction không cần biết nó đang sử dụng email, SMS hay push. Nó chỉ gọi các thao tác đã được định nghĩa trong Implementor. Concrete Implementor không cần biết nó đang phục vụ cảnh báo, bản tin tổng hợp hay nhắc việc; nó chỉ thực hiện nhiệm vụ giao tiếp của kênh.

```mermaid
classDiagram
    class Abstraction {
        -implementor
        +operation()
    }
    class RefinedAbstraction {
        +operation()
    }
    class Implementor {
        <<interface>>
        +primitiveOperation()
    }
    class ConcreteImplementorA {
        +primitiveOperation()
    }
    class ConcreteImplementorB {
        +primitiveOperation()
    }
    Abstraction o-- Implementor
    RefinedAbstraction --|> Abstraction
    ConcreteImplementorA ..|> Implementor
    ConcreteImplementorB ..|> Implementor
```

Sơ đồ thể hiện Abstraction giữ tham chiếu tới hợp đồng Implementor. Refined Abstraction kế thừa API cấp cao; các Concrete Implementor triển khai hợp đồng riêng. Trong mã nguồn, hai phía có thể được phát triển và kiểm thử độc lập miễn là hợp đồng kết nối được giữ ổn định.

## 3. Ví dụ: tách loại thông báo khỏi kênh gửi

Ta xây dựng một subsystem thông báo có hai chiều thay đổi: cách tạo thông báo và cách chuyển thông báo tới người nhận.

### 3.1. Hợp đồng của phía implementation

Đầu tiên, định nghĩa payload chung và hợp đồng kênh gửi. Payload thể hiện nội dung ứng dụng muốn chuyển, không chứa kiểu request riêng của nhà cung cấp email hoặc SMS.

```python
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class NotificationPayload:
    title: str
    body: str


@dataclass(frozen=True)
class DeliveryReceipt:
    provider_reference: str


class DeliveryChannel(Protocol):
    def deliver(
        self,
        recipient: str,
        payload: NotificationPayload,
    ) -> DeliveryReceipt:
        """Chuyển payload qua kênh và trả về mã tham chiếu giao nhận."""
        ...
```

`DeliveryChannel` là Implementor. Hợp đồng chỉ mô tả khả năng chuyển một payload đến người nhận. Nó không yêu cầu caller biết SMTP, endpoint SMS hay API push.

Hợp đồng cũng cần làm rõ ý nghĩa của `DeliveryReceipt`: nó có thể biểu thị nhà cung cấp đã tiếp nhận yêu cầu, không nhất thiết người nhận đã đọc hoặc thiết bị đã hiển thị thông báo. Trong ví dụ này, `provider_reference` là mã xác nhận tiếp nhận từ kênh. Nếu ứng dụng cần trạng thái giao thành công hoặc đã đọc, cần một hợp đồng theo dõi trạng thái riêng.

### 3.2. Abstraction và các loại thông báo

Abstraction giữ một `DeliveryChannel` và cung cấp thao tác gửi ở mức ứng dụng:

```python
class Notification:
    def __init__(self, channel: DeliveryChannel):
        self._channel = channel

    def build_payload(self) -> NotificationPayload:
        raise NotImplementedError

    def send_to(self, recipient: str) -> DeliveryReceipt:
        payload = self.build_payload()
        return self._channel.deliver(recipient, payload)


class AlertNotification(Notification):
    def __init__(self, channel: DeliveryChannel, alert_name: str, details: str):
        super().__init__(channel)
        self._alert_name = alert_name
        self._details = details

    def build_payload(self) -> NotificationPayload:
        return NotificationPayload(
            title=f"Cảnh báo: {self._alert_name}",
            body=self._details,
        )


class DigestNotification(Notification):
    def __init__(self, channel: DeliveryChannel, items: list[str]):
        super().__init__(channel)
        self._items = items

    def build_payload(self) -> NotificationPayload:
        body = "\n".join(f"- {item}" for item in self._items)
        return NotificationPayload(
            title="Bản tin tổng hợp",
            body=body,
        )
```

`Notification` là Abstraction; `AlertNotification` và `DigestNotification` là các Refined Abstraction. Chúng quyết định cách tạo payload theo loại thông báo, nhưng không biết payload sẽ được gửi bằng kênh nào.

### 3.3. Concrete Implementor cho từng kênh

Email adapter chuyển payload thành email:

```python
class EmailChannel:
    def __init__(self, email_client, sender: str):
        self._client = email_client
        self._sender = sender

    def deliver(self, recipient, payload) -> DeliveryReceipt:
        response = self._client.send_email(
            sender=self._sender,
            recipient=recipient,
            subject=payload.title,
            text=payload.body,
        )
        return DeliveryReceipt(provider_reference=response.message_id)
```

SMS adapter chuyển payload thành nội dung tin nhắn:

```python
class SmsChannel:
    def __init__(self, sms_client, sender_id: str):
        self._client = sms_client
        self._sender_id = sender_id

    def deliver(self, recipient, payload) -> DeliveryReceipt:
        text = f"{payload.title}\n{payload.body}"
        response = self._client.send_sms(
            sender_id=self._sender_id,
            recipient=recipient,
            text=text,
        )
        return DeliveryReceipt(provider_reference=response.message_id)
```

`EmailChannel` và `SmsChannel` là Concrete Implementor. Chúng chuyển hợp đồng chung sang API riêng của công nghệ. Quy tắc xác thực địa chỉ, giới hạn độ dài, mã hóa ký tự, retry và ánh xạ lỗi cần được xử lý trong adapter theo hợp đồng của từng provider.

### 3.4. Kết hợp hai chiều lúc chạy

Caller có thể chọn loại thông báo và kênh gửi độc lập:

```python
email_alert = AlertNotification(
    channel=email_channel,
    alert_name="Dung lượng lưu trữ",
    details="Dung lượng đã sử dụng vượt ngưỡng cảnh báo.",
)

sms_alert = AlertNotification(
    channel=sms_channel,
    alert_name="Dịch vụ gián đoạn",
    details="Một dịch vụ quan trọng đang không phản hồi.",
)

email_digest = DigestNotification(
    channel=email_channel,
    items=["Báo cáo đã sẵn sàng", "Có 3 yêu cầu cần xem xét"],
)

email_alert.send_to("ops@example.com")
sms_alert.send_to("+84000000000")
email_digest.send_to("manager@example.com")
```

Không cần tạo `AlertEmailNotification`, `AlertSmsNotification` hoặc `DigestEmailNotification`. Loại thông báo được chọn bằng lớp Abstraction; kênh gửi được cung cấp qua Implementor. Có thể thêm `PushChannel` mà không cần sửa các loại thông báo hiện có, miễn là nó thực hiện đúng hợp đồng `DeliveryChannel`.

## 4. Hai chiều thay đổi độc lập như thế nào?

Bridge tạo hai trục phát triển:

| Trục abstraction | Trục implementation |
|---|---|
| Cảnh báo tức thời | Email |
| Bản tin tổng hợp | SMS |
| Nhắc việc | Push notification |
| Thông báo theo lịch | Kênh ghi log hoặc lưu hộp thư nội bộ |

Thêm loại thông báo mới thường chỉ cần tạo một Refined Abstraction. Thêm kênh mới thường chỉ cần tạo một Concrete Implementor. Các tổ hợp được hình thành bằng composition khi ứng dụng khởi tạo.

Nếu có `m` loại abstraction và `n` implementation, cách ghép lớp riêng cho mọi tổ hợp có thể tạo đến `m × n` lớp. Với Bridge, thường chỉ cần khoảng `m + n` lớp cụ thể cho hai chiều, ngoài các hợp đồng và lớp cơ sở. Con số thực tế tùy mức độ khác biệt và có thể cần thêm adapter, nhưng cấu trúc không bắt buộc nhân số lớp theo mọi tổ hợp.

Bridge đặc biệt hữu ích khi cả hai chiều đều có khả năng phát triển độc lập. Nếu chỉ có một implementation ổn định và không có nhu cầu mở rộng, việc thêm tầng abstraction có thể không mang lại lợi ích đủ lớn.

## 5. Nối Bridge bằng Dependency Injection

DI thường được dùng để cung cấp Concrete Implementor cho Abstraction. Composition root chọn implementation dựa trên cấu hình hoặc ngữ cảnh sử dụng:

```python
def build_notification_services(config, email_client, sms_client):
    email_channel = EmailChannel(
        email_client=email_client,
        sender=config.email_sender,
    )
    sms_channel = SmsChannel(
        sms_client=sms_client,
        sender_id=config.sms_sender_id,
    )

    return {
        "email": email_channel,
        "sms": sms_channel,
    }


channels = build_notification_services(config, email_client, sms_client)
alert = AlertNotification(channels["email"], "CPU cao", "Mức sử dụng CPU vượt 90%.")
```

DI giúp lựa chọn và truyền implementation từ bên ngoài. Bridge xác định cấu trúc hai chiều abstraction/implementation và cho phép chúng biến đổi độc lập. Hai khái niệm bổ trợ nhau nhưng không đồng nghĩa: chỉ inject một dependency chưa tự tạo ra hai hệ phân cấp độc lập.

Không nên để `Notification` tự đọc biến môi trường hoặc tự tạo `EmailChannel` bên trong constructor. Khi đó, lựa chọn implementation bị ẩn trong abstraction và khả năng thay thế bị giảm. Hãy để composition root hoặc một factory có trách nhiệm rõ thực hiện việc lựa chọn.

## 6. Bridge và các mẫu thiết kế dễ nhầm lẫn

Bridge có điểm chung với Adapter, Strategy và Facade, nhưng giải quyết những vấn đề khác nhau.

| Mẫu | Vấn đề chính | Quan hệ với Bridge |
|---|---|---|
| Adapter | Làm cho một giao diện có sẵn tương thích với giao diện mà caller mong đợi | Thường được thêm để kết nối hai giao diện đã tồn tại; Bridge tách hai chiều biến đổi ngay trong thiết kế |
| Strategy | Cho phép thay một thuật toán hoặc chính sách trong cùng một vai trò | Một Strategy có thể là implementation được Bridge sử dụng, nhưng Bridge còn tổ chức một abstraction family độc lập |
| Facade | Cung cấp lối vào đơn giản cho một subsystem gồm nhiều thành phần | Facade gom thao tác; Bridge tách hai chiều thay đổi và giữ chúng kết hợp qua hợp đồng |
| Dependency Injection | Cung cấp dependency từ bên ngoài | DI nối các đối tượng; Bridge xác định ranh giới abstraction/implementation |

### 6.1. Bridge khác Adapter

Adapter thường xuất hiện khi đã có một lớp hoặc API không tương thích và cần chuyển nó sang hợp đồng mà caller mong đợi. Bridge thường được lựa chọn từ lúc thiết kế để tránh ghép hai chiều biến đổi vào một hệ kế thừa.

Một `LegacySmsAdapter` có thể triển khai `DeliveryChannel` bằng cách chuyển payload sang API SMS cũ. Adapter đó có thể là Concrete Implementor trong cấu trúc Bridge. Hai mẫu có thể được dùng cùng nhau.

### 6.2. Bridge khác Strategy

Strategy thay thế một thuật toán có thể hoán đổi, chẳng hạn chính sách nén hoặc cách tính phí. Bridge cũng dùng composition và interface, nhưng trọng tâm là tách hai hệ phân cấp có lý do biến đổi riêng.

Nếu ứng dụng chỉ cần chọn một thuật toán gửi giữa SMTP và API email, Strategy có thể đủ. Nếu ứng dụng có nhiều loại nội dung với hành vi cấp cao riêng và nhiều kênh gửi độc lập, cấu trúc Bridge diễn đạt hai trục rõ hơn.

### 6.3. Bridge khác Facade

Facade giảm số thao tác mà caller cần biết khi sử dụng subsystem. Bridge giữ abstraction và implementation có thể thay đổi riêng. Một subsystem có thể dùng Facade ở lối vào và dùng Bridge bên trong để kết hợp các biến thể.

## 7. Kiểm thử hai phía độc lập

Vì abstraction và implementation có hợp đồng riêng, có thể kiểm thử chúng theo từng phía rồi kiểm tra cách chúng kết hợp.

### 7.1. Unit test cho Refined Abstraction

Dùng một fake channel để xác nhận loại thông báo tạo đúng payload và chuyển payload qua hợp đồng:

```python
class RecordingChannel:
    def __init__(self):
        self.calls = []

    def deliver(self, recipient, payload):
        self.calls.append((recipient, payload))
        return DeliveryReceipt(provider_reference="test-1")


def test_alert_builds_payload_independently_of_channel():
    channel = RecordingChannel()
    alert = AlertNotification(channel, "CPU cao", "Mức sử dụng vượt 90%.")

    receipt = alert.send_to("ops@example.com")

    assert receipt.provider_reference == "test-1"
    assert channel.calls == [(
        "ops@example.com",
        NotificationPayload(
            title="Cảnh báo: CPU cao",
            body="Mức sử dụng vượt 90%.",
        ),
    )]
```

Test này không cần email client hoặc SMS gateway. Nó kiểm tra hành vi của abstraction qua hợp đồng `DeliveryChannel`.

### 7.2. Contract test cho Concrete Implementor

Mỗi kênh cần tuân thủ các cam kết chung của `DeliveryChannel`: nhận đúng recipient và payload, trả receipt khi provider xác nhận tiếp nhận, chuyển lỗi theo nhóm lỗi đã công bố và không âm thầm làm mất nội dung.

Có thể viết contract test dùng fake provider client cho cả `EmailChannel` và `SmsChannel`. Sau đó, một số integration test riêng xác nhận request thực tế gửi đúng trường, định dạng và cấu hình đến sandbox của nhà cung cấp.

Không nên giả định rằng cùng một payload có thể được chuyển nguyên xi qua mọi kênh. SMS có giới hạn độ dài, push có giới hạn kích thước và email hỗ trợ cấu trúc phong phú hơn. Hợp đồng cần định nghĩa hành vi khi nội dung vượt giới hạn: từ chối rõ ràng, rút gọn theo chính sách hoặc tạo nội dung thay thế. Không nên để mỗi adapter tự cắt nội dung theo cách không được công bố.

### 7.3. Kiểm thử các tổ hợp cần hỗ trợ

Hai trục độc lập không có nghĩa mọi tổ hợp đều hợp lệ. Ví dụ, một thông báo có dữ liệu nhạy cảm có thể chỉ được phép gửi qua kênh bảo mật đã xác thực; một bản tin dài có thể không phù hợp với SMS.

Hãy xác định tổ hợp được hỗ trợ và kiểm thử các quy tắc đó tại policy hoặc factory lựa chọn. Không nên đặt các điều kiện đặc thù rải rác trong mọi lớp abstraction và implementation.

## 8. Những giới hạn và rủi ro khi áp dụng Bridge

Bridge làm rõ hai trục thay đổi, nhưng cũng thêm abstraction, interface và điểm nối. Một số rủi ro cần xem xét:

- **Quá nhiều lớp:** nếu hai chiều ít thay đổi hoặc chỉ có một tổ hợp cố định, Bridge có thể tăng chi phí đọc và điều hướng.
- **Hợp đồng quá yếu:** một interface chung chung như `execute(data)` không thể hiện ngữ nghĩa và khiến caller phải biết chi tiết implementation.
- **Hợp đồng quá rộng:** Implementor có nhiều method mà một số Concrete Implementor không thể hỗ trợ, dẫn đến method rỗng hoặc lỗi không rõ nghĩa.
- **Rò rỉ chi tiết:** Abstraction nhận hoặc trả kiểu dữ liệu riêng của một provider, làm mất khả năng thay thế.
- **Tổ hợp không hợp lệ:** không phải mọi Refined Abstraction đều dùng được với mọi Concrete Implementor; cần có policy hoặc capability rõ ràng.
- **Lựa chọn implementation bị phân tán:** nếu nhiều caller tự chọn và cấu hình kênh, composition root hoặc factory có thể cần tập trung việc đó.

Một dấu hiệu Bridge không phù hợp là nhóm phải tạo nhiều lớp chỉ để chuyển tiếp lời gọi mà không có hai chiều biến đổi thực sự. Hãy bắt đầu từ lý do thay đổi độc lập, không bắt đầu từ mong muốn tăng số interface.

## 9. Khi nào nên và không nên dùng Bridge?

| Tình huống | Đánh giá |
|---|---|
| Hai khía cạnh có các biến thể và vòng đời thay đổi riêng | Bridge có thể tách hai hệ phân cấp và giảm lớp kết hợp |
| Muốn thêm implementation mà không sửa abstraction hiện có | Bridge tạo điểm mở rộng qua Implementor |
| Muốn thêm loại abstraction mà không tạo lớp cho từng implementation | Bridge hỗ trợ kết hợp bằng composition |
| Chỉ có một chiều biến đổi và một interface đơn giản | Một abstraction hoặc Strategy có thể đủ |
| Các tổ hợp có quy tắc nghiệp vụ khác nhau sâu sắc | Cần xem xét model miền hoặc factory/policy thay vì giả định mọi cặp đều tương thích |
| Mọi biến thể luôn thay đổi cùng nhau | Hai hệ phân cấp riêng có thể tạo phức tạp không cần thiết |
| Chỉ cần chuyển đổi API legacy sang API mới | Adapter thường diễn đạt đúng vấn đề hơn |

Bridge đặc biệt phù hợp khi có thể nêu rõ hai trục: “điều gì thay đổi ở phía abstraction?” và “điều gì thay đổi ở phía implementation?”. Nếu không có câu trả lời độc lập cho cả hai, có thể chưa cần Bridge.

## 10. Quy trình áp dụng Bridge

Khi một hệ phân cấp lớp đang tăng nhanh do nhiều tổ hợp, có thể đánh giá theo trình tự:

1. **Liệt kê các chiều biến đổi.** Xác định những khía cạnh có thể thay đổi độc lập và ví dụ cụ thể cho từng chiều.
2. **Xác định hành vi cấp cao.** Tìm các thao tác mà caller cần và gom chúng vào Abstraction.
3. **Xác định khả năng triển khai.** Tạo Implementor thể hiện đúng những thao tác cấp thấp mà Abstraction cần.
4. **Tách hai hệ phân cấp.** Tạo Refined Abstraction và Concrete Implementor theo từng chiều, dùng composition để kết hợp.
5. **Định nghĩa hợp đồng và tổ hợp hợp lệ.** Nêu rõ dữ liệu, lỗi, tác dụng phụ và các giới hạn giữa hai phía.
6. **Nối dependency tại composition root.** Chọn implementation theo cấu hình hoặc ngữ cảnh bằng DI/factory phù hợp.
7. **Kiểm thử độc lập và kết hợp.** Test abstraction với fake, test từng implementation theo contract và test các tổ hợp được hỗ trợ.
8. **Đánh giá chi phí duy trì.** Nếu hai phía không còn thay đổi độc lập hoặc abstraction không che giấu được chi tiết, xem lại cấu trúc.

Trong review, hãy yêu cầu một ví dụ cho thấy thêm một biến thể ở mỗi trục không buộc phải sửa các lớp của trục còn lại. Đây là bằng chứng thực tế cho mục tiêu của Bridge.

## 11. Kết luận

Bridge tách abstraction khỏi implementation để hai chiều biến đổi có thể phát triển độc lập. Abstraction công bố hành vi cấp cao; Implementor định nghĩa hợp đồng cho khả năng cấp thấp; các lớp cụ thể mở rộng từng phía và được kết hợp bằng composition.

Hãy áp dụng Bridge khi một hệ phân cấp đang phải biểu diễn nhiều tổ hợp của hai chiều thay đổi độc lập. Thiết kế hợp đồng có ngữ nghĩa, giữ chi tiết công nghệ ở Concrete Implementor, nối dependency tại điểm khởi tạo và kiểm thử cả hai phía cùng các tổ hợp hợp lệ. Khi đó, việc thêm loại abstraction hoặc implementation mới có thể được thực hiện với ít tác động dây chuyền hơn, trong khi cấu trúc vẫn phản ánh đúng trách nhiệm của từng chiều.
