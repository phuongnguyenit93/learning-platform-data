# Áp dụng Bridge chỉ vì có interface và nhiều lớp hiện thực

Một interface có nhiều lớp hiện thực chưa đủ để kết luận thiết kế đang dùng Bridge. Đó có thể chỉ là đa hình, Dependency Injection, Strategy hoặc một điểm mở rộng plugin. Bridge giải quyết một vấn đề cụ thể hơn: tách **hai chiều biến thể có lý do thay đổi độc lập** thành hai hệ phân cấp, rồi nối chúng bằng composition.

Nếu chỉ có một chiều thay đổi, thêm một lớp Abstraction, một interface Implementor và nhiều concrete class có thể làm thiết kế dài dòng mà không giảm sự phụ thuộc. Bài học này chỉ ra cách phân biệt một dependency có thể thay thế với cấu trúc Bridge thực sự, cách nhận diện hai trục biến thể và cách quyết định khi nào không nên áp dụng mẫu.

## 1. Interface và nhiều implementation chứng minh điều gì?

Xét một hợp đồng lưu đơn hàng:

```java
interface OrderStore {
    void save(Order order);
    Order findById(String id);
}

final class SqlOrderStore implements OrderStore {
    // Lưu và truy vấn qua cơ sở dữ liệu SQL.
}

final class InMemoryOrderStore implements OrderStore {
    // Lưu trong bộ nhớ, thường dùng cho kiểm thử.
}
```

`OrderStore` cùng hai lớp hiện thực cho thấy client có thể phụ thuộc vào một hợp đồng thay vì một lớp cụ thể. Ứng dụng có thể inject `SqlOrderStore` ở môi trường thật và `InMemoryOrderStore` trong test. Đây là đa hình và Dependency Injection hữu ích, nhưng chưa tự động là Bridge.

Trong ví dụ này, ta mới thấy một chiều biến thể: cách lưu đơn hàng. Nếu mô hình đơn hàng và hành vi nghiệp vụ không tạo thành một hệ phân cấp cần mở rộng độc lập với nhiều chiều lưu trữ, chưa có lý do rõ ràng để thêm một hệ Abstraction riêng chỉ nhằm gọi `OrderStore`.

Một interface có thể có một, hai hoặc hàng chục implementation. Số lượng implementation không phải tiêu chí quyết định Bridge. Điều quan trọng là **có hai trục biến thể độc lập cần phối hợp hay không**.

## 2. Bridge giải quyết vấn đề gì?

Bridge phù hợp khi một khái niệm cấp cao có nhiều biến thể, đồng thời cơ chế thực thi của nó cũng có nhiều biến thể. Hai chiều có thể phát triển riêng và cần được kết hợp linh hoạt.

Ví dụ hệ thống thông báo có hai chiều:

- **Loại thông báo (Abstraction):** thông báo giao dịch, thông báo tiếp thị, thông báo bảo mật.
- **Kênh gửi (Implementor):** email, SMS, push notification.

Nếu dùng kế thừa để mã hóa mọi cặp, hệ thống có thể tạo `TransactionEmail`, `TransactionSms`, `MarketingEmail`, `MarketingSms` và tiếp tục khi có loại thông báo hoặc kênh mới. Với `m` loại thông báo và `n` kênh, số lớp kết hợp có thể tăng theo `m × n`.

Bridge tách hai chiều thành hai hệ phân cấp:

```mermaid
classDiagram
    class Notification {
        <<Abstraction>>
        -NotificationSender sender
        +send()
    }
    class TransactionNotification {
        <<Refined Abstraction>>
    }
    class MarketingNotification {
        <<Refined Abstraction>>
    }
    class SecurityNotification {
        <<Refined Abstraction>>
    }
    class NotificationSender {
        <<Implementor>>
        +deliver(recipient, subject, body)
    }
    class EmailSender {
        <<Concrete Implementor>>
    }
    class SmsSender {
        <<Concrete Implementor>>
    }
    class PushSender {
        <<Concrete Implementor>>
    }
    Notification <|-- TransactionNotification
    Notification <|-- MarketingNotification
    Notification <|-- SecurityNotification
    NotificationSender <|.. EmailSender
    NotificationSender <|.. SmsSender
    NotificationSender <|.. PushSender
    Notification o--> NotificationSender : composition
```

Client chọn loại thông báo và truyền vào một sender tương thích. `Notification` quản lý nội dung và hành vi cấp cao; `NotificationSender` định nghĩa hợp đồng chuyển phát. Loại thông báo không cần biết chi tiết SMTP, nhà cung cấp SMS hoặc API push.

## 3. Năm dấu hiệu cần có trước khi gọi thiết kế là Bridge

Không nhất thiết mọi dấu hiệu đều phải thể hiện bằng một số lượng lớp cố định, nhưng cần trả lời được các câu hỏi sau:

1. **Có hai khái niệm biến thể riêng không?** Một chiều mô tả hành vi cấp cao mà client sử dụng; chiều kia mô tả cơ chế thực hiện hành vi đó.
2. **Mỗi chiều có lý do thay đổi riêng không?** Ví dụ thêm loại thông báo do nghiệp vụ yêu cầu, còn thêm kênh gửi do nền tảng hoặc nhà cung cấp thay đổi.
3. **Hai chiều có cần kết hợp chéo không?** Một loại thông báo có thể dùng nhiều kênh, và một kênh có thể phục vụ nhiều loại thông báo.
4. **Có thể xác định hợp đồng Implementor ổn định không?** Abstraction biết những thao tác nền tảng cần ủy quyền mà không cần biết concrete class.
5. **Tách hai chiều có giảm sửa đổi lan truyền không?** Thêm một loại ở một chiều có thể không buộc sửa các lớp ở chiều còn lại.

Nếu chỉ có một họ thuật toán thay thế cho một nhiệm vụ, Strategy có thể là lựa chọn trực tiếp hơn. Nếu chỉ cần làm cho một API cũ tương thích với API client, Adapter có thể phù hợp hơn. Nếu chỉ cần inject một dependency có nhiều implementation, interface và DI có thể đã đủ.

## 4. Ví dụ Bridge hoàn chỉnh bằng Java

Đoạn mã sau minh họa hai chiều biến thể thực sự: loại thông báo và kênh chuyển phát. Các loại thông báo mở rộng `Notification`; các kênh gửi hiện thực `NotificationSender`. Abstraction giữ sender qua constructor và ủy quyền thao tác gửi.

```java
import java.util.Objects;

public class BridgeWhenNeededDemo {
    // Implementor: hợp đồng chuyển phát mà Notification cần.
    interface NotificationSender {
        void deliver(String recipient, String subject, String body);
    }

    // Concrete Implementor: kênh email.
    static final class EmailSender implements NotificationSender {
        @Override
        public void deliver(String recipient, String subject, String body) {
            System.out.println("[EMAIL] To: " + recipient);
            System.out.println("Subject: " + subject);
            System.out.println(body);
        }
    }

    // Concrete Implementor: kênh SMS.
    static final class SmsSender implements NotificationSender {
        @Override
        public void deliver(String recipient, String subject, String body) {
            System.out.println("[SMS] To: " + recipient);
            System.out.println(subject + ": " + body);
        }
    }

    // Abstraction: giữ sender và điều phối hành vi cấp cao.
    abstract static class Notification {
        private final NotificationSender sender;
        private final String recipient;

        protected Notification(NotificationSender sender, String recipient) {
            this.sender = Objects.requireNonNull(sender, "sender");
            this.recipient = Objects.requireNonNull(recipient, "recipient");
        }

        public final void send() {
            sender.deliver(recipient, subject(), message());
        }

        protected abstract String subject();
        protected abstract String message();
    }

    // Refined Abstraction: nội dung thông báo giao dịch.
    static final class TransactionNotification extends Notification {
        private final String transactionId;

        TransactionNotification(
            NotificationSender sender, String recipient, String transactionId
        ) {
            super(sender, recipient);
            this.transactionId = Objects.requireNonNull(transactionId, "transactionId");
        }

        @Override
        protected String subject() {
            return "Xác nhận giao dịch";
        }

        @Override
        protected String message() {
            return "Giao dịch " + transactionId + " đã hoàn tất.";
        }
    }

    // Refined Abstraction: nội dung thông báo tiếp thị.
    static final class MarketingNotification extends Notification {
        private final String campaignName;

        MarketingNotification(
            NotificationSender sender, String recipient, String campaignName
        ) {
            super(sender, recipient);
            this.campaignName = Objects.requireNonNull(campaignName, "campaignName");
        }

        @Override
        protected String subject() {
            return "Ưu đãi mới";
        }

        @Override
        protected String message() {
            return "Khám phá chương trình " + campaignName + ".";
        }
    }

    // Client dùng API Abstraction, không phụ thuộc sender cụ thể.
    static void notifyCustomer(Notification notification) {
        notification.send();
    }

    public static void main(String[] args) {
        Notification transactionByEmail = new TransactionNotification(
            new EmailSender(), "customer@example.com", "TX-1042"
        );

        Notification transactionBySms = new TransactionNotification(
            new SmsSender(), "+84901234567", "TX-1043"
        );

        Notification marketingByEmail = new MarketingNotification(
            new EmailSender(), "member@example.com", "Mùa hè"
        );

        notifyCustomer(transactionByEmail);
        notifyCustomer(transactionBySms);
        notifyCustomer(marketingByEmail);
    }
}
```

Lưu mã vào `BridgeWhenNeededDemo.java`, sau đó biên dịch và chạy bằng JDK 8 trở lên:

```bash
javac BridgeWhenNeededDemo.java
java BridgeWhenNeededDemo
```

Ví dụ tạo ba tổ hợp khác nhau mà không cần các lớp `TransactionEmailNotification`, `TransactionSmsNotification` hoặc `MarketingEmailNotification`. Nếu thêm `PushSender`, các loại thông báo hiện có có thể dùng lại. Nếu thêm `SecurityNotification`, nó có thể nhận bất kỳ sender nào hiện thực `NotificationSender`.

### Đối chiếu vai trò

| Vai trò | Thành phần | Trách nhiệm |
|---|---|---|
| Abstraction | `Notification` | API `send()`, giữ sender và điều phối hành vi cấp cao. |
| Refined Abstraction | `TransactionNotification`, `MarketingNotification` | Cung cấp nội dung theo loại thông báo. |
| Implementor | `NotificationSender` | Hợp đồng chuyển phát. |
| Concrete Implementor | `EmailSender`, `SmsSender` | Thực hiện chuyển phát qua từng kênh. |
| Client | `notifyCustomer(...)`, `main(...)` | Gọi API cấp cao và cấu hình các tổ hợp. |

## 5. Các trường hợp thường bị nhận nhầm là Bridge

### Trường hợp A: một context và nhiều thuật toán — thường là Strategy

```java
interface DiscountStrategy {
    double apply(double subtotal);
}

final class RegularDiscount implements DiscountStrategy {
    public double apply(double subtotal) {
        return subtotal;
    }
}

final class SeasonalDiscount implements DiscountStrategy {
    public double apply(double subtotal) {
        return subtotal * 0.9;
    }
}

final class Checkout {
    private final DiscountStrategy discount;

    Checkout(DiscountStrategy discount) {
        this.discount = discount;
    }

    double total(double subtotal) {
        return discount.apply(subtotal);
    }
}
```

`Checkout` có thể thay thuật toán giảm giá, nhưng ví dụ chỉ có một chiều biến thể: chính sách tính giảm giá. Nếu không có một hệ phân cấp abstraction thứ hai cần phát triển độc lập, Strategy đã diễn tả đúng mục tiêu.

### Trường hợp B: một interface repository và nhiều adapter hạ tầng — chưa chắc là Bridge

`OrderStore` với `SqlOrderStore` và `InMemoryOrderStore` có thể là một abstraction ở tầng domain để tách domain khỏi persistence. Đây là thiết kế tốt, nhưng không nhất thiết là Bridge. Nếu không có hai hệ phân cấp biến thể cần kết hợp chéo, gọi nó là Bridge không giúp làm rõ thiết kế.

### Trường hợp C: bọc API cũ — thường là Adapter

Nếu `SmsGatewayAdapter` hiện thực interface gửi tin nhắn mà ứng dụng mong đợi, rồi chuyển lời gọi sang `OldVendorClient.sendTextMessage(...)`, trách nhiệm chính là thích nghi một API có sẵn. Nó là Adapter, dù lớp này cũng dùng composition và interface.

### Trường hợp D: chỉ có một implementation ổn định

Nếu `ReportExporter` luôn dùng một `LocalFileDestination`, không có yêu cầu thay nền tảng, không có kế hoạch hỗ trợ destination khác và không có lợi ích kiểm thử rõ ràng từ abstraction, thêm một interface Implementor chỉ để có sơ đồ Bridge có thể là chi phí không cần thiết.

## 6. Bảng quyết định: interface hiện có có cần Bridge không?

| Tình huống quan sát | Thiết kế có thể phù hợp | Vì sao |
|---|---|---|
| Một context cần thay thuật toán cho cùng một nhiệm vụ | Strategy | Có một điểm thay thế thuật toán. |
| Client cần dùng API cũ không tương thích | Adapter | Cần chuyển đổi giữa Target và Adaptee. |
| Chỉ cần chọn một implementation qua DI | Interface + Dependency Injection | Một dependency có thể thay thế đã đủ. |
| Hai chiều biến thể có thể phát triển và kết hợp độc lập | Bridge | Cần tách hai hệ phân cấp và nối bằng composition. |
| Không có biến thể thực tế hoặc lý do thay đổi riêng | Thiết kế đơn giản hiện tại | Tránh thêm indirection không đem lại lợi ích. |

Một câu hỏi kiểm tra hữu ích là: **Nếu ngày mai thêm một biến thể ở chiều thứ nhất, có cần sửa các lớp ở chiều thứ hai không? Và nếu thêm biến thể ở chiều thứ hai thì sao?** Nếu cả hai chiều đều có thể mở rộng riêng qua cùng hợp đồng, Bridge có thể phù hợp. Nếu chỉ một câu trả lời có ý nghĩa, hãy cân nhắc một mẫu đơn giản hơn.

## 7. Những lỗi khi áp dụng Bridge chỉ vì thấy interface

- **Đổi tên interface thành Implementor rồi kết luận đã có Bridge:** vai trò được xác định bởi mục tiêu và quan hệ, không phải tên kiểu.
- **Tạo một Abstraction giả không có hành vi cấp cao:** lớp này chỉ chuyển tiếp mọi phương thức một-một và không đại diện cho một chiều biến thể thực sự.
- **Tạo nhiều concrete implementation nhưng chỉ để phục vụ test:** test double có thể là lý do dùng interface, nhưng không tự tạo ra hai chiều biến thể.
- **Chỉ có một chiều thay đổi:** nếu chỉ có nhiều thuật toán cho một nhiệm vụ, Strategy thường trực tiếp hơn.
- **Tạo lớp cho mọi cặp trở lại:** các lớp như `TransactionEmail`, `TransactionSms`, `MarketingEmail` cho thấy hai chiều vẫn bị ghép vào tên và kế thừa.
- **Abstraction kiểm tra concrete class:** các nhánh `instanceof EmailSender` hoặc `instanceof SmsSender` làm rò rỉ chi tiết implementor.
- **Hợp đồng Implementor quá rộng:** interface gom các thao tác không liên quan khiến mọi concrete class phải hỗ trợ năng lực mà chúng không có.
- **Trừu tượng hóa trước khi có lý do:** một khả năng tương lai chưa rõ ràng có thể không đáng để thêm hệ phân cấp ngay hôm nay.

## 8. Đánh giá Bridge bằng các kịch bản thay đổi

Đừng chỉ xem sơ đồ lớp. Hãy thử ít nhất hai thay đổi độc lập:

| Kịch bản | Với Bridge | Dấu hiệu thiết kế chưa tách tốt |
|---|---|---|
| Thêm `PushSender` | Thêm một Concrete Implementor; các loại thông báo không cần sửa. | Mỗi loại thông báo phải thêm nhánh riêng cho push. |
| Thêm `SecurityNotification` | Thêm một Refined Abstraction; các sender không cần sửa nếu hợp đồng đủ dùng. | Mỗi sender phải thêm phương thức riêng chỉ để nhận diện loại thông báo. |
| Thay cách kết nối SMTP | Sửa nội bộ `EmailSender` hoặc thay implementation email. | `TransactionNotification` và `MarketingNotification` phải sửa theo thư viện SMTP. |
| Thay chính sách nội dung tiếp thị | Sửa `MarketingNotification` hoặc collaborator chính sách cấp cao. | Các sender phải biết quy tắc chiến dịch. |

Nếu mỗi thay đổi đều làm nhiều lớp ở cả hai phía phải sửa, hãy tìm phụ thuộc concrete class, interface phình to hoặc logic đang nằm sai trách nhiệm. Bridge không đảm bảo mọi thay đổi chỉ chạm đúng một file, nhưng cần làm rõ vì sao mỗi thành phần thay đổi.

## 9. Chi phí cũng là một phần của quyết định

Bridge thêm interface, composition, wiring và đôi khi thêm factory hoặc cấu hình. Đó là chi phí thực. Trước khi áp dụng, hãy so sánh lợi ích dự kiến với chi phí này:

- Có bao nhiêu biến thể ở mỗi chiều và chúng có khả năng tăng không?
- Có cần kết hợp chéo hay các biến thể luôn đi thành cặp cố định?
- Hai chiều có đội ngũ, nền tảng hoặc nhịp phát triển khác nhau không?
- Tách chúng có giảm sửa đổi lan truyền hoặc lớp lặp không?
- API Implementor có thể giữ ổn định mà không gom quá nhiều trách nhiệm không?
- Người đọc mã có hiểu rõ hơn sau khi thêm một lớp gián tiếp không?

Nếu hai chiều luôn thay đổi cùng nhau và không có nhu cầu kết hợp chéo, một hệ phân cấp đơn giản có thể dễ đọc hơn. Không cần ép mọi thiết kế có interface vào Bridge.

## 10. Checklist trước khi áp dụng

1. Liệt kê rõ chiều Abstraction và chiều Implementor bằng tên miền nghiệp vụ cụ thể.
2. Ghi một lý do thay đổi độc lập cho từng chiều.
3. Liệt kê các tổ hợp chéo mà sản phẩm cần hỗ trợ.
4. Xác định API cấp cao mà client cần và các thao tác nền tảng mà Abstraction phải ủy quyền.
5. Kiểm tra hợp đồng Implementor có ổn định, đủ nhỏ và không chứa chính sách nghiệp vụ không.
6. Thử kịch bản thêm biến thể ở từng chiều; ghi nhận lớp nào cần sửa.
7. So sánh với Strategy, Adapter hoặc interface + DI đơn giản.
8. Chỉ giữ Bridge nếu cấu trúc hai chiều làm giảm phụ thuộc hoặc chi phí mở rộng đủ rõ.

## 11. Ghi nhớ

- Interface và nhiều implementation chỉ chứng minh có đa hình hoặc một dependency có thể thay thế; chúng không tự chứng minh có Bridge.
- Bridge cần hai chiều biến thể có lý do thay đổi riêng: Abstraction và Implementor.
- Hai chiều cần có khả năng kết hợp chéo qua composition thay vì tạo lớp cho mọi cặp.
- Dùng Strategy cho một họ thuật toán thay thế; dùng Adapter để chuyển đổi API không tương thích; dùng interface + DI khi chỉ cần thay một dependency.
- Không tạo Abstraction hoặc Implementor giả chỉ để khớp sơ đồ mẫu.
- Đánh giá bằng các kịch bản thêm biến thể ở cả hai chiều và cân nhắc chi phí indirection trước khi áp dụng.
