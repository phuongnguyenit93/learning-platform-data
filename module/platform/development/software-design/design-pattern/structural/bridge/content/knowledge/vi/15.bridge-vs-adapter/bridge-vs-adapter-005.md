# So sánh ví dụ Java dùng Bridge với ví dụ chuyển đổi API bằng Adapter

Bridge và Adapter đều có thể dùng composition và ủy quyền, nhưng chúng giải quyết hai vấn đề thiết kế khác nhau. **Bridge tách hai chiều biến thể để abstraction và implementation có thể phát triển độc lập. Adapter chuyển đổi một giao diện hiện có để client có thể sử dụng thành phần mà nó chưa tương thích.**

Khi đọc mã Java, đừng chỉ nhìn thấy một trường interface và một lời gọi ủy quyền rồi kết luận mẫu thiết kế. Hãy hỏi vì sao đối tượng giữ tham chiếu đó: hai hệ phân cấp có cần thay đổi độc lập không, hay một API cũ cần được chuyển thành giao diện mà client đang mong đợi? Bài này đặt hai ví dụ cạnh nhau để thấy rõ mục tiêu, cấu trúc và cách chọn mẫu.

## 1. Hai vấn đề thiết kế khác nhau

Giả sử một ứng dụng cần gửi nhiều loại thông báo qua nhiều kênh. Loại thông báo và kênh gửi đều có thể được bổ sung riêng. Đây là vấn đề của Bridge: tách abstraction `Notification` khỏi implementor `MessageChannel`, rồi ghép các biến thể bằng composition.

Trong một phần khác của ứng dụng, dashboard đã được viết để đọc nhiệt độ theo độ C thông qua interface `TemperatureSource`. Một thư viện thiết bị cũ chỉ cung cấp nhiệt độ theo độ Fahrenheit và dùng tên phương thức khác. Đây là vấn đề của Adapter: giữ nguyên thư viện hiện có, tạo một lớp chuyển đổi để nó đáp ứng interface mà dashboard cần.

| Khía cạnh | Bridge | Adapter |
|---|---|---|
| Vấn đề chính | Hai chiều biến thể bị gộp hoặc cần phát triển độc lập | Hai giao diện không tương thích cần làm việc cùng nhau |
| Mục tiêu | Tổ chức cấu trúc để abstraction và implementation thay đổi riêng | Chuyển giao diện hoặc biểu diễn của một thành phần có sẵn |
| Interface implementor/target | Được thiết kế như hợp đồng cho abstraction sử dụng | Target phản ánh giao diện client mong đợi; Adaptee có API hiện có |
| Đối tượng được bọc | Concrete implementor là một phần của thiết kế hai trục | Adaptee thường là lớp hoặc thư viện có sẵn cần tích hợp |
| Cách mở rộng | Thêm refined abstraction hoặc concrete implementor theo từng trục | Thêm adapter hoặc thay đổi chuyển đổi để tích hợp API khác |
| Câu hỏi nhận diện | “Hai chiều nào cần thay đổi độc lập?” | “Làm sao dùng API này qua giao diện mà client đang yêu cầu?” |

## 2. Ví dụ Bridge trong Java: loại thông báo và kênh gửi

Ứng dụng có hai chiều biến thể. Chiều thứ nhất là loại thông báo: cảnh báo và bản tổng hợp. Chiều thứ hai là kênh gửi: email và SMS. Một cảnh báo có thể gửi qua email hoặc SMS; bản tổng hợp cũng có thể gửi qua một trong hai kênh.

Sơ đồ Bridge:

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -MessageChannel channel
        +deliver(recipient)
        #subject() String
        #body() String
    }
    class AlertNotification {
        <<Refined Abstraction>>
    }
    class DigestNotification {
        <<Refined Abstraction>>
    }
    class MessageChannel {
        <<Implementor>>
        +send(recipient, subject, body)
    }
    class EmailChannel {
        <<Concrete Implementor>>
    }
    class SmsChannel {
        <<Concrete Implementor>>
    }
    Notification <|-- AlertNotification
    Notification <|-- DigestNotification
    Notification --> MessageChannel : delegates
    MessageChannel <|.. EmailChannel
    MessageChannel <|.. SmsChannel
```

`Notification` giữ tham chiếu đến hợp đồng `MessageChannel`. Các lớp `AlertNotification` và `DigestNotification` mô tả nội dung nghiệp vụ. `EmailChannel` và `SmsChannel` quyết định cách gửi qua từng kênh. Cả hai phía được thiết kế để ghép với nhau.

Ví dụ Java hoàn chỉnh:

```java
import java.util.Objects;

public class BridgeVsAdapterDemo {

    // Implementor: hợp đồng chung mà abstraction cần.
    interface MessageChannel {
        void send(String recipient, String subject, String body);
    }

    // Concrete Implementor thứ nhất.
    static final class EmailChannel implements MessageChannel {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.println("EMAIL to=" + recipient
                    + " | subject=" + subject + " | body=" + body);
        }
    }

    // Concrete Implementor thứ hai.
    static final class SmsChannel implements MessageChannel {
        @Override
        public void send(String recipient, String subject, String body) {
            System.out.println("SMS to=" + recipient + " | " + subject + ": " + body);
        }
    }

    // Abstraction: giữ implementor và điều phối việc gửi.
    static abstract class Notification {
        private final MessageChannel channel;

        protected Notification(MessageChannel channel) {
            this.channel = Objects.requireNonNull(channel);
        }

        protected abstract String subject();

        protected abstract String body();

        public final void deliver(String recipient) {
            channel.send(recipient, subject(), body());
        }
    }

    // Refined Abstraction: quy tắc của cảnh báo.
    static final class AlertNotification extends Notification {
        private final String message;

        AlertNotification(MessageChannel channel, String message) {
            super(channel);
            this.message = Objects.requireNonNull(message);
        }

        @Override
        protected String subject() {
            return "Cảnh báo hệ thống";
        }

        @Override
        protected String body() {
            return "[URGENT] " + message;
        }
    }

    // Refined Abstraction: quy tắc của bản tổng hợp.
    static final class DigestNotification extends Notification {
        private final int eventCount;

        DigestNotification(MessageChannel channel, int eventCount) {
            super(channel);
            this.eventCount = eventCount;
        }

        @Override
        protected String subject() {
            return "Bản tổng hợp hoạt động";
        }

        @Override
        protected String body() {
            return "Có " + eventCount + " sự kiện trong kỳ vừa qua.";
        }
    }

    // Client và Target interface cho ví dụ Adapter.
    interface TemperatureSource {
        double readCelsius();
    }

    // Adaptee: API cũ không thể hoặc không muốn sửa.
    static final class LegacyWeatherStation {
        int readTemperatureFahrenheit() {
            return 77;
        }
    }

    // Adapter: chuyển API và đơn vị đo sang Target mà client cần.
    static final class FahrenheitSensorAdapter implements TemperatureSource {
        private final LegacyWeatherStation station;

        FahrenheitSensorAdapter(LegacyWeatherStation station) {
            this.station = Objects.requireNonNull(station);
        }

        @Override
        public double readCelsius() {
            int fahrenheit = station.readTemperatureFahrenheit();
            return (fahrenheit - 32) * 5.0 / 9.0;
        }
    }

    static final class TemperatureDashboard {
        void display(TemperatureSource source) {
            System.out.printf("Nhiệt độ: %.1f °C%n", source.readCelsius());
        }
    }

    public static void main(String[] args) {
        // Bridge: ghép các biến thể ở hai trục độc lập.
        MessageChannel email = new EmailChannel();
        MessageChannel sms = new SmsChannel();

        Notification alertByEmail = new AlertNotification(email, "CPU quá tải");
        Notification alertBySms = new AlertNotification(sms, "CPU quá tải");
        Notification digestByEmail = new DigestNotification(email, 42);

        alertByEmail.deliver("ops@example.com");
        alertBySms.deliver("0901234567");
        digestByEmail.deliver("team@example.com");

        // Adapter: biến API cũ thành Target mà dashboard mong đợi.
        LegacyWeatherStation legacyStation = new LegacyWeatherStation();
        TemperatureSource source = new FahrenheitSensorAdapter(legacyStation);
        new TemperatureDashboard().display(source);
    }
}
```

Trong phần Bridge, `AlertNotification` có thể ghép với `EmailChannel` hoặc `SmsChannel`. Khi thêm `PushChannel`, ta thêm một concrete implementor. Khi thêm `ReminderNotification`, ta thêm một refined abstraction. Hai thay đổi này không yêu cầu tạo một lớp cho từng cặp.

## 3. Ví dụ Adapter: chuyển API Fahrenheit sang Celsius

Trong phần Adapter của ví dụ, `TemperatureDashboard` chỉ biết `TemperatureSource`. Nó không thể gọi trực tiếp `LegacyWeatherStation` vì API cũ trả về `int` Fahrenheit qua phương thức `readTemperatureFahrenheit()`.

Sơ đồ Adapter:

```mermaid
classDiagram
    class TemperatureDashboard {
        +display(source)
    }
    class TemperatureSource {
        <<Target>>
        +readCelsius() double
    }
    class FahrenheitSensorAdapter {
        <<Adapter>>
        -LegacyWeatherStation station
        +readCelsius() double
    }
    class LegacyWeatherStation {
        <<Adaptee>>
        +readTemperatureFahrenheit() int
    }
    TemperatureDashboard --> TemperatureSource : expects
    TemperatureSource <|.. FahrenheitSensorAdapter
    FahrenheitSensorAdapter --> LegacyWeatherStation : wraps
```

Các vai trò trong ví dụ:

- `TemperatureSource` là **Target**: giao diện mà client cần.
- `TemperatureDashboard` là **Client**: chỉ gọi `readCelsius()`.
- `LegacyWeatherStation` là **Adaptee**: thành phần có sẵn với API khác.
- `FahrenheitSensorAdapter` là **Adapter**: hiện thực Target, giữ tham chiếu Adaptee và chuyển đổi lời gọi cũng như đơn vị đo.

Phép chuyển đổi được thực hiện bằng công thức:

\[
C = (F - 32) \times \frac{5}{9}
\]

Với giá trị Fahrenheit là 77, adapter trả về 25 độ Celsius. Dashboard không cần biết phép chuyển đổi này và cũng không cần biết lớp thư viện cũ.

Điểm quan trọng: `LegacyWeatherStation` đã tồn tại với API mà ta không muốn sửa. Adapter được viết để làm cho thành phần đó phù hợp với Target. Ta không tạo hai trục biến thể `TemperatureDashboard` và `LegacyWeatherStation` để phát triển độc lập; ta đang xử lý một sự không tương thích cụ thể.

## 4. So sánh luồng gọi trong hai ví dụ

Hai mẫu đều có thể dùng một trường tham chiếu và ủy quyền, nhưng luồng gọi thể hiện ý định khác nhau:

**Bridge:**

1. Client tạo `AlertNotification` và truyền vào một `MessageChannel`.
2. Client gọi `deliver(...)` trên abstraction.
3. Abstraction tạo nội dung theo quy tắc nghiệp vụ.
4. Abstraction gọi `channel.send(...)` qua hợp đồng implementor.
5. Concrete implementor gửi nội dung bằng API của email hoặc SMS.

**Adapter:**

1. Client nhận một `TemperatureSource`.
2. Thành phần cũ `LegacyWeatherStation` không đáp ứng Target.
3. Client được cung cấp `FahrenheitSensorAdapter` như một `TemperatureSource`.
4. Client gọi `readCelsius()`.
5. Adapter gọi `readTemperatureFahrenheit()` trên Adaptee và chuyển đổi kết quả.

| Câu hỏi khi đọc mã | Dấu hiệu Bridge | Dấu hiệu Adapter |
|---|---|---|
| Tham chiếu được truyền vào để làm gì? | Chọn một biến thể implementation cho abstraction | Giữ đối tượng có API cần chuyển đổi |
| Interface được định nghĩa vì sao? | Là hợp đồng ổn định giữa hai trục được thiết kế cùng nhau | Là Target mà client đã yêu cầu |
| Phương thức ủy quyền làm gì? | Thực hiện phần công việc nền tảng của abstraction | Chuyển lời gọi, dữ liệu, đơn vị hoặc kết quả |
| Khi thêm biến thể? | Thêm lớp ở trục tương ứng và ghép với trục còn lại | Thêm hoặc chỉnh adapter cho API cần tích hợp |
| Concrete class phụ thuộc vào ai? | Concrete implementor hiện thực hợp đồng implementor | Adapter phụ thuộc vào Adaptee cụ thể hoặc API của nó |

## 5. Đừng nhầm hai mẫu chỉ vì cả hai dùng composition

Composition không phải dấu hiệu đủ để phân biệt Bridge và Adapter. Cả hai đều có thể giữ một đối tượng khác trong trường `private final` rồi gọi phương thức trên nó. Sự khác biệt nằm ở vai trò của hai đối tượng và nguyên nhân tạo ra mối liên kết.

Trong Bridge, `Notification` được thiết kế để làm việc với bất kỳ `MessageChannel` phù hợp nào. `EmailChannel` và `SmsChannel` không phải API cũ cần sửa cho tương thích; chúng là các biến thể được thiết kế để đáp ứng hợp đồng implementor.

Trong Adapter, `FahrenheitSensorAdapter` phải biết API của `LegacyWeatherStation` để dịch lời gọi. Adaptee không cần biết Target và cũng không cần thay đổi để phục vụ dashboard. Adapter đứng giữa hai giao diện vốn không khớp nhau.

Một phép thử hữu ích là xem có thể thay đối tượng được bọc bằng một implementation khác mà không cần chuyển đổi API hay không. Nếu các concrete implementor đều tuân thủ hợp đồng được thiết kế cho abstraction, ta đang thấy cấu trúc Bridge. Nếu mỗi đối tượng cần một lớp chuyển đổi để khớp với Target, đó là Adapter.

## 6. Khi nào dùng cả Bridge và Adapter?

Hai mẫu không loại trừ nhau. Một hệ thống có thể dùng Bridge ở tầng thiết kế chính và dùng Adapter bên trong một concrete implementor để tích hợp SDK cũ.

Ví dụ, `Notification` phụ thuộc vào `MessageChannel` theo cấu trúc Bridge. Nếu nhà cung cấp SMS có SDK với phương thức `sendLegacyText(...)` và định dạng tham số riêng, `SmsChannel` có thể sử dụng một adapter quanh SDK đó:

```java
interface LegacySmsSdk {
    void sendLegacyText(String phone, String text, int priorityCode);
}

final class LegacySmsAdapter {
    private final LegacySmsSdk sdk;

    LegacySmsAdapter(LegacySmsSdk sdk) {
        this.sdk = Objects.requireNonNull(sdk);
    }

    void send(String recipient, String message) {
        sdk.sendLegacyText(recipient, message, 1);
    }
}

final class SmsChannelUsingLegacySdk implements MessageChannel {
    private final LegacySmsAdapter adapter;

    SmsChannelUsingLegacySdk(LegacySmsAdapter adapter) {
        this.adapter = Objects.requireNonNull(adapter);
    }

    @Override
    public void send(String recipient, String subject, String body) {
        adapter.send(recipient, subject + ": " + body);
    }
}
```

`SmsChannelUsingLegacySdk` vẫn là concrete implementor trong Bridge vì nó thực hiện hợp đồng `MessageChannel`. `LegacySmsAdapter` là lớp Adapter vì nó chuyển đổi cách gọi của SDK cũ. Cả hai cùng xuất hiện vì chúng giải quyết hai ranh giới khác nhau.

Không cần tạo Adapter nếu SDK đã đáp ứng trực tiếp hợp đồng `MessageChannel`. Cũng không cần tạo Bridge chỉ vì đang bọc một SDK cũ; nếu chỉ có một client cần chuyển API, một Adapter có thể đủ.

## 7. Những lựa chọn sai thường gặp

**Gọi Adapter là Bridge vì nó giữ một interface.** Hãy xác định interface đó là Implementor được thiết kế cho một abstraction hay Target mà client đã mong đợi. Việc có một trường interface không tự quyết định mẫu.

**Dùng Bridge chỉ để đổi tên phương thức của thư viện cũ.** Nếu mục tiêu duy nhất là chuyển `readTemperatureFahrenheit()` thành `readCelsius()`, Adapter mô tả đúng vấn đề hơn. Không có hai trục biến thể độc lập để Bridge tổ chức.

**Dùng Adapter để giải quyết bùng nổ lớp tổ hợp.** Nếu ứng dụng có nhiều loại thông báo và nhiều kênh gửi cùng thay đổi độc lập, việc tạo adapter cho từng cặp không xử lý được nguyên nhân. Bridge tách hai chiều và ghép bằng composition.

**Để abstraction biết API cụ thể của Adaptee.** Nếu `TemperatureDashboard` gọi trực tiếp `readTemperatureFahrenheit()`, lớp client đã phụ thuộc vào thư viện cũ và Adapter không còn bảo vệ được ranh giới.

**Để Bridge implementor chứa logic nghiệp vụ của abstraction.** `EmailChannel` không nên quyết định một thông báo là khẩn hay bản tổng hợp. Quy tắc đó thuộc các refined abstraction; implementor chỉ thực hiện việc gửi qua kênh.

**Tạo một lớp trung gian không có chuyển đổi hoặc trách nhiệm rõ ràng.** Adapter phải thực sự làm cho hai API tương thích; Bridge phải thực sự tách hai chiều biến thể. Một lớp chỉ chuyển tiếp lời gọi mà không tạo ranh giới có ý nghĩa có thể là lớp gián tiếp không cần thiết.

## 8. Quy trình chọn mẫu khi thiết kế hoặc refactor

Hãy trả lời các câu hỏi theo thứ tự:

1. Có hai chiều biến thể độc lập cần được phát triển và thay thế riêng không? Nếu có, hãy cân nhắc Bridge.
2. Có một API hiện có không khớp với giao diện mà client cần không? Nếu có, hãy cân nhắc Adapter.
3. Interface có phải hợp đồng được thiết kế cho abstraction, hay là Target do client yêu cầu?
4. Thành phần được bọc có phải concrete implementor trong cấu trúc mới, hay là Adaptee có API cũ cần chuyển đổi?
5. Nếu thêm một biến thể, ta sẽ thêm lớp ở một trục hay phải viết một lớp chuyển đổi mới cho một API khác?
6. Có thể dùng cả hai mẫu ở hai ranh giới riêng biệt không?

Một quyết định nhanh:

| Tình huống | Lựa chọn nên cân nhắc |
|---|---|
| Nhiều loại thông báo cần hoạt động với nhiều kênh gửi | Bridge |
| Dashboard cần đọc dữ liệu từ một cảm biến cũ trả về Fahrenheit | Adapter |
| Nhiều loại báo cáo cần lưu qua nhiều backend độc lập | Bridge |
| API thư viện bên thứ ba khác tên phương thức và kiểu dữ liệu so với interface nội bộ | Adapter |
| Một concrete implementor của Bridge phải gọi SDK không tương thích | Bridge ở cấu trúc chính, Adapter bên trong implementor |

Bridge tổ chức hai chiều biến thể đã được xác định trong thiết kế; Adapter chuyển đổi một thành phần hiện có để nó khớp với giao diện cần dùng. Khi nhìn vào ví dụ Java, hãy dựa vào mục tiêu của mối liên kết và hướng phụ thuộc để phân biệt, thay vì chỉ dựa vào cú pháp composition hoặc delegation.
