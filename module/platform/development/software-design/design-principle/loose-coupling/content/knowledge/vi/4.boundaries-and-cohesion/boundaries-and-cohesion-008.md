# Đặt giao diện công khai tại ranh giới có ý nghĩa

Giao diện công khai (public interface) là phần hợp đồng mà một thành phần cho phép các thành phần khác sử dụng. Nó có thể là interface hoặc kiểu dữ liệu trong mã nguồn, API HTTP, schema sự kiện, thư viện công khai hay một cổng giao tiếp giữa các mô-đun. Vị trí đặt giao diện quyết định những thành phần nào được phép biết nhau, loại thay đổi nào có thể lan qua ranh giới và phần nào được giữ kín bên trong.

Một thiết kế liên kết lỏng cần đặt giao diện tại **ranh giới có ý nghĩa về trách nhiệm và quyền sở hữu thay đổi**. Ranh giới đó thường nằm giữa hai phần có lý do thay đổi khác nhau: chẳng hạn chính sách nghiệp vụ và chi tiết hạ tầng, mô-đun đơn hàng và nhà cung cấp thanh toán, hoặc một dịch vụ và các consumer của nó. Giao diện nên thể hiện đúng nhu cầu cộng tác qua ranh giới, đồng thời che giấu cấu trúc nội bộ không cần thiết.

Không phải mọi lớp đều cần được công khai. Nếu một lớp chỉ phục vụ nội bộ một mô-đun, đưa nó vào API công khai sẽ làm tăng số thành phần phụ thuộc vào nó và khiến việc thay đổi về sau khó hơn. Giao diện tốt tạo ra một ranh giới nhỏ, dễ hiểu, ổn định theo ngữ nghĩa và có thể kiểm thử.

## 1. Ranh giới có ý nghĩa là gì?

Ranh giới phần mềm là nơi một thành phần giao tiếp với thành phần khác hoặc nơi quyền sở hữu một trách nhiệm được xác định. Ranh giới có thể nằm giữa:

- Hai package hoặc module trong cùng một ứng dụng.
- Lớp nghiệp vụ và adapter truy cập cơ sở dữ liệu.
- Một dịch vụ backend và một API bên ngoài.
- Hai bounded context có mô hình miền khác nhau.
- Một thư viện dùng chung và các ứng dụng sử dụng thư viện đó.
- Một producer và consumer trao đổi sự kiện qua message broker.

Một ranh giới có ý nghĩa thường trả lời được ba câu hỏi:

1. **Ai sở hữu trách nhiệm và dữ liệu?** Thành phần nào quyết định quy tắc, duy trì trạng thái và bảo đảm tính nhất quán?
2. **Bên kia thực sự cần khả năng nào?** Consumer cần yêu cầu một hành động, truy vấn dữ liệu hay nhận một sự kiện? Nó cần biết những kiểu dữ liệu nào?
3. **Điều gì được phép thay đổi độc lập?** Có thể đổi cách lưu trữ, thư viện, nhà cung cấp hoặc cấu trúc nội bộ mà không buộc consumer sửa theo không?

Ví dụ, mô-đun Orders sở hữu vòng đời đơn hàng. Mô-đun Payments sở hữu tích hợp với nhà cung cấp thanh toán. Orders cần khả năng yêu cầu thanh toán và nhận kết quả theo ngôn ngữ của miền đơn hàng. Nó không cần biết tên SDK, cấu trúc HTTP request hoặc bảng dữ liệu nội bộ của Payments.

Nếu giao diện được đặt ở ranh giới này, mỗi mô-đun có thể tiến hóa trong phạm vi trách nhiệm của mình. Nếu giao diện lại phơi bày các lớp nội bộ của nhà cung cấp thanh toán, ranh giới chỉ tồn tại trên sơ đồ; phụ thuộc thực tế vẫn lan sang consumer.

## 2. Giao diện công khai là hợp đồng, không phải danh sách mọi phương thức

Một API công khai tốt mô tả những gì bên sử dụng được phép yêu cầu và những gì nó có thể trông đợi. Hợp đồng cần bao gồm ngữ nghĩa, điều kiện và hành vi lỗi, chứ không chỉ tên phương thức và kiểu tham số.

Ví dụ, một hợp đồng thanh toán có thể cần làm rõ:

- Khi nào yêu cầu thanh toán được xem là đã được chấp nhận?
- Kết quả APPROVED có nghĩa là tiền đã quyết toán hay mới được cấp phép?
- Kết quả PENDING được hoàn tất qua webhook, polling hay một thao tác khác?
- Một yêu cầu gửi lại có thể tạo ra lần thu tiền thứ hai không?
- Lỗi từ nhà cung cấp được ánh xạ thành lỗi miền nào?
- Bên gọi có trách nhiệm xử lý hoàn tiền hay adapter tự thực hiện?

Nếu các điều kiện này không rõ, hai implementation có thể cùng đáp ứng chữ ký phương thức nhưng tạo ra hành vi khác nhau. Consumer khi đó bị phụ thuộc vào chi tiết ngầm của từng implementation.

Giao diện công khai nên có những đặc điểm sau:

- **Tập trung vào nhu cầu của consumer:** chỉ cung cấp thao tác mà bên sử dụng thực sự cần.
- **Dùng ngôn ngữ phù hợp với miền:** tránh để kiểu dữ liệu và thuật ngữ của SDK hoặc cơ sở dữ liệu rò rỉ qua ranh giới.
- **Có ngữ nghĩa rõ:** quy định kết quả, lỗi, điều kiện trước và điều kiện sau.
- **Giấu chi tiết nội bộ:** không yêu cầu consumer biết cấu trúc bảng, object graph hay thứ tự gọi nội bộ không cần thiết.
- **Có chính sách tương thích:** thay đổi hợp đồng cần được quản lý và kiểm thử với các consumer.

Ví dụ dưới đây biểu diễn hợp đồng ở cấp mô-đun:

~~~java
public interface PaymentPort {
    PaymentResult charge(
            Money amount,
            PaymentRequestId requestId
    );
}

public record PaymentResult(
        PaymentStatus status,
        PaymentTransactionId transactionId
) {}

public enum PaymentStatus {
    APPROVED,
    PENDING,
    REJECTED
}
~~~

PaymentPort diễn đạt khả năng mà Orders cần. Kiểu Money, PaymentRequestId và PaymentTransactionId thuộc ngôn ngữ miền của ứng dụng. Hợp đồng có thể được mở rộng bằng tài liệu về idempotency, trạng thái và lỗi. Nó không tiết lộ StripeClient hoặc cấu trúc JSON của nhà cung cấp.

## 3. Đặt interface ở phía sở hữu nhu cầu

Trong nhiều thiết kế, interface thường được đặt cạnh lớp triển khai vì đó là nơi lập trình viên bắt đầu viết mã. Tuy nhiên, với nguyên lý đảo ngược phụ thuộc, hợp đồng nên được định hình bởi nhu cầu của bên sử dụng. Bên cần một khả năng sẽ xác định ngữ nghĩa của hợp đồng; adapter ở phía hạ tầng thực hiện hợp đồng đó.

Ví dụ, CheckoutService thuộc mô-đun Orders cần yêu cầu thanh toán:

~~~java
public final class CheckoutService {
    private final PaymentPort paymentPort;

    public CheckoutService(PaymentPort paymentPort) {
        this.paymentPort = Objects.requireNonNull(paymentPort);
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentPort.charge(
                order.total(),
                PaymentRequestId.forOrder(order.id())
        );

        if (result.status() == PaymentStatus.REJECTED) {
            throw new PaymentRejectedException();
        }
        if (result.status() == PaymentStatus.PENDING) {
            return Receipt.pending(order.id());
        }
        return Receipt.paid(order.id(), result.transactionId());
    }
}
~~~

PaymentPort được đặt trong phần hợp đồng mà Orders sở hữu. Adapter của Payments thực hiện port đó bằng SDK cụ thể:

~~~java
public final class StripePaymentAdapter implements PaymentPort {
    private final StripeClient stripeClient;

    public StripePaymentAdapter(StripeClient stripeClient) {
        this.stripeClient = stripeClient;
    }

    @Override
    public PaymentResult charge(
            Money amount,
            PaymentRequestId requestId
    ) {
        StripeResponse response = stripeClient.charge(
                amount.toMinorUnits(),
                requestId.value()
        );

        return mapToDomainResult(response);
    }

    private PaymentResult mapToDomainResult(StripeResponse response) {
        // Chuyển trạng thái và mã giao dịch của nhà cung cấp
        // về kiểu dữ liệu mà hợp đồng PaymentPort quy định.
        return PaymentResultMapper.from(response);
    }
}
~~~

Phần chuyển đổi trong adapter là nơi xử lý khác biệt về API, đơn vị tiền, mã lỗi và kiểu dữ liệu của nhà cung cấp. Orders chỉ làm việc với hợp đồng của nó.

Sơ đồ phụ thuộc:

~~~mermaid
flowchart LR
    subgraph O["Mô-đun Orders"]
        C[CheckoutService]
        P[PaymentPort]
        C --> P
    end
    subgraph A["Mô-đun tích hợp Payments"]
        S[StripePaymentAdapter]
        SDK[Stripe SDK]
        S --> SDK
    end
    S -. "implements" .-> P
~~~

Ở đây, hướng phụ thuộc trong mã nguồn đi từ CheckoutService đến PaymentPort. Adapter phụ thuộc vào hợp đồng để thực hiện nó. Tại thời điểm khởi tạo ứng dụng, composition root kết nối hai phía bằng Dependency Injection.

~~~java
PaymentPort paymentPort =
        new StripePaymentAdapter(stripeClient);

CheckoutService checkoutService =
        new CheckoutService(paymentPort);
~~~

Khi cần thay nhà cung cấp, ứng dụng có thể lắp một adapter khác. CheckoutService không phải biết lớp cụ thể nào đang được sử dụng, miễn adapter mới tuân thủ đúng hợp đồng.

## 4. Giữ API công khai nhỏ và có tính gắn kết

Một interface có quá nhiều phương thức không liên quan thường khiến consumer phụ thuộc vào những khả năng mà nó không cần. Đây là dấu hiệu ranh giới đang được đặt theo cấu trúc lớp triển khai thay vì theo trách nhiệm.

Giả sử một interface tích hợp thanh toán cung cấp tất cả thao tác:

~~~java
public interface PaymentSystem {
    PaymentResult charge(Money amount);
    RefundResult refund(PaymentTransactionId id);
    SettlementReport getSettlementReport(DateRange range);
    MerchantProfile loadMerchantProfile();
    void rotateApiKey(String newKey);
    byte[] downloadProviderStatement(DateRange range);
}
~~~

CheckoutService chỉ cần charge, nhưng phải biết một interface chứa cả hoàn tiền, báo cáo quyết toán, hồ sơ merchant và quản lý khóa. Nếu implementation không hỗ trợ một số khả năng, nó có thể phải ném lỗi không hỗ trợ hoặc trả giá trị giả. Những consumer khác cũng bị gắn vào cùng một hợp đồng lớn.

Có thể tách hợp đồng theo vai trò:

~~~java
public interface PaymentCharger {
    PaymentResult charge(Money amount, PaymentRequestId requestId);
}

public interface PaymentRefunder {
    RefundResult refund(PaymentTransactionId transactionId);
}

public interface SettlementReporter {
    SettlementReport report(DateRange range);
}
~~~

Mỗi consumer chỉ nhận khả năng cần thiết. CheckoutService có thể phụ thuộc vào PaymentCharger; quy trình hoàn tiền phụ thuộc vào PaymentRefunder. Cách tổ chức này gắn với Interface Segregation Principle: bên sử dụng không nên bị buộc phụ thuộc vào những phương thức mà nó không dùng.

Tuy vậy, tách interface không có nghĩa là tạo một interface cho mỗi phương thức. Hãy nhóm các thao tác có cùng trách nhiệm, cùng ngữ nghĩa và thường thay đổi vì cùng một lý do. Nếu nhiều interface quá nhỏ khiến consumer phải phối hợp nhiều đối tượng không cần thiết, ranh giới đã bị phân mảnh.

## 5. Công khai đúng kiểu dữ liệu tại ranh giới

Kiểu dữ liệu đi qua giao diện cũng là một phần của hợp đồng. Nếu public API trả về entity ORM, object SDK hoặc cấu trúc bảng nội bộ, consumer sẽ phụ thuộc vào chi tiết triển khai dù không gọi trực tiếp lớp hạ tầng.

Ví dụ, một repository không nên mặc nhiên trả entity nội bộ cho mọi mô-đun:

~~~java
// Hợp đồng công khai gắn với chi tiết lưu trữ
public interface OrderRepository {
    HibernateOrderEntity findById(UUID id);
}
~~~

Consumer lúc này có thể phụ thuộc vào annotation, lazy-loading, quan hệ bảng và vòng đời session của Hibernate. Khi thay ORM hoặc cách lưu trữ, những consumer đó có thể phải sửa theo.

Một hợp đồng tập trung vào miền có thể trả về kiểu dữ liệu ổn định hơn:

~~~java
public interface OrderReader {
    Optional<OrderSummary> findSummary(OrderId orderId);
}

public record OrderSummary(
        OrderId id,
        OrderStatus status,
        Money total
) {}
~~~

Adapter repository chuyển đổi dữ liệu lưu trữ sang OrderSummary. Consumer chỉ nhận thông tin cần thiết cho tác vụ. Với API qua mạng, DTO hoặc schema công khai cũng nên được thiết kế có chủ đích; tránh tuần tự hóa trực tiếp toàn bộ object nội bộ.

Khi chọn kiểu dữ liệu công khai, cần cân nhắc:

- Có phải dữ liệu thuộc quyền sở hữu của mô-đun cung cấp không?
- Consumer cần đọc hoặc thay đổi những trường nào?
- Kiểu dữ liệu có mang theo framework, SDK hoặc chi tiết lưu trữ không?
- Thay đổi trường hoặc trạng thái sẽ ảnh hưởng đến consumer ra sao?
- Có cần phiên bản schema hoặc cơ chế tương thích ngược không?

Không nên tạo DTO trùng lặp cho mọi lớp nội bộ nếu chúng không vượt qua ranh giới. Hãy tạo kiểu dữ liệu công khai tại nơi cần tách vòng đời thay đổi, định nghĩa rõ quyền sở hữu và ngữ nghĩa.

## 6. Giao diện giữa các bounded context và dịch vụ

Trong hệ thống lớn, hai bounded context có thể dùng cùng một từ nhưng có ý nghĩa khác nhau. Ví dụ, Sales hiểu Customer là người mua và địa chỉ giao hàng; Billing hiểu Customer là pháp nhân hoặc tài khoản chịu trách nhiệm thanh toán. Dùng chung một model Customer có thể buộc hai miền phải thay đổi cùng nhau và làm lẫn lộn chính sách.

Ranh giới giữa các context nên công khai hợp đồng phù hợp với ngôn ngữ của bên cung cấp và bên tiêu thụ. Khi cần, consumer dùng adapter hoặc Anti-Corruption Layer để chuyển đổi mô hình bên ngoài sang mô hình nội bộ của mình.

~~~mermaid
flowchart LR
    A[Sales Context] -->|Customer order contract| B[Integration Boundary]
    B -->|Billing request model| C[Billing Context]
    C --> D[Billing Domain Model]
~~~

Integration Boundary chịu trách nhiệm chuyển đổi và bảo vệ mô hình của từng context. Sales không cần biết cấu trúc dữ liệu nội bộ của Billing; Billing cũng không phải dùng nguyên mô hình Customer của Sales.

Với API dịch vụ, giao diện công khai cần quy định rõ:

- Endpoint, phương thức, schema request và response.
- Ý nghĩa trạng thái và mã lỗi.
- Xác thực, phân quyền và dữ liệu nhạy cảm được phép trao đổi.
- Timeout, giới hạn tải, retry và idempotency.
- Phiên bản, thời gian hỗ trợ và quy trình ngừng một phiên bản cũ.
- Các cam kết tương thích và cách thông báo thay đổi phá vỡ hợp đồng.

Với giao tiếp bất đồng bộ, schema sự kiện là hợp đồng công khai. Producer cần công bố sự kiện có ý nghĩa gì, thời điểm phát, định danh và phiên bản schema. Consumer cần chịu được sự kiện đến trễ hoặc lặp nếu hệ thống cho phép những tình huống đó. Tên sự kiện nên phản ánh một sự kiện nghiệp vụ đã xảy ra, thay vì một lệnh nội bộ không có ngữ nghĩa rõ.

## 7. Quản lý thay đổi của giao diện công khai

Khi một giao diện được nhiều consumer sử dụng, mỗi thay đổi có thể tạo tác động lan rộng. Vì vậy, cần phân biệt thay đổi nội bộ với thay đổi hợp đồng.

| Loại thay đổi | Ví dụ | Cách xử lý thường dùng |
| --- | --- | --- |
| Nội bộ, không đổi hợp đồng | Thay thuật toán, ORM hoặc SDK phía sau adapter | Chạy kiểm thử nội bộ và kiểm thử hợp đồng |
| Bổ sung tương thích | Thêm trường response tùy chọn hoặc thao tác mới | Kiểm tra consumer cũ có bỏ qua được phần mới không |
| Thay đổi có nguy cơ phá vỡ | Đổi tên trường bắt buộc, xóa endpoint hoặc đổi ý nghĩa trạng thái | Phiên bản mới, giai đoạn chuyển tiếp và kế hoạch di trú |
| Thay đổi ngữ nghĩa | APPROVED đổi từ “được cấp phép” thành “đã quyết toán” | Xem như thay đổi hợp đồng; đánh giá và cập nhật consumer |

Một thay đổi chỉ thêm trường vẫn có thể phá vỡ consumer nếu schema dùng chế độ đóng hoặc client sinh mã không chấp nhận trường lạ. Tương tự, giữ nguyên kiểu trả về nhưng đổi ý nghĩa trạng thái có thể gây lỗi nghiệp vụ nghiêm trọng. Đánh giá tương thích phải xét cả cấu trúc và ngữ nghĩa.

Một quy trình thay đổi hợp đồng có thể gồm:

1. Xác định consumer và chủ sở hữu của giao diện.
2. Viết rõ lý do, thay đổi cấu trúc và thay đổi ngữ nghĩa.
3. Kiểm tra tác động lên các consumer đã biết và các phiên bản đang chạy.
4. Bổ sung kiểm thử hợp đồng cho cả phía cung cấp và phía sử dụng.
5. Nếu cần thay đổi phá vỡ, triển khai giai đoạn chuyển tiếp để consumer có thời gian di trú.
6. Theo dõi việc sử dụng phiên bản cũ trước khi ngừng hỗ trợ.

Không phải mọi API nội bộ đều cần versioning theo số phiên bản lớn. Với các module cùng triển khai trong một ứng dụng, một thay đổi hợp đồng có thể được cập nhật đồng bộ trong cùng một lần build. Điều quan trọng là hiểu phạm vi consumer và phối hợp thay đổi có chủ đích.

## 8. Kiểm thử tại ranh giới công khai

Giao diện công khai là nơi các thành phần thỏa thuận với nhau, nên đây cũng là nơi cần kiểm thử. Có thể chia kiểm thử theo ba mục tiêu:

**Kiểm thử consumer:** xác nhận thành phần sử dụng gọi đúng hợp đồng và phản ứng đúng với các kết quả đã định nghĩa. Có thể dùng fake hoặc stub để tạo các trạng thái thành công, đang xử lý, từ chối và lỗi.

**Kiểm thử contract:** xác nhận implementation đáp ứng hợp đồng về chữ ký, schema và ngữ nghĩa. Một bộ kiểm thử contract có thể được chạy trên nhiều adapter để bảo đảm chúng có hành vi nhất quán.

**Kiểm thử tích hợp:** xác nhận adapter giao tiếp đúng với SDK, database, API hoặc broker thật trong môi trường kiểm thử phù hợp.

Ví dụ, cùng một bộ kiểm thử contract có thể chạy trên các implementation:

~~~java
static Stream<PaymentPort> paymentAdapters() {
    return Stream.of(
            new FakePaymentAdapter(),
            new StripePaymentAdapter(testStripeClient()),
            new BankPaymentAdapter(testBankClient())
    );
}

@ParameterizedTest
@MethodSource("paymentAdapters")
void approvedPaymentReturnsAValidTransaction(PaymentPort port) {
    PaymentResult result = port.charge(
            Money.of(100_000),
            PaymentRequestId.random()
    );

    assertEquals(PaymentStatus.APPROVED, result.status());
    assertNotNull(result.transactionId());
}
~~~

Đây là ví dụ khung: mỗi adapter phải được cấu hình trong môi trường kiểm thử thích hợp và test fixture cần bảo đảm kết quả được chấp thuận. Trong thực tế, contract test cũng cần bao gồm trạng thái pending, từ chối, lỗi, tính lặp an toàn và các điều kiện biên của hợp đồng.

Một fake chỉ xác nhận hành vi mà nó được lập trình để mô phỏng; nó không chứng minh API thật tuân thủ hợp đồng. Vì vậy, kiểm thử đơn vị của consumer không thay thế kiểm thử contract và tích hợp ở adapter.

## 9. Dấu hiệu giao diện đang đặt sai ranh giới

Một số dấu hiệu cho thấy API công khai đang để lộ quá nhiều chi tiết hoặc không phản ánh trách nhiệm:

- Consumer phải import package nội bộ hoặc SDK của mô-đun cung cấp.
- Một thay đổi trong bảng dữ liệu buộc nhiều mô-đun sửa truy vấn hoặc mapping.
- API trả về object chứa nhiều trường mà consumer không được phép sử dụng.
- Interface có nhiều phương thức thuộc các chính sách khác nhau, khiến mọi implementation phải hỗ trợ khả năng không liên quan.
- Consumer phải gọi nhiều thao tác theo một thứ tự không được tài liệu hóa để đạt kết quả hợp lệ.
- Nhiều consumer tự viết cùng một logic chuyển đổi hoặc diễn giải trạng thái của nhà cung cấp.
- Thay đổi nội bộ không đáng kể thường buộc cập nhật nhiều consumer.

Khi gặp các dấu hiệu này, hãy hỏi liệu ranh giới có nằm giữa đúng các trách nhiệm hay không. Có thể cần thu hẹp interface, đổi kiểu dữ liệu công khai, đưa adapter vào đúng mô-đun hoặc xác định lại quyền sở hữu chính sách. Tránh thêm lớp trung gian chỉ để che tên một lớp cụ thể; lớp trung gian chỉ có giá trị khi nó tạo ra hợp đồng và quyền tự chủ thực sự.

## 10. Quy trình thiết kế một giao diện tại ranh giới

Có thể áp dụng quy trình sau khi tạo hoặc tái cấu trúc một ranh giới:

1. **Xác định consumer và provider.** Ai yêu cầu khả năng, ai sở hữu dữ liệu và chính sách?
2. **Viết nhu cầu bằng ngôn ngữ miền.** Mô tả hành động hoặc truy vấn mà consumer cần, không bắt đầu từ API của SDK.
3. **Chọn hợp đồng nhỏ nhất đủ dùng.** Định nghĩa phương thức, kiểu dữ liệu, kết quả, lỗi và các điều kiện quan trọng.
4. **Giữ chi tiết triển khai phía sau adapter.** Chuyển đổi kiểu dữ liệu và lỗi của hạ tầng ở ranh giới.
5. **Lắp ghép từ bên ngoài.** Dùng constructor injection hoặc composition root để chọn implementation.
6. **Kiểm thử hợp đồng.** Kiểm tra consumer và chạy cùng bộ contract test trên các implementation.
7. **Quản lý thay đổi.** Ghi rõ quyền sở hữu, consumer, chính sách tương thích và cách di trú khi cần.

Trước khi công khai một lớp hoặc interface, hãy tự hỏi:

- Thành phần bên ngoài có thực sự cần sử dụng nó không?
- Nó biểu đạt một trách nhiệm có ý nghĩa hay chỉ phản chiếu cấu trúc nội bộ?
- Consumer có thể hiểu và sử dụng nó mà không biết chi tiết triển khai không?
- Kiểu dữ liệu và lỗi có thuộc hợp đồng ổn định không?
- Có thể thay implementation mà giữ hành vi mà consumer mong đợi không?
- Việc công khai nó có tạo thêm một cam kết bảo trì không cần thiết không?

## 11. Kết luận

Đặt giao diện công khai tại ranh giới có ý nghĩa giúp xác định rõ quyền sở hữu và giới hạn kiến thức giữa các thành phần. Giao diện nên phản ánh nhu cầu của consumer, dùng ngôn ngữ miền phù hợp, công khai đúng kiểu dữ liệu và ngữ nghĩa cần thiết, đồng thời giữ SDK, ORM, schema nội bộ và thuật toán phía sau adapter.

Kết hợp encapsulation, Dependency Inversion, Dependency Injection và kiểm thử contract giúp các thành phần thay đổi độc lập hơn. Hãy công khai đúng phần cần cộng tác, giữ phần còn lại ở phạm vi nội bộ, và xem mỗi API công khai là một hợp đồng cần được thiết kế, kiểm thử và quản lý trong suốt vòng đời của hệ thống.
