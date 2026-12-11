# Chọn kế thừa hoặc kết hợp dựa trên quan hệ và nhu cầu thay đổi

Khi một lớp cần sử dụng hành vi của lớp khác, có hai cách tổ chức phổ biến: **kế thừa (inheritance)** và **kết hợp (composition)**. Kế thừa tạo quan hệ giữa lớp cha và lớp con; kết hợp tạo một đối tượng bằng cách giữ và phối hợp các đối tượng cộng tác. Lựa chọn này ảnh hưởng trực tiếp đến mức độ liên kết, khả năng thay đổi, kiểm thử và tái sử dụng.

Không nên chọn kế thừa chỉ để tránh viết lại vài dòng mã. Kế thừa phù hợp khi lớp con thực sự là một dạng của lớp cha và có thể thay thế lớp cha mà vẫn giữ hợp đồng hành vi. Kết hợp thường phù hợp khi một thành phần cần sử dụng một khả năng có thể thay đổi độc lập, cần thay implementation hoặc phối hợp nhiều trách nhiệm.

Với thiết kế liên kết lỏng, câu hỏi quan trọng là: **quan hệ giữa hai khái niệm có thực sự là “là một” (is-a), hay một đối tượng chỉ “có” hoặc “sử dụng” khả năng của đối tượng khác (has-a/uses-a)?** Sau đó cần xem xét những phần nào có khả năng thay đổi cùng nhau và phần nào cần được thay thế độc lập.

## 1. Hai cách tổ chức khác nhau

### Kế thừa: mở rộng một kiểu có sẵn

Kế thừa lớp cho phép lớp con nhận thuộc tính và hành vi từ lớp cha, rồi bổ sung hoặc ghi đè một phần hành vi. Ví dụ, nếu SavingsAccount thực sự là một loại BankAccount, nó có thể kế thừa hợp đồng tài khoản chung và bổ sung quy tắc tính lãi.

~~~java
public abstract class BankAccount {
    private final AccountId id;
    private Money balance;

    protected BankAccount(AccountId id, Money openingBalance) {
        this.id = id;
        this.balance = openingBalance;
    }

    public AccountId id() {
        return id;
    }

    public Money balance() {
        return balance;
    }

    public void deposit(Money amount) {
        if (!amount.isPositive()) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        balance = balance.add(amount);
    }

    public abstract void applyPeriodicRules();
}

public final class SavingsAccount extends BankAccount {
    private final Percentage interestRate;

    public SavingsAccount(
            AccountId id,
            Money openingBalance,
            Percentage interestRate
    ) {
        super(id, openingBalance);
        this.interestRate = interestRate;
    }

    @Override
    public void applyPeriodicRules() {
        Money interest = balance().multiply(interestRate);
        deposit(interest);
    }
}
~~~

Ví dụ này giả định mọi SavingsAccount đều đáp ứng hợp đồng BankAccount: có số dư, nhận tiền gửi hợp lệ và có thể áp dụng quy tắc định kỳ. Lớp con chuyên biệt hóa một khái niệm miền đã có.

### Kết hợp: ghép hành vi từ các thành phần cộng tác

Kết hợp cho phép một lớp giữ tham chiếu đến các đối tượng khác và ủy quyền công việc cho chúng. Ví dụ, dịch vụ thanh toán cần một cổng thanh toán, nhưng không nhất thiết phải là một loại cổng thanh toán:

~~~java
public final class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = paymentPort;
    }

    public PaymentOutcome checkout(Order order) {
        return paymentPort.collect(
                order.id(),
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );
    }
}
~~~

CheckoutService có một PaymentPort. Nó sử dụng khả năng thanh toán qua hợp đồng, còn implementation có thể là adapter của nhà cung cấp A, nhà cung cấp B hoặc fake trong kiểm thử. Cách tổ chức này cho phép thay đổi implementation mà không thay đổi quan hệ miền giữa Checkout và Order.

~~~mermaid
classDiagram
    class CheckoutService {
        -PaymentPort paymentPort
        +checkout(Order) PaymentOutcome
    }
    class PaymentPort {
        <<interface>>
        +collect(OrderId, Money, PaymentRequestId) PaymentOutcome
    }
    class ProviderAPaymentAdapter
    class ProviderBPaymentAdapter
    CheckoutService --> PaymentPort : uses
    ProviderAPaymentAdapter ..|> PaymentPort
    ProviderBPaymentAdapter ..|> PaymentPort
~~~

Kế thừa biểu đạt quan hệ phân loại và khả năng thay thế theo kiểu. Kết hợp biểu đạt quan hệ cộng tác và phân chia trách nhiệm. Hai cách có thể cùng xuất hiện trong một thiết kế, nhưng cần được dùng đúng mục đích.

## 2. Bắt đầu từ quan hệ trong miền, không bắt đầu từ mã dùng chung

Trước khi chọn kế thừa, hãy diễn đạt quan hệ bằng ngôn ngữ của miền:

- “Một tài khoản tiết kiệm là một tài khoản ngân hàng” có thể là quan hệ is-a.
- “Một dịch vụ checkout có một cổng thanh toán” là quan hệ has-a/uses-a.
- “Một báo cáo có thể được định dạng bằng CSV hoặc PDF” thường là một khả năng có thể thay thế, phù hợp với composition qua một interface.
- “Một đơn hàng có địa chỉ giao hàng” là quan hệ has-a; địa chỉ không phải một loại đơn hàng.

Nếu câu “X là một Y” nghe hợp lý trong ngôn ngữ miền, đó mới chỉ là dấu hiệu ban đầu. Cần kiểm tra thêm xem X có tuân thủ mọi cam kết hành vi của Y hay không. Ví dụ, “hình vuông là hình chữ nhật” đúng trong toán học, nhưng mô hình lớp Square extends Rectangle có thể không phù hợp nếu Rectangle cho phép thay đổi chiều rộng và chiều cao độc lập.

Không nên dùng kế thừa để biểu diễn:

- Một lớp cần gọi dịch vụ khác.
- Một đối tượng chứa một phần dữ liệu của đối tượng khác.
- Một khả năng có thể bật/tắt hoặc thay implementation theo cấu hình.
- Hai lớp chỉ tình cờ có một số phương thức giống nhau.
- Quan hệ “được xây dựng từ” hoặc “sử dụng” giữa các thành phần.

Những quan hệ đó thường phù hợp với composition, delegation hoặc một abstraction nhỏ.

## 3. Kiểm tra khả năng thay thế theo Liskov Substitution Principle

Liskov Substitution Principle (LSP) yêu cầu một đối tượng của kiểu con có thể được dùng ở nơi mong đợi kiểu cha mà không phá vỡ các cam kết hành vi của kiểu cha. Chữ ký phương thức giống nhau là chưa đủ; điều kiện đầu vào, kết quả, bất biến và hành vi lỗi cũng phải tương thích.

Một lớp con không nên:

- Yêu cầu điều kiện đầu vào chặt hơn đáng kể so với hợp đồng lớp cha.
- Không thực hiện một thao tác mà lớp cha cam kết hỗ trợ.
- Trả kết quả yếu hơn hoặc vi phạm bất biến mà consumer dựa vào.
- Ném ngoại lệ bất ngờ cho một thao tác hợp lệ theo hợp đồng lớp cha.
- Thay đổi trạng thái theo cách khiến các thao tác kế tiếp không còn đúng như cam kết.

Ví dụ kinh điển là mô hình hình chữ nhật có thể thay đổi chiều rộng và chiều cao độc lập:

~~~java
public class Rectangle {
    protected int width;
    protected int height;

    public void setWidth(int width) {
        this.width = width;
    }

    public void setHeight(int height) {
        this.height = height;
    }

    public int area() {
        return width * height;
    }
}

public final class Square extends Rectangle {
    @Override
    public void setWidth(int width) {
        this.width = width;
        this.height = width;
    }

    @Override
    public void setHeight(int height) {
        this.width = height;
        this.height = height;
    }
}
~~~

Consumer có thể giả định rằng gọi setWidth(5) chỉ thay đổi chiều rộng. Với Square, chiều cao cũng thay đổi. Lớp con vi phạm kỳ vọng mà hợp đồng Rectangle đã tạo ra.

~~~java
void resizeToFiveByFour(Rectangle rectangle) {
    rectangle.setWidth(5);
    rectangle.setHeight(4);
    assertEquals(20, rectangle.area());
}
~~~

Hàm trên hoạt động với Rectangle thông thường nhưng không giữ được kết quả mong đợi với Square. Vấn đề không nằm ở cú pháp Java; mô hình kế thừa đã tạo ra một quan hệ thay thế không phù hợp với hành vi.

Có thể mô hình hóa hình chữ nhật và hình vuông như hai kiểu hình độc lập cùng thực hiện một hợp đồng chỉ đọc Shape:

~~~java
public interface Shape {
    int area();
}

public record RectangleShape(int width, int height) implements Shape {
    @Override
    public int area() {
        return width * height;
    }
}

public record SquareShape(int side) implements Shape {
    @Override
    public int area() {
        return side * side;
    }
}
~~~

Consumer cần tính diện tích chỉ phụ thuộc vào Shape. Nó không giả định mọi hình đều có thể thay đổi chiều rộng và chiều cao theo cùng một cách.

## 4. Khi nào kế thừa là lựa chọn phù hợp?

Kế thừa có thể là lựa chọn tốt khi các điều kiện sau được đáp ứng:

1. Có quan hệ phân loại thực sự trong miền: lớp con là một dạng của lớp cha.
2. Lớp con có thể tuân thủ hợp đồng hành vi của lớp cha.
3. Phần chung của lớp cha ổn định và có cùng ý nghĩa đối với các lớp con.
4. Các điểm mở rộng được thiết kế rõ; lớp cha không buộc lớp con phụ thuộc vào chi tiết nội bộ mong manh.
5. Lợi ích của quan hệ kiểu và đa hình lớn hơn chi phí gắn kết với lớp cha.

Một ví dụ khác là các loại tài khoản có chung bất biến về định danh và số dư, nhưng mỗi loại có chính sách định kỳ riêng. Nếu mọi loại tài khoản thực sự tuân thủ cùng hợp đồng thao tác, một lớp cha hoặc interface chung có thể giúp consumer làm việc với BankAccount mà không cần biết loại cụ thể.

Kế thừa cũng hữu ích khi một framework cung cấp điểm mở rộng rõ ràng qua abstract base class hoặc Template Method. Khi đó, cần đọc kỹ hợp đồng của lớp cha, các hook được phép ghi đè và các bất biến mà framework yêu cầu.

### Rủi ro của lớp cha không ổn định

Thay đổi lớp cha có thể ảnh hưởng đến tất cả lớp con:

- Thêm phương thức trừu tượng buộc các lớp con phải triển khai.
- Thay đổi thứ tự gọi hook có thể làm thay đổi hành vi của subclass.
- Thay đổi constructor hoặc trạng thái protected có thể phá vỡ lớp con.
- Thêm một bất biến mới có thể khiến một lớp con không còn hợp lệ.
- Thay đổi cách đồng bộ hoặc vòng đời có thể gây lỗi khi lớp con ghi đè phương thức.

Đây là lý do lớp cha nên có hợp đồng nhỏ, ổn định và được kiểm thử với các lớp con. Tránh để lớp cha phơi quá nhiều trạng thái protected hoặc yêu cầu subclass hiểu thứ tự nội bộ phức tạp.

## 5. Khi nào kết hợp là lựa chọn phù hợp?

Composition thường phù hợp khi:

- Một lớp cần sử dụng khả năng của một thành phần khác.
- Implementation có thể thay đổi theo môi trường, cấu hình hoặc thời điểm chạy.
- Các hành vi cần được phối hợp theo nhiều tổ hợp khác nhau.
- Trách nhiệm có vòng đời hoặc lý do thay đổi riêng.
- Không tồn tại quan hệ is-a đáng tin cậy.
- Muốn kiểm thử lớp sử dụng bằng fake hoặc stub mà không dựng implementation thật.

Ví dụ, một bộ xuất báo cáo có thể thay đổi định dạng, cách nén, cách mã hóa và nơi lưu trữ. Nếu dùng kế thừa cho mọi tổ hợp, số lớp con có thể tăng nhanh:

~~~text
CsvExporter
PdfExporter
CompressedCsvExporter
EncryptedCsvExporter
CompressedEncryptedCsvExporter
EncryptedPdfExporter
...
~~~

Mỗi trục biến thể làm phát sinh thêm các subclass. Khi có nhiều trục thay đổi độc lập, composition giúp ghép các chiến lược:

~~~java
public interface ReportFormatter {
    byte[] format(Report report);
}

public interface ContentCompressor {
    byte[] compress(byte[] content);
}

public interface ContentEncryptor {
    byte[] encrypt(byte[] content);
}

public interface ReportDestination {
    void write(String name, byte[] content);
}

public final class ReportExporter {
    private final ReportFormatter formatter;
    private final ContentCompressor compressor;
    private final ContentEncryptor encryptor;
    private final ReportDestination destination;

    public ReportExporter(
            ReportFormatter formatter,
            ContentCompressor compressor,
            ContentEncryptor encryptor,
            ReportDestination destination
    ) {
        this.formatter = formatter;
        this.compressor = compressor;
        this.encryptor = encryptor;
        this.destination = destination;
    }

    public void export(Report report, String name) {
        byte[] content = formatter.format(report);
        content = compressor.compress(content);
        content = encryptor.encrypt(content);
        destination.write(name, content);
    }
}
~~~

ReportExporter phối hợp các khả năng. Mỗi thành phần có thể thay đổi độc lập và được cung cấp từ composition root. Ví dụ này giả định nén rồi mã hóa là thứ tự chính sách đã chọn; nếu thứ tự hoặc việc bật/tắt một bước là quyết định nghiệp vụ/cấu hình, cần biểu diễn rõ trong use case hoặc pipeline thay vì để người gọi tự ghép tùy tiện.

Composition không miễn phí. Nếu chia mọi thao tác thành interface quá nhỏ, lớp điều phối có thể phải giữ quá nhiều dependency và luồng gọi khó theo dõi. Hãy tách theo khả năng có ý nghĩa, có lý do thay đổi riêng và có thể được thay thế hoặc kiểm thử độc lập.

## 6. So sánh theo nhu cầu thay đổi

| Tiêu chí | Kế thừa | Kết hợp |
| --- | --- | --- |
| Quan hệ chính | “Là một” kiểu tổng quát | “Có” hoặc “sử dụng” thành phần khác |
| Tái sử dụng | Kế thừa trạng thái và hành vi | Ủy quyền cho collaborator |
| Thay đổi implementation | Có thể ảnh hưởng toàn bộ lớp con | Có thể thay collaborator qua hợp đồng |
| Mở rộng hành vi | Ghi đè hoặc mở rộng hook của lớp cha | Thay hoặc ghép các chiến lược |
| Kiểm thử | Cần kiểm tra hợp đồng thay thế của từng lớp con | Có thể thay collaborator bằng fake |
| Rủi ro | Lớp cha mong manh, vi phạm LSP, phân cấp sâu | Quá nhiều đối tượng, wiring và delegation |
| Phù hợp | Phân loại miền ổn định và hành vi thay thế được | Khả năng biến động, trách nhiệm độc lập, nhiều tổ hợp |

Một cách quyết định nhanh:

- Nếu thay đổi yêu cầu chủ yếu là “thêm một loại con mới” trong cùng một phân loại ổn định, kế thừa có thể hợp lý.
- Nếu thay đổi yêu cầu là “thay cách thực hiện một khả năng” hoặc “kết hợp nhiều khả năng theo cấu hình”, composition thường phù hợp hơn.
- Nếu lớp con phải tắt hoặc vô hiệu hóa nhiều hành vi của lớp cha, quan hệ kế thừa có thể không đúng.
- Nếu các lớp chỉ chia sẻ vài dòng mã nhưng không cùng ngữ nghĩa, hãy cân nhắc tách helper hoặc collaborator thay vì tạo lớp cha.

## 7. Kế thừa interface khác với kế thừa implementation

Khi nói đến kế thừa, cần phân biệt:

- **Kế thừa implementation:** lớp con mở rộng lớp cha và nhận trạng thái, phương thức hoặc hành vi có sẵn.
- **Thực hiện interface:** lớp cung cấp một implementation cho hợp đồng; nó không nhất thiết kế thừa trạng thái hoặc mã của interface.

~~~java
public interface PaymentPort {
    PaymentOutcome collect(OrderId orderId, Money amount);
}

public final class BankPaymentAdapter implements PaymentPort {
    @Override
    public PaymentOutcome collect(OrderId orderId, Money amount) {
        // Giao tiếp với ngân hàng và ánh xạ kết quả
        return PaymentOutcome.pending();
    }
}
~~~

BankPaymentAdapter có quan hệ subtype với PaymentPort vì nó cam kết thực hiện hợp đồng. Đây là đa hình dựa trên abstraction, thường hỗ trợ liên kết lỏng. Nó khác với việc kế thừa một lớp cơ sở chứa nhiều trạng thái và hành vi nội bộ.

Interface cũng cần được thiết kế ổn định. Nếu một interface gom nhiều trách nhiệm không liên quan, mọi implementation có thể phải phụ thuộc vào các phương thức không cần dùng. Áp dụng Interface Segregation Principle để chia hợp đồng theo nhu cầu consumer, nhưng không chia nhỏ đến mức mỗi thao tác đều có một interface riêng không mang ý nghĩa.

## 8. Kết hợp với Strategy, Decorator và Template Method

Một số mẫu thiết kế giúp triển khai lựa chọn giữa kế thừa và kết hợp:

| Mẫu | Cách tổ chức | Khi phù hợp |
| --- | --- | --- |
| Strategy | Kết hợp một thuật toán qua interface và thay implementation | Có nhiều chính sách hoặc thuật toán có thể thay thế |
| Decorator | Bọc một hợp đồng bằng đối tượng khác để bổ sung hành vi | Cần thêm cache, logging, đo thời gian hoặc kiểm soát mà không sửa lớp gốc |
| Adapter | Kết hợp và chuyển đổi một API sang hợp đồng mà consumer cần | Tích hợp thư viện hoặc hệ thống ngoài |
| Template Method | Lớp cha định nghĩa khung xử lý, lớp con ghi đè các bước mở rộng | Quy trình chung ổn định, các bước biến thể có hợp đồng rõ |

Strategy thường dùng composition để chọn hành vi:

~~~java
public interface ShippingCostPolicy {
    Money calculate(Shipment shipment);
}

public final class CheckoutPricing {
    private final ShippingCostPolicy shippingPolicy;

    public CheckoutPricing(ShippingCostPolicy shippingPolicy) {
        this.shippingPolicy = shippingPolicy;
    }

    public Money total(Order order, Shipment shipment) {
        return order.subtotal().add(shippingPolicy.calculate(shipment));
    }
}
~~~

CheckoutPricing không cần biết chính sách vận chuyển là tiêu chuẩn, ưu tiên hay miễn phí. Composition root hoặc một quy tắc lựa chọn có thể cung cấp strategy phù hợp.

Template Method dùng kế thừa có thể hợp lý nếu khung thuật toán ổn định và các hook có hợp đồng rõ:

~~~java
public abstract class ImportJob {
    public final void run() {
        byte[] input = readInput();
        List<Record> records = parse(input);
        validate(records);
        persist(records);
    }

    protected abstract byte[] readInput();
    protected abstract List<Record> parse(byte[] input);

    protected void validate(List<Record> records) {
        // Kiểm tra chung
    }

    protected abstract void persist(List<Record> records);
}
~~~

Nếu lớp cha thay thứ tự gọi, thay trạng thái protected hoặc thêm hook bắt buộc, mọi lớp con có thể bị ảnh hưởng. Khi các bước cần thay đổi độc lập, có thể chuyển từng bước thành collaborator và điều phối bằng composition.

## 9. Kiểm thử để xác nhận lựa chọn

Kế thừa và composition tạo ra các loại rủi ro khác nhau, vì vậy kiểm thử cũng cần tập trung vào hợp đồng tương ứng.

### Khi dùng kế thừa

- Chạy cùng một bộ contract test trên lớp cha và các implementation con phù hợp.
- Kiểm tra các điều kiện đầu vào, kết quả và bất biến mà consumer được quyền giả định.
- Kiểm tra lớp con không từ chối thao tác hợp lệ hoặc thay đổi ngữ nghĩa hợp đồng.
- Kiểm tra các hook mở rộng khi lớp cha thay đổi.

Ví dụ, nếu mọi BankAccount cam kết deposit số tiền dương và cập nhật số dư theo cùng quy tắc, cùng một contract test có thể chạy trên từng loại tài khoản.

### Khi dùng composition

- Test lớp điều phối với fake collaborator để xác nhận đúng khả năng được gọi.
- Test riêng mỗi strategy hoặc adapter với các trường hợp hành vi của nó.
- Test tích hợp tại ranh giới để xác nhận implementation thật tuân thủ hợp đồng.
- Kiểm tra việc thay collaborator không làm thay đổi kết quả mà consumer mong đợi.

Không cần mock mọi phương thức. Nếu collaborator là hàm thuần nhỏ hoặc implementation trong bộ nhớ, dùng trực tiếp thường giúp test dễ hiểu hơn. Mục tiêu là kiểm tra hành vi qua hợp đồng, không kiểm tra chi tiết wiring nội bộ.

## 10. Chuyển từ kế thừa sang kết hợp khi phân cấp trở nên mong manh

Nếu một cây kế thừa thường xuyên gây tác động dây chuyền, có thể tái cấu trúc từng bước:

1. **Xác định hành vi thực sự được chia sẻ.** Phân biệt quy tắc miền chung với mã chỉ tình cờ giống nhau.
2. **Tìm các điểm biến thể.** Phần nào thường bị override, vô hiệu hóa hoặc có điều kiện đặc biệt?
3. **Tạo hợp đồng nhỏ cho khả năng biến thể.** Ví dụ PricingPolicy, Formatter hoặc PaymentPort.
4. **Di chuyển implementation vào collaborator.** Dùng composition để lớp chính ủy quyền hành vi.
5. **Inject collaborator từ bên ngoài.** Đặt lựa chọn implementation tại composition root.
6. **Giữ API chuyển tiếp nếu cần tương thích.** Có thể duy trì lớp cũ trong giai đoạn di trú và đánh dấu kế hoạch loại bỏ.
7. **Kiểm thử hành vi trước và sau.** Bảo đảm consumer quan sát cùng hợp đồng hoặc thay đổi được quản lý rõ.

Không nên chuyển toàn bộ cây kế thừa sang hàng chục interface cùng lúc. Bắt đầu từ điểm thay đổi gây tác động lớn nhất, rồi đánh giá xem abstraction mới có thực sự giảm phụ thuộc hay chỉ chuyển độ phức tạp sang nơi khác.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Kế thừa chỉ để tái sử dụng mã | Quan hệ kiểu không có ý nghĩa, lớp con bị ràng buộc với lớp cha | Dùng composition hoặc helper có trách nhiệm rõ |
| Dùng subclass cho mọi tổ hợp tính năng | Bùng nổ số lớp và nhiều nhánh override | Ghép các strategy độc lập |
| Lớp con ghi đè để vô hiệu hóa hành vi cha | Có thể vi phạm LSP | Xem lại quan hệ is-a và hợp đồng cha |
| Lớp cha có nhiều trạng thái protected | Lớp con phụ thuộc vào nội bộ và thay đổi cha lan rộng | Đóng gói trạng thái, công khai hook có chủ đích |
| Dùng composition cho mọi thao tác nhỏ | Quá nhiều object và delegation không cần thiết | Chỉ tách khi có trách nhiệm hoặc biến thể thực |
| Tạo interface chỉ để có một lớp triển khai | Abstraction không bảo vệ quyết định thay đổi nào | Đánh giá nhu cầu thay thế và kiểm thử trước khi tách |
| Dùng Template Method với quá nhiều hook | Subclass phải hiểu thứ tự nội bộ phức tạp | Chuyển các bước biến thể thành collaborator |
| Chỉ kiểm thử lớp cha | Không phát hiện lớp con vi phạm hợp đồng | Chạy contract test trên các subtype |

## 12. Quy trình chọn kế thừa hoặc kết hợp

Trước khi thiết kế quan hệ giữa hai lớp, hãy lần lượt trả lời:

1. **Quan hệ miền là gì?** Lớp con có thực sự là một dạng của lớp cha hay chỉ sử dụng một khả năng?
2. **Hợp đồng có thể thay thế không?** Mọi implementation con có giữ đúng điều kiện, kết quả và bất biến của kiểu cha không?
3. **Phần nào thay đổi cùng nhau?** Trạng thái và hành vi chung có ổn định hay thường xuyên thay đổi vì các lý do khác nhau?
4. **Có cần thay implementation lúc chạy hoặc theo cấu hình không?** Nếu có, một collaborator qua interface thường linh hoạt hơn.
5. **Có nhiều trục biến thể độc lập không?** Nếu có, composition tránh việc tạo subclass cho mọi tổ hợp.
6. **Ai sở hữu vòng đời và trạng thái?** Kế thừa chia sẻ trạng thái từ cha; composition cần xác định ai tạo, giữ và giải phóng collaborator.
7. **Kiểm thử nào chứng minh thiết kế?** Dùng contract test cho subtype và component test cho collaborator.
8. **Chi phí đọc hiểu có hợp lý không?** Tránh cả cây kế thừa sâu lẫn đồ thị object bị chia nhỏ quá mức.

Một bảng quyết định ngắn:

| Nếu câu trả lời là... | Hướng nên cân nhắc |
| --- | --- |
| “X thực sự là một Y” và có thể giữ hợp đồng Y | Kế thừa hoặc thực hiện interface |
| “X sử dụng khả năng Y” | Composition |
| Hành vi Y cần thay đổi theo cấu hình hoặc môi trường | Composition với Strategy/Port |
| Các lớp con thường vô hiệu hóa hoặc sửa sâu hành vi cha | Xem lại kế thừa; ưu tiên composition |
| Khung thuật toán ổn định, các hook có hợp đồng rõ | Template Method có thể phù hợp |
| Chỉ cần chia sẻ một phép tính nhỏ | Hàm/helper hoặc collaborator nhỏ, không nhất thiết tạo cây kế thừa |

## 13. Kết luận

Kế thừa phù hợp khi quan hệ phân loại trong miền là thật và lớp con có thể thay thế lớp cha mà vẫn giữ hợp đồng hành vi. Composition phù hợp khi một thành phần sử dụng khả năng của thành phần khác, khi implementation cần thay thế độc lập hoặc khi có nhiều trục biến thể cần phối hợp.

Hãy quyết định dựa trên ngữ nghĩa của quan hệ, Liskov Substitution Principle và nhu cầu thay đổi trong tương lai. Kế thừa quá rộng làm lớp con bị gắn với trạng thái và quyết định của lớp cha; composition quá vụn làm đồ thị đối tượng khó theo dõi. Thiết kế tốt giữ ranh giới vừa đủ: quan hệ kiểu ổn định được thể hiện bằng hợp đồng, còn hành vi biến động được ghép qua collaborator có thể thay thế và kiểm thử độc lập.
