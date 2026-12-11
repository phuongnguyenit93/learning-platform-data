# Ảnh hưởng đến khả năng kiểm thử, thay thế và tái sử dụng

Trong thiết kế phần mềm, liên kết lỏng (loose coupling) giúp các thành phần cộng tác thông qua những hợp đồng rõ ràng và hạn chế phụ thuộc vào chi tiết triển khai của nhau. Một thành phần vẫn cần cộng tác với thành phần khác để hoàn thành công việc; mục tiêu không phải xóa bỏ mọi phụ thuộc, mà là kiểm soát nơi phụ thuộc xuất hiện và mức độ ảnh hưởng khi một bên thay đổi.

Thiết kế liên kết lỏng đem lại ba lợi ích có thể quan sát được:

- **Dễ kiểm thử:** có thể kiểm tra quy tắc nghiệp vụ mà không phải khởi động mọi dịch vụ, kết nối cơ sở dữ liệu thật hoặc gọi hệ thống bên ngoài.
- **Dễ thay thế:** có thể đổi một cách triển khai khi công nghệ, nhà cung cấp hoặc môi trường thay đổi, miễn là cách triển khai mới đáp ứng cùng hợp đồng.
- **Dễ tái sử dụng:** có thể đưa một thành phần vào ngữ cảnh khác bằng cách cung cấp các phụ thuộc phù hợp, thay vì sửa mã nguồn để gỡ bỏ những giả định cũ.

Ba lợi ích này liên quan chặt chẽ với nhau. Hợp đồng ổn định giúp kiểm thử một thành phần độc lập, cho phép thay thế phần triển khai phía sau hợp đồng và tạo điều kiện dùng lại thành phần ở nơi khác.

## 1. Vì sao liên kết lỏng tạo ra khác biệt?

Hãy xét một dịch vụ xử lý thanh toán. Nếu CheckoutService tự tạo StripeClient, tự đọc cấu hình môi trường, gọi API của nhà cung cấp và chuyển đổi trực tiếp kiểu dữ liệu của SDK, nó đang phụ thuộc vào nhiều chi tiết cụ thể. Một bài kiểm thử cho quy tắc thanh toán có thể phải cấu hình thông tin xác thực, giả lập mạng hoặc gọi môi trường thử nghiệm của nhà cung cấp. Khi đổi nhà cung cấp, mã nghiệp vụ cũng phải thay đổi.

Đây là liên kết chặt: một thành phần biết quá nhiều về cách thành phần khác được xây dựng và vận hành. Những chi tiết đó tạo thành các đường phụ thuộc lan vào bên trong logic nghiệp vụ.

| Dấu hiệu liên kết chặt | Ảnh hưởng thường gặp |
| --- | --- |
| Tự khởi tạo lớp triển khai cụ thể bên trong logic nghiệp vụ | Khó thay thế phụ thuộc khi kiểm thử hoặc đổi công nghệ |
| Gọi trực tiếp SDK, cơ sở dữ liệu hoặc HTTP client từ nhiều nơi | Chi tiết hạ tầng lan rộng; một thay đổi có thể buộc sửa nhiều thành phần |
| Dùng trạng thái toàn cục hoặc cấu hình ẩn | Khó tạo môi trường kiểm thử độc lập và khó dự đoán kết quả |
| Trao đổi kiểu dữ liệu riêng của nhà cung cấp qua ranh giới module | Thành phần sử dụng bị khóa vào công nghệ của nhà cung cấp |

Với liên kết lỏng, thành phần nghiệp vụ chỉ cần biết khả năng mà nó yêu cầu, chẳng hạn “thực hiện thanh toán” và kết quả của thao tác đó. Một thành phần khác chịu trách nhiệm kết nối với nhà cung cấp cụ thể. Ranh giới này thường được biểu đạt bằng interface, kiểu dữ liệu miền và một điểm cấu hình nơi các thành phần được lắp ghép.

## 2. Ảnh hưởng đến khả năng kiểm thử

### Kiểm thử được logic mà không cần dựng toàn bộ hệ thống

Một bài kiểm thử đơn vị nên tập trung vào hành vi của thành phần đang xét. Nếu CheckoutService phụ thuộc trực tiếp vào dịch vụ thanh toán thật, bài kiểm thử dễ bị ảnh hưởng bởi mạng, thông tin xác thực, giới hạn gọi API, dữ liệu bên ngoài hoặc trạng thái của môi trường thử nghiệm. Kết quả có thể chậm, khó lặp lại và khó xác định nguyên nhân khi thất bại.

Khi dịch vụ phụ thuộc vào một hợp đồng, bài kiểm thử có thể truyền vào một đối tượng giả (fake) hoặc stub thực hiện hợp đồng đó. Đối tượng thay thế này cho phép kiểm soát kết quả và quan sát lời gọi mà không cần kết nối với nhà cung cấp thật.

Ví dụ dưới đây minh họa một ranh giới thanh toán. Money, Order, PaymentResult và Receipt là các kiểu dữ liệu miền của ứng dụng:

~~~java
public interface PaymentGateway {
    PaymentResult charge(Money amount);
}

public final class CheckoutService {
    private final PaymentGateway paymentGateway;

    public CheckoutService(PaymentGateway paymentGateway) {
        this.paymentGateway = Objects.requireNonNull(paymentGateway);
    }

    public Receipt checkout(Order order) {
        PaymentResult result = paymentGateway.charge(order.total());
        if (!result.approved()) {
            throw new PaymentRejectedException();
        }
        return Receipt.forOrder(order, result.transactionId());
    }
}
~~~

CheckoutService chỉ biết hợp đồng PaymentGateway. Nó không cần biết thanh toán được thực hiện bằng SDK nào, qua HTTP hay qua một hệ thống nội bộ. Vì phụ thuộc được truyền vào constructor, bài kiểm thử có thể cung cấp một triển khai ghi nhận số tiền được yêu cầu:

~~~java
final class RecordingPaymentGateway implements PaymentGateway {
    private Money lastChargedAmount;

    @Override
    public PaymentResult charge(Money amount) {
        lastChargedAmount = amount;
        return PaymentResult.approved("test-transaction");
    }

    Money lastChargedAmount() {
        return lastChargedAmount;
    }
}

@Test
void checkoutChargesTheOrderTotal() {
    var gateway = new RecordingPaymentGateway();
    var checkout = new CheckoutService(gateway);
    var order = anOrderWithTotal(Money.of(125_000));

    checkout.checkout(order);

    assertEquals(Money.of(125_000), gateway.lastChargedAmount());
}
~~~

Trong ví dụ, anOrderWithTotal là hàm hỗ trợ tạo dữ liệu kiểm thử theo mô hình miền của ứng dụng. Bài kiểm thử tập trung vào điều cần xác nhận: dịch vụ yêu cầu thanh toán đúng tổng tiền của đơn hàng. Nó không cần API key, máy chủ thanh toán hoặc kết nối mạng.

Fake cũng có thể trả về kết quả bị từ chối hoặc phát sinh lỗi để kiểm tra các nhánh xử lý tương ứng. Nhờ kiểm soát đầu vào và kết quả phụ thuộc, kiểm thử có thể lặp lại và chủ động bao phủ cả trường hợp bình thường lẫn trường hợp lỗi.

### Kiểm thử đúng ranh giới, đúng loại

Liên kết lỏng không làm cho mọi kiểm thử đều trở thành kiểm thử đơn vị. Mỗi loại kiểm thử trả lời một câu hỏi khác nhau:

| Loại kiểm thử | Điều cần xác nhận | Cách dùng phụ thuộc |
| --- | --- | --- |
| Kiểm thử đơn vị | Quy tắc nghiệp vụ và phản ứng của thành phần | Fake hoặc stub để kiểm soát tình huống |
| Kiểm thử hợp đồng | Mỗi triển khai có tuân thủ cùng hành vi đã cam kết hay không | Chạy cùng bộ kiểm thử hợp đồng trên từng adapter |
| Kiểm thử tích hợp | Adapter có giao tiếp đúng với cơ sở dữ liệu, API hoặc hệ thống thật hay không | Dùng hạ tầng kiểm thử hoặc môi trường sandbox phù hợp |

Chẳng hạn, fake giúp kiểm tra CheckoutService xử lý kết quả thanh toán đúng cách, nhưng không chứng minh adapter của nhà cung cấp gửi đúng yêu cầu HTTP. Kiểm thử hợp đồng và kiểm thử tích hợp bổ sung bằng chứng ở ranh giới đó. Phân chia trách nhiệm như vậy giúp bộ kiểm thử vừa nhanh ở phần logic, vừa có kiểm tra thực tế tại các điểm tích hợp quan trọng.

## 3. Ảnh hưởng đến khả năng thay thế

### Thay triển khai mà không đổi logic sử dụng

Một hợp đồng mô tả điều thành phần cần và điều nó có thể trông đợi. Nhiều triển khai có thể đáp ứng hợp đồng ấy. Ví dụ, PaymentGateway có thể được thực hiện bởi StripePaymentAdapter, một adapter kết nối ngân hàng hoặc RecordingPaymentGateway dùng trong kiểm thử.

~~~mermaid
classDiagram
    class CheckoutService {
        -PaymentGateway paymentGateway
        +checkout(Order) Receipt
    }
    class PaymentGateway {
        <<interface>>
        +charge(Money) PaymentResult
    }
    class StripePaymentAdapter
    class BankPaymentAdapter
    class RecordingPaymentGateway

    CheckoutService --> PaymentGateway
    PaymentGateway <|.. StripePaymentAdapter
    PaymentGateway <|.. BankPaymentAdapter
    PaymentGateway <|.. RecordingPaymentGateway
~~~

CheckoutService tiếp tục làm việc với PaymentGateway. Ứng dụng chọn adapter phù hợp tại điểm khởi tạo hoặc cấu hình hệ thống, thường gọi là composition root. Ví dụ, môi trường production có thể lắp StripePaymentAdapter, còn bài kiểm thử lắp RecordingPaymentGateway. Việc chọn triển khai không buộc logic nghiệp vụ phải biết tên hoặc API của adapter.

Để thay thế an toàn, các triển khai phải tuân thủ cả ý nghĩa hành vi của hợp đồng, không chỉ cùng chữ ký phương thức. Nếu hợp đồng nói charge trả về kết quả đã được chấp thuận hoặc từ chối, mọi adapter phải diễn giải hai trạng thái đó nhất quán. Các thuộc tính như đơn vị tiền, xử lý lỗi, thời gian chờ, tính lặp an toàn (idempotency) và ý nghĩa mã giao dịch cũng cần được quy định khi chúng ảnh hưởng đến bên gọi.

Đây là điểm liên quan đến nguyên lý thay thế Liskov: một triển khai thay thế phải giữ được những kỳ vọng mà bên sử dụng dựa vào. Nếu một nhà cung cấp không hỗ trợ một khả năng mà hợp đồng yêu cầu, việc ép nó giả vờ đáp ứng hợp đồng sẽ tạo ra lỗi khó phát hiện. Khi đó cần điều chỉnh ranh giới, biểu đạt rõ khả năng khác biệt hoặc dùng một hợp đồng riêng phù hợp hơn.

### Encapsulation và adapter giới hạn phạm vi thay đổi

Encapsulation (đóng gói) giữ chi tiết triển khai bên trong thành phần sở hữu chúng. Với tích hợp thanh toán, adapter có thể chuyển Money của miền sang định dạng mà SDK yêu cầu, gọi SDK, rồi chuyển phản hồi của nhà cung cấp về PaymentResult. Kiểu dữ liệu, ngoại lệ và quy tắc riêng của SDK được giữ bên trong adapter.

Nhờ đó, nếu SDK đổi tên phương thức hoặc nhà cung cấp thay đổi cấu trúc phản hồi, phần cần điều chỉnh chủ yếu nằm ở adapter và kiểm thử tích hợp liên quan. Các thành phần nghiệp vụ vẫn làm việc với hợp đồng và kiểu dữ liệu miền quen thuộc.

Khả năng thay thế có giới hạn thực tế: đổi nhà cung cấp có thể vẫn cần cấu hình, chuyển dữ liệu, điều chỉnh vận hành hoặc xử lý khác biệt về tính năng. Liên kết lỏng giúp cô lập phần thay đổi trong một ranh giới có thể nhận diện và kiểm thử; nó không bảo đảm mọi thay đổi công nghệ đều miễn phí.

## 4. Ảnh hưởng đến khả năng tái sử dụng

Một thành phần dễ dùng lại khi nó phụ thuộc vào những điều kiện được khai báo rõ ràng và không mang theo nhiều giả định của môi trường ban đầu. Các giả định thường cản trở tái sử dụng gồm:

- Tự đọc biến môi trường hoặc đường dẫn cấu hình cố định ở bên trong logic.
- Tự tạo kết nối, client hoặc repository cụ thể thay vì nhận chúng từ bên ngoài.
- Gắn chặt vào một framework, kiểu dữ liệu hạ tầng hoặc trạng thái toàn cục.
- Trộn quy tắc nghiệp vụ của một ứng dụng với thao tác kỹ thuật có thể dùng ở nhiều ngữ cảnh.

Ví dụ, NotificationService có thể tập trung vào quy tắc gửi thông báo và nhận một hợp đồng MessageSender. Ứng dụng web có thể cung cấp triển khai gửi email; ứng dụng di động hoặc hệ thống nội bộ có thể cung cấp triển khai gửi thông báo trong ứng dụng. Thành phần điều phối thông báo có thể được dùng lại khi các ngữ cảnh cùng đáp ứng hợp đồng và cùng hiểu ý nghĩa của thông điệp.

Để tái sử dụng có hiệu quả, nên truyền cấu hình và phụ thuộc vào thành phần qua constructor hoặc phương thức khởi tạo rõ ràng. Thành phần cũng nên nhận dữ liệu qua kiểu dữ liệu ổn định, có trách nhiệm đủ tập trung và tránh phụ thuộc vào trạng thái ẩn. Khi đưa nó sang ngữ cảnh mới, người tích hợp có thể cung cấp adapter, cấu hình và dữ liệu cần thiết mà không phải sửa phần cốt lõi.

Tuy nhiên, tái sử dụng không đồng nghĩa với việc tạo một abstraction tổng quát cho mọi trường hợp. Hai luồng nghiệp vụ có tên gọi giống nhau chưa chắc có cùng quy tắc, cùng yêu cầu bảo mật hoặc cùng ngữ nghĩa lỗi. Chỉ nên dùng chung khi hợp đồng và trách nhiệm thực sự tương thích. Nếu phải thêm nhiều cờ, nhánh điều kiện và ngoại lệ để phục vụ các ngữ cảnh không liên quan, thành phần có thể đã trở nên khó hiểu hơn lợi ích mà việc dùng chung mang lại.

## 5. Các nguyên lý và kỹ thuật hỗ trợ

Ba kỹ thuật thường phối hợp để đạt được các lợi ích trên:

**Encapsulation (đóng gói):** che giấu cách một thành phần thực hiện công việc. Bên sử dụng tương tác qua phương thức và kiểu dữ liệu công khai; chi tiết như SDK, truy vấn SQL, cấu trúc bảng hoặc định dạng thông điệp được giữ bên trong. Đóng gói tốt làm giảm số nơi phải sửa khi chi tiết nội bộ thay đổi.

**Dependency Inversion Principle (DIP – nguyên lý đảo ngược phụ thuộc):** chính sách nghiệp vụ cấp cao không nên phụ thuộc trực tiếp vào chi tiết hạ tầng cấp thấp. Cả hai nên phụ thuộc vào abstraction phù hợp. Ví dụ, CheckoutService phụ thuộc vào PaymentGateway; adapter thanh toán cũng thực hiện hợp đồng đó. Hợp đồng nên phản ánh nhu cầu của bên sử dụng, thay vì phơi bày API của nhà cung cấp.

**Dependency Injection (DI – tiêm phụ thuộc):** cung cấp đối tượng phụ thuộc từ bên ngoài thay vì để thành phần tự tạo chúng. Constructor injection làm các phụ thuộc bắt buộc hiện rõ và giúp kiểm thử truyền vào fake dễ dàng. DI là một kỹ thuật lắp ghép đối tượng; DIP là nguyên lý định hướng cách tổ chức phụ thuộc. Có thể áp dụng DIP mà không cần một framework DI chuyên dụng.

Một cấu trúc thường gặp là đặt interface hoặc port ở lớp nghiệp vụ, đặt adapter ở rìa hệ thống và lắp chúng tại composition root:

~~~text
                 Composition root
                  /             \
                 v               v
        CheckoutService     StripePaymentAdapter
                 |               ^
                 |               |
                 v               |
          PaymentGateway --------+
             (contract)
~~~

Điểm quan trọng là chiều phụ thuộc trong mã nguồn: logic nghiệp vụ biết hợp đồng mà nó cần; adapter biết cách thực hiện hợp đồng đó bằng công nghệ cụ thể. Nhờ vậy, chi tiết có thể thay đổi mà không buộc chính sách nghiệp vụ phụ thuộc ngược vào chúng.

## 6. Cách đánh giá một thiết kế trong thực tế

Khi xem xét một thành phần, hãy lần theo các phụ thuộc và tự hỏi:

1. **Có thể kiểm thử riêng không?** Có thể tạo thành phần với các phụ thuộc giả lập trong bộ nhớ không? Một bài kiểm thử quy tắc nghiệp vụ có phải khởi động dịch vụ bên ngoài không?
2. **Có thể thay triển khai không?** Nếu đổi cơ sở dữ liệu, nhà cung cấp thanh toán hoặc hệ thống gửi thông báo, những file nào phải thay đổi? Chi tiết của nhà cung cấp có đang xuất hiện trong mô hình miền không?
3. **Có thể dùng ở ngữ cảnh khác không?** Thành phần cần những cấu hình và dịch vụ nào? Các yêu cầu đó có được thể hiện qua constructor hoặc hợp đồng rõ ràng không, hay bị ẩn trong biến toàn cục và cấu hình cố định?
4. **Hợp đồng có đủ chính xác không?** Các triển khai có cùng cách hiểu về kết quả thành công, lỗi, thời gian chờ và các điều kiện biên không? Có kiểm thử hợp đồng để phát hiện khác biệt không?
5. **Abstraction có đúng mức không?** Interface có biểu đạt nhu cầu thực của bên sử dụng không? Có nhiều cờ hoặc nhánh đặc biệt chỉ để ép các triển khai không tương thích vào cùng một hợp đồng không?

Không phải mọi lớp đều cần interface riêng. Abstraction hữu ích nhất tại ranh giới có khả năng biến động hoặc có chi phí thay đổi cao, chẳng hạn cơ sở dữ liệu, dịch vụ bên ngoài, hệ thống tệp, đồng hồ hệ thống hoặc hàng đợi thông điệp. Với logic nhỏ, ổn định và chỉ có một cách triển khai, thêm một tầng gián tiếp có thể làm mã khó đọc mà không tạo ra lợi ích kiểm thử hay thay thế đáng kể.

## 7. Kết luận

Liên kết lỏng cải thiện khả năng kiểm thử bằng cách cho phép thay phụ thuộc thật bằng fake hoặc stub; cải thiện khả năng thay thế bằng cách giữ chi tiết triển khai sau một hợp đồng có ngữ nghĩa ổn định; và cải thiện khả năng tái sử dụng bằng cách làm rõ phụ thuộc, cấu hình và trách nhiệm của thành phần.

Khi thiết kế, hãy bắt đầu từ nhu cầu cộng tác thực tế: xác định hợp đồng mà bên sử dụng cần, đóng gói chi tiết triển khai phía sau hợp đồng, truyền phụ thuộc từ bên ngoài và kiểm thử cả hành vi của thành phần lẫn các ranh giới tích hợp. Cách làm này giúp thay đổi được khoanh vùng, dễ kiểm chứng và ít tạo tác động dây chuyền trong hệ thống.
