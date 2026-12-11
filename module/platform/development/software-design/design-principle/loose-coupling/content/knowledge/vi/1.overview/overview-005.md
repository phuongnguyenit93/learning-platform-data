# Phân biệt liên kết lỏng với loại bỏ mọi phụ thuộc

## Mục tiêu

Trong thiết kế phần mềm, các thành phần cần cộng tác để hoàn thành chức năng. Một dịch vụ đặt hàng có thể cần cổng thanh toán; một bộ xử lý báo cáo cần nguồn dữ liệu; một ứng dụng cần gửi yêu cầu đến hệ thống bên ngoài. Mỗi quan hệ cộng tác như vậy đều tạo ra một dạng phụ thuộc.

Thiết kế liên kết lỏng hướng đến việc **kiểm soát phụ thuộc để thay đổi một thành phần ít gây ảnh hưởng dây chuyền đến thành phần khác**, đồng thời giữ hợp đồng cộng tác rõ ràng. Vì thế, liên kết lỏng không có nghĩa là xóa sạch mọi phụ thuộc. Mục tiêu là để các thành phần biết vừa đủ về nhau thông qua những hợp đồng ổn định.

Sau bài học này, bạn có thể phân biệt sự tồn tại của phụ thuộc với mức độ liên kết, nhận diện dấu hiệu phụ thuộc chặt, và giải thích cách encapsulation, Dependency Inversion, dependency injection cùng kiểm thử ranh giới giúp quản lý các phụ thuộc đó.

## 1. Phụ thuộc và mức độ liên kết là hai câu hỏi khác nhau

**Phụ thuộc (dependency)** tồn tại khi một thành phần cần hợp đồng, dữ liệu hoặc khả năng của thành phần khác để thực hiện công việc. Chẳng hạn, `CheckoutService` cần khả năng thu tiền để hoàn tất đơn hàng, nên nó có phụ thuộc vào chức năng thanh toán.

**Mức độ liên kết (coupling)** thể hiện một thành phần bị ràng buộc đến đâu bởi cách tổ chức và triển khai của thành phần mà nó cộng tác. Nếu `CheckoutService` phải biết lớp SDK cụ thể, cấu trúc phản hồi riêng của nhà cung cấp, cách khởi tạo kết nối và nhiều mã trạng thái nội bộ, sự liên kết sẽ cao. Nếu nó chỉ sử dụng một hợp đồng thanh toán nhỏ, ổn định, sự liên kết sẽ thấp hơn.

| Khía cạnh | Loại bỏ mọi phụ thuộc | Thiết kế liên kết lỏng |
|---|---|---|
| Quan hệ cộng tác | Cố gắng làm các thành phần không cần nhau | Thừa nhận các thành phần cần cộng tác để tạo ra hành vi hoàn chỉnh |
| Hợp đồng | Không còn điểm kết nối rõ ràng | Có hợp đồng nhỏ, tường minh và có ý nghĩa |
| Thay đổi | Không thực tế với hệ thống có chức năng liên quan | Giới hạn phạm vi ảnh hưởng khi chi tiết triển khai thay đổi |
| Khả năng kiểm thử | Khó xác định ranh giới cần kiểm tra nếu quan hệ bị che giấu | Có thể thay thế một cộng tác viên bằng bản giả lập tại ranh giới |

Một thành phần liên kết lỏng vẫn phụ thuộc vào hợp đồng mà nó sử dụng. Điểm khác biệt nằm ở chỗ nó không cần phụ thuộc vào toàn bộ chi tiết triển khai của đối tác.

## 2. Liên kết lỏng cần giữ lại những gì?

Một thiết kế tốt vẫn giữ các quan hệ cần thiết, nhưng làm cho chúng dễ hiểu và ít mong manh hơn:

- **Hợp đồng cộng tác rõ ràng:** xác định thao tác, dữ liệu đầu vào, kết quả và các lỗi có thể xảy ra. Bên gọi biết điều gì được bảo đảm mà không cần đọc mã nội bộ của bên cung cấp.
- **Phạm vi trách nhiệm được đóng gói:** mỗi thành phần quản lý trạng thái và quy tắc nội bộ của mình. Thành phần khác tương tác qua phương thức hoặc giao thức được công bố.
- **Phụ thuộc hướng đến điểm ổn định:** mã nghiệp vụ nên dựa vào khái niệm và hợp đồng ổn định, thay vì chi tiết dễ đổi như SDK, thư viện, cơ sở dữ liệu hoặc nhà cung cấp cụ thể.
- **Thay đổi có thể được khoanh vùng:** khi thay cách triển khai, phần còn lại của hệ thống chỉ cần tiếp tục tuân thủ hợp đồng đã thống nhất.

Encapsulation hỗ trợ mục tiêu này bằng cách che giấu dữ liệu và quy tắc bên trong, chỉ công bố bề mặt tương tác cần thiết. Tuy nhiên, chỉ đặt trường dữ liệu ở chế độ `private` chưa đủ tạo ra liên kết lỏng. Nếu một lớp công khai quá nhiều phương thức, trả về kiểu dữ liệu nội bộ hoặc buộc bên gọi hiểu trình tự thao tác phức tạp, hai bên vẫn có thể liên kết chặt.

## 3. Nhận diện phụ thuộc chặt qua ví dụ thanh toán

Giả sử dịch vụ thanh toán đơn hàng tự tạo SDK của một nhà cung cấp và xử lý trực tiếp kiểu phản hồi riêng của SDK:

~~~java
final class CheckoutService {
    private final StripeClient client = new StripeClient();

    Receipt checkout(Order order) {
        StripeCharge charge = client.createCharge(
            order.total().minorUnits(),
            order.paymentToken()
        );

        if ("succeeded".equals(charge.status())) {
            return Receipt.forOrder(order);
        }

        throw new PaymentRejectedException(charge.failureCode());
    }
}
~~~

Đoạn mã thể hiện một số dấu hiệu phụ thuộc chặt:

1. `CheckoutService` tự tạo `StripeClient`, nên nơi sử dụng đồng thời quyết định cách tạo và lựa chọn triển khai.
2. Luồng nghiệp vụ biết kiểu `StripeCharge`, tên trạng thái và mã lỗi riêng của nhà cung cấp.
3. Muốn kiểm thử nghiệp vụ thường phải tìm cách kiểm soát SDK hoặc kết nối bên ngoài.
4. Nếu đổi nhà cung cấp, mã nghiệp vụ có thể phải thay đổi cùng adapter, kiểu dữ liệu và cách ánh xạ lỗi.

Vấn đề không nằm ở việc hệ thống có dùng Stripe hay không. Vấn đề là chi tiết của Stripe đã đi qua ranh giới và trở thành một phần của chính sách nghiệp vụ.

## 4. Giữ phụ thuộc qua một hợp đồng ổn định

Có thể định nghĩa một cổng thanh toán theo nhu cầu của nghiệp vụ. Hợp đồng mô tả khả năng cần dùng bằng kiểu dữ liệu của miền nghiệp vụ:

~~~java
public interface PaymentPort {
    PaymentResult charge(Money amount, PaymentMethod method);
}
~~~

Dịch vụ thanh toán đơn hàng phụ thuộc vào hợp đồng này:

~~~java
public final class CheckoutService {
    private final PaymentPort payments;

    public CheckoutService(PaymentPort payments) {
        this.payments = payments;
    }

    public Receipt checkout(Order order) {
        PaymentResult result = payments.charge(
            order.total(),
            order.paymentMethod()
        );

        if (!result.approved()) {
            throw new PaymentRejectedException(result.reason());
        }

        return Receipt.forOrder(order);
    }
}
~~~

Một adapter chịu trách nhiệm chuyển hợp đồng nghiệp vụ thành lời gọi SDK cụ thể và chuyển phản hồi của SDK trở lại kiểu kết quả mà nghiệp vụ hiểu:

~~~java
final class StripePaymentAdapter implements PaymentPort {
    private final StripeClient client;

    StripePaymentAdapter(StripeClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(Money amount, PaymentMethod method) {
        StripeResponse response = client.createCharge(
            amount.minorUnits(),
            method.token()
        );

        return mapToPaymentResult(response);
    }
}
~~~

Sơ đồ phụ thuộc sau khi tách hợp đồng:

~~~mermaid
classDiagram
    class CheckoutService
    class PaymentPort
    class StripePaymentAdapter
    class StripeSDK
    CheckoutService --> PaymentPort : sử dụng hợp đồng
    StripePaymentAdapter ..|> PaymentPort : triển khai
    StripePaymentAdapter --> StripeSDK : gọi SDK
~~~

`CheckoutService` vẫn phụ thuộc vào khả năng thanh toán, nhưng không cần biết lớp SDK hoặc cấu trúc phản hồi của Stripe. Adapter cô lập chi tiết nhà cung cấp. Nếu thay nhà cung cấp, có thể tạo adapter mới đáp ứng `PaymentPort`; mã nghiệp vụ được giữ nguyên khi hợp đồng và ý nghĩa nghiệp vụ vẫn đáp ứng yêu cầu.

Hợp đồng cần phản ánh đúng nhu cầu của bên sử dụng. Nếu `PaymentPort` chỉ đổi tên các phương thức và kiểu dữ liệu của SDK Stripe, nó vẫn truyền sự phụ thuộc vào nhà cung cấp qua một lớp trung gian. Hợp đồng tốt diễn đạt ý định của nghiệp vụ, không sao chép cấu trúc triển khai bên dưới.

## 5. Dependency Inversion và dependency injection phối hợp ra sao?

Hai khái niệm này có liên quan nhưng giải quyết hai phần khác nhau của thiết kế.

**Dependency Inversion Principle (DIP)** là nguyên tắc tổ chức hướng phụ thuộc: chính sách cấp cao không nên bị chi phối bởi chi tiết cấp thấp; cả hai nên dựa vào abstraction phù hợp. Trong ví dụ, `CheckoutService` là chính sách nghiệp vụ, còn SDK thanh toán là chi tiết kỹ thuật. Cả dịch vụ và adapter cùng dựa trên `PaymentPort`.

**Dependency injection (DI)** là kỹ thuật cung cấp một phụ thuộc từ bên ngoài thay vì để thành phần tự tạo phụ thuộc đó. Constructor của `CheckoutService` nhận `PaymentPort`; nơi khởi tạo ứng dụng chọn adapter cụ thể:

~~~java
PaymentPort paymentPort = new StripePaymentAdapter(stripeClient);
CheckoutService checkout = new CheckoutService(paymentPort);
~~~

Đoạn khởi tạo này thường nằm ở composition root, nơi ứng dụng tập hợp các thành phần và cấu hình cách chúng cộng tác. Khi chạy kiểm thử, có thể truyền vào một `FakePaymentPort` hoặc `InMemoryPaymentPort`.

DI tự nó không bảo đảm liên kết lỏng. Nếu constructor nhận trực tiếp `StripeClient`, hoặc interface công khai các kiểu dữ liệu đặc thù của Stripe, nghiệp vụ vẫn bị ràng buộc vào nhà cung cấp. Cần thiết kế hợp đồng đúng trước, rồi dùng DI để đưa triển khai phù hợp vào thành phần sử dụng.

## 6. Không phải mọi kiểu phụ thuộc đều biến mất khi tách interface

Một ranh giới tốt làm rõ loại phụ thuộc còn lại để nhóm phát triển có thể quản lý nó:

- **Phụ thuộc kiểu và mã nguồn:** thành phần sử dụng tên interface, kiểu dữ liệu hoặc thư viện được công bố.
- **Phụ thuộc dữ liệu:** hai bên phải hiểu cấu trúc, ý nghĩa, đơn vị và quy tắc của dữ liệu trao đổi.
- **Phụ thuộc thời gian chạy:** thành phần cần đối tác có sẵn, phản hồi trong thời hạn hoặc duy trì trạng thái nhất định.
- **Phụ thuộc ngữ nghĩa:** hai bên phải thống nhất ý nghĩa như “đã thanh toán”, “đang xử lý” hoặc “thử lại an toàn”.
- **Phụ thuộc triển khai:** các thành phần có thể phải được phát hành, cấu hình hoặc nâng cấp theo những quy tắc tương thích.

Ví dụ, chuyển lời gọi đồng bộ sang message queue có thể giảm việc bên gửi phải biết địa chỉ và thời gian phản hồi của bên nhận. Tuy nhiên, bên gửi và bên nhận vẫn phụ thuộc vào schema sự kiện, ý nghĩa sự kiện, quy tắc giao nhận, thứ tự xử lý và chính sách thử lại. Giao tiếp bất đồng bộ có thể thay đổi hình dạng phụ thuộc, chứ không tự động xóa bỏ phụ thuộc.

Tương tự, hai dịch vụ dùng chung một cơ sở dữ liệu có thể không gọi trực tiếp nhau, nhưng vẫn liên kết qua schema bảng, quy tắc cập nhật và giả định về dữ liệu. Một interface mới cũng không giải quyết được vấn đề nếu hợp đồng vẫn để lộ những chi tiết dễ thay đổi đó.

## 7. Kiểm thử tại ranh giới để xác nhận hợp đồng

Kiểm thử ranh giới giúp xác nhận các thành phần cộng tác đúng theo hợp đồng đã công bố:

1. **Unit test cho chính sách nghiệp vụ:** truyền một `FakePaymentPort` vào `CheckoutService`. Kiểm tra đơn hàng được xác nhận khi thanh toán thành công và bị từ chối khi kết quả không được duyệt. Bản giả lập cho phép kiểm soát kết quả mà không cần gọi nhà cung cấp thật.
2. **Contract test cho adapter:** xác nhận `StripePaymentAdapter` chuyển dữ liệu đầu vào, kết quả thành công, kết quả từ chối và lỗi kỹ thuật theo đúng `PaymentPort`.
3. **Integration test có chọn lọc:** kiểm tra cấu hình, xác thực và giao tiếp thực tế với hệ thống bên ngoài trong môi trường phù hợp. Loại kiểm thử này bổ sung bằng chứng về tích hợp, nhưng không cần chạy trong mọi unit test.
4. **Kiểm thử tương thích hợp đồng:** khi có nhiều bên triển khai hoặc tiêu thụ cùng một API/sự kiện, xác nhận thay đổi schema và hành vi vẫn tương thích với các bên liên quan.

Không nên mock mọi lớp nội bộ chỉ để tạo cảm giác tách biệt. Hãy ưu tiên kiểm thử hợp đồng ở ranh giới có ý nghĩa: nơi thành phần của bạn giao tiếp với hệ thống bên ngoài, module khác hoặc một thành phần có vòng đời thay đổi độc lập.

## 8. Chọn mức độ tách biệt phù hợp

Tách phụ thuộc có ích khi chi tiết triển khai dễ thay đổi, thuộc quyền sở hữu của nhóm khác, nằm ngoài tiến trình, khó kiểm thử hoặc có khả năng cần nhiều triển khai. Với một lớp nhỏ, ổn định và nằm trong cùng module, gọi trực tiếp có thể dễ đọc và dễ bảo trì hơn.

Trước khi thêm interface, adapter hoặc message bus, hãy tự hỏi:

- Thành phần này thực sự cần khả năng nào từ đối tác?
- Chi tiết nào có khả năng thay đổi và đang rò rỉ qua ranh giới?
- Hợp đồng có diễn đạt ngôn ngữ nghiệp vụ và chỉ công bố dữ liệu cần thiết không?
- Thành phần sử dụng có tự tạo hoặc tự tìm phụ thuộc ở nhiều nơi không?
- Có thể kiểm thử chính sách của thành phần bằng một cộng tác viên thay thế không?
- Nếu thay triển khai, thay đổi dự kiến có bị giới hạn trong adapter hoặc cấu hình không?

Đừng tạo abstraction chỉ để mọi lớp đều có interface. Mỗi lớp gián tiếp bổ sung một hợp đồng cần đặt tên, hiểu, duy trì và kiểm thử. Hãy tạo ranh giới khi nó làm rõ trách nhiệm, bảo vệ chính sách nghiệp vụ hoặc giảm tác động của một thay đổi có khả năng xảy ra.

## Kết luận

Một hệ thống có ích luôn chứa các phụ thuộc vì các thành phần phải cộng tác. Liên kết lỏng là cách thiết kế những phụ thuộc đó sao cho tường minh, có phạm vi, hướng đến hợp đồng ổn định và ít để lộ chi tiết triển khai. Encapsulation bảo vệ phần bên trong; DIP định hướng quan hệ giữa chính sách và chi tiết; DI cung cấp triển khai tại điểm khởi tạo; kiểm thử ranh giới xác nhận các bên tuân thủ hợp đồng. Khi áp dụng vừa đủ, hệ thống vẫn cộng tác chặt chẽ về hành vi cần thiết nhưng dễ thay đổi và bảo trì hơn.
