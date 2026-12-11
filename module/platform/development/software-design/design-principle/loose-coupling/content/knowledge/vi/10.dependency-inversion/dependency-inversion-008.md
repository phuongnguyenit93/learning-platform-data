# Đánh giá interface một triển khai theo nhu cầu cách ly thay đổi

## Mục tiêu

Khi một thành phần chỉ có một cách triển khai, việc tạo interface có thể là quyết định đúng hoặc chỉ làm tăng số lớp phải đọc và duy trì. Số lượng triển khai hiện tại không đủ để kết luận. Điều cần đánh giá là **interface có tạo ra một ranh giới hữu ích để cô lập thay đổi, bảo vệ chính sách hoặc kiểm thử hành vi hay không**.

Trong thiết kế liên kết lỏng, interface là một dạng hợp đồng: bên sử dụng phụ thuộc vào khả năng được công bố, còn chi tiết triển khai có thể thay đổi phía sau hợp đồng đó. Một interface có giá trị khi nó thể hiện nhu cầu của bên sử dụng và giới hạn điều mà bên đó cần biết. Nếu interface chỉ sao chép nguyên xi API của lớp cụ thể, hoặc buộc mọi lời gọi đi qua một tầng chuyển tiếp không có lợi ích, nó có thể làm thiết kế phức tạp hơn.

Bài học này giúp bạn đánh giá interface dựa trên khả năng cách ly thay đổi, mức biến động, quyền sở hữu, nhu cầu thay thế và kiểm thử. Bạn sẽ phân biệt trường hợp nên tạo interface dù hiện chỉ có một triển khai với trường hợp dùng trực tiếp lớp cụ thể là hợp lý.

Sau bài học, bạn có thể:

- Giải thích vì sao “chỉ có một triển khai” không phải tiêu chí duy nhất để quyết định có interface.
- Xác định thay đổi nào interface cần cách ly và bên nào cần được bảo vệ.
- Đánh giá chất lượng hợp đồng, mức độ phụ thuộc và chi phí duy trì abstraction.
- Chọn giữa interface, lớp cụ thể, function type hoặc một hợp đồng dữ liệu phù hợp.
- Kiểm tra interface bằng kịch bản thay đổi, dependency injection và kiểm thử ranh giới.

## 1. Interface có ích khi nó tạo ra một ranh giới có ý nghĩa

Một interface mô tả khả năng mà bên sử dụng cần. Nó cho phép bên gọi biết thao tác nào có sẵn và kết quả nào được bảo đảm mà không phải biết lớp nào thực hiện công việc.

Ví dụ, dịch vụ checkout cần khả năng thu tiền. Nó không nhất thiết cần biết hệ thống thanh toán sử dụng SDK nào, gửi HTTP request ra sao hoặc lưu mã giao dịch ở đâu.

~~~java
public interface PaymentPort {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

CheckoutService có thể phụ thuộc vào hợp đồng:

~~~java
final class CheckoutService {
    private final PaymentPort payments;

    CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    Receipt checkout(Order order) {
        PaymentResult result = payments.charge(
            order.total(),
            order.paymentMethod()
        );

        if (!result.approved()) {
            throw new PaymentRejectedException(result.reason());
        }

        return Receipt.from(order, result.reference());
    }
}
~~~

Lớp triển khai hiện tại có thể là adapter cho một nhà cung cấp:

~~~java
final class AcmePayAdapter implements PaymentPort {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        AcmePayResponse response = client.createPayment(
            amount.minorUnits(),
            method.providerToken()
        );

        return mapToPaymentResult(response);
    }
}
~~~

Interface này tạo ra một ranh giới có ý nghĩa vì:

- CheckoutService chỉ biết khả năng thanh toán mà nghiệp vụ cần.
- Kiểu dữ liệu và mã lỗi riêng của nhà cung cấp được giữ trong adapter.
- Có thể thay adapter khi đổi nhà cung cấp mà không sửa chính sách checkout, nếu hợp đồng vẫn đáp ứng nghiệp vụ.
- Có thể truyền một implementation giả lập để kiểm thử luồng checkout mà không gọi dịch vụ bên ngoài.

Giá trị của interface nằm ở ranh giới và hợp đồng được bảo vệ. Việc hiện tại chỉ có AcmePayAdapter triển khai không làm mất đi lợi ích đó nếu thay đổi nhà cung cấp, kiểm thử hoặc quyền sở hữu thực sự cần ranh giới này.

## 2. Không quyết định chỉ dựa trên số lượng triển khai

Quy tắc “mỗi interface phải có ít nhất hai implementation” thường dẫn đến hai kiểu quyết định thiếu căn cứ. Một nhóm có thể tạo interface không cần thiết chỉ để chuẩn bị cho một triển khai giả định. Nhóm khác có thể tránh interface dù đang phụ thuộc trực tiếp vào SDK dễ thay đổi, chỉ vì hiện tại mới tích hợp một nhà cung cấp.

Số implementation là một dữ kiện, không phải tiêu chí quyết định. Hãy xem xét:

- **Khả năng biến động:** lớp có phụ thuộc vào SDK, framework, API ngoài hoặc công nghệ có thể thay đổi không?
- **Phạm vi ảnh hưởng:** nếu lớp thay đổi, bao nhiêu thành phần hoặc nhóm phải sửa?
- **Quyền sở hữu:** bên sử dụng có kiểm soát được lịch thay đổi của bên cung cấp không?
- **Nhu cầu thay thế:** có môi trường, nhà cung cấp hoặc chính sách khác cần cùng đáp ứng một khả năng không?
- **Nhu cầu kiểm thử:** có cần thay kết nối thật bằng fake để kiểm tra chính sách độc lập không?
- **Độ ổn định của hợp đồng:** có thể mô tả khả năng bằng kiểu và ngữ nghĩa ổn định hơn API của lớp cụ thể không?
- **Chi phí abstraction:** interface và adapter có tạo thêm khái niệm, cấu hình, điều hướng và kiểm thử cần duy trì không?

Một interface có thể hữu ích với một implementation khi nó cô lập ranh giới bên ngoài. Ngược lại, một lớp có nhiều implementation vẫn có thể không cần interface mới nếu abstraction hiện có đã đủ hoặc các implementation không thực sự thay thế được cho nhau.

## 3. Xác định thay đổi nào cần được cách ly

Trước khi tạo interface, hãy nêu một kịch bản thay đổi cụ thể. Nếu không chỉ ra được điều gì cần được cách ly và ai được lợi, interface có thể chỉ là một lớp gián tiếp.

Ví dụ với thanh toán:

| Kịch bản thay đổi | Thành phần có thể thay đổi | Bên nên được cách ly |
|---|---|---|
| Đổi nhà cung cấp thanh toán | SDK, endpoint, xác thực, mã lỗi | Chính sách checkout |
| Thay cách ký request hoặc retry | Adapter tích hợp | Luồng nghiệp vụ đặt hàng |
| Dùng fake trong unit test | Implementation dành cho kiểm thử | Chính sách checkout cần kiểm tra kết quả |
| Thêm quy tắc thanh toán trả chậm | Chính sách nghiệp vụ | Có thể cần mở rộng hợp đồng theo nhu cầu mới |
| Đổi tên một phương thức nội bộ không ảnh hưởng bên gọi | Chi tiết bên trong cùng module | Không nhất thiết cần interface |

Interface có ích nhất khi nó đặt đường ranh giữa phần có lý do thay đổi khác nhau. Nếu CheckoutService và DefaultTaxCalculator thuộc cùng module, do cùng nhóm sở hữu, thay đổi cùng nhau và không có nhu cầu thay thế hay kiểm thử riêng, việc thêm interface có thể không làm giảm tác động thay đổi.

Hãy viết được câu sau trước khi quyết định:

> Khi [một thay đổi cụ thể] xảy ra ở [phần triển khai], [bên sử dụng] có thể tiếp tục làm việc qua [hợp đồng ổn định] mà không cần biết chi tiết đó.

Nếu không thể hoàn thành câu này bằng một tình huống thực tế, hãy xem xét giữ lớp cụ thể cho đến khi nhu cầu cách ly rõ hơn.

## 4. Khi nào interface một triển khai vẫn đáng có?

Một interface với một implementation hiện tại thường có lý do chính đáng trong các trường hợp sau.

### 4.1. Cách ly hệ thống bên ngoài

API của nhà cung cấp, SDK, giao thức mạng hoặc dịch vụ đám mây thường nằm ngoài quyền kiểm soát của nhóm. Một port do ứng dụng sở hữu giúp ngăn kiểu dữ liệu và quy tắc của nhà cung cấp lan vào chính sách nghiệp vụ.

Ví dụ, NotificationPort có thể được triển khai bằng email hiện tại. Sau này, adapter có thể gửi qua SMS hoặc dịch vụ thông báo khác. Lý do tạo interface là bảo vệ use case khỏi chi tiết kênh gửi, chứ không phải dự đoán chắc chắn sẽ có nhiều nhà cung cấp.

### 4.2. Ranh giới giữa các module có quyền sở hữu khác nhau

Nếu một module công bố khả năng cho module khác sử dụng, interface hoặc API công khai có thể xác định rõ phần được phép phụ thuộc. Chủ sở hữu có thể thay đổi cấu trúc nội bộ mà vẫn giữ hợp đồng.

Ranh giới này đặc biệt hữu ích khi các module được phát triển, kiểm thử hoặc phát hành theo lịch khác nhau. Cần giữ hợp đồng nhỏ và tránh cho bên sử dụng import lớp nội bộ.

### 4.3. Cần kiểm thử chính sách mà không khởi tạo hạ tầng

Một use case có thể cần thay kết nối cơ sở dữ liệu, cổng thanh toán hoặc dịch vụ kho bằng fake để kiểm tra các nhánh nghiệp vụ. Interface tạo một điểm tiêm phụ thuộc rõ ràng.

Tuy nhiên, nhu cầu mock không tự động chứng minh cần interface cho mọi lớp. Chỉ tạo seam ở nơi kiểm thử cần cô lập một ranh giới có ý nghĩa. Với logic thuần, xác định và rẻ, có thể kiểm thử trực tiếp lớp cụ thể.

### 4.4. Có nhiều cấu hình triển khai theo môi trường

Một khả năng có thể chỉ có một implementation trong production nhưng dùng implementation khác trong môi trường thử nghiệm, chạy offline hoặc phát triển cục bộ. Interface có thể cho phép thay đổi cấu hình mà không thay đổi chính sách sử dụng.

Hãy cân nhắc xem sự khác nhau đó có thực sự là hai cách triển khai cùng một hợp đồng hay chỉ là hai hành vi không tương đương. Một fake chỉ hỗ trợ một phần quy tắc không nên được xem là implementation đầy đủ nếu nó không tuân thủ hợp đồng.

## 5. Khi nào nên dùng trực tiếp lớp cụ thể?

Dùng lớp cụ thể thường hợp lý khi:

- Lớp là một phần nội bộ của cùng module và thay đổi cùng với bên sử dụng.
- Hành vi ổn định, đơn giản và không che giấu công nghệ hoặc dịch vụ bên ngoài.
- Không có ranh giới quyền sở hữu độc lập cần bảo vệ.
- Không có nhu cầu thay thế implementation có ý nghĩa.
- Kiểm thử trực tiếp dễ dàng và không cần dựng hạ tầng khó kiểm soát.
- Interface chỉ lặp lại toàn bộ phương thức của lớp mà không tạo hợp đồng rõ hơn.

Ví dụ, một lớp thuần tính toán:

~~~java
final class DiscountRounding {
    Money round(Money amount, RoundingRule rule) {
        return amount.roundedAccordingTo(rule);
    }
}
~~~

Nếu DiscountRounding là logic nội bộ, không có tác dụng phụ, không phụ thuộc nhà cung cấp và chỉ có một cách thực hiện chính sách làm tròn, có thể dùng trực tiếp. Tạo DiscountRoundingInterface với một implementation chỉ để constructor nhận interface có thể làm người đọc phải điều hướng qua nhiều file mà không giảm rủi ro thay đổi.

Điều này không có nghĩa lớp thuần không bao giờ cần abstraction. Nếu hệ thống có nhiều chính sách làm tròn thực sự thay thế được, hoặc một module khác cần phụ thuộc vào hợp đồng ổn định, có thể giới thiệu abstraction khi nhu cầu đó xuất hiện.

## 6. Interface phải diễn đạt nhu cầu của bên sử dụng

Một interface không tạo cách ly tốt nếu nó chỉ sao chép API của thư viện hoặc nhà cung cấp.

Ví dụ, interface sau vẫn làm lộ chi tiết AcmePay:

~~~java
interface AcmePayService {
    AcmePayResponse createCharge(AcmePayRequest request);
}
~~~

Bên sử dụng vẫn phụ thuộc vào AcmePayRequest, AcmePayResponse và thuật ngữ của nhà cung cấp. Nếu đổi SDK, hợp đồng cũng phải đổi.

Một abstraction theo nhu cầu nghiệp vụ có thể là:

~~~java
interface PaymentPort {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

Adapter chịu trách nhiệm chuyển đổi kiểu và ngữ nghĩa:

~~~java
final class AcmePayAdapter implements PaymentPort {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        AcmePayResponse response = client.createCharge(
            toAcmePayAmount(amount),
            toAcmePayMethod(method)
        );

        return translateResponse(response);
    }
}
~~~

Hợp đồng thuộc về ứng dụng và diễn đạt khả năng ứng dụng cần. Adapter thuộc rìa tích hợp và biết cách ánh xạ sang nhà cung cấp.

Đừng tạo abstraction quá chung như ExternalService.execute(Object request) nếu mỗi bên sử dụng phải tự biết kiểu request, response và lỗi. Một interface tốt giúp giảm kiến thức cần thiết, không đẩy phần giải thích sang bên gọi.

## 7. Giữ interface nhỏ theo vai trò sử dụng

Một interface quá rộng có thể buộc bên sử dụng phụ thuộc vào những phương thức không cần thiết. Nó cũng làm thay đổi ở một nhóm chức năng ảnh hưởng đến mọi implementation.

Ví dụ:

~~~java
interface CustomerPlatform {
    Customer find(CustomerId id);
    void save(Customer customer);
    void delete(CustomerId id);
    void sendEmail(CustomerId id, String message);
    Invoice createInvoice(CustomerId id);
}
~~~

Interface này gom truy vấn khách hàng, lưu trữ, thông báo và hóa đơn. Các bên sử dụng có nhu cầu khác nhau và những khả năng này có lý do thay đổi riêng.

Có thể tách theo vai trò:

~~~java
interface CustomerReader {
    Optional<CustomerSummary> find(CustomerId id);
}

interface CustomerWriter {
    void save(CustomerUpdate update);
}

interface CustomerNotifier {
    void sendMessage(CustomerId id, Message message);
}
~~~

Đây là cách áp dụng Interface Segregation Principle: bên sử dụng chỉ phụ thuộc vào những thao tác nó cần. Không nên tách interface chỉ theo số phương thức; hãy nhóm theo vai trò cộng tác và lý do thay đổi.

Một implementation có thể triển khai nhiều interface nếu nó thực sự cung cấp các khả năng đó. Việc một lớp triển khai nhiều interface không có nghĩa các hợp đồng phải bị gộp lại.

## 8. Dependency Inversion và Dependency Injection trong quyết định interface

Dependency Inversion Principle (DIP) khuyến nghị chính sách cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp; cả hai nên dựa vào abstraction phù hợp. Interface có thể là abstraction đó khi nó phản ánh nhu cầu của chính sách.

Dependency injection (DI) cung cấp implementation tại điểm khởi tạo:

~~~java
PaymentPort payments =
    new AcmePayAdapter(acmePayClient);

CheckoutService checkout =
    new CheckoutService(payments);
~~~

Nhờ constructor injection, CheckoutService không tự tạo hoặc tự tìm adapter. Composition root quyết định implementation phù hợp cho môi trường hiện tại.

Tuy nhiên:

- DI không tự biến một hợp đồng kém thành hợp đồng tốt.
- Interface không tự động bảo đảm implementation có thể thay thế được.
- Nếu interface chứa kiểu riêng của SDK, bên nghiệp vụ vẫn bị ràng buộc vào SDK.
- Nếu constructor chỉ nhận interface nhưng chỉ có một implementation ổn định trong cùng module, lợi ích cách ly có thể rất nhỏ.

Hãy tách ba quyết định: có cần abstraction không, abstraction thuộc về ai, và implementation được cung cấp bằng cơ chế nào. DI chỉ giải quyết phần cung cấp implementation.

## 9. Đánh giá chi phí và lợi ích của abstraction

Interface tạo thêm một hợp đồng cần đặt tên, tài liệu hóa, kiểm thử và duy trì. Nó cũng có thể làm tăng số file, tầng điều hướng và cấu hình. Lợi ích phải đủ lớn để bù chi phí đó.

Có thể đánh giá theo bảng:

| Tiêu chí | Interface có lợi khi | Lợi ích thấp khi |
|---|---|---|
| Biến động triển khai | Công nghệ, SDK hoặc nhà cung cấp có khả năng đổi | Lớp ổn định và thay đổi cùng bên sử dụng |
| Quyền sở hữu | Hai bên có chủ sở hữu hoặc lịch phát hành khác nhau | Cùng một module và nhóm kiểm soát toàn bộ |
| Thay thế | Có nhu cầu thay provider, môi trường hoặc fake hợp lệ | Không có phương án thay thế có ý nghĩa |
| Kiểm thử | Phụ thuộc thật khó dựng hoặc có tác dụng phụ | Lớp thuần, dễ kiểm thử trực tiếp |
| Hợp đồng | Có thể diễn đạt khả năng bằng kiểu ổn định, nhỏ | Interface chỉ lặp lại API của implementation |
| Phạm vi ảnh hưởng | Có thể ngăn chi tiết biến động lan sang nhiều consumer | Không có consumer nào được bảo vệ thêm |
| Chi phí duy trì | Ranh giới giảm phối hợp và thay đổi dây chuyền | Tầng mới chỉ chuyển tiếp lời gọi |

Một cách đánh giá thực tế là ước lượng rủi ro thay đổi: xác suất chi tiết thay đổi, phạm vi ảnh hưởng nếu không cách ly, và chi phí tạo cũng như duy trì ranh giới. Đây là công cụ thảo luận, không phải phép tính chính xác. Rủi ro cao và có thể xác định thường biện minh cho abstraction tốt; rủi ro thấp và chi phí gián tiếp cao thường ủng hộ lớp cụ thể.

## 10. Kiểm tra interface bằng kịch bản thay đổi

Trước khi thêm hoặc giữ interface, hãy thử trả lời những câu hỏi sau:

1. **Ai cần được cách ly?** Bên sử dụng nào không nên biết chi tiết triển khai?
2. **Thay đổi nào đang được cách ly?** Đổi SDK, cơ sở dữ liệu, chính sách, nhà cung cấp hay môi trường?
3. **Hợp đồng diễn đạt điều gì?** Khả năng nghiệp vụ nào được bảo đảm?
4. **Kiểu dữ liệu có trung lập không?** Có rò rỉ entity ORM, exception hoặc DTO riêng của nhà cung cấp không?
5. **Implementation có thể thay thế đúng nghĩa không?** Các implementation có cùng tuân thủ tiền điều kiện, hậu điều kiện và ngữ nghĩa lỗi không?
6. **Ai sở hữu interface?** Nó nên nằm ở phía bên sử dụng hay trong một module hợp đồng có trách nhiệm rõ?
7. **Chi phí abstraction là gì?** Có thêm tầng cấu hình, chuyển đổi và kiểm thử nào?
8. **Lợi ích có thể kiểm chứng không?** Có thể thay implementation mà không sửa chính sách hoặc kiểm thử bên ngoài ranh giới không?

Ví dụ kịch bản:

| Kịch bản | Nếu có interface tốt | Nếu không có ranh giới |
|---|---|---|
| Đổi AcmePay sang nhà cung cấp khác | Thay adapter và kiểm thử tích hợp | Sửa mọi nơi dùng kiểu SDK cũ |
| Chạy unit test checkout | Truyền fake trả kết quả đã định | Phải khởi tạo SDK hoặc mock sâu |
| Đổi cấu trúc request của nhà cung cấp | Sửa ánh xạ trong adapter | Kiểu request có thể lan vào nghiệp vụ |
| Đổi thuật toán làm tròn nội bộ | Có thể thay implementation nếu đó là chính sách thay thế được | Có thể sửa trực tiếp lớp cụ thể; interface không nhất thiết cần |
| Đổi một phương thức nội bộ không ảnh hưởng bên gọi | Consumer không đổi | Consumer cũng không cần đổi nếu dùng API công khai ổn định |

Kịch bản cuối cho thấy không phải mọi thay đổi đều cần interface. Nếu lớp đã đóng gói tốt và API công khai đủ ổn định, lớp cụ thể cũng có thể cách ly được phần lớn chi tiết nội bộ.

## 11. Kiểm thử hợp đồng và khả năng thay thế

Khi đã chọn interface, cần xác nhận implementation thực sự tuân thủ hợp đồng. Hai lớp cùng khai báo implements PaymentPort chưa chắc có hành vi thay thế được cho nhau.

Một hợp đồng cần quy định:

- Tiền tệ, đơn vị và điều kiện hợp lệ của số tiền.
- Ý nghĩa của kết quả được duyệt và bị từ chối.
- Cách biểu diễn lỗi nghiệp vụ và lỗi kỹ thuật.
- Hành vi timeout hoặc retry nếu bên sử dụng dựa vào chúng.
- Tính idempotent nếu thao tác có thể được gọi lại.
- Quy tắc về dữ liệu nhạy cảm và cách xử lý tham chiếu.

Các lớp kiểm thử phù hợp:

- **Unit test của consumer:** dùng fake đơn giản để kiểm tra chính sách của bên sử dụng.
- **Contract test của implementation:** xác nhận adapter đáp ứng cùng quy tắc đầu vào, kết quả và lỗi.
- **Integration test:** xác nhận adapter trao đổi đúng với SDK hoặc hệ thống thật.
- **Architecture test:** xác nhận mã nghiệp vụ không import kiểu riêng của nhà cung cấp.

Không nên mock từng lớp nội bộ chỉ để mọi constructor đều có interface. Fake hoặc mock có ích ở ranh giới nơi cần kiểm soát cộng tác viên. Nếu test phải biết quá nhiều chi tiết gọi nội bộ, có thể hợp đồng hoặc ranh giới chưa đúng.

## 12. Quy trình ra quyết định

Có thể áp dụng quy trình sau khi xem xét một phụ thuộc cụ thể:

1. **Xác định trách nhiệm:** lớp cung cấp khả năng gì và lớp sử dụng cần khả năng nào?
2. **Nhận diện chi tiết biến động:** SDK, cơ sở dữ liệu, giao thức, chính sách hoặc cấu hình nào có thể đổi độc lập?
3. **Chọn bên cần bảo vệ:** consumer nào không nên biết các chi tiết đó?
4. **Đề xuất hợp đồng nhỏ:** chỉ gồm thao tác, tham số, kết quả và lỗi mà consumer cần.
5. **Kiểm tra ngữ nghĩa:** hợp đồng có phản ánh nghiệp vụ, không sao chép API triển khai?
6. **Đánh giá implementation hiện tại:** lớp cụ thể có đáp ứng hợp đồng không, và fake/test implementation có thể tuân thủ không?
7. **So sánh chi phí:** interface giảm rủi ro nào, tạo thêm công việc nào?
8. **Thử kịch bản thay đổi:** thay implementation hoặc fake trong kiểm thử và xác nhận consumer không cần sửa.
9. **Bảo vệ ranh giới:** dùng quyền truy cập, module boundary và architecture test khi ranh giới quan trọng.

Nếu chưa có lý do cách ly cụ thể, hãy giữ thiết kế đơn giản và đánh giá lại khi một thay đổi hoặc nhu cầu kiểm thử thực tế xuất hiện. Nếu ranh giới bên ngoài đã rõ và chi tiết triển khai có thể thay đổi độc lập, không cần đợi implementation thứ hai mới định nghĩa hợp đồng.

## 13. Những sai lầm thường gặp

**Tạo interface cho mọi lớp.** Điều này làm tăng số hợp đồng mà không nhất thiết giảm phụ thuộc. Chỉ tạo interface khi nó bảo vệ một ranh giới hoặc khả năng thay thế có ý nghĩa.

**Không tạo interface vì chỉ có một implementation.** Một adapter cho nhà cung cấp bên ngoài vẫn có thể cần port để bảo vệ chính sách nghiệp vụ và kiểm thử độc lập.

**Đặt tên interface theo implementation.** AcmePayService thường thể hiện nhà cung cấp hơn là nhu cầu. PaymentPort hoặc PaymentGateway diễn đạt khả năng mà consumer cần.

**Sao chép API của SDK vào interface.** Nếu kiểu dữ liệu và lỗi của SDK vẫn xuất hiện trong chữ ký, chi tiết chưa được cách ly. Hãy ánh xạ sang kiểu nghiệp vụ.

**Tạo interface quá rộng.** Consumer bị buộc phụ thuộc vào thao tác không cần thiết và các nhóm trách nhiệm bị trộn. Tách theo vai trò sử dụng.

**Cho rằng mọi implementation đều thay thế được.** Một fake bỏ qua quy tắc hoặc adapter có ngữ nghĩa lỗi khác có thể phá vỡ kỳ vọng của consumer. Hãy định nghĩa và kiểm thử hợp đồng.

**Dùng DI như bằng chứng rằng thiết kế đã lỏng.** Tiêm một lớp cụ thể từ bên ngoài không loại bỏ phụ thuộc vào kiểu và API của lớp đó.

**Giữ abstraction dù không còn lợi ích.** Nếu chỉ còn một lớp chuyển tiếp, không có ranh giới quyền sở hữu hoặc thay đổi độc lập, có thể đơn giản hóa thiết kế.

## Kết luận

Quyết định tạo interface nên dựa trên nhu cầu cách ly thay đổi, trách nhiệm và hợp đồng, không dựa riêng vào số lượng implementation. Một interface một triển khai có thể rất hữu ích khi nó bảo vệ nghiệp vụ khỏi SDK, nhà cung cấp hoặc module có vòng đời khác nhau. Lớp cụ thể lại phù hợp khi hành vi ổn định, thuộc cùng ranh giới và không cần thay thế độc lập. Hãy xác định kịch bản thay đổi, thiết kế hợp đồng theo nhu cầu consumer, cân nhắc chi phí gián tiếp và kiểm thử khả năng thay thế. Như vậy, mỗi interface đều có lý do tồn tại rõ ràng và góp phần giảm tác động dây chuyền.
